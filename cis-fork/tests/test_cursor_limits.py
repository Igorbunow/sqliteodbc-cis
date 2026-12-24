"""Verify SELECT and catalog limits, cursor counts and StepAPI reader lifetime."""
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
from test_windows_default_ctype import DRIVER, I, L, P, S, U, UL, require

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
QUERY = 'SELECT id,v FROM parts ORDER BY id'
UPDATE = 'UPDATE parts SET v=v+1 WHERE id=2'


def header(api, st, expected):
    for _ in range(2):
        n = L(-99)
        api.ok(api.diag(3, st, 0, -1249, C.byref(n), 0, None), 'SQL_DIAG_CURSOR_ROW_COUNT')
        require(n.value == expected, f'Cursor count {n.value} expected {expected}')


def option(api, st, key, value):
    api.ok(api.setattr(st, key, P(value), 0), f'Set attribute {key}={value}')


def scans(api, db, step, kind, note):
    large_limit = 2**32 + 1 if C.sizeof(UL) == 8 else 2**32 - 1
    streamed = step and kind == 0
    bits = I()
    api.ok(api.info(db, (147, 151, 145, 168)[kind], C.byref(bits), 4, None), 'Cursor capabilities')
    require(bits.value & 0x3f80 == (0x880 if streamed else 0x1880), f'Mask {bits.value:#x}')
    for width in (1, 2, 3):
        with api.handle(3, db) as st:
            option(api, st, 6, kind)
            option(api, st, 27, width)
            count, status = UL(), (U * width)()
            ids, lengths = (I * width)(), (L * width)()
            option(api, st, 26, C.addressof(count))
            option(api, st, 25, C.addressof(status))
            api.ok(api.bind(st, 1, 4, ids, 4, lengths), 'Bind key')
            api.ok(api.prepare(st, api.inbuf(QUERY), -3), 'Prepare ordered result')
            for limit in (2, 1, 4, 5, 0, large_limit):
                note('Testing', 'scan', step, kind, width, limit)
                option(api, st, 1, limit)
                require(api.attr(st, 1) == limit, 'Truncated SQL_ATTR_MAX_ROWS')
                api.ok(api.execute(st), 'Execute ordered result')
                size = min(limit or 5, 5)
                header(api, st, -1 if streamed else size)
                require(api.attr(st, 6) == kind, 'Unexpected cursor fallback')
                for start in range(0, size, width):
                    n = min(width, size - start)
                    api.ok(api.fetch(st), 'Fetch block')
                    require(count.value == n and ids[:n] == list(range(start+1, start+n+1)),
                            f'Fetched {count.value} rows, keys {ids[:]}')
                    require(status[:] == [0]*n + [3]*(width-n), f'Row status {status[:]}')
                    complete = n < width or start+n == limit
                    header(api, st, -1 if streamed and not complete else size)
                    require(api.attr(st, 14) == start+1, 'Wrong SQL_ATTR_ROW_NUMBER')
                    if width == 1:
                        api.read(st, 1, 4, (bytes(I(start+1)), 4))
                for _ in range(2):
                    require(api.fetch(st) == 100 and count.value == 0, 'Expected exhausted cursor')
                    header(api, st, size)
                api.ok(api.close(st, 0), 'Close for reexecution')
                if api.direct:
                    header(api, st, 0)


def catalogs(api, db, note):
    for name in ('SQLColumns', 'SQLGetTypeInfo'):
        with api.handle(3, db) as st:
            for limit in (1, 0):
                note('Testing', name, limit)
                option(api, st, 1, limit)
                if name == 'SQLColumns':
                    rc = api.columns(st, None, 0, None, 0, api.inbuf('parts'), -3, None, 0)
                else:
                    rc = api.typeinfo(st, 0)
                api.ok(rc, name)
                rows = 0
                while True:
                    rc = api.fetch(st)
                    if rc == 100:
                        break
                    api.ok(rc, 'Fetch ' + name)
                    rows += 1
                require(rows == 1 if limit else rows > 1, f'{name} returned {rows} rows')
                header(api, st, rows)
                api.ok(api.close(st, 0), 'Close ' + name)


