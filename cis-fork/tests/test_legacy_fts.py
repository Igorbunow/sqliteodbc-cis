"""Read a SQLite 3.46.1 database and exercise its FTS3/4 indexes on disposable copies."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sqlite3
import sys
import traceback

from test_engine_features import digest, installed, previous_cli, shell
from test_fts5_search import bound, windows_preview
from test_virtual_catalog import CursorAPI, DRIVER, P, ROOT, S, WIN, catalog, require

FIXTURE_HASH = 'a5d0d476e4d10acc90496b5a1c80ab0a249c8f12a70196d4a575677f4fded23c'
LEGACY = ('Legacy3', 'Legacy4')
TABLES = {'Parts', 'Parts_content', 'Current', *LEGACY}
SHADOWS = {name + '_' + suffix for name in LEGACY for suffix in ('content', 'segdir', 'segments')}
SHADOWS.update(('Legacy4_docsize', 'Legacy4_stat'))


def checked_fixture(path):
    require(digest(path) == FIXTURE_HASH, 'Expected the SQLite 3.46.1 legacy.db fixture')
    return path


def make_fixture(path):
    """Generate on Debian with the system SQLite, independently of both packaged engines."""
    require(sqlite3.sqlite_version == '3.46.1', 'Use SQLite 3.46.1 for fixture generation')
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE Parts(id INTEGER PRIMARY KEY,descr TEXT);
            INSERT INTO Parts VALUES(1,'resistor'),(2,'capacitor'),(3,'Резистор Ёж');
            CREATE TABLE Parts_content(id INTEGER PRIMARY KEY);
            CREATE VIRTUAL TABLE Legacy3 USING fts3(descr);
            CREATE VIRTUAL TABLE Legacy4 USING fts4(descr,tokenize=unicode61,prefix='2,3');
            CREATE VIRTUAL TABLE Current USING fts5(descr);
            INSERT INTO Legacy3(rowid,descr) SELECT * FROM Parts;
            INSERT INTO Legacy4(rowid,descr) SELECT * FROM Parts;
            INSERT INTO Current(rowid,descr) SELECT * FROM Parts;
        """)
    checked_fixture(path)


def metadata(api, lib, db, exact):
    for fn, width, tail in (('Tables', 5, (None,)), ('Columns', 18, ('%',)), ('TablePrivileges', 7, ())):
        def lookup(pattern):
            return catalog(api, lib, db, fn, width, (None, '', pattern, *tail))

        rows = lookup('%')
        require({r[2] for r in rows} == TABLES, f'{fn} returned {rows}')
        if fn == 'Tables':
            require(all(r[3] == 'TABLE' for r in rows), 'Virtual table type')
        if fn == 'Columns':
            for name in LEGACY:
                require([r[3] for r in rows if r[2] == name] == ['descr'], f'{name} hidden columns')
        for name in sorted(SHADOWS):
            require(not lookup(name), f'{fn} pattern exposed {name}')
            data = lookup(name.replace('_', r'\_'))
            require({r[2] for r in data} == ({name} if exact else set()), f'{fn} exact {name}')
            if fn == 'TablePrivileges':
                require(all(r[5] == 'SELECT' for r in data), 'Writable shadow privilege')


def searches(api, db, wide):
    for table in (*LEGACY, 'Current'):
        cases = [('RESISTOR', [1]), ('cap*', [2]), ('missing', [])]
        if wide:
            # FTS3 simple folds ASCII only. The other indexes use unicode61.
            cases.extend([('Резистор', [3]), ('резистор', [] if table == 'Legacy3' else [3])])
        bound(api, db, f'SELECT rowid FROM {table} WHERE {table} MATCH ? ORDER BY rowid', cases, wide)


def preview(api, lib, db):
    metadata(api, lib, db, False)
    searches(api, db, True)
    for name in LEGACY:
        with api.handle(3, db) as st:
            require(api.exec(st, api.inbuf('DELETE FROM ' + name), -3) == -1, 'Preview accepted DELETE')
            code = C.c_int32()
            api.ok(api.rec(3, st, 1, C.create_string_buffer(12), C.byref(code),
                           C.create_string_buffer(1024), 512, C.byref(S())), 'Preview diagnostic')
            require(code.value == 23, f'{name} expected SQLITE_AUTH, got {code.value}')
    searches(api, db, True)


def snapshot(api, db, changed):
    for table in LEGACY:
        for term, row in [('resistor', 1), ('capacitor', 2), ('diode', 1), ('inductor', 4)]:
            present = changed == (term in ('diode', 'inductor'))
            test = f'count(*)=1 AND min(rowid)={row}' if present else 'count(*)=0'
            api.sql(db, f"SELECT {test} FROM {table} WHERE {table} MATCH '{term}'", 1)
    api.sql(db, "SELECT count(*) FROM Current WHERE Current MATCH 'resistor'", 1)
    api.sql(db, "SELECT count(*) FROM Parts WHERE descr='capacitor'", 1)


def reopen(cli, path, changed):
    for table in LEGACY:
        sql = '; '.join(f"SELECT rowid,descr FROM {table} WHERE {table} MATCH '{term}'"
                        for term in ('resistor', 'capacitor', 'diode', 'inductor'))
        expected = ['1|diode', '4|inductor'] if changed else ['1|resistor', '2|capacitor']
        require(shell(cli, path, sql, readonly=True) == expected, f'CLI reopen {table}')
    require(shell(cli, path, 'PRAGMA integrity_check; PRAGMA foreign_key_check', readonly=True) == ['ok'],
            'Database integrity')


