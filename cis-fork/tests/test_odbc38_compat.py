"""Compare ODBC 3.0 and 3.8 applications on the installed ODBC 3.8 driver.

On Linux pass the absolute path to a Unicode driver as the only argument.
Unknown C types must fail with HY003. Optional manager functions are logged.
"""
import ctypes as C
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import traceback

from test_odbc_inventory import CANCEL_IDS, windows_cancel_ids

ROOT = Path(__file__).resolve().parent
P, S, U, I, L = C.c_void_p, C.c_short, C.c_ushort, C.c_int, C.c_ssize_t
ENV, DBC, STMT = 1, 2, 3
SUCCESS, INFO, STILL, ERROR = 0, 1, 2, -1
ODBC_VERSION, ODBC3, ODBC380 = 200, 3, 380
ASYNC_ENABLE, STMT_EVENT, NOTIFY_CALLBACK, NOTIFY_CONTEXT = 4, 29, 30, 31
LOGIN_TIMEOUT, CONNECTION_TIMEOUT = 103, 113
ASYNC_DBC, DBC_EVENT, DBC_CALLBACK, DBC_CONTEXT = 117, 119, 120, 121
DBC_SUPPORTED = sys.platform == 'win32'
DRIVER_C_TYPE_BASE = 0x4000
DRIVER = 'SQLite3 ODBC Driver (CIS fork)'
DRIVER_VERSION = '03.80'


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def wide(text):
    return C.create_string_buffer((text + '\0').encode('utf-16le'))


def windows_event():
    kernel = C.WinDLL('kernel32', use_last_error=True)
    create = kernel.CreateEventW
    create.argtypes, create.restype = (P, I, I, P), P
    wait = kernel.WaitForSingleObject
    wait.argtypes, wait.restype = (P, C.c_uint32), C.c_uint32
    release = kernel.CloseHandle
    release.argtypes, release.restype = (P,), I
    event = create(None, False, False, None)  # Auto-reset, initially clear.
    require(event, 'CreateEventW')

    def signaled(ms):
        status = wait(event, ms)
        require(status in (0, 258), f'WaitForSingleObject {status}')
        return status == 0

    return event, signaled, release


