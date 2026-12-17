"""Check ODBC GUID escapes through ANSI and wide entry points."""
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback
from uuid import UUID

from test_windows_odbc import DRIVER, ODBC_INST, ODBC, P, S, L, require, textbuf, user_dsn

ROOT = Path(__file__).resolve().parent
GUID = 'FEDCBA98-7654-ABCD-9876-0123456789AB'


def checks(api, h, mode, note):
    for kind in (56, 62, 70, 122, 125, 126, 54, 61, 173):
        mask, length = C.c_uint32(), S()
        api.ok(api.info[mode](h, kind, C.byref(mask), 4, C.byref(length)), 2, h, 'SQLGetInfo')
        note(mode, kind, hex(mask.value), length.value)
        require(length.value == 4 and bool(mask.value & 0x1000000) == (kind not in (54, 61)),
                'GUID capability')
        if kind == 173:
            require(mask.value == 0x1e00301, 'GUID source mask')
    note('PASS masks', mode)

    def cv(expr):
        return '{fn CONVERT(' + expr + ', SQL_GUID)}'

    query = 'SELECT ' + cv("'" + GUID + "'")
    native = getattr(C.WinDLL('odbc32.dll'), 'SQLNativeSql' + mode)
    native.argtypes = [P, P, C.c_int32, P, C.c_int32, C.POINTER(C.c_int32)]
    native.restype = S
    out = C.create_unicode_buffer(512) if mode == 'W' else C.create_string_buffer(512)
    length = C.c_int32()
    api.ok(native(h, textbuf(query, mode), -3, out, len(out), C.byref(length)), 2, h, 'Native SQL')
    translated = out.value if mode == 'W' else out.value.decode('ascii')
    note('Native SQL', translated)
    require('cis_cv(' in translated and 'SQL_GUID' not in translated, 'Missing GUID rewrite')
    api.value(h, translated, GUID.lower().encode(), mode=mode)
    api.value(h, query, GUID.lower().encode(), mode=mode)
    api.value(h, query, UUID(GUID).bytes_le, -11, mode=mode)
    api.value(h, 'SELECT ' + cv('NULL'), None, mode=mode)
    api.value(h, 'SELECT ' + cv("substr('x," + GUID + "',3)"), GUID.lower().encode(), mode=mode)
    api.value(h, 'SELECT {fn CONVERT(' + query[7:] + ', SQL_VARCHAR)}', GUID.lower().encode(), mode=mode)
    api.value(h, 'SELECT {fn CONVERT(42, SQL_INTEGER)}', b'42', mode=mode)
    note('PASS results', mode)

    with api.handle(3, h) as st:
        api.ok(api.prepare[mode](st, textbuf('SELECT ' + cv('?'), mode), -3), 3, st, 'Prepare')
        raw, size = C.create_string_buffer(GUID.encode()), L(36)
        api.ok(api.param(st, 1, 1, 1, 12, 36, 0, raw, 37, C.byref(size)), 3, st, 'Bind')
        api.ok(api.execute(st), 3, st, 'Execute')
        api.data(st, 1, 1, GUID.lower().encode())
    note('PASS parameter', mode)

    for expr in ("'bad'", "'" + GUID.replace('-', '_') + "'", "'Z" + GUID[1:] + "'",
                 "'" + GUID + "'||char(0)", "CAST('" + GUID + "' AS BLOB)", '123'):
        with api.handle(3, h) as st:
            rc = api.direct[mode](st, textbuf('SELECT ' + cv(expr), mode), -3)
            if rc in (0, 1):
                rc = api.fetch(st)
            diag = api.diagnostics(3, st)
            note('Reject', expr, rc, diag)
            require(rc == -1 and any('invalid ODBC CONVERT input' in x[2] for x in diag),
                    'Expected conversion error')
    api.value(h, query, GUID.lower().encode(), mode=mode)
    note('PASS rejection and recovery', mode)


def run(folder, note):
    import winreg as reg
    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + chr(92) + DRIVER) as key:
        dll = Path(reg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    note('DLL SHA256', digest)
    manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
    require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    db = folder / 'guid.db'
    sqlite3.connect(db).close()
    api = ODBC()
    with api.handle(1) as env, user_dsn(reg, db, dll, 1, 1, 1) as name:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        for mode in 'AW':
            with api.connection(env, name, 'SQLDriverConnect'+mode, None, 1, 1) as (h, _):
                checks(api, h, mode, note)


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def note(*args):
            print(*args, flush=True)
            print(*args, file=log)
        try:
            run(folder, note)
        except Exception:
            traceback.print_exc(file=log)
            note('FAIL GUID CONVERT')
            sys.exit(1)
        note('PASS GUID CONVERT')
