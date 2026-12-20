"""Reproduce Capture-style connection-string reuse with one disposable User DSN."""
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_windows_odbc import DRIVER, ODBC, ODBC_INI, ODBC_INST, P, S, require, textbuf, user_dsn

ROOT = Path(__file__).resolve().parent


def fixture(path, marker):
    with path.open('xb'):
        pass
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE Component(PartNumber TEXT PRIMARY KEY, "Value" TEXT)')
        db.execute('INSERT INTO Component VALUES(?, ?)', (marker, '10k'))


def check_database(path, expected):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT * FROM Component ORDER BY PartNumber').fetchall()
        require(rows == expected, f'{path.name} unexpected rows {rows!r}')
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check')


def replay(api, env, mode, text, hint, marker, readonly, note, *, commit=False, preview=False):
    with api.handle(2, env) as h:
        if hint:
            api.ok(api.setattr(h, 101, P(1), 0), 2, h, 'Pre-connect hint')
        out = C.create_unicode_buffer(4096) if mode == 'W' else C.create_string_buffer(4096)
        size = S()
        # Capture uses SQL_DRIVER_COMPLETE with an already configured database.
        window = None
        if commit:
            desktop = C.WinDLL('user32').GetDesktopWindow
            desktop.restype = P
            window = desktop()
        rc = api.driverconnect[mode](h, window, textbuf(text, mode), -3, out, len(out),
                                     C.byref(size), 1 if commit else 0)
        api.ok(rc, 2, h, 'SQLDriverConnect', (0, 1))
        try:
            completed = out.value if mode == 'W' else out.value.decode('mbcs')
            require('ignoreconnectionreadonly=' not in completed.lower(), 'Policy leaked into result')
            if hint:
                api.ok(api.setattr(h, 101, P(1), 0), 2, h, 'Post-connect hint', (0, 1))
            access, info = C.c_uint32(99), C.create_unicode_buffer(8)
            api.ok(api.info['W'](h, 25, info, C.sizeof(info), None), 2, h, 'Read-only info')
            api.ok(api.getattr(h, 101, C.byref(access), C.sizeof(access), None), 2, h, 'Access mode')
            note(mode, 'hint', hint, 'database', marker, 'info', info.value, 'mode', access.value)
            require(info.value == ('Y' if readonly else 'N'), 'SQL_DATA_SOURCE_READ_ONLY')
            require(access.value == int(readonly), 'SQL_ATTR_ACCESS_MODE')
            require(f'ReadOnly={int(readonly)};' in completed, 'Completed ReadOnly')
            api.value(h, 'SELECT PartNumber FROM Component', marker.encode())
            api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Autocommit off')
            try:
                with api.handle(3, h) as st:
                    sql = """UPDATE Component SET "Value"='22k'"""
                    rc = api.direct[mode](st, textbuf(sql, mode), -3)
                    api.ok(rc, 3, st, 'Update', (-1,) if readonly else (0,))
                    if readonly:
                        diag = api.diagnostics(3, st)
                        note('Write rejected', diag)
                        if preview:
                            require(any((native & 255) == 23 or 'not authorized' in msg.lower()
                                        for _, native, msg in diag), 'Expected preview authorization refusal')
                        else:
                            require(diag and diag[0][0] == '25006', f'Expected 25006, got {diag!r}')
                    else:
                        api.exec(st, "INSERT INTO Component VALUES('TMP-1', '33k')", mode)
                api.value(h, 'SELECT "Value" FROM Component WHERE PartNumber <> \'TMP-1\'',
                          b'10k' if readonly else b'22k')
            except BaseException:
                api.endtran(2, h, 1)
                raise
            api.ok(api.endtran(2, h, 0 if commit else 1), 2, h, 'Commit' if commit else 'Rollback')
            return completed
        finally:
            api.ok(api.disconnect(h), 2, h, 'Disconnect')


