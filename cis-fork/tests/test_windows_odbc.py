#!/usr/bin/env python3
"""Windows x64 CIS fork acceptance tests; standard library only.
Creates unique temporary User DSNs and disposable databases. No real DSN is used.
The test requires a Russian Windows ANSI code page (1251) for this matrix.
"""
import argparse
from contextlib import contextmanager, closing
import ctypes as C
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import struct
import tempfile
import uuid

DRIVER = 'SQLite3 ODBC Driver (CIS fork)'
ODBC_INI = r'SOFTWARE\ODBC\ODBC.INI'
ODBC_INST = r'SOFTWARE\ODBC\ODBCINST.INI'
NAME = 'количество'
VALUE = 'Резистор Ёж 10 кОм ±5%'
WIDE = 'Кириллица Ω 漢字'
LONG = 'Ёж-abc-123;' * 100
BLOB = bytes(range(256))
P, S, U, I, L, UL = C.c_void_p, C.c_short, C.c_ushort, C.c_int32, C.c_ssize_t, C.c_size_t


def require(condition, message):
    if not condition:
        raise AssertionError(message)


class ODBC:
    def __init__(self, dm=None):
        dm = dm if dm is not None else C.WinDLL('odbc32.dll')
        def api(name, *types):
            f = getattr(dm, name)
            f.restype, f.argtypes = S, types
            return f
        self.alloc = api('SQLAllocHandle', S, P, C.POINTER(P))
        self.free = api('SQLFreeHandle', S, P)
        self.setenv = api('SQLSetEnvAttr', P, I, P, I)
        self.setattr = api('SQLSetConnectAttr', P, I, P, I)
        self.getattr = api('SQLGetConnectAttr', P, I, P, I, C.POINTER(I))
        self.endtran = api('SQLEndTran', S, P, S)
        self.disconnect = api('SQLDisconnect', P)
        self.fetch = api('SQLFetch', P)
        self.get = api('SQLGetData', P, U, S, P, L, C.POINTER(L))
        self.bind = api('SQLBindCol', P, U, S, P, L, C.POINTER(L))
        self.param = api('SQLBindParameter', P, U, S, S, S, UL, S, P, L, C.POINTER(L))
        self.execute = api('SQLExecute', P)
        self.diag = api('SQLGetDiagRecW', S, P, S, P, C.POINTER(I), P, S, C.POINTER(S))
        self.connect = {m: api('SQLConnect'+m, P, P, S, P, S, P, S) for m in 'AW'}
        self.driverconnect = {m: api('SQLDriverConnect'+m, P, P, P, S, P, S, C.POINTER(S), U) for m in 'AW'}
        self.direct = {m: api('SQLExecDirect'+m, P, P, I) for m in 'AW'}
        self.prepare = {m: api('SQLPrepare'+m, P, P, I) for m in 'AW'}
        self.columns = {m: api('SQLColumns'+m, P, P, S, P, S, P, S, P, S) for m in 'AW'}
        self.tables = {m: api('SQLTables'+m, P, P, S, P, S, P, S, P, S) for m in 'AW'}
        self.describe = {m: api('SQLDescribeCol'+m, P, U, P, S, C.POINTER(S), C.POINTER(S), C.POINTER(UL), C.POINTER(S), C.POINTER(S)) for m in 'AW'}
        self.info = {m: api('SQLGetInfo'+m, P, U, P, S, C.POINTER(S)) for m in 'AW'}
        self.colattr = {m: api('SQLColAttribute'+m, P, U, U, P, S, C.POINTER(S), C.POINTER(L)) for m in 'AW'}

    def diagnostics(self, typ, h):
        result = []
        for i in range(1, 10):
            state, msg = C.create_string_buffer(12), C.create_string_buffer(2048)
            native, n = I(), S()
            rc = self.diag(typ, h, i, state, C.byref(native), msg, 1024, C.byref(n))
            if rc not in (0, 1):
                break
            result.append((state.raw[:10].decode('utf-16le'), native.value,
                           msg.raw.decode('utf-16le').split('\0', 1)[0]))
        return result

    def ok(self, rc, typ, h, label, allowed=(0,)):
        if rc not in allowed:
            raise RuntimeError(f'{label}: rc={rc}; {self.diagnostics(typ,h)}')

    @contextmanager
    def handle(self, typ, parent=None):
        h = P()
        rc = self.alloc(typ, parent, C.byref(h))
        if rc != 0:
            raise RuntimeError(f'SQLAllocHandle({typ}) rc={rc}')
        try:
            yield h
        finally:
            rc = self.free(typ, h)
            require(rc == 0, f'SQLFreeHandle({typ}) rc={rc}')

    @contextmanager
    def connection(self, env, dsn, route, explicit, expected, nowchar, replay=None):
        mode = route[-1]
        with self.handle(2, env) as h:
            if route.startswith('SQLDriverConnect'):
                text = replay if replay is not None else f'DSN={dsn};' + ('' if explicit is None else f'OEMCP={explicit};')
                out = C.create_unicode_buffer(4096) if mode == 'W' else C.create_string_buffer(4096)
                n = S()
                rc = self.driverconnect[mode](h, None, textbuf(text, mode), -3, out, len(out), C.byref(n), 0)
                output = out.value if mode == 'W' else out.value.decode('cp1251')
            else:
                rc = self.connect[mode](h, textbuf(dsn, mode), -3, None, 0, None, 0)
                output = None
            self.ok(rc, 2, h, route)
            try:
                if output is not None:
                    match = re.search(r'(?:^|;)OEMCP=([^;]*)', output, re.I)
                    require(match is not None and match[1] == str(expected), f'{route}: returned OEMCP does not match {expected}')
                for m in 'AW':
                    b = C.create_unicode_buffer(256) if m == 'W' else C.create_string_buffer(256)
                    n = S()
                    self.ok(self.info[m](h, 6, b, C.sizeof(b), C.byref(n)), 2, h, 'SQLGetInfo'+m)
                    val = b.value if m == 'W' else b.value.decode('ascii')
                    require(Path(val).name.lower() == 'sqlite3odbc-cis.dll', f'Unexpected loaded driver {val!r}')
                    require(n.value == len(val)*(2 if m == 'W' else 1), f'SQLGetInfo{m}: bad length {n.value}')
                yield h, output
            finally:
                self.ok(self.disconnect(h), 2, h, 'SQLDisconnect')

    def exec(self, st, sql, mode='W'):
        self.ok(self.direct[mode](st, textbuf(sql, mode), -3), 3, st, 'SQLExecDirect'+mode)

    def data(self, st, col, ctype, expected, binding=False, capacity=8192):
        """One row, byte-oriented checks including length and terminator."""
        buf = C.create_string_buffer(capacity)
        n = L(-999)
        if binding:
            self.ok(self.bind(st, col, ctype, buf, capacity, C.byref(n)), 3, st, 'SQLBindCol')
        self.ok(self.fetch(st), 3, st, 'SQLFetch')
        if not binding:
            self.ok(self.get(st, col, ctype, buf, capacity, C.byref(n)), 3, st, 'SQLGetData')
        if expected is None:
            require(n.value == -1, f'NULL indicator={n.value}')
        else:
            require(n.value == len(expected), f'indicator {n.value}, expected {len(expected)}')
            require(buf.raw[:n.value] == expected, f'bytes {buf.raw[:max(0,min(n.value,64))].hex()} expected {expected[:64].hex()}')
            term = 2 if ctype == -8 else (1 if ctype == 1 else 0)
            require(buf.raw[n.value:n.value+term] == b'\0'*term, 'missing string terminator')

    def value(self, h, sql, expected, ctype=1, binding=False, mode='W'):
        with self.handle(3, h) as st:
            self.exec(st, sql, mode)
            self.data(st, 1, ctype, expected, binding)
            require(self.fetch(st) == 100, 'expected exactly one row')

    def metadata(self, h, effective, nowchar, mode):
        enc = 'cp1251' if effective else 'utf-8'
        for ctype, codec in ((1, enc), (-8, 'utf-16le')):
            for binding in (False, True):
                with self.handle(3, h) as st:
                    self.ok(self.columns[mode](st, None, 0, None, 0, textbuf('Parts', mode), -3, textbuf(NAME, mode), -3), 3, st, 'SQLColumns'+mode)
                    self.data(st, 4, ctype, NAME.encode(codec), binding)
                    require(self.fetch(st) == 100, 'SQLColumns: unexpected extra row')
                self.value(h, f'SELECT "{NAME}" FROM Parts WHERE id=1', VALUE.encode(codec), ctype, binding)
        with self.handle(3, h) as st:
            self.ok(self.tables[mode](st, None, 0, None, 0, textbuf('Детали', mode), -3, textbuf('TABLE', mode), -3), 3, st, 'SQLTables'+mode)
            self.data(st, 3, 1, 'Детали'.encode(enc), True)
            require(self.fetch(st) == 100, 'SQLTables: unexpected extra row')
        with self.handle(3, h) as st:
            self.exec(st, f'SELECT "{NAME}" FROM Parts')
            b = C.create_unicode_buffer(128) if mode == 'W' else C.create_string_buffer(128)
            n, typ, size, scale, nullable = S(), S(), UL(), S(), S()
            self.ok(self.describe[mode](st, 1, b, len(b), C.byref(n), C.byref(typ), C.byref(size), C.byref(scale), C.byref(nullable)), 3, st, 'SQLDescribeCol'+mode)
            require(b.value == (NAME if mode=='W' else NAME.encode('cp1251')), 'SQLDescribeCol name mismatch')
            require(n.value == len(NAME) and size.value == 64 and typ.value == (12 if nowchar else -9), f'SQLDescribeCol type/size/name length={typ.value}/{size.value}/{n.value}')

            b = C.create_unicode_buffer(128) if mode == 'W' else C.create_string_buffer(128)
            n, v = S(), L()
            self.ok(self.colattr[mode](st, 1, 1011, b, C.sizeof(b), C.byref(n), C.byref(v)), 3, st, 'SQLColAttribute'+mode)
            require(b.value == (NAME if mode=='W' else NAME.encode('cp1251')), 'SQLColAttribute name mismatch')
            require(n.value == len(NAME)*(2 if mode=='W' else 1), 'SQLColAttribute name length mismatch')

    def prepared_text(self, h, effective, ctype, value, indicator_nts):
        enc = 'utf-16le' if ctype == -8 else ('cp1251' if effective else 'utf-8')
        raw = value.encode(enc)
        b = C.create_string_buffer(raw + (b'\0\0' if ctype == -8 else b'\0'))
        n = L(-3 if indicator_nts else len(raw))
        with self.handle(3, h) as st:
            self.ok(self.prepare['W'](st, textbuf(f'SELECT id FROM Parts WHERE "{NAME}"=?', 'W'), -3), 3, st, 'SQLPrepareW')
            self.ok(self.param(st, 1, 1, ctype, -9 if ctype == -8 else 12, 64, 0, b, C.sizeof(b), C.byref(n)), 3, st, 'SQLBindParameter')
            self.ok(self.execute(st), 3, st, 'SQLExecute')
            self.data(st, 1, 1, b'1')
            require(self.fetch(st) == 100, 'parameterized search: unexpected extra row')

    def chunked(self, h, ctype, codec):
        expected = LONG.encode(codec)
        term = 2 if ctype == -8 else 1
        capacity = 18 if term == 2 else 13
        parts = []
        received = warnings = 0
        with self.handle(3, h) as st:
            self.exec(st, 'SELECT longtext FROM Parts WHERE id=1')
            self.ok(self.fetch(st), 3, st, 'long fetch')
            for index in range(len(expected)+1):
                # Extra bytes outside the declared buffer must remain untouched.
                b = C.create_string_buffer(b'\xA5'*(capacity+8), capacity+8)
                n = L(-999)
                rc = self.get(st, 1, ctype, b, capacity, C.byref(n))
                # Snapshot diagnostics once. Werner consumes its record when read.
                diag = self.diagnostics(3, st) if rc not in (0, 100) else []
                require(b.raw[capacity:] == b'\xA5'*8, 'buffer guard changed')
                remaining = len(expected) - received
                detail = f'chunk={index+1} rc={rc} indicator={n.value} remaining={remaining} diagnostics={diag}'
                require(rc in (0, 1), f'unexpected long data status: {detail}')
                if remaining > capacity-term:
                    require(rc == 1, f'expected SQL_SUCCESS_WITH_INFO: {detail}')
                    require(any(d[0]=='01004' for d in diag), f'missing truncation diagnostic 01004: {detail}')
                    require(n.value in (remaining, -4), f'invalid truncation indicator: {detail}')
                    used = capacity-term
                    warnings += 1
                else:
                    require(rc == 0 and n.value == remaining, f'invalid final chunk: {detail}')
                    used = n.value
                require(b.raw[used:used+term] == b'\0'*term, f'chunk not terminated: {detail}')
                require(b.raw[:used] == expected[received:received+used], f'chunk bytes differ: {detail}')
                parts.append(b.raw[:used])
                received += used
                if rc == 0:
                    require(self.get(st, 1, ctype, b, capacity, C.byref(n)) == 100, 'missing SQL_NO_DATA after last chunk')
                    require(b.raw[capacity:] == b'\xA5'*8, 'buffer guard changed after SQL_NO_DATA')
                    break
            require(b''.join(parts) == expected, 'chunked text differs')
            require(warnings > 0, 'fixture did not exercise truncation')
            print(f'  CHUNKED: {codec} bytes={received} chunks={len(parts)} 01004={warnings} EOF=SQL_NO_DATA', flush=True)

    def numeric(self, h):
        for ctype, fmt, values in ((-25,'<q',[-2**63, 2**63-1]), (-27,'<Q',[2**64-1])):
            for val in values:
                for binding in (False, True):
                    self.value(h, f"SELECT '{val}'", struct.pack(fmt,val), ctype, binding)
        self.value(h, 'SELECT 1.25', struct.pack('<d',1.25), 8)

    def write_text(self, h, key, value, ctype):
        codec = 'cp1251' if ctype == 1 else 'utf-16le'
        raw = value.encode(codec)
        buf, n = C.create_string_buffer(raw + b'\0\0'), L(len(raw))
        with self.handle(3,h) as st:
            self.ok(self.prepare['W'](st,textbuf(f'INSERT INTO TextWrites VALUES({key},?)','W'),-3),3,st,'prepare text INSERT')
            self.ok(self.param(st,1,1,ctype,12 if ctype==1 else -9,128,0,buf,C.sizeof(buf),C.byref(n)),3,st,'bind text INSERT')
            self.ok(self.execute(st),3,st,'execute text INSERT')
        self.value(h,f'SELECT value FROM TextWrites WHERE id={key}',value.encode('utf-16le'),-8)

    def transaction(self, h):
        self.ok(self.setattr(h, 102, P(0), 0), 2, h, 'autocommit OFF')
        try:
            for end, key in ((1,91),(0,92)):
                with self.handle(3,h) as st:
                    self.exec(st, f'INSERT INTO Writes VALUES({key},0)')
                with self.handle(3,h) as st:
                    self.ok(self.prepare['W'](st, textbuf(f'UPDATE Writes SET big=? WHERE id={key}', 'W'),-3), 3,st,'prepare bigint UPDATE')
                    val,n = C.c_int64(2**63-1), L(8)
                    self.ok(self.param(st,1,1,-25,-5,19,0,C.byref(val),8,C.byref(n)),3,st,'bind bigint')
                    self.ok(self.execute(st),3,st,'execute bigint')
                self.ok(self.endtran(2,h,end),2,h,'rollback' if end==1 else 'commit')
        finally:
            self.ok(self.setattr(h,102,P(1),0),2,h,'autocommit ON')