def probe(lib, prefix, version, workdir, dll=None):
    def fn(name, *args):
        f = getattr(lib, name)
        f.argtypes, f.restype = args, S
        return f

    alloc = fn('SQLAllocHandle', S, P, P)
    free = fn('SQLFreeHandle', S, P)
    diag = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
    info = fn('SQLGetInfoW', P, U, P, S, P)
    functions = fn('SQLGetFunctions', P, U, P)
    connect = fn('SQLDriverConnectW', P, P, P, S, P, S, P, U)
    disconnect = fn('SQLDisconnect', P)
    bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
    execute = fn('SQLExecDirectW', P, P, I)
    fetch = fn('SQLFetch', P)
    data = fn('SQLGetData', P, U, S, P, L, P)
    close = fn('SQLFreeStmt', P, U)
    cancel = fn('SQLCancel', P)
    by_handle = fn('SQLCancelHandle', S, P) if hasattr(lib, 'SQLCancelHandle') else None
    complete = fn('SQLCompleteAsync', S, P, P) if hasattr(lib, 'SQLCompleteAsync') else None

    def state(kind, handle, connection_warning=False):
        buf, message = C.create_string_buffer(12), C.create_string_buffer(1024)
        length = S()
        rc = diag(kind, handle, 1, buf, None, message, 512, C.byref(length))
        if rc == 100:
            return 'no diagnostic record'
        if connection_warning and rc in (SUCCESS, INFO):
            text = message.raw[:2 * min(511, max(0, length.value))].decode('utf-16le', 'replace')
            print('In-memory connection warning', ' '.join(text.split()))
        return buf.raw[:10].decode('utf-16le') if rc in (SUCCESS, INFO) else f'diag={rc}'

    def check(rc, kind, handle, label):
        if rc != SUCCESS:
            status = state(kind, handle, label == 'connect' and rc == INFO) if rc in (ERROR, INFO) else '-'
            print(label, 'rc', rc, status)
            require(rc == INFO, label)

    @contextmanager
    def handle(kind, parent):
        h = P()
        rc = alloc(kind, parent, C.byref(h))
        if rc not in (SUCCESS, INFO):
            status = state(ENV if kind == DBC else DBC, parent) if parent and rc == ERROR else '-'
            raise AssertionError(f'allocate {kind} rc {rc} parent SQLSTATE {status}')
        try:
            yield h
        finally:
            rc = free(kind, h)
            if rc != SUCCESS:
                print('release', kind, rc)
                if sys.exc_info()[0] is None:
                    raise AssertionError(f'release {kind}')

    def check_dbms_version(db):
        with handle(STMT, db) as stmt:
            check(execute(stmt, wide('SELECT sqlite_version()'), -3), STMT, stmt, 'runtime version')
            check(fetch(stmt), STMT, stmt, 'fetch runtime version')
            buf = C.create_string_buffer(64)
            check(data(stmt, 1, 1, buf, len(buf), C.byref(L())), STMT, stmt, 'read runtime version')
            runtime = buf.value.decode('ascii')
        major, minor, patch, *suffix = runtime.split('.')
        expected = '.'.join([major.zfill(2), minor.zfill(2), patch.zfill(4), *suffix])
        for name, encoding, unit in [('SQLGetInfoW', 'utf-16le', 2), ('SQLGetInfo', 'ascii', 1)]:
            if not hasattr(lib, name):
                continue
            call = fn(name, P, U, P, S, P)
            raw = expected.encode(encoding)
            buf, n = C.create_string_buffer(128), S(-1)
            check(call(db, 18, buf, len(buf), C.byref(n)), DBC, db, name)
            require(n.value == len(raw) and buf.raw[:n.value] == raw, name + ' SQL_DBMS_VER')
            if not prefix:
                n.value = -1
                require(call(db, 18, None, 0, C.byref(n)) == SUCCESS and
                        n.value == len(raw), name + ' length')
                n.value = -1
                small = C.create_string_buffer(b'!' * (4 * unit + 1))
                require(call(db, 18, small, 4 * unit, C.byref(n)) == INFO and
                        state(DBC, db) == '01004' and n.value == len(raw) and
                        small.raw == raw[:3 * unit] + bytes(unit) + b'!\0', name + ' truncation')
            print('PASS SQL_DBMS_VER', name, runtime, expected)

    def report(db):
        check_dbms_version(db)
        for key, label in ((171, 'SQL_DM_VER'), (10, 'SQL_ODBC_VER'), (77, 'SQL_DRIVER_ODBC_VER'),
                           (10021, 'SQL_ASYNC_MODE'), (10022, 'SQL_MAX_ASYNC_CONCURRENT_STATEMENTS'),
                           (10023, 'SQL_ASYNC_DBC_FUNCTIONS'), (10025, 'SQL_ASYNC_NOTIFICATION')):
            buf, length = C.create_string_buffer(256), S(-1)
            rc = info(db, key, buf, len(buf), C.byref(length))
            if rc == ERROR:
                print(label, state(DBC, db))
                require(key not in (77, 10021) and (prefix or key == 171), label)
                require(key != 10025 or not (sys.platform == 'win32' and complete
                                             and version == ODBC380), label)
                continue
            check(rc, DBC, db, label)
            require(0 <= length.value < len(buf), label)
            raw = buf.raw[:length.value]
            if key < 200:
                value = raw.decode('utf-16le')
            else:
                require(len(raw) == 4, label)
                value = int.from_bytes(raw, 'little')
            print(label, value)
            if key == 77:
                require(value == DRIVER_VERSION, 'Unexpected driver version')
            if key == 10 and not prefix:
                require(value == ('03.80' if version == ODBC380 else '03.00'), label)
            if key == 10021:
                require(value == 2, 'Expected statement async')
            if key == 10023 and (not prefix or (complete and version == ODBC380)):
                require(value == int(DBC_SUPPORTED), 'Unexpected async connection support')
            if key == 10025 and (not prefix or (complete and version == ODBC380)):
                require(value == int(sys.platform == 'win32'), 'Unexpected notification support')
        selected = None
        for key in (5, *CANCEL_IDS):
            label = 'SQLCancel' if key == 5 else 'SQLCancelHandle'
            supported = U(99)
            rc = functions(db, key, C.byref(supported))
            diagnostic = state(DBC, db) if rc == ERROR else None
            print('SQLGetFunctions', label, key, diagnostic or supported.value)
            require(rc in (SUCCESS, INFO, ERROR), label)
            if key == 5:
                require(rc >= 0 and supported.value == 1, 'SQLCancel not reported')
            elif rc >= 0 and supported.value == 1:
                selected = key
                break
            elif rc == ERROR:
                require(diagnostic == 'HY095', 'Unexpected function lookup failure')
        print('Manager exports' if prefix else 'Driver exports',
              'SQLCancelHandle', bool(by_handle), 'SQLCompleteAsync', bool(complete))
        if not prefix or (sys.platform == 'win32' and by_handle):
            require(selected is not None and by_handle, 'Missing SQLCancelHandle support')
        print('SQLCancelHandle selected', selected, 'candidate order', CANCEL_IDS)
        return selected

    def inputs(db):
        with handle(STMT, db) as st:
            def ok(rc, label):
                check(rc, STMT, st, label)
            ok(fn('SQLPrepareW', P, P, I)(st, wide('SELECT ?, ? + 1'), -3), 'prepare')
            text = 'Тест Ω'
            source, number = wide(text), I(41)
            length = L(len(text.encode('utf-16le')))
            ok(bind(st, 1, 1, -8, -9, 32, 0, source, len(source), C.byref(length)), 'wide bind')
            ok(bind(st, 2, 1, 4, 4, 10, 0, C.byref(number), 4, None), 'integer bind')
            ok(fn('SQLExecute', P)(st), 'execute')
            ok(fetch(st), 'fetch')
            out, size = C.create_string_buffer(128), L()
            ok(data(st, 1, -8, out, len(out), C.byref(size)), 'wide data')
            require(size.value == length.value and out.raw[:size.value].decode('utf-16le') == text,
                    'Unicode round trip')
            result = I()
            ok(data(st, 2, 4, C.byref(result), 4, C.byref(size)), 'integer data')
            require(result.value == 42 and size.value == 4, 'integer round trip')
            print('PASS prepared Unicode and integer')

        with handle(STMT, db) as st:
            check(execute(st, wide("SELECT '00112233-4455-6677-8899-aabbccddeeff'"), -3),
                  STMT, st, 'GUID query')
            check(fetch(st), STMT, st, 'GUID row')
            guid, size = C.create_string_buffer(16), L()
            check(data(st, 1, -11, guid, len(guid), C.byref(size)), STMT, st, 'SQL_C_GUID')
            require(size.value == 16 and guid.raw == bytes.fromhex('33221100554477668899aabbccddeeff'),
                    'GUID result')
            print('PASS SQL_C_GUID')

        # No execution or fetch with an unknown binding. Use a fresh handle per call.
        failures = []

        def observe(stmt, name, rc):
            status = state(STMT, stmt) if rc in (ERROR, INFO) else '-'
            print('Unknown C type 0x4000', name, 'rc', rc, status)
            if rc != ERROR or status != 'HY003':
                failures.append(name)

        storage, size = C.create_string_buffer(64), L()
        with handle(STMT, db) as st:
            observe(st, 'SQLBindParameter',
                    bind(st, 1, 1, DRIVER_C_TYPE_BASE, 4, 10, 0, storage, len(storage), None))
        with handle(STMT, db) as st:
            bind_col = fn('SQLBindCol', P, U, S, P, L, P)
            observe(st, 'SQLBindCol',
                    bind_col(st, 1, DRIVER_C_TYPE_BASE, storage, len(storage), C.byref(size)))
        with handle(STMT, db) as st:
            check(execute(st, wide('SELECT 42'), -3), STMT, st, 'C type query')
            check(fetch(st), STMT, st, 'C type row')
            observe(st, 'SQLGetData',
                    data(st, 1, DRIVER_C_TYPE_BASE, storage, len(storage), C.byref(size)))
        require(not failures, f'Expected HY003 for {failures}')
        print('PASS invalid C types')

    def notifications(st, change, readback):
        """Collect once, without polling. Only the manager owns the Win32 event."""
        pending = None
        attached = False

        def set_attr(key, value):
            check(change(st, key, value, -4), STMT, st, f'notification attribute {key}')

        if prefix:
            if not complete:
                print('Manager has no SQLCompleteAsync, polling only')
                return
            event, signaled, release = windows_event()
        else:
            ready, replies = threading.Event(), []
            caller = threading.get_ident()
            token = C.c_uint64(42)

            @C.WINFUNCTYPE(S, P, I)
            def collect(context, last):
                # Model an immediate re-entry by the manager on its callback thread.
                try:
                    func, args = pending
                    valid = (context == C.addressof(token) and last == 1 and
                             threading.get_ident() != caller and not replies)
                    replies.append(func(*args) if valid else -99)
                except Exception:
                    traceback.print_exc()
                    replies.append(-98)
                ready.set()
                return SUCCESS

            def signaled(ms):
                if not ready.wait(ms / 1000):
                    return False
                ready.clear()
                return True

        def run(func, *params, expected=SUCCESS, interrupt=False):
            nonlocal pending
            args = (st, *params)
            label = func.__name__
            require(not signaled(0), f'Stale signal before {label}')
            pending = func, args  # Keep argument buffers alive through completion.
            first = func(*args)
            if first != STILL:
                diagnostic = state(STMT, st) if first in (ERROR, INFO) else '-'
                raise AssertionError(f'{label} rc {first} {diagnostic}, expected SQL_STILL_EXECUTING')
            if interrupt:
                time.sleep(0.02)
                check(by_handle(STMT, st), STMT, st, 'cancel notified statement')
            if not signaled(12000):
                cancel(st)
                raise TimeoutError(f'Missing notification for {label}')
            if prefix:
                result = S(-99)
                status = complete(STMT, st, C.byref(result))
                require(status == SUCCESS, f'SQLCompleteAsync {label} rc {status}')
                rc = result.value
            else:
                require(len(replies) == 1, f'Callback count {label}')
                rc = replies.pop()
            pending = None
            diagnostic = state(STMT, st) if rc == ERROR else '-'
            require(rc == expected, f'{label} completion {rc} {diagnostic}, expected {expected}')
            require(not signaled(0), f'Duplicate signal for {label}')
            return diagnostic

        try:
            if prefix:
                set_attr(STMT_EVENT, event)
                attached = True
                print('Testing SQL_ATTR_ASYNC_STMT_EVENT and SQLCompleteAsync')
            else:
                # Keep the callback alive even if the isolated worker times out.
                lib.notification_callback = collect
                set_attr(NOTIFY_CONTEXT, C.byref(token))
                set_attr(NOTIFY_CALLBACK, collect)
                print('Testing direct statement callback and immediate collection')
            prepare = fn('SQLPrepareW', P, P, I)
            prepared = fn('SQLExecute', P)
            tables = fn('SQLTablesW', P, P, S, P, S, P, S, P, S)
            for i in range(16):
                query = wide(f'SELECT {i + 10}')
                if i == 0:
                    run(prepare, query, -3)
                    run(prepared)
                else:
                    run(execute, query, -3)
                run(fetch)
                value, size = I(), L()
                check(data(st, 1, 4, C.byref(value), 4, C.byref(size)), STMT, st, 'notified data')
                require(value.value == i + 10 and size.value == 4, 'Stale result')
                run(fetch, expected=100)
                check(close(st, 0), STMT, st, 'close notified cursor')
            run(tables, None, 0, None, 0, wide('missing_table_346'), -3, None, 0)
            run(fetch, expected=100)
            check(close(st, 0), STMT, st, 'close notified catalog')
            print('PASS notifications prepare execute 16 queries fetch no data catalog')
            error = run(execute, wide('SELECT * FROM missing_table_346'), -3, expected=ERROR)
            require(error in ('HY000', '42S02', '42000'), f'Query diagnostic {error}')
            slow = wide('WITH RECURSIVE t(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM t '
                        'WHERE n<18000000) SELECT sum(n) FROM t')
            canceled = run(execute, slow, -3, expected=ERROR, interrupt=True)
            require(canceled == 'HY008', f'Cancellation diagnostic {canceled}')
            run(execute, wide('SELECT 42'), -3)
            run(fetch)
            check(close(st, 0), STMT, st, 'close after cancellation')
            print('PASS notifications error', error, 'cancel HY008 reuse')
            check(change(st, ASYNC_ENABLE, None, 0), STMT, st, 'disable async')
            check(execute(st, wide('SELECT 42'), -3), STMT, st, 'synchronous execution')
            check(close(st, 0), STMT, st, 'close sync')
            require(not signaled(0), 'Signal during synchronous execution')
            check(change(st, ASYNC_ENABLE, P(1), 0), STMT, st, 'restore async')
            run(execute, wide('SELECT 43'), -3)
            run(fetch)
            check(close(st, 0), STMT, st, 'close after restoring notifications')
            if prefix:
                set_attr(STMT_EVENT, None)
                attached = False
            else:
                set_attr(NOTIFY_CALLBACK, None)
                set_attr(NOTIFY_CONTEXT, None)
                del lib.notification_callback
            readback(False)
            require(not signaled(10), 'Signal during ordinary polling')
            print('PASS notifications sync and polling restored')
        finally:
            # On failure the isolated worker exits and releases any live event.
            if prefix and not attached:
                release(event)

    def async_checks(db):
        with handle(STMT, db) as st:
            def ok(rc, label):
                check(rc, STMT, st, label)
            change = fn('SQLSetStmtAttrW', P, I, P, I)
            ok(change(st, 4, P(1), 0), 'async enable')

            def finish(func, args, first, via_complete=False):
                rc = first
                deadline = time.monotonic() + 12
                while rc == STILL:
                    if time.monotonic() >= deadline:
                        cancel(st)
                        raise TimeoutError(func.__name__)
                    time.sleep(0.002)
                    if via_complete:
                        result = S(-99)
                        status = complete(STMT, st, C.byref(result))
                        if status == SUCCESS:
                            rc = result.value
                            continue
                        print('SQLCompleteAsync unavailable rc', status,
                              state(STMT, st) if status == ERROR else '-', 'poll original function')
                        via_complete = False
                    rc = func(*args)
                return rc, via_complete

            def readback(use_complete):
                args = (st, wide('SELECT 42'), -3)
                first = execute(*args)
                rc, used = finish(execute, args, first, use_complete and first == STILL)
                ok(rc, 'async readback')
                ok(finish(fetch, (st,), fetch(st))[0], 'async fetch')
                result, size = I(), L()
                ok(data(st, 1, 4, C.byref(result), 4, C.byref(size)), 'readback data')
                require(result.value == 42 and size.value == 4, 'statement reuse')
                ok(close(st, 0), 'close cursor')
                print('PASS readback', 'SQLCompleteAsync' if used else 'ordinary polling')

            readback(bool(complete) and version == ODBC380)
            if not prefix:
                with handle(STMT, db) as peer:
                    args = (st, wide('SELECT 42'), -3)
                    first = execute(*args)
                    require(first == STILL, 'Expected pending statement')
                    wrong = by_handle(DBC, db)
                    diagnostic = state(DBC, db) if wrong == ERROR else '-'
                    other = by_handle(STMT, peer)
                    ok(finish(execute, args, first)[0], 'unaffected statement')
                    require(wrong == ERROR and diagnostic == 'HY010' and other == SUCCESS,
                            'Incorrect cancellation target')
                    ok(finish(fetch, (st,), fetch(st))[0], 'unaffected fetch')
                    value, size = I(), L()
                    ok(data(st, 1, 4, C.byref(value), 4, C.byref(size)), 'unaffected result')
                    require(value.value == 42, 'Wrong statement canceled')
                    ok(close(st, 0), 'close cursor')
                    print('PASS DBC and peer cancellation preserve pending statement')
            for method in ('SQLCancel', 'SQLCancelHandle'):
                if method == 'SQLCancelHandle' and not by_handle:
                    print('SQLCancelHandle unavailable')
                    continue
                # Finite, read-only query. Retain the exact argument buffer during polling.
                args = (st, wide('WITH RECURSIVE t(n) AS (VALUES(0) UNION ALL '
                                 'SELECT n+1 FROM t WHERE n<18000000) SELECT sum(n) FROM t'), -3)
                first = execute(*args)
                require(first == STILL, f'Expected asynchronous query, rc={first}')
                time.sleep(0.02)
                requested = cancel(st) if method == 'SQLCancel' else by_handle(STMT, st)
                fallback = requested not in (SUCCESS, INFO)
                print(method, 'request rc', requested,
                      state(STMT, st) if requested == ERROR else '-')
                if fallback:
                    print('Retry with SQLCancel')
                    ok(cancel(st), 'fallback cancellation')
                rc, _ = finish(execute, args, STILL)
                status = state(STMT, st) if rc == ERROR else '-'
                print(method, 'completion', rc, status, 'fallback', fallback)
                require(rc == ERROR and status == 'HY008', 'Cancellation not confirmed')
                require(not fallback or (method != 'SQLCancel' and not supported_id),
                        'Advertised cancellation failed')
                readback(False)
            if version == ODBC380 and sys.platform == 'win32':
                notifications(st, change, readback)

    def direct_handles(env, db):
        require(by_handle(DBC, None) == -2 and by_handle(STMT, None) == -2, 'Null handles')
        require(by_handle(ENV, env) == ERROR and state(ENV, env) == 'HY092', 'ENV cancel')
        require(by_handle(STMT, db) == -2 and by_handle(DBC, env) == -2, 'Handle type mismatch')
        with handle(4, db) as desc:
            require(by_handle(4, desc) == ERROR and state(4, desc) == 'HY092', 'DESC cancel')
            require(by_handle(STMT, desc) == -2, 'Descriptor as statement')
        with handle(STMT, db) as st:
            require(by_handle(DBC, st) == -2, 'Statement as connection')
            check(execute(st, wide('SELECT 42'), -3), STMT, st, 'idle query')
            require(by_handle(STMT, st) == SUCCESS, 'Idle statement')
            check(fetch(st), STMT, st, 'Idle cancellation closed a 3.x cursor')
            check(close(st, 0), STMT, st, 'close')
            token, length = I(42), L(-2)
            check(bind(st, 1, 1, 1, 12, 8, 0, C.byref(token), 8, C.byref(length)), STMT, st, 'DAE bind')
            require(execute(st, wide('SELECT ?'), -3) == 99, 'Expected SQL_NEED_DATA')
            require(by_handle(STMT, st) == SUCCESS, 'DAE cancel')
            check(close(st, 3), STMT, st, 'reset parameters')
            check(execute(st, wide('SELECT 42'), -3), STMT, st, 'reuse after DAE')
            check(fetch(st), STMT, st, 'fetch after DAE')
        browse = fn('SQLBrowseConnectW', P, P, S, P, S, P)
        with handle(DBC, env) as other:
            out, n = C.create_string_buffer(1024), S()
            require(browse(other, wide('Database=?;'), -3, out, 512, C.byref(n)) == 99, 'Browse')
            require(by_handle(DBC, other) == ERROR and state(DBC, other) == 'HY010', 'Browse guard')
            check(browse(other, wide('Database=:memory:;'), -3, out, 512, C.byref(n)),
                  DBC, other, 'Continue browse')
            check(disconnect(other), DBC, other, 'Browse disconnect')
        print('PASS invalid handles, browse guard, idle cursor and deferred parameter reuse')

    def blocked_call(db, call, label, peer=None):
        # Keep all SQL and handle buffers alive until the original call returns.
        done, started, result = threading.Event(), threading.Event(), []

        def run():
            started.set()
            try:
                rc = call()
                result.append((rc, state(DBC, db) if rc == ERROR else '-'))
            finally:
                done.set()

        thread = threading.Thread(target=run)
        thread.start()
        try:
            require(started.wait(2) and not done.wait(0.1), f'{label} did not block: {result}')
            if peer:
                require(by_handle(STMT, peer) == ERROR and not done.wait(0.03),
                        'Statement cancel affected connection')
            before = time.monotonic()
            request = by_handle(DBC, db)
            require(done.wait(6), f'{label} still blocked')
            elapsed = time.monotonic() - before
            print(label, 'cancel rc', request, 'completion', result, 'seconds', round(elapsed, 3))
            require(request == SUCCESS and result == [(ERROR, 'HY008')] and elapsed < 3,
                    f'{label} cancellation not confirmed')
            if peer:
                require(state(STMT, peer) == 'HY010', 'Missing statement sequence diagnostic')
                print('PASS statement cancellation preserves pending commit')
        finally:
            thread.join()

    def async_connections(env, sql, suspended):
        """Exercise real file locks. Never poll the original API in DM event mode."""
        change = fn('SQLSetConnectAttrW', P, I, P, I)
        read = fn('SQLGetConnectAttrW', P, I, P, I, P)
        end = fn('SQLEndTran', S, P, S)
        browse = fn('SQLBrowseConnectW', P, P, S, P, S, P)
        by_name = fn('SQLConnectW', P, P, S, P, S, P, S)
        path = Path(tempfile.mkdtemp(dir=workdir)) / 'async.db'
        text = prefix + f'Database={path};Timeout=5000;JournalMode=DELETE;StepAPI=0;'
        output_errors = []

        def set_attr(db, key, value, size=0):
            check(change(db, key, value, size), DBC, db, f'Async DBC setting {key}')

        def guards(db):
            # The manager has not collected the result yet, even for a fast worker.
            value, size = C.c_uint32(), I()
            require(disconnect(db) == ERROR and state(DBC, db) == 'HY010', 'Pending disconnect')
            require(change(db, ASYNC_DBC, None, 0) == ERROR and state(DBC, db) == 'HY010',
                    'Disabled while pending')
            require(free(DBC, db) == ERROR and state(DBC, db) == 'HY010', 'Freed pending DBC')
            require(read(db, ASYNC_DBC, C.byref(value), 4, C.byref(size)) == SUCCESS and
                    (value.value, size.value) == (1, 4), 'Pending async mode')
            require(read(db, ASYNC_ENABLE, C.byref(value), 4, None) == SUCCESS and
                    value.value == 0, 'Async statement enabled by DBC')
            flag = U()
            require(functions(db, 5, C.byref(flag)) == SUCCESS and flag.value, 'Pending functions')
            require(info(db, 10023, C.byref(value), 4, None) == SUCCESS and value.value == 1,
                    'Pending capabilities')
            require(state(DBC, db) == 'no diagnostic record', 'Stale sequence error')

        def run(db, func, *args, expected=None, cancel_now=False, conflict=False,
                peer=None, before_collect=None):
            label = func.__name__
            start = time.monotonic()
            rc = func(db, *args) if func is not end else end(DBC, db, *args)
            launch = time.monotonic() - start
            if rc != STILL:
                status = state(DBC, db) if rc in (ERROR, INFO) else '-'
                raise AssertionError(f'{mode} {label} first rc {rc} {status}, expected STILL')
            if not prefix and conflict:
                guards(db)
            if cancel_now:
                request = by_handle(DBC, db)
                print('Async DBC', mode, label, 'cancel rc', request,
                      state(DBC, db) if request == ERROR else '-')
                require(request == SUCCESS, f'{label} cancellation request')
            if event and prefix:
                require(signaled(8000), f'Missing connection event for {label}')
                result = S(-99)
                status = complete(DBC, db, C.byref(result))
                if status == ERROR:
                    print('SQLCompleteAsync', label, 'SQLSTATE', state(DBC, db))
                require(status == SUCCESS and result.value != STILL,
                        f'{label} SQLCompleteAsync rc {status} result {result.value}')
                rc = result.value
                require(not signaled(0), f'Duplicate connection event for {label}')
            elif event:
                require(ready.wait(8), f'Missing callback for {label}')
                ready.clear()
                require(replies == [(event, 1, False)], f'Wrong DBC callback {replies}')
                replies.clear()
                if before_collect:
                    before_collect()
                if peer:
                    require(by_handle(STMT, peer) == ERROR and state(STMT, peer) == 'HY010',
                            'Statement cancellation accepted before DBC collection')
                    require(by_handle(DBC, db) == SUCCESS, 'Late DBC cancel')
                rc = func(db, *args) if func is not end else end(DBC, db, *args)
                require(rc != STILL, 'DBC callback before completion')
            else:
                while rc == STILL:
                    if time.monotonic() - start > 8:
                        by_handle(DBC, db)
                        raise TimeoutError(label)
                    time.sleep(0.002)
                    rc = func(db, *args) if func is not end else end(DBC, db, *args)
            elapsed = time.monotonic() - start
            status = state(DBC, db) if rc in (ERROR, INFO) else '-'
            print('Async DBC', mode, label, 'launch', round(launch, 3), 'total',
                  round(elapsed, 3), 'rc', rc, status)
            if expected:
                wanted = INFO if expected == '01004' else ERROR
                require(rc == wanted and status == expected, f'Expected {expected} on {label}')
                if expected in ('HYT00', 'HYT01'):
                    require(launch < 0.8 and 0.9 <= elapsed < 3.5, f'Blocked {label}')
            else:
                require(rc == SUCCESS, f'{label} failed with {status}')

        def check_output(label, out, length):
            # Log only counts and flags, never a connection string or a path.
            raw = out.raw
            units = next((i for i in range(len(raw) // 2) if raw[2*i:2*i+2] == b'\0\0'), -1)
            database = path.name.encode('utf-16le') in raw[:max(0, units) * 2]
            print('Async output', mode, label, 'reported', length.value, 'units', units,
                  'database present', database)
            if not (0 < units == length.value < 4096 and database):
                output_errors.append((mode, label, length.value, units, database))

        def open_writer(db, **options):
            out, length = C.create_string_buffer(8192), S(-1)
            run(db, connect, None, wide(text), -3, out, 4096, C.byref(length), 0, **options)
            if not options.get('expected'):
                check_output('retry', out, length)
            elif not prefix:
                require(length.value == -1 and not any(out.raw), 'Output on failed async open')

        def enable(db):
            set_attr(db, ASYNC_DBC, P(1))
            if event and prefix:
                set_attr(db, DBC_EVENT, event, -4)
            elif event:
                set_attr(db, DBC_CONTEXT, P(event), -4)
                set_attr(db, DBC_CALLBACK, callback, -4)

        def output_cases():
            # At the driver boundary simulate a manager initializing its outputs
            # again when it calls the original API after notification.
            for func in (connect, browse):
                total = None
                for capacity in (4096, 8, 0, None):
                    with handle(DBC, env) as db:
                        enable(db)
                        out, length = C.create_string_buffer(8194), S(-1)
                        C.memset(out, 0x55, len(out))

                        def initialize():
                            require(length.value == -1 and out.raw == b'\x55' * len(out),
                                    'Worker published output before collection')
                            length.value = 0

                        args = (wide(text), -3, out if capacity is not None else None,
                                capacity or 0, C.byref(length))
                        if func is connect:
                            args = (None, *args, 0)
                        run(db, func, *args, before_collect=initialize,
                            expected='01004' if capacity in (8, 0) else None)
                        try:
                            if capacity == 4096:
                                check_output(func.__name__, out, length)
                                total = length.value
                            require(length.value == total and total > 8, 'Untruncated length')
                            if capacity == 8:
                                require(out.raw[14:16] == b'\0\0', 'Short output terminator')
                            used = 2 * (capacity or 0)
                            require(out.raw[used:] == b'\x55' * (len(out) - used), 'Output guard')
                        finally:
                            check(disconnect(db), DBC, db, 'output case disconnect')
                print('PASS async DBC', mode, func.__name__, 'full short zero length-only')

        def exercise(reader, db):
            set_attr(db, LOGIN_TIMEOUT, P(1))
            set_attr(db, CONNECTION_TIMEOUT, P(1))
            enable(db)
            sql(reader, 'BEGIN EXCLUSIVE')
            try:
                open_writer(db, expected='HYT00', conflict=True)
                # Reapply before retry in case the manager discarded the failed DBC.
                enable(db)
                open_writer(db, expected='HY008', cancel_now=True)
            finally:
                sql(reader, 'ROLLBACK')
            enable(db)
            open_writer(db)
            try:
                set_attr(db, CONNECTION_TIMEOUT, P(1))
                set_attr(db, 102, None)
                sql(db, 'UPDATE sample SET n=9')
                run(db, end, 1)
                sql(reader, 'SELECT n FROM sample', 0)
                sql(db, 'UPDATE sample SET n=1')
                sql(reader, 'BEGIN')
                try:
                    sql(reader, 'SELECT n FROM sample', 0)
                    run(db, change, 102, P(1), 0, expected='HYT01', conflict=True)
                finally:
                    sql(reader, 'ROLLBACK')
                sql(db, 'SELECT n FROM sample', 1)
                run(db, change, 102, P(1), 0)
                sql(reader, 'SELECT n FROM sample', 1)
                set_attr(db, 102, None)
                sql(db, 'UPDATE sample SET n=2')
                if event and not prefix:
                    with handle(STMT, db) as peer:
                        run(db, end, 0, peer=peer)
                else:
                    run(db, end, 0)
                sql(reader, 'SELECT n FROM sample', 2)
                sql(db, 'UPDATE sample SET n=3')
                sql(reader, 'BEGIN')
                try:
                    sql(reader, 'SELECT n FROM sample', 2)
                    run(db, end, 0, expected='HY008', cancel_now=True)
                finally:
                    sql(reader, 'ROLLBACK')
                if not prefix or not suspended(db):
                    run(db, end, 1)
                    if event and prefix:
                        set_attr(db, DBC_EVENT, None, -4)
                    elif event:
                        set_attr(db, DBC_CALLBACK, None, -4)
                        set_attr(db, DBC_CONTEXT, None, -4)
                    set_attr(db, ASYNC_DBC, None)
                    sql(db, 'SELECT n FROM sample', 2)
                    check(end(DBC, db, 1), DBC, db, 'sync rollback')
            finally:
                rc = disconnect(db)
                if sys.exc_info()[0] is None:
                    check(rc, DBC, db, 'async disconnect')
            sql(reader, 'SELECT n FROM sample', 2)
            sql(reader, 'UPDATE sample SET n=0')
            print('PASS async DBC', mode, 'login timeout cancel transaction retry and reuse')

        with handle(DBC, env) as reader:
            check(connect(reader, None, wide(text), -3, None, 0, None, 0), DBC, reader, 'async peer')
            try:
                sql(reader, 'CREATE TABLE sample(n INTEGER)')
                sql(reader, 'INSERT INTO sample VALUES(0)')
                mode, event = 'poll', None
                if not prefix:
                    with handle(DBC, env) as db:
                        legacy = fn('SQLSetConnectOptionW', P, U, C.c_size_t)
                        for key in (DBC_CALLBACK, DBC_CONTEXT):
                            require(legacy(db, key, 1) == ERROR and state(DBC, db) == 'HY092',
                                    'Notification attribute accepted as a legacy option')
                        require(change(db, ASYNC_DBC, P(2), 0) == ERROR and
                                state(DBC, db) == 'HY024', 'Invalid async setting')
                        set_attr(db, ASYNC_DBC, P(1))
                        out, size = C.create_string_buffer(8192), S()
                        require(browse(db, wide('Database=?;'), -3, out, 4096, C.byref(size)) == 99,
                                'Async browse first level')
                        run(db, browse, wide(f'Database={path};'), -3, out, 4096, C.byref(size))
                        check_output('browse', out, size)
                        sql(db, 'SELECT n FROM sample', 0)
                        check(disconnect(db), DBC, db, 'async browse disconnect')
                        print('PASS async DBC browse completion')
                if dll:
                    import winreg
                    from test_windows_odbc import user_dsn
                    with user_dsn(winreg, path, dll, 0, 0, 0) as name, handle(DBC, env) as db:
                        set_attr(db, ASYNC_DBC, P(1))
                        run(db, by_name, wide(name), -3, None, 0, None, 0)
                        sql(db, 'SELECT n FROM sample', 0)
                        check(disconnect(db), DBC, db, 'async DSN disconnect')
                    print('PASS async DBC SQLConnectW temporary user DSN removed')
                with handle(DBC, env) as db:
                    exercise(reader, db)
                if prefix and complete:
                    mode = 'event'
                    event, signaled, release = windows_event()
                    with handle(DBC, env) as db:
                        exercise(reader, db)
                    require(not signaled(10), 'Unexpected synchronous signal')
                    require(release(event), 'Release DBC event')
                elif not prefix and sys.platform == 'win32':
                    mode, event = 'callback', 0x100000345
                    caller, ready, replies = threading.get_ident(), threading.Event(), []

                    @C.WINFUNCTYPE(S, P, I)
                    def callback(context, last):
                        replies.append((context, last, threading.get_ident() == caller))
                        ready.set()
                        return SUCCESS

                    lib.connection_callback = callback
                    with handle(DBC, env) as db:
                        exercise(reader, db)
                    output_cases()
                    require(not ready.wait(0.01), 'Duplicate callback')
                    del lib.connection_callback
            finally:
                check(disconnect(reader), DBC, reader, 'async peer disconnect')
        # A bad output must fail the probe, but still collect transaction and event evidence.
        require(not output_errors, f'Async output mismatches {output_errors}')

    def connection_waits(env):
        change = fn('SQLSetConnectAttrW', P, I, P, I)
        read = fn('SQLGetConnectAttrW', P, I, P, I, P)
        end = fn('SQLEndTran', S, P, S)

        def sql(db, text, expected=None):
            with handle(STMT, db) as st:
                check(execute(st, wide(text), -3), STMT, st, text)
                if expected is not None:
                    check(fetch(st), STMT, st, 'fetch')
                    out, n = I(), L()
                    check(data(st, 1, 4, C.byref(out), 4, C.byref(n)), STMT, st, 'data')
                    require(out.value == expected, f'{text}: {out.value} != {expected}')

        def set_seconds(db, key, seconds):
            rc = change(db, key, P(seconds), 0)
            diagnostic = state(DBC, db) if rc in (ERROR, INFO) else '-'
            require(rc == SUCCESS, f'Set timeout {key}={seconds} rc {rc} {diagnostic}')

        def timed_call(db, call, label, expected):
            start = time.monotonic()
            rc = call()
            elapsed = time.monotonic() - start
            status = state(DBC, db) if rc in (ERROR, INFO) else '-'
            print(label, 'timeout rc', rc, status, 'seconds', round(elapsed, 3))
            require(rc == ERROR and status == expected and 0.9 <= elapsed < 3.5,
                    f'{label} expected {expected} at 1 s, SQLite busy timeout is 5 s')

        def blocked_commit(reader, writer, implicit, peer, timeout):
            sql(reader, 'BEGIN')
            try:
                sql(reader, 'SELECT n FROM sample', 0)
                if timeout:
                    if implicit:
                        timed_call(writer, lambda: change(writer, 102, P(1), 0),
                                   'Autocommit ON', 'HYT01')
                    else:
                        timed_call(writer, lambda: end(DBC, writer, 0), 'SQLEndTran', 'HYT01')
                elif implicit:
                    blocked_call(writer, lambda: change(writer, 102, P(1), 0), 'Autocommit ON')
                else:
                    blocked_call(writer, lambda: end(DBC, writer, 0), 'SQLEndTran', peer)
                sql(reader, 'SELECT n FROM sample', 0)
            finally:
                sql(reader, 'ROLLBACK')
            mode = C.c_size_t(99)
            check(read(writer, 102, C.byref(mode), C.sizeof(mode), None), DBC, writer, 'mode')
            require(mode.value == 0, 'Interrupted commit changed autocommit')

        def suspended(db):
            # SQLAllocHandle reports the manager's diagnostic on the parent DBC.
            st = P()
            rc = alloc(STMT, db, C.byref(st))
            status = state(DBC, db) if rc in (ERROR, INFO) else '-'
            print('SQLAllocHandle STMT after SQLEndTran rc', rc, 'parent SQLSTATE', status)
            if rc in (SUCCESS, INFO):
                check(free(STMT, st), STMT, st, 'release probe')
                return False
            require(rc == ERROR and status == 'HY117' and not st.value,
                    f'Unexpected allocation failure {rc} {status}')
            return True

        def short_busy_limit(reader, path):
            # An earlier SQLite busy failure is not a connection deadline.
            with handle(DBC, env) as db:
                text = wide(f'Database={path};Timeout=80;JournalMode=DELETE;')
                check(connect(db, None, text, -3, None, 0, None, 0), DBC, db, 'short busy limit')
                try:
                    check(change(db, 102, None, 0), DBC, db, 'short wait manual')
                    for seconds in (1, 0, 0xffffffff):
                        set_seconds(db, CONNECTION_TIMEOUT, seconds)
                        sql(db, 'UPDATE sample SET n=9')
                        sql(reader, 'BEGIN')
                        try:
                            sql(reader, 'SELECT n FROM sample', 0)
                            start = time.monotonic()
                            rc = end(DBC, db, 0)
                            elapsed = time.monotonic() - start
                            status = state(DBC, db) if rc == ERROR else '-'
                            print('SQLite busy limit', seconds, rc, status, round(elapsed, 3))
                            require(rc == ERROR and status == 'HY000' and 0.05 <= elapsed < 0.9,
                                    'Expected the shorter SQLite lock timeout')
                        finally:
                            sql(reader, 'ROLLBACK')
                        check(end(DBC, db, 1), DBC, db, 'rollback busy transaction')
                        sql(reader, 'SELECT n FROM sample', 0)
                    print('PASS SQLite busy limit with one, zero and maximum seconds')
                finally:
                    disconnect(db)

        with handle(DBC, env) as reader, handle(DBC, env) as writer:
            path = Path(tempfile.mkdtemp(dir=workdir)) / 'cancel.db'
            text = wide(prefix + f'Database={path};Timeout=5000;JournalMode=DELETE;')
            def open_db(db):
                return connect(db, None, text, -3, None, 0, None, 0)
            check(open_db(reader), DBC, reader, 'reader')
            try:
                sql(reader, 'CREATE TABLE sample(n INTEGER)')
                sql(reader, 'INSERT INTO sample VALUES(0)')
                if not prefix:
                    short_busy_limit(reader, path)
                set_seconds(writer, LOGIN_TIMEOUT, 1)
                set_seconds(writer, CONNECTION_TIMEOUT, 3)
                sql(reader, 'BEGIN EXCLUSIVE')
                try:
                    timed_call(writer, lambda: open_db(writer), 'SQLDriverConnectW', 'HYT00')
                    if not prefix:
                        blocked_call(writer, lambda: open_db(writer), 'SQLDriverConnectW')
                finally:
                    sql(reader, 'ROLLBACK')
                check(open_db(writer), DBC, writer, 'writer')
                connected = True
                try:
                    if not prefix:
                        for key, expected in ((LOGIN_TIMEOUT, 1), (CONNECTION_TIMEOUT, 3)):
                            seconds, size = C.c_uint32(), I()
                            check(read(writer, key, C.byref(seconds), 4, C.byref(size)),
                                  DBC, writer, 'timeout readback')
                            require((seconds.value, size.value) == (expected, 4),
                                    f'Timeout {key} changed on retry')
                    if supported_id:
                        require(by_handle(DBC, writer) == SUCCESS, 'Idle DBC')
                    print('PASS login timeout and retry')
                    check(change(writer, 102, None, 0), DBC, writer, 'manual transaction')
                    actions = ['rollback', 'retry'] if prefix else ['disconnect', 'rollback', 'retry']
                    cases = [(True, action) for action in actions]
                    if supported_id:
                        cases += [(False, action) for action in actions]
                    for timeout, action in cases:
                        set_seconds(writer, CONNECTION_TIMEOUT, 1 if timeout else 3)
                        implicit = action == 'retry'
                        sql(writer, 'UPDATE sample SET n=1')
                        with nullcontext() if prefix or implicit else handle(STMT, writer) as peer:
                            if action == 'disconnect':
                                prepare = fn('SQLPrepareW', P, P, I)
                                check(prepare(peer, wide('SELECT n FROM sample'), -3), STMT, peer, 'cache')
                            blocked_commit(reader, writer, implicit, peer, timeout)
                            if action == 'disconnect' or (prefix and not implicit and suspended(writer)):
                                check(disconnect(writer), DBC, writer, 'disconnect after interrupted commit')
                                connected = False
                        if not connected:
                            sql(reader, 'SELECT n FROM sample', 0)
                            check(open_db(writer), DBC, writer, 'reconnect')
                            connected = True
                            check(change(writer, 102, None, 0), DBC, writer, 'manual after reconnect')
                            sql(writer, 'SELECT n FROM sample', 0)
                            check(end(DBC, writer, 1), DBC, writer, 'end read')
                            print('PASS', 'HY117' if prefix else 'direct', 'disconnect rollback and reconnect',
                                  'timeout' if timeout else 'cancel')
                            continue
                        if not prefix and implicit:
                            require(disconnect(writer) == ERROR and state(DBC, writer) == '25000',
                                    'Implicit commit must retain transaction protection')
                        sql(writer, 'SELECT n FROM sample', 1)
                        if not implicit:
                            sql(writer, 'UPDATE sample SET n=2')
                            require(disconnect(writer) == ERROR and state(DBC, writer) == '25000',
                                    'Disconnect accepted after resumed work')
                            sql(writer, 'SELECT n FROM sample', 2)
                            print('PASS resumed transaction protected by 25000')
                        check(end(DBC, writer, 0 if implicit else 1), DBC, writer, 'application recovery')
                        if supported_id:
                            require(by_handle(DBC, writer) == SUCCESS, 'Late cancel')
                        sql(reader, 'SELECT n FROM sample', int(implicit))
                        if implicit:
                            print('PASS', 'timeout' if timeout else 'cancel', 'commit recovery and retry')
                            sql(reader, 'UPDATE sample SET n=0')
                    set_seconds(writer, CONNECTION_TIMEOUT, 0)
                    print('PASS blocked commits, recovery, retry and reuse')
                finally:
                    if connected:
                        if sys.exc_info()[0] is None:
                            check(disconnect(writer), DBC, writer, 'writer disconnect')
                        else:
                            # Preserve the first failure even if the manager forbids recovery.
                            for name, call in (('rollback', lambda: end(DBC, writer, 1)),
                                               ('disconnect', lambda: disconnect(writer))):
                                rc = call()
                                print('cleanup', name, rc, state(DBC, writer) if rc == ERROR else '-')
            finally:
                check(disconnect(reader), DBC, reader, 'reader disconnect')

        if DBC_SUPPORTED and version == ODBC380 and (not prefix or supported_id):
            async_connections(env, sql, suspended)

    with handle(ENV, None) as env:
        setenv = fn('SQLSetEnvAttr', P, I, P, I)
        getenv = fn('SQLGetEnvAttr', P, I, P, I, P)

        def read_version(expected):
            actual, size = I(-1), I(-1)
            check(getenv(env, ODBC_VERSION, C.byref(actual), 4, C.byref(size)),
                  ENV, env, 'read environment')
            require(actual.value == expected, f'Expected environment {expected}, got {actual.value}')
            if not prefix:
                require(size.value == 4, 'Environment attribute size')

        if not prefix and version == ODBC380:
            for valid in (ODBC380, 2, ODBC3, ODBC380):
                require(setenv(env, ODBC_VERSION, P(valid), 0) == SUCCESS, f'Set version {valid}')
                read_version(valid)
                for invalid in (0, 1, 4, 38, 350, 379, 381, -1):
                    require(setenv(env, ODBC_VERSION, P(invalid), 0) == ERROR and
                            state(ENV, env) == 'HY024', f'Invalid version {invalid}')
                    read_version(valid)
            print('PASS environment version transitions and HY024 recovery')
        check(setenv(env, ODBC_VERSION, P(version), 0), ENV, env, 'environment version')
        read_version(version)
        print('Application version requested and reported', version)
        with handle(DBC, env) as db:
            if not prefix:
                require(setenv(env, ODBC_VERSION, P(2), 0) == ERROR and
                        state(ENV, env) == 'HY010', 'Version changed with an allocated DBC')
                read_version(version)
            check(connect(db, None, wide(prefix + 'Database=:memory:;StepAPI=0;'), -3,
                          None, 0, None, 0), DBC, db, 'connect')
            try:
                supported_id = report(db)
                inputs(db)
                if not prefix:
                    direct_handles(env, db)
                async_checks(db)
            finally:
                rc = disconnect(db)
                if rc != SUCCESS:
                    print('disconnect rc', rc)
                    if sys.exc_info()[0] is None:
                        raise AssertionError('disconnect')
        if not supported_id:
            print('Manager did not advertise connection cancellation, testing timeouts only')
        connection_waits(env)


def worker(mode, workdir, args):
    dll = None
    if sys.platform == 'win32':
        import winreg
        require(C.sizeof(P) == 8, 'Use x64 Python')
        key = 'SOFTWARE\\ODBC\\ODBCINST.INI\\' + DRIVER
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as reg:
            dll = Path(winreg.QueryValueEx(reg, 'Driver')[0])
            registered = winreg.QueryValueEx(reg, 'DriverODBCVer')[0]
            print('DriverODBCVer', registered)
            require(registered == DRIVER_VERSION, 'Unexpected registered version')
        digest = sha256(dll.read_bytes()).hexdigest()
        print('DLL SHA256', digest)
        manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
        require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
        lib = C.WinDLL(str(dll) if mode == 'direct' else 'odbc32.dll')
        prefix = 'DRIVER={' + DRIVER + '};'
    else:
        lib = C.CDLL(args[0] if mode == 'direct' else 'libodbc.so.2')
        prefix = 'DRIVER=' + args[0] + ';'
    if mode == 'direct':
        probe(lib, '', ODBC380, workdir, dll)
        probe(lib, '', ODBC3, workdir)
    else:
        probe(lib, prefix, int(mode), workdir, dll)


def main():
    if sys.argv[1:2] == ['--worker']:
        worker(sys.argv[2], sys.argv[3], sys.argv[4:])
        return
    folder = ROOT / 'logs'
    folder.mkdir(exist_ok=True)
    path = folder / datetime.now(timezone.utc).strftime('compat38-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path)
    with path.open('x', encoding='utf-8') as stream:
        require(windows_cancel_ids(6, 1, 0) == (1022, 1550) and
                windows_cancel_ids(6, 1, 1) == windows_cancel_ids(10, 0, 0) == (1550, 1022),
                'Windows SDK ID preference')
        failures = []
        for mode, label in (('direct', 'Direct driver'), ('3', 'Manager 3.0'), ('380', 'Manager 3.8')):
            print('Probe', label, file=stream, flush=True)
            try:
                # Windows releases any remaining file handles when the worker exits.
                with tempfile.TemporaryDirectory() as workdir:
                    result = subprocess.run([sys.executable, '-u', '-X', 'utf8', __file__,
                                             '--worker', mode, workdir, *sys.argv[1:]], timeout=45,
                                            stdout=stream, stderr=subprocess.STDOUT)
                if result.returncode:
                    print('Worker exit', result.returncode, file=stream)
                    failures.append(mode)
            except Exception:
                traceback.print_exc(file=stream)
                failures.append(mode)
            print(label, 'FAIL' if mode in failures else 'PASS')
        summary = 'FAIL ODBC 3.8 probe ' + str(failures) if failures else 'PASS ODBC 3.8 probe'
        print(summary, file=stream)
        print(summary)
        return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
