"""Check structured temporal conversions directly and through the ODBC manager."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import struct
import sys
import traceback

from test_cursor_values import CursorAPI
from test_windows_default_ctype import DRIVER, I, L, P, U, UL, require

ROOT = Path(__file__).resolve().parent
WINDOWS = sys.platform == 'win32'
BASE = '2024-02-29 12:34:56'
OPTION = 'TruncateTimestamp'


def stamp(nanos, clock=(12, 34, 56), date=(2024, 2, 29)):
    return struct.pack('=hHHHHHI', *date, *clock, nanos)


def bind_one(api, db, raw, target, width, scale, expected, deferred=False, ctype=93):
    """Compare either an exact SQLite value or a precise execution error."""
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT ?'), -3), 'Prepare')
        size = 16 if ctype in (11, 93) else 6
        value = C.create_string_buffer(raw or bytes(size), size)
        length = L(-1 if raw is None else -2 if deferred else size)
        api.ok(api.bindparam(st, 1, 1, ctype, target, width, scale, value, size, C.byref(length)), 'Bind')
        start = date.today()
        rc = api.execute(st)
        if deferred and raw is not None:
            token = P()
            api.ok(rc, 'Execute deferred', (99,))
            api.ok(api.paramdata(st, C.byref(token)), 'Request timestamp', (99,))
            require(token.value == C.addressof(value), 'Timestamp token changed')
            api.ok(api.putdata(st, value, size), 'Send temporal value')
            rc = api.paramdata(st, C.byref(token))
        if expected in ('22007', '22008', '22001', '07006'):
            api.expect_state(st, rc, expected)
        else:
            api.ok(rc, f'Execute for {expected}')
            api.ok(api.fetch(st), 'Fetch timestamp')
            if callable(expected):
                out, n = C.create_string_buffer(48), L()
                api.ok(api.getdata(st, 1, 1, out, 48, C.byref(n)), 'Read local date')
                choices = {expected(day).encode() for day in (start, date.today())}
                require(out.value in choices and n.value == len(out.value), f'{out.value!r} outside {choices}')
            else:
                api.read(st, 1, 1, None if expected is None else (expected.encode() + b'\0', len(expected)))


def calendar_inputs(api, db, julian):
    day = struct.pack('=hHH', 2000, 1, 1)
    noon = struct.pack('=HHH', 12, 0, 0)
    for source, legacy, raw, bad, text, number in (
            (91, 9, day, struct.pack('=hHH', 1900, 2, 29), '2000-01-01', '2451544.5'),
            (92, 10, noon, struct.pack('=HHH', 24, 0, 0), '12:00:00', '2451545.0')):
        width = len(text)

        def timestamp(scale):
            suffix = '.' + '0' * scale if scale else ''
            if source == 91:
                return number if julian else text + ' 00:00:00' + suffix
            if julian:
                return lambda today: f'{today.toordinal() + 1721425}.0'
            return lambda today: f'{today} 12:00:00{suffix}'

        for deferred in (False, True):
            def check(target, size, expected, data=raw, scale=0):
                bind_one(api, db, data, target, size, scale, expected, deferred, source)

            for scale in range(10):
                check(93, 20 + scale if scale else 19, timestamp(scale), scale=scale)
            check(source, width, number if julian else text)
            check(source, width, '22007', bad)
            check(93, 19, '22007', bad)
            check(93, 19, None, None)
            if source == 91:
                check(92, 8, '07006')
            else:
                check(91, 10, '07006')
            check(4, 10, '07006')
            check(8, 15, number if julian else '07006')
            for target in (1, 12, -1, -8, -9, -10):
                check(target, width, text)
                check(target, width - 1, '22001')
                check(target, width, '22008', bad)
        if api.direct:
            bind_one(api, db, raw, legacy, width, 0, number if julian else text, ctype=legacy)
            bind_one(api, db, raw, 11, 19, 0, timestamp(0), ctype=legacy)


def calendar_writes(api, db, julian):
    table = 'julian' if julian else 'calendar'
    api.sql(db, f'CREATE TABLE {table}(id INTEGER PRIMARY KEY, ts TIMESTAMP(6), txt VARCHAR(8))')
    api.sql(db, f'INSERT INTO {table}(id) VALUES(1)')
    day = struct.pack('=hHH', 2000, 1, 1)
    noon = struct.pack('=HHH', 12, 0, 0)
    with api.handle(3, db) as st:
        sql = f'INSERT INTO {table}(ts) VALUES(?)'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare calendar array')
        raw = C.create_string_buffer(day + struct.pack('=hHH', 1900, 2, 29) + day)
        sizes, states, done, ops = (L * 3)(6, 6, -1), (U * 3)(), UL(), (U * 3)()
        for attr, arg in ((22, P(3)), (19, ops), (20, states), (21, C.byref(done))):
            api.ok(api.setattr(st, attr, arg, 0), f'Set {attr}')
        api.ok(api.bindparam(st, 1, 1, 91, 93, 26, 6, raw, 6, sizes), 'Bind calendar array')
        api.expect_state(st, api.execute(st), '22007')
        require(done.value == 2 and states[:] == [0, 5, 7], f'Invalid date statuses {done.value} {states[:]}')
        ops[0] = 1
        raw[6:12] = day
        api.ok(api.execute(st), 'Retry corrected date and NULL')
        require(done.value == 3 and states[:] == [7, 0, 0], f'Retry statuses {done.value} {states[:]}')
    for add in (True, False):
        with api.handle(3, db) as st:
            api.ok(api.setattr(st, 6, P(3), 0), 'Static calendar cursor')
            api.ok(api.exec(st, api.inbuf(f'SELECT id,ts,txt FROM {table} WHERE id=1'), -3), 'Cursor')
            if not add:
                api.ok(api.fetch(st), 'Position')
            buf, size = C.create_string_buffer(day if add else noon, 6), L(6)
            api.ok(api.bind(st, 2, 91 if add else 92, buf, 6, C.byref(size)), 'Timestamp target')
            for ctype, raw in ((91, day), (92, noon)):
                txt = C.create_string_buffer(raw, 6)
                api.ok(api.bind(st, 3, ctype, txt, 6, C.byref(size)), 'Short text target')
                rc = api.bulk(st, 4) if add else api.pos(st, 1, 2, 0)
                if ctype == 91:
                    api.expect_state(st, rc, '22001')
                else:
                    api.ok(rc, 'Retry with exact width')


def check_calendar(observer, start):
    for table in ('calendar', 'julian'):
        rows = observer.execute(f'SELECT id,ts,txt FROM {table} ORDER BY id').fetchall()
        choices = []
        for today in (start, date.today()):
            noon, day = f'{today} 12:00:00.000000', '2000-01-01 00:00:00.000000'
            if table == 'julian':
                noon, day = today.toordinal() + 1721425, 2451544.5
            choices.append([(1, noon, '12:00:00'), (2, day, None), (3, day, None),
                            (4, None, None), (5, day, '12:00:00')])
        require(rows in choices, f'{table} stored {rows}')


def inputs(api, db, truncate):
    cases = [
        (stamp(0, (0, 0, 0)), 91, 10, 0, '2024-02-29'),
        (stamp(1, (0, 0, 0)), 91, 10, 0, '22008'),
        (stamp(0), 91, 10, 0, '22008'),
        (stamp(0, date=(0, 0, 0)), 92, 8, 0, '12:34:56'),
        (stamp(1), 92, 8, 0, '22008'),
        (stamp(0, date=(2023, 2, 29)), 93, 29, 9, '22007'),
        (stamp(1000000000), 93, 29, 9, '22007'),
        (stamp(0), 12, 16, 0, '22001'),
        (stamp(0), 12, 19, 0, BASE),
        (stamp(120000000), -9, 22, 0, BASE + '.12'),
        (stamp(120000001), -9, 22, 0, '22001'),
        (stamp(1), -1, 29, 0, BASE + '.000000001'),
        (stamp(0), 4, 10, 0, '07006'),
        (None, 93, 19, 0, None),
    ]
    for deferred in (False, True):
        for case in cases:
            bind_one(api, db, *case, deferred)
        for scale in range(10):
            width = 20 + scale if scale else 19
            text = BASE + ('.012345678'[:scale+1] if scale else '')
            raw = stamp(12345678)
            unit = 10 ** (9-scale)
            exact = stamp(12345678 // unit * unit)
            bind_one(api, db, exact, 93, width, scale, text, deferred)
            bind_one(api, db, raw, 93, width, scale, text if truncate or raw == exact else '22008', deferred)
    if api.direct:
        bind_one(api, db, stamp(0), 10, 8, 0, '12:34:56', ctype=11)
        bind_one(api, db, stamp(1), 11, 19, 0, BASE if truncate else '22008', ctype=11)


def array(api, db, truncate):
    api.sql(db, 'CREATE TABLE batch(ts TIMESTAMP(3))')
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('INSERT INTO batch VALUES(?)'), -3), 'Prepare array')
        raw = C.create_string_buffer(stamp(123000000) + stamp(234000001) + stamp(345000000))
        sizes, states, done = (L * 3)(16, 16, 16), (U * 3)(77, 77, 77), UL()
        for attr, arg in ((22, P(3)), (20, states), (21, C.byref(done))):
            api.ok(api.setattr(st, attr, arg, 0), f'Set {attr}')
        api.ok(api.bindparam(st, 1, 1, 93, 93, 23, 3, raw, 16, sizes), 'Bind array')
        rc = api.execute(st)
        if truncate:
            api.ok(rc, 'Insert array')
            require(done.value == 3 and states[:] == [0, 0, 0], f'Legacy statuses {done.value} {states[:]}')
        else:
            api.expect_state(st, rc, '22008')
            require(done.value == 2 and states[:] == [0, 5, 7], f'Strict statuses {done.value} {states[:]}')


def cursor_writes(api, db, truncate):
    api.sql(db, 'CREATE TABLE items(id INTEGER PRIMARY KEY, ts TIMESTAMP(3), d DATE, t TIME, short VARCHAR(16))')
    api.sql(db, "INSERT INTO items(id) VALUES(1)")
    for add in (True, False):
        for column, raw, expected in (('d', stamp(0), '22008'), ('t', stamp(9), '22008'),
                                      ('short', stamp(0), '22001'),
                                      ('ts', stamp(123456789 if add else 987654321), None if truncate else '22008')):
            with api.handle(3, db) as st:
                api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
                api.ok(api.exec(st, api.inbuf(f'SELECT id,{column} FROM items WHERE id=1'), -3), 'Cursor')
                if not add:
                    api.ok(api.fetch(st), 'Position')
                buf, length = C.create_string_buffer(raw), L(16)
                api.ok(api.bind(st, 2, 93, buf, 16, C.byref(length)), 'Bind column')
                rc = api.bulk(st, 4) if add else api.pos(st, 1, 2, 0)
                if expected:
                    api.expect_state(st, rc, expected)
                else:
                    api.ok(rc, 'Timestamp write')


def outputs(api, db):
    api.sql(db, 'CREATE TABLE events(ts TIMESTAMP(9), ms TIMESTAMP(3), raw TEXT)')
    for text in (BASE + '.123456789', BASE, '2024-02-29 00:00:00', '2024-03-01T00:30:00+01:00'):
        api.sql(db, f"INSERT INTO events VALUES('{text}','{text}','{text}')")
    for bound in (False, True):
        for col, ctype in (('ts', 91), ('ts', 92), ('ts', 93), ('ms', 93), ('raw', 93)):
            with api.handle(3, db) as st:
                status, buf, length = U(99), C.create_string_buffer(16), L()
                api.ok(api.setattr(st, 25, C.byref(status), 0), 'Row status')
                if bound:
                    api.ok(api.bind(st, 1, ctype, buf, 16, C.byref(length)), 'Bind output')
                api.ok(api.exec(st, api.inbuf(f'SELECT {col} FROM events ORDER BY rowid'), -3), 'Read events')
                for i, clock in enumerate(((12, 34, 56), (12, 34, 56), (0, 0, 0), (23, 30, 0))):
                    lost = ((ctype == 91 and i != 2) or (ctype == 92 and i == 0) or (col == 'ms' and i == 0))
                    rc = api.fetch(st)
                    if not bound:
                        api.ok(rc, 'Unbound fetch')
                        rc = api.getdata(st, 1, ctype, buf, 16, C.byref(length))
                    if lost:
                        api.expect_state(st, rc, '01S07')
                    else:
                        api.ok(rc, 'Lossless projection')
                    if bound:
                        require(status.value == (6 if lost else 0), f'Row status {status.value}')
                    full = stamp((123000000 if col == 'ms' else 123456789) if i == 0 else 0, clock)
                    expected = {91: full[:6], 92: full[6:12], 93: full}[ctype]
                    require(length.value == len(expected) and buf.raw[:len(expected)] == expected,
                            f'Projection {col}/{ctype} row {i}: {buf.raw!r}')
                    if not bound and lost:
                        api.ok(api.getdata(st, 1, ctype, buf, 16, C.byref(length)), 'Consumed warning', (100,))
    with api.handle(3, db) as st:
        api.ok(api.exec(st, api.inbuf('SELECT ms FROM events WHERE rowid=1'), -3), 'Raw timestamp')
        api.ok(api.fetch(st), 'Fetch raw')
        api.read(st, 1, 1, ((BASE + '.123456789').encode() + b'\0', 29))


def dsn(dm, path, dll, gui, report):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import dialog

    api = CursorAPI(dm, 'W', False)
    change = C.WinDLL('odbccp32').SQLConfigDataSource
    change.argtypes, change.restype = [P, U, C.c_char_p, C.c_char_p], I
    with user_dsn(reg, path, dll, 0, 0, 0) as name:
        report('Temporary User DSN', name)
        with api.opened(f'DSN={name};') as db:
            replay = api.completed
            require(OPTION not in replay, 'Unspecified option captured in connection string')
            bind_one(api, db, stamp(1), 93, 19, 0, '22008')
        for enabled in (1, 0):
            if gui:
                action = 'Check' if enabled else 'Uncheck'
                dialog(name, f'Compatibility. {action} Truncate timestamps. Click OK.', True, OPTION)
            else:
                fields = f'DSN={name}\0{OPTION}={enabled}\0\0'.encode('ascii')
                require(change(None, 2, DRIVER.encode('ascii'), fields), 'Save timestamp policy')
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                require(reg.QueryValueEx(key, OPTION)[0] == str(enabled), 'DSN policy missing')
            for cs, login in ((name, True), (replay, False), (f'DSN={name};{OPTION}={1-enabled};', False)):
                with api.opened(cs, login=login) as db:
                    truncate = (not enabled) if OPTION in cs else enabled
                    bind_one(api, db, stamp(1), 93, 19, 0, BASE if truncate else '22008')
    report('PASS saved timestamp policy, replay, override and temporary DSN cleanup')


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
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            for truncate in (0, 1):
                path = folder / f'{route}-{step}-{truncate}.db'
                report('Testing', path.name)
                cs = f'DRIVER={{{driver}}};Database={path};StepAPI={step};'
                option = f'{OPTION}=1;' if truncate else ''
                start = date.today()
                with api.opened(cs + option, 380) as db:
                    calendar_inputs(api, db, False)
                    calendar_writes(api, db, False)
                    echoed = [v for v in api.completed.split(';') if v.startswith(OPTION + '=')]
                    require(echoed == ([option[:-1]] if option else []), f'Completed options {echoed}')
                    inputs(api, db, truncate)
                    array(api, db, truncate)
                    cursor_writes(api, db, truncate)
                    outputs(api, db)
                with api.opened(cs + 'JDConv=1;' + option, 3) as db:
                    calendar_inputs(api, db, True)
                    calendar_writes(api, db, True)
                    bind_one(api, db, stamp(0), 12, 19, 0, BASE)
                    bind_one(api, db, stamp(0, (0, 0, 0), (2000, 1, 1)), 91, 10, 0, '2451544.5')
                    bind_one(api, db, stamp(0, (12, 0, 0)), 92, 8, 0, '2451545.0')
                    bind_one(api, db, stamp(0, (12, 0, 0), (2000, 1, 1)), 8, 15, 0, '2451545.0')
                    if not truncate:
                        bind_one(api, db, stamp(1), 93, 19, 0, '22008')
                with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as observer:
                    check_calendar(observer, start)
                    batch = observer.execute('SELECT ts FROM batch ORDER BY rowid').fetchall()
                    items = observer.execute('SELECT ts,d,t,short FROM items ORDER BY id').fetchall()
                    suffixes = ['123', '234', '345'] if truncate else ['123']
                    require(batch == [(BASE + '.' + n,) for n in suffixes], f'Batch {batch}')
                    values = [BASE + '.987', BASE + '.123'] if truncate else [None]
                    require(items == [(v, None, None, None) for v in values], f'Cursor writes {items}')
                count += 1
                report('PASS', path.name)
    require(count == 12, 'Incomplete timestamp matrix')
    report('PASS DATE and TIME inputs, scale 0..9, Julian storage, array and cursor retry', count, 'configurations')
    if WINDOWS:
        dsn(dm, path, dll, args.gui, report)
    report('PASS TIMESTAMP CONVERSIONS', count, 'configurations')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'timestamps.log', flush=True)
    with (folder / 'timestamps.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*values):
            print(*values, file=log)
            print(*values, flush=True)
        try:
            run(folder, note)
        except Exception:
            traceback.print_exc(file=log)
            note('FAIL timestamp conversions')
            raise
