"""Check statement deadlines and single lock waits through Windows ODBC."""
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
import sqlite3
import argparse
from functools import partial
from time import monotonic
import traceback

from test_windows_cancel import LONG_SQL
from test_windows_odbc import P, S, require, textbuf
from test_windows_trace import ROOT, dialog, main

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


def checks(reg, key, api, dbc, name, *, dsn=False, interactive=True):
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

    if dsn:
        if interactive:
            dialog(name, '1/2. General: change Query (s, 0 = off) from 0 to 1. Click OK.',
                   True, 'Alpha.21')
            dialog(name, '2/2. Check Query = 1. Change it to 2 and click Cancel.',
                   False, 'Alpha.21')
        else:
            reg.SetValueEx(key, 'QueryTimeout', 0, reg.REG_SZ, '1')
        require(reg.QueryValueEx(key, 'QueryTimeout')[0] == '1', 'Save or Cancel')
        require(reg.QueryValueEx(key, 'Timeout')[0] == '1500', 'Lock timeout changed')
        print('PASS GUI persistence' if interactive else 'PASS DSN timeout setting')
        for mode, limit in [('A', 0), ('W', 3)]:
            options = f'DSN={name};QueryTimeout={limit};'
            out = C.create_unicode_buffer(4096) if mode == 'W' else C.create_string_buffer(4096)
            api.ok(api.driverconnect[mode](dbc, None, textbuf(options, mode), -3,
                                           out, len(out), C.byref(S()), 0), 2, dbc, 'Override')
            try:
                output = out.value if mode == 'W' else out.value.decode('ascii', 'replace')
                require(f'QueryTimeout={limit};' in output, 'Returned QueryTimeout')
                with api.handle(3, dbc) as stmt:
                    verify(stmt, limit)
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect override')
        print('PASS connection overrides')

    for step in (0, 1):
        reg.SetValueEx(key, 'StepAPI', 0, reg.REG_SZ, str(step))
        api.ok(api.connect['W'](dbc, textbuf(name, 'W'), -3, None, 0, None, 0),
               2, dbc, 'Connect')
        try:
            with api.handle(3, dbc) as st, api.handle(3, dbc) as other:
                def direct(sql):
                    return api.direct['W'](st, textbuf(sql, 'W'), -3)

                verify(st, int(dsn))
                if not dsn:
                    api.ok(setter(st, QUERY_TIMEOUT, 1, 0), 3, st, 'Set deadline')
                verify(st, 1)
                verify(other, int(dsn))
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
                    if dsn:
                        verify(other, 1)
                        api.ok(api.setattr(dbc, 102, P(0), 0), 2, dbc, 'Autocommit off')
                        try:
                            timed(api, other, 'transaction DML', lambda: api.direct['W'](
                                other, textbuf('INSERT INTO sample ' + LONG_SQL, 'W'), -3))
                            api.ok(api.direct['W'](other, textbuf('INSERT INTO sample VALUES(7)', 'W'), -3),
                                   3, other, 'Reuse after interrupted DML')
                            api.value(dbc, 'SELECT count(*) FROM sample', b'1')
                        finally:
                            api.ok(api.endtran(2, dbc, 1), 2, dbc, 'Rollback')
                            api.ok(api.setattr(dbc, 102, P(1), 0), 2, dbc, 'Autocommit on')
                        print('PASS transaction reuse and rollback')
                api.ok(direct('SELECT 42'), 3, st, 'Reuse')
                api.ok(api.fetch(st), 3, st, 'Reuse fetch')
            api.value(dbc, 'SELECT count(*) FROM sample', b'0')
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dsn', action='store_true', help='Include interactive DSN default checks')
    args = parser.parse_args()
    version = 'alpha.21' if args.dsn else 'alpha.20'
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('timeout-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                main(partial(checks, dsn=args.dsn))
                print('PASS', version)
            except Exception:
                traceback.print_exc()
                print('FAIL', version)
                raise SystemExit(1)
    print('PASS', version)