def run(folder, note):
    import winreg as reg
    require(C.sizeof(P) == 8, 'Run with 64-bit Python')
    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER) as key:
        dll = Path(reg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    note('DLL SHA256', digest)
    manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
    require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong installed DLL')
    first, second = folder / 'A.db', folder / 'B.db'
    fixture(first, 'A')
    fixture(second, 'B')
    api = ODBC()
    with user_dsn(reg, first, dll, 1, 1, 1) as name, api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC version')

        def options(**values):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0, reg.KEY_SET_VALUE) as key:
                for field, value in values.items():
                    reg.SetValueEx(key, field, 0, reg.REG_SZ, str(value))

        options(ReadOnly=0, UnicodeSearch=0, ForceDSNDatabase=0, AdvisoryAccessMode=0,
                Tracefile=folder / 'driver.log')
        fresh = f'DSN={name};'
        old = replay(api, env, 'W', fresh, True, 'A', True, note)
        require(str(first) in old, 'Missing original path')
        options(Database=second, ForceDSNDatabase=1, AdvisoryAccessMode=1)
        for mode in 'AW':
            replay(api, env, mode, fresh, True, 'B', False, note)
            for hint in (False, True):
                replay(api, env, mode, old, hint, 'B', True, note)
        check_database(first, [('A', '10k')])
        check_database(second, [('B', '10k')])
        note('PASS fresh DSN and protected replay')

        def configure(value):
            # Exercise the installer's noninteractive ConfigDSN path.
            change = C.WinDLL('odbccp32').SQLConfigDataSource
            change.argtypes = [P, C.c_ushort, C.c_char_p, C.c_char_p]
            change.restype = C.c_int
            fields = f'DSN={name}\0IgnoreConnectionReadOnly={value}\0\0'.encode('ascii')
            require(change(None, 2, DRIVER.encode('ascii'), fields), 'ConfigDSN failed')
            check_options(value)

        def check_options(value):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                for field, expected in (('IgnoreConnectionReadOnly', value), ('ForceDSNDatabase', 1),
                                        ('AdvisoryAccessMode', 1), ('ReadOnly', 0), ('UnicodeSearch', 0)):
                    require(reg.QueryValueEx(key, field)[0] == str(expected), f'Wrong saved {field}')
                require(Path(reg.QueryValueEx(key, 'Database')[0]) == second, 'Saved file changed')

        injected = old.rstrip(';') + ';IgnoreConnectionReadOnly=1;'
        replay(api, env, 'W', injected, False, 'B', True, note)
        direct = (f'DRIVER={{{DRIVER}}};Database={first};ReadOnly=1;ForceDSNDatabase=1;'
                  'AdvisoryAccessMode=1;IgnoreConnectionReadOnly=1;')
        replay(api, env, 'W', direct, False, 'A', True, note)
        configure(1)
        for mode in 'AW':
            for hint in (False, True):
                replay(api, env, mode, old, hint, 'B', False, note)
            for field in ('ForceDSNDatabase', 'AdvisoryAccessMode'):
                options(**{field: 0})
                replay(api, env, mode, old.rstrip(';') + f';{field}=1;', False,
                       'A' if field == 'ForceDSNDatabase' else 'B', True, note)
                options(**{field: 1})
            options(ReadOnly=1)
            replay(api, env, mode, old, False, 'B', True, note)
            replay(api, env, mode, fresh + 'ReadOnly=0;', True, 'B', True, note)
            options(ReadOnly=0, UnicodeSearch=1)
            replay(api, env, mode, old, False, 'B', True, note, preview=True)
            options(UnicodeSearch=0)
        configure(0)
        replay(api, env, 'W', injected, False, 'B', True, note)
        check_database(first, [('A', '10k')])
        check_database(second, [('B', '10k')])
        note('PASS policy guards and rollback')

        if sys.argv[1:] == ['--gui']:
            from test_windows_trace import dialog
            note('Temporary DSN', name)
            dialog(name, 'Compatibility → Configuration preset → OrCAD CIS → Да.\n'
                   'Проверьте три нижних флажка. Unicode search выключен.\nНажмите OK.',
                   True, 'Capture CIS — временный DSN')
            check_options(1)
            note('PASS OrCAD CIS preset')
        else:
            configure(1)
        replay(api, env, 'W', old, False, 'B', False, note, commit=True)
        check_database(first, [('A', '10k')])
        check_database(second, [('B', '22k'), ('TMP-1', '33k')])
        note('PASS committed edit and insert only in B')
    trace = (folder / 'driver.log').read_text(encoding='utf8', errors='replace')
    require('explicit_ro=1 advisory=1 ignored_connection_ro=1' in trace, 'Missing override trace')
    require('explicit_ro=1 advisory=1 ignored_connection_ro=0' in trace, 'Missing protected trace')
    note('PASS CIS REPLAY')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'replay.log')
    with (folder / 'replay.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*values):
            print(*values, file=log, flush=True)
            print(*values, flush=True)
        try:
            require(sys.argv[1:] in ([], ['--gui']), 'Usage: test_cis_replay.py [--gui]')
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL CIS REPLAY')
            sys.exit(1)
