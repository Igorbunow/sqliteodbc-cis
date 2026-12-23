"""Exercise a portable x86 DLL or registered Windows drivers with native clients."""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
import csv
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import sqlite3
from statistics import median
import subprocess
import sys
import tempfile
import traceback

from test_engine_features import digest, require
from test_win32_engine import DLL, manifest

HERE = Path(__file__).resolve().parent
PROBE = 'win32-abi.exe'
FIELDS = ('status elapsed_us rows_returned rows_affected fullscan_steps sorts autoindex_rows '
          'vm_steps reprepares statement_bytes cache_hits cache_misses').split()
PAYLOAD = (bytes(range(256)) * 512)[:-1]


def fixture(path):
    require(not path.exists(), 'Expected a fresh database')
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE files(id INTEGER PRIMARY KEY, n BIGINT, payload BLOB);
            INSERT INTO files VALUES(1,0,X'AB');
            CREATE VIEW edits AS SELECT id FROM files;
            CREATE TRIGGER forward INSTEAD OF INSERT ON edits
              BEGIN INSERT INTO files(id) VALUES(new.id); END;
        """)


def readback(path):
    before = digest(path)
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Database integrity')
        require(not db.execute('PRAGMA foreign_key_check').fetchall(), 'Foreign keys')
        rows = db.execute('SELECT id,n,payload FROM files ORDER BY id').fetchall()
        require(rows == [(1, 9007199254740993, PAYLOAD), (2, None, None)], 'Unexpected database contents')
    require(digest(path) == before, 'Readback changed the database')
    print('PASS independent readback', before)


def metrics(path):
    require(re.fullmatch(r'cis-metrics-[0-9a-f]{24}\.csv', path.name), 'Unexpected metrics filename')
    with path.open(encoding='ascii', newline='') as stream:
        reader = csv.reader(stream)
        require(next(reader) == FIELDS, 'Unexpected metrics header')
        outcomes = []
        for row in reader:
            require(len(row) == len(FIELDS) and all(re.fullmatch('-?[0-9]+', v) for v in row[1:]),
                    'Unexpected metrics fields')
            require(int(row[1]) >= 0 and int(row[9]) > 0, 'Invalid duration or statement size')
            outcomes.append((row[0], int(row[2]), int(row[3])))
    expected = [('done', 0, count) for count in (-1, 0, 1, 1)]
    expected += [('done', 1, 0), ('interrupted', 0, -1), ('done', 1, 0), ('done', 0, 1), ('done', 1, 0)]
    require(outcomes == expected, f'Unexpected metrics outcomes {outcomes}')
    print('PASS nine metrics records including interruption and retry')


def case(args, log, work, route, step):
    tag = f'{route}-{step}'
    print('Testing', tag, flush=True)
    folder = work / tag
    folder.mkdir()
    evidence = log / tag
    evidence.mkdir()
    installed = route.startswith('installed-')
    sources = (args.probe,) if installed else (args.package / DLL, args.probe)
    for source in sources:
        shutil.copy(source, folder)
        require(digest(folder / source.name) == digest(source), f'Changed copy of {source.name}')
    path = folder / 'abi.db'
    fixture(path)
    runner = [str(args.wine.resolve(strict=True))] if args.wine else []
    try:
        result = subprocess.run([*runner, str(folder / PROBE), route, str(step)], cwd=folder,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        output = result.stdout.decode('utf-8', errors='replace').replace('\r\n', '\n')
        print(output.rstrip())
    finally:
        for pattern in ('abi.db*', 'cis-metrics-*.csv'):
            for source in folder.glob(pattern):
                shutil.copyfile(source, evidence / source.name)
    if installed:
        require(not (folder / DLL).exists(), 'Unexpected local DLL')
    else:
        require(digest(folder / DLL) == digest(args.package / DLL), 'DLL changed during test')
    require(digest(folder / PROBE) == args.probe_sha256, 'Probe changed during test')
    if route.startswith('manager-'):
        require('PASS temporary profile removed' in output, 'Profile cleanup not confirmed')
    require(digest(evidence / 'abi.db') == digest(path), 'Database changed during copy')
    readback(evidence / 'abi.db')
    report, = evidence.glob('cis-metrics-*.csv')
    metrics(report)
    require(result.returncode == 0 and f'PASS {route} StepAPI={step}' in output.splitlines(),
            f'{tag} exited {result.returncode} or missing completion marker')


# Same payload size and chunk size as the existing x64 BLOB peak tests.
LARGE = 16 * 1024 * 1024 + 3
CHUNK = 65536


def blob_readback(path):
    """Use Python's SQLite to check the actual stored bytes outside the measured client."""
    pattern = bytes(range(256)) * 257
    checksum = sha256()
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'BLOB database integrity')
        require(db.execute('SELECT id FROM files').fetchall() == [(1,)], 'Unexpected BLOB rows')
        with db.blobopen('files', 'payload', 1, readonly=True) as blob:
            require(len(blob) == LARGE, 'Stored BLOB size')
            for pos in range(0, LARGE, CHUNK):
                size = min(LARGE - pos, CHUNK)
                start = pos // CHUNK % 256
                data = blob.read(size)
                require(data == pattern[start:start + size], f'Stored BLOB mismatch at {pos}')
                checksum.update(data)
    return checksum.hexdigest()


