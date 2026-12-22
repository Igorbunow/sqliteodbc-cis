"""Observe actual ODBC bindings and check durable writes from isolated clients."""
import argparse
from contextlib import ExitStack, closing, contextmanager
import ctypes as C
from datetime import datetime, time, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import traceback

from test_decimal_types import DecimalAPI
from test_pyodbc import unpack_windows
from test_windows_default_ctype import DRIVER, L, P, S, U, UL, require

ROOT = Path(__file__).resolve().parent
WINDOWS = sys.platform == 'win32'
TEXT = 'Резистор Ω 漢字'
BLOB = bytes([0, 1, 255, 0, 2])
STAMP = datetime(2024, 2, 29, 12, 34, 56, 123000)
TRACE = re.compile(r'-- bind (SQLBindParameter|SQLBindParam|SQLSetParam) param=(\d+) io=(-?\d+) '
                   r'c=(-?\d+) sql=(-?\d+) size=(\d+) scale=(-?\d+) buffer=(-?\d+) rc=(-?\d+)')


def bindings(path, note):
    records = []
    for line in path.read_bytes().splitlines():
        if line.startswith(b'-- bind '):
            match = TRACE.fullmatch(line.decode('ascii'))
            require(match, f'Unexpected binding record {line!r}')
            api, *values = match.groups()
            records.append((api, *map(int, values)))
            note(path.name, line.decode('ascii'))
    require(records, f'No binding records in {path}')
    return records


def direct(dll, folder, note):
    lib = C.WinDLL(str(dll)) if WINDOWS else C.CDLL(str(dll))
    api = DecimalAPI(lib, 'W', True)
    trace = folder / 'direct.trace'
    driver = DRIVER if WINDOWS else dll
    cs = f'DRIVER={{{driver}}};Database=:memory:;'
    width = 2**32 + 7 if C.sizeof(UL) == 8 else 123
    value, length = C.create_string_buffer(b'x'), L(1)
    for enabled in (True, False):
        with ExitStack() as stack:
            request = cs
            if enabled and WINDOWS:
                path = folder / 'direct.db'
                path.touch(exist_ok=False)
                name = stack.enter_context(trace_dsn(dll, path, 0, 0, trace))
                request = f'DSN={name};'
            elif enabled:
                request += f'Tracefile={trace};'
            db = stack.enter_context(api.opened(request))
            st = stack.enter_context(api.handle(3, db))
            api.ok(api.prepare(st, api.inbuf('SELECT ?'), -3), 'Prepare direct bind')
            api.ok(api.bindparam(st, 1, 1, 1, 12, width, 0, value, 2, C.byref(length)), 'Wide ColumnSize')
            for fn in (lib.SQLBindParam, lib.SQLSetParam):
                fn.argtypes = [P, U, S, S, UL, S, P, C.POINTER(L)]
                fn.restype = S
                api.ok(fn(st, 1, 1, 12, 8, 0, value, C.byref(length)), 'Legacy bind')
            api.ok(api.bindparam(st, 1, 1, 1, 42, 8, 0, value, 2, C.byref(length)), 'Rejected bind', (-1,))
    require(bindings(trace, note) == [
        ('SQLBindParameter', 1, 1, 1, 12, width, 0, 2, 0),
        ('SQLBindParam', 1, 1, 1, 12, 8, 0, 0, 0),
        ('SQLSetParam', 1, 1, 1, 12, 8, 0, -1, 0),
        ('SQLBindParameter', 1, 1, 1, 42, 8, 0, 2, -1),
    ], 'Unexpected direct binding metadata')
    note('PASS direct binding records')


