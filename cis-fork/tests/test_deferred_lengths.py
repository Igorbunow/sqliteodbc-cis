"""Check the ODBC long data length policy and independently observe stored rows."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_cursor_values import CursorAPI
from test_windows_default_ctype import DRIVER, I, L, P, S, U, require

ROOT = Path(__file__).resolve().parent
WINDOWS = sys.platform == 'win32'
OPTION = 'StrictDataLength'
KINDS = ((1, -1, 't', 'utf-8'), (-8, -10, 't', 'utf-16le'), (-2, -4, 'b', None))
PATHS = ('parameter', 'position', 'add', 'bookmark')


def capability(api, db, strict):
    text, size = C.create_string_buffer(12), S()
    api.ok(api.info(db, 111, text, len(text), C.byref(size)), 'SQL_NEED_LONG_DATA_LEN')
    flag = text.raw.decode(api.encoding).rstrip('\0')
    require(flag == ('Y' if strict else 'N') and size.value == api.unit,
            f'Length flag {flag!r}, bytes {size.value}, strict {strict}')


def transfer(api, st, buf, raw, error, *, fail_on_put=False):
    token = P()
    api.ok(api.paramdata(st, C.byref(token)), 'Request data', (99,))
    require(token.value == C.addressof(buf), 'Unexpected data token')
    if raw is None:
        api.ok(api.putdata(st, None, -1), 'Send NULL')
    else:
        # Deliberately split a UTF-8 character or a UTF-16 code unit.
        chunks = [raw[:1]]
        chunks.extend(raw[i:i+4093] for i in range(1, len(raw), 4093))
        for chunk in chunks:
            rc = api.putdata(st, chunk, len(chunk))
            if fail_on_put and rc == -1:
                api.expect_state(st, rc, error)
                return
            api.ok(rc, 'SQLPutData')
        require(not fail_on_put, 'Excess data accepted')
    rc = api.paramdata(st, C.byref(token))
    if error:
        api.expect_state(st, rc, error)
    else:
        api.ok(rc, 'Complete transfer')


def write(api, db, path, kind, row, indicator, raw, error):
    ctype, target, col, _ = kind
    buf, length = C.create_string_buffer(8), L(indicator)
    with api.handle(3, db) as st:
        if path == 'parameter':
            query = f'INSERT INTO data(id,{col}) VALUES({row},?)'
            api.ok(api.prepare(st, api.inbuf(query), -3), 'Prepare parameter')
            api.ok(api.bindparam(st, 1, 1, ctype, target, 0, 0, buf, len(buf), C.byref(length)), 'Bind')
            rc = api.execute(st)
        else:
            api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
            status = U(99)
            api.ok(api.setattr(st, 25, C.byref(status), 0), 'Row status')
            if path == 'bookmark':
                key, size = C.c_int64(), L()
                api.ok(api.setattr(st, 12, P(2), 0), 'Variable bookmark')
                api.ok(api.bind(st, 0, -2, C.byref(key), 8, C.byref(size)), 'Bind bookmark')
            query = f'SELECT id,{col} FROM data WHERE id={row}'
            api.ok(api.exec(st, api.inbuf(query), -3), 'Open cursor')
            if path == 'add':
                ident, n = I(row), L(4)
                api.ok(api.bind(st, 1, 4, C.byref(ident), 4, C.byref(n)), 'Bind id')
            else:
                api.ok(api.fetch(st), 'Position')
                if path == 'bookmark':
                    require(size.value == 8 and key.value == row, 'Wrong bookmark')
            api.ok(api.bind(st, 2, ctype, buf, len(buf), C.byref(length)), 'Bind column')
            rc = api.pos(st, 1, 2, 0) if path == 'position' else api.bulk(st, 4 if path == 'add' else 5)
        api.ok(rc, 'Start transfer', (99,))
        transfer(api, st, buf, raw, error, fail_on_put=error == '22001')
        if path != 'parameter':
            want = 5 if error else 4 if path == 'add' else 2
            require(status.value == want, f'{path} status {status.value}, expected {want}')


def limits(api, db):
    """The target column width remains independent of the transfer length."""
    for ctype, target, _, codec in KINDS:
        with api.handle(3, db) as st:
            api.ok(api.prepare(st, api.inbuf('SELECT hex(?)'), -3), 'Prepare width')
            buf, length = C.create_string_buffer(8), L(-2)
            api.ok(api.bindparam(st, 1, 1, ctype, target, 1, 0, buf, len(buf), C.byref(length)), 'Bind width')
            raw = '😀'.encode(codec) if codec else b'\xff'
            api.ok(api.execute(st), 'Start oversize input', (99,))
            transfer(api, st, buf, raw * 2, '22001', fail_on_put=not codec)
            api.ok(api.execute(st), 'Retry exact input', (99,))
            transfer(api, st, buf, raw, None)
            api.ok(api.fetch(st), 'Read exact input')
            expected = b'F09F9880' if codec else b'FF'
            api.read(st, 1, 1, (expected + b'\0', len(expected)))


def fixed_input(api, db):
    # A fixed type never allocates or consumes an application length hint.
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT ?'), -3), 'Prepare fixed')
        buf, length, value = I(), L(-100 - 2**31), I(37)
        api.ok(api.bindparam(st, 1, 1, 4, 4, 10, 0, C.byref(buf), 0, C.byref(length)), 'Bind fixed')
        api.ok(api.execute(st), 'Start fixed input', (99,))
        token = P()
        api.ok(api.paramdata(st, C.byref(token)), 'Fixed token', (99,))
        require(token.value == C.addressof(buf), 'Wrong fixed token')
        api.ok(api.putdata(st, C.byref(value), 4), 'Put fixed input')
        api.ok(api.paramdata(st, C.byref(token)), 'Finish fixed input')
        api.ok(api.fetch(st), 'Read fixed input')
        api.read(st, 1, 4, (bytes(value), 4))


def matrix(api, cs, version, path, strict, option):
    cases, initial, expected = [], [], {}
    for method in PATHS:
        for kind in KINDS:
            _, _, col, codec = kind
            text = '😀Ё\0Z'
            data = text.encode(codec) if codec else b'\x00\xffA\0B'
            value = text if codec else data
            size = len(data)
            for label, declared, raw, result, problem in (
                    ('unknown', None, data, value, None),
                    ('large', None, data * 14000, value * 14000, None),
                    ('short', size + 2, data, value, '22026'),
                    ('excess', size - 2, data, value, '22001'),
                    ('zero hint', 0, data, value, '22001'),
                    ('exact', size, data, value, None),
                    ('empty', None, b'', value[:0], None),
                    ('NULL', size, None, None, None)):
                row = len(cases) + 1
                if method in ('position', 'bookmark'):
                    initial.append((row, 'before', b'before'))
                    expected[row] = ('before', b'before')
                indicator = -2 if declared is None else -100 - declared
                error = problem if strict else None
                if not error:
                    old = expected.get(row, (None, None))
                    expected[row] = (result, old[1]) if col == 't' else (old[0], result)
                cases.append((label, method, kind, row, indicator, raw, error))
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE data(id INTEGER PRIMARY KEY,t TEXT,b LONGVARBINARY)')
        db.executemany('INSERT INTO data VALUES(?,?,?)', initial)
        db.commit()
    with api.opened(cs + option, version) as db:
        echoed = [part for part in api.completed.split(';') if part.startswith(OPTION + '=')]
        require(echoed == ([option[:-1]] if option else []), f'Completed options {echoed}')
        capability(api, db, strict)
        limits(api, db)
        if option or not strict:
            fixed_input(api, db)
        for label, *case in cases:
            try:
                write(api, db, *case)
            except Exception as exc:
                raise AssertionError(f'{path.name} {label} {case[:4]}') from exc
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as observer:
        rows = observer.execute('SELECT id,t,b FROM data ORDER BY id').fetchall()
        require([r[0] for r in rows] == sorted(expected), 'Unexpected stored row IDs')
        for row, text, binary in rows:
            require((text, binary) == expected[row], f'Unexpected stored value in row {row}')
        require(observer.execute('PRAGMA integrity_check').fetchone() == ('ok',), 'SQLite integrity')
    return len(cases), len(rows)


def saved_policy(dm, path, dll, gui, report):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import dialog

    api = CursorAPI(dm, 'W', False)
    change = C.WinDLL('odbccp32').SQLConfigDataSource
    change.argtypes, change.restype = [P, U, C.c_char_p, C.c_char_p], I
    with user_dsn(reg, path, dll, 0, 0, 0) as name:
        report('Temporary User DSN', name, 'GUI' if gui else 'automatic')
        with api.opened(f'DSN={name};') as db:
            capability(api, db, False)
            replay = api.completed
            require(OPTION not in replay, 'Inherited setting captured in completed string')
        for enabled in (1, 0):
            if gui:
                action = 'Check' if enabled else 'Uncheck'
                dialog(name, f'Compatibility. {action} Strict data lengths. Click OK.', True, OPTION)
            else:
                fields = f'DSN={name}\0{OPTION}={enabled}\0\0'.encode('ascii')
                require(change(None, 2, DRIVER.encode('ascii'), fields), 'Save length policy')
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                require(reg.QueryValueEx(key, OPTION)[0] == str(enabled), 'DSN policy missing')
            for cs, login in ((name, True), (replay, False), (f'DSN={name};{OPTION}={1-enabled};', False)):
                with api.opened(cs, login=login) as db:
                    strict = not enabled if OPTION in cs else bool(enabled)
                    capability(api, db, strict)
                    with api.handle(3, db) as st:
                        api.ok(api.prepare(st, api.inbuf('SELECT length(?)'), -3), 'DSN prepare')
                        buf, length = C.create_string_buffer(8), L(-105)
                        api.ok(api.bindparam(st, 1, 1, -2, -4, 8, 0, buf, 8, C.byref(length)), 'DSN bind')
                        api.ok(api.execute(st), 'DSN execute', (99,))
                        transfer(api, st, buf, b'abc', '22026' if strict else None)
                        if not strict:
                            api.ok(api.fetch(st), 'Read DSN value')
                            api.read(st, 1, 4, (bytes(I(3)), 4))
    report('PASS saved length policy, replay, override and temporary DSN cleanup')


def run(folder, report):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', action='store_true', help='Check the previous alpha.3 behavior')
    if WINDOWS:
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--gui', action='store_true', help='Edit a disposable DSN interactively')
        mode.add_argument('--portable', metavar='DLL_SHA256', help='Only test the matching package DLL directly')
        args = parser.parse_args()
        if args.portable is not None:
            dll = ROOT.parents[1] / 'packs' / ROOT.name / 'sqlite3odbc-cis.dll'
            require(C.sizeof(P) == 8 and sha256(dll.read_bytes()).hexdigest() == args.portable,
                    'Expected the pinned x64 candidate DLL')
            dm = None
        else:
            from test_windows_trace import verified_driver
            dll = verified_driver()
            dm = C.WinDLL('odbc32.dll')
        direct = C.WinDLL(str(dll))
        report('Windows build', sys.getwindowsversion().build)
    else:
        parser.add_argument('--library', type=Path, required=True)
        args = parser.parse_args()
        dll = args.library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    report('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    driver = DRIVER if WINDOWS else dll
    count = 0
    routes = [(direct, 'W', 'directW')]
    if dm is not None:
        routes.extend([(dm, 'W', 'managerW'), (dm, 'A', 'managerA')])
    for lib, mode, route in routes:
        api = CursorAPI(lib, mode, lib is direct)
        for version in (3, 380):
            policies = (('', True),) if args.baseline else (
                ('', False), (f'{OPTION}=1;', True), (f'{OPTION}=0;', False))
            for option, strict in policies:
                suffix = option[-2] if option else 'default'
                path = folder / f'{route}-{version}-{suffix}.db'
                cs = f'DRIVER={{{driver}}};Database={path};OEMCP=0;StepAPI={int(version == 380)};'
                checks, rows = matrix(api, cs, version, path, strict, option)
                report('PASS', path.name, 'Y' if strict else 'N', checks, 'transfers', rows, 'rows')
                count += checks
    require(count == len(routes) * (192 if args.baseline else 576), 'Incomplete length matrix')
    if WINDOWS and dm is not None and not args.baseline:
        saved_policy(dm, path, dll, args.gui, report)
    report('PASS DEFERRED LENGTHS', count, 'transfers')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'lengths.log', flush=True)
    with (folder / 'lengths.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*values):
            print(*values, file=log)
            print(*values, flush=True)
        try:
            run(folder, note)
        except Exception:
            traceback.print_exc(file=log)
            note('FAIL deferred lengths')
            raise
