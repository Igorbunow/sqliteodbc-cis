"""Check cursor close, explicit discard and advance on the same SQL."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
from pathlib import Path
import sqlite3
import sys
import time
import traceback

from test_catalog_state import function, setup
from test_cursor_values import CursorAPI
from test_windows_default_ctype import DRIVER, I, L, P, S, U, UL, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
ACTIONS = ('close', 'free', 'more')


class CloseAPI(CursorAPI):
    def __init__(self, lib, mode, direct):
        super().__init__(lib, mode, direct)
        self.cursor_close = function(lib, 'SQLCloseCursor')
        self.more = function(lib, 'SQLMoreResults')
        self.cancel = function(lib, 'SQLCancel')
        self.extended = function(lib, 'SQLExtendedFetch', U, L, P, P)
        self.procedures = function(lib, 'SQLProcedures' + mode, *(P, S) * 3)

    def finish(self, st, action, advance=False):
        if action == 'close':
            self.ok(self.cursor_close(st), 'SQLCloseCursor')
        elif action == 'free':
            self.ok(self.close(st, 0), 'SQLFreeStmt(SQL_CLOSE)')
        else:
            rc = self.more(st)
            require(rc == (0 if advance else 100), f'SQLMoreResults returned {rc}')

    def no_cursor(self, st):
        self.expect_state(st, self.cursor_close(st), '24000')

    def closed(self, st):
        self.no_cursor(st)
        self.expect_state(st, self.fetch(st), 'HY010')
        if self.direct:
            self.expect_state(st, self.fetchscroll(st, 1, 0), 'HY010')
            require(self.more(st) == 100, 'Unexpected next result')
        self.ok(self.close(st, 0), 'Repeat SQL_CLOSE')

    def count_result(self, st, expected):
        self.no_cursor(st)
        if self.direct:
            self.expect_state(st, self.fetch(st), '24000')
            self.expect_state(st, self.fetchscroll(st, 1, 0), '24000')
        value = L(-42)
        self.ok(self.count(st, C.byref(value)), 'Retain row count after rejection')
        require(value.value == expected, f'Expected count {expected}, got {value.value}')

    def busy(self, st):
        self.expect_state(st, self.cursor_close(st), 'HY010')
        self.expect_state(st, self.close(st, 0), 'HY010')
        self.expect_state(st, self.more(st), 'HY010')


def states(api, db):
    with api.handle(3, db) as st:
        api.closed(st)
        for sql in ('SELECT 7', 'UPDATE parts SET label=label WHERE id=11'):
            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare only')
            api.closed(st)
            api.ok(api.execute(st), 'Execute after no-op SQL_CLOSE')
            if sql.startswith('SELECT'):
                api.finish(st, 'close')
            else:
                api.count_result(st, 1)
                api.finish(st, 'more')
            api.closed(st)
        api.query(st, 'CREATE TEMP TABLE tmp(n)')
        api.no_cursor(st)
        api.finish(st, 'free')
        require(api.exec(st, api.inbuf('DELETE FROM tmp'), -3) == 100, 'Zero-row delete')
        api.count_result(st, 0)
        api.finish(st, 'free')
        api.closed(st)
        api.query(st, 'INSERT INTO tmp VALUES(1)')
        api.count_result(st, 1)
        api.finish(st, 'more')
        api.closed(st)
        if api.direct:
            api.query(st, 'CREATE TEMP VIEW changes AS SELECT n FROM tmp')
            api.query(st, 'CREATE TEMP TRIGGER change_view INSTEAD OF INSERT ON changes '
                          'BEGIN INSERT INTO tmp VALUES(new.n); END')
            api.query(st, 'INSERT INTO changes VALUES(2)')
            api.count_result(st, -1)
            api.finish(st, 'free')
            api.closed(st)
            api.sql(db, 'SELECT sum(n) FROM tmp', 3)


def reader(api, db, stage, action):
    with api.handle(3, db) as st:
        if stage == 'catalog':
            api.ok(api.typeinfo(st, 4), 'Catalog')
        elif stage == 'catalog-empty':
            api.ok(api.procedures(st, None, 0, None, 0, api.inbuf('%'), -3), 'Empty catalog')
        elif stage == 'returning':
            api.query(st, 'UPDATE parts SET label=label WHERE id=11 RETURNING id')
            api.ok(api.fetch(st), 'Read RETURNING')
            api.read(st, 1, 4, (bytes(I(11)), 4))
        else:
            condition = 'WHERE 0' if stage == 'empty' else 'ORDER BY id'
            api.query(st, 'SELECT label FROM parts ' + condition)
        if stage == 'partial':
            api.ok(api.fetchscroll(st, 1, 0), 'Position')
            buf, length = C.create_string_buffer(4), L()
            api.expect_state(st, api.getdata(st, 1, 1, buf, 4, C.byref(length)), '01004')
            require((buf.value, length.value) == (b'abc', 6), 'Chunk before close')
        if stage == 'exhausted':
            for _ in range(2):
                api.ok(api.fetch(st), 'Fetch')
        if stage in ('empty', 'catalog-empty', 'exhausted'):
            require(api.fetch(st) == 100, 'Expected end of data')
        if stage == 'extended':
            api.ok(api.extended(st, 1, 0, C.byref(UL()), C.byref(U())), 'Extended fetch')
        api.finish(st, action)
        api.closed(st)
        api.query(st, "SELECT 'abcdef'")
        api.ok(api.fetch(st), 'Reuse')
        api.read(st, 1, 1, (b'abcdef\0', 6))


def bindings(api, db, action):
    with api.handle(3, db) as st:
        arg, column, length = I(), I(), L()
        api.ok(api.prepare(st, api.inbuf('SELECT ? UNION ALL SELECT 9'), -3), 'Prepare')
        api.ok(api.bindparam(st, 1, 1, 4, 4, 10, 0, C.byref(arg), 4, None), 'Bind input')
        api.ok(api.bind(st, 1, 4, C.byref(column), 4, C.byref(length)), 'Bind result')
        for value in (7, 42):
            arg.value = value
            api.ok(api.execute(st), 'Execute with retained bindings')
            api.ok(api.fetch(st), 'Bound fetch')
            require((column.value, length.value) == (arg.value, 4), 'Lost binding')
            api.finish(st, action)
        api.closed(st)


def batch(api, db, prepared, stage, action, expected):
    head = {
        'count': 'INSERT INTO ledger VALUES(11)',
        'zero': 'DELETE FROM ledger WHERE 0',
        'cursor': 'SELECT id FROM parts ORDER BY id',
        'empty': 'SELECT id FROM parts WHERE 0',
        'returning': 'INSERT INTO ledger VALUES(13) RETURNING n',
    }[stage]
    sql = head + '; INSERT INTO ledger VALUES(22)'
    with api.handle(3, db) as st:
        if prepared:
            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare batch')
            api.ok(api.execute(st), 'Execute batch')
        else:
            api.query(st, sql)
        if stage in ('count', 'zero'):
            if stage == 'count':
                expected.append(11)
            if action == 'close':
                api.count_result(st, int(stage == 'count'))
                api.sql(db, 'SELECT count(*) FROM ledger', len(expected))
                # Only advancing may run the pending command.
                api.finish(st, 'more', True)
            else:
                api.finish(st, action, True)
            advanced = action != 'free'
        else:
            if stage == 'empty':
                require(api.fetch(st) == 100, 'Empty batch cursor')
            else:
                api.ok(api.fetch(st), 'First batch row')
                if stage == 'returning':
                    expected.append(13)
            api.finish(st, action, True)
            advanced = action == 'more'
        if advanced:
            expected.append(22)
            api.count_result(st, 1)
            api.finish(st, 'more')
        else:
            require(api.more(st) == 100, 'Discarded batch resumed')
        api.closed(st)
        api.sql(db, 'SELECT count(*) FROM ledger', len(expected))
        if prepared:
            api.ok(api.execute(st), 'Intentional batch restart')
            api.finish(st, 'free')
            if stage in ('count', 'returning'):
                expected.append(11 if stage == 'count' else 13)
        api.sql(db, 'SELECT count(*) FROM ledger', len(expected))


def error_and_rollback(api, db, expected):
    with api.handle(3, db) as st:
        api.query(st, "SELECT 1; INSERT INTO parts VALUES(11,'duplicate'); INSERT INTO ledger VALUES(99)")
        api.expect_state(st, api.more(st), '23000')
        api.no_cursor(st)
        api.finish(st, 'free')
        api.query(st, 'SELECT 1')
        api.finish(st, 'close')
        api.sql(db, 'SELECT count(*) FROM ledger', len(expected))
        api.ok(api.setdb(db, 102, None, 0), 'Manual transaction')
        try:
            api.query(st, 'INSERT INTO ledger VALUES(41); INSERT INTO ledger VALUES(42)')
            api.count_result(st, 1)
            api.finish(st, 'more', True)
            api.finish(st, 'free')
            api.sql(db, 'SELECT count(*) FROM ledger', len(expected) + 2)
        finally:
            api.ok(api.end(2, db, 1), 'Rollback')
            api.ok(api.setdb(db, 102, P(1), 0), 'Autocommit')
        api.sql(db, 'SELECT count(*) FROM ledger', len(expected))


def fetch_error(api, db, first, batch_sql, action):
    sql = 'SELECT abs(-9223372036854775808)'
    if not first:
        sql = 'SELECT 1 UNION ALL ' + sql
    if batch_sql:
        sql += '; INSERT INTO ledger VALUES(99)'
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare failing stream')
        for _ in range(2):
            api.ok(api.execute(st), 'Open stream')
            if not first:
                api.ok(api.fetch(st), 'First row')
            api.expect_state(st, api.fetch(st), 'HY000')
            if api.direct:
                api.expect_state(st, api.execute(st), '24000')
            api.finish(st, action)
        api.closed(st)
        api.sql(db, 'SELECT count(*) FROM ledger WHERE n=99', 0)


def transfers(api, db, expected):
    with api.handle(3, db) as st:
        token, indicator = P(), L(-2)
        api.ok(api.prepare(st, api.inbuf('INSERT INTO ledger VALUES(?)'), -3), 'Prepare deferred')
        api.ok(api.bindparam(st, 1, 1, 1, 12, 8, 0, P(7), 0, C.byref(indicator)), 'Bind token')
        require(api.execute(st) == 99, 'Expected SQL_NEED_DATA')
        api.busy(st)
        require(api.paramdata(st, C.byref(token)) == 99 and token.value == 7, 'Lost parameter')
        api.ok(api.putdata(st, C.create_string_buffer(b'17'), 2), 'Send parameter')
        api.busy(st)
        api.ok(api.paramdata(st, C.byref(token)), 'Finish parameter')
        api.count_result(st, 1)
        expected.append(17)

    with api.handle(3, db) as st:
        api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
        api.query(st, 'SELECT id,label FROM parts ORDER BY id')
        api.ok(api.fetch(st), 'Read original')
        buf = C.create_string_buffer(16)
        api.ok(api.bind(st, 2, 1, buf, 16, C.byref(indicator)), 'Bind deferred column')
        for cancel in (True, False):
            require(api.pos(st, 1, 2, 0) == 99, 'Expected deferred update')
            api.busy(st)
            require(api.paramdata(st, C.byref(token)) == 99 and token.value == C.addressof(buf),
                    'Lost column token')
            api.ok(api.putdata(st, C.create_string_buffer(b'abc'), 3), 'First chunk')
            api.busy(st)
            if cancel:
                api.ok(api.cancel(st), 'Cancel update')
                api.finish(st, 'close')
                api.sql(db, "SELECT count(*) FROM parts WHERE id=11 AND label='abcdef'", 1)
                api.query(st, 'SELECT id,label FROM parts ORDER BY id')
                api.ok(api.fetch(st), 'Read after cancellation')
                indicator.value = -2
            else:
                api.ok(api.putdata(st, C.create_string_buffer(b'XYZ'), 3), 'Second chunk')
                api.ok(api.paramdata(st, C.byref(token)), 'Finish update')
                api.finish(st, 'close')
                api.sql(db, "SELECT count(*) FROM parts WHERE id=11 AND label='abcXYZ'", 1)


def arrays(api, db, expected):
    with api.handle(3, db) as st:
        mask = (U * 3)(0, 1, 0)
        first, second = (I * 3)(1, 2, 3), (I * 3)(10, 20, 30)
        api.ok(api.setattr(st, 19, mask, 0), 'Operation mask')
        api.ok(api.setattr(st, 22, P(3), 0), 'Array size')
        sql = 'INSERT INTO ledger VALUES(?); INSERT INTO ledger VALUES(?)'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare array batch')
        for i, buf in enumerate((first, second), 1):
            api.ok(api.bindparam(st, i, 1, 4, 4, 10, 0, buf, 4, None), 'Bind array')
        api.ok(api.execute(st), 'Start array')
        api.finish(st, 'more', True)
        first[2], mask[1], mask[2] = 99, 0, 1
        api.count_result(st, 1)
        api.finish(st, 'more', True)
        api.finish(st, 'free')
        expected.extend([1, 10, 3])
        api.closed(st)
        api.ok(api.execute(st), 'Restart with new mask')
        for _ in range(3):
            api.finish(st, 'more', True)
        api.count_result(st, 1)
        api.finish(st, 'more')
        expected.extend([1, 10, 2, 20])


def polling(api, db, expected):
    with api.handle(3, db) as st:
        api.ok(api.setattr(st, 4, P(1), 0), 'Enable polling')

        def complete(fn, *args):
            rc = fn(st, *args)
            # The standard unixODBC build fetches and advances inline.
            if not WIN and fn in (api.fetch, api.more) and rc == 0:
                return
            require(rc == 2, f'{fn.__name__} expected SQL_STILL_EXECUTING, got {rc}')
            api.expect_state(st, api.cursor_close(st), 'HY010')
            api.expect_state(st, api.close(st, 0), 'HY010')
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                time.sleep(.001)
                rc = fn(st, *args)
                if rc != 2:
                    api.ok(rc, 'Collect pending result')
                    return
            raise AssertionError('Polling timeout')

        complete(api.exec, api.inbuf('SELECT 1; INSERT INTO ledger VALUES(51); SELECT 2'), -3)
        complete(api.fetch)
        complete(api.more)
        api.no_cursor(st)
        complete(api.more)
        api.finish(st, 'close')
        expected.append(51)


def exercise(api, db, expected, note, label, step):
    note('Testing', label, 'unexecuted, prepared and row counts')
    states(api, db)
    stages = ['open', 'partial', 'empty', 'exhausted', 'catalog', 'catalog-empty', 'returning']
    if api.direct:
        stages.append('extended')
    for stage, action in product(stages, ACTIONS):
        note('Testing', label, 'reader', stage, action)
        reader(api, db, stage, action)
    for action in ACTIONS:
        note('Testing', label, 'bindings', action)
        bindings(api, db, action)
    for prepared, stage, action in product((False, True), ('count', 'zero', 'cursor', 'empty', 'returning'), ACTIONS):
        note('Testing', label, 'prepared' if prepared else 'direct', stage, action)
        batch(api, db, prepared, stage, action, expected)
    note('Testing', label, 'batch error and rollback')
    error_and_rollback(api, db, expected)
    if step:
        for first, batch_sql, action in product((True, False), (True, False), ACTIONS):
            note('Testing', label, 'fetch error', first, batch_sql, action)
            fetch_error(api, db, first, batch_sql, action)
    if api.direct:
        for fn in (transfers, arrays, polling):
            note('Testing', label, fn.__name__)
            fn(api, db, expected)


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
        api = CloseAPI(lib, mode, lib is direct)
        for step in (0, 1):
            label = f'{route}-step{step}'
            path = folder / (label + '.db')
            expected = []
            settings = f'Driver={{{DRIVER if WIN else dll}}};Database={path};StepAPI={step};MultiStatements=1;'
            with api.opened(settings) as db:
                setup(api, db)
                exercise(api, db, expected, note, label, step)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as check:
                require(check.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Database integrity')
                rows = [row[0] for row in check.execute('SELECT n FROM ledger ORDER BY rowid')]
                require(rows == expected, f'Unexpected write sequence {rows}, expected {expected}')
                parts = check.execute('SELECT id,label FROM parts ORDER BY id').fetchall()
                require(parts == [(11, 'abcXYZ' if api.direct else 'abcdef'), (22, 'second')], str(parts))
            note('PASS cursor close', label, 'verified writes', len(rows))
    note('PASS CURSOR CLOSE 132 readers 180 batches 18 binding checks 6 rollbacks 36 stream errors')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('close-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL CURSOR CLOSE')
            sys.exit(1)
