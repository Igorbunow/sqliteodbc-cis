"""Exercise DBSTAT and SQLite percentile functions on one disposable read-only fixture."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import sys
import traceback

from test_cursor_values import CursorAPI, DRIVER, ROOT, WIN
from test_engine_features import digest, installed, shell
from test_windows_default_ctype import I, L, S, num, require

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
    for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        for step in (0, 1):
            note('Testing', label, 'StepAPI', step)
            options = f'Driver={{{DRIVER if WIN else dll}}};Database={path};NoCreat=1;ReadOnly=1;StepAPI={step};'
            with api.opened(options) as db:
                odbc_checks(api, db, step, pages, note)
            require(digest(path) == before, 'Read-only fixture changed')
            note('PASS DBSTAT and percentile', label, step)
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
