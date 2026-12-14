#!/usr/bin/env python3
"""Create a separate synthetic CIS fixture for numeric and long-text types."""
import argparse
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import make_orcad_cis_fixture as base
import make_orcad_cis_edge_fixture as edge

SCHEMA = {
    'EdgeTypes': [('Integer32', 'INTEGER'), ('Integer64', 'BIGINT'),
                  ('RealValue', 'REAL'), ('DecimalValue', 'NUMERIC(12,3)'),
                  ('Текст64', 'VARCHAR(64)')],
    'EdgeLong': [('LongText', 'TEXT'), ('Текст512', 'VARCHAR(512)')],
}


def rows(table):
    if table == 'EdgeTypes':
        prefix = 'N'
        values = [('Minimum', -2147483648, -9223372036854775808, -1.25, -12.125, 'Минимум'),
                  ('Maximum', 2147483647, 9223372036854775807, 1.25, 12.125, 'Максимум'),
                  ('Zero', 0, 0, 0.0, 0, 'Ноль'),
                  ('Null', None, None, None, None, None),
                  ('Above32', 123, 2147483648, 2.5, 1234.125, 'Ёж')]
    else:
        prefix = 'L'
        values = [('Length255', edge.sized(255), edge.sized(255)),
                  ('Length256', edge.sized(256), edge.sized(256)),
                  ('Length512', edge.sized(512), edge.sized(512)),
                  ('Null', None, None), ('Empty', '', '')]
    return [(f'CIS-{prefix}-{i:03}', 'Resistor', 'R', 'RES_0603', label, label, *extra)
            for i, (label, *extra) in enumerate(values, 1)]


def fields(table):
    return base.columns('Component')[:6] + SCHEMA[table]


def verify(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        edge.check(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'integrity')
        edge.check(db.execute('PRAGMA encoding').fetchone() == ('UTF-8',), 'encoding')
        expected_tables = set(base.TABLES) | {'TMPPRTS', edge.TABLE} | set(SCHEMA)
        edge.check({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} == expected_tables, 'table set')
        for t in base.TABLES:
            edge.check(db.execute(f'SELECT * FROM {base.quote(t)} ORDER BY PartNumber').fetchall() == base.rows(t), t)
        edge.check(db.execute('SELECT * FROM EdgeText ORDER BY PartNumber').fetchall() == edge.expected(), 'EdgeText')
        edge.check(db.execute('SELECT count(*) FROM TMPPRTS').fetchone() == (0,), 'TMPPRTS')
        for t in SCHEMA:
            info = db.execute(f'PRAGMA table_info({base.quote(t)})').fetchall()
            edge.check([(r[1],r[2]) for r in info] == fields(t), f'{t} declared types')
            edge.check([r[3] for r in info] == [1]*6+[0]*len(SCHEMA[t]), f'{t} nullability')
            edge.check([r[5] for r in info] == [1]+[0]*(len(info)-1), f'{t} primary key')
            actual = db.execute(f'SELECT * FROM {base.quote(t)} ORDER BY PartNumber').fetchall()
            edge.check(actual == rows(t), f'{t} data')
            for r in actual:
                for v in r:
                    if isinstance(v,str): v.encode('cp1251', 'strict')
        types = db.execute('SELECT typeof(Integer32),typeof(Integer64),typeof(RealValue),typeof(DecimalValue) FROM EdgeTypes ORDER BY PartNumber').fetchall()
        edge.check(types == [('integer','integer','real','real')]*2+[('integer','integer','real','integer'),('null',)*4,('integer','integer','real','real')], 'storage classes')
        for where, params, ids in [('Integer32 < ?', (0,), ['001']), ('Integer64 > ?', (2147483647,), ['002','005']), ('RealValue > ?', (0,), ['002','005']), ('DecimalValue = ?', (12.125,), ['002']), ('Integer32 IS NULL', (), ['004'])]:
            found = [r[0][-3:] for r in db.execute('SELECT PartNumber FROM EdgeTypes WHERE '+where+' ORDER BY PartNumber',params)]
            edge.check(found == ids, (where, found, ids))
        edge.check(db.execute('SELECT length(LongText),length("Текст512") FROM EdgeLong ORDER BY PartNumber').fetchall() == [(255,255),(256,256),(512,512),(None,None),(0,0)], 'long lengths')
        edge.check(not db.execute("SELECT name FROM sqlite_master WHERE sql IS NOT NULL AND (instr(lower(sql),'like') OR instr(lower(sql),'lower') OR instr(lower(sql),'upper'))").fetchall(), 'preview schema dependency')
    print('PASS: preserved baseline, numeric storage, boundaries, filters, long strings, integrity')
    print('SHA256:', hashlib.sha256(path.read_bytes()).hexdigest())


def create(path):
    edge.create(path)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            for t in SCHEMA:
                definitions = ', '.join(base.quote(n)+' '+typ+(' NOT NULL' if i<6 else '')+(' PRIMARY KEY' if i==0 else '') for i,(n,typ) in enumerate(fields(t)))
                db.execute(f'CREATE TABLE {base.quote(t)} ({definitions})')
                db.executemany(f'INSERT INTO {base.quote(t)} VALUES ('+','.join('?' for _ in fields(t))+')', rows(t))
        verify(path)
    except BaseException:
        path.unlink()
        raise


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('create','verify'))
    p.add_argument('database',type=Path)
    a = p.parse_args()
    (create if a.mode=='create' else verify)(a.database)
