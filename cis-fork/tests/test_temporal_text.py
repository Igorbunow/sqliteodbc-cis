"""Check text to TIME and TIMESTAMP via parameters, arrays and writable cursors."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from probe_odbc_contracts import ContractAPI, text_value
from test_cursor_values import CursorAPI
from test_deferred_lengths import write
from test_timestamp_conversions import bind_one, stamp
from test_windows_default_ctype import DRIVER, I, L, P, U, UL, require

ROOT = Path(__file__).resolve().parent
WINDOWS = sys.platform == 'win32'
OPTION = 'LegacyTimeText'
BASE = '2024-02-29 12:34:56'


def cases(truncate):
    yield 92, 8, 0, '25:61:62', '22018'
    yield 93, 19, 0, '2023-02-29 12:34:56', '22018'
    for bad in ('', ' ', 'now', '2460000.5', '12:34:', '12:3', '12:60', '24:00:00',
                '09:00:60', '12:34:56.', '12:34.56', '12:34:56.123x', '12:34:56 +01',
                '12:34:56+01:60', '12:34:56+24:00', '12:34:56Zx', '12:34:56.1.2',
                " {t '12:34:56' ", "{ts '12:34:56'}", "{d '12:34:56'}", "{t '2024-02-29'}",
                '2024-02-30 00:00:00', '2024-01-01T', '2000-01-01 00:00:00junk'):
        yield 92, 8, 0, bad, '22018'
        yield 93, 19, 0, bad, '22018'
    yield 92, 8, 0, '2024-02-29', '22018'
    yield 92, 8, 0, ' 12:34 ', '12:34:00'
    yield 92, 8, 0, "{T '12:34:56'}", '12:34:56'
    yield 92, 8, 0, BASE + '.0000', '12:34:56'
    yield 92, 12, 3, BASE + '.123', '22008'
    yield 92, 8, 0, '00:30+01:00', '23:30:00'
    yield 92, 8, 0, '23:30:00-01:00', '00:30:00'
    yield 92, 12, 3, ' 01:02:03.4Z ', '01:02:03.400'
    yield 93, 19, 0, '2024-02-29', '2024-02-29 00:00:00'
    yield 93, 23, 3, " {D '2000-02-29'} ", '2000-02-29 00:00:00.000'
    yield 93, 19, 0, '2024-03-01T00:30:00+01:00', '2024-02-29 23:30:00'
    yield 93, 19, 0, '1999-12-31 23:59-00:01', '2000-01-01 00:00:00'
    yield 93, 29, 9, '2024-03-01 00:00:01.000000001 +00:01', '2024-02-29 23:59:01.000000001'
    yield 93, 23, 3, '2024-02-29T23:30:45.67-02:00', '2024-03-01 01:30:45.670'
    yield 93, 19, 0, '0001-01-01 00:00:00+01:00', '22008'
    yield 93, 19, 0, BASE + '.000000000000000000001', BASE if truncate else '22008'
    yield 93, 19, 0, BASE + '.123x', '22018'
    yield 92, 8, 0, '12:34:56.000000000000000000001', '22008'
    yield 93, 19, 0, '9999-12-31 23:59:59-01:00', '22008'
    yield 93, 23, 3, "{ts '2024-02-29 12:34:56.12'}", BASE + '.120'
    yield 93, 16, 0, BASE[:16], BASE[:16]
    yield 93, 16, 0, BASE[:16] + ':00', BASE[:16]
    yield 93, 16, 0, BASE, '22008'
    yield 93, 19, 0, BASE[:16], BASE[:16] + ':00'
    for scale in range(10):
        suffix = '.123456789'[:scale + 1] if scale else ''
        for target, prefix in ((92, BASE[11:]), (93, BASE)):
            width = len(prefix + suffix)
            value = prefix + suffix
            yield target, width, scale, value + ('0' if scale else '.0'), value
            yield target, width, scale, value + ('1' if scale else '.1'), (
                value if truncate and target == 93 else '22008')


def parameters(api, db, legacy, truncate):
    count = 0
    for ctype in (1, -8):
        for transfer in ('bytes', 'nts', 'known', 'unknown'):
            for target, width, scale, value, expected in cases(truncate):
                try:
                    text_value(api, db, ctype, target, width, value, value if legacy else expected,
                               transfer, scale=scale)
                except Exception as exc:
                    raise AssertionError(f'{ctype}/{target}({scale}) {transfer} {value!r}') from exc
                count += 1
            for target, value in ((92, '12:34:56'), (93, BASE)):
                raw = value + '\0junk'
                expected = value if transfer == 'nts' else raw if legacy else '22018'
                text_value(api, db, ctype, target, len(value), raw, expected, transfer)
                count += 1
            text_value(api, db, ctype, 91, 10, '1900-02-29', '22018', transfer)
            text_value(api, db, ctype, 12, 30, '25:61:62', '25:61:62', transfer)
            count += 2
    return count


def arrays(api, db, legacy):
    api.sql(db, 'CREATE TABLE batch(ts TIMESTAMP(3))')
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('INSERT INTO batch VALUES(?)'), -3), 'Prepare array')
        values = [b'2024-02-29', b'1900-02-29', b'12:34:56.1', b'']
        raw = C.create_string_buffer(b''.join(v.ljust(16) for v in values))
        sizes = (L * 4)(10, 10, 10, -1)
        states, done, ops = (U * 4)(), UL(), (U * 4)()
        for attr, arg in ((22, P(4)), (19, ops), (20, states), (21, C.byref(done))):
            api.ok(api.setattr(st, attr, arg, 0), f'Set {attr}')
        api.ok(api.bindparam(st, 1, 1, 1, 93, 23, 3, raw, 16, sizes), 'Bind array')
        rc = api.execute(st)
        if legacy:
            api.ok(rc, 'Legacy array')
            require(done.value == 4 and states[:] == [0] * 4, f'Legacy array {states[:]}')
        else:
            api.expect_state(st, rc, '22018')
            require(done.value == 2 and states[:] == [0, 5, 7, 7], f'Array error {states[:]}')
            ops[0] = 1
            raw[16:26] = b'2000-02-29'
            api.ok(api.execute(st), 'Retry array')
            require(done.value == 4 and states[:] == [7, 0, 0, 0], f'Array retry {states[:]}')


def cursors(api, db, legacy, truncate):
    api.sql(db, 'CREATE TABLE data(id INTEGER PRIMARY KEY,t TIME(3),ts TIMESTAMP(3))')
    api.sql(db, 'INSERT INTO data(id) VALUES(1)')
    for ctype, codec in ((1, 'utf-8'), (-8, 'utf-16le')):
        for col, target, invalid, good, error in (
                ('t', 92, '25:61:62', '12:34:56.1', '22018'),
                ('ts', 93, BASE + '.1234', BASE + '.12', None if truncate else '22008')):
            for path in ('position', 'bookmark'):
                kind = (ctype, target, col, codec)
                write(api, db, path, kind, 1, -2, invalid.encode(codec), None if legacy else error)
                write(api, db, path, kind, 1, -2, good.encode(codec), None)
        with api.handle(3, db) as st:
            api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
            api.ok(api.exec(st, api.inbuf('SELECT id,t FROM data WHERE id=1'), -3), 'Insert cursor')
            buf = C.create_string_buffer(64)
            length = L()
            api.ok(api.bind(st, 2, ctype, buf, len(buf), C.byref(length)), 'Bind time')
            for text in ('xx:yy', '12:34'):
                raw = text.encode(codec)
                buf[:len(raw)] = raw
                length.value = len(raw)
                rc = api.bulk(st, 4)
                if text == 'xx:yy' and not legacy:
                    api.expect_state(st, rc, '22018')
                else:
                    api.ok(rc, 'Insert text')


def verify(path, start, legacy):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as reader:
        require(reader.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
        batch = reader.execute('SELECT ts FROM batch ORDER BY rowid').fetchall()
        rows = reader.execute('SELECT t,ts FROM data ORDER BY id').fetchall()
    if legacy:
        require(batch == [('2024-02-29',), ('1900-02-29',), ('12:34:56.1',), (None,)], f'Legacy batch {batch}')
        expected = [('12:34:56.1', BASE + '.12')] + [('xx:yy', None), ('12:34', None)] * 2
    else:
        require(batch in [[('2024-02-29 00:00:00.000',), ('2000-02-29 00:00:00.000',),
                           (f'{day} 12:34:56.100',), (None,)] for day in (start, date.today())], f'Batch {batch}')
        expected = [('12:34:56.100', BASE + '.120')] + [('12:34:00.000', None)] * 2
    require(rows == expected, f'Cursor writes {rows}')


def dsn(dm, path, dll, gui, report):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import dialog

    api = ContractAPI(dm, 'W', False)
    change = C.WinDLL('odbccp32').SQLConfigDataSource
    change.argtypes, change.restype = [P, U, C.c_char_p, C.c_char_p], I
    with user_dsn(reg, path, dll, 0, 0, 0) as name:
        report('Temporary User DSN', name)
        with api.opened(f'DSN={name};') as db:
            replay = api.completed
            require(OPTION not in replay, 'Unspecified option captured in connection string')
            text_value(api, db, 1, 92, 8, '25:61:62', '22018', 'bytes')
        for enabled in (1, 0):
            if gui:
                action = 'Check' if enabled else 'Uncheck'
                dialog(name, f'Compatibility. {action} Legacy time text. Click OK.', True, OPTION)
            else:
                fields = f'DSN={name}\0{OPTION}={enabled}\0\0'.encode('ascii')
                require(change(None, 2, DRIVER.encode('ascii'), fields), 'Save legacy time text policy')
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                require(reg.QueryValueEx(key, OPTION)[0] == str(enabled), 'DSN policy missing')
            for cs, login in ((name, True), (replay, False), (f'DSN={name};{OPTION}={1-enabled};', False)):
                with api.opened(cs, login=login) as db:
                    legacy = (not enabled) if OPTION in cs else enabled
                    text_value(api, db, -8, 92, 8, '25:61:62', '25:61:62' if legacy else '22018', 'known')
    report('PASS saved legacy time text policy, replay, override and temporary DSN cleanup')


def run(folder, report):
    parser = argparse.ArgumentParser(description=__doc__)
    if WINDOWS:
        from test_windows_trace import verified_driver
        parser.add_argument('--gui', action='store_true')
        args = parser.parse_args()
        dll = verified_driver()
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
        report('Windows build', sys.getwindowsversion().build)
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    report('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    driver = DRIVER if WINDOWS else dll
    count = 0
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = ContractAPI(lib, mode, lib is direct)
        cursor = CursorAPI(lib, mode, lib is direct)
        with api.opened(f'DRIVER={{{driver}}};Database=:memory:;', 2) as db:
            text_value(api, db, 1, 9, 10, '1900-02-29', '22005', 'bytes')
            text_value(api, db, 1, 10, 8, '25:61:62', '22005', 'bytes')
            text_value(api, db, 1, 11, 19, BASE[:10], BASE[:10] + ' 00:00:00', 'nts')
            text_value(api, db, 1, 11, 19, BASE + '.12', '22008', 'known')
            report('PASS ODBC 2.x TIME and TIMESTAMP', route)
        for version in (3, 380):
            for option, legacy, truncate in (('', False, False), ('LegacyTimeText=1;', True, False),
                                              ('LegacyTimeText=0;TruncateTimestamp=1;', False, True)):
                path = folder / f'{route}-{version}-{int(legacy)}-{int(truncate)}.db'
                cs = f'DRIVER={{{driver}}};Database={path};OEMCP=0;StepAPI={int(version == 380)};'
                report('Testing', path.name)
                start = date.today()
                with api.opened(cs + option, version) as db:
                    echo = [v for v in api.completed.split(';') if v.startswith(OPTION + '=')]
                    require(echo == ([option.split(';')[0]] if option else []), f'Completed options {echo}')
                    checks = parameters(api, db, legacy, truncate)
                    bind_one(cursor, db, stamp(1), 93, 19, 0, BASE if truncate else '22008')
                    arrays(cursor, db, legacy)
                    cursors(cursor, db, legacy, truncate)
                with api.opened(cs + option + 'JDConv=1;', version) as db:
                    text_value(api, db, 1, 93, 19, BASE[:16], BASE[:16] if legacy else BASE[:16] + ':00', 'nts')
                    text_value(api, db, -8, 92, 8, '25:61:62', '25:61:62' if legacy else '22018', 'known')
                verify(path, start, legacy)
                report('PASS', path.name, checks, 'parameter checks, arrays and cursors')
                count += checks
    require(count == 18 * 944, f'Incomplete temporal matrix {count}')
    if WINDOWS:
        dsn(dm, path, dll, args.gui, report)
    report('PASS TEMPORAL TEXT', count, 'parameter checks, 18 databases')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'temporal-text.log', flush=True)
    with (folder / 'temporal-text.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*values):
            print(*values, file=log)
            print(*values, flush=True)
        try:
            run(folder, note)
        except Exception:
            traceback.print_exc(file=log)
            note('FAIL temporal text')
            raise