def boundaries(api, db, peer, step, note):
    note('Testing', 'reader lock and retained value', step)
    with api.handle(3, db) as st:
        option(api, st, 6, 0)
        option(api, st, 1, 2)
        api.ok(api.exec(st, api.inbuf(QUERY), -3), 'Open reader')
        api.ok(api.fetch(st), 'First row')
        if step:
            with api.handle(3, peer) as writer:
                require(api.exec(writer, api.inbuf(UPDATE), -3) == -1, 'Expected active reader lock')
        api.ok(api.fetch(st), 'Second row')
        # Keep the cursor positioned while another connection commits.
        api.sql(peer, UPDATE)
        header(api, st, 2)
        api.read(st, 2, 4, (bytes(I(20)), 4))
        require(api.fetch(st) == 100, 'Read beyond cap')
        api.sql(peer, 'SELECT v FROM parts WHERE id=2', 21)

    note('Testing', 'no extra evaluation and empty result', step)
    with api.handle(3, db) as st:
        option(api, st, 6, 0)
        option(api, st, 1, 2)
        query = 'SELECT CASE WHEN id=3 THEN abs(-9223372036854775808) ELSE id END FROM parts ORDER BY id'
        api.ok(api.exec(st, api.inbuf(query), -3), 'Dangerous third row')
        for _ in range(2):
            api.ok(api.fetch(st), 'Allowed row')
        require(api.fetch(st) == 100, 'Evaluated excluded row')
        header(api, st, 2)
        api.ok(api.close(st, 0), 'Close capped reader')
        api.ok(api.exec(st, api.inbuf('SELECT id FROM parts WHERE id<0'), -3), 'Empty')
        require(api.fetch(st) == 100, 'Expected no rows')
        header(api, st, 0)

    note('Testing', 'DML, RETURNING and manual rollback', step)
    api.ok(api.setdb(db, 102, P(0), 0), 'Manual commit')
    try:
        with api.handle(3, db) as st:
            option(api, st, 1, 2)
            for suffix in ('', ' RETURNING id'):
                sql = 'UPDATE parts SET v=v+10' + suffix
                api.ok(api.exec(st, api.inbuf(sql), -3), sql)
                header(api, st, 2 if suffix else 0)
                api.affected(st, 5)
                if suffix:
                    for _ in range(2):
                        api.ok(api.fetch(st), 'RETURNING row')
                    require(api.fetch(st) == 100, 'Too many RETURNING rows')
                api.ok(api.close(st, 0), 'Close update')
            api.sql(db, 'SELECT sum(v) FROM parts', 251)
            api.sql(peer, 'SELECT sum(v) FROM parts', 151)
    finally:
        api.ok(api.end(2, db, 1), 'Rollback')
        api.ok(api.setdb(db, 102, P(1), 0), 'Restore autocommit')
    api.sql(peer, 'SELECT sum(v) FROM parts', 151)


def transitions(api, db, more, note):
    note('Testing', 'bookmark and partial final rowset')
    with api.handle(3, db) as st:
        option(api, st, 6, 0)
        option(api, st, 12, 2)
        option(api, st, 27, 2)
        option(api, st, 1, 3)
        keys, lengths = (C.c_int64 * 2)(), (L * 2)()
        api.ok(api.bind(st, 0, -2, keys, 8, lengths), 'Bind variable bookmarks')
        api.ok(api.exec(st, api.inbuf(QUERY), -3), 'Bookmark reader')
        api.ok(api.fetch(st), 'First two keys')
        require(keys[:] == [1, 2], f'First bookmarks {keys[:]}')
        api.ok(api.fetch(st), 'Last key')
        require(keys[0] == 3 and lengths[0] == 8, 'Last bookmark')
        header(api, st, 3)
        require(api.fetch(st) == 100, 'Duplicate final bookmark')

    note('Testing', 'new counts on SQLMoreResults')
    with api.handle(3, db) as st:
        option(api, st, 6, 0)
        option(api, st, 1, 2)
        batch = QUERY + '; SELECT id FROM parts WHERE id=5'
        api.ok(api.exec(st, api.inbuf(batch), -3), 'Two results')
        for _ in range(2):
            api.ok(api.fetch(st), 'First result')
        header(api, st, 2)
        api.ok(more(st), 'Next result without an extra fetch')
        api.ok(api.fetch(st), 'Second result')
        api.read(st, 1, 4, (bytes(I(5)), 4))
        require(api.fetch(st) == 100, 'Extra row in second result')
        header(api, st, 1)
        require(more(st) == 100, 'Extra result')
        if api.direct:
            header(api, st, 0)


