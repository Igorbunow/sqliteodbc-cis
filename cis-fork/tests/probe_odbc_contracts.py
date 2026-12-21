"""Collect ODBC evidence or enforce transaction and parameter contracts."""
import argparse
from contextlib import ExitStack, closing, nullcontext, redirect_stdout, redirect_stderr
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import struct
import sys
import traceback

from test_decimal_types import DecimalAPI
from test_windows_default_ctype import DRIVER, I, L, P, S, U, UL, require

ROOT = Path(__file__).resolve().parent
WINDOWS = sys.platform == 'win32'
ENV, DBC, STMT = 1, 2, 3
AUTOCOMMIT, TXN_CAPABLE = 102, 46
COMMIT, ROLLBACK = 0, 1


class ContractAPI(DecimalAPI):
    def __init__(self, lib, mode, direct):
        super().__init__(lib, mode, direct)

        def fn(name, *args):
            f = getattr(lib, name)
            f.argtypes, f.restype = args, S
            return f

        self.setdb = fn('SQLSetConnectAttr' + mode, P, I, P, I)
        self.getdb = fn('SQLGetConnectAttr' + mode, P, I, P, I, P)
        self.info = fn('SQLGetInfo' + mode, P, U, P, S, P)
        self.end = fn('SQLEndTran', S, P, S)
        self.transact = fn('SQLTransact', P, P, U)
        if direct:
            self.option = fn('SQLSetConnectOptionW', P, U, UL)

    def state(self, kind, handle):
        buf = C.create_string_buffer(6 * self.unit)
        rc = self.rec(kind, handle, 1, buf, C.byref(I()), C.create_string_buffer(1024), 512, C.byref(S()))
        return buf.raw.decode(self.encoding).rstrip('\0') if rc in (0, 1) else f'no-record({rc})'

    def manual_commit(self, dbc):
        rc = self.setdb(dbc, AUTOCOMMIT, P(0), 0)
        return rc, self.state(DBC, dbc) if rc else '-'

    def statement(self, dbc, text):
        with self.handle(STMT, dbc) as st:
            self.ok(self.exec(st, self.inbuf(text), -3), text)

    def capabilities(self, dbc, disabled):
        for code, typ, normal in ((TXN_CAPABLE, U, 2), (26, I, 8), (72, I, 8)):
            value, length = typ(-1), S()
            self.ok(self.info(dbc, code, C.byref(value), C.sizeof(value), C.byref(length)), f'Info {code}')
            require(value.value == (0 if disabled else normal) and length.value == C.sizeof(value),
                    f'Wrong transaction info {code}: {value.value}, size {length.value}')


