"""Windows x64 preset acceptance. No production DSN or database is used."""
from contextlib import closing, redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import traceback

from test_windows_odbc import require, textbuf
from test_windows_trace import ROOT, dialog, main


def checks(reg, key, api, dbc, name):
    def get(field):
        try:
            return reg.QueryValueEx(key, field)[0]
        except FileNotFoundError:
            return ''

    def put(field, value):
        reg.SetValueEx(key, field, 0, reg.REG_SZ, value)

    def verify(step, expected, catalog='Standard', journal='', readonly='1'):
        dialog(name, step, True, 'Alpha.18')
        actual = {field: get(field) for field in (
            'OEMCP', 'ForceOEMCP', 'NoWCHAR', 'CatalogMode', 'JournalMode', 'ReadOnly',
            'UnicodeSearch', 'Timeout', 'NoCreat', 'BigInt', 'Description', 'SyncPragma')}
        print(actual)
        require(''.join(actual[k] for k in ('OEMCP', 'ForceOEMCP', 'NoWCHAR')) == expected,
                'Wrong text settings')
        require(actual['CatalogMode'] == catalog and actual['JournalMode'] == journal,
                'Wrong catalog or journal setting')
        require(actual['ReadOnly'] == readonly and actual['UnicodeSearch'] == '0',
                'Access or preview changed')
        require(get('Database') == str(path) and all(get(k) == v for k, v in keep.items()),
                'Unrelated settings changed')
        require(not get('Preset') and not get('Profile'), 'Unexpected stored profile')
        print('PASS', step)

    def connect():
        api.ok(api.connect['W'](dbc, textbuf(name, 'W'), -3, None, 0, None, 0),
               2, dbc, 'SQLConnectW')
        try:
            api.value(dbc, 'SELECT count(*) FROM sample', b'0')
        finally:
            api.ok(api.disconnect(dbc), 2, dbc, 'disconnect')

    path = Path(get('Database')).with_name('profiles.db')
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE sample(id INTEGER)')
    put('Database', str(path))
    keep = {'Timeout': '1200', 'NoCreat': '1', 'BigInt': '1',
            'Description': 'Preset test', 'SyncPragma': 'NORMAL'}
    for field, value in keep.items():
        put(field, value)
    put('ReadOnly', '1')
    put('CatalogMode', 'Main')
    baseline = path.read_bytes()
    verify('1. OrCAD CIS: No, then OrCAD CIS: Yes. OK.', '111')
    connect()
    verify('2. Legacy ANSI: Yes. OK.', '101')
    connect()
    verify('3. Standard Unicode: Yes. OK.', '000')
    connect()
    verify('4. OrCAD CIS: Yes. Clear ForceOEMCP. Select Main catalog. OK.', '101', 'Main')
    connect()
    require(path.read_bytes() == baseline, 'Preset changed database')
    put('ReadOnly', '0')
    verify('5. Advanced: WAL. OK, No. OK, Yes.', '101', 'Main', 'WAL', '0')
    require(path.read_bytes() == baseline, 'Saving WAL changed database before connect')
    connect()
    with closing(sqlite3.connect(path)) as db:
        require(db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal', 'Expected WAL')
    print('PASS effective WAL')
    verify('6. Advanced: Leave unchanged. OK.', '101', 'Main', '', '0')
    connect()
    with closing(sqlite3.connect(path)) as db:
        require(db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal', 'WAL reset')
    print('PASS persistent WAL after clearing the request')


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('presets-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                main(checks)
            except Exception:
                traceback.print_exc()
                result = 'FAIL alpha.18 presets'
            else:
                result = 'PASS alpha.18 presets'
            print(result)
    print(result, log)
    raise SystemExit(int(result.startswith('FAIL')))
