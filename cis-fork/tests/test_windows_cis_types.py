#!/usr/bin/env python3
"""Read-only CIS type/edge acceptance using an existing disposable DSN.
Requires the repository's test_windows_odbc.py; no registry writes.
"""
import argparse
from contextlib import closing
import ctypes as C
from decimal import Decimal
import hashlib
import os
from pathlib import Path
import sqlite3
import struct

from test_windows_odbc import ODBC, DRIVER, ODBC_INST, P, S, L, require, textbuf

TABLES = ('EdgeText', 'EdgeTypes', 'EdgeLong')
TYPES = {'INTEGER': 4, 'BIGINT': -5, 'REAL': 8, 'NUMERIC(12,3)': 8,
         'TEXT': -1, 'VARCHAR(512)': -1}


def ident(s):
    return '"' + s.replace('"', '""') + '"'


def expected_type(decl):
    return TYPES[decl] if decl in TYPES else 12 if decl.startswith('VARCHAR(') else None


def query(db, sql, args=()):
    return db.execute(sql, args).fetchall()


def info_string(o, h, code):
    b, n = C.create_unicode_buffer(4096), S()
    o.ok(o.info['W'](h, code, b, C.sizeof(b), C.byref(n)), 2, h, f'SQLGetInfoW {code}')
    return b.value


def metadata(o, h, db, table):
    expected = {r[1]: (expected_type(r[2]), int(not r[3])) for r in query(db, f'PRAGMA table_info({ident(table)})')}
    with o.handle(3, h) as st:
        o.ok(o.columns['W'](st, None, -3, None, -3, textbuf(table,'W'), -3, None, -3), 3, st, 'SQLColumnsW')
        name, typ, nullable = C.create_string_buffer(256), C.c_int32(), C.c_int32()
        n, t, v = L(), L(), L()
        for col, ctype, buf, indicator in ((4,1,name,n),(5,4,typ,t),(11,4,nullable,v)):
            o.ok(o.bind(st,col,ctype,C.byref(buf),C.sizeof(buf),C.byref(indicator)),3,st,'SQLBindCol catalog')
        got = {}
        while True:
            rc = o.fetch(st)
            if rc == 100: break
            o.ok(rc,3,st,'SQLFetch catalog')
            require(0 <= n.value < C.sizeof(name) and t.value == v.value == 4, 'catalog indicators')
            key = name.raw[:n.value].decode('cp1251')
            require(key not in got, f'duplicate catalog column {key}')
            got[key] = (typ.value,nullable.value)
            print(f'META {table}.{key}: SQL_TYPE={typ.value} NULLABLE={nullable.value}; expected={expected.get(key)}')
        require(got == expected, f'{table}: catalog mismatch: {got!r} vs {expected!r}')


def numeric_catalog_details(o, h):
    # Read actual catalog rows, not SQLDescribeCol for the catalog result set.
    expected = {
        'Integer32': (4, 10, 4, 0, 10, 1),
        'Integer64': (-5, 19, 20, 0, 10, 1),
        'RealValue': (8, 53, 8, None, 2, 1),
        'DecimalValue': (8, 53, 8, None, 2, 1),
    }
    with o.handle(3, h) as st:
        o.ok(o.columns['W'](st, None, 0, None, 0, textbuf('EdgeTypes', 'W'), -3, None, 0), 3, st, 'SQLColumnsW details')
        name, n = C.create_string_buffer(256), L()
        o.ok(o.bind(st, 4, 1, name, C.sizeof(name), C.byref(n)), 3, st, 'SQLBindCol name')
        fields = [(C.c_int32(), L()) for _ in range(6)]
        for col, (b, indicator) in zip((5, 7, 8, 9, 10, 11), fields):
            o.ok(o.bind(st, col, 4, C.byref(b), C.sizeof(b), C.byref(indicator)), 3, st, 'SQLBindCol numeric metadata')
        got = {}
        while True:
            for b, indicator in fields:
                b.value, indicator.value = -999, -999
            n.value = -999
            rc = o.fetch(st)
            if rc == 100: break
            o.ok(rc, 3, st, 'SQLFetch numeric metadata')
            require(0 <= n.value < C.sizeof(name), 'invalid column name length')
            key = name.raw[:n.value].decode('cp1251')
            require(key not in got, f'duplicate column {key}')
            for b, indicator in fields:
                require(indicator.value in (-1, 4), f'{key}: invalid metadata indicator {indicator.value}')
            vals = tuple(None if indicator.value == -1 else b.value for b, indicator in fields)
            got[key] = vals
            print(f'DETAIL {key}: type,size,length,scale,radix,nullable={vals!r}')
        for key, vals in expected.items():
            require(got.get(key) == vals, f'{key}: {got.get(key)!r} != {vals!r}')
        # Existing character metadata is deliberately unchanged in this step.
        require(got.get('PartNumber') == (12, 64, 64, 10, 0, 0), 'unexpected text catalog change')
        require(got.get('Текст64') == (12, 64, 64, 10, 0, 1), 'unexpected Cyrillic catalog change')
        require(len(got) == 11, 'unexpected catalog row count')


