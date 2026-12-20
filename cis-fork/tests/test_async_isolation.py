"""Overlap two locked SQLite operations in one ODBC environment.

Each case runs in a separate process with a private working directory.
On Windows use --package cis-<revision> or attr-<revision> to check the installed x64 driver.
On Linux use --library with a Unicode test build enabling CIS_ASYNC_DBC.
With --shared-writers, both clients update the same row under DELETE and
WAL. This statement-only mode also works with a standard Linux driver.
With --writer-exit, a disposable external SQLite process commits once
and exits during its next transaction while an ODBC write is pending.
Only that child skips normal shutdown.
With --odbc-writer-exit, the exiting process also uses ODBC. It commits
through SQLEndTran or by restoring autocommit before the final transaction.
"""
import argparse
from contextlib import ExitStack, closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
import multiprocessing as mp
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback

from test_odbc38_compat import (
    ASYNC_DBC, ASYNC_ENABLE, DBC, DBC_EVENT, DRIVER, DRIVER_VERSION, ENV,
    ERROR, I, INFO, L, ODBC3, ODBC380, ODBC_VERSION, P, S, STMT, STMT_EVENT,
    STILL, SUCCESS, U, require, wide, windows_event,
)

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
NAMES = ('left.db', 'right.db')
QUERY_TIMEOUT = 0
AUTOCOMMIT = 102
COMMIT = 0
SHARED_PHASES = ('cancel-DELETE', 'timeout-DELETE', 'cancel-WAL', 'timeout-WAL')
EXIT_PHASES = tuple(phase + suffix for phase in SHARED_PHASES for suffix in ('-cache', '-spill'))
ODBC_EXIT_PHASES = tuple(f'{method}-{phase}' for method in ('endtran', 'autocommit')
                         for phase in EXIT_PHASES)
WRITER_EXIT = 73
SAVED = b'A\0B\xff'


def write_transactions(journal, spill, channel, sql, begin, commit):
    """Commit the first change, then exit with dirty pages and an active write lock."""
    path = Path('shared.db').resolve()
    sidecar = Path(str(path) + ('-wal' if journal == 'WAL' else '-journal'))
    sql(f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
    sql('SELECT n FROM sample', 10)
    sql('PRAGMA synchronous=FULL')
    sql('PRAGMA synchronous', 2)
    sql('PRAGMA cache_size=8')
    sql('PRAGMA cache_spill=' + ('ON' if spill else 'OFF'))
    begin()
    sql('UPDATE sample SET n=n+1000')
    sql('CREATE TABLE saved(id INTEGER PRIMARY KEY, payload BLOB)')
    sql('CREATE INDEX saved_size ON saved(length(payload))')
    sql(f"INSERT INTO saved VALUES(1, X'{SAVED.hex()}')")
    commit()
    baseline = sidecar.stat().st_size if sidecar.exists() else 0
    # Uncommitted overflow pages go to the database under DELETE and
    # to the log under WAL. Verify actual writes in each configuration.
    destination = sidecar if journal == 'WAL' else path
    before = destination.stat().st_size
    begin()
    sql('UPDATE sample SET n=n+10000')
    sql('DROP INDEX saved_size')
    sql('UPDATE saved SET payload=zeroblob(524288)')
    sql('CREATE TABLE draft(id INTEGER)')
    sql('SELECT n FROM sample', 11010)
    size = sidecar.stat().st_size
    growth = destination.stat().st_size - before
    require(size > 0, 'Missing recovery journal')
    require((growth > 0 if spill else growth == 0), f'Unexpected growth {growth}, spill={spill}')
    channel.send((baseline, size, growth))
    require(channel.poll(15) and channel.recv() == 'exit', 'Missing release command')
    os._exit(WRITER_EXIT)


def hold_lock(journal, spill, channel):
    """Simulate another application using its own SQLite runtime."""
    path = Path('shared.db').resolve()
    with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True,
                                 isolation_level=None)) as db:
        def sql(query, expected=None):
            rows = db.execute(query)
            if expected is not None:
                require(rows.fetchall() == [(expected,)], f'Unexpected result for {query}')

        write_transactions(journal, spill, channel, sql,
                           partial(sql, 'BEGIN IMMEDIATE'), partial(sql, 'COMMIT'))


