#!/usr/bin/env python3
"""Focused Windows x64 NOSCAN acceptance, direct W and DM A/W.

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
NOSCAN=2
OFF,ON=0,1
UL=C.c_size_t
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
        self.prepare=fn('SQLPrepare'+mode,P,P,I)
        self.execute=fn('SQLExecute',P)
        self.numparams=fn('SQLNumParams',P,C.POINTER(S))
        self.close=fn('SQLFreeStmt',P,U)
        self.setattr=fn('SQLSetStmtAttr'+mode,P,I,P,I)
        self.getattr=fn('SQLGetStmtAttr'+mode,P,I,P,I,C.POINTER(I))
        # Legacy numeric APIs have no text; DM exports the unsuffixed entry.
        legacy='W' if direct else ''
        self.setopt=fn('SQLSetStmtOption'+legacy,P,U,UL)
        self.getopt=fn('SQLGetStmtOption'+legacy,P,U,P)
        self.setconnopt=fn('SQLSetConnectOption'+legacy,P,U,UL)
        self.getconnopt=fn('SQLGetConnectOption'+legacy,P,U,P)
        self.setconnattr=fn('SQLSetConnectAttr'+mode,P,I,P,I)
        self.getconnattr=fn('SQLGetConnectAttr'+mode,P,I,P,I,C.POINTER(I))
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

    def diagnostic(self,dbc,typ=2):
        state=C.create_string_buffer(6*self.unit)
        msg=C.create_string_buffer(1024*self.unit); native=I(); n=S()
        rc=self.rec(typ,dbc,1,state,C.byref(native),msg,1024,C.byref(n))
        if rc==NO_DATA: return rc,None
        self.ok(rc,'DBC diagnostic',allowed=(SUCCESS,INFO))
        return rc,self.decode(bytes(state))

    def full(self,dbc,text,expected,explicit=False):
        result=self.translate(dbc,text,explicit=explicit)
        require(result==(SUCCESS,expected,self.strlen(expected)),
                f'translation {text!r}: {result!r}, expected={expected!r}')
        require(self.diagnostic(dbc)[0]==NO_DATA,'stale DBC diagnostic')
        return result


    def value(self,stmt,expected,legacy=False):
        v=UL(0); guard=(UL*2)(0,0x12345678)
        if legacy:
            rc=self.getopt(stmt,NOSCAN,guard)
        else:
            n=I(-1)
            rc=self.getattr(stmt,NOSCAN,guard,0,C.byref(n))
            if self.direct:
                require(n.value==C.sizeof(v),f'SQLGetStmtAttr length={n.value}')
        self.ok(rc,'get NOSCAN')
        require(guard[0]==expected and guard[1]==0x12345678,
                f'NOSCAN expected={expected}, got={guard[0]}, guard={guard[1]:x}')

    def set(self,stmt,value,legacy=False,expected=SUCCESS):
        rc=(self.setopt(stmt,NOSCAN,value) if legacy else self.setattr(stmt,NOSCAN,P(value),0))
        self.ok(rc,'set NOSCAN',allowed=(expected,))

    def conn_value(self,dbc,expected,legacy=True):
        guard=(UL*2)(0,0x12345678)
        rc=(self.getconnopt(dbc,NOSCAN,guard) if legacy else
            self.getconnattr(dbc,NOSCAN,guard,0,None))
        self.ok(rc,'get connection default')
        require(guard[0]==expected and guard[1]==0x12345678,
                f'connection expected={expected}, got={guard[0]}, guard={guard[1]:x}')

    def conn_set(self,dbc,value,legacy=True,expected=SUCCESS):
        rc=(self.setconnopt(dbc,NOSCAN,value) if legacy else
            self.setconnattr(dbc,NOSCAN,P(value),0))
        self.ok(rc,'set connection default',allowed=(expected,))

    def select_one(self,stmt,sql,prepared=False):
        if prepared:
            self.ok(self.prepare(stmt,self.inbuf(sql),-3),'prepare')
            self.ok(self.execute(stmt),'execute')
        else:
            self.ok(self.exec(stmt,self.inbuf(sql),-3),'execdirect')
        self.ok(self.fetch(stmt),'fetch')
        out=C.create_string_buffer(32); n=L()
        self.ok(self.getdata(stmt,1,1,out,32,C.byref(n)),'getdata')
        require(out.value==b'1' and n.value==1,f'wrong result {out.value!r}')
        self.ok(self.close(stmt,0),'close result')

ESCAPE="SELECT 'a%b' LIKE 'a!%b' {escape '!'}"
NATIVE="SELECT 'a%b' LIKE 'a!%b' ESCAPE '!'"
TRANSLATED="SELECT 'a%b' LIKE 'a!%b'  ESCAPE '!'"


def run_tests(api,version,path,run):
    label=('DLL direct' if api.direct else 'DM')+f' ODBC{version} {api.mode}'
    with api.connection(path,version) as dbc:
        def attrs():
            with api.handle(3,dbc) as a, api.handle(3,dbc) as b:
                api.value(a,OFF); api.value(b,OFF)
                api.set(a,ON); api.value(a,ON); api.value(b,OFF)
                api.set(a,2,expected=ERROR)
                require(api.diagnostic(a,3)[1] in ('HY024','S1009'),'invalid NOSCAN state')
                api.value(a,ON)
                api.set(a,OFF,legacy=True)
                api.value(a,OFF); api.value(a,OFF,legacy=True)
                api.set(b,ON,legacy=True); api.value(b,ON); api.value(a,OFF)
                api.set(b,2,legacy=True,expected=ERROR)
                require(api.diagnostic(b,3)[1] in ('HY024','S1009'),'invalid legacy NOSCAN state')
                api.value(b,ON)
        run(label+' statement attribute + legacy option + isolation',attrs)

        def execution():
            with api.handle(3,dbc) as a, api.handle(3,dbc) as b:
                api.select_one(a,ESCAPE)
                api.select_one(a,ESCAPE,prepared=True)
                api.set(a,ON)
                api.ok(api.prepare(a,api.inbuf(ESCAPE),-3),'prepare braces with NOSCAN ON',allowed=(ERROR,))
                api.ok(api.exec(a,api.inbuf(ESCAPE),-3),'exec braces with NOSCAN ON',allowed=(ERROR,))
                api.select_one(a,NATIVE)
                api.select_one(a,NATIVE,prepared=True)
                api.select_one(b,ESCAPE)
                api.select_one(a,"SELECT 1 /* {escape '!'} ? */")
                api.set(a,OFF)
                api.select_one(a,ESCAPE)
        run(label+' execution and prepare OFF/ON/OFF',execution)

        def parameters_and_translation():
            with api.handle(3,dbc) as a:
                api.set(a,ON)
                sql="SELECT ? AS [x?], '{fn abs(1)} ?' /* ? { } */"
                api.ok(api.prepare(a,api.inbuf(sql),-3),'prepare parameter markers')
                n=S(-1); api.ok(api.numparams(a,C.byref(n)),'numparams')
                require(n.value==1,f'wrong parameter count {n.value}')
                api.full(dbc,ESCAPE,TRANSLATED)
                api.value(a,ON)
        run(label+' parameter counting + SQLNativeSql independence',parameters_and_translation)

        # Deprecated connection-level defaults are intended for ODBC 2.x
        # apps. Direct W also covers the compatibility attribute mapping.
        if api.direct or version==2:
            def defaults():
                api.conn_value(dbc,OFF)
                with api.handle(3,dbc) as old:
                    api.conn_set(dbc,ON)
                    api.conn_value(dbc,ON)
                    with api.handle(3,dbc) as new:
                        api.value(new,ON)
                        # Existing statement semantics are driver-defined;
                        # assert the driver's selected behavior only direct.
                        if api.direct: api.value(old,OFF)
                        api.conn_set(dbc,OFF,legacy=not api.direct)
                        api.conn_value(dbc,OFF,legacy=not api.direct)
                        if api.direct: api.value(new,ON)
                    with api.handle(3,dbc) as newer:
                        api.value(newer,OFF)
                if api.direct:
                    api.conn_set(dbc,2,legacy=False,expected=ERROR)
                    require(api.diagnostic(dbc)[1] in ('HY024','S1009'),'invalid default state')
                    api.conn_value(dbc,OFF,legacy=False)
            run(label+' legacy connection default inheritance',defaults)

    # Independent opt-in ILike conversion must not be disabled by NOSCAN.
    with api.connection(path,version,ilike=True) as dbc:
        def ilike():
            with api.handle(3,dbc) as stmt:
                api.set(stmt,ON)
                api.select_one(stmt,"SELECT 'a' ILIKE 'A'")
        run(label+' ILike remains independent',ilike)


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
    with tempfile.TemporaryDirectory(prefix='noscan_',dir=os.getcwd()) as tmp:
        path=Path(tmp)/'fixture.db'
        with closing(sqlite3.connect(path)) as db:
            db.executescript('CREATE TABLE Parts(id INTEGER); INSERT INTO Parts VALUES(42);')
            db.commit()
        before=hashlib.sha256(path.read_bytes()).hexdigest()
        for version in (2,3):
            for lib,mode,is_direct in ((direct,'W',True),(dm,'A',False),(dm,'W',False)):
                try: run_tests(API(lib,mode,is_direct),version,path,run)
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
        run('independent SQLite integrity and byte preservation',verify)
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL',flush=True)
    return bool(failed)


if __name__=='__main__':
    raise SystemExit(main())