def probe(api, path, driver, version, no_txn, scope, action, before=False, strict=False):
    # The observer never uses the driver's transaction or its cached row count.
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE sample(id INTEGER PRIMARY KEY)')
    uri = path.resolve().as_uri() + '?mode=ro'

    def rows():
        with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
            return db.execute('SELECT count(*) FROM sample').fetchone()[0]

    cs = f'DRIVER={{{driver}}};Database={path};NoCreat=1;NoTXN={no_txn};'
    with api.handle(ENV) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 'Set ODBC version')
        with api.handle(DBC, env) as dbc:
            if before:
                change = api.manual_commit(dbc)
                if strict:
                    require(change[0] == 0, f'Cannot request manual commit before connecting: {change}')
            rc = api.connect(dbc, None, api.inbuf(cs), -3, None, 0, None, 0)
            connect = rc, api.state(DBC, dbc) if rc else '-'
            if before and no_txn and rc == -1:
                print('Connection refused with preconfigured manual commit', connect)
                if strict:
                    require(connect[1] in (('HYC00',) if api.direct else ('HYC00', 'IM006')),
                            f'Unexpected connect failure {connect}')
                return 'connect-refused'
            api.ok(rc, 'Connect', (0, 1))
            try:
                cap, auto = U(999), I(999)
                api.ok(api.info(dbc, TXN_CAPABLE, C.byref(cap), 2, None), 'SQL_TXN_CAPABLE')
                if not before:
                    change = api.manual_commit(dbc)
                api.ok(api.getdb(dbc, AUTOCOMMIT, C.byref(auto), 4, None), 'Read autocommit')
                print('connect', connect, 'capability', cap.value, 'set-off', change, 'autocommit', auto.value)
                if strict:
                    api.capabilities(dbc, no_txn)
                    if no_txn:
                        if before:
                            # Some managers replay cached attributes after the driver connects.
                            require(not api.direct and connect in ((1, 'IM006'), (1, '01S02')),
                                    f'No warning for manual commit conflict {connect}')
                        else:
                            require(change == (-1, 'HYC00'), f'Unexpected manual mode result {change}')
                        require(auto.value == 1, 'NoTXN must remain in autocommit')
                if change[0] < 0 or auto.value != 0:
                    require(no_txn and auto.value == 1, 'Unexpected manual commit refusal')
                    return 'refused'
                with api.handle(STMT, dbc) as st:
                    api.ok(api.exec(st, api.inbuf('INSERT INTO sample VALUES(1)'), -3), 'Insert')
                pending = rows()
                idle = scope.endswith('-idle')
                idle_handle = api.handle(DBC, env) if idle else nullcontext()
                with idle_handle as unused:
                    kind, handle = (DBC, dbc) if scope == 'dbc' else (ENV, env)
                    rc = (api.transact(env, None, action) if scope.startswith('legacy')
                          else api.end(kind, handle, action))
                    state = api.state(kind, handle) if rc else '-'
                    other = api.state(DBC, unused) if idle and rc else '-'
                    after = rows()
                    print('visible before completion', pending, 'rc', rc, 'state', state,
                          'idle state', other, 'visible after', after)
                if no_txn:
                    if rc < 0:
                        return 'completion-refused'
                    if pending or after != int(action == COMMIT):
                        return 'rollback-ineffective' if action == ROLLBACK else 'early-commit'
                    return 'manual'
                require(pending == 0 and after == int(action == COMMIT), 'Unexpected stored rows')
                if rc != 0:
                    require(idle, 'Control completion failed')
                    return 'idle-error'
                return 'ok'
            finally:
                api.ok(api.disconnect(dbc), 'Disconnect', (0, 1))


def direct_policy(api, folder, driver, version):
    """Retry a rejected open, reset a file session and reuse its DBC across policies."""
    path = folder / f'policy-{version}.db'
    settings = f'DRIVER={{{driver}}};Database={path};'
    state = 'S1C00' if version == 2 else 'HYC00'
    with api.handle(ENV) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 'Version')
        with api.handle(DBC, env) as dbc:
            def connect(disabled):
                cs = api.inbuf(settings + f'NoTXN={disabled};')
                return api.connect(dbc, None, cs, -3, None, 0, None, 0)

            api.ok(api.option(dbc, AUTOCOMMIT, 0), 'Pre-connect legacy option')
            rc = connect(1)
            if rc in (0, 1):
                api.ok(api.disconnect(dbc), 'Close unexpectedly accepted connection')
            require(rc == -1 and api.state(DBC, dbc) == state, 'Expected conflicting open')
            require(not path.exists(), 'Rejected open created a database')
            api.ok(api.option(dbc, AUTOCOMMIT, 1), 'Restore auto')
            api.ok(connect(1), 'Retry NoTXN')
            try:
                api.statement(dbc, 'CREATE TABLE sample(id INTEGER PRIMARY KEY)')
                for i in (1, 2):
                    api.capabilities(dbc, True)
                    require(api.option(dbc, AUTOCOMMIT, 0) == -1 and api.state(DBC, dbc) == state,
                            'Legacy option accepted manual commit')
                    require(api.setdb(dbc, 108, P(8), 0) == -1 and api.state(DBC, dbc) == state,
                            'Isolation option accepted with NoTXN')
                    isolation = I(-1)
                    api.ok(api.getdb(dbc, 108, C.byref(isolation), 4, None), 'Read isolation')
                    require(isolation.value == 0, 'Unexpected isolation level')
                    api.statement(dbc, f'INSERT INTO sample VALUES({i})')
                    api.statement(dbc, 'BEGIN')
                    api.statement(dbc, 'INSERT INTO sample VALUES(99)')
                    api.statement(dbc, 'ROLLBACK')
                    if i == 1:
                        api.ok(api.setdb(dbc, 116, P(1), 0), 'Direct pool reset')
            finally:
                api.ok(api.disconnect(dbc), 'Disconnect')
            api.ok(api.manual_commit(dbc)[0], 'Manual mode on reused DBC')
            api.ok(connect(0), 'Reconnect with transactions')
            try:
                api.capabilities(dbc, False)
                api.statement(dbc, 'INSERT INTO sample VALUES(3)')
                api.ok(api.end(DBC, dbc, ROLLBACK), 'Rollback after reconnect')
            finally:
                api.ok(api.disconnect(dbc), 'Disconnect')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('SELECT id FROM sample ORDER BY id').fetchall() == [(1,), (2,)],
                'Explicit SQL or reconnect rollback failed')
    print('PASS legacy options, explicit SQL, reconnect and reset', version)


