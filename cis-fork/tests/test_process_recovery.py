"""Check recovery after abrupt writer exit on Windows x64 and Linux with unixODBC."""
import argparse
import ctypes as C
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timezone
from hashlib import sha256
import multiprocessing as mp
import os
from pathlib import Path
import re
import sqlite3
import sys
import traceback

from test_windows_odbc import DRIVER, ODBC_INST, ODBC, P, S, L, require, user_dsn

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
WRITER_EXIT = 73
SIZE = 4194304


def manager():
    return C.WinDLL('odbc32.dll') if WIN else C.CDLL('libodbc.so.2')


def textbuf(text, mode):
    if mode == 'W':
        # Both managers use two-byte SQLWCHAR even when wchar_t is wider.
        return C.create_string_buffer((text + '\0').encode('utf-16le'))
    return C.create_string_buffer(text.encode('cp1251' if WIN else 'utf-8'))


class RecoveryAPI(ODBC):
    def exec(self, st, sql, mode='W'):
        self.ok(self.direct[mode](st, textbuf(sql, mode), -3), 3, st, 'SQLExecDirect' + mode)

    def diagnostics(self, typ, h):
        records = []
        for i in range(1, 10):
            state, msg = C.create_string_buffer(12), C.create_string_buffer(2048)
            native, size = C.c_int(), S()
            if self.diag(typ, h, i, state, C.byref(native), msg, 1024, C.byref(size)) not in (0, 1):
                break
            records.append((state.raw[:10].decode('utf-16le'), native.value,
                            msg.raw[:size.value * 2].decode('utf-16le', errors='replace')))
        return records


def source(db, dll):
    if WIN:
        import winreg
        return user_dsn(winreg, db, dll, 1, 1, 1)
    # Keep the library and database paths local to the test and its spawned writer.
    return nullcontext(f'DRIVER={{{dll}}};Database={{{db}}};NoWCHAR=1;NoCreat=1;')


@contextmanager
def connection(api, env, name, journal, mode, stream=False, catalog=False, readonly=False):
    text = (f'DSN={name};' if WIN else name) + f'JournalMode={journal};SyncPragma=FULL;Timeout=1000;'
    if readonly:
        text += "ReadOnly=1;"
    if catalog:
        text += "CatalogMode=Main;"
    if stream:
        text += "StepAPI=1;"
    if WIN:
        with api.connection(env, name, 'SQLDriverConnect'+mode, None, 1, 1, text) as session:
            yield session
        return
    with api.handle(2, env) as h:
        api.ok(api.driverconnect[mode](h, None, textbuf(text, mode), -3, None, 0, None, 0),
               2, h, 'SQLDriverConnect' + mode, (0, 1))
        try:
            yield h, None
        finally:
            api.ok(api.disconnect(h), 2, h, 'SQLDisconnect')


def column_name(api, st, mode, column):
    buf, length = C.create_string_buffer(b'?' * 128, 128), S(-1)
    api.ok(api.describe[mode](st, column, buf, 64, C.byref(length), None, None, None, None),
           3, st, 'SQLDescribeCol' + mode)
    require(0 <= length.value < 64, f'Unexpected column name length {length.value}')
    unit = 2 if mode == 'W' else 1
    end = length.value * unit
    require(buf.raw[end:end + unit] == bytes(unit), 'Unterminated column name')
    return buf.raw[:end].decode('utf-16le' if mode == 'W' else 'ascii')


def writer(name, journal, mode, phase, path):
    with path.open('x', encoding='utf8', buffering=1) as log:
        try:
            api = RecoveryAPI(manager())
            with api.handle(1) as env:
                api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
                with connection(api, env, name, journal, mode) as (h, _):
                    api.value(h, 'PRAGMA journal_mode', journal.lower().encode(), mode=mode)
                    api.value(h, 'PRAGMA synchronous', b'2', mode=mode)
                    api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Manual mode')
                    for sql in ('UPDATE Recovery SET v=2 WHERE id=1',
                                f'INSERT INTO Recovery VALUES(2,3,zeroblob({SIZE}))'):
                        with api.handle(3, h) as st:
                            api.exec(st, sql, mode)
                    api.value(h, 'SELECT sum(v) FROM Recovery', b'5', mode=mode)
                    for sql in ("ALTER TABLE Recovery ADD COLUMN stage TEXT DEFAULT 'new'",
                                "UPDATE Recovery SET stage='saved' WHERE id=2",
                                "CREATE INDEX SavedStage ON Recovery(stage)"):
                        with api.handle(3, h) as st:
                            api.exec(st, sql, mode)
                    api.value(h, 'SELECT stage FROM Recovery INDEXED BY SavedStage WHERE id=2',
                              b'saved', mode=mode)
                    if phase != "pending":
                        api.ok(api.endtran(2, h, 0), 2, h, 'Commit')
                    if phase == 'mixed':
                        # Spill dirty pages from a second, uncommitted transaction.
                        for sql in ('DROP INDEX SavedStage',
                                    'ALTER TABLE Recovery RENAME COLUMN stage TO draft',
                                    'CREATE INDEX DraftStage ON Recovery(draft)'):
                            with api.handle(3, h) as st:
                                api.exec(st, sql, mode)
                        api.value(h, 'SELECT draft FROM Recovery INDEXED BY DraftStage WHERE id=2',
                                  b'saved', mode=mode)
                        for sql in ('DELETE FROM Recovery WHERE id=1',
                                    f'UPDATE Recovery SET v=9,payload=randomblob({SIZE}) WHERE id=2',
                                    'INSERT INTO Recovery(id,v,payload) VALUES(4,8,NULL)'):
                            with api.handle(3, h) as st:
                                api.exec(st, sql, mode)
                        api.value(h, 'SELECT sum(v) FROM Recovery', b'17', mode=mode)
                    print('EXIT', journal, mode, phase, file=log, flush=True)
                    # Only this spawned test writer skips ODBC and Python cleanup.
                    os._exit(WRITER_EXIT)
        except Exception:
            traceback.print_exc(file=log)
            raise


def run_writer(folder, db, name, label, journal, mode, phase, note):
    path = folder / (label + '.log')
    child = mp.get_context('spawn').Process(target=writer, args=(name, journal, mode, phase, path))
    child.start()
    child.join(60)
    if child.is_alive():
        child.terminate()
        child.join()
        raise RuntimeError(f'{label}: test writer timed out')
    require(child.exitcode == WRITER_EXIT, f'{label}: writer exit {child.exitcode}, see {path}')
    sidecar = Path(str(db) + ('-wal' if journal == 'WAL' else '-journal'))
    size = sidecar.stat().st_size if sidecar.exists() else 0
    note('Writer exit', label, 'journal bytes', size)
    if journal == 'WAL' or phase != "committed":
        require(size > 0, f'{label}: missing recovery journal')


def check_catalog(api, h, mode, saved, note, label):
    dm = manager()
    stats = getattr(dm, 'SQLStatistics' + mode)
    stats.argtypes, stats.restype = [P, P, S, P, S, P, S, S, S], S
    args = (None, 0, None, 0, textbuf('Recovery', mode), -3)
    for kind, column in (('columns', 4), ('indexes', 6)):
        with api.handle(3, h) as st:
            if kind == 'columns':
                rc = api.columns[mode](st, *args, None, 0)
                expected = ['id', 'v', 'payload'] + (['stage'] if saved else [])
            else:
                rc = stats(st, *args, 1, 0)
                expected = ['sqlite_autoindex_0'] + (['SavedStage'] if saved else [])
            api.ok(rc, 3, st, kind)
            names = []
            while True:
                rc = api.fetch(st)
                if rc == 100:
                    break
                api.ok(rc, 3, st, 'Fetch catalog')
                buf, size = C.create_string_buffer(128), L()
                api.ok(api.get(st, column, 1, buf, len(buf), C.byref(size)), 3, st, kind)
                names.append(buf.value.decode('ascii'))
            require(names == expected, f'{label} {kind}: {names} expected {expected}')
    note('Catalog verified', label, 'saved' if saved else 'initial')

def check_bound_shape(api, h, mode, note, label, stream):
    """Bind once, change the projection, then reuse the original buffers."""
    dm = manager()
    close = dm.SQLCloseCursor
    close.argtypes, close.restype = [P], S
    count = dm.SQLNumResultCols
    count.argtypes, count.restype = [P, C.POINTER(S)], S

    def execute(sql):
        with api.handle(3, h) as ddl:
            api.exec(ddl, sql, mode)

    execute('CREATE TEMP TABLE BoundShape(id INTEGER PRIMARY KEY, v TEXT, payload BLOB)')
    execute("INSERT INTO BoundShape VALUES(4294967297,'first',X'410042FF')")
    with api.handle(3, h) as st:
        sql = 'SELECT * FROM BoundShape'
        api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'Prepare bound SELECT')
        key = C.c_int64()
        text = C.create_string_buffer(32)
        blob = C.create_string_buffer(32)
        lengths = (L * 3)()
        for col, (ctype, buf) in enumerate(((-25, key), (1, text), (-2, blob)), 1):
            indicator = C.cast(C.byref(lengths, (col-1)*C.sizeof(L)), C.POINTER(L))
            api.ok(api.bind(st, col, ctype, C.byref(buf), C.sizeof(buf), indicator),
                   3, st, 'Bind stable columns')
        for ddl, value, payload, extra in (
            (None, 'first', b'A\0B\xff', None),
            ('ADD COLUMN tag TEXT DEFAULT \'new\'', None, b'', 'tag'),
            ('RENAME COLUMN tag TO stage', '', None, 'stage'),
            ('DROP COLUMN stage', 'last', b'C\0D', None),
        ):
            if ddl:
                execute('ALTER TABLE BoundShape ' + ddl)
                literal = 'NULL' if value is None else f"'{value}'"
                binary = 'NULL' if payload is None else f"X'{payload.hex()}'"
                execute(f'UPDATE BoundShape SET v={literal},payload={binary}')
            key.value = -1
            lengths[:] = [-99]*3
            text.value = blob.value = b'unchanged'
            api.ok(api.execute(st), 3, st, 'Execute bound SELECT')
            api.ok(api.fetch(st), 3, st, 'Fetch bound SELECT')
            n = S()
            api.ok(count(st, C.byref(n)), 3, st, 'Bound result width')
            require(n.value == (4 if extra else 3), f'{label} {ddl}: width {n.value}')
            require(key.value == 4294967297 and lengths[0] == 8, f'{label} {ddl}: BIGINT')
            for col, buf, expected in ((1, text, None if value is None else value.encode()),
                                       (2, blob, payload)):
                size = lengths[col]
                require(size == (-1 if expected is None else len(expected)),
                        f'{label} {ddl}: indicator {col+1}={size}')
                if expected is not None:
                    require(buf.raw[:size] == expected, f'{label} {ddl}: data {col+1}')
            if extra:
                require(column_name(api, st, mode, 4) == extra, 'Extra column name')
                buf, length = C.create_string_buffer(16), L()
                api.ok(api.get(st, 4, 1, buf, len(buf), C.byref(length)), 3, st, 'Unbound data')
                require(buf.value == b'new' and length.value == 3, 'Extra column value')
            api.ok(close(st), 3, st, 'Close bound cursor')
            note('Bindings verified', label, ddl or 'initial', 'stream' if stream else 'buffered')
    with api.handle(3, h) as st:
        free_stmt = dm.SQLFreeStmt
        free_stmt.argtypes, free_stmt.restype = [P, C.c_ushort], S
        api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'Prepare ordinal SELECT')
        buf, length = C.create_string_buffer(32), L()
        api.ok(api.bind(st, 3, -2, buf, len(buf), C.byref(length)), 3, st, 'Bind ordinal 3')
        sentinel = b'?' * len(buf)
        for phase, change, expected in (
            ('original', None, b'C\0D'),
            ('removed', 'ALTER TABLE BoundShape DROP COLUMN payload', None),
            ('reused', "ALTER TABLE BoundShape ADD COLUMN replacement BLOB DEFAULT X'ABCD'", b'\xab\xcd'),
            ('unbound', "UPDATE BoundShape SET replacement=X'010002'", None),
        ):
            if phase == 'unbound':
                api.ok(free_stmt(st, 2), 3, st, 'SQL_UNBIND')
            if change:
                execute(change)
            buf.raw, length.value = sentinel, -99
            api.ok(api.execute(st), 3, st, 'Execute ordinal SELECT')
            api.ok(api.fetch(st), 3, st, 'Fetch ordinal SELECT')
            api.ok(count(st, C.byref(n)), 3, st, 'Ordinal result width')
            require(n.value == (2 if phase == 'removed' else 3), f'{label} {phase}: width {n.value}')
            if expected is None:
                require(buf.raw == sentinel and length.value == -99, f'{label} {phase}: binding touched')
            else:
                require(length.value == len(expected) and buf.raw[:len(expected)] == expected,
                        f'{label} {phase}: ordinal 3 length={length.value} data={buf.raw.hex()}')
            if phase == 'unbound':
                api.ok(api.get(st, 3, -2, buf, len(buf), C.byref(length)), 3, st, 'Read after unbind')
                require(length.value == 3 and buf.raw[:3] == b'\x01\0\x02', 'Unbound replacement')
            api.ok(close(st), 3, st, 'Close ordinal cursor')
            note('Ordinal verified', label, phase, 'stream' if stream else 'buffered')
        # Rebind with a smaller declared capacity and check the surrounding bytes.
        capacity = 3
        api.ok(api.bind(st, 3, -2, C.byref(buf, 1), capacity, C.byref(length)),
               3, st, 'Rebind small binary buffer')
        for phase, data in (('exact', b'A\0B'), ('long', b'C\0D\xffE'),
                            ('short', b'F'), ('empty', b'')):
            execute(f"UPDATE BoundShape SET replacement=X'{data.hex()}'")
            buf.raw, length.value = sentinel, -99
            api.ok(api.execute(st), 3, st, 'Execute small buffer SELECT')
            rc = api.fetch(st)
            diagnostics = api.diagnostics(3, st)
            truncated = len(data) > capacity
            detail = f'{label} {phase}: rc={rc} length={length.value} diagnostics={diagnostics}'
            require(rc == int(truncated), detail)
            require(any(d[0] == '01004' for d in diagnostics) == truncated, detail)
            require(length.value == len(data), detail)
            prefix = data[:capacity]
            require(buf.raw[1:1+len(prefix)] == prefix, detail)
            require(buf.raw[:1] == sentinel[:1] and buf.raw[1+capacity:] == sentinel[1+capacity:],
                    f'{detail} guard changed')
            api.ok(close(st), 3, st, 'Close small buffer cursor')
            note('Capacity verified', label, phase, 'stream' if stream else 'buffered')
    execute("DELETE FROM BoundShape")
    execute("INSERT INTO BoundShape(id,replacement) VALUES "
            "(1,X'410042'),(2,X'430044FF45'),(3,NULL),(4,X''),(5,X'464748')")
    with api.handle(3, h) as st:
        set_attr = dm.SQLSetStmtAttr
        set_attr.argtypes, set_attr.restype = [P, C.c_int, P, C.c_int], S
        fetched = C.c_size_t()
        status = (C.c_ushort * 3)()
        lengths = (L * 3)()
        data = C.create_string_buffer(11)
        for attr, value in ((27, 3), (25, status), (26, C.byref(fetched))):
            api.ok(set_attr(st, attr, value, 0), 3, st, f'Set rowset attribute {attr}')
        api.exec(st, 'SELECT replacement FROM BoundShape ORDER BY id', mode)
        api.ok(api.bind(st, 1, -2, C.byref(data, 1), 3, lengths), 3, st, 'Bind binary rowset')
        # SQL_ROW_SUCCESS_WITH_INFO applies only to the truncated row.
        for phase, code, rows, states, sizes in (
            ('mixed', 1, 3, [0, 6, 0], [3, 5, -1]),
            ('partial', 0, 2, [0, 0, 3], [0, 3]),
            ('end', 100, 0, [3, 3, 3], []),
        ):
            fetched.value = 99
            data.raw = b'?' * len(data)
            lengths[:] = [-99] * 3
            status[:] = [99] * 3
            rc = api.fetch(st)
            diag = api.diagnostics(3, st)
            detail = (f'{label} {phase}: rc={rc} rows={fetched.value} status={status[:]} '
                      f'lengths={lengths[:]} data={data.raw.hex()} diag={diag}')
            require(rc == code and fetched.value == rows and status[:] == states, detail)
            require(any(d[0] == '01004' for d in diag) == (phase == 'mixed'), detail)
            require(lengths[:rows] == sizes and data.raw[::10] == b'??', detail)
            if phase == 'mixed':
                require(data.raw[1:7] == b'A\0BC\0D', detail)
            if phase == 'partial':
                require(data.raw[4:7] == b'FGH', detail)
            note('Rowset verified', label, phase, 'stream' if stream else 'buffered')

    class BoundRow(C.Structure):
        _fields_ = [('key', C.c_int64), ('key_len', L), ('size', L),
                    ('payload', C.c_ubyte * 3), ('guard', C.c_ubyte * 5)]

    with api.handle(3, h) as st:
        stride = C.sizeof(BoundRow)
        block = (BoundRow * 8)()
        C.memset(block, 0xA5, C.sizeof(block))
        offset = C.c_size_t()
        # Row-wise binding, mutable byte offset, array size and result pointers.
        for attr, value in ((5, stride), (23, C.byref(offset)), (27, 3),
                            (25, status), (26, C.byref(fetched))):
            api.ok(set_attr(st, attr, value, 0), 3, st, f'Set offset attribute {attr}')
        api.exec(st, 'SELECT id+4294967296,replacement FROM BoundShape ORDER BY id', mode)
        for col, typ, field, width, indicator in (
            (1, -25, BoundRow.key, 8, BoundRow.key_len),
            (2, -2, BoundRow.payload, 3, BoundRow.size),
        ):
            ptr = C.cast(C.byref(block, indicator.offset), C.POINTER(L))
            api.ok(api.bind(st, col, typ, C.byref(block, field.offset), width, ptr),
                   3, st, 'Bind offset row')
        for base, first, code, states, sizes, values in (
            (4, 1, 1, [0, 6, 0], [3, 5, -1], [b'A\0B', b'C\0D', None]),
            (1, 4, 0, [0, 0, 3], [0, 3], [b'', b'FGH']),
            (0, 6, 100, [3, 3, 3], [], []),
        ):
            offset.value = base * stride
            before = bytes(block)
            status[:] = [99] * 3
            fetched.value = 99
            rc = api.fetch(st)
            diag = api.diagnostics(3, st)
            detail = f'{label} base={base} rc={rc} fetched={fetched.value} status={status[:]} diag={diag}'
            require(rc == code and fetched.value == len(sizes) and status[:] == states, detail)
            require(any(d[0] == '01004' for d in diag) == (code == 1), detail)
            end = (base + len(sizes)) * stride
            require(bytes(block)[:base*stride] == before[:base*stride] and
                    bytes(block)[end:] == before[end:], f'{detail} inactive rows changed')
            for i, value in enumerate(values):
                row = block[base+i]
                require(row.key == 4294967296 + first + i and row.key_len == 8, f'{detail} key {i}')
                require(row.size == sizes[i] and bytes(row.guard) == b'\xa5'*5, f'{detail} size/guard {i}')
                if value:
                    require(bytes(row.payload) == value, f'{detail} payload {i}')
            note('Offset verified', label, base, 'stream' if stream else 'buffered')
    check_parameter_shape(api, h, mode, note, label, stream, execute)
    execute('DROP TABLE BoundShape')
    check_prepared_write(api, h, mode, note, label, stream, execute)


