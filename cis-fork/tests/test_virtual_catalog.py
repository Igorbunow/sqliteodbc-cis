"""Check exact-name opt-in and cursor restrictions on disposable FTS5 tables."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import traceback

from test_engine_options import scalar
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


# Both platform suites use the same view definitions and result contract.
VIEW_SELECT = ('SELECT p.id AS PartID, p.price*s.qty AS Total, '
               'CAST(CASE WHEN p.id=1 THEN 9007199254740993 END AS BIGINT) AS Exact, '
               'CAST(NULL AS BIGINT) AS Missing FROM main.Parts p JOIN inv.Stock s USING(id)')
VIEW_PROFILE = {'ViewCount': '2', 'View1Name': 'PriceBook', 'View1SQL': VIEW_SELECT,
                'View1Types': 'AUTO,INTEGER,BIGINT,BIGINT', 'View2Name': 'Inventory',
                'View2SQL': 'SELECT qty FROM inv.Stock'}


# Disposable Access schema shared by the Windows editor and Linux package.
ACCESS_SCHEMA = """
CREATE TABLE Private(id INTEGER PRIMARY KEY);
INSERT INTO Private VALUES(41);
CREATE TABLE Target(id INTEGER PRIMARY KEY);
CREATE TABLE Queue(id INTEGER PRIMARY KEY);
CREATE TRIGGER audit AFTER INSERT ON Queue BEGIN INSERT INTO Private VALUES(new.id); END;
CREATE VIEW Summary AS SELECT price FROM Parts;
CREATE VIEW Withheld AS SELECT id FROM Private;
CREATE TABLE files(id INTEGER PRIMARY KEY, payload BLOB);
INSERT INTO files VALUES(1,x'ABCD');
CREATE TABLE Archive(id INTEGER PRIMARY KEY, payload BLOB);
INSERT INTO Archive VALUES(1,x'ABCD');
"""


def grants(*rules):
    profile = {'AccessControl': '1', 'AccessCount': str(len(rules))}
    for i, rule in enumerate(rules, 1):
        for suffix, value in zip(('Catalog', 'Table', 'Allow'), rule):
            profile[f'Access{i}{suffix}'] = value
    return profile


ACCESS_PROFILE = grants(('main', 'Parts', 'SELECT, UPDATE'), ('inv', 'Stock', 'SELECT,UPDATE'),
                        ('temp', 'PriceBook', 'SELECT'), ('main', 'Summary', 'SELECT'),
                        ('main', 'Withheld', 'SELECT'), ('main', 'Queue', 'INSERT'),
                        ('main', 'Target', 'INSERT'), ('main', 'files', 'SELECT,UPDATE,DELETE'),
                        ('main', 'Archive', 'SELECT'))


def denied(api, db, sql, prepared=False, state='42501'):
    with api.handle(3, db) as st:
        rc = (api.prepare if prepared else api.exec)(st, api.inbuf(sql), -3)
        if prepared and rc == 0:
            rc = api.execute(st)
        if rc == 0 and sql.startswith('SELECT'):
            rc = api.fetch(st)
        require(rc == -1, f'Expected refusal for {sql}, got {rc}')
        api.expect_state(st, rc, state)


def denied_blob(api, db, table):
    with api.handle(3, db) as st:
        sql = f'UPDATE {table} SET payload=? WHERE id=1'
        rc = api.prepare(st, api.inbuf(sql), -3)
        if rc == 0:
            buf, length, token = C.create_string_buffer(4), L(-104), P()
            api.ok(api.bindparam(st, 1, 1, -2, -4, 0, 0, buf, 4, C.byref(length)), 'Bind binary')
            rc = api.execute(st)
            if rc == 99:
                rc = api.paramdata(st, C.byref(token))
            if rc == 99:
                rc = api.putdata(st, buf, 4)
                if rc == 0:
                    rc = api.paramdata(st, C.byref(token))
        api.expect_state(st, rc, '42501')


def table_access(api, lib, db, full):
    require(scalar(api, db, 'SELECT Total FROM PriceBook') == '22', 'Permitted view join')
    denied(api, db, 'SELECT * FROM inv.Parts')
    denied(api, db, 'SELECT * FROM Inventory', True)
    denied(api, db, 'INSERT INTO Queue VALUES(2)')
    denied(api, db, 'DELETE FROM main.Parts', True)
    denied(api, db, 'UPDATE inv.Stock SET qty=0', state='25006')
    if not full:
        return
    from test_blob_read import forward, start
    from test_blob_write import send, UPDATE

    for sql in ('SELECT count(*) FROM Private', 'SELECT * FROM Withheld',
                'SELECT count(*) FROM Inventory', 'SELECT id FROM Private WHERE 0',
                'UPDATE Archive SET id=9', 'SELECT * FROM Target',
                'DROP TABLE Target', "ATTACH ':memory:' AS x", 'DETACH inv',
                'PRAGMA query_only=OFF', 'CREATE TEMP VIEW xx AS SELECT 1'):
        denied(api, db, sql)
    require(scalar(api, db, 'SELECT price FROM Summary') == '11', 'Permitted main view')
    expected = {('main', x) for x in ('Parts', 'Summary', 'files', 'Archive')}
    expected.update({('inv', 'Stock'), ('temp', 'PriceBook')})
    for fn, width, last in [('Tables', 5, None), ('Columns', 18, '%')]:
        rows = catalog(api, lib, db, fn, width, (None, '', '%', last))
        require({(r[0], r[2]) for r in rows} == expected, f'Access {fn} {rows}')
    rows = catalog(api, lib, db, 'TablePrivileges', 7, (None, '', '%'))
    rights = {(cat, obj, 'SELECT') for cat, obj in expected}
    rights.update({('main', 'Parts', 'UPDATE'), ('main', 'Queue', 'INSERT'),
                   ('main', 'Target', 'INSERT'), ('main', 'files', 'UPDATE'), ('main', 'files', 'DELETE')})
    require({(r[0], r[2], r[5]) for r in rows} == rights, f'Table grants {rows}')
    require(not catalog(api, lib, db, 'PrimaryKeys', 6, ('main', '', 'Private')), 'Hidden key')
    require(not catalog(api, lib, db, 'ColumnPrivileges', 8, ('main', '', 'Private', '%')), 'Hidden grants')
    denied_blob(api, db, 'Archive')
    require(scalar(api, db, 'SELECT hex(payload) FROM Archive') == 'ABCD', 'Denied BLOB write')
    api.sql(db, 'BEGIN')
    try:
        api.sql(db, 'UPDATE Parts SET price=14')
        require(scalar(api, db, 'SELECT Total FROM PriceBook') == '28', 'Allowed update')
        api.sql(db, 'INSERT INTO Target VALUES(1)')
        denied(api, db, 'INSERT OR REPLACE INTO Target VALUES(1)')
        with api.handle(3, db) as st:
            api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
            api.ok(api.setattr(st, 7, P(4), 0), 'Value concurrency')
            api.query(st, 'SELECT * FROM main.Archive')
            attr = L(-1)
            api.ok(api.attr3(st, 1, 10, None, 0, None, C.byref(attr)), 'Updatable')
            require(attr.value == 0, 'Read grant advertised as updatable')
            api.ok(api.fetch(st), 'Fetch protected row')
            api.expect_state(st, api.pos(st, 1, 3, 0), '42501')
        send(api, db, UPDATE, b'abcd')
        with forward(api, db) as st:
            start(api, st)
            api.read(st, 1, -2, (b'abcd', 4))
        api.sql(db, 'DELETE FROM files WHERE id=1')
        require(scalar(api, db, 'SELECT count(*) FROM files') == '0', 'Allowed delete')
    finally:
        api.sql(db, 'ROLLBACK')
    require(scalar(api, db, 'SELECT hex(payload) FROM files') == 'ABCD', 'Rollback BLOB')


COLUMN_SCHEMA = """
CREATE TABLE Items(id INTEGER PRIMARY KEY, title TEXT, price INTEGER, cost INTEGER, payload BLOB);
INSERT INTO Items VALUES(1,'R1',11,7,x'ABCD');
CREATE INDEX HiddenPrice ON Items(cost,price);
CREATE TABLE Names("Unit,code" INTEGER, "Part]ID" INTEGER, private INTEGER);
INSERT INTO Names VALUES(12,14,16);
CREATE VIEW Totals AS SELECT price+cost AS total FROM Items;
"""
COLUMN_PROFILE = dict(grants(('main', 'Parts', 'SELECT'), ('inv', 'Stock', 'SELECT'),
                             ('temp', 'PriceBook', 'SELECT'), ('main', 'Archive', 'SELECT'),
                             ('main', 'Names', 'SELECT'), ('main', 'Totals', 'SELECT'),
                             ('main', 'files', 'SELECT,UPDATE,DELETE'),
                             ('main', 'Items', 'SELECT,UPDATE')),
                      AccessControl='2', Access1SelectColumns='*', Access2SelectColumns='*',
                      Access3SelectColumns='Total', Access4SelectColumns='payload',
                      Access5SelectColumns='[Unit,code],[Part]]ID]', Access6SelectColumns='*',
                      Access7SelectColumns='id,payload', Access7UpdateColumns='payload',
                      Access8SelectColumns='id,title,price', Access8UpdateColumns='price')


def column_access(api, lib, db, full):
    require(scalar(api, db, 'SELECT count(*) FROM Items') == '1', 'COUNT grant')
    require(scalar(api, db, 'SELECT title FROM Items WHERE price=11') == 'R1', 'Allowed projection')
    denied(api, db, 'SELECT * FROM Items')
    denied(api, db, 'SELECT price FROM Items WHERE cost>0', True)
    denied(api, db, "UPDATE Items SET title='other'")
    api.sql(db, 'BEGIN')
    try:
        api.sql(db, 'UPDATE Items SET price=price+1 WHERE id=1')
        require(scalar(api, db, 'SELECT price FROM Items') == '12', 'Column update')
    finally:
        api.sql(db, 'ROLLBACK')
    if not full:
        return
    denied_blob(api, db, 'Items')
    require(scalar(api, db, 'SELECT Total FROM PriceBook') == '22', 'Partial view grant')
    require(scalar(api, db, 'SELECT "Unit,code"+"Part]ID" FROM Names') == '26', 'Quoted list')
    for sql in ('SELECT count(cost) FROM Items', 'SELECT 42 FROM Items ORDER BY cost',
                'SELECT cost+price FROM Items', 'UPDATE Items SET price=cost',
                'UPDATE Items SET cost=2', 'DELETE FROM Items', 'INSERT INTO Items(id) VALUES(2)',
                'SELECT rowid FROM Archive', 'SELECT private FROM Names', 'SELECT total FROM Totals',
                'SELECT * FROM PriceBook', 'SELECT Exact FROM PriceBook',
                'SELECT payload FROM Items WHERE rowid=1'):
        denied(api, db, sql)
    for name, names in [('Items', ['id', 'title', 'price']), ('Archive', ['payload']),
                        ('PriceBook', ['Total']), ('Totals', [])]:
        cat = 'temp' if name == 'PriceBook' else 'main'
        rows = catalog(api, lib, db, 'Columns', 18, (cat, '', name, '%'))
        require([r[3] for r in rows] == names, f'Column metadata {name} {rows}')
        if name == 'PriceBook':
            require(rows[0][16] == '2' and rows[0][4] == '4', 'View ordinal and type')
    rows = catalog(api, lib, db, 'ColumnPrivileges', 8, ('main', '', 'Items', '%'))
    require({(r[3], r[6]) for r in rows} ==
            {('id','SELECT'), ('title','SELECT'), ('price','SELECT'), ('price','UPDATE')}, f'Grants {rows}')
    require(not catalog(api, lib, db, 'PrimaryKeys', 6, ('main', '', 'Archive')), 'Denied key')
    require(not catalog(api, lib, db, 'SpecialColumns', 8, ('main', '', 'Archive')), 'Denied identity')
    require(not catalog(api, lib, db, 'Statistics', 13, ('main', '', 'Items'), (1, 1)), 'Partial index')
    with api.handle(3, db) as st:
        api.ok(api.setattr(st, 6, P(3), 0), 'Static cursor')
        api.ok(api.setattr(st, 7, P(4), 0), 'Value concurrency')
        api.query(st, 'SELECT id,title,price FROM Items')
        for index, value in enumerate((0, 0, 2), 1):
            attr = L(-1)
            api.ok(api.attr3(st, index, 10, None, 0, None, C.byref(attr)), 'Updatable')
            require(attr.value == value, f'Column {index} updatable {attr.value}')
    from test_blob_write import send, UPDATE
    api.sql(db, 'BEGIN')
    try:
        send(api, db, UPDATE, b'abcd')
        require(scalar(api, db, 'SELECT hex(payload) FROM files') == '61626364', 'Allowed BLOB')
    finally:
        api.sql(db, 'ROLLBACK')
    require(scalar(api, db, 'SELECT price FROM Items') == '11', 'Rollback')


def managed_views(api, lib, db, flat, full):
    def tables(name, kind=None, cat=None):
        return catalog(api, lib, db, 'Tables', 5, (cat, '', name, kind))

    def columns(cat, table, col='%'):
        return catalog(api, lib, db, 'Columns', 18, (cat, '', table, col))

    cat = None if flat else 'temp'
    kind = 'TABLE' if flat else 'VIEW'
    rows = tables('PriceBook', "'" + kind + "'")
    require([(r[0], r[2], r[3]) for r in rows] == [(cat, 'PriceBook', kind)], f'View listing {rows}')
    cols = columns(cat, 'PriceBook')
    require([(r[0], r[3], r[4]) for r in cols] ==
            [(cat, 'PartID', '4'), (cat, 'Total', '4'), (cat, 'Exact', '-5'), (cat, 'Missing', '-5')],
            f'View column types {cols}')
    require(columns(cat, 'PriceBook', 'Exact')[0][4] == '-5', 'Filtered column ordinal')
    for match, expected in [(0, []), (1, [('9007199254740993', None, '22')])]:
        with api.handle(3, db) as st:
            api.query(st, f'SELECT p.Exact AS n, p.Missing, p.Total FROM PriceBook p WHERE PartID={match}')
            for i, typ in enumerate((-5, -5, 4), 1):
                require(api.result_type(st, i)[0] == api.descriptor(st, i)[0] == typ,
                        f'View result and IRD mismatch at {i}')
            require(api.rows(st, 3) == expected, 'Empty, BIGINT or NULL view result')
    if not full:
        return
    api.sql(db, 'CREATE TEMP VIEW Other AS SELECT 1 AS n')
    require(not tables('PriceBook', 'VIEW' if flat else 'TABLE'), 'Wrong table type')
    if flat:
        require([r[2] for r in tables('%')] == ['Inventory', 'PriceBook'], 'Not a flat list')
        require([r[2] for r in tables('%', 'TABLE', '')] == ['Inventory', 'PriceBook'], 'Empty catalog')
        require(not tables('', cat='%') and not tables('%', cat='main'), 'Catalog leak')
        require(not columns('temp', 'PriceBook') and not columns(None, 'Parts'), 'Source columns')
        require(not catalog(api, lib, db, 'PrimaryKeys', 6, (None, '', 'Parts')), 'Source key')
        require(scalar(api, db, 'SELECT qty FROM inv.Stock') == '2', 'List changed SQL access')
    else:
        require(tables('Parts', 'TABLE', 'main') and tables('Other', 'VIEW', 'temp'), 'Catalogs hidden')
    privileges = catalog(api, lib, db, 'TablePrivileges', 7, (cat, '', 'PriceBook'))
    require([(r[0], r[5]) for r in privileges] == [(cat, 'SELECT')], f'View privileges {privileges}')
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf('SELECT * FROM temp.PriceBook WHERE PartID=?'), -3), 'Prepare')
        require([api.result_type(st, i)[0] for i in range(1, 5)] == [4, 4, -5, -5], 'Prepared star')
    with api.handle(3, db) as st:
        api.query(st, "SELECT 'text' AS Exact FROM PriceBook")
        require(api.result_type(st, 1)[0] != -5, 'Inferred by label')
    for sql in ['UPDATE PriceBook SET PartID=4', 'DROP VIEW temp.PriceBook',
                'CREATE TEMP TRIGGER change INSTEAD OF UPDATE ON PriceBook BEGIN SELECT 1; END']:
        with api.handle(3, db) as st:
            require(api.exec(st, api.inbuf(sql), -3) == -1, f'Unexpected change: {sql}')
    require(scalar(api, db, 'SELECT Total FROM PriceBook') == '22', 'View changed')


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