def windows_dsn(api, path, dll):
    """Use SQLConnect to test the saved checkbox independently of connection strings."""
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn

    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE sample(id INTEGER PRIMARY KEY)')
    with user_dsn(reg, path, dll, 0, 0, 0) as name:
        print('Temporary User DSN', name)
        for disabled in (1, 0):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0, reg.KEY_SET_VALUE) as key:
                reg.SetValueEx(key, 'NoTXN', 0, reg.REG_SZ, str(disabled))
            with api.opened(name, login=True) as dbc:
                api.capabilities(dbc, disabled)
                change = api.manual_commit(dbc)
                if disabled:
                    require(change == (-1, 'HYC00'), f'DSN accepted manual commit: {change}')
                else:
                    api.ok(change[0], 'Manual commit with NoTXN cleared')
                api.statement(dbc, f'INSERT INTO sample VALUES({disabled})')
                if not disabled:
                    api.ok(api.end(DBC, dbc, ROLLBACK), 'Rollback with NoTXN cleared')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('SELECT id FROM sample').fetchall() == [(1,)], 'Wrong DSN result')
    print('PASS saved NoTXN on and off, SQLConnect, temporary DSN cleanup')


def environment_error(api, folder, driver, version):
    """A deferred constraint fails on the first DBC. The second must still commit."""
    paths = [folder / f'env-{version}-{i}.db' for i in range(3)]
    with api.handle(ENV) as env, ExitStack() as stack:
        api.ok(api.setenv(env, 200, P(version), 0), 'Version')
        handles = []
        for path in paths:
            dbc = stack.enter_context(api.handle(DBC, env))
            handles.append(dbc)
            cs = api.inbuf(f'DRIVER={{{driver}}};Database={path};FKSupport=1;')
            api.ok(api.connect(dbc, None, cs, -3, None, 0, None, 0), 'Environment DBC')
            if path == paths[-1]:
                api.ok(api.disconnect(dbc), 'Leave allocated after disconnect')
                continue
            stack.callback(api.disconnect, dbc)
            stack.callback(api.end, DBC, dbc, ROLLBACK)
            api.statement(dbc, 'CREATE TABLE parent(id INTEGER PRIMARY KEY)')
            api.statement(dbc, 'CREATE TABLE child(v REFERENCES parent(id) DEFERRABLE INITIALLY DEFERRED)')
            api.ok(api.manual_commit(dbc)[0], 'Manual mode')
        bad, good, idle = handles
        api.statement(bad, 'INSERT INTO child VALUES(7)')
        api.statement(good, 'INSERT INTO parent VALUES(7)')
        require(api.end(ENV, env, COMMIT) == -1, 'Deferred constraint failure lost')
        require(api.state(ENV, env) == 'HY000' and api.state(DBC, bad) == 'HY000', 'Missing diagnostics')
        require(api.state(DBC, idle) == 'no-record(100)', 'Unexpected disconnected DBC error')
        api.ok(api.end(ENV, env, ROLLBACK), 'Environment recovery')
        require(api.state(ENV, env) == 'no-record(100)', 'Stale environment error')
        for path, query, expected in ((paths[0], 'SELECT * FROM child', []),
                                      (paths[1], 'SELECT * FROM parent', [(7,)])):
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
                require(db.execute(query).fetchall() == expected, 'Wrong persisted rows')
    print('PASS environment failure, independent peer commit and recovery', version)


