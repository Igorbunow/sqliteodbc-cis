"""Check the installed Files editor and catalogs on a disposable Windows User DSN."""
from contextlib import closing
import ctypes as C
import sqlite3
import subprocess

from test_cursor_values import CursorAPI, require
from test_engine_options import scalar
from test_virtual_catalog import multifile_catalogs
from test_windows_odbc import ODBC_INI, user_dsn
from test_windows_trace import dialog


def installed(dll, log):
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
        for lib, mode, direct in [(C.WinDLL(str(dll)), 'W', True), (manager, 'W', False),
                                  (manager, 'A', False)]:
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
    print('PASS Windows Files editor, six catalog paths and temporary User DSN cleanup')
