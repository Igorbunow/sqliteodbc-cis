"""Check metadata policies against a disposable FTS5 database and a temporary DSN."""
import argparse
import ctypes as C
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from test_cursor_values import CursorAPI, DRIVER, WIN, require
from test_engine_options import digest, fields
from test_international import profile
from test_virtual_catalog import SHADOWS, catalog, cursor_checks, grants

DEFAULTS = dict(ParameterMetadata='Auto', SchemaRefresh='Prepare', CatalogObjects='Filtered', MetadataCache='Off')
OTHER = dict(ParameterMetadata='Legacy', SchemaRefresh='Legacy', CatalogObjects='All', MetadataCache='Auto')


def listing(api, lib, db, shadows):
    for name, width, last in [('Tables', 5, None), ('Columns', 18, '%')]:
        rows = catalog(api, lib, db, name, width, (None, '', '%', last))
        tables = {r[2] for r in rows}
        require('Search' in tables and (tables & SHADOWS) == shadows, f'{name} {tables}')
    return tables


def completed(api, expected):
    values = [pair for pair in api.completed.split(';') if pair.partition('=')[0] in DEFAULTS]
    require(sorted(values) == sorted(f'{k}={v}' for k, v in expected.items()), f'Replayed {values}')


def policy(api, lib, base):
    with api.opened(base) as db:
        completed(api, DEFAULTS)
        api.sql(db, 'CREATE TABLE Parts_data(id INTEGER PRIMARY KEY, value TEXT)')
        api.sql(db, 'CREATE VIRTUAL TABLE Search USING fts5(body)')
        api.sql(db, "INSERT INTO Search VALUES('resistor')")
        api.sql(db, 'ANALYZE')
        require('sqlite_stat1' not in listing(api, lib, db, set()), 'Exposed statistics')
    with api.opened(base + fields({key: 'unexpected' for key in DEFAULTS})) as db:
        completed(api, DEFAULTS)
        listing(api, lib, db, set())
    with api.opened(base + fields(OTHER).lower()) as db:
        completed(api, OTHER)
        require('sqlite_stat1' in listing(api, lib, db, SHADOWS), 'Missing statistics')
        rights = catalog(api, lib, db, 'TablePrivileges', 7, (None, '', '%'))
        require({r[5] for r in rights if r[2] in SHADOWS} == {'SELECT'}, 'Shadow privileges')
        cursor_checks(api, db)
    with api.opened(base + 'MetadataCache=Auto;ExactShadowTables=1;') as db:
        listing(api, lib, db, set())
        require(catalog(api, lib, db, 'Tables', 5, (None, '', r'Search\_data', None)), 'Exact match')
        with api.opened(base) as peer:
            api.sql(peer, 'DROP TABLE Search')
            api.sql(peer, 'CREATE TABLE Search_data(v)')
            names = {r[2] for r in catalog(api, lib, db, 'Tables', 5, (None, '', '%', None))}
            require('Search_data' in names, 'Stale classification after peer DDL')
            api.sql(peer, 'DROP TABLE Search_data')
            api.sql(peer, 'CREATE VIRTUAL TABLE Search USING fts5(body)')
        listing(api, lib, db, set())
        api.sql(db, 'BEGIN')
        api.sql(db, 'DROP TABLE Search')
        api.sql(db, 'CREATE TABLE Search_data(v)')
        require(catalog(api, lib, db, 'Tables', 5, (None, '', 'Search%', None)), 'DDL inside transaction')
        api.sql(db, 'ROLLBACK')
        listing(api, lib, db, set())
        api.sql(db, "ATTACH ':memory:' AS extra")
        listing(api, lib, db, set())
        api.sql(db, 'DETACH extra')
        listing(api, lib, db, set())


