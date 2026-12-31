"""Read the synthetic Component catalog through desktop Excel QueryTables."""
from contextlib import closing, contextmanager, ExitStack, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import sys
from time import monotonic, sleep
import traceback

ROOT = Path(__file__).resolve().parent
FILES = {'test_excel_import.py', 'Test-ExcelImport.ps1', 'test_windows_odbc.py',
         'test_international.py', 'international_data.py', 'test_cursor_values.py',
         'test_decimal_types.py', 'test_windows_default_ctype.py'}
MACHINES = {0x14c: 'x86', 0x8664: 'x64'}
PACKAGE = 'package.json'
COLUMNS = ('PartNumber', 'Description', 'CaseHit', 'ToneHit')
MODES = {'Plain': (0, 0), 'Fold': (1, 0), 'Nfc': (1, 1)}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def prepare(package, pin, output):
    """Stage a standalone kit for the exact combined package under test."""
    import windows_pair

    record = windows_pair.package(package, pin)
    data = {k: record[k] for k in ('version', 'commit', 'manifest')}
    data['drivers'] = {arch: record['installed'][arch + '/sqlite3odbc-cis.dll']
                       for arch in MACHINES.values()}
    output.mkdir(parents=True, exist_ok=False)
    for name in FILES:
        (output / name).write_bytes((ROOT / name).read_bytes())
    (output / PACKAGE).write_text(json.dumps(data, sort_keys=True, indent=2), encoding='ascii')
    index = output / 'TEST-SHA256SUMS'
    index.write_bytes(''.join(f'{digest(output / name)}  {name}\n'
                              for name in sorted(FILES | {PACKAGE})).encode('ascii'))
    print('Package', data['version'], data['commit'])
    print('Controller SHA256', digest(output / 'test_excel_import.py'))
    print('Test manifest SHA256', digest(index))


def verify(pin):
    manifest = ROOT / 'TEST-SHA256SUMS'
    require(digest(manifest) == pin, 'Unexpected Excel test manifest')
    names = set()
    expected = FILES | {PACKAGE}
    for line in manifest.read_text(encoding='ascii').splitlines():
        value, name = line.split('  ', 1)
        require(name in expected and name not in names, 'Unexpected test file')
        require(digest(ROOT / name) == value, f'Changed {name}')
        names.add(name)
    require(names == expected, 'Incomplete kit')
    package = json.loads((ROOT / PACKAGE).read_text(encoding='ascii'))
    print('PASS Excel kit', pin, len(names), package['version'], package['commit'])
    return package


def machine(path):
    with path.open('rb') as stream:
        require(stream.read(2) == b'MZ', 'Expected Windows executable')
        stream.seek(60)
        stream.seek(int.from_bytes(stream.read(4), 'little'))
        require(stream.read(4) == b'PE\0\0', 'Invalid PE header')
        return int.from_bytes(stream.read(2), 'little')


def installation(package):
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
    require(cpu in MACHINES, 'This kit requires x86 or x64 Excel')
    arch = MACHINES[cpu]
    expected = package['drivers'][arch]
    view = winreg.KEY_WOW64_64KEY if arch == 'x64' else winreg.KEY_WOW64_32KEY
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER, 0,
                        winreg.KEY_READ | view) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0]).resolve(strict=True)
    target = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS' / arch / 'sqlite3odbc-cis.dll'
    require(dll == target and digest(dll) == expected,
            f"Expected installed {package['version']} {arch} DLL. Check the package and Excel bitness.")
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


