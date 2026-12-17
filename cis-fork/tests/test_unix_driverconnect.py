"""Exercise a locally built wide SQLite ODBC library via unixODBC."""
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import sys
import traceback


def check(driver, log):
    dm = C.CDLL('libodbc.so.2')
    ptr, small = C.c_void_p, C.c_short

    def fn(name, *args):
        f = getattr(dm, name)
        f.argtypes, f.restype = args, small
        return f

    def ok(rc, label):
        if rc not in (0, 1):
            raise RuntimeError(f'{label} returned {rc}')

    alloc = fn('SQLAllocHandle', small, ptr, C.POINTER(ptr))
    free = fn('SQLFreeHandle', small, ptr)
    disconnect = fn('SQLDisconnect', ptr)
    env = ptr()
    ok(alloc(1, None, C.byref(env)), 'Environment')
    try:
        ok(fn('SQLSetEnvAttr', ptr, C.c_int, ptr, C.c_int)(env, 200, ptr(3), 0), 'Version')
        for mode in ('A', 'W'):
            connect = fn('SQLDriverConnect'+mode, ptr, ptr, ptr, small, ptr, small, ptr, small)
            for counted in (True, False):
                dbc = ptr()
                ok(alloc(2, env, C.byref(dbc)), 'Connection')
                try:
                    text = f'DRIVER={driver};Database=:memory:;'
                    raw = text.encode('utf-8' if mode == 'A' else 'utf-16le')
                    units = len(raw) if mode == 'A' else len(raw) // 2
                    buf = C.create_string_buffer(raw + bytes(2))
                    length = units if counted else -3
                    print(mode, length, file=log)
                    ok(connect(dbc, None, buf, length, None, 0, None, 0), 'Connect')
                    ok(disconnect(dbc), 'Disconnect')
                finally:
                    free(2, dbc)
    finally:
        free(1, env)


if __name__ == '__main__':
    library = Path(sys.argv[1]).resolve()
    path = library.parent / datetime.now(timezone.utc).strftime('connect-%Y%m%dT%H%M%S.%fZ.log')
    print(path)
    with path.open('x') as log:
        try:
            check(library, log)
        except Exception:
            traceback.print_exc(file=log)
            raise
        print('PASS unixODBC ANSI and wide connections', file=log)
