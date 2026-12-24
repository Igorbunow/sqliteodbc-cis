"""Check a disposable catalog via Windows ODBC, MSDASQL and Altium DbLib."""
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import traceback
import uuid

from test_windows_odbc import ODBC, ODBC_INI, P, require, textbuf, user_dsn
from test_windows_trace import verified_live_driver

ROOT = Path(__file__).resolve().parent
NUMBER = 9007199254740993
DESCRIPTION = 'Резистор Ёж'
SETTINGS = dict(ReadOnly=1, NoCreat=1, OEMCP=0, ForceOEMCP=0, NoWCHAR=0,
                ForceDSNDatabase=0, AdvisoryAccessMode=0, IgnoreConnectionReadOnly=0,
                UnicodeSearch=0, BigInt=0, BigIntAsText=0, CatalogMode='Standard')


def fixture(path, token):
    with path.open('xb'):
        pass
    with closing(sqlite3.connect(path)) as db, db:
        common = ('PartNumber VARCHAR(32) NOT NULL PRIMARY KEY, PartValue VARCHAR(32) NOT NULL, '
                  'Description VARCHAR(80), [Library Ref] VARCHAR(32), [Footprint Ref] VARCHAR(32)')
        db.execute(f'CREATE TABLE Resistors ({common})')
        db.execute(f'CREATE TABLE Capacitors ({common}, Integer64 BIGINT, CodeText VARCHAR(20))')
        db.executemany('INSERT INTO Resistors VALUES (?,?,?,?,?)', [
            ('R-' + token, '47k', DESCRIPTION, 'DEMO_R', 'DEMO_0603'),
            ('R-REF', '10k', 'Resistor', 'DEMO_R', 'DEMO_0805')])
        db.executemany('INSERT INTO Capacitors VALUES (?,?,?,?,?,?,?)', [
            ('C-' + token, '100n', 'Конденсатор', 'DEMO_C', 'DEMO_0603', NUMBER, str(NUMBER)),
            ('C-REF', '1u', 'Capacitor', 'DEMO_C', 'DEMO_0805', None, None)])
    return sha256(path.read_bytes()).digest()


def profile(reg, name, database, trace, *, readonly=True):
    with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                     reg.KEY_READ | reg.KEY_SET_VALUE | reg.KEY_WOW64_64KEY) as key:
        require(Path(reg.QueryValueEx(key, 'Database')[0]) == database, 'Wrong database path')
        for field, value in dict(SETTINGS, ReadOnly=int(readonly), Tracefile=trace).items():
            reg.SetValueEx(key, field, 0, reg.REG_SZ, str(value))
            require(reg.QueryValueEx(key, field) == (str(value), reg.REG_SZ), f'DSN option {field}')


def controls(api, dbc, token, *, readonly=True):
    info = C.create_string_buffer(8)
    api.ok(api.info['W'](dbc, 25, info, len(info), None), 2, dbc, 'SQL_DATA_SOURCE_READ_ONLY')
    require(info.raw[:2] == (b'Y\0' if readonly else b'N\0'), 'Unexpected main database access')
    for table in ('Resistors', 'Capacitors'):
        with api.handle(3, dbc) as st:
            api.ok(api.tables['W'](st, None, 0, None, 0, textbuf(table, 'W'), -3,
                                   textbuf('TABLE', 'W'), -3), 3, st, 'SQLTablesW')
            api.data(st, 3, -8, table.encode('utf-16le'))
            require(api.fetch(st) == 100, 'Duplicate table')
        with api.handle(3, dbc) as st:
            api.ok(api.columns['W'](st, None, 0, None, 0, textbuf(table, 'W'), -3,
                                    textbuf('Library Ref', 'W'), -3), 3, st, 'SQLColumnsW')
            api.data(st, 4, -8, 'Library Ref'.encode('utf-16le'))
            require(api.fetch(st) == 100, 'Duplicate library field')
        api.value(dbc, f'SELECT count(*) FROM [{table}]', b'2')
    api.value(dbc, "SELECT Description FROM [Resistors] WHERE PartValue='47k'",
              DESCRIPTION.encode('utf-16le'), -8)
    api.value(dbc, "SELECT PartNumber FROM Resistors WHERE PartValue='47k'", ('R-' + token).encode())
    api.value(dbc, "SELECT PartNumber FROM Capacitors WHERE PartValue='100n'", ('C-' + token).encode())
    api.value(dbc, "SELECT Integer64 FROM Capacitors WHERE PartValue='100n'",
              NUMBER.to_bytes(8, 'little', signed=True), -25)
    api.value(dbc, "SELECT CodeText FROM Capacitors WHERE PartValue='100n'", str(NUMBER).encode())