@contextmanager
def process_times(pid, created=None):
    """Read-only process handle. Compare creation times before acknowledging an Excel PID."""
    import ctypes as C
    from ctypes import wintypes as W

    api = C.WinDLL('kernel32', use_last_error=True)
    api.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    api.OpenProcess.restype = W.HANDLE
    api.CloseHandle.argtypes = [W.HANDLE]
    api.WaitForSingleObject.argtypes = [W.HANDLE, W.DWORD]
    api.WaitForSingleObject.restype = W.DWORD
    api.GetProcessTimes.argtypes = [W.HANDLE] + [C.POINTER(C.c_uint64)] * 4
    handle = api.OpenProcess(0x100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
    if not handle:
        raise C.WinError(C.get_last_error())

    def read():
        values = [C.c_uint64() for _ in range(4)]
        if not api.GetProcessTimes(handle, *(C.byref(v) for v in values)):
            raise C.WinError(C.get_last_error())
        return values[0].value, values[1].value

    try:
        start, _ = read()
        require(created is None or start == created, 'Excel PID changed during startup')

        def exit_time():
            state = api.WaitForSingleObject(handle, 0)
            if state == 258:  # WAIT_TIMEOUT. Exit time is undefined while running.
                return 0
            if state != 0:
                raise C.WinError(C.get_last_error())
            return read()[1]  # FILETIME in 100 ns units

        yield exit_time
    finally:
        api.CloseHandle(handle)


def monitor(folder, child, timeout=90):
    """Observe both processes independently, including Excel outliving PowerShell."""
    started = monotonic()
    info = folder / 'process.txt'
    excel = None
    observed = {}
    warned = False
    with ExitStack() as handles:
        host = handles.enter_context(process_times(child.pid))
        while True:
            elapsed = monotonic() - started
            if excel is None and info.is_file():
                pid, created = map(int, info.read_text(encoding='ascii').split())
                excel = handles.enter_context(process_times(pid, created))
                print('Observing Excel PID', pid, 'PowerShell PID', child.pid, flush=True)
                (folder / 'observing').touch(exist_ok=False)
            for name, read in [('PowerShell', host), ('Excel', excel)]:
                if read and name not in observed:
                    ticks = read()
                    if ticks:
                        observed[name] = ticks
                        print(name, 'exit FILETIME', ticks, f'observed after {elapsed:.3f}s')
            if 'PowerShell' in observed and (not excel or 'Excel' in observed):
                break
            if not warned and elapsed >= 15:
                print('Still waiting after 15s for', [k for k in ('Excel', 'PowerShell') if k not in observed])
                warned = True
            if elapsed >= timeout:
                break
            sleep(0.05)

    if len(observed) == 2:
        delay = (observed['Excel'] - observed['PowerShell']) / 10000
        print(f'Excel exit minus PowerShell exit {delay:+.3f} ms')
    return observed


def refresh(folder, cmd, scenario):
    """Keep cell evidence even if either shutdown times out."""
    print('Starting', scenario, datetime.now(timezone.utc).isoformat(), flush=True)
    with (folder / 'powershell.log').open('xb') as output:
        child = subprocess.Popen(cmd, cwd=folder, stdin=subprocess.DEVNULL,
                                 stdout=output, stderr=subprocess.STDOUT)
        try:
            observed = monitor(folder, child)
        finally:
            if child.poll() is None:
                try:
                    child.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    # Only this private helper can be stopped. Never signal Excel.
                    print('Timeout. Stopping only the private PowerShell helper', child.pid)
                    child.terminate()
                    child.wait(timeout=5)
    report = folder / 'import.log'
    lines = report.read_text(encoding='utf-8-sig', errors='replace').splitlines() if report.exists() else []
    print('PowerShell exit code', child.returncode, 'last event', lines[-1] if lines else 'none')
    if not lines:
        return 'No Excel progress. Check PowerShell startup and script permissions in powershell.log.'
    errors = [line for line in lines if ' FAIL ' in line]
    for line in errors:
        print(line)
    missing = {'Excel', 'PowerShell'} - observed.keys()
    if missing:
        return (errors[-1] if errors else 'Exit unconfirmed for ' + ', '.join(sorted(missing))) + (
            ' Save work, close Excel if open and check the logs before retrying.')
    if errors or child.returncode != 0 or not lines[-1].endswith(' Helper completed ' + scenario):
        return f'{scenario} helper failed. See import.log and powershell.log.'
    print('PASS', scenario, 'workbook, COM release and both process exits')
    return None


def query_tables(folder, dll, cmd):
    path = folder / 'catalog.db'
    expected = catalog(path)
    before = digest(path)
    failures = []
    try:
        with ExitStack() as stack:
            for mode in MODES:
                cmd.extend(['-' + mode, stack.enter_context(profile(path, dll, mode))])
            error = refresh(folder, cmd, 'QueryTables')
            if error:
                failures.append(error)
    except Exception as exc:
        traceback.print_exc()
        failures.append(str(exc))
    if not path.is_file() or digest(path) != before:
        failures.append('Source database changed')
    else:
        print('PASS unchanged catalog')
    for mode in MODES:
        try:
            compare(folder, mode, expected)
        except Exception as exc:
            print('FAIL', mode, str(exc))
            failures.append(mode)
    require(not failures, 'Excel check failed: ' + ', '.join(failures))


def run(folder, pin, case):
    package = verify(pin)
    sys.path.append(str(ROOT))
    excel, dll = installation(package)
    powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    for scenario in (('Blank', 'QueryTables') if case == 'Both' else (case,)):
        work = folder / scenario
        work.mkdir()
        cmd = [powershell, '-NoLogo', '-NoProfile', '-NonInteractive', '-STA', '-File',
               ROOT / 'Test-ExcelImport.ps1', '-ExcelPath', excel, '-Scenario', scenario]
        if scenario == 'Blank':
            error = refresh(work, cmd, scenario)
            require(not error, error)
        else:
            query_tables(work, dll, cmd)
        require(installation(verify(pin)) == (excel, dll), 'Installation changed')


def main():
    if sys.argv[1:2] == ['--prepare']:
        if len(sys.argv) != 5:
            raise SystemExit('Use --prepare PACKAGE-DIRECTORY PACKAGE-MANIFEST-SHA256 NEW-KIT-DIRECTORY')
        sys.path.append(str(ROOT))
        prepare(Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin', help='SHA256 of TEST-SHA256SUMS')
    parser.add_argument('--case', choices=('Both', 'Blank', 'QueryTables'), default='Both')
    args = parser.parse_args()
    if sys.platform != 'win32' or not sys.flags.isolated or struct.calcsize('P') != 8:
        raise SystemExit('Use 64-bit Windows Python with -I')
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'excel.log', flush=True)
    print('Save work, keep Excel closed and let the test finish.', flush=True)
    try:
        with (folder / 'excel.log').open('x', encoding='utf-8', buffering=1) as log:
            with redirect_stdout(log), redirect_stderr(log):
                try:
                    print('Case', args.case)
                    run(folder, args.pin, args.case)
                    print('PASS Excel', args.case)
                except Exception:
                    traceback.print_exc()
                    print('FAIL Excel', args.case)
                    raise
    except Exception as exc:
        raise SystemExit(f'STOP {exc}\nSee {folder / "excel.log"}') from None
    print('PASS Excel', args.case)


if __name__ == '__main__':
    main()
