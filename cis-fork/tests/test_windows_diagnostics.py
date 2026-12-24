#!/usr/bin/env python3
"""Focused Windows x64 ODBC diagnostic lifetime/buffer tests.

Tests the DLL directly (W exports) and the Windows Driver Manager (A/W).
Only a disposable database is used; no registered DSN is created or changed.
"""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile

P, S, U, I, L = C.c_void_p, C.c_short, C.c_ushort, C.c_int32, C.c_ssize_t
DRIVER = 'SQLite3 ODBC Driver (CIS fork)'
SQL_SUCCESS, SQL_INFO, SQL_ERROR, SQL_NO_DATA = 0, 1, -1, 100
SQL_DIAG_NUMBER, SQL_DIAG_SQLSTATE, SQL_DIAG_NATIVE, SQL_DIAG_MESSAGE_TEXT = 2, 4, 5, 6


def require(ok, msg):
    if not ok:
        raise AssertionError(msg)


class API:
    invalid_option = 'CatalogMode'

    def __init__(self, lib, mode, direct, *, wide_peer=None, ansi_field_reports=None):
        self.mode, self.direct = mode, direct
        self.unit = 2 if mode == 'W' else 1
        self.wide_peer = wide_peer
        self.ansi_field_reports = ansi_field_reports
        self.label = f'{mode} diagnostic'

        def fn(name, *args):
            f = getattr(lib, name)
            f.restype, f.argtypes = S, args
            return f

        self.alloc = fn('SQLAllocHandle', S, P, C.POINTER(P))
        self.free = fn('SQLFreeHandle', S, P)
        self.setenv = fn('SQLSetEnvAttr', P, I, P, I)
        # The native ANSI driver exports unsuffixed symbols.
        suffix = '' if direct and mode == 'A' else mode
        self.connect = fn('SQLDriverConnect'+suffix, P, P, P, S, P, S, C.POINTER(S), U)
        self.disconnect = fn('SQLDisconnect', P)
        self.exec = fn('SQLExecDirect'+suffix, P, P, I)
        self.fetch = fn('SQLFetch', P)
        self.getdata = fn('SQLGetData', P, U, S, P, L, C.POINTER(L))
        self.numcols = fn('SQLNumResultCols', P, C.POINTER(S))
        self.getfunctions = fn('SQLGetFunctions', P, U, C.POINTER(U))
        self.info = fn('SQLGetInfo'+suffix, P, U, P, S, C.POINTER(S))
        self.diagrec = fn('SQLGetDiagRec'+suffix, S, P, S, P, C.POINTER(I), P, S, C.POINTER(S))
        self.diagfield = fn('SQLGetDiagField'+suffix, S, P, S, S, P, S, C.POINTER(S))
        self.error = fn('SQLError'+suffix, P, P, P, P, C.POINTER(I), P, S, C.POINTER(S))

    def ok(self, rc, label, allowed=(SQL_SUCCESS,)):
        require(rc in allowed, f'{label}: rc={rc}')

    def text(self, s):
        if self.mode == 'W':
            raw = (s + '\0').encode('utf-16-le')
            return C.create_string_buffer(raw, len(raw))
        return C.create_string_buffer(s.encode('ascii'))

    def decode(self, b):
        if self.unit == 1:
            return b.split(b'\0', 1)[0].decode('ascii', errors='replace')
        n = next((i for i in range(0, len(b)-1, 2) if b[i:i+2] == b'\0\0'), len(b)//2*2)
        return b[:n].decode('utf-16-le', errors='strict')

    def strlen(self, text):
        return len(text.encode('utf-16-le'))//2 if self.unit == 2 else len(text)

    @contextmanager
    def handle(self, typ, parent=None):
        h = P()
        self.ok(self.alloc(typ, parent, C.byref(h)), f'alloc {typ}')
        try:
            yield h
        finally:
            self.ok(self.free(typ, h), f'free {typ}')

    def connection(self, h, path, mode='Standard', user_dsn=None):
        cs = (f'DSN={user_dsn};' if user_dsn else f'DRIVER={{{DRIVER}}};Database={path};')
        option = self.invalid_option if mode == 'Invalid' else 'CatalogMode'
        cs += f'NoCreat=1;{option}={mode};'
        if not user_dsn:
            cs += 'OEMCP=0;'
        out = self.text(' '*4096)
        n = S()
        return self.connect(h, None, self.text(cs), -3, out, C.sizeof(out)//self.unit, C.byref(n), 0)

    def number(self, typ, h):
        n = I(-999)
        self.ok(self.diagfield(typ, h, 0, SQL_DIAG_NUMBER, C.byref(n), 0, None),
                'SQL_DIAG_NUMBER')
        require(n.value >= 0, f'negative diagnostic count {n.value}')
        return n.value

    def rec(self, typ, h, recno=1, cap=4096, null=False, legacy=None):
        state = (C.c_ubyte*(6*self.unit))()
        buf = (C.c_ubyte*(max(cap, 0)*self.unit+16))(*([0xa5]*(max(cap, 0)*self.unit+16)))
        native, n = I(-999), S(-999)
        dest = None if null else buf
        if legacy is None:
            rc = self.diagrec(typ, h, recno, state, C.byref(native), dest, cap, C.byref(n))
        else:
            rc = self.error(*legacy, state, C.byref(native), dest, cap, C.byref(n))
        raw = bytes(buf)
        size = max(cap, 0)*self.unit
        require(raw[size:] == b'\xa5'*16, 'diagnostic record buffer guard changed')
        if null:
            require(raw == b'\xa5'*len(raw), 'NULL destination touched')
        msg = None
        if not null and cap > 0 and rc in (SQL_SUCCESS, SQL_INFO):
            raw = raw[:size]
            if self.unit == 2:
                require(any(raw[i:i+2] == b'\0\0' for i in range(0, len(raw), 2)), 'W record terminator missing')
            else:
                require(b'\0' in raw, 'A record terminator missing')
            msg = self.decode(raw)
        return rc, self.decode(bytes(state)), native.value, msg, n.value

    def field(self, typ, h, ident, recno=1, cap=8192, null=False):
        buf = (C.c_ubyte*(max(cap, 0)+16))(*([0xa5]*(max(cap, 0)+16)))
        n = S(-999)
        rc = self.diagfield(typ, h, recno, ident, None if null else buf, cap, C.byref(n))
        raw = bytes(buf)
        size = max(cap, 0)
        require(raw[size:] == b'\xa5'*16, 'diagnostic field buffer guard changed')
        if null:
            require(raw == b'\xa5'*len(raw), 'NULL field destination touched')
        msg = None
        if not null and cap >= self.unit and rc in (SQL_SUCCESS, SQL_INFO):
            raw = raw[:size]
            if self.unit == 2:
                require(any(raw[i:i+2] == b'\0\0' for i in range(0, len(raw)-1, 2)), 'W field terminator missing')
            else:
                require(b'\0' in raw, 'A field terminator missing')
            msg = self.decode(raw)
        return rc, msg, n.value

    def check_message_field_lengths(self, typ, h, msg, length, null_field, short_field):
        expected = length*self.unit
        detail = (f'{self.label} handle={typ} SQL_DIAG_MESSAGE_TEXT: '
                  f'NULL/0={null_field!r}, short={short_field!r}, '
                  f'expected_bytes={expected}')
        # Independently check return codes and actual short-buffer text
        # before considering any length compatibility exception.
        require(null_field[0] in (SQL_SUCCESS, SQL_INFO) and null_field[1] is None
                and short_field[0] == SQL_INFO
                and isinstance(short_field[1], str)
                and msg.startswith(short_field[1]), detail)
        if self.mode == 'A' and msg.isascii():
            require(short_field[1] == msg[:2], f'{detail}; A short text mismatch')
        if null_field[2] == short_field[2] == expected:
            return
        # Observed Windows DM ANSI -> W mapping defect: NULL/0 and
        # truncated message fields leak the correct *wide* byte length to
        # the ANSI caller. The NULL/0 query has returned SQL_INFO for DBC
        # and SQL_SUCCESS for STMT; both are valid and checked above.
        # A non-NULL truncated buffer MUST still return SQL_INFO.
        # Never accept arbitrary lengths, bad text, errors or W failures.
        def supported(result):
            return result[2] in (expected, 2*expected)
        require(not self.direct and self.mode == 'A'
                and self.wide_peer is not None
                and self.ansi_field_reports is not None
                and msg.isascii() and expected > 2
                and supported(null_field) and supported(short_field), detail)
        peer = self.wide_peer
        wfull = peer.field(typ, h, SQL_DIAG_MESSAGE_TEXT)
        wnull = peer.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=0, null=True)
        wshort = peer.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=3*peer.unit)
        wbytes = peer.strlen(msg)*peer.unit
        require(wbytes == 2*expected
                and wfull == (SQL_SUCCESS, msg, wbytes)
                and wnull[0] in (SQL_SUCCESS, SQL_INFO)
                and wnull[1] is None and wnull[2] == wbytes
                and wshort == (SQL_INFO, msg[:2], wbytes),
                f'{detail}; same-handle W comparison failed: '
                f'full={wfull!r}, NULL/0={wnull!r}, short={wshort!r}')
        # The caller's ANSI buffer contents, terminator and guard bytes
        # have already been tested by field(); the full ANSI field and
        # SQLGetDiagRec remain strict. Only the length value is excepted.
        detail += (f'; W full_bytes={wfull[2]}, W NULL_bytes={wnull[2]}, '
                   f'W short={wshort!r}')
        self.ansi_field_reports.append(detail)
        print('DM ANSI FIELD-LENGTH XFAIL:', detail, flush=True)

    def fail_sql(self, st, name):
        require(self.exec(st, self.text(f'SELECT * FROM [{name}]'), -3) == SQL_ERROR,
                'invalid SQL unexpectedly succeeded')

    def check_message_buffers(self, typ, h, full):
        _, _, _, msg, length = full
        null_field = self.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=0, null=True)
        short_field = self.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=3*self.unit)
        self.check_message_field_lengths(typ, h, msg, length, null_field, short_field)

    def check_record(self, typ, h, fragment):
        count = self.number(typ, h)
        require(count == 1 if self.direct else count >= 1, f'diagnostic count {count}')
        full = self.rec(typ, h)
        rc, state, native, msg, length = full
        self.ok(rc, 'full diagnostic')
        require(len(state) == 5 and msg and fragment in msg, f'diagnostic mismatch: {full!r}')
        require(length == self.strlen(msg), f'full length mismatch: {full!r}')
        rc, state2, native2, _, n = self.rec(typ, h, cap=0, null=True)
        self.ok(rc, 'diagnostic length query', allowed=(SQL_SUCCESS,) if self.direct else (SQL_SUCCESS, SQL_INFO))
        require((state2, native2, n) == (state, native, length), 'length-only result differs')
        for cap in (1, 5):
            short = self.rec(typ, h, cap=cap)
            require(short[0] == SQL_INFO and short[1:3] == (state, native)
                    and short[4] == length and msg.startswith(short[3]),
                    f'truncated record mismatch {short!r}')
        field = self.field(typ, h, SQL_DIAG_MESSAGE_TEXT)
        require(field == (SQL_SUCCESS, msg, length*self.unit), f'message field mismatch {field!r}')
        self.check_message_buffers(typ, h, full)
        field = self.field(typ, h, SQL_DIAG_SQLSTATE)
        require(field == (SQL_SUCCESS, state, 5*self.unit), f'SQLSTATE field mismatch {field!r}')
        nv = I(-999)
        self.ok(self.diagfield(typ, h, 1, SQL_DIAG_NATIVE, C.byref(nv), 0, None), 'native field')
        require(nv.value == native, 'native code mismatch')
        if self.direct:
            require(self.rec(typ, h, cap=0)[0] == SQL_INFO, 'zero-size record buffer')
            require(self.rec(typ, h, recno=0)[0] == SQL_ERROR, 'record zero accepted')
            require(self.rec(typ, h, recno=-1)[0] == SQL_ERROR, 'negative record accepted')
            require(self.rec(typ, h, cap=-1)[0] == SQL_ERROR, 'negative buffer accepted')
            require(self.field(typ, h, SQL_DIAG_MESSAGE_TEXT, recno=0)[0] == SQL_ERROR, 'record field zero accepted')
            require(self.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=-1)[0] == SQL_ERROR, 'negative field buffer accepted')
            if self.unit == 2:
                odd = self.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=3)
                require(odd == (SQL_INFO, '', length*self.unit), 'odd-byte buffer handling')
        require(self.rec(typ, h, recno=count+1)[0] == SQL_NO_DATA, 'unexpected extra record')
        require(self.number(typ, h) == count, 'record count changed after reading')
        require(self.rec(typ, h) == full, 'diagnostic record destroyed or changed')
        return full


