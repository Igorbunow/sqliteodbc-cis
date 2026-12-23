"""Check the opt-in, per-connection metrics sink on disposable databases."""
import argparse
import csv
import ctypes as C
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sys
from threading import Timer
import traceback
from unittest.mock import patch

from test_cursor_values import CursorAPI, DRIVER, I, L, P, ROOT, S, WIN, require
from test_engine_features import digest, installed, shell
from test_engine_statistics import CASES, LOOKUP, planner_fixture

FIELDS = ('status elapsed_us rows_returned rows_affected fullscan_steps sorts autoindex_rows '
          'vm_steps reprepares statement_bytes cache_hits cache_misses').split()
PATTERN = 'cis-metrics-*.csv'


def reports(folder):
    return set(folder.glob(PATTERN))


def read(path):
    require(re.fullmatch(r'cis-metrics-[0-9a-f]{24}\.csv', path.name), 'Unexpected metrics filename')
    if not WIN:
        require(path.stat().st_mode & 0o077 == 0, 'CSV must be private')
    with path.open(encoding='ascii', newline='') as f:
        reader = csv.reader(f)
        require(next(reader) == FIELDS, 'Unexpected CSV header')
        rows = []
        for fields in reader:
            require(len(fields) == len(FIELDS) and fields[0] in ('done', 'partial', 'error', 'interrupted')
                    and all(re.fullmatch('-?[0-9]+', v) for v in fields[1:]), 'Unexpected CSV content')
            row = dict(zip(FIELDS, [fields[0], *map(int, fields[1:])]))
            require(row['elapsed_us'] >= 0 and row['statement_bytes'] > 0, 'Invalid duration or size')
            rows.append(row)
        return rows


def one_report(directory):
    files = reports(directory)
    require(len(files) == 1, f'Expected one report, got {len(files)}')
    return read(files.pop())


def rows(api, db, sql, width=1):
    with api.handle(3, db) as st:
        api.query(st, sql)
        return api.rows(st, width)


def workload(api, db):
    api.sql(db, 'CREATE TEMP TABLE private_name(id INTEGER PRIMARY KEY, v TEXT)')
    api.sql(db, "INSERT INTO private_name VALUES(1,'private_value'),(2,'z'),(3,'a')")
    api.sql(db, 'CREATE TEMP TABLE after_insert(n)')
    require(rows(api, db, 'SELECT id FROM private_name ORDER BY v') == [('3',), ('1',), ('2',)], 'Sort')
    require(rows(api, db, 'SELECT id FROM private_name WHERE id=2') == [('2',)], 'Point lookup')
    with api.handle(3, db) as st:
        api.query(st, 'SELECT * FROM private_name')
        api.ok(api.fetch(st), 'First row')
        api.ok(api.close(st, 0), 'Close early')
    with api.handle(3, db) as st:
        require(api.exec(st, api.inbuf("INSERT INTO private_name VALUES(1,'secret_value')"), -3) == -1,
                'Expected duplicate key failure')
        api.expect_state(st, -1, '23000')
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf(LOOKUP), -3), 'Prepare lookup')
        maker, family, length = I(), I(90), L(C.sizeof(I))
        for i, value in enumerate((maker, family), 1):
            api.ok(api.bindparam(st, i, 1, 4, 4, 10, 0, C.byref(value), length.value,
                                 C.byref(length)), 'Bind integer')
        for value, count, total in CASES:
            maker.value = value
            api.ok(api.execute(st), 'Execute lookup')
            require(api.rows(st, 2) == [(count, total)], 'Bound lookup changed')
            api.ok(api.close(st, 0), 'Close lookup')


def verify_workload(data, step):
    require(len(data) == 7 + len(CASES), f'Unexpected event count {len(data)}')
    require([r['rows_affected'] for r in data[:5]] == [0, 3, 0, 0, 0], 'Stale change count')
    scan, point, early, failed = data[3:7]
    require(scan['rows_returned'] == 3 and scan['sorts'] > 0 and scan['fullscan_steps'] >= 2, 'Scan')
    require(point['rows_returned'] == 1 and point['sorts'] == point['fullscan_steps'] == 0, 'Point')
    require((early['status'], early['rows_returned']) == (('partial', 1) if step else ('done', 3)),
            f'Early close {early}')
    require(failed['status'] == 'error' and failed['rows_affected'] == -1, 'Error')
    bound = data[7:]
    require(all(r['status'] == 'done' and r['rows_returned'] == 1 and r['reprepares'] == 1
                for r in bound), f'Reprepare counts {bound}')
    require(bound[0]['vm_steps'] == bound[-1]['vm_steps'] > bound[1]['vm_steps'] > 0, 'VM steps')
    require(sum(r['cache_hits'] for r in bound) > 0 and all(r['cache_misses'] >= 0 for r in bound),
            'Connection cache deltas')


def lifecycle(api, options, folder):
    target = folder / 'reset'
    target.mkdir()
    enabled = options + f'QueryMetrics=1;QueryMetricsDir={target};'
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 'Environment')
        with api.handle(2, env) as db:
            def connect(cs, rc=0):
                api.ok(api.connect(db, None, api.inbuf(cs), -3, None, 0, None, 0), 'Connect', (rc,))

            connect(enabled)
            require(rows(api, db, 'SELECT 1') == [('1',)], 'Before reset')
            api.ok(api.setdb(db, 116, P(1), 0), 'Reset connection')
            require(rows(api, db, 'SELECT 2') == [('2',)], 'After reset')
            api.ok(api.disconnect(db), 'Disconnect')
            connect(options)
            require(rows(api, db, 'SELECT 3') == [('3',)], 'Reused DBC')
            api.ok(api.disconnect(db), 'Disconnect again')
            missing = folder / 'absent'
            connect(options + f'QueryMetrics=1;QueryMetricsDir={missing};', 1)
            api.expect_state(db, 1, '01000', 2)
            require(rows(api, db, 'SELECT 4') == [('4',)] and not missing.exists(), 'Failed sink')
            api.ok(api.disconnect(db), 'Disconnect failed sink')
    require(sorted(len(read(f)) for f in reports(target)) == [1, 1], 'Reset or reuse leaked metrics')


