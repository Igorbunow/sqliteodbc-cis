"""Check join metadata and concurrent updates with Windows ODBC or unixODBC."""
import argparse
from contextlib import contextmanager, nullcontext
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_windows_odbc import ODBC, P, S, L, I, require, textbuf, user_dsn

ROOT = Path(__file__).resolve().parent
WIN = sys.platform == 'win32'
OPTIONS = ((), ('ShortNames',), ('LongNames',), ('StepAPI',), ('LongNames', 'StepAPI'))
CHECKS_PER_CASE = 175


def manager():
    return C.WinDLL('odbc32.dll') if WIN else C.CDLL('libodbc.so.2')


def source(db, dll):
    if WIN:
        import winreg
        return user_dsn(winreg, db, dll, 1, 1, 1)
    return nullcontext(f'DRIVER={{{dll}}};Database={{{db}}};NoWCHAR=1;NoCreat=1;')


@contextmanager
def connection(api, env, name, mode, options):
    route = 'SQLDriverConnect' + mode
    if WIN:
        with api.connection(env, name, route, None, 1, 1, f'DSN={name};' + options) as (h, _):
            yield h
        return
    text = name + options
    arg = textbuf(text, mode) if mode == 'W' else C.create_string_buffer(text.encode('utf-8'))
    with api.handle(2, env) as h:
        api.ok(api.driverconnect[mode](h, None, arg, -3, None, 0, None, 0), 2, h, route, (0, 1))
        try:
            yield h
        finally:
            api.ok(api.disconnect(h), 2, h, 'SQLDisconnect')


def write_fixture(api, h, mode, note):
    def execute(sql):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    execute('CREATE TABLE Persist(id INTEGER PRIMARY KEY, data BLOB, tag TEXT)')
    api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Manual fixture transaction')
    try:
        execute("INSERT INTO Persist VALUES(4294967297,X'410042FF',NULL),(2,X'','')")
        api.ok(api.endtran(2, h, 0), 2, h, 'Commit fixture')
        execute("UPDATE Persist SET data=X'FF' WHERE id=4294967297")
        execute('DELETE FROM Persist WHERE id=2')
        execute('INSERT INTO Persist VALUES(3,NULL,NULL)')
        api.value(h, 'SELECT sum(id) FROM Persist', b'4294967300', mode=mode)
        api.ok(api.endtran(2, h, 1), 2, h, 'Rollback fixture')
        note('PASS fixture transaction', mode)
    finally:
        api.ok(api.endtran(2, h, 1), 2, h, 'Cleanup fixture transaction')
        api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Restore fixture autocommit')


def verify_disk(db, journal, note):
    # Open without changing journal settings or creating a missing database.
    conn = sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        actual = conn.execute('PRAGMA journal_mode').fetchone()[0]
        require(actual == journal.lower(), f'Unexpected journal after close: {actual}')
        rows = conn.execute('SELECT id,data,tag FROM Persist ORDER BY id').fetchall()
        require(rows == [(2, b'', ''), (4294967297, b'A\0B\xff', None)], f'Disk rows: {rows}')
        note('PASS independent SQLite read', journal)
        integrity = conn.execute('PRAGMA integrity_check').fetchall()
        require(integrity == [('ok',)], f'Integrity check: {integrity}')
        require(not conn.execute('PRAGMA foreign_key_check').fetchall(), 'Foreign key violation')
        note('PASS SQLite integrity', journal)
    finally:
        conn.close()


def verify_reopen(api, h, mode, note):
    api.value(h, 'SELECT count(*) FROM Persist', b'2', mode=mode)
    api.value(h, 'SELECT data FROM Persist WHERE id=4294967297', b'A\0B\xff', ctype=-2, mode=mode)
    api.value(h, 'SELECT tag FROM Persist WHERE id=4294967297', None, mode=mode)
    api.value(h, 'SELECT data FROM Persist WHERE id=2', b'', ctype=-2, mode=mode)
    api.value(h, 'SELECT tag FROM Persist WHERE id=2', b'', mode=mode)
    note('PASS ODBC reopen', mode)
    with api.handle(3, h) as st:
        api.exec(st, 'DROP TABLE Persist', mode)


def check_wal_snapshot(api, h, peer, mode, note):
    """A reader retains its snapshot across a concurrent WAL commit."""
    def execute(dbc, sql):
        with api.handle(3, dbc) as st:
            api.exec(st, sql, mode)

    query = 'SELECT v FROM WalTest'
    execute(h, 'CREATE TABLE WalTest(v INTEGER)')
    execute(h, 'INSERT INTO WalTest VALUES(1)')
    for turn_on in (False, True):
        for finish in ('commit', 'rollback'):
            api.ok(api.setattr(peer, 102, P(0), 0), 2, peer, 'Reader manual mode')
            api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Writer manual mode')
            try:
                api.value(peer, query, b'1', mode=mode)
                execute(h, 'UPDATE WalTest SET v=2')
                rc = api.setattr(h, 102, P(1), 0) if turn_on else api.endtran(2, h, 0)
                api.ok(rc, 2, h, 'Commit with active WAL reader')
                api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Writer autocommit')
                api.value(h, query, b'2', mode=mode)
                api.value(peer, query, b'1', mode=mode)
                with api.handle(3, peer) as st:
                    sql = 'UPDATE WalTest SET v=3'
                    rc = api.direct[mode](st, textbuf(sql, mode), -3)
                    diag = api.diagnostics(3, st)
                    note('Expected stale snapshot', rc, diag)
                    require(rc == -1 and any((native & 255) == 5 for _, native, _ in diag),
                            f'Expected SQLITE_BUSY on stale snapshot, got {rc} {diag}')
                api.value(peer, query, b'1', mode=mode)
                api.ok(api.endtran(2, peer, 1), 2, peer, 'Release stale snapshot')
                api.value(peer, query, b'2', mode=mode)
                execute(peer, 'UPDATE WalTest SET v=v+1')
                api.value(peer, query, b'3', mode=mode)
                api.value(h, query, b'2', mode=mode)
                api.ok(api.endtran(2, peer, int(finish == 'rollback')), 2, peer, 'Finish retry')
                api.value(h, query, b'3' if finish == 'commit' else b'2', mode=mode)
                note('PASS WAL snapshot', 'autocommit' if turn_on else 'explicit', finish, mode)
            finally:
                for dbc in (peer, h):
                    api.ok(api.endtran(2, dbc, 1), 2, dbc, 'Cleanup WAL transaction')
                    api.ok(api.setattr(dbc, 102, P(1), 0), 2, dbc, 'Restore autocommit')
            execute(h, 'UPDATE WalTest SET v=1')
    execute(h, 'DROP TABLE WalTest')