def parameters(api, dbc, label):
    differences = 0
    stamp = struct.pack('=hHHHHHI', 2024, 2, 29, 12, 34, 56, 123456789)
    midnight = struct.pack('=hHHHHHI', 2024, 2, 29, 0, 0, 0, 0)
    # Label, C type, SQL type, ColumnSize, DecimalDigits, bytes, expected SQLSTATE or value.
    # SELECT ? exposes the binding itself, without SQLite column affinity.
    cases = [
        ('invalid-type', 1, 42, 8, 0, b'abc', 'HY004'),
        ('short-text', 1, 12, 2, 0, b'abc', '22001'),
        ('short-wide', -8, -9, 2, 0, 'abc'.encode('utf-16le'), '22001'),
        ('invalid-date', 1, 91, 10, 0, b'not-a-date', '22018'),
        ('stamp-date', 93, 91, 10, 0, stamp, '22008'),
        ('stamp-time', 93, 92, 8, 0, stamp, '22008'),
        ('stamp-scale', 93, 93, 23, 3, stamp, '22008'),
        ('stamp-short', 93, 12, 16, 0, stamp, '22001'),
        ('midnight-date', 93, 91, 10, 0, midnight, '2024-02-29'),
        ('control-text', 1, 12, 3, 0, b'abc', 'abc'),
        ('control-stamp', 93, 93, 29, 9, stamp, '2024-02-29 12:34:56.123456789'),
    ]
    require(len(cases) == 11, 'Incomplete parameter matrix')
    for name, ctype, sqltype, width, scale, data, expected in cases:
        with api.handle(STMT, dbc) as st:
            api.ok(api.prepare(st, api.inbuf('SELECT ?'), -3), 'Prepare')
            value, length = C.create_string_buffer(data), L(len(data))
            rc = api.bindparam(st, 1, 1, ctype, sqltype, width, scale, value, len(value), C.byref(length))
            stage = 'bind'
            if rc == 0:
                stage = 'execute'
                rc = api.execute(st)
            actual = api.state(STMT, st) if rc else '-'
            if rc == 0:
                api.ok(api.fetch(st), 'Fetch parameter')
                buf, n = C.create_string_buffer(100), L()
                api.ok(api.getdata(st, 1, 1, buf, len(buf), C.byref(n)), 'Read result')
                actual = buf.value.decode('ascii')
            expected_rc = 0 if name.startswith('control-') or name == 'midnight-date' else -1
            matches = actual == expected and rc == expected_rc
            if name == 'invalid-type':
                matches = matches and stage == 'bind'
            elif expected_rc == -1:
                matches = matches and stage == 'execute'
            differences += not matches
            print('MATCH' if matches else 'DIFF', label, name, stage, rc, repr(actual), 'expected', repr(expected))
            if name in ('control-text', 'control-stamp'):
                require(actual == expected and rc == 0, 'Control failed')
    with api.handle(STMT, dbc) as st:
        api.ok(api.exec(st, api.inbuf('CREATE TABLE events(ts TIMESTAMP(9))'), -3), 'Create table')
        api.ok(api.exec(st, api.inbuf("INSERT INTO events VALUES('2024-02-29 12:34:56.123456789')"), -3), 'Insert')
        api.ok(api.exec(st, api.inbuf('SELECT ts,ts,ts FROM events'), -3), 'Query')
        api.ok(api.fetch(st), 'Fetch')
        for i, (ctype, expected) in enumerate(((91, '01S07'), (92, '01S07'), (93, '-')), 1):
            buf, n = C.create_string_buffer(16), L()
            rc = api.getdata(st, i, ctype, buf, len(buf), C.byref(n))
            actual = api.state(STMT, st) if rc else '-'
            matches = actual == expected and rc == (0 if ctype == 93 else 1)
            differences += not matches
            print('MATCH' if matches else 'DIFF', label, 'read', ctype, rc, actual, 'expected', expected)
            if ctype != 93:
                raw = stamp[:6] if ctype == 91 else stamp[6:12]
                require(n.value == 6 and buf.raw[:6] == raw, 'Projected date or time fields changed')
            else:
                require(n.value == 16 and rc == 0 and buf.raw == stamp, 'Timestamp control failed')

    return differences


