"""Compare ODBC 3.0 and 3.8 applications on the installed ODBC 3.50 driver.

On Linux pass the absolute path to a Unicode driver as the only argument.
Unknown C types must fail with HY003. Optional manager functions are logged.
"""
import ctypes as C
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
P, S, U, I, L = C.c_void_p, C.c_short, C.c_ushort, C.c_int, C.c_ssize_t
ENV, DBC, STMT = 1, 2, 3
SUCCESS, INFO, STILL, ERROR = 0, 1, 2, -1
ODBC_VERSION, ODBC3, ODBC380 = 200, 3, 380
DRIVER_C_TYPE_BASE = 0x4000
DRIVER = 'SQLite3 ODBC Driver (CIS fork)'


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def wide(text):
    return C.create_string_buffer((text + '\0').encode('utf-16le'))


def probe(lib, prefix, version):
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
        require(alloc(kind, parent, C.byref(h)) in (SUCCESS, INFO), f'allocate {kind}')
        try:
            yield h
        finally:
            rc = free(kind, h)
            if rc != SUCCESS:
                print('release', kind, rc)
                if sys.exc_info()[0] is None:
                    raise AssertionError(f'release {kind}')

    def report(db):
        for key, label in ((171, 'SQL_DM_VER'), (10, 'SQL_ODBC_VER'), (77, 'SQL_DRIVER_ODBC_VER'),
                           (10021, 'SQL_ASYNC_MODE'), (10022, 'SQL_MAX_ASYNC_CONCURRENT_STATEMENTS'),
                           (10023, 'SQL_ASYNC_DBC_FUNCTIONS'), (10025, 'SQL_ASYNC_NOTIFICATION')):
            buf, length = C.create_string_buffer(256), S(-1)
            rc = info(db, key, buf, len(buf), C.byref(length))
            if rc == ERROR:
                print(label, state(DBC, db))
                require(key not in (77, 10021), label)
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
                require(value == '03.50', 'Unexpected driver version')
            if key == 10021:
                require(value == 2, 'Expected statement async')
        for key, label in ((5, 'SQLCancel'), (1022, 'SQLCancelHandle')):
            supported = U(99)
            rc = functions(db, key, C.byref(supported))
            print('SQLGetFunctions', label, state(DBC, db) if rc == ERROR else supported.value)
            require(rc in (SUCCESS, INFO, ERROR), label)
            if key == 5:
                require(rc >= 0 and supported.value == 1, 'SQLCancel not reported')
        print('Manager exports' if prefix else 'Driver exports',
              'SQLCancelHandle', bool(by_handle), 'SQLCompleteAsync', bool(complete))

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
                require(not fallback or method != 'SQLCancel', 'Baseline SQLCancel failed')
                readback(False)

    with handle(ENV, None) as env:
        rc = fn('SQLSetEnvAttr', P, I, P, I)(env, ODBC_VERSION, P(version), 0)
        if not prefix and version == ODBC380:
            status = state(ENV, env) if rc == ERROR else '-'
            print('Direct driver 380 request', rc, status)
            require(rc == ERROR and status == 'HY024', 'Unexpected direct 03.50 behavior')
            return
        check(rc, ENV, env, 'environment version')
        actual = I(-1)
        check(fn('SQLGetEnvAttr', P, I, P, I, P)(env, ODBC_VERSION, C.byref(actual), 4, None),
              ENV, env, 'read environment')
        print('Application version requested', version, 'reported', actual.value)
        require(actual.value == version, 'Unexpected application version')
        with handle(DBC, env) as db:
            check(connect(db, None, wide(prefix + 'Database=:memory:;StepAPI=0;'), -3,
                          None, 0, None, 0), DBC, db, 'connect')
            try:
                report(db)
                inputs(db)
                if prefix:
                    async_checks(db)
            finally:
                rc = disconnect(db)
                if rc != SUCCESS:
                    print('disconnect rc', rc)
                    if sys.exc_info()[0] is None:
                        raise AssertionError('disconnect')


def worker(mode, args):
    if sys.platform == 'win32':
        import winreg
        require(C.sizeof(P) == 8, 'Use x64 Python')
        key = 'SOFTWARE\\ODBC\\ODBCINST.INI\\' + DRIVER
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as reg:
            dll = Path(winreg.QueryValueEx(reg, 'Driver')[0])
            registered = winreg.QueryValueEx(reg, 'DriverODBCVer')[0]
            print('DriverODBCVer', registered)
            require(registered == '03.50', 'Unexpected registered version')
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
        probe(lib, '', ODBC380)
        probe(lib, '', ODBC3)
    else:
        probe(lib, prefix, int(mode))


def main():
    if sys.argv[1:2] == ['--worker']:
        worker(sys.argv[2], sys.argv[3:])
        return
    folder = ROOT / 'logs'
    folder.mkdir(exist_ok=True)
    path = folder / datetime.now(timezone.utc).strftime('compat38-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path)
    with path.open('x', encoding='utf-8') as stream:
        failures = []
        for mode, label in (('direct', 'Direct driver'), ('3', 'Manager 3.0'), ('380', 'Manager 3.8')):
            print('Probe', label, file=stream, flush=True)
            try:
                result = subprocess.run([sys.executable, '-u', '-X', 'utf8', __file__,
                                         '--worker', mode, *sys.argv[1:]], timeout=45,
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
