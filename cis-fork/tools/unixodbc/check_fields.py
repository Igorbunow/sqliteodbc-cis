"""Compare ANSI message fields to a complete UTF-16 record on a Unicode driver."""
import ctypes as C
import os
import sys
from pathlib import Path

from test_windows_diagnostics import API, P, S, SQL_DIAG_MESSAGE_TEXT, require


def field(fn, st, cap, null=False, count=True, record=1):
    guard = b'\xa5' * 16
    out = C.create_string_buffer(b'\xa5' * max(0,cap) + guard, max(0,cap)+len(guard))
    n = S(-999)
    rc = fn(3, st, record, SQL_DIAG_MESSAGE_TEXT, None if null else out, cap, C.byref(n) if count else None)
    require(out.raw[max(cap,0):] == guard, 'guard changed')
    return rc, n.value, out.raw[:max(cap,0)]


def check(lib, st, expected, wide):
    rc, state, code, msg, chars = wide.rec(3, st)
    require(rc==0 and expected in msg, (state, code, msg[:75]))
    raw = msg.encode('utf-8')
    n=len(raw)
    require(wide.field(3, st, SQL_DIAG_MESSAGE_TEXT, cap=0, null=True)==(0,None,2*chars),'W length')
    tests=0
    for name in ('SQLGetDiagFieldA','SQLGetDiagField'):
        fn=getattr(lib,name)
        fn.argtypes,fn.restype=wide.diagfield.argtypes,wide.diagfield.restype
        require(field(fn,st,0,True)==(0,n,b''), f'{name} NULL length expected {n}, got {field(fn,st,0,True)}')
        require(field(fn,st,-1)[0]==-1, 'Negative field capacity')
        require(field(fn,st,12,record=2)[0]==100, 'Unexpected second diagnostic')
        for cap in sorted({0,1,2,3,5,8,9,10,17,18,19,n-1,n,n+1,n+7}):
            for count in [True,False]:
                rc, length, buf=field(fn,st,cap,count=count)
                require(length==(n if count else -999),f'{name} length {length} capacity {cap}, expected {n}')
                require(rc==(1 if cap<=n else 0),f'{name} capacity {cap} rc={rc}')
                if cap:
                    want=raw[:cap-1]+b'\0'
                    require(buf[:len(want)]==want, f'{name} {cap} returned {buf[:44]!r}, expected {want[:44]!r}')
                tests+=1
        require(wide.rec(3,st)[3]==msg, 'record changed')
        require(wide.field(3,st,SQL_DIAG_MESSAGE_TEXT,cap=2*(chars+1))==(0,msg,2*chars),'W retry')
    print('PASS',expected[:20], 'W characters',chars,'UTF-8 bytes',n,'ANSI reads',tests)


def integers(lib, st, wide):
    """Exercise both ANSI exports and the W control on one driver record."""
    for name in ('SQLGetDiagField', 'SQLGetDiagFieldA', 'SQLGetDiagFieldW'):
        fn = getattr(lib, name)
        fn.argtypes, fn.restype = wide.diagfield.argtypes, wide.diagfield.restype
        # SQL_DIAG_NATIVE, SQL_DIAG_ROW_NUMBER, SQL_DIAG_COLUMN_NUMBER
        for field_id, value in ((5, C.c_int32(19)), (-1248, C.c_ssize_t(0x1234567)), (-1247, C.c_int32(8))):
            width = C.sizeof(value)
            for capacity in (0, width, 16):
                for record in (1, 2):
                    buf = (C.c_uint64 * 2)()
                    C.memset(buf, 0xa5, C.sizeof(buf))
                    rc = fn(3, st, record, field_id, buf, capacity, None)
                    prefix = bytes(value) if record == 1 else b''
                    require(rc == (0 if record == 1 else 100) and
                            bytes(buf) == prefix + b'\xa5' * (C.sizeof(buf) - len(prefix)),
                            (name, field_id, capacity, record, rc, bytes(buf)))
    print('PASS 54 integer diagnostic reads and missing records')


def main():
    driver=Path(sys.argv[1]).resolve(strict=True)
    lib=C.CDLL('libodbc.so.2')
    w=API(lib,'W',False)
    with w.handle(1) as env:
        w.ok(w.setenv(env,200,P(3),0),'v3')
        with w.handle(2,env) as dbc:
            cs='DRIVER={'+str(driver)+'};Database=:memory:;'
            w.ok(w.connect(dbc,None,w.text(cs),-3,None,0,None,0),'connect')
            try:
                with w.handle(3,dbc) as st:
                    names=['UNIT TEST'] if driver.name=='both.so' else ['Plain','ПроверкаЁ','測試','a'*620]
                    for name in names:
                        require(w.exec(st,w.text('SELECT * FROM "' +name+'"'),-3)==-1,'missing table')
                        check(lib,st,name,w)
                        if driver.name == 'both.so':
                            integers(lib, st, w)
            finally:
                w.ok(w.disconnect(dbc),'disconnect')
    for line in Path('/proc/self/maps').read_text().splitlines():
        if '/libodbc' in line and 'r-xp' in line:
            print('LOADED',line.split()[-1])
if __name__=='__main__':main()
