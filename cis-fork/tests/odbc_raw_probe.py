#!/usr/bin/env python3
"""Read-only ODBC API probe against a disposable SQLite database (Windows x64).
No external Python packages. Run from a directory with an ASCII path.
"""
import argparse
import ctypes as C
import os
import sqlite3
import struct
import tempfile
from pathlib import Path

NAME = 'количество'
VALUE = 'Резистор Ёж 10 кОм'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dsn', default='TEST_WERNER')
    ap.add_argument('--expect-force', choices=('0','1'), help='Assert explicit CHAR/WCHAR result bytes for this DSN policy')
    ap.add_argument('--bigint-only', action='store_true', help='Focused 64-bit numeric and SQLGetInfo test; one W connection')
    ap.add_argument('--expect-sqlite-version', help='Assert the runtime SQLite version via SELECT sqlite_version() on each tested ODBC connection')
    args = ap.parse_args()
    failures = []
    current_oemcp = 0
    if os.name != 'nt' or struct.calcsize('P') != 8:
        ap.error('64-bit Windows Python required')
    if not args.dsn.isascii() or any(ch in args.dsn for ch in ';{}='):
        ap.error('Use an ASCII test DSN name without delimiters')
    if not str(Path.cwd()).isascii() or ';' in str(Path.cwd()):
        ap.error('Run from an ASCII directory without semicolons, e.g. C:\\333')

    P, S, U, I, L, UL = C.c_void_p, C.c_short, C.c_ushort, C.c_int, C.c_ssize_t, C.c_size_t
    dm = C.WinDLL('odbc32.dll')
    k32 = C.WinDLL('kernel32.dll')
    def api(name, *types):
        f = getattr(dm, name)
        f.restype = S
        f.argtypes = types
        return f
    alloc = api('SQLAllocHandle', S, P, C.POINTER(P))
    free = api('SQLFreeHandle', S, P)
    setenv = api('SQLSetEnvAttr', P, I, P, I)
    disconnect = api('SQLDisconnect', P)
    fetch = api('SQLFetch', P)
    getdata = api('SQLGetData', P, U, S, P, L, C.POINTER(L))
    bindcol = api('SQLBindCol', P, U, S, P, L, C.POINTER(L))
    diag = api('SQLGetDiagRecW', S, P, S, P, C.POINTER(I), P, S, C.POINTER(S))
    getinfo = api('SQLGetInfoW', P, U, P, S, C.POINTER(S))
    getinfo_a = api('SQLGetInfoA', P, U, P, S, C.POINTER(S))
    connect = {m: api('SQLDriverConnect'+m, P, P, P, S, P, S, C.POINTER(S), U) for m in 'AW'}
    columns = {m: api('SQLColumns'+m, P, P, S, P, S, P, S, P, S) for m in 'AW'}
    execute = {m: api('SQLExecDirect'+m, P, P, I) for m in 'AW'}
    describe = {m: api('SQLDescribeCol'+m, P, U, P, S, C.POINTER(S), C.POINTER(S), C.POINTER(UL), C.POINTER(S), C.POINTER(S)) for m in 'AW'}
    attr = {m: api('SQLColAttribute'+m, P, U, U, P, S, C.POINTER(S), C.POINTER(L)) for m in 'AW'}
    acp, oem = k32.GetACP(), k32.GetOEMCP()
    print(f'Python x64 | ACP={acp} OEMCP={oem} ThreadLocale=0x{k32.GetThreadLocale():04X} FileApisANSI={k32.AreFileApisANSI()}')
    print(f'DSN={args.dsn} | expected name={NAME!r} value={VALUE!r}')
    print('All connections use a disposable database, not the registered database path.')

    def check(rc, label, htype, handle):
        if rc == 0:
            return
        messages = []
        if handle:
            for rec in range(1, 12):
                state = C.create_unicode_buffer(6)
                msg = C.create_unicode_buffer(1024)
                native, size = I(), S()
                r = diag(htype, handle, rec, state, C.byref(native), msg, len(msg), C.byref(size))
                if r not in (0, 1):
                    break
                messages.append(f'{state.value} {native.value} {msg.value}')
        print(f'  {label}: rc={rc} ' + ' | '.join(messages))
        if rc != 1:
            raise RuntimeError(f'{label}: rc={rc}')

    def buf(text, mode):
        return C.create_unicode_buffer(text) if mode == 'W' else C.create_string_buffer(text.encode(f'cp{acp}'))

    def dump(label, raw, wide, length, expected=None):
        if length < 0:
            print(f'  {label}: indicator={length}')
            if args.expect_force is not None and ('/CHAR' in label or '/WCHAR' in label):
                failures.append(f'{label}: unexpected indicator {length}')
            return
        data = raw[:min(length, len(raw))]
        encs = ['utf-16le'] if wide is True else list(dict.fromkeys(['utf-8', f'cp{acp}', 'cp1251', f'cp{oem}'] + (['utf-16le'] if wide is None else [])))
        out = []
        for enc in encs:
            try:
                t = data.decode(enc)
                out.append(f'{enc}={t!r}' + (' [MATCH]' if t == expected else ''))
            except UnicodeError:
                out.append(f'{enc}=INVALID')
        print(f'  {label}: bytes={length} hex={data.hex(" ")} | ' + ' | '.join(out))
        if args.expect_force is not None and ('/CHAR' in label or '/WCHAR' in label):
            enc = 'utf-16le' if wide else (f'cp{acp}' if (args.expect_force == '1' or current_oemcp) else 'utf-8')
            if data != expected.encode(enc):
                failures.append(f'{label}: expected {enc}')

    def statement(dbc, mode, catalog, ctype, binding):
        st = P()
        check(alloc(3, dbc, C.byref(st)), 'alloc stmt', 2, dbc)
        wide = None if ctype == 99 else ctype == -8
        target = 4 if catalog else 1
        expected = NAME if catalog else VALUE
        label = ('SQLColumns' if catalog else 'SELECT') + mode + ('/SQLBindCol' if binding else '/SQLGetData') + ({1: '/CHAR', -8: '/WCHAR', 99: '/DEFAULT'}[ctype])
        try:
            if catalog:
                t = buf('Parts', mode)
                check(columns[mode](st, None, 0, None, 0, t, -3, None, 0), 'SQLColumns'+mode, 3, st)
            else:
                q = buf('SELECT * FROM Parts', mode)
                check(execute[mode](st, q, -3), 'SQLExecDirect'+mode, 3, st)
                if not binding and ctype == 1:
                    b = C.create_string_buffer(2048)
                    n, typ, size, digits, nullable = S(), S(), UL(), S(), S()
                    check(describe[mode](st, 1, b, 1024, C.byref(n), C.byref(typ), C.byref(size), C.byref(digits), C.byref(nullable)), 'SQLDescribeCol'+mode, 3, st)
                    dump('SQLDescribeCol'+mode+f' type={typ.value} size={size.value}', b.raw, mode=='W', n.value*(2 if mode=='W' else 1), NAME)
                    b = C.create_string_buffer(2048)
                    n, v = S(), L()
                    check(attr[mode](st, 1, 1011, b, len(b), C.byref(n), C.byref(v)), 'SQLColAttribute'+mode+' SQL_DESC_NAME', 3, st)
                    dump('SQLColAttribute'+mode+' SQL_DESC_NAME', b.raw, mode=='W', n.value, NAME)
            b, n = C.create_string_buffer(4096), L()
            if binding:
                check(bindcol(st, target, ctype, b, len(b), C.byref(n)), 'SQLBindCol', 3, st)
            check(fetch(st), 'SQLFetch', 3, st)
            if not binding:
                check(getdata(st, target, ctype, b, len(b), C.byref(n)), 'SQLGetData', 3, st)
            dump(label, b.raw, wide, n.value, expected)
        except RuntimeError as exc:
            print(f'  FAILED {label}: {exc}')
            failures.append(f'{label}: {exc}')
        finally:
            free(3, st)

    def sqlite_version_test(dbc):
        st = P()
        check(alloc(3, dbc, C.byref(st)), 'alloc SQLite version stmt', 2, dbc)
        try:
            q = buf('SELECT sqlite_version()', 'W')
            check(execute['W'](st, q, -3), 'SQLite version SELECT', 3, st)
            check(fetch(st), 'SQLite version fetch', 3, st)
            b, n = C.create_string_buffer(64), L()
            check(getdata(st, 1, 1, b, len(b), C.byref(n)), 'SQLite version SQLGetData', 3, st)
            if n.value <= 0 or n.value >= len(b) or n.value != len(b.value):
                raise RuntimeError(f'Invalid SQLite version indicator: {n.value}')
            version = b.value.decode('ascii')
            if version != args.expect_sqlite_version:
                raise RuntimeError(f'SQLite runtime version {version!r}, expected {args.expect_sqlite_version!r}')
            print(f'PASS: SQLite runtime version={version}')
        finally:
            free(3, st)

    def bigint_test(dbc):
        # Quoted decimal text avoids SQLite's signed INTEGER limit for UINT64_MAX.
        cases = [(-25, C.c_int64, -(1 << 63)),
                 (-25, C.c_int64, (1 << 63) - 1),
                 (-27, C.c_uint64, (1 << 64) - 1)]
        for ctype, scalar, expected in cases:
            for binding in (False, True):
                st = P()
                check(alloc(3, dbc, C.byref(st)), 'alloc bigint stmt', 2, dbc)
                try:
                    q = buf(f"SELECT '{expected}'", 'W')
                    check(execute['W'](st, q, -3), 'bigint SELECT', 3, st)
                    result, n = scalar(), L()
                    if binding:
                        check(bindcol(st, 1, ctype, C.byref(result), C.sizeof(result), C.byref(n)), 'bigint bind', 3, st)
                    check(fetch(st), 'bigint fetch', 3, st)
                    if not binding:
                        check(getdata(st, 1, ctype, C.byref(result), C.sizeof(result), C.byref(n)), 'bigint getdata', 3, st)
                    label = f"{'SQLBindCol' if binding else 'SQLGetData'} ctype={ctype} expected={expected}"
                    if n.value != 8 or result.value != expected:
                        raise RuntimeError(f'{label}: got {result.value}, indicator={n.value}')
                    print(f'PASS: {label}')
                finally:
                    free(3, st)
        b, n = C.create_string_buffer(256), S()
        check(getinfo_a(dbc, 6, b, len(b), C.byref(n)), 'SQLGetInfoA driver name', 2, dbc)
        if not b.value or n.value != len(b.value):
            raise RuntimeError(f'SQLGetInfoA driver name: {b.value!r}, length={n.value}')
        print(f'PASS: SQLGetInfoA driver name {b.value!r}')

    env = P()
    check(alloc(1, None, C.byref(env)), 'alloc env', 1, env)
    try:
        check(setenv(env, 200, P(3), 0), 'ODBC3', 1, env)
        with tempfile.TemporaryDirectory(prefix='orcad_odbc_', dir=os.getcwd()) as tmp:
            dbpath = Path(tmp) / 'probe.db'
            with sqlite3.connect(dbpath) as db:
                db.execute(f'CREATE TABLE Parts ("{NAME}" VARCHAR(64))')
                db.execute('INSERT INTO Parts VALUES (?)', (VALUE,))
            db.close()
            for mode in ('W' if args.bigint_only else 'AW'):
                for o in ((1,) if args.bigint_only else (0, 1)):
                    current_oemcp = o
                    for nw in ((0,) if args.bigint_only else (0, 1)):
                        print(f'\n=== SQLDriverConnect{mode} OEMCP={o} NoWCHAR={nw} ===', flush=True)
                        dbc = P()
                        check(alloc(2, env, C.byref(dbc)), 'alloc dbc', 1, env)
                        connected = False
                        try:
                            text = f'DSN={args.dsn};Database={dbpath};NoCreat=1;OEMCP={o};NoWCHAR={nw};'
                            inp = buf(text, mode)
                            rc = connect[mode](dbc, None, inp, -3, None, 0, None, 0)
                            connected = rc in (0, 1)
                            check(rc, 'connect', 2, dbc)
                            for info, label in [(6, 'driver'), (7, 'version')]:
                                b, n = C.create_unicode_buffer(256), S()
                                check(getinfo(dbc, info, b, C.sizeof(b), C.byref(n)), label, 2, dbc)
                                print(f'  {label}={b.value}')
                            if args.expect_sqlite_version is not None:
                                sqlite_version_test(dbc)
                            if args.bigint_only:
                                bigint_test(dbc)
                            else:
                                for catalog in (True, False):
                                    for ctype in (1, -8, 99):
                                        for binding in (False, True):
                                            statement(dbc, mode, catalog, ctype, binding)
                        except RuntimeError as exc:
                            print(f'  FAILED connection: {exc}')
                            failures.append(f'connection: {exc}')
                        finally:
                            if connected:
                                disconnect(dbc)
                            free(2, dbc)
    finally:
        free(1, env)
    if failures:
        raise SystemExit('FAIL: ' + '; '.join(failures))
    if args.bigint_only:
        print('PASS: focused bigint / driver-name checks')
    elif args.expect_force is not None:
        print('PASS: explicit CHAR/WCHAR matrix')


if __name__ == '__main__':
    main()
