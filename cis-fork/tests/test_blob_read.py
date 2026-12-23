"""Verify opt-in incremental BLOB reads with the installed or native driver."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import subprocess
import sys
import traceback

from test_cursor_values import CursorAPI, DRIVER, L, P, ROOT, S, WIN, require
from test_engine_features import digest, installed, shell

KEY = 9007199254740993
DATA = bytes(range(256)) * 512 + b'\x00\xff\x05'
LARGE = 16 * 1024 * 1024 + 3
CHUNK = 65536
ONE = 'SELECT payload FROM files WHERE rowid=1'
BOUND = 'SELECT "payload" FROM main."files" WHERE id=?'


@contextmanager
def forward(api, db):
    with api.handle(3, db) as st:
        api.ok(api.setattr(st, 6, P(0), 0), 'Forward-only cursor')
        yield st


def start(api, st, sql=ONE):
    api.query(st, sql)
    api.ok(api.fetch(st), 'Fetch ' + sql)


def chunk(api, st, size, remaining, ctype=-2, status=True):
    buf, n = C.create_string_buffer(size + 1), L(-99)
    buf[size] = 0x5a
    rc = api.getdata(st, 1, ctype, buf, size, C.byref(n))
    require(rc == int(size < remaining) and n.value == remaining and buf[size] == b'Z',
            f'Chunk size {size}, expected {remaining}, got {rc} and {n.value}')
    if rc and status:
        api.expect_state(st, rc, '01004')
    return buf.raw[:min(size, remaining)]


def consume(api, st, data, cancel=None):
    require(not chunk(api, st, 0, len(data)), 'Length probe')
    offset = 0
    for size in (1, 4093, 65535, 61443, 1237):
        part = chunk(api, st, size, len(data) - offset)
        require(part == data[offset:offset+size], f'Data at {offset}')
        offset += len(part)
        if cancel and offset == 1:
            api.ok(cancel(st), 'Idle ODBC 3 cancel')
    require(offset == len(data), 'Incomplete read')
    for _ in range(2):
        api.ok(api.getdata(st, 1, -2, C.create_string_buffer(1), 1, C.byref(L())), 'EOF', (100,))


def markers(path):
    lines = path.read_bytes().splitlines()
    return tuple(lines.count(b'-- sqlite3_blob_' + name) for name in (b'open', b'read', b'close'))


def exercise(api, lib, route, folder, label, step, note):
    trace = folder / (label + str(step) + '.log')
    base = route(trace) + f'StepAPI={step};'
    cancel = lib.SQLCancel
    cancel.argtypes, cancel.restype = [P], S
    with api.opened(base + 'IncrementalBlob=1;ReadOnly=1;') as db:
        replay = api.completed
        require('IncrementalBlob=1' in replay.split(';'), 'Explicit opt-in lost')
        with forward(api, db) as st:
            start(api, st)
            consume(api, st, DATA, cancel if api.direct else None)
            api.ok(api.fetch(st), 'Final fetch', (100,))
        with forward(api, db) as st:
            value, size = C.c_int64(KEY), L(8)
            api.ok(api.prepare(st, api.inbuf(BOUND), -3), 'Prepare')
            api.ok(api.bindparam(st, 1, 1, -25, -5, 19, 0, C.byref(value), 8, C.byref(size)), 'Bind key')
            for key in (KEY, 2, 3, 4, 0, 1):
                value.value = key
                api.ok(api.execute(st), 'Execute')
                api.ok(api.fetch(st), 'Fetch', (0,) if key else (100,))
                if key in (KEY, 1):
                    consume(api, st, DATA)
                elif key:
                    buf, n = C.create_string_buffer(16), L()
                    api.ok(api.getdata(st, 1, -2, buf, 16, C.byref(n)), 'Fetch special')
                    require(n.value == {2: -1, 3: 0, 4: 4}[key], f'NULL/empty/text {key}: {n.value}')
                    if key == 4:
                        require(buf.raw[:4] == b'text', 'Storage class changed')
                api.ok(api.close(st, 0), 'Close for reuse')
        with forward(api, db) as st:
            api.ok(api.setattr(st, 3, P(5), 0), 'Maximum length')
            start(api, st)
            require(chunk(api, st, 3, 5, 99) + chunk(api, st, 5, 2, 99) == DATA[:5], 'Maximum length')
        with forward(api, db) as st:
            buf, n = C.create_string_buffer(7), L()
            api.ok(api.bind(st, 1, -2, buf, 7, C.byref(n)), 'Bind binary')
            api.query(st, ONE)
            api.expect_state(st, api.fetch(st), '01004')
            require(buf.raw == DATA[:7] and n.value == len(DATA), 'Bound prefix')
        with forward(api, db) as st:
            start(api, st)
            buf, n = C.create_string_buffer(18), L()
            api.expect_state(st, api.getdata(st, 1, 1, buf, len(buf), C.byref(n)), '01004')
            require(buf.value == b"X'000102030405060" and n.value == len(DATA)*2+3, 'Hex conversion')
    require(markers(trace) == (7, 6, 7), f'Incremental API calls {markers(trace)}')
    with api.opened(replay) as db, forward(api, db) as st:
        start(api, st)
        require(chunk(api, st, 1, len(DATA)) == DATA[:1], 'Replay prefix')
    note('PASS binary chunks, bound key, NULL, empty, limit, close and replay', label, step)


def fallback(api, route, folder, note):
    for option, name in [('', 'default'), ('IncrementalBlob=0;', 'off'), ('IncrementalBlob=1;', 'fallback')]:
        trace = folder / (name + '.log')
        with api.opened(route(trace) + option + 'StepAPI=0;') as db:
            with api.handle(3, db) as st:
                api.ok(api.setattr(st, 6, P(3), 0), 'Static')
                start(api, st)
                consume(api, st, DATA)
            queries = [ONE] if name != 'fallback' else [
                'SELECT substr(payload,1) FROM files WHERE rowid=1',
                'SELECT f.payload FROM files f JOIN files g ON g.id=f.id WHERE f.id=1',
                'SELECT payload FROM files WHERE rowid=1 OR rowid=2',
                'SELECT payload FROM ordinary_view WHERE id=1',
                'SELECT payload FROM no_rowid WHERE id=1',
                'SELECT payload FROM masked WHERE rowid=1',
                'SELECT payload FROM descending WHERE id=1',
                'SELECT computed FROM derived WHERE rowid=1']
            if name == 'fallback':
                with forward(api, db) as st:
                    api.ok(api.prepare(st, api.inbuf(ONE), -3), 'Prepare before TEMP view')
                    api.sql(db, 'CREATE TEMP VIEW files AS SELECT id,payload,rowid AS rowid FROM main.files '
                                'UNION ALL SELECT id,payload,rowid AS rowid FROM main.files')
                    api.ok(api.execute(st), 'Execute with TEMP view')
                    for _ in range(2):
                        api.ok(api.fetch(st), 'TEMP view row')
                        consume(api, st, DATA)
                    api.ok(api.fetch(st), 'End TEMP view', (100,))
                api.sql(db, 'DROP VIEW temp.files')
            for sql in queries:
                with forward(api, db) as st:
                    start(api, st, sql)
                    consume(api, st, DATA)
        require(markers(trace) == (0, 0, 0), f'Unexpected incremental path {name}')
    note('PASS default off, explicit off, static, expression, join, view, shadowed key and fallback')


def peers(api, base, path, folder, cli, note):
    # Disposable copy, separate SQLite connection. DELETE mode demonstrates
    # actual lock lifetimes. WAL permits a peer commit during the read.
    target = folder / 'peer.db'
    target.write_bytes(path.read_bytes())
    cs = base.replace(str(path), str(target)) + 'IncrementalBlob=1;StepAPI=1;'

    def lock(busy):
        # A separate process matters on POSIX. SQLite copies in a single
        # process can share fcntl locks even with distinct connections.
        shell(cli, target, 'BEGIN EXCLUSIVE; ROLLBACK', 'locked' if busy else None)

    with api.opened(cs) as db:
        for action in ('close', 'drop', 'fetch', 'finish'):
            with forward(api, db) as st:
                start(api, st)
                require(chunk(api, st, 3, len(DATA)) == DATA[:3], 'Prefix')
                lock(True)
                if action == 'close':
                    api.ok(api.close(st, 0), 'Close partial')
                elif action == 'fetch':
                    api.ok(api.fetch(st), 'Skip partial', (100,))
                elif action == 'finish':
                    require(chunk(api, st, len(DATA), len(DATA)-3) == DATA[3:], 'Suffix')
                if action != 'drop':
                    lock(False)
            lock(False)
    require(shell(cli, target, 'PRAGMA journal_mode=WAL') == ['wal'], 'WAL')
    with api.opened(cs) as db, forward(api, db) as st:
        start(api, st)
        require(chunk(api, st, 3, len(DATA)) == DATA[:3], 'WAL prefix')
        shell(cli, target, "UPDATE files SET payload=x'112233' WHERE id=1")
        require(chunk(api, st, len(DATA), len(DATA)-3) == DATA[3:], 'Mixed peer versions')
        api.ok(api.close(st, 0), 'New snapshot')
        start(api, st)
        require(chunk(api, st, 3, 3) == bytes.fromhex('112233'), 'Stale peer data')
        api.ok(api.close(st, 0), 'Close reader')
        start(api, st)
        chunk(api, st, 1, 3)
        api.sql(db, "UPDATE files SET payload=x'445566' WHERE id=1")
        for _ in range(2):
            api.expect_state(st, api.getdata(st, 1, -2, C.create_string_buffer(2), 2, C.byref(L())), 'HY000')
        api.ok(api.close(st, 0), 'Close expired')
        start(api, st)
        require(chunk(api, st, 3, 3) == bytes.fromhex('445566'), 'Reopen after invalidation')
    require(shell(cli, target, 'PRAGMA journal_mode=DELETE') == ['delete'], 'Release WAL')
    require(shell(cli, target, 'PRAGMA integrity_check') == ['ok'], 'Peer integrity')
    note('PASS lock release, WAL snapshot, expired handle and retry')


def fixture(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript('''
            CREATE TABLE files(id INTEGER PRIMARY KEY,payload BLOB);
            INSERT INTO files VALUES(2,NULL),(3,X''),(4,'text');
            CREATE VIEW ordinary_view AS SELECT * FROM files;
            CREATE TABLE no_rowid(id INTEGER PRIMARY KEY,payload BLOB) WITHOUT ROWID;
            CREATE TABLE masked(rowid INTEGER,payload BLOB);
            CREATE TABLE descending(id INTEGER PRIMARY KEY DESC,payload BLOB);
            CREATE TABLE derived(payload BLOB, computed BLOB AS (payload) STORED);
        ''')
        db.executemany('INSERT INTO files VALUES(?,?)', [(1, DATA), (KEY, DATA)])
        db.execute('INSERT INTO no_rowid VALUES(1,?)', (DATA,))
        db.execute('INSERT INTO masked(_rowid_,payload,rowid) VALUES(2,?,1)', (DATA,))
        db.execute('INSERT INTO descending(_rowid_,payload,id) VALUES(2,?,1)', (DATA,))
        db.execute('INSERT INTO derived(payload) VALUES(?)', (DATA,))
        db.commit()


def profile_check(api, name, save, trace):
    save(1)
    dsn = f'DSN={name};'
    for login, options in [(True, name), (False, dsn + 'IncrementalBlob=0;'), (False, dsn)]:
        with api.opened(options, login=login) as db, forward(api, db) as st:
            start(api, st)
            consume(api, st, DATA)
    replay = api.completed
    require('IncrementalBlob=' not in replay, 'DSN inheritance frozen')
    save(0)
    with api.opened(replay) as db, forward(api, db) as st:
        start(api, st)
        consume(api, st, DATA)
    require(markers(trace) == (2, 2, 2), f'DSN trace {markers(trace)}')


@contextmanager
def trace_route(base, dll, path, folder, manager, note):
    if not WIN:
        from test_engine_options import profile

        yield lambda target: base + f'Tracefile={target};'
        trace = folder / 'profile.log'
        with profile(dll, path, folder, note) as (name, update):
            update(dict(MaxValueLength=10000000, MaxSQLLength=10000, Tracefile=trace))
            profile_check(CursorAPI(manager, 'W', False), name,
                          lambda value: update(dict(IncrementalBlob=value)), trace)
        note('PASS unixODBC profile, SQLConnect, override and replay')
        return

    import winreg
    from test_windows_odbc import ODBC_INI, user_dsn

    # The Windows driver deliberately ignores Tracefile in connection strings.
    with user_dsn(winreg, path, dll, 0, 0, 0) as name:
        note('Temporary User DSN', name)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
            def route(target):
                winreg.SetValueEx(key, 'Tracefile', 0, winreg.REG_SZ, str(target))
                return f'DSN={name};'

            yield route
            api = CursorAPI(manager, 'W', False)
            change = C.WinDLL('odbccp32').SQLConfigDataSource
            change.argtypes, change.restype = [P, S, C.c_char_p, C.c_char_p], C.c_int

            def save(value):
                fields = f'DSN={name}\0IncrementalBlob={value}\0\0'.encode('ascii')
                require(change(None, 2, DRIVER.encode('ascii'), fields), 'ConfigDSN')

            trace = folder / 'profile.log'
            route(trace)
            profile_check(api, name, save, trace)
    note('PASS ConfigDSN, SQLConnect, override, replay and cleanup')


def peak_kib():
    if not WIN:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

    class Counters(C.Structure):
        _fields_ = [('cb', C.c_uint32), ('faults', C.c_uint32), ('peak', C.c_size_t),
                    ('rest', C.c_size_t * 7)]

    kernel = C.WinDLL('kernel32')
    kernel.GetCurrentProcess.restype = P
    read = kernel.K32GetProcessMemoryInfo
    read.argtypes = [P, P, C.c_uint32]
    counts = Counters(cb=C.sizeof(Counters))
    require(read(kernel.GetCurrentProcess(), C.byref(counts), counts.cb), 'Peak working set')
    return counts.peak // 1024


def measure(api, base, enabled):
    with api.opened(base + f'StepAPI=1;CacheSize=-512;MmapSize=0;ReadOnly=1;IncrementalBlob={enabled};') as db:
        with forward(api, db) as st:
            h = sha256()
            before = peak_kib()
            start(api, st)
            for pos in range(0, LARGE, CHUNK):
                h.update(chunk(api, st, CHUNK, LARGE-pos, status=False))
            return before, peak_kib(), h.hexdigest()


def compare_memory(cli, folder, note):
    path = folder / 'peak.db'
    shell(cli, path, f'CREATE TABLE files(payload BLOB); INSERT INTO files VALUES(randomblob({LARGE}))')
    with closing(sqlite3.connect(path)) as db:
        h = sha256()
        with db.blobopen('files', 'payload', 1, readonly=True) as value:
            for part in iter(lambda: value.read(CHUNK), b''):
                h.update(part)
    peaks = []
    for enabled in (0, 1):
        cmd = [sys.executable, '-B', '-X', 'utf8', __file__, *sys.argv[1:], '--measure', str(path), str(enabled)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        require(proc.returncode == 0, f'Isolated read failed {proc.stderr} {proc.stdout}')
        before, peak, actual = proc.stdout.strip().splitlines()[-1].split()
        require(actual == h.hexdigest(), 'Large binary mismatch')
        peaks.append(int(peak) - int(before))
        note('Peak KiB', enabled, before, peak, 'growth', peaks[-1], 'SHA256', actual)
    require(peaks[1] < peaks[0], f'No peak reduction {peaks}')
    note('PASS lower peak memory', LARGE, 'bytes, chunk', CHUNK)


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--measure', nargs=2, help=argparse.SUPPRESS)
    if WIN:
        parser.add_argument('--package', required=True)
        parser.add_argument('--manifest', required=True)
        args = parser.parse_args()
        dll, cli, installer = installed(args)
        direct, manager = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--cli', type=Path, required=True)
        args = parser.parse_args()
        dll, cli = args.library.resolve(strict=True), args.cli.resolve(strict=True)
        direct, manager = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    prefix = f'Driver={{{DRIVER if WIN else dll}}};NoCreat=1;'
    api = CursorAPI(direct, 'W', True)
    if args.measure:
        path, enabled = args.measure
        require(enabled in ('0', '1') and Path(path).is_file() and Path(path).name == 'peak.db'
                and Path(path).resolve().parent.parent == ROOT / 'logs'
                and not any(c in path for c in ';{}'), 'Invalid measurement')
        print(*measure(api, prefix + f'Database={path};', enabled))
        return
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    (folder / 'empty.rc').touch()
    path = folder / 'blob.db'
    fixture(path)
    before = digest(path)
    base = prefix + f'Database={path};'
    with trace_route(base, dll, path, folder, manager, note) as route:
        fallback(api, route, folder, note)
        for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
            for step in (0, 1):
                exercise(CursorAPI(lib, mode, lib is direct), lib, route, folder, label, step, note)
    peers(api, base, path, folder, cli, note)
    compare_memory(cli, folder, note)
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    require(digest(path) == before and shell(cli, path, 'PRAGMA integrity_check', readonly=True) == ['ok'],
            'Fixture changed')
    note('PASS incremental BLOB reads', before)


if __name__ == '__main__':
    if '--measure' in sys.argv:
        run(None, None)
        sys.exit(0)
    folder = ROOT / 'logs' / ('blob-read-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args, flush=True)

        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL incremental BLOB reads')
            sys.exit(1)
