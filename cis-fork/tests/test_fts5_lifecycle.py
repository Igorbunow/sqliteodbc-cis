"""Check FTS5 index maintenance, transaction isolation and old-client reads."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback

from test_engine_features import digest, installed, shell
from test_cursor_values import CursorAPI, ROOT, WIN
from test_fts5_search import PARTS, fixture
from test_windows_default_ctype import DRIVER, P, require

INDEXES = ('Words', 'Fragments')
# Mutate the ordinary table and both independent FTS5 tables explicitly.
# Index creation and synchronization remain the application's responsibility.
CHANGES = (
    ("INSERT INTO {}(rowid,code,descr) VALUES(9,'Q-909','transistor')", None, 'transistor'),
    ("UPDATE {} SET descr='inductor' WHERE rowid=9", 'transistor', 'inductor'),
    ('DELETE FROM {} WHERE rowid=9', 'inductor', None),
)


def snapshot(api, db, expected):
    for table in ('Parts', *INDEXES):
        api.sql(db, f'SELECT count(*) FROM {table}', len(PARTS) + int(expected is not None))
        for term in ('transistor', 'inductor'):
            predicate = f"descr='{term}'" if table == 'Parts' else f"{table} MATCH '{term}'"
            result = 'count(*)=1 AND min(rowid)=9' if expected == term else 'count(*)=0'
            api.sql(db, f'SELECT {result} FROM {table} WHERE {predicate}', 1)


def transaction(api, db, peer, sql, before, after, rollback):
    api.ok(api.setdb(db, 102, P(0), 0), 'Disable autocommit')
    try:
        for table in ('Parts', *INDEXES):
            api.sql(db, sql.format(table))
        snapshot(api, db, after)
        snapshot(api, peer, before)
    except BaseException:
        api.ok(api.end(2, db, 1), 'Rollback after failed check')
        raise
    else:
        api.ok(api.end(2, db, int(rollback)), 'SQLEndTran')
    api.ok(api.setdb(db, 102, P(1), 0), 'Restore autocommit')
    expected = before if rollback else after
    snapshot(api, peer, expected)
    snapshot(api, db, expected)


def check_reopen(cli, path, expected):
    sql = "SELECT coalesce((SELECT descr FROM Parts WHERE rowid=9),'absent')"
    for table in INDEXES:
        for term in ('transistor', 'inductor'):
            sql += f"; SELECT coalesce(group_concat(rowid),'absent') FROM {table} WHERE {table} MATCH '{term}'"
    rows = shell(cli, path, sql, readonly=True)
    hits = ['9' if term == expected else 'absent' for term in ('transistor', 'inductor')]
    require(rows == [expected or 'absent', *hits, *hits], f'CLI expected {expected}, got {rows}')


def verify_indexes(cli, path):
    for name in INDEXES:
        shell(cli, path, f"INSERT INTO {name}({name}) VALUES('integrity-check')")
    rows = shell(cli, path, "SELECT count(*) FROM Words WHERE Words MATCH 'stm32*';"
                 "SELECT count(*) FROM Fragments WHERE Fragments MATCH '32f';"
                 'PRAGMA integrity_check; PRAGMA foreign_key_check', readonly=True)
    require(rows == ['2', '2', 'ok'], f'Index or database check failed {rows}')


def old_client(cli, source, note):
    path = source.with_name('legacy.db')
    require(not path.exists(), 'Unexpected existing legacy fixture')
    shutil.copyfile(source, path)
    before = digest(path)
    rows = shell(cli, path, "SELECT sqlite_compileoption_used('ENABLE_FTS5');"
                 "SELECT count(*) FROM Parts; SELECT code FROM Parts WHERE rowid=1", readonly=True)
    require(rows == ['0', str(len(PARTS)), PARTS[0][0]], f'Expected plain reads without FTS5, got {rows}')
    for table in INDEXES:
        shell(cli, path, f"SELECT rowid FROM {table} WHERE {table} MATCH '100'",
              'no such module: fts5', readonly=True)
    require(digest(path) == before == digest(source), 'Old client changed the copy or source')
    note('PASS legacy CLI read ordinary rows, rejected both FTS5 tables, unchanged copy', before)


def legacy_cli(pin):
    require(re.fullmatch(r'cis-[0-9a-f]{7,40}:[0-9a-f]{64}', pin), 'Expected cis-REV:CLI_SHA256')
    package, expected = pin.split(':')
    cli = ROOT.parents[1] / 'packs' / package / 'sqlite3.exe'
    require(digest(cli) == expected, 'Unexpected legacy CLI hash')
    return cli


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        parser.add_argument('--package', required=True)
        parser.add_argument('--manifest', required=True)
        parser.add_argument('--legacy', help='Pinned comparison CLI as cis-REV:CLI_SHA256')
        parser.add_argument('--then-combined', action='store_true',
                            help='Follow a separate probe with the original package regression suite')
        args = parser.parse_args()
        dll, cli, installer = installed(args)
        legacy = legacy_cli(args.legacy) if args.legacy else None
        if args.then_combined:
            require(ROOT.name != args.package, 'Use --combined directly for matching revisions')
            runner = ROOT.parent / args.package / 'install_cis_acceptance.py'
            require(runner.is_file(), 'Missing original package runner')
        direct, manager = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        parser.add_argument('--cli', type=Path, required=True)
        parser.add_argument('--legacy-cli', type=Path)
        args = parser.parse_args()
        dll, cli = args.library.resolve(strict=True), args.cli.resolve(strict=True)
        legacy = args.legacy_cli.resolve(strict=True) if args.legacy_cli else None
        direct, manager = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    (folder / 'empty.rc').touch(exist_ok=False)
    seed = folder / 'seed.db'
    driver = f'Driver={{{DRIVER if WIN else dll}}};'
    fixture(CursorAPI(direct, 'W', True), driver + f'Database={seed};')
    original = digest(seed)
    if legacy:
        note('Legacy CLI SHA256', digest(legacy))
        old_client(legacy, seed, note)

    for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            path = folder / f'{label}-{step}.db'
            shutil.copyfile(seed, path)
            options = driver + f'Database={path};NoCreat=1;StepAPI={step};Timeout=2000;'
            for sql, before, after in CHANGES:
                note('Testing', label, step, sql.split()[0])
                for rollback in (True, False):
                    with api.opened(options) as db, api.opened(options + 'ReadOnly=1;') as peer:
                        snapshot(api, peer, before)
                        transaction(api, db, peer, sql, before, after, rollback)
                    check_reopen(cli, path, before if rollback else after)
                verify_indexes(cli, path)
            note('PASS insert, update, delete, rollback, commit, peer reads, reopen and integrity', label, step)
    require(digest(seed) == original, 'Seed database changed')
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    note('PASS FTS5 lifecycle 18 rollbacks and 18 commits')
    if WIN and args.then_combined:
        note('Starting combined checks for already installed package', args.package)
        subprocess.run([sys.executable, '-B', '-X', 'utf8', str(runner), '--previous',
                        args.package + ':' + args.manifest, '--combined', args.manifest], check=True)
        note('PASS FTS5 lifecycle and combined runtime regression')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('lifecycle-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL FTS5 lifecycle or combined regression')
            sys.exit(1)