def textbuf(text, mode):
    if mode == 'W' and C.sizeof(C.c_wchar) != 2:
        # SQLWCHAR remains two bytes in the Unicode unixODBC build.
        raw = (text + '\0').encode('utf-16le')
        return C.create_string_buffer(raw, len(raw))
    return C.create_unicode_buffer(text) if mode=='W' else C.create_string_buffer(text.encode('cp1251'))


def create_fixture(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(f'CREATE TABLE Parts(id INTEGER PRIMARY KEY, "{NAME}" VARCHAR(64), wide VARCHAR(64), longtext TEXT, nullable VARCHAR(64), empty VARCHAR(64), blob BLOB)')
        db.execute('INSERT INTO Parts VALUES(1,?,?,?,?,?,?)', (VALUE,WIDE,LONG,None,'',BLOB))
        db.execute('CREATE TABLE "Детали" (id INTEGER)')
        db.execute('CREATE TABLE Writes(id INTEGER PRIMARY KEY, big BIGINT)')
        db.execute('CREATE TABLE TextWrites(id INTEGER PRIMARY KEY, value VARCHAR(128))')


@contextmanager
def user_dsn(winreg, path, dll, oem, force, nowchar, driver_name=DRIVER):
    # Only randomly named test keys are created/deleted. No admin rights needed.
    name = 'CIS_TEST_' + uuid.uuid4().hex[:16]
    keypath = ODBC_INI + '\\' + name
    listpath = ODBC_INI + r'\ODBC Data Sources'
    view = winreg.KEY_WOW64_64KEY
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,keypath,0,winreg.KEY_READ|view):
            raise RuntimeError('Unexpected DSN name collision')
    except FileNotFoundError:
        pass
    made = listed = False
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,keypath,0,winreg.KEY_WRITE|view) as k:
            made = True
            for field,value in {'Driver':str(dll),'Database':str(path),'OEMCP':str(oem),'ForceOEMCP':str(force),'NoWCHAR':str(nowchar),'NoCreat':'1','NoTXN':'0','Timeout':'1000','StepAPI':'0','SyncPragma':'NORMAL','LoadExt':'','AttachAs':''}.items():
                winreg.SetValueEx(k,field,0,winreg.REG_SZ,value)
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,listpath,0,winreg.KEY_READ|winreg.KEY_WRITE|view) as k:
            try:
                winreg.QueryValueEx(k,name)
            except FileNotFoundError:
                pass
            else:
                raise RuntimeError('Unexpected DSN list name collision')
            winreg.SetValueEx(k,name,0,winreg.REG_SZ,driver_name)
            listed = True
        yield name
    finally:
        if listed:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,listpath,0,winreg.KEY_READ|winreg.KEY_WRITE|view) as k:
                try:
                    if winreg.QueryValueEx(k, name)[0] != driver_name:
                        raise RuntimeError("Temporary DSN registration changed")
                    winreg.DeleteValue(k, name)
                except FileNotFoundError:
                    pass
        if made:
            try:
                winreg.DeleteKeyEx(winreg.HKEY_CURRENT_USER, keypath, view, 0)
            except FileNotFoundError:
                pass


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--expect-version',default='3.55.0')
    ap.add_argument('--expected-dll-sha256', help='SHA256 from the Debian build log')
    ap.add_argument('--chunked-only', action='store_true', help='Run only the two long-string retrieval groups')
    args=ap.parse_args()
    if os.name!='nt' or struct.calcsize('P')!=8:
        ap.error('Windows x64 Python required')
    if not str(Path.cwd()).isascii() or any(c in str(Path.cwd()) for c in ';{}'):
        ap.error('Run from an ASCII directory, e.g. C:\\333')
    import winreg
    k32=C.WinDLL('kernel32.dll')
    require(k32.GetACP()==1251 and k32.GetThreadLocale() & 0xffff == 0x0419 and k32.AreFileApisANSI(), 'This test matrix requires ACP=1251, Russian thread locale and ANSI file APIs')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,ODBC_INST+'\\'+DRIVER,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
        dll=Path(winreg.QueryValueEx(key,'Driver')[0])
    require(dll.name.lower()=='sqlite3odbc-cis.dll' and dll.is_file(),'CIS fork registration invalid')
    digest=hashlib.sha256(dll.read_bytes()).hexdigest()
    print(f'Driver: {dll}\nSHA256: {digest}\nPython x64 ACP=1251',flush=True)
    if args.expected_dll_sha256:
        require(digest.lower()==args.expected_dll_sha256.lower(),'Installed DLL differs from expected build')
    o=ODBC()
    passed,failed=[],[]
    def test(label,fn):
        try:
            fn()
        except Exception as exc:
            failed.append(label)
            print(f'FAIL: {label}: {exc}',flush=True)
        else:
            passed.append(label)
            print(f'PASS: {label}',flush=True)
    with tempfile.TemporaryDirectory(prefix='cis_accept_',dir=os.getcwd()) as tmp, o.handle(1) as env:
        o.ok(o.setenv(env,200,P(3),0),1,env,'ODBC3')
        dbpath=Path(tmp)/'fixture.db'
        create_fixture(dbpath)
        if args.chunked_only:
            with user_dsn(winreg,dbpath,dll,1,0,0) as dsn:
                with o.connection(env,dsn,'SQLDriverConnectW',1,1,0) as (h,_):
                    o.value(h,'SELECT sqlite_version()',args.expect_version.encode('ascii'))
                    test('chunked ANSI',lambda:o.chunked(h,1,'cp1251'))
                    test('chunked WCHAR',lambda:o.chunked(h,-8,'utf-16le'))
            print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL',flush=True)
            if failed:
                print('FAILED GROUPS: '+ '; '.join(failed),flush=True)
            return int(bool(failed))
        for oem,force,nw in ((0,0,0),(1,0,0),(0,1,0),(1,1,0),(0,1,1)):
            with user_dsn(winreg,dbpath,dll,oem,force,nw) as dsn:
                for mode in 'AW':
                    for route,explicit in [('SQLConnect'+mode,None),('SQLDriverConnect'+mode,None),('SQLDriverConnect'+mode,0),('SQLDriverConnect'+mode,1)]:
                        effective=int(bool(force or (oem if explicit is None else explicit)))
                        label=f'{route} DSN OEMCP={oem} Force={force} NoWCHAR={nw} explicit={explicit}'
                        def run():
                            with o.connection(env,dsn,route,explicit,effective,nw) as (h,out):
                                o.value(h,'SELECT sqlite_version()',args.expect_version.encode('ascii'))
                                o.metadata(h,effective,nw,mode)
                                o.prepared_text(h,effective,1,VALUE,False)
                                o.prepared_text(h,effective,-8,VALUE,False)
                            if out is not None and force and explicit==0:
                                with o.connection(env,dsn,route,None,effective,nw,replay=out) as (h,_):
                                    o.value(h,f'SELECT "{NAME}" FROM Parts WHERE id=1',VALUE.encode('cp1251'))
                        test(label,run)
        with user_dsn(winreg,dbpath,dll,1,0,0) as dsn:
            with o.connection(env,dsn,'SQLDriverConnectW',1,1,0) as (h,_):
                test('ANSI SQL literal search',lambda:o.value(h,f'SELECT id FROM Parts WHERE "{NAME}"=\'{VALUE}\'',b'1',mode='A'))
                for ctype in (1,-8):
                    test(f'parameter SQL_NTS ctype={ctype}',lambda ctype=ctype:o.prepared_text(h,1,ctype,VALUE,True))
                for binding in (False,True):
                    for ctype in (1,-8):
                        test(f'NULL ctype={ctype} bound={binding}',lambda ctype=ctype,binding=binding:o.value(h,'SELECT nullable FROM Parts WHERE id=1',None,ctype,binding))
                        test(f'empty ctype={ctype} bound={binding}',lambda ctype=ctype,binding=binding:o.value(h,'SELECT empty FROM Parts WHERE id=1',b'',ctype,binding))
                    test(f'non-ANSI Unicode bound={binding}',lambda binding=binding:o.value(h,'SELECT wide FROM Parts WHERE id=1',WIDE.encode('utf-16le'),-8,binding))
                    test(f'BLOB bound={binding}',lambda binding=binding:o.value(h,'SELECT blob FROM Parts WHERE id=1',BLOB,-2,binding))
                test('write ANSI parameter and read as WCHAR',lambda:o.write_text(h,1,VALUE,1))
                test('write Unicode parameter outside CP1251',lambda:o.write_text(h,2,WIDE,-8))
                test('chunked ANSI',lambda:o.chunked(h,1,'cp1251'))
                test('chunked WCHAR',lambda:o.chunked(h,-8,'utf-16le'))
                test('bigint min/max and unsigned conversion',lambda:o.numeric(h))
                test('transaction commit/rollback and bigint binding',lambda:o.transaction(h))
                # Advisory: upstream reports READ_WRITE regardless of the requested mode.
                rc=o.setattr(h,101,P(1),0)
                diag=o.diagnostics(2,h) if rc!=0 else []
                actual,n=I(-1),I()
                ar=o.getattr(h,101,C.byref(actual),C.sizeof(actual),C.byref(n))
                print(f'OBSERVE: access mode request rc={rc} diagnostics={diag}; get rc={ar} mode={actual.value}',flush=True)
        def verify_disk():
            with closing(sqlite3.connect(dbpath)) as db:
                require(db.execute('SELECT id,big FROM Writes ORDER BY id').fetchall()==[(92,2**63-1)],'incorrect persisted transaction results')
                require(db.execute(f'SELECT "{NAME}",wide,longtext,nullable,empty,blob FROM Parts WHERE id=1').fetchone()==(VALUE,WIDE,LONG,None,'',BLOB),'fixture changed')
                require(db.execute('SELECT id,value FROM TextWrites ORDER BY id').fetchall()==[(1,VALUE),(2,WIDE)],'incorrect persisted text values')
                require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'integrity_check failed')
        test('independent SQLite integrity and persisted values',verify_disk)
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL',flush=True)
    if failed:
        print('FAILED GROUPS: '+ '; '.join(failed),flush=True)
    return int(bool(failed))


if __name__=='__main__':
    raise SystemExit(main())