def check_prepared_write(api, h, mode, note, label, stream, execute):
    """Reuse one INSERT across DDL, a duplicate key and savepoint rollback."""
    count = manager().SQLRowCount
    count.argtypes, count.restype = [P, C.POINTER(L)], S
    execute('CREATE TEMP TABLE WriteShape(id INTEGER PRIMARY KEY, payload BLOB)')
    with api.handle(3, h) as st:
        sql = 'INSERT INTO WriteShape(id,payload) VALUES(?,?)'
        api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'Prepare INSERT')
        key, key_len = C.c_int64(), L(8)
        data, size = C.create_string_buffer(16), L()
        api.ok(api.param(st, 1, 1, -25, -5, 19, 0, C.byref(key), 8, C.byref(key_len)),
               3, st, 'Bind INSERT key')
        api.ok(api.param(st, 2, 1, -2, -3, 16, 0, data, len(data), C.byref(size)),
               3, st, 'Bind INSERT payload')
        query = ("SELECT group_concat(item, ',') FROM (SELECT id || ':' || "
                 "ifnull(hex(payload),'') || ':' || typeof(payload) AS item FROM WriteShape ORDER BY id)")
        expected = []
        for phase, index, payload in (
            ('initial', 1, b'A\0B'), ('add', 2, None), ('duplicate', 1, b'bad'),
            ('retry', 3, b''), ('rollback', 2, b'\xff\0'), ('release', 3, b'end'),
        ):
            if phase == 'add':
                execute('SAVEPOINT write_shape')
                execute('ALTER TABLE WriteShape ADD COLUMN tag INTEGER DEFAULT 7')
            if phase == 'rollback':
                execute('ROLLBACK TO write_shape')
                expected = expected[:1]
                api.value(h, query, b','.join(expected), mode=mode)
                api.value(h, "SELECT count(*) FROM pragma_table_info('WriteShape')", b'2', mode=mode)
            if phase == 'release':
                execute('RELEASE write_shape')
            key.value = 4294967296 + index
            data.raw = (payload or b'').ljust(len(data), b'?')
            size.value = -1 if payload is None else len(payload)
            rc = api.execute(st)
            detail = f'{label} INSERT {phase}'
            if phase == 'duplicate':
                diag = api.diagnostics(3, st)
                require(rc == -1 and any(d[0] == '23000' for d in diag), f'{detail} rc={rc} {diag}')
            else:
                api.ok(rc, 3, st, detail)
                affected = L(-1)
                api.ok(count(st, C.byref(affected)), 3, st, detail)
                require(affected.value == 1, f'{detail} affected={affected.value}')
                value = ':null' if payload is None else payload.hex().upper() + ':blob'
                expected.append(f'{key.value}:{value}'.encode())
            api.value(h, query, b','.join(expected), mode=mode)
            if phase == 'retry':
                api.value(h, 'SELECT sum(tag) FROM WriteShape', b'21', mode=mode)
            note('Write verified', label, phase, 'stream' if stream else 'buffered')
    execute('CREATE TEMP TABLE ChangeLog(id INTEGER)')
    # Reuse each statement before, during and after transactional DDL.
    for operation, sql in (
        ('update', "UPDATE WriteShape SET payload=X'00FF' WHERE id>=?"),
        ('delete', 'DELETE FROM WriteShape WHERE id>=?'),
    ):
        with api.handle(3, h) as st:
            api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, operation)
            api.ok(api.param(st, 1, 1, -25, -5, 19, 0, C.byref(key), 8, C.byref(key_len)),
                   3, st, 'Bind range key')
            for triggers in (False, True):
                for phase, index, rows in (
                    ('single', 3, 1), ('missing', 9, 0), ('multiple', 2, 2), ('all', 1, 3),
                ):
                    execute('SAVEPOINT range_write')
                    if phase in ('missing', 'multiple'):
                        execute('ALTER TABLE WriteShape ADD COLUMN extra TEXT')
                    if triggers:
                        execute(f'CREATE TEMP TRIGGER log_change AFTER {operation} ON WriteShape '
                                'BEGIN INSERT INTO ChangeLog VALUES(old.id); '
                                'INSERT INTO ChangeLog VALUES(old.id); END')
                    key.value = 4294967296 + index
                    rc = api.execute(st)
                    detail = f'{label} {operation} {phase}'
                    api.ok(rc, 3, st, detail, (0,) if rows else (100,))
                    affected = L(-1)
                    api.ok(count(st, C.byref(affected)), 3, st, detail)
                    require(affected.value == rows, f'{detail} rc={rc} affected={affected.value}')
                    current = expected[:3-rows]
                    if operation == 'update':
                        current.extend(f'{4294967296+i}:00FF:blob'.encode() for i in range(index, 4))
                    if current:
                        api.value(h, query, b','.join(current), mode=mode)
                    else:
                        api.value(h, 'SELECT count(*) FROM WriteShape', b'0', mode=mode)
                    audit = [str(4294967296+i) for i in range(index, 4) for _ in range(2)]
                    if triggers and audit:
                        api.value(h, 'SELECT group_concat(id) FROM (SELECT id FROM ChangeLog ORDER BY id)',
                                  ','.join(audit).encode(), mode=mode)
                    else:
                        api.value(h, 'SELECT count(*) FROM ChangeLog', b'0', mode=mode)
                    execute('ROLLBACK TO range_write')
                    execute('RELEASE range_write')
                    api.value(h, query, b','.join(expected), mode=mode)
                    api.value(h, "SELECT count(*) FROM pragma_table_info('WriteShape')", b'2', mode=mode)
                    api.value(h, 'SELECT count(*) FROM ChangeLog', b'0', mode=mode)
                    marker = 'Trigger verified' if triggers else 'Range verified'
                    note(marker, label, operation, phase, 'rc', rc, 'rows', affected.value)
            for action in ('ABORT', 'IGNORE'):
                execute('SAVEPOINT guarded_write')
                execute('INSERT INTO ChangeLog VALUES(0)')
                reason = "ABORT,'blocked key'" if action == 'ABORT' else 'IGNORE'
                execute(f'CREATE TEMP TRIGGER guard_change BEFORE {operation} ON WriteShape '
                        f'WHEN old.id=4294967298 BEGIN SELECT RAISE({reason}); END')
                execute(f'CREATE TEMP TRIGGER audit_change AFTER {operation} ON WriteShape '
                        'BEGIN INSERT INTO ChangeLog VALUES(old.id); END')
                audit_sql = 'SELECT group_concat(id) FROM (SELECT id FROM ChangeLog ORDER BY id)'
                key.value = 4294967297
                detail = f'{label} {operation} {action}'
                rc = api.execute(st)
                if action == 'ABORT':
                    diag = api.diagnostics(3, st)
                    require(rc == -1 and any(d[0] == '23000' for d in diag), f'{detail} rc={rc} {diag}')
                    api.value(h, query, b','.join(expected), mode=mode)
                    api.value(h, audit_sql, b'0', mode=mode)
                else:
                    api.ok(rc, 3, st, detail)
                    affected = L(-1)
                    api.ok(count(st, C.byref(affected)), 3, st, detail)
                    require(affected.value == 2, f'{detail} affected={affected.value}')
                    current = [expected[1]]
                    if operation == 'update':
                        current = [b'4294967297:00FF:blob', expected[1], b'4294967299:00FF:blob']
                    api.value(h, query, b','.join(current), mode=mode)
                    api.value(h, audit_sql, b'0,4294967297,4294967299', mode=mode)
                note('Guard verified', label, operation, action)
                execute('DROP TRIGGER guard_change')
                key.value = 4294967298
                # Retry on the same statement, including the formerly blocked key.
                api.ok(api.execute(st), 3, st, detail)
                affected = L(-1)
                api.ok(count(st, C.byref(affected)), 3, st, detail)
                rows = 1 if action == 'IGNORE' and operation == 'delete' else 2
                require(affected.value == rows, f'{detail} retry affected={affected.value}')
                audit = b'0,4294967298,4294967299'
                if action == 'IGNORE':
                    audit = b'0,4294967297,4294967298,4294967299'
                    if operation == 'update':
                        audit += b',4294967299'
                api.value(h, audit_sql, audit, mode=mode)
                execute('ROLLBACK TO guarded_write')
                execute('RELEASE guarded_write')
                api.value(h, query, b','.join(expected), mode=mode)
                api.value(h, 'SELECT count(*) FROM ChangeLog', b'0', mode=mode)
                note('Guard verified', label, operation, action + '-retry')
            for action in ('FAIL', 'ROLLBACK'):
                execute('SAVEPOINT conflict_write')
                execute('INSERT INTO ChangeLog VALUES(0)')
                execute(f'CREATE TEMP TRIGGER stop_change AFTER {operation} ON WriteShape '
                        'BEGIN INSERT INTO ChangeLog VALUES(old.id); '
                        f"SELECT RAISE({action},'stop after first change'); END")
                key.value = 4294967297
                detail = f'{label} {operation} {action}'
                rc = api.execute(st)
                diag = api.diagnostics(3, st)
                require(rc == -1 and any(d[0] == '23000' for d in diag), f'{detail} rc={rc} {diag}')
                if action == 'FAIL':
                    # Match the retained change to the audit key without assuming scan order.
                    api.value(h, 'SELECT count(*) FROM ChangeLog', b'2', mode=mode)
                    api.value(h, 'SELECT count(*) FROM ChangeLog WHERE id=0', b'1', mode=mode)
                    with api.handle(3, h) as audit:
                        api.exec(audit, 'SELECT id FROM ChangeLog WHERE id<>0', mode)
                        api.ok(api.fetch(audit), 3, audit, detail)
                        changed, length = C.c_int64(), L()
                        api.ok(api.get(audit, 1, -25, C.byref(changed), 8, C.byref(length)), 3, audit, detail)
                        index = changed.value - 4294967297
                        require(length.value == 8 and 0 <= index < 3, f'{detail} key={changed.value}')
                    current = expected.copy()
                    if operation == 'update':
                        current[index] = f'{changed.value}:00FF:blob'.encode()
                    else:
                        del current[index]
                    api.value(h, query, b','.join(current), mode=mode)
                    execute('ROLLBACK TO conflict_write')
                    execute('RELEASE conflict_write')
                # ROLLBACK must already have undone the marker, trigger and row change.
                api.value(h, query, b','.join(expected), mode=mode)
                api.value(h, 'SELECT count(*) FROM ChangeLog', b'0', mode=mode)
                note('Conflict verified', label, operation, action.lower())
                execute('SAVEPOINT retry_write')
                api.ok(api.execute(st), 3, st, detail)
                affected = L(-1)
                api.ok(count(st, C.byref(affected)), 3, st, detail)
                require(affected.value == 3, f'{detail} retry affected={affected.value}')
                if operation == 'update':
                    api.value(h, "SELECT count(*) FROM WriteShape WHERE payload=X'00FF'", b'3', mode=mode)
                else:
                    api.value(h, 'SELECT count(*) FROM WriteShape', b'0', mode=mode)
                execute('ROLLBACK TO retry_write')
                execute('RELEASE retry_write')
                api.value(h, query, b','.join(expected), mode=mode)
                note('Conflict verified', label, operation, action.lower() + '-retry')
    execute('DROP TABLE ChangeLog')
    execute('DROP TABLE WriteShape')


def check_parameter_shape(api, h, mode, note, label, stream, execute):
    """Retain output bindings across schema changes and SQL_RESET_PARAMS."""
    dm = manager()
    close, reset, count = dm.SQLCloseCursor, dm.SQLFreeStmt, dm.SQLNumResultCols
    close.argtypes, close.restype = [P], S
    reset.argtypes, reset.restype = [P, C.c_ushort], S
    count.argtypes, count.restype = [P, C.POINTER(S)], S
    execute('UPDATE BoundShape SET id=id+4294967296')
    with api.handle(3, h) as st:
        query = 'SELECT * FROM BoundShape WHERE id=?'
        api.ok(api.prepare[mode](st, textbuf(query, mode), -3), 3, st, 'Prepare parameter SELECT')
        keys = (C.c_int64 * 2)()
        indicators = (L * 2)(8, 8)
        result, size, width = C.c_int64(), L(), S()
        api.ok(api.bind(st, 1, -25, C.byref(result), 8, C.byref(size)), 3, st, 'Bind result key')
        slot = 0
        for phase, ddl, key, columns, expected in (
            ('initial', None, 1, 3, b'A\0B'),
            ('add', 'ADD COLUMN tag TEXT', 2, 4, b'C\0D\xffE'),
            ('empty', 'RENAME COLUMN tag TO stage', 9, 4, None),
            ('null', None, 3, 4, None),
            ('reset', 'DROP COLUMN stage', 4, 3, b''),
            ('reuse', None, 5, 3, b'FGH'),
        ):
            if ddl:
                execute('ALTER TABLE BoundShape ' + ddl)
            if phase == 'reset':
                api.ok(reset(st, 3), 3, st, 'SQL_RESET_PARAMS')
                slot = 1
            keys[slot] = 4294967296 + key
            if phase in ('initial', 'reset'):
                ind = C.cast(C.byref(indicators, slot*C.sizeof(L)), C.POINTER(L))
                api.ok(api.param(st, 1, 1, -25, -5, 19, 0, C.byref(keys, slot*8), 8, ind),
                       3, st, 'Bind input key')
            result.value, size.value = -1, -99
            detail = f'{label} parameter {phase}'
            api.ok(api.execute(st), 3, st, detail)
            rc = api.fetch(st)
            api.ok(rc, 3, st, detail, (100,) if phase == 'empty' else (0,))
            api.ok(count(st, C.byref(width)), 3, st, detail)
            require(width.value == columns, f'{detail} width={width.value}')
            if rc == 0:
                require(result.value == keys[slot] and size.value == 8, f'{detail} key={result.value}')
                buf, length = C.create_string_buffer(16), L(-99)
                api.ok(api.get(st, 3, -2, buf, len(buf), C.byref(length)), 3, st, detail)
                require(length.value == (-1 if expected is None else len(expected)),
                        f'{detail} length={length.value}')
                if expected is not None:
                    require(buf.raw[:length.value] == expected, f'{detail} payload')
                api.ok(api.fetch(st), 3, st, detail, (100,))
            api.ok(close(st), 3, st, detail)
            note('Parameter verified', label, phase, 'stream' if stream else 'buffered')


def check_fk_catalog(api, h, observer, mode, note, label):
    """Compare declared actions and timing on mixed single and composite keys."""
    foreign = getattr(manager(), 'SQLForeignKeys' + mode)
    foreign.argtypes, foreign.restype = [P] + [P, S]*6, S

    def execute(sql):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    execute('CREATE TABLE MetaParent(id INTEGER CONSTRAINT [pk original] PRIMARY KEY, j INTEGER, UNIQUE(id,j))')
    execute('CREATE TABLE MetaChild('
            'a INTEGER CONSTRAINT [fk a] REFERENCES MetaParent(id) ON UPDATE CASCADE ON DELETE RESTRICT,'
            'b INTEGER CONSTRAINT /* gap */ "fk""b" REFERENCES MetaParent(id) ON UPDATE SET NULL ON DELETE SET DEFAULT '
            'DEFERRABLE INITIALLY DEFERRED,'
            'c INTEGER, d INTEGER CONSTRAINT other CHECK(d>0) REFERENCES MetaParent(id) NOT /* gap */ DEFERRABLE,'
            'e INTEGER CONSTRAINT plain REFERENCES MetaParent(id) DEFERRABLE, f INTEGER, g INTEGER,'
            "note TEXT DEFAULT 'REFERENCES t DEFERRABLE', "
            'CONSTRAINT `fk``c` FOREIGN KEY(c) REFERENCES MetaParent(id) ON UPDATE NO ACTION '
            'ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE,'
            'CONSTRAINT "REFERENCES" FOREIGN KEY(f,g) REFERENCES MetaParent(id,j) '
            'DEFERRABLE /* REFERENCES */ INITIALLY DEFERRED)')
    original_rules = {'a': ('0', '1', '7'), 'b': ('2', '4', '5'), 'c': ('3', '0', '6'),
                'd': ('3', '3', '7'), 'e': ('3', '3', '6'),
                'f': ('3', '3', '5'), 'g': ('3', '3', '5')}

    def catalog_rows(handle, pk, fk, names=None, pk_names=None):
        with api.handle(3, handle) as st:
            api.ok(foreign(st, None, 0, None, 0, textbuf(pk, mode) if pk else None,
                           -3 if pk else 0, None, 0, None, 0, textbuf(fk, mode) if fk else None,
                           -3 if fk else 0), 3, st, 'SQLForeignKeys')
            rows = []
            while True:
                rc = api.fetch(st)
                if rc == 100:
                    break
                api.ok(rc, 3, st, 'Fetch FK metadata')
                fields = []
                for col in (3, 4, 7, 8, 9, 10, 11, 12, 13, 14):
                    buf, size = C.create_string_buffer(64), L()
                    api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'FK metadata')
                    fields.append(buf.value.decode('ascii') if size.value >= 0 else None)
                pk_name = fields.pop(8)
                expected_pk = pk_names.get(fields[3]) if pk_names else None
                require(pk_name == expected_pk, f"PK_NAME {pk}/{fk} {fields}: {pk_name!r} expected {expected_pk!r}")
                name = fields.pop(7)
                wanted_name = names.get(fields[3]) if names else None
                require(name == wanted_name, f'FK_NAME {pk}/{fk} {fields}: {name!r} expected {wanted_name!r}')
                rows.append(fields)
        return rows

    primary = getattr(manager(), 'SQLPrimaryKeys' + mode)
    primary.argtypes, primary.restype = [P] + [P, S]*3, S

    def verify_primary(handle, case, table, key_columns, pk_name):
        with api.handle(3, handle) as st:
            api.ok(primary(st, None, 0, None, 0, textbuf(table, mode), -3),
                   3, st, 'SQLPrimaryKeys')
            for seq, column in enumerate(key_columns, 1):
                api.ok(api.fetch(st), 3, st, case)
                for col, expected in ((4, column), (5, str(seq)), (6, pk_name)):
                    buf, size = C.create_string_buffer(64), L()
                    api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, case)
                    actual = buf.value.decode('ascii') if size.value >= 0 else None
                    require(actual == expected, f'{case} PK col {col}: {actual!r} expected {expected!r}')
            api.ok(api.fetch(st), 3, st, case, (100,))

    def verify(handle, phase, renamed, expected=original_rules, targets=None):
        case = f'{label}/{phase}'
        parent = 'Parent renamed' if renamed else 'MetaParent'
        child = 'Child renamed' if renamed else 'MetaChild'
        part = 'parent part' if renamed else 'j'
        names = None
        if expected is original_rules:
            names = {'a': 'fk a', 'b': 'fk"b', 'c': 'fk`c', 'e': 'plain', 'f': 'REFERENCES',
                     'child part' if renamed else 'g': 'REFERENCES'}
        if targets is None:
            pk_name, columns = 'pk original', ['id']
            # The two-column UNIQUE reference must not inherit the PK name.
            pk_names = dict.fromkeys('abcde', pk_name)
        else:
            pk_name = 'pk before' if targets is before else 'pk after'
            columns = [targets[key][0] for key in ('x', 'y')]
            pk_names = dict.fromkeys(expected, pk_name)
        verify_primary(handle, case, parent, columns, pk_name)
        for side, pk, fk in (('child', None, child), ('parent', parent, None),
                             ('both', parent, child)):
            seen = set()
            for fields in catalog_rows(handle, pk, fk, names, pk_names):
                key = 'g' if renamed and fields[3] == 'child part' else fields[3]
                require(key in expected and key not in seen, f'{case} {side} {fields}')
                seen.add(key)
                update, delete, timing = expected[key]
                column, seq = (part, '2') if key == 'g' else ('id', '1')
                if targets is not None:
                    column, seq = targets[key]
                field = 'child part' if renamed and key == 'g' else key
                require(fields[:7] == [parent, column, child, field, seq, update, delete],
                        f'{case} {side} {fields}')
                note('FK rules verified', case, side, key, 'timing', fields[7], 'expected', timing)
                if fields[7] != timing:
                    note('MISMATCH DEFERRABILITY', case, side, key, fields[7], timing)
            require(seen == set(expected), f'{case} {side} missing FK')

        note('Key DDL verified', case, parent, pk_name)

    verify(h, 'original', False)
    for completion, phase in ((1, 'rollback'), (0, 'commit')):
        api.ok(api.setattr(h, 102, P(0), 0), 2, h, phase)
        try:
            execute('ALTER TABLE MetaParent RENAME COLUMN j TO "parent part"')
            execute('ALTER TABLE MetaChild RENAME COLUMN g TO "child part"')
            execute('ALTER TABLE MetaParent RENAME TO "Parent renamed"')
            execute('ALTER TABLE MetaChild RENAME TO "Child renamed"')
            verify(h, phase + '-pending', True)
            verify(observer, phase + '-isolated', False)
            api.ok(api.endtran(2, h, completion), 2, h, phase)
        except Exception:
            api.endtran(2, h, 1)
            raise
        api.ok(api.setattr(h, 102, P(1), 0), 2, h, phase)
        verify(h, phase + '-writer', completion == 0)
        verify(observer, phase + '-observer', completion == 0)

    # Reuse both names but change the rules and timing on surviving columns.
    replacement = {'a': ('1', '0', '5'), 'b': ('4', '2', '7')}
    for completion, phase in ((1, 'replace-rollback'), (0, 'replace-commit')):
        api.ok(api.setattr(h, 102, P(0), 0), 2, h, phase)
        try:
            execute('DROP TABLE "Child renamed"')
            verify(h, phase + '-absent', True, {})
            execute('CREATE TABLE "Child renamed"('
                    'b INTEGER REFERENCES "Parent renamed"(id) ON UPDATE SET DEFAULT ON DELETE SET NULL,'
                    'a INTEGER REFERENCES "Parent renamed"(id) ON UPDATE RESTRICT ON DELETE CASCADE '
                    'DEFERRABLE INITIALLY DEFERRED)')
            verify(h, phase + '-pending', True, replacement)
            verify(observer, phase + '-isolated', True)
            api.ok(api.endtran(2, h, completion), 2, h, phase)
        except Exception:
            api.endtran(2, h, 1)
            raise
        api.ok(api.setattr(h, 102, P(1), 0), 2, h, phase)
        final = original_rules if completion else replacement
        verify(h, phase + '-writer', True, final)
        verify(observer, phase + '-observer', True, final)
    execute('DROP TABLE "Child renamed"')
    execute('DROP TABLE "Parent renamed"')

    # Only the implicit reference should follow a reordered primary key.
    execute('CREATE TABLE MetaParent(id INTEGER, j INTEGER, CONSTRAINT [pk before] PRIMARY KEY(j,id)) WITHOUT ROWID')
    execute('CREATE TABLE MetaChild(x INTEGER, y INTEGER, u INTEGER, v INTEGER, '
            'FOREIGN KEY(x,y) REFERENCES MetaParent ON UPDATE CASCADE DEFERRABLE INITIALLY DEFERRED, '
            'FOREIGN KEY(u,v) REFERENCES MetaParent(id,j) ON DELETE SET NULL NOT DEFERRABLE)')
    composite = {'x': ('0', '3', '5'), 'y': ('0', '3', '5'),
                 'u': ('3', '2', '7'), 'v': ('3', '2', '7')}
    before = {'x': ('j', '1'), 'y': ('id', '2'), 'u': ('id', '1'), 'v': ('j', '2')}
    after = dict(before, x=('id', '1'), y=('j', '2'))
    verify(h, 'order-original', False, composite, before)
    for completion, phase in ((1, 'order-rollback'), (0, 'order-commit')):
        api.ok(api.setattr(h, 102, P(0), 0), 2, h, phase)
        try:
            execute('DROP TABLE MetaParent')
            execute('CREATE TABLE MetaParent(id INTEGER, j INTEGER, CONSTRAINT [pk after] PRIMARY KEY(id,j)) WITHOUT ROWID')
            verify(h, phase + '-pending', False, composite, after)
            verify(observer, phase + '-isolated', False, composite, before)
            api.ok(api.endtran(2, h, completion), 2, h, phase)
        except Exception:
            api.endtran(2, h, 1)
            raise
        api.ok(api.setattr(h, 102, P(1), 0), 2, h, phase)
        targets = before if completion else after
        verify(h, phase + '-writer', False, composite, targets)
        verify(observer, phase + '-observer', False, composite, targets)
    execute('DROP TABLE MetaChild')
    execute('DROP TABLE MetaParent')

    # A column alone cannot identify a constraint. Preserve multiplicity and
    # compare complete rows independently of SQLite's declaration order.
    for parent in ('MetaParent', 'OtherParent'):
        execute(f'CREATE TABLE {parent}(id INTEGER, j INTEGER, PRIMARY KEY(id,j)) WITHOUT ROWID')
    declarations = [
        'REFERENCES MetaParent ON UPDATE CASCADE DEFERRABLE INITIALLY DEFERRED',
        'REFERENCES OtherParent ON DELETE SET NULL NOT DEFERRABLE',
        'REFERENCES MetaParent(id,j) ON UPDATE CASCADE DEFERRABLE INITIALLY IMMEDIATE',
        'REFERENCES MetaParent ON DELETE RESTRICT NOT DEFERRABLE',
    ]
    wanted = []
    for parent, update, delete, timing in (
        ('MetaParent', '0', '3', '5'), ('OtherParent', '3', '2', '7'),
        ('MetaParent', '0', '3', '6'), ('MetaParent', '3', '1', '7'),
    ):
        for column, field, seq in (('id', 'x', '1'), ('j', 'y', '2')):
            wanted.append([parent, column, 'MetaChild', field, seq, update, delete, timing])
    for order in ('forward', 'reverse'):
        clauses = ', '.join('FOREIGN KEY(x,y) ' + clause for clause in declarations)
        execute(f'CREATE TABLE MetaChild(x INTEGER, y INTEGER, {clauses})')
        for source, handle in (('writer', h), ('observer', observer)):
            case = f'{label}/{order}/{source}'
            for pk, fk in ((None, 'MetaChild'), ('MetaParent', None), ('MetaParent', 'MetaChild'),
                           ('OtherParent', None), ('OtherParent', 'MetaChild')):
                rows = catalog_rows(handle, pk, fk)
                expected = [row for row in wanted if pk is None or row[0] == pk]
                require(all(None not in row for row in rows) and sorted(rows) == sorted(expected),
                        f'{case} {pk}/{fk} got {rows} expected {expected}')
                note('Repeated verified', case, pk, fk, len(rows))
        execute('DROP TABLE MetaChild')
        declarations.reverse()
    execute('DROP TABLE OtherParent')
    execute('DROP TABLE MetaParent')
    for kind, definition, key_columns, pk_name in (
        ('inline', '(a INTEGER CONSTRAINT [pk a] PRIMARY KEY, b TEXT UNIQUE)', ['a'], 'pk a'),
        ('composite', '(a INTEGER, b TEXT UNIQUE, CONSTRAINT "pk""pair" PRIMARY KEY(b,a)) WITHOUT ROWID',
         ['b', 'a'], 'pk"pair'),
        ('anonymous', '(a INTEGER CONSTRAINT nn NOT NULL PRIMARY KEY, b TEXT UNIQUE)', ['a'], None),
    ):
        execute('CREATE TABLE NamedParent' + definition)
        columns = 'x,y' if len(key_columns) == 2 else 'x'
        explicit = 'u,v' if len(key_columns) == 2 else 'u'
        target = 'a,b' if len(key_columns) == 2 else 'a'
        execute(f'CREATE TABLE NamedChild(u INTEGER, v TEXT, x INTEGER, y TEXT, z TEXT REFERENCES NamedParent(b), '
                f'FOREIGN KEY({columns}) REFERENCES NamedParent, '
                f'FOREIGN KEY({explicit}) REFERENCES NamedParent({target}))')
        for source, handle in (('writer', h), ('observer', observer)):
            case = f'{label}/{kind}/{source}'
            verify_primary(handle, case, 'NamedParent', key_columns, pk_name)
            for pk, fk in ((None, 'NamedChild'), ('NamedParent', None), ('NamedParent', 'NamedChild')):
                fields = explicit.split(',') + columns.split(',')
                rows = catalog_rows(handle, pk, fk, pk_names=dict.fromkeys(fields, pk_name))
                require(sorted(r[3] for r in rows) == fields + ['z'], case)
                note('Primary verified', case, pk, fk)
        execute('DROP TABLE NamedChild')
        execute('DROP TABLE NamedParent')

    check_fk_cycle(api, h, observer, mode, label, note, execute, catalog_rows)
    check_key_text(api, h, observer, mode, label, note, primary, foreign)


