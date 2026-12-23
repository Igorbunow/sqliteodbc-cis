"""Exercise DBSTAT, percentiles and STAT4 on disposable databases."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
from shutil import copyfile
import sys
import traceback

from test_cursor_values import CursorAPI, DRIVER, ROOT, WIN
from test_engine_features import digest, installed, shell
from test_virtual_catalog import catalog
from test_windows_default_ctype import I, L, P, S, num, require

FIXTURE = """
PRAGMA page_size=4096;
PRAGMA auto_vacuum=NONE;
CREATE TABLE Samples(id INTEGER PRIMARY KEY, v REAL, payload BLOB);
CREATE INDEX sample_v ON Samples(v);
INSERT INTO Samples(v,payload) VALUES (1,zeroblob(9000)),(2,NULL),(10,NULL),(11,NULL),(NULL,NULL);
CREATE TABLE Scratch(x);
INSERT INTO Scratch VALUES(zeroblob(49152));
DROP TABLE Scratch
"""
DETAIL = 'SELECT name, count(*), sum(pgsize) FROM dbstat GROUP BY name ORDER BY name'
PAGES = 'SELECT name, pageno, pgsize FROM dbstat WHERE aggregate=1 ORDER BY name'
VALUES = ('SELECT median(v), percentile(v,25), percentile_cont(v,0.25), '
          'percentile_disc(v,0.25), percentile(v,0), percentile_cont(v,1), median(NULL) FROM Samples')
EXPECTED = (6.0, 1.75, 1.75, 1.0, 1.0, 11.0, None)
ERRORS = (
    ("median('bad')", 'not numeric'),
    ('percentile(v,101)', 'not between 0.0 and 100.0'),
    ('percentile_cont(v,-0.1)', 'not between 0.0 and 1.0'),
    ('percentile_disc(v,id/10.0)', 'not the same for all input rows'),
)
WINDOW = 'SELECT median(v) OVER (ORDER BY id ROWS 1 PRECEDING) FROM Samples ORDER BY id'


def cli_checks(cli, path, note):
    def query(sql, error=None):
        return shell(cli, path, sql, error, readonly=True)

    # Deliberately leave free pages. DBSTAT counts b-tree pages, including overflow.
    total, free, size = map(int, query('PRAGMA page_count; PRAGMA freelist_count; PRAGMA page_size'))
    require(size == 4096 and 0 < free < total, 'Expected a 4 KiB fixture with free pages')
    pages = query(PAGES)
    require([row.split('|')[0] for row in pages] == ['Samples', 'sample_v', 'sqlite_schema'], str(pages))
    detail = query(DETAIL)
    require(detail == pages, f'DBSTAT detail {detail} vs aggregate {pages}')
    require(sum(int(row.split('|')[1]) for row in pages) == total - free, 'Page count')
    require(sum(int(row.split('|')[2]) for row in pages) == (total - free)*size, 'Page bytes')
    require(int(query("SELECT count(*) FROM dbstat WHERE pagetype='overflow'")[0]) > 0, 'No overflow')
    query("UPDATE dbstat SET name='x'", 'may not be modified')
    query('SELECT count(*) FROM sqlite_dbpage', 'no such table: sqlite_dbpage')
    note('PASS CLI DBSTAT', total, 'pages, free', free, 'b-trees', pages)

    require(query(VALUES) == ['|'.join('' if v is None else str(v) for v in EXPECTED)], 'CLI percentiles')
    require(query(WINDOW) == ['1.0', '1.5', '6.0', '10.5', '11.0'], 'CLI rolling median')
    require(query('SELECT typeof(median(v)) FROM Samples WHERE 0') == ['null'], 'Empty median')
    require(query('SELECT typeof(median(v)) FROM Samples') == ['real'], 'Median storage class')
    for expr, message in ERRORS:
        query('SELECT ' + expr + ' FROM Samples', message)
    note('PASS CLI percentile values, NULLs, window and errors')
    return pages


def check_error(api, db, expr, message, step):
    with api.handle(3, db) as st:
        rc = api.exec(st, api.inbuf('SELECT ' + expr + ' FROM Samples'), -3)
        if step:
            api.ok(rc, 'Start stream')
            rc = api.fetch(st)
        require(rc == -1, f'Expected SQL_ERROR for {expr}, got {rc}')
        state, code, text = C.create_string_buffer(12), I(), C.create_string_buffer(1024)
        api.ok(api.rec(3, st, 1, state, C.byref(code), text, 512, C.byref(S())), 'Diagnostic')
        actual = state.raw.decode(api.encoding).rstrip('\0'), code.value, text.raw.decode(api.encoding).rstrip('\0')
        require(actual[:2] == ('HY000', 1) and message in actual[2], f'{expr}: {actual}')


def odbc_checks(api, db, step, pages, note):
    status = C.create_string_buffer(16)
    api.ok(api.info(db, 25, status, len(status), C.byref(S())), 'SQL_DATA_SOURCE_READ_ONLY')
    require(status.raw.decode(api.encoding).rstrip('\0') == 'Y', 'Expected read-only access')
    for sql in (PAGES, DETAIL):
        with api.handle(3, db) as st:
            api.query(st, sql)
            rows = ['|'.join(row) for row in api.rows(st, 3)]
            require(rows == pages, f'ODBC page report {rows} vs CLI {pages}')
    with api.handle(3, db) as st:
        api.query(st, VALUES)
        meta = api.metadata(st, 1)
        note('Median metadata', meta)
        require(meta[0] in ((-9, 12) if step else (8,)), f'Unexpected median type {meta}')
        api.ok(api.fetch(st), 'Fetch percentiles')
        for i, v in enumerate(EXPECTED, 1):
            api.read(st, i, 8, None if v is None else num('d', v))  # SQL_C_DOUBLE
        require(api.fetch(st) == 100, 'Extra aggregate row')
    with api.handle(3, db) as st:
        api.query(st, WINDOW)
        require([float(row[0]) for row in api.rows(st, 1)] == [1, 1.5, 6, 10.5, 11], 'Rolling median')
    for expr, message in ERRORS:
        check_error(api, db, expr, message, step)
    # Reuse the same connection after errors and the same binding for three fractions.
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT percentile_cont(v,?) FROM Samples'), -3), 'Prepare')
        fraction, length = C.c_double(), L(8)
        api.ok(api.bindparam(st, 1, 1, 8, 8, 15, 0, C.byref(fraction), 8, C.byref(length)), 'Bind fraction')
        for value, expected in ((0.25, 1.75), (0.5, 6), (0.75, 10.25)):
            fraction.value = value
            api.ok(api.execute(st), 'Execute percentile_cont')
            api.ok(api.fetch(st), 'Fetch bound percentile')
            api.read(st, 1, 8, num('d', expected))
            api.ok(api.close(st, 0), 'Close bound result')


# Most rows have maker 0. For maker 1, a lookup by maker visits only ten
# rows. Reuse one binding across both plans and an empty result.
PARTS = """
CREATE TABLE Parts(id INTEGER PRIMARY KEY, maker INTEGER, family INTEGER, price INTEGER);
WITH RECURSIVE ids(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM ids WHERE i<99999)
INSERT INTO Parts SELECT i, iif(i<90000,0,1+(i-90000)%1000), (i+i/1000)%100, i%277 FROM ids;
CREATE INDEX parts_family ON Parts(family);
CREATE INDEX parts_maker ON Parts(maker)
"""
LOOKUP = 'SELECT count(*), coalesce(sum(price),0) FROM Parts WHERE maker=? AND family=?'
SAMPLES = "SELECT count(DISTINCT idx) FROM sqlite_stat4 WHERE tbl='Parts' AND length(sample)>0"
NO_STATS = "SELECT count(*) FROM sqlite_schema WHERE name IN ('sqlite_stat1','sqlite_stat4')"
# Expected row counts and sums for family 90, independent of the chosen plan.
CASES = ((0, '900', '125139'), (1, '1', '252'), (-1, '0', '0'), (0, '900', '125139'))


def planner_fixture(cli, path, seed, note):
    shell(cli, path, PARTS)
    require(shell(cli, path, NO_STATS, readonly=True) == ['0'], 'Unexpected statistics before ANALYZE')
    copyfile(path, seed)
    shell(cli, path, 'ANALYZE')
    require(shell(cli, path, SAMPLES, readonly=True) == ['2'], 'Missing STAT4 samples')
    for (maker, count, total), index in zip(CASES[:2], ('parts_family', 'parts_maker')):
        sql = LOOKUP.replace('?', str(maker), 1).replace('?', '90')
        require(shell(cli, path, sql, readonly=True) == [count + '|' + total], 'CLI lookup')
        plan = shell(cli, path, 'EXPLAIN QUERY PLAN ' + sql, readonly=True)
        note('CLI plan', maker, plan)
        require(any(index in line for line in plan), f'Expected {index} for maker {maker}')


def planner_checks(api, db, note):
    api.sql(db, SAMPLES, 2)
    for explain in (False, True):
        with api.handle(3, db) as st:
            text = ('EXPLAIN QUERY PLAN ' if explain else '') + LOOKUP
            api.ok(api.prepare(st, api.inbuf(text), -3), 'Prepare lookup')
            maker, family, length = I(), I(90), L(C.sizeof(I))
            for i, value in enumerate((maker, family), 1):
                api.ok(api.bindparam(st, i, 1, 4, 4, 10, 0, C.byref(value), length.value,
                                     C.byref(length)), 'Bind integer')
            plans = []
            for value, count, total in CASES:
                maker.value = value
                api.ok(api.execute(st), 'Execute lookup')
                rows = api.rows(st, 4 if explain else 2)
                if explain:
                    require(len(rows) == 1, f'Unexpected plan {rows}')
                    plans.append(rows[0][3])
                else:
                    require(rows == [(count, total)], f'Maker {maker.value} returned {rows}')
                api.ok(api.close(st, 0), 'Close lookup')
            if explain:
                note('Bound plans', plans)
                # Pin the two index choices only for this fixture and bundled engine.
                require('parts_family' in plans[0] and 'parts_maker' in plans[1]
                        and plans[3] == plans[0], 'STAT4 plan did not follow the binding')


def planner_catalog(api, lib, db, enabled):
    for fn, width, tail in (('Tables', 5, (None,)), ('Columns', 18, ('%',)), ('TablePrivileges', 7, ())):
        def lookup(name, identifiers=False):
            args = ('tbl',) if identifiers and fn == 'Columns' else tail
            return catalog(api, lib, db, fn, width, (None, '', name, *args), identifiers=identifiers)

        require({r[2] for r in lookup('%')} == {'Parts'}, f'{fn} exposed planner statistics')
        require(not lookup('sqlite_stat%'), f'{fn} exposed statistics by pattern')
        for name in ('sqlite_stat1', 'sqlite_stat4'):
            rows = lookup(name.replace('_', r'\_'))
            expected = {name} if enabled else set()
            require({r[2] for r in rows} == expected, f'{fn} {name} opt-in')
            require({r[2] for r in lookup(name.upper(), True)} == expected, f'{fn} {name} identifier')
            if enabled and fn == 'TablePrivileges':
                require([r[5] for r in rows] == ['SELECT'], f'{name} privileges')
    for name in ('sqlite_stat1', 'sqlite_stat4'):
        priv = catalog(api, lib, db, 'ColumnPrivileges', 8, (None, '', name, 'tbl'))
        expected = [('tbl', 'SELECT')] if enabled else []
        require([(r[3], r[6]) for r in priv] == expected, f'{name} column privileges')
        require(not catalog(api, lib, db, 'SpecialColumns', 8, (None, '', name)), f'{name} rowid')
        if api.direct:
            with api.handle(3, db) as st:
                api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
                api.ok(api.setattr(st, 7, P(4), 0), 'Value concurrency')
                api.query(st, 'SELECT * FROM ' + name)
                attr = L(-1)
                api.ok(api.attr3(st, 1, 10, None, 0, None, C.byref(attr)), 'SQL_DESC_UPDATABLE')
                require(attr.value == 0, f'{name} writable column')
                api.ok(api.fetch(st), 'Direct statistics read')
                for op in (2, 3, 4):
                    api.expect_state(st, api.pos(st, 1, op, 0), 'HYC00')
                api.expect_state(st, api.bulk(st, 4), 'HYC00')


def analyze_copy(api, lib, options, seed, path, cli):
    copyfile(seed, path)
    with api.opened(options + f'Database={path};') as db:
        api.sql(db, NO_STATS, 0)
        api.ok(api.setdb(db, 102, P(0), 0), 'Disable autocommit')
        for rollback in (True, False):
            try:
                api.sql(db, 'ANALYZE')
                api.sql(db, SAMPLES, 2)
            except BaseException:
                api.ok(api.end(2, db, 1), 'Rollback failed analysis')
                raise
            api.ok(api.end(2, db, int(rollback)), 'End analysis')
            expected = (NO_STATS, '0') if rollback else (SAMPLES, '2')
            require(shell(cli, path, expected[0], readonly=True) == [expected[1]], 'CLI analysis visibility')
        api.ok(api.setdb(db, 102, P(1), 0), 'Restore autocommit')
        planner_catalog(api, lib, db, False)
    with api.opened(options + f'Database={path};ExactShadowTables=1;') as db:
        planner_catalog(api, lib, db, True)
    require(shell(cli, path, 'PRAGMA integrity_check', readonly=True) == ['ok'], 'Analysis integrity')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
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
    note('Driver SHA256', digest(dll))
    note('CLI SHA256', digest(cli))
    require(str(folder).isascii() and not any(c in str(folder) for c in ';{}'), 'Use simple ASCII paths')
    path = folder / 'statistics.db'
    (folder / 'empty.rc').touch(exist_ok=False)
    shell(cli, path, FIXTURE)
    before = digest(path)
    pages = cli_checks(cli, path, note)
    planner = folder / 'planner.db'
    seed = folder / 'unplanned.db'
    planner_fixture(cli, planner, seed, note)
    original = digest(seed)
    analyzed = digest(planner)
    for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            note('Testing', label, 'StepAPI', step)
            options = f'Driver={{{DRIVER if WIN else dll}}};NoCreat=1;StepAPI={step};'
            with api.opened(options + f'ReadOnly=1;Database={path};') as db:
                odbc_checks(api, db, step, pages, note)
            require(digest(path) == before, 'Read-only fixture changed')
            note('PASS DBSTAT and percentile', label, step)
            with api.opened(options + f'ReadOnly=1;Database={planner};') as db:
                planner_checks(api, db, note)
            require(digest(planner) == analyzed, 'Analyzed fixture changed')
            analyze_copy(api, lib, options, seed, folder / f'analyze-{label}-{step}.db', cli)
            note('PASS STAT4 plans, rollback and commit', label, step)
    require(digest(seed) == original, 'Unanalyzed fixture changed')
    require(shell(cli, planner, 'PRAGMA integrity_check', readonly=True) == ['ok'], 'Planner integrity')
    require(shell(cli, path, 'PRAGMA integrity_check; PRAGMA foreign_key_check', readonly=True) == ['ok'],
            'Fixture integrity')
    if WIN:
        require(installed(args) == (dll, cli, installer), 'Installation changed')
    note('PASS SQLite statistics, unchanged fixture SHA256', before)


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('statistics-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL SQLite statistics')
            sys.exit(1)
