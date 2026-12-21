"""Parameter array selection, failure reporting and reuse through Win64 ODBC."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
import traceback
import subprocess
import sys
from pathlib import Path

from test_windows_odbc import I, L, P, S, U, UL, require, textbuf
from test_windows_trace import ROOT, main, verified_driver as verified_driver_path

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
                require(rc == -1 and diag and diag[0][0] == '23000', 'Expected unique constraint error')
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


def deferred(api, dbc, rowwise):
    dm = C.WinDLL('odbc32.dll')
    setter, request, put = dm.SQLSetStmtAttrW, dm.SQLParamData, dm.SQLPutData
    setter.argtypes, request.argtypes, put.argtypes = [P, I, P, I], [P, C.POINTER(P)], [P, P, L]
    setter.restype = request.restype = put.restype = S
    ops, statuses, processed = (U * 3)(), (U * 3)(), UL()
    values, lengths, rows = (I * 3)(), (L * 3)(), (Row * 3)()
    with api.handle(3, dbc) as clear:
        api.exec(clear, 'DELETE FROM batch')
    with api.handle(3, dbc) as stmt:
        api.ok(api.prepare['W'](stmt, textbuf('INSERT INTO batch VALUES(?)', 'W'), -3),
               3, stmt, 'Prepare deferred array')
        for attr, ptr in [(SIZE, 3), (OPERATION, ops), (STATUS, statuses),
                          (PROCESSED, C.byref(processed)), (BIND_TYPE, C.sizeof(Row) if rowwise else 0)]:
            api.ok(setter(stmt, attr, ptr, 0), 3, stmt, 'Set deferred array attribute')
        data = C.byref(rows, Row.value.offset) if rowwise else values
        indicators = C.cast(C.byref(rows, Row.length.offset), C.POINTER(L)) if rowwise else lengths
        api.ok(api.param(stmt, 1, 1, 4, 4, 10, 0, data, C.sizeof(I), indicators),
               3, stmt, 'Bind deferred array')

        def run(mask, positions, payload, expected, contents, mixed=False):
            ops[:], statuses[:], processed.value = mask, [99] * 3, 99
            for index in range(3):
                length = C.sizeof(I) if mixed and index == 0 else -2
                rows[index], values[index], lengths[index] = Row(15, length), 15, length
            token = P()
            rc = api.execute(stmt)
            print('Deferred execute', rc, 'position', processed.value)
            require(rc == 99 and processed.value == positions[0], 'SQLExecute position')
            for position in positions:
                token = P()
                rc = request(stmt, C.byref(token))
                print('Deferred request', rc, 'position', processed.value)
                require(rc == 99 and processed.value == position, 'SQLParamData position')
                require(token.value == C.cast(data, P).value, 'Original parameter token')
                value = I(payload[processed.value])
                api.ok(put(stmt, C.byref(value), C.sizeof(value)), 3, stmt, 'SQLPutData')
            rc = request(stmt, C.byref(token))
            diag = api.diagnostics(3, stmt) if rc < 0 else []
            print('Deferred finish', rc, processed.value, statuses[:], diag)
            require(statuses[:] == expected, 'Deferred statuses')
            if ERROR in expected:
                require(rc == -1 and diag and diag[0][0] == '23000' and diag[0][1] == 19 and processed.value == 2,
                        'Duplicate at position 2')
            else:
                require(rc == 0 and processed.value == 3, 'Deferred completion')
            api.value(dbc, 'SELECT group_concat(id) FROM (SELECT id FROM batch ORDER BY rowid)', contents)

        run([0, 1, 0], [1, 3], {1: 10, 3: 11}, [SUCCESS, UNUSED, SUCCESS], b'10,11')
        run([1, 0, 0], [2], {2: 10}, [UNUSED, ERROR, UNUSED], b'10,11')
        run([0, 1, 0], [3], {3: 14}, [SUCCESS, UNUSED, SUCCESS], b'10,11,15,14', mixed=True)
        print('PASS deferred', 'row-wise' if rowwise else 'column-wise')


def binary_chunks(api, dbc):
    dm = C.WinDLL('odbc32.dll')
    request, put = dm.SQLParamData, dm.SQLPutData
    request.argtypes, put.argtypes = [P, C.POINTER(P)], [P, P, L]
    request.restype = put.restype = S
    with api.handle(3, dbc) as create:
        api.exec(create, 'CREATE TEMP TABLE chunks(payload BLOB)')
    with api.handle(3, dbc) as stmt:
        api.ok(api.prepare['W'](stmt, textbuf('INSERT INTO chunks VALUES(?)', 'W'), -3),
               3, stmt, 'Prepare binary input')
        marker, token, indicator = I(), P(), L(-2)
        api.ok(api.param(stmt, 1, 1, -2, -3, 2048, 0, C.byref(marker), 0, C.byref(indicator)),
               3, stmt, 'Bind SQL_C_BINARY to SQL_VARBINARY')
        payload = bytes(range(256)) * 4 + b'\x00'
        parts = [payload[:256], payload[256:257], payload[257:900], payload[900:]]
        for label, chunks in [('unknown', parts), ('empty', [b'']), ('NULL', None),
                              ('reuse', [payload]), ('known', parts)]:
            indicator.value = -100 - len(payload) if label == 'known' else -2
            require(api.execute(stmt) == 99, 'Expected SQL_NEED_DATA')
            require(request(stmt, C.byref(token)) == 99 and token.value == C.addressof(marker),
                    'Binary parameter token')
            if chunks is None:
                api.ok(put(stmt, None, -1), 3, stmt, 'Put NULL')
                expected = b'null:'
            else:
                for chunk in chunks:
                    data = C.create_string_buffer(chunk)
                    api.ok(put(stmt, data, len(chunk)), 3, stmt, 'Put ' + label)
                expected = b'blob:' + b''.join(chunks).hex().upper().encode('ascii')
            api.ok(request(stmt, C.byref(token)), 3, stmt, 'Finish ' + label)
            api.value(dbc, "SELECT typeof(payload)||':'||hex(payload) FROM chunks "
                      "ORDER BY rowid DESC LIMIT 1", expected)
            print('PASS binary', label)


def binary_lengths(api, dbc):
    dm = C.WinDLL('odbc32.dll')
    request, put = dm.SQLParamData, dm.SQLPutData
    request.argtypes, put.argtypes = [P, C.POINTER(P)], [P, P, L]
    request.restype = put.restype = S
    with api.handle(3, dbc) as create:
        api.exec(create, 'CREATE TEMP TABLE sized(payload BLOB)')
    with api.handle(3, dbc) as stmt:
        api.ok(api.prepare['W'](stmt, textbuf('INSERT INTO sized VALUES(?)', 'W'), -3),
               3, stmt, 'Prepare sized binary input')
        marker, token, indicator = I(), P(), L(-105)  # SQL_LEN_DATA_AT_EXEC(5)
        api.ok(api.param(stmt, 1, 1, -2, -4, 100, 0, C.byref(marker), 0, C.byref(indicator)),
               3, stmt, 'Bind SQL_LONGVARBINARY')
        data = C.create_string_buffer(bytes.fromhex('0001FF004142'))
        for size, state, rows in [(4, '22026', 0), (5, None, 1), (6, '22001', 1), (5, None, 2)]:
            require(api.execute(stmt) == 99, 'Expected SQL_NEED_DATA')
            require(request(stmt, C.byref(token)) == 99 and token.value == C.addressof(marker),
                    'Sized binary token')
            api.ok(put(stmt, data, 2), 3, stmt, 'First chunk')
            rc = put(stmt, C.byref(data, 2), size - 2)
            if size <= 5:
                api.ok(rc, 3, stmt, 'Second chunk')
                rc = request(stmt, C.byref(token))
            if state:
                diag = api.diagnostics(3, stmt)
                print('Length mismatch', size, rc, diag)
                require(rc == -1 and diag and diag[0][0] == state, 'Length diagnostic')
            else:
                api.ok(rc, 3, stmt, 'Reuse after mismatch')
            api.value(dbc, 'SELECT count(*) FROM sized', str(rows).encode())
            api.value(dbc, "SELECT count(*) FROM sized WHERE hex(payload)='0001FF0041'",
                      str(rows).encode())
            print('PASS declared 5 received', size, 'rows', rows)


        setter = dm.SQLSetStmtAttrW
        setter.argtypes, setter.restype = [P, I, P, I], S
        sizes, markers = (L * 2)(-105, -105), (I * 2)()
        api.ok(setter(stmt, SIZE, 2, 0), 3, stmt, 'Two binary sets')
        api.ok(api.param(stmt, 1, 1, -2, -4, 100, 0, markers, 0, sizes),
               3, stmt, 'Bind binary array')
        require(api.execute(stmt) == 99, 'Expected binary array request')
        for index in range(2):
            token = P()
            require(request(stmt, C.byref(token)) == 99 and token.value == C.addressof(markers),
                    'Missing binary array token')
            api.ok(put(stmt, C.byref(data, index), 5), 3, stmt, 'Put binary set')
        api.ok(request(stmt, C.byref(token)), 3, stmt, 'Finish both binary sets')
        api.value(dbc, 'SELECT group_concat(hex(payload)) FROM '
                  '(SELECT payload FROM sized ORDER BY rowid DESC LIMIT 2)',
                  b'01FF004142,0001FF0041')
        print('PASS consecutive binary sets')


def text_chunks(api, dbc):
    dm = C.WinDLL('odbc32.dll')
    request, put = dm.SQLParamData, dm.SQLPutData
    request.argtypes, put.argtypes = [P, C.POINTER(P)], [P, P, L]
    request.restype = put.restype = S
    with api.handle(3, dbc) as create:
        api.exec(create, 'CREATE TEMP TABLE words(payload TEXT)')
    for ctype, sqltype, encoding in [(1, 12, 'utf-8'), (-8, -9, 'utf-16-le')]:
        with api.handle(3, dbc) as stmt:
            api.ok(api.prepare['W'](stmt, textbuf('INSERT INTO words VALUES(?)', 'W'), -3),
                   3, stmt, 'Prepare text input')
            marker, token, indicator = I(), P(), L(-2)
            api.ok(api.param(stmt, 1, 1, ctype, sqltype, 256, 0, C.byref(marker), 0,
                             C.byref(indicator)), 3, stmt, 'Bind text')
            word = 'Ж😀'
            raw = word.encode(encoding)
            embedded = 'Ж\0😀'.encode(encoding)
            for label, parts, expected in [
                    ('embedded', [embedded[:2], embedded[2:]], 'Ж\0😀'),
                    ('sized embedded', [embedded], 'Ж\0😀'),
                    ('NTS embedded', [embedded], 'Ж'),
                    ('split', [raw[:4], raw[4:]], word),
                    ('empty', [b''], ''),
                    ('NULL', None, None),
                    ('NTS', [part.encode(encoding) for part in ('Ёж', '漢字')], 'Ёж漢字'),
                    ('reuse', [raw], word)]:
                indicator.value = -100 - len(embedded) if label == 'sized embedded' else -2
                require(api.execute(stmt) == 99, 'Expected text request')
                require(request(stmt, C.byref(token)) == 99 and token.value == C.addressof(marker),
                        'Text parameter token')
                if parts is None:
                    api.ok(put(stmt, None, -1), 3, stmt, 'Put NULL text')
                else:
                    for part in parts:
                        data = C.create_string_buffer(part, len(part) + 2)
                        size = -3 if label.startswith('NTS') else len(part)
                        api.ok(put(stmt, data, size), 3, stmt, 'Put ' + encoding + ' ' + label)
                api.ok(request(stmt, C.byref(token)), 3, stmt, 'Finish ' + label)
                result = b'null:' if expected is None else (
                    b'text:' + expected.encode('utf-8').hex().upper().encode('ascii'))
                api.value(dbc, "SELECT typeof(payload)||':'||hex(payload) FROM words "
                          "ORDER BY rowid DESC LIMIT 1", result)
                print('PASS text', encoding, label)

        with api.handle(3, dbc) as stmt:
            api.ok(api.prepare['W'](stmt, textbuf('INSERT INTO words VALUES(?)', 'W'), -3),
                   3, stmt, 'Prepare sized text')
            indicator = L(-100 - len(raw))  # SQL_LEN_DATA_AT_EXEC, in source bytes
            api.ok(api.param(stmt, 1, 1, ctype, -1 if ctype == 1 else -10, 256, 0,
                             C.byref(marker), 0, C.byref(indicator)), 3, stmt, 'Bind long text')
            with api.handle(3, dbc) as clear:
                api.exec(clear, 'DELETE FROM words')
            for size, state, rows in [(4, '22026', 0), (6, None, 1),
                                      (8, '22001', 1), (6, None, 2)]:
                require(api.execute(stmt) == 99, 'Expected sized text request')
                require(request(stmt, C.byref(token)) == 99 and token.value == C.addressof(marker),
                        'Sized text token')
                data = C.create_string_buffer(raw + b'XX')
                api.ok(put(stmt, data, 2), 3, stmt, 'First text chunk')
                rc = put(stmt, C.byref(data, 2), size - 2)
                if size <= len(raw):
                    api.ok(rc, 3, stmt, 'Second text chunk')
                    rc = request(stmt, C.byref(token))
                if state:
                    diag = api.diagnostics(3, stmt)
                    print('Text mismatch', encoding, size, rc, diag)
                    require(rc == -1 and diag and diag[0][0] == state, 'Text length diagnostic')
                else:
                    api.ok(rc, 3, stmt, 'Finish sized text')
                    api.value(dbc, 'SELECT hex(payload) FROM words ORDER BY rowid DESC LIMIT 1',
                              word.encode('utf-8').hex().upper().encode('ascii'))
                api.value(dbc, 'SELECT count(*) FROM words', str(rows).encode('ascii'))
                print('PASS sized text', encoding, size, 'rows', rows)


def bound_text(api, dbc, legacy):
    with api.handle(3, dbc) as create:
        api.exec(create, 'CREATE TEMP TABLE direct_words(payload TEXT)')
    for ctype, sqltype, codec in [(1, 12, 'utf-8'), (-8, -9, 'utf-16-le')]:
        # Use portable ASCII for the system-code-page branch.
        word = 'A\0B\0' if legacy and ctype == 1 else 'Ж\0😀\0'
        encoded = word.encode(codec)
        data = C.create_string_buffer(encoded, len(encoded) + 2)
        size = L()
        with api.handle(3, dbc) as stmt:
            api.ok(api.prepare['W'](stmt, textbuf('INSERT INTO direct_words VALUES(?)', 'W'), -3),
                   3, stmt, 'Prepare direct text')
            api.ok(api.param(stmt, 1, 1, ctype, sqltype, 64, 0, data, C.sizeof(data),
                             C.byref(size)), 3, stmt, 'Bind direct text')
            for length, expected in [(len(encoded), word), (-3, word[0]), (0, ''),
                                     (-1, None), (len(encoded), word)]:
                size.value = length
                api.ok(api.execute(stmt), 3, stmt, f'Direct text {legacy=} {ctype=} {length=}')
                result = b'null:' if expected is None else (
                    b'text:' + expected.encode('utf-8').hex().upper().encode('ascii'))
                api.value(dbc, "SELECT typeof(payload)||':'||hex(payload) FROM direct_words "
                          "ORDER BY rowid DESC LIMIT 1", result)
            print('PASS bound text', legacy, ctype, '5 executions')


def embedded_reads(api, dbc, step, legacy, odd=False):
    # Force result-array growth and check an ordinary column after every value.
    eight = '(VALUES(1),(2),(3),(4),(5),(6),(7),(8))'
    value = '\0Ж\0\0A\0' if not legacy else '\0B\0\0A\0'
    payload = value.encode('utf-8').hex()
    sql = f"SELECT CAST(X'{payload}' AS TEXT), 'ok' FROM {eight} a CROSS JOIN {eight} b"
    for ctype, codec, unit in [(1, 'utf-8', 1), (-8, 'utf-16-le', 2)]:
        if odd and unit != 2:
            continue
        expected = value.encode(codec)
        with api.handle(3, dbc) as stmt:
            api.exec(stmt, sql)
            for row in range(64):
                api.ok(api.fetch(stmt), 3, stmt, 'Embedded fetch')
                size = 2 if row % 2 else 32
                if odd:
                    size = (2, 4, 6, 32)[row % 4]
                capacity = size + unit + int(odd)
                offset = 0
                while offset < len(expected):
                    # A two-byte payload holds the initial NUL but not half of Ж.
                    end = min(offset + size, len(expected))
                    if codec == 'utf-8':
                        while end > offset and end < len(expected) and (expected[end] & 0xc0) == 0x80:
                            end -= 1
                    require(end > offset, 'Test buffer cannot fit the next character')
                    buf = C.create_string_buffer(b'\xa5' * (capacity + 8), capacity + 8)
                    indicator = L(-999)
                    rc = api.get(stmt, 1, ctype, buf, capacity, C.byref(indicator))
                    left = len(expected) - offset
                    part = expected[offset:end]
                    detail = f'{step=} {legacy=} {ctype=} {row=} {offset=} {rc=} {indicator.value=}'
                    require(rc == int(end < len(expected)) and indicator.value == left, detail)
                    if rc == 1:
                        require(any(d[0] == '01004' for d in api.diagnostics(3, stmt)), detail)
                    require(buf.raw.startswith(part + b'\0' * unit), detail)
                    require(buf.raw[capacity:] == b'\xa5' * 8, detail)
                    if odd:
                        require(buf.raw[capacity - 1] == 0xa5, "Partial WCHAR overwritten " + detail)
                    offset = end
                require(api.get(stmt, 1, ctype, buf, capacity, C.byref(indicator)) == 100,
                        'Expected end of embedded text')
                api.ok(api.get(stmt, 2, 1, buf, capacity, C.byref(indicator)), 3, stmt, 'Next column')
                require(indicator.value == 2 and buf.value == b'ok', 'Adjacent column changed')
            require(api.fetch(stmt) == 100, 'Unexpected extra row')
        print("PASS odd WCHAR" if odd else "PASS embedded read", step, legacy, ctype, '64 rows')


def bulk_checks(api, dbc, readonly=False):
    dm = C.WinDLL('odbc32.dll')

    def fn(name, *args):
        f = getattr(dm, name)
        f.argtypes, f.restype = args, S
        return f

    attr = fn('SQLSetStmtAttrW', P, I, P, I)
    pos = fn('SQLSetPos', P, UL, U, U)
    bulk = fn('SQLBulkOperations', P, S)
    count = fn('SQLRowCount', P, C.POINTER(L))
    functions = fn('SQLGetFunctions', P, U, C.POINTER(U))

    def check(stmt, rc, label):
        api.ok(rc, 3, stmt, label)

    def failure(stmt, rc, expected):
        diag = api.diagnostics(3, stmt)
        print('Expected rejection', rc, diag)
        require(rc == -1 and any(d[0] in expected for d in diag), f'Expected {expected}')

    if readonly:
        with api.handle(3, dbc) as st:
            check(st, attr(st, 6, 3, 0), 'ReadOnly static cursor')
            value, length = I(42), L()
            check(st, api.bind(st, 1, 4, C.byref(value), 4, C.byref(length)), 'Bind id')
            api.exec(st, 'SELECT id FROM sample')
            length.value = 4
            failure(st, bulk(st, 4), ('25006',))
        api.value(dbc, 'SELECT count(*) FROM sample', b'0')
        print('PASS bulk ReadOnly')
        return

    flags, length, supported = C.c_uint32(), S(), U()
    api.ok(api.info['W'](dbc, 167, C.byref(flags), 4, C.byref(length)), 2, dbc, 'Static mask')
    require(flags.value & 0xf1e00 == 0xf1e00, f'Bulk flags {flags.value:#x}')
    ops = C.c_uint32()
    api.ok(api.info["W"](dbc, 81, C.byref(ops), 4, C.byref(length)), 2, dbc, "GetData flags")
    require(ops.value & 4, "SQL_GD_BLOCK missing")
    api.ok(api.info['W'](dbc, 79, C.byref(ops), 4, C.byref(length)), 2, dbc, 'Position mask')
    require(ops.value & 31 == 31, f'Position flags {ops.value:#x}')
    for ident in (24, 68):
        api.ok(functions(dbc, ident, C.byref(supported)), 2, dbc, 'Function check')
        require(supported.value == 1, f'Function {ident} not advertised')
    print('PASS bulk capabilities', hex(flags.value))
    scroll = fn('SQLFetchScroll', P, S, L)
    with api.handle(3, dbc) as st:
        values, lengths, fetched = (I * 3)(), (L * 3)(), UL()
        check(st, attr(st, 6, 3, 0), 'Static cursor')
        check(st, attr(st, 27, 3, 0), 'Three rows')
        check(st, attr(st, 26, C.byref(fetched), 0), 'Rows fetched')
        check(st, api.bind(st, 1, 4, values, 4, lengths), 'Bind scroll values')
        api.exec(st, 'SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5')

        def move(direction, offset, expected, code=0):
            rc = scroll(st, direction, offset)
            label = f'scroll {direction} {offset}'
            require(rc == code, f'{label} rc={rc} {api.diagnostics(3, st) if rc < 0 else ""}')
            if rc == 1:
                require(any(d[0] == '01S06' for d in api.diagnostics(3, st)), label)
            require(fetched.value == len(expected) and values[:len(expected)] == expected,
                    f'{label} got {values[:]} count {fetched.value}')

        move(6, 1, [1, 2, 3])
        move(6, 1, [2, 3, 4])
        check(st, pos(st, 3, 0, 0), 'Position third row')
        value, length = I(), L()
        check(st, api.get(st, 1, 4, C.byref(value), 4, C.byref(length)), 'Positioned value')
        require(value.value == 4, 'Wrong positioned row')
        get_attr = fn("SQLGetStmtAttrW", P, I, P, I, P)
        number = UL()
        check(st, get_attr(st, 14, C.byref(number), C.sizeof(number), None), "Current row number")
        require(number.value == 4, f"Wrong row number {number.value}")
        move(6, 0, [2, 3, 4])
        move(4, 0, [1, 2, 3], 1)
        move(1, 0, [4, 5])
        move(6, -1, [3, 4, 5])
        move(1, 0, [], 100)
        move(4, 0, [3, 4, 5])
        move(5, -1, [5])
        move(4, 0, [2, 3, 4])
        move(6, -2, [1, 2, 3], 1)
        move(5, (1 << 32) + 1, [], 100)
        move(6, -1, [5])
        move(6, -(1 << 63), [], 100)
        move(2, 0, [1, 2, 3])
        check(st, attr(st, 27, 2, 0), 'Resize rowset')
        move(1, 0, [4, 5])
        move(4, 0, [2, 3])
        print('PASS static scroll, position, boundaries, 64-bit offsets and resize')
    put = fn('SQLSetCursorNameW', P, P, S)
    cursor = 'PartRows'
    with api.handle(3, dbc) as reader, api.handle(3, dbc) as writer:
        api.exec(writer, 'CREATE TEMP TABLE parts(id INTEGER PRIMARY KEY, v INTEGER)')
        api.exec(writer, 'INSERT INTO parts VALUES(10,1),(4294967297,2),(4294967298,3)')
        check(reader, attr(reader, 6, 3, 0), 'Static named cursor')
        check(reader, attr(reader, 27, 2, 0), 'Two rows')
        check(reader, put(reader, textbuf(cursor, 'W'), -3), 'Name cursor')
        api.exec(reader, 'SELECT v,id FROM parts ORDER BY id')
        command = 'UPDATE parts SET v=? WHERE CURRENT OF PartRows'
        check(writer, api.prepare['W'](writer, textbuf(command, 'W'), -3), 'Prepare positioned update')
        value, size, affected = I(20), L(4), L()
        check(writer, api.param(writer, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(size)),
              'Bind positioned update')
        failure(writer, api.execute(writer), ('24000',))
        check(reader, api.fetch(reader), 'Fetch named cursor')
        check(reader, pos(reader, 2, 0, 0), 'Select second key')
        check(writer, api.execute(writer), 'Update second key')
        check(writer, count(writer, C.byref(affected)), 'Affected rows')
        require(affected.value == 1, 'Positioned update count')
        check(reader, api.fetch(reader), 'Fetch last key')
        value.value = 30
        check(writer, api.execute(writer), 'Reuse at last key')
        api.value(dbc, 'SELECT sum(v) FROM parts', b'51')
        command = 'DELETE FROM sample WHERE CURRENT OF PartRows'
        failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('HYC00',))
        api.exec(writer, 'DELETE FROM parts WHERE CURRENT OF PartRows')
        command = 'DELETE FROM parts WHERE CURRENT OF PartRows'
        failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('HY109',))
        api.value(dbc, 'SELECT v FROM parts WHERE id=4294967297', b'20')
        api.value(dbc, 'SELECT sum(v) FROM parts', b'21')
        require(api.fetch(reader) == 100, 'Expected end of named cursor')
        command = 'DELETE FROM parts WHERE CURRENT OF PartRows'
        failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('24000',))
        api.value(dbc, 'SELECT count(*) FROM parts', b'2')
        print('PASS WHERE CURRENT OF update, reuse, delete, wrong target and cursor boundaries')
    # Exercise main/TEMP shadowing without committing the main fixture.
    api.ok(api.setattr(dbc, 102, P(0), 0), 2, dbc, "Shadow autocommit off")
    try:
        with api.handle(3, dbc) as reader, api.handle(3, dbc) as writer:
            api.exec(writer, 'CREATE TABLE shadow44(id INTEGER PRIMARY KEY, v TEXT)')
            api.exec(writer, "INSERT INTO shadow44 VALUES(1,'original')")
            check(reader, attr(reader, 6, 3, 0), 'Static source')
            check(reader, put(reader, textbuf(cursor, 'W'), -3), 'Reuse cursor name')
            api.exec(reader, 'SELECT * FROM shadow44')
            check(reader, api.fetch(reader), 'Fetch main')
            api.exec(writer, """UPDATE "shadow44" SET "v"='it''s WHERE CURRENT OF' WHERE CURRENT OF "PartRows" """)
            api.value(dbc, 'SELECT v FROM main.shadow44', b"it's WHERE CURRENT OF")
            api.exec(writer, 'CREATE TEMP TABLE shadow44(id INTEGER PRIMARY KEY)')
            api.exec(writer, 'INSERT INTO shadow44 VALUES(1)')
            command = 'DELETE FROM shadow44 WHERE CURRENT OF PartRows'
            failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('HYC00',))
            api.value(dbc, 'SELECT count(*) FROM main.shadow44', b'1')
            api.value(dbc, 'SELECT count(*) FROM temp.shadow44', b'1')
    finally:
        api.ok(api.endtran(2, dbc, 1), 2, dbc, "Rollback shadow fixture")
        api.ok(api.setattr(dbc, 102, P(1), 0), 2, dbc, "Shadow autocommit on")
    api.value(dbc, "SELECT count(*) FROM main.sqlite_master WHERE name='shadow44'", b"0")
    print('PASS quoted identifiers, literal and TEMP shadow guard')
    with api.handle(3, dbc) as writer:
        api.exec(writer, 'CREATE TEMP TABLE stock(part TEXT, rev INTEGER, v INTEGER, '
                         'PRIMARY KEY(part,rev)) WITHOUT ROWID')
        api.exec(writer, """INSERT INTO stock VALUES ('a',1,1),('a',2,2),
                            ('a'||char(0)||'z',2,3),('b''s',2,4),('b''s',3,5)""")
        with api.handle(3, dbc) as reader:
            check(reader, attr(reader, 6, 3, 0), 'Static composite cursor')
            check(reader, put(reader, textbuf(cursor, 'W'), -3), 'Name composite cursor')
            api.exec(reader, 'SELECT v,rev,part FROM stock WHERE rev=2 AND v>=3 ORDER BY part,rev DESC')
            check(reader, api.fetch(reader), 'Fetch embedded NUL key')
            command = 'UPDATE stock SET v=? WHERE CURRENT OF PartRows'
            check(writer, api.prepare['W'](writer, textbuf(command, 'W'), -3), 'Prepare composite')
            value, size = I(30), L(4)
            check(writer, api.param(writer, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(size)),
                  'Bind composite update')
            check(writer, api.execute(writer), 'Update embedded NUL key')
            api.value(dbc, "SELECT v FROM stock WHERE hex(part)='61007A'", b'30')
            check(reader, api.fetch(reader), 'Fetch quoted key')
            command = 'UPDATE stock SET rev=5 WHERE CURRENT OF PartRows'
            failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('HYC00',))
            api.exec(writer, 'DELETE FROM stock WHERE CURRENT OF PartRows')
            api.value(dbc, "SELECT count(*) FROM stock WHERE part='b''s' AND rev=2", b'0')
        with api.handle(3, dbc) as reader:
            check(reader, attr(reader, 6, 3, 0), 'Static incomplete cursor')
            check(reader, put(reader, textbuf(cursor, 'W'), -3), 'Name incomplete cursor')
            api.exec(reader, 'SELECT part,v FROM stock ORDER BY part')
            check(reader, api.fetch(reader), 'Fetch incomplete key')
            command = 'DELETE FROM stock WHERE CURRENT OF PartRows'
            failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('HYC00',))
        api.value(dbc, 'SELECT group_concat(v) FROM (SELECT v FROM stock ORDER BY v)', b'1,2,5,30')
        print('PASS composite CURRENT OF, filters, embedded NUL, key guards and unchanged neighbours')
    with api.handle(3, dbc) as writer:
        api.exec(writer, 'CREATE TEMP TABLE precise(k REAL, b BLOB, v INTEGER, '
                         'PRIMARY KEY(k,b)) WITHOUT ROWID')
        api.exec(writer, """INSERT INTO precise VALUES
                            (1.0,X'00FF',1),(1.0000000000000002,X'00FF',2),
                            (1.0,X'',3),(1.0,'',4),(1.0,X'0000',5)""")
        with api.handle(3, dbc) as reader:
            check(reader, attr(reader, 6, 3, 0), 'Static typed keys')
            check(reader, put(reader, textbuf(cursor, 'W'), -3), 'Name typed cursor')
            api.exec(reader, 'SELECT v,b,k FROM precise WHERE v>=2 ORDER BY v')
            check(reader, api.fetch(reader), 'Fetch adjacent double')
            api.exec(writer, 'UPDATE precise SET v=20 WHERE CURRENT OF PartRows')
            api.value(dbc, "SELECT v FROM precise WHERE k>1 AND b=X'00FF'", b'20')
            check(reader, api.fetch(reader), 'Fetch empty BLOB')
            api.exec(writer, 'DELETE FROM precise WHERE CURRENT OF PartRows')
            api.value(dbc, "SELECT count(*) FROM precise WHERE b=X''", b'0')
            check(reader, api.fetch(reader), 'Fetch empty text')
            check(reader, api.fetch(reader), 'Fetch binary key with zeros')
            check(reader, pos(reader, 1, 3, 0), 'SQLSetPos delete binary key')
        api.value(dbc, 'SELECT group_concat(v) FROM (SELECT v FROM precise ORDER BY v)', b'1,4,20')
        api.exec(writer, 'CREATE TEMP TABLE nullable_key(k TEXT PRIMARY KEY, v INTEGER)')
        api.exec(writer, 'INSERT INTO nullable_key VALUES(NULL,1),(NULL,2)')
        with api.handle(3, dbc) as reader:
            check(reader, attr(reader, 6, 3, 0), 'Static nullable key')
            check(reader, put(reader, textbuf(cursor, 'W'), -3), 'Name nullable cursor')
            api.exec(reader, 'SELECT k,v FROM nullable_key')
            check(reader, api.fetch(reader), 'Fetch NULL key')
            command = 'DELETE FROM nullable_key WHERE CURRENT OF PartRows'
            failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('HYC00',))
            failure(reader, pos(reader, 1, 3, 0), ("HYC00",))
        api.value(dbc, 'SELECT count(*) FROM nullable_key', b'2')
        print('PASS typed keys, adjacent doubles, empty BLOB, SQLSetPos and NULL rejection')
    with api.handle(3, dbc) as reader, api.handle(3, dbc) as writer:
        api.exec(writer, """CREATE TEMP TABLE edits47(
            id INTEGER PRIMARY KEY, a INTEGER, "b,c" INTEGER CHECK("b,c">0),
            note TEXT, extra TEXT, hidden INTEGER)""")
        api.exec(writer, "INSERT INTO edits47 VALUES(1,1,2,'one','x',8),(2,3,4,'two','y',9)")
        check(reader, attr(reader, 6, 3, 0), 'Static multi-column source')
        check(reader, put(reader, textbuf(cursor, 'W'), -3), 'Name multi-column source')
        api.exec(reader, 'SELECT note,"b,c",id,a,extra FROM edits47 ORDER BY id')
        command = """UPDATE edits47 SET "b,c"=?, note='it''s, WHERE CURRENT OF',
                     a = ?, extra=NULL WHERE CURRENT OF PartRows"""
        check(writer, api.prepare['W'](writer, textbuf(command, 'W'), -3), 'Prepare multi-column')
        markers = S()
        numparams = fn('SQLNumParams', P, C.POINTER(S))
        check(writer, numparams(writer, C.byref(markers)), 'Count visible parameters')
        require(markers.value == 2, 'Hidden key changed parameter count')
        first, second, size = I(11), I(22), L(4)
        for idx, item in enumerate((first, second), 1):
            check(writer, api.param(writer, idx, 1, 4, 4, 10, 0, C.byref(item), 4, C.byref(size)),
                  'Bind multi-column parameter')
        for row in (1, 2):
            check(reader, api.fetch(reader), 'Fetch multi-column source')
            first.value, second.value = row * 11, row * 22
            check(writer, api.execute(writer), 'Execute multi-column')
            api.value(dbc, f"""SELECT a||':'||"b,c"||':'||note FROM edits47
                               WHERE id={row} AND extra IS NULL""",
                      f"{row * 22}:{row * 11}:it's, WHERE CURRENT OF".encode())
        for assignment in ('id=7', 'hidden=0', '"A"=5'):
            command = f'UPDATE edits47 SET a=99, {assignment} WHERE CURRENT OF PartRows'
            failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('HYC00',))
        command = 'UPDATE edits47 SET a=99, "b,c"=-1 WHERE CURRENT OF PartRows'
        failure(writer, api.direct['W'](writer, textbuf(command, 'W'), -3), ('23000',))
        api.value(dbc, "SELECT a||':'||hidden FROM edits47 WHERE id=2", b"44:9")
        print('PASS multi-column CURRENT OF, parameter order, reuse and atomic rejection')
        api.exec(writer, "UPDATE edits47 SET a=-1.25e-1, extra=X'00ff', note=X'' "
                         "WHERE CURRENT OF PartRows")
        api.value(dbc, "SELECT count(*) FROM edits47 WHERE id=2 AND a=-.125 "
                       "AND extra=X'00FF' AND note=X''", b'1')
        api.value(dbc, 'SELECT a FROM edits47 WHERE id=1', b'22')
        print('PASS positioned REAL and BLOB literals')
    with api.handle(3, dbc) as setup:
        api.exec(setup, 'CREATE TEMP TABLE edits(id INTEGER PRIMARY KEY, v TEXT, b BLOB)')
        api.exec(setup, "INSERT INTO edits VALUES(10,'a',X'00FF'),(20,NULL,NULL),"
                        "(30,'c',X'AB'),(4294967297,'d',X'')")
        api.exec(setup, 'CREATE TEMP TABLE pairs(a INTEGER, b INTEGER, PRIMARY KEY(a,b)) WITHOUT ROWID')
        api.exec(setup, 'INSERT INTO pairs VALUES(1,1),(1,2)')

    class Record(C.Structure):
        _fields_ = [('key', L), ('kl', L), ('word', C.c_ubyte * 32), ('wl', L),
                    ('id', L), ('il', L), ('blob', C.c_ubyte * 8), ('bl', L)]

    for rowwise in (False, True):
        api.ok(api.setattr(dbc, 102, P(0), 0), 2, dbc, 'Manual transaction')
        try:
            with api.handle(3, dbc) as st:
                rows = (Record * 4)()
                cols = {name: (typ * 4)() for name, typ in Record._fields_}
                statuses, got, changed = (U * 3)(), UL(), L()
                stride = C.sizeof(Record) if rowwise else 0
                offset = UL(stride)
                for a, p in [(6, 3), (12, 2), (27, 3), (5, stride), (23, C.byref(offset)),
                             (25, statuses), (26, C.byref(got))]:
                    check(st, attr(st, a, p, 0), f'Row attribute {a}')

                def pointer(name):
                    return C.byref(rows, getattr(Record, name).offset) if rowwise else cols[name]

                def get(name, i):
                    return getattr(rows[i + 1], name) if rowwise else cols[name][i]

                def put(name, i, value):
                    if rowwise:
                        setattr(rows[i + 1], name, value)
                    else:
                        cols[name][i] = value

                def result(expected, n, dml=True):
                    require(statuses[:] == expected and got.value == n,
                            f'{statuses[:]=} {got.value=} expected {expected} {n}')
                    if dml:
                        check(st, count(st, C.byref(changed)), 'Changed count')
                        require(changed.value == n, f'{changed.value=} expected {n}')

                for col, typ, field, ind, width in [(0, -2, 'key', 'kl', 8), (1, -8, 'word', 'wl', 32),
                                                     (2, -25, 'id', 'il', 8), (3, -2, 'blob', 'bl', 8)]:
                    check(st, api.bind(st, col, typ, pointer(field), width,
                                       C.cast(pointer(ind), C.POINTER(L))), f'Bind {field}')
                api.exec(st, 'SELECT v,id,b FROM edits ORDER BY id')
                check(st, api.fetch(st), 'First rowset')
                require([get('key', i) for i in range(3)] == [10, 20, 30], 'Wrong bookmarks')
                key, key_size = L(), L()
                check(st, api.get(st, 0, -2, C.byref(key), 8, C.byref(key_size)), "Get first bookmark")
                require((key.value, key_size.value) == (10, 8), "First row bookmark")
                for slot in (2, 1, 3):
                    check(st, pos(st, slot, 0, 0), 'Position relative to start')
                    value, size = I(), L()
                    check(st, api.get(st, 2, 4, C.byref(value), 4, C.byref(size)), 'Position id')
                    require(value.value == slot * 10, 'Wrong current row')
                put('wl', 0, 3)
                failure(st, pos(st, 1, 2, 0), ('HY090',))
                api.value(dbc, 'SELECT hex(v) FROM edits WHERE id=10', b'61')
                put('id', 1, 99)
                check(st, pos(st, 2, 1, 0), 'Refresh snapshot')
                require(get('id', 1) == 20 and get('wl', 1) == -1, 'Refresh mismatch')
                text = 'Ж\0😀'.encode('utf-16-le')
                C.memmove(get('word', 0), text, len(text))
                put('wl', 0, len(text))
                check(st, pos(st, 1, 2, 0), 'Positioned update')
                api.value(dbc, 'SELECT hex(v) FROM edits WHERE id=10', b'D09600F09F9880')
                check(st, api.fetch(st), 'Partial rowset after positioning')
                require(got.value == 1 and get('key', 0) == 4294967297, '64-bit key')
                check(st, api.get(st, 0, -2, C.byref(key), 8, C.byref(key_size)), "Get partial bookmark")
                require(key.value == 4294967297, "Partial row bookmark")
                failure(st, pos(st, 2, 3, 0), ('HY107',))
                check(st, pos(st, 0, 3, 0), 'Delete partial rowset')
                api.value(dbc, 'SELECT count(*) FROM edits', b'3')
                for i, key in enumerate((30, 999, 10)):
                    put('key', i, key)
                    put('kl', i, 8)
                rc = bulk(st, 7)
                diag = api.diagnostics(3, st)
                require(rc == 1 and any(d[0] == 'HY111' for d in diag), f'Partial fetch {rc=} {diag=}')
                result([0, 5, 0], 2, False)
                put('key', 1, 20)
                check(st, bulk(st, 7), 'Fetch reordered bookmarks')
                result([0, 0, 0], 3, False)
                require([get('id', i) for i in range(3)] == [30, 20, 10], 'Bookmark order')
                require(get('bl', 1) == -1 and bytes(get('blob', 2))[:2] == b'\0\xff', 'BLOB/NULL')
                C.memmove(get('word', 0), text, len(text))
                put('wl', 0, len(text))
                check(st, bulk(st, 5), 'Update by bookmark')
                result([2, 2, 2], 3)
                api.value(dbc, 'SELECT hex(v)||hex(b) FROM edits WHERE id=30', b'D09600F09F9880AB')
                put('kl', 0, 4)
                failure(st, bulk(st, 6), ('HY111',))
                result([5, 3, 3], 0, False)
                api.value(dbc, 'SELECT count(*) FROM edits', b'3')
                put('kl', 0, 8)
                check(st, bulk(st, 6), 'Delete by bookmark')
                result([1, 1, 1], 3)
                api.value(dbc, 'SELECT count(*) FROM edits', b'0')
                check(st, bulk(st, 4), 'Add rows')
                result([4, 4, 4], 3)
                require([get('key', i) for i in range(3)] == [30, 20, 10], 'Inserted keys')
                failure(st, bulk(st, 6), ('HY109',))
                api.value(dbc, 'SELECT count(*) FROM edits', b'3')
                print('PASS deleted bookmark rejected after key reuse')
                put('id', 0, 50)
                put('id', 2, 60)
                rc = bulk(st, 4)
                diag = api.diagnostics(3, st)
                require(rc == 1 and any(d[0] == '23000' for d in diag), f'Partial insert {rc=} {diag=}')
                result([4, 5, 3], 1)
                api.value(dbc, 'SELECT count(*) FROM edits WHERE id=50 OR id=60', b'1')
                require(not rowwise or rows[0].id == 0, 'Binding offset ignored')
        finally:
            api.ok(api.endtran(2, dbc, 1), 2, dbc, 'Rollback row changes')
            api.ok(api.setattr(dbc, 102, P(1), 0), 2, dbc, 'Autocommit')
        api.value(dbc, "SELECT group_concat(id) FROM (SELECT id FROM edits ORDER BY id)",
                  b'10,20,30,4294967297')
        api.value(dbc, 'SELECT hex(v)||hex(b) FROM edits WHERE id=10', b'6100FF')
        print('PASS positioned and bulk changes, partial failure and rollback', rowwise)

    with api.handle(3, dbc) as st:
        key, size, value, length = L(), L(), I(), L()
        check(st, attr(st, 6, 3, 0), 'Static')
        check(st, attr(st, 12, 2, 0), 'Variable bookmarks')
        check(st, api.bind(st, 0, -2, C.byref(key), 8, C.byref(size)), 'Bookmark')
        check(st, api.bind(st, 2, 4, C.byref(value), 4, C.byref(length)), 'Value')
        api.exec(st, 'SELECT a,b FROM pairs ORDER BY b')
        check(st, api.fetch(st), 'WITHOUT ROWID')
        value.value = 99
        check(st, bulk(st, 7), 'Snapshot bookmark')
        require(value.value == 1, 'Wrong snapshot')
        failure(st, bulk(st, 6), ('HYC00',))
    api.value(dbc, 'SELECT count(*) FROM pairs', b'2')
    with api.handle(3, dbc) as st:
        check(st, attr(st, 6, 3, 0), 'Static partial key')
        check(st, api.bind(st, 1, 4, C.byref(value), 4, C.byref(length)), 'Partial key value')
        api.exec(st, 'SELECT a FROM pairs')
        check(st, api.fetch(st), 'Partial key')
        failure(st, pos(st, 1, 3, 0), ('HYC00',))
    api.value(dbc, 'SELECT count(*) FROM pairs', b'2')
    print('PASS WITHOUT ROWID snapshot and mutation rejection')
    with api.handle(3, dbc) as st:
        mask = (U * 2)(1, 0)
        statuses = (U * 2)()
        for a, p in [(6, 3), (27, 2), (24, mask), (25, statuses)]:
            check(st, attr(st, a, p, 0), 'Position mask')
        values, lengths = (I * 2)(), (L * 2)()
        check(st, api.bind(st, 2, 4, values, 4, lengths), 'Masked key values')
        api.exec(st, 'SELECT a,b FROM pairs ORDER BY b')
        check(st, api.fetch(st), 'Composite key')
        check(st, pos(st, 0, 3, 0), 'Masked delete')
        require(statuses[:] == [0, 1], f'Masked delete {statuses[:]=}')
    api.value(dbc, 'SELECT group_concat(b) FROM pairs', b'1')
    print('PASS composite key and SQL_ROW_IGNORE')



def legacy_checks(api, dbc):
    dm = C.WinDLL('odbc32.dll')
    params, scroll, fetch = dm.SQLParamOptions, dm.SQLSetScrollOptions, dm.SQLExtendedFetch
    params.argtypes, scroll.argtypes = [P, UL, P], [P, U, L, U]
    fetch.argtypes = [P, U, L, P, P]
    params.restype = scroll.restype = fetch.restype = S
    functions = dm.SQLGetFunctions
    functions.argtypes, functions.restype = [P, U, P], S
    for number in (64, 69):
        supported = U()
        api.ok(functions(dbc, number, C.byref(supported)), 2, dbc, 'Legacy capability')
        require(supported.value == 1, f'Missing legacy API {number}')
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE legacy_batch(id INTEGER PRIMARY KEY)')
    values, lengths, done = (I * 3)(11, 22, 33), (L * 3)(4, 4, 4), UL()
    with api.handle(3, dbc) as st:
        api.ok(params(st, 3, C.byref(done)), 3, st, 'SQLParamOptions')
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, values, 4, lengths), 3, st, 'Legacy bind')
        api.exec(st, 'INSERT INTO legacy_batch VALUES(?)')
        require(done.value == 3, 'Processed set count')
    api.value(dbc, 'SELECT sum(id) FROM legacy_batch', b'66')
    print('PASS SQLParamOptions')
    with api.handle(3, dbc) as st:
        api.ok(scroll(st, 1, -3, 2), 3, st, 'SQLSetScrollOptions')
        attr = dm.SQLGetStmtAttrW
        attr.argtypes, attr.restype = [P, I, P, I, P], S
        size = UL()
        api.ok(attr(st, 27, C.byref(size), C.sizeof(size), None), 3, st, 'ARD size')
        require(size.value == 1, 'Legacy scroll changed ARD size')
        api.exec(st, 'SELECT id FROM legacy_batch ORDER BY id')
        api.ok(api.bind(st, 1, 4, values, 4, lengths), 3, st, 'Legacy column')
        status = (U * 2)()
        for expected in ([11, 22], [33]):
            values[:] = [-1] * 3
            api.ok(fetch(st, 1, 0, C.byref(done), status), 3, st, 'Extended fetch')
            require(done.value == len(expected) and values[:len(expected)] == expected
                    and values[len(expected)] == -1, 'Extended fetch bounds')
            require(status[:] == ([0, 0] if len(expected) == 2 else [0, 3]), 'Legacy status')
        position = dm.SQLSetPos
        position.argtypes, position.restype = [P, UL, U, U], S
        require(position(st, 1, 3, 0) == -1, 'Read-only cursor allowed delete')
    api.value(dbc, 'SELECT count(*) FROM legacy_batch', b'3')
    print('PASS SQLSetScrollOptions and extended fetch')


def rowset_checks(api, dbc):
    dm = C.WinDLL('odbc32.dll')
    setter = dm.SQLSetStmtAttrW
    setter.argtypes, setter.restype = [P, I, P, I], S
    position = dm.SQLSetPos
    position.argtypes, position.restype = [P, UL, U, U], S
    with api.handle(3, dbc) as create:
        api.exec(create, 'CREATE TEMP TABLE rowset_test(id INTEGER PRIMARY KEY)')
        api.exec(create, 'INSERT INTO rowset_test VALUES(1),(2),(3),(4),(5)')
    for rowwise in (False, True):
        values, lengths, rows = (I * 3)(), (L * 3)(), (Row * 3)()
        statuses, fetched = (U * 3)(), UL()
        with api.handle(3, dbc) as stmt:
            for attr, value in [(6, 3), (27, 3), (25, statuses),
                                (26, C.byref(fetched)), (5, C.sizeof(Row) if rowwise else 0)]:
                api.ok(setter(stmt, attr, value, 0), 3, stmt, f'Rowset attr {attr}')
            data = C.byref(rows, Row.value.offset) if rowwise else values
            inds = C.cast(C.byref(rows, Row.length.offset), C.POINTER(L)) if rowwise else lengths
            api.ok(api.bind(stmt, 1, 4, data, C.sizeof(I), inds), 3, stmt, 'Bind rowset')
            api.exec(stmt, 'SELECT id FROM rowset_test ORDER BY id')
            for expected, count, status in [([1, 2, 3], 3, [0, 0, 0]),
                                             ([4, 5], 2, [0, 0, 3])]:
                api.ok(api.fetch(stmt), 3, stmt, 'Fetch rowset')
                actual = [rows[i].value if rowwise else values[i] for i in range(count)]
                require(actual == expected and fetched.value == count and statuses[:] == status,
                        f'Rowset {rowwise=} {actual=} {fetched.value=} {statuses[:]=}')
            rc = position(stmt, 3, 0, 0)
            require(rc == -1, 'Position beyond partial rowset succeeded')
            require(api.fetch(stmt) == 100, 'Expected end of rowset')
        print('PASS rowset', 'rowwise' if rowwise else 'columnwise', 'partial and position')


def driver_ard_reader(api, dbc, statements):
    """Observe the same live statements through the driver before DM reuse."""
    dll = C.WinDLL(str(verified_driver_path()))
    get = dll.SQLGetStmtAttrW
    get.argtypes, get.restype = [P, I, P, I, P], S
    handles = []
    for st in statements:
        handle = P(st.value)
        api.ok(api.info['W'](dbc, 5, C.byref(handle), C.sizeof(handle), None),
               2, dbc, 'SQL_DRIVER_HSTMT')
        require(handle.value and handle.value != st.value, 'Expected a driver statement')
        handles.append(handle)
    require(handles[0].value != handles[1].value, 'Duplicate driver statement')

    def read(stage, expected_size):
        descriptors = []
        for i, handle in enumerate(handles):
            desc, size = P(), UL()
            for key, value in ((10010, desc), (27, size)):
                rc = get(handle, key, C.byref(value), C.sizeof(value), None)
                require(rc == 0, f'Driver attribute {key} rc={rc}')
            print('DLL', stage, i, 'size', size.value, flush=True)
            require(desc.value and size.value == expected_size, f'Driver state {stage} {i}')
            descriptors.append(desc.value)
        return descriptors
    return read


@contextmanager
def row_descriptor(api, dbc, assign, detach, indices):
    """Detach every successful association, including on an early exit."""
    shared, attached = P(), []
    api.ok(api.alloc(4, dbc, C.byref(shared)), 2, dbc, 'Allocate shared ARD')
    try:
        yield shared, attached
    finally:
        if detach:
            # Partial detach is reserved for the two diagnostic controls.
            for i in (range(len(attached)) if indices is None else indices):
                if i < len(attached):
                    api.ok(assign(attached[i], 10010, None, 0), 3, attached[i],
                           'Restore automatic ARD')
                    print('Detached ARD', i, flush=True)
        # A failed detach must never fall through to implicit shared release.
        api.ok(api.free(4, shared), 4, shared, 'Free shared ARD')


def shared_rows(api, dbc, dm, detach, route=None, indices=None, probe=None):
    def function(name, *args):
        f = getattr(dm, name)
        f.argtypes, f.restype = args, S
        return f

    assign = function('SQLSetStmtAttrW', P, I, P, I)
    attr = function('SQLGetStmtAttrW', P, I, P, I, P)
    put = function('SQLSetDescFieldW', P, S, S, P, I)
    field = function('SQLGetDescFieldW', P, S, S, P, I, P)
    reset = function('SQLFreeStmt', P, U)
    route = route or ("DM explicit detach" if detach else "DLL implicit detach")
    print('START shared ARD', route, flush=True)
    with api.handle(3, dbc) as first, api.handle(3, dbc) as second:
        statements = (first, second)
        if probe == 'preload':
            automatic = [P(), P()]
            for st, handle in zip(statements, automatic):
                api.ok(attr(st, 10010, C.byref(handle), C.sizeof(handle), None),
                       3, st, 'Read automatic ARD before sharing')
            require(all(automatic) and automatic[0].value != automatic[1].value,
                    'Expected two automatic descriptors')
            print('Read both automatic ARDs', flush=True)
        original = [I(), I()]
        lengths = [L(), L()]
        if probe != 'idle':
            for i, st in enumerate((first, second)):
                api.exec(st, f'SELECT {10+i} UNION ALL SELECT {20+i} UNION ALL SELECT {30+i}')
                api.ok(api.bind(st, 1, 4, C.byref(original[i]), 4, C.byref(lengths[i])),
                       3, st, 'Automatic column')
        compare = probe in ('compare-safe', 'compare-implicit')
        if compare:
            read = driver_ard_reader(api, dbc, statements)
            before = read('automatic', 1)
            import os
            trace = Path(os.environ["CIS_ARD_LOG"])
            require(trace.is_file() and trace.stat().st_size > 0, "Driver trace missing before release")
            require(before[0] != before[1], 'Expected distinct automatic ARDs')
        with row_descriptor(api, dbc, assign, detach, indices) as (shared, attached):
            data, sizes = (I * 2)(), (L * 2)()
            for st in (reversed(statements) if probe == 'reverse-bind' else statements):
                api.ok(assign(st, 10010, shared, 0), 3, st, 'Share ARD')
                attached.append(st)
            api.ok(assign(second, 27, 2, 0), 3, second, 'Shared row count')
            if probe != 'idle':
                api.ok(api.bind(second, 1, 4, data, 4, sizes), 3, second, 'Bind through peer')
                api.ok(api.fetch(first), 3, first, 'Fetch shared rowset')
                require(data[:] == [10, 20], f'Shared rows {data[:]}')
                replacement = (I * 2)()
                api.ok(put(shared, 1, 1010, replacement, 0), 4, shared, 'Replace shared buffer')
                api.ok(api.fetch(second), 3, second, 'Fetch replacement')
                require(replacement[:] == [11, 21] and data[:] == [10, 20], 'Shared edit')
                api.ok(reset(second, 2), 3, second, 'Shared unbind')
                count = S(-1)
                api.ok(field(shared, 0, 1001, C.byref(count), 2, None), 4, shared, 'Count')
                require(count.value == 0, 'Shared unbind count')
            if compare:
                current = read('shared', 2)
                require(current[0] == current[1] and current[0] not in before, 'Expected shared ARD')
            print('Freeing shared ARD', route, flush=True)
        print('Freed shared ARD', route, flush=True)
        if probe == 'preload':
            for i, st in enumerate(statements):
                restored = P()
                api.ok(attr(st, 10010, C.byref(restored), C.sizeof(restored), None),
                       3, st, 'Read restored automatic ARD')
                require(restored.value == automatic[i].value, f'Wrong automatic ARD for statement {i}')
            print('Original ARD identities restored', flush=True)
        if compare:
            require(read('restored', 1) == before, 'Wrong automatic ARDs after free')
            print('PASS DLL restored both original ARDs on DM statements', flush=True)
        for i in ((1, 0) if probe == 'reverse-read' else (0, 1)):
            st = statements[i]
            print('Checking restored ARD', route, i, flush=True)
            size = UL()
            length = I(-1)
            output = C.byref(length) if probe == 'length' else None
            api.ok(attr(st, 27, C.byref(size), C.sizeof(size), output), 3, st, 'Row size')
            print('Restored size', i, size.value, flush=True)
            require(size.value == 1, f'Unexpected restored row count {size.value}')
            if probe == 'idle':
                continue
            api.ok(api.fetch(st), 3, st, 'Fetch after ARD release')
            require(original[i].value == 30+i, 'Restored original buffer')
            print('Restored row', i, original[i].value, flush=True)
    print('PASS shared ARD', route, flush=True)


def cursor_state(api, dbc, dll, step, write_dbc):
    def fn(name, *args):
        f = getattr(dll, name)
        f.argtypes, f.restype = args, S
        return f

    get = fn('SQLGetStmtAttrW', P, I, P, I, P)
    put = fn('SQLSetStmtAttrW', P, I, P, I)
    option = fn('SQLGetStmtOptionW', P, U, P)
    setopt = fn('SQLSetStmtOptionW', P, U, UL)
    position = fn('SQLSetPos', P, UL, U, U)
    scroll = fn('SQLFetchScroll', P, S, L)

    def read(attr, expected):
        out = UL(-1)
        api.ok(get(st, attr, C.byref(out), C.sizeof(out), None), 3, st, 'Read cursor attribute')
        require(out.value == expected, f'Attribute {attr} expected {expected}, got {out.value}')

    with api.handle(3, dbc) as st:
        limit = (1 << 32) + 17
        api.ok(setopt(st, 1, limit), 3, st, 'Legacy max rows')
        read(1, limit)
        for opt, expected in ((1, limit), (3, 0), (9, 1)):
            out = UL(-1)
            api.ok(option(st, opt, C.byref(out)), 3, st, 'Legacy option width')
            require(out.value == expected, f'Legacy option {opt} truncated')
        api.ok(setopt(st, 3, limit), 3, st, 'Legacy max length')
        read(3, limit)
        api.ok(put(st, 3, 0, 0), 3, st, 'Reset length')
        read(3, 0)

    for cap in (3, 0):
        with api.handle(3, dbc) as st:
            require(put(st, 3, cap, 0) == 0, 'Set maximum length')
            read(3, cap)
            buf, size = C.create_string_buffer(16), L()
            api.ok(api.bind(st, 1, 1, buf, 16, C.byref(size)), 3, st, 'Bind limited text')
            api.exec(st, "SELECT 'abcdef', x'4100424344', 'abcdef', 123456, NULL, char(1040,1041,1042)")
            require(api.fetch(st) == 0, 'Length cap must not report truncation')
            expected = b'abcdef'[:cap or None]
            require(buf.value == expected and size.value == len(expected), 'Bound length')
            require(api.get(st, 2, -2, buf, 16, C.byref(size)) == 0, 'Limited binary')
            require(buf.raw[:size.value] == b'A\x00BCD'[:cap or None], 'Binary bytes')
            require(api.get(st, 3, 1, buf, 3, C.byref(size)) == 1, 'Short buffer warning')
            require(buf.value == b'ab' and size.value == len(expected), 'First chunk')
            require(api.get(st, 3, 1, buf, 16, C.byref(size)) == 0, 'Read remainder')
            require(buf.value == expected[2:] and size.value == len(expected)-2, 'Last chunk')
            require(api.get(st, 3, 1, buf, 16, C.byref(size)) == 100, 'No hidden tail')
            num = I()
            require(api.get(st, 4, 4, C.byref(num), 4, C.byref(size)) == 0 and
                    num.value == 123456, 'Integer was changed')
            require(api.get(st, 5, 1, buf, 16, C.byref(size)) == 0 and size.value == -1, 'NULL')
            require(api.get(st, 6, -8, buf, 16, C.byref(size)) == 0, 'Wide text')
            wide = ('А' if cap else 'АБВ').encode('utf-16-le')
            require(buf.raw[:size.value] == wide, 'Cut UTF-8 sequence or wrong wide length')
    print('PASS maximum length, StepAPI', step)
    getdbc = fn('SQLGetConnectAttrW', P, I, P, I, P)
    setdbc = fn('SQLSetConnectAttrW', P, I, P, I)
    getlegacy = fn('SQLGetConnectOptionW', P, U, P)
    setlegacy = fn('SQLSetConnectOptionW', P, U, UL)
    with api.handle(3, dbc) as st:
        for key in (1, 3):
            value, width = UL(), I()
            require(setlegacy(dbc, key, limit) == 0, 'Legacy connection limit')
            require(getdbc(dbc, key, C.byref(value), C.sizeof(value), C.byref(width)) == 0
                    and value.value == limit and width.value == C.sizeof(UL), 'Limit width')
            require(setdbc(dbc, key, key, 0) == 0, 'Set connection limit')
            require(getlegacy(dbc, key, C.byref(value)) == 0 and value.value == key,
                    'Legacy connection read')
            read(key, 0)
        require(setdbc(dbc, 11, 0, 0) == 0, 'Disable retrieval')
        require(setlegacy(dbc, 11, 2) == -1, 'Invalid retrieval accepted')
        read(11, 1)
    with api.handle(3, dbc) as st:
        read(11, 0)
        read(1, 1)
        read(3, 3)
        require(setlegacy(dbc, 11, 1) == 0, 'Restore retrieval')
        read(11, 0)
        buf, size = C.create_string_buffer(b'untouched', 16), L()
        api.ok(api.bind(st, 1, 1, buf, 16, C.byref(size)), 3, st, 'Bind disabled')
        api.exec(st, "SELECT 'abcdef'")
        require(api.fetch(st) == 0 and buf.value == b'untouched', 'Retrieval disabled')
    with api.handle(3, dbc) as st:
        for key in (1, 3):
            require(setdbc(dbc, key, 0, 0) == 0, 'Clear connection limits')
        api.ok(api.bind(st, 1, 1, buf, 16, C.byref(size)), 3, st, 'Bind inherited')
        api.exec(st, "SELECT 'abcdef' UNION ALL SELECT 'second'")
        require(api.fetch(st) == 0 and buf.value == b'abc' and size.value == 3,
                'Inherited maximum length')
        require(api.fetch(st) == 100, 'Inherited row limit')
    print('PASS connection defaults, StepAPI', step)

    defaults = {0: 17, 6: 3, 7: 1, 12: 2}
    saved = {}
    for key in defaults:
        value = I(-1)
        require(getlegacy(dbc, key, C.byref(value)) == 0, 'Read initial cursor option')
        saved[key] = value.value
    require(setdbc(dbc, 0, limit, 0) == 1, 'Oversized timeout adjustment')
    timeout = C.c_uint()
    require(getlegacy(dbc, 0, C.byref(timeout)) == 0 and timeout.value == 0xffffffff,
            'Timeout clamp')
    require(setlegacy(dbc, 6, 2) == 0, 'Dynamic cursor request')
    require(getlegacy(dbc, 6, C.byref(value)) == 0 and value.value == 2, 'Dynamic default')
    for key, requested in defaults.items():
        require(setlegacy(dbc, key, requested) == 0, f'Set cursor default {key}')
        if key:
            require(setdbc(dbc, key, 99, 0) == -1, f'Invalid cursor default {key}')
        value, width = I(-1), I()
        require(getdbc(dbc, key, C.byref(value), 4, C.byref(width)) == 0
                and width.value == 4 and value.value == requested, f'Cursor default {key}')
    with api.handle(3, dbc) as st:
        for key, original in saved.items():
            rc = setdbc(dbc, key, original, 0)
            if key == 7 and original == 2:
                require(rc == 1 and any(d[0] == '01S02' for d in api.diagnostics(2, dbc)),
                        'Explicit legacy lock request')
            else:
                require(rc == 0, 'Restore cursor defaults')
        for key, expected in defaults.items():
            require(option(st, key, C.byref(value)) == 0 and value.value == expected,
                    f'Inherited cursor option {key}')
        api.exec(st, 'SELECT 11 UNION ALL SELECT 22')
        require(scroll(st, 3, 0) == 0, 'Inherited static scroll')
        read(14, 2)
    with api.handle(3, dbc) as st:
        for key, expected in saved.items():
            if key == 7 and expected == 2:
                expected = 4  # Explicit LOCK selects optimistic value comparison.
            require(option(st, key, C.byref(value)) == 0 and value.value == expected,
                    f'Restored cursor option {key}')
        require(setopt(st, 12, 1) == 0 and option(st, 12, C.byref(value)) == 0
                and value.value == 1, 'Legacy statement bookmarks')
    print('PASS cursor defaults, StepAPI', step)
    def connection_value(key, expected):
        value, width = I(-1), I()
        require(getdbc(dbc, key, C.byref(value), 4, C.byref(width)) == 0 and
                width.value == 4 and value.value == expected, f'Connection option {key}')

    initial_scroll = int(saved[6] != 0)
    connection_value(-1, initial_scroll)
    connection_value(-2, 0)
    with api.handle(3, dbc) as st:
        require(setdbc(dbc, -1, 1, 0) == 0 and setdbc(dbc, -2, 1, 0) == 0,
                'Set scrollable snapshot defaults')
        read(-1, initial_scroll)
        read(-2, 0)
        for key in (-1, -2):
            require(setdbc(dbc, key, 99, 0) == -1, 'Invalid connection mode')
            connection_value(key, 1)
        require(setdbc(dbc, -2, 2, 0) == 0, 'Sensitive default')
        connection_value(-2, 2)
        connection_value(6, 2)
        require(setdbc(dbc, -2, 1, 0) == 0, 'Restore snapshot')
        connection_value(-2, 1)
    with api.handle(3, dbc) as st, api.handle(3, dbc) as writer:
        require(setdbc(dbc, -1, 0, 0) == 0 and setdbc(dbc, -2, 0, 0) == 0,
                'Clear connection snapshot')
        connection_value(6, 0)
        read(6, 3)
        read(-1, 1)
        read(-2, 1)
        api.exec(writer, 'CREATE TEMP TABLE snap55(id INTEGER PRIMARY KEY, v INTEGER)')
        api.exec(writer, 'INSERT INTO snap55 VALUES(1,11),(2,22)')
        api.exec(st, 'SELECT v,id FROM snap55 ORDER BY id')
        api.exec(writer, 'UPDATE snap55 SET v=99')
        api.ok(scroll(st, 3, 0), 3, st, 'Inherited last row')
        api.ok(position(st, 1, 1, 0), 3, st, 'Refresh inherited snapshot')
        val, n = I(), L()
        require(api.get(st, 1, 4, C.byref(val), 4, C.byref(n)) == 0 and val.value == 22,
                'Inherited snapshot changed')
    with api.handle(3, dbc) as st:
        read(-1, 0)
        read(-2, 0)
        for key in (-1, -2, 6, 7, 11, 12):
            require(put(st, key, 99, 0) == -1, f'Invalid statement mode {key}')
        for key in (6, 7, 11, 12):
            require(setopt(st, key, (1 << 32) + 1) == -1, f'Truncated option {key}')
        read(6, 0)
        read(7, 1)  # Clearing sensitivity alone must not enable writes.
        read(11, 1)
        read(-2, 0)
        require(setopt(st, 6, 2) == 0, 'Dynamic request')
        read(-1, 1)
        require(put(st, -1, 0, 0) == 0, 'Forward override')
        read(6, 0)
    require(setdbc(dbc, 6, saved[6], 0) == 0, 'Restore initial cursor')
    print('PASS scroll and snapshot defaults, StepAPI', step)

    # A fresh handle can exercise the original implicit write policy. An
    # explicit SQL_CONCUR_LOCK would instead select SQL_CONCUR_VALUES.
    dbc = write_dbc
    close = fn('SQLCloseCursor', P)
    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE keys56(a TEXT,b INTEGER,v INTEGER,'
                         'PRIMARY KEY(a,b)) WITHOUT ROWID')
        api.exec(writer, "INSERT INTO keys56 VALUES('a',1,10),('a',2,20),('a',3,30)")
        status, rows, data, sizes = (U * 2)(), UL(), (I * 2)(), (L * 2)()
        for key, arg in ((6, 1), (8, 0), (27, 2), (25, status), (26, C.byref(rows))):
            api.ok(put(st, key, arg, 0), 3, st, 'Keyset setup')
        read(6, 1)
        read(8, 0)
        api.ok(api.bind(st, 1, 4, data, 4, sizes), 3, st, 'Keyset bind')
        api.exec(st, 'SELECT v,b,a FROM keys56 ORDER BY v')
        read(6, 1)
        for key, arg in ((6, 0), (7, 1), (12, 1), (-1, 0), (-2, 1)):
            require(put(st, key, arg, 0) == -1, f'Changed open cursor {key}')
        require(setopt(st, 6, 3) == -1, 'Legacy changed open cursor')
        require(any(d[0] == '24000' for d in api.diagnostics(3, st)), 'Open cursor SQLSTATE')
        api.exec(writer, 'UPDATE keys56 SET v=100 WHERE b=1')
        api.exec(writer, "INSERT INTO keys56 VALUES('a',4,5)")
        api.ok(api.fetch(st), 3, st, 'Keyset first')
        require(list(data) == [100, 20] and rows.value == 2, 'Keyset order or update')
        api.exec(writer, 'DELETE FROM keys56 WHERE b=1')
        api.exec(writer, 'UPDATE keys56 SET v=200 WHERE b=2')
        api.ok(scroll(st, 6, 0), 3, st, 'Keyset relative zero')
        require(list(status) == [1, 0] and data[1] == 200, 'Keyset delete or update')
        api.ok(api.fetch(st), 3, st, 'Keyset remainder')
        require(rows.value == 1 and data[0] == 30, 'Keyset membership changed')
        require(api.fetch(st) == 100, 'Unexpected inserted row')
        api.ok(close(st), 3, st, 'Close keyset')
        api.ok(put(st, 6, 3, 0), 3, st, 'Change after close')
    for command in ('SELECT v,a FROM keys56', 'SELECT v+1,a,b FROM keys56'):
        with api.handle(3, dbc) as st:
            api.ok(setopt(st, 6, 1), 3, st, 'Legacy keyset')
            execute = fn('SQLExecDirectW', P, P, I)
            require(execute(st, textbuf(command, 'W'), -3) == 1, 'Expected static fallback')
            require(any(d[0] == '01S02' for d in api.diagnostics(3, st)), 'Fallback SQLSTATE')
            read(6, 3)
            api.ok(api.fetch(st), 3, st, 'Fallback fetch')
            if command.startswith('SELECT v,'):
                api.ok(close(st), 3, st, 'Close fallback')
            else:
                require(fn('SQLMoreResults', P)(st) == 100, 'End fallback')
            read(6, 1)
            api.exec(st, 'SELECT v,b,a FROM keys56 ORDER BY v')
            read(6, 1)
            api.ok(api.fetch(st), 3, st, 'Reuse restored keyset')
    free_close = fn('SQLFreeStmt', P, U)
    with api.handle(3, dbc) as st:
        def closed():
            require(close(st) == -1, 'Closed cursor accepted')
            require(any(d[0] == '24000' for d in api.diagnostics(3, st)), 'Close SQLSTATE')
            api.ok(free_close(st, 0), 3, st, 'Idempotent SQL_CLOSE')

        closed()
        for command in ('SELECT 1 WHERE 0', 'SELECT 1'):
            api.exec(st, command)
            if command == 'SELECT 1':
                api.ok(api.fetch(st), 3, st, 'Read only row')
            require(api.fetch(st) == 100, 'Expected end of cursor')
            api.ok(close(st), 3, st, 'Close exhausted cursor')
            closed()
        api.exec(st, 'CREATE TEMP TABLE close57(x INTEGER)')
        closed()
        api.exec(st, 'INSERT INTO close57 VALUES(1)')
        closed()
    print('PASS cursor lifetime and keyset restore, StepAPI', step)
    print('PASS keyset refresh, membership and static fallback, StepAPI', step)
    more = fn('SQLMoreResults', P)
    bulk = fn('SQLBulkOperations', P, S)
    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE mark56(id INTEGER PRIMARY KEY,v INTEGER)')
        api.exec(writer, 'INSERT INTO mark56 VALUES(4294967297,10)')
        api.ok(put(st, 6, 1, 0), 3, st, 'Keyset bookmarks')
        api.ok(put(st, 12, 2, 0), 3, st, 'Variable bookmark')
        bookmark, length, v, size = L(), L(), I(), L()
        api.ok(api.bind(st, 0, -2, C.byref(bookmark), 8, C.byref(length)), 3, st, 'Keyset key')
        api.ok(api.bind(st, 1, 4, C.byref(v), 4, C.byref(size)), 3, st, 'Keyset value')
        api.exec(st, 'SELECT v,id FROM mark56')
        api.ok(api.fetch(st), 3, st, 'Initial keyset key')
        require(bookmark.value == 4294967297 and length.value == 8, 'Wide keyset bookmark')
        api.exec(writer, 'UPDATE mark56 SET v=77')
        api.ok(bulk(st, 7), 3, st, 'Reload by bookmark')
        require(v.value == 77, 'Stale keyset bookmark')
        require(more(st) == 100, 'Unexpected additional results')
        api.ok(put(st, 6, 0, 0), 3, st, 'Cursor change after SQLMoreResults')
    print('PASS keyset bookmark and cursor close, StepAPI', step)
    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE live58(id INTEGER PRIMARY KEY,v INTEGER)')
        api.exec(writer, 'INSERT INTO live58 VALUES(10,10),(20,20),(40,40)')
        require(put(st, -2, 2, 0) == 0, 'Request sensitive')
        read(6, 2)
        read(-2, 2)
        data, sizes, count = (I * 2)(), (L * 2)(), UL()
        api.ok(put(st, 27, 2, 0), 3, st, 'Dynamic array')
        api.ok(put(st, 26, C.byref(count), 0), 3, st, 'Dynamic count')
        api.ok(api.bind(st, 1, 4, data, 4, sizes), 3, st, 'Dynamic values')

        def page(expected, direction=1, offset=0):
            rc = scroll(st, direction, offset)
            if expected:
                api.ok(rc, 3, st, 'Dynamic fetch')
            else:
                require(rc == 100, f'Dynamic EOF {rc}')
            require(count.value == len(expected) and list(data[:count.value]) == expected,
                    f'Dynamic expected {expected}, got {list(data)} count {count.value}')

        api.exec(st, 'SELECT v,id FROM live58 ORDER BY id')
        read(6, 2)
        api.exec(writer, 'UPDATE live58 SET v=11 WHERE id=10')
        page([11, 20])
        api.exec(writer, 'DELETE FROM live58 WHERE id=20')
        api.exec(writer, 'INSERT INTO live58 VALUES(5,5),(30,30)')
        page([30, 40])
        page([])
        api.exec(writer, 'INSERT INTO live58 VALUES(4294967299,50)')
        page([50])
        page([30, 40], 4)
        page([5, 11], 2)
        api.exec(writer, 'UPDATE live58 SET v=12 WHERE id=10')
        page([5, 12], 6)
        page([30, 40], 5, 3)
        page([40, 50], 3)
        api.ok(close(st), 3, st, 'Close dynamic')
        api.exec(st, 'SELECT v,id FROM live58 ORDER BY id DESC')
        page([50, 40])
        api.exec(writer, 'DELETE FROM live58 WHERE id=40')
        page([30, 12])
        api.ok(close(st), 3, st, 'Close descending')
        for command in ('SELECT v FROM live58 ORDER BY id', 'SELECT v,id FROM live58 ORDER BY v',
                        'SELECT v,id FROM live58', 'SELECT v+1,id FROM live58 ORDER BY id'):
            require(execute(st, textbuf(command, 'W'), -3) == 1, 'Expected dynamic fallback')
            require(any(d[0] == '01S02' for d in api.diagnostics(3, st)), 'Dynamic SQLSTATE')
            read(6, 3)
            read(-2, 0)
            api.ok(close(st), 3, st, 'Close dynamic fallback')
            read(6, 2)
            read(-2, 2)
        api.exec(st, 'SELECT v,id FROM live58 WHERE id>4294967299 ORDER BY id ASC')
        page([])
        api.exec(writer, 'INSERT INTO live58 VALUES(4294967300,60)')
        page([60])
        api.exec(writer, 'DROP TABLE live58')
        require(api.fetch(st) == -1 and count.value == 0, 'Returned stale dynamic results')
        require(any(d[0] == 'HY000' for d in api.diagnostics(3, st)), 'Missing source SQLSTATE')
        api.ok(close(st), 3, st, 'Close missing source')
        api.exec(writer, 'CREATE TEMP TABLE edge63(id INTEGER PRIMARY KEY,v INTEGER)')
        api.exec(writer, 'INSERT INTO edge63 VALUES(10,10),(20,20),(30,30)')
        api.exec(st, 'SELECT v,id FROM edge63 ORDER BY id')
        read(6, 2)
        page([10, 20])
        page([], 5, 99)
        api.exec(writer, 'INSERT INTO edge63 VALUES(15,15),(40,40)')
        page([40])
        page([])
        api.exec(writer, 'DELETE FROM edge63 WHERE id=40')
        page([], 6, 0)
        api.exec(writer, 'INSERT INTO edge63 VALUES(35,35),(50,50)')
        page([50])
        page([], 5, 0)
        page([10, 15])
        page([], 6, 99)
        api.exec(writer, 'INSERT INTO edge63 VALUES(60,60)')
        page([60])
        api.ok(close(st), 3, st, 'Close ascending edge')
        api.exec(st, 'SELECT v,id FROM edge63 ORDER BY id DESC')
        page([], 5, 99)
        api.exec(writer, 'INSERT INTO edge63 VALUES(5,5),(70,70)')
        page([5])
        page([])
        api.ok(close(st), 3, st, 'Close descending edge')
        api.exec(writer, 'DELETE FROM edge63')
        api.exec(st, 'SELECT v,id FROM edge63 ORDER BY id')
        page([], 3)
        api.exec(writer, 'INSERT INTO edge63 VALUES(-9223372036854775808,1),(9223372036854775807,2)')
        page([1, 2])
        page([])
        page([1, 2], 4)
        api.ok(close(st), 3, st, 'Close empty edge')
        print('PASS dynamic end and resume, StepAPI', step)
        api.exec(writer, 'CREATE TEMP TABLE limits59(id INTEGER PRIMARY KEY,v INTEGER)')
        api.exec(writer, 'INSERT INTO limits59 VALUES(1,10),(2,20),(3,30),(4,40),(5,50)')
        command = 'SELECT v,id FROM limits59 ORDER BY id'
        prepare = fn('SQLPrepareW', P, P, I)
        run = fn('SQLExecute', P)
        api.ok(put(st, 6, 3, 0), 3, st, 'Static limit')
        api.ok(put(st, 1, 3, 0), 3, st, 'Set maximum rows')
        api.ok(prepare(st, textbuf(command, 'W'), -3), 3, st, 'Prepare limited query')
        for attempt in range(3):
            api.ok(run(st), 3, st, f'Limited run {attempt}')
            page([10, 20])
            page([30])
            page([])
            api.ok(close(st), 3, st, 'Close limited query')
        api.ok(put(st, 6, 2, 0), 3, st, 'Dynamic limit')
        require(run(st) == 0, 'Unexpected limited dynamic fallback')
        read(6, 2)
        page([10, 20])
        page([30])
        page([])
        api.exec(writer, 'DELETE FROM limits59 WHERE id=1')
        page([40])
        page([])
        api.exec(writer, 'INSERT INTO limits59 VALUES(0,7)')
        page([20, 30], 3)
        page([7, 20], 2)
        api.ok(close(st), 3, st, 'Close limited dynamic')
        api.ok(setopt(st, 1, 1), 3, st, 'Legacy single row limit')
        api.ok(run(st), 3, st, 'Run single row')
        page([7])
        page([])
        api.ok(close(st), 3, st, 'Close single row')
        api.ok(put(st, 1, 0, 0), 3, st, 'Clear maximum')
        api.ok(run(st), 3, st, 'Run unrestricted')
        page([40, 50], 3)
    print('PASS dynamic row limit and prepared reuse, StepAPI', step)
    print('PASS dynamic cursor and sensitive fallback, StepAPI', step)

    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE live60(id INTEGER PRIMARY KEY,tag TEXT,v INTEGER)')
        api.exec(writer, "INSERT INTO live60 VALUES(4294967297,'a',10),(4294967299,'a',30),(8,'b',80)")
        key, saved_key, length, value, size = L(), L(), L(), I(), L()
        tag, taglen, low, lowlen = C.create_string_buffer(b'a'), L(1), I(5), L(4)
        for attr, arg in ((6, 2), (12, 2), (16, C.byref(saved_key))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Dynamic bookmark setup')
        api.ok(api.bind(st, 0, -2, C.byref(key), 8, C.byref(length)), 3, st, 'Bookmark output')
        api.ok(api.bind(st, 1, 4, C.byref(value), 4, C.byref(size)), 3, st, 'Dynamic value')
        command = 'SELECT v,id FROM live60 WHERE tag=? AND v>? ORDER BY id'
        api.ok(prepare(st, textbuf(command, 'W'), -3), 3, st, 'Prepare dynamic filter')
        api.ok(api.param(st, 1, 1, 1, 12, 8, 0, tag, 2, C.byref(taglen)), 3, st, 'Tag')
        api.ok(api.param(st, 2, 1, 4, 4, 10, 0, C.byref(low), 4, C.byref(lowlen)), 3, st, 'Minimum')
        require(run(st) == 0, 'Unexpected parameter or bookmark fallback')
        read(6, 2)
        tag.value, low.value = b'b', 50
        api.ok(api.fetch(st), 3, st, 'Snapshot parameters')
        require((value.value, key.value, length.value) == (10, 4294967297, 8), 'Filter changed')
        saved_key.value = key.value
        api.exec(writer, "INSERT INTO live60 VALUES(4294967298,'a',20)")
        api.ok(scroll(st, 8, 1), 3, st, 'Relative to bookmark')
        require(value.value == 20 and key.value == 4294967298, 'New bookmark neighbour')
        api.exec(writer, 'UPDATE live60 SET v=21 WHERE id=4294967298')
        api.ok(bulk(st, 7), 3, st, 'Dynamic bulk reload')
        require(value.value == 21, 'Stale bulk value')
        api.ok(scroll(st, 8, 0), 3, st, "Restore saved bookmark")
        require(scroll(st, 8, 99) == 100, "Bookmark past end")
        api.exec(writer, "INSERT INTO live60 VALUES(4294967300,'a',41)")
        api.ok(api.fetch(st), 3, st, "Resume after bookmark end")
        require(value.value == 41, "Wrong bookmark continuation")
        api.exec(writer, 'DELETE FROM live60 WHERE id=4294967297')
        require(scroll(st, 8, 0) == -1 and any(d[0] == 'HY111' for d in api.diagnostics(3, st)), 'Deleted bookmark diagnostic')
        api.ok(close(st), 3, st, 'Close filtered cursor')
        require(run(st) == 0, 'Re-execute dynamic filter')
        api.ok(api.fetch(st), 3, st, 'Updated inputs')
        require(value.value == 80 and key.value == 8, 'Inputs not reread')
        api.ok(close(st), 3, st, 'Close updated cursor')
        taglen.value = -1
        require(run(st) == 0 and api.fetch(st) == 100, 'NULL filter')
        api.ok(close(st), 3, st, 'Close NULL cursor')
        api.ok(free_close(st, 3), 3, st, 'Reset filter bindings')
        api.exec(writer, "UPDATE live60 SET tag=X'410042' WHERE id=8")
        command = 'SELECT v,id FROM live60 WHERE tag=? ORDER BY id'
        api.ok(prepare(st, textbuf(command, 'W'), -3), 3, st, 'Prepare binary filter')
        raw, n = C.create_string_buffer(b'A\x00B'), L(3)
        api.ok(api.param(st, 1, 1, -2, -3, 3, 0, raw, 3, C.byref(n)), 3, st, 'Blob')
        require(run(st) == 0, 'Binary filter fallback')
        raw[2] = b'C'
        api.ok(free_close(st, 3), 3, st, 'Release parameter bindings')
        api.ok(api.fetch(st), 3, st, 'Read after parameter reset')
        require(key.value == 8 and value.value == 80, 'Lost binary parameter')
    print('PASS dynamic parameters and variable bookmarks, StepAPI', step)
    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE marks64(id INTEGER PRIMARY KEY,v INTEGER)')
        api.exec(writer, 'INSERT INTO marks64 VALUES(1,10),(2,20),(3,30),(4,40)')
        values, sizes, rows = (I * 2)(), (L * 2)(), UL()
        for attr, arg in ((6, 2), (27, 2), (26, C.byref(rows))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Setup bookmark navigation')
        api.ok(api.bind(st, 1, 4, values, 4, sizes), 3, st, 'Navigation output')

        def bad_fetch(direction, state):
            rc = scroll(st, direction, 0)
            diag = api.diagnostics(3, st)
            require(rc == -1 and any(d[0] == state for d in diag), f'Fetch {direction}: {rc} {diag}')

        command = 'SELECT v,id FROM marks64 ORDER BY id'
        api.exec(st, command)
        bad_fetch(8, 'HY106')
        bad_fetch(99, 'HY106')
        api.ok(close(st), 3, st, 'Close disabled bookmarks')
        api.ok(put(st, 12, 2, 0), 3, st, 'Enable variable bookmarks')
        api.exec(st, command)
        bad_fetch(8, 'HY111')
        saved = L(1)
        api.ok(put(st, 16, C.byref(saved), 0), 3, st, 'Set bookmark address')
        api.ok(api.fetch(st), 3, st, 'Read original pair')
        require(list(values) == [10, 20], 'Wrong initial pair')
        api.exec(writer, 'DELETE FROM marks64 WHERE id=1')
        bad_fetch(8, 'HY111')
        api.ok(api.fetch(st), 3, st, 'Continue after deleted bookmark')
        require(rows.value == 2 and list(values) == [30, 40], 'Lost continuation after rejection')
        saved.value = 3
        require(scroll(st, 8, 99) == 100, 'Valid bookmark offset should reach EOF')
        api.ok(close(st), 3, st, 'Close dynamic navigation')
        api.ok(put(st, 6, 3, 0), 3, st, 'Static navigation')
        api.exec(st, command)
        saved.value = 99
        bad_fetch(8, 'HY111')
        saved.value = 2
        api.ok(scroll(st, 8, 1), 3, st, 'Recover with valid bookmark')
        require(list(values) == [30, 40], 'Wrong static offset')
        api.ok(close(st), 3, st, 'Close static navigation')
        api.ok(put(st, 12, 1, 0), 3, st, 'Fixed bookmarks')
        api.ok(put(st, 16, None, 0), 3, st, 'Clear bookmark address')
        api.exec(st, command)
        bad_fetch(8, 'HY111')
        fixed = UL(1)
        api.ok(put(st, 16, C.byref(fixed), 0), 3, st, 'Fixed bookmark address')
        api.ok(scroll(st, 8, 0), 3, st, 'Fixed navigation')
        require(list(values) == [30, 40], 'Fixed row selection')
        fixed.value = (1 << 32) + 1
        bad_fetch(8, 'HY111')
        api.ok(close(st), 3, st, 'Close fixed navigation')
        api.ok(put(st, 12, 0, 0), 3, st, 'Disable bookmarks')
        api.ok(put(st, 6, 0, 0), 3, st, 'Forward navigation')
        api.exec(st, command)
        bad_fetch(4, 'HY106')
        api.ok(api.fetch(st), 3, st, 'First forward fetch after rejection')
        require(list(values) == [20, 30], 'Rejected direction advanced cursor')
    print('PASS bookmark diagnostics and continuation, StepAPI', step)
    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE live61(id INTEGER PRIMARY KEY,v INTEGER,visible INTEGER DEFAULT 1)')
        api.exec(writer, 'INSERT INTO live61 VALUES(4294967297,10,1),(4294967298,20,1),(4294967299,30,1)')
        keys, ids, values = (L * 2)(), (L * 2)(), (I * 2)()
        kl, il, vl = (L * 2)(), (L * 2)(), (L * 2)()
        status, count = (U * 2)(), UL()
        for attr, arg in ((6, 2), (12, 2), (1, 2), (27, 2), (25, status), (26, C.byref(count))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Bookmark write setup')
        read(7, 2)
        for col, kind, buf, width, lengths in ((0, -2, keys, 8, kl), (1, 4, values, 4, vl),
                                               (2, -25, ids, 8, il)):
            api.ok(api.bind(st, col, kind, buf, width, lengths), 3, st, 'Bind bookmark write')
        api.exec(st, 'SELECT v,id FROM live61 WHERE visible=1 ORDER BY id')
        read(6, 2)
        api.ok(api.fetch(st), 3, st, 'Fetch two bookmarks')
        require(list(keys) == [4294967297, 4294967298], 'Initial keys')
        api.exec(writer, 'UPDATE live61 SET visible=0 WHERE id=4294967298')
        values[:] = [11, 22]
        def rejected(op, rc, expected):
            result = bulk(st, op)
            require(result == rc, f'Bookmark write {op} expected {rc}, got {result}')
            require(any(d[0] == 'HY109' for d in api.diagnostics(3, st)), 'Stale bookmark SQLSTATE')
            require(list(status) == expected and count.value == int(rc == 1), 'Bookmark status')
        rejected(5, 1, [2, 5])
        api.ok(scroll(st, 2, 0), 3, st, "Check partial update")
        require(list(values) == [11, 30], "Partial update lost or wrong row changed")
        keys[0] = 4294967298
        rejected(6, -1, [5, 3])
        api.exec(writer, 'INSERT INTO live61 VALUES(1,7,1)')
        keys[0] = 4294967299
        rejected(6, -1, [5, 3])
        keys[:] = [4294967297, 1]
        api.ok(bulk(st, 6), 3, st, 'Delete current members')
        require(count.value == 2 and list(status) == [1, 1], 'Delete status')
        api.ok(scroll(st, 2, 0), 3, st, 'Reload after delete')
        require(count.value == 1 and values[0] == 30, 'Wrong remaining row')
        api.exec(writer, 'SELECT v FROM live61 WHERE id=4294967298')
        api.ok(api.fetch(writer), 3, writer, 'Hidden row preserved')
        result, size = I(), L()
        api.ok(api.get(writer, 1, 4, C.byref(result), 4, C.byref(size)), 3, writer, 'Hidden value')
        require(result.value == 20, 'Changed hidden row')
        ids[:] = [4294967300, 4294967301]
        values[:] = [40, 50]
        il[:] = [8, 8]
        vl[:] = [4, 4]
        api.ok(bulk(st, 4), 3, st, 'Dynamic add')
        require(list(keys) == list(ids) and list(kl) == [8, 8], 'Inserted bookmarks')
        require(count.value == 2 and list(status) == [4, 4], 'Add status')
        api.ok(scroll(st, 2, 0), 3, st, 'Reload after add')
        require(list(values) == [30, 40], 'Insert ignored limit')
        caps, width = C.c_uint(), S()
        info = fn('SQLGetInfoW', P, U, P, S, P)
        api.ok(info(dbc, 144, C.byref(caps), 4, C.byref(width)), 2, dbc, 'Dynamic capabilities')
        require(width.value == 4 and caps.value & 0xf0000 == 0xf0000, 'Dynamic bulk capabilities')
    print('PASS dynamic bookmark writes and membership, StepAPI', step)

    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE live62(id INTEGER PRIMARY KEY,v INTEGER,visible INTEGER)')
        api.exec(writer, 'INSERT INTO live62 VALUES(10,1,1),(20,2,1),(30,3,1)')
        cursor = 'DynamicRows62'
        name_cursor = fn('SQLSetCursorNameW', P, P, S)
        api.ok(name_cursor(st, textbuf(cursor, 'W'), -3), 3, st, 'Name dynamic cursor')
        status, count = (U * 2)(), UL()
        values, ids, vl, il = (I * 2)(), (I * 2)(), (L * 2)(), (L * 2)()
        for attr, arg in ((6, 2), (1, 2), (27, 2), (25, status), (26, C.byref(count))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Positioned dynamic setup')
        read(7, 2)
        api.ok(api.bind(st, 1, 4, values, 4, vl), 3, st, 'Bind values')
        api.ok(api.bind(st, 2, 4, ids, 4, il), 3, st, 'Bind keys')
        api.exec(st, 'SELECT v,id FROM live62 WHERE visible=1 ORDER BY id')
        read(6, 2)
        api.ok(api.fetch(st), 3, st, 'Initial dynamic rowset')
        api.exec(writer, 'UPDATE live62 SET visible=0 WHERE id=10')
        values[0] = 99
        require(position(st, 1, 2, 0) == -1, 'Updated filtered row')
        require(any(d[0] == 'HY109' for d in api.diagnostics(3, st)), 'Filtered update state')
        values[1] = 22
        api.ok(position(st, 2, 2, 0), 3, st, 'Update shifted second row')
        api.ok(position(st, 0, 1, 0), 3, st, 'Refresh old slots')
        require(list(status) == [1, 0] and values[1] == 22 and ids[1] == 20, 'Refresh remapped slots')
        api.ok(scroll(st, 2, 0), 3, st, 'Reposition live rows')
        require(list(ids) == [20, 30], 'Filtered order')
        api.ok(position(st, 2, 0, 0), 3, st, 'Position last member')
        api.exec(writer, 'INSERT INTO live62 VALUES(5,5,1)')
        command = 'DELETE FROM live62 WHERE CURRENT OF DynamicRows62'
        require(execute(writer, textbuf(command, 'W'), -3) == -1, 'Deleted beyond limit')
        require(any(d[0] == 'HY109' for d in api.diagnostics(3, writer)), 'Limit delete state')
        api.ok(position(st, 1, 0, 0), 3, st, 'Position retained member')
        api.exec(writer, 'UPDATE live62 SET v=23 WHERE CURRENT OF DynamicRows62')
        api.ok(scroll(st, 2, 0), 3, st, 'Reload positioned changes')
        require(list(values) == [5, 23], 'Wrong update target')
        api.exec(writer, 'UPDATE live62 SET visible=0 WHERE id=5')
        require(position(st, 1, 3, 0) == -1, 'Deleted hidden row')
        api.exec(writer, 'SELECT sum(v) FROM live62')
        api.ok(api.fetch(writer), 3, writer, 'Read final total')
        total, size = I(), L()
        api.ok(api.get(writer, 1, 4, C.byref(total), 4, C.byref(size)), 3, writer, 'Final total')
        require(total.value == 32, 'Positioned writes changed unrelated rows')
        api.ok(close(writer), 3, writer, 'Close aggregate before reusing writer')
        api.ok(close(st), 3, st, 'Close ascending cursor')
        api.exec(st, 'SELECT v,id FROM live62 WHERE visible=1 ORDER BY id DESC')
        api.ok(api.fetch(st), 3, st, 'Descending rowset')
        require(list(ids) == [30, 20], 'Wrong descending order')
        api.exec(writer, 'UPDATE live62 SET visible=0 WHERE id=30')
        api.ok(position(st, 1, 1, 0), 3, st, 'Refresh excluded row')
        require(status[0] == 1, 'Excluded row reported live')
        api.ok(position(st, 2, 3, 0), 3, st, 'Delete remaining member')
        api.exec(writer, 'UPDATE live62 SET visible=1')
        api.ok(scroll(st, 2, 0), 3, st, 'Verify descending delete')
        require(list(ids) == [30, 10], 'Wrong descending delete target')
    print('PASS dynamic positioned writes and refresh, StepAPI', step)


    class Record(C.Structure):
        _fields_ = [('value', I), ('guard', I), ('length', L)]

    extended = fn('SQLExtendedFetch', P, U, L, P, P)
    with api.handle(3, dbc) as st:
        for attr, arg in ((6, 3), (12, 1), (9, 2)):
            api.ok(setopt(st, attr, arg), 3, st, 'Legacy fixed setup')
        keys, lengths = (UL * 3)(-1, -1, 777), (L * 3)(-1, -1, 888)
        rows, status = UL(), (U * 2)()
        api.ok(api.bind(st, 0, -27, keys, 8, lengths), 3, st, 'Bind fixed array')
        api.exec(st, 'SELECT 10 UNION ALL SELECT 20 UNION ALL SELECT 30')
        api.ok(extended(st, 1, 0, C.byref(rows), status), 3, st, 'Read fixed array')
        require(list(keys) == [0, 1, 777] and list(lengths) == [8, 8, 888],
                f'Fixed bookmark layout {list(keys)} {list(lengths)}')
        api.ok(position(st, 2, 0, 0), 3, st, 'Select second bookmark')
        saved, fetched, n = UL(-1), UL(-1), L()
        api.ok(option(st, 13, C.byref(saved)), 3, st, 'SQL_GET_BOOKMARK')
        api.ok(api.get(st, 0, -27, C.byref(fetched), 8, C.byref(n)), 3, st, 'Fixed get data')
        require(saved.value == fetched.value == 1 and n.value == 8, 'Fixed option mismatch')
        api.ok(extended(st, 8, saved.value, C.byref(rows), status), 3, st, 'Replay fixed key')
        require(rows.value == 2 and list(keys) == [1, 2, 777], 'Fixed replay')
        require(extended(st, 1, 0, C.byref(rows), status) == 100, 'Legacy EOF')
        require(option(st, 13, C.byref(saved)) == -1, 'Bookmark after EOF')
        require(any(d[0] == '24000' for d in api.diagnostics(3, st)), 'Legacy EOF state')
        api.ok(close(st), 3, st, 'Close legacy cursor')
        ard = P()
        api.ok(get(st, 10010, C.byref(ard), C.sizeof(ard), None), 3, st, 'Fixed ARD')
        record = fn('SQLSetDescRec', P, S, S, S, L, S, S, P, P, P)
        flags = (L * 2)(-1, -1)
        require(record(ard, 0, -27, 0, 4, 0, 0, keys, lengths, flags) == -1, 'Short fixed record')
        api.ok(record(ard, 0, -27, 0, 8, 0, 0, keys, lengths, flags), 4, ard, 'Fixed record')
        api.exec(st, 'SELECT 10 UNION ALL SELECT 20')
        api.ok(extended(st, 1, 0, C.byref(rows), status), 3, st, 'Fixed descriptor array')
        require(list(flags) == [0, 0] and list(keys) == [0, 1, 777] and
                list(lengths) == [8, 8, 888], 'Fixed descriptor outputs')
        api.ok(close(st), 3, st, 'Close descriptor cursor')
        api.ok(put(st, 6, 0, 0), 3, st, 'Forward fixed cursor')
        api.exec(st, 'SELECT 10 UNION ALL SELECT 20 UNION ALL SELECT 30')
        api.ok(extended(st, 1, 0, C.byref(rows), status), 3, st, 'Forward bookmark array')
        require(list(keys) == [0, 1, 777], 'Repeated forward bookmark')
        api.ok(extended(st, 1, 0, C.byref(rows), status), 3, st, 'Partial forward array')
        require(rows.value == 1 and keys[0] == 2, 'Partial forward bookmark')
        api.ok(option(st, 13, C.byref(saved)), 3, st, 'Forward bookmark option')
        require(saved.value == 2, 'Forward bookmark position')
        api.ok(api.get(st, 0, -27, C.byref(fetched), 8, C.byref(n)), 3, st, 'Final fixed bookmark')
        require(fetched.value == 2 and n.value == 8, 'Lost partial fixed bookmark')
        require(api.get(st, 1, 4, C.byref(fetched), 4, C.byref(n)) == -1 and
                any(d[0] == 'HY109' for d in api.diagnostics(3, st)), 'Legacy block GetData')
    print('PASS fixed bookmark width and legacy replay, StepAPI', step)
    with api.handle(3, dbc) as writer:
        api.exec(writer, 'CREATE TEMP TABLE forward66(id INTEGER PRIMARY KEY,v INTEGER)')
        api.exec(writer, 'INSERT INTO forward66 VALUES(-7,1),(4294967297,2),(4294967298,3)')
    for projection, expected in (('v', [0, 1, 2]), ('v,id', [-7, 4294967297, 4294967298])):
        for bound in (True, False):
            with api.handle(3, dbc) as st:
                count, key, size = UL(), L(), L()
                keys, lengths = (L * 3)(-1, -1, 777), (L * 3)(-1, -1, 888)
                for attr, arg in ((6, 0), (12, 2), (27, 2), (26, C.byref(count))):
                    api.ok(put(st, attr, arg, 0), 3, st, 'Forward bookmark setup')
                if bound:
                    api.ok(api.bind(st, 0, -2, keys, 8, lengths), 3, st, 'Forward key array')
                api.exec(st, f'SELECT {projection} FROM forward66 ORDER BY id')
                for batch in (expected[:2], expected[2:]):
                    api.ok(api.fetch(st), 3, st, 'Forward key fetch')
                    require(count.value == len(batch), 'Forward batch size')
                    if bound:
                        require(list(keys[:len(batch)]) == batch and keys[2] == 777 and lengths[2] == 888,
                                f'Expected {batch}, got {list(keys)}')
                        keys[0] = 999
                    api.ok(api.get(st, 0, -2, C.byref(key), 8, C.byref(size)), 3, st, 'Current key')
                    require(key.value == batch[0] and size.value == 8, 'Wrong current key')
                require(api.fetch(st) == 100, 'Forward EOF')
                require(api.get(st, 0, -2, C.byref(key), 8, C.byref(size)) == -1, 'Stale EOF key')
                require(any(d[0] == '24000' for d in api.diagnostics(3, st)), 'EOF bookmark state')
    print('PASS forward variable bookmark batches, StepAPI', step)

    for kind in (0, 3):
        with api.handle(3, dbc) as st:
            api.ok(put(st, 6, kind, 0), 3, st, 'GetData cursor')
            api.ok(put(st, 27, 2, 0), 3, st, 'GetData rowset')
            data, sizes = (I * 2)(), (L * 2)()
            api.ok(api.bind(st, 1, 4, data, 4, sizes), 3, st, 'GetData array')
            api.exec(st, 'SELECT 11 UNION ALL SELECT 22 UNION ALL SELECT 33')
            def check_data(expected, length=4):
                result, n = I(777), L(888)
                rc = api.get(st, 1, 4, C.byref(result), length, C.byref(n))
                if isinstance(expected, str):
                    diag = api.diagnostics(3, st)
                    require(rc == -1 and any(d[0] == expected for d in diag),
                            f'GetData expected {expected}, got {rc} {diag}')
                    require((result.value, n.value) == (777, 888), 'Rejected read changed output')
                else:
                    require((rc, result.value, n.value) == (0, expected, 4), 'Wrong current value')
            check_data('24000')
            api.ok(api.fetch(st), 3, st, 'GetData first batch')
            require(list(data) == [11, 22], 'Bound array changed')
            check_data('HY090', -1)
            if kind == 0:
                api.ok(put(st, 27, 1, 0), 3, st, 'Resize after block fetch')
                check_data('HY109')
                api.ok(put(st, 27, 2, 0), 3, st, 'Restore block size')
            check_data('HY109' if kind == 0 else 11)
            if kind == 3:
                api.ok(position(st, 2, 0, 0), 3, st, 'GetData second row')
                check_data(22)
            api.ok(api.fetch(st), 3, st, 'GetData partial batch')
            require(data[0] == 33, 'Bound partial row')
            check_data('HY109' if kind == 0 else 33)
            require(api.fetch(st) == 100, 'GetData EOF')
            check_data('24000')
            api.ok(close(st), 3, st, 'Close GetData cursor')
            api.ok(put(st, 27, 1, 0), 3, st, 'Single row')
            api.exec(st, 'SELECT NULL UNION ALL SELECT 44')
            api.ok(api.fetch(st), 3, st, 'Actual NULL')
            result, n = I(), L()
            require(api.get(st, 1, 4, C.byref(result), 4, C.byref(n)) == 0 and n.value == -1,
                    'Actual NULL treated as cursor error')
            api.ok(api.fetch(st), 3, st, 'Single row after NULL')
            check_data(44)
    print('PASS GetData cursor state and forward batches, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'GetData stream cursor')
        api.ok(put(st, 12, 2, 0), 3, st, 'GetData stream bookmarks')
        api.exec(st, "SELECT 'abcdef',17,NULL,x'410042', '' UNION ALL SELECT 'second',18,NULL,x'43',''")
        buf, size = C.create_string_buffer(32), L()
        def part(col, typ, cap, expected):
            rc = api.get(st, col, typ, buf, cap, C.byref(size))
            require(rc == expected, f'GetData column {col} capacity {cap} expected {expected}, got {rc}')
            return buf.raw[:min(cap, max(0, size.value))]
        api.ok(api.fetch(st), 3, st, 'Stream row')
        part(1, 1, 0, 1)
        require(size.value == 6, 'Text length probe')
        part(1, 1, 3, 1)
        require(buf.value == b'ab', 'First text fragment')
        part(2, 4, 4, 0)
        part(2, 4, 4, 100)
        part(2, 4, 4, 100)
        require(part(1, 1, 16, 0) == b'abcdef', 'Text did not restart')
        part(1, 1, 16, 100)
        part(1, 1, 16, 100)
        require(api.get(st, 3, 1, buf, 16, None) == -1 and
                any(d[0] == '22002' for d in api.diagnostics(3, st)), 'Missing NULL indicator')
        part(3, 1, 16, 0)
        require(size.value == -1, 'NULL indicator')
        part(3, 1, 16, 100)
        require(part(4, -2, 1, 1) == b'A', 'Binary fragment')
        part(4, -2, 0, 1)
        require(size.value == 2, 'Remaining binary length')
        part(5, 1, 16, 0)
        part(5, 1, 16, 100)
        part(5, 1, 16, 100)
        require(part(4, -2, 8, 0) == b'A\x00B', 'Binary restart')
        part(4, -2, 8, 100)
        part(4, -2, 8, 100)
        api.ok(api.fetch(st), 3, st, 'Second stream row')
        require(part(4, -2, 8, 0) == b'C', 'New row did not reset stream')
        first = part(0, -2, 3, 1)
        require(size.value == 8 and any(d[0] == '01004' for d in api.diagnostics(3, st)), 'Bookmark truncation')
        last = part(0, -2, 8, 0)
        require(size.value == 5 and first + last == bytes(L(1)), 'Bookmark fragments')
        part(0, -2, 8, 100)
        api.ok(position(st, 1, 0, 0), 3, st, 'Reposition stream')
        require(part(0, -2, 8, 0) == bytes(L(1)), 'Position did not reset bookmark')
    print('PASS GetData stream restart and exhaustion, StepAPI', step)
    field = fn('SQLGetDiagFieldW', S, P, S, S, P, S, P)

    def location(st, row, column):
        for code, value, expected in ((-1248, L(999), row), (-1247, I(999), column)):
            rc = field(3, st, 1, code, C.byref(value), 0, None)
            require(rc == 0 and value.value == expected,
                    f'Diagnostic field {code} expected {expected}, got {rc} {value.value}')
            require(field(3, st, 2, code, C.byref(value), 0, None) == 100,
                    'Unexpected second diagnostic')

    for kind in (0, 3):
        with api.handle(3, dbc) as st:
            count, status = L(), (C.c_ushort * 3)()
            values = (I * 3)(777, 777, 777)
            for attr, arg in ((6, kind), (27, 3), (25, status), (26, C.byref(count))):
                api.ok(put(st, attr, arg, 0), 3, st, 'NULL rowset attribute')
            api.ok(api.bind(st, 1, 4, values, 4, None), 3, st, 'Bind without indicator')
            api.exec(st, 'SELECT 11 UNION ALL SELECT NULL UNION ALL SELECT 33 UNION ALL SELECT 44')
            rc = api.fetch(st)
            diag = api.diagnostics(3, st)
            require(rc == 1 and any(d[0] == '22002' for d in diag),
                    f'Missing bound indicator {rc} {diag} {list(values)}')
            location(st, 2, 1)
            require(count.value == 3 and list(status) == [0, 5, 0] and
                    list(values) == [11, 777, 33], 'Mixed NULL rowset')
            api.ok(api.fetch(st), 3, st, 'Fetch after NULL rowset')
            require(count.value == 1 and values[0] == 44 and list(status) == [0, 3, 3],
                    'Wrong continuation after NULL')
            api.ok(close(st), 3, st, 'Close mixed NULL cursor')
            api.ok(put(st, 27, 1, 0), 3, st, 'Single NULL row')
            api.exec(st, 'SELECT NULL')
            require(api.fetch(st) == -1 and any(d[0] == '22002' for d in api.diagnostics(3, st)),
                    'Single bound NULL without indicator')
            location(st, 1, 1)
    print('PASS bound NULL indicators and row recovery, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.ok(put(st, 27, 2, 0), 3, st, 'Truncation rowset')
        data, sizes = C.create_string_buffer(8), (L * 2)()
        api.ok(api.bind(st, 2, 1, data, 4, sizes), 3, st, 'Short bound text')
        api.exec(st, "SELECT 1,'abcdef' UNION ALL SELECT 2,'xy' UNION ALL SELECT 3,'ok'")
        require(api.fetch(st) == 1 and any(d[0] == '01004' for d in api.diagnostics(3, st)),
                'Expected bound text truncation')
        location(st, 1, 2)
        require(data.raw == b'abc\0xy\0\0' and list(sizes) == [6, 2], 'Truncated batch')
        api.ok(api.fetch(st), 3, st, 'Next text row')
        require(field(3, st, 1, -1248, C.byref(L()), 0, None) == 100, 'Stale location')
        require(api.get(st, 1, 4, C.byref(I()), -1, None) == -1, 'Bad length')
        location(st, -1, -1)
    print('PASS diagnostic row and column, StepAPI', step)
    legacy_error = fn('SQLErrorW', P, P, P, P, P, P, S, P)
    with api.handle(3, dbc) as st:
        api.ok(put(st, 27, 3, 0), 3, st, 'Diagnostic batch')
        text, numbers = C.create_string_buffer(12), (I * 3)()
        api.ok(api.bind(st, 1, 1, text, 4, None), 3, st, 'Diagnostic text')
        api.ok(api.bind(st, 2, 4, numbers, 4, None), 3, st, 'Diagnostic numbers')
        api.exec(st, "SELECT 'long',1 UNION ALL SELECT 'ok',NULL UNION ALL SELECT 'more',3")
        require(api.fetch(st) == 1, 'Mixed diagnostic fetch')
        count = I()
        require(field(3, st, 0, 2, C.byref(count), 0, None) == 0 and count.value == 3,
                f'Expected three diagnostics, got {count.value}')
        state, msg, native = C.create_string_buffer(12), C.create_string_buffer(512), I()
        def record(index, legacy=False):
            args = (state, C.byref(native), msg, 256, None)
            C.memset(state, 0, 12)
            rc = legacy_error(None, None, st, *args) if legacy else api.diag(3, st, index, *args)
            if index == 4:
                require(rc == 100, 'Diagnostic end')
                return
            expected = b'22002' if index == 2 else b'01004'
            require(rc == 0 and state.raw.replace(b'\0', b'') == expected, f'Diagnostic {index}')
        for index in (3, 1, 2, 4):
            record(index)
            if index == 4:
                continue
            for code, value, target in ((-1248, L(), index), (-1247, I(), 2 if index == 2 else 1)):
                require(field(3, st, index, code, C.byref(value), 0, None) == 0 and
                        value.value == target, f'Diagnostic location {index} {code}')
        for index in range(1, 5):
            record(index, True)
        record(2)
        require(api.fetch(st) == 100 and field(3, st, 0, 2, C.byref(count), 0, None) == 0
                and count.value == 0, 'Diagnostic batch not cleared')
        api.ok(close(st), 3, st, 'Close diagnostic batch')
        api.ok(put(st, 27, 40, 0), 3, st, 'Larger diagnostic batch')
        text, numbers = C.create_string_buffer(160), (I * 40)()
        api.ok(api.bind(st, 1, 1, text, 4, None), 3, st, 'Larger text array')
        api.ok(api.bind(st, 2, 4, numbers, 4, None), 3, st, 'Larger integer array')
        api.exec(st, " UNION ALL ".join(["SELECT 'long',1"] * 40))
        require(api.fetch(st) == 1 and field(3, st, 0, 2, C.byref(count), 0, None) == 0
                and count.value == 40, 'Diagnostic array growth')
        for index in (40, 1, 17, 39):
            row = L()
            require(field(3, st, index, -1248, C.byref(row), 0, None) == 0 and row.value == index,
                    'Lost diagnostic after growth')
        require(api.fetch(st) == 100, 'Large diagnostic batch EOF')
    print('PASS multiple fetch diagnostics, StepAPI', step)
    bulk_op = fn('SQLBulkOperations', P, S)
    with api.handle(3, dbc) as writer, api.handle(3, dbc) as st:
        api.exec(writer, 'CREATE TEMP TABLE diag72(id INTEGER PRIMARY KEY)')
        api.exec(writer, 'INSERT INTO diag72 VALUES(10),(20),(30)')
        status, keys, lengths = (U * 3)(), (L * 3)(), (L * 3)()
        ids, sizes = (I * 3)(), (L * 3)()
        for attr, arg in ((6, 3), (12, 2), (27, 3), (25, status)):
            api.ok(put(st, attr, arg, 0), 3, st, 'Bulk diagnostic attributes')
        api.ok(api.bind(st, 0, -2, keys, 8, lengths), 3, st, 'Diagnostic bookmarks')
        api.ok(api.bind(st, 1, 4, ids, 4, sizes), 3, st, 'Diagnostic IDs')
        api.exec(st, 'SELECT id FROM diag72 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Diagnostic rows')
        ids[1] = 10
        require(position(st, 2, 2, 0) == -1, 'Expected positioned constraint')
        location(st, 2, -2)
        keys[:] = [999, 20, 888]
        require(bulk_op(st, 7) == 1 and list(status) == [5, 0, 5], 'Mixed bookmarks')
        count = I()
        require(field(3, st, 0, 2, C.byref(count), 0, None) == 0 and count.value == 2,
                'Missing bookmark diagnostics')
        for rec, slot in ((1, 1), (2, 3)):
            for code, value, expected in ((-1248, L(), slot), (-1247, I(), 0)):
                require(field(3, st, rec, code, C.byref(value), 0, None) == 0 and
                        value.value == expected, 'Bookmark diagnostic location')
        ids[:] = [40, 20, 50]
        require(bulk_op(st, 4) == 1 and list(status) == [4, 5, 3], 'Partial add status')
        location(st, 2, -2)
        lengths[0] = 4
        require(bulk_op(st, 6) == -1, 'Short delete bookmark')
        location(st, 1, 0)
    print('PASS positioned and bulk diagnostic locations, StepAPI', step)
    prepare72 = fn('SQLPrepareW', P, P, I)
    execute72 = fn('SQLExecute', P)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn uCaSe ({fn LCASE(?)})}, {fn SUBSTRING('abcdef',2,3)}, "
                   "{fn CHAR_LENGTH('ab ')}, {fn CHARACTER_LENGTH('abc')}, "
                   "{fn LTRIM('  x')}, {fn RTRIM('x  ')}, {fn REPLACE('abc','b','d')}, "
                   "{fn ABS(-7)}, {fn IFNULL(NULL,'ok')}, '{fn UCASE(x)}'")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare scalar escapes')
        arg, size = C.create_string_buffer(b'aBc'), L(3)
        api.ok(api.param(st, 1, 1, 1, 12, 3, 0, arg, 4, C.byref(size)), 3, st, 'Scalar argument')
        api.ok(execute72(st), 3, st, 'Execute scalar escapes')
        api.ok(api.fetch(st), 3, st, 'Fetch scalar functions')
        results = (b'ABC', b'bcd', b'3', b'3', b'x', b'x', b'adc', b'7', b'ok', b'{fn UCASE(x)}')
        for idx, expected in enumerate(results, 1):
            out = C.create_string_buffer(48)
            api.ok(api.get(st, idx, 1, out, 48, C.byref(L())), 3, st, 'Read scalar')
            require(out.value == expected, f'Scalar {idx}: {out.value}')
    for code, mask in ((49, 1), (50, 0x301d48), (51, 4)):
        caps, width = C.c_uint(), S()
        api.ok(info(dbc, code, C.byref(caps), 4, C.byref(width)), 2, dbc, 'Scalar functions')
        require(width.value == 4 and caps.value & mask == mask, f'Scalar mask {code}: {caps.value:#x}')
    print('PASS scalar escapes, nesting and function masks, StepAPI', step)
    for code, expected in ((51, 7), (95, 0x17), (86, 3)):
        api.ok(info(dbc, code, C.byref(caps), 4, C.byref(width)), 2, dbc, 'System capabilities')
        require(width.value == 4 and caps.value == expected, f'Info {code}: {caps.value:#x}')
    for code, expected in ((16, b':memory:'), (47, b'')):
        raw = C.create_string_buffer(128)
        api.ok(info(dbc, code, raw, 128, C.byref(width)), 2, dbc, 'Connection identity')
        # The native ANSI harness and Windows wide driver use the same ASCII fixture.
        require(raw.raw[:width.value].replace(b'\0', b'') == expected, f'Identity {code}')
    for sql134 in ('CREATE TEMP TABLE scalar134(k INTEGER)',
                   'ALTER TABLE scalar134 ADD COLUMN label TEXT',
                   "INSERT INTO scalar134 VALUES(1,'ok'),(2,'other')",
                   'ALTER TABLE scalar134 DROP COLUMN label'):
        with api.handle(3, dbc) as st:
            api.exec(st, sql134)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn DATABASE()}, {fn USER()}, {fn IFNULL({fn USER()},'fallback')}, "
                   "{fn IFNULL(NULL,{fn DATABASE()})}, '{fn USER()}', a.k "
                   "FROM scalar134 a WHERE a.k = (SELECT min(k) FROM scalar134) "
                   "AND a.k IN (SELECT k FROM scalar134) "
                   "AND EXISTS (SELECT 1 FROM scalar134 b WHERE b.k > a.k)")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare system functions')
        api.ok(execute72(st), 3, st, 'Execute system functions')
        api.ok(api.fetch(st), 3, st, 'Fetch system functions')
        for idx, expected in enumerate((b':memory:', b'', b'', b':memory:', b'{fn USER()}', b'1'), 1):
            out, size = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(size)), 3, st, 'Read system function')
            require(size.value == len(expected) and out.value == expected, f'System scalar {idx}')
        require(api.fetch(st) == 100, 'Unexpected correlated result')
    with api.handle(3, dbc) as st:
        api.exec(st, 'DROP TABLE scalar134')
    print('PASS DATABASE USER IFNULL subqueries and ALTER TABLE, StepAPI', step)
    funcs134 = fn('SQLGetFunctions', P, U, P)
    legacy134, modern134 = (U * 100)(), (U * 250)()
    api.ok(funcs134(dbc, 0, legacy134), 2, dbc, 'ODBC 2 function array')
    api.ok(funcs134(dbc, 999, modern134), 2, dbc, 'ODBC 3 function bitmap')
    for number134, expected in ((57, 0), (71, 0), (45, 1)):
        flag134 = U(99)
        api.ok(funcs134(dbc, number134, C.byref(flag134)), 2, dbc, 'Direct DLL function')
        bit134 = (modern134[number134 >> 4] >> (number134 & 15)) & 1
        require(flag134.value == legacy134[number134] == bit134 == expected,
                f'Inconsistent DLL capability {number134}')
    print('PASS direct DLL function lists and DM boundary, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT hex({fn LEFT(char(1046,128512,90),?)}), "
                   "hex({fn RIGHT(char(1046,128512,90),2)}), {fn LENGTH('ab  ')}, "
                   "length('ab  '), {fn LENGTH(char(1046,128512,32))}, "
                   "{fn OCTET_LENGTH(char(1046,128512))}, {fn BIT_LENGTH(char(1046,128512))}, "
                   "{fn RIGHT('abc',0)}, {fn LEFT('abc',4294967296)}, "
                   "{fn LENGTH({fn RIGHT('abc  ',3)})}, {fn OCTET_LENGTH(X'410042')}, "
                   "{fn LEFT(NULL,2)}, {fn RIGHT('abc',NULL)}, {fn LENGTH(NULL)}")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare string functions')
        count, size = I(2), L(4)
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(count), 4, C.byref(size)), 3, st, 'Bind count')
        api.ok(execute72(st), 3, st, 'Execute string functions')
        api.ok(api.fetch(st), 3, st, 'Fetch string functions')
        results = (b'D096F09F9880', b'F09F98805A', b'2', b'4', b'2', b'6', b'48',
                   b'', b'abc', b'1', b'3', None, None, None)
        for idx, expected in enumerate(results, 1):
            out, size = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(size)), 3, st, 'Read string function')
            actual = None if size.value == -1 else out.value
            require(actual == expected, f'String function {idx}: {actual} vs {expected}')
    api.ok(info(dbc, 50, C.byref(caps), 4, C.byref(width)), 2, dbc, 'String mask')
    require(caps.value & 0x480214 == 0x480214, f'String mask {caps.value:#x}')
    print('PASS ODBC string slices and lengths, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn LOCATE('Z',char(1046,128512,90))}, {fn LOCATE('ab','ababc',?)}, "
                   "{fn LOCATE('x','abc')}, {fn LOCATE('a','a',4294967296)}, "
                   "{fn INSERT('abcdef',2,3,'X')}, hex({fn INSERT(char(1046,128512,90),2,1,'!')}), "
                   "{fn INSERT('abc',4,0,'d')}, {fn INSERT('abc',2,4294967296,'')}, "
                   "{fn CONCAT({fn LEFT('abc',2)}, {fn RIGHT('xyz',2)})}, "
                   "hex({fn CONCAT(char(65,0),char(66))}), {fn CONCAT('', '')}, "
                   "{fn LOCATE('a','abc',NULL)}, {fn INSERT('abc',1,1,NULL)}, {fn CONCAT(NULL,'x')}")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare string operations')
        start, size = I(2), L(4)
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(start), 4, C.byref(size)), 3, st, 'Bind start')
        api.ok(execute72(st), 3, st, 'Execute string operations')
        api.ok(api.fetch(st), 3, st, 'Fetch string operations')
        results = (b'3', b'3', b'0', b'0', b'aXef', b'D096215A', b'abcd', b'a',
                   b'abyz', b'410042', b'', None, None, None)
        for idx, expected in enumerate(results, 1):
            out, size = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(size)), 3, st, 'Read string operation')
            actual = None if size.value == -1 else out.value
            require(actual == expected, f'String operation {idx}: {actual} vs {expected}')
    api.ok(info(dbc, 50, C.byref(caps), 4, C.byref(width)), 2, dbc, 'String operations mask')
    require(caps.value & 0x10023 == 0x10023, f'String operations mask {caps.value:#x}')
    print('PASS ODBC locate, insert and concat, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn ASCII('ABC')}, {fn ASCII('')}, {fn ASCII(char(1046))}, "
                   "{fn ASCII(char(128512))}, {fn ASCII({fn CHAR(0)})}, "
                   "hex({fn CHAR(255)}), {fn CHAR(-1)}, {fn CHAR(256)}, {fn CHAR(NULL)}, "
                   "{fn POSITION(? IN char(1046,128512,90))}, {fn POSITION('x' IN 'abc')}, "
                   "{fn POSITION(' IN ' IN 'a IN b')}, {fn POSITION(NULL IN 'x')}, "
                   "{fn POSITION({fn CHAR(0)} IN char(65,0,66))}, "
                   "{fn POSITION((CASE WHEN 1 IN (1,2) THEN 'b' END) IN 'abc')}, "
                   "{fn SOUNDEX('Ashcraft')}, {fn SOUNDEX('Pfister')}, {fn SOUNDEX('Tymczak')}, "
                   "{fn SOUNDEX('123')}, {fn SOUNDEX(NULL)}, {fn DIFFERENCE('Robert','rupert')}, "
                   "{fn DIFFERENCE('Robert','Rubin')}, {fn DIFFERENCE('Robert',NULL)}, "
                   "{fn ASCII(NULL)}, {fn ASCII({fn CHAR(255)})}, hex(char(1046))")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare string functions')
        needle, size = C.create_string_buffer(b'Z'), L(1)
        api.ok(api.param(st, 1, 1, 1, 12, 1, 0, needle, 2, C.byref(size)), 3, st, 'Bind POSITION')
        api.ok(execute72(st), 3, st, 'Execute string functions')
        api.ok(api.fetch(st), 3, st, 'Fetch string functions')
        results = (b'65', None, b'1046', b'128512', b'0', b'C3BF', None, None, None,
                   b'3', b'0', b'2', None, b'2', b'2', b'A261', b'P236', b'T522',
                   b'?000', None, b'4', b'2', None, None, b'255', b'D096')
        for idx, expected in enumerate(results, 1):
            out, size = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(size)), 3, st, 'Read string scalar')
            actual = None if size.value == -1 else out.value
            require(actual == expected, f'String scalar {idx}: {actual} vs {expected}')
    require(caps.value & 0xffffff == 0xffffff, f'String flags {caps.value:#x}')
    print('PASS ASCII CHAR POSITION SOUNDEX DIFFERENCE and 24 string flags, StepAPI', step)
    conversions = [
        ("?", "INTEGER", b'42'), ("'-128'", "TINYINT", b'-128'),
        ("32767", "SMALLINT", b'32767'), ("-123.9", "INTEGER", b'-123'),
        ("'9223372036854775807'", "BIGINT", b'9223372036854775807'),
        ("'-9223372036854775808'", "BIGINT", b'-9223372036854775808'),
        ("'1'", "BIT", b'1'), ("'3.25'", "NUMERIC", b'3.25'),
        ("'-2.5'", "DECIMAL", b'-2.5'), ("'2.25'", "FLOAT", b'2.25'),
        ("'1.5'", "REAL", b'1.5'), ("'1.25e1'", "DOUBLE", b'12.5'),
        ("{ts '2024-02-29 12:34:56'}", "DATE", b'2024-02-29'),
        ("{ts '2024-02-29 12:34:56'}", "TIME", b'12:34:56'),
        ("{d '2024-02-29'}", "TIMESTAMP", b'2024-02-29 00:00:00'),
        ("'2024-12-31T23:30:00.123456789-02:00'", "TYPE_TIMESTAMP", b'2025-01-01 01:30:00.123456789'),
        ("'2024-12-31T23:30:00-02:00'", "TYPE_DATE", b'2025-01-01'),
        ("{t '12:34:56'}", "TYPE_TIME", b'12:34:56'),
        ("{fn CONVERT('0042',SQL_INTEGER)}", "VARCHAR", b'42'),
        ("NULL", "INTEGER", None), ("NULL", "BINARY", None)]
    guid = 'f0112233-4455-6677-8899-aabbccddeeff'
    conversions.extend([(f"'{guid.upper()}'", "GUID", guid.encode()),
                        (f"{{fn CONVERT('{guid}',SQL_GUID)}}", "WVARCHAR", guid.encode())])
    expressions = [('{fn CONVERT(' + source + ', SQL_' + target + ')}', expected)
                   for source, target, expected in conversions]
    for target in ('CHAR', 'VARCHAR', 'LONGVARCHAR', 'WCHAR', 'WVARCHAR', 'WLONGVARCHAR'):
        expressions.append(("hex({fn CONVERT(char(1046,0,90),SQL_" + target + ")})", b'D096005A'))
    for target in ('BINARY', 'VARBINARY', 'LONGVARBINARY'):
        expressions.append(("hex({fn CONVERT(X'00FF',SQL_" + target + ")})", b'00FF'))
    expressions.extend([("typeof({fn CONVERT('',SQL_BINARY)})", b'blob'),
                        ("hex({fn CONVERT(char(1046),SQL_VARBINARY)})", b'D096'),
                        ("CAST('bad' AS INTEGER)", b'0')])
    with api.handle(3, dbc) as st:
        command = 'SELECT ' + ', '.join(expr for expr, _ in expressions)
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare CONVERT')
        number133, size = C.create_string_buffer(b'42'), L(2)
        api.ok(api.param(st, 1, 1, 1, 12, 2, 0, number133, 3, C.byref(size)), 3, st, 'Bind CONVERT')
        api.ok(execute72(st), 3, st, 'Execute CONVERT')
        api.ok(api.fetch(st), 3, st, 'Fetch CONVERT')
        for idx, (expr, expected) in enumerate(expressions, 1):
            out, size = C.create_string_buffer(64), L()
            api.ok(api.get(st, idx, 1, out, 64, C.byref(size)), 3, st, 'Read CONVERT')
            actual = None if size.value == -1 else out.value
            require(actual == expected, f'{expr}: {actual} vs {expected}')
    cvt_guid = 0x01000000
    for codes, expected in [((48,), 1), ((54, 69, 71), 0x40c00),
                            ((56, 62, 70, 122, 125, 126), 0xe7ffff | cvt_guid),
                            ((173,), 0xe00301 | cvt_guid),
                            ((53, 55, 58, 59, 60, 61, 63, 64, 65, 68), 0xe073ff),
                            ((57,), 0xe28301), ((66,), 0xe30301), ((67,), 0xe38301)]:
        for code in codes:
            api.ok(info(dbc, code, C.byref(caps), 4, C.byref(width)), 2, dbc, 'CONVERT mask')
            require(caps.value == expected, f'CONVERT info {code}: {caps.value:#x} vs {expected:#x}')
    print('PASS ODBC CONVERT and 23 source masks including GUID, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn REPEAT('ab',?)}, hex({fn SPACE(3)}), "
                   "hex({fn REPEAT(char(1046,128512),2)}), hex({fn REPEAT(char(65,0),3)}), "
                   "{fn REPEAT('',4294967296)}, {fn REPEAT('x',0)}, {fn SPACE(0)}, "
                   "{fn CONCAT('x',{fn SPACE(2)})}, {fn REPEAT(NULL,2)}, "
                   "{fn REPEAT('abc',NULL)}, {fn SPACE(NULL)}, length({fn REPEAT('abc',1001)})")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare repetition')
        count, size = I(3), L(4)
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(count), 4, C.byref(size)), 3, st, 'Repeat count')
        api.ok(execute72(st), 3, st, 'Execute repetition')
        api.ok(api.fetch(st), 3, st, 'Fetch repetition')
        results = (b'ababab', b'202020', b'D096F09F9880' * 2, b'4100' * 3, b'', b'', b'',
                   b'x  ', None, None, None, b'3003')
        for idx, expected in enumerate(results, 1):
            out, length = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(length)), 3, st, 'Read repetition')
            actual = None if length.value == -1 else out.value
            require(actual == expected, f'Repetition {idx}: {actual} vs {expected}')
    for expr in ("REPEAT('abc',9223372036854775807)", "SPACE(4294967296)", "SPACE(-1)", "REPEAT('a',-1)",
                 "CURRENT_TIMESTAMP(10)", "CURRENT_TIME(-1)", "CURRENT_TIME(1.5)", "CURRENT_TIME('bad')",
                 "TIMESTAMPADD(SQL_TSI_DAY,1,'9999-12-31')",
                 "TIMESTAMPADD(SQL_TSI_WEEK,9223372036854775807,'2024-01-01')",
                 "TIMESTAMPDIFF(SQL_TSI_FRAC_SECOND,'1500-01-01','2024-01-01')",
                 "CONVERT('12abc',SQL_INTEGER)", "CONVERT(128,SQL_TINYINT)",
                 "CONVERT(2,SQL_BIT)", "CONVERT(2147483648,SQL_INTEGER)",
                 "CONVERT('-9223372036854775809',SQL_BIGINT)",
                 "CONVERT('9223372036854775808',SQL_BIGINT)", "CONVERT('2023-02-29',SQL_DATE)",
                 "CONVERT('1e50',SQL_REAL)", "CONVERT(X'00FF',SQL_INTEGER)"):
        with api.handle(3, dbc) as st:
            command = 'SELECT {fn ' + expr + '}'
            api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare invalid scalar')
            rc = execute72(st)
            if rc in (0, 1):
                rc = api.fetch(st)
            require(rc == -1 and api.diagnostics(3, st), f'Expected rejection of {expr}, got {rc}')
    api.ok(info(dbc, 50, C.byref(caps), 4, C.byref(width)), 2, dbc, 'Repetition mask')
    require(caps.value & 0x40080 == 0x40080, f'Repetition mask {caps.value:#x}')
    print('PASS ODBC repeat, space and size limits, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn LOG({fn EXP(?)})}, {fn LOG10(100)}, log(100), "
                   "{fn ABS(-9)}, {fn ACOS(1)}, {fn ASIN(0)}, {fn ATAN(0)}, "
                   "{fn CEILING(-1.25)}, {fn COS(0)}, {fn FLOOR(-1.25)}, "
                   "{fn SIGN(-0.5)}, {fn SIN(0)}, {fn SQRT(81)}, {fn TAN(0)}, "
                   "{fn PI()}, {fn DEGREES({fn PI()})}, {fn POWER(2,10)}, "
                   "{fn RADIANS(180)}, {fn SQRT(-1)}, {fn LOG(0)}, {fn POWER(NULL,2)}")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare math escapes')
        arg, size = I(2), L(4)
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(arg), 4, C.byref(size)), 3, st, 'Math argument')
        api.ok(execute72(st), 3, st, 'Execute math escapes')
        api.ok(api.fetch(st), 3, st, 'Fetch math functions')
        pi = 3.141592653589793
        results = (2, 2, 2, 9, 0, 0, 0, -1, 1, -2, -1, 0, 9, 0, pi, 180, 1024, pi, None, None, None)
        for idx, expected in enumerate(results, 1):
            out, length = C.c_double(), L()
            api.ok(api.get(st, idx, 8, C.byref(out), 8, C.byref(length)), 3, st, 'Read math function')
            if expected is None:
                require(length.value == -1, f'Math NULL {idx}: {length.value}')
            else:
                require(length.value == 8 and abs(out.value - expected) < 1e-10,
                        f'Math function {idx}: {out.value} vs {expected}')
    api.ok(info(dbc, 49, C.byref(caps), 4, C.byref(width)), 2, dbc, 'Numeric mask')
    require(caps.value & 0x3df76f == 0x3df76f, f'Numeric mask {caps.value:#x}')
    print('PASS ODBC math functions and numeric mask, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn MOD(9007199254740993,2)}, {fn MOD(-17,5)}, "
                   "{fn MOD(-9223372036854775808,-1)}, {fn MOD(7,0)}, "
                   "{fn ATAN2(?,?)}, {fn ATAN2(-1,1)}, {fn ATAN2(1,-1)}, "
                   "atan2(1,0), {fn COT({fn RADIANS(45)})}, {fn COT(0)}, "
                   "{fn COT(NULL)}, {fn ATAN2(NULL,1)}, {fn MOD(1,NULL)}")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare numeric operations')
        coords, size = [I(0), I(1)], L(4)
        for idx, coord in enumerate(coords, 1):
            api.ok(api.param(st, idx, 1, 4, 4, 10, 0, C.byref(coord), 4, C.byref(size)),
                   3, st, 'Bind coordinate')
        api.ok(execute72(st), 3, st, 'Execute numeric operations')
        api.ok(api.fetch(st), 3, st, 'Fetch numeric operations')
        results = (1, -2, 0, None, pi/2, 3*pi/4, -pi/4, pi/2, 1, None, None, None, None)
        for idx, expected in enumerate(results, 1):
            out, length = C.c_double(), L()
            api.ok(api.get(st, idx, 8, C.byref(out), 8, C.byref(length)), 3, st, 'Read numeric operation')
            if expected is None:
                require(length.value == -1, f'Expected NULL at {idx}')
            else:
                require(length.value == 8 and abs(out.value - expected) < 1e-10,
                        f'Numeric operation {idx}: {out.value} vs {expected}')
    api.ok(info(dbc, 49, C.byref(caps), 4, C.byref(width)), 2, dbc, 'Additional numeric mask')
    require(caps.value & 0x890 == 0x890, f'Additional numeric mask {caps.value:#x}')
    print('PASS ODBC MOD, ATAN2 and COT, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn ROUND(125,?)}, {fn ROUND(-125,-1)}, {fn TRUNCATE(-129,-1)}, "
                   "{fn ROUND(1.005,2)}, {fn TRUNCATE(-1.239,2)}, {fn TRUNCATE(1.15,2)}, "
                   "{fn ROUND(9.95,1)}, {fn TRUNCATE(1.23e-6,7)}, {fn ROUND(99,-2147483648)}, "
                   "{fn ROUND(NULL,1)}, {fn TRUNCATE(3,NULL)}, {fn RAND(NULL)}, "
                   "{fn RAND(42)}={fn RAND(42)}, {fn RAND(42)}<>{fn RAND(43)}, "
                   "{fn RAND()} BETWEEN 0 AND 1, {fn RAND()}<>{fn RAND()}, round(125,-1), "
                   "CAST({fn ROUND(9007199254740993,0)} AS TEXT), "
                   "CAST({fn TRUNCATE(-9223372036854775808,-1)} AS TEXT)")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare rounding and random')
        places, size = I(-1), L(4)
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(places), 4, C.byref(size)), 3, st, 'Bind scale')
        api.ok(execute72(st), 3, st, 'Execute rounding and random')
        api.ok(api.fetch(st), 3, st, 'Fetch rounding and random')
        results = (130, -130, -120, 1.01, -1.23, 1.15, 10, 1.2e-6, 0, None, None, None,
                   1, 1, 1, 1, 125, 9007199254740993, -9223372036854775800)
        for idx, expected in enumerate(results, 1):
            out, length = C.create_string_buffer(64), L()
            api.ok(api.get(st, idx, 1, out, 64, C.byref(length)), 3, st, 'Read rounding and random')
            actual = None if length.value == -1 else (int(out.value) if idx >= 18 else float(out.value))
            require(actual == expected, f'Numeric {idx}: {actual} vs {expected}')
    api.ok(info(dbc, 49, C.byref(caps), 4, C.byref(width)), 2, dbc, 'All numeric functions')
    require(caps.value & 0xffffff == 0xffffff, f'Numeric functions {caps.value:#x}')
    print('PASS ROUND, TRUNCATE, RAND and 24 numeric flags, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn YEAR(?)}, {fn MONTH({d '2024-02-29'})}, "
                   "{fn DAYOFMONTH('20240229')}, {fn DAYOFYEAR('2024-02-29')}, "
                   "{fn DAYOFWEEK('2024-03-03')}, {fn DAYNAME('2024-02-29')}, "
                   "{fn MONTHNAME('2024-02-29')}, {fn QUARTER('2024-10-01')}, "
                   "{fn WEEK('2021-01-01')}, {fn WEEK('2024-12-30')}, "
                   "{fn HOUR({t '12:34:56'})}, {fn MINUTE('12:34:56')}, "
                   "{fn SECOND('12:34:56.789')}, {fn YEAR('2024-12-31T23:30:00-02:00')}, "
                   "{fn HOUR('2024-03-01T00:15:12+05:30')}, {fn DAYOFMONTH(NULL)}, "
                   "{fn MONTH('2023-02-29')}, {fn HOUR('25:00:00')}, "
                   "{fn DAYOFYEAR('2000-12-31')}, {fn WEEK('2021-01-04')}")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare date functions')
        arg, size = C.create_string_buffer(b'2024-02-29'), L(10)
        api.ok(api.param(st, 1, 1, 1, 12, 10, 0, arg, 11, C.byref(size)), 3, st, 'Bind date')
        api.ok(execute72(st), 3, st, 'Execute date functions')
        api.ok(api.fetch(st), 3, st, 'Fetch date functions')
        results = (b'2024', b'2', b'29', b'60', b'1', b'Thursday', b'February', b'4',
                   b'53', b'1', b'12', b'34', b'56', b'2025', b'18', None, None, None, b'366', b'1')
        for idx, expected in enumerate(results, 1):
            out, length = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(length)), 3, st, 'Read date function')
            actual = None if length.value == -1 else out.value
            require(actual == expected, f'Date function {idx}: {actual} vs {expected}')
    api.ok(info(dbc, 52, C.byref(caps), 4, C.byref(width)), 2, dbc, 'Date function mask')
    require(caps.value & 0x19dfc == 0x19dfc, f'Date mask {caps.value:#x}')
    print('PASS ODBC calendar and clock functions, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn EXTRACT(YEAR FROM ?)}, {fn extract(month from {d '2024-02-29'})}, "
                   "{fn EXTRACT(DAY FROM '2024-12-31T23:30:00-02:00')}, "
                   "{fn EXTRACT(HOUR FROM {t '12:34:56'})}, {fn EXTRACT(MINUTE FROM '12:34:56')}, "
                   "{fn EXTRACT(SECOND FROM {ts '2024-02-29 12:34:56.123456789'})}, "
                   "{fn EXTRACT(SECOND FROM '01:02:03.5')}, {fn EXTRACT(SECOND FROM NULL)}, "
                   "{fn EXTRACT(SECOND FROM '2024-03-01T00:15:12.25+05:30')}, "
                   "{fn EXTRACT(DAY FROM {fn CONCAT('2024-02-', '29')})}")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare EXTRACT')
        api.ok(api.param(st, 1, 1, 1, 12, 10, 0, arg, 11, C.byref(size)), 3, st, 'Bind EXTRACT')
        api.ok(execute72(st), 3, st, 'Execute EXTRACT')
        api.ok(api.fetch(st), 3, st, 'Fetch EXTRACT')
        for idx, expected in enumerate((2024, 2, 1, 12, 34, 56.123456789, 3.5, None, 12.25, 29), 1):
            value, length = C.c_double(), L()
            api.ok(api.get(st, idx, 8, C.byref(value), 8, C.byref(length)), 3, st, 'Read EXTRACT')
            actual = None if length.value == -1 else value.value
            require(actual == expected, f'EXTRACT {idx}: {actual} vs {expected}')
    require(caps.value & 0x100000, f'Missing EXTRACT flag {caps.value:#x}')
    print('PASS EXTRACT fields and fractional seconds, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = ("SELECT {fn NOW()}, {fn CURDATE()}, {fn CURTIME()}, {fn CURRENT_DATE()}, "
                   "{fn CURRENT_TIME}, {fn CURRENT_TIMESTAMP}, {fn CURRENT_TIME(3)}, "
                   "{fn CURRENT_TIMESTAMP(9)}, {fn CURRENT_TIME(0)}, {fn CURRENT_TIMESTAMP()}, "
                   "{fn CURRENT_TIME()}, {fn YEAR({fn NOW()})}, CURRENT_TIMESTAMP, "
                   "{fn CURRENT_TIME(NULL)}, '{fn NOW()}'")
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare local clocks')
        before = datetime.now()
        api.ok(execute72(st), 3, st, 'Execute local clocks')
        api.ok(api.fetch(st), 3, st, 'Fetch local clocks')
        after = datetime.now()
        formats = ('stamp', 'date', 'time', 'date', 'time', 'stamp', 'time3',
                   'stamp9', 'time', 'stamp', 'time', 'year', 'utc', 'null', 'literal')
        for idx, fmt in enumerate(formats, 1):
            out, length = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(length)), 3, st, 'Read local clock')
            if fmt == 'null':
                require(length.value == -1, 'NULL precision')
                continue
            value = out.value.decode('ascii')
            if fmt == 'literal':
                require(value == '{fn NOW()}', 'Quoted escape changed')
                continue
            if fmt[-1].isdigit():
                value, dot, fraction = value.partition('.')
                require(dot and fraction.isdigit() and len(fraction) == int(fmt[-1]),
                        f'Clock precision {idx}: {out.value}')
                fmt = fmt[:-1]
            pattern = {'date': '%Y-%m-%d', 'time': '%H:%M:%S', 'year': '%Y'}.get(
                fmt, '%Y-%m-%d %H:%M:%S')
            candidates = (datetime.fromtimestamp(ts, timezone.utc) if fmt == 'utc'
                          else datetime.fromtimestamp(ts)
                          for ts in range(int(before.timestamp()) - 1, int(after.timestamp()) + 2))
            require(any(value == t.strftime(pattern) for t in candidates), f'Clock {idx}: {value}')
    require(caps.value & 0xe0203 == 0xe0203, f'Missing clock flags {caps.value:#x}')
    print('PASS six ODBC local clocks and native UTC, StepAPI', step)
    origin = "'2024-01-31 12:00:00'"
    cases = []
    for unit, result in (
            ('FRAC_SECOND', '2024-01-31 12:00:00.000000001'),
            ('SECOND', '2024-01-31 12:00:01'), ('MINUTE', '2024-01-31 12:01:00'),
            ('HOUR', '2024-01-31 13:00:00'), ('DAY', '2024-02-01 12:00:00'),
            ('WEEK', '2024-02-07 12:00:00'), ('MONTH', '2024-02-29 12:00:00'),
            ('QUARTER', '2024-04-30 12:00:00'), ('YEAR', '2025-01-31 12:00:00')):
        add = '{fn TIMESTAMPADD(SQL_TSI_' + unit + ',1,' + origin + ')}'
        diff = '{fn TIMESTAMPDIFF(SQL_TSI_' + unit + ','
        cases.extend([(add, result), (diff + origin + ',' + add + ')}', '1'),
                      (diff + add + ',' + origin + ')}', '-1')])
    cases.extend([
        ("{fn TIMESTAMPADD(SQL_TSI_SECOND,315537897599,'0001-01-01')}", '9999-12-31 23:59:59'),
        ("{fn TIMESTAMPDIFF(SQL_TSI_DAY,'0001-01-01','9999-12-31')}", '3652058'),
        ("{fn TIMESTAMPADD(SQL_TSI_MONTH,1,'1900-01-31')}", '1900-02-28 00:00:00'),
        ("{fn TIMESTAMPADD(SQL_TSI_YEAR,-1,{d '2024-02-29'})}", '2023-02-28 00:00:00'),
        ("{fn TIMESTAMPADD(SQL_TSI_FRAC_SECOND,-1,'2000-03-01 00:00:00')}", '2000-02-29 23:59:59.999999999'),
        ("{fn TIMESTAMPADD(SQL_TSI_SECOND,1,'2024-12-31T23:59:59-02:00')}", '2025-01-01 02:00:00'),
        ("{fn TIMESTAMPDIFF(SQL_TSI_MONTH,'2024-01-31 12:00:00','2024-02-29 11:59:59')}", '0'),
        ("{fn TIMESTAMPDIFF(SQL_TSI_SECOND,'2024-01-01 00:00:01','2024-01-01 00:00:00.1')}", '0'),
        ("{fn TIMESTAMPADD(SQL_TSI_DAY,NULL,'2024-02-29')}", None),
        ("{fn TIMESTAMPDIFF(SQL_TSI_DAY,NULL,'2024-02-29')}", None)])
    for ns_bound in ('9223372036854775807', '-9223372036854775808'):
        add = '{fn TIMESTAMPADD(SQL_TSI_FRAC_SECOND,' + ns_bound + ',' + origin + ')}'
        cases.append(('{fn TIMESTAMPDIFF(SQL_TSI_FRAC_SECOND,' + origin + ',' + add + ')}', ns_bound))
    with api.handle(3, dbc) as st:
        command = 'SELECT ' + ', '.join(expr for expr, _ in cases)
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare interval arithmetic')
        api.ok(execute72(st), 3, st, 'Execute interval arithmetic')
        api.ok(api.fetch(st), 3, st, 'Fetch interval arithmetic')
        for idx, (expr, expected) in enumerate(cases, 1):
            out, length = C.create_string_buffer(48), L()
            api.ok(api.get(st, idx, 1, out, 48, C.byref(length)), 3, st, 'Read interval')
            actual = None if length.value == -1 else out.value.decode('ascii')
            require(actual == expected, f'{expr}: {actual} vs {expected}')
    require(caps.value & 0x1fffff == 0x1fffff, f'Date functions {caps.value:#x}')
    for code in (109, 110):
        api.ok(info(dbc, code, C.byref(caps), 4, C.byref(width)), 2, dbc, 'Interval mask')
        require(caps.value == 0x1ff, f'Interval mask {code}: {caps.value:#x}')
    print('PASS TIMESTAMPADD and TIMESTAMPDIFF all nine intervals, StepAPI', step)
    with api.handle(3, dbc) as st:
        command = 'INSERT INTO diag72 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare diagnostic sets')
        values, lengths = (I * 3)(70, 20, 80), (L * 3)(4, 4, 4)
        processed, statuses = UL(), (U * 3)()
        for attr, arg in ((SIZE, 3), (STATUS, statuses), (PROCESSED, C.byref(processed))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Diagnostic set attribute')
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, values, 4, lengths), 3, st, 'Diagnostic sets')
        require(execute72(st) == -1 and processed.value == 2 and list(statuses) == [0, 5, 7],
                'Failed set and unused tail')
        require(any(d[0] == '23000' for d in api.diagnostics(3, st)), 'Parameter constraint state')
        location(st, 2, -2)
        values[:] = [91, 92, 93]
        require(execute72(st) == 0 and list(statuses) == [0, 0, 0], 'Reuse parameter sets')
        require(field(3, st, 1, -1248, C.byref(L()), 0, None) == 100, 'Stale set location')
    print('PASS parameter set diagnostic locations, StepAPI', step)
    direct73 = fn('SQLExecDirectW', P, P, I)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE states73(id INTEGER PRIMARY KEY, v INTEGER NOT NULL CHECK(v>0))')
        api.exec(st, 'INSERT INTO states73 VALUES(1,1)')

        def reject_write(command, state, code):
            rc = direct73(st, textbuf(command, 'W'), -3)
            diag = api.diagnostics(3, st)
            require(rc == -1 and any(d[0] == state for d in diag),
                    f'Expected {state} for {command}, got {rc} {diag}')
            native = I()
            require(field(3, st, 1, 5, C.byref(native), 0, None) == 0 and
                    native.value & 255 == code, f'Wrong SQLite code {native.value}')

        reject_write('INSERT INTO states73 VALUES(1,2)', '23000', 19)
        reject_write('INSERT INTO states73 VALUES(2,NULL)', '23000', 19)
        reject_write('UPDATE states73 SET v=0', '23000', 19)
        api.exec(st, 'PRAGMA query_only=ON')
        try:
            reject_write('DELETE FROM states73', '25006', 8)
        finally:
            api.exec(st, 'PRAGMA query_only=OFF')
        api.exec(st, 'INSERT INTO states73 VALUES(2,2)')
        require(field(3, st, 1, 5, C.byref(I()), 0, None) == 100, 'Stale write diagnostic')
    print('PASS constraint and read-only SQLSTATE, StepAPI', step)
    request74 = fn('SQLParamData', P, P)
    send74 = fn('SQLPutData', P, P, L)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE params74(id INTEGER, v BLOB)')
        command = 'INSERT INTO params74 VALUES(?,?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare input locations')
        ids, lengths = (I * 3)(11, 22, 33), (L * 3)(4, 4, 4)
        mask, status, count = (U * 3)(1, 0, 0), (U * 3)(), UL()
        marks, lens = (I * 3)(), (L * 3)(0, -7, 0)
        for attr, arg in ((SIZE, 3), (STATUS, status), (OPERATION, mask), (PROCESSED, C.byref(count))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Input location attribute')
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, ids, 4, lengths), 3, st, 'First parameter')
        api.ok(api.param(st, 2, 1, -2, -4, 100, 0, marks, 4, lens), 3, st, 'Second parameter')
        def input_error(rc, state, column):
            require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                    f'Expected {state}, got {rc}')
            location(st, 2, column)
            require(count.value == 2 and list(status) == [7, 5, 7], 'Parameter failure status')
        input_error(execute72(st), 'HY009', 2)
        lengths[1], lens[1] = -7, -103
        input_error(execute72(st), 'HY009', 1)
        lengths[1] = 4
        token, data = P(), C.create_string_buffer(b'abcd')
        for size, state in ((4, '22001'), (2, '22026'), (3, None)):
            require(execute72(st) == 99 and request74(st, C.byref(token)) == 99,
                    'Request second parameter')
            rc = send74(st, data, size)
            if size <= 3:
                api.ok(rc, 3, st, 'Send second parameter')
                rc = request74(st, C.byref(token))
            if state:
                input_error(rc, state, 2)
            else:
                require(rc == 0 and count.value == 3 and list(status) == [7, 0, 0],
                        'Reuse after input failure')
                require(field(3, st, 1, -1247, C.byref(I()), 0, None) == 100, 'Stale input error')
        api.ok(put(st, SIZE, 1, 0), 3, st, 'Single input set')
        mask[0], lens[0] = 0, -103
        require(execute72(st) == 99 and request74(st, C.byref(token)) == 99, 'Single request')
        api.ok(send74(st, data, 1), 3, st, 'Single byte')
        require(send74(st, None, -1) == -1 and any(d[0] == 'HY020' for d in api.diagnostics(3, st)),
                'NULL after a partial value')
        location(st, 1, 2)
    print('PASS parameter input locations and recovery, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE seq75(a INTEGER,b BLOB)')
        command = 'INSERT INTO seq75 VALUES(?,?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare token sequence')
        first75, second75, ind75 = I(42), I(), L(-2)
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(first75), 4, C.byref(ind75)),
               3, st, 'Deferred integer')
        api.ok(api.param(st, 2, 1, -2, -4, 100, 0, C.byref(second75), 0, C.byref(ind75)),
               3, st, 'Deferred binary')
        def token75(marker):
            require(request74(st, C.byref(token)) == 99 and token.value == C.addressof(marker),
                    'Wrong active parameter')
        def reject75(rc, state, col):
            require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                    f'Expected {state} on parameter {col}, got {rc}')
            if col:
                location(st, 1, col)
        for mode in ('repeat', 'after null', 'empty then null', 'valid'):
            require(execute72(st) == 99, 'Begin token sequence')
            if mode == 'valid':
                reject75(send74(st, data, 1), 'HY010', 0)
            token75(first75)
            if mode == 'valid':
                reject75(request74(st, C.byref(token)), 'HY010', 0)
            api.ok(send74(st, C.byref(first75), 4), 3, st, 'Send integer')
            if mode == 'repeat':
                reject75(send74(st, C.byref(first75), 4), 'HY019', 1)
                continue
            token75(second75)
            if mode == 'after null':
                api.ok(send74(st, None, -1), 3, st, 'Send NULL')
                reject75(send74(st, data, 1), 'HY020', 2)
            elif mode == 'empty then null':
                api.ok(send74(st, data, 0), 3, st, 'Send empty chunk')
                reject75(send74(st, None, -1), 'HY020', 2)
            else:
                api.ok(send74(st, data, 2), 3, st, 'First binary chunk')
                api.ok(send74(st, C.byref(data, 2), 2), 3, st, 'Second binary chunk')
                api.ok(request74(st, C.byref(token)), 3, st, 'Finish token sequence')
                reject75(request74(st, C.byref(token)), 'HY010', 0)
        api.exec(st, "SELECT count(*),max(a),max(hex(b)) FROM seq75")
        api.ok(api.fetch(st), 3, st, 'Verify submitted data')
        for col, expected in enumerate((b'1', b'42', b'61626364'), 1):
            out = C.create_string_buffer(32)
            api.ok(api.get(st, col, 1, out, 32, C.byref(L())), 3, st, 'Read submitted value')
            require(out.value == expected, 'Incorrect deferred value')
    print('PASS deferred token sequence and reuse, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE fixed76(v INTEGER)')
        command = 'INSERT INTO fixed76 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare fixed input')
        marker76, ind76, value76 = I(), L(-2), I(76)
        for ctype in (4, 99):  # SQL_C_LONG and SQL_C_DEFAULT
            api.ok(api.param(st, 1, 1, ctype, 4, 10, 0, C.byref(marker76), 4, C.byref(ind76)),
                   3, st, 'Deferred integer binding')
            for ptr, length, expected in ((C.byref(value76), -7, 'HY090'),
                                          (None, 4, 'HY009'), (None, 0, 'HY009'),
                                          (None, -1, None), (C.byref(value76), 0, None)):
                require(execute72(st) == 99 and request74(st, C.byref(token)) == 99 and
                        token.value == C.addressof(marker76), 'Fixed input token')
                rc = send74(st, ptr, length)
                if expected:
                    require(rc == -1 and any(d[0] == expected for d in api.diagnostics(3, st)),
                            f'Expected {expected} for fixed input, got {rc}')
                    location(st, 1, 1)
                else:
                    api.ok(rc, 3, st, 'Send fixed value')
                    api.ok(request74(st, C.byref(token)), 3, st, 'Finish fixed value')
        api.exec(st, 'SELECT count(*), count(v), sum(v) FROM fixed76')
        api.ok(api.fetch(st), 3, st, 'Read fixed input totals')
        for col, expected in enumerate((4, 2, 152), 1):
            actual = I()
            api.ok(api.get(st, col, 4, C.byref(actual), 4, C.byref(L())), 3, st, 'Fixed total')
            require(actual.value == expected, 'Fixed input or NULL was not preserved')
    print('PASS fixed input validation and reuse, StepAPI', step)
    class Stamp77(C.Structure):
        _fields_ = [('year', S), ('month', U), ('day', U), ('hour', U),
                    ('minute', U), ('second', U), ('fraction', C.c_uint32)]

    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE dates77(v TEXT)')
        command = 'INSERT INTO dates77 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare calendar values')
        stamp, length = Stamp77(), L()
        for typ, width, good, bad in (
                (91, 6, (2000, 2, 29), [(10000, 1, 1), (-1, 1, 1), (1900, 2, 29), (2025, 4, 31), (2026, 0, 1), (2026, 1, 0)]),
                (92, 6, (23, 59, 59), [(24, 0, 0), (1, 60, 0), (1, 0, 60)]),
                (93, 16, (2024, 2, 29, 23, 59, 59, 999000000),
                 [(2023, 2, 29), (2024, 1, 1, 24), (2024, 1, 1, 1, 2, 3, 1000000000)])):
            for deferred in (False, True):
                length.value = -2 if deferred else width
                api.ok(api.param(st, 1, 1, typ, typ, 23, 3, C.byref(stamp), width, C.byref(length)),
                       3, st, 'Bind temporal input')
                for parts in bad + [good]:
                    value = Stamp77(*parts)
                    C.memmove(C.byref(stamp), C.byref(value), 16)
                    rc = execute72(st)
                    if deferred:
                        require(rc == 99 and request74(st, C.byref(token)) == 99, 'Temporal token')
                        api.ok(send74(st, C.byref(stamp), width), 3, st, 'Send temporal input')
                        rc = request74(st, C.byref(token))
                    if parts == good:
                        api.ok(rc, 3, st, 'Valid calendar value')
                    else:
                        state = '22007' if typ == 93 else '22008'
                        require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                                f'Expected {state} for {parts}, got {rc}')
                        location(st, 1, 1)
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT v FROM dates77 ORDER BY rowid')
        for expected in (b'2000-02-29', b'23:59:59', b'2024-02-29 23:59:59.999'):
            for _ in range(2):
                api.ok(api.fetch(st), 3, st, 'Read calendar value')
                out = C.create_string_buffer(32)
                api.ok(api.get(st, 1, 1, out, 32, C.byref(L())), 3, st, 'Read calendar text')
                require(out.value == expected, f'Unexpected calendar text {out.value}')
        require(api.fetch(st) == 100, 'Invalid temporal value persisted')
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Calendar static cursor')
        invalid, size77 = Stamp77(2100, 2, 29), L(6)
        api.ok(api.bind(st, 1, 91, C.byref(invalid), 6, C.byref(size77)), 3, st, 'Bind calendar row')
        api.exec(st, 'SELECT v FROM dates77')
        require(bulk_op(st, 4) == -1 and any(d[0] == '22008' for d in api.diagnostics(3, st)),
                'Invalid calendar row accepted')
        location(st, 1, 1)
        size77.value = -1
        api.ok(bulk_op(st, 4), 3, st, 'NULL ignores calendar fields')
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT count(*) FROM dates77 WHERE v IS NULL')
        api.ok(api.fetch(st), 3, st, 'Read NULL count')
        actual = I()
        api.ok(api.get(st, 1, 4, C.byref(actual), 4, C.byref(L())), 3, st, 'Calendar NULL')
        require(actual.value == 1, 'Missing calendar NULL')
    print('PASS date time and timestamp validation, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE stamp114(id INTEGER PRIMARY KEY, a TIMESTAMP(0), '
                     'b TIMESTAMP(3), c TIMESTAMP(6), d TIMESTAMP(9))')
    stamps = [Stamp77(2024, 2, 29, 12, 34, 56, n) for n in (0, 1000000, 1234000, 1234567)]
    scales = (0, 3, 6, 9)
    lengths = [L(16) for _ in scales]
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Timestamp static cursor')
        for i in range(4):
            api.ok(api.bind(st, i + 1, 93, C.byref(stamps[i]), 16, C.byref(lengths[i])),
                   3, st, 'Bind timestamp column')
        api.exec(st, 'SELECT a,b,c,d FROM stamp114')
        api.ok(bulk_op(st, 4), 3, st, 'Add timestamps')
    for deferred in (False, True):
        with api.handle(3, dbc) as st:
            command = 'INSERT INTO stamp114(a,b,c,d) VALUES(?,?,?,?)'
            api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare timestamps')
            for i, scale in enumerate(scales):
                lengths[i].value = -2 if deferred else 16
                api.ok(api.param(st, i + 1, 1, 93, 93, 20 + scale if scale else 19, scale,
                                 C.byref(stamps[i]), 16, C.byref(lengths[i])),
                       3, st, 'Bind timestamp parameter')
            rc = execute72(st)
            if deferred:
                require(rc == 99, 'Expected timestamp data request')
                for stamp in stamps:
                    require(request74(st, C.byref(token)) == 99, 'Missing timestamp token')
                    api.ok(send74(st, C.byref(stamp), 16), 3, st, 'Send timestamp')
                rc = request74(st, C.byref(token))
            api.ok(rc, 3, st, 'Insert timestamps')
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Timestamp update cursor')
        api.exec(st, 'SELECT id,c FROM stamp114 WHERE id=3')
        api.ok(api.fetch(st), 3, st, 'Fetch timestamp row')
        stamp = stamps[2]
        stamp.second = 57
        size = L(16)
        api.ok(api.bind(st, 2, 93, C.byref(stamp), 16, C.byref(size)), 3, st, 'Bind timestamp update')
        api.ok(position(st, 1, 2, 0), 3, st, 'Update timestamp')
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT a,b,c,d FROM stamp114 ORDER BY id')
        for row in range(3):
            api.ok(api.fetch(st), 3, st, 'Read timestamp text')
            for i, scale in enumerate(scales):
                expected = b'2024-02-29 12:34:5' + (b'7' if (row, i) == (2, 2) else b'6')
                if scale:
                    expected += b'.001234567'[:scale + 1]
                out = C.create_string_buffer(32)
                api.ok(api.get(st, i + 1, 1, out, 32, C.byref(L())), 3, st, 'Read timestamp')
                require(out.value == expected, f'Timestamp {row}/{scale}: {out.value} vs {expected}')
        require(api.fetch(st) == 100, 'Extra timestamp row')
    print('PASS timestamp parameter, deferred, bulk and positioned precision, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE read115(a TEXT, b VARCHAR(40), c TIMESTAMP(0), '
                     'd TIMESTAMP(2), e TIMESTAMP(6), f TIMESTAMP(9), g TEXT, h TEXT)')
        api.exec(st, "INSERT INTO read115 VALUES('2024-02-29 12:34:56.001234567', "
                 "'20240229123456123', '2024-02-29 12:34:56.789', '2024-02-29 12:34:56.789', "
                 "'2024-02-29 12:34:56.000001', '2024-02-29 12:34:56.999999999', "
                 "'20240229123456123456789012', '2024-02-29T12:34:56.0000000019Z')")
    for bound in (False, True):
        with api.handle(3, dbc) as st:
            expected = (1234567, 123000000, 0, 780000000, 1000, 999999999, 123456789, 1)
            values = [Stamp77() for _ in expected]
            sizes = [L(-1) for _ in expected]
            api.exec(st, 'SELECT * FROM read115')
            if bound:
                for idx, (value, size) in enumerate(zip(values, sizes), 1):
                    api.ok(api.bind(st, idx, 93, C.byref(value), 16, C.byref(size)), 3, st, 'Bind timestamp')
            rc = api.fetch(st)
            api.ok(rc, 3, st, 'Fetch timestamp fractions', (int(bound),))
            if bound:
                require(api.diagnostics(3, st)[0][0] == '01S07', 'Missing bound precision warning')
            for idx, (value, size, fraction) in enumerate(zip(values, sizes, expected), 1):
                if not bound:
                    rc = api.get(st, idx, 93, C.byref(value), 16, C.byref(size))
                    api.ok(rc, 3, st, 'Get timestamp', (int(idx in (3, 4)),))
                    if rc:
                        require(api.diagnostics(3, st)[0][0] == '01S07', 'Missing precision warning')
                require(size.value == 16 and bytes(value) == bytes(Stamp77(2024, 2, 29, 12, 34, 56, fraction)),
                        f'Timestamp read {bound}/{idx}: {value.fraction}, expected {fraction}')
    print('PASS timestamp fractions via SQLGetData and SQLBindCol, StepAPI', step)
    zones = (
        ('2024-03-01T00:15:12+05:30', (2024, 2, 29, 18, 45, 12, 0)),
        ('2024-12-31T23:45:59.001234567-03:30', (2025, 1, 1, 3, 15, 59, 1234567)),
        ('2025-01-01 00:00:01 +00:30', (2024, 12, 31, 23, 30, 1, 0)),
        ('2024-02-29T12:30:00Z', (2024, 2, 29, 12, 30, 0, 0)),
        ('2024-03-01T01:00:00.25+0545', (2024, 2, 29, 19, 15, 0, 250000000)),
    )
    for bound in (False, True):
        with api.handle(3, dbc) as st:
            api.exec(st, ' UNION ALL '.join(f"SELECT '{raw}'" for raw, _ in zones))
            stamp, size = Stamp77(), L()
            if bound:
                api.ok(api.bind(st, 1, 93, C.byref(stamp), 16, C.byref(size)), 3, st, 'Bind UTC')
            for raw, parts in zones:
                api.ok(api.fetch(st), 3, st, 'Fetch UTC')
                if not bound:
                    api.ok(api.get(st, 1, 93, C.byref(stamp), 16, C.byref(size)), 3, st, 'Read UTC')
                require(size.value == 16 and bytes(stamp) == bytes(Stamp77(*parts)),
                        f'UTC {raw} bound={bound}: {stamp.day} {stamp.hour}:{stamp.minute}')
    for raw in ('2023-02-29T00:15:00+01:00', '2024-01-01T24:00:00+02:00',
                '2024-01-01T00:00:00+01:60', '2024-01-01T00:00:00.1-24:00'):
        with api.handle(3, dbc) as st:
            api.exec(st, f"SELECT '{raw}'")
            api.ok(api.fetch(st), 3, st, 'Fetch invalid UTC')
            out, size = C.create_string_buffer(b'unchanged', 48), L(777)
            rc = api.get(st, 1, 93, out, 48, C.byref(size))
            require(rc == -1 and any(d[0] == '22018' for d in api.diagnostics(3, st)),
                    f'Invalid timestamp accepted: {raw}')
            require(out.value == b'unchanged' and size.value == 777, 'UTC error changed output')
            api.ok(api.get(st, 1, 1, out, 48, C.byref(size)), 3, st, 'Retry UTC text')
            require(out.value == raw.encode(), 'UTC retry changed source')
    print('PASS UTC offsets and calendar boundaries, StepAPI', step)
    for bound in (False, True):
        with api.handle(3, dbc) as st:
            api.exec(st, ' UNION ALL '.join(f"SELECT '{raw}', '{raw}'" for raw, _ in zones))
            fields = [(U * 3)(), (U * 3)()]
            sizes = [L(), L()]
            if bound:
                for i in range(2):
                    api.ok(api.bind(st, i + 1, 91 + i, fields[i], 6, C.byref(sizes[i])),
                           3, st, 'Bind UTC date and time')
            for raw, parts in zones:
                api.ok(api.fetch(st), 3, st, 'Fetch UTC date and time')
                for i in range(2):
                    if not bound:
                        api.ok(api.get(st, i + 1, 91 + i, fields[i], 6, C.byref(sizes[i])),
                               3, st, 'Read UTC date and time')
                    require(sizes[i].value == 6 and tuple(fields[i]) == parts[i * 3:i * 3 + 3],
                            f'UTC projection {raw}/{i}/{bound}: {tuple(fields[i])}')
    for target in (91, 92):
        with api.handle(3, dbc) as st:
            raw = '2024-02-29T22:30:00+02:60'
            api.exec(st, f"SELECT '{raw}'")
            api.ok(api.fetch(st), 3, st, 'Fetch invalid offset')
            out, size = C.create_string_buffer(b'unchanged', 48), L(777)
            rc = api.get(st, 1, target, out, 48, C.byref(size))
            require(rc == -1 and any(d[0] == '22018' for d in api.diagnostics(3, st)),
                    f'Invalid offset accepted for {target}')
            require(out.value == b'unchanged' and size.value == 777, 'UTC conversion changed output')
            api.ok(api.get(st, 1, 1, out, 48, C.byref(size)), 3, st, 'Retry offset text')
            require(out.value == raw.encode(), 'Offset retry changed source')
    print('PASS UTC date and time projections, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT '20240229', '20230229'")
        api.ok(api.fetch(st), 3, st, 'Fetch compact dates')
        date, size = (U * 3)(), L()
        api.ok(api.get(st, 1, 91, date, 6, C.byref(size)), 3, st, 'Read compact date')
        require(list(date) == [2024, 2, 29] and size.value == 6, 'Compact leap date')
        require(api.get(st, 2, 91, date, 6, C.byref(size)) == -1 and
                any(d[0] == '22018' for d in api.diagnostics(3, st)), 'Invalid compact leap date')
    print('PASS compact calendar dates, StepAPI', step)
    compact = (
        ('20240229123456', (2024, 2, 29, 12, 34, 56, 0)),
        ('20240229123456001234', (2024, 2, 29, 12, 34, 56, 1234000)),
        ('20240301T001512.123456789+0530', (2024, 2, 29, 18, 45, 12, 123456789)),
        ('20241231234559.25-03:30', (2025, 1, 1, 3, 15, 59, 250000000)),
        ('20240229T120000Z', (2024, 2, 29, 12, 0, 0, 0)),
    )
    for bound in (False, True):
        with api.handle(3, dbc) as st:
            api.exec(st, ' UNION ALL '.join(f"SELECT '{raw}', '{raw}', '{raw}'" for raw, _ in compact))
            fields = [(U * 3)(), (U * 3)(), Stamp77()]
            sizes = [L(), L(), L()]
            if bound:
                for i, value in enumerate(fields):
                    api.ok(api.bind(st, i + 1, 91 + i, C.byref(value), C.sizeof(value), C.byref(sizes[i])),
                           3, st, 'Bind compact timestamp')
            for raw, parts in compact:
                api.ok(api.fetch(st), 3, st, 'Fetch compact timestamp')
                for i, value in enumerate(fields):
                    if not bound:
                        api.ok(api.get(st, i + 1, 91 + i, C.byref(value), C.sizeof(value), C.byref(sizes[i])),
                               3, st, 'Read compact timestamp')
                    expected = Stamp77(*parts) if i == 2 else (U * 3)(*parts[i * 3:i * 3 + 3])
                    require(sizes[i].value == C.sizeof(value) and bytes(value) == bytes(expected),
                            f'Compact {raw}/{bound}/{i}: {bytes(value).hex()}')
    for raw in ('20230229123456', '20240229T240000Z', '20240229120000.1+02:60'):
        with api.handle(3, dbc) as st:
            api.exec(st, f"SELECT '{raw}', '{raw}', '{raw}'")
            api.ok(api.fetch(st), 3, st, 'Fetch invalid compact timestamp')
            for idx in (1, 2, 3):
                out, size = C.create_string_buffer(b'unchanged', 48), L(777)
                rc = api.get(st, idx, 90 + idx, out, 48, C.byref(size))
                require(rc == -1 and any(d[0] == '22018' for d in api.diagnostics(3, st)),
                        f'Invalid compact timestamp accepted: {raw}/{idx}')
                require(out.value == b'unchanged' and size.value == 777, 'Compact error changed output')
                api.ok(api.get(st, idx, 1, out, 48, C.byref(size)), 3, st, 'Retry compact text')
                require(out.value == raw.encode(), 'Compact retry changed source')
    print('PASS compact timestamp projections, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT '1900-02-29','25:00:00','2025-04-31 12:00:00','02/30/2024',NULL")
        api.ok(api.fetch(st), 3, st, 'Read bad temporal values')
        for col, typ, original in ((1, 91, b'1900-02-29'), (2, 92, b'25:00:00'),
                                   (3, 93, b'2025-04-31 12:00:00'), (4, 91, b'02/30/2024')):
            out, size = C.create_string_buffer(b'unchanged', 32), L(777)
            rc = api.get(st, col, typ, out, 32, C.byref(size))
            require(rc == -1 and any(d[0] == '22018' for d in api.diagnostics(3, st)),
                    f'Expected 22018 for {original}, got {rc} and length {size.value}')
            require(out.value == b'unchanged' and size.value == 777, 'Temporal error changed output')
            api.ok(api.get(st, col, 1, out, 32, C.byref(size)), 3, st, 'Retry as text')
            require(out.value == original, 'Temporal retry lost source')
        api.ok(api.get(st, 5, 93, out, 32, C.byref(size)), 3, st, 'Real NULL timestamp')
        require(size.value == -1, 'Missing timestamp NULL indicator')
    with api.handle(3, dbc) as st:
        rows78, status78, sizes78 = UL(), (U * 4)(), (L * 4)(777, 777, 777, 777)
        dates78 = (S * 12)(*([777] * 12))
        for attr, arg in ((27, 4), (25, status78), (26, C.byref(rows78))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Temporal batch attribute')
        api.ok(api.bind(st, 1, 91, dates78, 6, sizes78), 3, st, 'Bind dates')
        api.exec(st, "SELECT '02/29/2000' UNION ALL SELECT '02/29/1900' UNION ALL SELECT NULL "
                     "UNION ALL SELECT '2025-02-29' UNION ALL SELECT '2024-02-29'")
        require(api.fetch(st) == 1 and rows78.value == 4 and list(status78) == [0, 5, 0, 5],
                'Mixed temporal rowset')
        require(list(sizes78) == [6, 777, -1, 777] and dates78[:6] == [2000, 2, 29, 777, 777, 777],
                'Bound dates or NULL changed')
        for rec, slot in ((1, 2), (2, 4)):
            row = L()
            require(field(3, st, rec, -1248, C.byref(row), 0, None) == 0 and row.value == slot,
                    'Temporal diagnostic order')
        require(api.fetch(st) == 0 and rows78.value == 1 and dates78[:3] == [2024, 2, 29],
                'Temporal continuation')
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT '23:59:59', '2000-02-29 12:34:56'")
        api.ok(api.fetch(st), 3, st, 'Valid temporal values')
        clock, stamp, size = (U * 3)(), Stamp77(), L()
        api.ok(api.get(st, 1, 92, clock, 6, C.byref(size)), 3, st, 'Read valid time')
        require(size.value == 6 and list(clock) == [23, 59, 59], 'Time fields')
        api.ok(api.get(st, 2, 93, C.byref(stamp), 16, C.byref(size)), 3, st, 'Read valid timestamp')
        require(size.value == 16 and bytes(stamp) == bytes(Stamp77(2000, 2, 29, 12, 34, 56)),
                'Timestamp fields')
    with api.handle(3, dbc) as st:
        value, length = (U * 3)(), L(888)
        api.ok(api.bind(st, 1, 92, value, 6, C.byref(length)), 3, st, 'Bind invalid time')
        api.exec(st, "SELECT '24:00:00'")
        rc = api.fetch(st)
        diag = api.diagnostics(3, st)
        require(rc == -1 and length.value == 888 and any(d[0] == '22018' for d in diag),
                f'Single invalid time {rc} {length.value} {diag}')
        location(st, 1, 1)
    print('PASS temporal read errors and recovery, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE bind79(t TEXT,b BLOB)')
        api.ok(put(st, 6, 3, 0), 3, st, 'Static insert cursor')
        api.ok(put(st, 27, 2, 0), 3, st, 'Two input rows')
        api.exec(st, 'SELECT t,b FROM bind79')
        words = C.create_string_buffer(b'first\0xxsecond\0x', 16)
        blobs = C.create_string_buffer(b'bad!A\0B!', 8)
        tl, bl = (L * 2)(-3, 3), (L * 2)(-1, 3)
        api.ok(api.bind(st, 1, 1, words, 8, tl), 3, st, 'Bind preset text')
        api.ok(api.bind(st, 2, -2, blobs, 4, bl), 3, st, 'Bind preset binary')
        api.ok(bulk_op(st, 4), 3, st, 'Insert prebound values')
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT t||':'||typeof(b)||':'||hex(b) FROM bind79 ORDER BY rowid")
        for expected in (b'first:null:', b'sec:blob:410042'):
            api.ok(api.fetch(st), 3, st, 'Read prebound row')
            out = C.create_string_buffer(64)
            api.ok(api.get(st, 1, 1, out, 64, C.byref(L())), 3, st, 'Read prebound data')
            require(out.value == expected, f'Prebound data {out.value}, expected {expected}')
    for mode, typ in ((1, -27), (2, -2)):
        with api.handle(3, dbc) as st:
            api.ok(put(st, 6, 3, 0), 3, st, 'Static input guard')
            api.ok(put(st, 12, mode, 0), 3, st, 'Bookmark guard')
            offset = UL(8)
            api.ok(put(st, 23, C.byref(offset), 0), 3, st, 'Guard offset')
            keys, keylen, textlen = (UL * 2)(111, 222), (L * 2)(333, 444), (L * 2)(555, 666)
            data = C.create_string_buffer(b'12345678', 16)
            api.ok(api.bind(st, 0, typ, keys, 8, keylen), 3, st, 'Bind guarded bookmark')
            api.ok(api.bind(st, 1, 1, data, 8, textlen), 3, st, 'Bind guarded data')
            require(list(keylen) == [333, 444] and list(textlen) == [555, 666], 'Bind changed indicators')
            api.exec(st, "SELECT 'ok'")
            api.ok(api.fetch(st), 3, st, 'Fetch with guard offset')
            require(list(keylen) == [333, 8] and list(textlen) == [555, 2] and
                    keys[0] == 111 and data.raw[:11] == b'12345678ok\0', 'Offset guard changed')
    print('PASS preserved bind indicators and offsets, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, "CREATE TEMP TABLE ignore80(id INTEGER PRIMARY KEY, a INTEGER DEFAULT 17,"
                     "b INTEGER DEFAULT 23, note TEXT DEFAULT 'keep')")
        api.ok(put(st, 6, 3, 0), 3, st, 'Static selective insert')
        api.ok(put(st, 27, 3, 0), 3, st, 'Three selective inserts')
        api.exec(st, 'SELECT id,a,b FROM ignore80')
        ids, a, b = (I * 3)(1,2,3), (I * 3)(101,102,103), (I * 3)(201,202,203)
        il, al, bl = (L * 3)(4,4,4), (L * 3)(-6,4,-6), (L * 3)(4,-6,-1)
        for col, data80, lens80 in ((1, ids, il), (2, a, al), (3, b, bl)):
            api.ok(api.bind(st, col, 4, data80, 4, lens80), 3, st, 'Bind selective insert')
        api.ok(bulk_op(st, 4), 3, st, 'Selective insert')
    def check80(expected):
        with api.handle(3, dbc) as st:
            api.exec(st, "SELECT printf('%d/%d/%s/%s',id,a,coalesce(b,'NULL'),note) "
                         "FROM ignore80 ORDER BY id")
            for text80 in expected:
                api.ok(api.fetch(st), 3, st, 'Read selective write')
                out = C.create_string_buffer(64)
                api.ok(api.get(st, 1, 1, out, 64, C.byref(L())), 3, st, 'Selective value')
                require(out.value == text80, f'Selective write got {out.value}, expected {text80}')
            require(api.fetch(st) == 100, 'Unexpected selective row')
    check80([b'1/17/201/keep', b'2/102/23/keep', b'3/17/NULL/keep'])
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Static selective update')
        api.ok(put(st, 27, 3, 0), 3, st, 'Three selective updates')
        api.exec(st, 'SELECT id,a,b,note FROM ignore80 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Fetch selective rows')
        al[:], bl[:] = [4,-6,4], [-6,4,-6]
        api.ok(api.bind(st, 2, 4, a, 4, al), 3, st, 'Bind a only on odd rows')
        api.ok(api.bind(st, 3, 4, b, 4, bl), 3, st, 'Bind b only on even rows')
        api.ok(position(st, 0, 2, 0), 3, st, 'Preserve unbound key and note')
        al[0] = -6
        require(position(st, 1, 2, 0) == -1 and any(d[0] == '21S02' for d in api.diagnostics(3, st)),
                'Empty update accepted')
    check80([b'1/101/201/keep', b'2/102/202/keep', b'3/103/NULL/keep'])
    class Row80(C.Structure):
        _fields_ = [('key', L), ('kl', L), ('value', I), ('vl', L)]
    with api.handle(3, dbc) as st:
        records = (Row80 * 3)(Row80(999, 8, 999, 4), Row80(3, 8, 333, 4), Row80(1, 8, 111, 4))
        offset = UL(C.sizeof(Row80))
        for attr, arg in ((6, 3), (12, 2), (27, 2), (5, offset.value), (23, C.byref(offset))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Selective bookmark attribute')
        api.exec(st, 'SELECT id,a,b FROM ignore80 ORDER BY id')
        def member80(name):
            return C.cast(C.byref(records, getattr(Row80, name).offset), C.POINTER(L))
        api.ok(api.bind(st, 0, -2, member80('key'), 8, member80('kl')), 3, st, 'Selective keys')
        api.ok(api.bind(st, 2, 4, member80('value'), 4, member80('vl')), 3, st, 'Selective values')
        api.ok(bulk_op(st, 5), 3, st, 'Update by reordered bookmarks')
        records[1].vl = records[2].vl = -6
        api.ok(bulk_op(st, 4), 3, st, 'Insert default rows')
        require([r.key for r in records] == [999, 4, 5], 'Default row keys or guard changed')
    check80([b'1/111/201/keep', b'2/102/202/keep', b'3/333/NULL/keep',
             b'4/17/23/keep', b'5/17/23/keep'])
    print('PASS selective insert and update, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE fixed81(id INTEGER PRIMARY KEY, v INTEGER, t TEXT)')
        api.ok(put(st, 6, 3, 0), 3, st, 'Static fixed input')
        api.ok(put(st, 27, 2, 0), 3, st, 'Two fixed inputs')
        api.exec(st, 'SELECT id,v,t FROM fixed81')
        ids, values = (I * 2)(1, 2), (I * 2)(11, 22)
        for col, array in ((1, ids), (2, values)):
            api.ok(api.bind(st, col, 4, array, 4, None), 3, st, 'Fixed input without indicator')
        api.ok(bulk_op(st, 4), 3, st, 'Insert fixed inputs without indicators')
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Fixed update cursor')
        api.exec(st, 'SELECT id,v,t FROM fixed81 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Fetch first input')
        v, size = I(99), L()
        api.ok(api.bind(st, 2, 4, C.byref(v), 4, C.byref(size)), 3, st, 'Fixed update')
        size.value = -7
        rc = position(st, 1, 2, 0)
        require(rc == -1 and any(d[0] == 'HY090' for d in api.diagnostics(3, st)),
                f'Expected HY090 for invalid fixed indicator, got {rc}')
        location(st, 1, 2)
        api.ok(api.fetch(st), 3, st, 'Next fixed row')
        v.value = 33
        api.ok(api.bind(st, 2, 4, C.byref(v), 4, None), 3, st, 'Rebind without indicator')
        api.ok(position(st, 1, 2, 0), 3, st, 'Update fixed input without indicator')
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT v FROM fixed81 ORDER BY id')
        for expected in (11, 33):
            api.ok(api.fetch(st), 3, st, 'Verify fixed row')
            api.ok(api.get(st, 1, 4, C.byref(v), 4, C.byref(size)), 3, st, 'Read fixed value')
            require(v.value == expected, f'Unexpected stored value {v.value}')
    with api.handle(3, dbc) as st:
        status, got = (U * 3)(), UL()
        for attr, arg in ((6, 3), (27, 3), (25, status), (26, C.byref(got))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Mixed fixed input attributes')
        api.exec(st, 'SELECT id,v FROM fixed81')
        ids, values, sizes = (I * 3)(3, 4, 5), (I * 3)(44, 55, 66), (L * 3)(4, -7, 4)
        api.ok(api.bind(st, 1, 4, ids, 4, None), 3, st, 'Fixed batch IDs')
        api.ok(api.bind(st, 2, 4, values, 4, sizes), 3, st, 'Fixed batch values')
        rc = bulk_op(st, 4)
        require(rc == 1 and list(status) == [4, 5, 3] and got.value == 1 and
                any(d[0] == 'HY090' for d in api.diagnostics(3, st)), 'Mixed fixed batch status')
        location(st, 2, 2)
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT count(*),sum(v) FROM fixed81')
        api.ok(api.fetch(st), 3, st, 'Check partial insert')
        for col, expected in ((1, 3), (2, 88)):
            api.ok(api.get(st, col, 4, C.byref(v), 4, C.byref(size)), 3, st, 'Partial insert totals')
            require(v.value == expected, 'Unexpected partial insert')
    print('PASS fixed writes without indicators, StepAPI', step)
    cancel82 = fn('SQLCancel', P)
    with api.handle(3, dbc) as st:
        api.exec(st, "CREATE TEMP TABLE stream82(id INTEGER PRIMARY KEY,t TEXT,b BLOB,n INTEGER)")
        for attr, arg in ((6, 3), (27, 3), (25, status), (26, C.byref(got))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Deferred row attributes')
        api.exec(st, 'SELECT id,t,b,n FROM stream82')
        ids = (I * 3)(1, 2, 3)
        words = C.create_string_buffer(b'one\0two\0end\0', 12)
        blobs, nums = C.create_string_buffer(12), (I * 3)(11, 22, 33)
        tl, bl, nl = (L * 3)(3,-2,3), (L * 3)(-1,-105,-2), (L * 3)(4,-2,4)
        for col, typ, buf, lens in ((1,4,ids,None),(2,1,words,tl),(3,-2,blobs,bl),(4,4,nums,nl)):
            api.ok(api.bind(st, col, typ, buf, 4, lens), 3, st, 'Bind streamed columns')
        def next82(buf, offset):
            rc = request74(st, C.byref(token))
            require(rc == 99 and token.value == C.addressof(buf) + offset,
                    f'Wrong column token or return {rc} {api.diagnostics(3, st)}')
        def chunk82(raw, length):
            api.ok(send74(st, raw, length), 3, st, 'Send column data')
        require(bulk_op(st, 4) == 99 and got.value == 1, 'Pause on second row')
        next82(words, 4)
        require(api.bind(st, 1, 4, ids, 4, None) == -1, 'Rebind during transfer')
        chunk82(b'long', -3)
        chunk82(b' text', 5)
        next82(blobs, 4)
        chunk82(b'A\0', 2)
        chunk82(b'BCD', 3)
        next82(nums, 4)
        number = I(222)
        chunk82(C.byref(number), 0)
        next82(blobs, 8)
        require(got.value == 2, 'Second row not completed')
        chunk82(None, -1)
        require(request74(st, C.byref(token)) == 0 and got.value == 3 and
                list(status) == [4,4,4], 'Finish mixed streamed rows')
    def verify82(expected):
        with api.handle(3, dbc) as check:
            api.exec(check, "SELECT printf('%d:%s:%s:%s:%d',id,t,typeof(b),hex(b),n) "
                     "FROM stream82 ORDER BY id")
            for value in expected:
                api.ok(api.fetch(check), 3, check, 'Read streamed row')
                out = C.create_string_buffer(128)
                api.ok(api.get(check, 1, 1, out, 128, C.byref(L())), 3, check, 'Read streamed data')
                require(out.value == value, f'Streamed row {out.value}, expected {value}')
            require(api.fetch(check) == 100, 'Repeated streamed row')
    expected82 = [b'1:one:null::11', b'2:long text:blob:4100424344:222', b'3:end:null::33']
    verify82(expected82)
    print('PASS deferred column inserts, StepAPI', step)

    class Row82(C.Structure):
        _fields_ = [('key', L), ('kl', L), ('buf', C.c_char * 8), ('size', L)]

    set82 = fn('SQLSetConnectAttrW', P, I, P, I)
    end82 = fn('SQLEndTran', S, P, S)
    for manual in (True, False):
        if manual:
            api.ok(set82(dbc, 102, None, 0), 2, dbc, 'Manual transaction')
        with api.handle(3, dbc) as st:
            records = (Row82 * 3)(Row82(999, 8, b'guard', 5), Row82(3, 8, b'', -2),
                                  Row82(1, 8, b'', -2))
            offset = UL(C.sizeof(Row82))
            for attr, arg in ((6, 3), (12, 2), (27, 2), (5, offset.value),
                              (23, C.byref(offset)), (25, status), (26, C.byref(got))):
                api.ok(put(st, attr, arg, 0), 3, st, 'Deferred bookmark attributes')
            api.exec(st, 'SELECT id,t,b,n FROM stream82 ORDER BY id')
            def member82(name):
                return C.cast(C.byref(records, getattr(Row82, name).offset), C.POINTER(L))
            api.ok(api.bind(st, 0, -2, member82('key'), 8, member82('kl')), 3, st, 'Keys')
            api.ok(api.bind(st, 2, 1, member82('buf'), 8, member82('size')), 3, st, 'Text')
            require(bulk_op(st, 5) == 99, 'Deferred bookmark update')
            next82(records, offset.value + Row82.buf.offset)
            chunk82(None, 0)
            next82(records, 2 * offset.value + Row82.buf.offset)
            require(got.value == 1 and status[0] == 2, 'Missing first update')
            chunk82(b'partial', 7)
            api.ok(cancel82(st), 3, st, 'Cancel second update')
            require(request74(st, C.byref(token)) == -1 and
                    any(d[0] == 'HY010' for d in api.diagnostics(3, st)), 'Stale token')
            require(records[0].buf == b'guard', 'Modified offset guard')
        verify82(expected82[:2] + [b'3::null::33'])
        if manual:
            api.ok(end82(2, dbc, 1), 2, dbc, 'Roll back first update')
            api.ok(set82(dbc, 102, P(1), 0), 2, dbc, 'Restore autocommit')
            verify82(expected82)
    expected82[2] = b'3::null::33'
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Static stream cursor')
        api.exec(st, 'SELECT id,t,b,n FROM stream82 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Fetch stream target')
        size82 = L(-103)
        api.ok(api.bind(st, 2, 1, words, 4, C.byref(size82)), 3, st, 'Positioned text')
        for length, state in ((2, '22026'), (4, '22001'), (3, None)):
            require(position(st, 1, 2, 0) == 99, 'Positioned update request')
            next82(words, 0)
            rc = send74(st, b'four', length)
            if rc == 0:
                rc = request74(st, C.byref(token))
            if state:
                require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                        f'Expected {state}, got {rc}')
                location(st, 1, 2)
                verify82(expected82)
            else:
                api.ok(rc, 3, st, 'Retry positioned update')
    expected82[0] = b'1:fou:null::11'
    verify82(expected82)
    print('PASS deferred column updates, cancel, rollback and retry, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Wide update cursor')
        api.exec(st, 'SELECT id,t FROM stream82 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Wide update target')
        raw82 = 'Язык'.encode('utf-16-le')
        size82 = L(-100 - len(raw82))
        api.ok(api.bind(st, 2, -8, words, 4, C.byref(size82)), 3, st, 'Wide text')
        require(position(st, 1, 2, 0) == 99, 'Wide update request')
        next82(words, 0)
        chunk82(raw82[:1], 1)
        chunk82(raw82[1:], len(raw82) - 1)
        api.ok(request74(st, C.byref(token)), 3, st, 'Finish split UTF-16')
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT hex(t) FROM stream82 WHERE id=1')
        api.ok(api.fetch(st), 3, st, 'Read UTF-8 bytes')
        out = C.create_string_buffer(64)
        api.ok(api.get(st, 1, 1, out, 64, C.byref(L())), 3, st, 'Read UTF-8 hex')
        require(out.value == 'Язык'.encode().hex().upper().encode(), 'Split UTF-16 changed')
    print('PASS deferred column split UTF-16, StepAPI', step)
    for typ, scalar, signed in ((-26, C.c_int8, True), (-28, C.c_uint8, False),
                                (-15, C.c_int16, True), (-17, C.c_uint16, False),
                                (-16, C.c_int32, True), (-18, C.c_uint32, False),
                                (-25, C.c_int64, True), (-27, C.c_uint64, False)):
        width = C.sizeof(scalar)
        integer_limit = 1 << (8 * width - signed)
        low = -integer_limit if signed else 0
        cases = [('010', 10, None), (str(low), low, None), (str(integer_limit - 1), integer_limit - 1, None),
                 (str(low - 1), None, '22003'), (str(integer_limit), None, '22003'),
                 ('1e9999', None, '22003'), ('  +1.20e1 ', 12, None),
                 ('12x', None, '22018'), ('', None, '22018'), ('1e+', None, '22018'),
                 ('12.99', 12, '01S07'), ('1e-9999', 0, '01S07')]
        with api.handle(3, dbc) as st:
            api.exec(st, 'SELECT ' + ','.join("'" + item[0] + "'" for item in cases))
            api.ok(api.fetch(st), 3, st, 'Fetch integer limits')
            for col, (src, expected, state) in enumerate(cases, 1):
                value, size = scalar(77), L(777)
                rc = api.get(st, col, typ, C.byref(value), width, C.byref(size))
                want = -1 if expected is None else int(bool(state))
                require(rc == want and (not state or any(d[0] == state for d in api.diagnostics(3, st))),
                        f'Integer {typ} {src!r}: expected {state}, got {rc} {value.value}')
                if expected is None:
                    require(value.value == 77 and size.value == 777, 'Integer error changed output')
                    original = C.create_string_buffer(64)
                    api.ok(api.get(st, col, 1, original, 64, C.byref(size)), 3, st, 'Retry integer')
                    require(original.value == src.encode(), 'Integer retry lost source')
                else:
                    require(value.value == expected and size.value == width,
                            f'Integer {typ} {src!r}: got {value.value}, expected {expected}')
                    if state:
                        require(api.get(st, col, typ, C.byref(value), width, C.byref(size)) == 100,
                                'Fractional truncation repeated a fixed value')
    with api.handle(3, dbc) as st:
        rows83, status83 = UL(), (U * 5)()
        values83, sizes83 = (S * 5)(*([77] * 5)), (L * 5)(*([777] * 5))
        for attr, arg in ((27, 5), (25, status83), (26, C.byref(rows83))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Integer batch attribute')
        api.ok(api.bind(st, 1, 5, values83, 2, sizes83), 3, st, 'Bind integers')
        api.exec(st, "SELECT '08' UNION ALL SELECT '32768' UNION ALL SELECT NULL "
                     "UNION ALL SELECT '3x' UNION ALL SELECT '-4.9' UNION ALL SELECT '7'")
        require(api.fetch(st) == 1 and rows83.value == 5 and list(status83) == [0, 5, 0, 5, 6],
                f'Mixed integer statuses {list(status83)}')
        require(list(sizes83) == [2, 777, -1, 777, 2] and
                values83[:2] == [8, 77] and values83[3:] == [77, -4], 'Integer row outputs')
        for rec, slot in enumerate((2, 4, 5), 1):
            row = L()
            require(field(3, st, rec, -1248, C.byref(row), 0, None) == 0 and row.value == slot,
                    f'Integer diagnostic {rec} row {row.value}')
        require(api.fetch(st) == 0 and rows83.value == 1 and values83[0] == 7, 'Integer continuation')
    print('PASS checked integer limits, fractional warnings and row errors, StepAPI', step)
    for typ, scalar in ((7, C.c_float), (8, C.c_double)):
        cases84 = [('12.5x', None), ('', None), ('NaN', None), ('Inf', None), ('0x10', None),
                   ('1e-', None), ('1,25', None), ('  +.125e2 ', 12.5), ('-3.', -3.0),
                   ('0' * 150 + '2.25', 2.25), ('-0e9999', 0.0),
                   ('1e9999', '22003'), ('-1e-9999', '22003'),
                   ('1e40', '22003' if typ == 7 else 1e40),
                   ('1e-50', '22003' if typ == 7 else 1e-50)]
        with api.handle(3, dbc) as st:
            api.exec(st, 'SELECT ' + ','.join("'" + item[0] + "'" for item in cases84))
            api.ok(api.fetch(st), 3, st, 'Fetch floating point values')
            for col, (src, expected) in enumerate(cases84, 1):
                value, size = scalar(77), L(777)
                rc = api.get(st, col, typ, C.byref(value), C.sizeof(value), C.byref(size))
                if isinstance(expected, float):
                    require(rc == 0 and value.value == expected and size.value == C.sizeof(value),
                            f'Floating conversion {typ} {src!r}: {rc}, {value.value}')
                else:
                    state = expected or '22018'
                    require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                            f'Floating conversion {typ} {src!r}: expected {state}, got {rc}, {value.value}')
                    require(value.value == 77 and size.value == 777, 'Floating error changed output')
                    original = C.create_string_buffer(64)
                    api.ok(api.get(st, col, 1, original, 64, C.byref(size)), 3, st, 'Retry floating')
                    require(original.value == src.encode(), 'Floating retry lost source')
        with api.handle(3, dbc) as st:
            got84, status84 = UL(), (U * 5)()
            vals84, sizes84 = (scalar * 10)(*([77] * 10)), (L * 5)(*([777] * 5))
            for attr, arg in ((27, 5), (25, status84), (26, C.byref(got84))):
                api.ok(put(st, attr, arg, 0), 3, st, 'Floating batch attribute')
            width84 = C.sizeof(scalar)
            api.ok(api.bind(st, 1, typ, vals84, width84, sizes84), 3, st, 'Bind floating values')
            api.exec(st, "SELECT '2.5' UNION ALL SELECT '-1e400' UNION ALL SELECT NULL "
                     "UNION ALL SELECT '3x' UNION ALL SELECT '-4.5' UNION ALL SELECT '7'")
            require(api.fetch(st) == 1 and got84.value == 5 and list(status84) == [0, 5, 0, 5, 0],
                    f'Floating statuses {list(status84)}')
            require(vals84[5:] == [77] * 5, "Floating rowset changed trailing guard")
            require(list(sizes84) == [width84, 777, -1, 777, width84] and
                    vals84[:2] == [2.5, 77] and vals84[3:5] == [77, -4.5], 'Floating row outputs')
            for rec, slot in enumerate((2, 4), 1):
                row = L()
                require(field(3, st, rec, -1248, C.byref(row), 0, None) == 0 and row.value == slot,
                        f'Floating diagnostic {rec} row {row.value}')
            require(api.fetch(st) == 0 and got84.value == 1 and vals84[0] == 7, 'Floating continuation')
    print('PASS checked FLOAT and DOUBLE conversions and row errors, StepAPI', step)
    cases85 = [('2', None, '22003'), ('01', 1, None), ('-0.00', 0, None),
               ('+1.000', 1, None), (' 10e-1 ', 1, None), ('-.1', None, '22003'),
               ('0.99', 0, '01S07'), ('1.99', 1, '01S07'), ('1e-9999', 0, '01S07'),
               ('-1e-9999', None, '22003'), ('1e9999', None, '22003'),
               ('1.99999999999999999999', 1, '01S07'), ('true', None, '22018'),
               ('0x1', None, '22018'), ('', None, '22018'), ('1x', None, '22018')]
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT ' + ','.join("'" + item[0] + "'" for item in cases85))
        api.ok(api.fetch(st), 3, st, 'Fetch BIT values')
        for col, (src, expected, state) in enumerate(cases85, 1):
            value, size = C.c_ubyte(77), L(777)
            rc = api.get(st, col, -7, C.byref(value), 1, C.byref(size))
            want = -1 if expected is None else int(bool(state))
            require(rc == want and (not state or any(d[0] == state for d in api.diagnostics(3, st))),
                    f'BIT {src!r}: expected {state}, got {rc}, {value.value}')
            if expected is None:
                require(value.value == 77 and size.value == 777, 'BIT error changed output')
                original = C.create_string_buffer(64)
                api.ok(api.get(st, col, 1, original, 64, C.byref(size)), 3, st, 'Retry BIT')
                require(original.value == src.encode(), 'BIT retry lost source')
            else:
                require(value.value == expected and size.value == 1, f'Wrong BIT for {src!r}')
                require(api.get(st, col, -7, C.byref(value), 1, C.byref(size)) == 100,
                        'Repeated fixed BIT')
    with api.handle(3, dbc) as st:
        got85, status85 = UL(), (U * 6)()
        bits85, sizes85 = (C.c_ubyte * 7)(*([77] * 7)), (L * 6)(*([777] * 6))
        for attr, arg in ((27, 6), (25, status85), (26, C.byref(got85))):
            api.ok(put(st, attr, arg, 0), 3, st, 'BIT batch attribute')
        api.ok(api.bind(st, 1, -7, bits85, 1, sizes85), 3, st, 'Bind BIT values')
        api.exec(st, "SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT NULL UNION ALL SELECT 'yes' "
                     "UNION ALL SELECT 0.25 UNION ALL SELECT 1.5 UNION ALL SELECT 0")
        require(api.fetch(st) == 1 and got85.value == 6 and list(status85) == [0, 5, 0, 5, 6, 6],
                f'BIT statuses {list(status85)}')
        require(list(sizes85) == [1, 777, -1, 777, 1, 1] and bits85[:2] == [1, 77] and
                bits85[3:] == [77, 0, 1, 77], 'BIT row outputs')
        for rec, slot in enumerate((2, 4, 5, 6), 1):
            row = L()
            require(field(3, st, rec, -1248, C.byref(row), 0, None) == 0 and row.value == slot,
                    f'BIT diagnostic {rec} row {row.value}')
        require(api.fetch(st) == 0 and got85.value == 1 and bits85[0] == 0, 'BIT continuation')
    print('PASS checked BIT conversion, warnings and row errors, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE bits86(v)')
        command = 'INSERT INTO bits86 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare BIT insert')
        for typ, value, state in ((4, I(2), '22003'), (-25, L(-1), '22003'),
                                  (-7, C.c_ubyte(2), '22003'), (99, C.c_ubyte(1), None),
                                  (7, C.c_float(0.25), '22001'), (8, C.c_double(1.5), '22001'),
                                  (8, C.c_double(-0.5), '22003'), (8, C.c_double(0), None),
                                  (1, b'yes', '22018'), (1, b'1\x00x', '22018'),
                                  (1, b'1.000000000000000000001', '22001'),
                                  (1, b'-1e-9999', '22003'), (1, b'10e-1', None),
                                  (-8, '0.5'.encode('utf-16-le'), '22001'),
                                  (-8, '01'.encode('utf-16-le'), None)):
            buf = C.create_string_buffer(value) if isinstance(value, bytes) else value
            size = L(len(value) if isinstance(value, bytes) else C.sizeof(buf))
            api.ok(api.param(st, 1, 1, typ, -7, 1, 0, C.byref(buf), C.sizeof(buf), C.byref(size)),
                   3, st, 'Bind BIT input')
            rc = execute72(st)
            if state:
                require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                        f'BIT parameter {typ} {value!r}: expected {state}, got {rc} {api.diagnostics(3, st)}')
                location(st, 1, 1)
            else:
                api.ok(rc, 3, st, 'Write BIT parameter')
        marker86, size86 = I(), L(-2)
        api.ok(api.param(st, 1, 1, 1, -7, 1, 0, C.byref(marker86), 4, C.byref(size86)),
               3, st, 'Deferred BIT input')
        for tail86, state in ((b'5', '22001'), (b'0', None)):
            require(execute72(st) == 99 and request74(st, C.byref(token)) == 99, 'BIT token')
            api.ok(send74(st, b'1.', 2), 3, st, 'BIT first chunk')
            api.ok(send74(st, tail86, 1), 3, st, 'BIT final chunk')
            rc = request74(st, C.byref(token))
            if state:
                require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)), 'Deferred BIT error')
                location(st, 1, 1)
            else:
                api.ok(rc, 3, st, 'Retry BIT input')
        size86.value = -1
        api.ok(execute72(st), 3, st, 'NULL BIT parameter')
    with api.handle(3, dbc) as st:
        command = 'INSERT INTO bits86 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare BIT array')
        values86, lengths86 = (I * 3)(0, 2, 1), (L * 3)(4, 4, 4)
        processed86, statuses86 = UL(), (U * 3)()
        for attr, arg in ((SIZE, 3), (STATUS, statuses86), (PROCESSED, C.byref(processed86))):
            api.ok(put(st, attr, arg, 0), 3, st, 'BIT set attribute')
        api.ok(api.param(st, 1, 1, 4, -7, 1, 0, values86, 4, lengths86), 3, st, 'BIT sets')
        require(execute72(st) == -1 and processed86.value == 2 and list(statuses86) == [0, 5, 7]
                and any(d[0] == '22003' for d in api.diagnostics(3, st)), 'BIT set failure')
        location(st, 2, 1)
        values86[:] = [1, 1, 0]
        require(execute72(st) == 0 and processed86.value == 3 and list(statuses86) == [0, 0, 0],
                'Retry BIT sets')
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT group_concat(typeof(v)||':'||coalesce(v,'-'),',') "
                 "FROM (SELECT v FROM bits86 ORDER BY rowid)")
        api.ok(api.fetch(st), 3, st, 'Read stored BIT values')
        out86 = C.create_string_buffer(256)
        api.ok(api.get(st, 1, 1, out86, 256, C.byref(L())), 3, st, 'Verify BIT storage')
        require(out86.value == b'integer:1,integer:0,integer:1,integer:1,integer:1,null:-,integer:0,integer:1,integer:1,integer:0',
                f'BIT storage {out86.value}')
    print('PASS checked BIT parameters, deferred retry and NULL, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE ints87(v)')
        command = 'INSERT INTO ints87 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare integer targets')
        stored87 = []
        for target, bits in ((-6, 8), (5, 16), (4, 32), (-5, 64)):
            bound87 = 1 << (bits - 1)
            cases87 = [(-25, L(-bound87), None, -bound87),
                       (-25, L(bound87 - 1), None, bound87 - 1),
                       (-27, UL(bound87), '22003', None),
                       (8, C.c_double(-3.75), None, -3),
                       (7, C.c_float(1.75), None, 1),
                       (8, C.c_double(bound87), '22003', None),
                       (1, str(-bound87).encode(), None, -bound87),
                       (1, str(bound87 - 1).encode(), None, bound87 - 1),
                       (1, str(bound87).encode(), '22001', None),
                       (1, str(-bound87 - 1).encode(), '22001', None),
                       (1, b'1e-99', '22001', None), (1, b'7x', '22018', None),
                       (-8, '0120e-1'.encode('utf-16-le'), None, 12)]
            for typ, value, state, expected in cases87:
                buf = C.create_string_buffer(value) if isinstance(value, bytes) else value
                size = L(len(value) if isinstance(value, bytes) else C.sizeof(buf))
                api.ok(api.param(st, 1, 1, typ, target, len(str(bound87)), 0, C.byref(buf),
                                 C.sizeof(buf), C.byref(size)), 3, st, 'Bind integer target')
                rc = execute72(st)
                if state:
                    require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                            f'Integer target {target} {value!r} expected {state}, got {rc} {api.diagnostics(3, st)}')
                    location(st, 1, 1)
                else:
                    api.ok(rc, 3, st, 'Write integer target')
                    stored87.append(expected)
        marker87, size87 = I(), L(-2)
        api.ok(api.param(st, 1, 1, 1, -5, 19, 0, C.byref(marker87), 4, C.byref(size87)),
               3, st, 'Deferred BIGINT')
        for last87 in (b'8', b'7'):
            require(execute72(st) == 99 and request74(st, C.byref(token)) == 99, 'BIGINT token')
            api.ok(send74(st, b'922337203685477580', 18), 3, st, 'BIGINT prefix')
            api.ok(send74(st, last87, 1), 3, st, 'BIGINT last digit')
            rc = request74(st, C.byref(token))
            if last87 == b'8':
                require(rc == -1 and any(d[0] == '22001' for d in api.diagnostics(3, st)),
                        'Deferred BIGINT overflow')
                location(st, 1, 1)
            else:
                api.ok(rc, 3, st, 'Retry BIGINT')
                stored87.append((1 << 63) - 1)
    with api.handle(3, dbc) as st:
        command = 'INSERT INTO ints87 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare SMALLINT array')
        values87, lengths87 = (I * 3)(-32768, 32768, 7), (L * 3)(4, 4, 4)
        processed87, statuses87 = UL(), (U * 3)()
        for attr, arg in ((SIZE, 3), (STATUS, statuses87), (PROCESSED, C.byref(processed87))):
            api.ok(put(st, attr, arg, 0), 3, st, 'SMALLINT array attribute')
        api.ok(api.param(st, 1, 1, 4, 5, 5, 0, values87, 4, lengths87), 3, st, 'SMALLINT sets')
        require(execute72(st) == -1 and processed87.value == 2 and list(statuses87) == [0, 5, 7]
                and any(d[0] == '22003' for d in api.diagnostics(3, st)), 'SMALLINT overflow')
        location(st, 2, 1)
        stored87.append(-32768)
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT typeof(v)||':'||v FROM ints87 ORDER BY rowid")
        for expected in stored87:
            api.ok(api.fetch(st), 3, st, 'Fetch integer target')
            out87 = C.create_string_buffer(64)
            api.ok(api.get(st, 1, 1, out87, 64, C.byref(L())), 3, st, 'Read integer target')
            require(out87.value == f'integer:{expected}'.encode(), f'Integer storage {out87.value}')
        require(api.fetch(st) == 100, 'Unexpected integer insert')
    print('PASS signed integer parameter limits and storage, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE floats88(v)')
        command = 'INSERT INTO floats88 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare floating targets')
        stored88 = []
        for target in (7, 6, 8):
            precision88 = 7 if target == 7 else 15
            for typ, value, state in ((8, C.c_double(float('nan')), '22003'),
                                      (8, C.c_double(float('inf')), '22003'),
                                      (7, C.c_float(float('-inf')), '22003'),
                                      (8, C.c_double(1e40), '22003' if target == 7 else None),
                                      (8, C.c_double(1e-50), '22003' if target == 7 else None),
                                      (4, I(16777217), None), (7, C.c_float(0.25), None),
                                      (1, b'2.5x', '22018'), (1, b'1\x00x', '22018'),
                                      (1, b'1e9999', '22003'), (1, b'1e-9999', '22003'),
                                      (1, b'1e40', '22003' if target == 7 else None),
                                      (1, b'16777217', None), (-8, '1.25e1'.encode('utf-16-le'), None)):
                buf = C.create_string_buffer(value) if isinstance(value, bytes) else value
                size = L(len(value) if isinstance(value, bytes) else C.sizeof(buf))
                api.ok(api.param(st, 1, 1, typ, target, precision88, 0, C.byref(buf),
                                 C.sizeof(buf), C.byref(size)), 3, st, 'Bind floating target')
                rc = execute72(st)
                if state:
                    require(rc == -1 and any(d[0] == state for d in api.diagnostics(3, st)),
                            f'Floating target {target} {value!r} expected {state}, got {rc}')
                    location(st, 1, 1)
                else:
                    api.ok(rc, 3, st, 'Write floating parameter')
                    n88 = 12.5 if typ == -8 else float(value) if typ == 1 else value.value
                    stored88.append(C.c_float(n88).value if target == 7 else n88)
        marker88, size88 = I(), L(-2)
        api.ok(api.param(st, 1, 1, 1, 7, 7, 0, C.byref(marker88), 4, C.byref(size88)),
               3, st, 'Deferred REAL')
        for last88 in (b'40', b'2'):
            require(execute72(st) == 99 and request74(st, C.byref(token)) == 99, 'REAL token')
            api.ok(send74(st, b'1e', 2), 3, st, 'REAL prefix')
            api.ok(send74(st, last88, len(last88)), 3, st, 'REAL exponent')
            rc = request74(st, C.byref(token))
            if last88 == b'40':
                require(rc == -1 and any(d[0] == '22003' for d in api.diagnostics(3, st)),
                        'Deferred REAL overflow')
                location(st, 1, 1)
            else:
                api.ok(rc, 3, st, 'Retry REAL')
                stored88.append(100)
        size88.value = -1
        api.ok(execute72(st), 3, st, 'NULL REAL')
        stored88.append(None)
    with api.handle(3, dbc) as st:
        command = 'INSERT INTO floats88 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare REAL array')
        values88, lengths88 = (C.c_double * 3)(1.25, 1e40, 7), (L * 3)(8, 8, 8)
        processed88, statuses88 = UL(), (U * 3)()
        for attr, arg in ((SIZE, 3), (STATUS, statuses88), (PROCESSED, C.byref(processed88))):
            api.ok(put(st, attr, arg, 0), 3, st, 'REAL array attribute')
        api.ok(api.param(st, 1, 1, 8, 7, 7, 0, values88, 8, lengths88), 3, st, 'REAL sets')
        require(execute72(st) == -1 and processed88.value == 2 and list(statuses88) == [0, 5, 7]
                and any(d[0] == '22003' for d in api.diagnostics(3, st)), 'REAL overflow')
        location(st, 2, 1)
        stored88.append(1.25)
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT typeof(v),v FROM floats88 ORDER BY rowid')
        for expected in stored88:
            api.ok(api.fetch(st), 3, st, 'Read floating parameter')
            kind88, num88, len88 = C.create_string_buffer(16), C.c_double(), L()
            api.ok(api.get(st, 1, 1, kind88, 16, C.byref(len88)), 3, st, 'Storage class')
            api.ok(api.get(st, 2, 8, C.byref(num88), 8, C.byref(len88)), 3, st, 'Stored number')
            if expected is None:
                require(kind88.value == b'null' and len88.value == -1, 'Missing REAL NULL')
            else:
                require(kind88.value == b'real' and num88.value == expected,
                        f'Floating storage {kind88.value} {num88.value}, expected {expected}')
        require(api.fetch(st) == 100, 'Unexpected floating insert')
    print('PASS REAL FLOAT DOUBLE parameters, precision and deferred retry, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE floats89(id INTEGER PRIMARY KEY,v REAL)')
    for typ, scalar in ((7, C.c_float), (8, C.c_double)):
        width89 = C.sizeof(scalar)
        with api.handle(3, dbc) as st:
            if typ == 8:
                api.exec(st, 'DELETE FROM floats89')
            status89, got89 = (U * 3)(), UL()
            for attr, arg in ((6, 3), (27, 3), (25, status89), (26, C.byref(got89))):
                api.ok(put(st, attr, arg, 0), 3, st, 'Floating bulk attributes')
            api.exec(st, 'SELECT id,v FROM floats89')
            ids89 = (I * 3)(1, 2, 3)
            vals89 = (scalar * 3)(1.25, float('nan'), 3.5)
            lens89 = (L * 3)(width89, width89, width89)
            api.ok(api.bind(st, 1, 4, ids89, 4, None), 3, st, 'Floating IDs')
            api.ok(api.bind(st, 2, typ, vals89, width89, lens89), 3, st, 'Floating batch')
            rc = bulk_op(st, 4)
            require(rc == 1 and list(status89) == [4, 5, 3] and got89.value == 1 and
                    any(d[0] == '22003' for d in api.diagnostics(3, st)),
                    f'Floating batch {typ} returned {rc} {list(status89)}')
            location(st, 2, 2)
        with api.handle(3, dbc) as st:
            api.ok(put(st, 6, 3, 0), 3, st, 'Static floating cursor')
            api.exec(st, 'SELECT id,v FROM floats89 ORDER BY id')
            api.ok(api.fetch(st), 3, st, 'Floating update target')
            raw89, size89 = C.create_string_buffer(width89 + 1), L(width89)
            ptr89 = C.byref(raw89, 1)
            api.ok(api.bind(st, 2, typ, ptr89, width89, C.byref(size89)), 3, st, 'Packed value')
            for number89 in (float('inf'), float('-inf'), 2.5):
                C.memmove(ptr89, C.byref(scalar(number89)), width89)
                rc = position(st, 1, 2, 0)
                if number89 == 2.5:
                    api.ok(rc, 3, st, 'Packed update')
                else:
                    require(rc == -1 and any(d[0] == '22003' for d in api.diagnostics(3, st)),
                            'Nonfinite packed update')
                    location(st, 1, 2)
            size89.value = -2
            for number89 in (float('nan'), 4.5):
                require(position(st, 1, 2, 0) == 99, 'Deferred floating update')
                next82(raw89, 1)
                chunk82(C.byref(scalar(number89)), width89)
                rc = request74(st, C.byref(token))
                if number89 == 4.5:
                    api.ok(rc, 3, st, 'Retry floating update')
                else:
                    require(rc == -1 and any(d[0] == '22003' for d in api.diagnostics(3, st)),
                            'Deferred nonfinite update')
                    location(st, 1, 2)
        with api.handle(3, dbc) as st:
            api.exec(st, 'SELECT v FROM floats89 ORDER BY id')
            api.ok(api.fetch(st), 3, st, 'Read floating update')
            out89 = C.c_double()
            api.ok(api.get(st, 1, 8, C.byref(out89), 8, C.byref(L())), 3, st, 'Stored update')
            require(out89.value == 4.5 and api.fetch(st) == 100, 'Unexpected floating rows')
        with api.handle(3, dbc) as st:
            command = 'INSERT INTO floats89(v) VALUES(?)'
            api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare packed parameter')
            C.memmove(ptr89, C.byref(scalar(float('nan'))), width89)
            size89.value = width89
            api.ok(api.param(st, 1, 1, typ, 12, 32, 0, ptr89, width89, C.byref(size89)),
                   3, st, 'Packed parameter')
            require(execute72(st) == -1 and any(d[0] == '22003' for d in api.diagnostics(3, st)),
                    'Nonfinite parameter passed through')
            location(st, 1, 1)
            size89.value = -1
            api.ok(execute72(st), 3, st, 'NULL ignores nonfinite buffer')
        with api.handle(3, dbc) as st:
            api.exec(st, 'SELECT id FROM floats89 WHERE v IS NULL')
            api.ok(api.fetch(st), 3, st, 'Explicit NULL row')
            require(api.fetch(st) == 100, 'Extra NULL row')
    print('PASS finite floating bulk and positioned writes, StepAPI', step)
    class Packed90(C.Structure):
        _pack_ = 1
        _fields_ = [('guard', C.c_ubyte), ('key', L), ('kl', L), ('v', I), ('vl', L),
                    ('day', S * 3), ('dl', L), ('tail', C.c_ubyte)]
    rows90 = (Packed90 * 2)()
    def addr90(name):
        return C.cast(C.byref(rows90, getattr(Packed90, name).offset), C.POINTER(L))
    cols90 = ((1, -25, -5, 'key', 'kl', 8), (2, 4, 4, 'v', 'vl', 4), (3, 91, 91, 'day', 'dl', 6))
    for index90, rec90 in enumerate(rows90):
        rec90.guard, rec90.tail = 123, 234
        rec90.key, rec90.kl = 4294967297 + index90, 8
        rec90.v, rec90.vl = -111, -1 if index90 else 4
        rec90.day[:], rec90.dl = [2024, 2, 28 + index90], 6
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE packed90(id INTEGER PRIMARY KEY,v INTEGER,d TEXT)')
        command = 'INSERT INTO packed90 VALUES(?,?,?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare packed array')
        for attr, arg in ((SIZE, 2), (BIND_TYPE, C.sizeof(Packed90))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Packed parameter attributes')
        for col, typ, target, name, length, width in cols90:
            api.ok(api.param(st, col, 1, typ, target, 19, 0, addr90(name), width, addr90(length)),
                   3, st, 'Packed parameter')
        api.ok(execute72(st), 3, st, 'Insert packed parameters')
    with api.handle(3, dbc) as st:
        for attr, arg in ((6, 3), (27, 2), (5, C.sizeof(Packed90))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Packed row attributes')
        api.exec(st, 'SELECT id,v,d FROM packed90 ORDER BY id')
        for col, typ, target, name, length, width in cols90:
            api.ok(api.bind(st, col, typ, addr90(name), width, addr90(length)), 3, st, 'Packed column')
        for rec90 in rows90:
            rec90.key = rec90.v = rec90.kl = rec90.vl = rec90.dl = 99
            rec90.day[:] = [0, 0, 0]
        api.ok(api.fetch(st), 3, st, 'Fetch packed rows')
        for index90, rec90 in enumerate(rows90):
            require((rec90.guard, rec90.tail, rec90.kl, rec90.dl) == (123, 234, 8, 6) and
                    rec90.key == 4294967297 + index90 and rec90.day[:] == [2024, 2, 28 + index90]
                    and rec90.vl == (-1 if index90 else 4), 'Packed fetch or guards')
        require(rows90[0].v == -111, 'Packed integer')
        rows90[1].v, rows90[1].vl, rows90[1].day[2] = 222, 4, 27
        api.ok(position(st, 2, 2, 0), 3, st, 'Packed update')
        rows90[0].vl = -2
        require(position(st, 1, 2, 0) == 99, 'Packed deferred update')
        next82(rows90, Packed90.v.offset)
        chunk82(C.byref(I(333)), 4)
        api.ok(request74(st, C.byref(token)), 3, st, 'Finish packed update')
        require(rows90[0].vl == -2 and rows90[0].v == -111 and
                all((r.guard, r.tail) == (123, 234) for r in rows90), 'Packed input changed')
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT count(*) FROM packed90 WHERE (id=4294967298 AND v=222 AND d='2024-02-27') OR (id=4294967297 AND v=333)")
        api.ok(api.fetch(st), 3, st, 'Check packed update')
        count90 = I()
        api.ok(api.get(st, 1, 4, C.byref(count90), 4, C.byref(L())), 3, st, 'Packed update count')
        require(count90.value == 2, 'Missing packed update')
    print('PASS packed parameters, indicators, fetch and update, StepAPI', step)
    class Wide91(C.Structure):
        _pack_ = 1
        _fields_ = [('guard', C.c_ubyte), ('data', C.c_ubyte * 24), ('length', L),
                    ('tail', C.c_ubyte)]
    wide91 = Wide91()
    wide91.guard, wide91.tail = 123, 234
    ptr91 = C.byref(wide91, Wide91.data.offset)
    len91 = C.cast(C.byref(wide91, Wide91.length.offset), C.POINTER(L))
    samples91 = ['Ж😀', 'А\0Б', '', None]
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE wide91(id INTEGER PRIMARY KEY,v TEXT)')
        command = 'INSERT INTO wide91(v) VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare packed Unicode')
        api.ok(api.param(st, 1, 1, -8, -9, 12, 0, ptr91, 24, len91), 3, st, 'Packed Unicode input')
        for idx91, sample91 in enumerate(samples91):
            raw91 = (sample91 or '').encode('utf-16-le')
            C.memset(ptr91, 0, 24)
            C.memmove(ptr91, raw91, len(raw91))
            wide91.length = -1 if sample91 is None else -3 if idx91 == 0 else len(raw91)
            api.ok(execute72(st), 3, st, 'Insert packed Unicode')
    def check91(sample):
        raw = (sample or '').encode('utf-16-le')
        require(wide91.length == (-1 if sample is None else len(raw)) and
                bytes(wide91.data[:len(raw)+2]) == raw + b'\0\0' and
                (wide91.guard, wide91.tail) == (123, 234), f'Packed Unicode {sample!r}')
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Packed Unicode cursor')
        api.exec(st, 'SELECT id,v FROM wide91 ORDER BY id')
        api.ok(api.bind(st, 2, -8, ptr91, 24, len91), 3, st, 'Bind packed Unicode')
        for idx91, sample91 in enumerate(samples91):
            C.memset(ptr91, 165, 24)
            api.ok(api.fetch(st), 3, st, 'Fetch packed Unicode')
            check91(sample91)
            if idx91 == 0:
                raw91 = 'Я😀'.encode('utf-16-le')
                C.memmove(ptr91, raw91, len(raw91))
                api.ok(position(st, 1, 2, 0), 3, st, 'Update packed Unicode')
                samples91[0] = 'Я😀'
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT v FROM wide91 ORDER BY id')
        for sample91 in samples91:
            api.ok(api.fetch(st), 3, st, 'Read packed Unicode')
            C.memset(ptr91, 165, 24)
            wide91.length = 777
            api.ok(api.get(st, 1, -8, ptr91, 24, len91), 3, st, 'Get packed Unicode')
            check91(sample91)
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Packed bookmark cursor')
        api.ok(put(st, 12, 2, 0), 3, st, 'Packed variable bookmark')
        api.exec(st, 'SELECT id,v FROM wide91 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Fetch packed bookmark')
        for col, typ, sizes, lengths, raw in (
                (0, -2, (3, 5), (8, 5), bytes(L(1))),
                (2, -8, (5, 6), (6, 4), samples91[0].encode('utf-16-le'))):
            result91 = b''
            for part, capacity in enumerate(sizes):
                C.memset(ptr91, 165, 24)
                wide91.length = 777
                rc = api.get(st, col, typ, ptr91, capacity, len91)
                require(rc == 1 - part and wide91.length == lengths[part],
                        f'Packed chunk {col}/{part} {rc} length {wide91.length}')
                used = capacity if col == 0 else capacity // 2 * 2 - 2
                result91 += bytes(wide91.data[:used])
                if col:
                    require(bytes(wide91.data[used:used+2]) == b'\0\0', 'Packed terminator')
                    used += 2
                require(wide91.data[used] == 165 and wide91.tail == 234, 'Packed chunk guard')
            require(result91 == raw, f'Packed chunks {result91!r}')
    print('PASS packed Unicode and SQLGetData lengths, StepAPI', step)
    invalid92 = [(b'\x00\xd8', '22018'), (b'\x00\xdc', '22018'),
                 (b'\x00\xd8A\0', '22018'), (b'\0\0\x00\xdc', '22018'),
                 (b'A\0B', 'HY090')]
    good92 = 'Ж😀'.encode('utf-16-le')
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE wide92(id INTEGER PRIMARY KEY,v TEXT)')
        command = 'INSERT INTO wide92(v) VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare Unicode validation')
        buf92, size92 = C.create_string_buffer(16), L()
        api.ok(api.param(st, 1, 1, -8, -9, 8, 0, buf92, 16, C.byref(size92)),
               3, st, 'Unicode validation parameter')
        for raw92, state92 in invalid92:
            buf92.raw = raw92
            size92.value = len(raw92)
            rc = execute72(st)
            require(rc == -1 and any(d[0] == state92 for d in api.diagnostics(3, st)),
                    f'Invalid Unicode {raw92!r} expected {state92}, got {rc}')
            location(st, 1, 1)
        buf92.raw = good92
        size92.value = -3
        api.ok(execute72(st), 3, st, 'Unicode retry')
        size92.value = -2
        for raw92, state92 in invalid92 + [(good92, None)]:
            require(execute72(st) == 99, 'Deferred Unicode parameter')
            next82(buf92, 0)
            for byte92 in raw92:
                chunk82(bytes([byte92]), 1)
            rc = request74(st, C.byref(token))
            if state92:
                require(rc == -1 and any(d[0] == state92 for d in api.diagnostics(3, st)),
                        f'Deferred Unicode expected {state92}, got {rc}')
                location(st, 1, 1)
            else:
                api.ok(rc, 3, st, 'Byte-wise Unicode retry')
    with api.handle(3, dbc) as st:
        api.ok(put(st, 6, 3, 0), 3, st, 'Static Unicode validation')
        api.exec(st, 'SELECT id,v FROM wide92 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Unicode validation row')
        api.ok(api.bind(st, 2, -8, buf92, 16, C.byref(size92)), 3, st, 'Bind Unicode validation')
        for raw92, state92 in invalid92:
            buf92.raw = raw92
            size92.value = len(raw92)
            rc = position(st, 1, 2, 0)
            require(rc == -1 and any(d[0] == state92 for d in api.diagnostics(3, st)),
                    f'Unicode update expected {state92}, got {rc}')
            location(st, 1, 2)
        size92.value = -2
        require(position(st, 1, 2, 0) == 99, 'Deferred Unicode column')
        next82(buf92, 0)
        chunk82(b'\x00\xd8', 2)
        require(request74(st, C.byref(token)) == -1 and
                any(d[0] == '22018' for d in api.diagnostics(3, st)), 'Incomplete surrogate')
        location(st, 1, 2)
    with api.handle(3, dbc) as st:
        got92, status92 = UL(), (U * 3)()
        for attr, arg in ((6, 3), (27, 3), (25, status92), (26, C.byref(got92))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Unicode bulk attributes')
        api.exec(st, 'SELECT id,v FROM wide92')
        ids92 = (I * 3)(3, 4, 5)
        values92 = C.create_string_buffer(24)
        values92.raw = good92 + b'\0\0' + b'\x00\xdc' + bytes(6) + good92 + b'\0\0'
        lengths92 = (L * 3)(-3, -3, -3)
        api.ok(api.bind(st, 1, 4, ids92, 4, None), 3, st, 'Unicode row keys')
        api.ok(api.bind(st, 2, -8, values92, 8, lengths92), 3, st, 'Unicode row text')
        require(bulk_op(st, 4) == 1 and list(status92) == [4, 5, 3] and got92.value == 1 and
                any(d[0] == '22018' for d in api.diagnostics(3, st)), 'Unicode bulk error')
        location(st, 2, 2)
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT hex(v) FROM wide92 ORDER BY id')
        for _ in range(3):
            api.ok(api.fetch(st), 3, st, 'Check Unicode storage')
            out92 = C.create_string_buffer(32)
            api.ok(api.get(st, 1, 1, out92, 32, C.byref(L())), 3, st, 'Read Unicode bytes')
            require(out92.value == 'Ж😀'.encode().hex().upper().encode(), 'Changed Unicode value')
        require(api.fetch(st) == 100, 'Invalid Unicode was stored')
    print('PASS Unicode input validation and byte-wise retry, StepAPI', step)
    bad93 = ('80', 'C080', 'C2', 'E08080', 'EDA080', 'F0808080', 'F4908080',
             'F5808080', 'F09F98', 'E228A1', '4100FF')
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT ' + ','.join(f"CAST(X'{h}' AS TEXT)" for h in bad93))
        api.ok(api.fetch(st), 3, st, 'Read malformed UTF-8')
        for col, h in enumerate(bad93, 1):
            buf93, len93 = C.create_string_buffer(b'unchanged', 32), L(777)
            rc = api.get(st, col, -8, buf93, 32, C.byref(len93))
            require(rc == -1 and any(d[0] == '22018' for d in api.diagnostics(3, st)),
                    f'UTF-8 {h} expected 22018, got {rc} length {len93.value}')
            require(buf93.value == b'unchanged' and len93.value == 777, 'UTF-8 error changed output')
            api.ok(api.get(st, col, -2, buf93, 32, C.byref(len93)), 3, st, 'Retry UTF-8 as binary')
            require(buf93.raw[:len93.value] == bytes.fromhex(h), f'Binary retry changed {h}')
    with api.handle(3, dbc) as st:
        valid93 = 'A\0\x7f\x80\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff'
        api.exec(st, f"SELECT CAST(X'{valid93.encode().hex()}' AS TEXT)")
        api.ok(api.fetch(st), 3, st, 'Read Unicode boundaries')
        buf93, len93 = C.create_string_buffer(64), L()
        api.ok(api.get(st, 1, -8, buf93, 64, C.byref(len93)), 3, st, 'Unicode boundaries')
        require(buf93.raw[:len93.value] == valid93.encode('utf-16-le'), 'Wrong Unicode boundaries')
    with api.handle(3, dbc) as st:
        got93, status93, sizes93 = UL(), (U * 4)(), (L * 4)(777, 777, 777, 777)
        data93 = C.create_string_buffer(b'Z' * 64, 64)
        for attr, arg in ((27, 4), (25, status93), (26, C.byref(got93))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Unicode fetch attributes')
        api.ok(api.bind(st, 1, -8, data93, 16, sizes93), 3, st, 'Bind Unicode batch')
        api.exec(st, "SELECT 'A' UNION ALL SELECT CAST(X'EDA080' AS TEXT) UNION ALL SELECT NULL "
                     "UNION ALL SELECT CAST(X'4100FF' AS TEXT) UNION ALL SELECT 'B'")
        require(api.fetch(st) == 1 and got93.value == 4 and list(status93) == [0, 5, 0, 5],
                f'Unicode batch {list(status93)}')
        require(list(sizes93) == [2, 777, -1, 777] and data93.raw[16:32] == b'Z' * 16
                and data93.raw[48:] == b'Z' * 16, 'Malformed UTF-8 changed row buffers')
        for rec, slot in enumerate((2, 4), 1):
            row = L()
            require(field(3, st, rec, -1248, C.byref(row), 0, None) == 0 and row.value == slot,
                    f'Unicode diagnostic {rec} row {row.value}')
        require(api.fetch(st) == 0 and got93.value == 1 and data93.raw[:2] == b'B\0',
                'Unicode fetch continuation')
    print('PASS strict UTF-8 to Unicode, boundaries and row errors, StepAPI', step)
    samples94 = [b"X'4142'", b'AB', b"x'00ff'", b'\x00\xff', b"X'GG'", b"X''", b'',
                 b"X'41'\0tail", b'\xd0\x96\xf0\x9f\x98\x80']
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE binary94(id INTEGER PRIMARY KEY,v)')
        api.exec(st, "INSERT INTO binary94(v) VALUES('X''4142'''),(X'4142'),('x''00ff'''),"
                 "(X'00FF'),('X''GG'''),('X'''''),(X''),(CAST(X'5827343127007461696C' AS TEXT)),"
                 "(CAST(X'D096F09F9880' AS TEXT))")
    for cursor94 in (0, 3):
        for cap94 in (0, 1, 3):
            with api.handle(3, dbc) as st:
                for attr, arg in ((6, cursor94), (3, cap94)):
                    api.ok(put(st, attr, arg, 0), 3, st, 'Binary length attributes')
                api.exec(st, 'SELECT v FROM binary94 ORDER BY id')
                for src94 in samples94:
                    api.ok(api.fetch(st), 3, st, 'Fetch binary source')
                    expected94 = src94[:cap94 or None]
                    got94 = b''
                    while True:
                        buf94, size94 = C.create_string_buffer(b'ZZZ', 3), L(777)
                        rc = api.get(st, 1, -2, buf94, 2, C.byref(size94))
                        left94 = len(expected94) - len(got94)
                        require(rc == int(left94 > 2) and size94.value == left94,
                                f'Binary {src94!r} cap {cap94} expected {left94}, got {rc}/{size94.value}')
                        require(buf94.raw[2] == 90, 'Binary guard overwritten')
                        got94 += buf94.raw[:min(2, left94)]
                        if rc == 0:
                            break
                    require(got94 == expected94, f'Binary {src94!r} changed to {got94!r}')
                    require(api.get(st, 1, -2, buf94, 2, C.byref(size94)) == 100, 'Binary hidden tail')
    with api.handle(3, dbc) as st:
        values94, sizes94 = C.create_string_buffer(16 * 9), (L * 9)()
        api.ok(put(st, 27, 9, 0), 3, st, 'Binary rowset')
        api.ok(api.bind(st, 1, -2, values94, 16, sizes94), 3, st, 'Bind binary rowset')
        api.exec(st, 'SELECT v FROM binary94 ORDER BY id')
        require(api.fetch(st) == 0, 'Binary rowset conversion')
        for i94, src94 in enumerate(samples94):
            require(sizes94[i94] == len(src94) and
                    values94.raw[16*i94:16*i94+sizes94[i94]] == src94, f'Binary row {i94}')
    with api.handle(3, dbc) as st, api.handle(3, dbc) as writer:
        api.ok(put(st, 6, 3, 0), 3, st, 'Static binary cursor')
        api.exec(st, 'SELECT id,v FROM binary94 WHERE id=2')
        api.ok(api.fetch(st), 3, st, 'Fetch binary key')
        buf94, size94 = C.create_string_buffer(16), L()
        for sql94, expected94 in ((None, b'AB'), ("'X''4142'''", b"X'4142'"), ("X'4142'", b'AB')):
            if sql94:
                api.exec(writer, f'UPDATE binary94 SET v={sql94} WHERE id=2')
                api.ok(position(st, 1, 1, 0), 3, st, 'Refresh storage class')
            api.ok(api.get(st, 2, -2, buf94, 16, C.byref(size94)), 3, st, 'Read storage class')
            require(buf94.raw[:size94.value] == expected94, 'Stale binary cache after refresh')
    print('PASS binary text and BLOB distinction, caps and chunks, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE hex95(v)')
        command = 'INSERT INTO hex95 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare hex input')
        expected95 = []
        for target in (-2, -3, -4):
            for typ, codec in ((1, 'ascii'), (-8, 'utf-16-le')):
                buf95, size95 = C.create_string_buffer(32), L()
                api.ok(api.param(st, 1, 1, typ, target, 2, 0, buf95, 32, C.byref(size95)),
                       3, st, 'Bind hex input')
                for src95, result95 in [('4142', '4142'), ('00fF', '00FF'), ('ABC', 'AB'),
                                        ('01GG', '22018'), ('0\x00', '22018'),
                                        ('010203', '22001'), ('', ''), ('ab', 'AB')]:
                    raw95 = src95.encode(codec)
                    C.memset(buf95, 0, 32)
                    C.memmove(buf95, raw95, len(raw95))
                    size95.value = -3 if src95 == '00fF' else len(raw95)
                    rc = execute72(st)
                    if result95 in ('22018', '22001'):
                        require(rc == -1 and any(d[0] == result95 for d in api.diagnostics(3, st)),
                                f'Hex {src95!r} expected {result95}, got {rc}')
                        location(st, 1, 1)
                    else:
                        api.ok(rc, 3, st, 'Write hex input')
                        expected95.append('blob:' + result95)
                    require(buf95.raw[:len(raw95)] == raw95, 'Converted application buffer in place')
                size95.value = -2
                require(execute72(st) == 99, 'Deferred hex input')
                next82(buf95, 0)
                for byte95 in 'aB01'.encode(codec):
                    chunk82(bytes([byte95]), 1)
                api.ok(request74(st, C.byref(token)), 3, st, 'Finish deferred hex')
                expected95.append('blob:AB01')
                size95.value = -1
                api.ok(execute72(st), 3, st, 'NULL hex input')
                expected95.append('null:')
        raw95, size95 = C.create_string_buffer(b'4142'), L(4)
        api.ok(api.param(st, 1, 1, -2, -3, 4, 0, raw95, 4, C.byref(size95)), 3, st, 'Raw binary')
        api.ok(execute72(st), 3, st, 'Write raw binary')
        expected95.append('blob:34313432')
    with api.handle(3, dbc) as st:
        command = 'INSERT INTO hex95(v) SELECT ? WHERE ?=1'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare mixed hex input')
        first95, len95 = C.create_string_buffer(8), L(4)
        second95, deferred95 = I(1), L(-2)
        api.ok(api.param(st, 1, 1, 1, -3, 2, 0, first95, 8, C.byref(len95)), 3, st, 'First hex')
        api.ok(api.param(st, 2, 1, 4, 4, 10, 0, C.byref(second95), 4, C.byref(deferred95)),
               3, st, 'Deferred second parameter')
        for src95 in (b'41\x00F', b'4142'):
            first95.raw = src95
            require(execute72(st) == 99, 'Mixed hex token')
            next82(second95, 0)
            chunk82(C.byref(second95), 4)
            rc = request74(st, C.byref(token))
            if src95 == b'4142':
                api.ok(rc, 3, st, 'Mixed hex retry')
                expected95.append('blob:4142')
            else:
                require(rc == -1 and any(d[0] == '22018' for d in api.diagnostics(3, st)),
                        f'Mixed hex input lost explicit length, rc={rc}')
                location(st, 1, 1)
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT typeof(v)||':'||hex(v) FROM hex95 ORDER BY rowid")
        for expected in expected95:
            api.ok(api.fetch(st), 3, st, 'Fetch hex input')
            out95 = C.create_string_buffer(64)
            api.ok(api.get(st, 1, 1, out95, 64, C.byref(L())), 3, st, 'Read hex input')
            require(out95.value == expected.encode(), f'Hex storage {out95.value}, expected {expected}')
        require(api.fetch(st) == 100, 'Unexpected hex insert')
    print('PASS hexadecimal parameters, deferred input and raw bytes, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE raw96(v)')
        command = 'INSERT INTO raw96 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare raw binary')
        expected96 = []
        buf96 = C.create_string_buffer(b'AB\0\xffZ', 5)
        for target in (-2, -3, -4):
            for typ in (-2, 99):
                size96 = L()
                api.ok(api.param(st, 1, 1, typ, target, 4, 0, buf96, 5, C.byref(size96)),
                       3, st, 'Bind raw binary')
                for n96 in (5, (1 << 32) + 1, 4, 0, -1, -3):
                    size96.value = n96
                    rc = execute72(st)
                    if n96 > 4:
                        require(rc == -1 and any(d[0] == '22001' for d in api.diagnostics(3, st)),
                                f'Binary length {n96} expected 22001, got {rc}')
                        location(st, 1, 1)
                    else:
                        api.ok(rc, 3, st, 'Raw binary retry')
                        expected96.append({4: 'blob:414200FF', 0: 'blob:', -1: 'null:', -3: 'blob:4142'}[n96])
                for n96 in (-2, -105):
                    size96.value = n96
                    require(execute72(st) == 99, 'Raw binary request')
                    next82(buf96, 0)
                    chunk82(b'AB\0', 3)
                    rc = send74(st, b'\xffZ', 2)
                    require(rc == -1 and any(d[0] == '22001' for d in api.diagnostics(3, st)),
                            f'Overlong binary chunk {rc}')
                    location(st, 1, 1)
                size96.value = -104
                require(execute72(st) == 99, 'Raw binary retry request')
                next82(buf96, 0)
                chunk82(buf96, 4)
                api.ok(request74(st, C.byref(token)), 3, st, 'Finish raw binary')
                expected96.append('blob:414200FF')
                api.ok(api.param(st, 1, 1, typ, target, 4, 0, buf96, 5, None), 3, st, 'Implicit binary length')
                api.ok(execute72(st), 3, st, 'Binary without length pointer')
                expected96.append('blob:4142')
        api.ok(api.param(st, 1, 1, -2, -4, 0, 0, buf96, 5, C.byref(size96)),
               3, st, 'Unspecified binary limit')
        for length96, hex96 in ((1, '41'), (-3, '4142'), (5, '414200FF5A')):
            size96.value = length96
            api.ok(execute72(st), 3, st, 'Reuse binary buffer')
            expected96.append('blob:' + hex96)
        size96.value = -2
        require(execute72(st) == 99, 'Unspecified binary size request')
        next82(buf96, 0)
        chunk82(buf96, 5)
        chunk82(b'\0', 1)
        api.ok(request74(st, C.byref(token)), 3, st, 'Deferred binary exceeds token size')
        expected96.append('blob:414200FF5A00')
    with api.handle(3, dbc) as st:
        command = 'INSERT INTO raw96 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare raw binary array')
        vals96 = C.create_string_buffer(b'ABCD1234WXYZ', 12)
        lens96, processed96, statuses96 = (L * 3)(1, 4, 2), UL(), (U * 3)()
        for attr, arg in ((SIZE, 3), (STATUS, statuses96), (PROCESSED, C.byref(processed96))):
            api.ok(put(st, attr, arg, 0), 3, st, 'Raw array attribute')
        api.ok(api.param(st, 1, 1, -2, -3, 3, 0, vals96, 4, lens96), 3, st, 'Raw sets')
        require(execute72(st) == -1 and processed96.value == 2 and list(statuses96) == [0, 5, 7]
                and any(d[0] == '22001' for d in api.diagnostics(3, st)), 'Binary set failure')
        location(st, 2, 1)
        lens96[1] = 3
        require(execute72(st) == 0 and list(statuses96) == [0, 0, 0], 'Retry raw sets')
        expected96.extend(['blob:41', 'blob:41', 'blob:313233', 'blob:5758'])
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT typeof(v)||':'||hex(v) FROM raw96 ORDER BY rowid")
        for expected in expected96:
            api.ok(api.fetch(st), 3, st, 'Fetch raw binary')
            out96 = C.create_string_buffer(64)
            api.ok(api.get(st, 1, 1, out96, 64, C.byref(L())), 3, st, 'Read raw binary')
            require(out96.value == expected.encode(), f'Binary storage {out96.value}, expected {expected}')
        require(api.fetch(st) == 100, 'Unexpected binary insert')
    print('PASS raw binary limits, indicators and array retry, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE text97(v)')
        command = 'INSERT INTO text97 VALUES(?)'
        api.ok(prepare72(st, textbuf(command, 'W'), -3), 3, st, 'Prepare text lengths')
        for typ, unit, data in ((1, 1, b'A\0B'), (-8, 2, 'A\0B'.encode('utf-16-le'))):
            buf97 = C.create_string_buffer(data, len(data) + unit)
            size97 = L((1 << 32) + unit)
            api.ok(api.param(st, 1, 1, typ, 12, 16, 0, buf97, C.sizeof(buf97), C.byref(size97)),
                   3, st, 'Bind text lengths')
            rc = execute72(st)
            require(rc == -1 and any(d[0] == '22001' for d in api.diagnostics(3, st)),
                    f'Text length overflow {typ} expected 22001, got {rc}')
            location(st, 1, 1)
            for length in (unit, len(data), -3, 0):
                size97.value = length
                api.ok(execute72(st), 3, st, 'Retry text length')
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT typeof(v)||':'||hex(v) FROM text97 ORDER BY rowid")
        for expected in (b'text:41', b'text:410042', b'text:41', b'text:') * 2:
            api.ok(api.fetch(st), 3, st, 'Fetch text length')
            out97 = C.create_string_buffer(64)
            api.ok(api.get(st, 1, 1, out97, 64, C.byref(L())), 3, st, 'Read text length')
            require(out97.value == expected, f'Text storage {out97.value}, expected {expected}')
        require(api.fetch(st) == 100, 'Unexpected text insert')
    print('PASS text length overflow and retry, StepAPI', step)
    stride = C.sizeof(Record)
    for key in (5, 18):
        require(setlegacy(dbc, key, limit) == 0, 'Set wide stride')
        out, width = UL(), I()
        require(getdbc(dbc, key, C.byref(out), C.sizeof(out), C.byref(width)) == 0 and
                out.value == limit and width.value == C.sizeof(out), 'Connection stride width')
        require(setdbc(dbc, key, stride, 0) == 0, 'Set record stride')
    require(setlegacy(dbc, 9, 2) == 0, 'Set extended batch size')
    for invalid in (0, 1 << 32):
        require(setdbc(dbc, 9, invalid, 0) == -1, 'Invalid batch accepted')
    with api.handle(3, dbc) as st:
        for key, expected in ((5, stride), (18, stride), (9, 2)):
            out = UL(-1)
            require(getlegacy(dbc, key, C.byref(out)) == 0 and out.value == expected,
                    'Legacy connection array option')
            require(setlegacy(dbc, key, int(key == 9)) == 0, 'Restore array defaults')
            require(option(st, key, C.byref(out)) == 0 and out.value == expected,
                    'Inherited legacy array option')
            read(key, expected)
        read(27, 1)
        records = (Record * 2)()
        rows, status = UL(), (U * 2)()
        for rec in records:
            rec.guard = 777
        api.ok(api.bind(st, 1, 4, C.byref(records), 4, C.cast(C.byref(records, Record.length.offset), C.POINTER(L))),
               3, st, 'Bind extended records')
        api.exec(st, 'SELECT 11 UNION ALL SELECT 22 UNION ALL SELECT 33')
        require(extended(st, 1, 0, C.byref(rows), status) == 0 and rows.value == 2 and
                list(status) == [0, 0], 'First extended batch')
        require([(r.value, r.guard, r.length) for r in records] == [(11, 777, 4), (22, 777, 4)],
                'Row stride or indicator stride')
        require(extended(st, 1, 0, C.byref(rows), status) == 0 and rows.value == 1 and
                list(status) == [0, 3] and records[0].value == 33, 'Last extended batch')
    with api.handle(3, dbc) as st:
        read(9, 1)
        for key in (5, 18):
            read(key, 0)
            require(setopt(st, key, limit) == 0, 'Legacy stride setter')
            read(key, limit)
    print('PASS extended array defaults, StepAPI', step)


    for kind in (0, 3):
        with api.handle(3, dbc) as st:
            api.ok(put(st, 6, kind, 0), 3, st, 'Cursor type')
            api.ok(put(st, 27, 2, 0), 3, st, 'Cursor array')
            data, sizes = (I * 2)(), (L * 2)()
            api.ok(api.bind(st, 1, 4, data, 4, sizes), 3, st, 'Cursor data')
            api.exec(st, 'SELECT 10 UNION ALL SELECT 20 UNION ALL SELECT 30')
            read(14, 0)
            api.ok(api.fetch(st), 3, st, 'First cursor batch')
            read(14, 1)
            if kind == 3:
                api.ok(position(st, 2, 0, 0), 3, st, 'Select row 2')
                read(14, 2)
            api.ok(api.fetch(st), 3, st, 'Partial cursor batch')
            read(14, 3)
            require(api.fetch(st) == 100, 'Expected end of rows')
            read(14, 0)
            if kind == 3:
                require(scroll(st, 5, 0) == 100, 'Expected before start')
                read(14, 0)
                api.ok(scroll(st, 2, 0), 3, st, 'Recover first')
                read(14, 1)

    with api.handle(3, dbc) as st, api.handle(3, dbc) as writer:
        api.exec(writer, 'CREATE TEMP TABLE snapshot48(v INTEGER)')
        api.exec(writer, 'INSERT INTO snapshot48 VALUES(7),(8)')
        api.ok(put(st, 6, 0, 0), 3, st, 'Forward cursor')
        read(-2, 0)
        require(put(st, -2, 1, 0) == 0, 'Insensitive request changed')
        read(-2, 1)
        value, length = I(), L()
        api.ok(api.bind(st, 1, 4, C.byref(value), 4, C.byref(length)), 3, st, 'Snapshot bind')
        api.exec(st, 'SELECT v FROM snapshot48')
        api.exec(writer, 'UPDATE snapshot48 SET v=99')
        api.ok(api.fetch(st), 3, st, 'Snapshot fetch')
        require(value.value == 7, 'Insensitive cursor changed')
    print('PASS cursor row numbers, legacy widths and insensitive snapshot, StepAPI', step)
    with api.handle(3, dbc) as st, api.handle(3, dbc) as writer:
        api.exec(writer, 'CREATE TEMP TABLE refresh53(id INTEGER PRIMARY KEY, v INTEGER)')
        api.exec(writer, 'INSERT INTO refresh53 VALUES(1,11),(2,22),(3,33)')
        status, rows = (U * 2)(), UL()
        for key, arg in ((6, 3), (27, 2), (25, status), (26, C.byref(rows))):
            api.ok(put(st, key, arg, 0), 3, st, 'Refresh setup')
        data, sizes = (I * 2)(), (L * 2)()
        api.ok(api.bind(st, 1, 4, data, 4, sizes), 3, st, 'Refresh bind')
        api.exec(st, 'SELECT v,id FROM refresh53 ORDER BY id')
        api.ok(api.fetch(st), 3, st, 'Initial rows')
        require(list(data) == [11, 22], 'Initial values')
        api.exec(writer, 'UPDATE refresh53 SET v=222 WHERE id=2')
        api.ok(position(st, 2, 1, 0), 3, st, 'Refresh second')
        read(14, 2)
        v, n = I(), L()
        api.ok(api.get(st, 1, 4, C.byref(v), 4, C.byref(n)), 3, st, 'Refresh get')
        require(list(data) == [11, 222] and v.value == 222, 'Stale single refresh')
        api.exec(writer, 'DELETE FROM refresh53 WHERE id=1')
        api.exec(writer, 'INSERT INTO refresh53 VALUES(0,99)')
        api.ok(position(st, 0, 1, 0), 3, st, 'Refresh batch')
        read(14, 2)
        require(list(status) == [1, 0] and rows.value == 2 and list(data) == [11, 222], 'Deleted slot')
        api.exec(writer, 'INSERT INTO refresh53 VALUES(1,999)')
        data[0] = -777
        api.ok(scroll(st, 2, 0), 3, st, 'Return to deleted slot')
        require(list(status) == [1, 0] and data[0] == -777, 'Deleted row resurrected')
        require(api.get(st, 1, 4, C.byref(v), 4, C.byref(n)) == -1, 'Stale SQLGetData')
        for op in (1, 2, 3):
            require(position(st, 1, op, 0) == -1, 'Deleted slot accepted')
        api.ok(position(st, 0, 1, 0), 3, st, 'Refresh around deleted row')
        require(list(status) == [1, 0] and data[1] == 222, 'Deleted marker lost')
        api.ok(position(st, 2, 0, 0), 3, st, 'Position on live row')
        require(api.get(st, 1, 4, C.byref(v), 4, C.byref(n)) == 0 and v.value == 222,
                'Live neighbour changed')
        with api.handle(3, dbc) as verify:
            api.exec(verify, 'SELECT v FROM refresh53 WHERE id=1')
            api.ok(api.fetch(verify), 3, verify, 'Find replacement')
            require(api.get(verify, 1, 4, C.byref(v), 4, C.byref(n)) == 0 and v.value == 999,
                    'Replacement was modified')
        print('PASS deleted slot and reused key, StepAPI', step)
        api.ok(api.fetch(st), 3, st, 'Refresh remainder')
        require(rows.value == 1 and data[0] == 33, 'Refresh changed membership')

    print('PASS keyed refresh, StepAPI', step)
    with api.handle(3, dbc) as writer:
        api.exec(writer, 'CREATE TEMP TABLE pair53(a TEXT,b INTEGER,v TEXT,z BLOB,'
                         'PRIMARY KEY(a,b)) WITHOUT ROWID')
        api.exec(writer, "INSERT INTO pair53 VALUES('a',1,'first',X'01'),('a',2,'other',NULL)")
        with api.handle(3, dbc) as st:
            api.ok(put(st, 6, 3, 0), 3, st, 'Static pair')
            api.ok(put(st, 7, 1, 0), 3, st, 'Read-only cursor')
            api.ok(put(st, -2, 0, 0), 3, st, 'Allow explicit refresh on read-only cursor')
            read(7, 1)
            api.exec(st, 'SELECT v,z,b,a FROM pair53 ORDER BY b')
            api.ok(api.fetch(st), 3, st, 'Read composite key')
            buf, n = C.create_string_buffer(32), L()
            api.ok(api.get(st, 2, -2, buf, 32, C.byref(n)), 3, st, 'Prime binary cache')
            require(buf.raw[:n.value] == b'\x01', 'Initial blob')
            api.exec(writer, "UPDATE pair53 SET v=char(65,0,66),z=X'120034' WHERE b=1")
            for attempt in range(2):
                api.ok(position(st, 1, 1, 0), 3, st, 'Refresh composite key')
                for col, kind, expected in ((1, 1, b'A\x00B'), (2, -2, b'\x12\x00\x34')):
                    api.ok(api.get(st, col, kind, buf, 32, C.byref(n)), 3, st, 'Read refreshed bytes')
                    require(buf.raw[:n.value] == expected, 'Wrong composite row or bytes')
            api.exec(writer, 'UPDATE pair53 SET v=NULL WHERE b=1')
            api.ok(position(st, 1, 1, 0), 3, st, 'Refresh null')
            require(api.get(st, 1, 1, buf, 32, C.byref(n)) == 0 and n.value == -1, 'Refreshed NULL')
        for projection, insensitive in (('v,id', 1), ('v', 0), ('v+0,id', 0)):
            with api.handle(3, dbc) as st:
                api.exec(writer, 'UPDATE refresh53 SET v=55 WHERE id=2')
                api.ok(put(st, 6, 3, 0), 3, st, 'Static fallback')
                api.ok(put(st, -2, insensitive, 0), 3, st, 'Sensitivity')
                api.exec(st, f'SELECT {projection} FROM refresh53 WHERE id=2')
                api.ok(api.fetch(st), 3, st, 'Fetch fallback')
                api.exec(writer, 'UPDATE refresh53 SET v=66 WHERE id=2')
                api.ok(position(st, 1, 1, 0), 3, st, 'Snapshot fallback')
                require(api.get(st, 1, 4, C.byref(v), 4, C.byref(n)) == 0 and v.value == 55,
                        'Snapshot fallback changed')
    print('PASS composite refresh and snapshot fallback, StepAPI', step)


def wide_info_checks(dll, dbc, database):
    info = dll.SQLGetInfoW
    info.argtypes, info.restype = [P, U, P, S, P], S
    diag = dll.SQLGetDiagRecW
    diag.argtypes, diag.restype = [S, P, S, P, P, P, S, P], S

    def state():
        buf, msg = C.create_string_buffer(12), C.create_string_buffer(512)
        rc = diag(2, dbc, 1, buf, C.byref(I()), msg, 256, C.byref(S()))
        if rc == 100:
            return None
        require(rc in (0, 1), f'Info diagnostics {rc}')
        return buf.raw[:10].decode('utf-16-le')

    for code, value in ((16, database), (13, database), (17, 'SQLite'), (47, ''), (77, '03.80')):
        data = value.encode('utf-16-le')
        length = S(-1)
        require(info(dbc, code, None, 0, C.byref(length)) == 0 and length.value == len(data),
                f'Info {code} length probe {length.value} vs {len(data)}')
        for capacity in range(0, len(data) + 6, 2):
            buf = C.create_string_buffer(b'!' * (len(data) + 12))
            length.value = -1
            rc = info(dbc, code, C.byref(buf, 2), capacity, C.byref(length))
            truncated = capacity <= len(data)
            require(rc == int(truncated) and length.value == len(data),
                    f'Info {code} size {capacity}: rc {rc}, bytes {length.value}')
            prefix = data[:max(0, capacity - 2)]
            if prefix and 0xd8 <= prefix[-1] <= 0xdb:
                prefix = prefix[:-2]
            expected = prefix + (b'\0\0' if capacity else b'')
            require(buf.raw[:2] == b'!!' and buf.raw[2:2 + len(expected)] == expected
                    and buf.raw[2 + capacity:2 + capacity + 4] == b'!!!!',
                    f'Info {code} copy or guard {capacity}')
            require(state() == ('01004' if truncated else None), f'Info {code} diagnostic {capacity}')
        for capacity in (-1, 1, 5):
            buf, length = C.create_string_buffer(b'!!!!!!'), S(99)
            require(info(dbc, code, buf, capacity, C.byref(length)) == -1 and
                    state() == 'HY090' and buf.value == b'!!!!!!' and length.value == 99,
                    f'Info {code} invalid length {capacity}')
        buf = C.create_string_buffer(len(data) + 2)
        require(info(dbc, code, buf, len(buf), None) == 0 and buf.raw == data + b'\0\0'
                and state() is None, f'Info {code} optional length')
    for code, wanted in ((32, 255), (33, 0), (34, 255), (51, 7)):
        number, length = U() if code != 51 else C.c_uint(), S(-1)
        require(info(dbc, code, C.byref(number), 0, C.byref(length)) == 0 and
                number.value == wanted and length.value == C.sizeof(number), f'Numeric info {code}')
    print('PASS SQLGetInfoW UTF-16 byte lengths, truncation and diagnostics')


def unicode_path_checks(api, dbc, dll=None):
    import sqlite3
    import tempfile
    from contextlib import closing
    from test_windows_odbc import DRIVER

    direct = dll is not None
    route = 'DLL' if direct else 'DM'
    connect = api.open if direct else api.driverconnect['W']
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / 'База 東 😃 136.db'
        with closing(sqlite3.connect(db)) as seed:
            seed.execute('CREATE TABLE path136(marker INTEGER)')
            seed.execute('INSERT INTO path136 VALUES(136)')
            seed.commit()
        prefix = '' if direct else 'DRIVER={' + DRIVER + '};'
        text = prefix + f'Database={db};NoCreat=1;ReadOnly=1;'
        for attempt in range(3 if direct else 1):
            units = -3 if not attempt else len(text.encode('utf-16-le')) // 2
            buf, length = C.create_unicode_buffer(4096), S(-1)
            capacity = 7 if attempt == 2 else len(buf)
            rc = connect(dbc, None, textbuf(text, 'W'), units, buf, capacity, C.byref(length), 0)
            api.ok(rc, 2, dbc, 'Unicode path ' + route, (1,) if attempt == 2 else (0,))
            try:
                if attempt == 2:
                    require(length.value > capacity and len(buf.value) == capacity - 1,
                            'Truncated completed string')
                    require(any(d[0] == '01004' for d in api.diagnostics(2, dbc)), 'Missing 01004')
                else:
                    require(f'Database={db};' in buf.value, f'Unicode path missing from {route} output')
                    if direct:
                        require(length.value == len(buf.value.encode('utf-16-le')) // 2,
                                'Completed string length in UTF-16 units')
                        text = buf.value
                api.value(dbc, 'SELECT marker FROM path136', b'136')
                if direct and not attempt:
                    wide_info_checks(dll, dbc, str(db))
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect Unicode path')
        browse = (dll if direct else C.WinDLL('odbc32.dll')).SQLBrowseConnectW
        browse.argtypes, browse.restype = [P, P, S, P, S, P], S
        prompt = prefix + 'Database=?;NoCreat=1;ReadOnly=1;'
        for capacity in ([4096, 7] if direct else [4096]):
            require(browse(dbc, textbuf(prompt, 'W'), -3, buf, len(buf), C.byref(length)) == 99,
                    'Unicode browse prompt ' + route)
            answer = f'Database={db};'
            units = len(answer.encode('utf-16-le')) // 2
            rc = browse(dbc, textbuf(answer, 'W'), units, buf, capacity, C.byref(length))
            api.ok(rc, 2, dbc, 'Unicode browse ' + route, (1,) if capacity == 7 else (0,))
            try:
                if capacity == 7:
                    require(length.value > capacity and len(buf.value) == 6, 'Short browse result')
                    require(any(d[0] == '01004' for d in api.diagnostics(2, dbc)), 'Browse 01004')
                else:
                    require(answer in buf.value, 'Unicode browse output ' + route)
                    require(length.value == len(buf.value.encode('utf-16-le')) // 2,
                            'Browse UTF-16 length ' + route)
                api.value(dbc, 'SELECT marker FROM path136', b'136')
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect Unicode browse')
        if direct:
            bad = 'Database=:memory:;\0x'
            require(browse(dbc, textbuf(bad, 'W'), len(bad), buf, len(buf), C.byref(length)) == -1,
                    'Embedded NUL accepted')
            require(any(d[0] == 'HY090' for d in api.diagnostics(2, dbc)), 'Browse HY090')
            login = dll.SQLConnectW
            login.argtypes, login.restype = [P, P, S, P, S, P, S], S

            def rejected(rc, state, label):
                records = api.diagnostics(2, dbc)
                require(rc == -1 and any(d[0] == state for d in records),
                        f'{label} expected {state}, got {rc}, {records}')

            prefix139 = 'Database=:memory:;'
            embedded = prefix139 + '\0ReadOnly=1;'
            malformed = (C.c_uint16 * 2)(0xd800, 0)
            for data, count, state in [(textbuf(embedded, 'W'), len(embedded), 'HY090'),
                                       (textbuf('x', 'W'), -2, 'HY090'),
                                       (malformed, 1, '22018'), (malformed, -3, '22018')]:
                rejected(connect(dbc, None, data, count, buf, len(buf), C.byref(length), 0),
                         state, 'SQLDriverConnectW')
                rejected(login(dbc, data, count, None, 0, None, 0), state, 'SQLConnectW')
                rejected(browse(dbc, data, count, buf, len(buf), C.byref(length)),
                         state, 'SQLBrowseConnectW')
            for count in (-3, len(prefix139)):
                api.ok(connect(dbc, None, textbuf(embedded, 'W'), count, buf, len(buf),
                               C.byref(length), 0), 2, dbc, 'Reuse after invalid connection')
                try:
                    api.value(dbc, 'SELECT 139', b'139')
                finally:
                    api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect after reuse')
            print('PASS wide connection lengths, malformed Unicode and reuse')
        print('PASS Unicode SQLBrowseConnectW via', route)
        require(list(Path(folder).iterdir()) == [db], 'Unexpected duplicate database')
        print('PASS Unicode database path and marker via', route)


def comment_checks(api, dbc, dll=None):
    from test_windows_odbc import DRIVER

    direct = dll is not None
    native = (dll if direct else C.WinDLL('odbc32.dll')).SQLNativeSqlW
    native.argtypes, native.restype = [P, P, I, P, I, P], S
    connect = api.open if direct else api.driverconnect['W']
    prefix = '' if direct else 'DRIVER={' + DRIVER + '};'
    for enabled in (0, 1):
        conn = prefix + f'Database=:memory:;ILike={enabled};'
        api.ok(connect(dbc, None, textbuf(conn, 'W'), -3, None, 0, None, 0),
               2, dbc, 'Connect for SQL comments')
        try:
            sql = ("-- ILIKE ?\nSELECT 'a' ILIKE 'A' AS [a ILIKE b], "
                   "1 AS `c ILIKE d`, ' ILIKE '; /* ILIKE ? */ -- ILIKE ?")
            out, length = C.create_unicode_buffer(512), I()
            api.ok(native(dbc, textbuf(sql, 'W'), -3, out, len(out), C.byref(length)),
                   2, dbc, 'Translate commented statement')
            translated = sql.replace("'a' ILIKE", "'a' LIKE")
            expected = translated if enabled else sql
            require(out.value == expected and length.value == len(expected),
                    f'Unexpected comment translation {out.value!r}')
            api.value(dbc, sql if enabled else translated, b'1')
            api.value(dbc, "SELECT 149; /* ? */ ; -- ?\n /* end */", b'149')
            if direct:
                for suffix in ('SELECT 2', "'literal'", '[quoted]'):
                    text = 'SELECT 1; /* ? */ -- ;\n' + suffix
                    require(native(dbc, textbuf(text, 'W'), -3, out, len(out),
                                   C.byref(length)) == -1, 'Additional SQL accepted')
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, 'Close comment test')
    print('PASS trailing comments and ILike', 'DLL' if direct else 'DM')


def escape_marker_checks(api, dbc, dll=None):
    driver = dll if dll is not None else C.WinDLL('odbc32.dll')
    mode = 'W'

    def fn(name, *args):
        call = getattr(driver, name)
        call.argtypes, call.restype = args, S
        return call

    prepare = fn('SQLPrepareW', P, P, I)
    count = fn('SQLNumParams', P, C.POINTER(S))
    execute = fn('SQLExecute', P)
    native = fn('SQLNativeSqlW', P, P, I, P, I, P)
    cases = [
        "SELECT {fn ABS(/* ? */ ?)}",
        "SELECT {fn ABS(/* } ? { */ ?)}",
        "SELECT {fn ABS(-- } ?\n ?)}",
        "SELECT {fn ABS([x?}])} FROM (SELECT ? AS [x?}])",
        "SELECT {fn ABS(`x``?}`)} FROM (SELECT ? AS `x``?}`)",
        'SELECT {fn ABS("x""?}")} FROM (SELECT ? AS "x""?}")',
        "SELECT {fn ABS({fn ABS(/*?*/ ?)})}",
        "SELECT {fn ABS(CASE WHEN 'it''s ?}'='it''s ?}' THEN ? END)}",
    ]
    for sql in cases:
        source = textbuf(sql, mode)
        translated = C.create_string_buffer(512 * 2)
        size = I()
        api.ok(native(dbc, source, -3, translated, 512, C.byref(size)), 2, dbc, 'Native escape')
        for query in (source, translated):
            with api.handle(3, dbc) as st:
                markers, value, length = S(), I(-148), L(4)
                api.ok(prepare(st, query, -3), 3, st, f'Prepare {sql}')
                api.ok(count(st, C.byref(markers)), 3, st, 'Count markers')
                require(markers.value == 1, f'Expected one marker for {sql}, got {markers.value}')
                api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length)),
                       3, st, 'Bind marker')
                api.ok(execute(st), 3, st, 'Execute escape')
                api.data(st, 1, 1, b'148')
        require(bytes(source) == bytes(textbuf(sql, mode)), 'Escape translation modified input')
    print('PASS escape markers and native SQL', 'DLL' if dll else 'DM', len(cases))


def parameter_description_checks(api, dbc, dll=None):
    driver = dll if dll is not None else C.WinDLL('odbc32.dll')
    mode = 'W'

    def fn(name, *args):
        call = getattr(driver, name)
        call.argtypes, call.restype = args, S
        return call

    prepare = fn('SQLPrepareW', P, P, I)
    count = fn("SQLNumParams", P, C.POINTER(S))
    describe = fn('SQLDescribeParam', P, U, P, P, P, P)
    attr = fn('SQLGetStmtAttrW', P, I, P, I, P)
    field = fn('SQLGetDescFieldW', P, S, S, P, I, P)
    reset = fn('SQLFreeStmt', P, U)
    with api.handle(3, dbc) as st:
        ipd = P()

        def result_metadata(expected):
            small, numeric = S(123), L(123)
            calls = [
                ('SQLNumResultCols', (P,), (C.byref(small),), small),
                ('SQLDescribeColW', (U, P, S, P, P, P, P, P),
                 (1, None, 0, None, C.byref(small), None, None, None), small),
                ('SQLColAttributeW', (U, U, P, S, P, P),
                 (1, 1001, None, 0, None, C.byref(numeric)), numeric),
                ('SQLColAttributesW', (U, U, P, S, P, P),
                 (1, 0, None, 0, None, C.byref(numeric)), numeric),
            ]
            for name, types, args, output in calls:
                if expected == 0 and name == "SQLDescribeColW":
                    continue
                output.value = 123
                rc = fn(name, P, *types)(st, *args)
                if expected is None:
                    records = api.diagnostics(3, st)
                    require(rc == -1 and output.value == 123 and records and records[0][0] == 'HY010',
                            f'{name} sequence: {rc}, {output.value}, {records}')
                else:
                    api.ok(rc, 3, st, name)
                    require(output.value != 123 if name == 'SQLDescribeColW' else output.value == expected,
                            f'{name} unexpected result {output.value}')

        def markers(expected):
            actual = S(123)
            rc = count(st, C.byref(actual))
            if expected is None:
                records = api.diagnostics(3, st)
                require(rc == -1 and actual.value == 123 and any(r[0] == "HY010" for r in records),
                        f"SQLNumParams sequence: {rc}, {actual.value}, {records}")
                result_metadata(None)
            else:
                api.ok(rc, 3, st, "Count markers")
                require(actual.value == expected, f"Expected {expected} markers, got {actual.value}")

        def rejected(index, state):
            guard = UL(123)
            rc = describe(st, index, None, C.byref(guard), None, None)
            records = api.diagnostics(3, st)
            require(rc == -1 and guard.value == 123 and any(r[0] == state for r in records),
                    f'Describe parameter {index} expected {state}, got {rc} {records}')

        def check(index, expected=None):
            values = [S(), UL(), S(), S()]
            api.ok(describe(st, index, *(C.byref(v) for v in values)), 3, st, 'Describe marker')
            result = tuple(v.value for v in values)
            for code, value in zip((2, 1003, 1006, 1008), values):
                actual = type(value)()
                api.ok(field(ipd, index, code, C.byref(actual), C.sizeof(actual), None),
                       4, ipd, 'Read parameter descriptor')
                require(actual.value == value.value, f'IPD {code} differs from {result}')
            if expected is None:
                require(result[0] in (-1, -10) and result[1:] == (65536, 0, 2),
                        f'Unbound marker {result}')
            else:
                require(result == expected, f'Expected {expected}, got {result}')

        if dll is not None:
            rejected(1, 'HY010')
            markers(None)
        api.ok(prepare(st, textbuf('SELECT ?, ?', mode), -3), 3, st, 'Prepare two markers')
        if dll is not None:
            result_metadata(2)
        markers(2)
        api.ok(attr(st, 10013, C.byref(ipd), C.sizeof(ipd), None), 3, st, 'Read IPD handle')
        check(1)
        value, length = C.create_string_buffer(64), L(1)
        for target, width, scale in [(-11, 36, 0), (3, 18, 4), (4, 10, 0), (12, 55, 0)]:
            api.ok(api.param(st, 2, 1, 1, target, width, scale, value, 64, C.byref(length)),
                   3, st, 'Rebind marker')
            check(2, (target, width, scale, 2))
        record = fn('SQLGetDescRecW', P, S, P, S, P, P, P, P, P, P, P)
        cases = [(kind, 51, 0, 51, 0, 0) for kind in (1, 12, -1, -2, -3, -4)]
        cases += [(kind, 51, 0, 102, 0, 0) for kind in (-8, -9, -10)]
        cases += [(93, 26, 6, 0, 6, 0), (92, 12, 3, 0, 3, 0),
                  (3, 18, 4, 0, 18, 4), (2, 15, 2, 0, 15, 2)]
        if dll is not None:
            limit = (1 << (C.sizeof(L) * 8 - 1)) - 1
            cases += [(-9, limit // 2, 0, limit - 1, 0, 0),
                      (-9, limit // 2 + 1, 0, -4, 0, 0),
                      (-3, limit, 0, limit, 0, 0), (12, 0, 0, 0, 0, 0)]
        for target, width, digits, octets, precision, scale in cases:
            api.ok(api.param(st, 2, 1, 1, target, width, digits, value, 64, C.byref(length)),
                   3, st, 'Bind parameter metadata')
            for code, kind, expected in ((1013, L, octets), (1005, S, precision), (1006, S, scale)):
                actual = kind(-99)
                api.ok(field(ipd, 2, code, C.byref(actual), C.sizeof(actual), None),
                       4, ipd, 'Read IPD length and precision')
                require(actual.value == expected,
                        f'IPD {target}/{width} field {code}: {actual.value} vs {expected}')
            name, size, prec, dec = C.create_string_buffer(64), L(-99), S(-99), S(-99)
            api.ok(record(ipd, 2, name, 32, None, None, None, C.byref(size), C.byref(prec),
                          C.byref(dec), None), 4, ipd, 'Read IPD record')
            require((size.value, prec.value, dec.value) == (octets, precision, scale),
                    f'IPD record mismatch for {target}/{width}')
            reported, fraction = UL(), S(-1)
            api.ok(describe(st, 2, None, C.byref(reported), C.byref(fraction), None),
                   3, st, 'Describe parameter size and digits')
            require((reported.value, fraction.value) == (width, digits),
                    f'Describe {target}/{width}: {reported.value}, {fraction.value}')
        print('PASS IPD octets, precision and scale', 'DLL' if dll else 'DM', len(cases))
        check(1)
        if dll is not None:
            rejected(0, '07009')
            rejected(3, '07009')
            api.ok(describe(st, 2, None, None, None, None), 3, st, 'Optional outputs')
            api.ok(prepare(st, textbuf('SELECT ?', mode), -3), 3, st, 'Prepare fewer markers')
            markers(1)
            rejected(2, '07009')
            api.ok(prepare(st, textbuf('SELECT ?, ?', mode), -3), 3, st, 'Restore markers')
        api.ok(reset(st, 3), 3, st, 'Reset parameter bindings')
        markers(2)
        check(2)
        if dll is not None:
            execute = fn("SQLExecute", P)
            direct = fn('SQLExecDirectW', P, P, I)

            def reject_column(index, state):
                kind, value = S(123), L(123)
                describe_col = fn('SQLDescribeColW', P, U, P, S, P, P, P, P, P)
                rc = describe_col(st, index, None, 0, None, C.byref(kind), None, None, None)
                records = api.diagnostics(3, st)
                require(rc == -1 and kind.value == 123 and records and records[0][0] == state,
                        f'Describe column {index}: {rc}, {records}')
                for name in ('SQLColAttributeW', 'SQLColAttributesW'):
                    column = fn(name, P, U, U, P, S, P, P)
                    rc = column(st, index, 2, None, 0, None, C.byref(value))
                    records = api.diagnostics(3, st)
                    require(rc == -1 and value.value == 123 and records and records[0][0] == state,
                            f'{name} column {index}: {rc}, {records}')

            api.exec(st, 'CREATE TEMP TABLE metadata154(v INTEGER)')
            insert = textbuf('INSERT INTO metadata154 VALUES(154)', mode)
            api.ok(prepare(st, insert, -3), 3, st, 'Prepare metadata insert')
            result_metadata(0)
            reject_column(1, '07005')
            api.ok(execute(st), 3, st, 'Execute metadata insert')
            result_metadata(0)
            reject_column(1, '07005')
            api.exec(st, 'SELECT v FROM metadata154')
            result_metadata(1)
            reject_column(2, '07009')
            api.data(st, 1, 1, b'154')
            api.ok(reset(st, 0), 3, st, 'Close metadata select')
            api.exec(st, 'DROP TABLE metadata154')
            print('PASS zero-column counts, 07005 and 07009 recovery')
            for call in (prepare, direct):
                for bad, length_arg, state in ((textbuf('SELECT 1', mode), 0, 'HY090'),
                                               (textbuf('SELECT 1', mode), -2, 'HY090'),
                                               (None, -3, 'HY009')):
                    api.ok(prepare(st, textbuf('SELECT ?', mode), -3), 3, st, 'Prepare before invalid input')
                    rc = call(st, bad, length_arg)
                    records = api.diagnostics(3, st)
                    require(rc == -1 and records and records[0][0] == state,
                            f'Invalid SQL input {length_arg}: {rc}, {records}')
                    markers(None)
                api.ok(prepare(st, textbuf('SELECT ? + ?', mode), 8), 3, st, 'Explicit SQL length')
                markers(1)
            print('PASS SQL input length, null pointer and reprepare')

            def missing(rc):
                records = api.diagnostics(3, st)
                require(rc == -1 and records and records[0][0] == '07002',
                        f'Missing parameter: {rc}, {records}')

            sql = textbuf('SELECT ? + ?', mode)
            missing(direct(st, sql, -3))
            api.ok(prepare(st, sql, -3), 3, st, 'Prepare parameter gap')
            left, right, size = I(150), I(1), L(4)

            def bind_integer(index, number):
                api.ok(api.param(st, index, 1, 4, 4, 10, 0, C.byref(number), 4, C.byref(size)),
                       3, st, 'Bind integer')

            bind_integer(2, right)
            missing(execute(st))
            markers(2)
            bind_integer(1, left)
            api.ok(execute(st), 3, st, 'Retry complete bindings')
            api.data(st, 1, 1, b'151')
            api.ok(reset(st, 0), 3, st, 'Close retry cursor')
            api.ok(reset(st, 3), 3, st, 'Clear retry bindings')
            missing(execute(st))
            print('PASS SQLExecute and SQLExecDirect missing parameters and retry')
            for bad in ("SELECT 1; SELECT 2", "SELECT ? FROM"):
                api.ok(prepare(st, textbuf("SELECT ?, ?", mode), -3), 3, st, "Prepare before error")
                require(prepare(st, textbuf(bad, mode), -3) == -1, "Invalid SQL accepted")
                markers(None)
                rejected(1, "HY010")
                require(execute(st) == -1 and any(r[0] == "HY010" for r in api.diagnostics(3, st)),
                        "Execute after failed prepare")
            api.ok(prepare(st, textbuf("SELECT 150", mode), -3), 3, st, "Recover preparation")
            markers(0)
            request = fn('SQLParamData', P, P)
            put = fn('SQLPutData', P, P, L)
            token, indicator = P(), L(-2)
            def pending_calls():
                rows, status, value = L(123), U(456), I(789)
                calls = [
                    ('SQLFetch', (), ()),
                    ('SQLFetchScroll', (S, L), (1, 0)),
                    ('SQLExtendedFetch', (U, L, P, P), (1, 0, C.byref(rows), C.byref(status))),
                    ('SQLGetData', (U, S, P, L, P), (1, 4, C.byref(value), 4, C.byref(rows))),
                    ('SQLRowCount', (P,), (C.byref(rows),)),
                    ('SQLMoreResults', (), ()),
                    ('SQLCloseCursor', (), ()),
                    ('SQLPrepareW', (P, I), (textbuf('SELECT 156', mode), -3)),
                    ('SQLExecDirectW', (P, I), (textbuf('SELECT 156', mode), -3)),
                    ('SQLExecute', (), ()),
                    ('SQLBindParameter', (U, S, S, S, UL, S, P, L, P),
                     (1, 1, 4, 4, 10, 0, C.byref(value), 4, None)),
                    ('SQLBindParam', (U, S, S, UL, S, P, P), (1, 4, 4, 10, 0, C.byref(value), None)),
                    ('SQLSetParam', (U, S, S, UL, S, P, P), (1, 4, 4, 10, 0, C.byref(value), None)),
                    ('SQLBindCol', (U, S, P, L, P), (1, 4, C.byref(value), 4, None)),
                    ('SQLParamOptions', (UL, P), (1, C.byref(rows))),
                    ('SQLSetStmtAttrW', (I, P, I), (1, P(5), 0)),
                    ('SQLSetStmtOption', (U, UL), (1, 5)),
                    ('SQLSetPos', (UL, U, U), (1, 0, 0)),
                    ('SQLBulkOperations', (S,), (4,)),
                ]
                table = (None, 0, None, 0, textbuf('sample', mode), -3)
                names = (P, S) * 3
                calls.extend([
                    ('SQLGetTypeInfoW', (S,), (4,)),
                    ('SQLTablesW', names + (P, S), table + (None, 0)),
                    ('SQLColumnsW', names + (P, S), table + (None, 0)),
                    ('SQLPrimaryKeysW', names, table),
                    ('SQLForeignKeysW', names * 2, table + (None, 0) * 3),
                    ('SQLStatisticsW', names + (U, U), table + (1, 0)),
                    ('SQLSpecialColumnsW', (U,) + names + (U, U), (1,) + table + (2, 1)),
                    ('SQLTablePrivilegesW', names, table),
                    ('SQLColumnPrivilegesW', names + (P, S), table + (None, 0)),
                    ('SQLProceduresW', names, table),
                    ('SQLProcedureColumnsW', names + (P, S), table + (None, 0)),
                    ('SQLGetStmtAttrW', (I, P, I, P), (1, C.byref(rows), C.sizeof(rows), None)),
                    ('SQLGetStmtOption', (U, P), (1, C.byref(rows))),
                    ('SQLSetScrollOptions', (U, L, U), (1, 0, 1)),
                    ('SQLGetCursorNameW', (P, S, P), (None, 0, C.byref(status))),
                    ('SQLSetCursorNameW', (P, S), (textbuf('pending158', mode), -3)),
                    ('SQLFreeStmt', (U,), (0,)),
                    ('SQLFreeStmt', (U,), (2,)),
                    ('SQLFreeStmt', (U,), (3,)),
                ])
                for name, types, args in calls:
                    rc = fn(name, P, *types)(st, *args)
                    records = api.diagnostics(3, st)
                    require(rc == -1 and records and records[0][0] == 'HY010',
                            f'{name} during parameter transfer: {rc}, {records}')
                    require((rows.value, status.value, value.value) == (123, 456, 789),
                            f'{name} modified output during parameter transfer')

            apd = P()
            api.ok(attr(st, 10011, C.byref(apd), C.sizeof(apd), None), 3, st, 'Read APD handle')
            change = fn('SQLSetDescFieldW', P, S, S, P, I)
            replace = fn('SQLSetDescRec', P, S, S, S, L, S, S, P, P, P)
            copy_desc = fn('SQLCopyDesc', P, P)
            offset, operation, processed = UL(), U(), UL()

            def blocked_write(handle, rc, label):
                records = api.diagnostics(4, handle)
                require(rc == -1 and records and records[0][0] == 'HY010',
                        f'{label} during transfer: {rc}, {records}')

            def pending_descriptors():
                for handle, field_id, pointer in (
                        (apd, 20, P(2)), (apd, 25, P(16)), (apd, 24, C.byref(offset)),
                        (apd, 21, C.byref(operation)), (ipd, 21, C.byref(operation)),
                        (ipd, 34, C.byref(processed))):
                    blocked_write(handle, change(handle, 0, field_id, pointer, 0), field_id)
                blocked_write(apd, replace(apd, 1, 4, 0, 4, 0, 0, C.byref(length), None, None),
                              'SQLSetDescRec')
                with api.handle(4, dbc) as empty:
                    blocked_write(apd, copy_desc(empty, apd), 'SQLCopyDesc')

            api.ok(prepare(st, textbuf('SELECT ?', mode), -3), 3, st, 'Prepare deferred marker')
            api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(length), 4, C.byref(indicator)),
                   3, st, 'Deferred marker')
            require(execute(st) == 99, 'Expected data request')
            rejected(1, 'HY010')
            markers(None)
            pending_calls()
            pending_descriptors()
            require(request(st, C.byref(token)) == 99, 'Expected deferred token')
            require(token.value == C.addressof(length), "Deferred parameter token changed")
            with api.handle(3, dbc) as other:
                info = fn("SQLGetTypeInfoW", P, S)
                api.ok(info(other, 4), 3, other, "Type info on independent statement")
                api.ok(api.fetch(other), 3, other, "Read independent type info")
            pending_calls()
            pending_descriptors()
            number = I(146)
            api.ok(put(st, C.byref(number), 4), 3, st, 'Send deferred integer')
            rejected(1, 'HY010')
            markers(None)
            pending_calls()
            pending_descriptors()
            api.ok(request(st, C.byref(token)), 3, st, 'Finish deferred integer')
            result_metadata(1)
            print("PASS result metadata sequence and recovery")
            markers(1)
            check(1, (4, 10, 0, 2))
            api.data(st, 1, 1, b'146')
            print("PASS 38 statement calls during deferred input and recovery")
            api.ok(reset(st, 0), 3, st, 'Close completed result')
            require(execute(st) == 99, 'Expected second deferred execution')
            cancel = fn('SQLCancel', P)
            api.ok(cancel(st), 3, st, 'Cancel deferred execution')
            api.ok(change(apd, 0, 20, P(1), 0), 4, apd, "Edit APD after cancel")
            print("PASS APD and IPD writes blocked during transfer and restored after cancel")
            for option in (0, 2, 3):
                api.ok(reset(st, option), 3, st, f'FreeStmt {option} after cancellation')
            api.exec(st, 'SELECT 158')
            api.data(st, 1, 1, b'158')
            print('PASS cancellation, close, unbind, reset and reuse')
    if dll is not None:
        assign = fn('SQLSetStmtAttrW', P, I, P, I)
        for role, option in ((10011, 3), (10010, 2)):
            with api.handle(4, dbc) as shared, api.handle(3, dbc) as owner, api.handle(3, dbc) as peer:
                api.ok(assign(owner, 10011, shared, 0), 3, owner, 'Attach owner APD')
                api.ok(assign(peer, role, shared, 0), 3, peer, 'Attach peer descriptor')
                value, size = I(159), L(-2)
                api.ok(api.param(owner, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(size)),
                       3, owner, 'Share deferred integer')
                api.ok(prepare(owner, textbuf('SELECT ?', mode), -3), 3, owner, 'Prepare shared input')

                def blocked_reset():
                    blocked_write(shared, change(shared, 0, 20, P(2), 0), "Shared APD size")
                    rc = reset(peer, option)
                    records = api.diagnostics(3, peer)
                    require(rc == -1 and records and records[0][0] == 'HY010',
                            f'Peer reset {option}: {rc}, {records}')

                for abort in (False, True):
                    require(execute(owner) == 99, 'Shared input expected')
                    blocked_reset()
                    require(request(owner, C.byref(token)) == 99 and token.value == C.addressof(value),
                            'Shared token changed')
                    blocked_reset()
                    api.ok(put(owner, C.byref(value), 4), 3, owner, 'Send shared input')
                    blocked_reset()
                    if abort:
                        api.ok(cancel(owner), 3, owner, 'Cancel shared input')
                    else:
                        api.ok(request(owner, C.byref(token)), 3, owner, 'Complete shared input')
                        api.data(owner, 1, 1, b'159')
                        api.ok(reset(owner, 0), 3, owner, 'Close shared result')
                api.ok(reset(peer, option), 3, peer, 'Peer reset after cancellation')
                api.ok(assign(peer, role, None, 0), 3, peer, 'Detach peer')
                api.ok(assign(owner, 10011, None, 0), 3, owner, 'Detach owner')
        print('PASS shared APD peer reset and unbind, completion and cancellation')
    print("PASS SQLNumParams", "DLL" if dll else "DM")
    print('PASS SQLDescribeParam and IPD rebind, reset and fallback', 'DLL' if dll else 'DM')


def guid_text_inputs(api, dbc, step, dll=None):
    mode = 'W'
    sql = 'INSERT INTO guid145 VALUES(?)'
    command = textbuf(sql, mode)
    canonical = 'f0112233-4455-6677-8899-aabbccddeeff'
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE guid145(v TEXT)')
    for ctype, encoding in [(1, 'ascii'), (-8, 'utf-16-le')]:
        raw = canonical.upper().encode(encoding)
        data = C.create_string_buffer(raw + '\0x\0'.encode(encoding))
        size = L(len(raw))
        with api.handle(3, dbc) as st:
            api.ok(api.param(st, 1, 1, ctype, -11, 36, 0, data, C.sizeof(data), C.byref(size)),
                   3, st, 'Text SQL_GUID bind')
            api.exec(st, sql)
            size.value = -3
            api.exec(st, sql)
            size.value = -1
            api.exec(st, sql)
            if dll is not None:
                for count in (0, len(raw) - len(raw) // 36, len(raw) + len('\0x'.encode(encoding))):
                    size.value = count
                    rc = api.direct[mode](st, command, -3)
                    diag = api.diagnostics(3, st)
                    require(rc == -1 and any(r[0] == '22018' for r in diag),
                            f'Invalid GUID text {ctype}/{count}: {rc} {diag}')
                size.value = len(raw)
                api.exec(st, sql)
        if dll is not None:
            request, put = dll.SQLParamData, dll.SQLPutData
            request.argtypes, request.restype = [P, P], S
            put.argtypes, put.restype = [P, P, L], S
            with api.handle(3, dbc) as st:
                token, size = P(), L(-2)
                api.ok(api.param(st, 1, 1, ctype, -11, 36, 0, data, 0, C.byref(size)),
                       3, st, 'Deferred text GUID')
                require(api.direct[mode](st, command, -3) == 99, 'Text GUID needs data')
                require(request(st, C.byref(token)) == 99 and token.value == C.addressof(data),
                        'Text GUID token')
                api.ok(put(st, data, 7), 3, st, 'GUID first chunk')
                api.ok(put(st, C.byref(data, 7), len(raw) - 7), 3, st, 'GUID second chunk')
                api.ok(request(st, C.byref(token)), 3, st, 'Finish text GUID')
    if dll is not None:
        for ctype, raw, state in [(1, canonical[:-1].encode() + b'G', '22018'),
                                  (-2, bytes(16), '07006'), (4, bytes(4), '07006')]:
            with api.handle(3, dbc) as st:
                data, size = C.create_string_buffer(raw), L(len(raw))
                api.ok(api.param(st, 1, 1, ctype, -11, 36, 0, data, len(raw), C.byref(size)),
                       3, st, 'Negative GUID bind')
                rc = api.direct[mode](st, command, -3)
                records = api.diagnostics(3, st)
                require(rc == -1 and any(r[0] == state for r in records),
                        f'Expected {state} for GUID source {ctype}, got {rc} {records}')
    api.value(dbc, 'SELECT count(*) FROM guid145', b'10' if dll is not None else b'6')
    api.value(dbc, 'SELECT count(*) FROM guid145 WHERE v IS NULL', b'2')
    api.value(dbc, f"SELECT count(*) FROM guid145 WHERE v='{canonical}'",
              b'8' if dll is not None else b'4')
    print('PASS text SQL_GUID conversion', 'DLL' if dll is not None else 'DM', step)


def guid_writes(api, dbc, step, dll=None):
    from uuid import UUID

    driver = dll if dll is not None else C.WinDLL('odbc32.dll')
    setter = driver.SQLSetStmtAttrW
    setter.argtypes, setter.restype = [P, I, P, I], S
    first = UUID('f0112233-4455-6677-8899-aabbccddeeff')
    last = UUID(int=1)
    values = C.create_string_buffer(b'!' + first.bytes_le + bytes(16) + last.bytes_le)
    data = C.byref(values, 1)
    lengths = (L * 3)(0, -1, 16)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE guid144(v TEXT)')
    with api.handle(3, dbc) as st:
        api.ok(setter(st, 22, P(3), 0), 3, st, 'GUID parameter array')
        api.ok(api.param(st, 1, 1, -11, 12, 36, 0, data, 0, lengths), 3, st, 'GUID bind')
        api.exec(st, 'INSERT INTO guid144 VALUES(?)')
    api.value(dbc, 'SELECT count(*) FROM guid144 WHERE v IS NULL', b'1')
    api.value(dbc, 'SELECT group_concat(v) FROM guid144', f'{first},{last}'.encode())
    with api.handle(3, dbc) as st:
        api.ok(api.param(st, 1, 1, -11, -11, 36, 0, data, 16, lengths), 3, st, 'SQL_GUID')
        api.exec(st, 'SELECT ?')
        result, length = C.create_string_buffer(16), L()
        api.ok(api.fetch(st), 3, st, 'Fetch GUID parameter')
        api.ok(api.get(st, 1, -11, result, 16, C.byref(length)), 3, st, 'GUID round trip')
        require(length.value == 16 and result.raw == first.bytes_le, 'GUID round trip bytes')
    if dll is not None:
        mode = 'W'
        query = textbuf('INSERT INTO guid144 VALUES(?)', mode)
        with api.handle(3, dbc) as st:
            api.ok(api.param(st, 1, 1, 99, -11, 36, 0, data, 0, lengths), 3, st, 'Default GUID')
            api.exec(st, 'INSERT INTO guid144 VALUES(?)')
        for target, size, state in [(12, 35, '22001'), (-3, 36, '07006')]:
            with api.handle(3, dbc) as st:
                api.ok(api.param(st, 1, 1, -11, target, size, 0, data, 16, lengths),
                       3, st, 'GUID conversion bind')
                rc = api.direct[mode](st, query, -3)
                records = api.diagnostics(3, st)
                require(rc == -1 and any(r[0] == state for r in records),
                        f'Expected {state}, got {rc} {records}')
        with api.handle(3, dbc) as st:
            request, put = dll.SQLParamData, dll.SQLPutData
            request.argtypes, request.restype = [P, P], S
            put.argtypes, put.restype = [P, P, L], S
            token, indicator = P(), L(-2)
            api.ok(api.param(st, 1, 1, -11, -9, 36, 0, data, 0, C.byref(indicator)),
                   3, st, 'Deferred GUID')
            require(api.direct[mode](st, query, -3) == 99, 'GUID needs data')
            require(request(st, C.byref(token)) == 99 and token.value == C.addressof(values) + 1,
                    'GUID parameter token')
            api.ok(put(st, data, 0), 3, st, 'GUID fixed-width SQLPutData')
            api.ok(request(st, C.byref(token)), 3, st, 'Finish GUID')
        api.value(dbc, 'SELECT count(*) FROM guid144', b'5')
        if not step:
            bulk = dll.SQLBulkOperations
            bulk.argtypes, bulk.restype = [P, S], S
            with api.handle(3, dbc) as st:
                api.ok(setter(st, 6, P(3), 0), 3, st, 'Static GUID cursor')
                api.ok(api.bind(st, 1, -11, data, 16, lengths), 3, st, 'Bind GUID for add')
                api.exec(st, 'SELECT v FROM guid144')
                api.ok(bulk(st, 4), 3, st, 'Bulk GUID add')
            api.value(dbc, f"SELECT count(*) FROM guid144 WHERE v='{first}'", b'4')
    print('PASS GUID parameter array and round trip', 'DLL' if dll is not None else 'DM', step)


def guid_reads(api, dbc, step, dll=None):
    direct = dll is not None
    from uuid import UUID
    if sys.platform == 'win32':
        info = (dll if direct else C.WinDLL('odbc32.dll')).SQLGetInfoW
        info.argtypes, info.restype = [P, U, P, S, C.POINTER(S)], S
        version, size = C.create_unicode_buffer(32), S()
        api.ok(info(dbc, 77, version, C.sizeof(version), C.byref(size)), 2, dbc,
               'SQL_DRIVER_ODBC_VER')
        print('SQL_DRIVER_ODBC_VER', 'DLL' if direct else 'DM', version.value, 'StepAPI', step)
        require(version.value == '03.80', 'Expected driver version 03.80 before GUID fetch')

    text = 'f0112233-4455-6677-8899-aAbBcCdDeEfF'
    expected = UUID(text).bytes_le
    buf = C.create_string_buffer(18)
    target = C.byref(buf, 1)
    length = L()
    for bound in (False, True):
        with api.handle(3, dbc) as st:
            if bound:
                api.ok(api.bind(st, 1, -11, target, 16, C.byref(length)), 3, st, 'Bind GUID')
            api.exec(st, f"SELECT '{text}' UNION ALL SELECT NULL")
            for row in range(2):
                C.memset(buf, 0x7e, 18)
                api.ok(api.fetch(st), 3, st, 'Fetch GUID')
                if not bound:
                    api.ok(api.get(st, 1, -11, target, 16, C.byref(length)), 3, st, 'Get GUID')
                require(length.value == (-1 if row else 16), 'GUID length or NULL')
                require(buf.raw[::17] == b'~~', 'GUID buffer boundary')
                if not row:
                    require(buf.raw[1:17] == expected, 'GUID field byte order')
    if direct:
        for expr in ("'bad'", f"'{text[:-1]}g'", f"'{text.replace('-', ':')}'",
                     f"'{text}' || char(0) || 'x'", f"'{{{text}}}'"):
            with api.handle(3, dbc) as st:
                api.exec(st, 'SELECT ' + expr)
                api.ok(api.fetch(st), 3, st, 'Fetch invalid GUID')
                C.memset(buf, 0x7e, 18)
                rc = api.get(st, 1, -11, target, 0, C.byref(length))
                require(rc == -1 and any(r[0] == '22018' for r in api.diagnostics(3, st)),
                        'Expected invalid GUID diagnostic')
                require(buf.raw == b'~' * 18, 'Invalid GUID changed target')
        setter = dll.SQLSetStmtAttrW
        setter.argtypes, setter.restype = [P, I, P, I], S
        with api.handle(3, dbc) as st:
            values = C.create_string_buffer(50)
            indicators = (L * 3)()
            api.ok(setter(st, 27, P(3), 0), 3, st, 'GUID row array size')
            api.ok(api.bind(st, 1, -11, C.byref(values, 1), 0, indicators), 3, st, 'GUID array')
            api.exec(st, f"SELECT '{text}' UNION ALL SELECT NULL UNION ALL SELECT '{UUID(int=1)}'")
            api.ok(api.fetch(st), 3, st, 'GUID array fetch')
            require(list(indicators) == [16, -1, 16], 'GUID array lengths')
            require(values.raw[1:17] == expected and values.raw[33:49] == UUID(int=1).bytes_le,
                    'GUID array stride')
    print('PASS SQL_C_GUID text, byte order and NULL', 'DLL' if direct else 'DM', step)


def wide_name_checks(api, dbc, dll):
    filters = {'Tables': 4, 'Columns': 4, 'PrimaryKeys': 3, 'ForeignKeys': 6,
               'Statistics': 3, 'SpecialColumns': 3, 'TablePrivileges': 3,
               'ColumnPrivileges': 4, 'Procedures': 3, 'ProcedureColumns': 4,
               'SetCursorName': 1}
    name = textbuf('東😃\0x', 'W')
    malformed = (C.c_uint16 * 2)(0xd800, 0)
    close = dll.SQLFreeStmt
    close.argtypes, close.restype = [P, U], S
    checked = 0
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TABLE [東😃](k INTEGER PRIMARY KEY)')
        for label, count in filters.items():
            fn = getattr(dll, 'SQL' + label + 'W')
            before = [1] if label == 'SpecialColumns' else []
            after = {'SpecialColumns': [1, 1], 'Statistics': [0, 0]}.get(label, [])
            fn.argtypes = [P] + [U] * len(before) + [P, S] * count + [U] * len(after)
            fn.restype = S
            for index in range(count):
                for data, size, state in [(name, 5, 'HY090'), (name, -2, 'HY090'),
                                          (malformed, 1, '22018')]:
                    args = [None, 0] * count
                    args[2*index:2*index+2] = [data, size]
                    rc = fn(st, *before, *args, *after)
                    records = api.diagnostics(3, st)
                    require(rc == -1 and any(r[0] == state for r in records),
                            f'{label} argument {index+1} expected {state}, got {rc}, {records}')
                    checked += 1
        for request, length in [(dll.SQLTablesW, 3), (dll.SQLColumnsW, -3)]:
            api.ok(request(st, None, 0, None, 0, name, length, None, 0), 3, st, 'Reuse metadata')
            api.ok(api.fetch(st), 3, st, 'Fetch Unicode metadata')
            require(api.fetch(st) == 100, 'Unexpected second metadata row')
            api.ok(close(st, 0), 3, st, 'Close metadata')
    print('PASS wide name diagnostics and metadata reuse', checked)


def wide_sql_checks(api, dbc, dll, step):
    prepare = dll.SQLPrepareW
    prepare.argtypes, prepare.restype = [P, P, I], S
    execute = dll.SQLExecute
    execute.argtypes, execute.restype = [P], S
    native = dll.SQLNativeSqlW
    native.argtypes, native.restype = [P, P, I, P, I, P], S
    out = C.create_unicode_buffer(256)
    prefix = "INSERT INTO text140 VALUES('東😃')"
    units = len(prefix.encode('utf-16-le')) // 2
    query = textbuf(prefix + '\0x', 'W')
    high = (C.c_uint16 * 2)(0xd800, 0)
    low = (C.c_uint16 * 2)(0xdc00, 0)
    with api.handle(3, dbc) as setup:
        api.exec(setup, 'CREATE TEMP TABLE text140(v TEXT)')
    with api.handle(3, dbc) as st:
        for data, size, state in [(query, units + 2, 'HY090'), (query, -2, 'HY090'),
                                  (query, 2147483647, 'HY090'), (None, -3, 'HY009'),
                                  (high, 1, '22018'), (low, -3, '22018')]:
            for kind, handle, request in [(3, st, api.direct['W']), (3, st, prepare),
                                          (2, dbc, native)]:
                extra = (out, len(out), None) if kind == 2 else ()
                rc = request(handle, data, size, *extra)
                records = api.diagnostics(kind, handle)
                require(rc == -1 and any(r[0] == state for r in records),
                        f'{request.__name__} expected {state}, got {rc}, {records}')
        api.value(dbc, 'SELECT count(*) FROM text140', b'0')
        api.ok(api.direct['W'](st, query, -3), 3, st, 'SQL_NTS after rejection')
        api.ok(prepare(st, query, units), 3, st, 'Explicit UTF-16 prefix')
        api.ok(execute(st), 3, st, 'Execute valid prefix')
        api.ok(native(dbc, query, units, out, len(out), None), 2, dbc, 'Native prefix')
        require(out.value == prefix, 'Native SQL Unicode prefix')
        api.value(dbc, "SELECT count(*) FROM text140 WHERE v='東😃'", b'2')
    print('PASS wide SQL diagnostics, no partial writes and reuse, StepAPI', step)


def direct_driver(dll):
    from test_windows_odbc import ODBC

    class Driver(ODBC):
        def __init__(self, dll):
            def function(name, *args):
                f = getattr(dll, name)
                f.argtypes, f.restype = args, S
                return f
            self.alloc = function('SQLAllocHandle', S, P, P)
            self.free = function('SQLFreeHandle', S, P)
            self.diag = function('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
            self.setenv = function('SQLSetEnvAttr', P, I, P, I)
            self.open = function('SQLDriverConnectW', P, P, P, S, P, S, P, U)
            self.disconnect = function('SQLDisconnect', P)
            self.direct = {'W': function('SQLExecDirectW', P, P, I)}
            self.fetch = function('SQLFetch', P)
            self.bind = function('SQLBindCol', P, U, S, P, L, P)
            self.param = function('SQLBindParameter', P, U, S, S, S, UL, S, P, L, C.POINTER(L))
            self.get = function('SQLGetData', P, U, S, P, L, C.POINTER(L))

    return Driver(dll)


def direct_rows(path):
    dll = C.WinDLL(str(path)) if sys.platform == 'win32' else C.CDLL(str(path))
    api = direct_driver(dll)
    if sys.platform == "win32":
        import tempfile
        with tempfile.TemporaryDirectory() as folder, api.handle(1) as env135:
            database = str(Path(folder) / "База135.db")
            api.ok(api.setenv(env135, 200, P(3), 0), 1, env135, "Info version")
            with api.handle(2, env135) as dbc135:
                api.ok(api.open(dbc135, None, textbuf("Database=" + database + ";", "W"), -3,
                                None, 0, None, 0), 2, dbc135, "Info connection")
                try:
                    wide_info_checks(dll, dbc135, database)
                finally:
                    api.ok(api.disconnect(dbc135), 2, dbc135, "Info disconnect")
            with api.handle(2, env135) as dbc136:
                unicode_path_checks(api, dbc136, dll)
                comment_checks(api, dbc136, dll)
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'Version')
        def check_cursors(write_dbc, step):
            with api.handle(2, env) as defaults:
                text = f'Database=:memory:;StepAPI={step};'
                api.ok(api.open(defaults, None, textbuf(text, 'W'), -3, None, 0, None, 0),
                       2, defaults, 'Cursor default connection')
                try:
                    cursor_state(api, defaults, dll, step, write_dbc)
                finally:
                    api.ok(api.disconnect(defaults), 2, defaults, 'Cursor default disconnect')

        with api.handle(2, env) as dbc:
            api.ok(api.open(dbc, None, textbuf('Database=:memory:;StrictDataLength=1;', 'W'), -3,
                            None, 0, None, 0), 2, dbc, 'Direct connection')
            try:
                if sys.platform == "win32":
                    wide_sql_checks(api, dbc, dll, 0)
                    wide_name_checks(api, dbc, dll)
                embedded_reads(api, dbc, 0, 0)
                embedded_reads(api, dbc, 0, 0, odd=True)
                shared_rows(api, dbc, dll, False)
                guid_reads(api, dbc, 0, dll)
                guid_writes(api, dbc, 0, dll)
                guid_text_inputs(api, dbc, 0, dll)
                parameter_description_checks(api, dbc, dll)
                escape_marker_checks(api, dbc, dll)
                check_cursors(dbc, 0)
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, 'Direct disconnect')
        with api.handle(2, env) as dbc:
            api.ok(api.open(dbc, None, textbuf("Database=:memory:;StepAPI=1;StrictDataLength=1;", "W"), -3,
                            None, 0, None, 0), 2, dbc, "Direct StepAPI connection")
            try:
                if sys.platform == "win32":
                    wide_sql_checks(api, dbc, dll, 1)
                embedded_reads(api, dbc, 1, 0)
                embedded_reads(api, dbc, 1, 0, odd=True)
                guid_reads(api, dbc, 1, dll)
                guid_writes(api, dbc, 1, dll)
                guid_text_inputs(api, dbc, 1, dll)
                parameter_description_checks(api, dbc, dll)
                escape_marker_checks(api, dbc, dll)
                check_cursors(dbc, 1)
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, "Direct StepAPI disconnect")
        for step in (0, 1):
            with api.handle(2, env) as dbc:
                jdtext = f'Database=:memory:;JDConv=1;StepAPI={step};'
                api.ok(api.open(dbc, None, textbuf(jdtext, 'W'), -3, None, 0, None, 0),
                       2, dbc, 'Julian connection')
                try:
                    julian_reads(api, dbc, step)
                finally:
                    api.ok(api.disconnect(dbc), 2, dbc, 'Julian disconnect')


def julian_reads(api, dbc, step):
    cases = (
        ('2024-02-29 12:34:56.123', (2024, 2, 29, 12, 34, 56), 123000000),
        ('2451544.5', (2000, 1, 1, 0, 0, 0), 0),
        ('2451545.0', (2000, 1, 1, 12, 0, 0), 0),
        ('2024-03-01T00:15:12.001+05:30', (2024, 2, 29, 18, 45, 12), 1000000),
    )
    with api.handle(3, dbc) as st:
        api.exec(st, ' UNION ALL '.join(f"SELECT '{raw}', '{raw}', '{raw}'" for raw, _, _ in cases))
        for raw, parts, fraction in cases:
            api.ok(api.fetch(st), 3, st, 'Fetch Julian or text')
            for idx, expected in enumerate((parts[:3], parts[3:], parts), 1):
                data, length = (U * 8)(), L()
                api.ok(api.get(st, idx, 90 + idx, data, 16, C.byref(length)), 3, st, 'Read Julian or text')
                require(tuple(data[:len(expected)]) == expected and length.value == (16 if idx == 3 else 6),
                        f'JDConv {raw}/{idx}: {list(data)}')
                if idx == 3:
                    require(C.c_uint32.from_buffer(data, 12).value == fraction, f'Fraction {raw}')
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT '5373484.5', '5373484.5', '5373484.5'")
        api.ok(api.fetch(st), 3, st, 'Fetch invalid Julian day')
        for idx in (1, 2, 3):
            out, size = C.create_string_buffer(b'unchanged', 32), L(777)
            rc = api.get(st, idx, 90 + idx, out, 32, C.byref(size))
            require(rc == -1 and any(d[0] == '22018' for d in api.diagnostics(3, st)),
                    f'Invalid Julian day accepted for {idx}')
            require(out.value == b'unchanged' and size.value == 777, 'Invalid Julian output changed')
    print('PASS JDConv mixed dates, times and timestamps, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT {fn YEAR(2451545)}, {fn HOUR(2451545)}, {fn DAYOFWEEK(2451544.5)}, {fn EXTRACT(SECOND FROM 2451545.5)}, {fn TIMESTAMPDIFF(SQL_TSI_HOUR,2451544.5,2451545)}, {fn YEAR({fn CONVERT(2451545,SQL_TIMESTAMP)})}')
        api.ok(api.fetch(st), 3, st, 'Julian scalar results')
        for idx, expected in enumerate((2000, 12, 7, 0, 12, 2000), 1):
            value, size = I(), L()
            api.ok(api.get(st, idx, 4, C.byref(value), 4, C.byref(size)), 3, st, 'Julian scalar')
            require(size.value == 4 and value.value == expected, f'Julian scalar {idx}: {value.value}')
    print('PASS JDConv calendar and clock functions, StepAPI', step)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TABLE noon119(d DATE, t TIME, ts TIMESTAMP)')
        values = [(U * 3)(2000, 1, 1), (U * 3)(12, 0, 0), (U * 8)(2000, 1, 1, 12, 0, 0, 0, 0)]
        lengths = [L(C.sizeof(v)) for v in values]
        for i, value in enumerate(values):
            api.ok(api.param(st, i + 1, 1, 91 + i, 91 + i, (10, 8, 23)[i], 3 if i == 2 else 0,
                             value, C.sizeof(value), C.byref(lengths[i])), 3, st, 'Bind Julian noon')
        api.exec(st, 'INSERT INTO noon119 VALUES(?,?,?)')
    with api.handle(3, dbc) as st:
        api.exec(st, "SELECT typeof(t),typeof(ts),d,t,ts,ts,'20000101','123456' FROM noon119")
        api.ok(api.fetch(st), 3, st, 'Fetch Julian noon')
        for idx in (1, 2):
            storage = C.create_string_buffer(16)
            api.ok(api.get(st, idx, 1, storage, 16, C.byref(L())), 3, st, 'Julian storage')
            require(storage.value == b'integer', f'Expected integer storage, got {storage.value}')
        for idx, (target, expected) in enumerate(((91, values[0]), (92, values[1]), (93, values[2]),
                                                  (91, values[0]), (91, values[0]),
                                                  (92, (U * 3)(12, 34, 56))), 3):
            actual, size = (U * 8)(), L()
            rc = api.get(st, idx, target, actual, 16, C.byref(size))
            if idx == 6:
                # Converting the declared noon TIMESTAMP to DATE loses its time.
                require(rc == 1 and any(d[0] == '01S07' for d in api.diagnostics(3, st)),
                        'Missing Julian timestamp truncation warning')
            else:
                api.ok(rc, 3, st, f'Julian noon {idx}')
            require(size.value == C.sizeof(expected) and bytes(actual)[:size.value] == bytes(expected),
                    f'Julian noon {idx}: {list(actual)}')
    print('PASS JDConv integer noon round trip, StepAPI', step)


def descriptor_checks(api, dbc):
    dm = C.WinDLL('odbc32.dll')

    def function(name, *args):
        f = getattr(dm, name)
        f.argtypes, f.restype = args, S
        return f

    attr = function('SQLGetStmtAttrW', P, I, P, I, P)
    assign = function('SQLSetStmtAttrW', P, I, P, I)
    field = function('SQLGetDescFieldW', P, S, S, P, I, P)
    put = function('SQLSetDescFieldW', P, S, S, P, I)
    record = function('SQLGetDescRecW', P, S, P, S, P, P, P, P, P, P, P)
    bind = function('SQLSetDescRec', P, S, S, S, L, S, S, P, P, P)
    copy = function('SQLCopyDesc', P, P)
    supported = function('SQLGetFunctions', P, U, P)
    for number in (1004, 1008, 1009, 1017, 1018):
        flag = U()
        api.ok(supported(dbc, number, C.byref(flag)), 2, dbc, 'GetFunctions')
        require(flag.value == 1, f'Missing descriptor API {number}')

    def descriptor(st, kind):
        handle = P()
        api.ok(attr(st, kind, C.byref(handle), C.sizeof(handle), None), 3, st, 'Descriptor')
        require(handle.value, 'Missing descriptor')
        return handle

    def count(handle, expected):
        value = S(-1)
        api.ok(field(handle, 0, 1001, C.byref(value), 2, None), 4, handle, 'Count')
        require(value.value == expected, f'Count {value.value}, expected {expected}')

    with api.handle(3, dbc) as st:
        capacity, maximum = (1 << 32) + 8, (1 << 32) + 1
        buf98, length98 = C.create_string_buffer(b'A\0BC'), L(4)
        api.ok(api.param(st, 1, 1, -2, -3, maximum, 0, buf98, 5, C.byref(length98)),
               3, st, 'Bind large binary target')
        api.exec(st, 'SELECT hex(?)')
        api.data(st, 1, 1, b'41004243')
        ipd = descriptor(st, 10013)
        reported = UL()
        api.ok(field(ipd, 1, 1003, C.byref(reported), C.sizeof(reported), None),
               4, ipd, 'IPD parameter size')
        require(reported.value == maximum, f'IPD size {reported.value}')
    with api.handle(3, dbc) as st:
        # Metadata only. Do not execute with a synthetic capacity.
        api.ok(api.param(st, 1, 1, -2, -3, maximum, 0, buf98, capacity, C.byref(length98)),
               3, st, 'Bind large parameter capacity')
        apd = descriptor(st, 10011)
        width98 = L()
        api.ok(field(apd, 1, 1013, C.byref(width98), C.sizeof(width98), None),
               4, apd, 'APD buffer capacity')
        require(width98.value == capacity, f'APD capacity {width98.value}')
    print('PASS 64-bit parameter size and buffer capacity')
    with api.handle(3, dbc) as st:
        # Only inspect metadata while the advertised capacity exceeds storage.
        buf99, size99 = C.create_string_buffer(16), L()
        api.ok(api.bind(st, 1, 1, buf99, capacity, C.byref(size99)), 3, st, 'Large SQLBindCol')
        ard99 = descriptor(st, 10010)

        def check_capacity(expected):
            actual = L()
            api.ok(field(ard99, 1, 1013, C.byref(actual), C.sizeof(actual), None),
                   4, ard99, 'ARD octet length')
            require(actual.value == expected, f'ARD capacity {actual.value}, expected {expected}')

        check_capacity(capacity)
        api.ok(bind(ard99, 1, 1, 0, capacity + 1, 0, 0, buf99, C.byref(size99), C.byref(size99)),
               4, ard99, 'Large SQLSetDescRec')
        check_capacity(capacity + 1)
        api.ok(put(ard99, 1, 1013, P(capacity + 2), 0), 4, ard99, 'Large SQLSetDescField')
        check_capacity(capacity + 2)
        api.ok(api.bind(st, 1, 1, buf99, C.sizeof(buf99), C.byref(size99)), 3, st, 'Restore capacity')
        check_capacity(C.sizeof(buf99))
        api.exec(st, "SELECT 'restored'")
        api.ok(api.fetch(st), 3, st, 'Fetch after large binding')
        require(buf99.value == b'restored' and size99.value == 8, 'Restored column binding')
    print('PASS 64-bit column capacity and descriptor rebind')
    with api.handle(3, dbc) as st:
        ard100 = descriptor(st, 10010)
        stamp100 = (S * 8)()
        size100 = L()
        def set100(code, value):
            api.ok(put(ard100, 1, code, value, 0), 4, ard100, f'Set datetime field {code}')

        def read100(code):
            result = S(-1)
            api.ok(field(ard100, 1, code, C.byref(result), C.sizeof(result), None),
                   4, ard100, f'Read datetime field {code}')
            return result.value

        for subtype in (1, 2, 3):
            for verbose in (False, True):
                if verbose:
                    set100(1002, 9)
                    set100(1007, subtype)
                else:
                    set100(2, 90 + subtype)
                expected = (9, subtype, 90 + subtype, 6 if subtype == 3 else 0)
                actual = tuple(read100(code) for code in (1002, 1007, 2, 1005))
                require(actual == expected, f'Datetime metadata {actual}, expected {expected}')
        set100(1013, C.sizeof(stamp100))
        set100(1004, C.byref(size100))
        set100(1010, stamp100)
        require(put(ard100, 1, 1007, 4, 0) == -1, 'Invalid datetime subtype accepted')
        require(api.diagnostics(4, ard100)[0][0] == 'HY021', 'Datetime consistency diagnostic')
        require(read100(2) == 93, 'Lost timestamp after failed subtype change')
        api.exec(st, "SELECT '2024-02-29 13:14:15'")
        api.ok(api.fetch(st), 3, st, 'Fetch timestamp through ARD')
        require(tuple(stamp100[:6]) == (2024, 2, 29, 13, 14, 15) and size100.value == 16,
                f'Timestamp binding {list(stamp100)}, length {size100.value}')
    with api.handle(3, dbc) as st:
        apd100 = descriptor(st, 10011)
        date100 = (S * 3)(2024, 2, 29)
        api.ok(put(apd100, 1, 1002, 9, 0), 4, apd100, 'APD datetime')
        require(put(apd100, 1, 1010, date100, 0) == -1, 'Missing subtype accepted')
        require(api.diagnostics(4, apd100)[0][0] == 'HY021', 'Incomplete datetime diagnostic')
        api.ok(put(apd100, 1, 1007, 1, 0), 4, apd100, 'APD date subtype')
        api.ok(put(apd100, 1, 1010, date100, 0), 4, apd100, 'APD date pointer')
        api.exec(st, 'SELECT ?')
        api.data(st, 1, 1, b'2024-02-29')
    print('PASS datetime descriptor fields, timestamp fetch and date input')

    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT 35 AS answer UNION ALL SELECT 36')
        ard, apd, ird, ipd = [descriptor(st, k) for k in range(10010, 10014)]
        for handle, expected in zip((ard, apd, ird, ipd), (0, 0, 1, 0)):
            count(handle, expected)
        name, length = C.create_unicode_buffer(64), S()
        api.ok(record(ird, 1, name, 64, C.byref(length), None, None, None,
                      None, None, None), 4, ird, 'Read metadata')
        require(name.value == 'answer' and length.value == 6, 'Column name')
        require(record(ird, 2, None, 0, None, None, None, None, None, None, None) == 100,
                'Expected end of metadata')
        original, replacement, size = I(), I(), L()
        api.ok(api.bind(st, 1, 4, C.byref(original), 4, C.byref(size)), 3, st, 'Bind')
        count(ard, 1)
        with api.handle(4, dbc) as explicit:
            api.ok(copy(ard, explicit), 4, explicit, 'Copy ARD')
            api.ok(put(explicit, 1, 1010, C.byref(replacement), 0), 4, explicit, 'Data pointer')
            api.ok(assign(st, 10010, explicit, 0), 3, st, 'Attach ARD')
            require(put(explicit, 1, 1013, P(-1), 0) == -1, 'Negative buffer length accepted')
            require(api.diagnostics(4, explicit)[0][0] == 'HY090', 'Descriptor diagnostic')
            api.ok(api.fetch(st), 3, st, 'Fetch explicit')
            require(replacement.value == 35 and original.value == 0, 'Explicit target')
        api.ok(api.fetch(st), 3, st, 'Fetch restored')
        require(original.value == 36 and replacement.value == 35, 'Restored target')
    with api.handle(4, dbc) as explicit:
        with api.handle(3, dbc) as st:
            api.ok(assign(st, 10011, explicit, 0), 3, st, 'Attach APD')
            value, size = I(73), L(4)
            api.ok(bind(explicit, 1, 4, 0, 4, 0, 0, C.byref(value), C.byref(size),
                        C.byref(size)), 4, explicit, 'Set parameter')
            api.exec(st, 'SELECT ?')
            api.data(st, 1, 1, b'73')
        count(explicit, 1)
    with api.handle(3, dbc) as st:
        api.ok(assign(st, 12, 2, 0), 3, st, 'Enable bookmarks')
        key, size = L(), L()
        api.ok(api.bind(st, 0, -2, C.byref(key), 8, C.byref(size)), 3, st, 'Bookmark')
        api.exec(st, 'SELECT id FROM sample')
        ard = descriptor(st, 10010)
        ptr = P()
        api.ok(field(ard, 0, 1010, C.byref(ptr), C.sizeof(ptr), None), 4, ard, 'Bookmark pointer')
        require(ptr.value == C.addressof(key), 'Wrong bookmark address')
        count(ard, 0)
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE keys41(id INTEGER PRIMARY KEY, v TEXT)')
    with api.handle(3, dbc) as st:
        api.exec(st, "INSERT INTO keys41 VALUES(4294967301,'a'),(4294967302,'b')")
    with api.handle(3, dbc) as st:
        api.ok(assign(st, 12, 2, 0), 3, st, 'Variable bookmarks')
        api.exec(st, 'SELECT v, id FROM keys41 ORDER BY id')
        ard = descriptor(st, 10010)
        first, second, length, indicator = L(), L(), L(-9), L(-9)
        api.ok(bind(ard, 0, -2, 0, 8, 0, 0, C.byref(first), C.byref(length),
                    C.byref(indicator)), 4, ard, 'Bind record zero')
        count(ard, 0)
        api.ok(api.fetch(st), 3, st, 'First descriptor bookmark')
        require((first.value, length.value, indicator.value) == (4294967301, 8, 0),
                f'Bookmark {first.value}, length {length.value}, indicator {indicator.value}')
        require(put(ard, 0, 1013, P(4), 0) == -1, 'Short bookmark buffer accepted')
        require(api.diagnostics(4, ard)[0][0] == 'HY090', 'Short bookmark diagnostic')
        api.ok(put(ard, 0, 1010, C.byref(second), 0), 4, ard, 'Replace bookmark address')
        api.ok(api.fetch(st), 3, st, 'Second descriptor bookmark')
        require((first.value, second.value) == (4294967301, 4294967302), 'Bookmark rebinding')
        count(ard, 0)
        with api.handle(4, dbc) as duplicate:
            api.ok(copy(ard, duplicate), 4, duplicate, 'Copy bookmark binding')
            api.ok(assign(st, 10010, duplicate, 0), 3, st, 'Attach copied ARD')
            ptr = P()
            api.ok(field(duplicate, 0, 1010, C.byref(ptr), C.sizeof(ptr), None),
                   4, duplicate, 'Copied bookmark pointer')
            require(ptr.value == C.addressof(second), 'Bookmark lost during copy')
            api.ok(put(duplicate, 0, 1010, None, 0), 4, duplicate, 'Unbind copied bookmark')
            api.ok(assign(st, 10010, None, 0), 3, st, 'Restore automatic bookmark')
        ptr = P()
        api.ok(field(ard, 0, 1010, C.byref(ptr), C.sizeof(ptr), None),
               4, ard, 'Original bookmark pointer')
        require(ptr.value == C.addressof(second), 'Original bookmark changed')
    print('PASS 64-bit ARD bookmark record zero')
    with api.handle(4, dbc) as explicit:
        api.ok(bind(explicit, 1, 9, 3, 16, 0, 0, None, None, None), 4, explicit, 'Timestamp')
        kind, sub = S(), S()
        api.ok(record(explicit, 1, None, 0, None, C.byref(kind), C.byref(sub),
                      None, None, None, None), 4, explicit, 'Timestamp subtype')
        require((kind.value, sub.value) == (9, 3), 'Datetime type or subtype')
    print('PASS bookmark and datetime descriptors')
    print('PASS descriptors, metadata, copy, bindings and lifetime')
    class Split(C.Structure):
        _fields_ = [('text', C.c_char * 8), ('size', L), ('indicator', L)]

    for rowwise in (False, True):
        with api.handle(3, dbc) as st, api.handle(4, dbc) as target:
            api.exec(st, "SELECT 'abc' UNION ALL SELECT NULL UNION ALL SELECT ''")
            ard = descriptor(st, 10010)
            rows = (Split * 4)()
            data, sizes, indicators = C.create_string_buffer(32), (L * 4)(), (L * 4)()
            for i in range(4):
                rows[i].size = sizes[i] = 77
                rows[i].indicator = indicators[i] = 88
            if rowwise:
                data, sizes, indicators = [C.byref(rows, f.offset) for f in
                                           (Split.text, Split.size, Split.indicator)]
                api.ok(assign(st, 5, C.sizeof(Split), 0), 3, st, 'Stride')
            offset = UL(C.sizeof(Split) if rowwise else 8)
            api.ok(assign(st, 23, C.byref(offset), 0), 3, st, 'Offset')
            api.ok(assign(st, 27, 3, 0), 3, st, 'Row count')
            api.ok(bind(ard, 1, 1, 0, 8, 0, 0, data, sizes, indicators), 4, ard, 'Split ARD')
            api.ok(copy(ard, target), 4, target, 'Copy split buffers')
            for code, address in ((1004, sizes), (1009, indicators)):
                ptr = P()
                api.ok(field(target, 1, code, C.byref(ptr), C.sizeof(ptr), None),
                       4, target, 'Read split pointer')
                require(ptr.value == C.cast(address, P).value, 'Pointer changed on copy')
            api.ok(api.fetch(st), 3, st, 'Split fetch')
            actual = ([(r.size, r.indicator) for r in rows] if rowwise
                      else list(zip(sizes, indicators)))
            require(actual == [(77, 88), (3, 0), (77, -1), (0, 0)], str(actual))
            require((rows[1].text if rowwise else data.raw[8:11]) == b'abc', 'Offset')
        table = 'split_rows' if rowwise else 'split_columns'
        with api.handle(3, dbc) as st:
            api.exec(st, f'CREATE TEMP TABLE {table}(v TEXT)')
        with api.handle(3, dbc) as st:
            if rowwise:
                api.ok(assign(st, BIND_TYPE, C.sizeof(Split), 0), 3, st, 'Parameter stride')
            api.ok(assign(st, BIND_OFFSET, C.byref(offset), 0), 3, st, 'Parameter offset')
            api.ok(assign(st, SIZE, 3, 0), 3, st, 'Parameter count')
            apd = descriptor(st, 10011)
            api.ok(bind(apd, 1, 1, 0, 8, 0, 0, data, sizes, indicators), 4, apd, 'Reuse ARD data')
            # A NULL indicator takes precedence over a stale data-at-execution length.
            if rowwise:
                rows[2].size = -2
            else:
                sizes[2] = -2
            api.exec(st, f'INSERT INTO {table} VALUES(?)')
        api.value(dbc, f"SELECT group_concat(quote(v), ',') FROM {table}", b"'abc',NULL,''")
    with api.handle(3, dbc) as st:
        apd = descriptor(st, 10011)
        text = C.create_string_buffer(b'abcXYZ')
        length, normal, null = L(3), L(0), L(-1)
        for n in (1, 2):
            api.ok(bind(apd, n, 1, 0, 7, 0, 0, text, C.byref(length), C.byref(normal)),
                   4, apd, 'Split APD')
        api.ok(put(apd, 2, 1009, C.byref(null), 0), 4, apd, 'Replace indicator')
        api.exec(st, "SELECT ? || ':' || coalesce(?, 'null')")
        api.data(st, 1, 1, b'abc:null')
    print('PASS separate descriptor lengths and NULL indicators')

    reset = function('SQLFreeStmt', P, U)
    shared_rows(api, dbc, dm, True)
    with api.handle(4, dbc) as source, api.handle(3, dbc) as st:
        api.exec(st, 'SELECT 40 UNION ALL SELECT 41')
        target = descriptor(st, 10010)
        rows, offset, ops = (Row * 3)(), UL(C.sizeof(Row)), (U * 2)()
        for code, value in ((20, 2), (25, C.sizeof(Row)), (24, C.byref(offset)), (21, ops)):
            api.ok(put(source, 0, code, value, 0), 4, source, f'Set header {code}')
        api.ok(bind(source, 1, 4, 0, 4, 0, 0, C.byref(rows, Row.value.offset),
                    C.byref(rows, Row.length.offset), C.byref(rows, Row.length.offset)),
               4, source, 'Row binding')
        api.ok(copy(source, target), 4, target, 'Copy header and records')
        for code, expected in ((20, 2), (25, C.sizeof(Row)), (24, C.addressof(offset)),
                               (21, C.addressof(ops))):
            actual = UL()
            api.ok(field(target, 0, code, C.byref(actual), C.sizeof(actual), None),
                   4, target, f'Header {code}')
            require(actual.value == expected, f'Header mismatch {code}')
        api.ok(api.fetch(st), 3, st, 'Copied rowset')
        require([r.value for r in rows] == [0, 40, 41], 'Copied stride and offset')
    print('PASS application descriptor header copy')
    with api.handle(4, dbc) as shared, api.handle(3, dbc) as survivor:
        with api.handle(3, dbc) as first:
            for st in (first, survivor):
                api.ok(assign(st, 10011, shared, 0), 3, st, 'Share APD')
            value, length = I(39), L(4)
            api.ok(api.param(survivor, 1, 1, 4, 4, 10, 0, C.byref(value), 4,
                             C.byref(length)), 3, survivor, 'Bind shared parameter')
            api.exec(first, 'SELECT ?')
            api.data(first, 1, 1, b'39')
        replacement = I(42)
        api.ok(put(shared, 1, 1010, C.byref(replacement), 0), 4, shared, 'Edit surviving APD')
        api.exec(survivor, 'SELECT ?')
        api.data(survivor, 1, 1, b'42')
        api.ok(reset(survivor, 3), 3, survivor, 'Reset parameters')
        count(shared, 0)
    with api.handle(4, dbc) as shared, api.handle(3, dbc) as first, api.handle(3, dbc) as peer:
        request = function('SQLParamData', P, P)
        send = function('SQLPutData', P, P, L)
        for st in (first, peer):
            api.ok(assign(st, 10011, shared, 0), 3, st, 'Share deferred APD')
        token, length, value = P(), L(-2), I(87)
        api.ok(api.param(first, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length)),
               3, first, 'Bind deferred parameter')
        require(api.direct['A'](first, b'SELECT ?', -3) == 99, 'Deferred start')
        require(request(first, C.byref(token)) == 99, 'Deferred token')
        require(assign(peer, SIZE, 2, 0) == -1, 'Changed active parameter array')
        require(api.diagnostics(3, peer)[0][0] == 'HY010', 'Deferred diagnostic')
        api.ok(send(first, C.byref(value), 4), 3, first, 'Send deferred data')
        api.ok(request(first, C.byref(token)), 3, first, 'Complete deferred data')
        api.data(first, 1, 1, b'87')
    print('PASS shared ARD and APD, rebinding, reset and lifetime')

    # Reuse the same application buffers for SQLFetch and a parameter array.
    class Transfer(C.Structure):
        _fields_ = [('key', I), ('keysize', L), ('text', C.c_char * 12), ('size', L)]

    for rowwise in (False, True):
        target = 'transfer_rows' if rowwise else 'transfer_columns'
        with api.handle(3, dbc) as st:
            api.exec(st, f'CREATE TEMP TABLE {target}(id INTEGER PRIMARY KEY, v TEXT)')
        with api.handle(4, dbc) as shared, api.handle(3, dbc) as reader, api.handle(3, dbc) as writer:
            api.exec(reader, "SELECT 1,'red' UNION ALL SELECT 2,NULL UNION ALL SELECT 3,''")
            associations = [(reader, 10010), (writer, 10011)]
            if rowwise:
                associations.reverse()
            for st, role in associations:
                api.ok(assign(st, role, shared, 0), 3, st, 'Attach mixed descriptor')
            rows = (Transfer * 2)()
            keys, keylens = (I * 2)(), (L * 2)()
            words, sizes = C.create_string_buffer(24), (L * 2)()
            if rowwise:
                api.ok(assign(writer, BIND_TYPE, C.sizeof(Transfer), 0), 3, writer, 'Shared stride')
                keys, keylens, words, sizes = [C.byref(rows, f.offset) for f in
                    (Transfer.key, Transfer.keysize, Transfer.text, Transfer.size)]
            api.ok(assign(reader, 27, 2, 0), 3, reader, 'Shared fetch size')
            api.ok(api.bind(reader, 1, 4, keys, 4, C.cast(keylens, C.POINTER(L))),
                   3, reader, 'Key via reader')
            api.ok(api.param(writer, 2, 1, 1, 12, 11, 0, words, 12, C.cast(sizes, C.POINTER(L))),
                   3, writer, 'Text via writer')
            count(shared, 2)
            fetched, processed = UL(), UL()
            api.ok(assign(reader, 26, C.byref(fetched), 0), 3, reader, 'Rows fetched')
            api.ok(assign(writer, PROCESSED, C.byref(processed), 0), 3, writer, 'Sets processed')
            for expected in (2, 1):
                api.ok(api.fetch(reader), 3, reader, 'Fetch source batch')
                require(fetched.value == expected, f'Fetched {fetched.value}')
                if expected == 1:
                    api.ok(assign(writer, SIZE, 1, 0), 3, writer, 'Limit final batch')
                api.exec(writer, f'INSERT INTO {target} VALUES(?,?)')
                require(processed.value == expected, f'Processed {processed.value}')
            require(api.fetch(reader) == 100, 'Unexpected source row')
            for st, role in associations:
                api.ok(assign(st, role, None, 0), 3, st, 'Detach mixed descriptor')
            count(shared, 2)
        api.value(dbc, f"SELECT group_concat(id || ':' || quote(v), ',') FROM "
                  f"(SELECT * FROM {target} ORDER BY id)", b"1:'red',2:NULL,3:''")
        print('PASS mixed ARD/APD copy, partial batch, NULL and empty text, rowwise', rowwise)
    with api.handle(4, dbc) as shared, api.handle(3, dbc) as writer, api.handle(3, dbc) as reader:
        api.exec(reader, 'SELECT 73')
        api.ok(assign(writer, 10011, shared, 0), 3, writer, 'Deferred APD')
        api.ok(assign(reader, 10010, shared, 0), 3, reader, 'Deferred ARD')
        token, length, value = P(), L(-2), I(42)
        api.ok(api.param(writer, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length)),
               3, writer, 'Shared deferred input')
        require(api.direct['A'](writer, b'SELECT ?', -3) == 99, 'Mixed deferred start')
        require(request(writer, C.byref(token)) == 99, 'Mixed deferred token')
        require(api.fetch(reader) == -1, 'Fetch overwrote a deferred input')
        require(api.diagnostics(3, reader)[0][0] == 'HY010', 'Mixed deferred diagnostic')
        require((value.value, length.value) == (42, -2), 'Deferred input changed')
        api.ok(send(writer, C.byref(value), 4), 3, writer, 'Send mixed input')
        api.ok(request(writer, C.byref(token)), 3, writer, 'Finish mixed input')
        api.data(writer, 1, 1, b'42')
        api.ok(api.fetch(reader), 3, reader, 'Resume reader')
        require((value.value, length.value) == (73, 4), 'Reader position or binding changed')
        api.ok(assign(reader, 10010, None, 0), 3, reader, 'Restore reader')
        api.ok(assign(writer, 10011, None, 0), 3, writer, 'Restore writer')
    print('PASS mixed descriptor deferred guard and resume')


def browse_checks(api, dbc, name):
    from test_windows_odbc import DRIVER
    dm = C.WinDLL('odbc32.dll')
    browse = dm.SQLBrowseConnectW
    browse.argtypes, browse.restype = [P, P, S, P, S, P], S
    result, length = C.create_unicode_buffer(4096), S()

    def request(text, size=4096):
        return browse(dbc, textbuf(text, 'W'), -3, result, size, C.byref(length))

    driver = 'DRIVER={' + DRIVER + '};'
    require(request(driver, 5) == 99 and length.value > 5, 'Browse prompt truncation')
    api.ok(api.disconnect(dbc), 2, dbc, 'Cancel browse')
    require(request(driver) == 99 and 'Database' in result.value, 'Database prompt')
    for text in ('Database=:memory:;', f'DSN={name};'):
        api.ok(request(text), 2, dbc, 'Browse connect', (0, 1))
        try:
            require(length.value == len(result.value) and length.value > 0, 'Browse length')
            api.value(dbc, 'SELECT 37', b'37')
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, 'Close browse')
    print('PASS browse prompt, cancel, completion and DSN')


def metadata_checks(api, dbc):
    dm = C.WinDLL('odbc32.dll')

    def fn(name, *args):
        f = getattr(dm, name)
        f.argtypes, f.restype = args, S
        return f

    functions = fn('SQLGetFunctions', P, U, P)
    for number in (21, 55, 56):
        flag = U()
        api.ok(functions(dbc, number, C.byref(flag)), 2, dbc, 'Capability')
        require(flag.value == 1, f'Missing function {number}')
    put = fn('SQLSetCursorNameW', P, P, S)
    get = fn('SQLGetCursorNameW', P, P, S, P)
    attr = fn('SQLGetStmtAttrW', P, I, P, I, P)
    field = fn('SQLGetDescFieldW', P, S, S, P, I, P)
    columns = fn('SQLColumnPrivilegesW', P, P, S, P, S, P, S, P, S)
    count = fn('SQLNumResultCols', P, P)
    buf, length = C.create_unicode_buffer(300), S()
    cursor = 'Cur_' + 'Деталь' * 20
    with api.handle(3, dbc) as st, api.handle(3, dbc) as other:
        api.ok(put(st, textbuf(cursor, 'W'), -3), 3, st, 'Cursor name')
        require(put(other, textbuf(cursor, 'W'), -3) == -1, 'Duplicate name accepted')
        require(get(st, buf, 5, C.byref(length)) == 1 and length.value == len(cursor),
                'Truncated cursor length')
        api.ok(get(st, buf, len(buf), C.byref(length)), 3, st, 'Read cursor')
        require(buf.value == cursor, 'Cursor name changed')
        api.exec(st, 'SELECT id FROM sample')
        desc = P()
        api.ok(attr(st, 10012, C.byref(desc), C.sizeof(desc), None), 3, st, 'IRD')
        for code, expected in [(18, 'id'), (22, 'id'), (15, 'sample'), (23, 'sample')]:
            api.ok(field(desc, 1, code, buf, C.sizeof(buf), None), 4, desc, 'IRD origin')
            require(buf.value == expected, f'IRD field {code} returned {buf.value!r}')
        api.ok(columns(other, None, 0, None, 0, textbuf('sample', 'W'), -3, None, 0),
               3, other, 'Column privileges')
        api.ok(count(other, C.byref(length)), 3, other, 'Privilege columns')
        require(length.value == 8 and api.fetch(other) == 0, 'Unexpected privilege metadata')
    print('PASS cursor names, IRD origins and column privileges')
    column = fn('SQLColAttributeW', P, U, U, P, S, P, P)

    def number(handle, index, code, kind):
        result = kind(-1)
        api.ok(field(handle, index, code, C.byref(result), C.sizeof(result), None),
               4, handle, f'Descriptor field {index}/{code}')
        return result.value

    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE meta41(i INTEGER, d DOUBLE, t VARCHAR(17), b BLOB)')
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT i, d, t, b FROM meta41')
        desc = P()
        api.ok(attr(st, 10012, C.byref(desc), C.sizeof(desc), None), 3, st, 'Metadata IRD')
        for index, radix in enumerate((10, 2, 0, 0), 1):
            require(number(desc, index, 32, I) == radix, f'Radix {index}')
            require(number(desc, index, 12, I) == int(index == 3), f'Case sensitivity {index}')
            for code, kind in ((6, L), (9, S), (10, S), (12, I), (13, S), (32, I)):
                value = L(-1)
                api.ok(column(st, index, code, None, 0, None, C.byref(value)),
                       3, st, f'Column attribute {index}/{code}')
                actual = number(desc, index, code, kind)
                require(actual == value.value, f'Field {index}/{code}: {actual} vs {value.value}')
            for code in (1012, 35):
                require(number(desc, index, code, S) == 0, f'Named non-rowversion {code}')
        for index, bits in ((1, 10), (2, 53)):
            require(number(desc, index, 1005, S) == bits, f'Precision {index}')
            for code in (1003, 1013):
                require(number(desc, index, code, L) == 0, f'Numeric length {index}/{code}')
        for index, code, expected in [(1, 14, 'integer'), (2, 29, 'double'),
                                      (3, 27, "'"), (4, 27, "X'"), (4, 28, "'")]:
            buf.value = type(buf.value)()
            api.ok(field(desc, index, code, buf, C.sizeof(buf), None), 4, desc, 'IRD string')
            require(buf.value.lower() == expected.lower(), f'IRD string {index}/{code}: {buf.value!r}')
    with api.handle(3, dbc) as st:
        value, size, ipd = I(41), L(4), P()
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(size)),
               3, st, 'Integer parameter')
        api.exec(st, 'SELECT ?')
        api.ok(attr(st, 10013, C.byref(ipd), C.sizeof(ipd), None), 3, st, 'Metadata IPD')
        for code, kind, expected in [(33, S, 1), (32, I, 10), (1012, S, 1), (12, I, 0)]:
            require(number(ipd, 1, code, kind) == expected, f'IPD field {code}')
        api.data(st, 1, 1, b'41')
    print('PASS IRD and IPD metadata and column attribute agreement')
    with api.handle(3, dbc) as st:
        value101, size101, ipd101 = C.create_string_buffer(b'1'), L(1), P()
        api.ok(attr(st, 10013, C.byref(ipd101), C.sizeof(ipd101), None), 3, st, 'Parameter metadata')
        unit101 = C.sizeof(buf) // len(buf)
        for target, name101, unsigned in ((4, 'integer', 0), (-5, 'bigint', 0), (8, 'double', 0),
                                          (12, 'varchar', 1), (-3, 'varbinary', 1),
                                          (91, 'date', 1), (92, 'time', 1), (93, 'timestamp', 1)):
            api.ok(api.param(st, 1, 1, 1, target, 32, 0, value101, 2, C.byref(size101)),
                   3, st, 'Rebind parameter metadata')
            require(number(ipd101, 0, 1001, S) == 1, 'IPD count before prepare')
            for code in (14, 29):
                expected101 = name101.encode() if isinstance(buf.value, bytes) else name101
                length101 = I()
                api.ok(field(ipd101, 1, code, buf, C.sizeof(buf), C.byref(length101)),
                       4, ipd101, f'Parameter type name {target}/{code}')
                require(buf.value == expected101 and length101.value == unit101 * len(name101),
                        f'Parameter type {target}/{code}: {buf.value!r}, bytes {length101.value}')
            require(number(ipd101, 1, 8, S) == unsigned, f'Parameter unsigned {target}')
        require(field(ipd101, 1, 14, buf, 4 * unit101, C.byref(length101)) == 1,
                'Expected truncated parameter type name')
        require(api.diagnostics(4, ipd101)[0][0] == '01004' and buf.value == expected101[:3]
                and length101.value == len(name101) * unit101, 'Parameter type truncation diagnostic')
    print('PASS IPD type names, signedness, rebind and truncation')
    typeinfo = fn('SQLGetTypeInfoW', P, S)
    expected102 = {
        6: (b'53', None, None, b'6', None, b'2'),
        4: (b'10', None, None, b'4', None, b'10'),
        8: (b'53', None, None, b'8', None, b'2'),
        91: (b'10', b"'", b"'", b'9', b'1', None),
        92: (b'18', b"'", b"'", b'9', b'2', None),
        93: (b'29', b"'", b"'", b'9', b'3', None),
        -3: (b'255', b"X'", b"'", b'-3', None, None),
        -4: (b'65536', b"X'", b"'", b'-4', None, None),
    }

    def read102(handle, index):
        out, length = C.create_string_buffer(64), L()
        api.ok(api.get(handle, index, 1, out, 64, C.byref(length)), 3, handle, 'Type information')
        return None if length.value == -1 else out.value

    def check102(handle, target):
        seen = set()
        while True:
            rc = api.fetch(handle)
            if rc == 100:
                break
            api.ok(rc, 3, handle, 'Fetch type information')
            name = read102(handle, 1)
            code = int(read102(handle, 2))
            require(not target or code == target, f'Filtered type {target} returned {code}')
            if name in (b'wchar', b'wvarchar'):
                require(code == {b'wchar': -8, b'wvarchar': -9}[name], f'Changed type {name} {code}')
            if code in expected102:
                row = tuple(read102(handle, col) for col in (3, 4, 5, 16, 17, 18))
                require(row == expected102[code], f'Type metadata {code}: {row}')
            seen.add(code)
        require(({target} if target else set(expected102)) <= seen, f'Missing type {target}: {seen}')

    with api.handle(3, dbc) as catalog:
        api.ok(typeinfo(catalog, 0), 3, catalog, 'All types')
        for target in (*expected102, -8, -9):
            with api.handle(3, dbc) as filtered:
                api.ok(typeinfo(filtered, target), 3, filtered, 'Filtered types')
                if target in expected102:
                    check102(filtered, target)
        check102(catalog, 0)
    api.value(dbc, "SELECT hex(X'410042')", b'410042')
    print('PASS SQLGetTypeInfo datetime, numeric radix, BLOB literals and concurrent catalog')
    with api.handle(3, dbc) as st:
        api.exec(st, 'BEGIN')
        api.exec(st, 'CREATE TABLE meta103(i INTEGER, f DOUBLE, d DATE, t TIME, '
                 'ts TIMESTAMP, v VARCHAR(17), b VARBINARY(19), l LONGVARBINARY)')
    with api.handle(3, dbc) as st:
        api.ok(api.columns['W'](st, None, 0, None, 0, textbuf('meta103', 'W'), -3, None, 0),
               3, st, 'SQLColumns metadata')
        expected103 = {
            b'i': (4, 10, 0, 10, 4, None, None),
            b'f': (8, 53, None, 2, 8, None, None),
            b'd': (91, 10, None, None, 9, 1, None),
            b't': (92, 8, 0, None, 9, 2, None),
            b'ts': (93, 23, 3, None, 9, 3, None),
            b'b': (-3, 19, None, None, -3, None, 19),
            b'l': (-4, 65536, None, None, -4, None, 65536),
        }
        for ordinal in range(1, 9):
            api.ok(api.fetch(st), 3, st, 'Fetch SQLColumns metadata')
            name103 = read102(st, 4)
            values103 = tuple(None if raw is None else int(raw) for raw in
                              (read102(st, col) for col in (5, 7, 9, 10, 14, 15, 16)))
            if name103 == b'v':
                require(values103 in ((12, 17, None, None, 12, None, 17),
                                      (-9, 17, None, None, -9, None, 34)), f'VARCHAR {values103}')
            else:
                require(values103 == expected103[name103], f'SQLColumns {name103}: {values103}')
            require(int(read102(st, 17)) == ordinal, 'Column ordinal')
        require(api.fetch(st) == 100, 'Unexpected SQLColumns row')
    with api.handle(3, dbc) as st:
        api.exec(st, 'ROLLBACK')
    print('PASS SQLColumns temporal subtypes, precision and octet lengths')
    with api.handle(3, dbc) as st:
        api.exec(st, 'BEGIN')
        api.exec(st, "CREATE TABLE meta103(a TEXT, b TEXT DEFAULT null, c TEXT DEFAULT 'NULL', "
                 "d TEXT DEFAULT '', e TEXT DEFAULT 'O''Brien', f INTEGER DEFAULT -17, "
                 "g BLOB DEFAULT X'410042', h TEXT DEFAULT CURRENT_TIMESTAMP, "
                 "i INTEGER DEFAULT (1+2), j TEXT DEFAULT ('a'||'b'), k REAL DEFAULT 1.2e-3, l TEXT DEFAULT '" + 'z' * 56 + "')")
    with api.handle(3, dbc) as st:
        api.ok(api.columns['W'](st, None, 0, None, 0, textbuf('meta103', 'W'), -3, None, 0),
               3, st, 'SQLColumns defaults')
        defaults104 = []
        for expected in (None, b'NULL', b"'NULL'", b"''", b"'O''Brien'", b'-17',
                         b"X'410042'", b'CURRENT_TIMESTAMP', b'(1+2)', b"('a'||'b')", b'1.2e-3',
                         b"'" + b'z' * 56 + b"'"):
            api.ok(api.fetch(st), 3, st, 'Fetch column default')
            actual = read102(st, 13)
            require(actual == expected, f'COLUMN_DEF {actual!r}, expected {expected!r}')
            defaults104.append('' if actual is None else ' DEFAULT ' + actual.decode('ascii'))
        require(api.fetch(st) == 100, 'Unexpected default')
    with api.handle(3, dbc) as st:
        definitions = ','.join(f'c{idx}{suffix}' for idx, suffix in enumerate(defaults104))
        api.exec(st, f'CREATE TABLE copy104({definitions})')
        api.exec(st, 'INSERT INTO copy104 DEFAULT VALUES')
    api.value(dbc, "SELECT hex(c6)||':'||c8||':'||c9 FROM copy104", b'410042:3:ab')
    with api.handle(3, dbc) as st:
        api.exec(st, 'ROLLBACK')
    print('PASS SQLColumns defaults and schema round trip')
    with api.handle(3, dbc) as st:
        api.exec(st, 'BEGIN')
        api.exec(st, 'CREATE TABLE meta103(base INTEGER, calc1 INTEGER AS (base+1) VIRTUAL, '
                 'note VARCHAR(12), calc2 INTEGER AS (base*2) STORED, tail INTEGER)')
        api.exec(st, "INSERT INTO meta103(base,note,tail) VALUES(7,'ok',99)")
    all105 = [(b'base', 1), (b'calc1', 2), (b'note', 3), (b'calc2', 4), (b'tail', 5)]
    for pattern, expected105 in ((None, all105), ('calc%', all105[1::2]), ('calc2', [all105[3]])):
        with api.handle(3, dbc) as st:
            col105 = textbuf(pattern, 'W') if pattern else None
            api.ok(api.columns['W'](st, None, 0, None, 0, textbuf('meta103', 'W'), -3,
                                    col105, -3 if pattern else 0), 3, st, 'Generated columns')
            actual105 = []
            while True:
                rc = api.fetch(st)
                if rc == 100:
                    break
                api.ok(rc, 3, st, 'Fetch generated column')
                key105 = read102(st, 4)
                if key105.startswith(b'calc'):
                    require(read102(st, 5) == b'4' and read102(st, 13) is None,
                            f'Generated column type or default {key105}')
                actual105.append((key105, int(read102(st, 17))))
            require(actual105 == expected105, f'Generated columns {pattern}: {actual105}')
    api.value(dbc, "SELECT calc1||':'||calc2 FROM meta103", b'8:14')
    with api.handle(3, dbc) as st:
        api.exec(st, 'ROLLBACK')
    print('PASS SQLColumns generated columns, filters and ordinals')
    with api.handle(3, dbc) as st:
        api.exec(st, 'BEGIN')
        api.exec(st, 'CREATE TABLE meta106(id INTEGER PRIMARY KEY, base INTEGER, '
                 'v INTEGER AS (base+1) VIRTUAL, stored INTEGER AS (base*2) STORED)')
        api.exec(st, 'INSERT INTO meta106(id,base) VALUES(1,7)')
    position106 = fn('SQLSetPos', P, UL, U, U)
    set106 = fn('SQLSetStmtAttrW', P, I, P, I)
    for alias106 in (True, False):
        with api.handle(3, dbc) as st:
            api.ok(set106(st, 6, 3, 0), 3, st, 'Static generated cursor')
            sql106 = 'SELECT id, base, v, stored FROM meta106'
            if alias106:
                sql106 = 'SELECT id, base AS v, v AS base, stored AS calculated FROM meta106'
            api.exec(st, sql106)
            ird106 = P()
            api.ok(attr(st, 10012, C.byref(ird106), C.sizeof(ird106), None), 3, st, 'Generated IRD')
            for idx, expected in enumerate((2, 2, 0, 0), 1):
                reported = L(-1)
                api.ok(column(st, idx, 10, None, 0, None, C.byref(reported)), 3, st, 'Updatability')
                pair = (reported.value, number(ird106, idx, 10, S))
                require(pair == (expected, expected), f'Updatability {alias106}/{idx}: {pair}')
                base106 = ('id', 'base', 'v', 'stored')[idx - 1]
                if isinstance(buf.value, bytes):
                    base106 = base106.encode()
                api.ok(field(ird106, idx, 22, buf, C.sizeof(buf), None), 4, ird106, 'IRD base name')
                require(buf.value == base106, f'IRD source {idx}: {buf.value!r}')
                buf.value = type(buf.value)()
                api.ok(column(st, idx, 22, buf, C.sizeof(buf), C.byref(length), None),
                       3, st, 'Column base name')
                require(buf.value == base106, f'Column source {idx}: {buf.value!r}')
            if alias106:
                continue
            values106, sizes106 = [I() for _ in range(3)], [L() for _ in range(3)]
            for idx, (value, size) in enumerate(zip(values106, sizes106), 2):
                api.ok(api.bind(st, idx, 4, C.byref(value), 4, C.byref(size)), 3, st, 'Bind generated')
            api.ok(api.fetch(st), 3, st, 'Fetch generated')
            values106[0].value = 12
            require(position106(st, 1, 2, 0) == -1, 'Explicit generated write accepted')
            api.value(dbc, 'SELECT base FROM meta106', b'7')
            sizes106[1].value = sizes106[2].value = -6
            api.ok(position106(st, 1, 2, 0), 3, st, 'Update source with SQL_COLUMN_IGNORE')
    api.value(dbc, "SELECT v||':'||stored FROM meta106", b'13:24')
    with api.handle(3, dbc) as st:
        api.exec(st, 'ROLLBACK')
    print('PASS generated column updatability, aliases and positioned update')
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE meta107(a INTEGER NOT NULL, b VARCHAR(20), '
                 'c BLOB NOT NULL, d DATE, t TIME NOT NULL, ts TIMESTAMP)')
        api.exec(st, 'SELECT a, b, c, d, t, ts FROM meta107')
        ird107 = P()
        record107 = fn('SQLGetDescRecW', P, S, P, S, P, P, P, P, P, P, P)
        api.ok(attr(st, 10012, C.byref(ird107), C.sizeof(ird107), None), 3, st, 'Result IRD')
        for idx, types in enumerate(((4,), (12, -9), (-2,), (91,), (92,), (93,)), 1):
            typ, nullable = S(), S(-1)
            api.ok(api.describe['W'](st, idx, buf, len(buf), C.byref(length), C.byref(typ),
                                     C.byref(UL()), C.byref(S()), C.byref(nullable)),
                   3, st, 'Describe result column')
            require(typ.value in types, f'Column {idx} unexpected type {typ.value}')
            verbose, subtype, nullcode = S(), S(), S(-1)
            api.ok(record107(ird107, idx, buf, len(buf), C.byref(length), C.byref(verbose),
                             C.byref(subtype), None, None, None, C.byref(nullcode)),
                   4, ird107, 'Read result descriptor record')
            require((verbose.value, subtype.value, nullcode.value) ==
                    (9 if idx >= 4 else typ.value, max(0, idx - 3), (idx - 1) % 2),
                    f'Descriptor record {idx}: {verbose.value}/{subtype.value}/{nullcode.value}')
            for code, wanted in ((1008, (idx - 1) % 2), (2, typ.value),
                                 (1002, 9 if idx >= 4 else typ.value)):
                reported = L(-1)
                api.ok(column(st, idx, code, None, 0, None, C.byref(reported)), 3, st, 'Column field')
                values = (reported.value, number(ird107, idx, code, S))
                if code == 1008:
                    values += (nullable.value,)
                require(all(v == wanted for v in values),
                        f'Result column {idx}, field {code}: {values}, expected {wanted}')
    print('PASS result nullability, concise and verbose SQL types')
    with api.handle(3, dbc) as st:
        wide108 = not isinstance(buf.value, bytes)
        alias108 = 'Я😀Ж' if wide108 else 'abcd'
        api.exec(st, f'SELECT a AS "{alias108}" FROM meta107')
        def describe108(out, cap):
            length.value = -1
            typ.value = 0
            return api.describe['W'](st, 1, out, cap, C.byref(length), C.byref(typ),
                                     None, None, None)
        api.ok(describe108(None, 0), 3, st, 'Measure column name')
        require(length.value == 4, f'Column name length {length.value}')
        for cap in (1, 3, 4):
            C.memset(C.addressof(buf), 65, C.sizeof(buf))
            rc = describe108(buf, cap)
            require(rc == 1 and length.value == 4 and typ.value == 4,
                    f'Column name truncation {cap}: rc={rc}, length={length.value}')
            require(api.diagnostics(3, st)[0][0] == '01004', 'Missing column truncation warning')
            prefix108 = {1: '', 3: 'Я', 4: 'Я😀'}[cap] if wide108 else b'abcd'[:cap - 1]
            require(buf.value == prefix108, f'Column prefix {buf.value!r}')
            unit108 = C.sizeof(buf) // len(buf)
            require(C.string_at(C.addressof(buf) + cap * unit108, unit108) == b'A' * unit108,
                    'Column name exceeded capacity')
        for cap in (5, 20000):
            out108 = C.create_unicode_buffer(cap)
            api.ok(describe108(out108, cap), 3, st, 'Retry column name')
            require(out108.value == (alias108 if wide108 else b'abcd') and length.value == 4,
                    f'Column retry {cap}: {out108.value!r}, length={length.value}')
        print('PASS SQLDescribeCol length, truncation and retry')
        legacy110 = fn('SQLColAttributesW', P, U, U, P, S, P, P)
        for attr110, code in ((column, 18), (column, 1011), (legacy110, 1), (legacy110, 18)):
            unit109 = 2 if wide108 else 1
            length.value = -1
            rc = attr110(st, 1, code, None, 0, C.byref(length), None)
            require(rc == 0 and length.value == 4 * unit109,
                    f'Attribute length {code}: rc={rc}, bytes={length.value}')
            for cap in (1, 3, 4, 5):
                C.memset(C.addressof(buf), 65, C.sizeof(buf))
                rc = attr110(st, 1, code, buf, cap * unit109, C.byref(length), None)
                require(rc == int(cap < 5) and length.value == 4 * unit109,
                        f'Attribute {code}/{cap}: rc={rc}, bytes={length.value}')
                if rc == 1:
                    require(api.diagnostics(3, st)[0][0] == '01004', 'Attribute truncation diagnostic')
                prefix109 = {1: '', 3: 'Я', 4: 'Я😀', 5: alias108}[cap] if wide108 else b'abcd'[:cap - 1]
                require(buf.value == prefix109, f'Attribute prefix {buf.value!r}')
                require(C.string_at(C.addressof(buf) + cap * unit109, unit109) == b'A' * unit109,
                        'Attribute exceeded capacity')
        print('PASS SQLColAttributes legacy name and label lengths')
    with api.handle(3, dbc) as st:
        api.exec(st, 'SELECT b,c FROM meta107')
        for idx, code, expected in ((1, 14, 'varchar'), (1, 29, 'varchar'), (2, 27, "X'"), (2, 28, "'")):
            api.ok(column(st, idx, code, buf, C.sizeof(buf), C.byref(length), None),
                   3, st, 'Type and literal attributes')
            text109 = buf.value if wide108 else buf.value.decode('ascii')
            require((text109.lower() in (expected, 'wvarchar') if idx == 1 else text109 == expected) and
                    length.value == len(text109) * unit109, f'Attribute {code}: {text109!r}')
    print('PASS SQLColAttribute string lengths, truncation and literal attributes')
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE meta111(v VARCHAR(17), b VARBINARY(19), t TEXT)')
        api.exec(st, 'SELECT v,b,t FROM meta111')
        ird111 = P()
        api.ok(attr(st, 10012, C.byref(ird111), C.sizeof(ird111), None), 3, st, 'Length IRD')
        for request111, code111 in ((column, 1001), (legacy110, 0)):
            for index111 in (0, 1, 9):
                total111 = L(-1)
                api.ok(request111(st, index111, code111, None, 0, None, C.byref(total111)),
                       3, st, f'Column count {code111}/{index111}')
                require(total111.value == 3, f'Count {code111}/{index111}: {total111.value}')
        require(number(ird111, 0, 1001, S) == 3, 'IRD column count')
        for idx, chars in enumerate((17, 19, 65536), 1):
            sqltype111 = number(ird111, idx, 2, S)
            octets111 = chars * (2 if sqltype111 in (-8, -9, -10) else 1)
            for code, wanted in ((1003, chars), (1013, octets111)):
                current = L(-1)
                api.ok(column(st, idx, code, None, 0, None, C.byref(current)), 3, st, 'Column length')
                pair111 = (current.value, number(ird111, idx, code, L))
                require(pair111 == (wanted, wanted), f'Lengths {idx}/{code}: {pair111}, expected {wanted}')
            actual111 = L(-1)
            api.ok(record107(ird111, idx, buf, len(buf), C.byref(length), None, None,
                             C.byref(actual111), None, None, None), 4, ird111, 'Record length')
            require(actual111.value == octets111, f'Record {idx}: {actual111.value}')
        require(api.fetch(st) == 100, 'Expected empty metadata fixture')
    print('PASS column count and descriptor octet lengths')
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE display112(a VARBINARY(19), b BLOB(7), '
                     'c LONGVARBINARY, d VARCHAR(17), e INTEGER)')
        api.exec(st, 'SELECT a,b,c,d,e FROM display112')
        ird = P()
        api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'Display IRD')
        for idx, expected in enumerate((38, 14, 131072, 17, 11), 1):
            widths = [number(ird, idx, 6, L)]
            for request in (column, legacy110):
                width = L(-1)
                api.ok(request(st, idx, 6, None, 0, None, C.byref(width)), 3, st, 'Display size')
                widths.append(width.value)
            require(widths == [expected] * 3, f'Display size {idx}: {widths}, expected {expected}')
            if idx <= 3:
                require(number(ird, idx, 1013, L) == expected // 2, f'Binary byte length {idx}')
    print('PASS binary display sizes and byte lengths')
    with api.handle(3, dbc) as st:
        api.exec(st, 'CREATE TEMP TABLE stamp113(a TIMESTAMP, b TIMESTAMP(0), '
                     'c TIMESTAMP(1), d TIMESTAMP(6), e TIMESTAMP(9), f DATETIME(2))')
        api.exec(st, 'SELECT * FROM stamp113')
        ird = P()
        api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'Timestamp IRD')
        for idx, precision in enumerate((3, 0, 1, 6, 9, 2), 1):
            width = 20 + precision if precision else 19
            size, digits = UL(), S(-1)
            api.ok(api.describe['W'](st, idx, buf, len(buf), C.byref(length), None,
                                     C.byref(size), C.byref(digits), None), 3, st, 'Timestamp size')
            require((size.value, digits.value) == (width, precision),
                    f'Timestamp {idx}: {size.value}/{digits.value}, expected {width}/{precision}')
            for code, wanted, kind in ((6, width, L), (1005, precision, S)):
                values = [number(ird, idx, code, kind)]
                for request in (column, legacy110):
                    value = L(-1)
                    api.ok(request(st, idx, code, None, 0, None, C.byref(value)), 3, st, 'Timestamp field')
                    values.append(value.value)
                require(values == [wanted] * 3, f'Timestamp {idx}/{code}: {values}, expected {wanted}')
    print('PASS timestamp display widths and fractional precision')


DETACH_CASES = ('both', 'first', 'second')
ARD_PROBES = ('implicit', 'idle', 'preload', 'reverse-bind', 'reverse-read', 'length')
SAFE_CASES = tuple('safe-' + name for name in ARD_PROBES)
RELEASE_CASES = DETACH_CASES + ARD_PROBES + SAFE_CASES + ('compare-safe', 'compare-implicit')


def implicit_dm_rows(mode=None):
    from test_windows_odbc import DRIVER, ODBC

    api = ODBC()
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'Version')
        with api.handle(2, env) as dbc:
            text = 'DRIVER={' + DRIVER + '};Database=:memory:;'
            if mode in ('compare-safe', 'compare-implicit'):
                import os
                text = "DSN=" + os.environ["CIS_ARD_DSN"] + ";Database=:memory:;"
                trace = Path(os.environ["CIS_ARD_LOG"])
                print("Synthetic connection trace", trace, flush=True)
            api.ok(api.driverconnect['W'](dbc, None, textbuf(text, 'W'), -3, None, 0, None, 0),
                   2, dbc, 'Driver Manager connection')
            try:
                indices = {None: (), "both": (0, 1), "first": (0,), "second": (1,)}.get(mode, ())
                managed = mode in SAFE_CASES or mode == 'compare-safe'
                variant = mode[5:] if mode in SAFE_CASES else mode
                shared_rows(api, dbc, C.WinDLL("odbc32.dll"), managed or bool(indices),
                            "DM detach " + (mode or "implicit"), None if managed else indices, variant)
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, 'Driver Manager disconnect')


def check_dsn_file(expected, stored, source):
    """Allow Windows 8.3 parent aliases, but require the exact Unicode leaf and file."""
    actual = Path(stored)
    print(source, 'expected leaf', ascii(expected.name), 'actual leaf', ascii(actual.name),
          'exact spelling', stored == str(expected))
    require(actual.is_absolute() and actual.name == expected.name,
            f'{source}: wrong Unicode database filename')
    try:
        same = actual.samefile(expected)
        print(source, 'same file', same, 'resolved paths equal',
              actual.resolve() == expected.resolve())
    except OSError as exc:
        raise AssertionError(f'{source}: cannot identify saved file ({exc.errno})') from exc
    require(same, f'{source}: different database file')


def unicode_dsn_checks(reg, api, dbc, *, interactive):
    import sqlite3
    import tempfile
    from contextlib import closing
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import dialog

    with tempfile.TemporaryDirectory() as folder:
        first = Path(folder) / '1-База-東-137.db'
        second = Path(folder) / '2-База-東京-😃-137.db'
        for marker, database in enumerate((first, second), 1):
            with closing(sqlite3.connect(database)) as seed:
                seed.execute('CREATE TABLE dsn137(marker INTEGER)')
                seed.execute('INSERT INTO dsn137 VALUES(?)', (marker,))
                seed.commit()
        with user_dsn(reg, first, api.installed_dll, 0, 0, 0) as name:
            def verify(path, marker, previous=None):
                with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as profile:
                    stored = reg.QueryValueEx(profile, "Database")[0]
                check_dsn_file(path, stored, "DSN registry")
                if previous is not None:
                    require(stored == previous, "Cancel changed the stored Database value")
                for mode in ('W', 'A'):
                    api.ok(api.connect[mode](dbc, textbuf(name, mode), -3, None, 0, None, 0),
                           2, dbc, 'Unicode DSN SQLConnect' + mode)
                    try:
                        api.value(dbc, 'SELECT marker FROM dsn137', marker)
                    finally:
                        api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect SQLConnect')
                out, length = C.create_unicode_buffer(4096), S()
                api.ok(api.driverconnect['W'](dbc, None, textbuf(f'DSN={name};', 'W'), -3,
                                             out, len(out), C.byref(length), 0), 2, dbc, 'Unicode DSN')
                try:
                    values = [item.partition("=")[2] for item in out.value.split(";")
                              if item.lower().startswith("database=")]
                    require(len(values) == 1, "Expected one completed Database attribute")
                    check_dsn_file(path, values[0], "SQLDriverConnectW")
                    api.value(dbc, 'SELECT marker FROM dsn137', marker)
                finally:
                    api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect Unicode DSN')
                print('PASS Unicode DSN SQLConnect A/W and SQLDriverConnectW marker', marker)
                return stored

            verify(first, b'1')
            if not interactive:
                with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name,
                                 0, reg.KEY_SET_VALUE) as profile:
                    reg.SetValueEx(profile, 'Database', 0, reg.REG_SZ, str(second))
                verify(second, b'2')
                browse = C.WinDLL('odbc32.dll').SQLBrowseConnectW
                browse.argtypes, browse.restype = [P, P, S, P, S, P], S
                out, length = C.create_unicode_buffer(4096), S()
                api.ok(browse(dbc, textbuf(f'DSN={name};', 'W'), -3, out, len(out),
                              C.byref(length)), 2, dbc, 'Browse Unicode DSN')
                try:
                    require(f'Database={second};' in out.value, 'Unicode DSN browse output')
                    api.value(dbc, 'SELECT marker FROM dsn137', b'2')
                finally:
                    api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect DSN browse')
                require(set(Path(folder).iterdir()) == {first, second}, 'Unexpected extra database')
                print('PASS Unicode SQLBrowseConnectW registered DSN marker 2')
                return
            dialog(name, '1/2. На вкладке General нажмите Browse. В той же папке выберите '
                   'файл с началом 2-База. Затем '
                   'нажмите OK в настройках. Другие поля не меняйте.'
                   f'\n\nПапка с двумя файлами — {folder}',
                   True, 'Alpha.160 — сохранить второй файл')
            saved = verify(second, b'2')
            dialog(name, '2/2. На вкладке General в поле Database file должен быть файл '
                   'с началом 2-База. Через Browse выберите файл с началом 1-База. '
                   'Теперь нажмите Cancel в настройках. Не нажимайте OK.'
                   f'\n\nПапка с двумя файлами — {folder}',
                   False, 'Alpha.160 — отменить замену')
            verify(second, b'2', saved)
            require(set(Path(folder).iterdir()) == {first, second}, 'Unexpected extra database')
            print('PASS Unicode DSN dialog save, reopen and cancel')


def checks(reg, key, api, dbc, name):
    import os
    direct_rows(api.installed_dll)
    manager_checks(reg, key, api, dbc, name, interactive=os.environ.get('CIS_TEST_DSN_DIALOG') == '1')


def manager_checks(reg, key, api, dbc, name, *, interactive=False):
    from test_windows_odbc import DRIVER, ODBC_INST

    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER, 0,
                     reg.KEY_READ | reg.KEY_WOW64_64KEY) as driver_key:
        version = reg.QueryValueEx(driver_key, 'DriverODBCVer')[0]
    print('Registered DriverODBCVer', version)
    require(version == '03.80', 'Expected x64 registration with DriverODBCVer 03.80')
    unicode_path_checks(api, dbc)
    comment_checks(api, dbc)
    unicode_dsn_checks(reg, api, dbc, interactive=interactive)
    browse_checks(api, dbc, name)
    for step, legacy in [(0, 0), (1, 0), (0, 1), (1, 1)]:
        reg.SetValueEx(key, "StepAPI", 0, reg.REG_SZ, str(step))
        reg.SetValueEx(key, "OEMCP", 0, reg.REG_SZ, str(legacy))
        api.ok(api.connect["W"](dbc, textbuf(name, "W"), -3, None, 0, None, 0), 2, dbc, "Connect")
        try:
            guid_reads(api, dbc, step)
            guid_writes(api, dbc, step)
            guid_text_inputs(api, dbc, step)
            parameter_description_checks(api, dbc)
            escape_marker_checks(api, dbc)
            embedded_reads(api, dbc, step, legacy)
            if not legacy:
                embedded_reads(api, dbc, step, legacy, odd=True)
            if not step:
                bound_text(api, dbc, legacy)
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, "Disconnect")
    for field in ("StepAPI", "OEMCP"):
        reg.SetValueEx(key, field, 0, reg.REG_SZ, "0")
    # The sized transfer regressions exercise the legacy mismatch diagnostics.
    reg.SetValueEx(key, "StrictDataLength", 0, reg.REG_SZ, "1")
    info = C.WinDLL("odbc32.dll").SQLGetInfoW
    info.argtypes, info.restype = [P, U, P, S, C.POINTER(S)], S
    api.ok(api.connect['W'](dbc, textbuf(name, 'W'), -3, None, 0, None, 0), 2, dbc, 'Connect')
    try:
        mode = C.c_uint32()
        api.ok(info(dbc, 153, C.byref(mode), C.sizeof(mode), C.byref(S())), 2, dbc, "Row count mode")
        require(mode.value == 2, "Expected SQL_PARC_NO_BATCH")
        with api.handle(3, dbc) as stmt:
            api.exec(stmt, 'CREATE TEMP TABLE batch(id INTEGER UNIQUE)')
        metadata_checks(api, dbc)
        legacy_checks(api, dbc)
        rowset_checks(api, dbc)
        descriptor_checks(api, dbc)
        bulk_checks(api, dbc)
        text_chunks(api, dbc)
        binary_chunks(api, dbc)
        binary_lengths(api, dbc)
        for rowwise in (False, True):
            api.ok(api.setattr(dbc, 102, P(0), 0), 2, dbc, 'Autocommit off')
            try:
                exercise(api, dbc, rowwise)
                offsets(api, dbc, rowwise)
                deferred(api, dbc, rowwise)
            finally:
                api.ok(api.endtran(2, dbc, 1), 2, dbc, 'Rollback')
                api.ok(api.setattr(dbc, 102, P(1), 0), 2, dbc, 'Autocommit on')
            api.value(dbc, 'SELECT count(*) FROM batch', b'0')
            print('PASS', 'row-wise' if rowwise else 'column-wise', 'and rollback')
    finally:
        api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect')


    # This key belongs to the disposable DSN used by the test harness.
    reg.DeleteValue(key, "StrictDataLength")
    reg.SetValueEx(key, "ReadOnly", 0, reg.REG_SZ, "1")
    api.ok(api.connect["W"](dbc, textbuf(name, "W"), -3, None, 0, None, 0), 2, dbc, "ReadOnly")
    try:
        bulk_checks(api, dbc, readonly=True)
    finally:
        api.ok(api.disconnect(dbc), 2, dbc, "Disconnect ReadOnly")



def release_child(mode, dll):
    import os
    import winreg
    from test_windows_odbc import ODBC_INI, user_dsn

    command = [sys.executable, '-X', 'utf8', __file__, '--release-case', mode]
    options = dict(capture_output=True, encoding='utf8', errors='replace', timeout=60)
    if mode not in ('compare-safe', 'compare-implicit'):
        return subprocess.run(command, **options)

    # Keep registry cleanup in the parent even if the child terminates abruptly.
    trace = log.with_suffix('.' + mode + '.trace')
    require(not trace.exists(), 'Trace already exists')
    with user_dsn(winreg, ':memory:', dll, 0, 0, 0) as name:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + chr(92) + name,
                            0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
            winreg.SetValueEx(key, 'Tracefile', 0, winreg.REG_SZ, str(trace))
        result = subprocess.run(command, env=dict(os.environ, CIS_ARD_DSN=name,
                                                  CIS_ARD_LOG=str(trace)), **options)
    print(mode, 'exit', result.returncode, 'trace', trace, flush=True)
    events = trace.read_bytes().splitlines() if trace.exists() else []
    for event in events:
        if event.startswith((b'-- ARD ', b'-- descriptor ')):
            print(event.decode('ascii'))
    require(b'-- descriptor restored' in events, 'Missing release trace')
    return result


def release_matrix(probe=False, check=False):
    """Compare association order without changing the installed driver."""
    dll = verified_driver_path()
    failures = []
    modes = DETACH_CASES + ARD_PROBES if probe else DETACH_CASES
    if check:
        modes = SAFE_CASES + ('compare-safe', 'compare-implicit')
    for mode in modes:
        try:
            result = release_child(mode, dll)
            print(result.stdout, result.stderr, 'case', mode, 'exit', result.returncode)
            if result.returncode:
                failures.append(mode)
        except subprocess.TimeoutExpired:
            print('Timeout', mode)
            failures.append(mode)
    if check:
        require(not set(failures).intersection(SAFE_CASES), 'Managed ARD release failed')
        print('PASS managed ARD release', flush=True)
        print('PASS managed ARD release', file=sys.__stdout__)
        if failures:
            print('Failed comparisons:', ', '.join(failures), file=sys.__stdout__)
    if probe:
        print('ARD probe failures', failures, flush=True)
    require(not failures, f'Failed release cases {failures}')
    if not (probe or check):
        print('PASS release matrix only. Full implicit DM release remains unresolved.')


if __name__ == '__main__':
    child = sys.argv[1:] == ["--implicit-dm"]
    prefix = "implicit-dm-" if child else "arrays-"
    diagnostic = Path(__file__).name.lower().startswith("release-")
    explicit = sys.argv[1:] == ['--explicit-detach'] and not diagnostic
    probe = sys.argv[1:] == ['--ard-probe']
    check = sys.argv[1:] == ["--ard-check"]
    matrix = check or probe or sys.argv[1:] == ["--release-matrix"] or (diagnostic and len(sys.argv) == 1)
    case = sys.argv[2] if len(sys.argv) == 3 and sys.argv[1] == "--release-case" else None
    if matrix or case:
        prefix = "release-" + (case if case in RELEASE_CASES else "matrix") + "-"
    if probe:
        prefix = "ard-probe-"
    if check:
        prefix = "ard-check-"
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime(prefix + '%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                if not (matrix or case in RELEASE_CASES or
                        (not diagnostic and (child or explicit or len(sys.argv) == 1))):
                    raise ValueError("Unknown test arguments. Run the script without options.")
                if matrix:
                    release_matrix(probe, check)
                    result = "PASS ARD comparison" if check else "PASS ARD probe" if probe else "PASS release matrix only"
                    print(result)
                    print(result, file=sys.__stdout__)
                    raise SystemExit(0)
                if case:
                    implicit_dm_rows(case)
                    raise SystemExit(0)
                if child:
                    implicit_dm_rows()
                    print("PASS implicit DM release")
                    raise SystemExit(0)
                main(checks)
                if explicit:
                    release_matrix()
                    summary = 'PASS alpha.160 explicit detach. Known issue open: implicit DM release with two statements.'
                    print(summary)
                    print(summary, file=sys.__stdout__)
                    raise SystemExit(0)
                print("PASS main suite. Checking implicit DM release in a separate process.")
                result = subprocess.run([sys.executable, "-X", "utf8", __file__, "--implicit-dm"],
                                        stdout=stream, stderr=stream, timeout=60)
                require(result.returncode == 0, f"Implicit DM release failed ({result.returncode}). See implicit-dm log.")
                print('PASS alpha.160')
            except Exception:
                traceback.print_exc()
                print("FAIL release check" if matrix or case else "FAIL alpha.160")
                if matrix:
                    print("FAIL release matrix. See", log, file=sys.__stdout__)
                raise SystemExit(1)
    print('PASS alpha.160')