def result_metadata(o, h, version):
    # Catalog precision for DOUBLE uses radix 2; SQLDescribeCol and legacy
    # SQL_COLUMN_PRECISION instead use decimal digits.
    expected = (
        ('Integer32', 4, 10, 10, 4, 11, 10),
        ('Integer64', -5, 19, 19, 20, 20, 10),
        ('RealValue', 8, 15, 53, 8, 24, 2),
        ('DecimalValue', 8, 15, 53, 8, 24, 2),
    )
    dm = C.WinDLL('odbc32.dll')
    for mode in 'AW':
        legacy = getattr(dm, 'SQLColAttributes' + mode)
        legacy.restype = S
        legacy.argtypes = (P, C.c_ushort, C.c_ushort, P, S,
                           C.POINTER(S), C.POINTER(L))
        with o.handle(3, h) as st:
            sql = ('SELECT Integer32,Integer64,RealValue,DecimalValue,PartNumber '
                   'FROM EdgeTypes ORDER BY PartNumber')
            o.ok(o.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'SQLPrepare'+mode)
            for stage in ('prepared', 'executed'):
                if stage == 'executed':
                    o.ok(o.execute(st), 3, st, 'SQLExecute')
                for i, (name, typ, digits, precision, length, display, radix) in enumerate(expected, 1):
                    b = C.create_string_buffer(256) if mode == 'A' else C.create_unicode_buffer(256)
                    n, t, scale, nullable, size = S(), S(), S(), S(), C.c_size_t()
                    o.ok(o.describe[mode](st, i, b, len(b), C.byref(n), C.byref(t), C.byref(size),
                                          C.byref(scale), C.byref(nullable)), 3, st, 'SQLDescribeCol'+mode)
                    actual_name = b.value.decode('ascii') if mode == 'A' else b.value
                    got = (actual_name, t.value, size.value, scale.value, nullable.value)
                    want = (name, typ, digits, 0, 1)
                    require(got == want, f'{mode} {stage} describe {got!r} != {want!r}')
                    fields = {2: typ, 3: length, 4: digits, 5: 0, 6: display, 7: 1, 8: 0}
                    apis = [(legacy, fields)]
                    if version == 3:
                        # SQLColAttribute must also support old LENGTH/PRECISION/SCALE IDs.
                        apis.append((o.colattr[mode], {**{k:v for k,v in fields.items() if k != 7},
                            32: radix, 1002: typ, 1003: 0, 1005: precision,
                            1006: 0, 1008: 1, 1013: 0}))
                    for api, attributes in apis:
                        for field, want in attributes.items():
                            val, n = L(-999), S(-999)
                            o.ok(api(st, i, field, None, 0, C.byref(n), C.byref(val)),
                                 3, st, f'{api.__name__} {name} field={field}')
                            require(val.value == want, f'{api.__name__} {name} field={field}: {val.value} != {want}')
                    print(f'RESULT ODBC{version} {mode} {stage} {name}: describe={got!r} legacy_length={length} display={display} descriptor_precision={precision} radix={radix}')
                # Preserve the working character result metadata used by CIS.
                b = C.create_string_buffer(256) if mode == 'A' else C.create_unicode_buffer(256)
                n, t, scale, nullable, size = S(), S(), S(), S(), C.c_size_t()
                o.ok(o.describe[mode](st, 5, b, len(b), C.byref(n), C.byref(t), C.byref(size),
                                      C.byref(scale), C.byref(nullable)), 3, st, 'SQLDescribeCol text control')
                require((t.value, size.value, scale.value) == (12, 64, 0), 'character metadata changed')


