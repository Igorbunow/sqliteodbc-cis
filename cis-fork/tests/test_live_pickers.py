"""Collect disposable Capture CIS and Altium DbLib picker observations."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import traceback
import sys
import sqlite3
from contextlib import closing
from uuid import uuid4

from test_altium_dblib import profile
from test_windows_odbc import require, user_dsn
from test_windows_trace import verified_live_driver
from transition_windows import DRAFT11

ROOT = Path(__file__).resolve().parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def fixture(cli, db):
    require(not db.exists(), 'Fresh database required')
    sql = """
    CREATE TABLE Parts(PartNumber TEXT PRIMARY KEY, Description TEXT);
    CREATE TABLE Parts_data(PartNumber TEXT PRIMARY KEY, Description TEXT);
    CREATE VIRTUAL TABLE Search USING fts5(PartNumber, Description);
    CREATE VIRTUAL TABLE Boxes USING rtree(id,xmin,xmax,ymin,ymax);
    CREATE VIRTUAL TABLE Board USING rtree_i32(id,xmin,xmax,ymin,ymax);
    CREATE VIRTUAL TABLE Legacy3 USING fts3(Description);
    CREATE VIRTUAL TABLE Legacy4 USING fts4(Description,tokenize=unicode61,prefix='2,3');
    INSERT INTO Boxes VALUES(1,0,1,0,1);
    INSERT INTO Board VALUES(1,-1,1,-1,1);
    INSERT INTO Parts VALUES('R1','resistor');
    INSERT INTO Parts_data VALUES('C1','capacitor');
    INSERT INTO Search SELECT * FROM Parts;
    INSERT INTO Legacy3 SELECT Description FROM Parts;
    INSERT INTO Legacy4 SELECT Description FROM Parts;
    ANALYZE;
    SELECT name, type FROM pragma_table_list
      WHERE schema='main' AND name != 'sqlite_schema' ORDER BY name;
    SELECT PartNumber FROM Search WHERE Search MATCH 'resistor';
    SELECT Description FROM Legacy3 WHERE Legacy3 MATCH 'resistor';
    SELECT Description FROM Legacy4 WHERE Legacy4 MATCH 'res*';
    PRAGMA integrity_check;
    """
    rows = subprocess.check_output([str(cli), '-batch', '-bail', '-init', str(db.with_suffix('.rc')),
                                    str(db), sql], text=True).splitlines()
    expected = ['Parts|table', 'Parts_data|table', 'Search|virtual']
    expected += ['Search_' + suffix + '|shadow' for suffix in ('config', 'content', 'data', 'docsize', 'idx')]
    expected.extend(['sqlite_stat1|table', 'sqlite_stat4|table'])
    for table in ('Legacy3', 'Legacy4'):
        expected.append(table + '|virtual')
        expected.extend(table + '_' + suffix + '|shadow' for suffix in ('content', 'segdir', 'segments'))
    expected.extend(['Legacy4_docsize|shadow', 'Legacy4_stat|shadow'])
    for table in ('Board', 'Boxes'):
        expected.append(table + '|virtual')
        expected.extend(table + '_' + suffix + '|shadow' for suffix in ('node', 'parent', 'rowid'))
    require(rows == sorted(expected, key=lambda row: row.split('|')[0]) + ['R1', 'resistor', 'resistor', 'ok'], 'Unexpected fixture ' + repr(rows))


def collect(folder, note):
    import winreg
    dll = verified_live_driver(DRAFT11.name, 'sqlite3.exe')
    cli = dll.with_name('sqlite3.exe')
    note('Package', DRAFT11.name, 'DLL', digest(dll), 'CLI', digest(cli))
    db = folder / 'Picker.db'
    db.with_suffix('.rc').touch(exist_ok=False)
    fixture(cli, db)
    before = digest(db)
    for client in ('Capture', 'Altium'):
        trace = folder / (client + '.log')
        with user_dsn(winreg, db, dll, 0, 0, 0) as name:
            profile(winreg, name, db, trace)
            note('READY', client, name)
            if client == 'Altium':
                note('Provider=MSDASQL;DSN=' + name + ';')
            note('Снимок списка таблиц сохраните в', folder / (client + '.png'))
            answer = input('Введите видимые таблицы через запятую или ? при ошибке: ')
            note(client, 'observed', answer)
            input('Закройте тестовый мастер и приложение, затем нажмите Enter. ')
        note('Removed temporary DSN', name)
        require(digest(db) == before, 'Fixture changed')
        data = trace.read_text(encoding='utf-8', errors='replace') if trace.exists() else ''
        opened = re.findall(r"^-- sqlite3_open: '(.+)'", data, re.M)
        note(client, 'opens', len(opened), 'table_list', data.lower().count('table_list'),
             'screenshot', (folder / (client + '.png')).exists())
        require(all(Path(path) == db for path in opened) and 'actual_ro=0' not in data,
                'Unexpected database or access')
    note('COLLECTED picker observations. Review both traces and screenshots.')


def view_fixture(folder, source, token, *, replay=False):
    from test_cis_bigint import DB_HASH, fixture_file
    main, stock = folder / 'Library.db', folder / 'Stock.db'
    if replay:
        saved = ROOT.parent / 'cis-c7972cc' / 'logs' / 'picker-20261225T161759.806916Z'
        for path, pin in (
            (main, 'd2ab6b06e0dcc7e241bd19cbc24dbdaf9421b6a5ca3abe45624a6d39626651c1'),
            (stock, 'be96488c6d7a97cc0abbe0d693e23a3fcf9e906a9a9cb3400af9024c4267e6a1'),
        ):
            path.write_bytes(fixture_file(saved / path.name, pin))
    else:
        main.write_bytes(fixture_file(source / 'orcad_cis_types.db', DB_HASH))
        with closing(sqlite3.connect(main)) as db, db:
            db.execute('ALTER TABLE EdgeTypes RENAME TO SourceParts')
        with closing(sqlite3.connect(stock)) as db, db:
            db.execute('CREATE TABLE Stock(code TEXT PRIMARY KEY, qty INTEGER, label TEXT)')
            db.execute('INSERT INTO Stock VALUES(?,?,?)', ('CIS-N-005', 7, token))
    settings = dict(MultiFile=1, MainMode='RO', FileCount=1, File1Path=stock, File1Mode='RO',
                    File1Alias='inv', ViewsOnly=1, ViewCount=2, View1Name='EdgeTypes',
                    View1SQL=('SELECT p.PartNumber,p.PartType,p.SchematicPart,p.PCBFootprint,p.Value,'
                              "s.label || '-' || (s.qty*3) AS Description,p.Integer32,"
                              '9007199254740993 AS Integer64,p.RealValue,p.DecimalValue,p."Текст64" '
                              'FROM main.SourceParts p JOIN inv.Stock s ON p.PartNumber=s.code'),
                    View1Types='AUTO,AUTO,AUTO,AUTO,AUTO,TEXT,AUTO,BIGINT,AUTO,AUTO,AUTO',
                    View2Name='Inventory', View2SQL='SELECT code, qty FROM inv.Stock',
                    View2Types='AUTO,AUTO', ForceDSNDatabase=1, BigIntAsText=1, DecimalTypes=0)
    return main, stock, settings


def draft_settings(settings, client):
    """Use the accepted Capture profile without changing Altium's Unicode path."""
    if client == 'Capture':
        return dict(settings, View1Types=settings['View1Types'].replace(',TEXT,', ',VARCHAR,'),
                    NoWCHAR=1, OEMCP=1, ForceOEMCP=1)
    return settings