def run_group(api, version, path, run, user_dsn=None, *, missing_table=None):
    label = ('DLL direct' if api.direct else 'Driver Manager')+f' ODBC{version} {api.mode}'
    api.label = label
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 'set ODBC version')
        with api.handle(2, env) as dbc:
            def connection_error():
                if not user_dsn:
                    require(api.connection(dbc, path, 'Invalid') == SQL_ERROR, 'invalid option accepted')
                    api.check_record(2, dbc, api.invalid_option)
                api.ok(api.connection(dbc, path, user_dsn=user_dsn), 'connect')
                require(api.number(2, dbc) == 0, 'stale connection diagnostic')
            try:
                connection_error()
            except Exception:
                # If the connection did succeed, allow the handle to be freed.
                api.disconnect(dbc)
                raise
            try:
                run(label+' connection error/recovery' if not user_dsn else label+' named DSN',
                    lambda: None)
                name = missing_table or ('missing_Ёж' if api.mode == 'W' else 'missing_ascii')
                with api.handle(3, dbc) as st, api.handle(3, dbc) as other:
                    def repeated():
                        require(api.number(3, st) == 0, 'new statement has diagnostics')
                        api.fail_sql(st, name)
                        expect = api.check_record(3, st, name)
                        if api.direct:
                            require(api.connection(dbc, path, user_dsn=user_dsn) == SQL_ERROR,
                                    'second connection on open handle unexpectedly succeeded')
                            dbc_record = api.check_record(2, dbc, 'connection already established')
                        api.ok(api.exec(other, api.text('SELECT 1'), -3), 'second handle query')
                        require(api.number(3, other) == 0, 'second handle got first diagnostic')
                        require(api.rec(3, st) == expect, 'other statement cleared record')
                        if api.direct:
                            require(api.rec(2, dbc) == dbc_record, 'statement call cleared DBC diagnostic')
                            f = U()
                            api.ok(api.getfunctions(dbc, 1, C.byref(f)), 'SQLGetFunctions')
                            require(api.number(2, dbc) == 0, 'SQLGetFunctions left stale DBC diagnostic')
                        info = (C.c_ubyte*256)()
                        api.ok(api.info(dbc, 6, info, C.sizeof(info), None), 'connection info')
                        require(api.rec(3, st) == expect, 'DBC call cleared statement diagnostic')
                        api.ok(api.exec(st, api.text('SELECT 1'), -3), 'same handle recovery')
                        require(api.number(3, st) == 0 and api.rec(3, st)[0] == SQL_NO_DATA,
                                'old diagnostic survived successful call')
                    run(label+' repeated record/field + handle isolation + clearing', repeated)

                with api.handle(3, dbc) as st:
                    def legacy():
                        api.fail_sql(st, name)
                        full = api.rec(3, st) if api.direct else None
                        a = api.rec(3, st, legacy=(None, None, st))
                        require(a[0] == SQL_SUCCESS and name in a[3], f'SQLError {a!r}')
                        require(api.rec(3, st, legacy=(None, None, st))[0] == SQL_NO_DATA,
                                'SQLError did not advance')
                        if api.direct:
                            require(api.rec(3, st) == full and api.number(3, st) == 1,
                                    'legacy enumeration destroyed modern record')
                        api.fail_sql(st, name)
                        require(api.rec(3, st, legacy=(None, None, st))[0] == SQL_SUCCESS,
                                'legacy cursor was not reset')
                    run(label+' legacy SQLError enumeration', legacy)

                with api.handle(3, dbc) as st:
                    def warning():
                        api.ok(api.exec(st, api.text("SELECT 'abcdefghij'"), -3), 'query')
                        api.ok(api.fetch(st), 'fetch')
                        n = L(-999)
                        small = C.create_string_buffer(4)
                        require(api.getdata(st, 1, 1, small, C.sizeof(small), C.byref(n)) == SQL_INFO,
                                'SQLGetData did not report truncation')
                        require(small.value == b'abc', 'wrong partial data')
                        rec = api.check_record(3, st, 'truncat')
                        require(rec[1] == '01004', f'warning state {rec[1]}')
                        big = C.create_string_buffer(64)
                        api.ok(api.getdata(st, 1, 1, big, C.sizeof(big), C.byref(n)), 'read remainder')
                        require(big.value == b'defghij', 'wrong remainder')
                        require(api.number(3, st) == 0 and api.rec(3, st)[0] == SQL_NO_DATA,
                                'warning survived successful SQLGetData')
                    run(label+' truncation warning and subsequent clear', warning)
            finally:
                api.ok(api.disconnect(dbc), 'disconnect')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--expected-dll-sha256', required=True)
    ap.add_argument('--cis-dsn', help='Optional existing read-only CIS fixture DSN; never modified')
    ap.add_argument('--allow-dm-ansi-field-length', action='store_true',
                    help='Allow only the verified 2x byte-length discrepancy for '
                         'DM SQLGetDiagFieldA NULL/0 or truncation with ASCII text; '
                         'report every XFAIL. Strict by default.')
    ap.add_argument('--dm-ansi-only', action='store_true',
                    help='Only test Driver Manager ANSI in ODBC 2/3; still compare '
                         'the W API on the same handle for any length discrepancy.')
    args = ap.parse_args()
    if os.name != 'nt' or C.sizeof(P) != 8:
        ap.error('Windows x64 Python required')
    if not str(Path.cwd()).isascii() or any(c in str(Path.cwd()) for c in ';{}'):
        ap.error('Run from an ASCII directory, e.g. C:\\333')
    if args.dm_ansi_only and args.cis_dsn:
        ap.error('--dm-ansi-only is a DSN-less focused run; omit --cis-dsn')
    if args.cis_dsn and (not args.cis_dsn.isascii() or any(c in args.cis_dsn for c in ';{}')):
        ap.error('Use a simple ASCII test DSN name')
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\ODBC\ODBCINST.INI'+'\\'+DRIVER,
                       0, winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
    digest = hashlib.sha256(dll.read_bytes()).hexdigest()
    print('DLL SHA256:', digest, flush=True)
    require(digest.lower() == args.expected_dll_sha256.lower(), 'DLL hash mismatch')
    dm, direct = C.WinDLL('odbc32.dll'), C.WinDLL(str(dll))
    passed, failed, ansi_field_reports = [], [], []
    dm_w = API(dm, 'W', False)

    def run(label, f):
        try:
            f()
        except Exception as exc:
            failed.append(label)
            print('FAIL:', label, repr(exc), flush=True)
        else:
            passed.append(label)
            print('PASS:', label, flush=True)

    with tempfile.TemporaryDirectory(prefix='diag_accept_', dir=os.getcwd()) as tmp:
        path = Path(tmp)/'fixture.db'
        with closing(sqlite3.connect(path)) as db:
            db.executescript('CREATE TABLE Parts(id INTEGER); INSERT INTO Parts VALUES(42);')
            db.commit()
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        paths = ((dm, 'A', False),) if args.dm_ansi_only else (
            (direct, 'W', True), (dm, 'A', False), (dm, 'W', False))
        for version in (2, 3):
            for lib, mode, native in paths:
                api = API(lib, mode, native,
                          wide_peer=dm_w if mode == 'A' and not native else None,
                          ansi_field_reports=ansi_field_reports if mode == 'A' and not native else None)
                try:
                    run_group(api, version, path, run)
                except Exception as exc:
                    label = ('DLL direct' if native else 'Driver Manager')+f' ODBC{version} {mode} setup'
                    failed.append(label)
                    print('FAIL:', label, repr(exc), flush=True)
            if args.cis_dsn:
                api = API(dm, 'W', False)
                try:
                    run_group(api, version, path, run, args.cis_dsn)
                except Exception as exc:
                    label = f'CIS DSN ODBC{version} setup'
                    failed.append(label)
                    print('FAIL:', label, repr(exc), flush=True)
        def verify():
            require(hashlib.sha256(path.read_bytes()).hexdigest() == before, 'fixture bytes changed')
            with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
                require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'integrity')
                require(db.execute('SELECT id FROM Parts').fetchall() == [(42,)], 'data')
        run('independent SQLite file integrity', verify)
    return report_result(passed, failed, ansi_field_reports, args.allow_dm_ansi_field_length)


def report_result(passed, failed, ansi_field_reports, allow_dm_ansi_field_length):
    # The group summary is separate from the length-only conformance result.
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL', flush=True)
    print(f'DM ANSI FIELD-LENGTH: {len(ansi_field_reports)} XFAIL (verified 2x deviations)', flush=True)
    if ansi_field_reports:
        if allow_dm_ansi_field_length:
            print('CONFORMANCE: known ANSI field length XFAIL explicitly allowed; '
                  'not a clean standards pass.', flush=True)
        else:
            print('CONFORMANCE: FAIL (ANSI field 2x byte length); strict exit status 1', flush=True)
    return bool(failed or (ansi_field_reports and not allow_dm_ansi_field_length))


if __name__ == '__main__':
    raise SystemExit(main())
