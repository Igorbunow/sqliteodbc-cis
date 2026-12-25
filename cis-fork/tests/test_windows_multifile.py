"""Check the installed Files editor and catalogs on a disposable Windows User DSN."""
from contextlib import closing
import ctypes as C
import sqlite3
import subprocess

from test_cursor_values import CursorAPI, require
from test_engine_options import scalar
from test_virtual_catalog import (ACCESS_PROFILE, ACCESS_SCHEMA, COLUMN_PROFILE, COLUMN_SCHEMA,
                                  VIEW_PROFILE, column_access, denied, managed_views,
                                  multifile_catalogs, table_access)
from test_windows_odbc import ODBC_INI, user_dsn
from test_windows_trace import dialog


def view_editor(reg, name, stock, ref, clients):
    profile = {'MultiFile': '1', 'MainMode': 'RW', 'FileCount': '2',
               'File1Path': str(stock), 'File1Alias': 'inv', 'File1Mode': 'RO',
               'File2Path': str(ref), 'File2Alias': 'ref', 'File2Mode': 'RO',
               **VIEW_PROFILE, 'View2Types': 'AUTO', 'ViewsOnly': '1'}
    keypath = ODBC_INI + '\\' + name
    with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_SET_VALUE) as key:
        for field, value in profile.items():
            if not field.startswith('View2') and field != 'ViewsOnly':
                reg.SetValueEx(key, field, 0, reg.REG_SZ, '1' if field == 'ViewCount' else value)
    message = (f'{name}\nFiles: "List selected views only" should be off. Click "Views...".\n'
               'Keep PriceBook unchanged. Click Add, then enter the following three fields:\n'
               'Inventory\nSELECT qty FROM inv.Stock\nAUTO\n'
               'Click OK. Check "List selected views only", then click "Test all".\n'
               'Check Actual shows RW for main and RO for inv and ref. Click OK.')
    dialog(name, message, True, 'Views - temporary User DSN')
    with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_READ | reg.KEY_SET_VALUE) as key:
        for field, expected in profile.items():
            actual = reg.QueryValueEx(key, field)[0]
            if field in ('View2SQL', 'View2Types'):
                actual = ' '.join(actual.split()).upper()
                expected = expected.upper()
            require(actual == expected, f'Unexpected saved {field}: {actual!r}')
        print('PASS Files editor saved both views and flat listing', name)
        for flat in (True, False):
            if not flat:
                reg.SetValueEx(key, 'ViewsOnly', 0, reg.REG_SZ, '0')
            for lib, mode, direct in clients:
                api = CursorAPI(lib, mode, direct)
                for login in (True, False):
                    with api.opened(name if login else f'DSN={name};DecimalTypes=0;', login=login) as db:
                        managed_views(api, lib, db, flat, True)
                        require(scalar(api, db, 'SELECT qty FROM Inventory') == '2', 'Editor view result')
                    print('PASS Windows views', 'flat' if flat else 'catalogs',
                          'direct' if direct else 'manager', mode, 'SQLConnect' if login else 'SQLDriverConnect')
        reg.SetValueEx(key, 'ViewCount', 0, reg.REG_SZ, '0')


