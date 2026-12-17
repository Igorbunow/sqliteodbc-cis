"""Check type catalog consistency and GUID escapes through ANSI and wide entry points."""
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback
from uuid import UUID

from test_windows_odbc import DRIVER, ODBC_INST, ODBC, P, S, L, require, textbuf, user_dsn

ROOT = Path(__file__).resolve().parent
GUID = 'FEDCBA98-7654-ABCD-9876-0123456789AB'


def checks(api, h, mode, note, longnames=False):
    for kind in (56, 62, 70, 122, 125, 126, 54, 61, 173):
        mask, length = C.c_uint32(), S()
        api.ok(api.info[mode](h, kind, C.byref(mask), 4, C.byref(length)), 2, h, 'SQLGetInfo')
        note(mode, kind, hex(mask.value), length.value)
        require(length.value == 4 and bool(mask.value & 0x1000000) == (kind not in (54, 61)),
                'GUID capability')
        if kind == 173:
            require(mask.value == 0x1e00301, 'GUID source mask')
    note('PASS masks', mode)

    def cv(expr):
        return '{fn CONVERT(' + expr + ', SQL_GUID)}'

    query = 'SELECT ' + cv("'" + GUID + "'")
    native = getattr(C.WinDLL('odbc32.dll'), 'SQLNativeSql' + mode)
    native.argtypes = [P, P, C.c_int32, P, C.c_int32, C.POINTER(C.c_int32)]
    native.restype = S
    out = C.create_unicode_buffer(512) if mode == 'W' else C.create_string_buffer(512)
    length = C.c_int32()
    api.ok(native(h, textbuf(query, mode), -3, out, len(out), C.byref(length)), 2, h, 'Native SQL')
    translated = out.value if mode == 'W' else out.value.decode('ascii')
    note('Native SQL', translated)
    require('cis_cv(' in translated and 'SQL_GUID' not in translated, 'Missing GUID rewrite')
    api.value(h, translated, GUID.lower().encode(), mode=mode)
    api.value(h, query, GUID.lower().encode(), mode=mode)
    api.value(h, query, UUID(GUID).bytes_le, -11, mode=mode)
    api.value(h, 'SELECT ' + cv('NULL'), None, mode=mode)
    api.value(h, 'SELECT ' + cv("substr('x," + GUID + "',3)"), GUID.lower().encode(), mode=mode)
    api.value(h, 'SELECT {fn CONVERT(' + query[7:] + ', SQL_VARCHAR)}', GUID.lower().encode(), mode=mode)
    api.value(h, 'SELECT {fn CONVERT(42, SQL_INTEGER)}', b'42', mode=mode)
    note('PASS results', mode)

    with api.handle(3, h) as st:
        api.ok(api.prepare[mode](st, textbuf('SELECT ' + cv('?'), mode), -3), 3, st, 'Prepare')
        raw, size = C.create_string_buffer(GUID.encode()), L(36)
        api.ok(api.param(st, 1, 1, 1, 12, 36, 0, raw, 37, C.byref(size)), 3, st, 'Bind')
        api.ok(api.execute(st), 3, st, 'Execute')
        api.data(st, 1, 1, GUID.lower().encode())
    note('PASS parameter', mode)

    for expr in ("'bad'", "'" + GUID.replace('-', '_') + "'", "'Z" + GUID[1:] + "'",
                 "'" + GUID + "'||char(0)", "CAST('" + GUID + "' AS BLOB)", '123'):
        with api.handle(3, h) as st:
            rc = api.direct[mode](st, textbuf('SELECT ' + cv(expr), mode), -3)
            if rc in (0, 1):
                rc = api.fetch(st)
            diag = api.diagnostics(3, st)
            note('Reject', expr, rc, diag)
            require(rc == -1 and any('invalid ODBC CONVERT input' in x[2] for x in diag),
                    'Expected conversion error')
    api.value(h, query, GUID.lower().encode(), mode=mode)
    note('PASS rejection and recovery', mode)
    typeinfo = getattr(C.WinDLL('odbc32.dll'), 'SQLGetTypeInfo' + mode)
    typeinfo.argtypes, typeinfo.restype = [P, S], S
    for target in (-11, 0):
        with api.handle(3, h) as st:
            api.ok(typeinfo(st, target), 3, st, 'SQLGetTypeInfo')

            def field(col):
                buf, size = C.create_string_buffer(64), L()
                api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Type field')
                return None if size.value == -1 else buf.value

            codes = []
            while True:
                rc = api.fetch(st)
                if rc == 100:
                    break
                api.ok(rc, 3, st, 'Type row')
                name, code = field(1), int(field(2))
                codes.append(code)
                if code == -11:
                    meta = tuple(field(i) for i in (3, 4, 5, 6, 16, 17, 18))
                    require(name == b'guid' and meta == (b'36', b"'", b"'", None, b'-11', None, None),
                            f'Unexpected GUID metadata {name} {meta}')
            note(mode, 'Type codes', codes)
            require(codes.count(-11) == 1 and (codes == [-11] if target else 12 in codes),
                    'Missing, duplicate or unfiltered GUID')
    note('PASS type info', mode)

    literal = "{GuId '" + GUID + "'}"
    sql = "SELECT " + literal
    api.ok(native(h, textbuf(sql, mode), -3, out, len(out), C.byref(length)), 2, h, 'GUID SQL')
    result = out.value if mode == 'W' else out.value.decode('ascii')
    require(result == "SELECT '" + GUID.lower() + "'", result)
    api.value(h, sql, UUID(GUID).bytes_le, -11, mode=mode)
    api.value(h, 'SELECT ' + cv(literal), GUID.lower().encode(), mode=mode)
    api.value(h, "SELECT '{guid ''bad''}' /* {guid 'bad'} */", b"{guid 'bad'}", mode=mode)
    for bad in ("{guid 'bad'}", "{guid '" + GUID + "' extra}", "{guid ?}",
                "{guid '" + GUID + "'", cv("{guid 'bad'}"), "{guid '" + GUID[:-1] + "X'}"):
        sql = 'SELECT ' + bad
        rc = native(h, textbuf(sql, mode), -3, out, len(out), C.byref(length))
        require(rc == -1, f'Native SQL accepted {bad}')
        with api.handle(3, h) as st:
            rc = api.direct[mode](st, textbuf(sql, mode), -3)
            diag = api.diagnostics(3, st)
            require(rc == -1 and any('invalid ODBC GUID literal' in x[2] for x in diag),
                    f'Expected literal error {bad} {diag}')
    api.value(h, 'SELECT ' + literal, GUID.lower().encode(), mode=mode)
    note('PASS GUID literals and recovery', mode)
    set_attr = getattr(C.WinDLL('odbc32.dll'), 'SQLSetStmtAttr' + mode)
    set_attr.argtypes, set_attr.restype = [P, C.c_int32, P, C.c_int32], S
    with api.handle(3, h) as st:
        api.ok(set_attr(st, 2, P(1), 0), 3, st, 'NOSCAN on')
        rc = api.direct[mode](st, textbuf('SELECT ' + literal, mode), -3)
        require(rc == -1, 'NOSCAN translated GUID')
        api.ok(set_attr(st, 2, P(0), 0), 3, st, 'NOSCAN off')
        api.exec(st, 'SELECT ' + literal, mode)
        api.data(st, 1, 1, GUID.lower().encode())
    note('PASS GUID NOSCAN', mode)
    def catalog(target):
        rows = []
        with api.handle(3, h) as st:
            api.ok(typeinfo(st, target), 3, st, 'Type catalog')
            while True:
                rc = api.fetch(st)
                if rc == 100:
                    break
                api.ok(rc, 3, st, 'Fetch type')
                row = []
                for col in range(1, 20):
                    buf, size = C.create_string_buffer(256), L()
                    api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Read type')
                    row.append(None if size.value == -1 else buf.value)
                rows.append(tuple(row))
        return rows

    full = catalog(0)
    codes = [int(row[1]) for row in full]
    require(codes == sorted(codes), 'Catalog order')
    for code in sorted(set(codes) | {-2}):
        filtered = catalog(code)
        expected = [row for row in full if int(row[1]) == code]
        note(mode, code, 'all', [r[0] for r in expected], 'filtered', [r[0] for r in filtered])
        require(filtered == expected, f'Filtered type mismatch {code}')
    binary = catalog(-2)
    require(len(binary) == 1 and binary[0][:6] == (b'blob', b'-2', b'255', b"X'", b"'", None),
            'SQL_BINARY metadata')
    api.value(h, 'SELECT ' + binary[0][3].decode() + '410042' + binary[0][4].decode(),
              bytes((65, 0, 66)), -2, mode=mode)
    note('PASS TYPE CATALOG', mode, len(full), 'rows', len(set(codes)), 'types')
    with api.handle(3, h) as st:
        api.exec(st, 'CREATE TEMP TABLE case_probe(t VARCHAR(12), i INTEGER, b BLOB)', mode)
    with api.handle(3, h) as st:
        api.exec(st, "INSERT INTO case_probe VALUES('Alpha',1,X'410042')", mode)
    api.value(h, "SELECT count(*) FROM case_probe WHERE t='alpha'", b'0', mode=mode)
    api.value(h, "SELECT count(*) FROM case_probe WHERE t='alpha' COLLATE NOCASE", b'1', mode=mode)
    with api.handle(3, h) as st:
        api.exec(st, 'SELECT t,i,b FROM case_probe', mode)
        for col, expected_flag in enumerate((1, 0, 0), 1):
            flag, size = L(0), S()
            api.ok(api.colattr[mode](st, col, 12, None, 0, C.byref(size), C.byref(flag)),
                   3, st, 'Column case sensitivity')
            require(flag.value == expected_flag, f'Column {col} sensitivity {flag.value}')
    mismatches = []
    for row in full:
        code = int(row[1])
        character = code in (1, 12, -1, -8, -9, -10)
        numeric = code in (-6, -5, 4, 5, 6, 8)
        expected_flags = (b'1' if character else b'0', b'0' if numeric else None)
        if (row[7], row[11]) != expected_flags:
            mismatches.append((row[0], row[7], row[11]))
    require(not mismatches, f'CASE_SENSITIVE / AUTO_UNIQUE_VALUE mismatch {mismatches}')
    note('PASS TYPE FLAGS', mode, len(full))
    dm = C.WinDLL('odbc32.dll')
    attr = getattr(dm, 'SQLGetStmtAttr' + mode)
    attr.argtypes, attr.restype = [P, C.c_int32, P, C.c_int32, P], S
    field = getattr(dm, 'SQLGetDescField' + mode)
    field.argtypes, field.restype = [P, S, S, P, C.c_int32, P], S
    with api.handle(3, h) as st:
        api.exec(st, 'CREATE TEMP TABLE sign_probe(r REAL, f FLOAT, d DOUBLE, n NUMERIC, '
                 'i INTEGER, u INTEGER UNSIGNED, b BIGINT, t VARCHAR(8))', mode)
    with api.handle(3, h) as st:
        api.exec(st, "INSERT INTO sign_probe VALUES(-1.5,-2.5,-3.5,-4.5,-5,6,-7,'text')", mode)
    with api.handle(3, h) as st:
        api.exec(st, 'SELECT * FROM sign_probe', mode)
        ird = P()
        api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'IRD')
        differences = []
        for col, expected in enumerate((0, 0, 0, 0, 0, 1, 0, 1), 1):
            column, record = L(0), S(-1)
            api.ok(api.colattr[mode](st, col, 8, None, 0, None, C.byref(column)), 3, st, 'Unsigned')
            api.ok(field(ird, col, 8, C.byref(record), C.sizeof(record), None), 4, ird, 'IRD unsigned')
            if column.value != expected or record.value != expected:
                differences.append((col, expected, column.value, record.value))
        require(not differences, f'Column, expected, SQLColAttribute, IRD: {differences}')
        api.ok(api.fetch(st), 3, st, 'Fetch signed values')
        for col, expected in enumerate((-1.5, -2.5, -3.5, -4.5), 1):
            value, size = C.c_double(), L()
            api.ok(api.get(st, col, 99, C.byref(value), C.sizeof(value), C.byref(size)), 3, st, 'Default double')
            require(size.value == 8 and value.value == expected, f'Default numeric value {col}')
    note('PASS RESULT SIGN', mode)
    with api.handle(3, h) as st:
        api.exec(st, 'SELECT t AS source, i+1 AS t, upper(t) AS folded, 42 AS answer, '
                 'b AS "blob.alias", t FROM case_probe', mode)
        ird = P()
        api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'IRD')
        differences = []
        for col, (label, origin) in enumerate((('source', 't'), ('t', ''), ('folded', ''),
                                                ('answer', ''), ('blob.alias', 'b'), ('case_probe.t' if longnames else 't', 't')), 1):
            for key, expected in ((22, origin), (23, 'case_probe' if origin else ''), (18, label)):
                expected = expected.encode() if mode == 'A' else expected
                buf = textbuf('?' * 128, mode)
                length = S(-1)
                api.ok(api.colattr[mode](st, col, key, buf, C.sizeof(buf), C.byref(length), None),
                       3, st, 'Column source')
                column = buf.value
                buf = textbuf('?' * 128, mode)
                api.ok(field(ird, col, key, buf, C.sizeof(buf), None), 4, ird, 'IRD source')
                if column != expected or buf.value != expected:
                    differences.append((col, key, expected, column, buf.value))
        require(not differences, f'Column, field, expected, attribute, IRD: {differences}')
    note('PASS COLUMN ORIGINS', mode)
    with api.handle(3, h) as st:
        api.exec(st, 'CREATE TEMP TABLE dotted("part.value" TEXT, x INTEGER)', mode)
    with api.handle(3, h) as st:
        api.exec(st, """INSERT INTO dotted VALUES ('test', 7)""", mode)
    differences = []
    for projection, names in (
        ('"part.value"', [('dotted.part.value' if longnames else 'part.value', 'part.value')]),
        ('x AS "part.value", "part.value" AS "a.b.c"', [('part.value', 'x'), ('a.b.c', 'part.value')]),
        ('x+1 AS "calc.sum", x', [('calc.sum', ''), ('dotted.x' if longnames else 'x', 'x')]),
    ):
        with api.handle(3, h) as st:
            api.exec(st, 'SELECT ' + projection + ' FROM dotted', mode)
            ird = P()
            api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'IRD')
            for col, (label, origin) in enumerate(names, 1):
                name = textbuf('?' * 64, mode)
                length = S(-1)
                api.ok(api.describe[mode](st, col, name, len(name), C.byref(length), None,
                                          None, None, None), 3, st, 'Describe dotted name')
                expected = label.encode() if mode == 'A' else label
                if name.value != expected or length.value != len(label):
                    differences.append(('describe', expected, name.value, length.value))
                for key, value in ((1011, label), (18, label), (22, origin), (23, 'dotted' if origin else '')):
                    expected = value.encode() if mode == 'A' else value
                    buf = textbuf('?' * 64, mode)
                    api.ok(api.colattr[mode](st, col, key, buf, C.sizeof(buf), C.byref(length), None),
                           3, st, 'Dotted attribute')
                    record = textbuf('?' * 64, mode)
                    api.ok(field(ird, col, key, record, C.sizeof(record), None), 4, ird, 'Dotted IRD')
                    if (buf.value, record.value) != (expected, expected):
                        differences.append((key, expected, buf.value, record.value))
    require(not differences, f'Dotted names: {differences}')
    note('PASS DOTTED NAMES', mode)


def run(folder, note):
    import winreg as reg
    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + chr(92) + DRIVER) as key:
        dll = Path(reg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    note('DLL SHA256', digest)
    manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
    require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    db = folder / 'guid.db'
    sqlite3.connect(db).close()
    api = ODBC()
    with api.handle(1) as env, user_dsn(reg, db, dll, 1, 1, 1) as name:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        for mode in 'AW':
            for option in ("", "ShortNames", "LongNames", "StepAPI"):
                text = f"DSN={name};" + (f"{option}=1;" if option else "")
                note("Testing", mode, option or "default")
                with api.connection(env, name, "SQLDriverConnect"+mode, None, 1, 1, text) as (h, _):
                    checks(api, h, mode, note, option == "LongNames")


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*args):
            print(*args, flush=True)
            print(*args, file=log)
        try:
            run(folder, note)
        except Exception:
            traceback.print_exc(file=log)
            note('FAIL TYPE CATALOG AND GUID')
            sys.exit(1)
        note('PASS TYPE CATALOG AND GUID')