def collect_views(folder, note, retry=None):
    import winreg as reg
    from test_cis_bigint import DBC_HASH, MAPPED_HASH, copy_dbc, fixture_file
    from test_windows_odbc import ODBC_INI
    from transition_windows import ALPHA113

    package = ALPHA113 if retry else DRAFT11
    dll = verified_live_driver(package.name, 'cis-dbc.exe')
    source = ROOT.parents[1] / 'acceptance' / (package.name if retry else ROOT.name)
    token = 'JOIN-101DBE' if retry else 'JOIN-' + uuid4().hex[:6].upper()
    main, stock, settings = view_fixture(folder, source, token, replay=bool(retry))
    if retry:
        # Match the mapped DBC's VARCHAR(255) without changing the view SQL.
        settings['View1Types'] = settings['View1Types'].replace(',TEXT,', ',VARCHAR,')
        if retry == '--capture-ansi':
            settings.update(NoWCHAR=1, OEMCP=1, ForceOEMCP=1)
        note('Capture repeat', retry)
    note('Package', package.name, 'Installed DLL', digest(dll), 'marker', token)
    original = fixture_file(source / 'CIS_TYPES.DBC', DBC_HASH)
    mapped = folder / 'Mapped.DBC'
    subprocess.run([dll.with_name('cis-dbc.exe'), source / 'CIS_TYPES.DBC', '--field',
                    'EdgeTypes', 'Integer64', '--output', mapped], check=True, timeout=30)
    template = original, fixture_file(mapped, MAPPED_HASH)
    before = digest(main), digest(stock)
    note('Original hashes', before)
    clients = ('Capture',) if retry else ('Capture', 'Altium')
    for client in clients:
        trace = folder / (client + '.log')
        with user_dsn(reg, main, dll, 0, 0, 0) as name:
            profile(reg, name, main, trace)
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                             reg.KEY_READ | reg.KEY_SET_VALUE) as key:
                options = settings if retry else draft_settings(settings, client)
                note(client, 'profile', options)
                for field, value in options.items():
                    reg.SetValueEx(key, field, 0, reg.REG_SZ, str(value))
                    require(reg.QueryValueEx(key, field)[0] == str(value), field)
            if client == 'Capture':
                dbc = folder / 'Views.DBC'
                copy_dbc(template, name, dbc)
                note('DBC', dbc)
            else:
                note('Provider=MSDASQL;DSN=' + name + ';')
            note('READY', client, name, 'screenshots', folder)
            if retry:
                note('Откройте готовый Views.DBC и EdgeTypes → Resistor. Мастер New не нужен.')
                note('При ошибке сохраните снимок и текст ошибки из Session Log. Введите код вместо значения.')
            elif client == 'Capture':
                note('Проверьте список через New и нажмите Cancel. Затем откройте Views.DBC и EdgeTypes → Resistor.')
            else:
                note('Проверьте список, строку CIS-N-005 в EdgeTypes и qty в Inventory.')
            fields = ('Description', 'Integer64') if retry else ('tables', 'Description', 'Integer64')
            if client == 'Altium':
                fields += ('qty',)
            for label in fields:
                answer = input(label + ' (фактическое значение или ?): ')
                note(client, label, answer)
            input('Верните исходный DBC или закройте тестовый DbLib. Закройте приложение и нажмите Enter. ')
        note('Removed temporary DSN', name)
        require(before == (digest(main), digest(stock)), 'Source file changed')
        data = trace.read_text(encoding='utf-8', errors='replace') if trace.exists() else ''
        note(client, 'trace bytes', len(data), 'table_list', data.lower().count('table_list'))
        require('actual_ro=0' not in data, 'Unexpected writable connection')
    note('COLLECTED view observations. Review traces and screenshots.')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('picker-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args)
        try:
            report('Log', log.name)
            if len(sys.argv) == 2 and sys.argv[1] in ('--capture-varchar', '--capture-ansi'):
                collect_views(folder, report, sys.argv[1])
            elif sys.argv[1:] == ['--views']:
                collect_views(folder, report)
            else:
                require(len(sys.argv) == 1, 'Expected --views, --capture-varchar, --capture-ansi or no arguments')
                collect(folder, report)
        except BaseException:
            traceback.print_exc(file=log)
            raise