def check_error(api, st, rc, expected):
    actual = api.state(STMT, st)
    require(rc == -1 and actual == expected, f'Expected {expected}, got {rc} {actual}')


def text_value(api, dbc, ctype, target, width, value, expected, transfer, narrow='utf-8', *, scale=0):
    """Check the actual SQLite bytes even when the input contains U+0000."""
    raw = value.encode('utf-16le' if ctype == -8 else narrow)
    length = L({'bytes': len(raw), 'nts': -3, 'unknown': -2, 'known': -100 - len(raw)}[transfer])
    buf = C.create_string_buffer(raw, len(raw) + 2)
    with api.handle(STMT, dbc) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT hex(?)'), -3), 'Prepare text')
        api.ok(api.bindparam(st, 1, 1, ctype, target, width, scale, buf, len(buf), C.byref(length)), 'Bind text')
        rc = api.execute(st)
        if transfer in ('known', 'unknown'):
            token = P()
            api.ok(rc, 'Start transfer', (99,))
            api.ok(api.paramdata(st, C.byref(token)), 'Request data', (99,))
            require(token.value == C.addressof(buf), 'Wrong text parameter token')
            cut = 2 if ctype == -8 else 1
            for chunk in (raw[:cut], raw[cut:]) if len(raw) > cut else (raw,):
                api.ok(api.putdata(st, chunk, len(chunk)), 'Send text')
            rc = api.paramdata(st, C.byref(token))
        if expected in ('22001', '22005', '22018', '22008'):
            check_error(api, st, rc, expected)
        else:
            api.ok(rc, 'Execute text')
            api.ok(api.fetch(st), 'Fetch text')
            payload = expected.encode().hex().upper().encode()
            api.read(st, 1, 1, (payload + b'\0', len(payload)))


def check_text(api, dbc, label):
    cases = [(12, 1, '', ''), (91, 10, '', '22018')]
    for target in (1, 12, -1, -8, -9, -10):
        for width, value, expected in ((1, 'Ё', 'Ё'), (1, '😀', '😀'), (1, '😀Z', '22001'),
                                       (2, 'e\u0301', 'e\u0301'), (1, 'e\u0301', '22001'),
                                       (0, '😀ab', '😀ab'), (6, '😀Ё', '😀Ё')):
            cases.append((target, width, value, expected))
    for value, expected in (
            (' 2000-02-29 ', '2000-02-29'), ("{d '2024-02-29'}", '2024-02-29'),
            ('2024-12-31T00:00:00', '2024-12-31'),
            ("{TS '2024-01-31 00:00:00.000'}", '2024-01-31'),
            ('2024-02-29 00:00:00.0000000001', '22008'), ('2024-02-29 12:30:00', '22008')):
        cases.append((91, 10, value, expected))
    for value in ('1900-02-29', '2024-04-31', '2024-00-01', '2024-10-00', '2024-02-2',
                  '2024-02-29x', '2024-02-29 24:00:00', '2024-02-29 00:00:00.',
                  '2024-02-29 00:60:00', '2024-02-29 00:00:60', "{ts '2024-02-29'}",
                  "{d '2024-02-29 00:00:00'}", "{d '2024-02-29}", '     '):
        cases.append((91, 10, value, '22018'))
    total = 0
    for ctype in (1, -8):
        for transfer in ('bytes', 'nts', 'unknown', 'known'):
            extra = [(12, 2, 'a\0b', 'a' if transfer == 'nts' else '22001'),
                     (12, 3, 'a\0b', 'a' if transfer == 'nts' else 'a\0b'),
                     (91, 10, '2024-02-29\0x', '2024-02-29' if transfer == 'nts' else '22018')]
            for case in cases + extra:
                try:
                    text_value(api, dbc, ctype, *case, transfer)
                except Exception as exc:
                    raise AssertionError(f'{label} C type {ctype}, {transfer}, {case!r}') from exc
                total += 1
    print('PASS Unicode widths, dates, NTS, embedded NUL and deferred data', label, total)
    return total