def cancel(api, lib, options, folder):
    target = folder / 'interrupt'
    target.mkdir()
    with api.opened(options + f'QueryMetrics=1;QueryMetricsDir={target};') as db:
        with api.handle(3, db) as st:
            api.ok(api.setattr(st, 0, P(1), 0), 'One second query timeout')
            rc = api.exec(st, api.inbuf('SELECT count(*) FROM Parts a, Parts b'), -3)
            api.expect_state(st, rc, 'HYT00')
        with api.handle(3, db) as st:
            stop = lib.SQLCancel
            stop.argtypes, stop.restype = [P], S
            api.ok(api.setattr(st, 0, P(5), 0), 'Safety timeout')
            result = []
            timer = Timer(0.2, lambda: result.append(stop(st)))
            timer.start()
            try:
                rc = api.exec(st, api.inbuf('SELECT count(*) FROM Parts a, Parts b'), -3)
            finally:
                timer.join()
            require(result == [0], f'SQLCancel {result}')
            api.expect_state(st, rc, 'HY008')
        require(rows(api, db, 'SELECT 1') == [('1',)], 'Reuse after interruption')
    require([r['status'] for r in one_report(target)] == ['interrupted', 'interrupted', 'done'], 'Interrupted report')


def profile(manager, dll, path, folder, note):
    import winreg
    from test_windows_odbc import user_dsn

    api = CursorAPI(manager, 'W', False)
    target = folder / 'profile'
    target.mkdir()
    with user_dsn(winreg, path, dll, 0, 0, 0) as name:
        note('Temporary User DSN', name)
        change = C.WinDLL('odbccp32').SQLConfigDataSource
        change.argtypes = [P, S, C.c_char_p, C.c_char_p]
        change.restype = C.c_int
        fields = f'DSN={name}\0QueryMetrics=1\0QueryMetricsDir={target}\0\0'.encode('ascii')
        require(change(None, 2, DRIVER.encode('ascii'), fields), 'Configure metrics')
        with api.opened(name, login=True) as db:
            rows(api, db, 'SELECT 1')
        with api.opened(f'DSN={name};QueryMetrics=0;') as db:
            rows(api, db, 'SELECT 2')
        with api.opened(f'DSN={name};') as db:
            require('QueryMetrics' not in api.completed, 'Inherited metrics frozen in replay')
            rows(api, db, 'SELECT 3')
    require(sorted(len(read(f)) for f in reports(target)) == [1, 1], 'DSN override')
    note('PASS ConfigDSN, SQLConnectW, inherited settings, override and temporary DSN cleanup')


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
    (folder / 'empty.rc').touch()
    path = folder / 'private_database.db'
    planner_fixture(cli, path, folder / 'seed.db', note)
    before = digest(path)
    temp = folder / 'temp'
    temp.mkdir()
    base = f'Driver={{{DRIVER if WIN else dll}}};Database={path};NoCreat=1;'
    with patch.dict(os.environ, {key: str(temp) for key in ('TMP', 'TEMP', 'TMPDIR')}):
        direct_api = CursorAPI(direct, 'W', True)
        with direct_api.opened(base) as db:
            rows(direct_api, db, 'SELECT 1')
        require(not reports(temp), 'Default created a CSV')
        with direct_api.opened(base + 'QueryMetrics=1;') as db:
            rows(direct_api, db, 'SELECT 2')
        require(len(one_report(temp)) == 1, 'Default directory')
        lifecycle(direct_api, base + 'StepAPI=0;', folder)
        cancel(direct_api, direct, base + 'StepAPI=0;', folder)
        note('PASS off, default folder, reset, reuse, failed sink, timeout, SQLCancel and retry')
        for lib, mode, label in ((direct, 'W', 'directW'), (manager, 'W', 'managerW'), (manager, 'A', 'managerA')):
            api = CursorAPI(lib, mode, lib is direct)
            for step in (0, 1):
                target = folder / (label + str(step) + ('-Ёж' if mode == 'W' else ''))
                target.mkdir()
                options = base + f'StepAPI={step};QueryMetrics=1;QueryMetricsDir={target};'
                with api.opened(options) as db:
                    require('QueryMetrics=1;' in api.completed and f'QueryMetricsDir={target};' in api.completed,
                            'Explicit metrics missing from replay')
                    workload(api, db)
                verify_workload(one_report(target), step)
                note('PASS numeric metrics, privacy and STAT4', label, step)
        if WIN:
            profile(manager, dll, path, folder, note)
            require(installed(args) == (dll, cli, installer), 'Installation changed')
        require(len(one_report(temp)) == 1, 'Unexpected fallback to the temporary folder')
    require(digest(path) == before and shell(cli, path, 'PRAGMA integrity_check', readonly=True) == ['ok'],
            'Fixture changed')
    note('PASS query metrics')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('metrics-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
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
            report('FAIL query metrics')
            sys.exit(1)
