#!/usr/bin/env python3
"""Generate or verify a disposable OrCAD CIS database with two control tables."""
import argparse
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3

TABLES = {
    'Component': ('A', 'Note', 'Quantity'),
    'Component_RU': ('R', 'Примечание', 'Количество'),
}
# The first six values exercise ASCII identifiers and CP1251 text values.
PARTS = (
    ('001', 'Resistor', 'R', 'RES_0603', '10k', 'Резистор ЁЖ 10 кОм', 'Верхний регистр', '10'),
    ('002', 'Resistor', 'R', 'RES_0603', '10k', 'резистор ёж 10 ком', 'Нижний регистр', '20'),
    ('003', 'Resistor', 'R', 'RES_0603', '20k', 'Резистор ЕЖ 20 кОм', 'Буква Е', '30'),
    ('004', 'Capacitor', 'C', 'CAP_0603', '100n', 'Конденсатор 100 нФ', 'Контроль', '40'),
    ('005', 'Resistor', 'R', 'RES_0603', '1k', 'RESISTOR 1K', 'ASCII upper', '50'),
    ('006', 'Resistor', 'R', 'RES_0603', '2k', 'resistor 2K', 'ASCII lower', '60'),
)
TMP_SCHEMA = 'CREATE TABLE TMPPRTS (TMPPRTNO varchar(64), RELPRTNO varchar(64), USERNAME varchar(64), CREATETIME varchar(64))'
CASES = (
    ('резистор', ('002',), ('001', '002', '003')),
    ('Резистор', ('001', '003'), ('001', '002', '003')),
    ('ёж', ('002',), ('001', '002')),
    ('еж', (), ('003',)),
    ('resistor', ('005', '006'), ('005', '006')),
    ('несуществующий', (), ()),
)


def columns(table):
    _, note, qty = TABLES[table]
    return [('PartNumber', 'VARCHAR(64)'), ('PartType', 'VARCHAR(64)'),
            ('SchematicPart', 'VARCHAR(64)'), ('PCBFootprint', 'VARCHAR(64)'),
            ('Value', 'VARCHAR(64)'), ('Description', 'VARCHAR(255)'),
            (note, 'VARCHAR(255)'), (qty, 'VARCHAR(16)')]


def rows(table):
    prefix = TABLES[table][0]
    return [('CIS-' + prefix + '-' + r[0], *r[1:]) for r in PARTS]


def quote(name):
    return '"' + name.replace('"', '""') + '"'


def create(path):
    # Reserve the filename exclusively. Never replace an existing database.
    with path.open('xb'):
        pass
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA encoding='UTF-8'")
            db.execute('PRAGMA journal_mode=DELETE')
            for table in TABLES:
                fields = ', '.join(quote(n) + ' ' + t + ' NOT NULL' +
                                   (' PRIMARY KEY' if n == 'PartNumber' else '')
                                   for n, t in columns(table))
                db.execute(f'CREATE TABLE {quote(table)} ({fields})')
                db.executemany(f'INSERT INTO {quote(table)} VALUES (?,?,?,?,?,?,?,?)', rows(table))
            db.execute(TMP_SCHEMA)
    except BaseException:
        path.unlink()
        raise


def verify(path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert db.execute('PRAGMA encoding').fetchone() == ('UTF-8',)
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert names == set(TABLES) | {'TMPPRTS'}, names
        for table in TABLES:
            info = db.execute(f'PRAGMA table_info({quote(table)})').fetchall()
            assert [(r[1], r[2]) for r in info] == columns(table), info
            assert [r[5] for r in info] == [1] + [0]*7, info
            got = db.execute(f'SELECT * FROM {quote(table)} ORDER BY PartNumber').fetchall()
            assert got == rows(table), (table, got)
            for n, _ in columns(table):
                n.encode('cp1251', errors='strict')
            for row in got:
                for value in row:
                    value.encode('cp1251', errors='strict')
            for term, off, on in CASES:
                observed = tuple(r[0].rsplit('-', 1)[1] for r in db.execute(
                    f'SELECT PartNumber FROM {quote(table)} WHERE Description LIKE ? ORDER BY PartNumber',
                    ('%' + term + '%',)))
                reference = tuple(r[0] for r in PARTS if term.casefold() in r[5].casefold())
                assert (observed, reference) == (off, on), (table, term, observed, reference)
            print(f'PASS: {table}: 8 VARCHAR columns, 6 rows, 6 search reference cases')
        tmp = db.execute('PRAGMA table_info(TMPPRTS)').fetchall()
        assert [(r[1], r[2].upper()) for r in tmp] == [(n, 'VARCHAR(64)') for n in ('TMPPRTNO','RELPRTNO','USERNAME','CREATETIME')], tmp
        deps = db.execute("SELECT name FROM sqlite_master WHERE sql IS NOT NULL AND (instr(lower(sql),'like') OR instr(lower(sql),'lower') OR instr(lower(sql),'upper'))").fetchall()
        assert not deps, deps
        print('PASS: TMPPRTS structure; rows:', db.execute('SELECT count(*) FROM TMPPRTS').fetchone()[0])
    finally:
        db.close()
    print('SHA256:', hashlib.sha256(path.read_bytes()).hexdigest())
    print('PASS: integrity, UTF-8, declared types, CP1251 representability, schema and reference searches')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('create','verify'))
    parser.add_argument('database', type=Path)
    args = parser.parse_args()
    if args.mode == 'create':
        create(args.database)
    verify(args.database)


if __name__ == '__main__':
    main()
