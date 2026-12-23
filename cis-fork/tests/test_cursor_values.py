"""Exercise optimistic cursor writes with two connections to disposable files."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_decimal_types import DecimalAPI
from test_windows_default_ctype import DRIVER, P, S, U, I, L, UL, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'


class CursorAPI(DecimalAPI):
    def __init__(self, lib, mode, direct):
        super().__init__(lib, mode, direct)

        def fn(name, *args):
            f = getattr(lib, name)
            f.argtypes, f.restype = args, S
            return f

        self.pos = fn('SQLSetPos', P, UL, U, U)
        self.bulk = fn('SQLBulkOperations', P, S)
        self.count = fn('SQLRowCount', P, P)
        self.name = fn('SQLSetCursorName' + mode, P, P, S)
        self.info = fn('SQLGetInfo' + mode, P, U, P, S, P)
        self.setdb = fn('SQLSetConnectAttr' + mode, P, I, P, I)
        self.end = fn('SQLEndTran', S, P, S)
        self.diag = fn('SQLGetDiagField' + mode, S, P, S, S, P, S, P)
        if direct:
            self.legacy = fn('SQLSetStmtOptionW', P, U, UL)
            self.scroll_options = fn('SQLSetScrollOptions', P, U, L, U)
            self.getdb = fn('SQLGetConnectAttrW', P, I, P, I, P)

    def sql(self, db, text, expected=None):
        with self.handle(3, db) as st:
            self.ok(self.exec(st, self.inbuf(text), -3), text)
            if expected is not None:
                self.ok(self.fetch(st), 'Verify ' + text)
                self.read(st, 1, 4, (bytes(I(expected)), 4))

    def attr(self, st, code):
        out = UL()
        self.ok(self.stmtattr(st, code, C.byref(out), C.sizeof(out), None), 'Get statement option')
        return out.value

    def expect_state(self, handle, rc, expected, kind=3):
        state = C.create_string_buffer(6 * self.unit)
        self.ok(self.rec(kind, handle, 1, state, C.byref(I()), C.create_string_buffer(1024), 512, C.byref(S())),
                f'Read {expected} diagnostic rc={rc}')
        code = state.raw.decode(self.encoding).rstrip('\0')
        require(rc == (1 if expected.startswith('01') else -1) and code == expected,
                f'Expected {expected}, got rc={rc}, SQLSTATE {code}')

    def conflict(self, st, rc, row=None, changed=0):
        self.expect_state(st, rc, '01001')
        if row is not None:
            number = L(-1)
            self.ok(self.diag(3, st, 1, -1248, C.byref(number), 0, None), 'Diagnostic row')
            require(number.value == row, f'Diagnostic row {number.value} expected {row}')
        self.affected(st, changed)

    def affected(self, st, expected, header=None):
        if header is None:
            header = expected
        for _ in range(2):
            field = L(-99)
            self.ok(self.diag(3, st, 0, 3, C.byref(field), 0, None), 'SQL_DIAG_ROW_COUNT')
            require(field.value == header, f'Diagnostic count {field.value} expected {header}')
        count = L(-99)
        self.ok(self.count(st, C.byref(count)), 'SQLRowCount')
        require(count.value == expected, f'Changed {count.value} expected {expected}')
        if self.direct:
            self.ok(self.diag(3, st, 0, 3, C.byref(field), 0, None), 'Reset diagnostic count')
            require(field.value == 0, f'Stale diagnostic count {field.value}')


@contextmanager
def cursor(api, db, kind, query, bulk=False, rows=1, named=False, inherited=False):
    with api.handle(3, db) as st:
        api.ok(api.setattr(st, 6, P(kind), 0), 'Cursor type')
        if not inherited:
            api.ok(api.setattr(st, 7, P(4), 0), 'SQL_CONCUR_VALUES')
        if named:
            api.ok(api.name(st, api.inbuf('PartsCursor'), -3), 'Cursor name')
        if rows > 1:
            api.ok(api.setattr(st, 27, P(rows), 0), 'Array size')
        status = (U * rows)()
        values, lengths = (I * rows)(), (L * rows)()
        keys, sizes = (C.c_int64 * rows)(), (L * rows)()
        api.ok(api.setattr(st, 25, status, 0), 'Row status')
        if bulk:
            api.ok(api.setattr(st, 12, P(2), 0), 'Variable bookmarks')
            api.ok(api.bind(st, 0, -2, keys, 8, sizes), 'Bind bookmarks')
        api.ok(api.bind(st, 1, 4, values, 4, lengths), 'Bind value')
        api.ok(api.exec(st, api.inbuf(query), -3), query)
        require(api.attr(st, 6) == kind and api.attr(st, 7) == 4, 'Unexpected fallback')
        api.ok(api.fetch(st), 'Initial fetch')
        require(values[:] == [10] * rows, f'Initial values {values[:]}')
        yield st, values, lengths, status, keys


QUERY = 'SELECT v,id,tag,data,amount,extra FROM parts ORDER BY id'


def restore(api, db):
    api.sql(db, "INSERT OR REPLACE INTO parts VALUES(1,10,'A',X'410042',1.0,NULL),"
                "(2,10,'B',X'',2.0,1),(3,10,'C',NULL,3.0,'')")


def exercise(api, db, peer, kind, route, note):
    for path in ('position', 'bookmark', 'current'):
        for op in (2, 3):
            restore(api, peer)
            note('Testing', route, kind, path, op)
            with cursor(api, db, kind, QUERY, path == 'bookmark', named=path == 'current') as bound:
                st, values, lengths, status, keys = bound
                api.sql(peer, 'UPDATE parts SET v=20 WHERE id=1')
                values[0] = 30
                if path == 'current':
                    sql = ('UPDATE parts SET v=30' if op == 2 else 'DELETE FROM parts')
                    with api.handle(3, db) as writer:
                        api.conflict(writer, api.exec(writer, api.inbuf(sql + ' WHERE CURRENT OF PartsCursor'), -3))
                else:
                    rc = api.pos(st, 1, op, 0) if path == 'position' else api.bulk(st, op + 3)
                    api.conflict(st, rc, 1)
                    require(status[0] == 5, f'Conflict row status {status[0]}')
                api.sql(peer, 'SELECT v FROM parts WHERE id=1', 20)
                if path == 'position':
                    api.ok(api.pos(st, 1, 1, 0), 'Refresh conflict')
                    require(values[0] == 20, 'Refresh missed peer value')
                    values[0] = 40
                    api.ok(api.pos(st, 1, op, 0), 'Retry after refresh')
                    api.sql(peer, 'SELECT count(*) FROM parts WHERE id=1 AND v=40', int(op == 2))
                    api.sql(peer, 'SELECT count(*) FROM parts WHERE id=1', int(op == 2))


def edges(api, db, peer, label, note):
    for kind in (1, 2, 3):
        for path in ('position', 'bookmark', 'current'):
            restore(api, peer)
            note('Testing', label, 'missing row', kind, path)
            with cursor(api, db, kind, QUERY, path == 'bookmark', named=path == 'current') as bound:
                st, values, _, status, _ = bound
                api.sql(peer, 'DELETE FROM parts WHERE id=1')
                if path == 'current':
                    with api.handle(3, db) as writer:
                        sql = 'DELETE FROM parts WHERE CURRENT OF PartsCursor'
                        api.conflict(writer, api.exec(writer, api.inbuf(sql), -3))
                else:
                    rc = api.pos(st, 1, 3, 0) if path == 'position' else api.bulk(st, 6)
                    api.conflict(st, rc, 1)
                    require(status[0] == 5, 'Missing row status')
                api.sql(peer, 'SELECT count(*) FROM parts', 2)
    note('PASS vanished rows', label)

    api.sql(peer, "INSERT INTO paired VALUES('A',1,10),('A',2,10)")
    with cursor(api, db, 3, 'SELECT v,k,n FROM paired ORDER BY k,n') as (st, values, *_):
        api.sql(peer, "UPDATE paired SET k='a' WHERE n=1")
        values[0] = 30
        api.conflict(st, api.pos(st, 1, 2, 0), 1)
        api.sql(peer, 'SELECT count(*) FROM paired WHERE v=10', 2)
    note('PASS exact composite key', label)

    for initial, change in [(None, "tag='a'"), ('tag=char(65,0,66)', 'tag=char(65,0,67)'),
                            (None, "data=X'410043'"), (None, 'amount=1.0000000000000002'),
                            (None, 'extra=0'), ('extra=1', 'extra=1.0')]:
        restore(api, peer)
        note('Testing', label, initial, change)
        if initial:
            api.sql(peer, f'UPDATE parts SET {initial} WHERE id=1')
        with cursor(api, db, 3, QUERY) as (st, values, _, status, _):
            api.sql(peer, f'UPDATE parts SET {change} WHERE id=1')
            values[0] = 30
            api.conflict(st, api.pos(st, 1, 2, 0), 1)
            require(status[0] == 5, 'Unbound column conflict status')
            api.sql(peer, 'SELECT v FROM parts WHERE id=1', 10)

    restore(api, peer)
    note('Testing', label, 'mixed bookmark batch')
    with cursor(api, db, 3, QUERY, True, 3) as (st, values, _, status, keys):
        api.sql(peer, "UPDATE parts SET tag='a' WHERE id=1")
        keys[:] = (3, 1, 2)
        values[:] = (31, 32, 33)
        api.ok(api.setdb(db, 102, None, 0), 'Manual transaction')
        try:
            api.conflict(st, api.bulk(st, 5), 2, 1)
            require(status[:] == [2, 5, 3], f'Partial batch {status[:]}')
            api.sql(db, 'SELECT v FROM parts WHERE id=3', 31)
            api.sql(db, 'SELECT count(*) FROM parts WHERE v=10', 2)
            api.sql(peer, 'SELECT count(*) FROM parts WHERE v=10', 3)
        finally:
            api.ok(api.end(2, db, 1), 'Rollback')
            api.ok(api.setdb(db, 102, P(1), 0), 'Restore autocommit')
        api.sql(peer, 'SELECT count(*) FROM parts WHERE v=10', 3)

    restore(api, peer)
    note('Testing', label, 'prepared positioned write')
    api.sql(peer, 'UPDATE parts SET tag=char(65,0,66) WHERE id=1')
    with cursor(api, db, 3, QUERY, named=True) as (st, *_), api.handle(3, db) as writer:
        sql = 'UPDATE parts SET v=? WHERE CURRENT OF PartsCursor'
        api.ok(api.prepare(writer, api.inbuf(sql), -3), 'Prepare current')
        v, n = I(32), L(4)
        api.ok(api.bindparam(writer, 1, 1, 4, 4, 10, 0, C.byref(v), 4, C.byref(n)), 'Input')
        api.sql(peer, 'UPDATE parts SET amount=0.25 WHERE id=1')
        api.conflict(writer, api.execute(writer))
        api.sql(peer, 'SELECT v FROM parts WHERE id=1', 10)
        api.ok(api.pos(st, 1, 1, 0), 'Refresh before prepared retry')
        v.value = 33
        api.ok(api.execute(writer), 'Prepared retry')
        api.affected(writer, 1)
        api.sql(peer, 'SELECT v FROM parts WHERE id=1', 33)

    restore(api, peer)
    note('Testing', label, 'deferred input')
    with cursor(api, db, 3, QUERY) as (st, values, lengths, status, _):
        lengths[0] = -2
        require(api.pos(st, 1, 2, 0) == 99, 'Request column data')
        token = P()
        require(api.paramdata(st, C.byref(token)) == 99 and token.value == C.addressof(values),
                'Deferred token')
        api.sql(peer, 'UPDATE parts SET v=20 WHERE id=1')
        api.ok(api.putdata(st, C.byref(I(34)), 4), 'Supply value')
        api.conflict(st, api.paramdata(st, C.byref(token)), 1)
        api.sql(peer, 'SELECT v FROM parts WHERE id=1', 20)
    note('PASS unbound values, batch rollback, prepared and deferred writes', label)


def row_counts(api, db, peer, label, note):
    for bulk in (False, True):
        for op in (2, 3, 4):
            note('Testing', label, 'affected rows', bulk, op)
            api.sql(peer, 'DELETE FROM parts')
            restore(api, peer)
            with cursor(api, db, 3, QUERY, bulk, 2) as (st, values, *_):
                values[:] = (41, 42)
                rc = api.bulk(st, {2: 5, 3: 6, 4: 4}[op]) if bulk else api.pos(st, 0, op, 0)
                api.ok(rc, 'Two-row write')
                api.affected(st, 2)
                api.sql(peer, 'SELECT count(*) FROM parts', {2: 3, 3: 1, 4: 5}[op])
                api.sql(peer, 'SELECT count(*) FROM parts WHERE v IN (41,42)', 0 if op == 3 else 2)
                if op == 2:
                    api.ok(api.fetchscroll(st, 2, 0), 'Fetch after write')
                    api.affected(st, 2, header=0)
    with api.handle(3, db) as st:
        for sql, count in (('DELETE FROM parts', 5), ('DELETE FROM parts', 0),
                           ('INSERT INTO parts(id,v) VALUES(1,10),(2,10)', 2),
                           ('UPDATE parts SET v=11 WHERE id=1', 1)):
            rc = api.exec(st, api.inbuf(sql), -3)
            require(rc == (0 if count else 100), f'DML {sql} returned {rc}')
            api.affected(st, count)
    restore(api, peer)
    note('PASS cursor and DML row counts', label)


def check_mode(api, db, expected):
    with api.handle(3, db) as st:
        actual = api.attr(st, 7)
        require(actual == expected, f'Concurrency {actual} expected {expected}')


def policy(api, settings, peer, label, note):
    note('Testing', label, 'defaults')
    restore(api, peer)
    with api.opened(settings + 'CheckCursorValues=1;') as db:
        require('CheckCursorValues=1' in api.completed.split(';'), 'Missing completed option')
        check_mode(api, db, 4)
        with cursor(api, db, 3, QUERY, inherited=True) as (st, values, *_):
            api.sql(peer, 'UPDATE parts SET v=20 WHERE id=1')
            values[0] = 30
            api.conflict(st, api.pos(st, 1, 2, 0), 1)
            api.sql(peer, 'SELECT v FROM parts WHERE id=1', 20)
        with api.handle(3, db) as st:
            for mode in (1, 4):
                api.ok(api.setattr(st, 7, P(mode), 0), 'Override cursor mode')
                require(api.attr(st, 7) == mode, 'Statement override')
        check_mode(api, db, 4)
        if api.direct:
            for key, expected in ((43, 9), (78, 1), (83, 0), (10001, 0),
                                  (145, 0x18f9), (147, 0x1881), (151, 0x18e9), (168, 0x1889)):
                mask = I()
                api.ok(api.info(db, key, C.byref(mask), 4, None), f'Capability {key}')
                require(mask.value == expected, f'Capability {key} mask {mask.value}')
            api.ok(api.setdb(db, -2, P(1), 0), 'Connection snapshot')
            check_mode(api, db, 1)
            api.ok(api.setdb(db, 116, P(1), 0), 'Pool reset')
            check_mode(api, db, 4)
    with api.opened(settings + 'CheckCursorValues=0;') as db:
        require('CheckCursorValues=0' in api.completed.split(';'), 'Missing explicit off')
        check_mode(api, db, 2)
    restore(api, peer)
    with api.opened(settings + 'CheckCursorValues=1;ReadOnly=1;') as db:
        with cursor(api, db, 3, QUERY, inherited=True) as (st, values, *_):
            values[0] = 40
            require(api.pos(st, 1, 2, 0) == -1, 'Read-only write accepted')
            api.sql(peer, 'SELECT v FROM parts WHERE id=1', 10)
    note('PASS concurrency defaults, explicit overrides and read-only', label)


def attributes(api, st, expected):
    actual = tuple(api.attr(st, key) for key in (6, 7, -2, -1))
    require(actual == expected, f'Cursor type, concurrency, sensitivity, scroll {actual} vs {expected}')


def snapshot(api, db, peer, kind):
    restore(api, peer)
    with api.handle(3, db) as st:
        api.ok(api.setattr(st, 6, P(kind), 0), 'Initial cursor type')
        api.ok(api.setattr(st, -2, P(1), 0), 'Request SQL_INSENSITIVE')
        attributes(api, st, (3, 1, 1, 1))
        api.ok(api.setattr(st, 12, P(2), 0), 'Variable bookmarks')
        api.ok(api.name(st, api.inbuf('ProtectedCursor'), -3), 'Cursor name')
        key, size, v, n = C.c_int64(), L(), I(), L()
        api.ok(api.bind(st, 0, -2, C.byref(key), 8, C.byref(size)), 'Bind key')
        api.ok(api.bind(st, 1, 4, C.byref(v), 4, C.byref(n)), 'Bind value')
        api.ok(api.exec(st, api.inbuf(QUERY), -3), 'Open snapshot')
        attributes(api, st, (3, 1, 1, 1))
        writable = L(-1)
        api.ok(api.attr3(st, 1, 10, None, 0, None, C.byref(writable)), 'Column updatability')
        require(writable.value == 0, 'Snapshot column claims to be updatable')
        api.ok(api.fetch(st), 'Fetch snapshot')
        require(v.value == 10 and key.value == 1, 'Initial snapshot')
        api.sql(peer, 'UPDATE parts SET v=20 WHERE id=1')
        api.ok(api.pos(st, 1, 1, 0), 'Refresh snapshot')
        require(v.value == 10, 'Snapshot changed on SQL_REFRESH')
        require(api.setattr(st, 7, P(4), 0) == -1, 'Changed open snapshot')
        attributes(api, st, (3, 1, 1, 1))
        v.value = 30
        for op in (2, 3, 4):
            require(api.pos(st, 1, op, 0) == -1, f'Allowed snapshot position {op}')
        for op in (4, 5, 6):
            require(api.bulk(st, op) == -1, f'Allowed snapshot bookmark {op}')
        with api.handle(3, db) as writer:
            for sql in ('UPDATE parts SET v=30', 'DELETE FROM parts'):
                text = api.inbuf(sql + ' WHERE CURRENT OF ProtectedCursor')
                require(api.exec(writer, text, -3) == -1, 'Allowed positioned snapshot write')
        api.sql(peer, 'SELECT v FROM parts WHERE id=1', 20)
        api.sql(peer, 'SELECT count(*) FROM parts', 3)
        api.ok(api.close(st, 0), 'Close snapshot')
        api.ok(api.setattr(st, 7, P(4), 0), 'Explicitly enable optimistic writes')
        attributes(api, st, (3, 4, 0, 1))


def substitution(api, db, peer, requested):
    restore(api, peer)
    with api.handle(3, db) as st:
        api.ok(api.setattr(st, -2, P(1), 0), 'Start with a snapshot')
        api.expect_state(st, api.setattr(st, 7, P(requested), 0), '01S02')
        attributes(api, st, (3, 4, 0, 1))
        v, n = I(), L()
        api.ok(api.bind(st, 1, 4, C.byref(v), 4, C.byref(n)), 'Bind protected value')
        api.ok(api.exec(st, api.inbuf(QUERY), -3), 'Open optimistic cursor')
        api.ok(api.fetch(st), 'Fetch original')
        require(v.value == 10, 'Unexpected original')
        if api.direct:
            for lock in (1, 2):
                api.expect_state(st, api.pos(st, 1, 0, lock), 'HYC00')
        api.sql(peer, 'UPDATE parts SET v=20 WHERE id=1')
        v.value = 30
        api.conflict(st, api.pos(st, 1, 2, 0), 1)
        api.sql(peer, 'SELECT v FROM parts WHERE id=1', 20)
        api.ok(api.pos(st, 1, 1, 0), 'Refresh after conflict')
        require(v.value == 20, 'Still insensitive after mode change')
        v.value = 40
        api.ok(api.pos(st, 1, 2, 0), 'Retry')
        api.sql(peer, 'SELECT v FROM parts WHERE id=1', 40)


def direct_defaults(api, db, initial):
    with api.handle(3, db) as prior:
        for key, value, expected in ((-2, 1, (3, 1, 1, 1)), (7, 2, (3, 4, 0, 1)),
                                     (7, 3, (3, 4, 0, 1)), (7, 1, (3, 1, 1, 1)),
                                     (-2, 2, (2, 4, 2, 1)), (-2, 0, (3, 4, 0, 1))):
            rc = api.setdb(db, key, P(value), 0)
            if key == 7 and value in (2, 3):
                api.expect_state(db, rc, '01S02', 2)
            else:
                api.ok(rc, 'Connection cursor setting')
            for attr, want in zip((6, 7, -2, -1), expected):
                number = I(-1)
                api.ok(api.getdb(db, attr, C.byref(number), 4, None), 'Connection getter')
                require(number.value == want, f'Unexpected DBC {attr}={number.value}')
            with api.handle(3, db) as st:
                attributes(api, st, expected)
            attributes(api, prior, initial)
        for mode in (2, 3):
            api.expect_state(prior, api.legacy(prior, 7, mode), '01S02')
            require(api.attr(prior, 7) == 4, 'Legacy option fallback')
            api.expect_state(prior, api.scroll_options(prior, mode, -3, 1), '01S02')
            attributes(api, prior, (3, 4, 0, 1))
        api.expect_state(prior, api.setattr(prior, 7, P(99), 0), 'HY024')
        attributes(api, prior, (3, 4, 0, 1))
    api.ok(api.setdb(db, 116, P(1), 0), 'Reset connection policy')
    with api.handle(3, db) as st:
        attributes(api, st, initial)


def cursor_policy(api, settings, peer, label, note):
    for step in (0, 1):
        for enabled in (0, 1):
            note('Testing', label, 'policy', step, enabled)
            with api.opened(settings + f'StepAPI={step};CheckCursorValues={enabled};') as db:
                initial = (0 if step else 3, 4 if enabled else 2, 0, 1-step)
                with api.handle(3, db) as st:
                    attributes(api, st, initial)
                for kind in range(4):
                    snapshot(api, db, peer, kind)
                for requested in (2, 3):
                    substitution(api, db, peer, requested)
                if api.direct:
                    direct_defaults(api, db, initial)
            note('PASS snapshot and concurrency policy', label, step, enabled)
    restore(api, peer)


@contextmanager
def preview_dsn(dll, path, note):
    """Provide a named test profile with the UnicodeSearch policy enabled."""
    if WIN:
        import winreg
        from test_windows_odbc import ODBC_INI, user_dsn

        with user_dsn(winreg, path, dll, 0, 0, 0) as name:
            note('Temporary preview DSN', name)
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
                winreg.SetValueEx(key, 'UnicodeSearch', 0, winreg.REG_SZ, '1')
            yield name
    else:
        import os
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory(prefix='cis-profile-') as tmp:
            ini = Path(tmp) / '.odbc.ini'
            name = 'CIS_PREVIEW'
            ini.write_text(f'[{name}]\nDriver={dll}\nDatabase={path}\nNoCreat=1\nUnicodeSearch=1\n',
                           encoding='utf-8')
            with patch.dict(os.environ, HOME=tmp, ODBCSYSINI=tmp, ODBCINI=str(ini),
                            ODBCINSTINI='odbcinst.ini'):
                yield name


def dsn_checks(dm, dll, path, note, automatic):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import dialog

    api = CursorAPI(dm, 'W', False)
    with user_dsn(reg, path, dll, 0, 0, 1) as name:
        note('Temporary User DSN', name)
        with api.opened(f'DSN={name};') as db:
            check_mode(api, db, 2)
            replay = api.completed
        for enabled, step in (
            (1, '1/2. Advanced. Enable Check cursor values. Leave other settings unchanged. Click OK.'),
            (0, '2/2. Advanced. Verify Check cursor values is checked, then uncheck it. Click OK.'),
        ):
            if automatic:
                change = C.WinDLL('odbccp32').SQLConfigDataSource
                change.argtypes = [P, U, C.c_char_p, C.c_char_p]
                change.restype = I
                fields = f'DSN={name}\0CheckCursorValues={enabled}\0\0'.encode('ascii')
                require(change(None, 2, DRIVER.encode('ascii'), fields), 'Configure temporary DSN')
            else:
                dialog(name, step, True, 'Check cursor values')
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                saved = reg.QueryValueEx(key, 'CheckCursorValues')[0]
                require(saved == str(enabled), f'Saved CheckCursorValues={saved}')
            with api.opened(name, login=True) as db:
                check_mode(api, db, 4 if enabled else 2)
            with api.opened(replay) as db:
                check_mode(api, db, 4 if enabled else 2)
            with api.opened(f'DSN={name};CheckCursorValues={1-enabled};') as db:
                check_mode(api, db, 2 if enabled else 4)
            note('PASS saved CheckCursorValues, replay and override', enabled)
    note('PASS cursor values ConfigDSN and temporary DSN cleanup' if automatic else
         'PASS cursor values GUI and temporary DSN cleanup')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        parser.add_argument('--auto-dsn', action='store_true')
        args = parser.parse_args()
        dll = verified_driver(args.package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    total = 0
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for journal in ('DELETE', 'WAL'):
            label = f'{route}-{journal}'
            path = folder / (label + '.db')
            with closing(sqlite3.connect(path, isolation_level=None)) as setup:
                require(setup.execute('PRAGMA journal_mode=' + journal).fetchone()[0] == journal.lower(), journal)
                setup.execute('CREATE TABLE parts(id INTEGER PRIMARY KEY,v INTEGER,'
                              'tag TEXT COLLATE NOCASE,data BLOB,amount REAL,extra)')
                setup.execute('CREATE TABLE paired(k TEXT COLLATE NOCASE,n INTEGER,v INTEGER,'
                              'PRIMARY KEY(k,n)) WITHOUT ROWID')
            settings = f'Driver={{{DRIVER if WIN else dll}}};Database={path};NoCreat=1;Timeout=1000;'
            with api.opened(settings) as db, api.opened(settings) as peer:
                check_mode(api, db, 2)
                for kind in (1, 2, 3):
                    exercise(api, db, peer, kind, label, note)
                    total += 6
                edges(api, db, peer, label, note)
                row_counts(api, db, peer, label, note)
                policy(api, settings, peer, label, note)
                cursor_policy(api, settings, peer, label, note)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as verify:
                require(verify.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
            note('PASS cursor conflicts', label)
    require(total == 108, 'Incomplete matrix')
    if WIN:
        dsn_checks(dm, dll, path, note, args.auto_dsn)
    note('PASS CURSOR POLICY 96 snapshots 48 substitutions')
    note('PASS ROW COUNTS 36 cursor writes 24 DML')
    note('PASS CURSOR VALUES', total)


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('values-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL CURSOR VALUES')
            sys.exit(1)
