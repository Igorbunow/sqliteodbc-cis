"""Replay the Capture 25.1 EdgeTypes fetch against a private fixture copy."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import sys
import traceback

from test_windows_odbc import DRIVER, I, L, ODBC_INI, ODBC_INST, P, S, U, UL, require, user_dsn

ROOT = Path(__file__).resolve().parent
DEFAULT_CLI = ROOT.parents[1] / 'dist' / 'dbc' / ('cis-dbc.exe' if sys.platform == 'win32' else 'cis-dbc')

SQL_C_SBIGINT, SQL_BIGINT, SQL_C_CHAR = -25, -5, 1
SQL_C_DOUBLE = 8
MAPPED_HASH = 'a01f93c801f9e4574725b37f6f63d5670b8bbf785222dd486ab3cb1bb76028cb'
DB_HASH = 'e917ab7028209a24f3c58be78fc8b1a137b1574c80086adda1c93a4322b83220'
DBC_HASH = 'c4f0440c90735e45744b6f9157353bb9837b5196a328cfbde332e4ebaead5c67'
QUERY = ('SELECT "PartNumber","PartType","SchematicPart","PCBFootprint","Value","Description",'
         '"Integer32","Integer64","RealValue","DecimalValue","Текст64" FROM "EdgeTypes"')
FLAGS = ('ReadOnly', 'UnicodeSearch', 'ForceDSNDatabase', 'AdvisoryAccessMode',
         'IgnoreConnectionReadOnly', 'NoWCHAR', 'BigInt', 'BigIntAsText')


def wide(value):
    return C.create_string_buffer((value + '\0').encode('utf-16le'))


def fixture_file(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f'Unexpected fixture {path}. Leave it unchanged.')
    return data


def copy_dbc(template, name, target, *, text=True):
    data = template[1 if text else 0]
    old = b'<DSNName>CIS_TYPES</DSNName>'
    require(data.count(old) == 1, 'Expected one fixture DSN')
    with target.open('xb') as out:
        out.write(data.replace(old, f'<DSNName>{name}</DSNName>'.encode('ascii')))


def inspect_copy(db, note, capture=False):
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as con:
        require(con.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check')
        rows = con.execute(QUERY + ' ORDER BY PartNumber').fetchall()
        links = con.execute('SELECT TMPPRTNO FROM TMPPRTS').fetchall()
        note('EdgeTypes', len(rows), 'TMPPRTS', links, 'integrity OK')
        if capture:
            new = con.execute('SELECT PartNumber, PartType, SchematicPart, PCBFootprint, "Value", '
                              'Description, Integer64, typeof(Integer64) FROM EdgeTypes '
                              "WHERE PartNumber LIKE 'TMP-%'").fetchall()
            note('Capture rows', new)
            require(len(new) == 1 and new[0][4:] == ('33k', 'TEST-6245', 2147483648, 'integer'),
                    'Check the new part, trace and screenshot')
            require(links == [(new[0][0],)], 'Missing temporary part link')
        else:
            require(len(rows) == 5 and not links, 'Unexpected fixture contents')
        return rows


class Probe:
    def __init__(self, module, note):
        self.lib, self.note = module, note

    def fn(self, name, *types):
        f = getattr(self.lib, 'SQL' + name)
        f.restype, f.argtypes = S, types
        return f

    def state(self, kind, h):
        code, msg, length = C.create_string_buffer(12), C.create_string_buffer(1024), S()
        diag = self.fn('GetDiagRecW', S, P, S, P, P, P, S, P)
        rc = diag(kind, h, 1, code, None, msg, 512, C.byref(length))
        require(rc in (0, 1), f'SQLGetDiagRecW rc={rc}')
        state = code.raw[:10].decode('utf-16le')
        self.note('Diagnostic', state, msg.raw[:length.value * 2].decode('utf-16le'))
        return state

    def ok(self, rc, kind, h, label):
        if rc not in (0, 1):
            raise AssertionError(f'{label} rc={rc} {self.state(kind, h)}')

    @contextmanager
    def handle(self, kind, parent=None):
        h = P()
        require(self.fn('AllocHandle', S, P, P)(kind, parent, C.byref(h)) == 0, f'Alloc {kind}')
        try:
            yield h
        finally:
            require(self.fn('FreeHandle', S, P)(kind, h) == 0, f'Free {kind}')

    def catalog(self, h, expected):
        with self.handle(3, h) as st:
            columns = self.fn('ColumnsW', P, P, S, P, S, P, S, P, S)
            self.ok(columns(st, None, 0, None, 0, wide('EdgeTypes'), -3, wide('Integer64'), -3),
                    3, st, 'SQLColumns')
            self.ok(self.fn('Fetch', P)(st), 3, st, 'Catalog fetch')
            actual = tuple(int(self.text(st, i)) for i in (5, 7))
            self.note('SQLColumns type/size', actual)
            require(actual == expected, 'Catalog type/size')

    def identifiers(self, h, expected):
        for name, decl, typ in [('KeyTest', 'bIgInT(19) NOT NULL PRIMARY KEY', expected[0]),
                                ('RowTest', 'TEXT', -5)]:
            with self.handle(3, h) as st:
                sql = wide(f'CREATE TEMP TABLE {name}(v {decl})')
                self.ok(self.fn('ExecDirectW', P, P, I)(st, sql, -3), 3, st, 'Temporary key')
            with self.handle(3, h) as st:
                special = self.fn('SpecialColumnsW', P, U, P, S, P, S, P, S, U, U)
                self.ok(special(st, 1, None, 0, None, 0, wide(name), -3, 2, 0),
                        3, st, 'SQLSpecialColumns')
                self.ok(self.fn('Fetch', P)(st), 3, st, 'Best row identifier')
                require(int(self.text(st, 3)) == typ, f'Wrong key type for {name}')
        self.note('PASS declared key and synthetic rowid')

    def text(self, st, col):
        buf, n = C.create_string_buffer(128), L()
        self.ok(self.fn('GetData', P, U, S, P, L, P)(st, col, 1, buf, len(buf), C.byref(n)),
                3, st, 'SQLGetData')
        return buf.value

    def describe(self, st, col, expected):
        typ, size, name = S(), UL(), C.create_string_buffer(256)
        desc = self.fn('DescribeColW', P, U, P, S, P, P, P, P, P)
        self.ok(desc(st, col, name, 128, None, C.byref(typ), C.byref(size), None, None),
                3, st, 'SQLDescribeCol')
        require((typ.value, size.value) == expected, f'Column {col} got {typ.value}/{size.value}')
        if col == 8:
            column_type = L()
            colattr = self.fn('ColAttributeW', P, U, U, P, S, P, P)
            self.ok(colattr(st, col, 2, None, 0, None, C.byref(column_type)), 3, st, 'Column type')
            require(I(column_type.value).value == expected[0], 'SQLColAttribute')
            descriptor = P()
            attr = self.fn('GetStmtAttrW', P, I, P, I, P)
            self.ok(attr(st, 10012, C.byref(descriptor), C.sizeof(P), None), 3, st, 'IRD')
            get = self.fn('GetDescFieldW', P, S, S, P, I, P)
            size_field = (1005, S(), 19) if expected[0] == -5 else (1003, UL(), 20)
            for field, value, want in ((2, S(), expected[0]), size_field):
                self.ok(get(descriptor, col, field, C.byref(value), C.sizeof(value), None),
                        4, descriptor, 'SQLGetDescField')
                require(value.value == want, f'IRD {field} returned {value.value}')

    def scan(self, h, refs, expected, target):
        # Capture binds the filtered browser query before SQLExecute.
        browse = target == SQL_C_DOUBLE
        query = QUERY + (" WHERE PartType = 'Resistor'" if browse else '')
        with self.handle(3, h) as st:
            attr = self.fn('SetStmtAttrW', P, I, P, I)
            self.ok(attr(st, 6, P(3), 0), 3, st, 'Static cursor')
            self.ok(attr(st, 7, P(1), 0), 3, st, 'Read-only cursor')
            if sys.platform == 'win32' and expected[0] != -9:
                sql = self.fn('PrepareA', P, P, I)(st, query.encode('mbcs'), -3)
            else:
                sql = self.fn('PrepareW', P, P, I)(st, wide(query), -3)
            self.ok(sql, 3, st, 'Prepare EdgeTypes')
            self.describe(st, 7, (4, 10))
            self.describe(st, 8, expected)
            if not browse:
                self.ok(self.fn('Execute', P)(st), 3, st, 'Execute')
                self.describe(st, 8, expected)
            buffers, lengths = [], []
            bind = self.fn('BindCol', P, U, S, P, L, P)
            for col, ctype in enumerate([1] * 6 + [4, target, 8, 8, 1], 1):
                n = {4: 4, -25: 8, 8: 8}.get(ctype, 256)
                data, length = C.create_string_buffer(n), L()
                buffers.append(data)
                lengths.append(length)
                self.ok(bind(st, col, ctype, data, n, C.byref(length)), 3, st, 'SQLBindCol')
            if browse:
                self.ok(self.fn('Execute', P)(st), 3, st, 'Execute browser query')
                self.describe(st, 8, expected)
            fetch = self.fn('Fetch', P) if browse else self.fn('ExtendedFetch', P, U, L, P, P)
            count, status = UL(), U()
            args = (st,) if browse else (st, 1, 1, C.byref(count), C.byref(status))
            for ref in refs:
                rc = fetch(*args)
                if target == 4:
                    require(rc == -1 and self.state(3, st) == '22003', 'Expected LONG overflow')
                    self.note('PASS explicit SQL_C_LONG overflow', ref[0], 'row status', status.value)
                    return
                self.ok(rc, 3, st, 'SQLFetch' if browse else 'SQLExtendedFetch')
                if not browse:
                    require(count.value == 1 and status.value == 0, 'Expected one successful row')
                require(buffers[0].value == ref[0].encode(), 'PartNumber')
                n, data = lengths[7].value, buffers[7].raw
                if ref[7] is None:
                    require(n == -1, 'SQL_NULL_DATA')
                elif browse:
                    value = C.c_double.from_buffer_copy(data).value
                    require(n == 8 and value == float(ref[7]), f'Incorrect DOUBLE for {ref[7]}')
                    self.note('Browser SQL_C_DOUBLE', ref[7], 'represented as', int(value))
                elif target == -25 or (target == 99 and expected[0] == -5):
                    require(n == 8 and int.from_bytes(data[:8], 'little', signed=True) == ref[7],
                            f'Expected signed 64-bit data for C type {target}')
                else:
                    enc = 'utf-16le' if target == 99 and expected[0] == -9 else 'ascii'
                    raw = str(ref[7]).encode(enc)
                    require(n == len(raw) and data[:n] == raw, f'{ref[0]} got {n} bytes {data[:42]!r}')
            require(fetch(*args) == 100, 'Expected SQL_NO_DATA')
            self.note('PASS five rows incl. NULL', expected, 'C type', target)

    def write(self, h):
        with self.handle(3, h) as st:
            sql = ("INSERT INTO EdgeTypes (PartNumber, PartType, SchematicPart, PCBFootprint, "
                   "\"Value\", Description, Integer64) VALUES "
                   "('TMP-PROBE', 'Resistor', 'R', 'RES_0603', '33k', 'TEST-6245', ?)")
            self.ok(self.fn('PrepareW', P, P, I)(st, wide(sql), -3), 3, st, 'Prepare insert')
            value, n = C.create_string_buffer(b'-9223372036854775808'), L(20)
            bind = self.fn('BindParameter', P, U, S, S, S, UL, S, P, L, P)
            self.ok(bind(st, 1, 1, 1, 12, 20, 0, value, len(value), C.byref(n)), 3, st, 'Bind')
            self.ok(self.fn('Execute', P)(st), 3, st, 'Insert')
        with self.handle(3, h) as st:
            sql = "SELECT Integer64, typeof(Integer64) FROM EdgeTypes WHERE PartNumber='TMP-PROBE'"
            self.ok(self.fn('ExecDirectW', P, P, I)(st, wide(sql), -3), 3, st, 'Check insert')
            self.ok(self.fn('Fetch', P)(st), 3, st, 'Inserted row')
            require((self.text(st, 1), self.text(st, 2)) == (value.value, b'integer'), 'Value/storage')
            self.note('PASS bound text stored exactly as integer')

    def integer_io(self, h):
        """Compare 8-byte C bindings to the text-to-BIGINT input seen in Capture B."""
        values = (-(1 << 63), -(1 << 31) - 1, 0, 1 << 31, (1 << 53) + 1, (1 << 63) - 1, None)
        direct = self.fn('ExecDirectW', P, P, I)
        with self.handle(3, h) as st:
            self.ok(direct(st, wide('CREATE TEMP TABLE CIS64(v BIGINT)'), -3), 3, st, 'Temp table')
        for ctype in (SQL_C_SBIGINT, SQL_C_CHAR):
            with self.handle(3, h) as st:
                sql = wide('INSERT INTO temp.CIS64 VALUES (?)')
                self.ok(self.fn('PrepareW', P, P, I)(st, sql, -3), 3, st, 'Prepare BIGINT')
                buf = C.c_int64() if ctype == SQL_C_SBIGINT else C.create_string_buffer(21)
                length = L()
                bind = self.fn('BindParameter', P, U, S, S, S, UL, S, P, L, P)
                self.ok(bind(st, 1, 1, ctype, SQL_BIGINT, 19, 0, C.byref(buf), C.sizeof(buf),
                             C.byref(length)), 3, st, 'Bind BIGINT')
                for value in values:
                    if value is None:
                        length.value = -1
                    elif ctype == SQL_C_SBIGINT:
                        buf.value, length.value = value, C.sizeof(buf)
                    else:
                        buf.value = str(value).encode('ascii')
                        length.value = len(buf.value)
                    self.ok(self.fn('Execute', P)(st), 3, st, 'Insert BIGINT')
        with self.handle(3, h) as st:
            sql = wide('SELECT v, typeof(v) FROM temp.CIS64 ORDER BY rowid')
            self.ok(direct(st, sql, -3), 3, st, 'Read integers')
            self.describe(st, 1, (SQL_BIGINT, 19))
            number, length = C.c_int64(), L()
            bind = self.fn('BindCol', P, U, S, P, L, P)
            self.ok(bind(st, 1, SQL_C_SBIGINT, C.byref(number), C.sizeof(number), C.byref(length)),
                    3, st, 'Bind 64-bit result')
            fetch = self.fn('Fetch', P)
            for value in values * 2:
                self.ok(fetch(st), 3, st, 'Fetch integer')
                if value is None:
                    require(length.value == -1 and self.text(st, 2) == b'null', 'BIGINT NULL')
                else:
                    require(length.value == 8 and number.value == value, f'BIGINT mismatch {value}')
                    require(self.text(st, 2) == b'integer', 'Expected integer storage')
            require(fetch(st) == 100, 'Unexpected extra BIGINT row')
        self.note('PASS SQL_C_SBIGINT and SQL_C_CHAR to SQL_BIGINT, 14 exact results incl. NULLs')
        self.compare_targets(h)

    def compare_targets(self, h):
        """Read the same SQLite integers as binary64, signed 64-bit and text."""
        samples = (-(1 << 53) - 1, (1 << 31), (1 << 53) - 1, 1 << 53,
                   (1 << 53) + 1, (1 << 53) + 2, (1 << 63) - 1)
        rows = ','.join(f'({v})' for v in samples)
        direct = self.fn('ExecDirectW', P, P, I)
        for sql in ('CREATE TEMP TABLE CISPrecision(v BIGINT)',
                    f'INSERT INTO temp.CISPrecision VALUES {rows}'):
            with self.handle(3, h) as st:
                self.ok(direct(st, wide(sql), -3), 3, st, 'Prepare precision data')
        with self.handle(3, h) as st:
            sql = 'SELECT v,v,v FROM temp.CISPrecision ORDER BY rowid'
            self.ok(direct(st, wide(sql), -3), 3, st, 'Precision query')
            self.describe(st, 1, (SQL_BIGINT, 19))
            real, integer, text = C.c_double(), C.c_int64(), C.create_string_buffer(21)
            sizes = [L() for _ in range(3)]
            bind = self.fn('BindCol', P, U, S, P, L, P)
            for col, (ctype, buf) in enumerate(((SQL_C_DOUBLE, real), (SQL_C_SBIGINT, integer),
                                                (SQL_C_CHAR, text)), 1):
                self.ok(bind(st, col, ctype, C.byref(buf), C.sizeof(buf), C.byref(sizes[col - 1])),
                        3, st, 'Bind precision target')
            fetch = self.fn('Fetch', P)
            for value in samples:
                self.ok(fetch(st), 3, st, 'Read precision targets')
                raw = str(value).encode('ascii')
                require([n.value for n in sizes] == [8, 8, len(raw)], 'Precision result lengths')
                require(integer.value == value and text.value == raw, f'Exact target lost {value}')
                require(real.value == float(value), f'Incorrect DOUBLE for {value}')
                self.note('Exact integer and text', value, 'DOUBLE represents', int(real.value))
            require(fetch(st) == 100, 'Unexpected precision row')
        self.note('PASS seven precision cases across SQL_C_DOUBLE, SQL_C_SBIGINT and SQL_C_CHAR')

    def check(self, connection, refs, enabled, unicode=False):
        expected = ((-9 if unicode else 12), 20) if enabled else (-5, 19)
        with self.handle(1) as env:
            self.ok(self.fn('SetEnvAttr', P, I, P, I)(env, 200, P(3), 0), 1, env, 'ODBC 3')
            with self.handle(2, env) as h:
                connect = self.fn('DriverConnectW', P, P, P, S, P, S, P, U)
                out, length = C.create_string_buffer(8192), S()
                self.ok(connect(h, None, wide(connection), -3, out, 4096, C.byref(length), 0),
                        2, h, 'SQLDriverConnect')
                try:
                    result = out.raw[:length.value * 2].decode('utf-16le')
                    if 'BigIntAsText=' in connection:
                        require(f'BigIntAsText={int(enabled)};' in result, 'Completed BigIntAsText')
                    else:
                        require('BigIntAsText=' not in result, 'Cached DSN option')
                    info = C.create_string_buffer(16)
                    self.ok(self.fn('GetInfoW', P, U, P, S, P)(h, 25, info, len(info), None),
                            2, h, 'SQL_DATA_SOURCE_READ_ONLY')
                    self.note('SQL_DATA_SOURCE_READ_ONLY', info.raw[:2].decode('utf-16le'))
                    require(info.raw[:2] == b'N\0', 'Expected writable private copy')
                    self.ok(self.fn('SetConnectAttrW', P, I, P, I)(h, 102, None, 0),
                            2, h, 'Autocommit off')
                    try:
                        self.catalog(h, expected)
                        self.identifiers(h, expected)
                        for target in (1, 99, -25, SQL_C_DOUBLE, 4):
                            self.scan(h, refs, expected, target)
                        if enabled:
                            self.write(h)
                        else:
                            self.integer_io(h)
                    finally:
                        self.ok(self.fn('EndTran', S, P, S)(2, h, 1), 2, h, 'Rollback')
                finally:
                    self.ok(self.fn('Disconnect', P)(h), 2, h, 'Disconnect')
                return result


def flags(reg, key):
    saved = {}
    for field in FLAGS:
        try:
            value = str(reg.QueryValueEx(key, field)[0])
            saved[field] = value if value in ('0', '1') else 'other'
        except FileNotFoundError:
            saved[field] = 'unset'
    return saved


def compare_dbc(db, template, name, refs, note):
    """Keep the same writable DSN and SQL_BIGINT metadata across fresh Capture runs."""
    trace = db.with_name('driver.log')
    for tag, text in (('A', False), ('B', True)):
        dbc = db.with_name(f'Edge{tag}.DBC')
        copy_dbc(template, name, dbc, text=text)
        original = dbc.read_bytes()
        offset = trace.stat().st_size
        note('READY', tag, name, dbc)
        note('Откройте Capture, выберите эту DBC и создайте одну деталь по инструкции.')
        note('Верните прежнюю DBC и полностью закройте Capture.')
        note('Успех — Enter. Ошибка — введите только её номер, например 6245, и нажмите Enter.')
        note('Если выполнить проверку не удалось, введите ! и нажмите Enter.')
        answer = input('> ').strip()
        note('Capture', tag, answer if answer.isdecimal() else ('stopped' if answer else 'OK'))
        with trace.open('rb') as source:
            source.seek(offset)
            activity = source.read()
        with db.with_name(f'capture-{tag}.log').open('xb') as out:
            out.write(activity)
        note('DBC unchanged', dbc.read_bytes() == original, 'Capture trace bytes', len(activity))
        require(not answer or answer.isdecimal(), 'Stopped before completing the Capture test')
        require(b'actual_ro=0' in activity and b'actual_ro=1' not in activity,
                'Check the selected DSN and access mode')
        require(b'EdgeTypes' in activity, 'Missing EdgeTypes activity')
        if not answer:
            rows = inspect_copy(db, note, capture=True)
            require(len(rows) == 6 and rows[:5] == refs, 'Original rows or row count changed')
            note('PASS Capture', tag, 'BigIntAsText=0')
            return True
        require(inspect_copy(db, note) == refs, 'Unexpected changes after Capture error')
        require(answer == '6245', f'Unexpected Capture error {answer}')
        note('ORCIS-6245', tag, 'database unchanged')
    return False


def station(db, template, refs, note, compare_package, verify_package):
    import winreg as reg

    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER) as key:
        dll = Path(reg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    note('DLL SHA256', digest)
    package = verify_package or compare_package or ROOT.name
    manifest = ROOT.parents[1] / 'packs' / package / 'SHA256SUMS'
    require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    probe = Probe(C.WinDLL('odbc32.dll'), note)
    if verify_package:
        copy_dbc(template, 'CIS_TYPES', db.with_name('CIS_TYPES_Integer64.DBC'))
        note('PASS DBC copy matches verified B mapping')
        base = f'Driver={{{DRIVER}}};Database={db};NoCreat=1;NoWCHAR=1;OEMCP=1;'
        probe.check(base + 'BigIntAsText=0;', refs, False)
        probe.check(base + 'BigIntAsText=1;', refs, True)
        require(inspect_copy(db, note) == refs, 'Unexpected changes after rollback')
        note('PASS Windows ODBC and rollback')
        return True

    from test_windows_trace import dialog
    for hive, label in ((reg.HKEY_CURRENT_USER, 'User'), (reg.HKEY_LOCAL_MACHINE, 'System')):
        try:
            with reg.OpenKey(hive, ODBC_INI + '\\CIS_TYPES') as key:
                note('CIS_TYPES', label, flags(reg, key))
        except FileNotFoundError:
            note('CIS_TYPES', label, 'absent')
    with user_dsn(reg, db, dll, 1, 1, 1) as name:
        keypath = ODBC_INI + '\\' + name
        note('Temporary DSN', name)
        with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath, 0, reg.KEY_SET_VALUE) as key:
            for field, value in dict(ReadOnly=0, UnicodeSearch=0, ForceDSNDatabase=1,
                                     AdvisoryAccessMode=1, IgnoreConnectionReadOnly=1, BigInt=0,
                                     CatalogMode='Standard', Tracefile=db.parent / 'driver.log').items():
                reg.SetValueEx(key, field, 0, reg.REG_SZ, str(value))
            if compare_package:
                reg.SetValueEx(key, 'BigIntAsText', 0, reg.REG_SZ, '0')
        if compare_package:
            with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath) as key:
                saved = flags(reg, key)
                note('Temporary settings', saved)
                require(saved == dict(zip(FLAGS, '00111100')), 'Unexpected comparison settings')
            probe.check(f'DSN={name};', refs, False)
            require(inspect_copy(db, note) == refs, 'Unexpected changes during ODBC test')
            note('PASS SQL_BIGINT control')
            return compare_dbc(db, template, name, refs, note)
        connection = f'DSN={name};ReadOnly=1;'
        replay = probe.check(connection, refs, False)
        note('PASS default BIGINT')
        dialog(name, 'Compatibility → BIGINT as text. Включите только этот флажок.\n'
               'Оставьте три настройки доступа включёнными. Нажмите OK.',
               True, 'Capture CIS — проверка BIGINT')
        with reg.OpenKey(reg.HKEY_CURRENT_USER, keypath) as key:
            saved = flags(reg, key)
            note('Temporary settings', saved)
            require(saved == dict(zip(FLAGS, '00111101')), 'Unexpected Compatibility settings')
            require(Path(reg.QueryValueEx(key, 'Database')[0]) == db, 'Wrong database')
        probe.check(replay, refs, True)
        probe.check(connection, refs, True)
        probe.check(connection + 'BigIntAsText=0;', refs, False)
        require(inspect_copy(db, note) == refs, 'Rollback')
        note('PASS ODBC and rollback')
        dbc = db.with_name('EdgeText.DBC')
        copy_dbc(template, name, dbc)
        note('READY Capture', name, dbc)
        note('Выберите эту DBC. Создайте одну деталь по инструкции. Верните прежнюю DBC.')
        note('Закройте Capture и только затем нажмите Enter здесь, в том числе при ошибке.')
        input()
        rows = inspect_copy(db, note, capture=True)
        require(rows[:5] == refs and len(rows) == 6, 'Original rows or row count changed')
    note('PASS Capture part and TMPPRTS, temporary DSN removed')
    return True


def run(folder, note):
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--library', type=Path, help='Local native driver for direct tests')
    mode.add_argument('--verify-only', metavar='PACKAGE',
                      help='Check the converter and Windows ODBC without Capture or a DSN')
    mode.add_argument('--compare-dbc', metavar='PACKAGE',
                      help='Keep native BIGINT on Windows and compare the two DBC mappings')
    parser.add_argument('--converter', type=Path, help='Native cis-dbc executable')
    parser.add_argument('--fixtures', type=Path, default=ROOT.parents[1])
    args = parser.parse_args()
    require(C.sizeof(P) == 8, 'Use 64-bit Python')
    source, dbc = args.fixtures / 'orcad_cis_types.db', args.fixtures / 'CIS_TYPES.DBC'
    original = fixture_file(dbc, DBC_HASH)
    package = args.verify_only or args.compare_dbc or ROOT.name
    cli = args.converter or (DEFAULT_CLI if args.library else
                             ROOT.parents[1] / 'packs' / package / 'cis-dbc.exe')
    with TemporaryDirectory(dir=folder) as tmp:
        mapped = Path(tmp) / 'Verified.DBC'
        subprocess.run([str(cli.resolve()), str(dbc), '--field', 'EdgeTypes', 'Integer64',
                        '--output', str(mapped)], check=True)
        template = (original, fixture_file(mapped, MAPPED_HASH))
    note('PASS native converter matches verified B mapping')
    db = folder / 'Edge.db'
    with db.open('xb') as out:
        out.write(fixture_file(source, DB_HASH))
    refs = inspect_copy(db, note)
    try:
        if args.library:
            copy_dbc(template, 'CIS_TEST_NATIVE', folder / 'EdgeText.DBC')
            probe = Probe(C.CDLL(str(args.library.resolve())), note)
            base = f'Database={db};NoCreat=1;'
            probe.check(base + 'NoWCHAR=1;', refs, False)
            probe.check(base + 'NoWCHAR=1;BigIntAsText=1;', refs, True)
            probe.check(base + 'NoWCHAR=0;BigIntAsText=1;', refs, True, unicode=True)
            require(inspect_copy(db, note) == refs, 'Rollback')
            note('PASS native ODBC and rollback')
            return True
        return station(db, template, refs, note, args.compare_dbc, args.verify_only)
    finally:
        fixture_file(source, DB_HASH)
        fixture_file(dbc, DBC_HASH)
        note('Source DB and DBC hashes unchanged')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    (folder / 'screenshots').mkdir()
    with (folder / 'bigint.log').open('x', encoding='utf-8') as log:
        def note(*values):
            print(*values, flush=True)
            print(*values, file=log, flush=True)

        note('Log', log.name)
        try:
            passed = run(folder, note)
        except BaseException:
            traceback.print_exc(file=log)
            note('FAIL CIS BIGINT')
            raise
        if passed:
            note('PASS CIS BIGINT')
        else:
            note('COLLECTED ORCIS-6245 A+B. Check the Capture ODBC trace.')
