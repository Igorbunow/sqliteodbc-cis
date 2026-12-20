"""Check transaction boundaries, bookmark scope and safe statement reuse."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
from pathlib import Path
import sqlite3
import sys
import traceback

from test_cursor_limits import option
from test_cursor_values import CursorAPI
from test_windows_default_ctype import DRIVER, I, L, P, S, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
FIRST = 2**33 + 11
QUERY = 'SELECT id,label FROM parts ORDER BY id'


def check_info(api, db):
    for code, typ, wanted in ((23, S, 2), (24, S, 2), (82, I, 0x48)):
        value, length = typ(), S()
        api.ok(api.info(db, code, C.byref(value), C.sizeof(value), C.byref(length)), f'Info {code}')
        require(value.value == wanted and length.value == C.sizeof(value),
                f'Info {code} got {value.value} length {length.value}')


def read_key(api, st, expected):
    api.read(st, 1, -25, (bytes(C.c_int64(expected)), 8))


def transaction(api, db, peer, kind, start, finish, committed):
    with api.handle(3, db) as st:
        key = C.c_int64()
        size = L()
        option(api, st, 6, kind)
        option(api, st, 12, 2)
        if kind:
            option(api, st, 16, C.addressof(key))
        api.ok(api.prepare(st, api.inbuf(QUERY), -3), 'Prepare reader')
        if start == 'manual':
            api.ok(api.setdb(db, 102, P(0), 0), 'Manual before execution')
        api.ok(api.execute(st), 'Execute reader')
        require(api.attr(st, 6) == kind, 'Cursor substitution')
        if start == 'open':
            api.ok(api.setdb(db, 102, P(0), 0), 'Manual before first fetch')
        api.ok(api.fetch(st), 'First row')
        api.ok(api.getdata(st, 0, -2, C.byref(key), 8, C.byref(size)), 'Save bookmark')
        require((key.value, size.value) == (FIRST, 8), 'Wrong first bookmark')
        text = C.create_string_buffer(4)
        rc = api.getdata(st, 2, 1, text, 4, C.byref(size))
        api.expect_state(st, rc, '01004')
        require(text.value == b'abc' and size.value == 6, 'First chunk')
        if start == 'positioned':
            api.ok(api.setdb(db, 102, P(0), 0), 'Manual during fetch')
        # Deliberately write a different table from the active SELECT.
        api.sql(db, 'UPDATE tally SET n=n+1')
        api.sql(peer, 'SELECT n FROM tally', committed)
        if finish == 'auto':
            api.ok(api.setdb(db, 102, P(1), 0), 'Commit by enabling autocommit')
        else:
            api.ok(api.end(2, db, int(finish == 'rollback')), finish)
        committed += finish != 'rollback'
        api.sql(peer, 'SELECT n FROM tally', committed)
        require(api.attr(st, 14) == 1, 'Position lost')
        api.read(st, 2, 1, (b'def\0', 3))
        api.ok(api.fetch(st), 'Resume after boundary')
        read_key(api, st, FIRST+1)
        if kind:
            api.ok(api.fetchscroll(st, 8, 0), 'Return to saved bookmark')
            read_key(api, st, FIRST)
            api.ok(api.fetchscroll(st, 8, 1), 'Offset from saved bookmark')
            read_key(api, st, FIRST+1)
        api.ok(api.fetch(st), 'Last row')
        read_key(api, st, FIRST+2)
        require(api.fetch(st) == 100, 'Unexpected row after boundary')
        api.ok(api.close(st, 0), 'Close exhausted reader')
        if finish != 'auto':
            # A live cursor may have opened a new read transaction.
            api.ok(api.setdb(db, 102, P(1), 0), 'Restore autocommit')
        api.ok(api.execute(st), 'Reuse closed prepared reader')
        api.ok(api.fetch(st), 'First row after reuse')
        read_key(api, st, FIRST)
    return committed


def reuse(api, db, close, stage):
    with api.handle(3, db) as st:
        query = f"INSERT INTO ledger(tag) VALUES('{stage}') RETURNING id"
        count = f"SELECT count(*) FROM ledger WHERE tag='{stage}'"
        api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare RETURNING')
        api.ok(api.execute(st), 'Write once')
        if stage != 'open':
            api.ok(api.fetch(st), 'Returned key')
            if stage == 'exhausted':
                require(api.fetch(st) == 100, 'Unexpected second key')
        api.expect_state(st, api.execute(st), '24000')
        api.sql(db, count, 1)
        if api.direct:
            if stage == 'open':
                api.ok(api.fetch(st), 'Result survived rejected execution')
            if stage != 'exhausted':
                require(api.fetch(st) == 100, 'Unexpected extra row')
            api.ok(close(st), 'Close RETURNING')
        else:
            # unixODBC can leave the manager in the prepared state after
            # the driver's 24000. SQLFreeStmt(SQL_CLOSE) works in both states.
            api.ok(api.close(st, 0), 'Close RETURNING through manager')
        api.expect_state(st, close(st), '24000')
        api.ok(api.close(st, 0), 'Repeat SQLFreeStmt(SQL_CLOSE)')
        api.expect_state(st, api.fetch(st), 'HY010')
        api.ok(api.execute(st), 'Intentional second write')
        api.ok(api.fetch(st), 'Read second key')
        api.ok(close(st), 'Close second result')
        api.sql(db, count, 2)


def replace_sql(api, db, catalog):
    with api.handle(3, db) as st:
        stale = "INSERT INTO ledger(tag) VALUES('stale')"
        api.ok(api.prepare(st, api.inbuf(stale), -3), 'Prepare unused write')
        if catalog == 'columns':
            api.ok(api.columns(st, None, 0, None, 0, api.inbuf('parts'), -3, None, 0), 'SQLColumns')
        else:
            api.ok(api.typeinfo(st, 0), 'SQLGetTypeInfo')
        api.ok(api.fetch(st), 'Catalog row')
        api.ok(api.close(st, 0), 'Close catalog')
        api.expect_state(st, api.execute(st), 'HY010')
        api.sql(db, "SELECT count(*) FROM ledger WHERE tag='stale'", 0)
        api.ok(api.prepare(st, api.inbuf(QUERY), -3), 'New preparation')
        api.ok(api.execute(st), 'Execute replacement')
        api.ok(api.fetch(st), 'Fetch replacement')
        read_key(api, st, FIRST)


def retry(api, db, close):
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT ?'), -3), 'Prepare decimal')
        value = C.c_double(1000)
        api.ok(api.bindparam(st, 1, 1, 8, 3, 5, 2, C.byref(value), 8, None), 'Bind DECIMAL(5,2)')
        api.expect_state(st, api.execute(st), '22003')
        value.value = 1.25
        api.ok(api.execute(st), 'Retry corrected input without closing')
        api.ok(api.fetch(st), 'Read corrected input')
        api.read(st, 1, 8, (bytes(value), 8))
        api.ok(close(st), 'Close corrected result')
        api.ok(api.prepare(st, api.inbuf('SELECT id FROM parts WHERE id<0'), -3), 'Prepare empty result')
        api.ok(api.execute(st), 'Empty result')
        require(api.fetch(st) == 100, 'Expected empty result')
        api.expect_state(st, api.execute(st), '24000')
        api.ok(api.close(st, 0), 'Release empty result')
        api.ok(api.execute(st), 'Repeat after close')
        require(api.fetch(st) == 100, 'Expected second empty result')


def run(folder, note):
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
        close = lib.SQLCloseCursor
        close.argtypes, close.restype = [P], S
        for step, journal in product((0, 1), ('DELETE', 'WAL')):
            label = f'{route}-step{step}-{journal}'
            path = folder / (label + '.db')
            with closing(sqlite3.connect(path, isolation_level=None)) as setup:
                require(setup.execute('PRAGMA journal_mode=' + journal).fetchone() == (journal.lower(),), label)
                setup.executescript('CREATE TABLE parts(id INTEGER PRIMARY KEY,label TEXT);'
                                    'CREATE TABLE tally(n INTEGER); INSERT INTO tally VALUES(0);'
                                    'CREATE TABLE ledger(id INTEGER PRIMARY KEY,tag TEXT);')
                setup.executemany('INSERT INTO parts VALUES (?,?)', [(FIRST+i, 'abcdef') for i in range(3)])
            settings = f'Driver={{{DRIVER if WIN else dll}}};Database={path};StepAPI={step};NoCreat=1;Timeout=1000;'
            with api.opened(settings) as db, api.opened(settings) as peer:
                check_info(api, db)
                committed = 0
                try:
                    for kind, start, finish in product(range(4), ('manual', 'open', 'positioned'),
                                                       ('commit', 'rollback', 'auto')):
                        note('Testing', label, kind, start, finish)
                        committed = transaction(api, db, peer, kind, start, finish, committed)
                    require(committed == 24, 'Wrong committed total')
                finally:
                    api.end(2, db, 1)
                for stage in ('open', 'positioned', 'exhausted'):
                    note('Testing', label, 'RETURNING', stage)
                    reuse(api, db, close, stage)
                for catalog in ('columns', 'types'):
                    note('Testing', label, 'replace prepared write', catalog)
                    replace_sql(api, db, catalog)
                note('Testing', label, 'retry after overflow and empty result')
                retry(api, db, close)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as check:
                require(check.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
                require(check.execute('SELECT n FROM tally').fetchall() == [(24,)], 'Committed count')
                require(check.execute('SELECT tag,count(*) FROM ledger GROUP BY tag ORDER BY tag').fetchall()
                        == [('exhausted', 2), ('open', 2), ('positioned', 2)], 'Unexpected write')
            note('PASS cursor lifetime', label)
    note('PASS CURSOR LIFETIME 432 transactions 36 RETURNING 24 catalog replacements 12 retries')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('lifetime-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] != 'Testing':
                print(*args, flush=True)

        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL CURSOR LIFETIME')
            sys.exit(1)
