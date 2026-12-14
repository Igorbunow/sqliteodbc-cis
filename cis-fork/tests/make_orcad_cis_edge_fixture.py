#!/usr/bin/env python3
"""Build/verify a separate CIS edge-case fixture; never overwrite existing files."""
import argparse
from contextlib import closing
from pathlib import Path
import hashlib
import sqlite3
import make_orcad_cis_fixture as base

TABLE = 'EdgeText'
EXTRA = [('Text16', 'VARCHAR(16)'), ('Text64', 'VARCHAR(64)'),
         ('Текст255', 'VARCHAR(255)'), ('OptionalText', 'VARCHAR(64)')]


def sized(n):
    return 'Ё' + 'я' * (n - 2) + 'Ж'


def expected():
    cases = [
        ('001', 'NULL control', 'NULL', None, None, None, None),
        ('002', 'Empty control', 'EMPTY', '', '', '', ''),
        ('003', 'Below limit', 'L-1', sized(15), sized(63), sized(254), 'Контроль'),
        ('004', 'At limit', 'L', sized(16), sized(64), sized(255), 'Ёж'),
        ('005', 'Punctuation', 'QUOTE', "О'Брайен", '50%_тест', 'Кавычки "Ёж"; путь C:\\test', "О'Брайен"),
        ('006', 'Whitespace', 'SPACE', ' Ёж ', '  пробел  ', '  Текст с пробелами  ', ' '),
        ('007', 'Search contrast', 'MATCH', 'Еж', '50XАтест', 'Резистор ЕЖ', 'Еж'),
    ]
    return [('CIS-E-'+n, 'Resistor', 'R', 'RES_0603', v, desc, *rest)
            for n, desc, v, *rest in cases]


def fields():
    return base.columns('Component')[:6] + EXTRA


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        check(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)], 'integrity')
        check(db.execute('PRAGMA encoding').fetchone()==('UTF-8',), 'encoding')
        for table in base.TABLES:
            check(db.execute(f'SELECT * FROM {base.quote(table)} ORDER BY PartNumber').fetchall()==base.rows(table), table)
        check(db.execute('SELECT count(*) FROM TMPPRTS').fetchone()==(0,), 'TMPPRTS not empty')
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        check(names==set(base.TABLES)|{'TMPPRTS',TABLE}, 'table set')
        info=db.execute('PRAGMA table_info(EdgeText)').fetchall()
        check([(r[1],r[2]) for r in info]==fields(), 'types')
        check([r[3] for r in info]==[1]*6+[0]*4, 'nullability')
        check([r[5] for r in info]==[1]+[0]*9, 'primary key')
        got=db.execute('SELECT * FROM EdgeText ORDER BY PartNumber').fetchall()
        check(got==expected(), 'fixture row mismatch')
        for row in got:
            for value in row:
                if value is not None: value.encode('cp1251', 'strict')
        for name,_ in fields(): name.encode('cp1251','strict')
        lengths=db.execute('SELECT length(Text16),length(Text64),length("Текст255") FROM EdgeText WHERE PartNumber IN (\'CIS-E-003\',\'CIS-E-004\') ORDER BY PartNumber').fetchall()
        check(lengths==[(15,63,254),(16,64,255)], 'boundary lengths')
        for condition,args,want in [('OptionalText IS NULL',(),['001']),('OptionalText = ?',('',),['002']),('OptionalText = ?',("О'Брайен",),['005']),('Text64 LIKE ? ESCAPE ?',('%50!%!_%','!'),['005']),('OptionalText = ?',(' ',),['006'])]:
            ids=[r[0][-3:] for r in db.execute('SELECT PartNumber FROM EdgeText WHERE '+condition+' ORDER BY PartNumber',args)]
            check(ids==want, (condition,ids,want))
        deps=db.execute("SELECT name FROM sqlite_master WHERE sql IS NOT NULL AND (instr(lower(sql),'like') OR instr(lower(sql),'lower') OR instr(lower(sql),'upper'))").fetchall()
        check(not deps, 'preview schema dependency')
    print('PASS: baseline rows, schema, integrity, UTF-8 and CP1251')
    print('PASS: NULL, empty, whitespace, quote, literal wildcard and 15/16, 63/64, 254/255 lengths')
    print('SHA256:',hashlib.sha256(path.read_bytes()).hexdigest())


def create(path):
    base.create(path)  # exclusive creation; refuses overwrite
    try:
        with closing(sqlite3.connect(path)) as db, db:
            defs=', '.join(base.quote(n)+' '+t+(' NOT NULL' if i<6 else '')+(' PRIMARY KEY' if i==0 else '') for i,(n,t) in enumerate(fields()))
            db.execute('CREATE TABLE EdgeText ('+defs+')')
            db.executemany('INSERT INTO EdgeText VALUES (?,?,?,?,?,?,?,?,?,?)',expected())
        verify(path)
    except BaseException:
        path.unlink()
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('create','verify'))
    parser.add_argument('database',type=Path)
    args=parser.parse_args()
    (create if args.mode=='create' else verify)(args.database)
