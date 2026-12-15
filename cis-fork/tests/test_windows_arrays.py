"""Parameter array selection, failure reporting and reuse through Win64 ODBC."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
import traceback

from test_windows_odbc import I, L, P, S, U, UL, require, textbuf
from test_windows_trace import ROOT, main

BIND_OFFSET = 17
BIND_TYPE, OPERATION, STATUS, PROCESSED, SIZE = 18, 19, 20, 21, 22
SUCCESS, ERROR, UNUSED = 0, 5, 7


class Row(C.Structure):
    _fields_ = [('value', I), ('length', L)]


def exercise(api, dbc, rowwise):
    setter = C.WinDLL('odbc32.dll').SQLSetStmtAttrW
    setter.argtypes, setter.restype = [P, I, P, I], S
    rowcount = C.WinDLL('odbc32.dll').SQLRowCount
    rowcount.argtypes, rowcount.restype = [P, C.POINTER(L)], S
    ops, statuses, processed = (U * 3)(), (U * 3)(), UL()
    values, lengths, rows = (I * 3)(), (L * 3)(), (Row * 3)()
    with api.handle(3, dbc) as stmt:
        sql = 'INSERT INTO batch VALUES(?)'
        api.ok(api.prepare['W'](stmt, textbuf(sql, 'W'), -3), 3, stmt, 'Prepare')
        for attr, ptr in [(SIZE, 3), (OPERATION, ops), (STATUS, statuses),
                          (PROCESSED, C.byref(processed)), (BIND_TYPE, C.sizeof(Row) if rowwise else 0)]:
            api.ok(setter(stmt, attr, ptr, 0), 3, stmt, f'Set {attr}')
        data = C.byref(rows, Row.value.offset) if rowwise else values
        indicators = C.cast(C.byref(rows, Row.length.offset), C.POINTER(L)) if rowwise else lengths
        api.ok(api.param(stmt, 1, 1, 4, 4, 10, 0, data, C.sizeof(I), indicators),
               3, stmt, 'Bind integer array')

        def run(ids, mask, expected, affected, contents):
            ops[:] = mask
            processed.value = 99
            statuses[:] = [99] * 3
            for index, value in enumerate(ids):
                # Skipped sets must never trigger a data-at-execution request.
                length = -2 if mask[index] else C.sizeof(I)
                rows[index] = Row(value, length)
                values[index], lengths[index] = value, length
            rc = api.execute(stmt)
            diag = api.diagnostics(3, stmt) if rc < 0 else []
            print('rowwise', rowwise, 'mask', mask, 'rc', rc, 'processed',
                  processed.value, 'status', statuses[:], diag)
            require(statuses[:] == expected, 'Parameter statuses')
            require(processed.value == (2 if affected is None else 3), 'Processed count')
            if affected is None:
                require(rc == -1 and diag, 'Expected unique constraint error')
            else:
                require(rc == (0 if affected else 100), 'Execution result')
                if affected:
                    count = L()
                    api.ok(rowcount(stmt, C.byref(count)), 3, stmt, 'Row count')
                    require(count.value == affected, 'Affected rows')
            api.value(dbc, 'SELECT group_concat(id) FROM (SELECT id FROM batch ORDER BY id)', contents)

        run([1, 2, 3], [0, 1, 0], [SUCCESS, UNUSED, SUCCESS], 2, b'1,3')
        run([4, 3, 5], [0, 0, 0], [SUCCESS, ERROR, UNUSED], None, b'1,3,4')
        run([6, 7, 8], [1, 1, 1], [UNUSED] * 3, 0, b'1,3,4')
        run([6, 7, 8], [1, 1, 0], [UNUSED, UNUSED, SUCCESS], 1, b'1,3,4,8')


def offsets(api, dbc, rowwise):
    setter = C.WinDLL('odbc32.dll').SQLSetStmtAttrW
    setter.argtypes, setter.restype = [P, I, P, I], S
    values, lengths, rows = (I * 12)(*range(1, 13)), (L * 6)(), (Row * 6)()
    for index in range(6):
        lengths[index] = -1 if index == 3 else C.sizeof(I)
        rows[index] = Row(index + 1, lengths[index])
    offset = UL()
    stride = C.sizeof(Row) if rowwise else C.sizeof(L)
    with api.handle(3, dbc) as stmt:
        api.ok(api.prepare['W'](stmt, textbuf('INSERT INTO batch VALUES(?)', 'W'), -3),
               3, stmt, 'Prepare offset test')
        for attr, ptr in [(SIZE, 2), (BIND_TYPE, stride if rowwise else 0),
                          (BIND_OFFSET, C.byref(offset))]:
            api.ok(setter(stmt, attr, ptr, 0), 3, stmt, f'Set {attr}')
        data = C.byref(rows, Row.value.offset) if rowwise else values
        indicators = C.cast(C.byref(rows, Row.length.offset), C.POINTER(L)) if rowwise else lengths
        api.ok(api.param(stmt, 1, 1, 4, 4, 10, 0, data, C.sizeof(I), indicators),
               3, stmt, 'Bind once')
        # A byte offset advances twice as many 32-bit integers as 64-bit indicators.
        for index, expected in [(2, b'3,NULL' if rowwise else b'5,NULL'),
                                (4, b'5,6' if rowwise else b'9,10'), (0, b'1,2'),
                                (None, b'1,2')]:
            with api.handle(3, dbc) as clear:
                api.exec(clear, 'DELETE FROM batch')
            if index is None:
                api.ok(setter(stmt, BIND_OFFSET, None, 0), 3, stmt, 'Clear offset pointer')
                offset.value = 2 * stride
            else:
                offset.value = index * stride
            api.ok(api.execute(stmt), 3, stmt, 'Execute offset array')
            api.value(dbc, "SELECT group_concat(ifnull(id,'NULL')) "
                      "FROM (SELECT id FROM batch ORDER BY rowid)", expected)
            print('PASS offset', index, 'rowwise', rowwise, 'contents', expected)


def checks(reg, key, api, dbc, name):
    info = C.WinDLL("odbc32.dll").SQLGetInfoW
    info.argtypes, info.restype = [P, U, P, S, C.POINTER(S)], S
    api.ok(api.connect['W'](dbc, textbuf(name, 'W'), -3, None, 0, None, 0), 2, dbc, 'Connect')
    try:
        mode = C.c_uint32()
        api.ok(info(dbc, 153, C.byref(mode), C.sizeof(mode), C.byref(S())), 2, dbc, "Row count mode")
        require(mode.value == 2, "Expected SQL_PARC_NO_BATCH")
        with api.handle(3, dbc) as stmt:
            api.exec(stmt, 'CREATE TEMP TABLE batch(id INTEGER UNIQUE)')
        for rowwise in (False, True):
            api.ok(api.setattr(dbc, 102, P(0), 0), 2, dbc, 'Autocommit off')
            try:
                exercise(api, dbc, rowwise)
                offsets(api, dbc, rowwise)
            finally:
                api.ok(api.endtran(2, dbc, 1), 2, dbc, 'Rollback')
                api.ok(api.setattr(dbc, 102, P(1), 0), 2, dbc, 'Autocommit on')
            api.value(dbc, 'SELECT count(*) FROM batch', b'0')
            print('PASS', 'row-wise' if rowwise else 'column-wise', 'and rollback')
    finally:
        api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect')


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('arrays-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                main(checks)
                print('PASS alpha.23')
            except Exception:
                traceback.print_exc()
                print('FAIL alpha.23')
                raise SystemExit(1)
    print('PASS alpha.23')