def python_client(connection, modules, no_txn):
    if WINDOWS:
        sys.path.insert(0, str(modules))
    import pyodbc
    if WINDOWS:
        require(Path(pyodbc.__file__).resolve().parent == modules, 'Expected temporary pyodbc')
    pyodbc.pooling = False
    print('pyodbc', pyodbc.version)
    with closing(pyodbc.connect(connection, autocommit=True)) as db, closing(db.cursor()) as cur:
        marker = cur.execute('PRAGMA application_id').fetchval()
        print('Application ID', repr(marker), type(marker).__name__)
        require(str(marker) == '730007', 'Unexpected database')
        try:
            db.autocommit = False
        except pyodbc.Error as exc:
            print('Manual commit diagnostic', exc)
            if not no_txn or exc.args[0] not in ('HYC00', 'S1C00'):
                raise
            require(db.autocommit, 'Autocommit changed on refusal')
        else:
            require(not no_txn, 'NoTXN accepted manual commit')
            sql = 'INSERT INTO records VALUES(?,?,?,?,?,?)'
            for key in (1, 2):
                cur.execute(sql, key, TEXT, BLOB, STAMP.date(), time(12, 34, 56), STAMP)
                require(cur.execute('SELECT count(*) FROM records').fetchval() == key, 'Pending insert')
                if key == 1:
                    db.commit()
                else:
                    db.rollback()
        require(cur.execute('SELECT count(*) FROM records').fetchval() == int(not no_txn), 'Final count')
    print('PASS pyodbc bindings')


@contextmanager
def trace_dsn(dll, path, step, no_txn, trace):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn
    with user_dsn(reg, path, dll, 0, 0, 0) as name:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0, reg.KEY_SET_VALUE) as key:
            for option, value in [('Tracefile', trace), ('StepAPI', step), ('NoTXN', no_txn)]:
                reg.SetValueEx(key, option, 0, reg.REG_SZ, str(value))
        yield name


def observe(path, provider, no_txn, note):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'SQLite integrity')
        rows = db.execute('SELECT * FROM records ORDER BY id').fetchall()
    note(path.name, 'SQLite', rows)
    if no_txn:
        require(not rows, 'Unexpected write with NoTXN')
        return
    require(len(rows) == 1, f'Expected only the committed row, got {len(rows)}')
    key, label, blob, day, clock, stamp = rows[0]
    require((key, label, blob) == (1, TEXT, BLOB), 'Key, Unicode or BLOB mismatch')
    require(day == '2024-02-29' and clock == '12:34:56', 'DATE or TIME mismatch')
    suffix = r'(?:\.0{1,9})?' if provider == 'ado' else r'\.1230{0,6}'
    require(isinstance(stamp, str) and re.fullmatch('2024-02-29 12:34:56' + suffix, stamp),
            f'Unexpected {provider} timestamp {stamp}')