def check_savepoints(api, h, peer, mode, note):
    """Verify partial rollback and visibility before and after the outer transaction."""
    def execute(sql):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    snapshot = 'SELECT group_concat(id) FROM (SELECT id FROM SaveTest ORDER BY id)'
    execute('CREATE TABLE SaveTest(id INTEGER PRIMARY KEY)')
    execute('INSERT INTO SaveTest VALUES(1)')
    for action, expected in (('inner', b'1,2,3,5'), ('outer', b'1,2,5'),
                             ('release', b'1,2,3,4,5'), ('repeat', b'1,2,3,5')):
        for end, label in ((0, 'commit'), (1, 'rollback')):
            api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Savepoint manual mode')
            try:
                execute('INSERT INTO SaveTest VALUES(2)')
                execute('SAVEPOINT outer_point')
                execute('INSERT INTO SaveTest VALUES(3)')
                execute('SAVEPOINT inner_point')
                execute('INSERT INTO SaveTest VALUES(4)')
                if action in ('inner', 'repeat'):
                    execute('ROLLBACK TO inner_point')
                    if action == 'repeat':
                        execute('INSERT INTO SaveTest VALUES(6)')
                        execute('ROLLBACK TO inner_point')
                execute('RELEASE inner_point')
                if action == 'outer':
                    execute('ROLLBACK TO outer_point')
                execute('RELEASE outer_point')
                execute('INSERT INTO SaveTest VALUES(5)')
                api.value(h, snapshot, expected, mode=mode)
                api.value(peer, snapshot, b'1', mode=mode)
                api.ok(api.endtran(2, h, end), 2, h, 'Finish savepoint transaction')
                api.value(peer, snapshot, b'1' if end else expected, mode=mode)
                note('PASS savepoint', action, label, mode)
            finally:
                api.ok(api.endtran(2, h, 1), 2, h, 'Cleanup savepoints')
                api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Restore autocommit')
            if not end:
                execute('DELETE FROM SaveTest WHERE id<>1')
    execute('DROP TABLE SaveTest')


def check_conflict_rollback(api, h, peer, mode, note, trigger=False):
    """Distinguish engine rollback from a statement-only constraint failure."""
    def execute(sql):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    snapshot = 'SELECT group_concat(id) FROM (SELECT id FROM ConflictTest ORDER BY id)'
    execute('CREATE TABLE ConflictTest(id INTEGER PRIMARY KEY)')
    execute('INSERT INTO ConflictTest VALUES(1)')
    for policy in ('ROLLBACK', 'ABORT'):
        if trigger:
            execute(f"CREATE TRIGGER stop_write BEFORE INSERT ON ConflictTest WHEN NEW.id=4 "
                    f"BEGIN SELECT RAISE({policy}, 'trigger conflict'); END")
        for finish in ('commit', 'rollback', 'immediate-rollback'):
            api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Conflict manual mode')
            try:
                execute('INSERT INTO ConflictTest VALUES(2)')
                with api.handle(3, h) as st:
                    sql = f'INSERT OR {policy} INTO ConflictTest VALUES(1)'
                    if trigger:
                        sql = "INSERT INTO ConflictTest VALUES(4)"
                    rc = api.direct[mode](st, textbuf(sql, mode), -3)
                    diag = api.diagnostics(3, st)
                    note("Expected trigger" if trigger else "Expected conflict", policy, finish, rc, diag)
                    require(rc == -1 and any((n & 255) == 19 for _, n, _ in diag),
                            f'Expected constraint error, got {rc} {diag}')
                current = b'1,3' if policy == 'ROLLBACK' else b'1,2,3'
                if finish != 'immediate-rollback':
                    execute('INSERT INTO ConflictTest VALUES(3)')
                    api.value(h, snapshot, current, mode=mode)
                    api.value(peer, snapshot, b'1', mode=mode)
                api.ok(api.endtran(2, h, int(finish != 'commit')), 2, h, 'Finish after conflict')
                api.value(peer, snapshot, current if finish == 'commit' else b'1', mode=mode)
                note("PASS trigger" if trigger else "PASS conflict", policy, finish, mode)
            finally:
                api.ok(api.endtran(2, h, 1), 2, h, 'Cleanup conflict')
                api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Restore autocommit')
            if finish == 'commit':
                execute('DELETE FROM ConflictTest WHERE id<>1')
        if trigger:
            execute("DROP TRIGGER stop_write")
    execute('DROP TABLE ConflictTest')


def check_deferred_key(api, h, peer, mode, note):
    """A failed deferred FK check must leave the writer able to repair or undo."""
    def execute(sql):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    snapshot = ("SELECT (SELECT count(*) FROM DeferredParent) || ',' || "
                "(SELECT count(*) FROM DeferredChild)")
    api.value(h, 'PRAGMA foreign_keys', b'1', mode=mode)
    execute('CREATE TABLE DeferredParent(id INTEGER PRIMARY KEY)')
    execute('CREATE TABLE DeferredChild(pid INTEGER REFERENCES DeferredParent(id) '
            'DEFERRABLE INITIALLY DEFERRED)')
    for turn_on in (False, True):
        for repair in (False, True):
            label = ('autocommit' if turn_on else 'explicit', 'repair' if repair else 'rollback')
            api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Manual mode')
            try:
                execute('INSERT INTO DeferredChild VALUES(42)')
                rc = api.setattr(h, 102, P(1), 0) if turn_on else api.endtran(2, h, 0)
                diag = api.diagnostics(2, h)
                note('Deferred rejection', *label, rc, diag)
                require(rc == -1 and any((native & 255) == 19 for _, native, _ in diag),
                        f'Expected SQLITE_CONSTRAINT, got {rc} {diag}')
                state = I(-1)
                api.ok(api.getattr(h, 102, C.byref(state), C.sizeof(state), None),
                       2, h, 'Check manual mode')
                require(state.value == 0, f'{label} lost manual mode')
                api.value(h, snapshot, b'0,1', mode=mode)
                api.value(peer, snapshot, b'0,0', mode=mode)
                if repair:
                    execute('INSERT INTO DeferredParent VALUES(42)')
                    api.value(peer, snapshot, b'0,0', mode=mode)
                    rc = api.setattr(h, 102, P(1), 0) if turn_on else api.endtran(2, h, 0)
                    api.ok(rc, 2, h, 'Commit repaired transaction')
                else:
                    api.ok(api.endtran(2, h, 1), 2, h, 'Undo invalid child')
                api.value(peer, snapshot, b'1,1' if repair else b'0,0', mode=mode)
                note('PASS deferred', *label, mode)
            finally:
                api.ok(api.endtran(2, h, 1), 2, h, 'Cleanup transaction')
                api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Restore autocommit')
            if repair:
                execute('DELETE FROM DeferredChild')
                execute('DELETE FROM DeferredParent')
    execute('DROP TABLE DeferredChild')
    execute('DROP TABLE DeferredParent')


