"""Disposable GitHub Windows hosts only. Exercise the transferred NSIS binary."""
import argparse
from contextlib import closing
import ctypes as C
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import time

from test_engine_features import digest, require
from test_win32_abi import DLL, PROBE, case
from test_windows_odbc import DRIVER, ODBC_INI, ODBC_INST, user_dsn
from test_windows_package import ARCHES, DOCS, PACKAGE, PROGRAMS, SETUP

APP = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS'
STATE = r'SOFTWARE\SQLiteODBC-CIS\Setup'
BITS = {'x86': 8, 'x64': 16, 'arm64': 128}


def hashes(path):
    pairs = [line.split('  ', 1) for line in path.read_text('ascii').splitlines()]
    result = {name: value for value, name in pairs}
    require(len(result) == len(pairs), 'Duplicate hash entry')
    return result


def transfer(folder):
    require(digest(folder / 'receipt') == os.environ['EXPECTED_RECEIPT'], 'Wrong receipt')
    receipt = hashes(folder / 'receipt')
    expected = {'SHA256SUMS'} | {f'probes/{a}/{PROBE}' for a in ARCHES}
    require(set(receipt) == expected, 'Unexpected receipt')
    for name in expected:
        require(digest(folder / name) == receipt[name], f'Wrong transfer file {name}')
    files = hashes(folder / 'SHA256SUMS')
    require(digest(folder / SETUP) == files[SETUP], 'Wrong installer')
    print('PASS installer SHA256', files[SETUP])
    return files, receipt


def wizard(setup, host):
    """Check only our fresh setup process. Cancel before the directory page."""
    ui = C.windll.user32
    handle = C.c_void_p
    callback = C.WINFUNCTYPE(C.c_int, handle, C.c_ssize_t)

    def wait(read, label):
        until = time.monotonic() + 35
        while time.monotonic() < until:
            result = read()
            if result:
                return result
            time.sleep(0.15)
        raise RuntimeError('Wizard timeout: ' + label)

    def find(parent, control=None, prefix=None):
        found = []

        @callback
        def visit(hwnd, unused):
            pid = C.c_ulong()
            hwnd = handle(hwnd)
            ui.GetWindowThreadProcessId(hwnd, C.byref(pid))
            if pid.value == proc.pid and ui.IsWindowVisible(hwnd):
                text = C.create_unicode_buffer(256)
                ui.SendMessageW(hwnd, 13, 256, C.byref(text))  # WM_GETTEXT
                if parent is None and control is not None:
                    child = find(hwnd, control)
                    if child:
                        found.append(child)
                elif (control is None or ui.GetDlgCtrlID(hwnd) == control) and (
                        prefix is None or text.value.replace('&', '').startswith(prefix)):
                    found.append(hwnd)
            return 1

        ui.EnumChildWindows(parent, visit, 0)
        return found[0] if found else None

    def click(button):
        require(ui.IsWindowEnabled(button), 'Disabled wizard button')
        require(ui.PostMessageW(button, 0xf5, 0, 0), 'Cannot click wizard button')  # BM_CLICK

    def checked(button):
        return ui.SendMessageW(button, 0xf0, 0, 0) == 1  # BM_GETCHECK

    proc = subprocess.Popen([setup])
    try:
        window = wait(lambda: find(None, prefix='SQLite3 ODBC CIS fork'), 'welcome')
        for title in ('Next', 'I Agree'):
            click(wait(lambda: find(window, 1, title), title))
        show = wait(lambda: find(window, prefix='Show all architectures'), 'components')
        x86 = find(window, prefix='x86 driver')
        x64 = find(window, prefix='x64 driver')
        arm = find(window, prefix='ARM64 driver')
        require(x86 and x64 and not checked(x86) and not checked(show), 'Default list')
        require(checked(x64) == (host == 'x64'), 'Default x64 choice')
        if host == 'arm64':
            require(arm and checked(arm), 'Expected ARM64 default')
            click(x64)
            wait(lambda: checked(x64) and not checked(arm), 'x64 replacement')
            click(x86)
            wait(lambda: checked(x86) and checked(x64), 'independent x86')
            click(arm)
            wait(lambda: checked(arm) and not checked(x64) and checked(x86), 'ARM64 replacement')
        else:
            require(not arm, 'ARM64 should be hidden')
        click(show)
        arm = wait(lambda: find(window, prefix='ARM64 driver') if checked(show) else None, 'full list')
        require(bool(ui.IsWindowEnabled(arm)) == (host == 'arm64'), 'Wrong ARM64 availability')
        click(show)
        wait(lambda: not checked(show) and bool(ui.IsWindowVisible(arm)) == (host == 'arm64'), 'filter')
        click(find(window, 2))
        wait(lambda: proc.poll() is not None or find(None, control=6), 'cancel or confirm')
        if proc.poll() is None:
            click(find(None, control=6))
        require(proc.wait(timeout=20) == 1, 'Wizard cancellation failed')
        print('PASS wizard defaults, architecture filter, show all and cancellation', host)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)

