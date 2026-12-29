#!/usr/bin/env python3
"""Focused Windows x64 acceptance of the DSN-only read-only Unicode preview."""
import argparse
import ctypes as C
import hashlib
import os
from pathlib import Path
import sqlite3
import struct
import tempfile

from test_windows_odbc import (DRIVER, ODBC_INST, ODBC_INI, ODBC, P, S, L,
                               require, user_dsn, create_fixture, textbuf)

ROUTES = ('SQLConnectA', 'SQLConnectW', 'SQLDriverConnectA', 'SQLDriverConnectW')


def setting(winreg, dsn, name, value):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI+'\\'+dsn, 0,
                        winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(value))


def expect_error(o, h, query):
    with o.handle(3, h) as st:
        rc = o.direct['W'](st, textbuf(query, 'W'), -3)
        diag = o.diagnostics(3, st) if rc == -1 else []
        require(rc == -1 and diag, f'Expected SQL error: {query!r}: rc={rc}, {diag}')


def rejected_connection(o, env, dsn, route, reason):
    m = route[-1]
    with o.handle(2, env) as h:
        if route.startswith('SQLDriverConnect'):
            out = C.create_unicode_buffer(4096) if m == 'W' else C.create_string_buffer(4096)
            n = S()
            rc = o.driverconnect[m](h, None, textbuf(f'DSN={dsn};', m), -3, out, len(out), C.byref(n), 0)
        else:
            rc = o.connect[m](h, textbuf(dsn, m), -3, None, 0, None, 0)
        if rc in (0, 1):
            o.disconnect(h)
        diag = o.diagnostics(2, h) if rc == -1 else []
        require(rc == -1 and any(reason in x[2] for x in diag), f'{route}: expected {reason}, rc={rc}, {diag}')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--expected-dll-sha256', required=True)
    ap.add_argument('--expect-version', default='3.55.0')
    args = ap.parse_args()
    if os.name != 'nt' or struct.calcsize('P') != 8:
        ap.error('Windows x64 Python required')
    if not str(Path.cwd()).isascii() or any(c in str(Path.cwd()) for c in ';{}'):
        ap.error('Use an ASCII working directory, e.g. C:\\333')
    import winreg
    k32 = C.WinDLL('kernel32.dll')
    require(k32.GetACP() == 1251 and k32.GetThreadLocale() & 0xffff == 0x0419 and k32.AreFileApisANSI(), 'Requires ACP1251 and Russian thread locale')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST+'\\'+DRIVER, 0,
                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
    digest = hashlib.sha256(dll.read_bytes()).hexdigest()
    print(f'Driver: {dll}\nSHA256: {digest}', flush=True)
    require(digest.lower() == args.expected_dll_sha256.lower(), 'Installed DLL hash mismatch')
    o = ODBC()
    count = 0
    with tempfile.TemporaryDirectory(prefix='cis_preview_', dir=os.getcwd()) as tmp, o.handle(1) as env:
        path = Path(tmp)/'fixture.db'
        create_fixture(path)
        o.ok(o.setenv(env, 200, P(3), 0), 1, env, 'ODBC3')
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        with user_dsn(winreg, path, dll, 1, 0, 0) as dsn:
            for route in ROUTES:
                for enabled, nfc in ((False, True), (True, False), (True, True), (False, False)):
                    setting(winreg, dsn, 'UnicodeSearch', int(enabled))
                    setting(winreg, dsn, 'UnicodeSearchNFC', int(nfc))
                    # An opposing connection-string setting must not override DSN policy.
                    replay = f'DSN={dsn};OEMCP=1;UnicodeSearch={int(not enabled)};UnicodeSearchNFC={int(not nfc)};'
                    with o.connection(env, dsn, route, None, 1, 0, replay=replay) as (h, _):
                        o.value(h, 'SELECT sqlite_version()', args.expect_version.encode('ascii'))
                        for expr in ("char(233) LIKE char(101,769)", "char(101,769) LIKE char(233) ESCAPE '!'"):
                            o.value(h, 'SELECT ' + expr, b'1' if enabled and nfc else b'0', mode=route[-1])
                        o.value(h, "SELECT 'ЁЖ' LIKE 'ёж'", b'1' if enabled else b'0', mode=route[-1])
                        o.value(h, "SELECT 'ЁЖ'='ёж' COLLATE NOCASE", b'0')
                        o.value(h, "SELECT 'ЁЖ'='ёж' COLLATE CIS_NOCASE_U16_0", b'1')
                        o.value(h, "SELECT lower('Ё')", ('ё' if enabled else 'Ё').encode('cp1251'))
                        o.value(h, "SELECT upper('ё')", ('Ё' if enabled else 'ё').encode('cp1251'))
                        o.value(h, "SELECT 'A%B' LIKE 'a!%b' ESCAPE '!'", b'1')
                        b, n = C.create_unicode_buffer(32), S()
                        o.ok(o.info['W'](h, 25, b, C.sizeof(b), C.byref(n)), 2, h, 'SQL_DATA_SOURCE_READ_ONLY')
                        require(b.value == ('Y' if enabled else 'N'), f'Unexpected read-only indicator {b.value}')
                        if enabled:
                            o.metadata(h, 1, 0, route[-1])
                            for ct, codec in ((1,'cp1251'),(-8,'utf-16le')):
                                raw = '%рЕзИсТоР%Ёж%'.encode(codec)
                                buf, n = C.create_string_buffer(raw+b'\0\0'), L(len(raw))
                                with o.handle(3, h) as st:
                                    query = 'SELECT id FROM Parts WHERE "количество" LIKE ?'
                                    o.ok(o.prepare['W'](st,textbuf(query,'W'),-3),3,st,'SQLPrepareW')
                                    o.ok(o.param(st,1,1,ct,12 if ct==1 else -9,64,0,buf,C.sizeof(buf),C.byref(n)),3,st,'SQLBindParameter')
                                    o.ok(o.execute(st),3,st,'SQLExecute')
                                    o.data(st,1,1,b'1')
                                    require(o.fetch(st)==100,'Unexpected additional row')
                            for sql in ("INSERT INTO Writes VALUES(999,0)", 'DELETE FROM Parts',
                                        'CREATE TEMP TABLE x(a)', "ATTACH ':memory:' AS other",
                                        'PRAGMA case_sensitive_like=1'):
                                expect_error(o,h,sql)
                            o.value(h,"SELECT 'Ё' LIKE 'ё'",b'1')
                print(f'PASS: {route} DSN ON/OFF, aliases, metadata, parameters, read-only', flush=True)
                count += 1
            require(hashlib.sha256(path.read_bytes()).hexdigest()==before, 'Database bytes changed during test')
            setting(winreg, dsn, 'UnicodeSearch', 1)
            setting(winreg, dsn, 'AttachAs', 'other')
            for route in ROUTES:
                rejected_connection(o,env,dsn,route,'Unicode search preview does not support')
            setting(winreg, dsn, 'AttachAs', '')
            print('PASS: incompatible attachment setting rejected', flush=True)
            count += 1
            # A persistent index using a built-in case function must not be reused
            # under different semantics. Create it outside the preview connection.
            db = sqlite3.connect(path)
            try:
                db.execute('CREATE INDEX expr ON Parts(lower("количество"))')
                db.commit()
            finally:
                db.close()
            for route in ROUTES:
                rejected_connection(o,env,dsn,route,'Unicode search preview refused')
            setting(winreg, dsn, 'UnicodeSearch', 0)
            with o.connection(env,dsn,'SQLDriverConnectW',None,1,0) as (h,_):
                o.value(h,"SELECT 'Ё' LIKE 'ё'",b'0')
                o.value(h,'PRAGMA integrity_check',b'ok')
            print('PASS: incompatible expression index rejected; ordinary connection intact', flush=True)
            count += 1
    print(f'SUMMARY: {count} PASS, 0 FAIL',flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