def check_key_text(api, writer, peer, mode, label, note, primary, foreign):
    """Read non-ASCII identifiers through bound columns and SQLGetData."""
    ansi = 'cp1251' if os.name == 'nt' else 'utf-8'
    parent, child = 'База Ёж', 'Детали №1'
    pk, fk = 'Ключ "Ёж"', 'Связь №1'
    if mode == 'W':
        pk += ' Ω漢'
        fk += ' Ω漢'

    def argument(name):
        return textbuf(name, mode) if mode == 'W' else C.create_string_buffer(name.encode(ansi))

    def execute(sql):
        with api.handle(3, writer) as st:
            api.ok(api.direct[mode](st, argument(sql), -3), 3, st, 'Key text DDL')

    ctype, codec, term = (-8, "utf-16le", 2) if mode == "W" else (1, ansi, 1)

    stats = getattr(manager(), 'SQLStatistics' + mode)
    stats.argtypes, stats.restype = [P, P, S, P, S, P, S, S, S], S

    special = getattr(manager(), 'SQLSpecialColumns' + mode)
    special.argtypes, special.restype = [P, S, P, S, P, S, P, S, S, S], S
    catalogs = ('tables', 'columns', 'filter', 'special')

    privileges = getattr(manager(), 'SQLTablePrivileges' + mode)
    privileges.argtypes, privileges.restype = [P, P, S, P, S, P, S], S

    def check_privileges(handle, source, marker, name, wildcard, bound):
        pattern = name + '%' if wildcard else name
        case = f'{marker} wildcard={wildcard} bound={bound}'
        detail = f'{label} {source} {case}'
        with api.handle(3, handle) as st:
            api.ok(privileges(st, None, 0, None, 0, argument(pattern), -3), 3, st, detail)
            width, length = C.c_size_t(), L()
            api.ok(api.describe[mode](st, 3, None, 0, None, None, C.byref(width), None, None), 3, st, detail)
            api.ok(api.colattr[mode](st, 3, 1003, None, 0, None, C.byref(length)), 3, st, detail)
            require(len(name) <= width.value == length.value,
                    f'{detail} width={width.value} need={len(name)}')
            buffers = {3: (C.create_string_buffer(len(name.encode(codec)) + term), L()),
                       6: (C.create_string_buffer(64), L())}
            if bound:
                for col, (buf, size) in buffers.items():
                    api.ok(api.bind(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
            for right in ('DELETE', 'INSERT', 'REFERENCES', 'SELECT', 'UPDATE'):
                api.ok(api.fetch(st), 3, st, detail)
                for col, text in ((3, name), (6, right)):
                    buf, size = buffers[col]
                    if not bound:
                        api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                    raw = text.encode(codec)
                    require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                            f'{detail} col={col} right={right} size={size.value}')
            api.ok(api.fetch(st), 3, st, detail, (100,))
            note('Privileges verified', label, source, case)

    def identifiers(parent, child, key, ref, marker):
        quoted = pk.replace('"', '""')
        execute(f'CREATE TABLE "{parent}"("{key}" INTEGER CONSTRAINT "{quoted}" PRIMARY KEY)')
        execute(f'CREATE TABLE "{child}"("{ref}" INTEGER CONSTRAINT [{fk}] REFERENCES "{parent}")')
        index = child + ' Индекс'
        execute(f'CREATE UNIQUE INDEX "{index}" ON "{child}"("{ref}" DESC)')
        for source, handle in (('writer', writer), ('peer', peer)):
            for bound in (False, True):
                for wildcard in (False, True):
                    check_privileges(handle, source, marker, parent, wildcard, bound)
                for kind in ('primary', 'child', 'parent', 'both', 'unique', 'all') + catalogs:
                    detail = f'{label} {source} {bound} {kind}'
                    with api.handle(3, handle) as st:
                        if kind == 'primary':
                            rc = primary(st, None, 0, None, 0, argument(parent), -3)
                            fields = {3: parent, 4: key, 6: pk}
                        elif kind == 'tables':
                            rc = api.tables[mode](st, None, 0, None, 0, argument(parent), -3, None, 0)
                            fields = {3: parent}
                        elif kind in ('columns', 'filter'):
                            pattern = argument(key) if kind == 'filter' else None
                            rc = api.columns[mode](st, None, 0, None, 0, argument(parent), -3,
                                                   pattern, -3 if pattern else 0)
                            fields = {3: parent, 4: key}
                        elif kind == 'special':
                            rc = special(st, 1, None, 0, None, 0, argument(parent), -3, 2, 1)
                            fields = {2: key}
                        elif kind in ('unique', 'all'):
                            rc = stats(st, None, 0, None, 0, argument(child), -3, int(kind == 'all'), 0)
                            fields = {3: child, 6: index, 9: ref, 10: 'D'}
                        else:
                            p = argument(parent) if kind != 'child' else None
                            c = argument(child) if kind != 'parent' else None
                            rc = foreign(st, None, 0, None, 0, p, -3 if p else 0,
                                         None, 0, None, 0, c, -3 if c else 0)
                            fields = {3: parent, 4: key, 7: child, 8: ref, 12: fk, 13: pk}
                        api.ok(rc, 3, st, detail)
                        buffers = {}
                        for col in fields:
                            width, length = C.c_size_t(), L()
                            api.ok(api.describe[mode](st, col, None, 0, None, None, C.byref(width), None, None), 3, st, detail)
                            api.ok(api.colattr[mode](st, col, 1003, None, 0, None, C.byref(length)), 3, st, detail)
                            require(len(fields[col]) <= width.value == length.value,
                                    f'{detail} col={col} width={width.value} need={len(fields[col])}')
                            buf, size = C.create_string_buffer(len(fields[col].encode(codec)) + term), L(-99)
                            buffers[col] = buf, size
                            if bound:
                                api.ok(api.bind(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                        api.ok(api.fetch(st), 3, st, detail)
                        for col, text in fields.items():
                            buf, size = buffers[col]
                            if not bound:
                                api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                            raw = text.encode(codec)
                            require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                    f'{detail} col={col} size={size.value} data={buf.raw[:40].hex()}')
                        api.ok(api.fetch(st), 3, st, detail, (100,))
                        case = kind + ('-bound' if bound else '-get')
                        if kind in ('unique', 'all'):
                            note('Index verified', label, source, marker + '-' + case)
                        elif kind in catalogs:
                            note('Catalog name verified', label, source, marker + '-' + case)
                        else:
                            note(marker, label, source, case)
        execute(f'DROP TABLE "{child}"')
        execute(f'DROP TABLE "{parent}"')

    dm = manager()
    set_stmt, get_stmt = dm.SQLSetStmtAttr, dm.SQLGetStmtAttr
    set_stmt.argtypes, set_stmt.restype = [P, C.c_int, P, C.c_int], S
    get_stmt.argtypes, get_stmt.restype = [P, C.c_int, P, C.c_int, P], S

    def metadata(st, expected):
        value = C.c_size_t()
        api.ok(get_stmt(st, 10014, C.byref(value), C.sizeof(value), None), 3, st, 'Get metadata ID')
        require(value.value == expected, f'{label} metadata ID {value.value} expected {expected}')

    def check_pattern(handle, source, kind, mask, target, literal):
        detail = f'{label} {source} {kind} {mask} literal={literal}'
        with api.handle(3, handle) as st:
            metadata(st, 0)
            if literal:
                api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                metadata(st, 1)
            empty = argument('') if literal else None
            args = (st, empty, 0, empty, 0, argument(mask), -3)
            if kind == 'tables':
                rc = api.tables[mode](*args, None, 0)
            elif kind == 'columns':
                rc = api.columns[mode](*args, argument(mask), -3)
            else:
                rc = privileges(*args)
            api.ok(rc, 3, st, detail)
            for _ in range(5 if kind == 'privileges' else 1):
                api.ok(api.fetch(st), 3, st, detail)
                for col in ((3, 4) if kind == 'columns' else (3,)):
                    buf, size = C.create_string_buffer(128), L()
                    api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                    raw = target.encode(codec)
                    require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                            f'{detail} col={col} got={buf.raw[:16].hex()}')
            api.ok(api.fetch(st), 3, st, detail, (100,))
            note('Literal verified' if literal else 'Pattern verified', label, source, kind + '-' + mask)

    # Similar names must not leak through mixed literal/wildcard filters.
    cases = (('A_Ё', 'AxЁ', r'A\_%'), ('B%Ё', 'BxЁ', r'B\%_'),
             ('C\\Ё', 'CxЁ', r'C\\_'), ('DЁ', 'DЁЁ', 'D_'))
    for target, other, mask in cases:
        for name in (target, other):
            execute(f'CREATE TABLE "{name}"("{target}" INTEGER, "{other}" TEXT)')
        for source, handle in (('writer', writer), ('peer', peer)):
            for kind in ('tables', 'columns', 'privileges'):
                check_pattern(handle, source, kind, mask, target, False)
                check_pattern(handle, source, kind, target + '  ', target, True)
                check_pattern(handle, source, kind, f'  "{target}"  ', target, True)
        for name in (target, other):
            execute(f'DROP TABLE "{name}"')
    api.ok(api.setattr(writer, 10014, P(1), 0), 2, writer, 'Set connection metadata ID')
    try:
        value = C.c_uint()
        api.ok(api.getattr(writer, 10014, C.byref(value), 4, None), 2, writer, 'Get connection metadata ID')
        require(value.value == 1, label)
        with api.handle(3, writer) as st:
            metadata(st, 1)
            api.ok(set_stmt(st, 10014, P(0), 0), 3, st, 'Override metadata ID')
            metadata(st, 0)
        with api.handle(3, writer) as st:
            metadata(st, 1)
    finally:
        api.ok(api.setattr(writer, 10014, P(0), 0), 2, writer, 'Restore metadata ID')
    with api.handle(3, writer) as st:
        metadata(st, 0)

    # The caller's spelling and the REFERENCES clause can both differ from DDL.
    master, detail_table = '%Part_Ё', 'Link%_Ё'
    execute(f'CREATE TABLE "{master}"("Key_Id" INTEGER PRIMARY KEY)')
    execute(f'CREATE TABLE "{detail_table}"("PartRef" INTEGER REFERENCES "%part_Ё")')
    execute(f'CREATE INDEX "ByPart" ON "{detail_table}"("PartRef")')
    def args(name, quoted):
        text = f'"{name}"' if quoted else name
        return (argument(''), 0, argument(''), 0, argument(text), -3)

    for source, handle in (('writer', writer), ('peer', peer)):
        for quoted in (False, True):
            p, c = args('%PART_Ё', quoted), args('link%_Ё', quoted)
            for kind in ('primary', 'foreign', 'index', 'special'):
                detail = f'{label} {source} {kind} quoted={quoted}'
                with api.handle(3, handle) as st:
                    api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                    if kind == 'primary':
                        rc = primary(st, *p)
                        fields = {3: master, 4: 'Key_Id'}
                    elif kind == 'foreign':
                        rc = foreign(st, *p, *c)
                        fields = {3: master, 4: 'Key_Id', 7: detail_table, 8: 'PartRef'}
                    elif kind == 'index':
                        rc = stats(st, *c, 1, 0)
                        fields = {3: detail_table, 6: 'ByPart', 9: 'PartRef'}
                    else:
                        rc = special(st, 1, *p, 2, 1)
                        fields = {2: 'Key_Id'}
                    api.ok(rc, 3, st, detail)
                    api.ok(api.fetch(st), 3, st, detail)
                    for col, expected in fields.items():
                        buf, size = C.create_string_buffer(128), L()
                        api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                        raw = expected.encode(codec)
                        require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                f'{detail} col={col} got={buf.raw[:16].hex()} expected={raw.hex()}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Spelling verified', label, source, f'{kind}-{quoted}')
    execute(f'DROP TABLE "{detail_table}"')
    execute(f'DROP TABLE "{master}"')

    # SQLite echoes the spelling used in explicit REFERENCES targets.
    for constraint in ('PRIMARY KEY', 'UNIQUE'):
        execute(f'CREATE TABLE "PartList"("Code_Ё" TEXT, "RevNo" INTEGER, '
                f'{constraint}("RevNo", "Code_Ё"))')
        execute('CREATE TABLE "PartLinks"("RefCode" TEXT, "RefRev" INTEGER, '
                'FOREIGN KEY("refrev","REFCODE") REFERENCES "partlist"("REVNO","code_Ё"))')
        for source, handle in (('writer', writer), ('peer', peer)):
            for quoted in (False, True):
                detail = f'{label} {source} {constraint} quoted={quoted}'
                with api.handle(3, handle) as st:
                    api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                    api.ok(foreign(st, *args('PARTLIST', quoted), *args('partlinks', quoted)), 3, st, detail)
                    for seq, (pkcol, fkcol) in enumerate((('RevNo', 'RefRev'), ('Code_Ё', 'RefCode')), 1):
                        api.ok(api.fetch(st), 3, st, detail)
                        for col, expected in ((3, 'PartList'), (4, pkcol), (7, 'PartLinks'),
                                              (8, fkcol), (9, str(seq))):
                            buf, size = C.create_string_buffer(128), L()
                            api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                            raw = expected.encode(codec)
                            require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                    f'{detail} col={col} got={buf.raw[:16].hex()} expected={raw.hex()}')
                        note('Column spelling verified', label, source, f'{constraint}-{quoted}-{seq}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
        execute('DROP TABLE "PartLinks"')
        execute('DROP TABLE "PartList"')

    # Only the writer sees TEMP. A main child still references main.
    def create_family(schema, child_only=False):
        if not child_only:
            execute(f'CREATE TABLE {schema}.ParentNS({schema}ID INTEGER '
                    f'CONSTRAINT {schema}PK PRIMARY KEY)')
        execute(f'CREATE TABLE {schema}.ChildNS({schema}Ref INTEGER '
                f'CONSTRAINT {schema}FK REFERENCES ParentNS)')

    create_family('main')
    execute('CREATE TEMP TABLE ParentNS(tempID INTEGER CONSTRAINT tempPK PRIMARY KEY)')
    for phase in ('parent', 'both', 'orphan'):
        if phase == 'orphan':
            execute('DROP TABLE temp.ParentNS')
        if phase == 'both':
            create_family('temp', True)
        for source, handle in (('writer', writer), ('peer', peer)):
            for kind in ('child', 'paired', 'literal', 'parent'):
                orphan = source == 'writer' and phase == 'orphan' and kind != 'parent'
                schema = 'temp' if orphan or (source == 'writer' and phase == 'both') else 'main'
                detail = f'{label} {source} {phase} {kind}'
                with api.handle(3, handle) as st:
                    if kind == 'literal':
                        api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                    absent = (None, 0, None, 0, None, 0)
                    p = absent if kind == 'child' else args('ParentNS', False)
                    c = absent if kind == 'parent' else args('ChildNS', False)
                    api.ok(foreign(st, *p, *c), 3, st, detail)
                    if not (kind == 'parent' and phase == 'parent' and source == 'writer'):
                        api.ok(api.fetch(st), 3, st, detail)
                        for col, suffix in ((4, 'ID'), (8, 'Ref'), (12, 'FK'), (13, 'PK')):
                            buf, size = C.create_string_buffer(128), L()
                            api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                            if orphan and col in (4, 13):
                                require(size.value == -1, f'{detail} col={col} expected NULL')
                                continue
                            raw = (schema + suffix).encode(codec)
                            require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                    f'{detail} col={col} got={buf.raw[:16].hex()} expected={raw.hex()}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Schema FK verified', label, source, phase + '-' + kind)
    for schema in ('temp', 'main'):
        execute(f'DROP TABLE {schema}.ChildNS')
    execute('DROP TABLE main.ParentNS')

    # SQLite folds ASCII letters but keeps distinct Cyrillic spellings.
    case_probes = (
        ('CasePlain', 'MixedId', 'CASEPLAIN', 'mixedid', 11, False),
        ('Case Quoted', 'Part Id', 'case quoted', 'PART ID', 12, True),
        ('CaseЁ', 'CodeЁ', 'caseЁ', 'codeЁ', 13, True),
        ('Caseё', 'Codeё', 'caseё', 'codeё', 14, True),
    )
    for original, field, _, _, value, quoted in case_probes:
        q = '"' if quoted else ''
        execute(f'CREATE TABLE {q}{original}{q}({q}{field}{q} INTEGER)')
        execute(f'INSERT INTO {q}{original}{q} VALUES({value})')
    for original, field, lookup, key, value, quoted in case_probes:
        q = '"' if quoted else ''
        table_arg, column_arg = q + lookup + q, q + key + q
        for operation in ('select', 'tables', 'columns'):
            detail = f'{label} case {operation} {original}'
            with api.handle(3, writer) as st:
                if operation == 'select':
                    sql = f'SELECT {table_arg}.{column_arg} FROM {table_arg}'
                    rc = api.direct[mode](st, argument(sql), -3)
                    wanted = [(1, str(value))]
                else:
                    api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                    params = (argument('main'), -3, argument(''), 0, argument(table_arg), -3)
                    wanted = [(3, original)]
                    if operation == 'columns':
                        rc = api.columns[mode](st, *params, argument(column_arg), -3)
                        wanted.append((4, field))
                    else:
                        rc = api.tables[mode](st, *params, argument('TABLE'), -3)
                api.ok(rc, 3, st, detail)
                api.ok(api.fetch(st), 3, st, detail)
                for index, expected in wanted:
                    buf, size = C.create_string_buffer(128), L()
                    api.ok(api.get(st, index, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                    raw = expected.encode(codec)
                    require(size.value == len(raw) and buf.raw[:len(raw)] == raw,
                            f'{detail} expected={expected} got={buf.raw[:32]!r}')
                api.ok(api.fetch(st), 3, st, detail, (100,))
                note('Case verified', label, original, operation)
    for probe in case_probes:
        execute(f'DROP TABLE "{probe[0]}"')
    for code in (28, 93):
        result, size = C.c_ushort(), S(-1)
        api.ok(api.info[mode](writer, code, C.byref(result), 2, C.byref(size)), 2, writer, str(code))
        require(size.value == 2 and result.value == 4,
                f'{label} SQLGetInfo({code}) expected SQL_IC_MIXED got={result.value} size={size.value}')
        note('Case verified', label, 'info', code)

    execute('CREATE TABLE TypeProbeTable(id INTEGER)')
    execute('CREATE VIEW TypeProbeView AS SELECT id FROM TypeProbeTable')
    both = ['TABLE', 'VIEW']
    for case, schema, pattern, types, expected in (
            ('schemas', '%', '', None, []),
            ('types', '', '', '%', both),
            ('quoted', '', 'TypeProbe%', "'TABLE', 'VIEW'", both),
            ('plain', '', 'TypeProbe%', 'view, table', both),
            ('only', '', 'TypeProbe%', "  'VIEW'  ", ['VIEW']),
            ('prefix', '', 'TypeProbe%', 'TABLES, VIEWER', []),
            ('long', '', 'TypeProbe%', 'UNKNOWN,' * 40 + 'TABLE', ['TABLE']),
            ('percent', '', 'TypeProbe%', '%OTHER', [])):
        for explicit in (False, True):
            detail = f'{label} SQLTables {case} explicit={explicit}'
            with api.handle(3, writer) as st:
                params = []
                for val in ('', schema, pattern, types):
                    if val is None:
                        params.extend((None, 0))
                    else:
                        params.extend((argument(val), len(val) if explicit else -3))
                api.ok(api.tables[mode](st, *params), 3, st, detail)
                found = []
                for _ in expected:
                    api.ok(api.fetch(st), 3, st, detail)
                    for col in (range(1, 6) if case == 'types' else (4,)):
                        buf, size = C.create_string_buffer(128), L()
                        api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                        if col == 4:
                            require(0 < size.value < len(buf), detail)
                            found.append(buf.raw[:size.value].decode(codec))
                        else:
                            require(size.value == -1, f'{detail} col={col} expected NULL got={size.value}')
                api.ok(api.fetch(st), 3, st, detail, (100,))
                require(sorted(found) == expected, f'{detail} got={found}')
                note('Table types verified', label, case, explicit)
    execute('CREATE TABLE TypeProbeZulu(id INTEGER)')
    execute('CREATE TABLE TypeProbeAlpha(id INTEGER)')
    tables = [('TypeProbeAlpha', 'TABLE'), ('TypeProbeTable', 'TABLE'), ('TypeProbeZulu', 'TABLE')]
    views = [('TypeProbeView', 'VIEW')]
    for case, cat, schema, pattern, types, expected in (
            ('filtered', '%', '', 'TypeProbe%', 'VIEW', views),
            ('ordered', '', '', 'TypeProbe%', None, tables + views),
            ('exact', '%', '', 'TypeProbeAlpha', None, tables[:1]),
            ('missing', '%', '', 'TypeProbeMissing', None, []),
            ('mismatch', '%', '', 'TypeProbeView', 'TABLE', []),
            ('mixed', '%', '%', 'TypeProbe%', 'VIEW, TABLE', tables + views),
            ('schema', None, '%', None, 'VIEW', views),
            ('named', 'main', '', 'TypeProbe%', 'TABLE', tables)):
        for explicit in (False, True):
            detail = f'{label} SQLTables {case} explicit={explicit}'
            with api.handle(3, writer) as st:
                params = []
                for val in (cat, schema, pattern, types):
                    if val is None:
                        params.extend((None, 0))
                    else:
                        params.extend((argument(val), len(val) if explicit else -3))
                api.ok(api.tables[mode](st, *params), 3, st, detail)
                for row in expected:
                    api.ok(api.fetch(st), 3, st, detail)
                    for col, value in enumerate(row, 3):
                        buf, size = C.create_string_buffer(128), L()
                        api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                        raw = value.encode(codec)
                        require(size.value == len(raw) and buf.raw[:len(raw)] == raw,
                                f'{detail} col={col} expected={value} got={buf.raw[:32]!r}')
                api.ok(api.fetch(st), 3, st, detail, (100,))
                note('Table order verified', label, case, explicit)
    execute('DROP TABLE TypeProbeAlpha')
    execute('DROP TABLE TypeProbeZulu')
    objects = ('MetaAlpha', 'MetaMiddle', 'MetaZulu')
    execute('CREATE TABLE MetaZulu(z INTEGER, a TEXT)')
    execute('CREATE VIEW MetaMiddle AS SELECT z, a FROM MetaZulu')
    execute('CREATE TABLE MetaAlpha(z INTEGER, a TEXT)')
    for kind in ('columns', 'rights'):
        for case, cat, pattern, names in (
                ('pattern', '%', 'Meta%', objects),
                ('exact', '%', 'MetaMiddle', objects[1:2]),
                ('absent', '%', 'MetaAbsent', ()),
                ('named', 'main', 'Meta%', objects)):
            for explicit in (False, True):
                detail = f'{label} {kind} {case} explicit={explicit}'
                with api.handle(3, writer) as st:
                    metadata_args = [st]
                    for value in (cat, '', pattern):
                        metadata_args.extend((argument(value), len(value) if explicit else -3))
                    if kind == 'columns':
                        column = 'a' if case == 'named' else '%'
                        rc = api.columns[mode](*metadata_args, argument(column), 1 if explicit else -3)
                        fields = (3, 4, 17)
                        suffixes = [('z', '1'), ('a', '2')] if column == '%' else [('a', '2')]
                    else:
                        rc = privileges(*metadata_args)
                        fields = (3, 6)
                        suffixes = [(v,) for v in ('DELETE', 'INSERT', 'REFERENCES', 'SELECT', 'UPDATE')]
                    api.ok(rc, 3, st, detail)
                    for name in names:
                        expected_rows = suffixes
                        if kind == "rights" and name == "MetaMiddle":
                            expected_rows = [("SELECT",)]
                        for suffix in expected_rows:
                            api.ok(api.fetch(st), 3, st, detail)
                            for col, value in zip(fields, (name,) + suffix):
                                buf, size = C.create_string_buffer(128), L()
                                api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                                raw = value.encode(codec)
                                require(size.value == len(raw) and buf.raw[:len(raw)] == raw,
                                        f'{detail} col={col} expected={value} got={buf.raw[:24]!r}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Metadata order verified', label, kind + '-' + case, explicit)
    execute('CREATE TABLE ViewAudit(op TEXT)')
    execute("INSERT INTO MetaZulu VALUES(1, 'seed')")
    column_rights = getattr(manager(), 'SQLColumnPrivileges' + mode)
    column_rights.argtypes, column_rights.restype = [P, P, S, P, S, P, S, P, S], S

    def verify_columns(table, pattern, expected, stage):
        detail = f'{label} {stage} {table} {pattern}'
        with api.handle(3, writer) as st:
            rc = column_rights(st, argument('main'), -3, argument(''), 0, argument(table), -3,
                               argument(pattern) if pattern is not None else None, -3 if pattern else 0)
            api.ok(rc, 3, st, detail)
            for field, operations in expected:
                for op in operations:
                    api.ok(api.fetch(st), 3, st, detail)
                    for col, value in ((1, 'main'), (3, table), (4, field), (7, op), (8, None)):
                        buf, size = C.create_string_buffer(128), L()
                        api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                        if value is None:
                            require(size.value == -1, detail)
                        else:
                            raw = value.encode(codec)
                            require(size.value == len(raw) and buf.raw[:len(raw)] == raw,
                                    f'{detail} col={col} expected={value} got={buf.raw[:24]!r}')
            api.ok(api.fetch(st), 3, st, detail, (100,))
            note('Column rights verified', label, stage, str(pattern))

    execute('CREATE TABLE "Col_Probe"("Я%" TEXT, base INTEGER, calc AS (base+1))')
    full_ops = ['INSERT', 'REFERENCES', 'SELECT', 'UPDATE']
    all_fields = [('base', full_ops), ('calc', ['REFERENCES', 'SELECT']), ('Я%', full_ops)]
    for mask, wanted in ((None, all_fields), ('%', all_fields), ('b_se', all_fields[:1]),
                         ('calc', all_fields[1:2]), (r'Я\%', all_fields[2:]), ('missing', [])):
        verify_columns('Col_Probe', mask, wanted, 'table')
    verify_columns('Col%Probe', '%', [], 'literal')
    verify_columns('Absent', '%', [], 'absent')
    execute('DROP TABLE "Col_Probe"')
    for stage, ddl, expected in (
            ('plain', None, ['SELECT']),
            ('update', 'CREATE TRIGGER vu INSTEAD OF UPDATE OF a ON MetaMiddle',
             ['SELECT', 'UPDATE']),
            ('insert', 'CREATE TRIGGER vi INSTEAD OF INSERT ON MetaMiddle',
             ['INSERT', 'SELECT', 'UPDATE']),
            ('delete', 'CREATE TEMP TRIGGER vd INSTEAD OF DELETE ON main.MetaMiddle',
             ['DELETE', 'INSERT', 'SELECT', 'UPDATE']),
            ('blocked', 'PRAGMA query_only=ON', ['SELECT']),
            ('restored', 'PRAGMA query_only=OFF', ['DELETE', 'INSERT', 'SELECT', 'UPDATE']),
            ('removed', 'DROP TRIGGER vu', ['DELETE', 'INSERT', 'SELECT']),
            ('last', 'DROP TRIGGER vi', ['DELETE', 'SELECT'])):
        if ddl:
            if ddl.startswith('CREATE'):
                ddl += f" BEGIN INSERT INTO ViewAudit VALUES('{stage}'); END"
            execute(ddl)
        for field in ('a', 'z'):
            ops = [op for op in expected if op != 'DELETE' and (op != 'UPDATE' or field == 'a')]
            verify_columns('MetaMiddle', field, [(field, ops)], stage)
        for pattern in ('MetaMiddle', 'MetaMid%'):
            detail = f'{label} view {stage} {pattern}'
            with api.handle(3, writer) as st:
                rc = privileges(st, argument('main'), -3, argument(''), 0, argument(pattern), -3)
                api.ok(rc, 3, st, detail)
                for right in expected:
                    api.ok(api.fetch(st), 3, st, detail)
                    buf, size = C.create_string_buffer(64), L()
                    api.ok(api.get(st, 6, 1, buf, len(buf), C.byref(size)), 3, st, detail)
                    require(buf.value == right.encode(), f'{detail} expected={right} got={buf.value}')
                api.ok(api.fetch(st), 3, st, detail, (100,))
                note('View rights verified', label, stage, pattern)
    with api.handle(3, writer) as st:
        api.ok(api.direct[mode](st, argument('SELECT op FROM ViewAudit'), -3), 3, st, 'Audit')
        api.ok(api.fetch(st), 3, st, 'Metadata executed a trigger', (100,))
    # INSTEAD OF trigger writes are excluded from the direct change count.
    with api.handle(3, writer) as st:
        api.ok(api.direct[mode](st, argument("DELETE FROM MetaMiddle"), -3),
               3, st, "Run DELETE trigger", (0, 100))
    with api.handle(3, writer) as st:
        api.ok(api.direct[mode](st, argument("SELECT op FROM ViewAudit WHERE op='delete'"), -3),
               3, st, "Audit control")
        api.ok(api.fetch(st), 3, st, "Missing DELETE trigger effect")
        api.ok(api.fetch(st), 3, st, "Duplicate DELETE trigger effect", (100,))
    execute('DROP TRIGGER vd')
    execute('DROP TABLE ViewAudit')
    execute('DROP VIEW MetaMiddle')
    execute('DROP TABLE MetaAlpha')
    execute('DROP TABLE MetaZulu')
    execute('DROP VIEW TypeProbeView')
    execute('DROP TABLE TypeProbeTable')

    # Attached databases are private to the writer and searched in attach order.
    for alias, tag in (("team's data", 'first'), ('other.db', 'second')):
        execute(f"""ATTACH ':memory:' AS "{alias}" """)
        execute(f'CREATE TABLE "{alias}".ParentNS({tag}ID INTEGER CONSTRAINT {tag}PK PRIMARY KEY)')
        execute(f'CREATE TABLE "{alias}".ChildNS({tag}Ref INTEGER CONSTRAINT {tag}FK REFERENCES ParentNS)')
        execute(f'CREATE INDEX "{alias}".SameIndex ON ChildNS({tag}Ref DESC)')
    for phase in ('first', 'shadow', 'second'):
        if phase == 'shadow':
            execute('CREATE TABLE main.ParentNS(mainID INTEGER CONSTRAINT mainPK PRIMARY KEY)')
        if phase == 'second':
            execute('DROP TABLE main.ParentNS')
            execute("""DETACH "team's data" """)
        expected_catalogs = ['main', 'other.db', 'temp']
        if phase != 'second':
            expected_catalogs.insert(2, "team's data")
        for bound in (False, True):
            for explicit in (False, True):
                detail = f'{label} {phase} expected_catalogs bound={bound} explicit={explicit}'
                with api.handle(3, writer) as st:
                    length = 0 if explicit else -3
                    rc = api.tables[mode](st, argument('%'), 1 if explicit else -3,
                                          argument(''), length, argument(''), length, None, 0)
                    api.ok(rc, 3, st, detail)
                    fields = [(C.create_string_buffer(128), L()) for _ in range(5)]
                    if bound:
                        for col, (buf, size) in enumerate(fields, 1):
                            api.ok(api.bind(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                    for name in expected_catalogs:
                        for _, size in fields:
                            size.value = -99
                        api.ok(api.fetch(st), 3, st, detail)
                        for col, (buf, size) in enumerate(fields, 1):
                            if not bound:
                                api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                            if col == 1:
                                raw = name.encode(codec)
                                require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                        f'{detail} expected={name} got={buf.raw[:24]!r}')
                            else:
                                require(size.value == -1, f'{detail} col={col} expected NULL got={size.value}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Catalog enumeration verified', label, phase, f'{bound}-{explicit}')
        first = "team's data"
        second = 'other.db'
        for alias, tag in ((first, None if phase == 'second' else 'first'),
                           (second, 'second'), ('absent', None),
                           ('main', 'main' if phase == 'shadow' else None)):
            for kind in ('primary', 'special', 'index', 'integer'):
                detail = f'{label} {phase} {alias} {kind}'
                with api.handle(3, writer) as st:
                    api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                    table = 'ChildNS' if kind == 'index' else 'ParentNS'
                    params = (argument(f'"{alias.upper()}"'), -3, argument(''), 0,
                              argument(table.lower()), -3)
                    if kind == 'primary':
                        rc = primary(st, *params)
                    elif kind == 'special':
                        rc = special(st, 1, *params, 2, 1)
                    else:
                        rc = stats(st, *params, 1, 0)
                    api.ok(rc, 3, st, detail)
                    if tag and not (kind == 'index' and alias == 'main'):
                        api.ok(api.fetch(st), 3, st, detail)
                        if kind == 'primary':
                            fields = {1: alias, 3: table, 4: tag+'ID', 6: tag+'PK'}
                        elif kind == 'special':
                            fields = {2: tag+'ID'}
                        elif kind == 'index':
                            fields = {1: alias, 3: table, 6: 'SameIndex', 9: tag+'Ref', 10: 'D'}
                        else:
                            fields = {1: alias, 3: table, 9: tag+'ID'}
                        for col, value in fields.items():
                            buf, size = C.create_string_buffer(128), L()
                            api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                            raw = value.encode(codec)
                            require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                    f'{detail} col={col} got={buf.raw[:16].hex()} expected={raw.hex()}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Catalog keys verified', label, phase, alias + '-' + kind)
            for kind in ('tables', 'columns', 'mask', 'privileges'):
                detail = f'{label} {phase} {alias} {kind}'
                with api.handle(3, writer) as st:
                    literal = kind in ('tables', 'columns')
                    if literal:
                        api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                    cat = f'"{alias.upper()}"' if literal else alias
                    params = (argument(cat), -3, argument(''), 0,
                              argument('parentns' if literal else 'Par%NS'), -3)
                    if kind == 'tables':
                        rc = api.tables[mode](st, *params, argument('TABLE'), -3)
                    elif kind == 'privileges':
                        rc = privileges(st, *params)
                    else:
                        column = (tag or 'missing') + 'ID' if literal else '%ID'
                        rc = api.columns[mode](st, *params, argument(column), -3)
                    api.ok(rc, 3, st, detail)
                    if tag:
                        rights = ('DELETE', 'INSERT', 'REFERENCES', 'SELECT', 'UPDATE')
                        for right in (rights if kind == 'privileges' else (None,)):
                            api.ok(api.fetch(st), 3, st, detail)
                            fields = {1: alias, 3: 'ParentNS'}
                            if right:
                                fields[6] = right
                            else:
                                fields[4] = 'TABLE' if kind == 'tables' else tag + 'ID'
                            for col, value in fields.items():
                                buf, size = C.create_string_buffer(128), L()
                                api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                                raw = value.encode(codec)
                                require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                        f'{detail} col={col} got={buf.raw[:16].hex()} expected={raw.hex()}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Catalog listing verified', label, phase, alias + '-' + kind)
        for kind, pc, fc, expected in (
            ('pair', second, second, second),
            ('parent', second, None, second),
            ('child', None, second, second),
            ('first', first, first, None if phase == 'second' else first),
            ('cross', first, second, None),
            ('missing', 'absent', 'absent', None),
            ('literal', '"OTHER.DB"', '"OTHER.DB"', second),
            ('one', '', second, second),
        ):
            detail = f'{label} {phase} explicit {kind}'
            def qualified(cat, name):
                if cat is None:
                    return (None, 0, None, 0, None, 0)
                return (argument(cat), -3, argument(''), 0, argument(name), -3)

            with api.handle(3, writer) as st:
                if kind == 'literal':
                    api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                api.ok(foreign(st, *qualified(pc, 'ParentNS'), *qualified(fc, 'ChildNS')), 3, st, detail)
                if expected:
                    tag = 'first' if expected == first else 'second'
                    api.ok(api.fetch(st), 3, st, detail)
                    for col, value in ((1, expected), (4, tag+'ID'), (5, expected),
                                       (8, tag+'Ref'), (12, tag+'FK'), (13, tag+'PK')):
                        buf, size = C.create_string_buffer(128), L()
                        api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                        raw = value.encode(codec)
                        require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                f'{detail} col={col} got={buf.raw[:16].hex()} expected={raw.hex()}')
                api.ok(api.fetch(st), 3, st, detail, (100,))
                note('Explicit FK verified', label, phase, kind)
        for source, handle in (('writer', writer), ('peer', peer)):
            for kind in ('child', 'paired', 'literal', 'parent'):
                detail = f'{label} {source} {phase} {kind}'
                with api.handle(3, handle) as st:
                    if kind == 'literal':
                        api.ok(set_stmt(st, 10014, P(1), 0), 3, st, detail)
                    absent = (None, 0, None, 0, None, 0)
                    p = absent if kind == 'child' else args('ParentNS', False)
                    c = absent if kind == 'parent' else args('ChildNS', False)
                    api.ok(foreign(st, *p, *c), 3, st, detail)
                    if source == 'writer' and not (kind == 'parent' and phase == 'shadow'):
                        tag = 'second' if phase == 'second' else 'first'
                        api.ok(api.fetch(st), 3, st, detail)
                        for col, suffix in ((4, 'ID'), (8, 'Ref'), (12, 'FK'), (13, 'PK')):
                            buf, size = C.create_string_buffer(128), L()
                            api.ok(api.get(st, col, ctype, buf, len(buf), C.byref(size)), 3, st, detail)
                            raw = (tag + suffix).encode(codec)
                            require(size.value == len(raw) and buf.raw[:len(raw)+term] == raw + bytes(term),
                                    f'{detail} col={col} got={buf.raw[:16].hex()} expected={raw.hex()}')
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Attached FK verified', label, source, phase + '-' + kind)
    execute('DETACH "other.db"')

    identifiers(parent, child, 'Код', 'Ссылка', 'Key text verified')
    prefix = 'Общий' * 110
    identifiers(prefix + 'П', prefix + 'Д', prefix + 'К', prefix + 'С', 'Identifier verified')

    # Distinct prefixes and tails expose column carry-over and silent clipping.
    pk = 'PK ' + pk * 36 + ' END-P'
    fk = 'FK ' + fk * 40 + ' END-F'
    quoted = pk.replace('"', '""')
    execute(f'CREATE TABLE "{parent}"(id INTEGER CONSTRAINT "{quoted}" PRIMARY KEY)')
    execute(f'CREATE TABLE "{child}"(ref INTEGER CONSTRAINT [{fk}] REFERENCES "{parent}")')
    for source, handle in (('writer', writer), ('peer', peer)):
        for kind, col, name in (('primary', 6, pk), ('foreign', 12, fk), ('parent', 13, pk)):
            raw = name.encode(codec)
            for method in ('chunks', 'short', 'exact'):
                detail = f'{label} {source} {kind} {method}'
                capacity = (len(raw) if method == 'exact' else 32) + term
                buf, size = C.create_string_buffer(capacity + 8), L()
                guard = b'?' * 8
                with api.handle(3, handle) as st:
                    if kind == 'primary':
                        rc = primary(st, None, 0, None, 0, argument(parent), -3)
                    else:
                        rc = foreign(st, None, 0, None, 0, argument(parent), -3,
                                     None, 0, None, 0, argument(child), -3)
                    api.ok(rc, 3, st, detail)
                    width, length = C.c_size_t(), L()
                    api.ok(api.describe[mode](st, col, None, 0, None, None, C.byref(width), None, None), 3, st, detail)
                    api.ok(api.colattr[mode](st, col, 1003, None, 0, None, C.byref(length)), 3, st, detail)
                    require(width.value >= len(name) and length.value == width.value,
                            f"{detail} width={width.value} length={length.value} need={len(name)}")
                    note("Width verified", label, source, kind + "-" + method)
                    if method != 'chunks':
                        api.ok(api.bind(st, col, ctype, buf, capacity, C.byref(size)), 3, st, detail)
                    else:
                        api.ok(api.fetch(st), 3, st, detail)
                    offset = 0
                    while offset < len(raw):
                        buf.raw = b'?' * len(buf)
                        size.value = -99
                        rc = (api.get(st, col, ctype, buf, capacity, C.byref(size))
                              if method == 'chunks' else api.fetch(st))
                        diag = api.diagnostics(3, st)
                        remaining = len(raw) - offset
                        chunk = raw[offset:offset+capacity-term]
                        # Expect the longest complete prefix that fits the payload.
                        chunk = chunk.decode(codec, "ignore").encode(codec)
                        require(chunk, detail + " no complete character fits")
                        offset_next = offset + len(chunk)
                        truncated = len(chunk) < remaining
                        info = f'{detail} offset={offset} rc={rc} length={size.value}/{remaining} {diag}'
                        require(rc == int(truncated) and size.value == remaining, info)
                        require(any(d[0] == '01004' for d in diag) == truncated, info)
                        require(buf.raw[:len(chunk)+term] == chunk + bytes(term), info)
                        offset = offset_next
                        require(buf.raw[capacity:] == guard, info)
                        if method != 'chunks':
                            break
                    if method == 'chunks':
                        api.ok(api.get(st, col, ctype, buf, capacity, C.byref(size)), 3, st, detail, (100,))
                        require(buf.raw[capacity:] == guard, detail)
                    api.ok(api.fetch(st), 3, st, detail, (100,))
                    note('Long key verified', label, source, kind + '-' + method)
    execute(f'DROP TABLE "{child}"')
    execute(f'DROP TABLE "{parent}"')


