"""Keep live named ODBC readers on their selected two-file snapshots."""
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import traceback

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def exercise(folder, tool, api, name, save):
    from test_engine_options import scalar
    from test_virtual_catalog import denied, grants

    root = folder / 'images'
    root.mkdir(mode=0o700)
    main, stock = folder / 'parts.db', folder / 'stock.db'
    profile = dict(grants(('main', 'Parts', 'SELECT,UPDATE'), ('inv', 'Stock', 'SELECT,UPDATE')),
                   AccessControl='2', Access1SelectColumns='id,price', Access1UpdateColumns='price',
                   Access2SelectColumns='id,qty', Access2UpdateColumns='qty',
                   MultiFile='1', MainMode='RO', FileCount='1', File1Alias='inv', File1Mode='RO')

    def snapshot(action, *args):
        result = subprocess.run([tool, action, root, *args], capture_output=True, timeout=45)
        require(result.returncode == 0, (action, result.returncode, result.stderr))
        return result.stdout.decode('utf-8').strip()

    def publish(version, price, qty):
        for path, table, field, value in [(main, 'Parts', 'price', price), (stock, 'Stock', 'qty', qty)]:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute(f'CREATE TABLE IF NOT EXISTS {table}(id INTEGER PRIMARY KEY, {field} INTEGER, secret TEXT)')
                db.execute(f'INSERT OR REPLACE INTO {table} VALUES(1, ?, ?)', (value, version))
        snapshot('create', version, f'main={main}', f'inv={stock}')
        snapshot('publish', version)
        print('Published', version, price, qty, flush=True)

    def current(version):
        selected = Path(snapshot('current'))
        require(selected == root / ('set-' + version), f'Unexpected CURRENT {selected}')
        return selected

    def select(selected):
        save(dict(profile, Database=str(selected / 'db-main.db'), File1Path=str(selected / 'db-inv.db')))
        print('Selected', selected.name, 'RO/RO AccessControl=2', flush=True)

    def check(db, version, phase):
        expected = {'a': '22', 'b': '39'}[version]
        query = 'SELECT price*qty FROM main.Parts JOIN inv.Stock USING(id)'
        value = scalar(api, db, query)
        require(value == expected, f'{phase}: expected {expected}, got {value}')
        for table, field in [('main.Parts', 'price'), ('inv.Stock', 'qty')]:
            denied(api, db, f'SELECT secret FROM {table}')
            denied(api, db, f'SELECT * FROM {table}', prepared=True)
            # UPDATE is granted on this column. The file mode must still win.
            denied(api, db, f'UPDATE {table} SET {field}=99', state='25006')
        require(scalar(api, db, query) == expected, 'Reader unusable after refusal')
        print('PASS', phase, version, value, 'both catalogs SELECT 42501 UPDATE 25006', flush=True)

    publish('a', 11, 2)
    select(current('a'))
    with api.opened(name, login=True) as first:
        check(first, 'a', 'initial')
        publish('b', 13, 3)
        second = current('b')
        with api.opened(name, login=True) as fixed:
            check(fixed, 'a', 'fixed DSN after publication')
        select(second)
        with api.opened(f'DSN={name};') as next_reader:
            check(first, 'a', 'old reader after switch')
            check(next_reader, 'b', 'new reader')
            snapshot('rollback')
            restored = current('a')
            with api.opened(name, login=True) as fixed:
                check(fixed, 'b', 'fixed DSN after rollback')
            select(restored)
            with api.opened(name, login=True) as last:
                check(last, 'a', 'reconnected')
                check(next_reader, 'b', 'second reader after rollback')
                check(first, 'a', 'first reader after rollback')
    for version in ('a', 'b'):
        snapshot('verify', version)
    print('PASS both manifests and images verified')


