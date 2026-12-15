#!/usr/bin/env python3
"""Focused Windows x64 SQLNativeSql acceptance, direct W and DM A/W.

Uses only a disposable SQLite database and DSN-less connections.
No existing DSN is modified. Requires the expected installed DLL SHA-256.
"""
import argparse
from contextlib import contextmanager, closing
import ctypes as C
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile

P,S,U,I,L=C.c_void_p,C.c_short,C.c_ushort,C.c_int32,C.c_ssize_t
SUCCESS, INFO, ERROR, NO_DATA = 0,1,-1,100
DRIVER='SQLite3 ODBC Driver (CIS fork)'


def require(ok,msg):
    if not ok: raise AssertionError(msg)


class API:
    def __init__(self,lib,mode,direct):
        self.mode,self.direct=mode,direct
        self.unit=2 if mode=='W' else 1
        self.encoding='utf-16-le' if mode=='W' else 'ascii'
        def fn(name,*args):
            f=getattr(lib,name); f.restype,f.argtypes=S,args
            return f
        self.alloc=fn('SQLAllocHandle',S,P,C.POINTER(P))
        self.free=fn('SQLFreeHandle',S,P)
        self.setenv=fn('SQLSetEnvAttr',P,I,P,I)
        self.connect=fn('SQLDriverConnect'+mode,P,P,P,S,P,S,C.POINTER(S),U)
        self.disconnect=fn('SQLDisconnect',P)
        self.native=fn('SQLNativeSql'+mode,P,P,I,P,I,C.POINTER(I))
        self.rec=fn('SQLGetDiagRec'+mode,S,P,S,P,C.POINTER(I),P,S,C.POINTER(S))
        self.exec=fn('SQLExecDirect'+mode,P,P,I)
        self.fetch=fn('SQLFetch',P)
        self.getdata=fn('SQLGetData',P,U,S,P,L,C.POINTER(L))

    def encode(self,s):
        return s.encode(self.encoding)

    def strlen(self,s):
        return len(self.encode(s))//self.unit

    def inbuf(self,s,terminated=True):
        b=self.encode(s)+(b'\0'*self.unit if terminated else b'')
        return C.create_string_buffer(b,len(b))

    def decode(self,b):
        for i in range(0,len(b)-self.unit+1,self.unit):
            if b[i:i+self.unit]==b'\0'*self.unit:
                return b[:i].decode(self.encoding)
        raise AssertionError('missing terminator')

    def ok(self,rc,label,allowed=(SUCCESS,)):
        require(rc in allowed,f'{label}: rc={rc}')

    @contextmanager
    def handle(self,typ,parent=None):
        h=P()
        self.ok(self.alloc(typ,parent,C.byref(h)),f'alloc {typ}')
        try: yield h
        finally: self.ok(self.free(typ,h),f'free {typ}')

    @contextmanager
    def connection(self,path,version,ilike=False):
        with self.handle(1) as env:
            self.ok(self.setenv(env,200,P(version),0),'set version')
            with self.handle(2,env) as dbc:
                cs=(f'DRIVER={{{DRIVER}}};Database={path};NoCreat=1;'
                    f'OEMCP=0;CatalogMode=Standard;ILike={int(ilike)};')
                out=C.create_string_buffer(4096*self.unit); n=S()
                self.ok(self.connect(dbc,None,self.inbuf(cs),-3,out,4096,C.byref(n),0),
                        'connect',allowed=(SUCCESS,INFO))
                try: yield dbc
                finally: self.ok(self.disconnect(dbc),'disconnect')

    def translate(self,dbc,text,cap=4096,*,null=False,explicit=False,input_len=None):
        src=self.inbuf(text,not explicit); before=bytes(src)
        n=I(-777)
        capacity=max(cap,0)*self.unit
        out=(C.c_ubyte*(capacity+16))(*([0xa5]*(capacity+16)))
        length=(self.strlen(text) if explicit else -3) if input_len is None else input_len
        rc=self.native(dbc,src,length,None if null else out,cap,C.byref(n))
        require(bytes(src)==before,'input buffer changed')
        raw=bytes(out)
        require(raw[capacity:]==b'\xa5'*16,'output buffer guard changed')
        if null: require(raw==b'\xa5'*len(raw),'NULL output touched')
        result=None
        if not null and cap>0 and rc in (SUCCESS,INFO):
            result=self.decode(raw[:capacity])
        return rc,result,n.value

    def diagnostic(self,dbc):
        state=C.create_string_buffer(6*self.unit)
        msg=C.create_string_buffer(1024*self.unit); native=I(); n=S()
        rc=self.rec(2,dbc,1,state,C.byref(native),msg,1024,C.byref(n))
        if rc==NO_DATA: return rc,None
        self.ok(rc,'DBC diagnostic',allowed=(SUCCESS,INFO))
        return rc,self.decode(bytes(state))

    def full(self,dbc,text,expected,explicit=False):
        result=self.translate(dbc,text,explicit=explicit)
        require(result==(SUCCESS,expected,self.strlen(expected)),
                f'translation {text!r}: {result!r}, expected={expected!r}')
        require(self.diagnostic(dbc)[0]==NO_DATA,'stale DBC diagnostic')
        return result


