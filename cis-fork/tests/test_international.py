"""Check synthetic multilingual catalogues across ODBC and SQLite."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch

from international_data import PAIRS, SAMPLES
from test_cursor_values import CursorAPI, I, L, P, S, require

WIDE = -8
CHAR = 1
GUARD = b'\xa5' * 8
SCHEMA = 'CREATE TABLE parts(tag TEXT PRIMARY KEY, value TEXT)'
PATH = 'Кітап 電子 🔌.db'


def quote(text):
    return "'" + text.replace("'", "''") + "'"


def literal(text):
    return "CAST(X'" + text.encode().hex() + "' AS TEXT)"


def demo(path):
    # Exclusive creation protects existing files, including empty databases.
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute(SCHEMA)
        conn.executemany('INSERT INTO parts VALUES(?,?)', SAMPLES.items())
        # A separate table keeps CAD field mapping independent of the ODBC probes.
        conn.execute('CREATE TABLE Component(PartNumber TEXT PRIMARY KEY, PartType TEXT, '
                     'SchematicPart TEXT, PCBFootprint TEXT, "Value" TEXT, Description TEXT, Symbol TEXT, '
                     'KiCadFootprint TEXT)')
        conn.executemany('INSERT INTO Component VALUES(?,?,?,?,?,?,?,?)',
                         [('INT-' + tag, 'Resistor', 'R', 'RES_0603', '10k', value, 'Device:R',
                           'Resistor_SMD:R_0603_1608Metric')
                          for tag, value in SAMPLES.items() if value and '\0' not in value])
    verify_rows(path, SAMPLES)


def verify_rows(path, expected, evidence=None):
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
        require(conn.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Database integrity')
        rows = conn.execute('SELECT tag, typeof(value), hex(value) FROM parts ORDER BY value COLLATE BINARY, tag')
        ordered = sorted(expected, key=lambda k: (expected[k].encode(), k))
        require(list(rows) == [(k, 'text', expected[k].encode().hex().upper()) for k in ordered],
                'Independent SQLite readback or binary order changed')

    if evidence is not None:
        data = path.read_bytes()
        copy = evidence / (path.parent.name + '.db')
        with copy.open('xb') as out:
            out.write(data)
        require(copy.read_bytes() == data, 'Evidence mismatch')
        print(copy.name, sha256(data).hexdigest())


def parameter(api, db, sql, ctype, data, error=None):
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare ' + sql)
        buf, size = C.create_string_buffer(data + b'\0\0'), L(len(data))
        target = -9 if ctype == WIDE else 12
        api.ok(api.bindparam(st, 1, 1, ctype, target, 256, 0, buf, len(buf), C.byref(size)), 'Bind parameter')
        rc = api.execute(st)
        if error:
            api.expect_state(st, rc, error)
        else:
            api.ok(rc, 'Execute ' + sql)
            count = L(-1)
            api.ok(api.count(st, C.byref(count)), 'SQLRowCount')
            require(count.value == 1, 'Expected one changed row')


def bound(api, db, sql, ctype, data):
    term = b'\0\0' if ctype == WIDE else b'\0'
    capacity = len(data) + len(term)
    buf = C.create_string_buffer(b'\xa5' * capacity + GUARD, capacity + len(GUARD))
    with api.handle(3, db) as st:
        api.query(st, sql)
        size = L(-99)
        api.ok(api.bind(st, 1, ctype, buf, capacity, C.byref(size)), 'Bind column')
        api.ok(api.fetch(st), 'Fetch bound column')
        require(size.value == len(data) and buf.raw == data + term + GUARD,
                f'Bound data, length or guard {size.value} {buf.raw.hex()} vs {data.hex()}')
        api.ok(api.fetch(st), 'One row only', (100,))


def chunks(api, db, sql, text, ctype):
    codec, term, budget = ('utf-16le', b'\0\0', 6) if ctype == WIDE else ('utf-8', b'\0', 5)
    capacity = budget + len(term)
    with api.handle(3, db) as st:
        api.query(st, sql)
        api.ok(api.fetch(st), 'Fetch chunks')
        buf, size = C.create_string_buffer(capacity + len(GUARD)), L()
        # Compute each expected boundary from whole scalars, including NUL.
        while True:
            buf.raw = b'\xa5' * len(buf)
            size.value = -99
            rc = api.getdata(st, 1, ctype, buf, capacity, C.byref(size))
            remaining = len(text.encode(codec))
            part = b''
            for char in text:
                if len(part) + len(char.encode(codec)) > budget:
                    break
                part += char.encode(codec)
            if len(part) < remaining:
                api.expect_state(st, rc, '01004')
            else:
                api.ok(rc, 'Final chunk')
            require(size.value == remaining and buf.raw.startswith(part + term) and buf.raw[capacity:] == GUARD,
                    f'Chunk type={ctype} bytes={size.value}/{remaining} {buf.raw.hex()} vs {part.hex()}')
            if rc == 0:
                break
            require(part, 'No progress')
            text = text[len(part.decode(codec)):]
        api.ok(api.getdata(st, 1, ctype, buf, capacity, C.byref(size)), 'End of data', (100,))
        require(buf.raw[capacity:] == GUARD, 'End guard')


def result(api, db, sql):
    with api.handle(3, db) as st:
        api.query(st, sql)
        return [v for v, in api.rows(st, 1)]


def canonical_search(api, db):
    # Unicode 16 D145, canonical caseless matching. Equality is binary
    # after normalization on both sides. Keep the versioned collation
    # and raw LIKE independent so an implicit change cannot pass here.
    def key(expr):
        return f'cis_nfd_u16_0(cis_casefold_u16_0(cis_nfd_u16_0({expr})))'

    cases = (
        ('ĐIỆN', 'Điê\u0323n', True), ('ĐIỆN', 'điên', False),
        ('É', 'e\u0301', True), ('Ё', 'е\u0308', True),
        ('Ё', 'е', False), ('İ', 'i', False), ('I', 'ı', False),
        # U+0345 must reorder before it folds to a spacing iota.
        ('α\u0345\u0301', 'ΆΙ', True), ('α\u0345\u0301', 'ΑΊ', False),
        ('Ａ', 'a', False), ('A', 'А', False), ('é\0B', 'E\u0301\0c', False),
    )
    for left, right, match in cases:
        a, b = literal(left), literal(right)
        sql = (f'SELECT ({a}={b} COLLATE CIS_NOCASE_U16_0) || cis_like_u16_0({a},{b}) || '
               f'(cis_nfc_u16_0({a})=cis_nfc_u16_0({b})) || ({key(a)}={key(b)} COLLATE BINARY)')
        require(result(api, db, sql) == ['000' + str(int(match))],
                f'Canonical caseless {ascii(left)} / {ascii(right)}')
    print('PASS canonical caseless matching', len(cases), 'pairs')


def search(api, db):
    canonical_search(api, db)
    for left, right, folded, canonical in PAIRS:
        a, b = literal(left), literal(right)
        sql = (f'SELECT ({a}={b} COLLATE CIS_NOCASE_U16_0) || cis_like_u16_0({a},{b}) || '
               f'(cis_casefold_u16_0({a})=cis_casefold_u16_0({b})) || '
               f'(cis_nfc_u16_0({a})=cis_nfc_u16_0({b})) || (cis_nfd_u16_0({a})=cis_nfd_u16_0({b}))')
        require(result(api, db, sql) == [str(int(folded))*3 + str(int(canonical))*2],
                f'Comparison {ascii(left)} / {ascii(right)}')
    require(result(api, db, "SELECT ('A' LIKE 'a') || (" + literal('Ё') + " LIKE " + literal('ё') + ")") == ['10'],
            'Built-in LIKE changed')
    sql = ' UNION ALL '.join(f'SELECT {literal(v)} AS v' for v in ('Ω', 'ß', 'Б', 'Z', 'a', 'ss'))
    expected = ['a', 'ss', 'ß', 'Z', 'Ω', 'Б']
    require(result(api, db, f'SELECT hex(v) FROM ({sql}) ORDER BY v COLLATE CIS_NOCASE_U16_0, v COLLATE BINARY')
            == [v.encode().hex().upper() for v in expected], 'Fold order and binary tie break')


def metadata(api, lib, db, name):
    # The identifiers contain actual script characters, never an interpolated user string.
    table, column = 'T' + name, 'C' + name
    api.sql(db, f'CREATE TABLE "{table}"("{column}" TEXT)')
    tables = getattr(lib, 'SQLTables' + api.mode)
    tables.argtypes, tables.restype = [P] + [P, S]*4, S
    for fn, col, expected in ((tables, 3, table), (api.columns, 4, column)):
        with api.handle(3, db) as st:
            api.ok(fn(st, None, 0, None, 0, api.inbuf(table), -3, None, 0), 'List ' + table)
            api.ok(api.fetch(st), 'Find ' + table)
            buf, size = C.create_string_buffer(256), L(-1)
            api.ok(api.getdata(st, col, WIDE, buf, len(buf), C.byref(size)), 'Read identifier')
            encoded = expected.encode('utf-16le')
            require(size.value == len(encoded) and buf.raw.startswith(encoded+b'\0\0'), 'Identifier ' + expected)
            api.ok(api.fetch(st), 'Exactly one match', (100,))
    with api.handle(3, db) as st:
        missing = 'Missing' + name
        api.ok(api.exec(st, api.inbuf(f'SELECT * FROM "{missing}"'), -3), 'Missing table', (-1,))
        msg, size = C.create_string_buffer(2048), S()
        api.ok(api.rec(3, st, 1, C.create_string_buffer(6*api.unit), C.byref(I()), msg, 1024, C.byref(size)),
               'Read diagnostic')
        encoded = msg.raw[:size.value * api.unit]
        require(missing in encoded.decode(api.encoding), f'Diagnostic {missing} {encoded.hex()}')


def wide_interfaces(api, lib, db):
    """Check metadata units, catalog identifiers and exact SQL translation."""
    column = 'X🔌列'
    raw = api.encode(column)
    buf, small, large = C.create_string_buffer(512), S(), I()
    native = lib.SQLNativeSqlW
    native.argtypes, native.restype = [P, P, I, P, I, P], S
    query = 'SELECT 1 AS "' + column + '"'
    units = len(api.encode(query)) // 2
    api.ok(native(db, api.inbuf(query + 'unused'), units, buf, 256, C.byref(large)), 'Native SQL')
    require(large.value == units and buf.raw.startswith(api.encode(query) + b'\0\0'), 'Native SQL units')
    with api.handle(3, db) as st:
        api.query(st, query)
        api.ok(api.describe(st, 1, buf, 256, C.byref(small), None, None, None, None), 'Describe')
        require(small.value == len(raw)//2 and buf.raw.startswith(raw + b'\0\0'), 'Describe units')
        buf.raw = b'X'*512
        api.ok(api.attr3(st, 1, 1011, buf, 512, C.byref(small), None), 'Column name')
        require(small.value == len(raw) and buf.raw.startswith(raw + b'\0\0'), 'Attribute bytes')
        desc = P()
        api.ok(api.stmtattr(st, 10012, C.byref(desc), 0, None), 'IRD')
        buf.raw = b'X'*512
        api.ok(api.field(desc, 1, 1011, buf, 512, C.byref(large)), 'IRD name')
        require(large.value == len(raw) and buf.raw.startswith(raw + b'\0\0'), 'Descriptor bytes')
        api.ok(api.fetchscroll(st, 1, 0), 'Fetch next')
        api.ok(api.fetchscroll(st, 1, 0), 'Exhausted', (100,))
    with api.handle(3, db) as st:
        api.ok(api.exec(st, api.inbuf('SELECT * FROM "' + column + '"'), -3), 'Missing', (-1,))
        api.ok(api.diag(3, st, 1, 6, buf, 512, C.byref(small)), 'Diagnostic field')
        require(small.value % 2 == 0 and column in buf.raw[:small.value].decode(api.encoding),
                'Diagnostic field bytes')

    parent, child, index = '親𠀀', 'Дочерняя🔌', '索引Ω'
    api.sql(db, f'CREATE TABLE "{parent}"("{column}" INTEGER PRIMARY KEY)')
    api.sql(db, f'CREATE TABLE "{child}"(fk INTEGER REFERENCES "{parent}"("{column}"))')
    api.sql(db, f'CREATE INDEX "{index}" ON "{child}"(fk)')
    def table(name):
        return [None, 0, None, 0, api.inbuf(name), -3]
    for fn, args, extra, pos, expected in (
            (lib.SQLPrimaryKeysW, table(parent), [], 4, column),
            (lib.SQLForeignKeysW, table(parent) + table(child), [], 7, child),
            (lib.SQLStatisticsW, table(child), [1, 1], 6, index)):
        fn.argtypes = [P] + [P, S]*(len(args)//2) + [C.c_ushort]*len(extra)
        fn.restype = S
        with api.handle(3, db) as st:
            rc = fn(st, *args, *extra)
            if rc != 0:
                state, msg = C.create_string_buffer(12), C.create_string_buffer(1024)
                diag = api.rec(3, st, 1, state, C.byref(I()), msg, 512, C.byref(small))
                detail = (state.raw.decode(api.encoding).rstrip('\0'),
                          msg.raw.decode(api.encoding, errors='replace').rstrip('\0'))
                api.ok(rc, f'{fn.__name__} diagnostic rc={diag}, {detail!a}')
            names = []
            while True:
                rc = api.fetch(st)
                if rc == 100:
                    break
                api.ok(rc, 'Catalog row')
                size = L()
                api.ok(api.getdata(st, pos, WIDE, buf, len(buf), C.byref(size)), 'Catalog field')
                if size.value >= 0:
                    names.append(buf.raw[:size.value].decode(api.encoding))
            require(expected in names, f'{fn.__name__} {names!a} missing {expected!a}')


def streamed(api, db):
    text = 'A🔌𠀀\0a\u0301終'
    for kind, target, codec in ((CHAR, -1, 'utf-8'), (WIDE, -10, 'utf-16le')):
        raw = text.encode(codec)
        with api.handle(3, db) as st:
            api.ok(api.prepare(st, api.inbuf('SELECT hex(?)'), -3), 'Prepare stream')
            token, actual, size = I(1), P(), L(-100 - len(raw))
            api.ok(api.bindparam(st, 1, 1, kind, target, 0, 0, C.byref(token), 0, C.byref(size)), 'Bind stream')
            api.ok(api.execute(st), 'Start stream', (99,))
            api.ok(api.paramdata(st, C.byref(actual)), 'Request stream', (99,))
            require(actual.value == C.addressof(token), 'Wrong parameter token')
            for i in range(len(raw)):
                api.ok(api.putdata(st, raw[i:i+1], 1), 'Stream one byte')
            api.ok(api.paramdata(st, C.byref(actual)), 'Finish stream')
            require(api.rows(st, 1) == [(text.encode().hex().upper(),)], 'Stream mismatch')


def invalid(api, db):
    for raw, state in ((b'\x00\xd8', '22018'), (b'\0\0\0\xdc', '22018'), (b'x', 'HY090')):
        parameter(api, db, "INSERT INTO parts VALUES('bad', ?)", WIDE, raw, state)
    require(result(api, db, "SELECT count(*) FROM parts WHERE tag='bad'") == ['0'], 'Invalid input written')
    for malformed in ('C080', 'EDA080', 'F09F92', 'F4908080'):
        with api.handle(3, db) as st:
            api.query(st, f"SELECT CAST(X'{malformed}' AS TEXT)")
            api.ok(api.fetch(st), 'Fetch malformed')
            buf, size = C.create_string_buffer(GUARD, len(GUARD)), L(-99)
            api.expect_state(st, api.getdata(st, 1, WIDE, buf, len(buf), C.byref(size)), '22018')
            require(buf.raw == GUARD and size.value == -99, 'Failed conversion changed output')
            api.ok(api.getdata(st, 1, -2, buf, len(buf), C.byref(size)), 'Binary recovery')
            require(buf.raw[:size.value] == bytes.fromhex(malformed), 'Binary recovery changed bytes')


def exercise(api, lib, db, unicode_sql):
    api.sql(db, SCHEMA)
    for key, text in SAMPLES.items():
        try:
            tag = quote(key)
            raw, wide = text.encode(), text.encode('utf-16le')
            insert = f'INSERT INTO parts VALUES({tag},?)'
            query = f'SELECT value FROM parts WHERE tag={tag}'
            parameter(api, db, insert, WIDE, wide)
            bound(api, db, query, CHAR, raw)
            parameter(api, db, f'UPDATE parts SET value=? WHERE tag={tag}', CHAR, raw + b'!')
            bound(api, db, query, WIDE, wide + b'!\0')
            parameter(api, db, f'UPDATE parts SET value=? WHERE tag={tag}', CHAR, raw)
            bound(api, db, query, WIDE, wide)
            for kind in (WIDE, CHAR):
                chunks(api, db, query, text, kind)
            val = quote(text) if unicode_sql and '\0' not in text else literal(text)
            pattern = text.replace('!', '!!').replace('%', '!%').replace('_', '!_')
            sql = (f'SELECT tag FROM parts WHERE tag={tag} AND value={val} COLLATE BINARY '
                   f"AND cis_like_u16_0({literal('%'+pattern+'%')}, value, '!')")
            require(result(api, db, sql) == [key], 'Literal, equality or LIKE')
        except Exception as exc:
            raise RuntimeError(f'Case {key} {ascii(text)}') from exc
    expected = sorted(SAMPLES, key=lambda k: (SAMPLES[k].encode(), k))
    require(result(api, db, 'SELECT tag FROM parts ORDER BY value COLLATE BINARY, tag') == expected, 'Order')
    require(result(api, db, "SELECT NULL UNION ALL SELECT value FROM parts WHERE tag='empty'") == [None, ''],
            'NULL and empty text')
    search(api, db)
    streamed(api, db)
    invalid(api, db)
    if unicode_sql:
        wide_interfaces(api, lib, db)
        for i, text in enumerate(SAMPLES.values()):
            if text and '\0' not in text and not any(ch in text for ch in '"%_'):
                metadata(api, lib, db, str(i) + text)
        metadata(api, lib, db, '𠀀🔌')


@contextmanager
def profile(directory, dll, path, legacy=False):
    if os.name == 'nt':
        import winreg
        from test_windows_odbc import ODBC_INI, user_dsn
        with user_dsn(winreg, path, dll, int(legacy), 0, 0) as name:
            print('Temporary User DSN', name, flush=True)
            yield name
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name):
                raise RuntimeError('Temporary DSN remains')
        except FileNotFoundError:
            pass
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + r'\ODBC Data Sources') as key:
            try:
                winreg.QueryValueEx(key, name)
            except FileNotFoundError:
                print('Removed', name, flush=True)
            else:
                raise RuntimeError('Temporary DSN listing remains')
    else:
        name = directory.name
        ini = directory / '.odbc.ini'
        ini.write_text(f'[{name}]\nDriver={dll}\nDatabase={path}\nNoCreat=1\n', encoding='utf-8')
        with patch.dict(os.environ, HOME=str(directory), ODBCSYSINI=str(directory),
                        ODBCINI=str(ini), ODBCINSTINI='odbcinst.ini'):
            yield name


def run(folder, dll, manager, evidence=None):
    for direct, mode in ((True, 'W'), (False, 'W'), (False, 'A')):
        lib = dll if direct else manager
        module = C.WinDLL(str(lib)) if os.name == 'nt' else C.CDLL(str(lib))
        api = CursorAPI(module, mode, direct)
        if mode == 'A':
            api.encoding = 'mbcs' if os.name == 'nt' else 'utf-8'
        for step in (0, 1):
            label = ('Direct' if direct else 'Manager') + mode + str(step)
            directory = folder / label
            directory.mkdir()
            # The A completed string is checked separately by the ANSI probe.
            path = directory / ('ascii.db' if mode == 'A' and step else PATH)
            path.touch()
            unicode_sql = mode == 'W'
            print('RUN', label, 'Unicode SQL' if unicode_sql else 'ASCII SQL with Unicode data', flush=True)
            with profile(directory, dll, path) as name:
                # SQLConnect uses the profile's StepAPI=0. The second route requests streaming.
                connect = f'DSN={name};StepAPI=1;' if step else name
                with api.opened(connect, login=not step) as db:
                    if step:
                        require('StepAPI=1' in api.completed.split(';'), 'Missing StepAPI')
                        if unicode_sql:
                            require(PATH in api.completed, 'Completed path')
                    if os.name == 'nt':
                        from test_windows_international import loaded_driver
                        loaded_driver(dll)
                    exercise(api, module, db, unicode_sql)
            verify_rows(path, SAMPLES, evidence)
            print('PASS', label, len(SAMPLES), 'samples', len(PAIRS), 'comparison pairs', flush=True)


def ansi_boundaries(api, name, filename, full):
    """Byte counts exclude the terminator. Short calls must end on a complete scalar."""
    text = f'DSN={name};'.encode()
    start = full.index(filename.encode())
    cuts = {0, 1, len(full), len(full) + 1}
    for marker in ('К', '電', '🔌'):
        first = full.index(marker.encode(), start)
        cuts.update(first + 1 + i for i in range(len(marker.encode()) + 1))
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
        with api.handle(2, env) as db:
            size = S(-1)
            api.expect_state(db, api.connect(db, None, text + b'Description=\x80;', -3,
                                             None, 0, C.byref(size), 0), '22018', kind=2)
            for capacity in [None, *sorted(cuts)]:
                n = capacity or 0
                buf = C.create_string_buffer(b'\xa5' * (n + 8), n + 8)
                size.value = -1
                rc = api.connect(db, None, text, len(text), None if capacity is None else buf,
                                 n, C.byref(size), 0)
                try:
                    if capacity is not None and capacity <= len(full):
                        api.expect_state(db, rc, '01004', kind=2)
                    else:
                        api.ok(rc, 'Complete or length-only connection')
                    require(size.value == len(full), f'Length {size.value} at capacity {capacity}')
                    prefix = full[:max(0, n-1)].decode('utf-8', 'ignore').encode()
                    require(buf.raw[n:] == GUARD and (not n or buf.raw.startswith(prefix + b'\0')),
                            f'Connection output at capacity {capacity}')
                finally:
                    if rc in (0, 1):
                        api.ok(api.disconnect(db), 'Disconnect')


def ansi_statements(api, db):
    value = '🔌 Кітап 𠀀'
    query = f"SELECT hex('{value}')".encode()
    for prepared in (False, True):
        with api.handle(3, db) as st:
            call = api.prepare if prepared else api.exec
            for invalid in (b'\x80', b'\xc0\xaf', b'\xed\xa0\x80', b'\xf4\x90\x80\x80', b'\xf0\x90'):
                sql = b"SELECT '" + invalid + b"'"
                api.expect_state(st, call(st, sql, len(sql)), '22018')
            api.ok(call(st, query + b' ignored', len(query)), 'Exact UTF-8 byte count')
            if prepared:
                api.ok(api.execute(st), 'Execute prepared UTF-8')
            require(api.rows(st, 1) == [(value.encode().hex().upper(),)], 'Wrong explicit length or recovery')


def ansi_probe(folder, dll, manager):
    """Strict Linux probes. Report every mismatch even if a prior input was corrupted."""
    api = CursorAPI(C.CDLL(str(manager)), 'A', False)
    api.encoding = 'utf-8'
    failures = []
    for index, filename in enumerate(('ascii.db', 'Кітап 電子.db', PATH)):
        directory = folder / f'Ansi{index}'
        directory.mkdir()
        path = directory / filename
        path.touch()
        with profile(directory, dll, path) as name, api.handle(1) as env:
            api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
            with api.handle(2, env) as db:
                out, size = C.create_string_buffer(4096), S()
                api.ok(api.connect(db, None, api.inbuf(f'DSN={name};'), -3, out, len(out), C.byref(size), 0),
                       'SQLDriverConnectA')
                try:
                    same = filename.encode() in out.value
                    print('SQLDriverConnectA', ascii(filename), 'path', same, 'reported', size.value,
                          'bytes', len(out.value))
                    if not same or size.value != len(out.value):
                        failures.append('completed ' + ascii(filename))
                    if index == 0:
                        for value in ('ASCII', 'Ё', '日本', '𠀀', '🔌', 'К👩\u200d🔧'):
                            expected = value.encode().hex().upper()
                            actual = result(api, db, 'SELECT hex(' + quote(value) + ')')
                            print('SQLExecDirectA', ascii(value), 'expected', expected, 'got', actual)
                            if actual != [expected]:
                                failures.append('literal ' + ascii(value))
                finally:
                    api.ok(api.disconnect(db), 'Disconnect')
                if index == 2 and not failures:
                    ansi_boundaries(api, name, filename, out.value)
        if index == 0 and not failures:
            with api.opened(name, login=True) as db:
                ansi_statements(api, db)
    require(not failures, 'ANSI mismatches ' + ', '.join(failures))


def main():
    import locale
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument('--linux', type=Path, help='Verified extracted CIS package')
    source.add_argument('--demo', type=Path, help='Create a new synthetic SQLite catalogue')
    ap.add_argument('--ansi-probe', action='store_true', help='Strict Linux ANSI literal and path probe')
    ap.add_argument('--system-manager', action='store_true', help='Use system libodbc.so.2 for the probe')
    args = ap.parse_args()
    if args.demo:
        if args.ansi_probe or args.system_manager:
            ap.error('Use --linux for ODBC probes')
        demo(args.demo)
        print('PASS demo', len(SAMPLES))
        return
    if not sys.platform.startswith('linux') or (args.system_manager and not args.ansi_probe):
        ap.error('Use Linux, and --ansi-probe for the system manager')
    package = args.linux.resolve()
    driver, = package.glob('sqlite3odbc-cis-*.so')
    manager = 'libodbc.so.2' if args.system_manager else package / 'libodbc.so.2'
    print('LC_CTYPE', locale.setlocale(locale.LC_CTYPE), 'codec', locale.getencoding())
    C.CDLL(str(manager))
    loaded, = {Path(line.split(None, 5)[-1]) for line in Path('/proc/self/maps').read_text().splitlines()
               if Path(line.split(None, 5)[-1]).name.startswith('libodbc.so.2')}
    if args.system_manager:
        require(loaded != (package / 'libodbc.so.2').resolve(), 'System probe loaded package manager')
    else:
        require(loaded == manager.resolve(), 'Unexpected manager')
    for file in (driver, loaded):
        print(file.name, sha256(file.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory(prefix='cis-intl-') as tmp:
        (ansi_probe if args.ansi_probe else run)(Path(tmp), driver, manager)
    if args.ansi_probe:
        print('PASS ANSI probe')
    else:
        print('PASS international parameter and wide SQL tests')
        print('Separate --ansi-probe required for ANSI SQL literals and completed Unicode paths')


if __name__ == '__main__':
    main()