def windows_code_page(api, driver, version, label):
    kernel = C.WinDLL('kernel32')
    if (kernel.GetACP() != 1251 or kernel.GetThreadLocale() & 0xffff != 0x0419
            or not kernel.AreFileApisANSI()):
        print('SKIP CP1251 extension, requires Russian ANSI locale', label)
        return
    with api.opened(f'DRIVER={{{driver}}};Database=:memory:;OEMCP=1;', version) as dbc:
        for transfer in ('bytes', 'nts', 'unknown', 'known'):
            text_value(api, dbc, 1, 12, 1, 'Ё', 'Ё', transfer, 'cp1251')
            text_value(api, dbc, 1, 12, 1, 'ЁЯ', '22001', transfer, 'cp1251')
    print('PASS CP1251 widths', label, 8)


def parameter_writes(api, path, driver, version, label):
    """Observe failures and retries from a separate read-only SQLite connection."""
    with api.opened(f'DRIVER={{{driver}}};Database={path};OEMCP=0;', version) as dbc:
        api.statement(dbc, 'CREATE TABLE sample(v TEXT)')
        with api.handle(STMT, dbc) as st:
            api.ok(api.prepare(st, api.inbuf('INSERT INTO sample VALUES(?)'), -3), 'Prepare insert')
            data, length = C.create_string_buffer(b'abc'), L(3)
            api.ok(api.bindparam(st, 1, 1, 1, 12, 2, 0, data, 4, C.byref(length)), 'Initial binding')
            bad = C.create_string_buffer(b'xyz')
            rc = api.bindparam(st, 1, 1, 1, 42, 3, 0, bad, 4, C.byref(length))
            check_error(api, st, rc, 'S1004' if version == 2 else 'HY004')
            check_error(api, st, api.execute(st), '22001')
            length.value = 2
            api.ok(api.execute(st), 'Retry with original binding')
            length.value = -1
            api.ok(api.execute(st), 'NULL parameter')
        if version != 2:
            with api.handle(STMT, dbc) as st:
                api.ok(api.prepare(st, api.inbuf('INSERT INTO sample VALUES(?)'), -3), 'Prepare date array')
                data = C.create_string_buffer(b'2024-02-292023-02-292024-03-01')
                sizes, states, done = (L * 3)(10, 10, 10), (U * 3)(), UL()
                ops = (U * 3)()
                for attr, arg in ((22, P(3)), (19, ops), (20, states), (21, C.byref(done))):
                    api.ok(api.setattr(st, attr, arg, 0), f'Set {attr}')
                api.ok(api.bindparam(st, 1, 1, 1, 91, 10, 0, data, 10, sizes), 'Bind date array')
                check_error(api, st, api.execute(st), '22018')
                require(done.value == 2 and states[:] == [0, 5, 7], f'Array error {done.value} {states[:]}')
                ops[0] = ops[1] = 1
                api.ok(api.execute(st), 'Skip completed and invalid rows')
                require(done.value == 3 and states[:] == [7, 7, 0], f'Array retry {done.value} {states[:]}')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT v FROM sample ORDER BY rowid').fetchall()
        expected = [('ab',), (None,)]
        if version != 2:
            expected += [('2024-02-29',), ('2024-03-01',)]
        require(rows == expected, f'Unexpected parameter writes {rows!r}')
    print('PASS failed rebind, retry and stored rows', label, rows)


def deferred(api, dbc, label):
    text = C.create_string_buffer(16)
    api.ok(api.info(dbc, 111, text, len(text), None), 'SQL_NEED_LONG_DATA_LEN')
    flag = text.raw.decode(api.encoding).rstrip('\0')
    require(flag in ('Y', 'N'), 'Unexpected length flag')
    for ctype, sqltype in ((1, -1), (-2, -4), (-8, -10)):
        with api.handle(STMT, dbc) as st:
            api.ok(api.prepare(st, api.inbuf('SELECT length(?)'), -3), 'Prepare long')
            token, length, returned = I(1), L(-2), P()
            api.ok(api.bindparam(st, 1, 1, ctype, sqltype, 32768, 0, C.byref(token), 0, C.byref(length)), 'Long')
            rc = api.execute(st)
            if rc == -1 and flag == 'Y':
                print(label, 'Rejected unknown length', sqltype, api.state(STMT, st))
                continue
            api.ok(rc, 'Deferred', (99,))
            api.ok(api.paramdata(st, C.byref(returned)), 'Token', (99,))
            require(returned.value == C.addressof(token), 'Wrong deferred parameter token')
            for part in ('ab', 'cd'):
                raw = part.encode('utf-16le' if ctype == -8 else 'ascii')
                api.ok(api.putdata(st, raw, len(raw)), 'Chunk')
            api.ok(api.paramdata(st, C.byref(returned)), 'Deferred completion')
            api.ok(api.fetch(st), 'Deferred row')
            api.read(st, 1, 4, (bytes(I(4)), 4))
            print(label, 'SQL_NEED_LONG_DATA_LEN', flag, 'SQL type', sqltype, 'unknown length accepted')