def check_commit_retry(api, h, peer, mode, note):
    """Keep a reader active while a writer attempts to commit in DELETE mode."""
    query = 'SELECT v FROM CommitTest'
    with api.handle(3, h) as st:
        api.exec(st, 'CREATE TABLE CommitTest(v INT)', mode)
    with api.handle(3, h) as st:
        api.exec(st, 'INSERT INTO CommitTest VALUES(1)', mode)
    for turn_on in (False, True):
        for rollback in (False, True):
            label = ('autocommit' if turn_on else 'explicit', 'rollback' if rollback else 'retry')
            api.ok(api.setattr(peer, 102, P(0), 0), 2, peer, 'Reader manual mode')
            api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Writer manual mode')
            try:
                api.value(peer, query, b'1', mode=mode)
                with api.handle(3, h) as st:
                    api.exec(st, 'UPDATE CommitTest SET v=v+1', mode)
                rc = api.setattr(h, 102, P(1), 0) if turn_on else api.endtran(2, h, 0)
                diag = api.diagnostics(2, h)
                note('Blocked commit', *label, rc, diag)
                require(rc == -1 and any(native == 5 for _, native, _ in diag),
                        f'Expected blocked commit, got {rc} {diag}')
                state = I(-1)
                api.ok(api.getattr(h, 102, C.byref(state), C.sizeof(state), None),
                       2, h, 'Check manual mode')
                require(state.value == 0, f'{label} autocommit after failed commit: {state.value}')
                api.value(h, query, b'2', mode=mode)
                api.ok(api.endtran(2, peer, 1), 2, peer, 'Release reader')
                api.ok(api.setattr(peer, 102, P(1), 0), 2, peer, 'Reader autocommit')
                if turn_on and not rollback:
                    api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Retry autocommit')
                else:
                    api.ok(api.endtran(2, h, int(rollback)), 2, h, 'Finish retained transaction')
                api.value(peer, query, b'1' if rollback else b'2', mode=mode)
                note('PASS commit', *label, mode)
            finally:
                for dbc in (peer, h):
                    api.ok(api.endtran(2, dbc, 1), 2, dbc, 'Cleanup transaction')
                    api.ok(api.setattr(dbc, 102, P(1), 0), 2, dbc, 'Restore autocommit')
            with api.handle(3, h) as st:
                api.exec(st, 'UPDATE CommitTest SET v=1', mode)
    with api.handle(3, h) as st:
        api.exec(st, 'DROP TABLE CommitTest', mode)


def check_writer_retry(api, h, peer, mode, note):
    """Reuse a prepared statement and its binding after a conflicting write."""
    count_rows = manager().SQLRowCount
    count_rows.argtypes, count_rows.restype = [P, C.POINTER(L)], S
    snapshot = 'SELECT group_concat(v) FROM (SELECT v FROM WriterTest ORDER BY id)'
    with api.handle(3, h) as st:
        api.exec(st, 'CREATE TABLE WriterTest(id INTEGER PRIMARY KEY, v INT)', mode)
    for action, sql, result in (
        ('update', 'UPDATE WriterTest SET v=v+10', b'11,2'),
        ('delete', 'DELETE FROM WriterTest', b'2'),
    ):
        for end, label in ((1, 'rollback'), (0, 'commit')):
            with api.handle(3, h) as st:
                api.exec(st, 'INSERT INTO WriterTest VALUES(1,1),(2,2)', mode)
            with api.handle(3, h) as st:
                query = sql + ' WHERE id=1 AND v=?'
                api.ok(api.prepare[mode](st, textbuf(query, mode), -3), 3, st, 'Prepare retry')
                marker, length = C.c_int64(1), L(8)
                api.ok(api.param(st, 1, 1, -25, -5, 19, 0, C.byref(marker), 8, C.byref(length)),
                       3, st, 'Bind retry marker')
                api.ok(api.setattr(peer, 102, P(0), 0), 2, peer, 'Hold writer lock')
                try:
                    with api.handle(3, peer) as other:
                        api.exec(other, 'UPDATE WriterTest SET v=7 WHERE id=1', mode)
                    rc = api.execute(st)
                    diag = api.diagnostics(3, st)
                    note('Blocked writer', action, label, rc, diag)
                    require(rc == -1 and any(native == 5 for _, native, _ in diag),
                            f'Expected SQLITE_BUSY, got {rc} {diag}')
                    api.value(h, snapshot, b'1,2', mode=mode)
                    api.value(peer, snapshot, b'7,2', mode=mode)
                    api.ok(api.endtran(2, peer, end), 2, peer, 'Release writer lock')
                finally:
                    api.ok(api.endtran(2, peer, 1), 2, peer, 'Clean up writer')
                    api.ok(api.setattr(peer, 102, P(1), 0), 2, peer, 'Restore autocommit')
                api.ok(api.execute(st), 3, st, 'Retry statement', (0,) if end else (0, 100))
                count = L(-1)
                api.ok(count_rows(st, C.byref(count)), 3, st, 'Retry count')
                require(count.value == end, f'{action} after {label}: {count.value}')
                api.value(peer, snapshot, result if end else b'7,2', mode=mode)
                note('PASS writer', action, label, count.value, mode)
            with api.handle(3, h) as st:
                api.exec(st, 'DELETE FROM WriterTest', mode)
    with api.handle(3, h) as st:
        api.exec(st, 'DROP TABLE WriterTest', mode)


