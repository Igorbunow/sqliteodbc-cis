"""Verify numeric bindings, rollback and retry in private SQLite files through ODBC."""
import argparse
from contextlib import closing
import ctypes as C
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from test_cursor_values import CursorAPI, DRIVER, I, L, P, S, require

WIN = sys.platform == 'win32'
CHAR, WCHAR, SBIGINT, UBIGINT, DOUBLE = 1, -8, -25, -27, 8
BIGINT, INTEGER, DECIMAL, VARCHAR = -5, 4, 3, 12
LIMIT = 1 << 63
EXACT = 9007199254740993

# The eighth parameter reproduces the observed Capture binding. The other
# columns and link table are synthetic and require no CAD installation.
SCHEMA = """
CREATE TABLE EdgeTypes(PartNumber TEXT PRIMARY KEY, PartType TEXT, SchematicPart TEXT,
    PCBFootprint TEXT, PartValue TEXT, Description TEXT, Integer32 INTEGER, Integer64 BIGINT);
CREATE TABLE TMPPRTS(PartNumber TEXT PRIMARY KEY REFERENCES EdgeTypes(PartNumber)
    DEFERRABLE INITIALLY DEFERRED);
INSERT INTO EdgeTypes(PartNumber,Integer64) VALUES ('original',9007199254740993);
CREATE TABLE Numbers(n BIGINT, d DECIMAL(9,2));
"""
FIELDS = ('TMP-1', 'Discrete', 'R', 'R0603', '33k', 'Sample')
GROUPS = ('2 147 483 648', '2\u00a0147\u00a0483\u00a0648', '2\u202f147\u202f483\u202f648')


def bind(api, st, args):
    """Keep the parameter buffers and SQLLEN indicators alive through execution."""
    live = []
    for i, (ctype, target, value) in enumerate(args, 1):
        if ctype in (CHAR, WCHAR):
            raw = (value or '').encode('utf-8' if ctype == CHAR else 'utf-16-le')
            buf = C.create_string_buffer(raw, len(raw) + (1 if ctype == CHAR else 2))
            size = len(raw)
        else:
            buf = {SBIGINT: C.c_int64, UBIGINT: C.c_uint64, DOUBLE: C.c_double, INTEGER: I}[ctype](value or 0)
            size = C.sizeof(buf)
        length = L(-1 if value is None else size)
        precision, scale = {BIGINT: (19, 0), INTEGER: (10, 0), DECIMAL: (9, 2), VARCHAR: (32, 0)}[target]
        api.ok(api.bindparam(st, i, 1, ctype, target, precision, scale, C.byref(buf),
                             C.sizeof(buf), C.byref(length)), f'Bind parameter {i}')
        live.append((buf, length))
    return live


class NumericAPI(CursorAPI):
    def __init__(self, lib, mode, direct):
        super().__init__(lib, mode, direct)
        self.location_errors = 0
        self.locations = [('W', self.diag)] if mode == 'W' else [
            ('ANSI', self.diag), ('W control', CursorAPI(lib, 'W', False).diag)
        ]

    def diagnostic(self, st, parameter):
        # SQL_DIAG_ROW_NUMBER is SQLLEN, SQL_DIAG_COLUMN_NUMBER is SQLINTEGER.
        state, native = C.create_string_buffer(6*self.unit), I()
        self.ok(self.rec(3, st, 1, state, C.byref(native), C.create_string_buffer(2048), 1024, C.byref(S())),
                'Read diagnostic')
        # Both sizes still have full, aligned backing storage. Poisoning the high
        # bytes catches a partial write which a zero-initialized integer hides.
        for route, field_fn in self.locations:
            for field, expected in ((-1248, L(1)), (-1247, I(parameter))):
                width = C.sizeof(expected)
                for cap in (0, width):
                    buf = (C.c_uint64 * 2)()
                    C.memset(buf, 0xa5, C.sizeof(buf))
                    rc = field_fn(3, st, 1, field, buf, cap, None)
                    raw = bytes(buf)
                    require(raw[width:] == b'\xa5'*(len(raw)-width), 'Diagnostic guard overwritten')
                    if rc or raw[:width] != bytes(expected):
                        # Finish checking storage. The final status must still fail.
                        self.location_errors += 1
                        print('LOCATION mismatch', route, field, 'capacity', cap, 'rc', rc,
                              'expected', bytes(expected).hex(), 'got', raw[:width].hex(), flush=True)
        return state.raw.decode(self.encoding).rstrip('\0'), native.value