def writes(api, options, path, cli):
    for rollback in (True, False):
        with api.opened(options) as db, api.opened(options + 'ReadOnly=1;') as peer:
            api.ok(api.setdb(db, 102, P(0), 0), 'Disable autocommit')
            try:
                for name in LEGACY:
                    api.sql(db, f"INSERT INTO {name}(rowid,descr) VALUES(4,'inductor')")
                    api.sql(db, f"UPDATE {name} SET descr='diode' WHERE rowid=1")
                    api.sql(db, f'DELETE FROM {name} WHERE rowid=2')
                snapshot(api, db, True)
                snapshot(api, peer, False)
            except BaseException:
                api.ok(api.end(2, db, 1), 'Rollback after failed check')
                raise
            api.ok(api.end(2, db, int(rollback)), 'SQLEndTran')
            api.ok(api.setdb(db, 102, P(1), 0), 'Restore autocommit')
            snapshot(api, peer, not rollback)
            snapshot(api, db, not rollback)
        reopen(cli, path, not rollback)

    for name in LEGACY:
        shell(cli, path, f"UPDATE {name} SET descr='relay' WHERE rowid=4;"
              f"INSERT INTO {name}({name}) VALUES('integrity-check')")
    with api.opened(options + 'ReadOnly=1;') as db:
        for name in LEGACY:
            api.sql(db, f"SELECT count(*) FROM {name} WHERE {name} MATCH 'relay' AND rowid=4", 1)
            api.sql(db, f"SELECT count(*) FROM {name} WHERE {name} MATCH 'inductor'", 0)


def previous_check(cli, seed, note):
    path = seed.with_name('previous.db')
    shutil.copyfile(seed, path)
    require(shell(cli, path, 'SELECT descr FROM Parts WHERE id=1', readonly=True) == ['resistor'],
            'Previous CLI ordinary read')
    for table, module in zip(LEGACY, ('fts3', 'fts4')):
        sql = f"SELECT rowid FROM {table} WHERE {table} MATCH 'resistor'"
        if shell(cli, path, f"SELECT count(*) FROM pragma_module_list WHERE name='{module}'",
                 readonly=True) == ['0']:
            shell(cli, path, sql, 'no such module: ' + module, readonly=True)
        else:
            require(shell(cli, path, sql, readonly=True) == ['1'], 'Previous CLI MATCH')
    require(digest(path) == FIXTURE_HASH, 'Previous CLI changed the copy')
    note('PASS previous CLI on an unchanged copy', digest(cli))


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        parser.add_argument('--package', required=True)
        parser.add_argument('--manifest', required=True)
        parser.add_argument('--previous')
        args = parser.parse_args()
        dll, cli, installer = installed(args)
        source = ROOT.parents[1] / 'acceptance' / args.package / 'legacy.db'
        prior = previous_cli(args.previous) if args.previous else None
        direct, manager = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--cli', type=Path, required=True)
        parser.add_argument('--fixture', type=Path, required=True)
        parser.add_argument('--previous-cli', type=Path)
        args = parser.parse_args()
        dll, cli = args.library.resolve(strict=True), args.cli.resolve(strict=True)
        source = args.fixture
        prior = args.previous_cli.resolve(strict=True) if args.previous_cli else None
        direct, manager = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    (folder / 'empty.rc').touch(exist_ok=False)
    seed = folder / 'legacy.db'
    shutil.copyfile(checked_fixture(source), seed)
    checked_fixture(seed)
    reopen(cli, seed, False)
    if prior:
        previous_check(prior, seed, note)
    if WIN:
        windows_preview(manager, dll, seed, note, preview)
    for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        wide = mode == 'W'
        for step in (0, 1):
            note('Testing', label, 'StepAPI', step)
            opts = (f'Driver={{{DRIVER if WIN else dll}}};NoCreat=1;StepAPI={step};'
                    f'NoWCHAR={int(not wide)};OEMCP=0;')
            for exact in (False, True):
                extra = 'ExactShadowTables=1;' if exact else ''
                with api.opened(opts + f'Database={seed};ReadOnly=1;' + extra) as db:
                    metadata(api, lib, db, exact)
                    searches(api, db, wide)
            path = folder / f'{label}-{step}.db'
            shutil.copyfile(seed, path)
            writes(api, opts + f'Database={path};', path, cli)
            note('PASS catalogs, MATCH, peer visibility, rollback, commit and CLI edits', label, step)
    checked_fixture(seed)
    checked_fixture(source)
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    note('PASS FTS3 and FTS4, unchanged SQLite 3.46.1 fixture SHA256', FIXTURE_HASH)


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('legacy-fts-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args, flush=True)

        try:
            if not WIN and len(sys.argv) == 3 and sys.argv[1] == '--make-fixture':
                make_fixture(Path(sys.argv[2]))
                report('PASS generated SQLite 3.46.1 fixture SHA256', FIXTURE_HASH)
            else:
                run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL FTS3 and FTS4')
            sys.exit(1)
