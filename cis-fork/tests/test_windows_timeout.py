"""Check statement deadlines and single lock waits through Windows ODBC."""
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
import sqlite3
from time import monotonic
import traceback

from test_windows_cancel import LONG_SQL
from test_windows_odbc import P, S, require, textbuf
from test_windows_trace import ROOT, main

QUERY_TIMEOUT = 0


def timed(api, stmt, label, operation, state='HYT00', seconds=1):
    start = monotonic()
    result = operation()
    elapsed = monotonic() - start
    diag = api.diagnostics(3, stmt) if result < 0 else []
    print(label, result, round(elapsed, 3), diag)
    require(result == -1 and diag and diag[0][0] == state, label)
    if state == 'HY000':
        require(diag[0][1] == 5, 'Expected SQLITE_BUSY')
    require(seconds - 0.15 <= elapsed < seconds * 1.8, 'Unexpected wait')
    print('PASS', label)


def checks(reg, key, api, dbc, name):
    dm = C.WinDLL('odbc32.dll')
    setter, getter = dm.SQLSetStmtAttrW, dm.SQLGetStmtAttrW
    setter.argtypes = [P, C.c_int, P, C.c_int]
    getter.argtypes = [P, C.c_int, P, C.c_int, P]
    setter.restype = getter.restype = S
    path = reg.QueryValueEx(key, 'Database')[0]
    reg.SetValueEx(key, 'Timeout', 0, reg.REG_SZ, '1500')

    def verify(stmt, expected):
        value = C.c_size_t(99)
        api.ok(getter(stmt, QUERY_TIMEOUT, C.byref(value), C.sizeof(value), None),
               3, stmt, 'Get timeout')
        require(value.value == expected, f'Expected {expected}, got {value.value}')

    for step in (0, 1):
        reg.SetValueEx(key, 'StepAPI', 0, reg.REG_SZ, str(step))
        api.ok(api.connect['W'](dbc, textbuf(name, 'W'), -3, None, 0, None, 0),
               2, dbc, 'Connect')
        try:
            with api.handle(3, dbc) as st, api.handle(3, dbc) as other:
                def direct(sql):
                    return api.direct['W'](st, textbuf(sql, 'W'), -3)

                verify(st, 0)
                api.ok(setter(st, QUERY_TIMEOUT, 1, 0), 3, st, 'Set deadline')
                verify(st, 1)
                verify(other, 0)
                if step:
                    api.ok(direct(LONG_SQL), 3, st, 'Start StepAPI')
                    timed(api, st, 'StepAPI fetch', lambda: api.fetch(st))
                else:
                    timed(api, st, 'direct', lambda: direct(LONG_SQL))
                    api.ok(api.prepare['W'](st, textbuf(LONG_SQL, 'W'), -3),
                           3, st, 'Prepare')
                    timed(api, st, 'prepared', lambda: api.execute(st))
                    with closing(sqlite3.connect(path)) as lock:
                        lock.execute('BEGIN IMMEDIATE')

                        def write():
                            return direct('INSERT INTO sample VALUES(1)')

                        timed(api, st, 'query before lock', write)
                        api.ok(setter(st, QUERY_TIMEOUT, 3, 0), 3, st, 'Extend')
                        timed(api, st, 'lock before query', write, 'HY000', 1.5)
                        api.ok(setter(st, QUERY_TIMEOUT, None, 0), 3, st, 'Disable')
                        verify(st, 0)
                        timed(api, st, 'lock only', write, 'HY000', 1.5)
                api.ok(direct('SELECT 42'), 3, st, 'Reuse')
                api.ok(api.fetch(st), 3, st, 'Reuse fetch')
            api.value(dbc, 'SELECT count(*) FROM sample', b'0')
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect')


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('timeout-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                main(checks)
                print('PASS alpha.20')
            except Exception:
                traceback.print_exc()
                print('FAIL alpha.20')
                raise SystemExit(1)
    print('PASS alpha.20')
