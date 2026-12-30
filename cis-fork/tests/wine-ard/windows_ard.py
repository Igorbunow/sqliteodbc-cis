"""Compare DuckDB ARD calls in isolated 64-bit Windows processes. No installation."""
import ctypes as C
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback
import uuid

HERE = Path(__file__).resolve().parent
DLL = HERE / 'duckdb_odbc.dll'
DIGEST = 'b7bc959e66bc34884d34d84350fdd49af803f1d78e4048e549fa6d234eff0fe9'
CASES = [('manager', 'alloc'), ('manager', 'std')] + [
    (route, mode) for route in ('direct', 'manager') for mode in ('explicit', 'implicit')]
ENV, DBC, STMT, DESC = 1, 2, 3, 4
ARD, ROW_ARRAY_SIZE = 10010, 27
P, S, I, N = C.c_void_p, C.c_short, C.c_int, C.c_size_t


def verify():
    if not DLL.is_file() or DLL.is_symlink() or hashlib.sha256(DLL.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Missing or changed duckdb_odbc.dll. Restore the verified test kit.')


def api(dll, name, result, *args):
    f = getattr(dll, name)
    f.restype, f.argtypes = result, args
    return f


def child(route, mode, key):
    import winreg as reg

    verify()
    kernel = C.WinDLL('kernel32')
    kernel.SetErrorMode(3)
    if route == 'manager':
        # Only this child resolves machine keys against the parent's disposable tree.
        override = api(C.WinDLL('advapi32'), 'RegOverridePredefKey', I, P, P)
        with reg.OpenKey(reg.HKEY_CURRENT_USER, key, 0, reg.KEY_ALL_ACCESS) as private:
            status = override(-2147483646, int(private))  # HKEY_LOCAL_MACHINE
            if status:
                raise C.WinError(status)
        dm = C.WinDLL('odbc32.dll', winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    else:
        dm = C.WinDLL(str(DLL))

    def call(name, types, *args):
        rc = api(dm, name, S, *types)(*args)
        if rc not in (0, 1):
            raise RuntimeError(f'{name} returned {rc}')
        if rc:
            print(name, 'SQL_SUCCESS_WITH_INFO')

    def alloc(kind, parent, name='SQLAllocHandle'):
        handle = P()
        call(name, (S, P, P), kind, parent, C.byref(handle))
        if not handle.value:
            raise RuntimeError('Missing handle')
        return handle

    def free(kind, handle):
        call('SQLFreeHandle', (S, P), kind, handle)

    def attr(stmt, field, value):
        call('SQLSetStmtAttrW', (P, I, P, I), stmt, field, value, 0)

    def sizes():
        values = []
        for i, stmt in enumerate(stmts):
            print('Read size', i + 1)
            size = N()
            call('SQLGetStmtAttrW', (P, I, P, I, P), stmt, ROW_ARRAY_SIZE,
                 C.byref(size), C.sizeof(size), None)
            values.append(size.value)
        print('Sizes', *values)
        return values

    env = alloc(ENV, None)
    call('SQLSetEnvAttr', (P, I, P, I), env, 200, 3, 0)  # SQL_OV_ODBC3
    dbc = alloc(DBC, env)
    spec = 'DRIVER={ARDControl};Database=:memory:;' if route == 'manager' else 'Database=:memory:;'
    call('SQLDriverConnectW', (P, P, C.c_wchar_p, S, P, S, P, S),
         dbc, None, spec, -3, None, 0, None, 0)
    mod = api(kernel, 'GetModuleHandleW', P, C.c_wchar_p)(DLL.name)
    path = C.create_unicode_buffer(32768)
    getname = api(kernel, 'GetModuleFileNameW', I, P, P, I)
    if not mod or not 0 < getname(mod, path, len(path)) < len(path) or Path(path.value) != DLL:
        raise RuntimeError('Unexpected driver path')
    print('Connected using the verified DuckDB DLL')
    shared = mode in ('explicit', 'implicit')
    if shared:
        stmts = [alloc(STMT, dbc), alloc(STMT, dbc)]
        for stmt, initial in zip(stmts, (2, 3)):
            attr(stmt, ROW_ARRAY_SIZE, initial)
        if sizes() != [2, 3]:
            raise RuntimeError('Unexpected initial sizes')

    print('Allocate descriptor on connection')
    desc = alloc(DESC, dbc, 'SQLAllocHandleStd' if mode == 'std' else 'SQLAllocHandle')
    if shared:
        for stmt in stmts:
            attr(stmt, ARD, desc)
        attr(stmts[1], ROW_ARRAY_SIZE, 4)
        if sizes() != [4, 4]:
            # No valid release comparison. In particular, do not detach a
            # descriptor whose association the independent driver did not confirm.
            print('OPEN shared sizes differ. Skipping detach and release.')
            call('SQLDisconnect', (P,), dbc)
            free(DBC, dbc)
            free(ENV, env)
            print('Disconnected after mismatch')
            return 2
        if mode == 'explicit':
            print('Detach both statements')
            for stmt in stmts:
                attr(stmt, ARD, None)

    print('Release descriptor')
    free(DESC, desc)
    print('Descriptor released')
    if shared:
        if sizes() != [2, 3]:
            raise RuntimeError('Unexpected sizes after release')
        for stmt, expected in zip(stmts, (17, 23)):
            attr(stmt, ROW_ARRAY_SIZE, 1)
            call('SQLExecDirectW', (P, C.c_wchar_p, I), stmt, f'SELECT {expected}', -3)
            call('SQLFetch', (P,), stmt)
            value, size = I(), C.c_ssize_t()
            call('SQLGetData', (P, S, S, P, C.c_ssize_t, P),
                 stmt, 1, -16, C.byref(value), C.sizeof(value), C.byref(size))
            if (value.value, size.value) != (expected, 4):
                raise RuntimeError('Unexpected SELECT result')
            print('Fetched', expected)
            call('SQLFreeStmt', (P, S), stmt, 0)
            free(STMT, stmt)
    call('SQLDisconnect', (P,), dbc)
    free(DBC, dbc)
    free(ENV, env)
    print('Cleanup complete')
    return 0


def run(log):
    import winreg as reg

    def report(*args):
        print(*args, flush=True)
        print(*args, file=log, flush=True)

    verify()
    report('Windows build', sys.getwindowsversion().build, 'x64 DuckDB SHA256', DIGEST)
    if C.WinDLL('shell32').IsUserAnAdmin():
        report('WARNING Elevated session accepted. Standard-user access is untested.')
    key = 'Software\\ARDControl-' + uuid.uuid4().hex
    base = key + r'\Software\ODBC\ODBCINST.INI'
    hkcu = reg.HKEY_CURRENT_USER
    passed = 0
    report('Temporary HKCU tree', key)
    # Claim a new subtree before taking responsibility for its removal.
    disposition = C.c_ulong()
    newkey = P()
    create = api(C.WinDLL('advapi32'), 'RegCreateKeyExW', I, P, C.c_wchar_p, I,
                 P, I, I, P, P, P)
    status = create(-2147483647, key, 0, None, 0, reg.KEY_ALL_ACCESS, None,
                    C.byref(newkey), C.byref(disposition))
    if status:
        raise C.WinError(status)
    api(C.WinDLL('advapi32'), 'RegCloseKey', I, P)(newkey)
    if disposition.value != 1:
        raise RuntimeError('Temporary key already exists. Run the test again.')
    try:
        with reg.CreateKey(hkcu, base + r'\ARDControl') as driver:
            reg.SetValueEx(driver, 'Driver', 0, reg.REG_SZ, str(DLL))
            reg.SetValueEx(driver, 'DriverODBCVer', 0, reg.REG_SZ, '03.51')
        with reg.CreateKey(hkcu, base + r'\ODBC Drivers') as drivers:
            reg.SetValueEx(drivers, 'ARDControl', 0, reg.REG_SZ, 'Installed')
        with tempfile.TemporaryDirectory(prefix='ard-') as work:
            for route, mode in CASES:
                report('START', route, mode)
                command = [sys.executable, '-I', '-B', '-u', '-X', 'utf8', str(Path(__file__).resolve()),
                           '--child', route, mode, key]
                try:
                    result = subprocess.run(command, cwd=work, stdin=subprocess.DEVNULL,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
                    raw = result.stdout
                    status = f'0x{result.returncode & 0xffffffff:08X}'
                    if result.returncode == 0 and b'Cleanup complete' in raw:
                        passed += 1
                        status = 'PASS'
                    elif result.returncode == 2 and b'Disconnected after mismatch' in raw:
                        status = 'OPEN (shared sizes differ, release skipped)'
                    else:
                        status = 'OPEN (child exit ' + status + ')'
                except subprocess.TimeoutExpired as error:
                    raw, status = error.stdout or b'', 'TIMEOUT'
                log.write(raw.decode('utf-8', 'replace').replace('\r', ''))
                report('RESULT', route, mode, status)
    finally:
        delete = api(C.WinDLL('advapi32'), 'RegDeleteTreeW', I, P, C.c_wchar_p)
        result = delete(-2147483647, key)  # HKEY_CURRENT_USER
        if result:
            raise C.WinError(result)
        try:
            with reg.OpenKey(hkcu, key):
                raise RuntimeError('Temporary key still present')
        except FileNotFoundError:
            report('Temporary HKCU tree removed')
    verify()
    report('Completed', len(CASES), 'passed', passed, 'open', len(CASES) - passed)
    if passed != len(CASES):
        report('Some cases remain open. Keep the log for review. Do not reinstall.')
        return 2
    return 0


if __name__ == '__main__':
    if sys.platform != 'win32' or C.sizeof(P) != 8:
        sys.exit('Use 64-bit Windows Python.')
    if len(sys.argv) == 5 and sys.argv[1] == '--child':
        sys.exit(child(*sys.argv[2:]))
    logs = HERE / 'logs'
    logs.mkdir(exist_ok=True)
    filename = logs / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ.log')
    print('Log', filename, flush=True)
    with filename.open('x', encoding='utf-8') as stream:
        try:
            sys.exit(run(stream))
        except Exception as exc:
            traceback.print_exc(file=stream)
            if getattr(exc, 'winerror', None) in (32, 33, 170, 1224):
                sys.exit(f'Close applications using {exc.filename or DLL.name} and try again. See the log.')
            sys.exit(f'Check the test kit and log. {exc}')