def check_peer(api, h, peer, mode, note, table, where, snapshot, nullable, row_count):
    """Interleave two connections. The original marker is the optimistic guard."""
    before, changed = b'1,2,3', b'2,3,7'
    api.value(h, snapshot, before, mode=mode)
    api.ok(api.setattr(peer, 102, P(0), 0), 2, peer, 'Peer autocommit off')
    try:
        for end, label in ((1, 'rollback'), (0, 'commit')):
            with api.handle(3, peer) as st:
                api.exec(st, f'UPDATE {table} SET marker=7 WHERE {where} AND marker=1', mode)
            api.value(peer, snapshot, changed, mode=mode)
            api.value(h, snapshot, before, mode=mode)
            api.ok(api.endtran(2, peer, end), 2, peer, 'Peer ' + label)
            api.value(h, snapshot, before if end else changed, mode=mode)
            note('PASS peer', label, table, nullable, mode)
    finally:
        api.ok(api.endtran(2, peer, 1), 2, peer, 'Close peer transaction')
        api.ok(api.setattr(peer, 102, P(1), 0), 2, peer, 'Peer autocommit on')

    with api.handle(3, h) as st:
        api.exec(st, f'SELECT marker FROM {table} WHERE {where}', mode)
        api.ok(api.fetch(st), 3, st, 'Refresh target')
        current, size = C.c_int64(), L()
        api.ok(api.get(st, 1, -25, C.byref(current), 8, C.byref(size)), 3, st, 'Read marker')
        require(current.value == 7 and api.fetch(st) == 100, 'Expected one changed target')

    for label, statement, marker, expected in (
        ('stale-update', f'UPDATE {table} SET marker=8', 1, 0),
        ('stale-delete', f'DELETE FROM {table}', 1, 0),
        ('refresh-update', f'UPDATE {table} SET marker=1', current.value, 1),
    ):
        with api.handle(3, h) as st:
            query = f'{statement} WHERE {where} AND marker=?'
            api.ok(api.prepare[mode](st, textbuf(query, mode), -3), 3, st, 'Prepare guarded edit')
            value, length = C.c_int64(marker), L(8)
            api.ok(api.param(st, 1, 1, -25, -5, 19, 0, C.byref(value), 8, C.byref(length)),
                   3, st, 'Bind original marker')
            api.ok(api.execute(st), 3, st, label, (0,) if expected else (0, 100))
            count = L(-1)
            api.ok(row_count(st, C.byref(count)), 3, st, 'Guarded row count')
            require(count.value == expected, f'{table} {label} count={count.value}')
        api.value(peer, snapshot, before if expected else changed, mode=mode)
        note('PASS peer', label, table, nullable, count.value, mode)


def key_functions(dm, mode):
    primary = getattr(dm, 'SQLPrimaryKeys' + mode)
    primary.argtypes, primary.restype = [P] + [P, S]*3, S
    foreign = getattr(dm, 'SQLForeignKeys' + mode)
    foreign.argtypes, foreign.restype = [P] + [P, S]*6, S
    stats = getattr(dm, 'SQLStatistics' + mode)
    stats.argtypes, stats.restype = [P] + [P, S]*3 + [S, S], S
    return primary, foreign, stats


def check_attached(api, h, mode, note):
    """Metadata must use the requested catalog and preserve dots in user names."""
    primary, foreign, stats = key_functions(manager(), mode)
    for sql in (
        'CREATE TEMP TABLE Parent(wrong INTEGER PRIMARY KEY)',
        'CREATE TEMP TABLE Child(wrong INTEGER REFERENCES Parent)',
        "ATTACH ':memory:' AS partsdb",
        'CREATE TABLE partsdb.Parent("part.id" INTEGER CONSTRAINT PartKey PRIMARY KEY)',
        'CREATE TABLE partsdb.Child("ref.id" INTEGER NOT NULL DEFAULT 42 '
        'CONSTRAINT RefKey REFERENCES Parent)',
        'CREATE INDEX partsdb.ByPart ON Child("ref.id" DESC) WHERE "ref.id" IS NOT NULL',
    ):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    def table(name):
        return (textbuf('partsdb', mode), -3, None, 0, textbuf(name, mode), -3)

    parent, child = table('Parent'), table('Child')
    for label, call, args, fields in (
        ('primary', primary, parent, {1: 'partsdb', 3: 'Parent', 4: 'part.id', 5: '1', 6: 'PartKey'}),
        ('foreign', foreign, parent + child,
         {1: 'partsdb', 3: 'Parent', 4: 'part.id', 5: 'partsdb', 7: 'Child', 8: 'ref.id',
          9: '1', 12: 'RefKey', 13: 'PartKey'}),
        ('index', stats, child + (1, 0),
         {1: 'partsdb', 3: 'Child', 6: 'ByPart', 9: 'ref.id', 10: 'D', 13: '"ref.id" IS NOT NULL'}),
        ('column', api.columns[mode], child + (textbuf('%', mode), -3),
         {1: 'partsdb', 3: 'Child', 4: 'ref.id', 5: '4', 11: '0', 13: '42', 17: '1', 18: 'NO'}),
    ):
        with api.handle(3, h) as st:
            api.ok(call(st, *args), 3, st, 'Attached ' + label)
            api.ok(api.fetch(st), 3, st, 'Fetch attached ' + label)
            for col, expected in fields.items():
                buf, size = C.create_string_buffer(128), L()
                api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Catalog field')
                require(size.value == len(expected) and buf.value == expected.encode('ascii'),
                        f'{label} field {col}: {buf.value!r} ({size.value}), expected {expected!r}')
            require(api.fetch(st) == 100, 'Unexpected extra row in attached ' + label)
        note('PASS attached', label, mode)


