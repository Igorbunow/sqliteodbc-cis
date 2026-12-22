"""Measure ODBC manager reuse, including optional reset refusals.

Exit 2 means every checkout reopened without a reset. Exit 3 means
inherited state, 4 means incomplete evidence and 5 means a blocked checkout.
"""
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
from test_odbc38_compat import (P, S, U, I, L, ENV, DBC, STMT, CONNECTION_TIMEOUT,
                                 DRIVER_VERSION, wide)

ROOT = Path(__file__).resolve().parent
ALIAS = 'CIS_Pool_'
WIN = sys.platform == 'win32'
TRACE = 'pool.trace'
QUERY_TIMEOUT = 0
METADATA_ID = 10014
CLEAN = (0, 0, 0, 1, 0, 23)
DIRTY = (1, 1, 1, 0, 7, 23)
FIRST_END = 'SELECT 42 AS pool_first_end'
SECOND_START = 'SELECT 42 AS pool_second_start'


def worker(dsn, version, mode, route, source, attributes=False):
    dm = C.WinDLL('odbc32.dll') if WIN else C.CDLL('libodbc.so.2')
    clean = CLEAN + ((0,) if source == 'memory' else ())
    dirty = DIRTY + ((1,) if source == 'memory' else ())

    if attributes:
        clean += (0, 0)
        dirty += (11, 1)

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
        rc = alloc(kind, parent, C.byref(h))
        if parent and rc == -1:
            check(rc, DBC if kind == STMT else ENV, parent, f'allocate {kind} on parent')
        require(rc in (0, 1), f'allocate {kind}')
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

    def change_attributes(db):
        set_connect = fn('SQLSetConnectAttrW', P, I, P, I)
        for code, value in ((CONNECTION_TIMEOUT, 11), (METADATA_ID, 1)):
            check(set_connect(db, code, P(value), 0), DBC, db, f'set connection attribute {code}')
        # A statement override must leave the DSN default intact for the next statement.
        set_stmt = fn('SQLSetStmtAttrW', P, I, P, I)
        with handle(STMT, db) as st:
            check(set_stmt(st, QUERY_TIMEOUT, P(17), 0), STMT, st, 'set statement timeout')
            seconds = C.c_size_t()
            check(stmt_attr(st, QUERY_TIMEOUT, C.byref(seconds), C.sizeof(seconds), None),
                  STMT, st, 'read statement override')
            print('statement timeout override', seconds.value)
            require(seconds.value == 17, 'Statement timeout override failed')

    def snapshot(db):
        with handle(STMT, db) as st:
            seconds = C.c_size_t()
            check(stmt_attr(st, QUERY_TIMEOUT, C.byref(seconds), C.sizeof(seconds), None), STMT, st, 'timeout')
        if source == 'memory':
            require(sql(db, "SELECT count(*) FROM pragma_database_list WHERE name='main' AND file=''",
                        True) == 1, 'Expected an in-memory main database')
            marker = sql(db, "SELECT count(*) FROM main.sqlite_master WHERE name='saved'", True)
        else:
            require(sql(db, 'SELECT n FROM main.saved', True) == 42, 'Wrong main database')
            if source == 'attach':
                require(sql(db, 'SELECT n FROM pool_copy.saved', True) == 42, 'Missing AttachAs database')
        values = (sql(db, "SELECT count(*) FROM sqlite_temp_master WHERE name='scratch'", True),
                  sql(db, "SELECT count(*) FROM pragma_database_list WHERE name='aux'", True),
                  sql(db, 'PRAGMA query_only', True), sql(db, 'PRAGMA foreign_keys', True),
                  sql(db, 'SELECT last_insert_rowid()', True), seconds.value)
        if source == 'memory':
            values += (marker,)
        if attributes:
            get_connect = fn('SQLGetConnectAttrW', P, I, P, I, P)
            for code in (CONNECTION_TIMEOUT, METADATA_ID):
                value = C.c_size_t()
                check(get_connect(db, code, C.byref(value), C.sizeof(value), None),
                      DBC, db, f'read connection attribute {code}')
                values += (value.value,)
        return values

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
                check(rc, DBC, db, f'connect {turn}')
                try:
                    if turn == 2:
                        require(sql(db, SECOND_START, True) == 42, 'Second checkout marker')
                    raw = P()
                    if info(db, 3, C.byref(raw), C.sizeof(raw), None) == 0 and raw.value:
                        native.append(raw.value)
                    state = snapshot(db)
                    print('checkout', turn, state)
                    if turn == 1:
                        require(state == clean, 'Unexpected initial session')
                        if source == 'memory':
                            sql(db, 'CREATE TABLE main.saved(n INTEGER)')
                            sql(db, 'INSERT INTO main.saved VALUES(42)')
                        for command in ('CREATE TEMP TABLE scratch(n INTEGER PRIMARY KEY)',
                                        'INSERT INTO scratch VALUES(7)', "ATTACH ':memory:' AS aux",
                                        'PRAGMA foreign_keys=OFF', 'PRAGMA query_only=ON'):
                            sql(db, command)
                        if attributes:
                            change_attributes(db)
                        observed = snapshot(db)
                        print('before return', observed)
                        require(observed == dirty, 'Could not establish first session state')
                        require(sql(db, FIRST_END, True) == 42, 'First checkout marker')
                    else:
                        print('same native handle', native[0] == native[1] if len(native) == 2 else 'unknown')
                        print('second clean', int(state == clean))
                finally:
                    check(disconnect(db), DBC, db, f'disconnect {turn}')
    print('worker complete')