def partial_counts(api, db, cancel, unit):
    """Inspect the header before SQLRowCount clears it, then retry after rollback."""
    cancel.argtypes, cancel.restype = [P], S
    for returning in (False, True):
        for abort in (False, True):
            with api.handle(3, db) as st:
                sql = 'INSERT INTO hits VALUES(?)' + (' RETURNING id' if returning else '')
                ids, sizes = (I * 3)(1, 2, 3), (L * 3)(4, 4, -2)
                option(api, st, 22, 3)
                api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare retry')
                api.ok(api.bindparam(st, 1, 1, 4, 4, 10, 0, ids, 4, sizes), 'Bind retry')
                for retry in (False, True):
                    api.sql(db, 'BEGIN')
                    try:
                        if retry:
                            sizes[2] = 4
                            api.ok(api.execute(st), 'Retry same array')
                        else:
                            token = P()
                            require(api.execute(st) == 99 and api.paramdata(st, C.byref(token)) == 99,
                                    'Expected third set')
                            api.ok(api.putdata(st, C.byref(I(1)), 4), 'Supply duplicate')
                            if abort:
                                api.ok(cancel(st), 'Cancel after put')
                            else:
                                require(api.paramdata(st, C.byref(token)) == -1, 'Expected duplicate')
                                api.expect_state(st, -1, '23000')
                        rows = 3 if retry else 2
                        header(api, st, rows if retry and returning else 0)
                        api.affected(st, reported_total(unit, rows))
                        if retry and returning:
                            api.ok(api.close(st, 0), 'Close retry cursor')
                        api.sql(db, 'SELECT count(*) FROM hits', rows)
                        api.sql(db, 'SELECT count(*) FROM audit', rows * 2)
                    finally:
                        api.sql(db, 'ROLLBACK')
                    api.sql(db, 'SELECT count(*) FROM hits', 0)


def reported_total(unit, rows):
    total = unit * rows
    return total if total < 1 << (8 * C.sizeof(L) - 1) else -1


