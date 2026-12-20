"""Check the type catalog, GUIDs and result metadata through both ODBC managers."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback
from uuid import UUID

from test_join_metadata import OPTIONS, WIN, connection, manager, source
from test_windows_odbc import ODBC, P, S, L, require, textbuf

ROOT = Path(__file__).resolve().parent
GUID = 'FEDCBA98-7654-ABCD-9876-0123456789AB'


def output(buffer, mode):
    # Both managers use 16-bit SQLWCHAR even on hosts with 32-bit wchar_t.
    data = bytes(buffer).decode('utf-16le' if mode == 'W' else 'ascii')
    text, sep, _ = data.partition('\0')
    require(sep, 'Missing output terminator')
    return text


def descriptor_functions(dm, mode):
    attr = getattr(dm, 'SQLGetStmtAttr' + mode)
    attr.argtypes, attr.restype = [P, C.c_int32, P, C.c_int32, P], S
    field = getattr(dm, 'SQLGetDescField' + mode)
    field.argtypes, field.restype = [P, S, S, P, C.c_int32, P], S
    return attr, field


def checks(api, h, mode, note, longnames=False):
    dm = manager()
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
    native = getattr(dm, 'SQLNativeSql' + mode)
    native.argtypes = [P, P, C.c_int32, P, C.c_int32, C.POINTER(C.c_int32)]
    native.restype = S
    out = textbuf('?' * 511, mode)
    length = C.c_int32()
    api.ok(native(h, textbuf(query, mode), -3, out, 512, C.byref(length)), 2, h, 'Native SQL')
    translated = output(out, mode)
    require(length.value == len(translated), 'Native SQL length')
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
    typeinfo = getattr(dm, 'SQLGetTypeInfo' + mode)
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
    api.ok(native(h, textbuf(sql, mode), -3, out, 512, C.byref(length)), 2, h, 'GUID SQL')
    result = output(out, mode)
    require(length.value == len(result), 'GUID SQL length')
    require(result == "SELECT '" + GUID.lower() + "'", result)
    api.value(h, sql, UUID(GUID).bytes_le, -11, mode=mode)
    api.value(h, 'SELECT ' + cv(literal), GUID.lower().encode(), mode=mode)
    api.value(h, "SELECT '{guid ''bad''}' /* {guid 'bad'} */", b"{guid 'bad'}", mode=mode)
    for bad in ("{guid 'bad'}", "{guid '" + GUID + "' extra}", "{guid ?}",
                "{guid '" + GUID + "'", cv("{guid 'bad'}"), "{guid '" + GUID[:-1] + "X'}"):
        sql = 'SELECT ' + bad
        rc = native(h, textbuf(sql, mode), -3, out, 512, C.byref(length))
        require(rc == -1, f'Native SQL accepted {bad}')
        with api.handle(3, h) as st:
            rc = api.direct[mode](st, textbuf(sql, mode), -3)
            diag = api.diagnostics(3, st)
            require(rc == -1 and any('invalid ODBC GUID literal' in x[2] for x in diag),
                    f'Expected literal error {bad} {diag}')
    api.value(h, 'SELECT ' + literal, GUID.lower().encode(), mode=mode)
    note('PASS GUID literals and recovery', mode)
    set_attr = getattr(dm, 'SQLSetStmtAttr' + mode)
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
    expected_codes = [-11, -10, -10, -9, -8, -7, -6, -5, -4, -3, -2, -1, -1,
                      1, 4, 5, 6, 8, 8, 12, 91, 92, 93]
    require(codes == expected_codes, f'Unexpected type catalog {codes}')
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
    attr, field = descriptor_functions(dm, mode)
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
                buf = textbuf('?' * 128, mode)
                length = S(-1)
                api.ok(api.colattr[mode](st, col, key, buf, C.sizeof(buf), C.byref(length), None),
                       3, st, 'Column source')
                column = output(buf, mode)
                buf = textbuf('?' * 128, mode)
                api.ok(field(ird, col, key, buf, C.sizeof(buf), None), 4, ird, 'IRD source')
                record = output(buf, mode)
                if column != expected or record != expected:
                    differences.append((col, key, expected, column, record))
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
                api.ok(api.describe[mode](st, col, name, 65, C.byref(length), None,
                                          None, None, None), 3, st, 'Describe dotted name')
                if output(name, mode) != label or length.value != len(label):
                    differences.append(('describe', label, output(name, mode), length.value))
                for key, value in ((1011, label), (18, label), (22, origin), (23, 'dotted' if origin else '')):
                    buf = textbuf('?' * 64, mode)
                    api.ok(api.colattr[mode](st, col, key, buf, C.sizeof(buf), C.byref(length), None),
                           3, st, 'Dotted attribute')
                    record = textbuf('?' * 64, mode)
                    api.ok(field(ird, col, key, record, C.sizeof(record), None), 4, ird, 'Dotted IRD')
                    actual = (output(buf, mode), output(record, mode))
                    if actual != (value, value):
                        differences.append((key, value, *actual))
    require(not differences, f'Dotted names: {differences}')
    note('PASS DOTTED NAMES', mode)


def check_schema(api, h, peer, mode, note, longnames):
    """Reuse one prepared projection and its bindings across changes on a second DBC."""
    dm = manager()
    close, count = dm.SQLCloseCursor, dm.SQLNumResultCols
    close.argtypes, close.restype = [P], S
    count.argtypes, count.restype = [P, C.POINTER(S)], S
    attr, field = descriptor_functions(dm, mode)

    def change(sql):
        with api.handle(3, peer) as other:
            api.exec(other, sql, mode)

    def verify_column(st, ird, col, label, origin, rating):
        name, length = textbuf('?' * 64, mode), S(-1)
        sqltype, nullable = S(), S(-1)
        api.ok(api.describe[mode](st, col, name, 65, C.byref(length), C.byref(sqltype),
                                  None, None, C.byref(nullable)),
               3, st, 'Describe refreshed column')
        require(output(name, mode) == label and length.value == len(label),
                f'Column {col} described as {output(name, mode)!r}, expected {label!r}')
        for key, expected in ((1011, label), (18, label), (22, origin), (23, 'Parts.v1')):
            buf, record = textbuf('?' * 64, mode), textbuf('?' * 64, mode)
            api.ok(api.colattr[mode](st, col, key, buf, C.sizeof(buf), C.byref(length), None),
                   3, st, 'Refreshed attribute')
            api.ok(field(ird, col, key, record, C.sizeof(record), None), 4, ird, 'Refreshed IRD')
            actual = output(buf, mode), output(record, mode)
            require(actual == (expected, expected), f'Column {col} field {key}: {actual} vs {expected}')
        if col == 3:  # SQL_DESC_CONCISE_TYPE and SQL_DESC_NULLABLE
            for key, described, expected in ((2, sqltype.value, rating[0]), (1008, nullable.value, rating[1])):
                attribute, record = L(-99), S(-99)
                api.ok(api.colattr[mode](st, col, key, None, 0, None, C.byref(attribute)),
                       3, st, 'Read refreshed type or nullability')
                api.ok(field(ird, col, key, C.byref(record), C.sizeof(record), None),
                       4, ird, 'Read refreshed IRD type or nullability')
                actual = (described, attribute.value, record.value)
                require(actual == (expected,) * 3, f'Column {col} field {key}: {actual} vs {expected}')

    key = 4294967297
    other_guid = '12345678-CAFE-4239-A012-0123456789AB'
    change('CREATE TABLE "Parts.v1"("part.id" INTEGER PRIMARY KEY, "part.guid" VARCHAR(36), '
           '"part.value" VARCHAR(12))')
    change(f'''INSERT INTO "Parts.v1" VALUES({key},'{GUID}','10k')''')
    with api.handle(3, h) as st:
        sql = 'SELECT *, "part.id" AS "alias.id" FROM "Parts.v1" WHERE "part.id"=?'
        api.ok(api.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'Prepare schema query')
        wanted, wanted_size = C.c_int64(key), L(8)
        api.ok(api.param(st, 1, 1, -25, -5, 19, 0, C.byref(wanted), 8, C.byref(wanted_size)),
               3, st, 'Bind BIGINT parameter')
        ident, guid = C.c_int64(), C.create_string_buffer(16)
        id_size, guid_size = L(), L()
        api.ok(api.bind(st, 1, -25, C.byref(ident), 8, C.byref(id_size)), 3, st, 'Bind BIGINT')
        api.ok(api.bind(st, 2, -11, guid, 16, C.byref(guid_size)), 3, st, 'Bind GUID')

        def probe(phase, columns, value, rating=(12, 1)):
            for hit in (False, True):
                note('Executing', phase, 'row' if hit else 'empty')
                wanted.value = key if hit else 1
                ident.value = id_size.value = guid_size.value = -99
                guid.raw = bytes(16)
                api.ok(api.execute(st), 3, st, 'Reexecute schema query')
                api.ok(api.fetch(st), 3, st, 'Fetch schema query', (0,) if hit else (100,))
                # Streaming results may recompile on the first step, even for zero rows.
                width, ird = S(-1), P()
                api.ok(count(st, C.byref(width)), 3, st, 'Refreshed width')
                require(width.value == 3 + len(columns), f'{phase} width {width.value}')
                api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'Get IRD')
                for col, origin in enumerate(['part.id', 'part.guid', *columns], 1):
                    label = 'Parts.v1.' + origin if longnames else origin
                    verify_column(st, ird, col, label, origin, rating)
                verify_column(st, ird, width.value, 'alias.id', 'part.id', rating)
                if hit:
                    require(id_size.value == 8 and ident.value == key, f'{phase} BIGINT')
                    if value is None:
                        require(guid_size.value == -1, f'{phase} expected NULL GUID')
                    else:
                        require(guid_size.value == 16 and guid.raw == UUID(value).bytes_le,
                                f'{phase} GUID {guid.raw.hex()} length {guid_size.value}')
                    for col, expected in enumerate([*columns.values(), str(key)], 3):
                        buf, size = C.create_string_buffer(32), L(-1)
                        api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Read projection')
                        require(buf.value == expected.encode() and size.value == len(expected),
                                f'{phase} column {col}: {buf.value!r} vs {expected!r}')
                    api.ok(api.fetch(st), 3, st, 'End of projection', (100,))
                api.ok(close(st), 3, st, 'Close projection')
                note('PASS schema', phase, 'row' if hit else 'empty', mode)

        probe('initial', {'part.value': '10k'}, GUID)
        change('ALTER TABLE "Parts.v1" ADD COLUMN "part.unit" TEXT DEFAULT \'Ohm\'')
        probe('add', {'part.value': '10k', 'part.unit': 'Ohm'}, GUID)
        change('ALTER TABLE "Parts.v1" RENAME COLUMN "part.value" TO "part.rating"')
        change('UPDATE "Parts.v1" SET "part.guid"=NULL')
        probe('rename', {'part.rating': '10k', 'part.unit': 'Ohm'}, None)
        api.ok(api.setattr(peer, 102, P(0), 0), 2, peer, 'Start manual mode')
        try:
            change('ALTER TABLE "Parts.v1" DROP COLUMN "part.unit"')
            change('UPDATE "Parts.v1" SET "part.rating"=\'wrong\'')
            api.value(peer, '''SELECT COUNT(*) FROM pragma_table_info('Parts.v1')''', b'3', mode=mode)
            api.value(peer, 'SELECT "part.rating" FROM "Parts.v1"', b'wrong', mode=mode)
        finally:
            api.ok(api.endtran(2, peer, 1), 2, peer, 'Roll back DDL and data')
            api.ok(api.setattr(peer, 102, P(1), 0), 2, peer, 'Restore autocommit')
        probe('rollback', {'part.rating': '10k', 'part.unit': 'Ohm'}, None)
        change('ALTER TABLE "Parts.v1" DROP COLUMN "part.unit"')
        change(f"""UPDATE "Parts.v1" SET "part.guid"='{other_guid}', "part.rating"='22k'""")
        probe('drop', {'part.rating': '22k'}, other_guid)
        # Keep names and width identical while changing VARCHAR NULL to INTEGER NOT NULL.
        change('DROP TABLE "Parts.v1"')
        change('CREATE TABLE "Parts.v1"("part.id" INTEGER PRIMARY KEY, "part.guid" VARCHAR(36), '
               '"part.rating" INTEGER NOT NULL)')
        change(f'''INSERT INTO "Parts.v1" VALUES({key},'{GUID}',47)''')
        probe('replace', {'part.rating': '47'}, GUID, (4, 0))
    change('DROP TABLE "Parts.v1"')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        package = parser.parse_args().package
        note('Windows build', sys.getwindowsversion().build, 'package', package or ROOT.name)
        dll = verified_driver(package)
        note('DLL SHA256', sha256(dll.read_bytes()).hexdigest())
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        require(all(c not in str(dll) + str(folder) for c in ';{}'), 'Use paths without ; or braces')
        note('unixODBC library SHA256', sha256(dll.read_bytes()).hexdigest())
    total = sum(run_journal(folder, dll, journal, note) for journal in ('DELETE', 'WAL'))
    require(total == 480, f'Incomplete type and GUID suite: {total} groups')
    note('PASS TYPE CATALOG AND GUID', total)


def run_journal(folder, dll, journal, report):
    def note(label, *args):
        if label.startswith('PASS '):
            case = (label, *args[:2]) if label == 'PASS schema' else (label,)
            require(case not in seen, f'Duplicate check {case}')
            seen.add(case)
        report(label, *args)

    db = folder / f'guid-{journal}.db'
    sqlite3.connect(db).close()
    api = ODBC(manager())
    total = 0
    with api.handle(1) as env, source(db, dll) as name:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        for mode in 'AW':
            for options in OPTIONS:
                text = f'JournalMode={journal};' + ''.join(f'{option}=1;' for option in options)
                seen = set()
                label = '+'.join(options) or 'default'
                report('Testing', journal, mode, label)
                with connection(api, env, name, mode, text) as h:
                    checks(api, h, mode, note, 'LongNames' in options)
                    with connection(api, env, name, mode, text) as peer:
                        for dbc in (h, peer):
                            api.value(dbc, 'PRAGMA journal_mode', journal.lower().encode(), mode=mode)
                        check_schema(api, h, peer, mode, note, 'LongNames' in options)
                require(len(seen) == 24 and sum(case[0] == 'PASS schema' for case in seen) == 12,
                        f'Incomplete checks for {journal} {mode} {label}: {seen}')
                total += len(seen)
                report('Completed', journal, mode, label, len(seen))
    with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)) as con:
        require(con.execute('PRAGMA journal_mode').fetchone() == (journal.lower(),), 'Journal mode')
        require(con.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check')
        require(not con.execute('SELECT name FROM sqlite_master').fetchall(), 'Test objects remain')
    report('Verified closed database', journal)
    return total


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*args):
            print(*args, file=log)
            if args[0].startswith(('Completed', 'Verified closed', 'PASS TYPE CATALOG AND', 'FAIL ')):
                print(*args, flush=True)
        try:
            run(folder, note)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            note('FAIL TYPE CATALOG AND GUID')
            sys.exit(1)
