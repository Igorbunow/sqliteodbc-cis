import ctypes as C
import sys
from pathlib import Path
from test_windows_diagnostics import API,P,S,I,SQL_DIAG_MESSAGE_TEXT
lib=C.CDLL('libodbc.so.2')
api=API(lib,'A',False)
w=API(lib,'W',False)
driver=Path(sys.argv[1]).resolve()
with api.handle(1) as env:
    api.ok(api.setenv(env,200,P(3),0),'v3')
    with api.handle(2,env) as dbc:
        rc=api.connect(dbc,None,api.text('DRIVER={'+str(driver)+'};'),-3,None,0,None,0)
        if rc!=0: print('connect',rc,api.rec(2,dbc))
        api.ok(rc,'connect')
        try:
            with api.handle(3,dbc) as st:
                assert api.exec(st,api.text('select 1'),-3)==-1
                print('rec',api.rec(3,st),api.rec(3,st,cap=3))
                for cap in (0,8,20):
                    print('W',cap,w.field(3,st,SQL_DIAG_MESSAGE_TEXT,cap=cap,null=cap==0))
                for name in ('SQLGetDiagField','SQLGetDiagFieldA'):
                    f=getattr(lib,name)
                    f.restype,f.argtypes=api.diagfield.restype,api.diagfield.argtypes
                    for n in (0,3,10):
                        out=C.create_string_buffer(n) if n else None
                        size=S(-1)
                        rc=f(3,st,1,SQL_DIAG_MESSAGE_TEXT,out,n,C.byref(size))
                        print(name,n,rc,size.value,out.raw if out else None)
        finally:api.ok(api.disconnect(dbc),'disconnect')
