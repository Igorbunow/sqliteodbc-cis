"""Windows x64 Tracefile checks with one disposable User DSN and database."""
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import sqlite3
import traceback

from test_windows_odbc import DRIVER, ODBC, ODBC_INI, ODBC_INST, P, require, textbuf, user_dsn

ROOT = Path(__file__).resolve().parent
PROBE = ROOT / 'probe'
TRACE = PROBE / 'probe.log'
OVERRIDE = PROBE / 'override.log'


def connect(odbc, handle, name, route):
    mode = route[-1]
    if route.startswith('SQLDriverConnect'):
        options = f'DSN={name};Tracefile={OVERRIDE};'
        rc = odbc.driverconnect[mode](handle, None, textbuf(options, mode), -3,
                                      None, 0, None, 0)
    else:
        rc = odbc.connect[mode](handle, textbuf(name, mode), -3, None, 0, None, 0)
    odbc.ok(rc, 2, handle, route, allowed=(0, 1))
    try:
        odbc.value(handle, 'SELECT 15042', b'15042', mode=mode)
    finally:
        odbc.ok(odbc.disconnect(handle), 2, handle, 'SQLDisconnect')
    require(not OVERRIDE.exists(), 'Connection string redirected tracing')


def dialog(name, step, save, title='Alpha.15'):
    user = C.WinDLL('user32')
    user.MessageBoxW.argtypes = [W.HWND, W.LPCWSTR, W.LPCWSTR, W.UINT]
    user.GetDesktopWindow.restype = W.HWND
    configure = C.WinDLL('odbccp32').SQLConfigDataSource
    configure.argtypes = [W.HWND, W.WORD, C.c_char_p, C.c_char_p]
    configure.restype = W.BOOL
    print(step, flush=True)
    user.MessageBoxW(None, step, title, 64)
    result = configure(user.GetDesktopWindow(), 2, DRIVER.encode('ascii'),
                       f'DSN={name}\0\0'.encode('ascii'))
    if save:
        require(result, 'Configure did not save')
    print('Configure returned', result)


def run_checks(reg, key, odbc, handle, name):
    def profile():
        return sorted(reg.EnumValue(key, i) for i in range(reg.QueryInfoKey(key)[1]))

    def set_path(path):
        reg.SetValueEx(key, 'Tracefile', 0, reg.REG_SZ, str(path))

    def current():
        return reg.QueryValueEx(key, 'Tracefile')[0]

    routes = ['SQLConnectA', 'SQLConnectW', 'SQLDriverConnectA', 'SQLDriverConnectW']
    before = profile()
    for route in routes:
        connect(odbc, handle, name, route)
    require(before == profile() and not TRACE.exists(), 'Default profile changed')
    print('PASS default off')
    for route in routes:
        set_path(TRACE)
        offset = TRACE.stat().st_size if TRACE.exists() else 0
        connect(odbc, handle, name, route)
        logged = TRACE.read_bytes()
        require(b'15042' in logged[offset:], 'Missing synthetic query on ' + route)
        set_path('')
        connect(odbc, handle, name, route)
        set_path(ROOT)  # A directory cannot be opened for append.
        connect(odbc, handle, name, route)
        require(TRACE.read_bytes() == logged, 'Trace continued after disable')
        print('PASS manual path, precedence, reuse, inaccessible file', route)
    TRACE.unlink()
    reg.DeleteValue(key, 'Tracefile')
    before = profile()
    dialog(name, '1/3. Check the invalid path, then click Cancel.', False)
    require(before == profile(), 'Cancel changed the DSN')
    print('PASS Cancel')
    dialog(name, '2/3. Choose probe.log, Check, Copy diagnostics, then OK.', True)
    require(Path(current()) == TRACE, 'Wrong saved path')
    require(TRACE.stat().st_size == 0, 'Check should create an empty file')
    connect(odbc, handle, name, 'SQLDriverConnectW')
    data = TRACE.read_bytes()
    require(b'15042' in data, 'GUI trace did not capture the synthetic query')
    print('PASS GUI enable and append')
    dialog(name, '3/3. Clear Trace file, Check, then OK.', True)
    require(not current(), 'Trace still enabled')
    connect(odbc, handle, name, 'SQLConnectW')
    require(TRACE.read_bytes() == data, 'Unexpected trace after clearing')
    print('PASS GUI disable and reconnect')


