#!/usr/bin/env python3
"""Inspect an existing test DSN via ODBC 2-style allocation and catalog bindings.
No registry changes or SQL writes. Run against disposable CIS fixture only.
"""
import argparse
import ctypes as C
import sys

P, S, U, I, L, UL = C.c_void_p, C.c_short, C.c_ushort, C.c_int32, C.c_ssize_t, C.c_size_t


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dsn', required=True, help='Existing test DSN')
    args = ap.parse_args()
    if sys.platform != 'win32' or C.sizeof(P) != 8:
        ap.error('64-bit Windows Python is required')
    if ';' in args.dsn or '{' in args.dsn or '}' in args.dsn or not args.dsn.strip():
        ap.error('Use a simple test DSN name')
    dm = C.WinDLL('odbc32.dll')
    def api(name, *types):
        f = getattr(dm, name)
        f.argtypes, f.restype = types, S
        return f
    allocenv = api('SQLAllocEnv', C.POINTER(P))
    allocdbc = api('SQLAllocConnect', P, C.POINTER(P))
    allocstmt = api('SQLAllocStmt', P, C.POINTER(P))
    freeenv = api('SQLFreeEnv', P)
    freedbc = api('SQLFreeConnect', P)
    freestmt = api('SQLFreeStmt', P, U)
    disconnect = api('SQLDisconnect', P)
    connect = api('SQLDriverConnectW', P, P, P, S, P, S, C.POINTER(S), U)
    columns = api('SQLColumnsW', P, P, S, P, S, P, S, P, S)
    bind = api('SQLBindCol', P, U, S, P, L, C.POINTER(L))
    fetch = api('SQLFetch', P)
    info = api('SQLGetInfoW', P, U, P, S, C.POINTER(S))
    describe = api('SQLDescribeColA', P, U, P, S, C.POINTER(S), C.POINTER(S), C.POINTER(UL), C.POINTER(S), C.POINTER(S))
    diag = api('SQLGetDiagRecW', S, P, S, P, C.POINTER(I), P, S, C.POINTER(S))
    def diagnostics(kind, handle):
        out = []
        for j in range(1, 17):
            state, msg, native, n = C.create_unicode_buffer(6), C.create_unicode_buffer(2048), I(), S()
            rc = diag(kind, handle, j, state, C.byref(native), msg, len(msg), C.byref(n))
            if rc not in (0, 1):
                break
            out.append((state.value, native.value, msg.value))
        return out
    def check(rc, kind, h, label):
        if rc != 0:
            d = diagnostics(kind, h)
            print(f'{label}: rc={rc}, diagnostics={d!r}')
            if rc != 1:
                raise RuntimeError(label)
    def text(b, n):
        if n == -1:
            return 'NULL'
        if n < 0 or n >= C.sizeof(b):
            return f'INVALID_OR_TRUNCATED_LEN={n}'
        raw = b.raw[:n]
        return f'{raw.hex()} ACP={raw.decode("mbcs", "replace")!r} UTF8={raw.decode("utf-8", "replace")!r}'
    kernel = C.WinDLL('kernel32.dll')
    print(f'DSN={args.dsn!r} ACP={kernel.GetACP()} OEMCP={kernel.GetOEMCP()} ThreadLocale={kernel.GetThreadLocale():#x} FileApisANSI={kernel.AreFileApisANSI()}')
    e, h = P(), P()
    if allocenv(C.byref(e)) != 0:
        raise RuntimeError('SQLAllocEnv failed')
    connected = False
    try:
        check(allocdbc(e, C.byref(h)), 1, e, 'SQLAllocConnect')
        ins, outs, n = C.create_unicode_buffer('DSN=' + args.dsn + ';'), C.create_unicode_buffer(4096), S()
        check(connect(h, None, ins, -3, outs, len(outs), C.byref(n), 0), 2, h, 'SQLDriverConnectW')
        connected = True
        # Do not print the full connection string; it may contain credentials.
        for item in outs.value.split(';'):
            k, sep, v = item.partition('=')
            if sep and k.strip().lower() in ('oemcp', 'nowchar', 'forceoemcp', 'unicodesearch'):
                print('Returned', k, '=', v)
        for code, name in ((6,'DRIVER_NAME'), (7,'DRIVER_VER'), (18,'DBMS_VER'), (16,'DATABASE_NAME')):
            b, n = C.create_unicode_buffer(2048), S()
            check(info(h, code, b, C.sizeof(b), C.byref(n)), 2, h, 'SQLGetInfoW '+name)
            print(name, '=', repr(b.value))
        for table in ('Component', 'Component_RU', 'TMPPRTS'):
            st = P()
            check(allocstmt(h, C.byref(st)), 2, h, 'SQLAllocStmt')
            try:
                check(columns(st, None, -3, None, -3, C.create_unicode_buffer(table), -3, None, -3), 3, st, 'SQLColumnsW')
                print('\nTABLE', table)
                # SQLDescribeColA describes the catalog result itself, not the base table.
                for idx in (4,5,6):
                    b, n, typ, sz, scale, nullable = C.create_string_buffer(256), S(), S(), UL(), S(), S()
                    check(describe(st, idx, b, len(b), C.byref(n), C.byref(typ), C.byref(sz), C.byref(scale), C.byref(nullable)), 3, st, 'SQLDescribeColA')
                    print(f'Catalog column {idx} {b.value!r}: SQL type={typ.value}, size={sz.value}')
                # Match Capture: bind catalog columns 1..11, CHAR or LONG, 256/4 bytes.
                buffers, lengths = {}, {}
                for idx in range(1,12):
                    numeric = idx in (5,7,8,9,10,11)
                    b = I() if numeric else C.create_string_buffer(256)
                    n = L(-999)
                    buffers[idx], lengths[idx] = b,n
                    check(bind(st, idx, 4 if numeric else 1, C.byref(b), C.sizeof(b), C.byref(n)), 3, st, 'SQLBindCol')
                count = 0
                while True:
                    rc = fetch(st)
                    if rc == 100:
                        break
                    check(rc, 3, st, 'SQLFetch')
                    count += 1
                    def num(i):
                        return 'NULL' if lengths[i].value == -1 else buffers[i].value
                    print(f'row={count} name=[{text(buffers[4], lengths[4].value)}] '
                          f'DATA_TYPE={num(5)} TYPE_NAME={buffers[6].value!r} '
                          f'PRECISION={num(7)} LENGTH={num(8)} SCALE={num(9)} RADIX={num(10)} NULLABLE={num(11)}')
                print('rows:', count)
            finally:
                check(freestmt(st, 1), 2, h, 'SQLFreeStmt')
    finally:
        if connected:
            disconnect(h)
        if h.value:
            freedbc(h)
        freeenv(e)
    print('Probe completed (observations, not an OrCAD acceptance verdict).')


if __name__ == '__main__':
    main()