def insert(api, db, sql, args, expected=None):
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare insert')
        live = bind(api, st, args)
        rc = api.execute(st)
        if rc:
            info = api.diagnostic(st, len(live))
            print('Input', ascii(args[-1]), 'rc/state/native', rc, *info, 'expected location', 1, len(live), flush=True)
            require(rc == -1 and expected and info == (expected, -1),
                    f'Expected {expected} at (1, {len(live)}), got {info}')
        else:
            require(not expected, f'Accepted {args[-1]!r}, expected {expected}')
            count = L()
            api.ok(api.count(st, C.byref(count)), 'Insert count')
            require(count.value == 1, f'Inserted {count.value} rows')


def verify(path, saved=False, numbers=()):
    """Use a fresh, read-only SQLite connection with no ODBC conversions."""
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as conn:
        def rows(sql, expected):
            got = conn.execute(sql).fetchall()
            require(got == expected, f'{sql}: got {got!r}, expected {expected!r}')

        rows('SELECT PartNumber,Integer64,typeof(Integer64) FROM EdgeTypes ORDER BY rowid',
             [('original', EXACT, 'integer')] + ([('TMP-1', 2147483648, 'integer')] if saved else []))
        rows('SELECT PartNumber FROM TMPPRTS', [('TMP-1',)] if saved else [])
        rows('SELECT n,typeof(n),d,typeof(d) FROM Numbers ORDER BY rowid', list(numbers))
        rows('PRAGMA foreign_key_check', [])
        rows('PRAGMA integrity_check', [('ok',)])


def linked(api, db, path):
    prefix = [(CHAR, VARCHAR, f) for f in FIELDS] + [(INTEGER, INTEGER, 32)]
    # Also roll back a successful insert before committing the corrected retry.
    attempts = [(kind, text, '22018', False) for kind in (CHAR, WCHAR) for text in GROUPS]
    attempts += [(CHAR, '2147483648', None, save) for save in (False, True)]
    for kind, text, state, save in attempts:
        api.sql(db, "INSERT INTO TMPPRTS VALUES('TMP-1')")
        insert(api, db, 'INSERT INTO EdgeTypes VALUES(?,?,?,?,?,?,?,?)',
               prefix + [(kind, BIGINT, text)], state)
        api.sql(db, 'SELECT count(*) FROM TMPPRTS', 1)
        api.sql(db, 'SELECT count(*) FROM EdgeTypes', 1 if state else 2)
        verify(path)  # Even the successful attempt is invisible before commit.
        api.ok(api.end(2, db, 0 if save else 1), 'Finish part and link')
        verify(path, saved=save)
    print('PASS linked part, 6 rejections, 7 rollbacks, 1 committed pair', flush=True)


def numbers(api, db, path):
    cases = [
        (CHAR, '+2147483648', 2147483648), (WCHAR, '-2147483649', -2147483649),
        (CHAR, '', '22018'), (WCHAR, '', '22018'), (CHAR, None, None),
        (WCHAR, '12.00', 12), (CHAR, '12.75', '22001'), (DOUBLE, -3.75, -3),
        (CHAR, str(-LIMIT-1), '22001'), (WCHAR, str(LIMIT), '22001'),
        (UBIGINT, LIMIT, '22003'), (DOUBLE, float(LIMIT), '22003'),
    ]
    for value in (-LIMIT, LIMIT-1, EXACT):
        cases.extend([(CHAR, str(value), value), (WCHAR, str(value), value), (SBIGINT, value, value)])
    attempts = [(kind, BIGINT, value, result) for kind, value, result in cases]
    attempts.extend([
        (INTEGER, INTEGER, -(1 << 31), -(1 << 31)), (INTEGER, INTEGER, (1 << 31)-1, (1 << 31)-1),
        (CHAR, INTEGER, '2147483648', '22001'), (SBIGINT, INTEGER, 2147483648, '22003'),
    ])
    expected = []
    for kind, target, value, result in attempts:
        failed = isinstance(result, str)
        insert(api, db, 'INSERT INTO Numbers(n) VALUES(?)', [(kind, target, value)],
               result if failed else None)
        if not failed:
            expected.append((result, 'null' if result is None else 'integer', None, 'null'))
        # Committing even the failed standalone attempts detects partial writes
        # independently of the explicit rollback protection in linked().
        api.ok(api.end(2, db, 0), 'Commit isolated attempt')
        verify(path, True, expected)
    insert(api, db, 'INSERT INTO Numbers(d) VALUES(?)', [(WCHAR, DECIMAL, '-123.25')])
    api.ok(api.end(2, db, 0), 'Commit decimal')
    expected.append((None, 'null', -123.25, 'real'))
    verify(path, True, expected)
    print('PASS independent reads after', len(attempts) + 1, 'numeric attempts', flush=True)
    return expected


