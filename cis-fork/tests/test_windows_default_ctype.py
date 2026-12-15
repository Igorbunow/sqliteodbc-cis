#!/usr/bin/env python3
"""Focused Windows x64 SQL_C_DEFAULT acceptance, direct W and DM A/W.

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
import struct
import tempfile

P,S,U,I,L=C.c_void_p,C.c_short,C.c_ushort,C.c_int32,C.c_ssize_t
SUCCESS, INFO, ERROR, NO_DATA = 0,1,-1,100
DEFAULT=99
NEED_DATA=99
BIGMIN,BIGMAX=-(2**63),2**63-1
TEXT="Ёж"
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
        self.rec=fn('SQLGetDiagRec'+mode,S,P,S,P,C.POINTER(I),P,S,C.POINTER(S))
        self.exec=fn('SQLExecDirect'+mode,P,P,I)
        self.prepare=fn('SQLPrepare'+mode,P,P,I)
        self.execute=fn('SQLExecute',P)
        self.close=fn('SQLFreeStmt',P,U)
        self.setattr=fn('SQLSetStmtAttr'+mode,P,I,P,I)
        self.bind=fn('SQLBindCol',P,U,S,P,L,C.POINTER(L))
        self.bindparam=fn('SQLBindParameter',P,U,S,S,S,UL,S,P,L,C.POINTER(L))
        self.paramdata=fn('SQLParamData',P,C.POINTER(P))
        self.putdata=fn('SQLPutData',P,P,L)
        self.fetchscroll=fn('SQLFetchScroll',P,S,L)
        self.describe=fn('SQLDescribeCol'+mode,P,U,P,S,C.POINTER(S),C.POINTER(S),C.POINTER(UL),C.POINTER(S),C.POINTER(S))
        self.colattr=fn('SQLColAttributes'+mode,P,U,U,P,S,C.POINTER(S),C.POINTER(L))
        self.columns=fn('SQLColumns'+mode,P,P,S,P,S,P,S,P,S)
        self.fetch=fn('SQLFetch',P)
        self.getdata=fn('SQLGetData',P,U,S,P,L,C.POINTER(L))

    def encode(self,s):
        return s.encode(self.encoding)

    def inbuf(self,s,terminated=True):
        b=self.encode(s)+(b'\0'*self.unit if terminated else b'')
        return C.create_string_buffer(b,len(b))

    def ok(self,rc,label,allowed=(SUCCESS,)):
        require(rc in allowed,f'{label}: rc={rc}')

    @contextmanager
    def handle(self,typ,parent=None):
        h=P()
        self.ok(self.alloc(typ,parent,C.byref(h)),f'alloc {typ}')
        try: yield h
        finally: self.ok(self.free(typ,h),f'free {typ}')

    @contextmanager
    def connection(self,path,version,nowchar):
        with self.handle(1) as env:
            self.ok(self.setenv(env,200,P(version),0),'set version')
            with self.handle(2,env) as dbc:
                cs=(f'DRIVER={{{DRIVER}}};Database={path};NoCreat=1;'
                    f'OEMCP=0;CatalogMode=Standard;NoWCHAR={int(nowchar)};StepAPI=0;')
                out=C.create_string_buffer(4096*self.unit); n=S()
                self.ok(self.connect(dbc,None,self.inbuf(cs),-3,out,4096,C.byref(n),0),
                        'connect',allowed=(SUCCESS,INFO))
                try: yield dbc
                finally: self.ok(self.disconnect(dbc),'disconnect')

    def query(self,st,sql):
        self.ok(self.exec(st,self.inbuf(sql),-3),'exec '+sql)

    def result_type(self,st,col):
        name=C.create_string_buffer(256); length=S(); typ=S()
        size=UL(); scale=S(); nullable=S()
        self.ok(self.describe(st,col,name,128,C.byref(length),C.byref(typ),
                              C.byref(size),C.byref(scale),C.byref(nullable)),'describe')
        return typ.value,size.value

    def attr(self,st,col,field):
        value=L(-777); length=S()
        self.ok(self.colattr(st,col,field,None,0,C.byref(length),C.byref(value)),
                f'column attribute {field}')
        return value.value

    def read(self,st,col,ctype,expected):
        # Large enough for all supported types; independent guard beyond
        # the advertised payload, and check exact written bytes/indicator.
        size=128
        data=(C.c_ubyte*(size+16))(*([0xa5]*(size+16)))
        length=L(-999)
        self.ok(self.getdata(st,col,ctype,data,size,C.byref(length)),'getdata')
        require(bytes(data)[size:]==b'\xa5'*16,'getdata guard changed')
        if expected is None:
            require(length.value==-1,f'NULL indicator={length.value}')
        else:
            payload,indicator=expected
            require(length.value==indicator and bytes(data)[:len(payload)]==payload,
                f'column {col} indicator={length.value}, data={bytes(data)[:len(payload)]!r}, expected={expected!r}')
            # CHAR may NUL-pad the supplied buffer. Fixed/binary transfers
            # must not touch bytes beyond their own representation.
            if len(payload)==indicator:
                require(bytes(data)[len(payload):size]==b'\xa5'*(size-len(payload)),
                        f'column {col}: data beyond expected representation changed')

    def input(self,st,num,sqltype,data,length,buflen=0):
        self.ok(self.bindparam(st,num,1,DEFAULT,sqltype,64,0,data,buflen,C.byref(length)),
                f'bind param {num}')

    def assert_one(self,st):
        self.ok(self.fetch(st),'fetch verification')
        self.read(st,1,1,(b'1\0',1))
        require(self.fetch(st)==NO_DATA,'unexpected second verification row')


def num(fmt,value):
    return struct.pack('<'+fmt,value),struct.calcsize('<'+fmt)


def text_value(value,wide):
    raw=value.encode('utf-16-le' if wide else 'utf-8')
    return raw+(b'\0\0' if wide else b'\0'),len(raw)


def run_tests(api,version,path,run):
    label=('DLL direct' if api.direct else 'DM')+f' ODBC{version} {api.mode}'
    for nowchar in (False,True):
        prefix=label+f' NoWCHAR={int(nowchar)}'
        with api.connection(path,version,nowchar) as dbc:
            def getdata():
                with api.handle(3,dbc) as st:
                    api.query(st,'SELECT s,u,i,t,x,txt,b FROM Types ORDER BY id')
                    typ,size=api.result_type(st,6)
                    wide=typ in (-8,-9,-10)
                    # DM may expose ANSI metadata to an older ANSI app;
                    # always require DEFAULT to match its advertised type.
                    if api.direct or (version==3 and api.mode=='W') or nowchar:
                        require(wide==(not nowchar),f'text SQL type={typ}')
                    require(api.result_type(st,1)==(-5,19),'BIGINT metadata')
                    require(api.attr(st,1,3)==8,'BIGINT transfer length')
                    api.ok(api.fetch(st),'first fetch')
                    expected=(num('q',BIGMIN),num('Q',BIGMAX),num('I',2**32-1),
                              num('b',-128),num('d',-1.25),text_value(TEXT,wide),(b'\x01\x02\x03',3))
                    for col,value in enumerate(expected,1):
                        api.read(st,col,DEFAULT,value)
                    api.ok(api.fetch(st),'second fetch')
                    expected=(num('q',BIGMAX),num('Q',42),num('I',7),num('b',127),
                              num('d',2.5),text_value('ascii',wide),(b'\x04\x05',2))
                    for col,value in enumerate(expected,1): api.read(st,col,DEFAULT,value)
                    api.ok(api.fetch(st),'NULL fetch')
                    for col in range(1,8): api.read(st,col,DEFAULT,None)
                    require(api.fetch(st)==NO_DATA,'unexpected extra row')
            run(prefix+' getdata numeric/text/binary/NULL',getdata)

            def binding():
                with api.handle(3,dbc) as st:
                    v=(C.c_int64*2)(0,-8); n=L(-777)
                    # Bind before prepare; default fixed buffers ignore zero length.
                    api.ok(api.bind(st,1,DEFAULT,v,0,C.byref(n)),'bind before prepare')
                    api.ok(api.prepare(st,api.inbuf('SELECT s FROM Types WHERE id<=2 ORDER BY id'),-3),'prepare')
                    api.ok(api.execute(st),'execute')
                    for want in (BIGMIN,BIGMAX):
                        api.ok(api.fetch(st),'fetch bound row')
                        require(v[0]==want and v[1]==-8 and n.value==8,'bound BIGINT/guard')
                    require(api.fetch(st)==NO_DATA,'extra bound row')
                with api.handle(3,dbc) as st:
                    api.query(st,'SELECT txt FROM Types WHERE id=1')
                    wide=api.result_type(st,1)[0] in (-8,-9,-10)
                    buf=(C.c_ubyte*80)(*([0xa5]*80)); n=L()
                    api.ok(api.bind(st,1,DEFAULT,buf,64,C.byref(n)),'bind text')
                    api.ok(api.fetch(st),'fetch text')
                    payload,indicator=text_value(TEXT,wide)
                    require(bytes(buf)[:len(payload)]==payload and n.value==indicator,'bound text encoding')
                    require(bytes(buf)[64:]==b'\xa5'*16,'bound text guard')
            run(prefix+' default binding before prepare + text',binding)

            def params():
                with api.handle(3,dbc) as st:
                    sql="SELECT 1 WHERE typeof(?)='integer' AND ?=-9223372036854775808"
                    api.ok(api.prepare(st,api.inbuf(sql),-3),'prepare bigint')
                    v=C.c_int64(BIGMIN); n=L(8)
                    api.input(st,1,-5,C.byref(v),n); api.input(st,2,-5,C.byref(v),n)
                    api.ok(api.execute(st),'execute bigint')
                    api.assert_one(st)
                # ODBC 2 applications need not bind the later Unicode
                # SQL type through the DM. Direct W still verifies it.
                text_types=((12,False),(-9,True)) if api.direct or version==3 else ((12,False),)
                for sqltype,wide in text_types:
                    with api.handle(3,dbc) as st:
                        api.ok(api.prepare(st,api.inbuf('SELECT 1 FROM Types WHERE id=1 AND txt=?'),-3),'prepare text')
                        payload,indicator=text_value(TEXT,wide)
                        v=C.create_string_buffer(payload,len(payload)); n=L(indicator)
                        api.input(st,1,sqltype,v,n,len(payload))
                        api.ok(api.execute(st),'execute text')
                        api.assert_one(st)
                with api.handle(3,dbc) as st:
                    api.ok(api.prepare(st,api.inbuf('SELECT 1 FROM Types WHERE id=1 AND t=?'),-3),'prepare tinyint')
                    v=C.c_int8(-128); n=L(1); api.input(st,1,-6,C.byref(v),n)
                    api.ok(api.execute(st),'execute tinyint')
                    api.assert_one(st)
                if api.direct or version==3:
                    with api.handle(3,dbc) as st:
                        api.ok(api.prepare(st,api.inbuf('SELECT 1 WHERE ?=0'),-3),'prepare unsigned range')
                        v=C.c_uint64(2**63); n=L(8)
                        api.ok(api.bindparam(st,1,1,-27,-5,20,0,C.byref(v),8,C.byref(n)),
                               'bind unsigned input')
                        api.ok(api.execute(st),'reject unsigned integer outside SQLite range',allowed=(ERROR,))
                        state=C.create_string_buffer(6*api.unit); msg=C.create_string_buffer(1024*api.unit)
                        native=I(); length=S()
                        api.ok(api.rec(3,st,1,state,C.byref(native),msg,1024,C.byref(length)),'range diagnostic')
                        require(bytes(state)[:5*api.unit].decode(api.encoding)=='22003','unsigned range SQLSTATE')
            run(prefix+' default SQLBindParameter numeric and ANSI/WCHAR',params)

            def deferred():
                with api.handle(3,dbc) as st:
                    api.ok(api.prepare(st,api.inbuf('SELECT 1 FROM Types WHERE id=1 AND s=?'),-3),'prepare deferred')
                    v=C.c_int64(BIGMIN); token=P(123); n=L(-2)
                    api.input(st,1,-5,token,n)
                    api.ok(api.execute(st),'need data',allowed=(NEED_DATA,))
                    actual=P()
                    api.ok(api.paramdata(st,C.byref(actual)),'parameter token',allowed=(NEED_DATA,))
                    require(actual.value==token.value,'unexpected parameter token')
                    api.ok(api.putdata(st,C.byref(v),8),'put bigint')
                    api.ok(api.paramdata(st,C.byref(actual)),'finish parameter')
                    api.assert_one(st)
            run(prefix+' deferred default BIGINT parameter',deferred)

            def metadata():
                with api.handle(3,dbc) as st:
                    api.ok(api.columns(st,None,0,None,0,api.inbuf('Types'),-3,None,0),'SQLColumns')
                    rows={}
                    while True:
                        rc=api.fetch(st)
                        if rc==NO_DATA: break
                        api.ok(rc,'fetch catalog')
                        name=C.create_string_buffer(128); n=L()
                        api.ok(api.getdata(st,4,1,name,128,C.byref(n)),'catalog column name')
                        vals=[]
                        for col in (5,7,8):
                            v=I(); n=L()
                            api.ok(api.getdata(st,col,4,C.byref(v),4,C.byref(n)),'catalog number')
                            require(n.value==4,'catalog number size'); vals.append(v.value)
                        rows[name.value.decode('ascii')]=tuple(vals)
                    require(rows.get('s')==(-5,19,8),f'catalog s={rows.get("s")}')
                    require(rows.get('u')==(-5,20,8),f'catalog u={rows.get("u")}')
                    stype,size,transfer=rows['txt']
                    require(size==64 and transfer==(128 if stype in (-8,-9,-10) else 64),
                            f'catalog text defaults={rows["txt"]}')
                    for name,width in (('d',6),('tm',6),('ts',16)):
                        require(rows[name][2]==width,f'catalog {name} transfer={rows[name]}')
            run(prefix+' SQLColumns default transfer metadata',metadata)

            if version==3:
                def arrays():
                    with api.handle(3,dbc) as st:
                        api.ok(api.setattr(st,27,P(2),0),'row array size')
                        api.query(st,'SELECT s FROM Types WHERE id<=2 ORDER BY id')
                        v=(C.c_int64*3)(0,0,123); n=(L*3)(0,0,-123)
                        api.ok(api.bind(st,1,DEFAULT,v,0,n),'bind default array')
                        api.ok(api.fetchscroll(st,1,0),'fetchscroll array')
                        require(list(v)==[BIGMIN,BIGMAX,123] and list(n)==[8,8,-123],
                                f'array values/indicators {list(v)} {list(n)}')
                    with api.handle(3,dbc) as st:
                        api.query(st,'CREATE TEMP TABLE ParamArray(v BIGINT)')
                    with api.handle(3,dbc) as st:
                        api.ok(api.prepare(st,api.inbuf('INSERT INTO ParamArray VALUES(?)'),-3),'prepare array insert')
                        api.ok(api.setattr(st,22,P(2),0),'paramset size')
                        v=(C.c_int64*2)(BIGMIN,BIGMAX); n=(L*2)(8,8)
                        api.ok(api.bindparam(st,1,1,DEFAULT,-5,19,0,v,0,n),'bind default parameter array')
                        api.ok(api.execute(st),'execute parameter array')
                    with api.handle(3,dbc) as st:
                        api.query(st,"SELECT 1 WHERE (SELECT count(*) FROM ParamArray)=2 AND (SELECT min(v) FROM ParamArray)=-9223372036854775808 AND (SELECT max(v) FROM ParamArray)=9223372036854775807")
                        api.assert_one(st)
                    with api.handle(3,dbc) as st:
                        api.query(st,'DROP TABLE ParamArray')
                run(prefix+' fixed-width row and parameter arrays',arrays)


FIXTURE=[(1,BIGMIN,BIGMAX,2**32-1,-128,-1.25,TEXT,b'\x01\x02\x03',
          '2026-12-15','12:34:56','2026-12-15 12:34:56'),
         (2,BIGMAX,42,7,127,2.5,'ascii',b'\x04\x05',
          '2026-12-16','13:45:00','2026-12-16 13:45:00'),
         (3,None,None,None,None,None,None,None,None,None,None)]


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
    with tempfile.TemporaryDirectory(prefix='default_ctype_',dir=os.getcwd()) as tmp:
        path=Path(tmp)/'fixture.db'
        with closing(sqlite3.connect(path)) as db:
            db.execute('CREATE TABLE Types(id INTEGER,s BIGINT,u "BIGINT UNSIGNED",i "INTEGER UNSIGNED",t TINYINT,x REAL,txt VARCHAR(64),b BLOB,d DATE,tm TIME,ts TIMESTAMP)')
            db.executemany('INSERT INTO Types VALUES(?,?,?,?,?,?,?,?,?,?,?)',FIXTURE)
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
                require(db.execute('SELECT * FROM Types ORDER BY id').fetchall()==FIXTURE,'data changed')
        run('independent SQLite integrity and byte preservation',verify)
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL',flush=True)
    return bool(failed)


if __name__=='__main__':
    raise SystemExit(main())