def check_fk_cycle(api, writer, peer, mode, label, note, execute, catalog_rows):
    """Check both directions, a self-reference and an unrelated filter pair."""
    api.value(writer, 'PRAGMA foreign_keys', b'1', mode=mode)
    execute('CREATE TABLE NodeA(id INTEGER PRIMARY KEY, '
            'self_id INTEGER REFERENCES NodeA ON UPDATE CASCADE ON DELETE SET NULL, '
            'b INTEGER REFERENCES NodeB(id) ON UPDATE CASCADE ON DELETE SET NULL '
            'DEFERRABLE INITIALLY DEFERRED)')
    execute('CREATE TABLE NodeB(id INTEGER PRIMARY KEY, '
            'a INTEGER REFERENCES NodeA(id) ON UPDATE CASCADE ON DELETE CASCADE '
            'DEFERRABLE INITIALLY DEFERRED)')
    wanted = [
        ['NodeA', 'id', 'NodeA', 'self_id', '1', '0', '2', '7'],
        ['NodeB', 'id', 'NodeA', 'b', '1', '0', '2', '5'],
        ['NodeA', 'id', 'NodeB', 'a', '1', '0', '0', '5'],
    ]
    for source, handle in (('writer', writer), ('peer', peer)):
        for pk in (None, 'NodeA', 'NodeB'):
            for fk in (None, 'NodeA', 'NodeB'):
                if pk is None and fk is None:
                    continue
                rows = catalog_rows(handle, pk, fk)
                expected = [r for r in wanted if pk in (None, r[0]) and fk in (None, r[2])]
                require(all(None not in r for r in rows) and sorted(rows) == sorted(expected),
                        f'{label} {source} {pk}/{fk}: {rows} expected {expected}')
                note('Cycle verified', label, source, (pk or '*') + '/' + (fk or '*'))

    query = ("SELECT coalesce((SELECT id||':'||self_id||':'||coalesce(b,'N') FROM NodeA),'-')"
             " || '/' || coalesce((SELECT id||':'||a FROM NodeB),'-')")
    original = b'1:1:2/2:1'
    api.ok(api.setattr(writer, 102, P(0), 0), 2, writer, label)
    try:
        execute('INSERT INTO NodeA VALUES(1,1,2)')
        execute('INSERT INTO NodeB VALUES(2,1)')
        api.value(peer, query, b'-/-', mode=mode)
        api.ok(api.endtran(2, writer, 0), 2, writer, label)
        api.value(peer, query, original, mode=mode)
        for phase, sql, result in (
            ('self', 'UPDATE NodeA SET id=3', b'3:3:2/2:3'),
            ('reverse', 'UPDATE NodeB SET id=4', b'1:1:4/4:1'),
            ('null', 'DELETE FROM NodeB', b'1:1:N/-'),
            ('cascade', 'DELETE FROM NodeA', b'-/-'),
        ):
            execute(sql)
            api.value(writer, query, result, mode=mode)
            api.value(peer, query, original, mode=mode)
            commit = phase == 'cascade'
            api.ok(api.endtran(2, writer, int(not commit)), 2, writer, phase)
            api.value(peer, query, result if commit else original, mode=mode)
            note('Cycle data verified', label, phase)
    finally:
        api.endtran(2, writer, 1)
    api.ok(api.setattr(writer, 102, P(1), 0), 2, writer, label)
    execute('DROP TABLE NodeB')
    execute('DROP TABLE NodeA')