def odbc(name, token, *, readonly=True):
    api = ODBC()
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        with api.connection(env, name, 'SQLConnectW', None, 0, 0) as (dbc, _):
            controls(api, dbc, token, readonly=readonly)


def ado(folder, name, token, note, *, edit=False, resistor=DESCRIPTION, capacitor=None):
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    args = [str(shell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'RemoteSigned',
            '-File', str(ROOT / 'Test-AltiumAdo.ps1'), '-Dsn', name, '-Session', folder.name,
            '-Token', token, '-Description', resistor]
    if capacitor is not None:
        args.extend(['-CapacitorDescription', capacitor])
    if edit:
        args.append('-Edit')
    with (folder / 'powershell.log').open('xb') as output:
        result = subprocess.run(args, stdout=output, stderr=subprocess.STDOUT, timeout=90)
    note('ADO exit', result.returncode)
    log = folder / 'ado.log'
    return result.returncode == 0 and log.is_file() and 'PASS MSDASQL' in log.read_text(encoding='utf-8-sig')


def check_trace(path, database, note, *, readonly=True):
    if not path.is_file():
        note('Missing trace', path.name)
        return False
    data = path.read_text(encoding='utf-8', errors='replace')
    opened = re.findall(r"^-- sqlite3_open: '(.+)'", data, re.M)
    access = re.findall(r'^-- access app_ro=\d unicode_search=(\d) actual_ro=(\d)', data, re.M)
    sql = '\n'.join(line for line in data.splitlines() if not line.startswith('--'))
    tables = sorted(set(re.findall(r'\bfrom\s+(?:main\s*\.\s*)?(resistors|capacitors)\b',
                                   re.sub(r'["\[\]\x60]', '', sql.lower()))))
    note('Trace', path.name, 'opens', len(opened), 'access', sorted(set(access)), 'tables', tables)
    require(all(Path(p) == database for p in opened), 'Unexpected database in trace')
    if readonly:
        require(all(pair == ('0', '1') for pair in access) and 'actual_ro=0' not in data,
                'Unexpected access mode in trace')
    else:
        # A client can open a separate read-only connection for metadata.
        if ('0', '0') not in access:
            note('No writable connection in', path.name)
            return False
    return bool(opened) and len(access) == len(opened) and tables == ['capacitors', 'resistors']


def answer(prompt, note, pattern):
    note(prompt)
    while True:
        value = input('> ').strip()
        if value.startswith('!'):
            raise RuntimeError('Stopped at ' + prompt)
        if re.fullmatch(pattern, value, re.I):
            note('Answer', value)
            return value.upper()
        note('Проверьте формат ответа. Введите ! для остановки.')


def altium(folder, name, token, note):
    library = folder / 'Demo.DbLib'
    note('READY ALTIUM', name)
    note('Строка подключения для Use Connection String')
    note(f'Provider=MSDASQL;DSN={name};')
    note('Сохраните новый файл по пути', library)
    note('Откройте Altium. Следуйте инструкции ALTIUM.md. При ошибке сохраните снимок и введите !.')
    try:
        first = answer('Resistors → Table Browser. Введите PartNumber строки 47k.', note, r'R-[A-Z0-9]{3,6}')
        require(first == 'R-' + token, 'Unexpected resistor. Check the DSN and selected row.')
        cyrillic = answer('В этой строке Description совпадает с «Резистор Ёж»? Y / N', note, '[YN]')
        note('Сохраните Demo.DbLib, закройте вкладку и откройте этот же файл через File → Open.')
        note('Не создавайте второй файл. Проверьте сохранённое подключение.')
        reopened = answer('После повторного открытия сохранились источник и ключ PartNumber? Y / N', note, '[YN]')
        second = answer('Capacitors → Table Browser. Введите PartNumber строки 100n.', note, r'C-[A-Z0-9]{3,6}')
        require(second == 'C-' + token, 'Unexpected capacitor. Check the saved DbLib and selected row.')
        values = []
        for column in ('Integer64', 'CodeText'):
            value = answer(f'Строка 100n. Введите {column} с экрана. Если не видно, введите ?.',
                           note, r'[0-9.,eE+\-\s]{1,50}|\?')
            values.append(''.join(value.split()))
        note('Displayed digits', values)
        return cyrillic == reopened == 'Y' and values == [str(NUMBER)] * 2
    finally:
        note('Закройте тестовую библиотеку и Altium. Только после этого нажмите Enter для удаления временного DSN.')
        input('Enter > ')


def run(folder, note):
    import winreg

    require(len(sys.argv) == 2, 'Usage: test_altium_dblib.py cis-<revision>')
    dll = verified_live_driver(sys.argv[1])
    note('Package', sys.argv[1], 'DLL SHA256', sha256(dll.read_bytes()).hexdigest())
    token = uuid.uuid4().hex[:6].upper()
    db = folder / 'Parts.db'
    original = fixture(db, token)
    provider, client = folder / 'driver-ado.log', folder / 'driver-altium.log'
    try:
        with user_dsn(winreg, db, dll, 0, 0, 0) as name:
            note('Temporary User DSN', name)
            profile(winreg, name, db, '')
            odbc(name, token)
            note('PASS Windows ODBC read-only, catalog, Unicode, BIGINT and text')
            profile(winreg, name, db, provider)
            try:
                provider_ok = ado(folder, name, token, note)
            except (OSError, subprocess.TimeoutExpired) as exc:
                note('ADO process error', exc)
                provider_ok = False
            provider_trace = check_trace(provider, db, note)
            note('ADO control', provider_ok, 'ADO trace', provider_trace)
            if not (provider_ok and provider_trace):
                note('Проверка ADO неполная. Продолжите независимую проверку Altium.')
            profile(winreg, name, db, client)
            ui_ok = altium(folder, name, token, note)
            note('Altium observations exact', ui_ok)
        note('PASS removed temporary DSN', name)
        ui_trace = check_trace(client, db, note)
        library = folder / 'Demo.DbLib'
        require(library.is_file() and library.stat().st_size > 0, 'Missing saved Demo.DbLib')
        require(ui_ok and ui_trace, 'Check Altium display, saved library and driver trace')
        note('PASS Altium observations and two table reads')
        require(provider_ok and provider_trace, 'Review separate ADO provider diagnostics')
    finally:
        require(sha256(db.read_bytes()).digest() == original, 'Test database bytes changed')
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as con:
            require(con.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check')
        note('PASS database unchanged and integrity OK')


def logged(check, label):
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    (folder / 'screenshots').mkdir(parents=True)
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        def report(*parts):
            print(*parts, file=log)
            print(*parts, flush=True)

        report('Log', folder / 'session.log')
        report('Снимки', folder / 'screenshots')
        try:
            check(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL', label, folder)
            sys.exit(1)
        report('PASS', label)


if __name__ == '__main__':
    logged(run, 'ALTIUM DBLIB and MSDASQL')
