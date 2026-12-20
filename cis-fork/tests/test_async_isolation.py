"""Exercise competing SQLite operations in isolated ODBC clients.

Each case runs in a separate process with a private working directory.
On Windows use --package cis-<revision> or attr-<revision> to check the installed x64 driver.
On Linux use --library with a Unicode test build enabling CIS_ASYNC_DBC.
With --shared-writers, both clients update the same row under DELETE and
WAL. This statement-only mode also works with a standard Linux driver.
With --writer-exit, a disposable external SQLite process commits once
and exits during its next transaction while an ODBC write is pending.
Only the designated lock holder skips normal shutdown.
With --odbc-writer-exit, the exiting process also uses ODBC. It commits
through SQLEndTran or by restoring autocommit before the final transaction.
With --reader-exit, a separate ODBC reader exits with a streaming cursor
or a read transaction open. Check blocked DELETE commits and concurrent WAL commits.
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
    ASYNC_DBC, ASYNC_ENABLE, CONNECTION_TIMEOUT, DBC, DBC_EVENT, DRIVER, DRIVER_VERSION, ENV,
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
READER_EXIT = 74
READER_PHASES = tuple(f'{method}-{reader}-{outcome}' for method in ('endtran', 'autocommit')
                      for reader in ('stream', 'snapshot')
                      for outcome in ('release-DELETE', 'cancel-DELETE', 'timeout-DELETE', 'publish-WAL'))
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
def lock_process(target, role, exit_code):
    # Spawn even on Linux to avoid inheriting any ODBC handles or SQLite locks.
    ctx = mp.get_context('spawn')
    parent, child = ctx.Pipe()
    with parent, child:
        process = ctx.Process(target=target, kwargs={'channel': child})
        process.start()
        child.close()
        try:
            require(parent.poll(6), f'{role} did not acquire lock')

            def release():
                parent.send('exit')
                process.join(4)
                require(process.exitcode == exit_code, f'Unexpected {role} exit {process.exitcode}')
                print(role, 'exited with active transaction', process.exitcode)

            yield parent, release
        finally:
            if process.is_alive():
                process.terminate()
                process.join(3)
            process.close()


@contextmanager
def external_writer(target, spill):
    with lock_process(target, 'Writer', WRITER_EXIT) as (channel, release):
        baseline, size, growth = channel.recv()
        print('Journal bytes', baseline, '->', size, 'spill', spill, 'growth', growth)
        yield release


def exercise(lib, route, phase, source, resources, channel):
    direct = route == 'directW'
    legacy = route.startswith('legacy')
    events = route.startswith('event')
    ansi = route.endswith('A')
    version = ODBC3 if legacy else ODBC380
    prefix = '' if direct else 'DRIVER={' + DRIVER + '};'
    if not WIN and not direct:
        prefix = 'DRIVER=' + source + ';'
    method, writer, reader = None, None, None
    if phase in READER_PHASES:
        start_reader = partial(run_case, route, phase, source)
        method, reader, outcome, journal = phase.split('-')
    elif phase in ODBC_EXIT_PHASES:
        writer = partial(run_case, route, phase, source)
        method, phase = phase.split('-', 1)
    recovery = phase in EXIT_PHASES
    spill = phase.endswith('-spill')
    if recovery:
        phase = phase.rsplit('-', 1)[0]
    shared = phase in SHARED_PHASES
    initial = 1010 if recovery else 10
    if not reader:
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
        name = 'shared.db' if shared or reader else NAMES[i]
        options = f'Database={name};Timeout=8000;JournalMode={journal};NoCreat={int(not create)};'
        if reader and channel is not None:
            options += f'StepAPI={int(reader == "stream")};'
        return (db, None, text(prefix + options), -3, out, 4096 if out is not None else 0,
                C.byref(size) if size is not None else None, 0)

    def integer(st, column=1):
        n, length = I(), L()
        check(data(st, column, 4, C.byref(n), 4, C.byref(length)), STMT, st, 'value')
        require(length.value == 4, f'Unexpected integer size {length.value}')
        return n.value

    def sql(db, query, expected=None):
        st = new(STMT, db)
        check(execute(st, text(query), -3), STMT, st, query)
        if expected is not None:
            check(fetch(st), STMT, st, 'fetch')
            value = integer(st)
            require(value == expected, f'Expected {expected}, got {value}')
        check(free(STMT, st), STMT, st, 'free statement')

    def verify_mode(db, enabled):
        get_db = fn('SQLGetConnectAttrW', P, I, P, I, P)
        value, size = C.c_uint32(99), I()
        rc = get_db(db, AUTOCOMMIT, C.byref(value), C.sizeof(value), C.byref(size))
        check(rc, DBC, db, 'read autocommit')
        require(value.value == int(enabled), 'Unexpected autocommit mode')

    def suspended(db):
        # Probe HY117 on the parent handle before issuing any further SQL.
        probe = P()
        rc = alloc(STMT, db, C.byref(probe))
        if rc == ERROR:
            require(not direct and state(DBC, db) == 'HY117' and not probe.value,
                    'Unexpected suspension after explicit commit')
            return True
        check(rc, DBC, db, 'probe transaction state')
        check(free(STMT, probe), STMT, probe, 'release probe')
        return False

    env = new(ENV, None)
    check(set_env(env, ODBC_VERSION, P(version), 0), ENV, env, 'application version')
    if reader and channel is not None:
        db = new(DBC, env)
        check(connect(*opening(db, 0)), DBC, db, 'open ODBC reader')
        sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
        if reader == 'stream':
            # Leave a third row unread so the cursor never reaches EOF.
            st = new(STMT, db)
            check(set_st(st, 6, None, 0), STMT, st, 'forward-only cursor')
            check(execute(st, text('SELECT n FROM sample ORDER BY id'), -3), STMT, st, 'stream')
            check(fetch(st), STMT, st, 'first row')
            require(integer(st) == 10, 'Unexpected first row')
        else:
            check(set_db(db, AUTOCOMMIT, None, 0), DBC, db, 'manual read')
            sql(db, 'SELECT sum(n) FROM sample', 33)
        channel.send('ready')
        require(channel.poll(15) and channel.recv() == 'read', 'Missing snapshot check')
        if reader == 'stream':
            check(fetch(st), STMT, st, 'second row')
            require(integer(st) == 11, 'Streaming cursor lost its snapshot')
        else:
            sql(db, 'SELECT sum(n) FROM sample', 33)
        channel.send('unchanged')
        require(channel.poll(10) and channel.recv() == 'exit', 'Missing reader exit request')
        os._exit(READER_EXIT)
    if channel is not None:
        # Only the spawned lock holder follows this path. Start a new manual
        # transaction after an implicit commit, stay in manual mode after SQLEndTran.
        db = new(DBC, env)
        check(connect(*opening(db, 0)), DBC, db, 'open ODBC writer')

        def begin():
            check(set_db(db, AUTOCOMMIT, None, 0), DBC, db, 'manual commit')
            verify_mode(db, False)

        def commit():
            if method == 'endtran':
                check(end(DBC, db, COMMIT), DBC, db, 'commit first transaction')
            else:
                check(set_db(db, AUTOCOMMIT, P(1), 0), DBC, db, 'restore autocommit')
            verify_mode(db, method == 'autocommit')
            print('ODBC writer committed', method, route, flush=True)

        write_transactions(journal, spill, channel, partial(sql, db), begin, commit)
        raise AssertionError('Unexpected return from ODBC writer')
    count = 1 if reader else 2
    gates = [new(DBC, env) for _ in range(count)]
    clients = [new(DBC, env) for _ in range(count)]
    for i, gate in enumerate(gates):
        check(connect(*opening(gate, i, create=True)), DBC, gate, 'open observer')
        require(Path('shared.db' if shared or reader else NAMES[i]).is_file(), 'Missing private database')
        if reader:
            sql(gate, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
            sql(gate, 'CREATE TABLE sample(id INTEGER PRIMARY KEY, n INTEGER, payload BLOB)')
            sql(gate, "INSERT INTO sample VALUES(1,10,X'00'),(2,11,X'00'),(3,12,X'00')")
            sql(gate, 'CREATE INDEX by_value ON sample(n)')
        elif not shared or i == 0:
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

    if reader:
        peer, release_reader = resources.enter_context(lock_process(start_reader, 'Reader', READER_EXIT))
        require(peer.recv() == 'ready', 'Missing initial snapshot')
        db = clients[0]
        if outcome == 'timeout':
            check(set_db(db, CONNECTION_TIMEOUT, P(1), 0), DBC, db, 'one-second connection timeout')
        check(set_db(db, AUTOCOMMIT, None, 0), DBC, db, 'manual write')
        sql(db, f"UPDATE sample SET n=n+100,payload=X'{SAVED.hex()}'")
        sql(db, 'SELECT sum(n) FROM sample', 333)
        sql(gates[0], 'SELECT sum(n) FROM sample', 33)
    elif recovery:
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
    if reader and method == 'autocommit':
        call = set_db
        args = [(clients[0], AUTOCOMMIT, P(1), 0)]
    elif phase == 'open':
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

    def cleanup():
        for client, observer in zip(clients, gates):
            for h in (client, observer):
                check(disconnect(h), DBC, h, 'disconnect')
                check(free(DBC, h), DBC, h, 'free connection')
        for event, signaled, release in signals:
            require(not signaled(0) and release(event), 'Unexpected event on cleanup')
        check(free(ENV, env), ENV, env, 'free environment')

    def commit_with_reader():
        gate, db = gates[0], clients[0]
        interrupted = outcome in ('cancel', 'timeout')
        started = time.monotonic()
        pending(0, True)
        if journal == 'WAL':
            finish(0)
            sql(gate, 'SELECT sum(n) FROM sample', 333)
            st = new(STMT, gate)
            check(execute(st, text('PRAGMA wal_checkpoint(PASSIVE)'), -3), STMT, st, 'checkpoint')
            check(fetch(st), STMT, st, 'checkpoint row')
            busy, frames, copied = (integer(st, col) for col in (1, 2, 3))
            check(free(STMT, st), STMT, st, 'free checkpoint')
            require(busy == 0 and 0 <= copied < frames, 'Expected reader to pin WAL frames')
            print('Published 333 with reader active, WAL frames', frames, 'copied', copied)
        else:
            time.sleep(0.06)
            pending(0)
            if outcome == 'cancel':
                check(cancel(DBC, db), DBC, db, 'cancel commit')
                finish(0, 'HY008')
            elif outcome == 'timeout':
                finish(0, 'HYT01')
                elapsed = time.monotonic() - started
                require(0.8 <= elapsed < 6, 'Unexpected connection timeout')
                print('Connection timeout seconds', round(elapsed, 3))
        peer.send('read')
        require(peer.poll(4) and peer.recv() == 'unchanged', 'Reader snapshot changed')
        print('Verified original reader snapshot', reader)
        if outcome == 'release':
            pending(0)
            print('Commit still pending before reader exit')
        release_reader()
        if outcome == 'release':
            finish(0)

        # Autocommit retries the pending commit. Explicit failures roll back,
        # including Windows managers that suspend the connection after SQLEndTran.
        rollback = interrupted and method == 'endtran'
        if rollback and suspended(db):
            check(disconnect(db), DBC, db, 'disconnect with rollback')
            check(free(DBC, db), DBC, db, 'free suspended connection')
            db = clients[0] = new(DBC, env)
            check(connect(*opening(db, 0)), DBC, db, 'reopen after rollback')
            print('HY117 disconnect rollback and reconnect')
        else:
            if interrupted:
                verify_mode(db, False)
                sql(db, 'SELECT sum(n) FROM sample', 333)
                if rollback:
                    args[0] = (DBC, db, 1)
                pending(0, True)
                finish(0)
                print('Explicit rollback' if rollback else 'Autocommit retry')
            verify_mode(db, method == 'autocommit')
            if events:
                check(set_db(db, DBC_EVENT, None, -4), DBC, db, 'detach event')
            check(set_db(db, ASYNC_DBC, None, 0), DBC, db, 'disable async')
        expected = 33 if rollback else 333
        # Check visibility before changing mode, which could itself commit.
        sql(gate, 'SELECT sum(n) FROM sample', expected)
        check(set_db(db, AUTOCOMMIT, P(1), 0), DBC, db, 'restore autocommit')
        verify_mode(db, True)
        sql(db, 'UPDATE sample SET n=n+1000 WHERE id=1')
        sql(gate, 'SELECT sum(n) FROM sample INDEXED BY by_value', expected + 1000)
        if journal == 'WAL':
            sql(gate, 'PRAGMA wal_checkpoint(TRUNCATE)', 0)
            wal = Path('shared.db-wal')
            require(not wal.exists() or wal.stat().st_size == 0, 'Reader still pins WAL')
            print('WAL truncated after reader exit')
        print('Verified recovery sum', expected, 'after reuse', expected + 1000)

    if reader:
        commit_with_reader()
        cleanup()
        return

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
        if suspended(target):
            print('HY117, disconnect with rollback')
        else:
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
    cleanup()


def run_case(route, phase, source, *, channel=None):
    if channel is None:
        require(not any(Path.cwd().iterdir()), 'Worker needs an empty private directory')
    else:
        require(phase in ODBC_EXIT_PHASES + READER_PHASES and Path('shared.db').is_file(),
                'Missing lock holder fixture')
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


def check_reader_file(directory, phase):
    method, _, outcome, journal = phase.split('-')
    rollback = method == 'endtran' and outcome in ('cancel', 'timeout')
    delta, payload = (0, b'\0') if rollback else (100, SAVED)
    expected = [(i, 9 + i + delta + (1000 if i == 1 else 0), payload) for i in (1, 2, 3)]
    path = Path(directory).resolve() / 'shared.db'
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as con:
        require(con.execute('PRAGMA journal_mode').fetchone()[0].upper() == journal, 'Journal mode')
        rows = con.execute('SELECT * FROM sample INDEXED BY by_value ORDER BY id').fetchall()
        require(rows == expected, f'Unexpected rows {rows}')
        require(con.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check')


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
        group.add_argument('--reader-exit', action='store_true')
        args = parser.parse_args()
        recovery = args.writer_exit or args.odbc_writer_exit
        shared = args.shared_writers or recovery
        source = args.package if WIN else str(Path(args.library).resolve())
        routes, unavailable = ['directW'], []
        if WIN:
            report('Windows build', sys.getwindowsversion().build)
            dm = C.WinDLL('odbc32.dll')
            if not args.reader_exit:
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
        if args.reader_exit:
            phases, suite = READER_PHASES, 'ODBC READER EXIT'
            report('ODBC readers with open cursor or snapshot, explicit and implicit commits')
        elif args.odbc_writer_exit:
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
                        if args.reader_exit:
                            check_reader_file(directory, phase)
                            print('Verified independent rows, BLOBs, index and integrity', file=log)
                        elif shared:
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