def run(folder):
    parser = argparse.ArgumentParser(description=__doc__)
    suite = parser.add_mutually_exclusive_group()
    suite.add_argument('--transactions', action='store_true', help='Strict transaction checks only')
    suite.add_argument('--parameters', action='store_true', help='Strict transaction and parameter checks')
    if WINDOWS:
        from test_windows_trace import verified_driver
        parser.add_argument('--package', default=ROOT.name)
        args = parser.parse_args()
        dll = verified_driver(args.package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
        print('Windows build', sys.getwindowsversion().build)
    else:
        parser.add_argument('--library', type=Path, required=True)
        args = parser.parse_args()
        dll = args.library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    print('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    driver = DRIVER if WINDOWS else dll
    results = {}
    differences = 0
    strict = args.transactions or args.parameters
    text_checks = 0
    total = 0
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = ContractAPI(lib, mode, lib is direct)
        if strict and WINDOWS:
            windows_dsn(api, folder / f'dsn-{route}.db', dll)
        if strict and api.direct:
            for version in (2, 3, 380):
                direct_policy(api, folder, driver, version)
                if version != 2:
                    environment_error(api, folder, driver, version)
                elif args.parameters:
                    parameter_writes(api, folder / 'inputs-2.db', driver, version, 'directW-2')
        for version in (3, 380):
            label = f'{route}-{version}'
            print('Start', label)
            if not args.transactions:
                with api.opened(f'DRIVER={{{driver}}};Database=:memory:;OEMCP=0;', version) as dbc:
                    differences += parameters(api, dbc, label)
                    deferred(api, dbc, label)
                    if args.parameters:
                        text_checks += check_text(api, dbc, label)
                if args.parameters:
                    parameter_writes(api, folder / f'inputs-{label}.db', driver, version, label)
                    if WINDOWS:
                        windows_code_page(api, driver, version, label)
            for no_txn, scope, before in ((0, 'dbc', False), (0, 'env', False),
                                          (0, 'env-idle', False), (0, 'legacy-idle', False),
                                          (1, 'dbc', False), (1, 'dbc', True)):
                for action in (ROLLBACK, COMMIT):
                    total += 1
                    print('Case', total, route, version, 'NoTXN', no_txn, scope,
                          'before connect' if before else 'after connect',
                          'rollback' if action else 'commit')
                    result = probe(api, folder / f'case-{total}.db', driver,
                                   version, no_txn, scope, action, before, strict)
                    print('Observed', result)
                    results[result] = results.get(result, 0) + 1
    require(total == 72, 'Incomplete probe')
    if strict:
        require(results.get('ok') == 48 and results.get('refused', 0) +
                results.get('connect-refused', 0) == 24, f'Unexpected outcomes {results}')
        if args.parameters:
            require(not differences, f'{differences} conversion differences in 84 cases')
            require(text_checks == 3216, f'Incomplete input coverage {text_checks}')
            return f'PASS 84 conversions, {text_checks} text inputs, 7 write checks, 72 transactions'
        return f'PASS transaction policy 72 checks {results}'
    return (f'COLLECTED {total} transaction checks {results}, '
            f'{differences} conversion differences in 84 cases')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    path = folder / 'contracts.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as log:
        with redirect_stdout(log), redirect_stderr(log):
            try:
                summary = run(folder)
            except Exception:
                traceback.print_exc()
                summary = 'FAIL ODBC contract probe'
            print(summary)
    print(summary)
    sys.exit(int(summary.startswith('FAIL')))
