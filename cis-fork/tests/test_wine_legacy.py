"""Exercise a verified 98/2000 ZIP in disposable headless Wine x86 prefixes."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

import test_dbc_bigint as dbc
from test_engine_features import require
from test_windows_legacy import CHECK, DRIVER, PROFILES, verify

KEY = r'HKLM\Software\ODBC\ODBCINST.INI'
LIST = KEY + r'\ODBC Drivers'


def exercise(work, archive, profile, wine, server):
    prefix = work / 'prefix'
    prefix.mkdir()
    env = dict(os.environ, HOME=str(work), TMPDIR=str(work), WINEARCH='win32',
               WINEPREFIX=str(prefix), WINESERVER=str(server), WINEDEBUG='fixme-all',
               WINEDLLOVERRIDES='winemenubuilder.exe,mscoree,mshtml,winebus.sys,wineusb.sys,'
                               'winealsa.drv,winepulse.drv,winex11.drv,winewayland.drv,winebluetooth.sys=d')
    for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'XAUTHORITY', 'DBUS_SESSION_BUS_ADDRESS'):
        env.pop(name, None)
    root = prefix / 'drive_c' / 'CIS'
    driver = 'SQLite3 ODBC Driver (CIS ' + profile[3:] + ')'
    key = KEY + '\\' + driver

    def run(*command, status=0):
        # A Wine service can inherit a pipe beyond the lifetime of cmd.exe.
        with tempfile.TemporaryFile() as log:
            result = subprocess.run([wine, *command], cwd=root if root.exists() else work, env=env,
                                    timeout=120, stdout=log, stderr=subprocess.STDOUT)
            log.seek(0)
            text = log.read().decode('utf-8', 'replace')
        require(result.returncode == status, f'{command} returned {result.returncode}\n{text[-900:]}')
        return text

    def registered(present):
        status = 0 if present else 1
        run('reg', 'query', LIST, '/v', driver, status=status)
        run('reg', 'query', key, status=status)
        if present:
            for field in ('Driver', 'Setup'):
                if profile == 'win98' and field == 'Setup':
                    run('reg', 'query', key, '/v', field, status=1)
                else:
                    text = run('reg', 'query', key, '/v', field)
                    require('C:\\CIS\\' + DRIVER in text, text)

    subprocess.run([server, '-p120'], cwd=work, env=env, check=True)
    try:
        run('cmd', '/c', 'ver')
        root.mkdir()
        with zipfile.ZipFile(archive) as z:
            for name in PROFILES[profile]:
                (root / name).write_bytes(z.read(f'{archive.stem}/{profile}/{name}'))
        require('host()' in run(CHECK, 'install', status=1), 'Unexpected OS accepted')
        run('reg', 'add', r'HKCU\Software\Wine', '/v', 'Version', '/d', profile, '/f')
        version = run('cmd', '/c', 'ver')
        require(('4.10.' if profile == 'win98' else '5.0.') in version, version)
        # An empty Wine prefix may lack the list normally created by MDAC.
        run('reg', 'add', LIST, '/f')
        registered(False)
        require('direct W' in run(CHECK, 'direct'), 'Direct check did not complete')
        registered(False)
        run(CHECK, 'install')
        registered(True)
        run(CHECK, 'install', status=1)
        registered(True)
        require('manager A/W' in run(CHECK, 'manager'), 'Manager did not complete')
        run('reg', 'add', key, '/v', 'Other', '/d', 'keep', '/f')
        run(CHECK, 'remove', status=1)
        registered(True)
        run('reg', 'delete', key, '/v', 'Other', '/f')
        run(CHECK, 'remove')
        registered(False)
        run(CHECK, 'remove', status=1)
        require({p.name for p in root.iterdir()} == PROFILES[profile], 'Leftover test files')
        print('PASS', profile, 'direct W, manager A/W, Unicode, transaction, guards and removal')
        if profile == 'win2000':
            sql = ('PRAGMA journal_mode=WAL; CREATE TABLE t(k); INSERT INTO t VALUES(9007199254740993);'
                   'SELECT sqlite_version(), k FROM t;')
            text = run('sqlite3.exe', '-batch', '-bail', '-init', 'NUL', 'test.db', sql)
            require('wal' in text.splitlines() and '3.53.4|9007199254740993' in text, text)
            (root / 'images').mkdir()
            run('cis-snapshot.exe', 'create', 'images', 'first', 'main=test.db')
            for action in ('verify', 'publish'):
                run('cis-snapshot.exe', action, 'images', 'first')
            require('set-first' in run('cis-snapshot.exe', 'current', 'images'), 'Wrong snapshot')
            (root / 'in.dbc').write_bytes(dbc.DATA)
            run('cis-dbc.exe', 'in.dbc', '--field', *dbc.FIELD, '--output', 'out.dbc')
            converted = dbc.table('A', '12').replace('>19<', '>20<')
            require((root / 'in.dbc').read_bytes() == dbc.DATA and (root / 'out.dbc').read_bytes() ==
                    dbc.fixture(converted, dbc.table('B'), dbc.table('C', '4')), 'Wrong DBC conversion')
            print('PASS win2000 SQLite CLI, WAL, BIGINT, DBC and snapshot')
    finally:
        subprocess.run([server, '-k'], env=env, cwd=work, timeout=15, check=False)
        subprocess.run([server, '-w'], env=env, cwd=work, timeout=30, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--wine', type=Path, required=True)
    parser.add_argument('--wineserver', type=Path, required=True)
    args = parser.parse_args()
    archive = verify(args.folder.resolve(strict=True))
    for profile in PROFILES:
        with tempfile.TemporaryDirectory() as tmp:
            exercise(Path(tmp), archive, profile, args.wine.resolve(strict=True), args.wineserver.resolve(strict=True))
