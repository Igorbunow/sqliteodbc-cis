"""Read the synthetic Component catalog through desktop Excel QueryTables."""
from contextlib import closing, contextmanager, ExitStack, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import sys
from time import monotonic
import traceback

ROOT = Path(__file__).resolve().parent
FILES = {'test_excel_import.py', 'Test-ExcelImport.ps1', 'test_windows_odbc.py',
         'test_international.py', 'international_data.py', 'test_cursor_values.py',
         'test_decimal_types.py', 'test_windows_default_ctype.py'}
# Installed combined 0.12.0-alpha.6, source f93edb0. Match Excel's architecture.
DRIVERS = {
    0x14c: ('x86', 'a6126a7e6b2a333019e7ba23aacbec94b0f903138d9a8674f7a433b757a0a84a'),
    0x8664: ('x64', 'c40e4fd624747e4970db09548d867054c78cde6244b2361c0c7ae0db5f4652a3'),
}
COLUMNS = ('PartNumber', 'Description', 'CaseHit', 'ToneHit')
MODES = {'Plain': (0, 0), 'Fold': (1, 0), 'Nfc': (1, 1)}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(pin):
    manifest = ROOT / 'TEST-SHA256SUMS'
    require(digest(manifest) == pin, 'Unexpected Excel test manifest')
    names = set()
    for line in manifest.read_text(encoding='ascii').splitlines():
        value, name = line.split('  ', 1)
        require(name in FILES and name not in names, 'Unexpected test file')
        require(digest(ROOT / name) == value, f'Changed {name}')
        names.add(name)
    require(names == FILES, 'Incomplete kit')
    print('PASS Excel kit', pin, len(names))


def machine(path):
    with path.open('rb') as stream:
        require(stream.read(2) == b'MZ', 'Expected Windows executable')
        stream.seek(60)
        stream.seek(int.from_bytes(stream.read(4), 'little'))
        require(stream.read(4) == b'PE\0\0', 'Invalid PE header')
        return int.from_bytes(stream.read(2), 'little')


def installation():
    import winreg
    from test_windows_odbc import DRIVER, ODBC_INST

    try:
        clsid = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, r'Excel.Application\CLSID')
        server = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, fr'CLSID\{clsid}\LocalServer32')
    except FileNotFoundError as exc:
        raise RuntimeError('Desktop Excel COM registration unavailable. No workbook opened.') from exc
    match = re.match(r'^\s*"?(.+?\\EXCEL\.EXE)"?(?:\s|$)', os.path.expandvars(server), re.I)
    require(match, 'Unexpected Excel registration')
    excel = Path(match[1]).resolve(strict=True)
    cpu = machine(excel)
    require(cpu in DRIVERS, 'This kit requires x86 or x64 Excel')
    arch, expected = DRIVERS[cpu]
    view = winreg.KEY_WOW64_64KEY if arch == 'x64' else winreg.KEY_WOW64_32KEY
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER, 0,
                        winreg.KEY_READ | view) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0]).resolve(strict=True)
    target = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS' / arch / 'sqlite3odbc-cis.dll'
    require(dll == target and digest(dll) == expected, f'Expected installed alpha.6 {arch} DLL')
    print('Excel', arch, 'DLL', dll, expected)
    return excel, dll


@contextmanager
def profile(path, dll, mode):
    import winreg
    from test_windows_odbc import user_dsn, ODBC_INI

    search, nfc = MODES[mode]
    options = {'ReadOnly': '1', 'ForceDSNDatabase': '1', 'CatalogMode': 'Auto',
               'UnicodeSearch': str(search), 'UnicodeSearchNFC': str(nfc)}
    view = winreg.KEY_WOW64_64KEY
    name = None
    try:
        with user_dsn(winreg, path, dll, 0, 0, 0) as name:
            keypath = ODBC_INI + '\\' + name
            print('Temporary User DSN', name, mode, options)
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, keypath, 0, winreg.KEY_WRITE | view) as key:
                for field, value in options.items():
                    winreg.SetValueEx(key, field, 0, winreg.REG_SZ, value)
            yield name
    finally:
        if name:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, keypath, 0, winreg.KEY_READ | view):
                    raise RuntimeError(f'Temporary DSN remains {name}')
            except FileNotFoundError:
                pass
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + r'\ODBC Data Sources',
                                0, winreg.KEY_READ | view) as key:
                try:
                    winreg.QueryValueEx(key, name)
                    raise RuntimeError(f'Temporary DSN listing remains {name}')
                except FileNotFoundError:
                    pass
            print('Removed', name)


