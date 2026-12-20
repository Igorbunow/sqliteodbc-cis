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


def numeric_catalog_details(o, h, version):
    # Read actual catalog rows, not SQLDescribeCol for the catalog result set.
    # SQLColumns fields 9 and 10 are NULL for VARCHAR in ODBC 2 and 3.
    required_text = (12, 64, 64, None, None, 0)
    floating = (8, 15, 8, None, 10, 1) if version == 2 else (8, 53, 8, None, 2, 1)
    expected = {
        'PartNumber': required_text,
        'PartType': required_text,
        'SchematicPart': required_text,
        'PCBFootprint': required_text,
        'Value': required_text,
        'Description': (12, 255, 255, None, None, 0),
        'Integer32': (4, 10, 4, 0, 10, 1),
        'Integer64': (-5, 19, 8, 0, 10, 1),
        'RealValue': floating,
        'DecimalValue': floating,
        'Текст64': (12, 64, 64, None, None, 1),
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
        require(got.keys() == expected.keys(),
                f'EdgeTypes missing={expected.keys() - got.keys()} extra={got.keys() - expected.keys()}')
        labels = ('DATA_TYPE', 'COLUMN_SIZE', 'BUFFER_LENGTH', 'DECIMAL_DIGITS', 'NUM_PREC_RADIX', 'NULLABLE')
        for key, vals in expected.items():
            for label, actual, want in zip(labels, got[key], vals):
                require(actual == want, f'EdgeTypes.{key} {label}: got {actual!r}, expected {want!r}')


def result_metadata(o, h, version):
    # DOUBLE uses 53 bits in ODBC 3 descriptors. SQLDescribeCol and
    # SQL_COLUMN_PRECISION use decimal digits in both application versions.
    expected = (
        ('Integer32', 4, 10, 10, 4, 11, 10),
        ('Integer64', -5, 19, 19, 8, 20, 10),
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


def odbc_like_escape(o, h, mode, standard=False):
    dm = C.WinDLL('odbc32.dll')
    numparams = dm.SQLNumParams
    numparams.restype = S
    numparams.argtypes = (P, C.POINTER(S))
    b = C.create_unicode_buffer(16) if mode == 'W' else C.create_string_buffer(16)
    n = S()
    o.ok(o.info[mode](h, 113, b, C.sizeof(b), C.byref(n)), 2, h, 'SQLGetInfo'+mode)
    require(b.value == ('Y' if mode == 'W' else b'Y'), 'LIKE escape must be advertised')
    cases = (
        ("SELECT 'a%b' LIKE 'a!%b' {escape '!'}", '1'),
        ("SELECT 'axb' LIKE 'a!%b' {EsCaPe '!'}", '0'),
        ("SELECT 'a_b' LIKE 'a!_b' { escape '!' }", '1'),
        ("SELECT 'a!b' LIKE 'a!!b' {escape '!'}", '1'),
        ("SELECT 'a%b' LIKE 'a\\%b' {escape '\\'}", '1'),
        ("SELECT 'a%b' LIKE 'a''%b' {escape ''''}", '1'),
        ("SELECT 'a%b' LIKE 'a}%b' {escape '}'}", '1'),
        ("SELECT 'a%b' LIKE 'a{%b' {escape '{'}", '1'),
        ("SELECT 'a%b' LIKE 'aЖ%b' {escape 'Ж'}", '1'),
        ("SELECT 'a%b' NOT LIKE 'a!%b' {escape '!'}", '0'),
        ("SELECT 'a%b' LIKE 'a!%b' ESCAPE '!'", '1'),
        ("SELECT '{escape ''!''}'", "{escape '!'}"),
        ("SELECT 1 /* {escape '!'} ? ; */", '1'),
        ("SELECT 1 AS [a{escape '!'}?;]", '1'),
        ("SELECT 1 AS `a{escape '!'}?;`", '1'),
        ("SELECT 1 -- {escape '!'} ?", '1'),
        ("SELECT 'a%b' LIKE 'a!%b' {escape '!'} AND 'c_d' LIKE 'c!_d' {escape '!'}", '1'),
        ('SELECT {fn ABS(-2)}', '2'),
        ("SELECT {d '2026-12-14'}", '2026-12-14'),
        ("SELECT 'abc' LIKE 'a%'", '1'),
        ("SELECT NULL LIKE 'a!%' {escape '!'}", None),
        ("SELECT 'ЁЖ 50%_тест' LIKE 'ёж 50!%!_%' {escape '!'}", '1'),
        ("SELECT 'ЁЖ 50XAтест' LIKE 'ёж 50!%!_%' {escape '!'}", '0'),
        ("SELECT PartNumber FROM EdgeText WHERE Text64 LIKE '%50!%!_%' {escape '!'}", 'CIS-E-005'),
    )
    if standard:
        # In the ordinary OEMCP=0 profile use ASCII for the A input API;
        # the W API still exercises Unicode literals without ANSI conversion.
        cases = tuple((sql, '0' if "ЁЖ 50%_тест" in sql else expected)
                      for sql, expected in cases
                      if mode == 'W' or sql.isascii())
        cases += (("SELECT 'A' = 'a' COLLATE NOCASE", '1'),
                  ("SELECT 'A' = 'a' COLLATE BINARY", '0'))
        if mode == 'W':
            cases += (("SELECT 'Ё' = 'ё' COLLATE NOCASE", '0'),
                      ("SELECT 'Ё' LIKE 'ё'", '0'),
                      ("SELECT lower('Ё') = 'Ё'", '1'))
    for sql, expected in cases:
        raw = None if expected is None else expected.encode('cp1251')
        for prepared in (False, True):
            with o.handle(3, h) as st:
                if prepared:
                    o.ok(o.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'SQLPrepare '+sql)
                    count = S(-1)
                    o.ok(numparams(st, C.byref(count)), 3, st, 'SQLNumParams')
                    require(count.value == 0, 'spurious parameter marker: '+sql)
                    o.ok(o.execute(st), 3, st, 'SQLExecute '+sql)
                else:
                    o.exec(st, sql, mode)
                o.data(st, 1, 1, raw)
                require(o.fetch(st) == 100, 'expected EOF: '+sql)
    with o.handle(3, h) as st:
        sql = "SELECT PartNumber FROM EdgeText WHERE Text64 LIKE ? {escape '!'}"
        o.ok(o.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'SQLPrepare parameter')
        count = S(-1)
        o.ok(numparams(st, C.byref(count)), 3, st, 'SQLNumParams')
        require(count.value == 1, 'parameter count')
        raw = '%50!%!_%'.encode('cp1251' if mode == 'A' else 'utf-16le')
        b, n = C.create_string_buffer(raw+b'\0\0'), L(len(raw))
        ct, typ = (1, 12) if mode == 'A' else (-8, -9)
        o.ok(o.param(st, 1, 1, ct, typ, 64, 0, b, C.sizeof(b), C.byref(n)), 3, st, 'SQLBindParameter')
        o.ok(o.execute(st), 3, st, 'SQLExecute parameter')
        o.data(st, 1, 1, b'CIS-E-005')
        require(o.fetch(st) == 100, 'parameter EOF')
    for sql in ("SELECT 'a' LIKE 'a' {escape !}",
                "SELECT 'a' LIKE 'a' {escape '!' extra}",
                "SELECT 'a' LIKE 'a' {escape '!'", "SELECT 'a' LIKE 'a' {escape}"):
        with o.handle(3, h) as st:
            rc = o.prepare[mode](st, textbuf(sql, mode), -3)
            require(rc == -1, f'malformed escape accepted: {sql!r}, rc={rc}')
    print(f'ESCAPE {mode}: {len(cases)*2} direct/prepared cases, 1 parameter, 4 invalid clauses')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dsn',required=True)
    ap.add_argument('--database',required=True,type=Path)
    ap.add_argument('--expected-dll-sha256',required=True)
    ap.add_argument('--catalog-only', action='store_true', help='U7.9a/b: focused catalog, result metadata and signed-numeric checks')
    ap.add_argument('--escape-only', action='store_true', help='U7.9c: ODBC LIKE escape syntax')
    ap.add_argument('--standard-mode', action='store_true', help='With --escape-only: ordinary DSN, OEMCP/ForceOEMCP/NoWCHAR/UnicodeSearch off')
    args=ap.parse_args()
    if args.standard_mode and not args.escape_only: ap.error('--standard-mode requires --escape-only')
    if args.escape_only and args.catalog_only: ap.error('Choose one focused test mode')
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
                with o.connection(env,args.dsn,'SQLDriverConnectW',0 if args.standard_mode else 1,0 if args.standard_mode else 1,0 if args.standard_mode else 1) as (h,_):
                    require(os.path.samefile(info_string(o,h,16),path),'DSN points to a different database')
                    if args.standard_mode:
                        require(info_string(o,h,25)=='N','Disable Unicode search preview for the standard profile')
                        o.value(h,"SELECT 'Ё' LIKE 'ё'",b'0')
                    else:
                        require(info_string(o,h,25)=='Y','Enable Unicode search preview (read-only)')
                        o.value(h,"SELECT 'Ё' LIKE 'ё'",b'1')
                    o.value(h,'SELECT sqlite_version()',b'3.55.0')
                    print(f'ODBC{version} SQL_LIKE_ESCAPE_CLAUSE={info_string(o,h,113)!r}')
                    if args.escape_only:
                        for mode in 'AW':
                            run(f'ODBC{version} {mode} LIKE escape',lambda:odbc_like_escape(o,h,mode,args.standard_mode))
                        continue
                    for table in TABLES:
                        run(f'ODBC{version} {table} catalog',lambda:metadata(o,h,db,table))
                    if args.catalog_only:
                        run(f'ODBC{version} numeric catalog details',lambda:numeric_catalog_details(o,h,version))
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
