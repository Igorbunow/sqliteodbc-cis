"""Run System.Data.Odbc and optionally pyodbc against disposable databases."""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parent
DRIVER = 'SQLite3 ODBC Driver (CIS fork)'


def driver_name(library, package=None):
    if sys.platform != 'win32':
        return str(library.resolve(strict=True))
    import winreg
    if struct.calcsize('P') != 8:
        raise RuntimeError('Use x64 Python')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        'SOFTWARE\\ODBC\\ODBCINST.INI\\' + DRIVER) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    print('DLL SHA256', digest)
    if package is not None and not re.fullmatch(r'(?:attr|cis)-[0-9a-f]{7,40}', package):
        raise ValueError('Expected package folder')
    manifest = ROOT.parents[1] / 'packs' / (package or ROOT.name) / 'SHA256SUMS'
    if digest + '  sqlite3odbc-cis.dll' not in manifest.read_text().splitlines():
        raise RuntimeError('Wrong installed DLL')
    return DRIVER


def check_file(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise AssertionError('integrity_check')
        rows = db.execute('SELECT * FROM parts ORDER BY id').fetchall()
        expected = [(42, 'Резистор Ω 漢字', 5000000000, bytes([1, 0, 2, 13, 255, 0]),
                     'Ж漢Ω' * 3000 + 'END'), (43, '', -5000000000, None, None)]
        if rows != expected:
            raise AssertionError('Stored values differ after commit, rollback or read-only attempt')
        rows = db.execute('SELECT * FROM revisions ORDER BY part_id, rev').fetchall()
        expected = [(42, 1, 'Резистор Ω', None), (42, 2, 'same', 'external'),
                    (43, 2, 'Конденсатор 漢字', 'added')]
        if rows != expected:
            raise AssertionError(f'Generated commands or conflict changed unexpected rows: {rows!r}')
        print('PASS independent composite keys and conflict')
        print('PASS independent SQLite read and integrity check')


def run(args, stamp, driver):
    overflows = 0
    for step in (0, 1):
        print('StepAPI', step, flush=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / 'parts.db'
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE parts(id INTEGER PRIMARY KEY, name VARCHAR(150), '
                           'code BIGINT, data BLOB, notes TEXT)')
                db.execute('CREATE TABLE revisions(part_id INTEGER NOT NULL, rev INTEGER NOT NULL, '
                           'label VARCHAR(120) NOT NULL, note VARCHAR(120), '
                           'PRIMARY KEY(part_id, rev)) WITHOUT ROWID')
                db.executemany("INSERT INTO revisions VALUES(?, ?, 'same', NULL)",
                               [(42, 1), (42, 2), (43, 1)])
                db.execute('PRAGMA application_id=350042')
                db.execute('CREATE TABLE readings(bucket INTEGER PRIMARY KEY, rate DOUBLE, '
                           'qty NUMERIC(12,3), stamp TIMESTAMP(6))')
                db.execute("INSERT INTO readings VALUES(1,1.125,1234.125,'2024-02-29 05:06:07.123456'),"
                           "(2,NULL,NULL,NULL)")
                db.commit()
            log = ROOT / 'logs' / f'provider-{stamp}-{step}.log'
            command = [args.pwsh, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                       '-File', str(ROOT / 'Test-ManagedOdbc.ps1'), '-Driver', driver,
                       '-Database', str(path), '-Step', str(step), '-Log', str(log)]
            proc = subprocess.run(command, cwd=folder, timeout=90, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT)
            print(proc.stdout.decode('utf-8', errors='replace'))
            if proc.returncode or b'PASS System.Data.Odbc' not in proc.stdout:
                raise RuntimeError(f'PowerShell failed, exit {proc.returncode}, see {log.name}')
            overflows += proc.stdout.count(b'OBSERVE computed integer overflow ')
            check_file(path)
    print('PASS MANAGED ODBC')
    return overflows


def run_pyodbc(driver, stamp):
    log = ROOT / 'logs' / f'pyodbc-{stamp}.log'
    print('Log', log, file=sys.__stdout__, flush=True)
    # The child releases the native extension before we remove its directory.
    with tempfile.TemporaryDirectory() as folder, log.open('xb') as stream:
        command = [sys.executable, '-I', '-B', '-u', '-X', 'utf8', str(ROOT / 'test_pyodbc.py'),
                   driver, folder]
        result = subprocess.run(command, cwd=folder, timeout=120, stdout=stream, stderr=subprocess.STDOUT)
    lines = log.read_text(encoding='utf8').splitlines()
    if result.returncode or not lines or lines[-1] != 'PASS PYODBC 8 configurations':
        raise RuntimeError(f'pyodbc failed, exit {result.returncode}, see {log.name}')
    print(lines[-1], file=sys.__stdout__, flush=True)
    return sum(line.startswith('OBSERVE computed integer overflow ') for line in lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--with-pyodbc', action='store_true', help='Also run the isolated pyodbc checks')
    parser.set_defaults(pwsh='powershell.exe', library=None, package=None)
    if sys.platform == 'win32':
        parser.add_argument('--package', help='Verify a previously installed candidate')
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--pwsh', default='pwsh')
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    path = ROOT / 'logs' / f'managed-{stamp}.log'
    path.parent.mkdir(exist_ok=True)
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                driver = driver_name(args.library, args.package)
            except Exception:
                traceback.print_exc()
                print('FAIL MANAGED ODBC', file=sys.__stdout__)
                return 1
            failed = False
            try:
                managed_count = run(args, stamp, driver)
                print('PASS MANAGED ODBC', file=sys.__stdout__, flush=True)
            except Exception:
                traceback.print_exc()
                print('FAIL MANAGED ODBC', file=sys.__stdout__, flush=True)
                failed = True
            if args.with_pyodbc:
                try:
                    python_count = run_pyodbc(driver, stamp)
                except Exception:
                    traceback.print_exc()
                    print('FAIL PYODBC', file=sys.__stdout__, flush=True)
                    failed = True
                if failed:
                    outcome = 'FAIL PROVIDER CHECKS'
                elif managed_count or python_count:
                    outcome = f'OBSERVED 22003 IN EXPRESSIONS (.NET {managed_count}, pyodbc {python_count})'
                else:
                    outcome = 'PASS PROVIDER CHECKS'
                print(outcome)
                print(outcome, file=sys.__stdout__)
            if failed:
                return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
