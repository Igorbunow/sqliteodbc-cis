"""Measure actual ODBC manager reuse. Exit 2 = no reuse, 3 = inherited state."""
import argparse
from contextlib import contextmanager, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import traceback

from test_windows_odbc import DRIVER, ODBC_INI, ODBC_INST, require, user_dsn
from test_odbc38_compat import P, S, U, I, L, ENV, DBC, STMT, DRIVER_VERSION, wide

ROOT = Path(__file__).resolve().parent
ALIAS = 'CIS_Pool342_'
WIN = sys.platform == 'win32'
TRACE = 'pool.trace'
CLEAN = (0, 0, 0, 1, 0, 23)
DIRTY = (1, 1, 1, 0, 7, 23)
FIRST_END = 'SELECT n AS pool_first_end FROM saved'
SECOND_START = 'SELECT n AS pool_second_start FROM saved'


def worker(dsn, version, mode, route):
    dm = C.WinDLL('odbc32.dll') if WIN else C.CDLL('libodbc.so.2')

    def fn(name, *args):
        f = getattr(dm, name)
        f.argtypes, f.restype = args, S
        return f

    alloc = fn('SQLAllocHandle', S, P, P)
    free = fn('SQLFreeHandle', S, P)
    setenv = fn('SQLSetEnvAttr', P, I, P, I)
    diag = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
    disconnect = fn('SQLDisconnect', P)
    execute = fn('SQLExecDirectW', P, P, I)
    fetch = fn('SQLFetch', P)
    get = fn('SQLGetData', P, U, S, P, L, P)
    stmt_attr = fn('SQLGetStmtAttrW', P, I, P, I, P)
    info = fn('SQLGetInfoW', P, U, P, S, P)

    def check(rc, kind, h, action):
        if rc:
            state = C.create_string_buffer(12)
            msg = C.create_string_buffer(1024)
            status = diag(kind, h, 1, state, None, msg, 512, None)
            print(action, 'rc', rc, state.raw[:10].decode('utf-16le') if status in (0, 1) else '-')
            require(rc == 1, action)

    @contextmanager
    def handle(kind, parent):
        h = P()
        require(alloc(kind, parent, C.byref(h)) in (0, 1), f'allocate {kind}')
        try:
            yield h
        finally:
            check(free(kind, h), kind, h, 'free')

    def sql(db, text, read=False):
        with handle(STMT, db) as st:
            check(execute(st, wide(text), -3), STMT, st, 'execute')
            if read:
                check(fetch(st), STMT, st, 'fetch')
                out, length = I(), L()
                check(get(st, 1, 4, C.byref(out), 4, C.byref(length)), STMT, st, 'data')
                require(length.value == 4, 'Invalid integer length')
                return out.value

    def snapshot(db):
        with handle(STMT, db) as st:
            seconds = C.c_size_t()
            check(stmt_attr(st, 0, C.byref(seconds), C.sizeof(seconds), None), STMT, st, 'timeout')
        require(sql(db, 'SELECT n FROM saved', True) == 42, 'Wrong main database')
        return (sql(db, "SELECT count(*) FROM sqlite_temp_master WHERE name='scratch'", True),
                sql(db, "SELECT count(*) FROM pragma_database_list WHERE name='aux'", True),
                sql(db, 'PRAGMA query_only', True), sql(db, 'PRAGMA foreign_keys', True),
                sql(db, 'SELECT last_insert_rowid()', True), seconds.value)

    # The DM stores this at process scope. Never set the driver's reset
    # attribute here. We need to see what the manager actually requests.
    require(setenv(None, 201, P(mode), 0) == 0, 'SQL_ATTR_CONNECTION_POOLING')
    native = []
    with handle(ENV, None) as env:
        check(setenv(env, 200, P(version), 0), ENV, env, 'ODBC version')
        if mode:
            check(setenv(env, 202, None, 0), ENV, env, 'strict match')
        for turn in (1, 2):
            with handle(DBC, env) as db:
                if route == 'connect':
                    rc = fn('SQLConnectW', P, P, S, P, S, P, S)(db, wide(dsn), -3, None, 0, None, 0)
                else:
                    rc = fn('SQLDriverConnectW', P, P, P, S, P, S, P, U)(
                        db, None, wide(f'DSN={dsn};'), -3, None, 0, None, 0)
                check(rc, DBC, db, 'connect')
                try:
                    if turn == 2:
                        require(sql(db, SECOND_START, True) == 42, 'Second checkout marker')
                    raw = P()
                    if info(db, 3, C.byref(raw), C.sizeof(raw), None) == 0 and raw.value:
                        native.append(raw.value)
                    state = snapshot(db)
                    print('checkout', turn, state)
                    if turn == 1:
                        require(state == CLEAN, 'Unexpected initial session')
                        for command in ('CREATE TEMP TABLE scratch(n INTEGER PRIMARY KEY)',
                                        'INSERT INTO scratch VALUES(7)', "ATTACH ':memory:' AS aux",
                                        'PRAGMA foreign_keys=OFF', 'PRAGMA query_only=ON'):
                            sql(db, command)
                        require(snapshot(db) == DIRTY, 'Could not establish first session state')
                        print('before return', DIRTY)
                        require(sql(db, FIRST_END, True) == 42, 'First checkout marker')
                    else:
                        print('same native handle', native[0] == native[1] if len(native) == 2 else 'unknown')
                        print('second clean', int(state == CLEAN))
                finally:
                    check(disconnect(db), DBC, db, 'disconnect')
    print('worker complete')


