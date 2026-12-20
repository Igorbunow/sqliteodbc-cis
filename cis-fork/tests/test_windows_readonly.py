"""Windows x64 read-only acceptance using a disposable User DSN."""
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import traceback

from test_windows_odbc import DRIVER, P, require, textbuf
from test_windows_trace import ROOT, dialog, main

ACCESS_MODE = 101
DATA_SOURCE_READ_ONLY = 25


def checks(reg, key, api, dbc, name, *, interactive=True):
    path = Path(reg.QueryValueEx(key, 'Database')[0])
    aux = path.with_name('attached.db')
    with closing(sqlite3.connect(aux)) as db:
        db.execute('CREATE TABLE other(id INTEGER)')
    before = aux.read_bytes()

    def statement(sql, denied=False):
        with api.handle(3, dbc) as st:
            rc = api.direct['W'](st, textbuf(sql, 'W'), -3)
            if denied:
                diag = api.diagnostics(3, st)
                print(sql, rc, diag)
                require(rc == -1 and any((code & 255) == 8 or 'readonly' in msg.lower()
                                         for _, code, msg in diag), 'Expected SQLITE_READONLY')
            else:
                api.ok(rc, 3, st, sql, allowed=(0, 1, 100) if sql.startswith('UPDATE ') else (0, 1))

    def access(ro):
        value = C.c_uint(99)
        flag = C.create_string_buffer(8)
        api.ok(api.getattr(dbc, ACCESS_MODE, C.byref(value), 4, None), 2, dbc, 'access')
        api.ok(api.info['A'](dbc, DATA_SOURCE_READ_ONLY, flag, 8, None), 2, dbc, 'info')
        print('Access', value.value, flag.value)
        require(flag.value == (b'Y' if ro else b'N') and value.value == int(ro),
                'Incorrect access mode')

    def probe(label, mode='W', options=None, ro=True, fail=False, extra=False):
        print('Checking', label, mode)
        if options is None:
            rc = api.connect[mode](dbc, textbuf(name, mode), -3, None, 0, None, 0)
        else:
            rc = api.driverconnect[mode](dbc, None, textbuf(options, mode), -3,
                                         None, 0, None, 0)
        if fail:
            print('Expected refusal', rc, api.diagnostics(2, dbc))
            require(rc == -1, 'Unexpected open')
            print('PASS refused', label)
            return
        api.ok(rc, 2, dbc, label, allowed=(0, 1))
        try:
            access(ro)
            api.value(dbc, 'SELECT count(*) FROM sample', b'0', mode=mode)
            if ro:
                if extra:
                    rc = api.setattr(dbc, ACCESS_MODE, P(0), 0)
                    diag = api.diagnostics(2, dbc)
                    print('Request write access', rc, diag)
                    require(rc == 1 and diag and diag[0][0] == '01S02', 'Expected 01S02')
                    access(True)
                statement('INSERT INTO main.sample VALUES(1)', True)
                if extra:
                    statement('CREATE TEMP TABLE scratch(id INTEGER)')
                    statement('INSERT INTO scratch VALUES(17)')
                    api.value(dbc, 'SELECT id FROM scratch', b'17')
                    statement("ATTACH DATABASE '" + str(aux).replace("'", "''") + "' AS side")
                    api.value(dbc, 'SELECT count(*) FROM side.other', b'0')
                    statement('INSERT INTO side.other VALUES(2)', True)
            else:
                statement('UPDATE sample SET id=17 WHERE 0')
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, 'disconnect')
        print('PASS', label, mode)

    probe('missing key defaults to writable', ro=False)
    if interactive:
        dialog(name, '1. General: check Open read-only. Click OK.', True, 'Alpha.17')
    else:
        reg.SetValueEx(key, 'ReadOnly', 0, reg.REG_SZ, '1')
    require(reg.QueryValueEx(key, 'ReadOnly')[0] == '1', 'Expected saved ReadOnly=1')
    for mode in 'AW':
        probe('SQLConnect', mode)
        probe('stored policy', mode, f'DSN={name};ReadOnly=0;', extra=mode == 'W')
    require(aux.read_bytes() == before, 'Attached database changed')
    if interactive:
        dialog(name, '2. General: clear Open read-only. Click Cancel.', False, 'Alpha.17')
        require(reg.QueryValueEx(key, 'ReadOnly')[0] == '1', 'Cancel changed ReadOnly')
        dialog(name, '3. General: clear Open read-only. Click OK.', True, 'Alpha.17')
    else:
        reg.SetValueEx(key, 'ReadOnly', 0, reg.REG_SZ, '0')
    require(reg.QueryValueEx(key, 'ReadOnly')[0] == '0', 'Expected saved ReadOnly=0')
    probe('reconnect after clearing policy', ro=False)
    probe('connection override', options=f'DSN={name};ReadOnly=1;')
    prefix = f'DRIVER={{{DRIVER}}};Database='
    missing = path.with_name('missing.db')
    for target in (missing, ':memory:', 'file:test?mode=memory', path.as_uri() + '?mode=rw'):
        probe(str(target), options=f'{prefix}{target};ReadOnly=1;', fail=True)
    require(not missing.exists(), 'Missing file was created')
    probe('URI ro', options=f'{prefix}{path.as_uri()}?mode=ro;')
    with closing(sqlite3.connect(aux)) as db:
        db.execute('CREATE TABLE sample(id INTEGER)')
        require(db.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal', 'WAL setup')
        probe('WAL', options=f'{prefix}{aux};ReadOnly=1;JournalMode=DELETE;')
        require(db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal', 'WAL changed')


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('readonly-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                main(checks)
            except Exception:
                traceback.print_exc()
                result = 'FAIL alpha.17'
            else:
                result = 'PASS alpha.17'
            print(result)
    print(result, log)
    raise SystemExit(int(result.startswith('FAIL')))