def signed_predicates(o, h):
    cases = (
        ('Integer32 = -2147483648', '001'),
        ('Integer64 = -9223372036854775808', '001'),
        ('Integer64 = 9223372036854775807', '002'),
        ('Integer64 = 2147483648', '005'),
        ('RealValue = -1.25', '001'),
        ('DecimalValue = -12.125', '001'),
    )
    for mode in 'AW':
        for predicate, suffix in cases:
            sql = 'SELECT PartNumber FROM EdgeTypes WHERE ' + predicate
            with o.handle(3, h) as st:
                o.ok(o.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'SQLPrepare'+mode)
                o.ok(o.execute(st), 3, st, 'SQLExecute')
                o.data(st, 1, 1, ('CIS-N-'+suffix).encode('ascii'), True)
                require(o.fetch(st) == 100, f'unexpected extra row: {predicate}')
        o.value(h, "SELECT group_concat(PartNumber, ',') FROM (SELECT PartNumber FROM EdgeTypes WHERE Integer64 > 2147483647 ORDER BY PartNumber)", b'CIS-N-002,CIS-N-005', mode=mode)


def verify_cell(raw, indicator, value, codec, term):
    if value is None:
        require(indicator == -1, f'NULL indicator {indicator}')
        return
    require(0 <= indicator <= len(raw)-term, f'invalid indicator {indicator}')
    require(raw[indicator:indicator+term] == b'\0'*term, 'missing terminator')
    text = raw[:indicator].decode(codec, 'strict')
    if isinstance(value, (int,float)):
        require(Decimal(text) == Decimal(str(value)), f'numeric text {text!r} != {value!r}')
    else:
        require(text == value, f'text mismatch: length {len(text)} vs {len(value)}; tail {text[-12:]!r}')


def rows(o, h, db, table, ctype, binding):
    sql = f'SELECT * FROM {ident(table)} ORDER BY PartNumber'
    expected = query(db, sql)
    codec, term = ('cp1251',1) if ctype == 1 else ('utf-16le',2)
    # Capture binds 256 bytes for the largest EdgeText field. Larger test
    # columns deliberately receive adequate buffers, not silent truncation.
    capacity = (256 if ctype == 1 else 512) if table == 'EdgeText' else (1026 if ctype == 1 else 2052)
    with o.handle(3,h) as st:
        o.exec(st,sql,'A' if ctype == 1 else 'W')
        buffers = [(C.create_string_buffer(capacity), L(-999)) for _ in expected[0]]
        if binding:
            for i,(b,n) in enumerate(buffers,1):
                o.ok(o.bind(st,i,ctype,b,capacity,C.byref(n)),3,st,'SQLBindCol data')
        for r in expected:
            for b,n in buffers:
                C.memset(b,0xA5,capacity); n.value=-999
            o.ok(o.fetch(st),3,st,'SQLFetch data')
            for i,((b,n),v) in enumerate(zip(buffers,r),1):
                if not binding:
                    o.ok(o.get(st,i,ctype,b,capacity,C.byref(n)),3,st,'SQLGetData')
                try:
                    verify_cell(b.raw,n.value,v,codec,term)
                except Exception as exc:
                    raise AssertionError(f'{table} {r[0]} column {i}: {exc}') from exc
        require(o.fetch(st)==100, f'{table}: expected EOF')


def predicates(o,h):
    for mode in 'AW':
        for condition, suffix in (("OptionalText IS NULL",'001'), ("OptionalText = ''",'002'),
                                  ("OptionalText = 'О''Брайен'",'005'),
                                  ("Text64 LIKE '%50!%!_%' ESCAPE '!'",'005')):
            o.value(h, 'SELECT PartNumber FROM EdgeText WHERE '+condition, ('CIS-E-'+suffix).encode('ascii'),mode=mode)
    for ct,codec in ((1,'cp1251'),(-8,'utf-16le')):
        raw = "О'Брайен".encode(codec)
        b,n=C.create_string_buffer(raw+b'\0\0'),L(len(raw))
        with o.handle(3,h) as st:
            o.ok(o.prepare['W'](st,textbuf('SELECT PartNumber FROM EdgeText WHERE OptionalText=?','W'),-3),3,st,'SQLPrepareW')
            o.ok(o.param(st,1,1,ct,12 if ct==1 else -9,64,0,b,C.sizeof(b),C.byref(n)),3,st,'SQLBindParameter')
            o.ok(o.execute(st),3,st,'SQLExecute')
            o.data(st,1,1,b'CIS-E-005')
            require(o.fetch(st)==100,'parameter EOF')