def checks(api, h, mode, note, longnames, peer, journal):
    for dbc in (h, peer):
        api.value(dbc, "PRAGMA journal_mode", journal.lower().encode("ascii"), mode=mode)
    check_conflict_rollback(api, h, peer, mode, note)
    check_conflict_rollback(api, h, peer, mode, note, trigger=True)
    check_savepoints(api, h, peer, mode, note)
    check_deferred_key(api, h, peer, mode, note)
    if journal == "WAL":
        check_wal_snapshot(api, h, peer, mode, note)
    else:
        check_commit_retry(api, h, peer, mode, note)
    check_writer_retry(api, h, peer, mode, note)
    dm = manager()
    attr = getattr(dm, 'SQLGetStmtAttr' + mode)
    attr.argtypes, attr.restype = [P, I, P, I, P], S
    field = getattr(dm, 'SQLGetDescField' + mode)
    field.argtypes, field.restype = [P, S, S, P, I, P], S
    for sql in (
        'CREATE TEMP TABLE regular(k TEXT PRIMARY KEY, v TEXT)',
        'INSERT INTO regular VALUES(NULL,NULL)',
        'CREATE TEMP TABLE composite(a TEXT, b TEXT, PRIMARY KEY(a,b))',
        "INSERT INTO composite VALUES('X',NULL)",
        'CREATE TEMP TABLE packed(a TEXT, b TEXT, PRIMARY KEY(a,b)) WITHOUT ROWID',
        "INSERT INTO packed VALUES('X','Y')",
        'CREATE TEMP TABLE rigid(k TEXT PRIMARY KEY) STRICT',
        "INSERT INTO rigid VALUES('Z')",
        'CREATE TEMP TABLE parts(id INTEGER PRIMARY KEY, "item.value" TEXT NOT NULL)',
        'CREATE TEMP TABLE specs(id INTEGER PRIMARY KEY, "item.value" TEXT NOT NULL)',
        """INSERT INTO parts VALUES(1,'R1'),(2,'R2')""",
        """INSERT INTO specs VALUES(1,'10k')""",
        'CREATE TEMP VIEW joined AS SELECT p."item.value" AS ref, s."item.value" AS val, '
        'p.id+1 AS seq FROM parts p JOIN specs s ON p.id=s.id',
    ):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)

    def query(label, sql, columns, rows):
        note('Start', label)
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)
            ird = P()
            api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'IRD')
            for col, (alias, table, origin) in enumerate(columns, 1):
                for key, value in ((1011, alias), (18, alias), (22, origin), (23, table)):
                    # SQLWCHAR is two bytes on both platforms, unlike wchar_t.
                    codec = 'ascii' if mode == 'A' else 'utf-16le'
                    expected = (value + '\0').encode(codec)
                    buf, rec = textbuf('?'*80, mode), textbuf('?'*80, mode)
                    size = S()
                    api.ok(api.colattr[mode](st, col, key, buf, C.sizeof(buf), C.byref(size), None),
                           3, st, 'Column attribute')
                    api.ok(field(ird, col, key, rec, C.sizeof(rec), None), 4, ird, 'IRD field')
                    actual = (bytes(buf)[:len(expected)], bytes(rec)[:len(expected)])
                    require(actual == (expected, expected),
                            f'{label} col {col} field {key}: {actual!r}, expected {expected!r}')
            for expected in rows:
                api.ok(api.fetch(st), 3, st, 'Fetch')
                row = []
                for col in range(1, len(columns)+1):
                    buf, size = C.create_string_buffer(80), L(-99)
                    api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Read value')
                    row.append(None if size.value == -1 else buf.raw[:size.value])
                require(tuple(row) == expected, f'{label}: {row!r}, expected {expected!r}')
            require(api.fetch(st) == 100, 'Unexpected extra row')
        note('PASS', label, mode)

    part = ('parts', 'item.value')
    spec = ('specs', 'item.value')
    join = ' FROM parts p LEFT JOIN specs s ON p.id=s.id'
    query('unaliased join', 'SELECT p."item.value", s."item.value"' + join + ' ORDER BY p.id',
          [('parts.item.value' if longnames else 'item.value', *part),
           ('specs.item.value' if longnames else 'item.value', *spec)],
          [(b'R1', b'10k'), (b'R2', None)])
    sql = """SELECT p."item.value" AS v, s."item.value" AS v,
                    coalesce(s."item.value",'missing') AS "v.calc" """ + join
    columns = [('v', *part), ('v', *spec), ('v.calc', '', '')]
    query('left join', sql + ' ORDER BY p.id', columns,
          [(b'R1', b'10k', b'10k'), (b'R2', None, b'missing')])
    query('empty join', sql + ' WHERE 0', columns, [])
    query('view', 'SELECT ref AS "p.ref", val AS "s.val", seq AS number FROM joined',
          [('p.ref', *part), ('s.val', *spec), ('number', '', '')], [(b'R1', b'10k', b'2')])
    query('self join', 'SELECT a."item.value" AS first_ref, b."item.value" AS second_ref '
          'FROM parts a JOIN parts b ON a.id+1=b.id',
          [('first_ref', *part), ('second_ref', *part)], [(b'R1', b'R2')])
    query('aggregate', 'SELECT count(*) AS total, sum(p.id) AS "id.sum"' + join,
          [('total', '', ''), ('id.sum', '', '')], [(b'2', b'3')])


    def nullability(label, sql, expected, values):
        with api.handle(3, h) as st:
            api.exec(st, sql, mode)
            ird = P()
            api.ok(attr(st, 10012, C.byref(ird), C.sizeof(ird), None), 3, st, 'IRD')
            described, column, record = S(-1), L(0), S(-1)
            buf = textbuf('?'*80, mode)
            api.ok(api.describe[mode](st, 1, buf, 81, None, None, None, None,
                                      C.byref(described)), 3, st, 'Describe nullable')
            api.ok(api.colattr[mode](st, 1, 1008, None, 0, None, C.byref(column)), 3, st, 'Nullable')
            api.ok(field(ird, 1, 1008, C.byref(record), C.sizeof(record), None), 4, ird, 'IRD nullable')
            flags = (described.value, column.value, record.value)
            actual = []
            for _ in values:
                api.ok(api.fetch(st), 3, st, 'Fetch nullable')
                data, size = C.create_string_buffer(80), L()
                api.ok(api.get(st, 1, 1, data, len(data), C.byref(size)), 3, st, 'Read nullable')
                actual.append(None if size.value == -1 else data.value)
            require(api.fetch(st) == 100 and actual == values, f'{label} rows {actual}')
            note(label, flags, actual)
            require(flags == (expected,)*3, f'{label} expected {expected}, got {flags}')
        note('PASS nullable', label, mode)

    select = 'SELECT s."item.value" FROM parts p '
    on = ' specs s ON s.id=p.id ORDER BY p.id'
    nullability('left', select + 'LEFT JOIN' + on, 2, [b'10k', None])
    nullability('commented', select + 'LeFt /* test */ OUTER JOIN' + on, 2, [b'10k', None])
    nullability('right', 'SELECT s."item.value" FROM specs s RIGHT JOIN parts p ON s.id=p.id ORDER BY p.id',
                2, [b'10k', None])
    nullability('full', select + 'FULL OUTER JOIN' + on, 2, [b'10k', None])
    nullability('inner', select + 'INNER JOIN' + on, 0, [b'10k'])
    nullability('empty', select + 'LEFT JOIN' + on + ' LIMIT 0', 2, [])
    nullability('union', 'SELECT "item.value" FROM specs UNION ALL SELECT NULL', 2, [b'10k', None])
    nullability('quoted', """SELECT "item.value" AS "LEFT JOIN" FROM specs
                WHERE 'UNION' <> '' /* FULL JOIN */ -- RIGHT JOIN""", 0, [b'10k'])
    nullability('ordinary-pk', 'SELECT k FROM regular', 1, [None])
    nullability('compound-pk', 'SELECT b FROM composite', 1, [None])
    nullability('packed-pk', 'SELECT b FROM packed', 0, [b'Y'])
    nullability('strict-pk', 'SELECT k FROM rigid', 0, [b'Z'])
    nullability('optional', 'SELECT v FROM regular LEFT JOIN specs ON 0', 1, [None])
    nullability('derived', 'SELECT * FROM (' + select + 'LEFT JOIN' + on + ')', 2, [b'10k', None])
    nullability('cte', 'WITH q AS (' + select + 'LEFT JOIN' + on + ') SELECT * FROM q',
                2, [b'10k', None])



    def catalog(table, declaration, expected):
        with api.handle(3, h) as st:
            api.exec(st, f'CREATE TABLE {table} {declaration}', mode)
        for pattern in ('%', expected[-1][0]):
            with api.handle(3, h) as st:
                api.ok(api.columns[mode](st, None, 0, None, 0, textbuf(table, mode), -3,
                                         textbuf(pattern, mode), -3), 3, st, 'SQLColumns')
                rows = []
                while True:
                    rc = api.fetch(st)
                    if rc == 100:
                        break
                    api.ok(rc, 3, st, 'Fetch catalog')
                    row = []
                    for col in (4, 11, 17, 18):
                        buf, size = C.create_string_buffer(80), L()
                        api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Catalog field')
                        row.append(None if size.value == -1 else buf.value.decode('ascii'))
                    rows.append(tuple(row))
                wanted = [(name, str(flag), str(i), 'YES' if flag else 'NO')
                          for i, (name, flag) in enumerate(expected, 1)
                          if pattern == '%' or name == pattern]
                require(rows == wanted, f'{table} {pattern}: {rows} expected {wanted}')
                note('PASS catalog', table, pattern, rows, mode)
        with api.handle(3, h) as st:
            api.exec(st, f'DROP TABLE {table}', mode)

    catalog('KeyPlain', '(a TEXT PRIMARY KEY, b TEXT NOT NULL)', [('a', 1), ('b', 0)])
    catalog('KeyPair', '(a TEXT, b TEXT, PRIMARY KEY(a,b))', [('a', 1), ('b', 1)])
    catalog('KeyPacked', '(a TEXT, b TEXT, PRIMARY KEY(a,b)) WITHOUT ROWID', [('a', 0), ('b', 0)])
    catalog('KeyStrict', '(a TEXT PRIMARY KEY, b TEXT) STRICT', [('a', 0), ('b', 1)])
    catalog('KeyGenerated', '(a TEXT, b TEXT AS (upper(a)) VIRTUAL, '
            'c INTEGER AS (length(a)) STORED NOT NULL)', [('a', 1), ('b', 1), ('c', 0)])


    primary, foreign, stats = key_functions(dm, mode)
    for table, declaration, expected in (
        ('PkReverse', '(a TEXT, b TEXT, PRIMARY KEY(b,a))', ['b', 'a']),
        ('PkPacked', '(a TEXT, x INT, b TEXT, PRIMARY KEY(b,a)) WITHOUT ROWID', ['b', 'a']),
        ('PkUnique', '(a TEXT UNIQUE, b INT UNIQUE)', []),
        ('PkNone', '(a TEXT)', []),
        ('PkSingle', '(a INTEGER PRIMARY KEY, b TEXT UNIQUE)', ['a']),
    ):
        with api.handle(3, h) as st:
            api.exec(st, f'CREATE TABLE {table} {declaration}', mode)
        with api.handle(3, h) as st:
            api.ok(primary(st, None, 0, None, 0, textbuf(table, mode), -3), 3, st, 'SQLPrimaryKeys')
            rows = []
            while True:
                rc = api.fetch(st)
                if rc == 100:
                    break
                api.ok(rc, 3, st, 'Fetch primary key')
                row = []
                for col in (3, 4, 5):
                    buf, size = C.create_string_buffer(80), L()
                    api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Key field')
                    row.append(buf.value.decode('ascii'))
                rows.append(tuple(row))
            wanted = [(table, name, str(i)) for i, name in enumerate(expected, 1)]
            require(rows == wanted, f'{table}: {rows} expected {wanted}')
            note('PASS primary', table, rows, mode)
        with api.handle(3, h) as st:
            api.exec(st, f'DROP TABLE {table}', mode)

    for parent, child, definition, columns, target, keys in (
        ('ParentOne', 'ChildOne', 'id INTEGER PRIMARY KEY', 'x', '', ['id']),
        ('ParentTwo', 'ChildTwo', 'a TEXT, b TEXT, PRIMARY KEY(b,a)', 'x,y', '', ['b', 'a']),
        ('ParentNamed', 'ChildNamed', 'id INTEGER PRIMARY KEY, code TEXT UNIQUE',
         'x', '(code)', ['code']),
    ):
        suffix = ' WITHOUT ROWID' if parent == 'ParentTwo' else ''
        for sql in (f'CREATE TABLE {parent}({definition}){suffix}',
                    f'CREATE TABLE {child}(x TEXT, y TEXT, FOREIGN KEY({columns}) '
                    f'REFERENCES {parent}{target} ON UPDATE CASCADE ON DELETE SET NULL)'):
            with api.handle(3, h) as st:
                api.exec(st, sql, mode)
        for pk, fk in ((None, child), (parent, None), (parent, child)):
            with api.handle(3, h) as st:
                api.ok(foreign(st, None, 0, None, 0, textbuf(pk, mode) if pk else None,
                               -3 if pk else 0, None, 0, None, 0, textbuf(fk, mode) if fk else None,
                               -3 if fk else 0), 3, st, 'SQLForeignKeys')
                rows = []
                while True:
                    rc = api.fetch(st)
                    if rc == 100:
                        break
                    api.ok(rc, 3, st, 'Fetch foreign key')
                    row = []
                    for col in (3, 4, 7, 8, 9, 10, 11):
                        buf, size = C.create_string_buffer(80), L()
                        api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'FK field')
                        row.append(None if size.value == -1 else buf.value.decode('ascii'))
                    rows.append(tuple(row))
                wanted = [(parent, key, child, fieldname, str(i), '0', '2')
                          for i, (key, fieldname) in enumerate(zip(keys, columns.split(',')), 1)]
                require(rows == wanted, f'FK {pk}/{fk}: {rows} expected {wanted}')
                note('PASS foreign', pk, fk, rows, mode)
        for table in (child, parent):
            with api.handle(3, h) as st:
                api.exec(st, f'DROP TABLE {table}', mode)

    for table, definition, index, direction in (
        ('IxRow', 'id INTEGER PRIMARY KEY, v TEXT', 'sqlite_autoindex_0', 'A'),
        ('IxPacked', 'id INTEGER PRIMARY KEY, v TEXT', 'sqlite_autoindex_IxPacked_1', 'A'),
        ('IxDesc', 'id INTEGER PRIMARY KEY DESC, v TEXT', 'sqlite_autoindex_IxDesc_1', 'D'),
    ):
        suffix = ' WITHOUT ROWID' if table == 'IxPacked' else ''
        for sql in (f'CREATE TABLE {table}({definition}){suffix}',
                    f'CREATE UNIQUE INDEX zUnique ON {table}(v DESC, id ASC)',
                    f'CREATE INDEX bMixed ON {table}(id ASC, v DESC)',
                    f'CREATE INDEX cExpr ON {table}(lower(v) DESC)'):
            with api.handle(3, h) as st:
                api.exec(st, sql, mode)
        for all_indexes in (0, 1):
            with api.handle(3, h) as st:
                api.ok(stats(st, None, 0, None, 0, textbuf(table, mode), -3, all_indexes, 0),
                       3, st, 'SQLStatistics')
                rows = []
                while True:
                    rc = api.fetch(st)
                    if rc == 100:
                        break
                    api.ok(rc, 3, st, 'Fetch index')
                    row = []
                    for col in (4, 6, 8, 9, 10):
                        buf, size = C.create_string_buffer(100), L()
                        api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Index field')
                        row.append(None if size.value == -1 else buf.value.decode('ascii'))
                    rows.append(tuple(row))
                wanted = [('0', index, '1', 'id', direction),
                          ('0', 'zUnique', '1', 'v', 'D'), ('0', 'zUnique', '2', 'id', 'A')]
                if all_indexes:
                    wanted += [('1', 'bMixed', '1', 'id', 'A'), ('1', 'bMixed', '2', 'v', 'D'),
                               ('1', 'cExpr', '1', 'lower(v)', 'D')]
                require(rows == wanted, f'Index {table}/{all_indexes}: {rows} expected {wanted}')
                note('PASS index', table, all_indexes, rows, mode)
        with api.handle(3, h) as st:
            api.exec(st, f'DROP TABLE {table}', mode)

    special = getattr(dm, 'SQLSpecialColumns' + mode)
    special.argtypes, special.restype = [P, S, P, S, P, S, P, S, S, S], S
    for table, definition, expected in (
        ('BestId', '(id INTEGER PRIMARY KEY, v TEXT NOT NULL UNIQUE)', ['id']),
        ('BestPacked', '(a TEXT, b TEXT, PRIMARY KEY(b,a)) WITHOUT ROWID', ['b', 'a']),
        ('BestUnique', '(a TEXT NOT NULL, b TEXT NOT NULL, UNIQUE(b,a))', ['b', 'a']),
        ('BestMixed', '(a TEXT NOT NULL, b TEXT, UNIQUE(a,b))', ['_ROWID_']),
        ('BestShadow', '(_rowid_ TEXT, v INT)', ['ROWID']),
        ('BestHidden', '(_rowid_ TEXT, rowid TEXT, oid TEXT)', []),
        ('BestExpr', '(v TEXT NOT NULL)', ['_ROWID_']),
        ('BestPartial', '(v TEXT NOT NULL)', ['_ROWID_']),
        ('BestView', None, []),
        ('BestAbsent', None, []),
    ):
        sqls = [f'CREATE TABLE {table}{definition}'] if definition else []
        if table == 'BestView':
            sqls.append('CREATE VIEW BestView AS SELECT 1 AS v')
        if table == 'BestExpr':
            sqls.append('CREATE UNIQUE INDEX bestExpression ON BestExpr(lower(v))')
        if table == 'BestPartial':
            sqls.append("CREATE UNIQUE INDEX bestSubset ON BestPartial(v) WHERE v <> ''")
        for sql in sqls:
            with api.handle(3, h) as st:
                api.exec(st, sql, mode)
        for nullable in (0, 1):
            with api.handle(3, h) as st:
                api.ok(special(st, 1, None, 0, None, 0, textbuf(table, mode), -3, 2, nullable),
                       3, st, 'SQLSpecialColumns')
                rows = []
                while True:
                    rc = api.fetch(st)
                    if rc == 100:
                        break
                    api.ok(rc, 3, st, 'Fetch special')
                    row = []
                    for col in (2, 8):
                        buf, size = C.create_string_buffer(100), L()
                        api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Special field')
                        row.append(None if size.value == -1 else buf.value.decode('ascii'))
                    rows.append(tuple(row))
                wanted = [(name, '2' if name in ('ROWID', '_ROWID_') else '1') for name in expected]
                require(rows == wanted, f'Best {table}/{nullable}: {rows} expected {wanted}')
                note('PASS best', table, nullable, rows, mode)
            # Use only names validated against this fixture's expected metadata.
            fixtures = {
                'BestPacked': ('a,b', '(1,2,1),(1,3,2),(4,2,3)'),
                'BestUnique': ('a,b', '(1,2,1),(1,3,2),(4,2,3)'),
                'BestMixed': ('rowid,a,b', '(4294967297,1,NULL,1),(1,1,NULL,2),(2,1,NULL,3)'),
                'BestShadow': ('rowid,_rowid_,v', '(4294967297,7,1,1),(1,7,1,2),(2,7,1,3)'),
            }
            if table in fixtures:
                cols, records = fixtures[table]
                if not nullable:
                    with api.handle(3, h) as st:
                        api.exec(st, f'ALTER TABLE {table} ADD COLUMN marker INTEGER', mode)
                with api.handle(3, h) as st:
                    api.exec(st, f'INSERT INTO {table}({cols},marker) VALUES {records}', mode)
                names = [name for name, _ in rows]
                predicates = []
                key_values = []
                with api.handle(3, h) as st:
                    api.exec(st, f"SELECT {','.join(names)} FROM {table} WHERE marker=1", mode)
                    api.ok(api.fetch(st), 3, st, 'Fetch target row')
                    for col, name in enumerate(names, 1):
                        buf, size = C.create_string_buffer(64), L()
                        api.ok(api.get(st, col, 1, buf, len(buf), C.byref(size)), 3, st, 'Read key')
                        require(size.value > 0, f'Missing key {name}')
                        predicates.append(f'{name}={int(buf.value)}')
                        key_values.append(int(buf.value))
                where = ' AND '.join(predicates)
                # Repeat an optimistic write with the original marker, then
                # change its live buffer. Roll back before literal edits.
                row_count = dm.SQLRowCount
                row_count.argtypes, row_count.restype = [P, C.POINTER(L)], S
                match = ' AND '.join(f'{name}=?' for name in names)
                snapshot = (f'SELECT group_concat(marker) FROM '
                            f'(SELECT marker FROM {table} ORDER BY marker)')
                api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Autocommit off')
                try:
                    for action, sql, after_edit in (
                        ('update', f'UPDATE {table} SET marker=marker+1', b'2,3,3'),
                        ('delete', f'DELETE FROM {table}', b'2,3'),
                    ):
                        with api.handle(3, h) as st:
                            query = f'{sql} WHERE {match} AND marker=?'
                            api.ok(api.prepare[mode](st, textbuf(query, mode), -3), 3, st, 'Prepare edit')
                            params = [C.c_int64(value) for value in key_values + [1]]
                            length = L(8)
                            for i, param in enumerate(params, 1):
                                api.ok(api.param(st, i, 1, -25, -5, 19, 0, C.byref(param), 8,
                                                 C.byref(length)), 3, st, 'Bind key or marker')
                            counts = []
                            for marker in ([1, 1, 2] if action == 'update' else [1, 1]):
                                params[-1].value = marker
                                rc = api.execute(st)
                                api.ok(rc, 3, st, 'Execute edit', (0, 100) if len(counts) == 1 else (0,))
                                count = L(-1)
                                api.ok(row_count(st, C.byref(count)), 3, st, 'Edit row count')
                                counts.append(count.value)
                            wanted = [1, 0, 1] if action == 'update' else [1, 0]
                            require(counts == wanted, f'{table} {action} counts {counts}')
                        api.value(h, snapshot, after_edit, mode=mode)
                        api.ok(api.endtran(2, h, 1), 2, h, 'Rollback edit')
                        api.value(h, snapshot, b'1,2,3', mode=mode)
                        note('PASS rollback', table, nullable, action, counts, mode)
                finally:
                    api.ok(api.endtran(2, h, 1), 2, h, 'End read transaction')
                    api.ok(api.setattr(h, 102, P(1), 0), 2, h, 'Autocommit on')
                check_peer(api, h, peer, mode, note, table, where, snapshot, nullable, row_count)
                for statement, markers in ((f'UPDATE {table} SET marker=9', b'2,3,9'),
                                           (f'DELETE FROM {table}', b'2,3')):
                    with api.handle(3, h) as st:
                        api.exec(st, f'{statement} WHERE {where}', mode)
                    api.value(h, f'SELECT group_concat(marker) FROM '
                              f'(SELECT marker FROM {table} ORDER BY marker)', markers, mode=mode)
                note('PASS edit', table, nullable, where, mode)
                with api.handle(3, h) as st:
                    api.exec(st, f'DELETE FROM {table}', mode)
        if sqls:
            with api.handle(3, h) as st:
                api.exec(st, 'DROP VIEW BestView' if not definition else f'DROP TABLE {table}', mode)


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
    total = sum(run_journal(folder, note, dll, journal) for journal in ('DELETE', 'WAL'))
    require(total == 4 * len(OPTIONS) * CHECKS_PER_CASE, f'Incomplete suite: {total}')
    note('PASS JOIN METADATA', total)


