"""Compare numeric column sizes, descriptor precision and parameter bindings."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_decimal_types import DecimalAPI
from test_windows_default_ctype import DEFAULT, DRIVER, I, L, P, S, require

WIN = sys.platform == 'win32'
ROOT = Path(__file__).resolve().parent
# Declaration, concise type, decimal size, descriptor precision, unsigned.
COLUMNS = (
    ('TINYINT', -6, 3, 3, 0), ('TINYINT UNSIGNED', -6, 3, 3, 1),
    ('SMALLINT', 5, 5, 5, 0), ('SMALLINT UNSIGNED', 5, 5, 5, 1),
    ('INTEGER', 4, 10, 10, 0), ('INTEGER UNSIGNED', 4, 10, 10, 1),
    ('BIGINT', -5, 19, 19, 0), ('BIGINT UNSIGNED', -5, 20, 20, 1),
    ('REAL', 8, 15, 53, 0), ('DOUBLE PRECISION', 8, 15, 53, 0),
    ('FLOAT(9)', 8, 15, 53, 0), ('DOUBLE(12,4)', 8, 15, 53, 0),
    ('INTEGER(3)', 4, 10, 10, 0), ('BOOLEAN', -7, 1, 0, 1),
    ('BIGINT(6)', -5, 19, 19, 0), ('SMALLINT(2)', 5, 5, 5, 0),
)
# SQL_REAL as an explicit target uses single precision. SQLite REAL is a double.
BOUND = ((-6, 3, 3), (5, 5, 5), (4, 10, 10), (-5, 19, 19), (-7, 1, 0),
         (7, 7, 24), (6, 15, 53), (8, 15, 53))


def ipd_fields(api, st, i):
    ipd = P()
    api.ok(api.stmtattr(st, 10013, C.byref(ipd), C.sizeof(ipd), None), 'Get IPD')
    fields = []
    for field, kind in ((2, S), (1005, S), (1006, S), (32, I), (8, S)):
        value = kind(-1)
        api.ok(api.field(ipd, i, field, C.byref(value), 0, None), f'IPD {i} field {field}')
        fields.append(value.value)
    return tuple(fields)


def inferred(api, dbc, version, big, note):
    names = [f'v{i}' for i in range(len(COLUMNS))]
    query = 'SELECT * FROM Measurements WHERE ' + ' AND '.join(f'{n}=?' for n in names)
    with api.handle(3, dbc) as st:
        api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare predicates')
        for i, (name, code, digits, precision, unsigned) in enumerate(COLUMNS, 1):
            if big and code == 4:
                code, digits, precision = -5, 19 + unsigned, 19 + unsigned
            col, marker = api.metadata(st, i), api.metadata(st, i, True)
            fields = ipd_fields(api, st, i) if version != 2 else None
            note('Parameter', name, col, marker, fields)
            require(col == marker == (code, digits, 0, 1), f'{name} result {col}, parameter {marker}')
            if fields:
                radix = 2 if code == 8 else 0 if code == -7 else 10
                require(fields == (code, precision, 0, radix, unsigned), f'{name} IPD {fields}')
                if code != -7:
                    ird = api.descriptor(st, i)
                    require(ird[:4] == fields[:4] and ird[-1] == unsigned, f'{name} IRD {ird}')
    with api.handle(3, dbc) as st:
        api.ok(api.columns(st, None, 0, None, 0, api.inbuf('Measurements'), -3, None, 0),
               'Column catalog')
        rows = api.rows(st, 12 if version == 2 else 18)
        require(len(rows) == len(COLUMNS), 'Catalog row count')
        for row, (name, code, digits, precision, unsigned) in zip(rows, COLUMNS):
            if big and code == 4:
                code, digits, precision = -5, 19 + unsigned, 19 + unsigned
            if code != -7:
                size = digits if version == 2 else precision
                radix = '2' if code == 8 and version != 2 else '10'
                require((row[4], row[6], row[9]) == (str(code), str(size), radix),
                        f'Catalog {name} {row[4:10]}')


def catalogs(api, dbc, version, decimal, note):
    size, radix = ('15', '10') if version == 2 else ('53', '2')
    expected = [(name, '8', size, '8', None, radix) for name in 'abcd']
    if decimal:
        expected[-1] = ('d', '2', '12', '14', '3', '10')
    with api.handle(3, dbc) as st:
        api.ok(api.columns(st, None, 0, None, 0, api.inbuf('FloatKey'), -3, None, 0), 'SQLColumns')
        columns = [(r[3], r[4], *r[6:10]) for r in api.rows(st, 12 if version == 2 else 18)]
        require(columns == expected, f'Float columns {columns}')
    with api.handle(3, dbc) as st:
        api.ok(api.special(st, 1, None, 0, None, 0, api.inbuf('FloatKey'), -3, 2, 1), 'SQLSpecialColumns')
        keys = [(r[1], r[2], *r[4:7]) for r in api.rows(st, 8)]
        require(keys == [r[:-1] for r in expected], f'Float key {keys}')
    width = 15 if version == 2 else 19
    with api.handle(3, dbc) as st:
        api.ok(api.typeinfo(st, 0), 'All types')
        full = [r for r in api.rows(st, width) if r[1] in ('6', '8')]
    types = [('float', '6', size), ('double', '8', size)]
    if not decimal:
        types.append(('numeric', '8', size))
    require(sorted(r[:3] for r in full) == sorted(types), f'Floating types {full}')
    if version != 2:
        require(all(r[17] == radix for r in full), f'Floating radix {full}')
    for code in (6, 8):
        with api.handle(3, dbc) as st:
            api.ok(api.typeinfo(st, code), 'Filtered types')
            rows = api.rows(st, width)
            require(rows == [r for r in full if r[1] == str(code)], f'Filter {code} {rows}')
    note('Catalog', version, decimal, columns, keys, [r[:3] for r in full])


def computed_integers(api, dbc, version, big, note):
    # The first and last rows fit in 32 bits. Interior rows determine
    # the required width, independently for each result column.
    narrow = (-5, 19) if big else (4, 10)
    wide = (-5, 19)
    low, high = -(2**31), 2**31 - 1
    rows = [(1, 1, 1), (low, low - 1, -(2**63)), (high, high + 1, 2**63 - 1), (2, 2, 2)]
    with api.handle(3, dbc) as st:
        sql = ('SELECT small + 0, wide + 0, CAST(extreme AS BIGINT), small, declared '
               'FROM Widths WHERE id<=? ORDER BY id')
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare computed integers')
        limit, n = I(1), L(4)
        api.ok(api.bindparam(st, 1, 1, 4, 4, 10, 0, C.byref(limit), 4, C.byref(n)), 'Bind limit')
        for count in (1, 4, 1, 2, 4):
            limit.value = count
            api.ok(api.execute(st), 'Execute computed integers')
            computed = wide if count > 1 else narrow
            expected = [narrow, computed, computed, narrow, narrow]
            actual = [api.metadata(st, i)[:2] for i in range(1, 6)]
            require(actual == expected, f'Computed widths {count}: {actual} vs {expected}')
            if version != 2:
                for i, (code, digits) in enumerate(expected, 1):
                    fields = api.descriptor(st, i)
                    require(fields[:4] == (code, digits, 0, 10) and fields[-1] == 0,
                            f'Computed IRD {i} {fields}')
            for row in rows[:count]:
                api.ok(api.fetch(st), 'Fetch computed integers')
                for i, value in enumerate(row, 1):
                    kind = C.c_int64 if expected[i-1] == wide else I
                    api.read(st, i, DEFAULT, (bytes(kind(value)), C.sizeof(kind)))
            require(api.fetch(st) == 100, 'Extra computed row')
            api.ok(api.close(st, 0), 'Close computed results')
    with api.handle(3, dbc) as st:
        # A parameter also forces a buffered result with StepAPI enabled.
        api.ok(api.prepare(st, api.inbuf('SELECT ? + 0'), -3), 'Prepare wide scalar')
        value, n = C.c_int64(5000000000), L(8)
        api.ok(api.bindparam(st, 1, 1, -25, -5, 19, 0, C.byref(value), 8, C.byref(n)), 'Bind BIGINT')
        api.ok(api.execute(st), 'Execute wide scalar')
        require(api.metadata(st, 1)[:2] == wide, 'Wide scalar type')
        api.ok(api.fetch(st), 'Fetch wide scalar')
        dest, length = I(), L()
        api.ok(api.getdata(st, 1, 4, C.byref(dest), 4, C.byref(length)), 'Explicit SQL_C_LONG', (-1,))
        state = C.create_string_buffer(6 * api.unit)
        api.ok(api.rec(3, st, 1, state, C.byref(I()), C.create_string_buffer(1024), 512, C.byref(S())),
               'Read overflow diagnostic')
        require(state.raw.decode(api.encoding).rstrip('\0') == '22003', 'Explicit narrow conversion')
    if version != 2:
        # A wider value in the last parameter set must also change the
        # default output stride for the earlier, already buffered rows.
        with api.handle(3, dbc) as st:
            api.ok(api.prepare(st, api.inbuf('SELECT ? + 0'), -3), 'Prepare array')
            inputs = (C.c_int64 * 3)(1, high, high + 1)
            lengths, written = (L * 3)(8, 8, 8), (L * 3)()
            outputs = (C.c_int64 * 4)(0, 0, 0, 123)
            api.ok(api.setattr(st, 22, P(3), 0), 'Parameter sets')
            api.ok(api.setattr(st, 27, P(3), 0), 'Row array size')
            api.ok(api.bindparam(st, 1, 1, -25, -5, 19, 0, inputs, 8, lengths), 'Bind array')
            api.ok(api.bind(st, 1, DEFAULT, outputs, 8, written), 'Bind computed results')
            api.ok(api.execute(st), 'Execute array')
            require(api.metadata(st, 1)[:2] == wide, 'Final parameter set width')
            api.ok(api.fetch(st), 'Fetch computed array')
            require(outputs[:] == [*inputs, 123] and written[:] == [8] * 3,
                    f'Computed array {outputs[:]} lengths {written[:]}')
    note('PASS computed integers', version, big)


def stream_expressions(api, dbc, version, big, path, note):
    integer, real, text = (-5, 19), (8, 15), (12, 255)
    narrow = integer if big else (4, 10)
    cases = [
        ('SELECT COUNT(*) FILTER (WHERE id>1) AS "x,y", AVG(id), TOTAL(id), '
         'COUNT(DISTINCT small) FROM Widths', [integer, real, real, integer], [(3, 2.5, 10., 4)]),
        ('WITH c AS (SELECT * FROM Widths) SELECT ((CAST(extreme AS BIGINT))) v, '
         'cast(id as double precision) /* , FROM */, row_number() OVER (ORDER BY id), '
         "length('a,b') FROM c ORDER BY id", [integer, real, integer, integer],
         [(v, float(i), i, 3) for i, v in enumerate((1, -(2**63), 2**63-1, 2), 1)]),
        ('SELECT AVG(id), COUNT(*), SUM(id) FROM Widths WHERE 0', [real, integer, text],
         [(None, 0, None)]),
        ('SELECT CAST(5000000000 AS SMALLINT), CAST(2.5 AS FLOAT), rank() OVER w, '
         'percent_rank() OVER w, round(1.25,1) FROM Widths WHERE id=1 WINDOW w AS (ORDER BY id)',
         [integer, real, integer, real, real], [(5000000000, 2.5, 1, 0., 1.3)]),
        ('SELECT DISTINCT CAST(id AS INT), CAST(small AS REAL), small FROM Widths WHERE 0',
         [integer, real, narrow], []),
        ("SELECT wide+0 AS \"COUNT(*)\", CASE WHEN id=2 THEN 3 ELSE 'z' END, "
         'CAST(id AS NUMERIC), CAST(id AS INTEGER) ISNULL, COUNT(*)+0 FROM Widths WHERE id=2',
         [text] * 5, [('-2147483649', '3', '2', '0', '1')]),
        ("SELECT CAST(1 AS INTEGER) UNION ALL SELECT 'abc'", [text], [('1',), ('abc',)]),
        ('SELECT w.*, CAST(id AS INT) FROM Widths w WHERE 0',
         [narrow, narrow, integer, integer, narrow, text], []),
    ]
    for sql, expected, rows in cases:
        with api.handle(3, dbc) as st:
            def check(stage):
                actual = [api.metadata(st, i+1)[:2] for i in range(len(expected))]
                require(actual == expected, f'{stage} {sql}: {actual} vs {expected}')

            api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare stream')
            check('prepared')
            for _ in range(2):
                api.ok(api.execute(st), 'Execute stream')
                check('executed')
                if version != 2:
                    for i, kind in enumerate(expected, 1):
                        if kind in (integer, real):
                            fields = api.descriptor(st, i)
                            require(fields[:2] == (kind[0], 19 if kind == integer else 53),
                                    f'Stream IRD {i} {fields}')
                for index, row in enumerate(rows):
                    api.ok(api.fetch(st), 'Fetch stream')
                    if not index:
                        check('first row')
                    for i, value in enumerate(row, 1):
                        if value is None:
                            data = None
                        elif isinstance(value, str):
                            data = (value.encode() + b'\0', len(value))
                        else:
                            kind = C.c_double if isinstance(value, float) else C.c_int64
                            data = (bytes(kind(value)), 8)
                        api.read(st, i, DEFAULT, data)
                require(api.fetch(st) == 100, 'Unexpected stream row')
                api.ok(api.close(st, 0), 'Close stream')
    # Force SQLite to recompile on first fetch. Keep the pre-bound 64-bit
    # width even for the initial small value, and preserve the text fallback.
    with closing(sqlite3.connect(path, isolation_level=None)) as writer, api.handle(3, dbc) as st:
        sql = 'SELECT CAST(extreme AS INT), id+0 FROM Widths ORDER BY id'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare before schema change')
        dest, length = (C.c_int64 * 2)(-1, 123), L()
        api.ok(api.bind(st, 1, DEFAULT, dest, 8, C.byref(length)), 'Bind before schema change')
        api.ok(api.execute(st), 'Open before schema change')
        writer.execute('CREATE INDEX StreamIndex ON Widths(small)')
        for i, value in enumerate((1, -(2**63), 2**63-1, 2), 1):
            api.ok(api.fetch(st), 'Fetch after schema change')
            require(dest[:] == [value, 123] and length.value == 8, f'Stream binding {dest[:]}')
            require(api.metadata(st, 2)[:2] == text, 'Fallback changed after reprepare')
            api.read(st, 2, DEFAULT, (str(i).encode() + b'\0', 1))
        require(api.fetch(st) == 100, 'Extra row after schema change')
        writer.execute('DROP INDEX StreamIndex')
    with api.handle(3, dbc) as st:
        # Opening a stream must not evaluate even a constant expression.
        sql = 'SELECT CAST(abs(-9223372036854775808) AS INTEGER) FROM Widths'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare deferred overflow')
        api.ok(api.execute(st), 'Open deferred overflow')
        api.ok(api.fetch(st), 'Deferred overflow at first fetch', (-1,))
    note('PASS stream expressions', version, big)


def bound(api, dbc, version, note):
    with api.handle(3, dbc) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT ?'), -3), 'Prepare binding')
        value, length = I(1), L(4)
        for code, digits, precision in BOUND:
            for size in (0, 77):
                api.ok(api.bindparam(st, 1, 1, 4, code, size, 0, C.byref(value), 4, C.byref(length)),
                       f'Bind target {code} with column size {size}')
                marker = api.metadata(st, 1, True)
                fields = ipd_fields(api, st, 1) if version != 2 else None
                note('Bound', code, size, marker, fields)
                require(marker[:3] == (code, digits, 0), f'Bound target {code}, {size}: {marker}')
                if fields:
                    radix = 2 if code in (6, 7, 8) else 0 if code == -7 else 10
                    require(fields == (code, precision, 0, radix, int(code == -7)), f'IPD {fields}')
                api.ok(api.execute(st), 'Execute bound value')
                api.ok(api.fetch(st), 'Read bound value')
                api.read(st, 1, 4, (bytes(value), 4))
                api.ok(api.close(st, 0), 'Close bound cursor')


def rounding(api, dbc):
    # One binary64 step above 1.0. Only a single-precision target should round to 1.
    with api.handle(3, dbc) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT ?=1.0'), -3), 'Prepare rounding check')
        number, length = C.c_double(1.0000000000000002), L(8)
        for target in (7, 6, 8):
            api.ok(api.bindparam(st, 1, 1, 8, target, 0, 0, C.byref(number), 8, C.byref(length)),
                   'Bind mantissa boundary')
            api.ok(api.execute(st), 'Execute rounding check')
            api.ok(api.fetch(st), 'Fetch rounding check')
            api.read(st, 1, 4, (bytes(I(int(target == 7))), 4))
            api.ok(api.close(st, 0), 'Close rounding check')


def overrides(api, dbc, version, note):
    with api.handle(3, dbc) as st:
        query = api.inbuf('SELECT v7 FROM Measurements WHERE v7=?')
        api.ok(api.prepare(st, query, -3), 'Prepare unsigned column')
        require(api.metadata(st, 1, True) == (-5, 20, 0, 1), 'Initial unsigned inference')
        value, length = C.c_double(1.25), L(8)
        api.ok(api.bindparam(st, 1, 1, 8, 8, 0, 0, C.byref(value), 8, C.byref(length)), 'Bind DOUBLE')
        api.ok(api.prepare(st, query, -3), 'Reprepare with explicit binding')
        require(api.metadata(st, 1, True)[:3] == (8, 15, 0), 'Reprepare lost explicit binding')
        if version != 2:
            require(ipd_fields(api, st, 1) == (8, 53, 0, 2, 0), 'Stale unsigned IPD flag')
        api.ok(api.close(st, 3), 'Reset parameter binding')
        require(api.metadata(st, 1, True) == (-5, 20, 0, 1), 'Reset lost unsigned inference')
        if version != 2:
            require(ipd_fields(api, st, 1) == (-5, 20, 0, 10, 1), 'Reset lost IPD unsigned flag')
    with api.handle(3, dbc) as st:
        sql = ('SELECT CAST(? AS DOUBLE PRECISION), round(?,1), CAST(? AS DECIMAL(12,3)), '
               'CAST(? AS NUMERIC(38,18)), CAST(? AS VARCHAR(17))')
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare casts and function markers')
        actual = [api.metadata(st, i, True)[:3] for i in range(1, 6)]
        require(actual == [(8, 15, 0), (8, 15, 0), (3, 12, 3), (2, 38, 18), (12, 17, 0)],
                f'Expression targets {actual}')
    with api.handle(3, dbc) as st:
        sql = 'SELECT ?=coalesce(v0,v1), ?=coalesce(v1,v1) FROM Measurements'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare mixed signedness')
        mixed, same = (api.metadata(st, i, True) for i in (1, 2))
        require(mixed[0] == -1 and same[:3] == (-6, 3, 0), f'Signedness {mixed} {same}')
        if version != 2:
            require(ipd_fields(api, st, 2)[-1] == 1, 'Lost common unsigned type')
    note('PASS override, reset and casts')


def descriptor_edits(api, dbc, lib, big, note):
    def descriptor(st, kind):
        d = P()
        api.ok(api.stmtattr(st, kind, C.byref(d), C.sizeof(d), None), 'Read descriptor handle')
        return d

    copy = lib.SQLCopyDesc
    copy.argtypes, copy.restype = [P, P], S
    record = lib.SQLSetDescRec
    record.argtypes, record.restype = [P, S, S, S, L, S, S, P, P, P], S
    field = getattr(lib, 'SQLSetDescField' + api.mode)
    field.argtypes, field.restype = [P, S, S, P, I], S
    with api.handle(3, dbc) as src, api.handle(3, dbc) as dst:
        api.ok(api.prepare(src, api.inbuf('SELECT v7,v8,v5 FROM Measurements'), -3), 'Prepare source')
        api.ok(api.prepare(dst, api.inbuf('SELECT ?,?,?'), -3), 'Prepare destination')
        ipd = descriptor(dst, 10013)
        api.ok(copy(descriptor(src, 10012), ipd), 'Copy IRD to IPD')
        expected = [(-5, 20, 20, 1), (8, 15, 53, 0), (-5, 20, 20, 1) if big else (4, 10, 10, 1)]
        for i, (code, digits, precision, unsigned) in enumerate(expected, 1):
            parameter = api.metadata(dst, i, True)
            fields = ipd_fields(api, dst, i)
            note('Copy', i, parameter, fields)
            require(parameter[:3] == (code, digits, 0), f'Copied parameter {i} {parameter}')
            require(fields == (code, precision, 0, 2 if code == 8 else 10, unsigned),
                    f'Copied IPD {i} {fields}')
        api.ok(record(ipd, 1, 8, 0, 0, 53, 0, None, None, None), 'Write DOUBLE descriptor')
        require(api.metadata(dst, 1, True)[:3] == (8, 15, 0), 'Record size from bit count')
        require(ipd_fields(api, dst, 1) == (8, 53, 0, 2, 0), 'Signed DOUBLE descriptor')
        api.ok(field(ipd, 3, 2, P(7), 0), 'Change unsigned IPD to REAL')
        api.ok(field(ipd, 3, 1005, P(24), 0), 'Set REAL binary precision')
        require(api.metadata(dst, 3, True)[:3] == (7, 7, 0), 'Field size from bit count')
        require(ipd_fields(api, dst, 3) == (7, 24, 0, 2, 0), 'Signed REAL descriptor')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        dll = verified_driver(parser.parse_args().package)
        dm, direct = C.WinDLL('odbc32.dll'), C.WinDLL(str(dll))
        note('Windows build', sys.getwindowsversion().build)
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        dm, direct = C.CDLL('libodbc.so.2'), C.CDLL(str(dll))
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    driver = DRIVER if WIN else dll
    path = folder / 'numeric.db'
    require(str(path).isascii() and not any(c in str(path) + str(dll) for c in ';{}'), 'Unsupported path')
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        columns = ','.join(f'v{i} {item[0]}' for i, item in enumerate(COLUMNS))
        db.execute(f'CREATE TABLE Measurements({columns})')
        db.execute('CREATE TABLE Widths(id INTEGER PRIMARY KEY, small INTEGER, wide BIGINT, '
                   'extreme BIGINT, declared INTEGER)')
        db.executemany('INSERT INTO Widths VALUES(?,?,?,?,?)', [
            (1, 1, 1, 1, 1), (2, -(2**31), -(2**31)-1, -(2**63), 5000000000),
            (3, 2**31-1, 2**31, 2**63-1, 3), (4, 2, 2, 2, 4)])
        db.execute('CREATE TABLE FloatKey(a REAL,b DOUBLE PRECISION,c FLOAT(9),d NUMERIC(12,3),'
                   'PRIMARY KEY(a,b,c,d)) WITHOUT ROWID')
    total = catalog_count = stream_count = 0
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = DecimalAPI(lib, mode, lib is direct)
        for version in (2, 3, 380):
            for big in (0, 1):
                for step in (0, 1):
                    note('Testing', route, version, big, step)
                    conn = (f'DRIVER={{{driver}}};Database={path};NoCreat=1;NoWCHAR=1;'
                            f'BigInt={big};StepAPI={step};')
                    with api.opened(conn, version) as dbc:
                        inferred(api, dbc, version, big, note)
                        computed_integers(api, dbc, version, big, note)
                        if step:
                            stream_expressions(api, dbc, version, big, path, note)
                            stream_count += 1
                        catalogs(api, dbc, version, False, note)
                        catalog_count += 1
                        bound(api, dbc, version, note)
                        rounding(api, dbc)
                        overrides(api, dbc, version, note)
                        if version != 2:
                            descriptor_edits(api, dbc, lib, big, note)
                    with api.opened(conn + 'DecimalTypes=1;', version) as dbc:
                        catalogs(api, dbc, version, True, note)
                        catalog_count += 1
                    total += 1
        note('PASS route', route, total)
    require(total == 36 and catalog_count == 72 and stream_count == 18, 'Incomplete matrix')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
        require(db.execute('SELECT count(*) FROM Measurements').fetchone() == (0,), 'Unexpected writes')
    note('PASS FLOATING CATALOGS', catalog_count)
    note('PASS COMPUTED INTEGERS', total)
    note('PASS STREAM EXPRESSIONS', stream_count)
    note('PASS NUMERIC METADATA', total)


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] not in ('Parameter', 'Bound', 'Testing', 'Copy', 'Catalog', 'PASS computed integers',
                               'PASS override, reset and casts', 'PASS stream expressions'):
                print(*args, flush=True)
        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL NUMERIC METADATA')
            sys.exit(1)