def write_counts(api, db, more, cancel, note, unit=1):
    """The native boundary harness scales only the reported direct changes."""
    def check(st, count, rows=0):
        header(api, st, rows)
        api.affected(st, count)

    note('Testing', 'direct changes, triggers, arrays, RETURNING and batch counts', unit)
    api.sql(db, 'CREATE TABLE hits(id INTEGER PRIMARY KEY)')
    api.sql(db, 'CREATE TABLE audit(id INTEGER)')
    api.sql(db, 'CREATE TEMP TRIGGER record AFTER INSERT ON hits BEGIN '
            'INSERT INTO audit VALUES(new.id),(new.id); END')
    api.sql(db, 'CREATE TEMP VIEW edits AS SELECT * FROM hits')
    api.sql(db, 'CREATE TEMP TRIGGER forward INSTEAD OF INSERT ON edits BEGIN '
            'INSERT INTO hits VALUES(new.id); END')
    if api.direct:
        partial_counts(api, db, cancel, unit)
        note('PASS partial counts, cancel, rollback and retry', unit)
    for returning in (False, True):
        for deferred in (False, True):
            api.sql(db, 'BEGIN')
            try:
                with api.handle(3, db) as st:
                    sql = 'INSERT INTO hits VALUES(?)' + (' RETURNING id' if returning else '')
                    values, sizes = (I * 3)(1, 2, 3), (L * 3)(4, -2 if deferred else 4, 4)
                    option(api, st, 22, 3)
                    if returning:
                        option(api, st, 1, 2)
                    api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare array')
                    api.ok(api.bindparam(st, 1, 1, 4, 4, 10, 0, values, 4, sizes), 'Bind ids')
                    rc = api.execute(st)
                    if deferred:
                        token = P()
                        require(rc == 99 and api.paramdata(st, C.byref(token)) == 99,
                                'Expected data for set 2')
                        api.ok(api.putdata(st, C.byref(I(2)), 4), 'Supply second id')
                        rc = api.paramdata(st, C.byref(token))
                    api.ok(rc, 'Execute array')
                    check(st, reported_total(unit, 3), 2 if returning else 0)
                    if returning:
                        for key in (1, 2):
                            api.ok(api.fetch(st), 'Fetch RETURNING')
                            api.read(st, 1, 4, (bytes(I(key)), 4))
                        require(api.fetch(st) == 100, 'Unexpected third row past MAX_ROWS')
                        api.affected(st, reported_total(unit, 3), header=0)
                api.sql(db, 'SELECT count(*) FROM hits', 3)
                api.sql(db, 'SELECT count(*) FROM audit', 6)
            finally:
                api.sql(db, 'ROLLBACK')
            api.sql(db, 'SELECT count(*) FROM hits', 0)

    with api.handle(3, db) as st:
        batch = ('INSERT INTO edits VALUES(1); INSERT INTO hits VALUES(2); '
                 'UPDATE hits SET id=id WHERE id=8')
        api.ok(api.exec(st, api.inbuf(batch), -3), 'View write')
        check(st, -1)
        api.ok(more(st), 'New count after unknown')
        check(st, reported_total(unit, 1))
        api.ok(more(st), 'No matching rows')
        check(st, 0)
        require(more(st) == 100, 'Extra batch result')
    api.sql(db, 'SELECT count(*) FROM hits', 2)
    api.sql(db, 'SELECT count(*) FROM audit', 4)
    note('PASS array and batch counts', unit)


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package')
        dll = verified_driver(parser.parse_args().package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        more = lib.SQLMoreResults
        more.argtypes, more.restype = [P], S
        for step in (0, 1):
            label = f'{route}-step{step}'
            note('Testing', label)
            path = folder / (label + '.db')
            with closing(sqlite3.connect(path, isolation_level=None)) as setup:
                require(setup.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',), label)
                setup.execute('CREATE TABLE parts(id INTEGER PRIMARY KEY,v INTEGER)')
                setup.executemany('INSERT INTO parts VALUES (?,?)', [(i, i*10) for i in range(1, 6)])
            settings = f'Driver={{{DRIVER if WIN else dll}}};Database={path};NoCreat=1;Timeout=200;StepAPI={step};'
            with api.opened(settings) as db, api.opened(settings) as peer:
                for kind in range(4):
                    scans(api, db, step, kind, note)
                catalogs(api, db, note)
                boundaries(api, db, peer, step, note)
            with api.opened(settings + 'MultiStatements=1;') as db:
                transitions(api, db, more, note)
                write_counts(api, db, more, lib.SQLCancel, note)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as verify:
                require(verify.execute('SELECT id FROM hits ORDER BY id').fetchall() == [(1,), (2,)],
                        'Unexpected committed direct writes')
                require(verify.execute('SELECT id FROM audit ORDER BY id').fetchall() ==
                        [(1,), (1,), (2,), (2,)], 'Unexpected trigger writes')
                require(verify.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
                require(verify.execute('SELECT v FROM parts ORDER BY id').fetchall() ==
                        [(10,), (21,), (30,), (40,), (50,)], 'Unexpected committed data')
            note('PASS cursor limits', label)
    note('PASS WRITE COUNTS 24 arrays 6 batches 8 direct failures and retries')
    note('PASS CURSOR LIMITS 432 scans 24 catalogs 6 peer commits')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('limits-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] != 'Testing':
                print(*args, flush=True)

        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL CURSOR LIMITS')
            sys.exit(1)