def access_editor(reg, name, main, stock, ref, clients):
    with closing(sqlite3.connect(main)) as db, db:
        db.executescript(ACCESS_SCHEMA)
    profile = {'MultiFile': '1', 'MainMode': 'RW', 'FileCount': '2',
               'File1Path': str(stock), 'File1Alias': 'inv', 'File1Mode': 'RO',
               'File2Path': str(ref), 'File2Alias': 'ref', 'File2Mode': 'RO',
               **VIEW_PROFILE, 'View2Types': 'AUTO', 'ViewsOnly': '0',
               **ACCESS_PROFILE, 'IncrementalBlob': '1'}
    keypath = ODBC_INI + '\\' + name
    with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_SET_VALUE) as key:
        for field, value in profile.items():
            if field != 'AccessControl':
                reg.SetValueEx(key, field, 0, reg.REG_SZ, value)
    for active in (True, False):
        action = 'Check' if active else 'Uncheck'
        message = (f'{name}\nOpen Access. Verify nine grants, from main.Parts to main.Archive.\n'
                   f'{action} "Restrict table access on reconnect". Click OK.')
        dialog(name, message, True, 'Access - temporary User DSN')
        profile['AccessControl'] = str(int(active))
        with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath) as key:
            for field, expected in profile.items():
                actual = reg.QueryValueEx(key, field)[0]
                require(actual == expected, f'Access profile {field}: {actual!r}')
        for lib, mode, direct in clients:
            api = CursorAPI(lib, mode, direct)
            for login in (True, False):
                extra = 'AccessControl=0;Database=:memory:;' if active else 'AccessControl=1;'
                with api.opened(name if login else f'DSN={name};{extra}', login=login) as db:
                    if active:
                        table_access(api, lib, db, True)
                    else:
                        require(scalar(api, db, 'SELECT id FROM Private') == '41', 'Disabled grants')
                print('PASS Windows Access', 'on' if active else 'off',
                      'direct' if direct else 'manager', mode, 'SQLConnect' if login else 'SQLDriverConnect')
    with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_SET_VALUE) as key:
        reg.SetValueEx(key, 'ViewCount', 0, reg.REG_SZ, '0')


def column_editor(reg, name, main, stock, ref, clients):
    with closing(sqlite3.connect(main)) as db, db:
        db.executescript(ACCESS_SCHEMA + COLUMN_SCHEMA)
    profile = {'MultiFile': '1', 'MainMode': 'RW', 'FileCount': '2',
               'File1Path': str(stock), 'File1Alias': 'inv', 'File1Mode': 'RO',
               'File2Path': str(ref), 'File2Alias': 'ref', 'File2Mode': 'RO',
               **VIEW_PROFILE, 'View2Types': 'AUTO', 'ViewsOnly': '0',
               **COLUMN_PROFILE, 'IncrementalBlob': '1'}
    keypath = ODBC_INI + '\\' + name
    with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_SET_VALUE) as key:
        for field, value in profile.items():
            if not field.startswith('Access8'):
                reg.SetValueEx(key, field, 0, reg.REG_SZ, '7' if field == 'AccessCount' else value)
    for adding in (True, False):
        message = (f'{name}\nAccess: leave "Restrict table access on reconnect" checked.\n'
                   'Click "Edit rules...". Choose catalog main, table Items.\n')
        if adding:
            message += ('Check SELECT and UPDATE. Uncheck both "All columns" boxes.\n'
                        'On the left click id, title and price. On the right click only price.\n'
                        'Leave INSERT and DELETE off. Click OK in both windows.')
        else:
            message += ('Check that id, title, price are selected on the left and only price on the right.\n'
                        'Click "Clear rule" for Items. Keep other rules. Click OK in both windows.')
        dialog(name, message, True, 'Column rules - temporary User DSN')
        with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath) as key:
            for field, expected in profile.items():
                if not adding and field.startswith('Access8'):
                    try:
                        remaining = reg.QueryValueEx(key, field)[0]
                    except FileNotFoundError:
                        continue
                    # Some ODBC installers clear the value instead of removing its name.
                    require(remaining == '', f'Removed rule retained {field}')
                    continue
                actual = reg.QueryValueEx(key, field)[0]
                if not adding and field == 'AccessCount':
                    expected = '7'
                require(actual == expected, f'Column rule {field}: {actual!r}')
        for lib, mode, direct in clients:
            api = CursorAPI(lib, mode, direct)
            for login in (True, False):
                route = name if login else f'DSN={name};AccessControl=0;Access8SelectColumns=*;'
                with api.opened(route, login=login) as db:
                    if adding:
                        column_access(api, lib, db, True)
                    else:
                        denied(api, db, 'SELECT price FROM Items')
                        require(scalar(api, db, 'SELECT Total FROM PriceBook') == '22', 'Other grants changed')
                print('PASS Windows column rule', 'saved' if adding else 'removed',
                      'direct' if direct else 'manager', mode, 'SQLConnect' if login else 'SQLDriverConnect')
    with closing(sqlite3.connect(main)) as db:
        require(db.execute('SELECT * FROM Items').fetchall() == [(1, 'R1', 11, 7, bytes.fromhex('ABCD'))],
                'Unexpected Items changes')
    with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_SET_VALUE) as key:
        reg.SetValueEx(key, 'AccessControl', 0, reg.REG_SZ, '0')
        reg.SetValueEx(key, 'ViewCount', 0, reg.REG_SZ, '0')


