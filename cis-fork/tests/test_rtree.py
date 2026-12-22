"""Check spatial searches, shadow metadata and index maintenance in a disposable library."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import sys
import traceback

from test_engine_features import digest, installed, shell
from test_virtual_catalog import CursorAPI, DRIVER, P, ROOT, S, WIN, catalog, require
from test_windows_default_ctype import DEFAULT, I, L, num

BIG = 9007199254740993
FIXTURE = f"""
CREATE TABLE Parts_node(id INTEGER PRIMARY KEY, label TEXT);
INSERT INTO Parts_node VALUES(1,'resistor');
CREATE VIRTUAL TABLE Words USING fts5(body);
INSERT INTO Words SELECT label FROM Parts_node;
CREATE VIRTUAL TABLE Boxes USING rtree(id,xmin,xmax,ymin,ymax,+part);
INSERT INTO Boxes VALUES({BIG},0.1,0.3,0.2,0.4,'R1'),(2,-2,0,-3,0,'R2'),(3,2,3,2,3,'R3');
CREATE VIRTUAL TABLE Board USING rtree_i32(id,xmin,xmax,ymin,ymax);
INSERT INTO Board VALUES({BIG},-20,20,-10,10),(2,-2147483648,-2147483647,0,2147483647)
"""
TABLES = {'Parts_node', 'Words', 'Boxes', 'Board'}
SHADOWS = {name + '_' + suffix for name in ('Boxes', 'Board') for suffix in ('node', 'parent', 'rowid')}
CHECK = "SELECT rtreecheck('Boxes'),rtreecheck('Board'); PRAGMA integrity_check; PRAGMA foreign_key_check"


def discovery(api, lib, db, enabled):
    for fn, width, tail in (('Tables', 5, (None,)), ('Columns', 18, ('%',)), ('TablePrivileges', 7, ())):
        def lookup(pattern):
            return catalog(api, lib, db, fn, width, (None, '', pattern, *tail))

        rows = lookup('%')
        require({r[2] for r in rows} == TABLES, f'{fn} unexpected objects {rows}')
        if fn == 'Tables':
            require(all(r[3] == 'TABLE' for r in rows), 'Virtual table type')
        if fn == 'Columns':
            for name in ('Boxes', 'Board'):
                columns = [r[3] for r in rows if r[2] == name]
                expected = ['id', 'xmin', 'xmax', 'ymin', 'ymax'] + (['part'] if name == 'Boxes' else [])
                require(columns == expected, f'{name} columns {columns}')
        for shadow in sorted(SHADOWS):
            require(not lookup(shadow), f'{fn} wildcard exposed {shadow}')
            exact = lookup(shadow.replace('_', r'\_'))
            require({r[2] for r in exact} == ({shadow} if enabled else set()), f'{fn} exact {shadow}')
            if fn == 'TablePrivileges':
                require(all(r[5] == 'SELECT' for r in exact), 'Writable shadow privilege')


def spatial(api, db):
    # R-Tree rounds lower bounds down and upper bounds up to binary32.
    api.sql(db, "SELECT xmin<0.1 AND xmax>0.3 AND ymin<0.2 AND ymax>0.4 FROM Boxes WHERE part='R1'", 1)
    api.sql(db, 'SELECT count(*) FROM Boxes WHERE xmin>=0.1 AND xmax<=0.3 AND ymin>=0.2 AND ymax<=0.4', 0)
    api.sql(db, 'SELECT count(*) FROM Boxes WHERE xmin>=0 AND xmax<=1 AND ymin>=0 AND ymax<=1', 1)
    api.sql(db, 'SELECT count(*) FROM Boxes WHERE xmin<=0 AND xmax>=0 AND ymin<=0 AND ymax>=0', 1)
    api.sql(db, 'SELECT count(*) FROM Board WHERE xmin=-2147483648 AND xmax=-2147483647 AND ymax=2147483647', 1)
    api.sql(db, 'SELECT count(*) FROM Board WHERE xmin>=-20 AND xmax<=20 AND ymin>=-10 AND ymax<=10', 1)
    api.sql(db, "SELECT count(*) FROM Words WHERE Words MATCH 'resistor'", 1)
    with api.handle(3, db) as st:
        sql = 'SELECT part FROM Boxes WHERE xmin<=? AND xmax>=? AND ymin<=? AND ymax>=? ORDER BY id'
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare overlap')
        params, length = (C.c_double * 4)(), L(8)
        for i in range(4):
            api.ok(api.bindparam(st, i+1, 1, 8, 8, 15, 0, C.byref(params, i*8), 8, C.byref(length)), 'Bind')
        for bounds, hits in (((0.2, 0.2, 0.3, 0.3), ['R1']), ((2, 0, 2, 0), ['R2', 'R3', 'R1']),
                             ((1, 1, 1, 1), [])):
            params[:] = bounds
            api.ok(api.execute(st), 'Overlap')
            rows = api.rows(st, 1)
            require([r[0] for r in rows] == hits, f'Overlap {bounds} returned {rows}')
            api.ok(api.close(st, 0), 'Close overlap')


def identifiers(api, db, bigint):
    for table in ('Boxes', 'Board'):
        for target in (DEFAULT, -25):  # SQL_C_DEFAULT and SQL_C_SBIGINT
            with api.handle(3, db) as st:
                api.query(st, f'SELECT id FROM {table} WHERE id={BIG}')
                meta = api.metadata(st, 1)
                require(meta[0] == (-5 if bigint else 4), f'{table} id type {meta}')
                api.ok(api.fetch(st), 'Fetch ID')
                if not bigint and target == DEFAULT:
                    buf, n = C.create_string_buffer(32), L()
                    api.expect_state(st, api.getdata(st, 1, target, buf, len(buf), C.byref(n)), '22003')
                else:
                    api.read(st, 1, target, num('q', BIG))


def snapshot(api, db, present):
    for table in ('Boxes', 'Board'):
        api.sql(db, f'SELECT count(*) FROM {table} WHERE id=9 AND xmin<=11 AND xmax>=11', int(present))


def transactions(api, settings, cli, path):
    for rollback in (True, False):
        with api.opened(settings) as db, api.opened(settings + 'ReadOnly=1;') as peer:
            api.ok(api.setdb(db, 102, P(0), 0), 'Disable autocommit')
            try:
                api.sql(db, "INSERT INTO Boxes VALUES(9,10,12,20,22,'R9')")
                api.sql(db, 'INSERT INTO Board VALUES(9,10,12,20,22)')
                snapshot(api, db, True)
                snapshot(api, peer, False)
            except BaseException:
                api.ok(api.end(2, db, 1), 'Rollback after failed check')
                raise
            api.ok(api.end(2, db, int(rollback)), 'SQLEndTran')
            api.ok(api.setdb(db, 102, P(1), 0), 'Restore autocommit')
            snapshot(api, peer, not rollback)
            snapshot(api, db, not rollback)
        sql = "SELECT part FROM Boxes JOIN Board USING(id) WHERE id=9; " + CHECK
        rows = shell(cli, path, sql, readonly=True)
        require(rows == ([] if rollback else ['R9']) + ['ok|ok', 'ok'], f'CLI reopen {rows}')


def preview(api, lib, db):
    # The preview denies the module's internal write preparation even for SELECT.
    def denied(st, rc, label):
        require(rc == -1, f'Unexpected success for {label}')
        native = I()
        api.ok(api.rec(3, st, 1, C.create_string_buffer(12), C.byref(native),
                       C.create_string_buffer(1024), 512, C.byref(S())), 'Preview diagnostic')
        require(native.value == 23, f'Expected SQLITE_AUTH for {label}, got {native.value}')

    rows = catalog(api, lib, db, 'Tables', 5, (None, '', '%', None))
    require({r[2] for r in rows} == TABLES, 'Preview table list')
    for name in ('%', 'Boxes', 'Board'):
        with api.handle(3, db) as st:
            denied(st, api.columns(st, None, 0, api.inbuf(''), -3, api.inbuf(name), -3,
                                   api.inbuf('%'), -3), 'SQLColumns ' + name)
    for sql in ('SELECT id FROM Boxes', 'SELECT id FROM Board', 'PRAGMA integrity_check',
                'DELETE FROM Parts_node'):
        with api.handle(3, db) as st:
            denied(st, api.exec(st, api.inbuf(sql), -3), sql)
    rows = catalog(api, lib, db, 'Columns', 18, (None, '', r'Parts\_node', '%'))
    require([r[3] for r in rows] == ['id', 'label'], 'Preview ordinary columns')
    api.sql(db, 'SELECT count(*) FROM Parts_node', 1)
    api.sql(db, "SELECT count(*) FROM Words WHERE Words MATCH 'resistor'", 1)


def windows_preview(manager, dll, path, note):
    import winreg
    from test_windows_odbc import ODBC_INI, user_dsn

    api = CursorAPI(manager, 'W', False)
    with user_dsn(winreg, path, dll, 0, 0, 0) as name:
        note('Temporary preview DSN', name)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
            winreg.SetValueEx(key, 'UnicodeSearch', 0, winreg.REG_SZ, '1')
        with api.opened(name, login=True) as db:
            preview(api, manager, db)
    note('PASS preview restrictions, ordinary and FTS5 reads, temporary DSN cleanup')


def previous_cli(pin):
    require(re.fullmatch(r'cis-[0-9a-f]{7,40}:[0-9a-fA-F]{64}', pin), 'Invalid previous manifest pin')
    package, expected = pin.split(':')
    folder = ROOT.parents[1] / 'packs' / package
    manifest = folder / 'SHA256SUMS'
    cli = folder / 'sqlite3.exe'
    require(digest(manifest) == expected.lower(), 'Previous manifest changed')
    require(digest(cli) + '  sqlite3.exe' in manifest.read_text().splitlines(), 'Previous CLI changed')
    return cli


def previous_check(cli, seed, note):
    path = seed.with_name('previous.db')
    shutil.copyfile(seed, path)
    before = digest(seed)
    rows = shell(cli, path, "SELECT sqlite_compileoption_used('ENABLE_RTREE'); SELECT label FROM Parts_node",
                 readonly=True)
    require(rows in (['0', 'resistor'], ['1', 'resistor']), f'Previous CLI {rows}')
    if rows[0] == '0':
        for table in ('Boxes', 'Board'):
            shell(cli, path, f'SELECT id FROM {table}', 'no such module: rtree', readonly=True)
    else:
        require(shell(cli, path, CHECK, readonly=True) == ['ok|ok', 'ok'], 'Previous spatial checks')
    require(digest(path) == before, 'Previous CLI changed copy')
    note('PASS previous CLI SHA256', digest(cli), 'ENABLE_RTREE', rows[0], 'unchanged copy')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        parser.add_argument('--package', required=True)
        parser.add_argument('--manifest', required=True)
        parser.add_argument('--previous')
        args = parser.parse_args()
        dll, cli, installer = installed(args)
        prior = previous_cli(args.previous) if args.previous else None
        direct, manager = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--cli', type=Path, required=True)
        parser.add_argument('--previous-cli', type=Path)
        args = parser.parse_args()
        dll, cli = args.library.resolve(strict=True), args.cli.resolve(strict=True)
        prior = args.previous_cli.resolve(strict=True) if args.previous_cli else None
        direct, manager = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    (folder / 'empty.rc').touch(exist_ok=False)
    seed = folder / 'spatial.db'
    shell(cli, seed, FIXTURE)
    before = digest(seed)
    require(shell(cli, seed, CHECK, readonly=True) == ['ok|ok', 'ok'], 'Initial index integrity')
    if prior:
        previous_check(prior, seed, note)
    if WIN:
        windows_preview(manager, dll, seed, note)

    for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            note('Testing', label, 'StepAPI', step)
            settings = f'Driver={{{DRIVER if WIN else dll}}};NoCreat=1;StepAPI={step};'
            for exact, bigint in ((False, False), (True, False), (False, True)):
                options = f'Database={seed};ReadOnly=1;'
                if exact:
                    options += 'ExactShadowTables=1;'
                if bigint:
                    options += 'BigInt=1;'
                with api.opened(settings + options) as db:
                    status = C.create_string_buffer(16)
                    api.ok(api.info(db, 25, status, len(status), C.byref(S())), 'SQL_DATA_SOURCE_READ_ONLY')
                    require(status.raw.decode(api.encoding).rstrip('\0') == 'Y', 'Expected read-only connection')
                    discovery(api, lib, db, exact)
                    identifiers(api, db, bigint)
                    spatial(api, db)
            path = folder / f'{label}-{step}.db'
            shutil.copyfile(seed, path)
            transactions(api, settings + f'Database={path};', cli, path)
            note('PASS spatial queries, IDs, catalogs, rollback, commit and reopen', label, step)
    require(digest(seed) == before, 'Read-only seed changed')
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    note('PASS R-Tree and rtree_i32, unchanged seed SHA256', before)


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('rtree-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL R-Tree')
            sys.exit(1)
