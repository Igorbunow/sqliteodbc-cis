"""Verify per-connection SQLite Engine options on disposable databases and DSNs."""
import argparse
from contextlib import contextmanager
import ctypes as C
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import traceback
from unittest.mock import patch

from test_cursor_values import CursorAPI, DRIVER, I, P, ROOT, S, U, WIN, require
from test_engine_features import digest, installed, shell

# The mapping must fit the address space. File size limits remain 64-bit.
MMAP_MAX = 68719476736 if C.sizeof(P) == 8 else 2147418112
MMAP = min(4294967296, MMAP_MAX)
SETTINGS = dict(CacheSize='-4096', MmapSize=str(MMAP), TempStore='Memory',
                MaxSQLLength='256', MaxValueLength='512', MaxVariableNumber='2',
                WalAutoCheckpoint='7', JournalSizeLimit='8589934592')
PRAGMAS = ('cache_size', 'mmap_size', 'temp_store', 'wal_autocheckpoint', 'journal_size_limit')
EXPECTED = (-4096, MMAP, 2, 7, 8589934592)
INVALID = ('CacheSize=-2147483648', 'CacheSize=2147483648', 'CacheSize=1.5',
           'CacheSize={1;PRAGMA journal_mode=WAL}', 'MmapSize=-1', f'MmapSize={MMAP_MAX + 1}',
           'TempStore=ram', 'TempStore=3', 'MaxSQLLength=0', 'MaxSQLLength=1000000001',
           'MaxValueLength=29', 'MaxValueLength=1000000001', 'MaxVariableNumber=-1',
           'MaxVariableNumber=32767', 'WalAutoCheckpoint=-1', 'WalAutoCheckpoint=2147483648',
           'JournalSizeLimit=-2', 'JournalSizeLimit=9223372036854775808')


def fields(values):
    return ''.join(f'{key}={value};' for key, value in values.items())


def scalar(api, db, sql):
    with api.handle(3, db) as st:
        api.query(st, sql)
        result = api.rows(st, 1)
        require(len(result) == 1, f'{sql} returned {result}')
        return result[0][0]


def settings(api, db):
    return tuple(int(scalar(api, db, 'PRAGMA ' + name)) for name in PRAGMAS)


def info(api, db, code):
    value, size = I(), S()
    api.ok(api.info(db, code, C.byref(value), 4, C.byref(size)), 'SQLGetInfo')
    require(size.value == 4, f'Unexpected info size {size.value}')
    return value.value


def limits(api, db):
    return info(api, db, 105), info(api, db, 104)


def failure(api, db, sql, native, prepare=False):
    with api.handle(3, db) as st:
        fn = api.prepare if prepare else api.exec
        rc = fn(st, api.inbuf(sql), -3)
        if rc == 0 and not prepare and sql.startswith("SELECT "):
            rc = api.fetch(st)  # StepAPI executes the first step on fetch.
        require(rc == -1, f'Expected SQL_ERROR for {sql[:60]}, got {rc}')
        code = I()
        api.ok(api.rec(3, st, 1, C.create_string_buffer(6 * api.unit), C.byref(code),
                       C.create_string_buffer(1024), 512, C.byref(S())), 'Read SQLite diagnostic')
        require(code.value == native, f'Expected SQLite {native}, got {code.value}')


def exercise(api, db, readonly):
    require(settings(api, db) == EXPECTED, 'Effective pragmas')
    require(limits(api, db) == (256, 512), 'Effective limits')
    require(scalar(api, db, 'PRAGMA journal_mode') == 'delete', 'Journal mode changed')
    require(scalar(api, db, 'SELECT length(zeroblob(512))') == '512', 'Value at limit')
    failure(api, db, 'SELECT length(zeroblob(513))', 18)
    failure(api, db, 'SELECT 1 /*' + 'x' * 260 + '*/', 18)
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT ?,?'), -3), 'Two parameters')
    failure(api, db, 'SELECT ?,?,?', 1, prepare=True)
    if readonly:
        failure(api, db, 'INSERT INTO Parts VALUES(3)', 8)
    else:
        api.sql(db, 'CREATE TEMP TABLE combined(a,b)')
        failure(api, db, 'INSERT INTO combined VALUES(zeroblob(300),zeroblob(300))', 18)
        require(scalar(api, db, 'SELECT count(*) FROM combined') == '0', 'Partial write')
        api.sql(db, 'INSERT INTO combined VALUES(zeroblob(100),zeroblob(100))')
    require(scalar(api, db, 'SELECT sum(id) FROM Parts') == '3', 'Retry after errors')


