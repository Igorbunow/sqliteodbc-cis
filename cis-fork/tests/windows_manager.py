"""Compare installed Windows ODBC managers and drivers without a persistent DSN."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import traceback

HERE = Path(__file__).resolve().parent
DLL = 'sqlite3odbc-cis.dll'
DRIVER = 'SQLite3 ODBC Driver (CIS fork)'
ARCHES = {'x64': 'x86_64', 'x86': 'i686'}
PLAN = 'manager.json'
CASES = (
    ('direct', 'info'), ('manager', 'info'),
    ('manager', 'W'), ('manager', 'A'), ('manager', 'WA'),
    ('direct', 'explicit'), ('direct', 'implicit'),
    ('manager', 'explicit'), ('manager', 'implicit'),
)
RELEASES = ('explicit', 'implicit')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ordinary(path, folder=False):
    info = path.lstat()
    kind = stat.S_ISDIR if folder else stat.S_ISREG
    require(kind(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f'Expected an ordinary path for {path.name}')


def digest(path):
    ordinary(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def client_files():
    return [Path(__file__).name] + [
        f'{arch}/{program}.exe' for arch in ARCHES for program in ('manager', 'version')
    ]


def prepare(package, pin, dest):
    """Compile only the test clients. The installed package may predate the tests."""
    sys.path.insert(0, str(HERE))
    import windows_pair

    record = windows_pair.package(package, pin)
    dest.mkdir()
    shutil.copyfile(Path(__file__), dest / Path(__file__).name)
    for arch, target in ARCHES.items():
        (dest / arch).mkdir()
        for name, lib in [('manager', 'version'), ('version', 'odbc32')]:
            out = dest / arch / (name + '.exe')
            subprocess.run([
                target + '-w64-mingw32-gcc', '-O2', '-Wall', '-Wextra', '-Werror',
                '-municode', '-static-libgcc', '-Wl,--no-insert-timestamp',
                HERE / ('windows_' + name + '.c'), '-l' + lib, '-o', out
            ], check=True)
            windows_pair.check_pe(out, arch)
    plan = {
        'package': record['version'], 'commit': record['commit'], 'package_index': pin,
        'dll': {a: record['installed'][a + '/' + DLL] for a in ARCHES},
        'files': {name: digest(dest / name) for name in client_files()},
    }
    path = dest / PLAN
    path.write_bytes((json.dumps(plan, sort_keys=True, indent=2) + '\n').encode('ascii'))
    verify(dest, digest(path))
    print('Package', record['version'], record['commit'])
    print('Launcher SHA256', plan['files'][Path(__file__).name])
    print('Plan SHA256', digest(path))


def verify(folder, pin):
    ordinary(folder, True)
    ordinary(folder / PLAN)
    data = (folder / PLAN).read_bytes()
    require(hashlib.sha256(data).hexdigest() == pin, 'Wrong manager test plan digest')
    plan = json.loads(data)
    require(set(plan['files']) == set(client_files()) and set(plan['dll']) == set(ARCHES),
            'Unexpected architectures or client files')
    for arch in ARCHES:
        ordinary(folder / arch, True)
        require(set(p.name for p in (folder / arch).iterdir()) == {'version.exe', 'manager.exe'},
                f'Unexpected or missing client in {arch}')
    for name in client_files():
        require(digest(folder / name) == plan['files'][name], 'Changed test file ' + name)
    return plan


def installation(wine):
    if wine:
        require(sys.platform == 'linux' and os.environ.get('WINEARCH') == 'win64',
                'Use a private win64 prefix on Linux')
        prefix = Path(os.environ['WINEPREFIX'])
        require(prefix.is_absolute() and prefix != Path.home() / '.wine', 'Use an isolated Wine prefix')
        return prefix / 'drive_c/Program Files/SQLiteODBC-CIS'
    require(sys.platform == 'win32' and sys.maxsize > 2**32 and
            os.environ.get('PROCESSOR_ARCHITECTURE') == 'AMD64', 'Use native Windows x64 Python')
    return Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS'


def check_drivers(plan, root, wine):
    ordinary(root, True)
    for arch in ARCHES:
        dll = root / arch / DLL
        ordinary(dll.parent, True)
        require(digest(dll) == plan['dll'][arch], f'Unexpected installed {arch} DLL. Keep the current setup.')
        if not wine:
            import winreg as reg
            key = 'SOFTWARE\\ODBC\\ODBCINST.INI\\' + DRIVER
            view = reg.KEY_WOW64_64KEY if arch == 'x64' else reg.KEY_WOW64_32KEY
            with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, key, 0, reg.KEY_READ | view) as handle:
                value, kind = reg.QueryValueEx(handle, 'Driver')
                require(kind == reg.REG_SZ and Path(value) == dll, f'Unexpected {arch} registration')
        print('Verified', arch, plan['dll'][arch], flush=True)


def classify(route, case, arch, code, text, version):
    """Never count an unsupported operation or a terminated child as a pass."""
    if code is None:
        return 'TIMEOUT'
    if code:
        return 'EXIT 0x%08X' % (code & 0xffffffff)
    bits = 64 if arch == 'x64' else 32
    if case in ('W', 'A', 'WA'):
        markers = [f'client={bits} mode={case} expected={version}', 'PASS version bytes and installed DLL']
        for mode in case:
            length = len(version) * (2 if mode == 'W' else 1)
            markers.append(f'{mode} bytes={length} version={version}')
    else:
        markers = [f'PASS exact DLL bits={bits} route={route} case={case}', 'PASS isolated client cleanup']
        if case in RELEASES:
            markers += ['PASS restored sizes 2 3 and reused statements 17 23']
            if case == 'explicit':
                markers += ['STEP explicit detach']
            elif 'STEP explicit detach' in text:
                return 'WRONG RELEASE'
        else:
            markers += [f'W bytes={2*len(version)} version={version}']
            if route == 'manager':
                markers += ['STEP SQLGetInfo SQL_ODBC_VER', 'ODBC bytes=']
    if 'FAIL' in text or any(marker not in text for marker in markers):
        return 'INCOMPLETE'
    return 'PASS'


def run_case(plan, root, arch, route, case, work, wine):
    exe = HERE / arch / ('manager.exe' if case in RELEASES or case == 'info' else 'version.exe')
    require(digest(exe) == plan['files'][arch + '/' + exe.name], 'Test client changed')
    parts = [int(x) for x in plan['package'].split('-', 1)[0].split('.')]
    version = '%02d.%02d.%04d' % tuple(parts)
    dll = root / arch / DLL
    require(digest(dll) == plan['dll'][arch], 'Installed DLL changed')
    name = str(PureWindowsPath('C:/Program Files/SQLiteODBC-CIS') / arch / DLL) if wine else str(dll)
    command = [exe, name]
    if wine:
        command.insert(0, wine[arch])
    if exe.name == 'manager.exe':
        command.append(route)
    command += [case, version]
    print('START', arch, route, case, flush=True)
    start = time.monotonic()
    # A private file avoids pipe handles inherited by Wine services.
    with tempfile.TemporaryFile() as stream:
        try:
            code = subprocess.run(command, cwd=work, stdin=subprocess.DEVNULL,
                                  stdout=stream, stderr=subprocess.STDOUT, timeout=20).returncode
        except subprocess.TimeoutExpired:
            code = None
        stream.seek(0)
        text = stream.read().decode('utf-8', 'replace').replace('\r', '')
    print(text.rstrip(), flush=True)
    result = classify(route, case, arch, code, text, version)
    print('RESULT', arch, route, case, result, '%.2fs' % (time.monotonic() - start), flush=True)
    return result


def exercise(pin, wine):
    plan = verify(HERE, pin)
    root = installation(wine)
    print('Plan', pin, 'package', plan['package'], 'commit', plan['commit'])
    if not wine:
        import ctypes
        print('Windows build', sys.getwindowsversion().build, 'Python', sys.version.split()[0])
        if ctypes.WinDLL('shell32').IsUserAnAdmin():
            print('WARNING Administrator session accepted. Standard-user access is untested.')
    check_drivers(plan, root, wine)
    issues = []
    with tempfile.TemporaryDirectory(prefix='cis-manager-') as temp:
        for arch in ARCHES:
            for route, case in CASES:
                result = run_case(plan, root, arch, route, case, temp, wine)
                if result != 'PASS':
                    issues.append((arch, route, case, result))
    check_drivers(plan, root, wine)
    verify(HERE, pin)
    total = len(ARCHES) * len(CASES)
    print('Completed', total, 'isolated cases. Passed', total - len(issues))
    for problem in issues:
        print('OPEN', *problem)
    if issues:
        print('Review the individual results. Do not reinstall or repeat a failed child manually.')
        return 2
    print('PASS all isolated cases')
    return 0


def run(args):
    from contextlib import redirect_stderr, redirect_stdout

    logs = HERE / 'logs'
    logs.mkdir(exist_ok=True)
    ordinary(logs, True)
    path = logs / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ') + '.log')
    print('Log', path, flush=True)

    class Tee:
        def write(self, text):
            stream.write(text)
            return console.write(text)

        def flush(self):
            stream.flush()
            console.flush()

    console = sys.stdout
    with path.open('x', encoding='utf-8', buffering=1) as stream, redirect_stdout(Tee()), redirect_stderr(Tee()):
        try:
            wine = None
            if args.wine:
                wine = {'x64': args.wine64.resolve(strict=True), 'x86': args.wine.resolve(strict=True)}
            return exercise(args.pin, wine)
        except (Exception, KeyboardInterrupt) as exc:
            traceback.print_exc(file=stream)
            if getattr(exc, 'winerror', None) in (32, 33, 170, 1224):
                print('File in use:', getattr(exc, 'filename', None) or 'test input')
                print('Save your work, close the application using it and retry this command.')
            elif isinstance(exc, FileNotFoundError):
                print('A required test file, installation or registration is missing.')
                print('Keep the installed version and check the kit before retrying.')
            elif isinstance(exc, PermissionError):
                print('Access denied. Check read and log folder permissions.')
            elif isinstance(exc, KeyboardInterrupt):
                print('Cancelled by the operator.')
            else:
                print('STOP', str(exc))
            print('Details in', path)
            return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='action', required=True)
    build = modes.add_parser('prepare')
    build.add_argument('package', type=Path)
    build.add_argument('pin', help='Trusted SHA-256 of the combined SHA256SUMS')
    build.add_argument('output', type=Path)
    check = modes.add_parser('verify')
    start = modes.add_parser('run')
    for action in (check, start):
        action.add_argument('pin', help='Trusted SHA-256 of manager.json')
    start.add_argument('--wine', type=Path, help='32-bit loader in an existing private test environment')
    start.add_argument('--wine64', type=Path)
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        parser.error('Use Python -I -B')
    if args.action == 'prepare':
        prepare(args.package, args.pin, args.output)
        return 0
    if args.action == 'verify':
        verify(HERE, args.pin)
        print('PASS manager test kit')
        return 0
    if bool(args.wine) != bool(args.wine64):
        parser.error('Supply both Wine loaders')
    return run(args)


if __name__ == '__main__':
    sys.exit(main())
