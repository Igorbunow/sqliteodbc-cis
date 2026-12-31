"""Compare Windows ODBC catalog entry points using only in-memory fixtures."""

import argparse
from contextlib import contextmanager
import ctypes as C
import hashlib
from itertools import product
from pathlib import Path
import subprocess
import sys

DRIVER = 'SQLite3 ODBC Driver (CIS fork)'
DLL = 'sqlite3odbc-cis.dll'
ROUTES = {'direct-W': 'W', 'manager-W': 'W', 'manager-ANSI': '', 'manager-A': 'A'}
P, S, U, I, L = C.c_void_p, C.c_short, C.c_ushort, C.c_int32, C.c_ssize_t
NTS, NO_DATA, C_WCHAR = -3, 100, -8
ENV, DBC, STMT = 1, 2, 3
# Argument layout after SQLHSTMT, and result columns to read in ascending order.
# A string argument is a pointer plus SQLSMALLINT length. Options are SQLUSMALLINT.
LAYOUT = {
    'SQLPrimaryKeys': ('sss', (4,)),
    'SQLForeignKeys': ('ssssss', (3, 4, 7, 8)),
    'SQLStatistics': ('sssuu', (6, 9)),
    'SQLSpecialColumns': ('usssuu', (2,)),
    'SQLTables': ('ssss', (3, 4)),
    'SQLColumns': ('ssss', (4,)),
}
DDL = ('CREATE TABLE Probe(id INTEGER PRIMARY KEY, label VARCHAR(80), code BIGINT)',
       'CREATE TABLE Child(parent_id INTEGER REFERENCES Probe(id))',
       'CREATE INDEX ChildIndex ON Child(parent_id)')


def cases(name):
    """Yield the ordered arguments and exact projected rows for each call."""
    for cat, schema in product((None, ''), repeat=2):
        table = (cat, schema, 'Probe')
        if name == 'SQLPrimaryKeys':
            yield table, [('id',)]
        elif name == 'SQLForeignKeys':
            expected = [('Probe', 'id', 'Child', 'parent_id')]
            for child in product((None, ''), repeat=2):
                yield table + child + ('Child',), expected
            if cat == schema:
                # Imported and exported keys with one entire side omitted.
                yield (None,) * 3 + (cat, schema, 'Child'), expected
                yield table + (None,) * 3, expected
        elif name == 'SQLStatistics':
            # SQL_INDEX_ALL, SQL_QUICK
            yield (cat, schema, 'Child', 1, 0), [('ChildIndex', 'parent_id')]
        elif name == 'SQLSpecialColumns':
            # SQL_BEST_ROWID, SQL_SCOPE_SESSION, SQL_NO_NULLS
            yield (1,) + table + (2, 0), [('id',)]
        elif name == 'SQLTables':
            for kind in ('TABLE', None):
                yield table + (kind,), [('Probe', 'TABLE')]
        elif name == 'SQLColumns':
            yield table + ('id',), [('id',)]
            yield table + (None,), [('id',), ('label',), ('code',)]
        else:
            raise ValueError(name)


def signature(layout):
    return [P] + [t for ch in layout for t in ((P, S) if ch == 's' else (U,))]


def parameters(args, wide, null_length):
    values = []
    for arg in args:
        if isinstance(arg, int):
            values.append(arg)
        elif arg is None:
            values.extend((None, null_length))
        else:
            buf = C.create_unicode_buffer(arg) if wide else C.create_string_buffer(arg.encode('ascii'))
            values.extend((buf, NTS))
    return values


def checked(rc, where):
    if rc not in (0, 1):
        raise RuntimeError(f'{where} rc={rc}')


def bind(lib, name, *types):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = types, S
    return fn