def exercise(folder, work, host):
    import winreg as reg

    files, receipt = transfer(folder)
    setup = folder / SETUP
    root = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS'
    native = BITS[host]
    other = 'x64' if host == 'arm64' else 'arm64'

    def value(key, name=None, bits=64, hive=reg.HKEY_LOCAL_MACHINE):
        view = reg.KEY_WOW64_64KEY if bits == 64 else reg.KEY_WOW64_32KEY
        try:
            with reg.OpenKey(hive, key, 0, reg.KEY_READ | view) as k:
                return True if name is None else reg.QueryValueEx(k, name)[0]
        except FileNotFoundError:
            return None

    def state(mask):
        require(value(APP, bits=32) is None, 'Unexpected second uninstall entry')
        expected = set()
        if mask:
            require(value(APP, 'Components') == mask and value(APP, 'DisplayVersion') == PACKAGE and
                    Path(value(APP, 'InstallLocation')) == root and Path(value(STATE, 'Root', 32)) == root,
                    f'Unexpected product state {mask}')
            expected.update(DOCS)
        else:
            require(not root.exists() and not value(APP) and not value(STATE, bits=32), 'Host not clean')
        for bits, arch in ((32, 'x86'), (64, 'arm64' if mask & 128 else 'x64')):
            key = ODBC_INST + '\\' + DRIVER
            listed = value(ODBC_INST + r'\ODBC Drivers', DRIVER, bits)
            if mask & BITS[arch]:
                require(listed == 'Installed' and all(Path(value(key, field, bits)) == root / arch / DLL
                                                     for field in ('Driver', 'Setup')), f'Wrong {arch} registration')
                expected.update(f'{arch}/{f}' for f in PROGRAMS)
            else:
                require(not value(key, bits=bits) and listed is None, f'Unexpected {bits}-bit registration')
        if mask:
            actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
            require(actual == expected | {'uninstall.exe'}, f'Unexpected files {actual ^ expected}')
            for name in expected:
                require(digest(root / name) == files[name], f'Changed payload {name}')
            require((root / 'uninstall.exe').stat().st_size > 0, 'Empty uninstaller')
        print('PASS mask', mask, 'files, inventory and ODBC views')

    def run(command, expected=0):
        result = subprocess.run(command, cwd=work, timeout=90)
        require(result.returncode == expected, f'{command}: expected {expected}, got {result.returncode}')

    def install(arch, mask, expected=0):
        run([setup, '/S', '/CISARCH=' + arch, '/CISCOMPONENTS=7'], expected)
        state(mask)

    def remove(bits, mask, expected=0):
        # Run the copied uninstaller synchronously. NSIS consumes the entire
        # unquoted tail after _?=, including spaces in Program Files.
        # Windows may keep a previous executable mapped briefly after exit.
        # Do not overwrite it or retry a completed installation operation.
        exe = Path(tempfile.mkdtemp(prefix='remove-', dir=work)) / 'remove.exe'
        shutil.copyfile(root / 'uninstall.exe', exe)
        run(f'"{exe}" /S /CISREMOVE={bits} _?={root}', expected)
        state(mask)
        # On Windows on Arm the x86 image can outlive the process handle.
        # Retry only deletion of this private copy. Keep failures visible.
        deadline = time.monotonic() + 30
        retries = 0
        while True:
            try:
                exe.unlink()
                break
            except PermissionError as exc:
                if exc.winerror not in (5, 32) or time.monotonic() >= deadline:
                    raise
                retries += 1
                time.sleep(0.2)
        print('PASS private copy removed, retries', retries)

    def probe(arch):
        return folder / 'probes' / arch / PROBE

    def clients(arch):
        directory = work / arch
        logs = directory / 'logs'
        logs.mkdir(parents=True)
        args = argparse.Namespace(probe=probe(arch), probe_sha256=receipt[f'probes/{arch}/{PROBE}'], wine=None)
        for route in ('installed-A', 'installed-W'):
            for step in (0, 1):
                case(args, logs, directory, route, step)
        result = subprocess.check_output([root / arch / 'sqlite3.exe', '-batch', '-init', 'NUL',
                                          ':memory:', 'select 6*7;'], cwd=directory, timeout=30)
        require(result.strip() == b'42', 'Unexpected SQLite client result')
        from test_snapshot import verify as verify_snapshot
        verify_snapshot(root / arch / 'cis-snapshot.exe', PACKAGE)
        print('PASS four registered ABI cases, CLI and snapshots', arch)

    state(0)
    wizard(setup, host)
    state(0)
    if host == 'x64':
        install('arm64', 0, 2)
    install('native', native | 7)
    install(other, native | 7, 2)
    install('both', native | 15)
    clients(host)
    clients('x86')
    db = work / 'marker.db'
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript('CREATE TABLE marker(n BIGINT); INSERT INTO marker VALUES(9007199254740993);')
    before = digest(db)
    with user_dsn(reg, db, root / host / DLL, 0, 0, 0) as name:
        key = ODBC_INI + '\\' + name
        with reg.OpenKey(reg.HKEY_CURRENT_USER, key, 0, reg.KEY_SET_VALUE | reg.KEY_WOW64_64KEY) as k:
            for field in ('ReadOnly', 'BigInt'):
                reg.SetValueEx(k, field, 0, reg.REG_SZ, '1')
        run([probe(host), 'dsn-W', name])
        with (root / 'x86' / DLL).open('rb'):
            remove('all', native | 15, 2)
        run([probe(host), 'dsn-W', name])
        remove(native, 15)
        install('native', native | 15)
        run([probe(host), 'dsn-W', name])
        require(digest(db) == before and value(key, 'Database', hive=reg.HKEY_CURRENT_USER) == str(db),
                'Changed marker or DSN')
    require(not value(key, hive=reg.HKEY_CURRENT_USER), 'Temporary DSN remains')
    print('PASS failed removal rollback, native restoration and DSN preservation')
    if host == 'arm64':
        remove(128, 15)
        install('x64+x86', 31)
        clients('x64')
        install('arm64', 31, 2)
        print('PASS switched to emulated x64 and rejected conflicting ARM64')
    remove(8, 23)
    remove('all', 0)
    print('PASS final cleanup', host)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transfer', type=Path)
    args = parser.parse_args()
    host = os.getenv('RUNNER_ARCH', '').lower()
    require(os.name == 'nt' and os.getenv('GITHUB_ACTIONS') == 'true' and
            os.getenv('RUNNER_ENVIRONMENT') == 'github-hosted' and host in ('arm64', 'x64') and
            os.getenv('GITHUB_REPOSITORY') == 'Igorbunow/sqliteodbc-cis' and
            C.windll.shell32.IsUserAnAdmin(), 'Requires a disposable elevated GitHub Windows runner')
    with tempfile.TemporaryDirectory() as tmp:
        exercise(args.transfer.resolve(strict=True), Path(tmp), host)
    require(not Path(tmp).exists(), 'Temporary files remain')
    print('PASS test directory removed')


if __name__ == '__main__':
    main()