def display(api, db):
    for ctype, encoding, unit in ((CHAR, 'ascii', 1), (WCHAR, 'utf-16-le', 2)):
        raw = str(EXACT).encode(encoding)
        with api.handle(3, db) as st:
            api.query(st, f'SELECT n FROM Numbers WHERE n={EXACT} LIMIT 1')
            api.ok(api.fetch(st), 'Fetch large integer')
            length, buf = L(), C.create_string_buffer(b'\xa5'*64, 64)
            cap = 5 * unit
            rc = api.getdata(st, 1, ctype, buf, cap, C.byref(length))
            api.expect_state(st, rc, '01004')
            require(length.value == len(raw) and buf.raw == raw[:cap-unit] + bytes(unit) + b'\xa5'*(64-cap),
                    f'Short buffer {ctype}, length {length.value}, bytes {buf.raw!r}')
            api.read(st, 1, ctype, (raw[cap-unit:] + bytes(unit), len(raw)-cap+unit))
    with api.handle(3, db) as st:
        api.query(st, 'SELECT d FROM Numbers WHERE d IS NOT NULL')
        meta = api.metadata(st, 1)
        require(meta == (DECIMAL, 9, 2, 1), f'Declared DECIMAL(9,2) NULL, got {meta}')
        api.ok(api.fetch(st), 'Fetch decimal')
        value, length = C.c_int64(), L()
        rc = api.getdata(st, 1, SBIGINT, C.byref(value), 8, C.byref(length))
        api.expect_state(st, rc, '01S07')
        require(value.value == -123 and length.value == 8, 'Fractional truncation')
    print('PASS short CHAR/WCHAR and DECIMAL(9,2) fractional read', flush=True)


def exercise(api, driver, path, step):
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(SCHEMA)
    cs = (f'DRIVER={{{driver}}};Database={path};NoCreat=1;OEMCP=0;NoWCHAR=0;'
          f'StepAPI={step};DecimalTypes=1;FKSupport=1;')
    with api.opened(cs) as db:
        api.sql(db, 'PRAGMA foreign_keys', 1)
        api.ok(api.setdb(db, 102, None, 0), 'Disable autocommit')
        try:
            linked(api, db, path)
            expected = numbers(api, db, path)
            display(api, db)
        finally:
            api.ok(api.end(2, db, 1), 'End transaction')
    verify(path, True, expected)


def run(library, temp_dir=None):
    dll = library.resolve(strict=True)
    if WIN:
        from test_windows_trace import registered_driver
        require(registered_driver().samefile(dll), 'Use the registered x64 driver for all three routes')
    print('Driver SHA256', sha256(dll.read_bytes()).hexdigest(), flush=True)
    direct = C.WinDLL(str(dll)) if WIN else C.CDLL(str(dll))
    dm = C.WinDLL('odbc32.dll') if WIN else C.CDLL('libodbc.so.2')
    driver = DRIVER if WIN else str(dll)
    errors = 0
    # Match the Alpha.2 ANSI route. Wine 11 aborts the process on SQLExecDirectA.
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, '', 'managerANSI')):
        for step in (0, 1):
            api = NumericAPI(lib, mode, lib is direct)
            print('Testing', route, 'StepAPI', step, flush=True)
            with TemporaryDirectory(prefix='cis-number-', dir=temp_dir) as folder:
                path = Path(folder).resolve() / 'parts.db'
                require(str(path).isascii() and driver.isascii() and
                        not any(c in str(path) + driver for c in ';{}'), 'Use an ASCII temporary and driver path')
                exercise(api, driver, path, step)
            errors += api.location_errors
            print('PASS storage', route, 'StepAPI', step, 'location mismatches', api.location_errors, flush=True)
    require(errors == 0, f'{errors} diagnostic location mismatches. See LOCATION lines above.')
    print('PASS numeric writes 6 routes and modes', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', required=True, type=Path, help='Trusted driver library')
    run(parser.parse_args().library)
