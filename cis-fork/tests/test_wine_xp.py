"""Test an already verified XP kit in two disposable, headless Wine prefixes."""
import argparse
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import time
import zipfile

import test_dbc_bigint as dbc
from test_engine_features import digest, require
from test_windows_xp import FILES

HERE = Path(__file__).resolve().parent
KEY = r'HKLM\Software\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS XP experimental)'
PRODUCT = r'HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS-XP'


def exercise(work, setup, args, x64):
    wine = args.wine
    prefix = work / 'prefix'
    prefix.mkdir()
    env = dict(os.environ, HOME=str(work), TMPDIR=str(work), WINEARCH='win64' if x64 else 'win32',
               WINEPREFIX=str(prefix), WINESERVER=str(args.wineserver), WINEDEBUG='fixme-all',
               WINEDLLOVERRIDES='winemenubuilder.exe,mscoree,mshtml,winebus.sys,wineusb.sys,'
                               'winealsa.drv,winepulse.drv,winex11.drv,winewayland.drv,winebluetooth.sys=d')
    for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'XAUTHORITY', 'DBUS_SESSION_BUS_ADDRESS'):
        env.pop(name, None)
    folder = ('Program Files (x86)' if x64 else 'Program Files') + r'\SQLiteODBC-CIS-XP'
    root = prefix / 'drive_c' / folder.replace('\\', '/')
    winroot = 'C:\\' + folder
    clients = [('x86', 'i686', wine, '32')]
    if x64:
        clients.append(('x64', 'x86_64', args.wine64, '64'))

    def run(*cmd, loader=wine, status=0):
        with tempfile.TemporaryFile() as output:
            rc = subprocess.run([loader, *cmd], cwd=work, env=env, timeout=100,
                                stdout=output, stderr=subprocess.STDOUT).returncode
            output.seek(0)
            text = output.read().decode('utf-8', 'replace')
            require(rc == status, f'{cmd} returned {rc}, expected {status}\n{text[-700:]}')
            return text

    def registered(present):
        status = 0 if present else 1
        run('reg', 'query', PRODUCT, '/reg:32', status=status)
        for cpu, _, loader, bits in clients:
            for field in ('Driver', 'Setup'):
                text = run('reg', 'query', KEY, '/v', field, '/reg:' + bits, loader=loader, status=status)
                if present:
                    require(winroot + '\\' + cpu + r'\sqlite3odbc-cis.dll' in text, text)

    subprocess.run([args.wineserver, '-p90'], env=env, cwd=work, check=True)
    try:
        run('cmd', '/c', 'ver')
        run(setup, '/S', status=2)
        require(not root.exists(), 'An unsupported system acquired XP files')
        run('reg', 'add', r'HKCU\Software\Wine', '/v', 'Version', '/d', 'winxp64' if x64 else 'winxp', '/f')
        version = run('cmd', '/c', 'ver', loader=clients[-1][2])
        require(('5.2.3790' if x64 else '5.1.2600') in version, version)
        registered(False)
        run(setup, '/S')
        run(setup, '/S', status=2)
        registered(True)
        require((root / 'x64').exists() == x64, 'Incorrect architecture selection')
        with zipfile.ZipFile(setup.with_suffix('.zip')) as portable:
            for cpu, triplet, loader, bits in clients:
                client = work / (cpu + '.exe')
                subprocess.run([triplet + '-w64-mingw32-gcc', '-municode', '-static-libgcc', '-Wall',
                                '-Wextra', '-Werror', '-DCIS_WINDOWS_XP=1', HERE / 'windows_installed.c',
                                '-lodbc32', '-o', client], check=True)
                run(client, winroot + '\\' + cpu + r'\sqlite3odbc-cis.dll', loader=loader)
                binaries = work / cpu
                binaries.mkdir()
                for name in FILES | {'check-xp.exe'}:
                    data = portable.read(f'{setup.stem}/{cpu}/{name}')
                    if name in FILES:
                        require(data == (root / cpu / name).read_bytes(), f'Installed {name} changed')
                    (binaries / name).write_bytes(data)
                run(binaries / 'check-xp.exe', 'xp', '3.53.4', loader=loader)
                db = cpu + '.db'
                sql = 'CREATE TABLE t(k); INSERT INTO t VALUES(9007199254740993); SELECT sqlite_version(),k FROM t;'
                text = run(binaries / 'sqlite3.exe', '-batch', '-bail', '-init', 'NUL', db, sql, loader=loader)
                require('3.53.4|9007199254740993' in text, text)
                images = cpu + '-images'
                (work / images).mkdir()
                snap = binaries / 'cis-snapshot.exe'
                run(snap, 'create', images, 'first', 'main=' + db, loader=loader)
                for action in ('verify', 'publish'):
                    run(snap, action, images, 'first', loader=loader)
                require('set-first' in run(snap, 'current', images, loader=loader), 'Missing snapshot')
                src, dst = cpu + '.dbc', cpu + '-copy.dbc'
                (work / src).write_bytes(dbc.DATA)
                run(binaries / 'cis-dbc.exe', src, '--field', *dbc.FIELD, '--output', dst, loader=loader)
                converted = dbc.table('A', '12').replace('>19<', '>20<')
                require((work / src).read_bytes() == dbc.DATA and (work / dst).read_bytes() ==
                        dbc.fixture(converted, dbc.table('B'), dbc.table('C', '4')), 'Wrong DBC conversion')
                print('PASS', env['WINEARCH'], bits, 'installed ODBC, portable DLL, SQLite, DBC and snapshot')

        # Run a copy synchronously so NSIS reports the refusal while a client holds the DLL.
        shutil.copyfile(root / 'uninstall.exe', work / 'remove.exe')
        (work / 'remove.cmd').write_bytes(('@echo off\r\nremove.exe /S _?=' + winroot +
                                           '\r\nexit /b %errorlevel%\r\n').encode('ascii'))
        with subprocess.Popen([wine, work / 'x86.exe', winroot + r'\x86\sqlite3odbc-cis.dll', 'hold'],
                              cwd=work, env=env, stderr=subprocess.DEVNULL) as holder:
            try:
                for _ in range(200):
                    if (work / 'held').exists():
                        break
                    require(holder.poll() is None, 'Cannot lock the driver')
                    time.sleep(.1)
                require((work / 'held').exists(), 'Missing lock signal')
                run('cmd', '/c', 'remove.cmd', status=2)
                require(holder.poll() is None, 'Lost the lock')
                registered(True)
            finally:
                (work / 'release').touch()
                holder.wait(timeout=30)
        run('cmd', '/c', 'remove.cmd')
        registered(False)
        require(not root.exists(), 'XP installation directory survived')
        print('PASS', env['WINEARCH'], 'OS and duplicate refusals, locked DLL and complete removal')
    finally:
        subprocess.run([args.wineserver, '-k'], env=env, cwd=work, timeout=15, check=False)
        subprocess.run([args.wineserver, '-w'], env=env, cwd=work, timeout=30, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    for tool in ('wine', 'wine64', 'wineserver'):
        parser.add_argument('--' + tool, type=Path, required=True)
    args = parser.parse_args()
    for name in ('wine', 'wine64', 'wineserver'):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    package = args.package.resolve(strict=True)
    setup, = package.glob('sqliteodbc-cis-windows-xp-experimental-*.exe')
    expected = [f'{digest(f)}  {f.name}' for f in (setup, setup.with_suffix('.zip'))]
    require((package / 'SHA256SUMS').read_text().splitlines() == expected, 'XP manifest mismatch')
    for x64 in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            exercise(Path(tmp), setup, args, x64)


if __name__ == '__main__':
    main()