def numeric(o,h,db):
    for column,ctype,fmt in (('Integer32',-16,'<i'),('Integer64',-25,'<q'),('RealValue',8,'<d'),('DecimalValue',8,'<d')):
        for part,value in query(db,f'SELECT PartNumber,{ident(column)} FROM EdgeTypes ORDER BY PartNumber'):
            expected = None if value is None else struct.pack(fmt,value)
            for bound in (False,True):
                o.value(h,f"SELECT {ident(column)} FROM EdgeTypes WHERE PartNumber='{part}'",expected,ctype,bound)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dsn',required=True)
    ap.add_argument('--database',required=True,type=Path)
    ap.add_argument('--expected-dll-sha256',required=True)
    ap.add_argument('--catalog-only', action='store_true', help='U7.9a/b: focused catalog, result metadata and signed-numeric checks')
    args=ap.parse_args()
    if os.name != 'nt' or C.sizeof(P)!=8: ap.error('Windows x64 Python required')
    if not args.dsn or any(c in args.dsn for c in ';{}'): ap.error('Simple test DSN name required')
    import winreg
    k=C.WinDLL('kernel32.dll')
    require(k.GetACP()==1251 and k.AreFileApisANSI() and k.GetThreadLocale()&0xffff==0x0419,'Russian Windows ACP1251/thread locale required')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,ODBC_INST+'\\'+DRIVER,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
        dll=Path(winreg.QueryValueEx(key,'Driver')[0])
    digest=hashlib.sha256(dll.read_bytes()).hexdigest()
    print('DLL SHA256:',digest,flush=True)
    require(digest.lower()==args.expected_dll_sha256.lower(),'DLL hash mismatch')
    path=args.database.resolve(strict=True)
    before=hashlib.sha256(path.read_bytes()).hexdigest()
    require(before=='e917ab7028209a24f3c58be78fc8b1a137b1574c80086adda1c93a4322b83220','Use the unmodified supplied types fixture')
    o=ODBC(); passed=[]; failed=[]
    def run(label,fn):
        try: fn()
        except Exception as exc:
            failed.append(label); print('FAIL:',label,repr(exc),flush=True)
        else:
            passed.append(label); print('PASS:',label,flush=True)
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        for version in (2,3):
            with o.handle(1) as env:
                o.ok(o.setenv(env,200,P(version),0),1,env,'SQL_ATTR_ODBC_VERSION')
                with o.connection(env,args.dsn,'SQLDriverConnectW',1,1,1) as (h,_):
                    require(os.path.samefile(info_string(o,h,16),path),'DSN points to a different database')
                    require(info_string(o,h,25)=='Y','Enable Unicode search preview (read-only)')
                    o.value(h,"SELECT 'Ё' LIKE 'ё'",b'1')
                    o.value(h,'SELECT sqlite_version()',b'3.55.0')
                    print(f'ODBC{version} SQL_LIKE_ESCAPE_CLAUSE={info_string(o,h,113)!r}')
                    for table in TABLES:
                        run(f'ODBC{version} {table} catalog',lambda:metadata(o,h,db,table))
                    if args.catalog_only:
                        run(f'ODBC{version} numeric catalog details',lambda:numeric_catalog_details(o,h))
                        run(f'ODBC{version} result metadata ANSI/WCHAR',lambda:result_metadata(o,h,version))
                        if version==3:
                            run('ODBC3 signed predicates',lambda:signed_predicates(o,h))
                            run('ODBC3 typed numeric values and NULL indicators',lambda:numeric(o,h,db))
                        continue
                    if version==2:
                        run('ODBC2 EdgeText bound ANSI',lambda:rows(o,h,db,'EdgeText',1,True))
                    else:
                        for table in TABLES:
                            for ct in (1,-8):
                                for binding in (False,True):
                                    run(f'ODBC3 {table} C_TYPE={ct} bound={binding}',lambda:rows(o,h,db,table,ct,binding))
                        run('ODBC3 NULL, empty, quote and escaped LIKE',lambda:predicates(o,h))
                        run('ODBC3 typed numeric values and NULL indicators',lambda:numeric(o,h,db))
    require(hashlib.sha256(path.read_bytes()).hexdigest()==before,'fixture changed')
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL',flush=True)
    return int(bool(failed))


if __name__=='__main__':
    raise SystemExit(main())
