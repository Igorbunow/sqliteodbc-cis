"""Verify temporal widths, fractional seconds, catalogs and default C transfers."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import struct
import sys
import traceback

from test_decimal_types import DecimalAPI
from test_windows_default_ctype import DEFAULT, DRIVER, L, P, S, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'

# Declaration, ODBC 3 type, character count, fractional digits.
TYPES = [('DATE', 91, 10, 0), ('TIME', 92, 8, 0),
         ('TIMESTAMP', 93, 23, 3), ('DATETIME', 93, 23, 3)]
for name, code, base in (('TIME', 92, '23:59:58'), ('TIMESTAMP', 93, '2024-02-29 23:59:58'),
                         ('DATETIME', 93, '2024-02-29 23:59:58')):
    for digits in range(10):
        sample = base + ('.123456789'[:digits + 1] if digits else '')
        TYPES.append((f'{name}({digits})', code, len(sample), digits))
TYPES.extend([('TIME( 04 )', 92, 13, 4), ('TIME(12,3)', 92, 12, 3),
              ('TIMESTAMP(26,6)', 93, 26, 6), ('TIME(-1)', 92, 8, 0),
              ('TIME(10)', 92, 8, 0), ('DATETIME(99)', 93, 23, 3),
              ('TIMESTAMP(-1)', 93, 23, 3), ('TIME(999999999999999999999999)', 92, 8, 0)])
VALUES = ('2024-02-29', '23:59:58.123456789', '2024-02-29 23:59:58.012345678')


def concise(code, version):
    return code - 82 if version == 2 else code


def describe(api, dbc, version, note):
    where = ' AND '.join(f'v{i}=?' for i in range(len(TYPES)))
    with api.handle(3, dbc) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT * FROM Events WHERE ' + where), -3), 'Prepare')
        for i, (decl, code, width, digits) in enumerate(TYPES, 1):
            expected = (concise(code, version), width, digits, 1)
            col, param = api.metadata(st, i), api.metadata(st, i, True)
            note('Describe', decl, col, param)
            require(col == param == expected, f'{decl} {col}, {param} vs {expected}')
            for field, want in ((3, 16 if code == 93 else 6), (4, width), (5, digits), (6, width)):
                value = L(-1)
                api.ok(api.colattr(st, i, field, None, 0, None, C.byref(value)), f'Legacy field {field}')
                require(value.value == want, f'{decl} field {field}: {value.value} vs {want}')
            if version != 2:
                ird, ipd = api.descriptor(st, i), api.descriptor(st, i, True)
                require(ird[:4] == ipd == (code, digits, 0, 0) and ird[4] == width,
                        f'{decl} IRD {ird}, IPD {ipd}')
                for attr in (10012, 10013):
                    desc, length = P(), C.c_size_t()
                    api.ok(api.stmtattr(st, attr, C.byref(desc), C.sizeof(desc), None), 'Descriptor')
                    api.ok(api.field(desc, i, 1003, C.byref(length), 0, None), 'Descriptor length')
                    require(length.value == width, f'{decl} descriptor {attr} length {length.value}')


def requests(api, kind, version):
    # A Windows 3.x manager maps 2.x input codes before the driver sees
    # them. Replay both forms at the DLL boundary on every platform.
    yield concise(kind, version)
    if api.direct:
        yield kind if version == 2 else kind - 82


def catalogs(api, dbc, version, note):
    with api.handle(3, dbc) as st:
        api.ok(api.columns(st, None, 0, None, 0, api.inbuf('Events'), -3, None, 0), 'SQLColumns')
        rows = api.rows(st, 12 if version == 2 else 18)
        require(len(rows) == len(TYPES), f'Column count {len(rows)}')
        for i, (row, (decl, code, width, digits)) in enumerate(zip(rows, TYPES)):
            expected = (str(width), '16' if code == 93 else '6', None if code == 91 else str(digits), None)
            require(row[3:5] == (f'v{i}', str(concise(code, version))) and row[6:10] == expected,
                    f'Catalog {decl} {row}')
            if version != 2:
                require(row[13:16] == ('9', str(code - 90), None), f'Datetime subtype {row}')
    with api.handle(3, dbc) as st:
        api.ok(api.special(st, 1, None, 0, None, 0, api.inbuf('ClockKey'), -3, 2, 1), 'SQLSpecialColumns')
        keys = [(r[1], r[2], *r[4:7]) for r in api.rows(st, 8)]
        require(keys == [('d', str(concise(91, version)), '10', '6', None),
                         ('t', str(concise(92, version)), '12', '6', '3'),
                         ('ts', str(concise(93, version)), '29', '16', '9')], f'Key types {keys}')
    columns = 15 if version == 2 else 19
    with api.handle(3, dbc) as st:
        api.ok(api.typeinfo(st, 0), 'SQLGetTypeInfo all types')
        full = [r for r in api.rows(st, columns) if r[0] in ('date', 'time', 'timestamp')]
        expected = [str(concise(kind, version)) for kind in (91, 92, 93)]
        require([r[1] for r in full] == expected, f'All datetime types {full}')
    for kind, maximum in ((91, '10'), (92, '18'), (93, '29')):
        code = concise(kind, version)
        for request in requests(api, kind, version):
            with api.handle(3, dbc) as st:
                api.ok(api.typeinfo(st, request), 'SQLGetTypeInfo')
                rows = api.rows(st, columns)
                note('Type filter', version, request, 'expected', code, 'returned', [r[1] for r in rows])
                require(rows == [full[kind-91]], f'Filter {request} {rows} vs {full[kind-91]}')
                row = rows[0]
                require(row[1:3] == (str(code), maximum), f'Type {code} {row}')
                limits = (None, None, None) if kind == 91 else ('precision', '0', '9')
                require((row[5], *row[13:15]) == limits, f'Type precision {row}')
                if version != 2:
                    require(row[15:17] == ('9', str(kind-90)), f'Type subtype {row}')
            with api.handle(3, dbc) as st:
                api.ok(api.typeinfo(st, request), 'SQLGetTypeInfo as SQL_C_SHORT')
                api.ok(api.fetch(st), 'Fetch type')
                api.read(st, 2, 5, (struct.pack('=h', code), 2))


def transfers(api, dbc, version, note):
    binary = (struct.pack('=hHH', 2024, 2, 29), struct.pack('=HHH', 23, 59, 58),
              struct.pack('=hHHHHHI', 2024, 2, 29, 23, 59, 58, 12345678))
    for target in (1, -8, DEFAULT):
        with api.handle(3, dbc) as st:
            api.ok(api.exec(st, api.inbuf('SELECT * FROM Samples ORDER BY rowid'), -3), 'Read samples')
            api.ok(api.fetch(st), 'Fetch samples')
            for i, (text, raw) in enumerate(zip(VALUES, binary), 1):
                if target == DEFAULT:
                    data = raw, len(raw)
                else:
                    encoded = text.encode('ascii' if target == 1 else 'utf-16-le')
                    data = encoded + (b'\0' if target == 1 else b'\0\0'), len(encoded)
                api.read(st, i, target, data)
            api.ok(api.fetch(st), 'Fetch nulls')
            for i in range(1, 4):
                api.read(st, i, target, None)
            api.ok(api.fetch(st), 'End samples', (100,))
    with api.handle(3, dbc) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT ?'), -3), 'Prepare binding')
        for kind, supplied, digits, width in ((91, 0, 0, 10), (92, 0, 0, 8), (92, 77, 9, 18),
                                               (93, 16, 0, 16), (93, 0, 0, 19), (93, 29, 9, 29)):
            code = concise(kind, version)
            text = VALUES[kind-91][:width].encode()
            buf, length = C.create_string_buffer(text), L(len(text))
            for request in requests(api, kind, version):
                api.ok(api.bindparam(st, 1, 1, 1, request, supplied, digits, buf, len(buf), C.byref(length)),
                       f'Bind {request}')
                param = api.metadata(st, 1, True)
                note('Bound type', version, request, 'expected', code, 'returned', param)
                require(param[:3] == (code, width, digits), f'Bound {request}/{supplied}/{digits}: {param}')
                if version != 2:
                    ipd = api.descriptor(st, 1, True)
                    require(ipd == (code, digits, 0, 0), f'Bound IPD {request}: {ipd}')
                api.ok(api.execute(st), 'Execute binding')
                api.ok(api.fetch(st), 'Fetch binding')
                api.read(st, 1, 1, (text + b'\0', len(text)))
                api.ok(api.close(st, 0), 'Close cursor')


def edits(api, lib, dbc):
    def descriptor(st, attr):
        d = P()
        api.ok(api.stmtattr(st, attr, C.byref(d), C.sizeof(d), None), 'Descriptor')
        return d

    copy = lib.SQLCopyDesc
    copy.argtypes, copy.restype = [P, P], S
    record = lib.SQLSetDescRec
    record.argtypes, record.restype = [P, S, S, S, L, S, S, P, P, P], S
    field = getattr(lib, 'SQLSetDescField' + api.mode)
    field.argtypes, field.restype = [P, S, S, P, C.c_int32], S
    with api.handle(3, dbc) as src, api.handle(3, dbc) as dst:
        api.ok(api.prepare(src, api.inbuf('SELECT * FROM ClockKey'), -3), 'Prepare source')
        api.ok(api.prepare(dst, api.inbuf('SELECT ?,?,?'), -3), 'Prepare markers')
        ipd = descriptor(dst, 10013)
        api.ok(copy(descriptor(src, 10012), ipd), 'Copy IRD to IPD')

        def check(i, expected):
            param = api.metadata(dst, i, True)
            require(param[:3] == expected, f'IPD {i}: {param} vs {expected}')

        check(1, (91, 10, 0))
        check(2, (92, 12, 3))
        check(3, (93, 29, 9))
        api.ok(record(ipd, 2, 9, 2, 0, 6, 0, None, None, None), 'Set TIME(6)')
        check(2, (92, 15, 6))
        api.ok(field(ipd, 2, 1005, None, 0), 'Set TIME(0)')
        check(2, (92, 8, 0))
        api.ok(field(ipd, 3, 1005, P(1), 0), 'Set TIMESTAMP(1)')
        check(3, (93, 21, 1))
        api.ok(field(ipd, 3, 1005, P(10), 0), 'Reject precision 10', (-1,))
        check(3, (93, 21, 1))
        if api.direct:
            # Legacy concise 9 and 10 overlap verbose DATETIME and INTERVAL.
            # Only the concise field should be translated to the new codes.
            for i, width in enumerate((10, 8, 19), 1):
                api.ok(field(ipd, i, 2, P(8+i), 0), 'Set legacy concise type')
                api.ok(field(ipd, i, 1005, None, 0), 'Set zero precision')
                check(i, (90+i, width, 0))
                for key, expected in ((2, 90+i), (1002, 9), (1007, i)):
                    value = S()
                    api.ok(api.field(ipd, i, key, C.byref(value), 0, None), 'Read IPD type')
                    require(value.value == expected, f'IPD {i}/{key}: {value.value} vs {expected}')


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
    path = folder / 'temporal.db'
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        columns = ','.join(f'v{i} {item[0]}' for i, item in enumerate(TYPES))
        db.execute(f'CREATE TABLE Events({columns})')
        db.execute('CREATE TABLE ClockKey(d DATE, t TIME(3), ts TIMESTAMP(9), PRIMARY KEY(d,t,ts)) WITHOUT ROWID')
        db.execute('CREATE TABLE Samples(d DATE, t TIME(9), ts TIMESTAMP(9))')
        db.execute('INSERT INTO Samples VALUES(?,?,?)', VALUES)
        db.execute('INSERT INTO Samples DEFAULT VALUES')
    total = 0
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = DecimalAPI(lib, mode, lib is direct)
        for version in (2, 3, 380):
            for step in (0, 1):
                note('Testing', route, version, step)
                conn = f'DRIVER={{{driver}}};Database={path};NoCreat=1;StepAPI={step};'
                with api.opened(conn, version) as dbc:
                    describe(api, dbc, version, note)
                    catalogs(api, dbc, version, note)
                    transfers(api, dbc, version, note)
                    if version != 2:
                        edits(api, lib, dbc)
                total += 1
        note('PASS route', route, total)
    require(total == 18, 'Incomplete matrix')
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
        rows = db.execute('SELECT * FROM Samples ORDER BY rowid').fetchall()
        require(rows == [VALUES, (None, None, None)], f'Samples changed {rows}')
    note('PASS TEMPORAL METADATA', total, 'configurations', total * len(TYPES), 'declarations')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] not in ('Describe', 'Testing', 'Type filter', 'Bound type'):
                print(*args, flush=True)
        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL TEMPORAL METADATA')
            sys.exit(1)