def check_reference_actions(api, writer, peer, mode, note, label):
    """Distinguish statement-time rejection from deferred commit failure."""
    def execute(sql):
        with api.handle(3, writer) as st:
            api.exec(st, sql, mode)

    api.value(writer, 'PRAGMA foreign_keys', b'1', mode=mode)
    execute('CREATE TABLE ParentAction(id INTEGER PRIMARY KEY)')
    execute('INSERT INTO ParentAction VALUES(0),(1)')
    execute("CREATE TABLE DdlProbe(id INTEGER PRIMARY KEY, tag TEXT COLLATE NOCASE "
            "CONSTRAINT required NOT NULL DEFAULT 'Seed', p INTEGER, "
            "CONSTRAINT unique_tag UNIQUE(tag), CONSTRAINT parent_ref FOREIGN KEY(p) "
            "REFERENCES ParentAction(id) DEFERRABLE INITIALLY DEFERRED)")
    execute('INSERT INTO DdlProbe(id,p) VALUES(10,0)')
    execute("INSERT INTO DdlProbe(id,tag,p) SELECT 11,'Other',id FROM ParentAction WHERE id=1")
    for case, sql, expected in (
            ('default', 'SELECT tag FROM DdlProbe WHERE id=10', b'Seed'),
            ('collation', "SELECT id FROM DdlProbe WHERE tag='sEEd'", b'10'),
            ('searched', 'SELECT p FROM DdlProbe WHERE id=11', b'1')):
        api.value(writer, sql, expected, mode=mode)
        note('DDL verified', label, 'value', case)
    for case, values in (('unique', "12,'seed',0"), ('required', '13,NULL,1'),
                         ('foreign', "14,'Missing',999")):
        with api.handle(3, writer) as st:
            sql = f'INSERT INTO DdlProbe VALUES({values})'
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql, (-1,))
        api.value(writer, 'SELECT count(*) FROM DdlProbe', b'2', mode=mode)
        note('DDL verified', label, 'constraint', case)
    execute('DROP TABLE DdlProbe')
    for code, expected in ((132, 0x3fe1), (172, 3), (156, 15), (157, 15)):
        mask, size = C.c_uint(), S(-1)
        api.ok(api.info[mode](writer, code, C.byref(mask), 4, C.byref(size)), 2, writer, str(code))
        require(size.value == 4 and mask.value == expected,
                f'{label} SQLGetInfo({code}) expected={expected} got={mask.value} size={size.value}')
        note('DDL verified', label, 'mask', code)
    query = ("SELECT (SELECT group_concat(id) FROM (SELECT id FROM ParentAction ORDER BY id)) "
             "|| '/' || group_concat(coalesce(p,'N')) FROM ChildAction")
    original = b'0,1/1,1'
    for action in ('RESTRICT', 'NO ACTION', 'SET NULL', 'SET DEFAULT'):
        execute('CREATE TABLE ChildAction(p INTEGER DEFAULT 0 REFERENCES ParentAction '
                f'ON UPDATE {action} ON DELETE {action} DEFERRABLE INITIALLY DEFERRED)')
        execute('INSERT INTO ChildAction VALUES(1),(1)')
        for operation, sql, parents in (
            ('update', 'UPDATE ParentAction SET id=2 WHERE id=1', b'0,2/'),
            ('delete', 'DELETE FROM ParentAction WHERE id=1', b'0/'),
        ):
            detail = f'{label} {operation} {action}'
            api.ok(api.setattr(writer, 102, P(0), 0), 2, writer, detail)
            with api.handle(3, writer) as st:
                rc = api.direct[mode](st, textbuf(sql, mode), -3)
                if action == 'RESTRICT':
                    diag = api.diagnostics(3, st)
                    require(rc == -1 and any(d[1] in (19, 1811, 787) for d in diag),
                            f'{detail} rc={rc} {diag}')
                else:
                    api.ok(rc, 3, st, detail)
            expected = original if action == 'RESTRICT' else parents + {
                'NO ACTION': b'1,1', 'SET NULL': b'N,N', 'SET DEFAULT': b'0,0'}[action]
            api.value(writer, query, expected, mode=mode)
            api.value(peer, query, original, mode=mode)
            if action == 'NO ACTION':
                rc = api.endtran(2, writer, 0)
                diag = api.diagnostics(2, writer)
                require(rc == -1 and any(d[1] in (19, 787) for d in diag), f'{detail} rc={rc} {diag}')
                api.value(writer, query, expected, mode=mode)
                api.value(peer, query, original, mode=mode)
                api.ok(api.endtran(2, writer, 1), 2, writer, detail)
                expected = original
            else:
                api.ok(api.endtran(2, writer, 0), 2, writer, detail)
            api.ok(api.setattr(writer, 102, P(1), 0), 2, writer, detail)
            api.value(peer, query, expected, mode=mode)
            if expected != original:
                if operation == 'update':
                    execute('UPDATE ParentAction SET id=1 WHERE id=2')
                else:
                    execute('INSERT INTO ParentAction VALUES(1)')
                execute('UPDATE ChildAction SET p=1')
            api.value(peer, query, original, mode=mode)
            note('Reference verified', label, operation, action.replace(' ', '_'))
        execute('DROP TABLE ChildAction')
    execute('DROP TABLE ParentAction')


def check_cascade(api, writer, peer, mode, note, label):
    """Recover a rejected commit without losing an earlier cascade."""
    def execute(sql):
        with api.handle(3, writer) as st:
            api.exec(st, sql, mode)

    execute('PRAGMA foreign_keys=ON')
    api.value(writer, 'PRAGMA foreign_keys', b'1', mode=mode)
    execute('CREATE TABLE ParentProbe(id INTEGER PRIMARY KEY)')
    execute('CREATE TABLE ChildProbe(id INTEGER PRIMARY KEY, p INTEGER REFERENCES ParentProbe '
            'ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED)')
    query = ("SELECT coalesce((SELECT group_concat(id) FROM (SELECT id FROM ParentProbe ORDER BY id)), '-')"
             " || '/' || coalesce((SELECT group_concat(p) FROM (SELECT p FROM ChildProbe ORDER BY id)), '-')")
    original = b'1/1,1'
    for action, sql, changed, broken, repaired in (
        ('update', 'UPDATE ParentProbe SET id=2', b'2/2,2', b'2/2,2,9', b'2,9/2,2,9'),
        ('delete', 'DELETE FROM ParentProbe', b'-/-', b'-/9', b'9/9'),
    ):
        for strategy in ('repair', 'rewind', 'rollback', 'restore'):
            detail = f'{label} {action} {strategy}'
            execute('INSERT INTO ParentProbe VALUES(1)')
            execute('INSERT INTO ChildProbe VALUES(1,1),(2,1)')
            api.ok(api.setattr(writer, 102, P(0), 0), 2, writer, detail)
            execute('SAVEPOINT before_cascade')
            execute(sql)
            api.value(writer, query, changed, mode=mode)
            execute('SAVEPOINT after_cascade')
            execute('SAVEPOINT invalid_child')
            execute('INSERT INTO ChildProbe VALUES(3,9)')
            execute('RELEASE invalid_child')
            rc = api.endtran(2, writer, 0)
            diag = api.diagnostics(2, writer)
            require(rc == -1 and any(d[1] in (19, 787) for d in diag), f'{detail} rc={rc} {diag}')
            api.value(writer, query, broken, mode=mode)
            api.value(peer, query, original, mode=mode)
            if strategy == 'repair':
                execute('INSERT INTO ParentProbe VALUES(9)')
                expected = repaired
            elif strategy == 'rewind':
                execute('ROLLBACK TO after_cascade')
                expected = changed
            elif strategy == 'restore':
                execute('ROLLBACK TO before_cascade')
                expected = original
            else:
                expected = original
            api.ok(api.endtran(2, writer, int(strategy == 'rollback')), 2, writer, detail)
            api.ok(api.setattr(writer, 102, P(1), 0), 2, writer, detail)
            for handle in (writer, peer):
                api.value(handle, query, expected, mode=mode)
            if expected != b'-/-':
                execute('DELETE FROM ParentProbe')
            api.value(peer, query, b'-/-', mode=mode)
            note('Cascade verified', label, action, strategy, diag[0][:2])
    execute('DROP TABLE ChildProbe')
    execute('DROP TABLE ParentProbe')


def check_reader_upgrade(api, reader, writer, journal, mode, note, label):
    """Retry a blocked read-to-write upgrade in a fresh transaction."""
    def execute(sql):
        with api.handle(3, writer) as ddl:
            api.exec(ddl, sql, mode)

    execute('CREATE TABLE UpgradeProbe(id INTEGER PRIMARY KEY, v INTEGER)')
    query = 'SELECT v FROM UpgradeProbe WHERE id=1'
    for operation, sql in (
        ('update', 'UPDATE UpgradeProbe SET v=v+7 WHERE id=1'),
        ('upsert', 'INSERT INTO UpgradeProbe VALUES(1,7) ON CONFLICT(id) DO UPDATE SET v=v+excluded.v'),
    ):
        for completion, finish in enumerate(('commit', 'rollback')):
            detail = f'{label} upgrade {operation} {finish}'
            execute('INSERT INTO UpgradeProbe VALUES(1,10)')
            api.ok(api.setattr(reader, 102, P(0), 0), 2, reader, detail)
            with api.handle(3, reader) as st:
                api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, detail)
                api.value(reader, query, b'10', mode=mode)
                # DELETE holds a competing writer. WAL commits over the old snapshot.
                if journal == 'DELETE':
                    api.ok(api.setattr(writer, 102, P(0), 0), 2, writer, detail)
                execute('UPDATE UpgradeProbe SET v=100 WHERE id=1')
                api.value(writer, query, b'100', mode=mode)
                rc = api.execute(st)
                diag = api.diagnostics(3, st)
                require(rc == -1 and any(d[1] in (5, 517) for d in diag), f'{detail} rc={rc} {diag}')
                api.value(reader, query, b'10', mode=mode)
                api.ok(api.endtran(2, reader, 1), 2, reader, detail)
                if journal == 'DELETE':
                    api.ok(api.endtran(2, writer, 0), 2, writer, detail)
                    api.ok(api.setattr(writer, 102, P(1), 0), 2, writer, detail)
                api.ok(api.execute(st), 3, st, detail)
                require(not api.diagnostics(3, st), f'{detail} stale diagnostics')
                api.value(reader, query, b'107', mode=mode)
                api.value(writer, query, b'100', mode=mode)
                api.ok(api.endtran(2, reader, completion), 2, reader, detail)
            api.ok(api.setattr(reader, 102, P(1), 0), 2, reader, detail)
            for handle in (reader, writer):
                api.value(handle, query, b'107' if finish == 'commit' else b'100', mode=mode)
            execute('DELETE FROM UpgradeProbe')
            note('Upgrade verified', label, operation, finish, diag[0][:2])
    execute('DROP TABLE UpgradeProbe')


def check_commit_reader(api, reader, writer, journal, mode, note, label):
    """Hold a read snapshot across explicit and implicit writer commits."""
    def execute(sql):
        with api.handle(3, writer) as st:
            api.exec(st, sql, mode)

    def autocommit(handle, enabled):
        api.ok(api.setattr(handle, 102, P(enabled), 0), 2, handle, 'Set autocommit')

    execute('CREATE TABLE CommitProbe(v INTEGER)')
    execute('INSERT INTO CommitProbe VALUES(10)')
    query = 'SELECT v FROM CommitProbe'
    for method in ('explicit', 'implicit'):
        for finish in ('commit', 'rollback'):
            detail = f'{label} {method} {finish}'
            autocommit(reader, 0)
            api.value(reader, query, b'10', mode=mode)
            autocommit(writer, 0)
            execute('UPDATE CommitProbe SET v=v+1')
            rc = api.endtran(2, writer, 0) if method == 'explicit' else api.setattr(writer, 102, P(1), 0)
            if journal == 'DELETE':
                diag = api.diagnostics(2, writer)
                require(rc == -1 and any(d[1] == 5 for d in diag), f'{detail} rc={rc} {diag}')
                setting = C.c_uint(99)
                api.ok(api.getattr(writer, 102, C.byref(setting), C.sizeof(setting), None), 2, writer, detail)
                require(setting.value == 0, f'{detail} manual mode lost')
                api.value(writer, query, b'11', mode=mode)
            else:
                api.ok(rc, 2, writer, detail)
            api.value(reader, query, b'10', mode=mode)
            api.ok(api.endtran(2, reader, 1), 2, reader, detail)
            autocommit(reader, 1)
            if journal == 'WAL':
                # The first commit succeeded. Test a separate follow-up transaction.
                api.value(reader, query, b'11', mode=mode)
                autocommit(writer, 0)
                execute('UPDATE CommitProbe SET v=v+1')
                api.value(reader, query, b'11', mode=mode)
            if finish == 'commit' and method == 'implicit':
                autocommit(writer, 1)
            else:
                api.ok(api.endtran(2, writer, int(finish == 'rollback')), 2, writer, detail)
                autocommit(writer, 1)
            expected = str(10 + (journal == 'WAL') + (finish == 'commit')).encode()
            for handle in (reader, writer):
                api.value(handle, query, expected, mode=mode)
            execute('UPDATE CommitProbe SET v=10')
            note('Commit verified', label, method, finish, 'initial rc', rc)
    execute('DROP TABLE CommitProbe')