@contextmanager
def fixture(folder, dll, driver, mode):
    path = folder / 'pool.db'
    seed = sqlite3.connect(path)
    try:
        seed.execute('CREATE TABLE saved(n INTEGER)')
        seed.execute('INSERT INTO saved VALUES(42)')
        seed.commit()
    finally:
        seed.close()
    env = os.environ.copy()
    settings = {'FKSupport': '1', 'QueryTimeout': '23', 'Tracefile': TRACE}
    if WIN:
        import winreg
        with user_dsn(winreg, path, dll, 0, 0, 0, driver_name=driver) as dsn:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + dsn,
                                0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
                for key_name, setting in settings.items():
                    winreg.SetValueEx(key, key_name, 0, winreg.REG_SZ, setting)
            yield dsn, env
    else:
        dsn = 'CISPoolTest'
        env.update(ODBCSYSINI=str(folder), ODBCINSTINI='odbcinst.ini',
                   ODBCINI=str(folder / 'odbc.ini'), HOME=str(folder))
        config = '[ODBC]\nPooling=' + ('Yes' if mode else 'No') + '\n'
        (folder / 'odbcinst.ini').write_text(config + f'[CISPool]\nDriver={dll}\nCPTimeout=60\n')
        settings.update(Driver='CISPool', Database=str(path))
        (folder / 'odbc.ini').write_text(f'[{dsn}]\n' + ''.join(f'{k}={v}\n' for k, v in settings.items()))
        yield dsn, env


def classify(lines, clean, mode):
    opens = lines.count(b'-- pool connection opened')
    resets = [(i, line.split(b'=')[-1]) for i, line in enumerate(lines)
              if line.startswith(b'-- pool reset rc=')]
    print('driver connects', opens, 'manager resets', [rc for _, rc in resets],
          'driver disconnects', sum(x.startswith(b'-- sqlite3_close:') for x in lines))
    require(opens in (1, 2), 'No reliable connect count')
    if not mode:
        require(opens == 2 and clean, 'Non-pooled control failed')
    if not clean:
        return 'INHERITED'
    if opens == 2:
        return 'REOPENED'
    # A reset after checkout 2 says nothing about the first handoff.
    end = max((i for i, line in enumerate(lines) if FIRST_END.encode() in line), default=-1)
    start = next((i for i, line in enumerate(lines) if SECOND_START.encode() in line), -1)
    require(0 <= end < start, 'Missing or unordered session markers')
    between = [rc for i, rc in resets if end < i < start]
    print('manager resets between clients', between)
    require(between and all(rc == b'0' for rc in between), 'Clean reuse without a verified reset')
    return 'REUSED CLEAN'


def measure(dll, driver, version, mode, route):
    print('Probe', version, 'pool', mode, route)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with fixture(folder, dll, driver, mode) as (dsn, env):
            cmd = [sys.executable, '-X', 'utf8', '-u', str(ROOT / 'test_manager_pool.py'),
                   '--worker', dsn, str(version), str(mode), route]
            proc = subprocess.run(cmd, env=env, cwd=folder, timeout=30, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
            print(proc.stdout, end='')
            require(proc.returncode == 0 and 'worker complete' in proc.stdout,
                    f'worker exit {proc.returncode}')
            # Read after process exit so the manager has released pooled files.
            lines = (folder / TRACE).read_bytes().splitlines()
            return classify(lines, 'second clean 1' in proc.stdout.splitlines(), mode)


def run(args):
    driver = DRIVER
    if WIN:
        import winreg
        require(C.sizeof(P) == 8, 'Use x64 Python')
        if args.alias:
            require(re.fullmatch('[a-f0-9]{32}', args.alias), 'Unexpected alias')
            driver = ALIAS + args.alias
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + driver) as key:
            dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
            require(winreg.QueryValueEx(key, 'DriverODBCVer')[0] == DRIVER_VERSION, 'Wrong ODBC version')
            try:
                cp = winreg.QueryValueEx(key, 'CPTimeout')[0]
            except FileNotFoundError:
                cp = 'absent'
            print('Registration', driver, 'CPTimeout', cp)
            if args.alias:
                require(str(cp) == '60', 'Alias timeout')
        digest = sha256(dll.read_bytes()).hexdigest()
        print('DLL SHA256', digest)
        manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
        require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    else:
        dll = Path(args.library).resolve(strict=True)
    print('State order: TEMP ATTACH query_only foreign_keys last_insert_rowid QueryTimeout')
    results = []
    for version, mode, route in product((3, 380), (0, 1, 2), ('driver', 'connect')):
        try:
            result = measure(dll, driver, version, mode, route)
        except Exception:
            traceback.print_exc(file=sys.stdout)
            result = 'ERROR'
        results.append(result)
        print('RESULT', version, mode, route, result, flush=True)
    print('Totals', {name: results.count(name) for name in sorted(set(results))})
    if 'ERROR' in results:
        return 1
    if 'INHERITED' in results:
        return 3
    if 'REUSED CLEAN' not in results:
        return 2
    return 0 if results.count('REUSED CLEAN') == 8 else 4


def main():
    if sys.argv[1:2] == ['--worker']:
        worker(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
        return 0
    folder = ROOT / 'logs'
    folder.mkdir(exist_ok=True)
    path = folder / datetime.now(timezone.utc).strftime('pool-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path)
    with path.open('x', encoding='utf-8') as stream:
        with redirect_stdout(stream):
            parser = argparse.ArgumentParser()
            parser.add_argument('--alias')
            parser.add_argument('--library')
            try:
                code = run(parser.parse_args())
            except Exception:
                traceback.print_exc(file=stream)
                code = 1
        result = ('PASS manager reuse', 'FAIL manager probe', 'NO REUSE',
                  'INHERITED SESSION STATE', 'PARTIAL REUSE')[code]
        print(result, file=stream)
        print(result)
        return code


if __name__ == '__main__':
    sys.exit(main())
