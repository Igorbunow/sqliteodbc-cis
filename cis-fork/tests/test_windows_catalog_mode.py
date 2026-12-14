#!/usr/bin/env python3
"""Focused alpha.9 Windows x64 catalog-mode acceptance; disposable User DSNs."""
import argparse
from contextlib import closing
import ctypes as C
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile

from test_windows_odbc import ODBC, DRIVER, ODBC_INI, ODBC_INST, P, S, require, textbuf, user_dsn


def info(o, h, mode, ident):
    b = C.create_unicode_buffer(128) if mode == 'W' else C.create_string_buffer(128)
    n = S(-1)
    o.ok(o.info[mode](h, ident, b, C.sizeof(b), C.byref(n)), 2, h, 'SQLGetInfo'+mode)
    return b.value if mode == 'W' else b.value.decode('ascii')


def check_metadata(o, h, mode, enabled, version):
    require(info(o, h, mode, 42) == ('catalog' if enabled else ''),
            'SQL_QUALIFIER_TERM mismatch')
    if version == 3:
        require(info(o, h, mode, 10003) == ('Y' if enabled else 'N'),
                'SQL_CATALOG_NAME mismatch')
    with o.handle(3, h) as st:
        o.ok(o.tables[mode](st, None, 0, None, 0, textbuf('Parts', mode), -3,
                            textbuf('TABLE', mode), -3), 3, st, 'SQLTables'+mode)
        o.data(st, 1, 1, b'main' if enabled else None)
        require(o.fetch(st) == 100, 'SQLTables extra row')
    with o.handle(3, h) as st:
        o.ok(o.columns[mode](st, None, 0, None, 0, textbuf('Parts', mode), -3,
                              textbuf('id', mode), -3), 3, st, 'SQLColumns'+mode)
        o.data(st, 1, 1, b'main' if enabled else b'')
        require(o.fetch(st) == 100, 'SQLColumns extra row')
    o.value(h, 'SELECT id FROM Parts', b'42', mode=mode)


def check_route(o, env, dsn, route, version, expected, explicit=None, dbpath=None, invalid=False):
    mode = route[-1]
    with o.handle(2, env) as h:
        out = None
        if route.startswith('SQLDriverConnect'):
            cs = ('DSN='+dsn+';' if dsn else
                  'DRIVER={'+DRIVER+'};Database='+str(dbpath)+';OEMCP=0;')
            if explicit is not None:
                cs += 'CatalogMode='+explicit+';'
            buf = C.create_unicode_buffer(4096) if mode == 'W' else C.create_string_buffer(4096)
            n = S()
            rc = o.driverconnect[mode](h, None, textbuf(cs, mode), -3,
                                       buf, len(buf), C.byref(n), 0)
            out = buf.value if mode == 'W' else buf.value.decode('ascii')
        else:
            rc = o.connect[mode](h, textbuf(dsn, mode), -3, None, 0, None, 0)
        if invalid:
            if rc in (0, 1):
                o.disconnect(h)
            require(rc == -1, 'invalid CatalogMode did not fail: rc='+str(rc))
            return
        o.ok(rc, 2, h, route, allowed=(0, 1))
        try:
            require(Path(info(o, h, mode, 6)).name.lower() == 'sqlite3odbc-cis.dll',
                    'wrong loaded driver')
            if out is not None:
                fields = [v.split('=', 1)[1] for v in out.split(';')
                          if v.lower().startswith('catalogmode=')]
                require(fields == [expected], 'returned CatalogMode mismatch: '+repr(fields))
            check_metadata(o, h, mode, expected == 'Main', version)
        finally:
            o.ok(o.disconnect(h), 2, h, 'SQLDisconnect')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--expected-dll-sha256', required=True)
    args = ap.parse_args()
    if os.name != 'nt' or C.sizeof(P) != 8:
        ap.error('Windows x64 Python required')
    if not str(Path.cwd()).isascii() or any(c in str(Path.cwd()) for c in ';{}'):
        ap.error('Run from an ASCII directory, e.g. C:\\333')
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST+'\\'+DRIVER, 0,
                       winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k:
        dll = Path(winreg.QueryValueEx(k, 'Driver')[0])
    digest = hashlib.sha256(dll.read_bytes()).hexdigest()
    print('DLL SHA256:', digest, flush=True)
    require(digest.lower() == args.expected_dll_sha256.lower(), 'DLL hash mismatch')
    o = ODBC()
    passed, failed = [], []

    def run(label, fn):
        try:
            fn()
        except Exception as exc:
            failed.append(label)
            print('FAIL:', label, repr(exc), flush=True)
        else:
            passed.append(label)
            print('PASS:', label, flush=True)

    with tempfile.TemporaryDirectory(prefix='catalog_accept_', dir=os.getcwd()) as tmp:
        path = Path(tmp)/'fixture.db'
        with closing(sqlite3.connect(path)) as db:
            db.executescript('CREATE TABLE Parts(id INTEGER); INSERT INTO Parts VALUES(42);')
            db.commit()
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        # Former auto-detection is false in a normal Python process. Every
        # configured case uses a fresh disposable DSN; never alter a real DSN.
        for version in (2, 3):
            with o.handle(1) as env:
                o.ok(o.setenv(env, 200, P(version), 0), 1, env, 'ODBC version')
                for configured in (None, 'Auto', 'Standard', 'Main'):
                    with user_dsn(winreg, path, dll, 0, 0, 0) as dsn:
                        if configured is not None:
                            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI+'\\'+dsn, 0,
                                               winreg.KEY_WRITE|winreg.KEY_WOW64_64KEY) as k:
                                winreg.SetValueEx(k, 'CatalogMode', 0, winreg.REG_SZ, configured)
                        expected = configured or 'Auto'
                        for mode in 'AW':
                            for prefix in ('SQLConnect', 'SQLDriverConnect'):
                                route = prefix+mode
                                run(f'ODBC{version} {route} DSN={configured!r}',
                                    lambda: check_route(o, env, dsn, route, version, expected))
                            if configured in ('Standard', 'Main'):
                                override = 'mAiN' if configured == 'Standard' else 'sTaNdArD'
                                run(f'ODBC{version} SQLDriverConnect{mode} {configured}->{override}',
                                    lambda: check_route(o, env, dsn, 'SQLDriverConnect'+mode,
                                                        version, override.title(), override))
                                # Overrides must not change the stored DSN.
                                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI+'\\'+dsn, 0,
                                                   winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k:
                                    require(winreg.QueryValueEx(k, 'CatalogMode')[0] == configured,
                                            'connection override wrote the DSN')
                            if configured == 'Standard':
                                run(f'ODBC{version} SQLDriverConnect{mode} invalid mode',
                                    lambda: check_route(o, env, dsn, 'SQLDriverConnect'+mode,
                                                        version, None, 'Invalid', invalid=True))
                for mode in 'AW':
                    for explicit in ('Standard', 'Main'):
                        run(f'ODBC{version} SQLDriverConnect{mode} DSN-less {explicit}',
                            lambda: check_route(o, env, None, 'SQLDriverConnect'+mode,
                                                version, explicit, explicit, path))
        def verify_disk():
            require(hashlib.sha256(path.read_bytes()).hexdigest() == before, 'fixture bytes changed')
            with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
                require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'integrity')
                require(db.execute('SELECT id FROM Parts').fetchall() == [(42,)], 'data changed')
        run('independent SQLite file integrity and data', verify_disk)
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL', flush=True)
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