def check_writer_retry(api, h, peer, mode, note, label):
    """Keep the first writer active until the peer reports SQLITE_BUSY."""
    def execute(sql):
        with api.handle(3, h) as ddl:
            api.exec(ddl, sql, mode)

    # The peer closes immediately after this test. Limit deliberate lock waits.
    api.value(peer, 'PRAGMA busy_timeout=20', b'20', mode=mode)
    execute('CREATE TABLE BusyWrite(id INTEGER PRIMARY KEY, v INTEGER)')
    query = ("SELECT group_concat(item) FROM "
             "(SELECT id || ':' || v AS item FROM BusyWrite ORDER BY id)")
    for operation, sql in (
        ('insert', 'INSERT INTO BusyWrite VALUES(3,7)'),
        ('update', 'UPDATE BusyWrite SET v=v+7 WHERE id=1'),
        ('delete', 'DELETE FROM BusyWrite WHERE id=2'),
        ('upsert', 'INSERT INTO BusyWrite VALUES(1,7) ON CONFLICT(id) DO UPDATE SET v=v+excluded.v'),
    ):
        for completion, end in enumerate(('commit', 'rollback')):
            detail = f'{label} {operation} {end}'
            execute('INSERT INTO BusyWrite VALUES(1,10),(2,20)')
            with api.handle(3, peer) as st:
                api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, detail)
                api.ok(api.setattr(h, 102, P(0), 0), 2, h, detail)
                execute('UPDATE BusyWrite SET v=100 WHERE id=1')
                rc = api.execute(st)
                diag = api.diagnostics(3, st)
                require(rc == -1 and any(d[1] == 5 for d in diag), f'{detail} rc={rc} {diag}')
                api.value(h, query, b'1:100,2:20', mode=mode)
                api.value(peer, query, b'1:10,2:20', mode=mode)
                api.ok(api.endtran(2, h, completion), 2, h, detail)
                api.ok(api.setattr(h, 102, P(1), 0), 2, h, detail)
                api.ok(api.execute(st), 3, st, detail)
                require(not api.diagnostics(3, st), f'{detail} stale diagnostics')
            value = 100 if end == 'commit' else 10
            if operation in ('update', 'upsert'):
                value += 7
            expected = f'1:{value}' + ('' if operation == 'delete' else ',2:20')
            if operation == 'insert':
                expected += ',3:7'
            for connection_handle in (h, peer):
                api.value(connection_handle, query, expected.encode(), mode=mode)
            execute('DELETE FROM BusyWrite')
            note('Busy verified', label, operation, end, diag[0][:2])
    execute('DROP TABLE BusyWrite')


def check_manual_conflicts(api, h, mode, note, label, peer=None):
    """Check transaction boundaries after a trigger interrupts a manual write."""
    def execute(sql):
        with api.handle(3, h) as ddl:
            api.exec(ddl, sql, mode)

    def visible(expected):
        if peer is not None:
            api.value(peer, query, expected, mode=mode)

    scope = 'TEMP ' if peer is None else ''
    execute(f'CREATE {scope}TABLE ManualWrite(id INTEGER PRIMARY KEY)')
    query = "SELECT coalesce(group_concat(id),'empty') FROM (SELECT id FROM ManualWrite ORDER BY id)"
    for action in ('ABORT', 'FAIL', 'IGNORE', 'ROLLBACK'):
        reason = 'IGNORE' if action == 'IGNORE' else f"{action},'manual conflict'"
        timing = 'BEFORE' if action == 'IGNORE' else 'AFTER'
        execute(f'CREATE TEMP TRIGGER manual_guard {timing} INSERT ON ManualWrite '
                f'WHEN new.id=2 BEGIN SELECT RAISE({reason}); END')
        for end in ('commit', 'rollback', 'immediate', 'after-retry'):
            detail = f'{label} manual {action} {end}'
            api.ok(api.setattr(h, 102, P(0), 0), 2, h, detail)
            with api.handle(3, h) as st:
                sql = 'INSERT INTO ManualWrite VALUES(?)'
                api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, detail)
                key, size = C.c_int64(), L(8)
                api.ok(api.param(st, 1, 1, -25, -5, 19, 0, C.byref(key), 8, C.byref(size)),
                       3, st, detail)
                for key.value in (1, 2, 3):
                    rc = api.execute(st)
                    if key.value != 2:
                        api.ok(rc, 3, st, detail)
                    elif action == 'IGNORE':
                        api.ok(rc, 3, st, detail, (100,))
                    else:
                        diag = api.diagnostics(3, st)
                        require(rc == -1 and any(d[0] == '23000' for d in diag), f'{detail} {rc} {diag}')
                    setting = C.c_uint(99)
                    api.ok(api.getattr(h, 102, C.byref(setting), C.sizeof(setting), None), 2, h, detail)
                    require(setting.value == 0, f'{detail} autocommit changed')
                    visible(b'empty')
                    if (end, key.value) in (('immediate', 2), ('after-retry', 3)):
                        api.ok(api.setattr(h, 102, P(1), 0), 2, h, detail)
                        setting.value = 99
                        api.ok(api.getattr(h, 102, C.byref(setting), C.sizeof(setting), None), 2, h, detail)
                        require(setting.value == 1, f'{detail} autocommit not enabled')
                        break
                if end in ('immediate', 'after-retry'):
                    # Keep the prepared statement bound across both mode changes.
                    retained = {'ROLLBACK': [], 'FAIL': [1, 2]}.get(action, [1])
                    if end == 'after-retry':
                        retained.append(3)
                    visible(','.join(map(str, retained)).encode() or b'empty')
                    key.value = 4
                    api.ok(api.execute(st), 3, st, detail)
                    retained.append(4)
                    committed = ','.join(map(str, retained)).encode()
                    api.value(h, query, committed, mode=mode)
                    visible(committed)
                    api.ok(api.setattr(h, 102, P(0), 0), 2, h, detail)
                    key.value = 5
                    api.ok(api.execute(st), 3, st, detail)
                    api.value(h, query, committed + b',5', mode=mode)
                    visible(committed)
                    api.ok(api.endtran(2, h, 1), 2, h, detail)
                    api.ok(api.setattr(h, 102, P(1), 0), 2, h, detail)
                    api.value(h, query, committed, mode=mode)
                    visible(committed)
                    execute('DELETE FROM ManualWrite')
                    note('Switch verified' if peer is None else 'PeerSwitch verified', label, action.lower(), end)
                    continue
            expected = {'FAIL': b'1,2,3', 'ROLLBACK': b'3'}.get(action, b'1,3')
            api.value(h, query, expected, mode=mode)
            api.ok(api.endtran(2, h, 0 if end == 'commit' else 1), 2, h, detail)
            visible(expected if end == 'commit' else b'empty')
            api.ok(api.setattr(h, 102, P(1), 0), 2, h, detail)
            api.value(h, query, expected if end == 'commit' else b'empty', mode=mode)
            if end == 'commit':
                execute('DELETE FROM ManualWrite')
            note('Manual verified' if peer is None else 'PeerManual verified', label, action.lower(), end)
        execute('DROP TRIGGER manual_guard')
    execute('DROP TABLE ManualWrite')


def check_empty_shape(api, h, mode, note):
    dm = manager()
    count = dm.SQLNumResultCols
    count.argtypes, count.restype = [P, C.POINTER(S)], S
    close = dm.SQLCloseCursor
    close.argtypes, close.restype = [P], S

    def execute(sql):
        with api.handle(3, h) as ddl:
            api.exec(ddl, sql, mode)

    execute('CREATE TEMP TABLE ShapeTest(a INTEGER)')
    with api.handle(3, h) as st:
        query = 'SELECT * FROM ShapeTest WHERE 0'
        api.ok(api.prepare[mode](st, textbuf(query, mode), -3), 3, st, 'Prepare empty result')
        for ddl, names in ((None, ['a']),
                           ('ADD COLUMN b TEXT', ['a', 'b']),
                           ('RENAME COLUMN b TO c', ['a', 'c']),
                           ('DROP COLUMN c', ['a'])):
            if ddl:
                execute('ALTER TABLE ShapeTest ' + ddl)
            api.ok(api.execute(st), 3, st, 'Execute empty result')
            n = S()
            api.ok(count(st, C.byref(n)), 3, st, 'Empty width')
            require(n.value == len(names), f'{ddl}: got {n.value} columns, expected {names}')
            for col, name in enumerate(names, 1):
                actual = column_name(api, st, mode, col)
                require(actual == name, f'{ddl}: expected {name}, got {actual}')
            require(api.fetch(st) == 100, 'Expected empty result')
            api.ok(close(st), 3, st, 'Close empty cursor')
    execute('DROP TABLE ShapeTest')
    note('Empty shape verified', mode)


def check_star(api, st, mode, saved, label, stream):
    dm = manager()
    count = dm.SQLNumResultCols
    count.argtypes, count.restype = [P, C.POINTER(S)], S
    close = dm.SQLCloseCursor
    close.argtypes, close.restype = [P], S
    # Streaming metadata becomes current on the first step.
    api.ok(api.execute(st), 3, st, 'Execute SELECT *')
    if stream:
        api.ok(api.fetch(st), 3, st, "Fetch streaming SELECT *")
    expected = [('id', b'1'), ('v', b'2' if saved else b'1'), ('payload', b'A\0B\xff')]
    if saved:
        expected.append(('stage', b'new'))
    n = S()
    api.ok(count(st, C.byref(n)), 3, st, 'Result width')
    require(n.value == len(expected), f'{label}: got {n.value} columns, expected {len(expected)}')
    for col, (name, _) in enumerate(expected, 1):
        actual = column_name(api, st, mode, col)
        require(actual == name, f'{label}: column {col} named {actual}, expected {name}')
    if not stream:
        api.ok(api.fetch(st), 3, st, 'Fetch SELECT *')
    for col, (name, expected_bytes) in enumerate(expected, 1):
        data, length = C.create_string_buffer(64), L()
        ctype = -2 if name == 'payload' else 1
        api.ok(api.get(st, col, ctype, data, len(data), C.byref(length)), 3, st, 'Read ' + name)
        require(length.value == len(expected_bytes) and data.raw[:length.value] == expected_bytes,
                f'{label}: unexpected {name} data')
    api.ok(close(st), 3, st, 'Close SELECT *')



def repeat_query(api, h, mode, query, launch, phase, note, label):
    close = manager().SQLCloseCursor
    close.argtypes, close.restype = [P], S
    with api.handle(3, h) as st:
        api.ok(api.prepare[mode](st, textbuf(query, mode), -3), 3, st, 'Prepare once')
        for attempt in range(2):
            if attempt:
                launch()
            api.ok(api.execute(st), 3, st, 'Execute prepared query')
            expected = b'5' if attempt and phase != 'pending' else b'1'
            api.data(st, 1, 1, expected)
            api.ok(close(st), 3, st, 'Close prepared cursor')
    note('Prepared query reused', label)


def check_join_info(api, h, mode, label, note):
    """Exercise reported capabilities through the ODBC escape parser."""
    for sql in ('CREATE TEMP TABLE JoinA(x INTEGER, tag INTEGER)',
                'CREATE TEMP TABLE JoinB(y INTEGER)',
                'CREATE TEMP TABLE JoinC(z INTEGER)',
                'INSERT INTO JoinA VALUES(1,20),(2,10)',
                'INSERT INTO JoinB VALUES(2),(3)',
                'INSERT INTO JoinC VALUES(2)'):
        with api.handle(3, h) as st:
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql)

    def query(case, sql, expected, group=None):
        with api.handle(3, h) as st:
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            for value in expected:
                api.ok(api.fetch(st), 3, st, sql)
                buf, size = C.c_int(), L()
                api.ok(api.get(st, 1, 4, C.byref(buf), 4, C.byref(size)), 3, st, sql)
                require(size.value == 4 and buf.value == value, f'{sql} expected={value} got={buf.value}')
            api.ok(api.fetch(st), 3, st, sql, (100,))
            if group == "expression92":
                note("Expression verified", label, group, case)
            elif group:
                note("SQL features verified", label, group, case)
            else:
                note("Join info verified", label, "query", case)

    query('sort', 'SELECT x FROM JoinA ORDER BY tag+1', [2, 1])
    query('group', 'SELECT tag FROM JoinA GROUP BY x ORDER BY x', [20, 10])
    for kind, expected in (('LEFT', [10, 22]), ('RIGHT', [3, 22]), ('FULL', [3, 10, 22])):
        query(kind, 'SELECT coalesce(x,0)*10+coalesce(y,0) FROM '
              f'{{oj JoinA {kind} OUTER JOIN JoinB ON y=x}} ORDER BY 1', expected)
    query('nested', 'SELECT count(z) FROM {oj JoinA LEFT OUTER JOIN '
          '(JoinB LEFT OUTER JOIN JoinC ON y=z) ON x=y}', [1])
    query('inner', 'SELECT count(*) FROM {oj JoinA LEFT OUTER JOIN JoinB ON x=y} '
          'INNER JOIN JoinC ON y=z', [1])
    for op, count in (('=', 1), ('<>', 3), ('<', 3), ('<=', 4), ('>', 0), ('>=', 1)):
        query(op, f'SELECT count(y) FROM {{oj JoinA LEFT OUTER JOIN JoinB ON x{op}y}}', [count])
    for code, expected in ((27, 'Y'), (90, 'N'), (38, 'Y'), (88, 3), (115, 127)):
        size = S(-1)
        if isinstance(expected, str):
            buf = C.create_string_buffer(8)
            raw = expected.encode('utf-16le' if mode == 'W' else 'ascii')
        else:
            buf = C.c_ushort() if code == 88 else C.c_uint()
            raw = expected.to_bytes(C.sizeof(buf), 'little')
        api.ok(api.info[mode](h, code, C.byref(buf), C.sizeof(buf), C.byref(size)), 2, h, str(code))
        require(size.value == len(raw) and bytes(buf)[:len(raw)] == raw,
                f'{label} SQLGetInfo({code}) expected={expected} got={bytes(buf)!r} size={size.value}')
        note('Join info verified', label, 'info', code)
    samples = '(SELECT 1 AS v UNION ALL SELECT 1 UNION ALL SELECT 4 UNION ALL SELECT NULL) AS s'
    for expr, value in (('avg(v)', 2), ('count(v)', 3), ('max(v)', 4), ('min(v)', 1),
                        ('sum(v)', 6), ('sum(DISTINCT v)', 5), ('sum(ALL v)', 6)):
        query(expr, f'SELECT {expr} FROM {samples}', [value], 'aggregate')
    for predicate, count in (('EXISTS (SELECT 1 FROM JoinB WHERE y=v+1)', 2),
                             ('v IS NOT NULL', 3), ('v IS NULL', 1), ("v LIKE '1%'", 2),
                             ('v IN (1,3)', 2), ('v BETWEEN 2 AND 5', 1), ('v<>4', 2)):
        query(predicate, f'SELECT count(*) FROM {samples} WHERE {predicate}', [count], 'predicate')
    for expr, value in (('CASE WHEN 2>1 THEN 7 ELSE 8 END', 7), ("CAST('42' AS INTEGER)", 42),
                        ('COALESCE(NULL,3)', 3), ('NULLIF(2,2) IS NULL', 1)):
        query(expr, f'SELECT {expr}', [value], 'expression')
    for clause, count in (('CROSS JOIN JoinB', 4), ('INNER JOIN JoinB ON x=y', 1),
                          ('LEFT OUTER JOIN JoinB ON x=y', 2), ('RIGHT OUTER JOIN JoinB ON x=y', 2),
                          ('FULL OUTER JOIN JoinB ON x=y', 3),
                          ('NATURAL JOIN (SELECT y AS x FROM JoinB) AS b', 1)):
        query(clause, f'SELECT count(*) FROM JoinA {clause}', [count], 'join')
    for code, expected in ((169, 127), (160, 7687), (165, 15), (161, 474)):
        mask, size = C.c_uint(), S(-1)
        api.ok(api.info[mode](h, code, C.byref(mask), 4, C.byref(size)), 2, h, str(code))
        require(size.value == 4 and mask.value == expected,
                f'{label} SQLGetInfo({code}) expected={expected} got={mask.value} size={size.value}')
        note('SQL features verified', label, 'mask', code)
    for expr, value in (
            ('length(CURRENT_DATE)', 10), ('length(CURRENT_TIME)', 8),
            ('length(CURRENT_TIMESTAMP)', 19), ("lower('AbC')='abc'", 1),
            ("upper('aBc')='ABC'", 1), ("octet_length(X'410042')", 3),
            ('(1,2+1) < (1,4)', 1), ('((1,NULL)=(1,2)) IS NULL', 1),
            ('(1,20)=(SELECT x,tag FROM JoinA WHERE x=1)', 1),
            ("{fn CHAR_LENGTH('abc')}", 3), ("{fn BIT_LENGTH('ab')}", 16),
            ("{fn SUBSTRING('abcd',2,2)}='bc'", 1)):
        query(expr, 'SELECT ' + expr, [value], 'expression92')
    # Escape translations do not imply native SQL-92 syntax support.
    for expr in ("CHAR_LENGTH('abc')", "BIT_LENGTH('ab')",
                 "SUBSTRING('abcd' FROM 2 FOR 2)", "TRIM(BOTH 'a' FROM 'ab')"):
        with api.handle(3, h) as st:
            sql = 'SELECT ' + expr
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql, (-1,))
            note('Expression verified', label, 'unsupported', expr)
    for code, expected in ((155, 7), (159, 16), (163, 11), (164, 6)):
        mask, size = C.c_uint(), S(-1)
        api.ok(api.info[mode](h, code, C.byref(mask), 4, C.byref(size)), 2, h, str(code))
        require(size.value == 4 and mask.value == expected,
                f'{label} SQLGetInfo({code}) expected={expected} got={mask.value} size={size.value}')
        note('Expression verified', label, 'mask', code)
    # ALTER DOMAIN, CREATE/DROP object families, GRANT and REVOKE.
    unsupported = (117, 127, 128, 129, 130, 131, 133, 136, 137, 138, 139, 140, 142, 158, 162)
    supported = ((134, 1), (141, 1), (143, 1), (148, 3), (170, 3))
    for code, expected in tuple((n, 0) for n in unsupported) + supported:
        mask, size = C.c_uint(0xaaaaaaaa), S(-1)
        api.ok(api.info[mode](h, code, C.byref(mask), 4, C.byref(size)), 2, h, str(code))
        require(size.value == 4 and mask.value == expected,
                f'{label} SQLGetInfo({code}) expected={expected} got={mask.value} size={size.value}')
        note('DDL masks verified', label, 'mask', code)
    for sql in ('CREATE SCHEMA Probe', 'CREATE DOMAIN Probe AS INTEGER',
                'CREATE ASSERTION Probe CHECK (1=1)', 'DROP COLLATION Probe',
                'GRANT SELECT ON JoinA TO PUBLIC', 'REVOKE SELECT ON JoinA FROM PUBLIC RESTRICT'):
        with api.handle(3, h) as st:
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql, (-1,))
            note('DDL masks verified', label, 'unsupported', sql)
    # Native SQL datetime literals, interval conversions and INFORMATION_SCHEMA.
    for code in (119, 123, 124, 149):
        mask, size = C.c_uint(0xaaaaaaaa), S(-1)
        api.ok(api.info[mode](h, code, C.byref(mask), 4, C.byref(size)), 2, h, str(code))
        require(size.value == 4 and mask.value == 0,
                f'{label} SQLGetInfo({code}) got={mask.value} size={size.value}')
        note('Info verified', label, 'mask', code)
    for sql in ("SELECT DATE '2024-02-29'", "SELECT TIME '12:34:56'",
                "SELECT TIMESTAMP '2024-02-29 12:34:56'", "SELECT INTERVAL '1' DAY",
                "SELECT INTERVAL '1' YEAR", "SELECT * FROM INFORMATION_SCHEMA.TABLES"):
        with api.handle(3, h) as st:
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql, (-1,))
            note('Info verified', label, 'unsupported', sql)
    for kind, value in (('d', '2024-02-29'), ('t', '12:34:56'), ('ts', '2024-02-29 12:34:56')):
        api.value(h, f"SELECT {{{kind} '{value}'}}", value.encode(), mode=mode)
        note('Info verified', label, 'escape', kind)
    dm = manager()
    attr = dm.SQLSetStmtAttr
    attr.argtypes, attr.restype = [P, C.c_int, P, C.c_int], S
    sql = 'SELECT x FROM JoinA WHERE x <= ? ORDER BY x'
    for values, skipped, limit, expected in (
            ([2, 1], (), 0, [1, 2, 1]), ([0, 1, 0], (), 0, [1]),
            ([2, 2, 1], (1,), 0, [1, 2, 1]), ([2, 2], (), 3, [1, 2, 1]),
            ([0, 0], (), 0, []), ([2] * 16, (), 0, [1, 2] * 16)):
        with api.handle(3, h) as st:
            n = len(values)
            params = (C.c_int * n)(*values)
            lengths = (L * n)(*([4] * n))
            ops = (C.c_ushort * n)(*(int(i in skipped) for i in range(n)))
            for option, arg in ((22, P(n)), (19, ops), (1, P(limit))):
                api.ok(attr(st, option, arg, 0), 3, st, 'Array statement attribute')
            api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            api.ok(api.param(st, 1, 1, 4, 4, 0, 0, params, 4, lengths), 3, st, sql)
            api.ok(api.execute(st), 3, st, sql)
            for value in expected:
                api.ok(api.fetch(st), 3, st, sql)
                buf, size = C.c_int(), L()
                api.ok(api.get(st, 1, 4, C.byref(buf), 4, C.byref(size)), 3, st, sql)
                require(size.value == 4 and buf.value == value, f'{values} expected={value} got={buf.value}')
            api.ok(api.fetch(st), 3, st, sql, (100,))
            note('Array verified', label, 'rows', tuple(values))
    for code in (153, 154):
        mask, size = C.c_uint(), S(-1)
        api.ok(api.info[mode](h, code, C.byref(mask), 4, C.byref(size)), 2, h, str(code))
        require(size.value == 4 and mask.value == 2, f'{label} SQLGetInfo({code}) got={mask.value}')
        note('Array verified', label, 'mode', code)
    with api.handle(3, h) as st:
        sql = 'SELECT CASE WHEN ? < 0 THEN abs(-9223372036854775808) ELSE 42 END'
        params = (C.c_int * 3)(1, -1, 3)
        lengths = (L * 3)(4, 4, 4)
        api.ok(attr(st, 22, P(3), 0), 3, st, sql)
        api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
        api.ok(api.param(st, 1, 1, 4, 4, 0, 0, params, 4, lengths), 3, st, sql)
        api.ok(api.execute(st), 3, st, sql, (-1,))
        params[1] = 2
        api.ok(api.execute(st), 3, st, sql)
        for _ in range(3):
            api.ok(api.fetch(st), 3, st, sql)
        api.ok(api.fetch(st), 3, st, sql, (100,))
        note('Array verified', label, 'retry', 'middle error')
    deferred_select(api, h, mode, label, note, dm, attr)
    for direction, expected in (('ASC', [0, 1]), ('DESC', [1, 0])):
        sql = f'SELECT coalesce(n,0) AS v FROM (SELECT NULL AS n UNION ALL SELECT 1) ORDER BY n {direction}'
        api.value(h, f'SELECT group_concat(v) FROM ({sql})',
                  ','.join(map(str, expected)).encode(), mode=mode)
        note('Limits verified', label, 'null', direction)
    api.value(h, 'SELECT 1' + ' ' * 17000 + '+2', b'3', mode=mode)
    note('Limits verified', label, 'statement', 'long')
    for kind, limit in (('tables', 64), ('columns', 2000)):
        for count in (limit, limit + 1):
            if kind == 'tables':
                sql = 'SELECT count(*) FROM ' + ','.join(f'JoinC AS t{i}' for i in range(count))
            else:
                sql = 'SELECT count(*) FROM (SELECT ' + ','.join(f'1 AS c{i}' for i in range(count)) + ')'
            with api.handle(3, h) as st:
                detail = f'{label} {count} {kind}'
                api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, detail,
                       (0,) if count == limit else (-1,))
                if count == limit:
                    api.ok(api.fetch(st), 3, st, detail)
            note('Limits verified', label, kind, count)
    # The acceptance package uses SQLite's default build limits.
    for code, expected in ((104, 1000000000), (105, 1000000000), (106, 64), (85, 1),
                           (97, 2000), (98, 2000), (99, 2000), (100, 2000), (101, 2000), (103, 'Y')):
        buf, size = C.c_uint64(0xaaaaaaaaaaaaaaaa), S(-1)
        if code == 103:
            raw = expected.encode('utf-16le' if mode == 'W' else 'ascii')
        else:
            raw = expected.to_bytes(4 if code in (104, 105) else 2, 'little')
        api.ok(api.info[mode](h, code, C.byref(buf), 8, C.byref(size)), 2, h, str(code))
        require(size.value == len(raw) and bytes(buf)[:len(raw)] == raw,
                f'{label} SQLGetInfo({code}) expected={expected} got={bytes(buf)!r} size={size.value}')
        note('Limits verified', label, 'info', code)
    for table in ('JoinA', 'JoinB', 'JoinC'):
        with api.handle(3, h) as st:
            sql = f'DROP TABLE temp.{table}'
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql)