def lifecycle(api, prefix, base, folder, note):
    absent = folder / 'not-created.db'
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
        with api.handle(2, env) as db:
            def connect(text):
                return api.connect(db, None, api.inbuf(text), -3, None, 0, None, 0)

            for item in INVALID:
                text = f'{prefix}Database={absent};JournalMode=WAL;{item};'
                api.expect_state(db, connect(text), 'HY024', 2)
                require(not absent.exists(), f'Database created for {item}')
            for item in ('CacheSize=4;CacheSize=8', 'TempStore=' + '0' * 60):
                api.expect_state(db, connect(f'{prefix}Database={absent};{item};'), 'HY090', 2)
                require(not absent.exists(), 'File created for malformed option')
            api.ok(connect(base), 'Connect after invalid options')
            defaults = settings(api, db), limits(api, db)
            api.ok(api.disconnect(db), 'Disconnect default')
            api.ok(connect(base + fields(SETTINGS)), 'Connect with options')
            for name, value in zip(PRAGMAS, (80, 0, 1, 4, 0)):
                api.sql(db, f'PRAGMA {name}={value}')
            require(settings(api, db) == (80, 0, 1, 4, 0), 'Client changes')
            api.ok(api.setdb(db, 116, P(1), 0), 'Pool reset')
            exercise(api, db, False)
            api.ok(api.disconnect(db), 'Disconnect configured')
            api.ok(connect(base), 'Reuse connection')
            require((settings(api, db), limits(api, db)) == defaults, 'Leaked options')
            api.ok(api.disconnect(db), 'Disconnect reused')
    note('PASS invalid input before file creation', len(INVALID) + 2, 'reset, reconnect, defaults', defaults)
    return defaults


def boundaries(api, base, note):
    with api.opened(base + 'CacheSize=0;MmapSize=0;TempStore=Default;WalAutoCheckpoint=0;'
                    'JournalSizeLimit=0;MaxVariableNumber=0;') as db:
        require(settings(api, db) == (0, 0, 0, 0, 0), 'Zero and Default')
        failure(api, db, 'SELECT ?', 1, prepare=True)
    with api.opened(base + f'CacheSize=64;MmapSize={MMAP_MAX};TempStore=File;WalAutoCheckpoint=2147483647;'
                    'JournalSizeLimit=9223372036854775807;MaxVariableNumber=32766;'
                    'MaxSQLLength=1000000000;MaxValueLength=1000000000;') as db:
        require(settings(api, db) == (64, MMAP_MAX, 1, 2147483647, 9223372036854775807),
                'Pragma maxima')
        require(limits(api, db) == (1000000000, 1000000000), 'Limit maxima')
    with api.opened(base + 'CacheSize=-1;TempStore=2;JournalSizeLimit=-1;') as db:
        require(settings(api, db)[::2] == (-1, 2, -1), 'Signed settings')
    with api.opened(base + 'MaxSQLLength=1;MaxValueLength=30;') as db:
        require(limits(api, db) == (1, 30), 'Limit minima')
        failure(api, db, 'SELECT 1', 18)
    note('PASS zero, negative, minimum, maximum and 64-bit settings')


@contextmanager
def profile(dll, path, folder, note):
    if WIN:
        import winreg
        from test_windows_odbc import ODBC_INI, user_dsn

        change = C.WinDLL('odbccp32').SQLConfigDataSource
        change.argtypes = [P, U, C.c_char_p, C.c_char_p]
        change.restype = C.c_int
        with user_dsn(winreg, path, dll, 0, 0, 0) as name:
            note('Temporary User DSN', name)

            def save(values, ok=True):
                data = f'DSN={name}\0' + fields(values).replace(';', '\0') + '\0'
                require(bool(change(None, 2, DRIVER.encode('ascii'), data.encode('ascii'))) == ok,
                        'Unexpected ConfigDSN result')
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                                    winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                    for field, value in (values if ok else SETTINGS).items():
                        require(winreg.QueryValueEx(k, field)[0] == value, f'Saved {field}')

            save(SETTINGS)
            save(dict(CacheSize='55', MaxVariableNumber='32767'), False)
            yield name, save
    else:
        ini = folder / 'odbc.ini'
        name = 'CIS_TEST_OPTIONS'

        write = C.CDLL('libodbcinst.so.2').SQLWritePrivateProfileString
        write.argtypes, write.restype = [C.c_char_p] * 4, C.c_int

        def save(values):
            for key, value in values.items():
                require(write(name.encode(), key.encode(), str(value).encode(), os.fsencode(ini)),
                        f'Cannot update test profile {key}')

        with patch.dict(os.environ, ODBCSYSINI=str(folder), ODBCINI=str(ini), HOME=str(folder)):
            save(dict(Driver=dll, Database=path, NoCreat=1, **SETTINGS))
            yield name, save