def catalog(path):
    from test_international import SAMPLES, demo
    demo(path)
    expected = {'INT-' + k: v for k, v in SAMPLES.items() if v and '\0' not in v}
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT PartNumber, Description FROM Component ORDER BY PartNumber')
        require(list(rows) == sorted(expected.items()), 'Unexpected catalog data')
    print('Component rows', len(expected), 'source', digest(path))
    return expected


def compare(folder, mode, expected):
    values = json.loads((folder / (mode + '.json')).read_text(encoding='utf-8-sig'))
    require(isinstance(values, list), f'{mode} expected a JSON array')
    # Excel 16.0 build 17932 included FieldNames in ResultRange.Value2.
    # Accept only the exact first-row labels. Never infer a header from the count.
    if values and values[0] == {name: name for name in COLUMNS}:
        print('Excel', mode, 'verified column headers')
        values = values[1:]
    require(len(values) == len(expected),
            f'{mode} expected {len(expected)} data rows, got {len(values)}')
    flags = tuple('yes' if bit else 'no' for bit in MODES[mode])
    bad = []
    for row, (part, description) in zip(values, sorted(expected.items())):
        actual = tuple(row[name] for name in COLUMNS)
        # Exact string comparison catches normalization, missing spaces and substitutions.
        if actual != (part, description, *flags):
            bad.append((part, description, flags, actual))
    for failure in bad[:8]:
        print('MISMATCH expected part, description, LIKE flags and actual row', ascii(failure))
    require(not bad, f'{mode} mismatched {len(bad)} of {len(expected)} rows')
    print('PASS Excel', mode, len(values), 'rows, case and Vietnamese tone', *flags)


def refresh(folder, cmd):
    # Preserve cell verification even if the host stalls after writing the JSON.
    started = monotonic()
    print('Starting Excel helper', datetime.now(timezone.utc).isoformat())
    with (folder / 'powershell.log').open('xb') as output:
        try:
            child = subprocess.run(cmd, cwd=folder, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=subprocess.STDOUT,
                                   timeout=60, check=False)
            code = child.returncode
        except subprocess.TimeoutExpired:
            code = None
    status = f'exit code {code}' if code is not None else 'timeout after 60 seconds'
    print('PowerShell', status, f'elapsed {monotonic() - started:.1f}s')
    report = folder / 'import.log'
    lines = report.read_text(encoding='utf-8-sig', errors='replace').splitlines() if report.exists() else []
    last = lines[-1] if lines else 'No Excel progress recorded'
    print('Last helper event', last)
    if code != 0:
        return f'PowerShell {status}. Last event: {last}'
    if not last.endswith(' PASS QueryTable refreshes and Excel shutdown'):
        return f'Excel shutdown unconfirmed. Last event: {last}'
    return None


def run(folder, pin):
    verify(pin)
    sys.path.append(str(ROOT))
    excel, dll = installation()
    path = folder / 'catalog.db'
    expected = catalog(path)
    before = digest(path)
    powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    cmd = [powershell, '-NoLogo', '-NoProfile', '-NonInteractive', '-STA', '-File',
           ROOT / 'Test-ExcelImport.ps1', '-ExcelPath', excel]
    try:
        with ExitStack() as stack:
            for mode in MODES:
                cmd.extend(['-' + mode, stack.enter_context(profile(path, dll, mode))])
            helper_error = refresh(folder, cmd)
    finally:
        require(digest(path) == before, 'Source database changed')
        print('PASS unchanged catalog')
    failures = []
    for mode in MODES:
        try:
            compare(folder, mode, expected)
        except Exception as exc:
            print('FAIL', mode, str(exc))
            failures.append(mode)
    if helper_error:
        print('FAIL helper', helper_error)
        failures.append(helper_error)
    require(not failures, 'Excel check failed: ' + ', '.join(failures))
    require(installation() == (excel, dll), 'Installation changed')
    verify(pin)


def main():
    if sys.platform != 'win32' or not sys.flags.isolated or struct.calcsize('P') != 8:
        raise SystemExit('Use 64-bit Windows Python with -I')
    if len(sys.argv) != 2:
        raise SystemExit('Supply the SHA-256 of TEST-SHA256SUMS')
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'excel.log', flush=True)
    with (folder / 'excel.log').open('x', encoding='utf-8', buffering=1) as log:
        with redirect_stdout(log), redirect_stderr(log):
            try:
                run(folder, sys.argv[1])
                print('PASS Excel QueryTables')
            except BaseException:
                traceback.print_exc()
                print('FAIL Excel QueryTables')
                raise
    print('PASS Excel QueryTables')


if __name__ == '__main__':
    main()
