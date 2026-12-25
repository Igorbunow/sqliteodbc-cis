"""Check exact-name opt-in and cursor restrictions on disposable FTS5 tables."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import traceback

from test_catalog_state import CursorAPI, DRIVER, L, P, ROOT, S, U, WIN, function, require

OPTION = 'ExactShadowTables'
SHADOWS = {'Search_' + suffix for suffix in ('data', 'idx', 'content', 'docsize', 'config')}


def catalog(api, lib, db, name, width, fields, extra=(), identifiers=False, maximum=0):
    with api.handle(3, db) as st:
        if maximum:
            api.ok(api.setattr(st, 1, P(maximum), 0), "SQL_ATTR_MAX_ROWS")
        if identifiers:
            api.ok(api.setattr(st, 10014, P(1), 0), 'SQL_ATTR_METADATA_ID')
        pairs = [arg for value in fields for arg in
                 ((api.inbuf(value), -3) if value is not None else (None, 0))]
        if name == 'SpecialColumns':
            rc = api.special(st, 1, *pairs, 2, 1)
        else:
            fn = function(lib, 'SQL' + name + api.mode, *((P, S)*len(fields)), *((U,)*len(extra)))
            rc = fn(st, *pairs, *extra)
        api.ok(rc, f'{name} {fields}')
        return api.rows(st, width)


def multifile_catalogs(api, lib, db, full):
    def rows(kind, cat, name='%', arg=None, schema='', identifiers=False, maximum=0):
        width = {'Tables': 5, 'Columns': 18, 'TablePrivileges': 7, 'ColumnPrivileges': 8,
                 'PrimaryKeys': 6, 'Statistics': 13}[kind]
        fields = (cat, schema, name)
        if kind in ('Tables', 'Columns', 'ColumnPrivileges'):
            fields += (arg,)
        return catalog(api, lib, db, kind, width, fields, extra=(1, 1) if kind == 'Statistics' else (),
                       identifiers=identifiers, maximum=maximum)

    names = [r[0] for r in rows('Tables', '%', '')]
    require(names == ['inv', 'main', 'ref'], f'Catalog names {names}')
    expected = [('inv', 'Parts'), ('main', 'Parts'), ('ref', 'Parts')]
    data = rows('Tables', None, 'Parts')
    require([(r[0], r[2]) for r in data] == expected, f'Missing namesakes {data}')
    cols = rows('Columns', None, 'Parts', '%')
    require([(r[0], r[3], r[16]) for r in cols] ==
            [('inv', 'item', '1'), ('inv', 'extended', '2'), ('main', 'price', '1'),
             ('main', 'id', '2'), ('ref', 'code', '1')], f'Mixed columns {cols}')
    if not full:
        return
    api.sql(db, 'CREATE TEMP VIEW Parts AS SELECT qty FROM inv.Stock')
    require([r[0] for r in rows('Tables', None, 'Parts')] == ['inv', 'main', 'ref', 'temp'],
            'TEMP namesake or type order')
    require([(r[0], r[3]) for r in rows('Columns', 'temp', 'Parts', None)] == [('temp', 'qty')],
            'Wrong TEMP columns')
    require([r[0] for r in rows('Tables', 'i_v', 'Parts')] == ['inv'], 'Catalog pattern')
    require([r[0] for r in rows('Tables', 'r%', 'Parts')] == ['ref'], 'Catalog prefix')
    require([r[0] for r in rows('Tables', '%', 'Parts', "'VIEW'")] == ['temp'], 'View filter')
    require([r[0] for r in rows('Tables', '%', 'Parts', 'TABLE', maximum=2)] == ['inv', 'main'],
            'Limit after sorting')
    require(rows('Tables', None, 'Parts', schema='other') == [], 'Unexpected schema')
    for none in ('', 'missing'):
        require(not rows('Tables', none, 'Parts') and not rows('Columns', none, 'Parts', '%'),
                'Empty or unknown catalog')
    require(not rows('Columns', 'i_v', 'Parts', '%'), 'SQLColumns takes an exact catalog')
    require([r[3] for r in rows('Columns', '"INV"', '"Parts"', '"extended"', identifiers=True)]
            == ['extended'], 'Identifier lookup')
    require(not rows('Tables', 'i_v', 'Parts', identifiers=True), 'Literal catalog identifier')
    require([r[3] for r in rows('PrimaryKeys', 'ref', 'Parts')] == ['code'], 'Qualified primary key')
    require(not rows('PrimaryKeys', '', 'Parts'), 'Empty key catalog')
    require([r[0] for r in rows('PrimaryKeys', None, 'OnlyRef')] == ['ref'], 'Unqualified key')
    require([r[8] for r in rows('Statistics', 'ref', 'Parts')] == ['code'], 'Qualified index')
    require([r[5] for r in rows('TablePrivileges', 'inv', 'Parts')] == ['SELECT'], 'RO privileges')
    require('UPDATE' in [r[5] for r in rows('TablePrivileges', None, 'Parts') if r[0] == 'main'],
            'Missing main privilege')
    require([(r[3], r[6]) for r in rows('ColumnPrivileges', 'ref', 'Parts', '%')] ==
            [('code', 'SELECT')], 'Column privileges')
    for kind in ('Tables', 'Columns', 'TablePrivileges'):
        data = rows(kind, None, 'Search%', '%' if kind == 'Columns' else None)
        found = {(r[0], r[2]) for r in data}
        require(found == {('inv', 'Search'), ('main', 'Search_data')}, f'{kind} shadows: {found}')


def check_schema(api, lib, db, schema, enabled):
    def rows(fn, width, name, *rest, extra=(), identifiers=False):
        return catalog(api, lib, db, fn, width, (schema, '', name, *rest), extra, identifiers)

    for fn, width, tail in [('Tables', 5, (None,)), ('Columns', 18, ('%',)), ('TablePrivileges', 7, ())]:
        for pattern in ('%', 'Sea%', 'Search_data', r'Search\_%'):
            data = rows(fn, width, pattern, *tail)
            names = {r[2] for r in data}
            require(not names & SHADOWS, f'{schema} {fn} {pattern} leaked {names & SHADOWS}')
            if pattern in ('%', 'Sea%'):
                require('Search' in names, f'Missing virtual table in {fn}')
            if pattern == '%' and fn == 'Tables':
                require(('Search', 'TABLE') in {(r[2], r[3]) for r in data}, 'Virtual table type')
        for identifiers, exact in [(False, r'search\_data'), (True, 'SEARCH_DATA')]:
            args = ('id',) if identifiers and fn == 'Columns' else tail
            data = rows(fn, width, exact, *args, identifiers=identifiers)
            require({r[2] for r in data} == ({'Search_data'} if enabled else set()),
                    f'{schema} {fn} {exact} enabled={enabled}: {data}')
            if enabled and fn == 'TablePrivileges':
                require([r[5] for r in data] == ['SELECT'], 'Shadow table privileges')
    require([r[3] for r in rows('Columns', 18, 'Search', '%')] == ['body'], 'Hidden FTS columns')
    priv = rows('ColumnPrivileges', 8, 'Search_data', '%')
    require({(r[3], r[6]) for r in priv} == ({('id', 'SELECT'), ('block', 'SELECT')} if enabled else set()),
            f'Column privileges {priv}')
    for fn, width, index, extra in [('PrimaryKeys', 6, 3, ()), ('Statistics', 13, 8, (1, 1))]:
        data = rows(fn, width, 'Search_data', extra=extra)
        require([r[index] for r in data] == (['id'] if enabled else []), f'{fn} {data}')
    for name in ('Search', 'Search_data'):
        require(not rows('SpecialColumns', 8, name), f'Unexpected best row identifier for {name}')


def cursor_checks(api, db):
    for table, expected in [('Parts_data', 2), ('Search_data', 0)]:
        with api.handle(3, db) as st:
            api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
            api.ok(api.setattr(st, 7, P(4), 0), 'Value concurrency')
            api.query(st, 'SELECT * FROM main.' + table)
            attr = L(-1)
            api.ok(api.attr3(st, 1, 10, None, 0, None, C.byref(attr)), 'SQL_DESC_UPDATABLE')
            require(attr.value == expected, f'{table} updatable {attr.value}')
            if not expected:
                api.ok(api.fetch(st), 'Direct read')
                for op in (2, 3, 4):
                    api.expect_state(st, api.pos(st, 1, op, 0), 'HYC00')
                api.expect_state(st, api.bulk(st, 4), 'HYC00')
    api.sql(db, "SELECT count(*) FROM Search WHERE Search MATCH 'resistor'", 1)
    api.sql(db, "INSERT INTO Search(Search) VALUES('integrity-check')")


def exercise(api, lib, db, enabled, qualified):
    api.sql(db, 'CREATE TABLE Parts_data(id INTEGER PRIMARY KEY, v TEXT, g AS (length(v)))')
    api.sql(db, 'CREATE UNIQUE INDEX partial_v ON Parts_data(v) WHERE v IS NOT NULL')
    api.sql(db, 'CREATE VIRTUAL TABLE Search USING fts5(body)')
    api.sql(db, "INSERT INTO Search VALUES('resistor')")
    api.sql(db, "SELECT count(*) FROM pragma_table_list WHERE type='shadow'", 5)
    check_schema(api, lib, db, 'main' if qualified else None, enabled)
    cols = catalog(api, lib, db, 'Columns', 18, (None, '', '%', '%'))
    require([r[3] for r in cols if r[2] == 'Parts_data'] == ['id', 'v', 'g'], 'Generated column')
    api.sql(db, 'CREATE TABLE links(ref REFERENCES Search_data(id), part REFERENCES Parts_data(id))')
    for parent in (None, 'Search_data'):
        keys = catalog(api, lib, db, 'ForeignKeys', 14, (None, '', parent, None, '', 'links'))
        expected = {'Parts_data'} if parent is None else ({parent} if enabled else set())
        require({r[2] for r in keys} == expected, f'Foreign keys {keys}')
    if api.direct:
        cursor_checks(api, db)
    if qualified:
        api.sql(db, "ATTACH ':memory:' AS aux")
        api.sql(db, 'CREATE VIRTUAL TABLE aux.Search USING fts5(body)')
        api.sql(db, 'CREATE TEMP TABLE Search_data(other INTEGER PRIMARY KEY)')
        check_schema(api, lib, db, 'aux', enabled)
        for schema in (None, 'temp'):
            keys = catalog(api, lib, db, 'PrimaryKeys', 6, (schema, '', 'Search_data'))
            require([r[3] for r in keys] == ['other'], f'Ordinary TEMP namesake {keys}')
        api.sql(db, 'DROP TABLE temp.Search_data')
        api.sql(db, 'CREATE VIRTUAL TABLE temp.Search USING fts5(body)')
        check_schema(api, lib, db, 'temp', enabled)


def peer_schema(api, lib, settings):
    with api.opened(settings) as writer, api.opened(settings) as reader:
        api.sql(reader, 'CREATE TABLE baseline(x)')
        api.sql(writer, 'CREATE TABLE sample(id INTEGER PRIMARY KEY)')
        api.sql(writer, 'BEGIN')
        try:
            api.sql(writer, 'ALTER TABLE sample RENAME TO changed')
            keys = catalog(api, lib, reader, 'PrimaryKeys', 6, (None, None, 'sample'))
            require([row[3] for row in keys] == ['id'], f'Committed key missing: {keys}')
        finally:
            api.sql(writer, 'ROLLBACK')


def dsn_checks(dm, dll, folder, automatic, note):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import dialog

    api = CursorAPI(dm, 'W', False)
    path = folder / 'shadow.db'
    with api.opened(f'Driver={{{DRIVER}}};Database={path};') as db:
        api.sql(db, 'CREATE VIRTUAL TABLE Search USING fts5(body)')

    def visible(db, enabled):
        data = catalog(api, dm, db, 'Tables', 5, (None, '', r'Search\_data', None))
        require([r[2] for r in data] == (['Search_data'] if enabled else []), f'DSN enabled={enabled}: {data}')

    with user_dsn(reg, path, dll, 0, 0, 1) as name:
        note('Temporary User DSN', name)
        with api.opened(f'DSN={name};') as db:
            visible(db, False)
            replay = api.completed
            require(OPTION not in replay, 'Inherited default frozen in replay')
        for enabled in (1, 0):
            if automatic:
                change = C.WinDLL('odbccp32').SQLConfigDataSource
                change.argtypes = [P, U, C.c_char_p, C.c_char_p]
                change.restype = C.c_int
                fields = f'DSN={name}\0{OPTION}={enabled}\0\0'.encode('ascii')
                require(change(None, 2, DRIVER.encode('ascii'), fields), 'Configure temporary DSN')
            else:
                action = '1/2. Verify unchecked, then check' if enabled else '2/2. Verify checked, then uncheck'
                dialog(name, f'{name}\nAdvanced. {action} "Allow shadow metadata by exact name". '
                             'Leave all other settings unchanged. Click OK.', True, OPTION)
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                require(reg.QueryValueEx(key, OPTION)[0] == str(enabled), 'Saved option')
            with api.opened(name, login=True) as db:
                visible(db, enabled)
            with api.opened(replay) as db:
                visible(db, enabled)
            with api.opened(f'DSN={name};{OPTION}={1-enabled};') as db:
                visible(db, not enabled)
            note('PASS saved setting, SQLConnect, replay and override', enabled)
    note('PASS', 'ConfigDSN' if automatic else 'GUI', 'and temporary DSN cleanup')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package', required=True)
        parser.add_argument('--auto-dsn', action='store_true')
        args = parser.parse_args()
        dll = verified_driver(args.package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    for lib, mode, route in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        path = folder / (route + '.db')
        peer_schema(api, lib, f'Driver={{{DRIVER if WIN else dll}}};Database={path};')
        note('PASS primary key after peer DDL', route)
        for catalog_mode in ('Standard', 'Main'):
            for setting in (None, '1', '0', 'invalid'):
                note('Testing', route, catalog_mode, setting)
                options = f'Driver={{{DRIVER if WIN else dll}}};Database=:memory:;CatalogMode={catalog_mode};'
                enabled = setting == '1'
                with api.opened(options + ('' if setting is None else f'{OPTION}={setting};')) as db:
                    echoed = [v for v in api.completed.split(';') if v.startswith(OPTION + '=')]
                    require(echoed == ([] if setting is None else [f'{OPTION}={int(enabled)}']), f'Echo {echoed}')
                    exercise(api, lib, db, enabled, catalog_mode == 'Main')
            note('PASS', route, catalog_mode, 'default, on, off and invalid')
    if WIN:
        dsn_checks(dm, dll, folder, args.auto_dsn, note)
    note('PASS virtual catalogs')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('virtual-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            if args[0] != 'Testing':
                print(*args, flush=True)

        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL virtual catalogs')
            sys.exit(1)