def published(reg, name, dll, main, stock, ref, clients, version):
    from test_snapshot import verify

    for arch in ('x86', 'x64'):
        tool = dll.parents[1] / arch / 'cis-snapshot.exe'
        verify(tool, version, full=True)
        print('PASS installed cis-snapshot', arch, flush=True)

    root = main.parent / 'Snapshots'
    root.mkdir()

    def snapshot(*args):
        result = subprocess.run([tool, *args], capture_output=True, timeout=30)
        require(result.returncode == 0, (args, result.returncode, result.stderr))
        return result.stdout.decode('utf-8').strip()

    snapshot('create', root, 'cad', f'main={main}', f'inv={stock}')
    snapshot('publish', root, 'cad')
    active = root / 'set-cad'
    require(snapshot('current', root).replace('\\', '/') == active.as_posix(), 'Unexpected published path')
    path = ODBC_INI + '\\' + name

    def save(fields):
        with reg.OpenKey(reg.HKEY_CURRENT_USER, path, 0, reg.KEY_SET_VALUE) as key:
            for key_name, value in fields.items():
                reg.SetValueEx(key, key_name, 0, reg.REG_SZ, str(value))

    save({'MultiFile': 1, 'MainMode': 'RO', 'Database': active / 'db-main.db',
          'FileCount': 1, 'File1Alias': 'inv', 'File1Mode': 'RO', 'File1Path': active / 'db-inv.db'})
    for lib, mode, direct in clients:
        api = CursorAPI(lib, mode, direct)
        for login in (True, False):
            with api.opened(name if login else f'DSN={name};', login=login) as db:
                require(scalar(api, db, 'SELECT price*qty FROM main.Parts JOIN inv.Stock USING(id)') == '22',
                        'Wrong snapshot join')
                for sql in ('UPDATE main.Parts SET price=23', 'UPDATE inv.Stock SET qty=7'):
                    with api.handle(3, db) as st:
                        api.expect_state(st, api.exec(st, api.inbuf(sql), -3), '25006')
            print('PASS published RO join', 'direct' if direct else 'manager', mode,
                  'SQLConnect' if login else 'SQLDriverConnect')
    snapshot('verify', root, 'cad')
    save({'Database': main, 'MainMode': 'RW', 'File1Path': stock, 'FileCount': 2,
          'File2Alias': 'ref', 'File2Path': ref, 'File2Mode': 'RO'})