def check_access_privileges(api, env, name, journal, mode, label, note, db):
    dm = manager()
    get_stmt = dm.SQLGetStmtAttr
    get_stmt.argtypes, get_stmt.restype = [P, C.c_int, P, C.c_int, P], S
    get_field = getattr(dm, "SQLGetDescField" + mode)
    get_field.argtypes, get_field.restype = [P, S, S, P, C.c_int, P], S
    privileges = getattr(manager(), 'SQLTablePrivileges' + mode)
    privileges.argtypes, privileges.restype = [P, P, S, P, S, P, S], S
    columns = getattr(manager(), "SQLColumnPrivileges" + mode)
    columns.argtypes, columns.restype = [P, P, S, P, S, P, S, P, S], S
    rights = ('DELETE', 'INSERT', 'REFERENCES', 'SELECT', 'UPDATE')
    scratch = db.with_suffix(".scratch.db")
    with closing(sqlite3.connect(scratch)) as seed:
        seed.execute("CREATE TABLE Recovery(id INTEGER)")
    path = str(scratch).replace("'", "''")
    for readonly in (True, False):
        with connection(api, env, name, journal, mode, catalog=True, readonly=readonly) as (h, _):
            for sql in ("CREATE TEMP TABLE Recovery(id INTEGER)", f"ATTACH '{path}' AS scratch",
                        "INSERT INTO temp.Recovery VALUES(1)"):
                with api.handle(3, h) as st:
                    api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            with api.handle(3, h) as st:
                sql = "INSERT INTO scratch.Recovery VALUES(1)"
                api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql, (-1,) if readonly else (0,))
            if readonly:
                with api.handle(3, h) as st:
                    sql = 'UPDATE main.Recovery SET v=v WHERE id=1'
                    api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql, (-1,))
            for state in ('initial', 'ON', 'OFF'):
                if state != 'initial':
                    with api.handle(3, h) as st:
                        sql = f'PRAGMA query_only={state}'
                        api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql)
                detail = f'{label} source readonly={readonly} query_only={state}'
                flag = 'Y' if readonly or state == 'ON' else 'N'
                for route in 'AW':
                    buf, size = C.create_string_buffer(8), S(-1)
                    api.ok(api.info[route](h, 25, buf, len(buf), C.byref(size)), 2, h, detail)
                    raw = flag.encode('utf-16le' if route == 'W' else 'ascii')
                    require(size.value == len(raw) and buf.raw[:len(raw)] == raw,
                            f'{detail} SQLGetInfo{route} expected={flag} got={buf.raw!r} size={size.value}')
                    note('Source mode verified', label, f'{readonly}-{state}', route)
                access = C.c_uint(-1)
                api.ok(api.getattr(h, 101, C.byref(access), C.sizeof(access), None), 2, h, detail)
                require(access.value == int(readonly), f'{detail} access mode={access.value}')
                note('Source mode verified', label, f'{readonly}-{state}', 'access')
                for alias in ('main', 'temp', 'scratch', '%'):
                    blocked = state == "ON" or (readonly and alias != "temp")
                    if alias != '%':
                        detail = f'{label} {state} readonly={readonly} {alias}'
                        with api.handle(3, h) as st:
                            sql = f'SELECT id AS source_id FROM {alias}.Recovery'
                            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, detail)
                            expected_attr = 0 if blocked else 2
                            value, length = L(-1), S()
                            api.ok(api.colattr[mode](st, 1, 10, None, 0, C.byref(length), C.byref(value)),
                                   3, st, detail)
                            require(value.value == expected_attr,
                                    f'{detail} SQLColAttribute={value.value} expected={expected_attr}')
                            note('Updatable verified', label, f'{state}-{readonly}-{alias}', 'attribute')
                            desc, field = P(), S(-1)
                            api.ok(get_stmt(st, 10012, C.byref(desc), C.sizeof(desc), None), 3, st, detail)
                            api.ok(get_field(desc, 1, 10, C.byref(field), C.sizeof(field), None), 4, desc, detail)
                            require(field.value == expected_attr,
                                    f'{detail} IRD={field.value} expected={expected_attr}')
                            note('Updatable verified', label, f'{state}-{readonly}-{alias}', 'descriptor')
                    expected = ('SELECT',) if blocked else rights
                    if state != 'initial' and alias != '%':
                        with api.handle(3, h) as st:
                            sql = f'UPDATE {alias}.Recovery SET id=id WHERE id=1'
                            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql,
                                   (-1,) if blocked else (0,))
                    with api.handle(3, h) as st:
                        detail = f'{label} {state} readonly={readonly} {alias} id'
                        rc = columns(st, textbuf(alias, mode), -3, textbuf('', mode), 0,
                                     textbuf('Recovery', mode), 8, textbuf('id', mode), 2)
                        api.ok(rc, 3, st, detail)
                        for right in expected:
                            if right == 'DELETE':
                                continue
                            api.ok(api.fetch(st), 3, st, detail)
                            buf, size = C.create_string_buffer(64), L()
                            api.ok(api.get(st, 7, 1, buf, len(buf), C.byref(size)), 3, st, detail)
                            require(buf.value == right.encode(), f'{detail} expected={right} got={buf.value}')
                        api.ok(api.fetch(st), 3, st, detail, (100,))
                        note('Column rights verified', label, f'access-{state}-{readonly}', alias)
                    for pattern in ('Recovery', 'Recov%'):
                        detail = f'{label} query_only={state} readonly={readonly} {alias} {pattern}'
                        with api.handle(3, h) as st:
                            rc = privileges(st, textbuf(alias, mode), -3, textbuf('', mode), 0,
                                            textbuf(pattern, mode), -3)
                            api.ok(rc, 3, st, detail)
                            for right in expected:
                                api.ok(api.fetch(st), 3, st, detail)
                                buf, size = C.create_string_buffer(64), L()
                                api.ok(api.get(st, 6, 1, buf, len(buf), C.byref(size)), 3, st, detail)
                                require(buf.value == right.encode('ascii'), f'{detail} expected={right} got={buf.value}')
                            api.ok(api.fetch(st), 3, st, detail, (100,))
                            if state == "initial":
                                note("Access privileges verified", label, f"{readonly}-{alias}", pattern)
                            else:
                                note("Query only verified", label, f"{state}-{readonly}-{alias}", pattern)


def scenario(folder, dll, journal, mode, phase, note, reader):
    label = f"{reader}-{journal}-{mode}-{phase}"
    db = folder / (label + '.db')
    with closing(sqlite3.connect(db)) as seed:
        seed.execute('CREATE TABLE Recovery(id INTEGER PRIMARY KEY, v INT, payload BLOB)')
        seed.execute("INSERT INTO Recovery VALUES(1,1,X'410042FF')")
        seed.commit()
    with source(db, dll) as name:
        def launch():
            run_writer(folder, db, name, label, journal, mode, phase, note)

        if reader == 'reopen':
            launch()
        api = RecoveryAPI(manager())
        with api.handle(1) as env:
            api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
            stream = reader == "stream"
            with connection(api, env, name, journal, mode, stream) as (h, _):
                check_access_privileges(api, env, name, journal, mode, label, note, db)
                check_join_info(api, h, mode, label, note)
                check_bound_shape(api, h, mode, note, label, stream)
                check_manual_conflicts(api, h, mode, note, label)
                with connection(api, env, name, journal, mode, catalog=True) as (peer, _):
                    check_manual_conflicts(api, h, mode, note, label, peer)
                    check_writer_retry(api, h, peer, mode, note, label)
                    check_commit_reader(api, h, peer, journal, mode, note, label)
                    check_reader_upgrade(api, peer, h, journal, mode, note, label)
                    check_cascade(api, peer, h, mode, note, label)
                    check_reference_actions(api, peer, h, mode, note, label)
                    check_fk_catalog(api, peer, h, mode, note, label)
                if not stream:
                    check_empty_shape(api, h, mode, note)
                query = 'SELECT sum(v) FROM Recovery'
                if reader == "idle" or stream:
                    check_catalog(api, h, mode, False, note, label)
                    with api.handle(3, h) as star:
                        sql = "SELECT * FROM Recovery WHERE id=1"
                        api.ok(api.prepare[mode](star, textbuf(sql, mode), -3), 3, star, "Prepare SELECT *")
                        check_star(api, star, mode, False, label, stream)
                        repeat_query(api, h, mode, query, launch, phase, note, label)
                        check_star(api, star, mode, phase != "pending", label, stream)
                        note("Star verified", label)
                elif reader == 'snapshot':
                    api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Hold WAL snapshot')
                    try:
                        api.value(h, query, b'1', mode=mode)
                        launch()
                        api.value(h, query, b'1', mode=mode)
                        check_catalog(api, h, mode, False, note, label)
                        note('Snapshot retained', label)
                    finally:
                        api.ok(api.endtran(2, h, 1), 2, h, 'Release snapshot')
                        api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Restore autocommit')
                check_catalog(api, h, mode, phase != "pending", note, label)
                api.value(h, query, b'5' if phase != "pending" else b'1', mode=mode)
                api.value(h, 'SELECT payload FROM Recovery WHERE id=1', b'A\0B\xff', ctype=-2, mode=mode)
                if phase != 'pending':
                    api.value(h, "SELECT id FROM Recovery INDEXED BY SavedStage WHERE stage='saved'",
                              b'2', mode=mode)
                with api.handle(3, h) as st:
                    api.exec(st, "INSERT INTO Recovery(id,v,payload) VALUES(3,4,X'00')", mode)
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)) as check:
        columns = [r[1] for r in check.execute('PRAGMA table_info(Recovery)')]
        indexes = [r[1] for r in check.execute('PRAGMA index_list(Recovery)')]
        require(columns == ['id', 'v', 'payload'] + ([] if phase == 'pending' else ['stage']),
                f'{label}: unexpected columns {columns}')
        require(indexes == ([] if phase == 'pending' else ['SavedStage']),
                f'{label}: unexpected indexes {indexes}')
        if phase != 'pending':
            stages = check.execute('SELECT stage FROM Recovery ORDER BY id').fetchall()
            require(stages == [('new',), ('saved',), ('new',)], f'{label}: {stages}')
        note('Schema verified', label, columns, indexes)
        rows = check.execute('SELECT id,v,length(payload) FROM Recovery ORDER BY id').fetchall()
        expected = [(1, 2, 4), (2, 3, SIZE)] if phase != "pending" else [(1, 1, 4)]
        require(rows == expected + [(3, 4, 1)], f'{label}: {rows}')
        if phase != 'pending':
            blob = check.execute('SELECT payload FROM Recovery WHERE id=2').fetchone()[0]
            require(blob == bytes(SIZE), f'{label}: committed BLOB changed')
        require(check.execute('PRAGMA integrity_check').fetchall() == [('ok',)], label)
    note('PASS recovery', label)


def direct_cancel(dll, note):
    """Exercise the Unicode driver without the manager filtering SQLFetch."""
    lib = C.WinDLL(str(dll)) if WIN else C.CDLL(str(dll))

    class UnicodeAPI:
        def __getattr__(self, name):
            if name.endswith('A'):
                name = name[:-1] + 'W'
            elif name in ('SQLSetConnectAttr', 'SQLGetConnectAttr'):
                name += 'W'
            return getattr(lib, name)

    api = RecoveryAPI(UnicodeAPI())
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        with api.handle(2, env) as h:
            text = textbuf('Database=:memory:;', 'W')
            api.ok(api.driverconnect['W'](h, None, text, -3, None, 0, None, 0), 2, h, 'Direct', (0, 1))
            try:
                for sql in ('CREATE TEMP TABLE JoinA(x INTEGER)', 'INSERT INTO JoinA VALUES(1),(2)'):
                    with api.handle(3, h) as st:
                        api.ok(api.direct['W'](st, textbuf(sql, 'W'), -3), 3, st, sql)
                deferred_select(api, h, 'W', 'direct', note, lib, lib.SQLSetStmtAttrW)
            finally:
                api.disconnect(h)


def deferred_select(api, h, mode, label, note, dm, attr):
    deferred_query(api, h, mode, label, note, dm, attr,
                   'SELECT x FROM JoinA WHERE x <= ? ORDER BY x',
                   'Deferred SELECT verified', (1, 1, 2, 1))
    deferred_query(api, h, mode, label, note, dm, attr,
                   '/* leading */ VaLuEs(?), (77)',
                   'VALUES verified', (1, 77, 2, 77, 1, 77))
    columns = dm.SQLNumResultCols
    columns.argtypes, columns.restype = [P, C.POINTER(S)], S
    for sql, width in (('VALUES(42)', 1), ('-- comment\nvalues /* pair */ (1,2),(3,4)', 2),
                       ('INSERT INTO JoinA(x) VALUES (?)', 0)):
        with api.handle(3, h) as st:
            api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            count = S(-1)
            api.ok(columns(st, C.byref(count)), 3, st, sql)
            require(count.value == width, f'{label} {sql} columns={count.value}')
            note('VALUES verified', label, 'width', width)
    check_cte(api, h, mode, label, note, dm, attr)
    check_returning(api, h, mode, label, note, dm, attr)


def check_returning(api, h, mode, label, note, dm, attr):
    columns, count = dm.SQLNumResultCols, dm.SQLRowCount
    columns.argtypes, columns.restype = [P, C.POINTER(S)], S
    count.argtypes, count.restype = [P, C.POINTER(L)], S
    with api.handle(3, h) as st:
        api.exec(st, 'CREATE TEMP TABLE RetRows(x INTEGER PRIMARY KEY)', mode)
    for case, sql, changed, rows, total, limit in (
            ('insert', 'INSERT INTO RetRows VALUES(1),(2) RETURNING x', 2, [1, 2], 3, 0),
            ('update', 'UPDATE RetRows SET x=x+10 ReTuRnInG x', 2, [11, 12], 23, 0),
            ('miss', 'DELETE FROM RetRows WHERE x=0 RETURNING x', 0, [], 23, 0),
            ('cte', 'WITH q AS (SELECT 11) DELETE FROM RetRows WHERE x IN q RETURNING x', 1, [11], 12, 0),
            ('array', 'INSERT INTO RetRows VALUES(?) RETURNING x', 3, [3, 4, 5], 24, 0),
            ('limit', 'REPLACE INTO RetRows VALUES(?) RETURNING x', 3, [6], 45, 1),
            ('delete', 'DELETE FROM RetRows RETURNING x', 7, [3, 4, 5, 6, 7, 8, 12], 0, 0)):
        with api.handle(3, h) as st:
            if limit:
                api.ok(attr(st, 1, P(limit), 0), 3, st, 'Limit RETURNING')
            api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            width, affected = S(-1), L(-1)
            api.ok(columns(st, C.byref(width)), 3, st, sql)
            require(width.value == 1, f'{label} {case} RETURNING columns={width.value}')
            note('Returning verified', label, case, 'width')
            if '?' in sql:
                params = (C.c_int * 3)(*(range(6, 9) if limit else range(3, 6)))
                lengths = (L * 3)(4, 4, 4)
                api.ok(attr(st, 22, P(3), 0), 3, st, sql)
                api.ok(api.param(st, 1, 1, 4, 4, 10, 0, params, 4, lengths), 3, st, sql)
            api.ok(api.execute(st), 3, st, sql)
            api.ok(count(st, C.byref(affected)), 3, st, sql)
            require(affected.value == changed, f'{label} {case} count={affected.value}')
            note('Returning verified', label, case, 'count')
            got = []
            for _ in rows:
                api.ok(api.fetch(st), 3, st, sql)
                value, size = C.c_int(), L()
                api.ok(api.get(st, 1, 4, C.byref(value), 4, C.byref(size)), 3, st, sql)
                require(size.value == 4, sql)
                got.append(value.value)
            api.ok(api.fetch(st), 3, st, sql, (100,))
            require((got if '?' in sql else sorted(got)) == rows, f'{case} rows={got}')
            note('Returning verified', label, case, 'rows')
        api.value(h, 'SELECT coalesce(sum(x),0) FROM RetRows', str(total).encode(), mode=mode)
        note('Returning verified', label, case, 'contents')
    sql = 'INSERT INTO RetRows VALUES(9) RETURNING x'
    close = dm.SQLCloseCursor
    close.argtypes, close.restype = [P], S
    with api.handle(3, h) as st:
        api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
        for attempt in range(2):
            with api.handle(3, h) as control:
                api.exec(control, 'SAVEPOINT ret_test', mode)
            api.ok(api.execute(st), 3, st, sql)
            api.ok(close(st), 3, st, 'Close without fetch')
            api.value(h, 'SELECT count(*) FROM RetRows WHERE x=9', b'1', mode=mode)
            note('Returning verified', label, attempt, 'close')
            for command in ('ROLLBACK TO ret_test', 'RELEASE ret_test'):
                with api.handle(3, h) as control:
                    api.exec(control, command, mode)
            api.value(h, 'SELECT count(*) FROM RetRows', b'0', mode=mode)
            note('Returning verified', label, attempt, 'rollback')
    check_partial_returning(api, h, mode, label, note, dm, attr)
    check_cancel_returning(api, h, mode, label, note, dm, attr)
    with api.handle(3, h) as st:
        api.exec(st, 'DROP TABLE RetRows', mode)


