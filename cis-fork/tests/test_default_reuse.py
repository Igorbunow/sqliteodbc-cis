"""Verify SQL_C_DEFAULT bindings after another connection replaces a table."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
import multiprocessing as mp
from pathlib import Path
import sqlite3
import struct
import sys
import traceback

from test_windows_default_ctype import (
    API, BIGMAX, BIGMIN, DEFAULT, DRIVER, L, NO_DATA, P, S, U, UL, num, require, text_value,
)

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
CAPACITY = 64
GUARD = 16
SENTINEL = 0xa5
# SQL column sizes for the driver declarations used below.
SIZES = {-5: 19, 12: 32, 4: 10, 8: 15, -2: 255, -6: 3, 5: 5, 91: 10, 92: 8, 93: 23}
# Two non-NULL rows, a NULL, then a final row in the next fetch.
CASES = (
    ('BIGINT', -5, 'q', BIGMIN, BIGMAX),
    ('VARCHAR(32)', 12, 'text', 'Ёж', ''),
    ('INTEGER', 4, 'i', -2147483648, 2147483647),
    ('DOUBLE', 8, 'd', -1.25, 2.5),
    ('BLOB', -2, 'blob', b'A\0B\xff', b''),
    ('TINYINT', -6, 'b', -128, 127),
    ('SMALLINT', 5, 'h', -32768, 32767),
    ('DATE', 91, 'date', '2000-02-29', '2026-12-20'),
    ('TIME', 92, 'time', '00:00:00', '23:59:59'),
    ('TIMESTAMP', 93, 'timestamp', '2000-02-29 00:00:00', '2026-12-20 23:59:59'),
    ('VARCHAR(32)', 12, 'text', 'A1', 'Код'),
    ('BIGINT', -5, 'q', 4294967297, -4294967297),
)


def representation(kind, value, wide):
    if value is None:
        return None
    if kind == 'text':
        return text_value(value, wide)
    if kind == 'blob':
        return value, len(value)
    if kind in ('date', 'time', 'timestamp'):
        fields = [int(piece) for piece in value.replace('-', ' ').replace(':', ' ').split()]
        if kind == 'timestamp':
            return struct.pack('<hHHHHHI', *fields, 0), 16
        return struct.pack('<HHH', *fields), 6
    return num(kind, value)


def replace_table(writer, case, rollback=False):
    declaration, _, _, first, second = case
    writer.execute('BEGIN')
    writer.execute('DROP TABLE IF EXISTS Changing')
    writer.execute(f'CREATE TABLE Changing (id INTEGER PRIMARY KEY, v {declaration})')
    writer.executemany('INSERT INTO Changing VALUES(?,?)', enumerate((first, second, None, first), 1))
    require(writer.execute('SELECT v FROM Changing ORDER BY id').fetchall() ==
            [(first,), (second,), (None,), (first,)], 'Writer values')
    writer.execute('ROLLBACK' if rollback else 'COMMIT')


@contextmanager
def connect(api, path, dll, version, nowchar, step, batch=0):
    driver = DRIVER if WIN else dll
    text = (f'DRIVER={{{driver}}};Database={path};NoCreat=1;OEMCP=0;'
            f'NoWCHAR={nowchar};StepAPI={step};MultiStatements={batch};Timeout=1500;')
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 'Set ODBC version')
        with api.handle(2, env) as dbc:
            api.ok(api.connect(dbc, None, api.inbuf(text), -3, None, 0, None, 0),
                   'SQLDriverConnect', (0, 1))
            try:
                yield dbc
            finally:
                api.ok(api.disconnect(dbc), 'Disconnect')


class Row(C.Structure):
    _fields_ = [('value', C.c_ubyte * CAPACITY), ('length', L), ('padding', C.c_ubyte * GUARD)]


class Binding:
    """Own all pointers until the statement closes. Bind only once per scenario."""
    def __init__(self, api, st, layout):
        self.layout = layout
        self.rows = 1 if layout == 'single' else 3
        self.fetched = UL()
        self.status = (U * self.rows)()
        self.data = (Row * self.rows)()
        self.lengths = (L * self.rows)()
        if self.rows > 1:
            api.ok(api.setattr(st, 27, P(self.rows), 0), 'Row array size')
            api.ok(api.setattr(st, 26, C.byref(self.fetched), 0), 'Rows fetched')
            api.ok(api.setattr(st, 25, self.status, 0), 'Row status')
        indicators = self.lengths
        if layout == 'row':
            api.ok(api.setattr(st, 5, P(C.sizeof(Row)), 0), 'Row bind type')
            indicators = C.cast(C.byref(self.data, Row.length.offset), C.POINTER(L))
        api.ok(api.bind(st, 1, DEFAULT, self.data, CAPACITY, indicators), 'Bind SQL_C_DEFAULT')

    def clear(self):
        C.memset(self.data, SENTINEL, C.sizeof(self.data))
        self.lengths[:] = [-99] * self.rows
        self.fetched.value = 99
        self.status[:] = [99] * self.rows

    def verify(self, expected, stride):
        if self.rows > 1:
            require(self.fetched.value == len(expected), f'Rows fetched {self.fetched.value}')
            require(list(self.status) == [0] * len(expected) + [3] * (self.rows - len(expected)),
                    f'Row status {list(self.status)}')
        raw = bytes(self.data)
        for i, item in enumerate(expected):
            if self.layout == 'row':
                value = bytes(self.data[i].value)
                size = self.data[i].length
                require(bytes(self.data[i].padding) == bytes([SENTINEL]) * GUARD, 'Row padding')
                require(value[stride:] == bytes([SENTINEL]) * (CAPACITY - stride), 'Row tail')
            else:
                value = raw[i*stride:(i+1)*stride]
                size = self.lengths[i]
            if item is None:
                require(size == -1, f'Row {i} expected NULL, got {size}')
            else:
                payload, indicator = item
                require(size == indicator and value.startswith(payload),
                        f'Row {i} length {size}, bytes {value[:16].hex()}, expected {item!r}')
        # A short final fetch must leave all unused rows unchanged.
        used = len(expected) * (C.sizeof(Row) if self.layout == 'row' else stride)
        require(raw[used:] == bytes([SENTINEL]) * (len(raw) - used), 'Unexpected data after rowset')
        require(all(n == -99 for n in self.lengths[len(expected):]), 'Unexpected indicator after rowset')


def check_case(api, st, binding, case, version, nowchar):
    declaration, code, kind, first, second = case
    values = [first, second, None, first]
    api.ok(api.execute(st), 'Execute prepared query')
    stride = CAPACITY if kind in ('text', 'blob') else representation(kind, first, False)[1]
    for start in range(0, len(values), binding.rows):
        binding.clear()
        rc = api.fetch(st) if binding.rows == 1 else api.fetchscroll(st, 1, 0)
        api.ok(rc, f'Fetch from row {start + 1}')
        # StepAPI may refresh metadata at the first fetch.
        actual = api.result_type(st, 1)[0]
        if code == 12:
            require(actual in (-9, 12), f'Text type {actual}')
            if api.direct or (version != 2 and api.mode == 'W') or nowchar:
                require(actual == (12 if nowchar else -9), f'Text type {actual} NoWCHAR {nowchar}')
        else:
            wanted = code - 82 if version == 2 and code in (91, 92, 93) else code
            require(actual == wanted, f'{declaration} type {actual}, expected {wanted}')
        expected = [representation(kind, v, actual == -9) for v in values[start:start+binding.rows]]
        binding.verify(expected, stride)
        if binding.rows == 1:
            require(api.result_type(st, 2)[0] == actual, 'Duplicate column type')
            api.read(st, 2, DEFAULT, expected[0])
    api.ok(api.fetch(st) if binding.rows == 1 else api.fetchscroll(st, 1, 0), 'End of cursor', (NO_DATA,))
    api.ok(api.close(st, 0), 'Close cursor without unbinding')
    return actual


def parameter(api, st):
    fields = S(-99), UL(), S(-99), S(-99)
    api.ok(api.describe_param(st, 1, *(C.byref(v) for v in fields)), 'Describe input')
    return tuple(v.value for v in fields)


def scenario(api, dbc, writer, version, nowchar, layout, note):
    replace_table(writer, CASES[0])
    with api.handle(3, dbc) as st, api.handle(3, dbc) as params:
        sql = 'SELECT v, v FROM Changing ORDER BY id'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare projection')
        binding = Binding(api, st, layout)
        marker = api.inbuf('SELECT v FROM Changing WHERE v=?')
        previous = None
        for i, case in enumerate((*CASES, CASES[-1])):
            note('Check', i, case[0], 'rollback' if i == len(CASES) else 'commit')
            if i == len(CASES):
                replace_table(writer, CASES[1], rollback=True)
            elif i:
                replace_table(writer, case)
            if previous is not None:
                old = parameter(api, params)
                require(old == previous, f'Parameter changed before prepare: {old} vs {previous}')
            api.ok(api.prepare(params, marker, -3), 'Reprepare parameter query')
            current = parameter(api, params)
            columns = api.result_type(params, 1)
            result = check_case(api, st, binding, case, version, nowchar)
            expected = (result, SIZES[case[1]], 3 if case[1] == 93 else 0, 1)
            require(current == expected, f'Parameter after prepare: {current} vs {expected}')
            require(columns[0] == result, f'Column before execute: {columns} vs {result}')
            previous = current
            note('Verified', i, case[0], current)


def expect_type(api, st, sql, code, column=True):
    api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare ' + sql)
    marker = parameter(api, st)
    require(marker[:2] == (code, SIZES[code]), f'Parameter {marker} for {sql}, expected {code}')
    if column:
        result = api.result_type(st, 1)
        require(result[0] == code, f'Result {result} for {sql}, expected {code}')


def snapshot(api, dll, folder, route, alias, note):
    path = folder / f'{route}-{alias}.db'
    path.touch()
    target = path if alias == 'main' else folder / f'{route}-attached.db'
    query = f'SELECT v FROM {alias}.Changing WHERE v=?'
    with closing(sqlite3.connect(target, isolation_level=None)) as writer:
        require(writer.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',), 'WAL mode')
        replace_table(writer, CASES[0])
        with connect(api, path, dll, 3, 1, 0) as dbc:
            if alias != 'main':
                with api.handle(3, dbc) as attach:
                    escaped = target.as_posix().replace("'", "''")
                    api.query(attach, f"ATTACH DATABASE '{escaped}' AS aux")
            with api.handle(3, dbc) as st:
                api.ok(api.set_db(dbc, 102, None, 0), 'Manual commit')
                try:
                    with api.handle(3, dbc) as cursor:
                        api.query(cursor, f'SELECT v FROM {alias}.Changing')
                        api.ok(api.fetch(cursor), 'Establish snapshot')
                    expect_type(api, st, query, -5)
                    replace_table(writer, CASES[1])
                    expect_type(api, st, query, -5)
                finally:
                    api.ok(api.end(2, dbc, 1), 'End snapshot with rollback')
                    api.ok(api.set_db(dbc, 102, P(1), 0), 'Restore autocommit')
                expect_type(api, st, query, 12)
                replace_table(writer, CASES[0], rollback=True)
                expect_type(api, st, query, 12)
        require(writer.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'WAL integrity')
    note('PASS WAL snapshot and rollback', route, alias)


def hold_lock(path, pipe):
    with pipe, closing(sqlite3.connect(path, isolation_level=None)) as blocker:
        try:
            blocker.execute('BEGIN EXCLUSIVE')
            pipe.send('locked')
            require(pipe.poll(30) and pipe.recv() == 'release', 'Lock owner timed out')
            blocker.execute('ROLLBACK')
            pipe.send('released')
        except Exception:
            pipe.send(traceback.format_exc())
            raise


@contextmanager
def exclusive(path):
    # POSIX record locks are process-wide. The blocker must be a separate client.
    ctx = mp.get_context('spawn')
    parent, child = ctx.Pipe()
    proc = ctx.Process(target=hold_lock, args=(path, child))
    proc.start()
    child.close()
    try:
        require(parent.poll(20), 'No lock owner response')
        status = parent.recv()
        require(status == 'locked', status)
        try:
            yield
        finally:
            parent.send('release')
            require(parent.poll(10), 'No rollback response')
            status = parent.recv()
            require(status == 'released', status)
    finally:
        parent.close()
        proc.join(35)
        require(proc.exitcode == 0, f'Lock owner exit {proc.exitcode}')


def lock_retry(api, dll, folder, route, note):
    path = folder / f'{route}-exclusive.db'
    query = 'SELECT v FROM Changing WHERE v=?'
    with closing(sqlite3.connect(path, isolation_level=None)) as writer:
        require(writer.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',), 'DELETE mode')
        replace_table(writer, CASES[0])
        with connect(api, path, dll, 3, 1, 0, batch=1) as dbc, api.handle(3, dbc) as st:
            expect_type(api, st, query, -5)
            with exclusive(path):
                constant = api.inbuf("SELECT 'from' AS [in] /* from Changing */")
                api.ok(api.prepare(st, constant, -3), 'Prepare constant under lock')
                api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare locked table', (-1,))
                state = C.create_string_buffer(6 * api.unit)
                native, length = C.c_int32(), S()
                message = C.create_string_buffer(512 * api.unit)
                api.ok(api.rec(3, st, 1, state, C.byref(native), message, 512, C.byref(length)),
                       'Lock diagnostic')
                code = bytes(state).decode(api.encoding).rstrip('\0')
                detail = bytes(message).decode(api.encoding, errors='replace').rstrip('\0')
                note('Lock diagnostic', route, code, native.value, detail)
                require(code == 'HY000' and native.value & 255 == 5, 'Expected SQLITE_BUSY')
            replace_table(writer, CASES[1])
            expect_type(api, st, query, 12)
            replace_table(writer, CASES[0])
            expect_type(api, st, 'UPDATE Changing SET v=?', -5, column=False)
            replace_table(writer, CASES[1])
            expect_type(api, st, 'UPDATE Changing SET v=?', 12, column=False)
            sql = "UPDATE Changing SET v='unexpected' RETURNING v"
            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare without execution')
            require(api.result_type(st, 1)[0] == 12, 'RETURNING type')
            require(writer.execute('SELECT v FROM Changing ORDER BY id').fetchall() ==
                    [('Ёж',), ('',), (None,), ('Ёж',)], 'Prepare changed data')
            batch = 'SELECT v FROM Changing WHERE v=?; SELECT CAST(? AS INTEGER)'
            replace_table(writer, CASES[0])
            expect_type(api, st, batch, -5)
            replace_table(writer, CASES[1])
            expect_type(api, st, batch, 12)
            writer.execute('ALTER TABLE Changing ADD COLUMN extra BIGINT')
            expect_type(api, st, 'SELECT extra FROM Changing WHERE extra=?', -5)
        require(writer.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'DELETE integrity')
    note('PASS exclusive lock, retry, DML and batch preparation', route)


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        package = parser.parse_args().package
        dll = verified_driver(package)
        note('Windows build', sys.getwindowsversion().build, 'package', package or ROOT.name)
        dm, direct = C.WinDLL('odbc32.dll'), C.WinDLL(str(dll))
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        dm, direct = C.CDLL('libodbc.so.2'), C.CDLL(str(dll))
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    path = folder / 'reuse.db'
    require(str(path).isascii() and not any(c in str(path) + str(dll) for c in ';{}'), 'Unsupported path')
    total = 0
    with closing(sqlite3.connect(path, isolation_level=None)) as writer:
        for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
            api = API(lib, mode, lib is direct)
            api.describe_param = lib.SQLDescribeParam
            api.describe_param.argtypes = [P, U, P, P, P, P]
            api.describe_param.restype = S
            api.set_db = getattr(lib, 'SQLSetConnectAttr' + mode)
            api.set_db.argtypes, api.set_db.restype = [P, C.c_int32, P, C.c_int32], S
            api.end = lib.SQLEndTran
            api.end.argtypes, api.end.restype = [S, P, S], S
            for alias in ('main', 'aux'):
                snapshot(api, dll, folder, route, alias, note)
            lock_retry(api, dll, folder, route, note)
            for version in (2, 3, 380):
                for nowchar in (0, 1):
                    for step in (0, 1):
                        with connect(api, path, dll, version, nowchar, step) as dbc:
                            layouts = ('single',) if version == 2 else ('single', 'column', 'row')
                            for layout in layouts:
                                label = (route, version, nowchar, step, layout)
                                note('Testing', *label)
                                scenario(api, dbc, writer, version, nowchar, layout, note)
                                note('PASS reuse', *label)
                                total += 1
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as reader:
        require(reader.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
        require(reader.execute('SELECT v FROM Changing ORDER BY id').fetchall() ==
                [(4294967297,), (-4294967297,), (None,), (4294967297,)], 'Final rollback')
    require(total == 84, f'Incomplete suite {total}')
    note('PASS DEFAULT REUSE', total, 'scenarios', total * (len(CASES)+1), 'executions')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] not in ('Check', 'Testing', 'Verified'):
                print(*args, flush=True)
        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL DEFAULT REUSE')
            sys.exit(1)