@contextmanager
def external_writer(target, spill):
    # Spawn even on Linux to avoid inheriting any ODBC handles or SQLite locks.
    ctx = mp.get_context('spawn')
    parent, child = ctx.Pipe()
    with parent, child:
        process = ctx.Process(target=target, kwargs={'channel': child})
        process.start()
        child.close()
        try:
            require(parent.poll(6), 'Writer did not acquire lock')
            baseline, size, growth = parent.recv()
            print('Journal bytes', baseline, '->', size, 'spill', spill, 'growth', growth)

            def release():
                parent.send('exit')
                process.join(4)
                require(process.exitcode == WRITER_EXIT, f'Unexpected exit {process.exitcode}')
                print('Writer exited with active transaction', process.exitcode)

            yield release
        finally:
            if process.is_alive():
                process.terminate()
                process.join(3)
            process.close()


def exercise(lib, route, phase, source, resources, channel):
    direct = route == 'directW'
    legacy = route.startswith('legacy')
    events = route.startswith('event')
    ansi = route.endswith('A')
    version = ODBC3 if legacy else ODBC380
    prefix = '' if direct else 'DRIVER={' + DRIVER + '};'
    if not WIN and not direct:
        prefix = 'DRIVER=' + source + ';'
    method, writer = None, None
    if phase in ODBC_EXIT_PHASES:
        writer = partial(run_case, route, phase, source)
        method, phase = phase.split('-', 1)
    recovery = phase in EXIT_PHASES
    spill = phase.endswith('-spill')
    if recovery:
        phase = phase.rsplit('-', 1)[0]
    shared = phase in SHARED_PHASES
    initial = 1010 if recovery else 10
    journal = phase.split('-')[1] if shared else 'DELETE'
    timeout = phase.startswith('timeout-')
    kind = STMT if shared or phase == 'statement' else DBC

    def fn(name, *args):
        f = getattr(lib, name)
        f.argtypes, f.restype = args, S
        return f

    alloc = fn('SQLAllocHandle', S, P, P)
    free = fn('SQLFreeHandle', S, P)
    set_env = fn('SQLSetEnvAttr', P, I, P, I)
    set_db = fn('SQLSetConnectAttrW', P, I, P, I)
    set_st = fn('SQLSetStmtAttrW', P, I, P, I)
    info = fn('SQLGetInfoW', P, U, P, S, P)
    diag = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
    connect = fn('SQLDriverConnect' + route[-1], P, P, P, S, P, S, P, U)
    disconnect = fn('SQLDisconnect', P)
    execute = fn('SQLExecDirect' + route[-1], P, P, I)
    end = fn('SQLEndTran', S, P, S)
    fetch = fn('SQLFetch', P)
    data = fn('SQLGetData', P, U, S, P, L, P)
    cancel = fn('SQLCancel', P) if legacy else fn('SQLCancelHandle', S, P)
    complete = fn('SQLCompleteAsync', S, P, P) if events else None

    def state(t, h):
        buf, message = C.create_string_buffer(12), C.create_string_buffer(1024)
        rc = diag(t, h, 1, buf, None, message, 512, None)
        return buf.raw[:10].decode('utf-16le') if rc in (SUCCESS, INFO) else f'diag={rc}'

    def check(rc, t, h, label):
        if rc != SUCCESS:
            detail = state(t, h) if rc in (ERROR, INFO) else '-'
            raise AssertionError(f'{label} rc={rc} state={detail}')

    def new(t, parent):
        h = P()
        rc = alloc(t, parent, C.byref(h))
        if parent is None:
            require(rc == SUCCESS, f'Allocate environment rc={rc}')
        else:
            check(rc, t - 1, parent, f'allocate {t}')
        return h

    def text(s):
        # Only ASCII file names and statements cross the ANSI boundary.
        return C.create_string_buffer(s.encode('ascii')) if ansi else wide(s)

    def opening(db, i, create=False, out=None, size=None):
        name = 'shared.db' if shared else NAMES[i]
        options = f'Database={name};Timeout=8000;JournalMode={journal};NoCreat={int(not create)};'
        return (db, None, text(prefix + options), -3, out, 4096 if out is not None else 0,
                C.byref(size) if size is not None else None, 0)

    def sql(db, query, expected=None):
        st = new(STMT, db)
        check(execute(st, text(query), -3), STMT, st, query)
        if expected is not None:
            check(fetch(st), STMT, st, 'fetch')
            n, length = I(), L()
            check(data(st, 1, 4, C.byref(n), 4, C.byref(length)), STMT, st, 'value')
            require((n.value, length.value) == (expected, 4), f'Expected {expected}, got {n.value}')
        check(free(STMT, st), STMT, st, 'free statement')

    env = new(ENV, None)
    check(set_env(env, ODBC_VERSION, P(version), 0), ENV, env, 'application version')
    if channel is not None:
        # Only the spawned lock holder follows this path. Start a new manual
        # transaction after an implicit commit, stay in manual mode after SQLEndTran.
        db = new(DBC, env)
        check(connect(*opening(db, 0)), DBC, db, 'open ODBC writer')
        get_db = fn('SQLGetConnectAttrW', P, I, P, I, P)

        def verify_mode(enabled):
            value, size = C.c_uint32(99), I()
            rc = get_db(db, AUTOCOMMIT, C.byref(value), C.sizeof(value), C.byref(size))
            check(rc, DBC, db, 'read autocommit')
            require(value.value == int(enabled), 'Unexpected autocommit mode')

        def begin():
            check(set_db(db, AUTOCOMMIT, None, 0), DBC, db, 'manual commit')
            verify_mode(False)

        def commit():
            if method == 'endtran':
                check(end(DBC, db, COMMIT), DBC, db, 'commit first transaction')
            else:
                check(set_db(db, AUTOCOMMIT, P(1), 0), DBC, db, 'restore autocommit')
            verify_mode(method == 'autocommit')
            print('ODBC writer committed', method, route, flush=True)

        write_transactions(journal, spill, channel, partial(sql, db), begin, commit)
        raise AssertionError('Unexpected return from ODBC writer')
    gates = [new(DBC, env) for _ in NAMES]
    clients = [new(DBC, env) for _ in NAMES]
    for i, gate in enumerate(gates):
        check(connect(*opening(gate, i, create=True)), DBC, gate, 'open observer')
        require(Path('shared.db' if shared else NAMES[i]).is_file(), 'Missing private database')
        if not shared or i == 0:
            sql(gate, 'CREATE TABLE sample(n INTEGER)')
            sql(gate, f'INSERT INTO sample VALUES({10 + i})')
        if shared:
            sql(gate, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
            sql(gate, 'SELECT n FROM sample', 10)
        if phase != 'open':
            check(connect(*opening(clients[i], i)), DBC, clients[i], 'open client')
    if not direct:
        buf, length = C.create_string_buffer(128), S()
        check(info(gates[0], 171, buf, len(buf), C.byref(length)), DBC, gates[0], 'SQL_DM_VER')
        print('SQL_DM_VER', buf.raw[:length.value].decode('utf-16le'), 'application', version)
    features = {}
    for code in (10021, 10022, 10023, 10025):
        val, size = C.c_uint32(), S()
        rc = info(gates[0], code, C.byref(val), 4, C.byref(size))
        features[code] = val.value if rc == SUCCESS and size.value == 4 else state(DBC, gates[0])
    print('Async mode, statement limit, DBC support, notifications', features)
    require(features[10021] == 2 and features[10022] == 1, 'Unexpected statement async capability')
    if kind == DBC:
        require(features[10023] == 1, 'Missing connection async capability')
    if events:
        require(features[10025] == 1, 'Missing notification capability')

    handles = [new(STMT, db) for db in clients] if kind == STMT else clients
    signals = [windows_event() for _ in handles] if events else []
    change, enable, event_key = ((set_st, ASYNC_ENABLE, STMT_EVENT) if kind == STMT
                                 else (set_db, ASYNC_DBC, DBC_EVENT))
    for i, h in enumerate(handles):
        if timeout and i == 1:
            check(set_st(h, QUERY_TIMEOUT, P(1), 0), STMT, h, 'one-second query timeout')
        check(change(h, enable, P(1), 0), kind, h, 'enable async')
        if events:
            check(change(h, event_key, signals[i][0], -4), kind, h, 'attach event')

    if recovery:
        if writer is None:
            writer = partial(hold_lock, journal, spill)
        release_writer = resources.enter_context(external_writer(writer, spill))
    elif shared:
        sql(gates[0], 'BEGIN IMMEDIATE')
    else:
        for i, gate in enumerate(gates):
            if phase == 'commit':
                check(set_db(clients[i], AUTOCOMMIT, None, 0), DBC, clients[i], 'manual commit')
                sql(clients[i], 'UPDATE sample SET n=n+100')
                sql(gate, 'BEGIN')
                sql(gate, 'SELECT n FROM sample', 10 + i)
            else:
                sql(gate, 'BEGIN EXCLUSIVE' if phase == 'open' else 'BEGIN IMMEDIATE')

    # Keep arguments and output buffers live until each operation is collected.
    outputs = [(C.create_string_buffer(8192), S(-1)) for _ in handles]
    if phase == 'open':
        call = connect
        args = [opening(h, i, False, *outputs[i]) for i, h in enumerate(handles)]
    elif shared:
        # Different increments distinguish an extra write from a lost write.
        increments = (1, 100)
        call = execute
        args = [(h, text(f'UPDATE sample SET n=n+{increments[i]}'), -3)
                for i, h in enumerate(handles)]
    elif phase == 'statement':
        call = execute
        args = [(h, text('UPDATE sample SET n=n+100'), -3) for h in handles]
    else:
        call = end
        args = [(DBC, h, 0) for h in handles]

    def pending(i, launch=False):
        if events and not launch:
            require(not signals[i][1](20), f'Unexpected event {i} while locked')
            return
        rc = call(*args[i])
        if rc != STILL:
            check(rc, kind, handles[i], f'pending {i}')
            raise AssertionError(f'Unexpected synchronous completion {i}')

    def finish(i, expected_error=None):
        h = handles[i]
        if events:
            require(signals[i][1](5000), f'Missing event {i}')
            result = S(-99)
            check(complete(kind, h, C.byref(result)), kind, h, 'SQLCompleteAsync')
            rc = result.value
            require(not signals[i][1](0), f'Duplicate event {i}')
        else:
            deadline = time.monotonic() + 5
            rc = STILL
            while rc == STILL:
                require(time.monotonic() < deadline, f'Poll timeout {i}')
                time.sleep(0.002)
                rc = call(*args[i])
        status = state(kind, h) if rc in (ERROR, INFO) else '-'
        print('Result', i, 'rc', rc, 'SQLSTATE', status)
        if expected_error:
            require((rc, status) == (ERROR, expected_error), f'Expected {expected_error} on {i}')
        else:
            require(rc == SUCCESS, f'Completion failed on {i}')
            if phase == 'open':
                out, size = outputs[i]
                # Count ANSI bytes or UTF-16 code units, without logging the string.
                codec = 'latin-1' if ansi else 'utf-16le'
                value = out.raw.decode(codec).split('\0', 1)[0]
                units = len(value.encode(codec)) // (1 if ansi else 2)
                print('Output', i, 'reported', size.value, 'measured', units)
                require(0 < size.value == units < 4096 and NAMES[i] in value and
                        NAMES[1 - i] not in value, f'Wrong connection output {i}')

    victim = 1 if phase == 'commit' or timeout else 0
    other = 1 - victim
    started = time.monotonic()
    for i in (0, 1):
        pending(i, True)
    time.sleep(0.06)
    for i in (0, 1):
        pending(i)
    target = handles[victim]
    if timeout:
        print('Both pending, timeout', victim)
        finish(victim, 'HYT00')
        elapsed = time.monotonic() - started
        print('Query timeout seconds', round(elapsed, 3))
        require(0.8 <= elapsed < 6, 'Unexpected timeout duration')
    else:
        print('Both pending, cancel', victim)
        check(cancel(target) if legacy else cancel(kind, target), kind, target, 'cancel')
        finish(victim, 'HY008')
    pending(other)
    # In DELETE mode a spill can hold an exclusive lock even against readers.
    if shared and (journal == 'WAL' or not spill):
        sql(gates[1], 'SELECT n FROM sample', initial)
        print('Verified committed value while locked', initial)
    if recovery:
        release_writer()
    else:
        sql(gates[0 if shared else other], 'ROLLBACK')
    finish(other)
    if not shared:
        sql(gates[victim], 'ROLLBACK')

    if phase == 'commit':
        # Probe HY117 without issuing SQL against a potentially suspended DBC.
        child = P()
        rc = alloc(STMT, target, C.byref(child))
        if rc == ERROR:
            require(state(DBC, target) == 'HY117' and not child.value, 'Unexpected suspension')
            print('HY117, disconnect with rollback')
        else:
            check(rc, DBC, target, 'probe transaction')
            check(free(STMT, child), STMT, child, 'release probe')
            args[victim] = (DBC, target, 1)
            pending(victim, True)
            finish(victim)
            print('Explicit rollback')
        check(disconnect(target), DBC, target, 'disconnect after cancel')
        check(free(DBC, target), DBC, target, 'free after cancel')
        clients[victim] = new(DBC, env)
        check(connect(*opening(clients[victim], victim)), DBC, clients[victim], 'reopen')
    elif phase == 'open':
        # A failed connect can cause the manager to replace the driver handle.
        check(change(target, enable, P(1), 0), DBC, target, 'restore async')
        if events:
            check(change(target, event_key, signals[victim][0], -4), DBC, target, 'restore event')
        pending(victim, True)
        finish(victim)
    else:
        before_retry = initial + (increments[other] if shared else victim)
        sql(gates[victim], 'SELECT n FROM sample', before_retry)
        if shared:
            print('Verified before retry', before_retry)
        pending(victim, True)
        finish(victim)
        for st in handles:
            check(free(STMT, st), STMT, st, 'free client statement')

    for i, db in enumerate(clients):
        changed = phase == 'statement' or (phase == 'commit' and i == other)
        expected = initial + sum(increments) if shared else 10 + i + 100 * int(changed)
        sql(gates[i], 'SELECT n FROM sample', expected)
        if recovery:
            sql(db, 'SELECT length(payload) FROM saved INDEXED BY saved_size', len(SAVED))
        if phase != 'commit' or i == victim:
            sql(db, 'SELECT n FROM sample', expected)
        print('Verified', i, 'value', expected)
        for h in (db, gates[i]):
            check(disconnect(h), DBC, h, 'disconnect')
            check(free(DBC, h), DBC, h, 'free connection')
    for event, signaled, release in signals:
        require(not signaled(0) and release(event), 'Unexpected event on cleanup')
    check(free(ENV, env), ENV, env, 'free environment')


def run_case(route, phase, source, *, channel=None):
    if channel is None:
        require(not any(Path.cwd().iterdir()), 'Worker needs an empty private directory')
    else:
        require(phase in ODBC_EXIT_PHASES and Path('shared.db').is_file(), 'Missing writer fixture')
    if WIN:
        import winreg
        require(C.sizeof(P) == 8, 'Use x64 Python')
        key = r'SOFTWARE\ODBC\ODBCINST.INI' + '\\' + DRIVER
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as reg:
            dll = Path(winreg.QueryValueEx(reg, 'Driver')[0])
            require(winreg.QueryValueEx(reg, 'DriverODBCVer')[0] == DRIVER_VERSION, 'ODBC version')
        require(re.fullmatch('(?:attr|cis)-[a-f0-9]{7,40}', source), 'Expected package folder')
        manifest = ROOT.parents[1] / 'packs' / source / 'SHA256SUMS'
        digest = sha256(dll.read_bytes()).hexdigest()
        print('DLL SHA256', digest)
        require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
        lib = C.WinDLL(str(dll) if route == 'directW' else 'odbc32.dll')
    else:
        lib = C.CDLL(source if route == 'directW' else 'libodbc.so.2')
    with ExitStack() as resources:
        exercise(lib, route, phase, source, resources, channel)


def check_shared_file(directory, recovery):
    # Check with a separate SQLite library after the worker closed all handles.
    db = Path(directory).resolve() / 'shared.db'
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as con:
        expected = 1111 if recovery else 111
        require(con.execute('SELECT n FROM sample').fetchall() == [(expected,)], 'Wrong final row')
        if recovery:
            require(con.execute('SELECT id,payload FROM saved').fetchall() == [(1, SAVED)],
                    'Committed BLOB changed')
            schema = con.execute('SELECT name FROM sqlite_master ORDER BY name').fetchall()
            require(schema == [('sample',), ('saved',), ('saved_size',)], f'Wrong schema {schema}')
        require(con.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check')
        return expected


def main():
    if sys.argv[1:2] == ['--worker']:
        run_case(*sys.argv[2:])
        return 0
    folder = ROOT / 'logs'
    folder.mkdir(exist_ok=True)
    path = folder / datetime.now(timezone.utc).strftime('isolation-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path)
    with path.open('x', encoding='utf-8') as log:
        def report(*parts):
            print(*parts, file=log, flush=True)
            print(*parts, flush=True)

        parser = argparse.ArgumentParser()
        parser.add_argument('--package' if WIN else '--library', required=True)
        group = parser.add_mutually_exclusive_group()
        group.add_argument('--shared-writers', action='store_true')
        group.add_argument('--writer-exit', action='store_true')
        group.add_argument('--odbc-writer-exit', action='store_true')
        args = parser.parse_args()
        recovery = args.writer_exit or args.odbc_writer_exit
        shared = args.shared_writers or recovery
        source = args.package if WIN else str(Path(args.library).resolve())
        routes, unavailable = ['directW'], []
        if WIN:
            report('Windows build', sys.getwindowsversion().build)
            dm = C.WinDLL('odbc32.dll')
            routes.extend(('legacyW', 'legacyA'))
            if hasattr(dm, 'SQLCancelHandle'):
                routes.extend(('pollW', 'pollA'))
                if hasattr(dm, 'SQLCompleteAsync'):
                    routes.extend(('eventW', 'eventA'))
                else:
                    unavailable.append('SQLCompleteAsync')
            else:
                unavailable.append('SQLCancelHandle')
        elif shared:
            routes.append('legacyW')
        phases = None
        suite = 'ASYNC ISOLATION'
        if args.odbc_writer_exit:
            phases, suite = ODBC_EXIT_PHASES, 'ODBC WRITER EXIT'
            report('ODBC writer exit, explicit and implicit commits, DELETE and WAL')
        elif args.writer_exit:
            phases, suite = EXIT_PHASES, 'WRITER EXIT'
            report('External writer exit, SQLite', sqlite3.sqlite_version, 'DELETE and WAL')
        elif shared:
            phases, suite = SHARED_PHASES, 'SHARED WRITERS'
            report('Shared writers, DELETE and WAL, cancellation and timeout')
        passed, failed = 0, []
        for route in routes:
            default = ('statement',) if route.startswith('legacy') else ('open', 'statement', 'commit')
            for phase in phases or default:
                print('Probe', route, phase, file=log, flush=True)
                try:
                    # The process boundary also isolates uncollected operations on failure.
                    with tempfile.TemporaryDirectory() as directory:
                        command = [sys.executable, '-u', '-X', 'utf8', str(Path(__file__).resolve()),
                                   '--worker', route, phase, source]
                        proc = subprocess.run(command, cwd=directory, stdout=log,
                                              stderr=subprocess.STDOUT, timeout=25)
                        require(proc.returncode == 0, f'Worker exit {proc.returncode}')
                        if shared:
                            value = check_shared_file(directory, recovery)
                            if recovery:
                                print('Verified committed BLOB and index, no draft table', file=log)
                            print('Verified independent value', value, 'and integrity', file=log)
                except Exception:
                    traceback.print_exc(file=log)
                    failed.append((route, phase))
                    report('FAIL', route, phase)
                else:
                    passed += 1
                    report('PASS', route, phase)
        if unavailable:
            report('Unavailable manager APIs', unavailable)
        if failed:
            report('FAIL', suite, failed)
            return 1
        if unavailable:
            report('PARTIAL', suite, passed)
            return 2
        report('PASS', suite, passed)
        return 0


if __name__ == '__main__':
    sys.exit(main())