@contextmanager
def fixture(folder, dll, driver, mode, source):
    if source == 'memory':
        path = ':memory:'
    else:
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
    if source == 'attach':
        settings['AttachAs'] = 'pool_copy'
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


def classify(lines, clean, mode, source):
    opens = [i for i, line in enumerate(lines) if line == b'-- pool connection opened']
    resets = [(i, line.split(b'=')[-1]) for i, line in enumerate(lines)
              if line.startswith(b'-- pool reset rc=')]
    print('driver connects', len(opens), 'manager resets', [rc for _, rc in resets],
          'driver disconnects', sum(x.startswith(b'-- sqlite3_close:') for x in lines))
    # A reset after checkout 2 says nothing about the first handoff.
    end = max((i for i, line in enumerate(lines) if FIRST_END.encode() in line), default=-1)
    start = next((i for i, line in enumerate(lines) if SECOND_START.encode() in line), -1)
    # Keep only driver events. Never copy SQL or filenames to the log.
    events = []
    for i, line in enumerate(lines):
        if i == end:
            events.append('first end')
        elif i == start:
            events.append('second start')
        elif line.startswith(b'-- sqlite3_close:'):
            events.append('close')
        elif line.startswith(b'-- pool '):
            events.append(line[8:].decode('ascii', 'replace'))
    print('events', ' -> '.join(events))
    if clean is None and mode and len(opens) == 1 and opens[0] < end and start == -1:
        if any(i > end and rc == b'-1' for i, rc in resets) and (
                b'-- pool child allocation rejected' in lines[end:]):
            return 'BLOCKED'
    require(clean is not None, 'Incomplete checkout, inspect worker diagnostics')
    require(len(opens) in (1, 2), 'No reliable connect count')
    if not clean:
        return 'INHERITED'
    require(opens[0] < end < start, 'Missing or unordered session markers')
    between = [rc for i, rc in resets if end < i < start]
    print('manager resets between clients', between)
    if len(opens) == 2:
        require(end < opens[1] < start, 'Reopen outside the handoff')
        if not resets:
            return 'REOPENED'
        require(mode and source != 'file' and between == [b'-1'] and
                end < resets[0][0] < opens[1], 'Unexpected reset sequence on reopen')
        return 'REFUSED REOPENED'
    require(mode and source == 'file', 'Unexpected reuse without a fresh connection')
    require(between and all(rc == b'0' for rc in between), 'Clean reuse without a verified reset')
    return 'REUSED CLEAN'


def measure(dll, driver, version, mode, route, source, attributes=False):
    print('Probe', version, 'pool', mode, route, source)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with fixture(folder, dll, driver, mode, source) as (dsn, env):
            cmd = [sys.executable, '-X', 'utf8', '-u', str(ROOT / 'test_manager_pool.py'),
                   '--worker', dsn, str(version), str(mode), route, source]
            if attributes:
                cmd.append('--attributes')
            proc = subprocess.run(cmd, env=env, cwd=folder, timeout=30, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
            print(proc.stdout, end='')
            clean = None
            if proc.returncode == 0 and 'worker complete' in proc.stdout.splitlines():
                clean = 'second clean 1' in proc.stdout.splitlines()
            else:
                print('worker exit', proc.returncode)
            # Read after process exit so the manager has released pooled files.
            lines = (folder / TRACE).read_bytes().splitlines()
            return classify(lines, clean, mode, source)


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
        if args.package:
            require(re.fullmatch('(?:attr|cis)-[a-f0-9]{7,40}', args.package), 'Invalid package directory')
        manifest = ROOT.parents[1] / 'packs' / (args.package or ROOT.name) / 'SHA256SUMS'
        require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    else:
        dll = Path(args.library).resolve(strict=True)
    print('State order: TEMP ATTACH query_only foreign_keys last_insert_rowid QueryTimeout [memory table]')
    if args.attributes:
        print('Additional fields: ConnectionTimeout MetadataID')
    results = []
    sources = ('file', 'memory', 'attach') if args.refusals else ('file',)
    for source, version, mode, route in product(sources, (3, 380), (0, 1, 2), ('driver', 'connect')):
        try:
            result = measure(dll, driver, version, mode, route, source, args.attributes)
        except Exception:
            traceback.print_exc(file=sys.stdout)
            result = 'ERROR'
        results.append(result)
        print('RESULT', version, mode, route, source, result, flush=True)
    print('Totals', {name: results.count(name) for name in sorted(set(results))})
    if 'ERROR' in results:
        return 1
    if 'INHERITED' in results:
        return 3
    if 'BLOCKED' in results:
        return 5
    if all(result == 'REOPENED' for result in results):
        return 2
    if results.count('REUSED CLEAN') != 8 or (args.refusals and results.count('REFUSED REOPENED') != 16):
        return 4
    return 0


def main():
    if sys.argv[1:2] == ['--worker']:
        require(len(sys.argv) >= 7 and sys.argv[7:] in ([], ['--attributes']), 'Unexpected worker arguments')
        worker(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6],
               attributes=sys.argv[7:] == ['--attributes'])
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
            parser.add_argument('--package', help='Installed package directory under packs')
            parser.add_argument('--attributes', action='store_true',
                                help='Change connection attributes and override one statement timeout')
            parser.add_argument('--refusals', action='store_true', help='Include memory and AttachAs')
            try:
                code = run(parser.parse_args())
            except Exception:
                traceback.print_exc(file=stream)
                code = 1
        result = ('PASS manager reuse', 'FAIL manager probe', 'NO REUSE',
                  'INHERITED SESSION STATE', 'PARTIAL REUSE', 'BLOCKED REUSE')[code]
        print(result, file=stream)
        print(result)
        return code


if __name__ == '__main__':
    sys.exit(main())