def probes(api, lib, base, folder):
    # Windows reads trace paths only from a stored DSN. Keep the station trace-free.
    for cache, refresh, scans, prepares in [('Off', 'Prepare', 3, 1), ('Auto', 'Legacy', 2, 0)]:
        path = folder / (cache + '.log')
        with api.opened(base + f'Tracefile={path};MetadataCache={cache};SchemaRefresh={refresh};') as db:
            for i in range(3):
                if i == 2:
                    api.sql(db, 'SELECT 1', 1)
                catalog(api, lib, db, 'Tables', 5, (None, '', '%', None))
            with api.handle(3, db) as st:
                api.ok(api.prepare(st, api.inbuf('SELECT * FROM Parts_data'), -3), 'Prepare')
        trace = path.read_text()
        require(trace.count('PRAGMA "main".table_list;') == scans, f'{cache} classification count')
        require(trace.count('PRAGMA table_info(sqlite_master);') == prepares, f'{refresh} schema checks')


def profiles(api, lib, dll, path, folder):
    with profile(folder, dll, path) as name:
        def save(values):
            if WIN:
                from test_windows_odbc import ODBC_INI
                import winreg
                change = C.WinDLL(str(dll)).ConfigDSN
                change.argtypes = [C.c_void_p, C.c_ushort, C.c_char_p, C.c_char_p]
                attrs = f'DSN={name}\0' + fields(values).replace(';', '\0') + '\0'
                require(change(None, 2, DRIVER.encode(), attrs.encode()), 'Silent DSN update')
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                    for k, v in values.items():
                        require(winreg.QueryValueEx(key, k)[0] == v, f'Saved {k}')
            else:
                write = C.CDLL('libodbcinst.so.2').SQLWritePrivateProfileString
                write.argtypes = [C.c_char_p] * 4
                for k, v in values.items():
                    require(write(name.encode(), k.encode(), v.encode(), os.fsencode(os.environ['ODBCINI'])),
                            f'Saved {k}')

        save(OTHER)
        with api.opened(name, login=True) as db:
            listing(api, lib, db, SHADOWS)
        with api.opened(f'DSN={name};') as db:
            completed(api, {})
            listing(api, lib, db, SHADOWS)
            replay = api.completed
        with api.opened(f'DSN={name};' + fields(DEFAULTS)) as db:
            completed(api, DEFAULTS)
            listing(api, lib, db, set())
        save(DEFAULTS)
        with api.opened(replay) as db:
            listing(api, lib, db, set())
        # Access policies must still be evaluated when classification is bypassed.
        if not WIN:
            save(grants(('main', 'Parts_data', 'SELECT')))
            with api.opened(f'DSN={name};CatalogObjects=All;MetadataCache=Auto;') as db:
                rows = catalog(api, lib, db, 'Tables', 5, (None, '', '%', None))
                require({r[2] for r in rows} == {'Parts_data'}, 'Access rules bypassed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, required=True)
    parser.add_argument('--direct-only', action='store_true', help='Skip manager routes, e.g. under Wine')
    parser.add_argument('--dialogs', action='store_true', help='Also exercise the Windows setup and prompt')
    args = parser.parse_args()
    dll = args.library.resolve(strict=True)
    print('Driver SHA256', digest(dll), flush=True)
    direct = C.WinDLL(str(dll)) if WIN else C.CDLL(str(dll))
    routes = [(direct, 'W', 'directW')]
    if not args.direct_only:
        dm = C.WinDLL('odbc32.dll') if WIN else C.CDLL('libodbc.so.2')
        routes += [(dm, 'W', 'managerW'), (dm, 'A', 'managerA')]
    for lib, mode, route in routes:
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = folder / 'metadata.db'
            api = CursorAPI(lib, mode, lib is direct)
            base = f'Driver={{{DRIVER if WIN else dll}}};Database={path};'
            policy(api, lib, base)
            if lib is direct and not WIN:
                probes(api, lib, base, folder)
            if route == ("directW" if WIN else "managerW"):
                profiles(api, lib, dll, path, folder)
            print('PASS metadata', route, flush=True)
    if args.dialogs:
        require(WIN, 'Windows dialogs require Windows')
        from test_windows_compatibility import exercise
        with TemporaryDirectory() as tmp:
            exercise(Path(tmp), dll)
        print('PASS metadata dialogs')


if __name__ == '__main__':
    main()
