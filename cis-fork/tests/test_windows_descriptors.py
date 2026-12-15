"""Inspect descriptor behavior through Windows ODBC using a disposable DSN."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
import subprocess
import sys
import traceback

from test_windows_odbc import I, P, S, U, ODBC, textbuf
from test_windows_trace import ROOT, main

ATTRIBUTES = {
    'app_row': 10010,
    'app_param': 10011,
    'imp_row': 10012,
    'imp_param': 10013,
}
PROBES = ('functions', 'explicit', *ATTRIBUTES)


def worker(name, probe):
    C.WinDLL('kernel32').SetErrorMode(0x0001 | 0x0002)
    api = ODBC()
    dm = C.WinDLL('odbc32.dll')
    getfunc = dm.SQLGetFunctions
    getfunc.argtypes, getfunc.restype = [P, U, C.POINTER(U)], S
    getstmt = dm.SQLGetStmtAttrW
    getstmt.argtypes, getstmt.restype = [P, I, P, I, C.POINTER(I)], S
    getfield = dm.SQLGetDescFieldW
    getfield.argtypes, getfield.restype = [P, S, S, P, I, C.POINTER(I)], S

    def report(label, rc, kind, handle):
        diag = api.diagnostics(kind, handle) if rc in (-1, 1) else []
        print(label, 'rc', rc, 'diagnostics', diag, flush=True)

    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC version')
        with api.handle(2, env) as dbc:
            api.ok(api.connect['W'](dbc, textbuf(name, 'W'), -3, None, 0, None, 0),
                   2, dbc, 'Connect')
            try:
                if probe == 'functions':
                    for label, function in [('SQLCopyDesc', 1004), ('SQLGetDescField', 1008),
                                            ('SQLGetDescRec', 1009), ('SQLSetDescField', 1017),
                                            ('SQLSetDescRec', 1018)]:
                        supported = U(0xffff)
                        rc = getfunc(dbc, function, C.byref(supported))
                        report(label, rc, 2, dbc)
                        print('supported', supported.value, flush=True)
                elif probe == 'explicit':
                    desc = P()
                    rc = api.alloc(4, dbc, C.byref(desc))
                    report('SQLAllocHandle DESC', rc, 2, dbc)
                    print('descriptor returned', bool(desc.value), flush=True)
                    if rc in (0, 1) and desc.value:
                        report('SQLFreeHandle DESC', api.free(4, desc), 2, dbc)
                else:
                    with api.handle(3, dbc) as stmt:
                        api.exec(stmt, 'SELECT id FROM sample')
                        desc, length = P(), I()
                        rc = getstmt(stmt, ATTRIBUTES[probe], C.byref(desc),
                                     C.sizeof(desc), C.byref(length))
                        report('SQLGetStmtAttr ' + probe, rc, 3, stmt)
                        print('descriptor returned', bool(desc.value), 'length', length.value,
                              flush=True)
                        if rc in (0, 1) and desc.value:
                            count, size = S(-123), I()
                            rc = getfield(desc, 0, 1001, C.byref(count),
                                          C.sizeof(count), C.byref(size))
                            report('SQLGetDescField SQL_DESC_COUNT', rc, 4, desc)
                            print('count', count.value, 'length', size.value, flush=True)
            finally:
                api.ok(api.disconnect(dbc), 2, dbc, 'Disconnect')


def checks(reg, key, api, dbc, name):
    for probe in PROBES:
        print('---', probe, '---', flush=True)
        try:
            result = subprocess.run([sys.executable, '-X', 'utf8', '-u', __file__, '--worker', name, probe],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding='utf8', errors='replace', timeout=30)
            print(result.stdout, end='', flush=True)
            print('worker exit code', result.returncode, flush=True)
        except subprocess.TimeoutExpired as exc:
            output = exc.stdout or b''
            if isinstance(output, bytes):
                output = output.decode('utf8', errors='replace')
            print(output, end='', flush=True)
            print('worker timed out', flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--worker' and sys.argv[3] in PROBES:
        worker(sys.argv[2], sys.argv[3])
    else:
        logs = ROOT / 'logs'
        logs.mkdir(exist_ok=True)
        log = logs / datetime.now(timezone.utc).strftime('descriptors-%Y%m%dT%H%M%S.%fZ.log')
        print('Log:', log)
        failed = False
        with log.open('x', encoding='utf8', buffering=1) as stream:
            with redirect_stdout(stream), redirect_stderr(stream):
                try:
                    main(checks)
                    print('DIAGNOSTIC COMPLETE')
                except Exception:
                    traceback.print_exc()
                    print('DIAGNOSTIC FAILED')
                    failed = True
        print('DIAGNOSTIC FAILED' if failed else 'DIAGNOSTIC COMPLETE', '- see', log)
        if failed:
            raise SystemExit(1)
