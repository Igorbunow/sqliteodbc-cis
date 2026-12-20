"""Check declared decimal metadata, default buffers, catalogs and DSN overrides."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import struct
import sys
import traceback

from test_windows_default_ctype import API, DEFAULT, DRIVER, I, L, P, S, U, UL, require, text_value

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
COLUMNS = ('d', 'n', 'whole', 'edge')
TYPES = ((3, 9, 2), (2, 12, 3), (3, 19, 0), (2, 38, 38))
VALUES = ('-123.25', '4.125', '9007199254740993', '0.5')


class DecimalAPI(API):
    def __init__(self, lib, mode, direct):
        super().__init__(lib, mode, direct)

        def fn(name, *args):
            f = getattr(lib, name)
            f.argtypes, f.restype = args, S
            return f

        self.parameter = fn('SQLDescribeParam', P, U, P, P, P, P)
        self.attr3 = fn('SQLColAttribute' + mode, P, U, U, P, S, P, P)
        self.stmtattr = fn('SQLGetStmtAttr' + mode, P, I, P, I, P)
        self.field = fn('SQLGetDescField' + mode, P, S, S, P, I, P)
        self.typeinfo = fn('SQLGetTypeInfo' + mode, P, S)
        self.special = fn('SQLSpecialColumns' + mode, P, U, P, S, P, S, P, S, U, U)
        self.login = fn('SQLConnect' + mode, P, P, S, P, S, P, S)

    @contextmanager
    def opened(self, text, version=3, login=False):
        with self.handle(1) as env:
            self.ok(self.setenv(env, 200, P(version), 0), 'ODBC version')
            with self.handle(2, env) as dbc:
                if login:
                    rc = self.login(dbc, self.inbuf(text), -3, None, 0, None, 0)
                else:
                    output, length = C.create_string_buffer(4096*self.unit), S()
                    rc = self.connect(dbc, None, self.inbuf(text), -3, output, 4096, C.byref(length), 0)
                self.ok(rc, 'Connection')
                try:
                    if not login:
                        self.completed = bytes(output).decode(self.encoding).rstrip('\0')
                        declared = [x for x in text.split(';') if x.startswith('DecimalTypes=')]
                        echoed = [x for x in self.completed.split(';') if x.startswith('DecimalTypes=')]
                        require(echoed == declared, f'Completed DecimalTypes {echoed} vs {declared}')
                    yield dbc
                finally:
                    self.ok(self.disconnect(dbc), 'Disconnect')

    def metadata(self, st, i, param=False):
        fields = S(), UL(), S(), S()
        args = [C.byref(x) for x in fields]
        if param:
            rc = self.parameter(st, i, *args)
        else:
            name = C.create_string_buffer(256*self.unit)
            rc = self.describe(st, i, name, 256, None, *args)
        self.ok(rc, 'Describe')
        return tuple(x.value for x in fields)

    def descriptor(self, st, i, param=False):
        desc = P()
        self.ok(self.stmtattr(st, 10013 if param else 10012, C.byref(desc), 0, None), 'Descriptor')
        fields = [(2, S), (1005, S), (1006, S), (32, I)]
        if not param:
            fields += [(6, L), (8, S)]
        result = []
        for field, kind in fields:
            value = kind(-1)
            self.ok(self.field(desc, i, field, C.byref(value), 0, None), f'Descriptor field {field}')
            result.append(value.value)
            if not param:
                attr = L(-1)
                self.ok(self.attr3(st, i, field, None, 0, None, C.byref(attr)), f'Attribute {field}')
                require(attr.value == value.value, f'Field {field} {attr.value} vs IRD {value.value}')
        return tuple(result)

    def rows(self, st, width):
        result = []
        while True:
            rc = self.fetch(st)
            if rc == 100:
                return result
            self.ok(rc, 'Catalog row')
            row = []
            for i in range(1, width+1):
                value, n = C.create_string_buffer(256), L()
                self.ok(self.getdata(st, i, 1, value, 256, C.byref(n)), f'Catalog field {i}')
                row.append(None if n.value == -1 else value.value.decode('ascii'))
            result.append(tuple(row))


def fixture(db):
    db.executescript("""
        CREATE TABLE Amounts (d DECIMAL(9,2), n NUMERIC(12,3),
            whole DECIMAL(19), edge NUMERIC(38,38), plain NUMERIC, bare DECIMAL,
            large DECIMAL(39,3), bad NUMERIC(2,3), suffix DECIMALX(8,2));
        INSERT INTO Amounts(d,n,whole,edge) VALUES(-123.25,4.125,9007199254740993,0.5);
        INSERT INTO Amounts DEFAULT VALUES;
        CREATE TABLE ExactKey (k NUMERIC(16,4) PRIMARY KEY) WITHOUT ROWID;
    """)


def describe(api, dbc, enabled, nowchar, version, note):
    sql = 'SELECT d,n,whole,edge FROM Amounts WHERE d=? AND n=? AND whole=? AND edge=?'
    with api.handle(3, dbc) as st:
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare')
        for i, spec in enumerate(TYPES, 1):
            t, p, s = spec
            column, marker = api.metadata(st, i), api.metadata(st, i, True)
            note('Describe', i, column, marker)
            require(marker == (*spec, 1), f'Parameter {i} {marker}')
            if enabled:
                require(column == marker, f'Column {i} {column} vs {marker}')
                if version != 2:
                    ird, ipd = api.descriptor(st, i), api.descriptor(st, i, True)
                    require(ird == (*spec, 10, p+2, 0) and ipd == (*spec, 10),
                            f'Column {i} IRD {ird} IPD {ipd}')
            elif t == 2:
                require(column[:3] == (8, 15, 0), f'Legacy numeric {column}')
            else:
                require(column[0] in ((12,) if nowchar else (-9, 12)), f'Legacy decimal {column}')
    with api.handle(3, dbc) as st:
        api.query(st, 'SELECT d,n,whole,edge FROM Amounts ORDER BY rowid')
        api.ok(api.fetch(st), 'Value row')
        for i, text in enumerate(VALUES, 1):
            kind = api.result_type(st, i)[0]
            expected = (struct.pack('<d', float(text)), 8) if kind == 8 else text_value(text, kind == -9)
            api.read(st, i, DEFAULT, expected)
        api.ok(api.fetch(st), 'NULL row')
        for i in range(1, 5):
            api.read(st, i, DEFAULT, None)
    with api.handle(3, dbc) as st:
        api.query(st, 'SELECT plain,bare,large,bad,suffix FROM Amounts')
        codes = [api.metadata(st, i)[0] for i in range(1, 6)]
        require(codes[0] == codes[3] == 8 and all(codes[i] in (-9, 12) for i in (1, 2, 4)),
                f'Unqualified or unsupported declaration types {codes}')


def catalogs(api, dbc, enabled):
    table = api.inbuf('Amounts')
    with api.handle(3, dbc) as st:
        api.ok(api.columns(st, None, 0, None, 0, table, -3, None, 0), 'SQLColumns')
        rows = api.rows(st, 18)
        require(len(rows) == 9, f'Column count {len(rows)}')
        for row, name, (code, p, s) in zip(rows, COLUMNS, TYPES):
            require(row[3] == name, f'Catalog order {row[3]}')
            if enabled:
                expected = tuple(map(str, (code, p, p+2, s, 10, code))) + (None,)
                actual = tuple(row[i] for i in (4, 6, 7, 8, 9, 13, 15))
                require(actual == expected, f'SQLColumns {name} {actual} vs {expected}')
            else:
                require(row[4] in (('8',) if code == 2 else ('12', '-9')), f'Legacy type {row}')
    with api.handle(3, dbc) as st:
        api.ok(api.special(st, 1, None, 0, None, 0, api.inbuf('ExactKey'), -3, 2, 1),
               'SQLSpecialColumns')
        keys = api.rows(st, 8)
        require(len(keys) == 1 and keys[0][1] == 'k', f'Key {keys}')
        if enabled:
            require(keys[0][2] == '2' and keys[0][4:7] == ('16', '18', '4'), f'Key {keys}')
        else:
            require(keys[0][2] == '8', f'Legacy key {keys}')

    def types(code):
        with api.handle(3, dbc) as st:
            api.ok(api.typeinfo(st, code), f'Type {code}')
            return api.rows(st, 19)

    all_types = types(0)
    require([r[1] for r in all_types if r[0] == 'numeric'] == ['2' if enabled else '8'],
            'Ambiguous numeric creation type')
    for code, name in ((2, 'numeric'), (3, 'decimal')):
        filtered = types(code)
        require(filtered == [r for r in all_types if r[1] == str(code)], 'Type filter')
        require(len(filtered) == int(enabled), f'Type count {filtered}')
        if enabled:
            row = filtered[0]
            require(row[:6] == (name, str(code), '38', None, None, 'precision,scale') and
                    row[13:18] == ('0', '38', str(code), None, '10'), f'Type info {row}')


def bindings(api, dbc):
    with api.handle(3, dbc) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT d,n,whole,edge,n FROM Amounts ORDER BY rowid'), -3),
               'Prepare bindings')
        buffers = [C.create_string_buffer(64) for _ in VALUES]
        sizes = [L(-99) for _ in VALUES]
        for i, (buf, size) in enumerate(zip(buffers, sizes), 1):
            api.ok(api.bind(st, i, DEFAULT, buf, 48, C.byref(size)), 'Bind decimal as default')
        number, n = C.c_double(), L()
        api.ok(api.bind(st, 5, 8, C.byref(number), 8, C.byref(n)), 'Bind explicit double')
        for _ in range(2):
            for buf in buffers:
                C.memset(buf, 0xa5, 64)
            api.ok(api.execute(st), 'Execute bindings')
            api.ok(api.fetch(st), 'Bound decimal row')
            for buf, size, text in zip(buffers, sizes, VALUES):
                require(buf.value == text.encode() and size.value == len(text) and
                        bytes(buf)[48:] == bytes([0xa5])*16, f'Bound value {buf.value} {size.value}')
            require(n.value == 8 and number.value == 4.125, 'Explicit SQL_C_DOUBLE')
            api.ok(api.fetch(st), 'Bound NULL row')
            require(all(x.value == -1 for x in sizes + [n]), 'Bound NULL indicators')
            api.ok(api.close(st, 0), 'Close bound cursor')


def schema_change(api, driver, path, note):
    conn = f'DRIVER={{{driver}}};Database={path};NoCreat=1;DecimalTypes=1;NoWCHAR=1;'
    with closing(sqlite3.connect(path, isolation_level=None)) as writer:
        writer.execute('CREATE TABLE Changing(v DECIMAL(9,2) NOT NULL)')
        with api.opened(conn) as dbc, api.handle(3, dbc) as st:
            def check(expected):
                query = 'SELECT v FROM Changing WHERE v=?'
                api.ok(api.prepare(st, api.inbuf(query), -3), 'Reprepare')
                column, marker = api.metadata(st, 1), api.metadata(st, 1, True)
                require(column == marker == expected, f'Schema {column} {marker} vs {expected}')
            check((3, 9, 2, 0))
            writer.executescript('BEGIN; DROP TABLE Changing; CREATE TABLE Changing(v NUMERIC (24, 7)); COMMIT;')
            check((2, 24, 7, 1))
            writer.executescript('BEGIN; DROP TABLE Changing; CREATE TABLE Changing(v TEXT); ROLLBACK;')
            check((2, 24, 7, 1))
        writer.execute('DROP TABLE Changing')
    note('PASS precision, scale, nullability and rollback')


def dsn_checks(dm, dll, path, note):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import dialog

    api = DecimalAPI(dm, 'W', False)
    with user_dsn(reg, path, dll, 0, 0, 1) as name:
        def check_dsn(expected):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                saved = reg.QueryValueEx(key, 'DecimalTypes')[0]
                require(saved == str(expected), f'DecimalTypes saved as {saved}')
            with api.opened(name, login=True) as dbc:
                describe(api, dbc, expected, 1, 3, note)
            with api.opened(f'DSN={name};DecimalTypes={1-expected};') as dbc:
                describe(api, dbc, not expected, 1, 3, note)
            note('PASS saved DecimalTypes and connection override', expected)

        note('Temporary User DSN', name)
        dialog(name, '1/2. Compatibility. Enable Decimal SQL types. Leave other settings unchanged. Click OK.',
               True, 'Alpha.359')
        check_dsn(1)
        with api.opened(f'DSN={name};') as dbc:
            describe(api, dbc, True, 1, 3, note)
            replay = api.completed
        dialog(name, '2/2. Compatibility. Verify Decimal SQL types is checked. Select OrCAD CIS, '
               'confirm Yes, verify Decimal SQL types is now unchecked. Click OK.',
               True, 'Alpha.359')
        check_dsn(0)
        with api.opened(replay) as dbc:
            describe(api, dbc, False, 1, 3, note)
    note('PASS DecimalTypes GUI, replay and temporary DSN cleanup')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        dll = verified_driver(parser.parse_args().package)
        note('Windows build', sys.getwindowsversion().build)
        dm, direct = C.WinDLL('odbc32.dll'), C.WinDLL(str(dll))
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        dm, direct = C.CDLL('libodbc.so.2'), C.CDLL(str(dll))
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    path = folder / 'amounts.db'
    driver = DRIVER if WIN else dll
    require(str(path).isascii() and not any(c in str(path) + str(dll) for c in ';{}'), 'Unsupported path')
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        fixture(db)
    count = 0
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = DecimalAPI(lib, mode, lib is direct)
        schema_change(api, driver, path, note)
        for version in (2, 3, 380):
            for nowchar in (0, 1):
                for step in (0, 1):
                    for setting in ('', 'DecimalTypes=0;', 'DecimalTypes=1;'):
                        note('Testing', route, version, nowchar, step, setting or 'default')
                        conn = (f'DRIVER={{{driver}}};Database={path};NoCreat=1;OEMCP=0;'
                                f'NoWCHAR={nowchar};StepAPI={step};{setting}')
                        with api.opened(conn, version) as dbc:
                            enabled = setting == 'DecimalTypes=1;'
                            describe(api, dbc, enabled, nowchar, version, note)
                            if version != 2:
                                catalogs(api, dbc, enabled)
                            if enabled:
                                bindings(api, dbc)
                        count += 1
        note('PASS route', route, count)
    require(count == 108, 'Incomplete matrix')
    if WIN:
        dsn_checks(dm, dll, path, note)
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
        require(db.execute('SELECT d,n,whole,edge FROM Amounts ORDER BY rowid').fetchall() ==
                [(-123.25, 4.125, 9007199254740993, 0.5), (None,)*4], 'Stored values changed')
    note('PASS DECIMAL TYPES', count)


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] not in ('Describe', 'Testing'):
                print(*args, flush=True)
        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL DECIMAL TYPES')
            sys.exit(1)