def run_client(provider, step, no_txn, folder, args, dll, modules, note):
    stem = f'{provider}-{step}-{no_txn}'
    recovery = provider in ('retry', 'fresh')
    note('Start', stem)
    path = folder / (stem + '.db')
    trace = folder / (stem + '.trace')
    output = folder / (stem + '.log')
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA application_id=730007')
        db.execute('CREATE TABLE records(id INTEGER PRIMARY KEY,label VARCHAR(80),payload BLOB,'
                   'd DATE,t TIME,ts TIMESTAMP(6))')
    driver = DRIVER if WINDOWS else dll
    connection = (f'DRIVER={{{driver}}};Database={path};NoCreat=1;Tracefile={trace};'
                  f'StepAPI={step};NoTXN={no_txn};')
    with output.open('xb') as log, ExitStack() as stack:
        if WINDOWS:
            dsn = stack.enter_context(trace_dsn(dll, path, step, no_txn, trace))
            connection = f'DSN={dsn};'
            note(stem, 'temporary DSN', dsn)

        def invoke(cmd):
            result = subprocess.run(cmd, timeout=90, stdout=log, stderr=subprocess.STDOUT)
            require(result.returncode == 0, f'{stem} exit {result.returncode}, see {output.name}')

        try:
            if provider == 'pyodbc':
                invoke([sys.executable, '-B', '-u', '-X', 'utf8', str(Path(__file__).resolve()),
                        '--worker', connection, str(modules), str(no_txn)])
            else:
                cmd = [args.pwsh, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                       '-File', str(ROOT / 'Test-ClientBindings.ps1'), '-Provider', provider,
                       '-NoTxn', str(no_txn)]
                if provider == 'ado':
                    invoke(cmd + ['-Dsn', dsn])
                else:
                    invoke(cmd + ['-ConnectionString', connection])
        finally:
            if trace.exists() and not no_txn:
                records = bindings(trace, note)
                if recovery:
                    scales = [r[6] for r in records if r[1] == 1 and r[3:5] == (93, 93) and r[-1] == 0]
                    note(stem, 'timestamp bind scales', scales)
                    require(scales and scales[0] == 0 and 3 in scales and scales[-1] == 3,
                            f'Expected timestamp rebind from 0 to 3, got {scales}')
                else:
                    require({r[1] for r in records if r[-1] == 0} >= set(range(1, 7)), 'Missing parameters')
                if provider == 'dotnet':
                    require(any(r[1] == 6 and r[6] == 3 and r[-1] == 0 for r in records),
                            'Missing explicit DateTime scale 3')
    require(no_txn or trace.is_file(), 'No driver trace')
    require(f'PASS {provider} bindings'.encode() in output.read_bytes(), 'Missing client completion')
    if recovery:
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'SQLite integrity')
            rows = db.execute('SELECT id, ts FROM records ORDER BY id').fetchall()
        note(stem, 'SQLite', rows)
        require(rows == [(1, '2024-02-29 12:34:56.123')], f'Unexpected committed data {rows}')
    else:
        observe(path, provider, no_txn, note)
    note('PASS', stem)


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scale-recovery', action='store_true',
                        help='Only compare prepared .NET timestamp retry and fresh command')
    if WINDOWS:
        from test_windows_trace import verified_driver
        parser.set_defaults(pwsh=str(Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'))
        parser.add_argument('--package', help='Verify an earlier installed build against its manifest')
        args = parser.parse_args()
        dll = verified_driver(args.package)
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--pwsh', default='pwsh')
        args = parser.parse_args()
        dll = args.library.resolve(strict=True)
    require(str(folder).isascii() and not set(';{}').intersection(str(folder)), 'Use an ASCII path')
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    failed = []
    if args.scale_recovery:
        for step in (0, 1):
            for provider in ('retry', 'fresh'):
                try:
                    run_client(provider, step, 0, folder, args, dll, None, note)
                except Exception:
                    failed.append((provider, step))
                    note(traceback.format_exc())
        require(not failed, f'Failed scale recovery cases {failed}')
        note('PASS DOTNET SCALE RECOVERY 4 configurations')
        return
    direct(dll, folder, note)
    providers = ('pyodbc', 'dotnet', 'ado') if WINDOWS else ('pyodbc', 'dotnet')
    with tempfile.TemporaryDirectory() as tmp:
        modules = Path(tmp).resolve()
        if WINDOWS:
            wheels = ROOT.parents[1] / 'acceptance' / ROOT.name / 'wheels'
            unpack_windows(wheels, modules, f'cp{sys.version_info.major}{sys.version_info.minor}')
        for provider in providers:
            for step, no_txn in ((0, 0), (1, 0), (0, 1)):
                try:
                    run_client(provider, step, no_txn, folder, args, dll, modules, note)
                except Exception:
                    failed.append((provider, step, no_txn))
                    note(traceback.format_exc())
    require(not failed, f'Failed cases {failed}')
    note('PASS CLIENT BINDINGS', len(providers) * 3, 'configurations')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        python_client(sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]))
    else:
        folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        folder.mkdir(parents=True)
        print('Log', folder / 'bindings.log', flush=True)
        with (folder / 'bindings.log').open('x', encoding='utf8', buffering=1) as log:
            def report(*values):
                print(*values, file=log)
                if len(values) < 2 or not str(values[1]).startswith('-- bind '):
                    print(*values, flush=True)
            try:
                run(folder, report)
            except Exception:
                traceback.print_exc(file=log)
                report('FAIL CLIENT BINDINGS')
                raise