def installed(dll, log, views=False, access=False, columns=False, snapshots=None):
    import winreg as reg

    folder = log / 'Files'
    folder.mkdir()
    main, stock, ref = [folder / (name + '.db') for name in ('Main', 'Stock', 'Reference')]
    for path, sql in [
        (main, 'CREATE TABLE Parts(price INTEGER, id INTEGER); INSERT INTO Parts VALUES(11, 1);'
               'CREATE TABLE Search_data(n)'),
        (stock, 'CREATE TABLE Stock(qty INTEGER, id INTEGER); INSERT INTO Stock VALUES(2, 1);'
                'CREATE TABLE Parts(item TEXT, extended AS (length(item)))'),
        (ref, 'CREATE TABLE Parts(code TEXT PRIMARY KEY); CREATE TABLE OnlyRef(code TEXT PRIMARY KEY)'),
    ]:
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript(sql)
    subprocess.run([str(dll.with_name('sqlite3.exe')), '-batch', '-init', 'NUL', str(stock),
                    'CREATE VIRTUAL TABLE Search USING fts5(body)'], check=True, timeout=20)
    manager = C.WinDLL('odbc32.dll')
    with user_dsn(reg, main, dll, 0, 0, 0) as name:
        clients = [(C.WinDLL(str(dll)), 'W', True), (manager, 'W', False), (manager, 'A', False)]
        if snapshots:
            published(reg, name, dll, main, stock, ref, clients, snapshots)
        elif columns:
            column_editor(reg, name, main, stock, ref, clients)
        elif access:
            access_editor(reg, name, main, stock, ref, clients)
        elif views:
            view_editor(reg, name, stock, ref, clients)
        else:
            message = (f'{name}\nFiles tab: check "Use multiple files". Click "Add files...".\n'
                       f'In {folder}\nselect Reference.db and Stock.db together. Leave Main.db alone.\n'
                       'Keep the default aliases and modes. Click "Test all".\n'
                       'Check Actual shows RW for main and RO for both other files. Click OK.')
            dialog(name, message, True, 'Files - temporary User DSN')
            keypath = ODBC_INI + '\\' + name
            with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_READ | reg.KEY_SET_VALUE) as key:
                def read(field):
                    return reg.QueryValueEx(key, field)[0]

                require((read('MultiFile'), read('FileCount'), read('MainMode')) == ('1', '2', 'RW'),
                        'Expected two attachments and writable main')
                aliases = {}
                for slot in ('File1', 'File2'):
                    path = read(slot + 'Path')
                    require(read(slot + 'Mode') == 'RO', f'Expected RO for {slot}')
                    aliases[path] = read(slot + 'Alias')
                require(set(aliases) == {str(stock), str(ref)} and set(aliases.values()) == {'db1', 'db2'},
                        'Wrong file selection or aliases')
                print('PASS Files editor', name, 'main RW, two RO files')
                api = CursorAPI(manager, 'W', False)
                with api.opened(name, login=True) as db:
                    require(scalar(api, db, f'SELECT qty FROM "{aliases[str(stock)]}".Stock') == '2',
                            'Saved selection did not reconnect')
                for slot in ('File1', 'File2'):
                    alias = 'inv' if read(slot + 'Path') == str(stock) else 'ref'
                    reg.SetValueEx(key, slot + 'Alias', 0, reg.REG_SZ, alias)
        for lib, mode, direct in clients:
            api = CursorAPI(lib, mode, direct)
            for login in (True, False):
                with api.opened(name if login else f'DSN={name};DecimalTypes=0;', login=login) as db:
                    multifile_catalogs(api, lib, db, True)
                    api.sql(db, 'BEGIN')
                    api.sql(db, 'UPDATE main.Parts SET price=23')
                    with api.handle(3, db) as st:
                        sql = 'UPDATE inv.Stock SET qty=7'
                        api.expect_state(st, api.exec(st, api.inbuf(sql), -3), '25006')
                    api.sql(db, 'ROLLBACK')
                    require(scalar(api, db, 'SELECT price*qty FROM main.Parts JOIN inv.Stock USING(id)') == '22',
                            'Join or rollback failed')
                print('PASS Files catalogs and rollback', 'direct' if direct else 'manager',
                      mode, 'SQLConnect' if login else 'SQLDriverConnect')
    for path in (main, stock, ref):
        with closing(sqlite3.connect(path)) as db:
            require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Database integrity')
    if snapshots:
        print('PASS Windows snapshots, six catalog paths and temporary User DSN cleanup')
    else:
        print('PASS Windows Files editor, six catalog paths and temporary User DSN cleanup')