def registered_driver():
    import winreg as reg

    require(C.sizeof(P) == 8, 'Use x64 Python')
    require(str(ROOT).isascii(), 'Use an ASCII path')
    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER) as key:
        dll = Path(reg.QueryValueEx(key, 'Driver')[0])
    require(dll.is_absolute(), 'Expected absolute driver path')
    return dll


def verified_driver(package=None, *, tools=()):
    """Check the flat x64 package used by older releases and combined runtime tests."""
    if package is not None:
        require(re.fullmatch(r'(?:attr|cis)-[0-9a-f]{7,40}', package), 'Expected package folder')
    pack = ROOT.parents[1] / 'packs' / (package or ROOT.name)
    dll = registered_driver()
    entries = (pack / 'SHA256SUMS').read_text().splitlines()
    digest = hashlib.sha256(dll.read_bytes()).hexdigest()
    print('DLL SHA256', digest)
    require(digest + '  sqlite3odbc-cis.dll' in entries, 'Wrong installed DLL')
    for name in tools:
        tool_hash = hashlib.sha256(dll.with_name(name).read_bytes()).hexdigest()
        require(tool_hash + '  ' + name in entries, f'Wrong installed {name}')
    return dll


def verified_live_driver(package, *tools):
    """Require the pinned combined package and its installed x64 programs for live checks."""
    import os
    from transition_windows import (ALPHA113, DRAFT, DRAFT09, DRAFT10, DRAFT11, INTERNATIONAL_KITS,
                                    PACKAGES, digest, verify)

    draft = {item.name: item for item in (DRAFT, DRAFT09, DRAFT10, DRAFT11, ALPHA113, *INTERNATIONAL_KITS)}.get(package)
    if draft is None:
        return verified_driver(package, tools=tools)
    files = verify(draft, 'SHA256SUMS', PACKAGES[draft][0])
    dll = registered_driver()
    expected = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS' / 'x64' / 'sqlite3odbc-cis.dll'
    require(dll == expected, 'Expected the registered x64 driver from the combined installer')
    for name in (dll.name, *tools):
        require(digest(dll.with_name(name)) == files['x64/' + name], f'Wrong installed x64 {name}')
    print('DLL SHA256', files['x64/' + dll.name])
    return dll


def main(checks=run_checks, *, package=None):
    import winreg as reg
    import tempfile

    dll = verified_driver(package)
    odbc = ODBC()
    odbc.installed_dll = dll
    with tempfile.TemporaryDirectory(dir=ROOT) as folder, odbc.handle(1) as env:
        database = Path(folder) / 'sample.db'
        with closing(sqlite3.connect(database)) as db:
            db.execute('CREATE TABLE sample(id INTEGER)')
        baseline = database.read_bytes()
        odbc.ok(odbc.setenv(env, 200, P(3), 0), 1, env, 'ODBC version')
        with user_dsn(reg, database, dll, 0, 0, 0) as name, odbc.handle(2, env) as handle:
            print('Temporary DSN', name)
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                             reg.KEY_READ | reg.KEY_SET_VALUE) as key:
                checks(reg, key, odbc, handle, name)
        require(database.read_bytes() == baseline, 'Database changed')


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('trace-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                PROBE.mkdir()
                try:
                    main()
                finally:
                    TRACE.unlink(missing_ok=True)
                    OVERRIDE.unlink(missing_ok=True)
                    PROBE.rmdir()
                print('PASS alpha.15')
            except Exception:
                traceback.print_exc()
                print('FAIL alpha.15')
                failed = True
            else:
                failed = False
    if failed:
        print('FAIL alpha.15 - see', log)
        raise SystemExit(1)
    print('PASS alpha.15')
