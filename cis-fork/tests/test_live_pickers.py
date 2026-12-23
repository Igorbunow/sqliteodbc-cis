"""Collect disposable Capture CIS and Altium DbLib picker observations."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import traceback

from test_altium_dblib import profile
from test_windows_odbc import require, user_dsn
from test_windows_trace import verified_driver

ROOT = Path(__file__).resolve().parent
PACKAGE = 'cis-31e6be3'
DLL = '7dd68e36ba3d385cc83a5ac325493f5c82f2f695af2659e27ed3fbb82ac502cb'
CLI = 'e399ddaa8e3032f99d1635206af62f05a0c3c4282f6b303e6890e954bbab948c'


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
    INSERT INTO Boxes VALUES(1,0,1,0,1);
    INSERT INTO Board VALUES(1,-1,1,-1,1);
    INSERT INTO Parts VALUES('R1','resistor');
    INSERT INTO Parts_data VALUES('C1','capacitor');
    INSERT INTO Search SELECT * FROM Parts;
    SELECT name, type FROM pragma_table_list
      WHERE schema='main' AND name NOT LIKE 'sqlite_%' ORDER BY name;
    SELECT PartNumber FROM Search WHERE Search MATCH 'resistor';
    PRAGMA integrity_check;
    """
    rows = subprocess.check_output([str(cli), '-batch', '-bail', '-init', str(db.with_suffix('.rc')),
                                    str(db), sql], text=True).splitlines()
    expected = ['Parts|table', 'Parts_data|table', 'Search|virtual']
    expected += ['Search_' + suffix + '|shadow' for suffix in ('config', 'content', 'data', 'docsize', 'idx')]
    for table in ('Board', 'Boxes'):
        expected.append(table + '|virtual')
        expected.extend(table + '_' + suffix + '|shadow' for suffix in ('node', 'parent', 'rowid'))
    require(rows == sorted(expected, key=lambda row: row.split('|')[0]) + ['R1', 'ok'], 'Unexpected fixture ' + repr(rows))


def collect(folder, note):
    import winreg
    dll = verified_driver(PACKAGE)
    cli = dll.with_name('sqlite3.exe')
    require(digest(dll) == DLL and digest(cli) == CLI, 'Wrong installed draft')
    note('DLL', DLL, 'CLI', CLI)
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


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('picker-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args)
        try:
            report('Log', log.name)
            collect(folder, report)
        except BaseException:
            traceback.print_exc(file=log)
            raise