def dsn_checks(api, dll, path, folder, defaults, note):
    with profile(dll, path, folder, note) as (name, save):
        with api.opened(name, login=True) as db:
            exercise(api, db, False)
        with api.opened(f'DSN={name};') as db:
            replay = api.completed
            require(all(key + '=' not in replay for key in SETTINGS), 'Inherited keys in replay')
            require(settings(api, db) == EXPECTED, 'Inherited driver connect')
        with api.opened(f'DSN={name};CacheSize=32;MaxSQLLength=;TempStore=1;') as db:
            require(settings(api, db) == (32, EXPECTED[1], 1, *EXPECTED[3:]), 'DSN override')
            require(limits(api, db) == (defaults[1][0], 512), 'Empty override')
            explicit = api.completed
        save(dict(SETTINGS, CacheSize='128', MaxSQLLength='1024'))
        with api.opened(replay) as db:
            require(settings(api, db)[0] == 128 and limits(api, db) == (1024, 512), 'Stale replay')
        with api.opened(explicit) as db:
            require(settings(api, db)[0] == 32 and limits(api, db) == (defaults[1][0], 512),
                    'Lost explicit overrides')
        save(dict(UnicodeSearch='1'))
        for login in (True, False):
            with api.opened(name if login else f'DSN={name};', login=login) as db:
                require(limits(api, db) == (1024, 512), 'Preview limits')
                require(scalar(api, db, 'SELECT count(*) FROM Parts') == '2', 'Preview read')
                failure(api, db, 'PRAGMA cache_size=123', 23)
                failure(api, db, 'INSERT INTO Parts VALUES(3)', 23)
        note('PASS UnicodeSearch restrictions and ConfigDSN validation' if WIN else
             'PASS UnicodeSearch restrictions and profile settings')
    note('PASS SQLConnect, inherited DSN, explicit and empty overrides, replay and cleanup')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        parser.add_argument('--package', required=True)
        parser.add_argument('--manifest', required=True)
        args = parser.parse_args()
        dll, cli, installer = installed(args)
        direct, manager = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--cli', type=Path, required=True)
        args = parser.parse_args()
        dll, cli = args.library.resolve(strict=True), args.cli.resolve(strict=True)
        direct, manager = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    (folder / 'empty.rc').touch()
    path = folder / 'settings.db'
    shell(cli, path, 'CREATE TABLE Parts(id INTEGER PRIMARY KEY); INSERT INTO Parts VALUES(1),(2)')
    before = digest(path)
    prefix = f'Driver={{{DRIVER if WIN else dll}}};'
    base = prefix + f'Database={path};NoCreat=1;'
    api = CursorAPI(direct, 'W', True)
    defaults = lifecycle(api, prefix, base, folder, note)
    boundaries(api, base, note)
    for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            options = base + f'StepAPI={step};' + fields(SETTINGS)
            with api.opened(options) as db:
                replay = api.completed
                require(all(f'{key}={value}' in replay.split(';') for key, value in SETTINGS.items()),
                        'Missing explicit values')
                exercise(api, db, False)
            with api.opened(replay) as db:
                require(settings(api, db) == EXPECTED and limits(api, db) == (256, 512), 'Replay')
            with api.opened(options + 'ReadOnly=1;') as db:
                exercise(api, db, True)
            note('PASS settings, limits, replay and read-only', label, step)
    dsn_checks(CursorAPI(manager, 'W', False), dll, path, folder, defaults, note)
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    require(digest(path) == before and shell(cli, path, 'PRAGMA integrity_check', readonly=True) == ['ok'],
            'Fixture changed')
    note('PASS SQLite Engine settings')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('settings-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args, flush=True)

        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL SQLite Engine settings')
            sys.exit(1)
