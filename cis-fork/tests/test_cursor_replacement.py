"""Check SQL replacement, prepared ownership and unfinished batch results."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
from pathlib import Path
import sys
import traceback

from test_cursor_values import CursorAPI
from test_windows_default_ctype import DRIVER, I, P, S, U, UL, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
WRITE = 'INSERT INTO ledger VALUES(999)'


def reject(api, st, action):
    if action == 'execute':
        rc = api.execute(st)
    else:
        rc = getattr(api, action)(st, api.inbuf(WRITE), -3)
    api.expect_state(st, rc, '24000')


def read(api, st, expected):
    api.ok(api.fetch(st), 'Read retained row')
    api.read(st, 1, 4, (bytes(I(expected)), 4))


def reader(api, db, stage, action):
    with api.handle(3, db) as st:
        value = I(11)
        if stage == 'catalog':
            api.ok(api.typeinfo(st, 0), 'Open type catalog')
        else:
            query = 'SELECT ? WHERE 0' if stage == 'empty' else 'SELECT ? UNION ALL SELECT 22'
            api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare original query')
            api.ok(api.bindparam(st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, None), 'Bind input')
            api.ok(api.execute(st), 'Execute original')
            if stage in ('positioned', 'exhausted'):
                read(api, st, 11)
            if stage == 'exhausted':
                read(api, st, 22)
            if stage in ('exhausted', 'empty'):
                require(api.fetch(st) == 100, 'Expected end of data')
        reject(api, st, action)
        api.sql(db, 'SELECT count(*) FROM ledger', 0)
        # Some managers change their own state when forwarding a failed
        # preparation. Check the driver's unchanged cursor directly.
        if api.direct:
            if stage == 'catalog':
                api.ok(api.fetch(st), 'Catalog survived')
            else:
                if stage == 'open':
                    read(api, st, 11)
                if stage in ('open', 'positioned'):
                    read(api, st, 22)
                require(api.fetch(st) == 100, 'Original end position lost')
        api.ok(api.close(st, 0), 'Explicit close')
        if stage != 'catalog':
            value.value = 33
            if api.direct:
                api.ok(api.execute(st), 'Original preparation survived')
                if stage != 'empty':
                    read(api, st, 33)
                api.ok(api.close(st, 0), 'Close original again')
            query = 'INSERT INTO ledger VALUES(?)'
        else:
            query = 'INSERT INTO ledger VALUES(33)'
        api.ok(getattr(api, action)(st, api.inbuf(query), -3), 'Replace after close')
        if action == 'prepare':
            api.ok(api.execute(st), 'Execute after close')
        api.sql(db, 'SELECT count(*) FROM ledger', 1)
        api.sql(db, 'SELECT n FROM ledger', 33)
    api.sql(db, 'DELETE FROM ledger')


def direct_write(api, db, close):
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('INSERT INTO ledger VALUES(8)'), -3), 'Previous preparation')
        api.ok(api.exec(st, api.inbuf('INSERT INTO ledger VALUES(9)'), -3), 'Direct replacement')
        if close:
            api.ok(api.close(st, 0), 'Release row count')
        api.expect_state(st, api.execute(st), 'HY010')
        api.sql(db, 'SELECT sum(n) FROM ledger', 9)
    api.sql(db, 'DELETE FROM ledger')


def batch(api, db, more, prepared, action):
    with api.handle(3, db) as st:
        sql = 'INSERT INTO ledger VALUES(1); INSERT INTO ledger VALUES(2)'
        if prepared:
            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare batch')
            api.ok(api.execute(st), 'Start batch')
        else:
            api.ok(api.exec(st, api.inbuf(sql), -3), 'Direct batch')
        reject(api, st, action)
        api.sql(db, 'SELECT sum(n) FROM ledger', 1)
        if api.direct:
            api.ok(more(st), 'Resume batch after rejected replacement')
            api.sql(db, 'SELECT sum(n) FROM ledger', 3)
            # The last row count requires no extra SQLMoreResults call.
            api.ok(api.exec(st, api.inbuf('INSERT INTO ledger VALUES(4)'), -3), 'Reuse final count')
            api.sql(db, 'SELECT sum(n) FROM ledger', 7)
        else:
            api.ok(api.close(st, 0), 'Discard pending batch')
            api.ok(api.exec(st, api.inbuf('INSERT INTO ledger VALUES(4)'), -3), 'Reuse closed batch')
            api.sql(db, 'SELECT sum(n) FROM ledger', 5)
    api.sql(db, 'DELETE FROM ledger')


def arrays(api, db, more):
    with api.handle(3, db) as st:
        ops, status, done = (U * 4)(0, 1, 0, 1), (U * 4)(), UL()
        for code, ptr in ((19, ops), (20, status), (21, C.byref(done)), (22, P(4))):
            api.ok(api.setattr(st, code, ptr, 0), 'Parameter array')
        query = 'INSERT INTO ledger VALUES(?); INSERT INTO ledger VALUES(?)'
        api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare array')
        first, second = (I * 4)(1, 2, 3, 4), (I * 4)(10, 20, 30, 40)
        for index, buf in enumerate((first, second), 1):
            api.ok(api.bindparam(st, index, 1, 4, 4, 10, 0, buf, 4, None), 'Array binding')
        api.ok(api.execute(st), 'Start array')
        api.ok(more(st), 'First set complete')
        ops[:] = (0, 0, 1, 0)
        first[2] = 99
        for action in ('prepare', 'exec', 'execute'):
            reject(api, st, action)
        api.sql(db, 'SELECT sum(n) FROM ledger', 11)
        api.ok(more(st), 'Frozen third set')
        api.ok(more(st), 'Third set complete')
        require(list(status) == [0, 7, 0, 7] and done.value == 3, 'Array status')
        api.sql(db, 'SELECT sum(n) FROM ledger', 44)
        # Only a trailing ignored set remains, so replacement is legal.
        api.ok(api.prepare(st, api.inbuf('SELECT 42'), -3), 'Skip ignored tail')
    api.sql(db, 'DELETE FROM ledger')


def run(note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        dll = verified_driver(parser.parse_args().package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        more = lib.SQLMoreResults
        more.argtypes, more.restype = [P], S
        for step in (0, 1):
            label = f'{route}-step{step}'
            settings = f'Driver={{{DRIVER if WIN else dll}}};Database=:memory:;StepAPI={step};MultiStatements=1;'
            with api.opened(settings) as db:
                api.sql(db, 'CREATE TABLE ledger(n INTEGER)')
                for stage, action in product(('open', 'positioned', 'exhausted', 'empty', 'catalog'),
                                             ('prepare', 'exec')):
                    note('Testing', label, stage, action)
                    reader(api, db, stage, action)
                for close in (False, True):
                    note('Testing', label, 'direct write', close)
                    direct_write(api, db, close)
                for prepared in (False, True):
                    for action in (('prepare', 'exec', 'execute') if prepared else ('prepare', 'exec')):
                        note('Testing', label, 'batch', prepared, action)
                        batch(api, db, more, prepared, action)
                if api.direct:
                    note('Testing', label, 'frozen parameter mask')
                    arrays(api, db, more)
                note('Testing', label, 'zero-column pragma')
                with api.handle(3, db) as st:
                    for flag in (1, 0):
                        api.ok(api.exec(st, api.inbuf(f'PRAGMA query_only={flag}'), -3), 'Set pragma')
                        api.sql(db, 'PRAGMA query_only', flag)
                api.sql(db, 'SELECT count(*) FROM ledger', 0)
            note('PASS cursor replacement', label)
    note('PASS CURSOR REPLACEMENT 60 cursors 12 direct writes 30 batches 2 arrays 6 pragmas')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('replacement-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] != 'Testing':
                print(*args, flush=True)

        try:
            run(report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL CURSOR REPLACEMENT')
            sys.exit(1)