def run_journal(folder, report, dll, journal):
    def note(*args):
        nonlocal count
        if args[0].split()[0] == 'PASS':
            count += 1
        report(*args)

    db = folder / f"joins-{journal}.db"
    total = 0
    sqlite3.connect(db).close()
    api = ODBC(manager())
    with api.handle(1) as env, source(db, dll) as name:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        for mode in 'AW':
            for options in OPTIONS:
                count = 0
                text = f"Timeout=100;JournalMode={journal};FKSupport=1;"
                text += ''.join(f'{option}=1;' for option in options)
                label = '+'.join(options) or 'default'
                report('Testing', journal, mode, label)
                with connection(api, env, name, mode, text) as h:
                    with connection(api, env, name, mode, text) as peer:
                        checks(api, h, mode, note, 'LongNames' in options, peer, journal)
                        write_fixture(api, h, mode, note)
                verify_disk(db, journal, note)
                with connection(api, env, name, mode, text + 'CatalogMode=Main;') as fresh:
                    verify_reopen(api, fresh, mode, note)
                    check_attached(api, fresh, mode, note)
                require(count == CHECKS_PER_CASE, f'{journal} {mode} {label}: {count} checks')
                report('Completed', journal, mode, label, count)
                total += count
    return total


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*args):
            if args[0] in ('Testing', 'PASS JOIN METADATA', 'FAIL JOIN METADATA'):
                print(*args, flush=True)
            print(*args, file=log)
        try:
            run(folder, note)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            note('FAIL JOIN METADATA')
            sys.exit(1)
