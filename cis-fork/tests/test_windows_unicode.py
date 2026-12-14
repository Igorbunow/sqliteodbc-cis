#!/usr/bin/env python3
"""Focused Windows x64 Unicode collation, LIKE and case conversion acceptance. No production DSN or DB."""
import argparse
import ctypes as C
import hashlib
import os
from pathlib import Path
import struct
import tempfile

from test_windows_odbc import DRIVER, ODBC_INST, ODBC, P, L, require, user_dsn, create_fixture, textbuf

COLL = 'CIS_NOCASE_U16_0'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--expected-dll-sha256', required=True)
    ap.add_argument('--expect-version', default='3.55.0')
    args = ap.parse_args()
    if os.name != 'nt' or struct.calcsize('P') != 8:
        ap.error('Windows x64 Python required')
    if not str(Path.cwd()).isascii() or any(c in str(Path.cwd()) for c in ';{}'):
        ap.error('Run from an ASCII directory, e.g. C:\\333')
    import winreg
    k32 = C.WinDLL('kernel32.dll')
    require(k32.GetACP()==1251 and k32.GetThreadLocale() & 0xffff == 0x0419 and k32.AreFileApisANSI(), 'Requires ACP1251 and Russian thread locale')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST+'\\'+DRIVER, 0, winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
        dll=Path(winreg.QueryValueEx(key,'Driver')[0])
    digest=hashlib.sha256(dll.read_bytes()).hexdigest()
    print(f'Driver: {dll}\nSHA256: {digest}', flush=True)
    require(digest.lower()==args.expected_dll_sha256.lower(), 'Installed DLL differs from expected build')
    o=ODBC()
    passed=0
    with tempfile.TemporaryDirectory(prefix='cis_unicode_',dir=os.getcwd()) as tmp, o.handle(1) as env:
        dbpath=Path(tmp)/'fixture.db'
        create_fixture(dbpath)
        o.ok(o.setenv(env,200,P(3),0),1,env,'ODBC3')
        with user_dsn(winreg,dbpath,dll,1,0,0) as dsn:
            for route in ('SQLConnectA','SQLConnectW','SQLDriverConnectA','SQLDriverConnectW'):
                with o.connection(env,dsn,route,None,1,0) as (h,_):
                    o.value(h,'SELECT sqlite_version()',args.expect_version.encode('ascii'))
                    o.value(h,f"SELECT 'ЁЖ'='ёж' COLLATE {COLL}",b'1',mode=route[-1])
                    o.value(h,f"SELECT 'Straße'='STRASSE' COLLATE {COLL}",b'1')
                    o.value(h,f"SELECT '𐐀'='𐐨' COLLATE {COLL}",b'1')
                    o.value(h,f"SELECT 'е'='ё' COLLATE {COLL}",b'0')
                    o.value(h,"SELECT 'Ё'='ё' COLLATE NOCASE",b'0')
                    o.value(h,"SELECT 'Ё' LIKE 'ё'",b'0')
                    for query, expected in (
                        ("SELECT cis_like_u16_0('%ёж%', 'Резистор ЁЖ')", b'1'),
                        ("SELECT cis_like_u16_0('е%', 'ЁЖ')", b'0'),
                        ("SELECT cis_like_u16_0('a!%b', 'A%B', '!')", b'1'),
                        ("SELECT cis_like_u16_0('a!_b', 'A_B', '!')", b'1'),
                        ("SELECT cis_like_u16_0('a!', 'A', '!')", b'0'),
                        ("SELECT cis_like_u16_0('%', NULL) IS NULL", b'1'),
                        ("SELECT cis_like_u16_0('', '')", b'1'),
                    ):
                        o.value(h,query,expected,mode=route[-1])
                    for query, expected in (
                        ("SELECT cis_like_u16_0('STRASSE','Straße')", b'1'),
                        ("SELECT cis_like_u16_0('_','ß')", b'1'),
                        ("SELECT cis_like_u16_0('__','ß')", b'0'),
                        ("SELECT cis_like_u16_0('s%','ß')", b'0'),
                        ("SELECT cis_like_u16_0('𐐨_','𐐀😀')", b'1'),
                    ):
                        o.value(h,query,expected,mode='W')
                    for query, expected in (
                        ("SELECT cis_lower_u16_0('РЕЗИСТОР ЁЖ')", 'резистор ёж'),
                        ("SELECT cis_upper_u16_0('резистор ёж')", 'РЕЗИСТОР ЁЖ'),
                        ("SELECT cis_casefold_u16_0('РеЗиСтОр ЁЖ')", 'резистор ёж'),
                        ("SELECT cis_upper_u16_0('')", ''),
                        ("SELECT cis_lower_u16_0(NULL)", None),
                    ):
                        for target, codec in ((1,'cp1251'),(-8,'utf-16le')):
                            for binding in (False, True):
                                o.value(h,query,None if expected is None else expected.encode(codec),
                                        ctype=target,binding=binding,mode=route[-1])
                    for query, expected in (
                        ("SELECT cis_lower_u16_0('ΟΣ')", 'ος'),
                        ("SELECT cis_lower_u16_0('ΟΣΑ')", 'οσα'),
                        ("SELECT cis_upper_u16_0('Straße ﬃ')", 'STRASSE FFI'),
                        ("SELECT cis_casefold_u16_0('Σς İ 𐐀')", 'σσ i\u0307 𐐨'),
                        ("SELECT cis_lower_u16_0('\u1c89')", '\u1c8a'),
                        ("SELECT cis_upper_u16_0('\u1c8a')", '\u1c89'),
                    ):
                        o.value(h,query,expected.encode('utf-16le'),ctype=-8,mode='W')
                    o.value(h,"SELECT lower('Ё')",'Ё'.encode('cp1251'))
                    o.value(h,"SELECT upper('ё')",'ё'.encode('cp1251'))
                    for ctype, codec in ((1,'cp1251'),(-8,'utf-16le')):
                        raw='резистор ёж 10 ком ±5%'.encode(codec)
                        buf=C.create_string_buffer(raw+b'\0\0')
                        n=L(len(raw))
                        with o.handle(3,h) as st:
                            query=f'SELECT id FROM Parts WHERE "количество" COLLATE {COLL} = ?'
                            o.ok(o.prepare['W'](st,textbuf(query,'W'),-3),3,st,'SQLPrepareW')
                            o.ok(o.param(st,1,1,ctype,12 if ctype==1 else -9,64,0,buf,C.sizeof(buf),C.byref(n)),3,st,'SQLBindParameter')
                            o.ok(o.execute(st),3,st,'SQLExecute')
                            o.data(st,1,1,b'1')
                            require(o.fetch(st)==100,'Unexpected additional row')
                        for fn, value, expected in (
                            ('cis_lower_u16_0','РЕЗИСТОР ЁЖ','резистор ёж'),
                            ('cis_upper_u16_0','резистор ёж','РЕЗИСТОР ЁЖ'),
                            ('cis_casefold_u16_0','РеЗиСтОр ЁЖ','резистор ёж'),
                        ):
                            raw=value.encode(codec)
                            buf=C.create_string_buffer(raw+b'\0\0')
                            n=L(len(raw))
                            with o.handle(3,h) as st:
                                o.ok(o.prepare['W'](st,textbuf(f'SELECT {fn}(?)','W'),-3),3,st,'SQLPrepareW')
                                o.ok(o.param(st,1,1,ctype,12 if ctype==1 else -9,64,0,buf,C.sizeof(buf),C.byref(n)),3,st,'SQLBindParameter')
                                o.ok(o.execute(st),3,st,'SQLExecute')
                                o.data(st,1,ctype,expected.encode(codec))
                                require(o.fetch(st)==100,'Unexpected additional case conversion row')
                        raw='%рЕзИсТоР%Ёж%'.encode(codec)
                        buf=C.create_string_buffer(raw+b'\0\0')
                        n=L(len(raw))
                        with o.handle(3,h) as st:
                            query='SELECT id FROM Parts WHERE cis_like_u16_0(?, "количество")'
                            o.ok(o.prepare['W'](st,textbuf(query,'W'),-3),3,st,'SQLPrepareW')
                            o.ok(o.param(st,1,1,ctype,12 if ctype==1 else -9,64,0,buf,C.sizeof(buf),C.byref(n)),3,st,'SQLBindParameter')
                            o.ok(o.execute(st),3,st,'SQLExecute')
                            o.data(st,1,1,b'1')
                            require(o.fetch(st)==100,'Unexpected additional LIKE row')
                print(f'PASS: {route} Unicode collation, LIKE, case conversion, parameters, and unchanged built-ins',flush=True)
                passed+=1
    print(f'SUMMARY: {passed} PASS, 0 FAIL',flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
