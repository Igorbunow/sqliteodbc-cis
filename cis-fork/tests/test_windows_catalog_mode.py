#!/usr/bin/env python3
"""Windows x64 catalog mode, attached metadata and connection-string replay."""
import argparse
from contextlib import closing
import ctypes as C
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile

from test_windows_odbc import ODBC, DRIVER, ODBC_INI, ODBC_INST, I, L, P, S, require, textbuf, user_dsn


def info(o, h, mode, ident):
    b = C.create_unicode_buffer(128) if mode == 'W' else C.create_string_buffer(128)
    n = S(-1)
    o.ok(o.info[mode](h, ident, b, C.sizeof(b), C.byref(n)), 2, h, 'SQLGetInfo'+mode)
    return b.value if mode == 'W' else b.value.decode('ascii')


def check_metadata(o, h, mode, enabled, version):
    require(info(o, h, mode, 42) == ('catalog' if enabled else ''),
            'SQL_QUALIFIER_TERM mismatch')
    # FILE_CATALOG and usage in DML, table definitions and index definitions.
    for code, field, value, expected in ((84, 'SQL_FILE_USAGE', S(-1), 2),
                                         (92, 'SQL_CATALOG_USAGE', I(-1), 1 | 4 | 8)):
        o.ok(o.info[mode](h, code, C.byref(value), C.sizeof(value), C.byref(S())), 2, h, field)
        want = expected if enabled else 0
        require(value.value == want, f'{field}: got {value.value}, expected {want}')
    if version == 3:
        require(info(o, h, mode, 10003) == ('Y' if enabled else 'N'),
                'SQL_CATALOG_NAME mismatch')
        buf = C.create_string_buffer(32)
        o.ok(o.getattr(h, 109, buf, len(buf), C.byref(I())), 2, h, 'SQL_ATTR_CURRENT_CATALOG')
        require(buf.value == (b'main' if enabled else b''), f'Current catalog {buf.value!r}')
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


def check_attachment(o, h, mode, enabled):
    def execute(sql):
        with o.handle(3, h) as st:
            o.exec(st, sql, mode)

    execute("ATTACH ':memory:' AS aux")
    execute('CREATE TABLE aux.Parts(other_id INTEGER)')
    for attached in (True, False):
        if not attached:
            execute('DETACH aux')
        for name, fn, pattern, fourth in (
                ('SQLTables', o.tables[mode], 'TABLE', b'TABLE'),
                ('SQLColumns', o.columns[mode], '%', b'other_id' if enabled else b'id')):
            label = f'{name}{mode} attached={attached} main-mode={enabled}'
            with o.handle(3, h) as st:
                o.ok(fn(st, textbuf('aux', mode), -3, None, 0, textbuf('Parts', mode), -3,
                        textbuf(pattern, mode), -3), 3, st, label)
                if attached or not enabled:
                    # Standard ignores the catalog argument and still lists main.Parts.
                    cat = b'aux' if enabled else (None if name == 'SQLTables' else b'')
                    o.data(st, 1, 1, cat)
                    buf, n = C.create_string_buffer(64), L(-1)
                    o.ok(o.get(st, 4, 1, buf, len(buf), C.byref(n)), 3, st, label)
                    require(n.value == len(fourth) and buf.value == fourth,
                            f'{label}: got {buf.value!r}, expected {fourth!r}')
                require(o.fetch(st) == 100, f'{label} unexpected row')


def check_route(o, env, dsn, route, version, expected, explicit=None, dbpath=None, invalid=False,
                *, replay=None, marker=42):
    mode = route[-1]
    with o.handle(2, env) as h:
        out = None
        if route.startswith('SQLDriverConnect'):
            cs = ('DSN='+dsn+';' if dsn else
                  'DRIVER={'+DRIVER+'};Database='+str(dbpath)+';OEMCP=0;')
            if explicit is not None:
                cs += 'CatalogMode='+explicit+';'
            if replay is not None:
                cs = replay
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
            check_attachment(o, h, mode, expected == 'Main')
            o.value(h, 'SELECT id FROM Parts', str(marker).encode('ascii'), mode=mode)
            return out
        finally:
            o.ok(o.disconnect(h), 2, h, 'SQLDisconnect')


def check_replay(reg, dll, o, env, version, modes, first, second, initial, force):
    current = 'Main' if initial == 'Standard' else 'Standard'
    with user_dsn(reg, first, dll, 0, 0, 0) as dsn:
        def configure(**values):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI+'\\'+dsn, 0,
                             reg.KEY_SET_VALUE | reg.KEY_WOW64_64KEY) as key:
                for field, value in values.items():
                    reg.SetValueEx(key, field, 0, reg.REG_SZ, str(value))

        configure(CatalogMode=initial)
        print(f'Replay ODBC{version} {modes} ForceDSNDatabase={force} original={initial}/42')
        saved = check_route(o, env, dsn, 'SQLDriverConnect'+modes[0], version, initial)
        require(str(first) in saved, 'Original path missing from completed string')
        configure(Database=second, CatalogMode=current, ForceDSNDatabase=force)
        route = 'SQLDriverConnect'+modes[1]
        print(f'Checking cached string with {initial}/{84 if force else 42}')
        cached = check_route(o, env, dsn, route, version, initial, replay=saved, marker=84 if force else 42)
        require(str(second if force else first) in cached, 'Wrong replayed database path')
        print(f'Checking fresh DSN with {current}/84')
        fresh = check_route(o, env, dsn, route, version, current, marker=84)
        require(str(second) in fresh, 'Wrong fresh database path')
        with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI+'\\'+dsn, 0,
                         reg.KEY_READ | reg.KEY_WOW64_64KEY) as key:
            for field, value in (('CatalogMode', current), ('Database', second), ('ForceDSNDatabase', force)):
                require(reg.QueryValueEx(key, field)[0] == str(value), f'Replay changed {field}')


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
        path, other = Path(tmp)/'fixture.db', Path(tmp)/'other.db'
        fixtures = {path: 42, other: 84}
        before = {}
        for file, marker in fixtures.items():
            with closing(sqlite3.connect(file)) as db, db:
                db.execute('CREATE TABLE Parts(id INTEGER)')
                db.execute('INSERT INTO Parts VALUES(?)', (marker,))
            before[file] = hashlib.sha256(file.read_bytes()).hexdigest()
        # Former auto-detection is false in a normal Python process. Every
        # configured case uses a fresh disposable DSN; never alter a real DSN.
        for version in (2, 3):
            with o.handle(1) as env:
                o.ok(o.setenv(env, 200, P(version), 0), 1, env, 'ODBC version')
                for configured in (None, '', 'Auto', 'Standard', 'Main'):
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
                for modes in ('AA', 'AW', 'WA', 'WW'):
                    for initial in ('Standard', 'Main'):
                        for force in (0, 1):
                            run(f'ODBC{version} replay {modes} initial={initial} ForceDSNDatabase={force}',
                                lambda: check_replay(winreg, dll, o, env, version, modes,
                                                     path, other, initial, force))
        def verify_disk():
            for file, marker in fixtures.items():
                require(hashlib.sha256(file.read_bytes()).hexdigest() == before[file], f'{file.name} changed')
                with closing(sqlite3.connect(file.as_uri()+'?mode=ro', uri=True)) as db:
                    require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'integrity')
                    require(db.execute('SELECT id FROM Parts').fetchall() == [(marker,)], 'data changed')
        run('independent SQLite file integrity and data', verify_disk)
    print(f'SUMMARY: {len(passed)} PASS, {len(failed)} FAIL', flush=True)
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(main())
