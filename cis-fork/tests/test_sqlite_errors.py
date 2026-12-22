"""Check SQLite constraint details, UTF-8 syntax offsets and statement reuse."""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_windows_diagnostics import (API, DRIVER, I, L, P, S, SQL_DIAG_MESSAGE_TEXT,
                                      SQL_ERROR, SQL_NO_DATA, SQL_SUCCESS, require)
from test_windows_trace import ROOT, verified_driver

WINDOWS = sys.platform == 'win32'
SYNTAX = "SELECT 'Ё', FROM t"
# Extended results from the independent SQLite 3.55.0 comparison in AUDIT-0.3.0.md.
CASES = (
    ('primary', "INSERT INTO t VALUES(1,'b',2,NULL)", 1555, 'UNIQUE constraint failed: t.id'),
    ('unique', "INSERT INTO t VALUES(2,'a',2,NULL)", 2067, 'UNIQUE constraint failed: t.u'),
    ('not-null', "INSERT INTO t VALUES(2,NULL,2,NULL)", 1299, 'NOT NULL constraint failed: t.u'),
    ('check', "INSERT INTO t VALUES(2,'b',0,NULL)", 275, 'CHECK constraint failed: x>0'),
    ('foreign', "INSERT INTO t VALUES(2,'b',1,8)", 787, 'FOREIGN KEY constraint failed'),
    ('datatype', "INSERT INTO t VALUES(2,'b','other',NULL)", 3091,
     'cannot store TEXT value in INT column t.x'),
    ('syntax', SYNTAX, 1, 'near "FROM": syntax error'),
)


def sql_buffer(api, sql):
    if api.mode == 'W':
        return api.text(sql)
    encoding = 'mbcs' if WINDOWS else 'utf-8'
    raw = sql.encode(encoding)
    require(raw.decode(encoding) == sql, f'Cannot represent test input in {encoding}')
    return C.create_string_buffer(raw)


def scalar(api, dbc, sql, expected):
    with api.handle(3, dbc) as st:
        api.ok(api.exec(st, sql_buffer(api, sql), -3), sql)
        api.ok(api.fetch(st), 'fetch')
        value, size = I(), L()
        api.ok(api.getdata(st, 1, 4, C.byref(value), C.sizeof(value), C.byref(size)), 'SQL_C_LONG')
        require(size.value == C.sizeof(value) and value.value == expected,
                f'{sql} returned {value.value} bytes={size.value}, expected {expected}')
        require(api.fetch(st) == SQL_NO_DATA, 'Unexpected extra row')


def check_database(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT * FROM t ORDER BY id').fetchall()
        require(rows == [(1, 'a', 1, None), (3, 'c', 3, None)], f'Persisted rows {rows}')
        require(db.execute('PRAGMA foreign_key_check').fetchall() == [], 'Broken foreign key')
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check failed')
        print('READBACK', path.name, rows, 'integrity ok')


def exercise(api, dbc, version, baseline):
    # Check the bytes that reached SQLite, including through the ANSI manager.
    scalar(api, dbc, "SELECT hex('Ё')='D081'", 1)
    scalar(api, dbc, 'PRAGMA foreign_keys', 1)
    differences = []
    with api.handle(3, dbc) as st:
        def execute(sql):
            api.ok(api.exec(st, sql_buffer(api, sql), -3), sql)

        execute('CREATE TABLE parent(id INTEGER PRIMARY KEY)')
        execute('CREATE TABLE t(id INTEGER PRIMARY KEY,u TEXT UNIQUE NOT NULL,'
                'x INT CHECK(x>0),ref INT REFERENCES parent) STRICT')
        execute("INSERT INTO t VALUES(1,'a',1,NULL)")
        for name, sql, extended, fragment in CASES:
            execute('BEGIN')
            api.label = f'{api.mode} ODBC{version} {name}'
            print('CASE', name, flush=True)
            require(api.exec(st, sql_buffer(api, sql), -3) == SQL_ERROR, 'Expected SQL_ERROR')
            full = api.rec(3, st)
            rc, state, native, message, length = full
            api.ok(rc, 'SQLGetDiagRec')
            print('RECORD', name, state, native, length, repr(message))
            require(api.number(3, st) == 1, 'Unexpected extra diagnostic')
            syntax = sql == SYNTAX
            expected_state = ('S1000' if version == 2 else 'HY000') if syntax else '23000'
            require((state, native) == (expected_state, extended & 255), 'SQLSTATE or native changed')
            if api.direct:
                # SQL_DIAG_ROW_NUMBER and SQL_DIAG_COLUMN_NUMBER identify bindings.
                for ident, value in ((-1248, L()), (-1247, I())):
                    api.ok(api.diagfield(3, st, 1, ident, C.byref(value), 0, None), 'location')
                    require(value.value == -1, f'Unexpected location {ident}={value.value}')
            # Keep collecting exact retries and rollback evidence on a short-buffer
            # failure. Every failed buffer check still fails this configuration.
            try:
                require(api.check_record(3, st, fragment) == full, 'Record changed')
            except AssertionError as exc:
                print('BUFFER FAILURE', name, str(exc))
                differences.append((name, str(exc)))
            require(api.rec(3, st, cap=length + 1) == full, 'Record retry changed')
            field = api.field(3, st, SQL_DIAG_MESSAGE_TEXT, cap=(length + 1) * api.unit)
            require(field == (SQL_SUCCESS, message, length * api.unit), f'Field retry {field!r}')
            expected = f'{fragment} ({native})'
            if not baseline:
                offset = sql.encode('utf-8').index(b'FROM') if syntax else None
                expected += (f' [SQL byte offset {offset}]' if syntax else
                             f' [SQLite extended code {extended}]')
            if message != expected:
                print('MISMATCH', name, 'expected', repr(expected))
                differences.append(name)
            execute("INSERT INTO t VALUES(2,'b',2,NULL)")
            require(api.number(3, st) == 0 and api.rec(3, st)[0] == SQL_NO_DATA,
                    'Stale diagnostic after retry')
            scalar(api, dbc, "SELECT count(*) FROM t WHERE id=2 AND u='b' AND x=2", 1)
            execute('ROLLBACK')
            scalar(api, dbc, 'SELECT count(*) FROM t', 1)
        execute("INSERT INTO t VALUES(3,'c',3,NULL)")
    return differences


def group(api, driver, version, step, path, baseline):
    cs = f'DRIVER={{{driver}}};Database={path};OEMCP=0;StepAPI={step};FKSupport=1;'
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 'ODBC version')
        with api.handle(2, env) as dbc:
            out, size = C.create_string_buffer(4096 * api.unit), S()
            api.ok(api.connect(dbc, None, sql_buffer(api, cs), -3, out, 4096, C.byref(size), 0), 'connect')
            try:
                require(f'StepAPI={step}' in api.decode(out.raw).split(';'), 'StepAPI readback')
                if not api.direct and version == 3 and not step:
                    buf, n = C.create_string_buffer(128), S()
                    api.ok(api.info(dbc, 171, buf, len(buf), C.byref(n)), 'SQL_DM_VER')
                    print('SQL_DM_VER', api.decode(buf.raw))
                differences = exercise(api, dbc, version, baseline)
            finally:
                api.ok(api.disconnect(dbc), 'disconnect')
    check_database(path)
    require(not differences, f'Diagnostic mismatches: {differences}')


