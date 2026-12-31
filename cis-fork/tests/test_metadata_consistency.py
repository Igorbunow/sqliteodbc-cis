"""Compare cached catalogs against uncached connections to a disposable database."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from test_cursor_values import CursorAPI, DRIVER, L, WIN, require
from test_engine_options import digest
from test_international import profile
from test_virtual_catalog import SHADOWS, catalog, cursor_checks, denied, grants

PREFIX = 'N' * 255
LEFT, RIGHT = PREFIX + 'L', PREFIX + 'R'
MODES = ('Off', 'Auto')
ROUTES = ('directW', 'managerW', 'managerANSI')
WIDTH = {'Tables': 5, 'Columns': 18, 'TablePrivileges': 7, 'ColumnPrivileges': 8, 'PrimaryKeys': 6}


class CatalogAPI(CursorAPI):
    def rows(self, st, width):
        # Include both tails beyond the shared 255-byte prefix.
        rows = []
        while True:
            rc = self.fetch(st)
            if rc == 100:
                return rows
            self.ok(rc, 'Catalog fetch')
            row = []
            for i in range(1, width + 1):
                value, size = C.create_string_buffer(4096), L()
                self.ok(self.getdata(st, i, 1, value, len(value), C.byref(size)), f'Catalog column {i}')
                require(size.value in (-1, len(value.value)), f'Unexpected length {size.value}')
                row.append(None if size.value == -1 else value.value.decode('ascii'))
            rows.append(tuple(row))


def fixture(api, db):
    for sql in (
        'CREATE TABLE Parts(id INTEGER PRIMARY KEY, price INTEGER, cost INTEGER)',
        'INSERT INTO Parts VALUES(1,11,22)',
        'CREATE VIEW PriceList AS SELECT id,price FROM Parts',
        'CREATE TABLE Parts_data(id INTEGER PRIMARY KEY, v TEXT)',
        'CREATE TABLE Part_1(x INTEGER)', 'CREATE TABLE PartX1(y REAL)',
        'CREATE TABLE "Part%2"(z INTEGER)',
        f'CREATE TABLE "{LEFT}"("{LEFT}" INTEGER PRIMARY KEY, "{RIGHT}" TEXT)',
        f'CREATE TABLE "{RIGHT}"(value REAL)',
        'CREATE VIRTUAL TABLE Search USING fts5(body)',
        "INSERT INTO Search VALUES('resistor')",
        'ANALYZE',
    ):
        api.sql(db, sql)


def snapshot(api, lib, db, all_objects, phase, attached=False):
    results = {}

    def query(kind, table, column='%', exact=False, cat='main', schema=''):
        args = (cat, schema, table)
        if kind == 'Tables':
            args += ('TABLE,VIEW' if api.nonnull else None,)
        elif kind in ('Columns', 'ColumnPrivileges'):
            args += (column,)
        rows = catalog(api, lib, db, kind, WIDTH[kind], args, identifiers=exact)
        results[kind, args, exact] = rows
        return rows

    tables = query('Tables', '%')
    columns = query('Columns', '%')
    rights = query('TablePrivileges', '%')
    names = {r[2] for r in tables}
    ordinary = phase == 'ordinary'
    shadows = {'Search_data'} if ordinary else SHADOWS if all_objects else set()
    for source in (tables, columns, rights):
        require({r[2] for r in source} & SHADOWS == shadows, f'{phase} shadows {shadows}')
    require({'Parts', 'PriceList', LEFT, RIGHT} <= names, f'{phase} missing objects')
    require(('Search' in names) != ordinary, f'{phase} stale FTS classification')
    require(('PriceList', 'VIEW') in [(r[2], r[3]) for r in tables], 'View type')
    regular = {r[5] for r in rights if r[2] == 'Parts_data'}
    expected = regular if ordinary else {'SELECT'} if all_objects else set()
    require('UPDATE' in regular and {r[5] for r in rights if r[2] == 'Search_data'} == expected,
            f'{phase} ordinary and shadow privileges')
    require([r[3] for r in columns if r[2] == 'Parts'] ==
            ['id', 'price', 'cost'] + (['extra'] if phase != 'initial' else []), f'{phase} stale columns')
    require([(r[3], r[4]) for r in columns if r[2] == LEFT] == [(LEFT, '4'), (RIGHT, '-10')],
            'Expected INTEGER and WLONGVARCHAR on the two long columns')
    for kind in ('Tables', 'Columns'):
        for pattern, expected in ((r'Part\_1', {'Part_1'}), ('Part_1', {'Part_1', 'PartX1'}),
                                  (r'Part\%2', {'Part%2'}), (LEFT, {LEFT})):
            rows = query(kind, pattern)
            require({r[2] for r in rows} == expected, f'{kind} pattern {pattern}')
        for cat, schema, table in ((None, None, None), ('', '', ''), (None, '', 'Parts')):
            if api.nonnull and None in (cat, schema, table):
                continue
            rows = query(kind, table, cat=cat, schema=schema)
            if table == 'Parts':
                require(rows and {r[2] for r in rows} == {'Parts'}, f'Unexpected {kind} names')
    if attached:
        aux = query('Columns', 'Parts', cat='aux')
        require([r[3] for r in aux] == ['code'], f'Unexpected attached columns {aux}')
    require([r[2] for r in query('Tables', 'Part_1', exact=True)] == ['Part_1'], 'Literal underscore')
    require([r[3] for r in query('Columns', LEFT, RIGHT, True)] == [RIGHT], 'Exact long column')
    require([r[3] for r in query('PrimaryKeys', LEFT)] == [LEFT], 'Long primary key')
    query('ColumnPrivileges', 'Parts')
    return results


def compare(left, right, label):
    require(left.keys() == right.keys(), label + ' catalog calls')
    for key in left:
        if left[key] != right[key]:
            raise AssertionError(f'{label} {key!r}: ordered rows differ ({len(left[key])}/{len(right[key])})')


def observe(api, lib, base, db, all_objects, phase, attached=False):
    with api.opened(base + 'MetadataCache=Off;') as fresh:
        if attached:
            attach(api, fresh)
        reference = snapshot(api, lib, fresh, all_objects, phase, attached)
        for name, handle in zip(MODES, db):
            for n in range(2):
                current = snapshot(api, lib, handle, all_objects, phase, attached)
                compare(reference, current, f'{phase} {name} scan {n+1}')


def attach(api, db):
    api.sql(db, "ATTACH ':memory:' AS aux")
    api.sql(db, 'CREATE TABLE aux.Parts(code TEXT PRIMARY KEY)')


@contextmanager
def reader(api, base, mode):
    settings = base + f'MetadataCache={mode};'
    with api.opened(settings) as db:
        for option in ('SchemaRefresh', 'CatalogObjects', 'MetadataCache'):
            value = next(s for s in settings.split(';') if s.startswith(option + '='))
            require(value in api.completed.split(';'), f'Not applied: {value}')
        yield db


def reprepare(api, lib, writer, db, refresh, alter):
    count = lib.SQLNumResultCols
    count.argtypes, count.restype = (C.c_void_p, C.c_void_p), C.c_short

    def describe(st):
        api.ok(api.prepare(st, api.inbuf('SELECT * FROM Parts'), -3), 'Prepare Parts')
        width = C.c_short()
        api.ok(count(st, C.byref(width)), 'SQLNumResultCols')
        return tuple(api.metadata(st, i + 1) for i in range(width.value))

    with api.handle(3, db[0]) as off, api.handle(3, db[1]) as auto:
        before = describe(off)
        require(len(before) == 3 and describe(auto) == before, 'Initial prepare')
        api.sql(writer, alter)
        after = describe(off)
        require(describe(auto) == after, 'Cached reprepare differs')
        updated = len(after) == 4 and after[:3] == before and after[3][0] == -10
        require(updated or (refresh == 'Legacy' and after == before), f'Reprepare {after}')
        for st in (off, auto):
            api.ok(api.execute(st), 'Execute Parts')
            width = C.c_short()
            api.ok(count(st, C.byref(width)), 'Executed width')
            require(width.value == 4, f'Executed width {width.value}')
            require(api.rows(st, 4) == [('1', '11', '22', None)], 'Executed values')
    return len(after)


@contextmanager
def access_profile(path, dll):
    # Access settings are trusted DSN attributes, never connection-string overrides.
    rules = grants(('main', 'Parts', 'SELECT,UPDATE'))
    rules.update(AccessControl='2', Access1SelectColumns='id,price', Access1UpdateColumns='price')
    with profile(path.parent, dll, path) as name:
        if WIN:
            import winreg
            from test_windows_odbc import ODBC_INI
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name,
                                0, winreg.KEY_SET_VALUE) as key:
                for field, value in rules.items():
                    winreg.SetValueEx(key, field, 0, winreg.REG_SZ, value)
        else:
            with (path.parent / '.odbc.ini').open('a', encoding='utf-8') as ini:
                for field, value in rules.items():
                    print(f'{field}={value}', file=ini)
        yield name


def restricted(api, lib, base):
    reference = None
    for mode in MODES:
        with reader(api, base, mode) as db:
            for _ in range(2):
                rows = {kind: catalog(api, lib, db, kind, WIDTH[kind], ('main', '', 'Parts', '%'))
                        for kind in ('Columns', 'ColumnPrivileges')}
                require([r[3] for r in rows['Columns']] == ['id', 'price'], 'Restricted columns')
                require({(r[3], r[6]) for r in rows['ColumnPrivileges']} ==
                        {('id', 'SELECT'), ('price', 'SELECT'), ('price', 'UPDATE')}, 'Column grants')
                if reference is None:
                    reference = rows
                compare(reference, rows, mode + ' restricted')
            for prepared in (False, True):
                denied(api, db, 'SELECT cost FROM Parts', prepared)
                denied(api, db, 'UPDATE Parts SET cost=7', prepared)
            api.sql(db, 'BEGIN')
            try:
                api.sql(db, 'UPDATE Parts SET price=price+1')
                api.sql(db, 'SELECT price FROM Parts', 12)
            finally:
                api.sql(db, 'ROLLBACK')
            api.sql(db, 'SELECT price FROM Parts', 11)


def exercise(api, lib, driver, dll, path, refresh, objects):
    base = (f'DRIVER={{{driver}}};Database={path};NoWCHAR=0;OEMCP=0;CatalogMode=Main;'
            f'SchemaRefresh={refresh};CatalogObjects={objects};')
    show = objects == 'All'
    alter = 'ALTER TABLE Parts ADD COLUMN extra TEXT'
    with reader(api, base, 'Off') as writer:
        fixture(api, writer)
        with reader(api, base, 'Off') as off, reader(api, base, 'Auto') as auto:
            db = off, auto

            def check(phase, attached=False):
                observe(api, lib, base, db, show, phase, attached)

            check('initial')
            for handle in db:
                cursor_checks(api, handle)
            api.sql(writer, 'BEGIN')
            api.sql(writer, alter)
            check('initial')
            api.sql(writer, 'ROLLBACK')
            check('initial')
            width = reprepare(api, lib, writer, db, refresh, alter)
            check('altered')
            # Do not run unrelated reader SQL between the warm scan and the next lookup.
            for drop, create, phase in (
                ('Search', 'CREATE TABLE Search_data(id INTEGER PRIMARY KEY)', 'ordinary'),
                ('Search_data', 'CREATE VIRTUAL TABLE Search USING fts5(body)', 'restored'),
            ):
                for sql in ('BEGIN', f'DROP TABLE {drop}', create, 'COMMIT'):
                    api.sql(writer, sql)
                check(phase)
            for end in ('ROLLBACK', 'COMMIT'):
                for handle in db:
                    api.sql(handle, 'BEGIN')
                check('restored')
                for handle in db:
                    api.sql(handle, end)
                check('restored')
            for handle in db:
                attach(api, handle)
            check('restored', True)
            for handle in db:
                api.sql(handle, 'DETACH aux')
                require(not catalog(api, lib, handle, 'Columns', 18, ('aux', '', 'Parts', '%')),
                        'Detached catalog still visible')
            check('restored')
    with reader(api, base, 'Off') as off, reader(api, base, 'Auto') as auto:
        observe(api, lib, base, (off, auto), show, 'restored')
    with access_profile(path, dll) as name:
        restricted(api, lib, f'DSN={name};SchemaRefresh={refresh};CatalogObjects={objects};')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as check_db:
        require(check_db.execute('SELECT * FROM Parts').fetchall() == [(1, 11, 22, None)], 'Final row')
    return width


def run(library, temp_dir=None, ansi_nonnull=False):
    dll = library.resolve(strict=True)
    if WIN:
        from test_windows_trace import registered_driver
        require(registered_driver().samefile(dll), 'Use the registered x64 driver for all three routes')
    print('Driver SHA256', digest(dll), flush=True)
    direct = C.WinDLL(str(dll)) if WIN else C.CDLL(str(dll))
    dm = C.WinDLL('odbc32.dll') if WIN else C.CDLL('libodbc.so.2')
    driver = DRIVER if WIN else str(dll)
    for route, lib, mode in zip(ROUTES, (direct, dm, dm), ('W', 'W', '')):
        api = CatalogAPI(lib, mode, lib is direct)
        api.nonnull = ansi_nonnull and mode == ''
        if api.nonnull:
            print('CONTROL ONLY managerANSI excluding NULL arguments (WineHQ #61162)', flush=True)
        for refresh in ('Prepare', 'Legacy'):
            for objects in ('Filtered', 'All'):
                print('Testing', route, refresh, objects, flush=True)
                with TemporaryDirectory(prefix='cis-meta-', dir=temp_dir) as folder:
                    path = Path(folder).resolve() / 'catalog.db'
                    require(str(path).isascii() and driver.isascii() and
                            not any(c in str(path) + driver for c in ';{}'), 'Use ASCII temporary and driver paths')
                    width = exercise(api, lib, driver, dll, path, refresh, objects)
                print('PASS', route, refresh, objects, 'Off/Auto reprepare width', width, flush=True)
    print('PASS metadata consistency 12 paired scenarios' +
          (' (managerANSI non-NULL control only)' if ansi_nonnull else ''), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', required=True, type=Path, help='Trusted driver library')
    parser.add_argument('--ansi-nonnull', action='store_true', help='Wine control only, omit NULL ANSI arguments')
    args = parser.parse_args()
    run(args.library, ansi_nonnull=args.ansi_nonnull)
