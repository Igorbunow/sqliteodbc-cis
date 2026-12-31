"""Compare repeated SQLTablesW / SQLColumnsW scans on local and optional SMB copies."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
from tempfile import mkdtemp, TemporaryDirectory
from time import perf_counter_ns

from test_cursor_values import CursorAPI, require
from test_engine_options import digest
from test_virtual_catalog import catalog


def filesystem(root):
    """Check the actual mount before creating anything under a requested share."""
    require(root.is_dir(), 'Choose an existing test directory')
    return subprocess.check_output(
        ['findmnt', '-rn', '-o', 'FSTYPE', '-T', str(root)], text=True).strip()


def fixture(path, groups):
    columns = set()
    with closing(sqlite3.connect(path)) as db:
        with db:
            for i in range(groups):
                table, search = f'Part{i:02}', f'Search{i:02}'
                db.execute(f'CREATE TABLE {table}(id INTEGER PRIMARY KEY, descr TEXT)')
                db.execute(f'CREATE VIRTUAL TABLE {search} USING fts5(body)')
                columns.update([(table, 'id'), (table, 'descr'), (search, 'body')])
            db.execute('ANALYZE')
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Fixture integrity')
        shadows = db.execute("SELECT count(*) FROM pragma_table_list WHERE type='shadow'").fetchone()[0]
        require(shadows == groups * 5, 'Expected five FTS5 shadow tables per group')
    return columns


@contextmanager
def smb_copy(root, source):
    # Own a unique directory. Never remove other files, even after an error.
    directory = Path(mkdtemp(prefix='cis-metadata-', dir=root))
    target = directory / 'catalog.db'
    try:
        output = target.open('xb')
        try:
            with output:
                output.write(source.read_bytes())
            yield target
        finally:
            target.unlink()
    finally:
        directory.rmdir()


def scan(api, manager, db):
    start = perf_counter_ns()
    tables = catalog(api, manager, db, 'Tables', 5, (None, '', '%', None))
    split = perf_counter_ns()
    columns = catalog(api, manager, db, 'Columns', 18, (None, '', '%', '%'))
    end = perf_counter_ns()
    return ((split - start) / 1e6, (end - split) / 1e6, (end - start) / 1e6), (tables, columns)


def baseline(api, manager, connection, expected):
    with api.opened(connection + 'MetadataCache=Off;') as db:
        _, result = scan(api, manager, db)
    tables, columns = result
    names = {name for name, _ in expected}
    require(len(tables) == len(names) and {row[2] for row in tables} == names, 'Unexpected table list')
    require(len(columns) == len(expected) and {row[2:4] for row in columns} == expected,
            'Unexpected column list')
    return result


def check_scans(api, manager, connection, reference, folder, label):
    # Local tracing is a separate run. Never time a trace or count it as network traffic.
    for mode, wanted in [('Off', 6), ('Auto', 2)]:
        path = folder / f'{label}-{mode}.log'
        with api.opened(connection + f'MetadataCache={mode};Tracefile={path};') as db:
            for i in range(3):
                if i == 2:
                    api.sql(db, 'SELECT 1', 1)
                _, result = scan(api, manager, db)
                require(result == reference, f'{label} {mode} trace result changed')
        count = path.read_text().count('PRAGMA "main".table_list;')
        require(count == wanted, f'{label} {mode} expected {wanted} classifications, got {count}')
        print(label, mode, 'classifications', count, 'in 6 calls with one intervening SELECT')


def measure(api, manager, connection, reference, label, rounds, repeats):
    samples = {'Off': [], 'Auto': []}
    first = {'Off': [], 'Auto': []}
    for i in range(rounds):
        # Alternate the order. Separate the first pair on each new connection.
        for mode in (('Auto', 'Off') if i % 2 else ('Off', 'Auto')):
            with api.opened(connection + f'MetadataCache={mode};') as db:
                require(f'MetadataCache={mode}' in api.completed.split(';'), 'Cache option missing')
                times = []
                for j in range(repeats + 1):
                    elapsed, result = scan(api, manager, db)
                    require(result == reference, f'{label} {mode} catalog changed in round {i + 1}')
                    if j:
                        times.append(elapsed)
                    else:
                        first[mode].append(elapsed[2])
                samples[mode].append(tuple(map(median, zip(*times))))
        print(label, 'round', i + 1, 'ms/pair',
              *(f'{m}={values[-1][2]:.3f}' for m, values in samples.items()), flush=True)
    for mode in samples:
        warm = [row[2] for row in samples[mode]]
        for phase, series in [('first', first[mode]), ('warm', warm)]:
            print(label, mode, phase, 'ms/pair median/min/max',
                  *(f'{v:.3f}' for v in (median(series), min(series), max(series))))
    print(label, 'timed calls per mode', 2 * rounds * (repeats + 1),
          'including', rounds, 'first pairs and', rounds * repeats, 'warm pairs')
    for idx, part in enumerate(('Tables', 'Columns', 'pair')):
        wins = sum(auto[idx] < off[idx] for off, auto in zip(samples['Off'], samples['Auto']))
        print(label, part, 'median of round medians (ms)',
              *(f'{m}={median(row[idx] for row in values):.3f}' for m, values in samples.items()),
              f'Auto faster in {wins}/{rounds} rounds')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--local-root', type=Path, default=Path.cwd())
    parser.add_argument('--smb-root', type=Path, help='Opt in with a writable Linux CIFS directory')
    parser.add_argument('--groups', type=int, default=8, help='1 to 48 regular and FTS5 table pairs')
    parser.add_argument('--rounds', type=int, default=6, help='Even number of paired rounds')
    parser.add_argument('--repeats', type=int, default=5, help='Measured scan pairs per connection')
    args = parser.parse_args()
    require(1 <= args.groups <= 48, 'Use 1 to 48 groups within the cache limits')
    require(args.rounds >= 2 and args.rounds % 2 == 0 and args.repeats > 0,
            'Use a positive even round count and positive repeats')
    local = args.local_root.resolve(strict=True)
    smb = args.smb_root.resolve(strict=True) if args.smb_root else None
    dll = args.library.resolve(strict=True)
    for path in (dll, local, smb):
        require(not any(c in str(path) for c in ';{}\r\n'), 'Unsafe ODBC path delimiter')
    local_fs = filesystem(local)
    require(local_fs not in ('cifs', 'smb3', 'nfs', 'nfs4'), 'Choose a local reference directory')
    if smb:
        require(filesystem(smb) in ('cifs', 'smb3'), 'Expected a mounted SMB directory')
    manager = C.CDLL('libodbc.so.2')
    api = CursorAPI(manager, 'W', False)
    print('Driver SHA256', digest(dll), 'fixture SQLite', sqlite3.sqlite_version, 'local', local_fs)
    with TemporaryDirectory(prefix='cis-cache-', dir=local) as temp:
        folder = Path(temp)
        path = folder / 'catalog.db'
        expected = fixture(path, args.groups)
        original = digest(path)
        print('Fixture SHA256', original, 'groups', args.groups, 'rounds', args.rounds, 'repeats', args.repeats)

        def connection(file):
            return (f'Driver={{{dll}}};Database={file};ReadOnly=1;NoCreat=1;'
                    'SchemaRefresh=Prepare;CatalogObjects=Filtered;')

        reference = baseline(api, manager, connection(path), expected)

        def verify(file, label):
            require(digest(file) == original, f'{label} source mismatch')
            base = connection(file)
            check_scans(api, manager, base, reference, folder, label)
            measure(api, manager, base, reference, label, args.rounds, args.repeats)
            require(digest(file) == original, f'{label} source changed')

        verify(path, 'local')
        if smb:
            with smb_copy(smb, path) as target:
                verify(target, 'SMB')
    print('PASS metadata cache', 'local and SMB' if smb else 'local only')


if __name__ == '__main__':
    main()