def run(args, folder):
    require(C.sizeof(P) == 8, 'Use 64-bit Python')
    if WINDOWS:
        print('Windows build', sys.getwindowsversion().build, 'ACP', C.WinDLL('kernel32').GetACP())
        dll = verified_driver(args.package)
        driver, direct, manager = DRIVER, C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        dll = args.library.resolve(strict=True)
        driver, direct = dll, C.CDLL(str(dll))
        manager = C.CDLL('libodbc.so.2') if args.unixodbc else None
    digest = sha256(dll.read_bytes()).hexdigest()
    print('Driver SHA256', digest, 'baseline', args.baseline)
    reports, failures = [], []
    count = 0
    routes = [('direct-W', direct)]
    if manager is not None:
        routes.extend([('manager-W', manager), ('manager-A', manager)])
    for route, lib in routes:
        peer = API(manager, 'W', False) if WINDOWS and route == 'manager-A' else None
        api = API(lib, route[-1], lib is direct, wide_peer=peer, ansi_field_reports=reports)
        for version in (2, 3, 380):
            for step in (0, 1):
                label = f'{route}-{version}-step{step}'
                print('START', label, flush=True)
                try:
                    group(api, driver, version, step, folder / (label + '.db'), args.baseline)
                except Exception:
                    traceback.print_exc()
                    failures.append(label)
                else:
                    count += len(CASES)
                    print('PASS', label, flush=True)
    if WINDOWS:
        require(verified_driver(args.package) == dll, 'Driver registration changed')
    require(sha256(dll.read_bytes()).hexdigest() == digest, 'Driver changed during run')
    print('ANSI FIELD-LENGTH XFAIL', len(reports))
    require(not failures, f'Failed groups: {failures}')
    require(count == (126 if manager is not None else 42), f'Incomplete coverage: {count}')
    require(not reports or (WINDOWS and args.allow_dm_ansi_field_length), 'ANSI field length differences')
    mode = 'baseline' if args.baseline else 'details'
    return f'PASS SQLite error {mode} {count} cases, ANSI field length XFAIL {len(reports)}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if WINDOWS:
        parser.add_argument('--package', required=True)
        parser.add_argument('--allow-dm-ansi-field-length', action='store_true',
                            help='Report the known Windows manager ANSI length signature separately')
    else:
        parser.add_argument('--library', required=True, type=Path)
        parser.add_argument('--unixodbc', action='store_true', help='Also check unixODBC W and A')
    parser.add_argument('--baseline', action='store_true', help='Require the original 0.3.0 messages')
    args = parser.parse_args()
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    path = folder / 'sqlite-errors.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                result = run(args, folder)
            except Exception:
                traceback.print_exc()
                result = 'FAIL SQLite error diagnostics'
            print(result)
    print(result)
    return int(result.startswith('FAIL'))


if __name__ == '__main__':
    sys.exit(main())
