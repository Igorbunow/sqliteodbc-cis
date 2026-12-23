"""Verify fixed-size SQLite BLOB writes, rollback, lock ownership and peak memory."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import Timer
import traceback

from test_cursor_values import CursorAPI, DRIVER, L, P, ROOT, S, WIN, require
from test_engine_features import digest, installed, shell

from test_blob_read import CHUNK, DATA, KEY, LARGE, peak_kib, trace_route

UPDATE = 'UPDATE files SET payload=? WHERE id=1'
INSERT = 'INSERT INTO main."files"("id",payload) VALUES(?,?)'
FLAGS = 'IncrementalBlob=1;StrictDataLength=1;'


@contextmanager
def transfer(api, db, sql, size, key=None, expected_status=None):
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare ' + sql)
        indicator = L(-2 if size is None else -100-size)
        buf, token = C.create_string_buffer(8), P()
        index = 2 if key is not None and sql == INSERT else 1
        if key is not None:
            k, n = C.c_int64(key), L(8)
            api.ok(api.bindparam(st, 3-index, 1, -25, -5, 19, 0, C.byref(k), 8, C.byref(n)), 'Key')
        api.ok(api.bindparam(st, index, 1, -2, -4, 0, 0, buf, 8, C.byref(indicator)), 'Binary')
        if api.direct:
            status, processed = C.c_ushort(99), C.c_size_t(99)
            api.ok(api.setattr(st, 20, C.byref(status), 0), 'Parameter status')
            api.ok(api.setattr(st, 21, C.byref(processed), 0), 'Parameters processed')
        api.ok(api.execute(st), 'Execute', (99,))
        api.ok(api.paramdata(st, C.byref(token)), 'Token', (99,))
        require(token.value == C.addressof(buf), 'Wrong token')
        yield st
        if api.direct and expected_status is not None:
            require(processed.value == 1 and status.value == expected_status,
                    f'Parameter status {processed.value} {status.value}')


def finish(api, st, rows=1):
    api.ok(api.paramdata(st, C.byref(P())), 'Finish', (0,) if rows else (100,))
    if api.direct or rows:
        api.affected(st, rows)


def send(api, db, sql, data, key=None, rows=1, size=-1):
    if size == -1:
        size = len(data or b'')
    with transfer(api, db, sql, size, key, 0) as st:
        if data is None:
            api.ok(api.putdata(st, None, -1), 'NULL')
        else:
            for chunk in (data[:1], data[1:]):
                api.ok(api.putdata(st, chunk, len(chunk)), 'Chunk')
        finish(api, st, rows)


def exercise(api, route, path, folder, label, step, note):
    trace = folder / (label + str(step) + '.log')
    with api.opened(route(trace) + FLAGS + f'StepAPI={step};') as db:
        api.sql(db, f'DELETE FROM files WHERE id={KEY}')
        send(api, db, INSERT, DATA[::-1], KEY)
        send(api, db, 'UPDATE main."files" SET "payload"=? WHERE id=?', DATA, 1)
        send(api, db, 'UPDATE files SET payload=? WHERE rowid=2', b'')
        send(api, db, 'UPDATE files SET payload=? WHERE id=3', None)
        send(api, db, 'UPDATE files SET payload=? WHERE id=-47', b'missing', rows=0)
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute('SELECT * FROM files ORDER BY id').fetchall()
        require(rows == [(1, DATA), (2, b''), (3, None), (KEY, DATA[::-1])], 'Stored values')
    lines = trace.read_bytes().splitlines()
    counts = [lines.count(b'-- sqlite3_blob_' + op) for op in (b'open', b'write', b'close')]
    require(counts == [3, 2, 3], f'Unexpected API trace {counts}')
    note('PASS', label, 'StepAPI', step, 'insert/update, BIGINT, empty, NULL, missing, markers', counts)


def fallback(api, route, folder, note):
    trace = folder / 'fallback.log'
    for options, size in [('StrictDataLength=1;', 2), ('IncrementalBlob=1;', 1), (FLAGS, None)]:
        with api.opened(route(trace) + options) as db:
            send(api, db, UPDATE, b'ab', size=size)
            api.sql(db, "SELECT payload=X'6162' FROM files WHERE id=1", 1)
    with api.opened(route(trace) + FLAGS) as db:
        api.sql(db, 'CREATE TEMP TRIGGER temp_log AFTER UPDATE ON temp_trigger '
                    'BEGIN INSERT INTO audit VALUES(NEW.payload); END')
        send(api, db, UPDATE + ' OR id=2', b'cd', rows=2)
        for table in ('indexed', 'checked', 'generated', 'triggered', 'without_id', 'temp_trigger'):
            send(api, db, f'UPDATE "{table}" SET payload=? WHERE id=1', b'ab')
            api.sql(db, f'''SELECT payload=X'6162' FROM "{table}" WHERE id=1''', 1)
        api.sql(db, 'SELECT count(*) FROM audit WHERE data=X\'6162\'', 2)
        api.sql(db, 'SELECT n FROM generated WHERE id=1', 97)
        api.sql(db, 'CREATE TEMP TABLE files(id INTEGER PRIMARY KEY, payload BLOB)')
        api.sql(db, 'INSERT INTO files VALUES(1,NULL)')
        send(api, db, UPDATE, b'ef')
        api.sql(db, "SELECT payload=X'6566' FROM temp.files", 1)
        api.sql(db, "SELECT payload=X'6364' FROM main.files WHERE id=1", 1)
    require(b'-- sqlite3_blob_' not in trace.read_bytes(), 'Ineligible statement streamed')
    note('PASS disabled, hint, unknown, multi-row, index, CHECK, generated, triggers, WITHOUT ROWID, TEMP')


def transactions(api, lib, base, cli, path, note):
    cancel = lib.SQLCancel
    cancel.argtypes, cancel.restype = [P], S

    def peer(hex_value, busy):
        require(shell(cli, path, 'SELECT hex(payload) FROM files WHERE id=1', readonly=True) == [hex_value],
                'Peer saw incorrect data')
        shell(cli, path, 'BEGIN IMMEDIATE; ROLLBACK', 'locked' if busy else None)

    with api.opened(base + FLAGS + 'Timeout=80;') as db:
        api.sql(db, "UPDATE files SET payload=X'11' WHERE id=1")
        with api.handle(3, db) as other:
            for action in ('short', 'excess', 'null', 'cancel', 'drop', 'success'):
                error = 5 if action in ('short', 'excess', 'null') else None
                with transfer(api, db, UPDATE, 2, expected_status=error) as st:
                    api.ok(api.putdata(st, b'a', 1), 'First byte')
                    peer('11', True)
                    if action == 'short':
                        api.expect_state(st, api.paramdata(st, C.byref(P())), '22026')
                    elif action == 'excess':
                        api.expect_state(st, api.putdata(st, b'bc', 2), '22001')
                    elif action == 'null':
                        api.expect_state(st, api.putdata(st, None, -1), 'HY020')
                    elif action == 'cancel':
                        api.expect_state(other, api.exec(other, api.inbuf('DELETE FROM files'), -3), 'HY010')
                        api.expect_state(db, api.end(2, db, 0), 'HY010', kind=2)
                        api.ok(cancel(st), 'Cancel')
                        api.ok(api.close(st, 0), 'Release cancelled write')
                    elif action == 'success':
                        api.ok(api.putdata(st, b'b', 1), 'Second byte')
                        peer('11', True)
                        finish(api, st)
                peer('6162' if action == 'success' else '11', False)
        with transfer(api, db, INSERT, 2, KEY, 5) as st:
            api.expect_state(st, api.putdata(st, b'xx', 2), '23000')
        peer('6162', False)
        api.ok(api.setdb(db, 102, None, 0), 'Manual transaction')
        api.sql(db, "INSERT INTO files VALUES(42,X'44')")
        with transfer(api, db, INSERT, 2, 43) as st:
            api.ok(api.putdata(st, b'a', 1), 'Cancelled insert')
            api.ok(cancel(st), 'Cancel in caller transaction')
        api.sql(db, 'SELECT last_insert_rowid()=42', 1)
        api.sql(db, 'SELECT count(*) FROM files WHERE id IN (42,43)', 1)
        with transfer(api, db, UPDATE, 2) as st:
            api.ok(api.putdata(st, b'x', 1), 'Short update')
            api.expect_state(st, api.paramdata(st, C.byref(P())), '22026')
        api.sql(db, "SELECT payload=X'6162' FROM files WHERE id=1", 1)
        send(api, db, UPDATE, b'xy')
        peer('6162', True)
        api.ok(api.end(2, db, 0), 'Commit')
        peer('7879', False)
        send(api, db, UPDATE, b'zz')
        api.ok(api.end(2, db, 1), 'Rollback')
        peer('7879', False)
        api.ok(api.setdb(db, 102, P(1), 0), 'Autocommit')
    # Hold competing locks in a separate process, including a reader which
    # allows the write but blocks the outermost RELEASE in DELETE mode.
    for lock in ('BEGIN IMMEDIATE', 'BEGIN'):
        child = subprocess.Popen([str(cli), '-batch', '-bail', '-init', 'empty.rc', path.name],
                                 cwd=path.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        timer = Timer(30, child.kill)
        timer.start()
        try:
            child.stdin.write((lock + ';\nSELECT hex(payload) FROM files WHERE id=1;\n').encode('ascii'))
            child.stdin.flush()
            require(child.stdout.readline().strip() == b'7879', 'CLI lock acquisition')
            with api.opened(base + FLAGS + 'Timeout=80;') as db, transfer(api, db, UPDATE, 2) as st:
                rc = api.putdata(st, b'xx', 2)
                if lock == 'BEGIN':
                    api.ok(rc, 'Write before blocked release')
                    rc = api.paramdata(st, C.byref(P()))
                api.expect_state(st, rc, 'HY000')
        finally:
            try:
                child.communicate(b'ROLLBACK;\n')
            finally:
                timer.cancel()
                timer.join()
            require(child.returncode == 0, 'CLI unlock')
        peer('7879', False)
    require(shell(cli, path, 'SELECT id FROM files WHERE id IN (42,43)', readonly=True) == ['42'],
            'Wrong transaction contents')
    note('PASS peer isolation, short, excess, NULL error, cancel, drop, conflict, manual commit/rollback, busy')


def measure(api, base, enabled):
    with api.opened(base + f'CacheSize=-512;MmapSize=0;StrictDataLength=1;IncrementalBlob={enabled};') as db:
        with transfer(api, db, UPDATE, LARGE, expected_status=0) as st:
            h = sha256()
            before = peak_kib()
            for pos in range(0, LARGE, CHUNK):
                block = DATA[:min(LARGE-pos, CHUNK)]
                h.update(block)
                api.ok(api.putdata(st, block, len(block)), 'Large chunk')
            finish(api, st)
            return before, peak_kib(), h.hexdigest()


def compare_memory(cli, folder, note):
    peaks = []
    for enabled in (0, 1):
        path = folder / f'peak{enabled}.db'
        shell(cli, path, 'CREATE TABLE files(payload BLOB, id INTEGER PRIMARY KEY); INSERT INTO files VALUES(NULL,1)')
        cmd = [sys.executable, '-B', '-X', 'utf8', __file__, *sys.argv[1:], '--measure', str(path), str(enabled)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        require(proc.returncode == 0, f'Isolated write failed {proc.stderr} {proc.stdout}')
        before, peak, actual = proc.stdout.strip().splitlines()[-1].split()
        with closing(sqlite3.connect(path)) as db:
            h = sha256()
            with db.blobopen('files', 'payload', 1, readonly=True) as value:
                require(len(value) == LARGE, 'Size')
                for part in iter(lambda: value.read(CHUNK), b''):
                    h.update(part)
            require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Peak integrity')
        require(actual == h.hexdigest(), 'Large binary mismatch')
        peaks.append(int(peak) - int(before))
        note('Peak KiB', enabled, before, peak, 'growth', peaks[-1], 'SHA256', actual)
    require(peaks[1] < peaks[0], f'No peak reduction {peaks}')
    note('PASS lower peak memory', LARGE, 'bytes, chunk', CHUNK)


def fixture(path):
    with closing(sqlite3.connect(path)) as db:
        db.executescript('''
            CREATE TABLE files(id INTEGER PRIMARY KEY,payload BLOB);
            INSERT INTO files VALUES(1,NULL),(2,NULL),(3,NULL);
            CREATE TABLE audit(data BLOB);
            CREATE TABLE "indexed"(id INTEGER PRIMARY KEY,payload BLOB);
            CREATE INDEX ix ON "indexed"(payload);
            CREATE TABLE checked(id INTEGER PRIMARY KEY,payload BLOB CHECK(payload=X'6162'));
            CREATE TABLE generated(id INTEGER PRIMARY KEY,payload BLOB,n INTEGER AS (unicode(payload)) STORED);
            CREATE TABLE triggered(id INTEGER PRIMARY KEY,payload BLOB);
            CREATE TRIGGER log AFTER UPDATE ON triggered BEGIN INSERT INTO audit VALUES(NEW.payload); END;
            CREATE TABLE temp_trigger(id INTEGER PRIMARY KEY,payload BLOB);
            CREATE TABLE without_id(id INTEGER PRIMARY KEY,payload BLOB) WITHOUT ROWID;
        ''')
        for table in ('indexed', 'checked', 'generated', 'triggered', 'without_id', 'temp_trigger'):
            db.execute(f'INSERT INTO "{table}"(id,payload) VALUES(1,NULL)')
        db.execute("INSERT INTO files VALUES(?,NULL)", (KEY,))
        db.commit()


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
        require(enabled in ('0', '1') and Path(path).is_file() and Path(path).name == f'peak{enabled}.db'
                and Path(path).resolve().parent.parent == ROOT / 'logs'
                and Path(path).resolve().parent.name.startswith('blob-write-')
                and not any(c in path for c in ';{}'), 'Invalid measurement')
        print(*measure(api, prefix + f'Database={path};', enabled))
        return
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    (folder / 'empty.rc').touch()
    compare_memory(cli, folder, note)
    path = folder / 'blob.db'
    fixture(path)
    base = prefix + f'Database={path};'
    with trace_route(base, dll, path, folder, manager, note) as route:
        fallback(api, route, folder, note)
        for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
            for step in (0, 1):
                exercise(CursorAPI(lib, mode, lib is direct), route, path, folder, label, step, note)
    transactions(api, direct, base, cli, path, note)
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    require(shell(cli, path, 'PRAGMA integrity_check', readonly=True) == ['ok'],
            'Integrity')
    note('PASS incremental BLOB writes', digest(path))


if __name__ == '__main__':
    if '--measure' in sys.argv:
        run(None, None)
        sys.exit(0)
    folder = ROOT / 'logs' / ('blob-write-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL incremental BLOB writes')
            sys.exit(1)