def run_tests(api,version,path,run):
    label=('DLL direct' if api.direct else 'DM')+f' ODBC{version} {api.mode}'
    with api.connection(path,version) as dbc:
        def translation():
            cases=[
                ('SELECT 1','SELECT 1'),
                ("SELECT {d '2026-12-14'}","SELECT '2026-12-14'"),
                ('SELECT {fn abs(-1)}','SELECT  abs(-1)'),
                ("SELECT 'a%b' LIKE 'a!%b' {escape '!'}",
                 "SELECT 'a%b' LIKE 'a!%b'  ESCAPE '!'"),
                ("SELECT '{escape ''!''}'","SELECT '{escape ''!''}'"),
                ("SELECT 1 /* {escape '!'} ? ; */","SELECT 1 /* {escape '!'} ? ; */"),
                ("SELECT ?","SELECT ?"),
                ("SELECT 'a' ILIKE 'A'","SELECT 'a' ILIKE 'A'")]
            for src,expected in cases: api.full(dbc,src,expected)
            api.full(dbc,'SELECT 123','SELECT 123',explicit=True)
            if api.mode=='W':
                api.full(dbc,"SELECT 'Ёж 🙂'","SELECT 'Ёж 🙂'",explicit=True)
        run(label+' translation + input preservation',translation)

        def buffers():
            text="SELECT 'abcdef' LIKE 'a!%' {escape '!'}"
            expect="SELECT 'abcdef' LIKE 'a!%'  ESCAPE '!'"
            n=api.strlen(expect)
            r=api.translate(dbc,text,cap=0,null=True)
            require(r[0] in ((SUCCESS,) if api.direct else (SUCCESS,INFO)) and r[2]==n,
                    f'length-only query: {r!r}, expected={n}')
            r=api.translate(dbc,text,cap=n+1)
            require(r==(SUCCESS,expect,n),f'exact output: {r!r}')
            for cap in (1,5):
                r=api.translate(dbc,text,cap=cap)
                require(r==(INFO,expect[:cap-1],n),f'truncation cap={cap}: {r!r}')
                require(api.diagnostic(dbc)==(SUCCESS,'01004'),'missing DBC 01004')
            if api.direct:
                r=api.translate(dbc,text,cap=0)
                require(r==(INFO,None,n),f'zero-cap output: {r!r}')
                require(api.diagnostic(dbc)==(SUCCESS,'01004'),'zero cap diagnostic')
                for kwargs in ({'input_len':-2},{'cap':-1}):
                    r=api.translate(dbc,text,**kwargs)
                    require(r[0]==ERROR,f'invalid length accepted: {r!r}')
                    require(api.diagnostic(dbc)[1] in ('HY090','S1090'),'wrong invalid length SQLSTATE')
            if api.mode=='W':
                r=api.translate(dbc,"SELECT 'Ё🙂'",cap=11)
                require(r==(INFO,"SELECT 'Ё",12),f'surrogate truncation: {r!r}')
                require(api.diagnostic(dbc)==(SUCCESS,'01004'),'missing Unicode truncation diagnostic')
            api.full(dbc,'SELECT 1','SELECT 1')
            r=api.translate(dbc,"SELECT 'a' LIKE 'a' {escape !}")
            require(r[0]==ERROR,f'malformed escape accepted: {r!r}')
            require(api.diagnostic(dbc)[1] in ('HY000','S1000'),'wrong parse diagnostic')
            api.full(dbc,'SELECT 1','SELECT 1')
        run(label+' buffer lengths + DBC diagnostics',buffers)

        def no_execution():
            sql='CREATE TABLE MustNotExist(id INTEGER)'
            api.full(dbc,sql,sql)
            with api.handle(3,dbc) as stmt:
                native=api.full(dbc,"SELECT 'a%b' LIKE 'a!%b' {escape '!'}",
                               "SELECT 'a%b' LIKE 'a!%b'  ESCAPE '!'")[1]
                api.ok(api.exec(stmt,api.inbuf(native),-3),'execute translated SELECT')
                api.ok(api.fetch(stmt),'fetch')
                out=C.create_string_buffer(32); n=L()
                api.ok(api.getdata(stmt,1,1,out,32,C.byref(n)),'getdata')
                require(out.value==b'1' and n.value==1,'translated query result')
        run(label+' translation without execution + translated SELECT',no_execution)
    with api.connection(path,version,ilike=True) as dbc:
        run(label+' ILike option parity',lambda:
            api.full(dbc,"SELECT 'a' ILIKE 'A'","SELECT 'a' LIKE 'A'"))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--expected-dll-sha256',required=True)
    args=ap.parse_args()
    if os.name!='nt' or C.sizeof(P)!=8: ap.error('Windows x64 Python required')
    if not str(Path.cwd()).isascii() or any(c in str(Path.cwd()) for c in ';{}'):
        ap.error('Use an ASCII working directory without ; or braces')
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\ODBC\ODBCINST.INI'+'\\'+DRIVER,
                        0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k:
        dll=Path(winreg.QueryValueEx(k,'Driver')[0])
    digest=hashlib.sha256(dll.read_bytes()).hexdigest()
    print('DLL SHA256:',digest,flush=True)
    require(digest.lower()==args.expected_dll_sha256.lower(),'DLL hash mismatch')
    dm,direct=C.WinDLL('odbc32.dll'),C.WinDLL(str(dll))
    passed,failed=[],[]
    def run(label,f):
        try: f()
        except Exception as exc:
            failed.append(label); print('FAIL:',label,repr(exc),flush=True)
        else:
            passed.append(label); print('PASS:',label,flush=True)
    with tempfile.TemporaryDirectory(prefix='nativesql_',dir=os.getcwd()) as tmp:
        path=Path(tmp)/'fixture.db'
        with closing(sqlite3.connect(path)) as db:
            db.executescript('CREATE TABLE Parts(id INTEGER); INSERT INTO Parts VALUES(42);')
            db.commit()
        before=hashlib.sha256(path.read_bytes()).hexdigest()
        for version in (2,3):
            for lib,mode,is_direct in ((direct,'W',True),(dm,'A',False),(dm,'W',False)):
                api=API(lib,mode,is_direct)
                try: run_tests(api,version,path,run)
                except Exception as exc:
                    label=f'ODBC{version} {mode} direct={is_direct} setup/cleanup'
                    failed.append(label); print('FAIL:',label,repr(exc),flush=True)
        def verify():
            require(hashlib.sha256(path.read_bytes()).hexdigest()==before,'fixture bytes altered')
            with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
                require(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)],'integrity')
                require(db.execute('SELECT id FROM Parts').fetchall()==[(42,)],'data changed')
                require(db.execute("SELECT name FROM sqlite_master WHERE name='MustNotExist'").fetchall()==[],
                        'SQLNativeSql executed DDL')
        run('independent SQLite integrity and no DDL execution',verify)
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL',flush=True)
    return bool(failed)


if __name__=='__main__':
    raise SystemExit(main())