def check_cancel_returning(api, h, mode, label, note, dm, attr):
    request, put, cancel = dm.SQLParamData, dm.SQLPutData, dm.SQLCancel
    request.argtypes, put.argtypes, cancel.argtypes = [P, C.POINTER(P)], [P, P, L], [P]
    request.restype = put.restype = cancel.restype = S
    field = dm.SQLGetDiagFieldW
    field.argtypes, field.restype = [S, P, S, S, P, S, P], S
    sql = 'INSERT INTO RetRows VALUES(?) RETURNING x'
    for stage in ('before-token', 'after-token', 'after-put'):
        with api.handle(3, h) as st:
            params, lengths = (C.c_int * 4)(1, 2, 3, 4), (L * 4)(4, 4, -2, 4)
            processed, token, value = C.c_size_t(), P(), C.c_int(3)
            for option, arg in ((22, P(4)), (21, C.byref(processed)), (1, P(1))):
                api.ok(attr(st, option, arg, 0), 3, st, sql)
            api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            api.ok(api.param(st, 1, 1, 4, 4, 10, 0, params, 4, lengths), 3, st, sql)
            for retry in (False, True):
                with api.handle(3, h) as ctl:
                    api.exec(ctl, 'SAVEPOINT cancel_ret', mode)
                api.ok(api.execute(st), 3, st, sql, (99,))
                require(processed.value == 3, f'{stage} position={processed.value}')
                if retry or stage != 'before-token':
                    api.ok(request(st, C.byref(token)), 3, st, sql, (99,))
                    require(token.value == C.addressof(params), stage)
                if retry or stage == 'after-put':
                    api.ok(put(st, C.byref(value), 4), 3, st, sql)
                if not retry:
                    api.ok(cancel(st), 3, st, 'Cancel RETURNING')
                    if label == 'direct':
                        for code, expected in ((3, 2), (-1249, 0)):
                            result = L(-1)
                            api.ok(field(3, st, 0, code, C.byref(result), C.sizeof(result), None), 3, st, sql)
                            require(result.value == expected, f'{stage} diagnostic {code} got {result.value}')
                            note('Cancel DML verified', label, stage, code)
                        changed = L(-1)
                        api.ok(dm.SQLRowCount(st, C.byref(changed)), 3, st, sql)
                        require(changed.value == 2, f'{stage} completed={changed.value}')
                        note('Cancel DML verified', label, stage, 'completed')
                        api.ok(dm.SQLCloseCursor(st), 3, st, "Cancelled cursor closed", (-1,))
                        require(api.diagnostics(3, st)[0][0] == "24000", stage)
                        note("Cancel DML verified", label, stage, "closed")
                    api.ok(api.fetch(st), 3, st, 'No cancelled rows', (-1, 100))
                else:
                    api.ok(request(st, C.byref(token)), 3, st, sql)
                    changed = L(-1)
                    api.ok(dm.SQLRowCount(st, C.byref(changed)), 3, st, sql)
                    require(changed.value == 4 and processed.value == 4, f'{stage} retry={changed.value}')
                    api.ok(api.fetch(st), 3, st, sql)
                    api.ok(api.fetch(st), 3, st, sql, (100,))
                    api.ok(dm.SQLCloseCursor(st), 3, st, sql)
                    note('Cancel DML verified', label, stage, 'retry')
                api.value(h, 'SELECT group_concat(x) FROM (SELECT x FROM RetRows ORDER BY x)',
                          b'1,2,3,4' if retry else b'1,2', mode=mode)
                note('Cancel DML verified', label, stage, ('contents', retry))
                for command in ('ROLLBACK TO cancel_ret', 'RELEASE cancel_ret'):
                    with api.handle(3, h) as ctl:
                        api.exec(ctl, command, mode)
                api.value(h, 'SELECT count(*) FROM RetRows', b'0', mode=mode)
                note('Cancel DML verified', label, stage, ('rollback', retry))


def check_partial_returning(api, h, mode, label, note, dm, attr):
    field = dm.SQLGetDiagFieldW
    field.argtypes, field.restype = [S, P, S, S, P, S, P], S
    request, put = dm.SQLParamData, dm.SQLPutData
    request.argtypes, put.argtypes = [P, C.POINTER(P)], [P, P, L]
    request.restype = put.restype = S
    sql = 'INSERT INTO RetRows VALUES(?) RETURNING x'
    for kind in ('bound', 'deferred'):
        with api.handle(3, h) as st:
            params = (C.c_int * 5)(1, 8, 2, 1, 4)
            lengths = (L * 5)(4, 4, 4, -2 if kind == 'deferred' else 4, 4)
            ops = (C.c_ushort * 5)(0, 1, 0, 0, 0)
            statuses, processed = (C.c_ushort * 5)(), C.c_size_t()
            for option, arg in ((22, P(5)), (19, ops), (20, statuses), (21, C.byref(processed)), (1, P(1))):
                api.ok(attr(st, option, arg, 0), 3, st, sql)
            api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            api.ok(api.param(st, 1, 1, 4, 4, 10, 0, params, 4, lengths), 3, st, sql)
            for retry in (False, True):
                with api.handle(3, h) as ctl:
                    api.exec(ctl, 'SAVEPOINT partial_ret', mode)
                rc = api.execute(st)
                if kind == 'deferred':
                    token, value = P(), C.c_int(params[3])
                    require(rc == 99 and processed.value == 4, 'Deferred set 4')
                    api.ok(request(st, C.byref(token)), 3, st, sql, (99,))
                    require(token.value == C.addressof(params), 'Deferred token')
                    api.ok(put(st, C.byref(value), 4), 3, st, sql)
                    rc = request(st, C.byref(token))
                api.ok(rc, 3, st, sql, (0,) if retry else (-1,))
                if not retry:
                    diag = api.diagnostics(3, st)
                    require(diag and diag[0][0] == '23000', str(diag))
                    require(processed.value == 4 and statuses[:] == [0, 7, 0, 5, 7], str(statuses[:]))
                    note('Partial verified', label, kind, 'error')
                    if label == 'direct':
                        for rec, code, expected in ((1, -1248, 4), (0, 3, 2)):
                            result = L(-1)
                            api.ok(field(3, st, rec, code, C.byref(result), C.sizeof(result), None), 3, st, sql)
                            require(result.value == expected, f'{kind} diagnostic {code} got {result.value}')
                            note('Partial verified', label, kind, code)
                        api.ok(api.fetch(st), 3, st, 'Discard partial rows', (-1, 100))
                        api.ok(dm.SQLCloseCursor(st), 3, st, "Failed cursor closed", (-1,))
                        require(api.diagnostics(3, st)[0][0] == "24000", kind)
                        note("Cancel DML verified", label, kind, "closed")
                    params[3] = 3
                else:
                    require(processed.value == 5 and statuses[:] == [0, 7, 0, 0, 0], str(statuses[:]))
                    count = L(-1)
                    api.ok(dm.SQLRowCount(st, C.byref(count)), 3, st, sql)
                    require(count.value == 4, f'{kind} retry count={count.value}')
                    api.ok(api.fetch(st), 3, st, sql)
                    api.ok(api.fetch(st), 3, st, sql, (100,))
                    api.ok(dm.SQLCloseCursor(st), 3, st, sql)
                    note('Partial verified', label, kind, 'retry')
                api.value(h, 'SELECT group_concat(x) FROM (SELECT x FROM RetRows ORDER BY x)',
                          b'1,2,3,4' if retry else b'1,2', mode=mode)
                note('Partial verified', label, kind, ('contents', retry))
                for command in ('ROLLBACK TO partial_ret', 'RELEASE partial_ret'):
                    with api.handle(3, h) as ctl:
                        api.exec(ctl, command, mode)
                api.value(h, 'SELECT count(*) FROM RetRows', b'0', mode=mode)
                note('Partial verified', label, kind, ('rollback', retry))


def check_cte(api, h, mode, label, note, dm, attr):
    deferred_query(api, h, mode, label, note, dm, attr,
                   'WITH q(x) AS (VALUES(?)) SELECT x FROM q',
                   'CTE verified', (1, 2, 1))
    row_count = dm.SQLRowCount
    row_count.argtypes, row_count.restype = [P, C.POINTER(L)], S
    with api.handle(3, h) as st:
        api.exec(st, 'CREATE TEMP TABLE CteRows(x INTEGER PRIMARY KEY)', mode)
    for case, sql, expected, total in (
            ('insert', '/* test */ WiTh q(x) AS (VALUES(1),(2)) INSERT INTO CteRows SELECT x FROM q', 2, 3),
            ('update', 'WITH q AS (SELECT 10 AS n) UPDATE CteRows SET x=x+(SELECT n FROM q)', 2, 23),
            ('miss', 'WITH q(n) AS (VALUES(0)) DELETE FROM CteRows WHERE x IN q', 0, 23),
            ('delete', 'WITH RECURSIVE q(n) AS (VALUES(11)) DELETE FROM CteRows WHERE x IN q', 1, 12),
            ('replace', 'WITH q(n) AS (VALUES(12)) REPLACE INTO CteRows SELECT n FROM q', 1, 12)):
        with api.handle(3, h) as st:
            api.ok(api.direct[mode](st, textbuf(sql, mode), -3), 3, st, sql, (0,) if expected else (100,))
            count = L(-1)
            api.ok(row_count(st, C.byref(count)), 3, st, sql)
            require(count.value == expected, f'{label} {case} count={count.value} expected={expected}')
            note('CTE verified', label, case, 'count')
        api.value(h, 'SELECT sum(x) FROM CteRows', str(total).encode(), mode=mode)
        note('CTE verified', label, case, 'contents')
    sql = 'WITH q(x) AS (VALUES(?)) INSERT INTO CteRows SELECT x FROM q'
    with api.handle(3, h) as st:
        params, lengths = (C.c_int * 3)(3, 4, 5), (L * 3)(4, 4, 4)
        api.ok(attr(st, 22, P(3), 0), 3, st, sql)
        api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
        api.ok(api.param(st, 1, 1, 4, 4, 10, 0, params, 4, lengths), 3, st, sql)
        api.ok(api.execute(st), 3, st, sql)
        count = L(-1)
        api.ok(row_count(st, C.byref(count)), 3, st, sql)
        require(count.value == 3, f'{label} CTE array count={count.value}')
        note('CTE verified', label, 'array', 'count')
    api.value(h, 'SELECT sum(x) FROM CteRows', b'24', mode=mode)
    note('CTE verified', label, 'array', 'contents')
    with api.handle(3, h) as st:
        api.exec(st, 'DROP TABLE CteRows', mode)


def deferred_query(api, h, mode, label, note, dm, attr, sql, group, expected_rows):
    attr.argtypes, attr.restype = [P, C.c_int, P, C.c_int], S
    request, put, cancel = dm.SQLParamData, dm.SQLPutData, dm.SQLCancel
    request.argtypes, put.argtypes, cancel.argtypes = [P, C.POINTER(P)], [P, P, L], [P]
    request.restype = put.restype = cancel.restype = S
    for stage in ('before-token', 'after-token', 'after-put'):
        with api.handle(3, h) as st:
            params = (C.c_int * 4)(2, 0, 0, 1)
            lengths = (L * 4)(4, -2, -2, 4)
            ops = (C.c_ushort * 4)(0, 1, 0, 0)
            statuses = (C.c_ushort * 4)()
            processed, token, value = C.c_size_t(), P(), C.c_int(2)
            for option, arg in ((22, P(4)), (19, ops), (20, statuses), (21, C.byref(processed))):
                api.ok(attr(st, option, arg, 0), 3, st, 'Deferred array attribute')
            api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, sql)
            api.ok(api.param(st, 1, 1, 4, 4, 10, 0, params, 4, lengths), 3, st, sql)
            for retry in (False, True):
                api.ok(api.execute(st), 3, st, sql, (99,))
                require(processed.value == 3, f'{stage} deferred position {processed.value}')
                if retry or stage != 'before-token':
                    api.ok(request(st, C.byref(token)), 3, st, sql, (99,))
                    require(token.value == C.addressof(params) and processed.value == 3, stage)
                if retry or stage == 'after-put':
                    api.ok(put(st, C.byref(value), 4), 3, st, sql)
                if not retry:
                    api.ok(cancel(st), 3, st, 'Cancel SELECT array')
                    api.ok(api.fetch(st), 3, st, 'No partial result after cancel', (-1, 100))
                    note(group, label, stage, 'cancel')
                    params[0] = 1
                    continue
                api.ok(request(st, C.byref(token)), 3, st, sql)
                require(processed.value == 4 and statuses[:] == [0, 7, 0, 0], str(statuses[:]))
                note(group, label, stage, 'status')
                for expected in expected_rows:
                    api.ok(api.fetch(st), 3, st, sql)
                    buf, size = C.c_int(), L()
                    api.ok(api.get(st, 1, 4, C.byref(buf), 4, C.byref(size)), 3, st, sql)
                    require(size.value == 4 and buf.value == expected, f'{stage} got {buf.value}')
                api.ok(api.fetch(st), 3, st, sql, (100,))
                note(group, label, stage, 'retry')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        import winreg as reg
        parser.add_argument('--package', default=ROOT.name)
        package = parser.parse_args().package
        require(C.sizeof(P) == 8 and C.WinDLL('kernel32').GetACP() == 1251,
                'Use Windows x64 Python with ACP 1251')
        # Historical recovery suites used their own package prefixes.
        require(re.fullmatch(r'[a-z0-9][a-z0-9-]*-[0-9a-f]{7,40}', package),
                'Expected package directory such as cis-734905e')
        note('Windows build', sys.getwindowsversion().build, 'package', package)
        with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + chr(92) + DRIVER) as key:
            dll = Path(reg.QueryValueEx(key, 'Driver')[0])
        digest = sha256(dll.read_bytes()).hexdigest()
        note('DLL SHA256', digest)
        manifest = ROOT.parents[1] / 'packs' / package / 'SHA256SUMS'
        require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    else:
        parser.add_argument('--library', required=True, type=Path)
        dll = parser.parse_args().library.resolve(strict=True)
        require(all(c not in str(dll) + str(folder) for c in ';{}'), 'Use paths without ; or braces')
        note('unixODBC library SHA256', sha256(dll.read_bytes()).hexdigest())
    direct_cancel(dll, note)
    for journal in ('DELETE', 'WAL'):
        for mode in 'AW':
            for phase in ("pending", "committed", "mixed"):
                readers = ('reopen', 'idle', 'stream', 'snapshot') if journal == 'WAL' else ('reopen', 'idle', 'stream')
                for reader in readers:
                    scenario(folder, dll, journal, mode, phase, note, reader)


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        checks = {'Range verified': set(), 'Trigger verified': set(), 'Guard verified': set(),
                  'Conflict verified': set(), 'Manual verified': set(), 'Switch verified': set(),
                  'PeerSwitch verified': set(), 'PeerManual verified': set(), 'Busy verified': set(),
                  'Commit verified': set(), 'Upgrade verified': set(), 'Cascade verified': set(),
                  'Reference verified': set(), 'FK rules verified': set(), 'Repeated verified': set(),
                  'Cycle verified': set(), 'Cycle data verified': set(), 'Primary verified': set(),
                  'Key DDL verified': set(), 'Key text verified': set(), 'Identifier verified': set(), 'Index verified': set(),
                  "Pattern verified": set(), "Literal verified": set(),
                  "Catalog keys verified": set(), "Catalog listing verified": set(),
                  "Catalog enumeration verified": set(),
                  "Table types verified": set(),
                  "Table order verified": set(),
                  "Metadata order verified": set(),
                  "Access privileges verified": set(),
                  "Query only verified": set(),
                  "View rights verified": set(),
                  "Column rights verified": set(),
                  "Updatable verified": set(),
                  "Source mode verified": set(),
                  "Join info verified": set(),
                  "SQL features verified": set(),
                  "DDL verified": set(),
                  "Limits verified": set(),
                  "Case verified": set(),
                  "Expression verified": set(),
                  "DDL masks verified": set(),
                  "Info verified": set(),
                  "Array verified": set(),
                  "Deferred SELECT verified": set(),
                  "VALUES verified": set(),
                  "CTE verified": set(),
                  "Returning verified": set(),
                  "Partial verified": set(),
                  "Cancel DML verified": set(),
                  "Explicit FK verified": set(),
                  "Schema FK verified": set(), "Attached FK verified": set(),
                  "Column spelling verified": set(),
                  "Privileges verified": set(), "Spelling verified": set(),
                  'Catalog name verified': set(), 'Long key verified': set(), 'Width verified': set()}
        mismatches = set()
        recovered = set()
        def note(*args):
            if args[0] == 'MISMATCH DEFERRABILITY':
                mismatches.add(args[1:4])
            if args[0] in checks:
                checks[args[0]].add(args[1:4])
            print(*args, file=log)
            if args[0] == 'PASS recovery':
                recovered.add(args[1])
                print(f'{len(recovered)}/42', *args, flush=True)
            elif args[0].startswith(('PASS ', 'FAIL ', 'Suite ', 'DLL ', 'Windows ', 'unixODBC ',
                                     'FK DEFERRABILITY', 'Unique checks')):
                print(*args, flush=True)
        try:
            note('Suite CANCEL DML', Path(__file__).name, sha256(Path(__file__).read_bytes()).hexdigest())
            run(folder, note)
            require(len(recovered) == 42, f'Expected 42 recovery scenarios, got {len(recovered)}')
            for name, cases in checks.items():
                target = 168 if name in ("Commit verified", "Upgrade verified") else 336
                if name == "Cancel DML verified":
                    target = 659
                if name == "Partial verified":
                    target = 520
                if name == "Returning verified":
                    target = 1376
                if name == "CTE verified":
                    target = 903
                if name == "VALUES verified":
                    target = 516
                if name == "Deferred SELECT verified":
                    target = 387
                if name == "Array verified":
                    target = 378
                if name == "Info verified":
                    target = 546
                if name == "DDL masks verified":
                    target = 1092
                if name == "Expression verified":
                    target = 840
                if name == "Case verified":
                    target = 588
                if name == "Limits verified":
                    target = 714
                if name == "DDL verified":
                    target = 420
                if name == "SQL features verified":
                    target = 1176
                if name == "Join info verified":
                    target = 756
                if name == "Source mode verified":
                    target = 756
                if name == "Updatable verified":
                    target = 1512
                if name == "Column rights verified":
                    target = 2016
                if name == "View rights verified":
                    target = 672
                if name == "Query only verified":
                    target = 1344
                if name in ("Table types verified", "Table order verified", "Metadata order verified", "Access privileges verified"):
                    target = 672
                if name == "Catalog enumeration verified":
                    target = 504
                if name in ("Literal verified", "Catalog keys verified", "Catalog listing verified"):
                    target = 2016
                if name in ("Pattern verified", "Schema FK verified", "Attached FK verified", "Explicit FK verified"):
                    target = 1008
                if name == 'Catalog name verified':
                    target = 1344
                if name == 'FK rules verified':
                    target = 17010
                if name == 'Repeated verified':
                    target = 840
                if name == "Cycle verified":
                    target = 672
                if name == "Cycle data verified":
                    target = 168
                if name == "Primary verified":
                    target = 756
                if name == 'Key DDL verified':
                    target = 1176
                if name in ("Key text verified", "Identifier verified", "Index verified", "Privileges verified", "Spelling verified", "Column spelling verified"):
                    target = 672
                if name in ("Long key verified", "Width verified"):
                    target = 756
                require(len(cases) == target, f"{name}: {len(cases)} unique cases, expected {target}")
                note('Count', name, len(cases))
            note('Unique checks', sum(map(len, checks.values())), 'in', len(checks), 'groups')
            note('FK DEFERRABILITY mismatches', len(mismatches), 'of 17010')
            require(not mismatches, 'SQLForeignKeys DEFERRABILITY mismatch')
            note('PASS CANCEL DML 659')
        except (Exception, SystemExit) as error:
            if isinstance(error, SystemExit) and error.code == 0:
                raise
            traceback.print_exc(file=log)
            note('FAIL PROCESS RECOVERY')
            raise
        note('PASS PROCESS RECOVERY')
