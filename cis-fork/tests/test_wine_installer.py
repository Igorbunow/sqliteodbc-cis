"""Exercise the actual combined installer only in new temporary Wine prefixes."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from test_engine_features import digest, require
from test_windows_package import check, SETUP, PACKAGE, DOCS

HERE = Path(__file__).resolve().parent
NAME = 'SQLite3 ODBC Driver (CIS fork)'
ODBC = r'HKLM\Software\ODBC\ODBCINST.INI'
KEY = ODBC + '\\' + NAME
ENTRY = r'HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS'
DSN = r'HKCU\Software\ODBC\ODBC.INI\CIS_Disposable_Test'
WINROOT = r'C:\Program Files\SQLiteODBC-CIS'
TARGETS = (('x86', 8, 'i686', 32), ('x64', 16, 'x86_64', 64))
OPTIONS = ((1, 'sqlite3.exe'), (1, 'cis-snapshot.exe'), (2, 'cis-dbc-gui.exe'), (4, 'cis-dbc.exe'))


def exercise(package, work, wine, wine64, server, x86_only=False, express=False):
    targets = TARGETS[:1] if x86_only else TARGETS
    view = 32 if x86_only else 64
    if x86_only:
        wine64 = wine
    prefix = work / 'prefix'
    prefix.mkdir()
    env = dict(os.environ, HOME=str(work), TMPDIR=str(work), WINEARCH='win32' if x86_only else 'win64',
               WINEPREFIX=str(prefix), WINESERVER=server, WINEDEBUG='fixme-all',
               WINEDLLOVERRIDES='winemenubuilder.exe,mscoree,mshtml,winebus.sys,wineusb.sys,'
                               'winealsa.drv,winepulse.drv,winex11.drv,winewayland.drv,winebluetooth.sys=d')
    for variable in ('DISPLAY', 'WAYLAND_DISPLAY', 'XAUTHORITY', 'DBUS_SESSION_BUS_ADDRESS'):
        env.pop(variable, None)
    root = prefix / 'drive_c/Program Files/SQLiteODBC-CIS'
    if express:
        from test_win32_abi import fixture, metrics, readback
        fixture(work / "abi.db")
        shutil.copyfile(package / 'x64/sqlite3odbc-cis.dll', work / 'sqlite3odbc-cis.dll')
        subprocess.run(['x86_64-w64-mingw32-gcc', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-static-libgcc', HERE / 'win32_abi.c', '-ladvapi32',
                        '-o', work / 'probe.exe'], check=True)
        targets = ()
    for arch, _, compiler, _ in targets:
        subprocess.run([compiler + '-w64-mingw32-gcc', '-municode', '-static-libgcc', '-Wall',
                        '-Wextra', '-Werror', '-o', work / (arch + '.exe'),
                        HERE / 'windows_installed.c', '-lodbc32'], check=True)

    def run(*args, loader=wine, ok=True):
        # Wine services can inherit handles and outlive the requested process.
        # Pipes would wait for those services after the client has exited.
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            result = subprocess.run([loader, *args], env=env, cwd=work, timeout=100,
                                    stdout=out, stderr=err)
            out.seek(0)
            text = out.read().decode('ascii', errors='replace')
            if ok and result.returncode:
                err.seek(0)
                raise RuntimeError((args, result.returncode, text[-500:], err.read()[-500:]))
            return result.returncode, text

    def query(key, bits, name=None):
        option = ['/v', name] if name else []
        rc, text = run('reg', 'query', key, *option, f'/reg:{bits}', ok=False)
        require(rc in (0, 1), f'Unexpected reg exit {rc}')
        return text if not rc else ''

    def validate(mask):
        product = query(ENTRY, view)
        if not x86_only:
            require(not query(ENTRY, 32), 'Duplicate 32-bit uninstall entry')
        require(not query(ENTRY + '-x64', view), 'Legacy x64 uninstall entry')
        expected = set()
        if mask:
            require(re.search(rf'Components\s+REG_DWORD\s+{hex(mask)}\s', product) and
                    f'"{WINROOT}\\uninstall.exe"' in product and PACKAGE in product, product)
            expected.update(DOCS)
            if not mask & 6:
                expected -= {'DBC.md', 'EXPAT-LICENSE.txt'}
            require((root / 'uninstall.exe').stat().st_size > 0, 'Missing uninstaller')
            print('Installed uninstaller SHA256', digest(root / 'uninstall.exe'), flush=True)
        else:
            require(not product, 'Uninstall entry survived')
        for arch, flag, _, bits in targets:
            record = query(KEY, bits)
            listing = query(ODBC + r'\ODBC Drivers', bits, NAME)
            if mask & flag:
                dll = WINROOT + '\\' + arch + r'\sqlite3odbc-cis.dll'
                require(record.count(dll) == 2 and '03.80' in record and '0x1' in record and
                        'Installed' in listing, f'Wrong registration for {arch}')
                expected.add(f'{arch}/sqlite3odbc-cis.dll')
                expected.update(f'{arch}/{file}' for bit, file in OPTIONS if mask & bit)
                rc, text = run(work / (arch + '.exe'), dll, loader=wine if bits == 32 else wine64)
                require(f'PASS installed ODBC {bits}-bit' in text, text)
            else:
                require(not record and not listing, f'Stale {arch} registration')
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        require(actual == expected | ({'uninstall.exe'} if mask else set()), str(actual ^ expected))
        for name in expected:
            require(digest(root / name) == digest(package / name), f'Changed {name}')
        require('keep.db' in query(DSN, view), 'User DSN was changed')
        print('PASS mask', mask, 'files', len(actual), 'registry views and native ODBC clients', flush=True)

    def install(arch, options, mask):
        run(package / SETUP, '/S', f'/CISARCH={arch}', f'/CISCOMPONENTS={options}')
        validate(mask)

    def remove(bits, mask):
        run(root / 'uninstall.exe', '/S', f'/CISREMOVE={bits}')
        # NSIS starts a temporary copy before deleting its own executable.
        for _ in range(80):
            product = query(ENTRY, view)
            if (not mask and not root.exists()) or (mask and re.search(
                    rf'Components\s+REG_DWORD\s+{hex(mask)}\s', product)):
                break
            time.sleep(.15)
        time.sleep(.3)
        validate(mask)
        if not mask:
            require(not root.exists(), 'Empty install directory survived')

    def locked_removal():
        # Use a separate copy to synchronously observe the NSIS exit code.
        # The x86 DLL is encountered after shared files and all x64 programs.
        shutil.copyfile(root / 'uninstall.exe', work / 'remove.exe')
        (work / 'remove.cmd').write_bytes(('@echo off\r\nremove.exe /S /CISREMOVE=all _?=' +
                                           WINROOT + '\r\nexit /b %errorlevel%\r\n').encode('ascii'))
        with subprocess.Popen([wine, work / 'x86.exe', WINROOT + r'\x86\sqlite3odbc-cis.dll', 'hold'],
                              env=env, cwd=work, stderr=subprocess.DEVNULL) as holder:
            try:
                for _ in range(200):
                    if (work / 'held').exists():
                        break
                    require(holder.poll() is None, 'Could not lock the installed x86 DLL')
                    time.sleep(.1)
                require((work / 'held').exists(), 'Missing lock signal')
                rc, _ = run('cmd', '/c', 'remove.cmd', ok=False)
                require(rc == 2 and holder.poll() is None, f'Expected refusal with a locked file, got {rc}')
            finally:
                (work / 'release').touch()
                holder.wait(timeout=30)
        validate(31)
        run('cmd', '/c', 'remove.cmd')
        validate(0)
        require(not root.exists(), 'Final removal did not clean the product directory')
        print('PASS rollback while locked and full removal after closing the file', flush=True)

    def refuse(*options):
        rc, _ = run(package / SETUP, '/S', *options, ok=False)
        require(rc == 2, f'Expected refusal for {options}, got {rc}')

    subprocess.run([server, '-p60'], cwd=work, env=env, check=True)
    try:
        run('cmd', '/c', 'ver', loader=wine64)
        print('PASS private Wine prefix ready', env['WINEARCH'], flush=True)
        if express:
            sql = 'SELECT 9007199254740993;'
            output = run(package / 'x64/sqlite3.exe', '-batch', ':memory:', sql, loader=wine64)[1]
            require(output.strip() == '9007199254740993', 'x64 CLI lost integer precision')
            output = run(work / 'probe.exe', 'direct-W', '0', loader=wine64)[1]
            require('PASS direct-W StepAPI=0' in output, 'Missing x64 ODBC result')
            readback(work / 'abi.db')
            report, = work.glob('cis-metrics-*.csv')
            metrics(report)
            print('PASS x64 CLI and direct Unicode ODBC probe')
            return
        # This profile belongs only to the disposable prefix. It exercises
        # the version gate, not a genuine Windows 7 or Vista kernel.
        profile = r'HKCU\Software\Wine'
        run('reg', 'add', profile, '/v', 'Version', '/d', 'vista', '/f')
        require('6.0.' in run('cmd', '/c', 'ver')[1], 'Expected Wine Vista emulation')
        refuse('/CISARCH=native')
        require(not root.exists(), 'Old OS refusal left files')
        run('reg', 'add', profile, '/v', 'Version', '/d', 'win7', '/f')
        require('6.1.' in run('cmd', '/c', 'ver')[1], 'Expected Wine Windows 7 emulation')
        print('PASS Vista refusal, switching to Wine Windows 7 emulation')
        if not x86_only:
            subprocess.run(['x86_64-w64-mingw32-gcc', '-Wall', '-Wextra', '-Werror', '-static-libgcc',
                            '-I', HERE.parent / 'packaging', '-o', work / 'clock.exe',
                            HERE / 'windows_cli_clock.c'], check=True)
            _, text = run(work / 'clock.exe', loader=wine64)
            require('PASS shell FILETIME fallback and precise API dispatch' in text, text)
            print(text.strip())
        run('reg', 'add', DSN, '/v', 'Database', '/d', 'keep.db', '/f')
        refuse()
        refuse('/CISARCH=invalid')
        refuse('/CISARCH=arm64')
        refuse('/CISARCH=arm64+x86')
        refuse('/CISARCH=both', '/CISCOMPONENTS=8')
        if x86_only:
            for arch in ('x64', 'both', 'x64+x86'):
                refuse('/CISARCH=' + arch)
            validate(0)
            install('native', 7, 15)
            _, result = run(root / 'x86/sqlite3.exe', '-batch', '-init', 'NUL', ':memory:', 'SELECT 6*7;')
            require(result.strip() == '42', 'Wrong x86 CLI result')
            remove('all', 0)
            print('PASS x86-only setup, CLI, registered ODBC, architecture refusals and removal')
            return
        run('reg', 'add', ENTRY + '-x64', '/v', 'DisplayVersion', '/d', '0.7.0', '/reg:64', '/f')
        refuse('/CISARCH=x86')
        require('0.7.0' in query(ENTRY + '-x64', view), 'Changed legacy entry')
        run('reg', 'delete', ENTRY + '-x64', '/reg:64', '/f')
        run('reg', 'add', KEY, '/v', 'Setup', '/d', 'foreign.dll', '/reg:32', '/f')
        refuse('/CISARCH=both')
        require('foreign.dll' in query(KEY, 32), 'Changed partial registration')
        run('reg', 'delete', KEY, '/reg:32', '/f')
        require(not root.exists(), 'Refusal left an installation directory')
        # Registry entries may have gone away before the last directory
        # could be removed. Silent setup can reuse an empty directory only.
        root.mkdir()
        pending = root / 'uninstall.exe.cis-remove'
        pending.write_bytes(b'preserve')
        refuse('/CISARCH=x64', '/CISCOMPONENTS=0')
        require(pending.read_bytes() == b'preserve', 'Removed an unknown remnant')
        pending.unlink()
        install('x64', 0, 16)
        refuse('/CISARCH=x64', '/CISCOMPONENTS=0')
        foreign = root / 'x64/sqlite3.exe'
        foreign.write_bytes(b'preserve')
        refuse('/CISARCH=both', '/CISCOMPONENTS=1')
        require(foreign.read_bytes() == b'preserve', 'Replaced foreign file')
        foreign.unlink()
        validate(16)
        install('x86', 7, 31)
        revision, = [s[7:] for s in (package / 'build-info.txt').read_text().splitlines()
                     if s.startswith('commit=')]
        major, minor, patch = map(int, PACKAGE.split('-', 1)[0].split('.'))
        for arch, loader in (('x86', wine), ('x64', wine64)):
            dll = WINROOT + '\\' + arch + r'\sqlite3odbc-cis.dll'
            _, text = run(work / (arch + '.exe'), dll, 'identity', PACKAGE,
                          f'{major:02}.{minor:02}.{patch:04}', revision, loader=loader)
            require('PASS SQL_DRIVER_VER' in text, text)
            print(arch, text.strip())
        _, result = run(root / 'x64/sqlite3.exe', '-batch', '-init', 'NUL', '-cmd', '.timer on',
                        ':memory:', 'SELECT 6*7;', loader=wine64)
        require('42' in result.splitlines(), f'Wrong x64 CLI result {result!r}')
        print('PASS installed x64 CLI under Wine Windows 7 emulation')
        (work / 'images').mkdir()
        for arch, loader in (('x86', wine), ('x64', wine64)):
            run(root / arch / 'sqlite3.exe', '-batch', '-init', 'NUL', 'parts.db',
                'CREATE TABLE IF NOT EXISTS parts(id);INSERT INTO parts VALUES(1);', loader=loader)
            tool = root / arch / 'cis-snapshot.exe'
            run(tool, 'create', 'images', arch, 'parts=parts.db', loader=loader)
            run(tool, 'verify', 'images', arch, loader=loader)
            run(tool, 'publish', 'images', arch, loader=loader)
        run(root / 'x86/cis-snapshot.exe', 'rollback', 'images')
        _, active = run(root / 'x64/cis-snapshot.exe', 'current', 'images', loader=wine64)
        require(active.strip() == 'images/set-x86', 'Cross-architecture rollback')
        _, result = run(root / 'x64/sqlite3.exe', '-batch', '-init', 'NUL', '-readonly',
                        'images/set-x86/db-parts.db', 'SELECT count(*) FROM parts;', loader=wine64)
        require(result.strip() == '1', 'Unexpected rolled back snapshot')
        print('PASS installed snapshot creation, publication and rollback across x86 and x64')
        remove(2, 29)
        remove(4, 25)
        remove(1, 24)
        remove(8, 16)
        remove(16, 0)
        install('x86', 2, 10)
        install('x64', 4, 30)
        remove(16, 14)
        remove('all', 0)
        install('both', 7, 31)
        dll = root / 'x86/sqlite3odbc-cis.dll'
        staged = dll.with_name(dll.name + '.cis-remove')
        dll.rename(staged)
        refuse('/CISARCH=both', '/CISCOMPONENTS=7')
        require(staged.exists() and not dll.exists(), 'Silent setup changed an interrupted removal')
        staged.rename(dll)
        locked_removal()
        print('PASS combined setup, component changes, both removal orders and architecture refusal paths')
    finally:
        # Only the newly created isolated prefix belongs to this test.
        subprocess.run([server, '-k'], env=env, cwd=work, timeout=15, check=False)
        subprocess.run([server, '-w'], env=env, cwd=work, timeout=30, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--commit', required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--express-x64', action='store_true', help='Run the x64 CLI and DLL without setup')
    modes.add_argument('--x86-only', action='store_true', help='Use a pure 32-bit Wine prefix')
    parser.add_argument('--wine64', type=Path, help='Required for a Win64 prefix')
    for name in ('wine', 'wineserver'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    if not args.x86_only and not args.wine64:
        parser.error('--wine64 is required unless --x86-only is selected')
    package = args.package.resolve(strict=True)
    check(package, args.commit)
    with tempfile.TemporaryDirectory(prefix='cis-wine-') as tmp:
        exercise(package, Path(tmp).resolve(), *(str(p.resolve(strict=True))
                 for p in (args.wine, args.wine64 or args.wine, args.wineserver)),
                 x86_only=args.x86_only, express=args.express_x64)