class Catalog:
    def __init__(self, lib):
        self.alloc = bind(lib, 'SQLAllocHandle', S, P, C.POINTER(P))
        self.free = bind(lib, 'SQLFreeHandle', S, P)
        self.set_env = bind(lib, 'SQLSetEnvAttr', P, I, P, I)
        self.connect = bind(lib, 'SQLDriverConnectW', P, P, P, S, P, S, C.POINTER(S), U)
        self.disconnect = bind(lib, 'SQLDisconnect', P)
        self.execute = bind(lib, 'SQLExecDirectW', P, P, I)
        self.fetch = bind(lib, 'SQLFetch', P)
        self.get = bind(lib, 'SQLGetData', P, U, S, P, L, C.POINTER(L))
        self.diag = bind(lib, 'SQLGetDiagRecW', S, P, S, P, C.POINTER(I), P, S, C.POINTER(S))

    @contextmanager
    def handle(self, kind, parent=None):
        h = P()
        checked(self.alloc(kind, parent, C.byref(h)), 'SQLAllocHandle')
        try:
            yield h
        finally:
            checked(self.free(kind, h), 'SQLFreeHandle')

    @contextmanager
    def database(self, direct, step):
        driver = '' if direct else 'Driver={' + DRIVER + '};'
        text = f'{driver}Database=:memory:;NoWCHAR=0;CatalogMode=Standard;StepAPI={step};'
        with self.handle(ENV) as env:
            checked(self.set_env(env, 200, 3, 0), 'SQLSetEnvAttr ODBC3')
            with self.handle(DBC, env) as dbc:
                checked(self.connect(dbc, None, C.create_unicode_buffer(text), NTS,
                                     None, 0, None, 0), 'SQLDriverConnectW')
                try:
                    yield dbc
                finally:
                    checked(self.disconnect(dbc), 'SQLDisconnect')

    def first_record(self, stmt):
        state, message, native, size = C.create_unicode_buffer(6), C.create_unicode_buffer(512), I(), S()
        rc = self.diag(STMT, stmt, 1, state, C.byref(native), message, len(message), C.byref(size))
        return f'diag={rc} state={state.value}' if rc in (0, 1) else f'diag={rc}'

    def read(self, stmt, columns):
        rows = []
        while True:
            rc = self.fetch(stmt)
            if rc == NO_DATA:
                return rows
            checked(rc, 'SQLFetch')
            if len(rows) >= 3:
                raise RuntimeError('Unexpected extra metadata rows')
            row = []
            for col in columns:
                buf, size = C.create_unicode_buffer(128), L()
                checked(self.get(stmt, col, C_WCHAR, buf, C.sizeof(buf), C.byref(size)), 'SQLGetData')
                if not 0 <= size.value < C.sizeof(buf) or size.value != len(buf.value) * 2:
                    raise RuntimeError(f'Invalid length {size.value} in column {col}')
                row.append(buf.value)
            rows.append(tuple(row))


def verify_dll(path, digest, manager):
    if path.name.lower() != DLL or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise RuntimeError('Check the installed driver name and SHA-256. Leave the installation unchanged.')
    if manager:
        import winreg
        key = 'SOFTWARE\\ODBC\\ODBCINST.INI\\' + DRIVER
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            value, kind = winreg.QueryValueEx(handle, 'Driver')
        if kind != winreg.REG_SZ or not path.samefile(value):
            raise RuntimeError('The registered driver differs from the requested DLL.')


def check_loaded(path):
    kernel = C.WinDLL('kernel32')
    module = kernel.GetModuleHandleW
    module.argtypes, module.restype = [C.c_wchar_p], P
    filename = kernel.GetModuleFileNameW
    filename.argtypes, filename.restype = [P, P, C.c_uint], C.c_uint
    buf = C.create_unicode_buffer(32768)
    handle = module(DLL)
    if not handle or not 0 < filename(handle, buf, len(buf)) < len(buf) or not path.samefile(buf.value):
        raise RuntimeError('The connection did not load the requested DLL.')


def label(args):
    return ','.join('NULL' if v is None else 'EMPTY' if v == '' else str(v) for v in args)


