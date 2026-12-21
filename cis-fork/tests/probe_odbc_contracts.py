"""Collect ODBC transaction and conversion evidence, not a release pass/fail gate."""
import argparse
from contextlib import closing, nullcontext, redirect_stdout, redirect_stderr
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import struct
import sys
import traceback

from test_decimal_types import DecimalAPI
from test_windows_default_ctype import DRIVER, I, L, P, S, U, require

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

    def state(self, kind, handle):
        buf = C.create_string_buffer(6 * self.unit)
        rc = self.rec(kind, handle, 1, buf, C.byref(I()), C.create_string_buffer(1024), 512, C.byref(S()))
        return buf.raw.decode(self.encoding).rstrip('\0') if rc in (0, 1) else f'no-record({rc})'

    def manual_commit(self, dbc):
        rc = self.setdb(dbc, AUTOCOMMIT, P(0), 0)
        return rc, self.state(DBC, dbc) if rc else '-'


def probe(api, path, driver, version, no_txn, scope, action, before=False):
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
            rc = api.connect(dbc, None, api.inbuf(cs), -3, None, 0, None, 0)
            connect = rc, api.state(DBC, dbc) if rc else '-'
            if before and no_txn and rc == -1:
                print('Connection refused with preconfigured manual commit', connect)
                return 'connect-refused'
            api.ok(rc, 'Connect', (0, 1))
            try:
                cap, auto = U(999), I(999)
                api.ok(api.info(dbc, TXN_CAPABLE, C.byref(cap), 2, None), 'SQL_TXN_CAPABLE')
                if not before:
                    change = api.manual_commit(dbc)
                api.ok(api.getdb(dbc, AUTOCOMMIT, C.byref(auto), 4, None), 'Read autocommit')
                print('connect', connect, 'capability', cap.value, 'set-off', change, 'autocommit', auto.value)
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
    if WINDOWS:
        from test_windows_trace import verified_driver
        parser.add_argument('--package', required=True)
        dll = verified_driver(parser.parse_args().package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
        print('Windows build', sys.getwindowsversion().build)
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    print('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    driver = DRIVER if WINDOWS else dll
    results = {}
    differences = 0
    total = 0
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = ContractAPI(lib, mode, lib is direct)
        for version in (3, 380):
            label = f'{route}-{version}'
            print('Start', label)
            with api.opened(f'DRIVER={{{driver}}};Database=:memory:;', version) as dbc:
                differences += parameters(api, dbc, label)
                deferred(api, dbc, label)
            for no_txn, scope, before in ((0, 'dbc', False), (0, 'env', False),
                                          (0, 'env-idle', False), (0, 'legacy-idle', False),
                                          (1, 'dbc', False), (1, 'dbc', True)):
                for action in (ROLLBACK, COMMIT):
                    total += 1
                    print('Case', total, route, version, 'NoTXN', no_txn, scope,
                          'before connect' if before else 'after connect',
                          'rollback' if action else 'commit')
                    result = probe(api, folder / f'case-{total}.db', driver,
                                   version, no_txn, scope, action, before)
                    print('Observed', result)
                    results[result] = results.get(result, 0) + 1
    require(total == 72, 'Incomplete probe')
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