def measure_blob(probe, dll, folder, arch, operation, enabled):
    result = subprocess.run([str(probe), str(dll), operation, str(enabled)], cwd=folder,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    output = result.stdout.decode('utf-8', errors='replace').strip()
    bits = 32 if arch == 'x86' else 64
    match = re.fullmatch(rf'PASS {bits} {operation} {enabled} {LARGE} {CHUNK} ([0-9]+) ([0-9]+)', output)
    require(result.returncode == 0 and match, f'{arch} {operation} exited {result.returncode}: {output}')
    before, after = map(int, match.groups())
    require(0 < before <= after, f'Invalid peak working set {before} -> {after}')
    return before, after


def blob_memory(root, log, files):
    """Measure 24 fresh processes. Keep the last four databases and every peak sample."""
    require(hasattr(sqlite3.Connection, 'blobopen'), 'Python 3.11+ with sqlite3.blobopen is required')
    peaks = {}
    with (log / 'peaks.csv').open('x', encoding='ascii', newline='', buffering=1) as stream:
        report = csv.writer(stream)
        report.writerow(('arch', 'trial', 'incremental', 'operation', 'before_bytes', 'peak_bytes',
                         'growth_bytes', 'payload_sha256', 'database_sha256'))
        for arch in ('x86', 'x64'):
            relative = f'{arch}/blob-memory.exe'
            probe = HERE / relative
            require(digest(probe) == files[relative], f'Unexpected {arch} memory client')
            dll = root / arch / DLL
            print('Memory client', arch, files[relative], 'DLL', digest(dll))
            for trial, order in enumerate(((0, 1), (1, 0), (0, 1)), start=1):
                for enabled in order:
                    with tempfile.TemporaryDirectory(dir=log) as tmp:
                        folder = Path(tmp)
                        dbfile = folder / 'peak.db'
                        with closing(sqlite3.connect(dbfile)) as db:
                            db.executescript('CREATE TABLE files(payload BLOB, id INTEGER PRIMARY KEY);'
                                             'INSERT INTO files VALUES(NULL,1);')
                        for operation in ('write', 'read'):
                            before, after = measure_blob(probe, dll, folder, arch, operation, enabled)
                            if operation == 'write':
                                payload = blob_readback(dbfile)
                                checksum = digest(dbfile)
                            else:
                                require(digest(dbfile) == checksum, 'Read changed the BLOB database')
                            growth = after - before
                            peaks.setdefault((arch, operation, enabled), []).append(growth)
                            report.writerow((arch, trial, enabled, operation, before, after, growth,
                                             payload, checksum))
                            print(arch, trial, enabled, operation, 'peak growth bytes', growth, flush=True)
                        if trial == 3:
                            retained = log / f'{arch}-incremental-{enabled}.db'
                            shutil.copyfile(dbfile, retained)
                            require(digest(retained) == checksum, 'BLOB evidence copy changed')
    failures = []
    for arch in ('x86', 'x64'):
        for operation in ('write', 'read'):
            off, on = (median(peaks[arch, operation, enabled]) for enabled in (0, 1))
            print(arch, operation, 'median peak growth bytes, off', off, 'on', on)
            if on >= off:
                failures.append((arch, operation))
    require(not failures, f'No peak reduction for {failures}')


def run(args, log):
    manifest(args.package, args.manifest)
    info = (args.package / 'build-info.txt').read_text(encoding='utf-8').splitlines()
    require({'target=windows-x86', 'mode=local', 'sqlite_source=bundled', 'tree=clean'} <= set(info),
            'Wrong package configuration')
    revision, = [line[7:] for line in info if line.startswith('commit=')]
    require(re.fullmatch('[0-9a-f]{40}', revision), 'Invalid package revision')
    require(args.probe.name == PROBE and digest(args.probe) == args.probe_sha256, 'Wrong x86 probe')
    print('Build', revision, 'DLL', digest(args.package / DLL), 'probe', args.probe_sha256)
    if args.wine:
        require(os.environ.get('WINEARCH') == 'win32' and os.path.isabs(os.environ.get('WINEPREFIX', '')),
                'Set an isolated win32 WINEPREFIX')
        print('Wine x86')
    else:
        print('Windows', sys.getwindowsversion().build)
    routes = ['direct-W']
    if args.manager:
        routes += ['manager-W', 'manager-A']
    failures = []
    with tempfile.TemporaryDirectory(prefix='cis-x86-') as tmp:
        for route in routes:
            for step in (0, 1):
                try:
                    case(args, log, Path(tmp).resolve(), route, step)
                except Exception:
                    traceback.print_exc()
                    failures.append(f'{route}-{step}')
    manifest(args.package, args.manifest)
    require(not failures, f'Failed cases {failures}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', required=True, type=Path)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--probe', type=Path, default=HERE / PROBE)
    parser.add_argument('--probe-sha256', required=True)
    parser.add_argument('--manager', action='store_true',
                        help='Also use a new volatile HKCU subtree as the x86 client process registry view')
    if sys.platform != 'win32':
        parser.add_argument('--wine', type=Path, required=True)
    else:
        parser.set_defaults(wine=None)
    args = parser.parse_args()
    log = HERE / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log.mkdir(parents=True)
    path = log / 'abi-x86.log'
    print('Log', path, flush=True)
    label = 'Windows x86 ' + ('direct and manager' if args.manager else 'direct')
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                run(args, log)
            except Exception:
                traceback.print_exc()
                result = 'FAIL ' + label
            else:
                result = 'PASS ' + label
            print(result)
    print(result)
    return int(result.startswith('FAIL'))


if __name__ == '__main__':
    sys.exit(main())