def worker(args):
    direct = args.route == 'direct-W'
    verify_dll(args.dll, args.sha256, not direct)
    lib = C.WinDLL(str(args.dll)) if direct else C.WinDLL('odbc32.dll', winmode=0x800)
    api = Catalog(lib)
    suffix = ROUTES[args.route]
    layout, columns = LAYOUT[args.function]
    lookup = bind(lib, args.function + suffix, *signature(layout))
    failed = 0
    with api.database(direct, args.step) as dbc:
        check_loaded(args.dll)
        for sql in DDL:
            with api.handle(STMT, dbc) as stmt:
                checked(api.execute(stmt, C.create_unicode_buffer(sql), NTS), 'SQLExecDirectW')
        for params, expected in cases(args.function):
            print('CALL', label(params), flush=True)
            with api.handle(STMT, dbc) as stmt:
                rc = lookup(stmt, *parameters(params, suffix == 'W', args.null_length))
                if rc not in (0, 1):
                    print(f'OPEN rc={rc}', api.first_record(stmt), flush=True)
                    failed += 1
                    continue
                try:
                    observed = api.read(stmt, columns)
                except RuntimeError as error:
                    print('OPEN', error, flush=True)
                    failed += 1
                    continue
                if observed != expected:
                    print('OPEN rows', observed, 'expected', expected, flush=True)
                    failed += 1
                else:
                    print('PASS', observed, flush=True)
    print('CLEANUP OK')
    return 2 if failed else 0


def score(name, code, output):
    """Only count complete groups with the exact calls, expected rows and cleanup."""
    lines = output.splitlines()
    wanted = list(cases(name))
    if len(lines) != 2 * len(wanted) + 1 or lines[-1] != 'CLEANUP OK':
        return None
    passed = 0
    for (params, expected), call, result in zip(wanted, lines[::2], lines[1::2]):
        if call != 'CALL ' + label(params):
            return None
        if result == 'PASS ' + str(expected):
            passed += 1
        elif not result.startswith('OPEN '):
            return None
    return passed if code == (0 if passed == len(wanted) else 2) else None


def run(args):
    total = passed = incomplete = 0
    print('Windows', sys.getwindowsversion().build, 'bits', C.sizeof(P)*8,
          'DLL', args.sha256, 'NULL length', args.null_length, flush=True)
    for route, step, name in product([args.route] if args.route else ROUTES,
                                     [args.step] if args.step is not None else (0, 1),
                                     [args.function] if args.function else LAYOUT):
        group = f'{route} step={step} {name}'
        print('START', group, flush=True)
        count = len(list(cases(name)))
        total += count
        cmd = [sys.executable, '-I', '-B', '-X', 'utf8', str(Path(__file__).resolve()),
               '--dll', str(args.dll), '--sha256', args.sha256, '--route', route,
               '--step', str(step), '--function', name, '--null-length', str(args.null_length), '--worker']
        try:
            child = subprocess.run(cmd, capture_output=True, timeout=30)
        except subprocess.TimeoutExpired as exc:
            print((exc.stdout or b'').decode('utf-8', 'replace'))
            incomplete += count
            print('INCOMPLETE', group, 'timeout after 30 seconds')
            continue
        output = child.stdout.decode('utf-8', 'replace')
        print(output.replace('\r\n', '\n'), end='')
        if child.stderr:
            print(child.stderr.decode('utf-8', 'replace'), file=sys.stderr)
        result = score(name, child.returncode, output)
        if result is None:
            incomplete += count
            print('INCOMPLETE', group, 'exit 0x%08X' % (child.returncode & 0xffffffff))
        else:
            passed += result
            print('RESULT', group, f'{result}/{count}')
    print('METADATA', 'PASS' if passed == total else 'OPEN',
          f'pass={passed} open={total-passed-incomplete} incomplete={incomplete} total={total}')
    return 0 if passed == total else 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dll', required=True, type=Path)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--route', choices=ROUTES)
    parser.add_argument('--function', choices=LAYOUT)
    parser.add_argument('--step', type=int, choices=(0, 1))
    parser.add_argument('--null-length', type=int, choices=(NTS, 0), default=NTS)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if sys.platform != 'win32' or C.sizeof(C.c_wchar) != 2:
        parser.error('Use Windows Python matching the DLL architecture.')
    args.dll = args.dll.resolve(strict=True)
    args.sha256 = args.sha256.lower()
    if args.worker:
        if None in (args.route, args.step, args.function):
            parser.error('A child needs one route, StepAPI mode and function.')
        # Suppress OS fault dialogs only in this disposable child process.
        C.WinDLL('kernel32').SetErrorMode(0x8003)
        return worker(args)
    verify_dll(args.dll, args.sha256, args.route != 'direct-W')
    return run(args)


if __name__ == '__main__':
    sys.exit(main())
