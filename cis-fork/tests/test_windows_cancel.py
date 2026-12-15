"""Cross-thread SQLCancel tests for the Windows x64 ODBC Driver Manager."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
import sqlite3
from time import monotonic, sleep
import traceback

from test_windows_odbc import P, S, require, textbuf
from test_windows_trace import ROOT, main

# Finite even when the Driver Manager serializes or rejects cancellation.
LONG_SQL = ("SELECT (WITH RECURSIVE t(x) AS (SELECT 0 UNION ALL "
            "SELECT x+1 FROM t WHERE x<18000000) SELECT sum(x) FROM t)")


def checks(reg, key, api, dbc, name):
    cancel = C.WinDLL('odbc32.dll').SQLCancel
    cancel.argtypes, cancel.restype = [P], S
    path = reg.QueryValueEx(key, 'Database')[0]
    reg.SetValueEx(key, 'Timeout', 0, reg.REG_SZ, '4000')

    def exercise(label, operation, active, target):
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(operation)
            sleep(0.2)
            require(not future.done(), f"{label} finished before cancellation")
            start = monotonic()
            status = cancel(target)
            rc = future.result(timeout=30)
            elapsed = monotonic() - start
        diag = api.diagnostics(3, active) if rc < 0 else []
        print(label, 'cancel', status, 'result', rc, 'seconds', round(elapsed, 3), diag)
        require(status == 0, f'{label}: SQLCancel failed')
        if active is target:
            require(rc == -1 and diag and diag[0][0] == 'HY008', 'Expected HY008')
            require(elapsed < 3, 'Cancellation delayed')
        else:
            api.ok(rc, 3, active, label)
            api.ok(api.fetch(active), 3, active, 'Fetch unaffected result')
        print('PASS', label)

    for step in (0, 1):
        reg.SetValueEx(key, 'StepAPI', 0, reg.REG_SZ, str(step))
        api.ok(api.connect['W'](dbc, textbuf(name, 'W'), -3, None, 0, None, 0), 2, dbc, 'Connect')
        try:
            with api.handle(3, dbc) as st, api.handle(3, dbc) as idle:
                def direct(sql, mode='W'):
                    return api.direct[mode](st, textbuf(sql, mode), -3)

                if step:
                    api.ok(direct(LONG_SQL), 3, st, 'Start StepAPI')
                    exercise('StepAPI fetch', lambda: api.fetch(st), st, st)
                else:
                    exercise('other statement', lambda: direct(LONG_SQL), st, idle)
                    with api.handle(3, dbc) as other:
                        exercise('direct ANSI', lambda: api.direct['A'](
                            other, textbuf(LONG_SQL, 'A'), -3), other, other)
                        api.ok(api.prepare['W'](other, textbuf(LONG_SQL, 'W'), -3),
                               3, other, 'Prepare')
                        exercise('prepared', lambda: api.execute(other), other, other)
                        with closing(sqlite3.connect(path)) as lock:
                            lock.execute('BEGIN IMMEDIATE')
                            exercise('busy', lambda: api.direct['W'](
                                other, textbuf('INSERT INTO sample VALUES(1)', 'W'), -3),
                                other, other)
                        api.ok(api.direct['W'](other, textbuf('SELECT 42', 'W'), -3),
                               3, other, 'Reuse')
                        api.ok(api.fetch(other), 3, other, 'Reuse fetch')
                        print('PASS reuse')
                api.value(dbc, 'SELECT count(*) FROM sample', b'0')
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect')


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('cancel-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                main(checks)
                print('PASS alpha.19')
            except Exception:
                traceback.print_exc()
                print('FAIL alpha.19')
                raise SystemExit(1)
    print('PASS alpha.19')
