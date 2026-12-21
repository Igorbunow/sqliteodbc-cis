"""Check all catalog functions against active results and pending writes."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import time
import traceback

from test_cursor_values import CursorAPI
from test_windows_default_ctype import DRIVER, I, L, P, S, U, UL, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'


def function(lib, name, *args):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = [P, *args], S
    return fn


def setup(api, db):
    api.sql(db, 'CREATE TABLE parts(id INTEGER PRIMARY KEY, label TEXT UNIQUE)')
    api.sql(db, 'CREATE TABLE links(ref INTEGER REFERENCES parts(id))')
    api.sql(db, 'CREATE TABLE ledger(n INTEGER)')
    api.sql(db, "INSERT INTO parts VALUES(11,'abcdef'),(22,'second')")


def catalogs(api, lib):
    absent = (None, 0)
    pattern = (api.inbuf('%'), -3)
    table = absent * 2 + (api.inbuf('parts'), -3)
    args3, args4 = (P, S) * 3, (P, S) * 4
    cases = (
        ('Tables', args4, table + absent, 5, 3, 'parts'),
        ('Columns', args4, table + pattern, 18, 4, 'label'),
        ('PrimaryKeys', args3, table, 6, 4, 'id'),
        ('ForeignKeys', args3 * 2, table + absent * 2 + (api.inbuf('links'), -3), 14, 8, 'ref'),
        ('Statistics', args3 + (U, U), table + (1, 1), 13, 9, 'label'),
        ('SpecialColumns', (U,) + args3 + (U, U), (1,) + table + (2, 1), 9, 2, 'id'),
        ('TablePrivileges', args3, table, 7, 6, 'SELECT'),
        ('ColumnPrivileges', args4, table + pattern, 8, 7, 'SELECT'),
        ('GetTypeInfo', (S,), (4,), 19, 1, 'integer'),
        ('Procedures', args3, absent * 2 + pattern, 8, 0, None),
        ('ProcedureColumns', args4, absent * 2 + pattern * 2, 19, 0, None),
    )
    for name, types, args, width, col, marker in cases:
        yield name, function(lib, 'SQL' + name + api.mode, *types), args, width, col, marker


def check_result(api, lib, st, case):
    name, fn, args, width, col, marker = case
    api.ok(fn(st, *args), name)
    size = S()
    api.ok(function(lib, 'SQLNumResultCols', P)(st, C.byref(size)), 'Catalog width')
    require(size.value == width, f'{name} returned {size.value} columns')
    found = []
    while True:
        rc = api.fetch(st)
        if rc == 100:
            break
        api.ok(rc, name + ' fetch')
        require(marker is not None, name + ' should be empty')
        buf, length = C.create_string_buffer(128), L()
        api.ok(api.getdata(st, col, 1, buf, len(buf), C.byref(length)), name + ' field')
        if length.value != -1:
            found.append(buf.value.decode('ascii'))
    if marker is not None:
        require(marker in found, f'{name} missing {marker} in {found}')


def reader(api, lib, db, case, stage):
    name, fn, args = case[:3]
    with api.handle(3, db) as st:
        if stage == 'catalog':
            api.ok(api.typeinfo(st, 4), 'Original catalog')
        else:
            query = 'SELECT label FROM parts ' + ('WHERE 0' if stage == 'empty' else 'ORDER BY id')
            api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare reader')
            api.ok(api.execute(st), 'Start reader')
            if stage == 'partial':
                api.ok(api.fetchscroll(st, 1, 0), 'First row')
                buf, length = C.create_string_buffer(4), L()
                api.expect_state(st, api.getdata(st, 1, 1, buf, 4, C.byref(length)), '01004')
                require((buf.value, length.value) == (b'abc', 6), 'First chunk')
            if stage == 'exhausted':
                for _ in range(2):
                    api.ok(api.fetch(st), 'Fetch row')
            if stage in ('exhausted', 'empty'):
                require(api.fetch(st) == 100, 'Expected end of data')
        api.expect_state(st, fn(st, *args), '24000')
        # A manager can reject a call itself or change its own state on
        # error. Inspect the original position and offsets directly.
        if api.direct:
            if stage == 'catalog':
                api.ok(api.fetch(st), 'Original catalog survived')
                api.read(st, 1, 1, (b'integer\0', 7))
            else:
                if stage == 'open':
                    api.ok(api.fetch(st), 'Retained first row')
                    api.read(st, 1, 1, (b'abcdef\0', 6))
                if stage == 'partial':
                    api.read(st, 1, 1, (b'def\0', 3))
                if stage in ('open', 'partial'):
                    api.ok(api.fetch(st), 'Retained second row')
                    api.read(st, 1, 1, (b'second\0', 6))
                require(api.fetch(st) == 100, 'Lost end position')
        api.ok(api.close(st, 0), 'Close original')
        check_result(api, lib, st, case)
        api.ok(api.close(st, 0), 'Close catalog')
        api.expect_state(st, api.execute(st), 'HY010')


def batch(api, lib, db, case, prepared):
    name, fn, args = case[:3]
    more = function(lib, 'SQLMoreResults')
    with api.handle(3, db) as st:
        query = 'INSERT INTO ledger VALUES(1); INSERT INTO ledger VALUES(2)'
        if prepared:
            api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare batch')
            api.ok(api.execute(st), 'Execute batch')
        else:
            api.query(st, query)
        api.expect_state(st, fn(st, *args), '24000')
        api.sql(db, 'SELECT sum(n) FROM ledger', 1)
        if api.direct:
            api.ok(more(st), 'Resume pending command')
            api.sql(db, 'SELECT sum(n) FROM ledger', 3)
        else:
            api.ok(api.close(st, 0), 'Discard pending command')
            api.query(st, 'INSERT INTO ledger VALUES(3)')
            api.sql(db, 'SELECT sum(n) FROM ledger', 4)
        # A final row count allows a catalog without an extra close.
        check_result(api, lib, st, case)
        api.ok(api.close(st, 0), 'Close replacement')
        api.expect_state(st, api.execute(st), 'HY010')
    api.sql(db, 'DELETE FROM ledger')


def direct_checks(api, lib, db, case):
    name, fn, args = case[:3]
    extended = function(lib, 'SQLExtendedFetch', U, L, P, P)
    more = function(lib, 'SQLMoreResults')
    with api.handle(3, db) as st:
        api.query(st, 'SELECT id FROM parts ORDER BY id')
        count, status = UL(), U()
        api.ok(extended(st, 1, 0, C.byref(count), C.byref(status)), 'Extended fetch')
        api.expect_state(st, fn(st, *args), '24000')
        api.read(st, 1, 4, (bytes(I(11)), 4))
        api.ok(extended(st, 1, 0, C.byref(count), C.byref(status)), 'Continue extended fetch')
        api.read(st, 1, 4, (bytes(I(22)), 4))
        require(more(st) == 100, 'Close extended fetch')
        check_result(api, lib, st, case)
        # Even empty procedure catalogs remain open after SQL_NO_DATA.
        api.expect_state(st, fn(st, *args), '24000')
        api.ok(api.close(st, 0), 'Close exhausted catalog')

    with api.handle(3, db) as st:
        mask = (U * 4)(0, 1, 0, 1)
        first, second = (I * 4)(1, 2, 3, 4), (I * 4)(10, 20, 30, 40)
        api.ok(api.setattr(st, 19, mask, 0), 'Set operation mask')
        api.ok(api.setattr(st, 22, P(4), 0), 'Set array size')
        sql = 'INSERT INTO ledger VALUES(?); INSERT INTO ledger VALUES(?)'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare array')
        for i, buf in enumerate((first, second), 1):
            api.ok(api.bindparam(st, i, 1, 4, 4, 10, 0, buf, 4, None), 'Bind array')
        api.ok(api.execute(st), 'Execute array')
        api.ok(more(st), 'First set complete')
        mask[:] = (0, 0, 1, 0)
        first[2] = 99
        api.expect_state(st, fn(st, *args), '24000')
        api.sql(db, 'SELECT sum(n) FROM ledger', 11)
        api.ok(more(st), 'Next enabled set')
        api.ok(more(st), 'Final row count')
        check_result(api, lib, st, case)
        api.sql(db, 'SELECT sum(n) FROM ledger', 44)
    api.sql(db, 'DELETE FROM ledger')

    with api.handle(3, db) as st:
        token, indicator = P(), L(-2)
        api.ok(api.prepare(st, api.inbuf('INSERT INTO ledger VALUES(?)'), -3), 'Prepare deferred')
        api.ok(api.bindparam(st, 1, 1, 1, 12, 8, 0, P(7), 0, C.byref(indicator)), 'Bind deferred')
        require(api.execute(st) == 99, 'Expected SQL_NEED_DATA')
        api.expect_state(st, fn(st, *args), 'HY010')
        require(api.paramdata(st, C.byref(token)) == 99 and token.value == 7, 'Lost token')
        api.ok(api.putdata(st, C.create_string_buffer(b'17'), 2), 'Deferred input')
        api.ok(api.paramdata(st, C.byref(token)), 'Complete deferred write')
        api.sql(db, 'SELECT sum(n) FROM ledger', 17)
    api.sql(db, 'DELETE FROM ledger')


def async_check(api, db, case):
    name, fn, args = case[:3]
    with api.handle(3, db) as st:
        api.ok(api.setattr(st, 4, P(1), 0), 'Enable polling')

        def finish(func, *params):
            require(func(st, *params) == 2, 'Expected SQL_STILL_EXECUTING')
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                time.sleep(.001)
                rc = func(st, *params)
                if rc != 2:
                    api.ok(rc, 'Collect asynchronous result')
                    return
            raise AssertionError('Polling timeout')

        finish(api.exec, api.inbuf('SELECT 1'), -3)
        api.expect_state(st, fn(st, *args), '24000')
        api.ok(api.close(st, 0), 'Close reader for asynchronous catalog')
        finish(fn, *args)
        api.expect_state(st, fn(st, *args), '24000')
        api.ok(api.close(st, 0), 'Close asynchronous catalog')


def invalid_name(api, db):
    # Exercise failure before and after the driver allocates catalog columns.
    for sql in ('INSERT INTO ledger VALUES(5)', 'INSERT INTO ledger VALUES(5); SELECT 1'):
        with api.handle(3, db) as st:
            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare unused write')
            rc = api.columns(st, None, 0, None, 0, api.inbuf('parts'), -2, None, 0)
            api.expect_state(st, rc, 'HY090')
            api.expect_state(st, api.execute(st), 'HY010')
            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare another unused write')
            rc = api.special(st, 1, None, 0, None, 0, None, 0, 2, 1)
            api.expect_state(st, rc, 'HY000')
            api.expect_state(st, api.execute(st), 'HY010')
            api.query(st, 'SELECT 1')
            api.ok(api.fetch(st), 'Recover after catalog failure')
    api.sql(db, 'SELECT count(*) FROM ledger', 0)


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
        for step in (0, 1):
            label = f'{route}-step{step}'
            settings = f'Driver={{{DRIVER if WIN else dll}}};Database=:memory:;StepAPI={step};MultiStatements=1;'
            with api.opened(settings) as db:
                setup(api, db)
                for case in catalogs(api, lib):
                    for stage in ('open', 'partial', 'exhausted', 'empty', 'catalog'):
                        note('Testing', label, case[0], stage)
                        reader(api, lib, db, case, stage)
                    for prepared in (False, True):
                        note('Testing', label, case[0], 'prepared batch' if prepared else 'direct batch')
                        batch(api, lib, db, case, prepared)
                    if api.direct:
                        note('Testing', label, case[0], 'extended, array and deferred')
                        direct_checks(api, lib, db, case)
                        note('Testing', label, case[0], 'polling')
                        async_check(api, db, case)
                if api.direct:
                    note('Testing', label, 'invalid catalog arguments')
                    invalid_name(api, db)
                api.sql(db, 'SELECT count(*) FROM ledger', 0)
                api.sql(db, 'SELECT sum(id) FROM parts', 33)
            note('PASS catalog state', label)
    note('PASS CATALOG STATE 11 functions 330 cursors 132 batches 22 arrays 22 deferred 22 async')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('catalog-state-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL CATALOG STATE')
            sys.exit(1)
