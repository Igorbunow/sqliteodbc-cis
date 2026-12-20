"""Run System.Data.Odbc in fresh processes and verify the files independently."""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parent
DRIVER = 'SQLite3 ODBC Driver (CIS fork)'


def driver_name(library):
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
    manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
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


def run(args, stamp):
    driver = driver_name(args.library)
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
            check_file(path)
    print('PASS MANAGED ODBC')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.set_defaults(pwsh='powershell.exe', library=None)
    if sys.platform != 'win32':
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
                run(args, stamp)
            except Exception:
                traceback.print_exc()
                print('FAIL MANAGED ODBC', file=sys.__stdout__)
                return 1
    print('PASS MANAGED ODBC')
    return 0


if __name__ == '__main__':
    sys.exit(main())