def windows(folder):
    import winreg as reg
    from test_cursor_values import CursorAPI
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import verified_live_driver
    from transition_windows import DRAFT11, digest

    require(C.WinDLL('kernel32').GetDriveTypeW(C.c_wchar_p(folder.anchor)) == 3, 'Local fixed drive required')
    dll = verified_live_driver(DRAFT11.name, 'cis-snapshot.exe')
    tool = dll.with_name('cis-snapshot.exe')
    print('cis-snapshot SHA256', digest(tool))
    api = CursorAPI(C.WinDLL('odbc32.dll'), 'W', False)
    with user_dsn(reg, folder / 'images/set-a/db-main.db', dll, 0, 0, 0) as name:
        print('Temporary User DSN', name, flush=True)
        path = ODBC_INI + '\\' + name

        def save(profile):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, path, 0, reg.KEY_READ | reg.KEY_SET_VALUE) as key:
                for field, value in profile.items():
                    reg.SetValueEx(key, field, 0, reg.REG_SZ, value)
                for field, value in profile.items():
                    require(reg.QueryValueEx(key, field)[0] == value, f'Wrong saved {field}')

        exercise(folder, tool, api, name, save)
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, path):
            raise RuntimeError('Temporary DSN remains')
    except FileNotFoundError:
        pass
    with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + r'\ODBC Data Sources') as key:
        try:
            reg.QueryValueEx(key, name)
        except FileNotFoundError:
            print('PASS temporary DSN removed', name)
        else:
            raise RuntimeError('Temporary DSN listing remains')


def linux(folder, package):
    from unittest.mock import patch
    from test_cursor_values import CursorAPI

    driver, = package.glob('sqlite3odbc-cis-*.so')
    ini = folder / '.odbc.ini'
    name = 'SnapshotTest'

    # Plain file edits leave cached entries in this process on unixODBC 2.3.12.
    write = C.CDLL('libodbcinst.so.2').SQLWritePrivateProfileString
    write.argtypes = [C.c_char_p] * 4
    write.restype = C.c_int

    def save(profile):
        for field, value in dict(profile, Driver=str(driver)).items():
            require(write(name.encode(), field.encode(), value.encode(), bytes(ini)), f'Cannot save {field}')

    with patch.dict(os.environ, HOME=str(folder), ODBCSYSINI=str(folder),
                    ODBCINI=str(ini), ODBCINSTINI='odbcinst.ini'):
        api = CursorAPI(C.CDLL(str(package / 'libodbc.so.2')), 'W', False)
        exercise(folder, package / 'cis-snapshot', api, name, save)


def verify_kit(pin):
    manifest = (HERE / 'TEST-SHA256SUMS').read_bytes()
    require(sha256(manifest).hexdigest() == pin, 'Wrong test manifest')
    files = set()
    for line in manifest.decode('ascii').splitlines():
        expected, name = line.split('  ', 1)
        require(Path(name).name == name and name.endswith('.py'), 'Invalid script name')
        require(sha256((HERE / name).read_bytes()).hexdigest() == expected, f'Changed {name}')
        files.add(name)
    require(files == {p.name for p in HERE.glob('*.py')}, 'Wrong script inventory')
    print('PASS test manifest', pin, len(files), 'files')


def main():
    run = HERE / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    run.mkdir(parents=True)
    log = run / 'snapshot-dsn.log'
    print(log, flush=True)
    with log.open('x', encoding='utf-8', buffering=1) as out, redirect_stdout(out), redirect_stderr(out):
        try:
            if os.name == 'nt':
                require(sys.flags.isolated and len(sys.argv) == 2, 'Use -I and supply the manifest hash')
                verify_kit(sys.argv[1])
                sys.path.append(str(HERE))
            with tempfile.TemporaryDirectory(prefix='cis-dsn-') as tmp:
                folder = Path(tmp).resolve()
                if os.name == 'nt':
                    try:
                        windows(folder)
                    finally:
                        images = folder / 'images'
                        if images.exists():
                            shutil.copytree(images, run / 'images', copy_function=shutil.copyfile)
                            for file in images.rglob('*'):
                                if file.is_file():
                                    copy = run / 'images' / file.relative_to(images)
                                    require(copy.read_bytes() == file.read_bytes(), f'Copy mismatch {file.name}')
                                    # Remove the Windows read-only flag only on the temporary originals.
                                    file.chmod(0o600)
                            print('PASS snapshot evidence copied')
                else:
                    linux(folder, Path(sys.argv[1]).resolve())
            print('PASS snapshot DSN A-B-A')
        except Exception:
            traceback.print_exc()
            print('FAIL snapshot DSN')
            raise
    print('PASS snapshot DSN A-B-A')


if __name__ == '__main__':
    main()
