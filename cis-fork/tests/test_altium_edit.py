"""Verify the Altium preset, ADO rollback and live DbLib edits on disposable data."""
from contextlib import closing
from hashlib import sha256
import re
import sqlite3
import subprocess
import uuid

from test_altium_dblib import (ODBC_INI, ROOT, SETTINGS, ado, answer, check_trace,
                               fixture, logged, odbc, require, user_dsn)
from test_windows_trace import dialog, verified_driver

TEMPLATE_HASH = '9cdc1651f8efe331ea8f1fdf7b52f26b67ce4d482928ae21b8659cbefa6dc7e0'
CHANGES = (('Resistors', '47k', 'AD-47k'), ('Capacitors', '100n', 'AD-100n Ёж'))


def library(folder, name, *, quote_tables=True):
    # The sanitized fixture has no library paths and only one connection.
    data = (ROOT.parents[1] / 'acceptance' / ROOT.name / 'Template.DbLib').read_bytes()
    require(sha256(data).hexdigest() == TEMPLATE_HASH, 'Unexpected DbLib template')
    marker = b'CIS_TEST_0000000000000000'
    require(data.count(marker) == 1 and re.fullmatch(r'CIS_TEST_[0-9a-f]{16}', name),
            'Unexpected test DSN')
    if not quote_tables:
        require(data.count(b'QuoteTableNames=1') == 1, 'Missing table quote option')
        data = data.replace(b'QuoteTableNames=1', b'QuoteTableNames=0')
    path = folder / ('Edit.DbLib' if quote_tables else 'Plain.DbLib')
    with path.open('xb') as output:
        output.write(data.replace(marker, name.encode('ascii')))
    return path


def configure(reg, name, db, token, note):
    key = ODBC_INI + '\\' + name
    view = reg.KEY_READ | reg.KEY_WOW64_64KEY
    # Start with conflicting options. Nothing connects until the saved values match.
    with reg.OpenKey(reg.HKEY_CURRENT_USER, key, 0, view | reg.KEY_SET_VALUE) as handle:
        for field, value in dict(ReadOnly=1, NoCreat=0, CatalogMode='Main', UnicodeSearch=0,
                                 ForceDSNDatabase=1, AdvisoryAccessMode=1,
                                 IgnoreConnectionReadOnly=1, BigInt=1, BigIntAsText=1).items():
            reg.SetValueEx(handle, field, 0, reg.REG_SZ, str(value))
    for readonly, step in (
        (True, '1. Compatibility → Altium Designer (DbLib) → No. Повторите → Yes. '
               'General → оба флажка Do not create database и Open read-only включены → OK.'),
        (False, '2. Compatibility → Custom. General → снимите только Open read-only → OK.'),
    ):
        note(step)
        dialog(name, step, True, 'Altium DbLib — ' + name)
        expected = dict(SETTINGS, ReadOnly=int(readonly), Database=db, Timeout=1000,
                        NoTXN=0, StepAPI=0, AttachAs='', LoadExt='')
        with reg.OpenKey(reg.HKEY_CURRENT_USER, key, 0, view) as handle:
            for field, value in expected.items():
                try:
                    actual = reg.QueryValueEx(handle, field)[0]
                except FileNotFoundError:
                    actual = ''
                require(actual == str(value), f'{field} expected {value!s}, got {actual!r}')
        odbc(name, token, readonly=readonly)
        note('PASS saved DSN and ODBC', expected)


def snapshot(db):
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as con:
        require(con.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check')
        data = {'schema': con.execute('SELECT * FROM sqlite_master ORDER BY name').fetchall()}
        for table, _, _ in CHANGES:
            data[table] = con.execute(f'SELECT * FROM [{table}] ORDER BY PartNumber').fetchall()
        data['types'] = con.execute('SELECT typeof(Integer64), typeof(CodeText) '
                                    'FROM Capacitors ORDER BY PartNumber').fetchall()
        return data


def expected_changes(before):
    result = before.copy()
    for table, part, text in CHANGES:
        result[table] = [row[:2] + (text,) + row[3:] if row[1] == part else row
                         for row in before[table]]
        require(result[table] != before[table], 'Missing target ' + table)
    return result


def edit(folder, name, token, note):
    path = library(folder, name)
    note('READY ALTIUM EDIT', name)
    note('Откройте через File → Open только этот файл', path)
    note('Для каждого шага введите Y после изменения, N если нельзя редактировать, E при ошибке.')
    note('При ошибке сохраните снимок. Для остановки введите !.')
    replies = []
    try:
        for table, part, text in CHANGES:
            key = table[0] + '-' + token
            note(table, '→ Table Browser →', key, part, '→ Description →', text)
            replies.append(answer('После ввода перейдите на другую строку. Результат Y / N / E?',
                                  note, '[YNE]'))
        note('Закройте вкладку Edit.DbLib. Откройте тот же файл заново.')
        replies.append(answer('В обеих таблицах сохранились новые Description и в 100n '
                              'оба значения 9007199254740993? Y / N / E', note, '[YNE]'))
        return replies
    finally:
        note('Закройте Edit.DbLib и Altium. Только затем нажмите Enter для проверки базы и удаления DSN.')
        input('Enter > ')


def run(folder, note):
    import winreg

    dll = verified_driver(ROOT.name)
    note('Package', ROOT.name, 'DLL SHA256', sha256(dll.read_bytes()).hexdigest())
    token = uuid.uuid4().hex[:6].upper()
    db = folder / 'Parts.db'
    fixture(db, token)
    before = snapshot(db)
    provider, client = folder / 'driver-ado.log', folder / 'driver-altium.log'
    with user_dsn(winreg, db, dll, 1, 1, 1) as name:
        note('Temporary User DSN', name)
        configure(winreg, name, db, token, note)

        def trace(path):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as handle:
                winreg.SetValueEx(handle, 'Tracefile', 0, winreg.REG_SZ, str(path))

        trace(provider)
        try:
            ado_ok = ado(folder, name, token, note, edit=True)
        except (OSError, subprocess.TimeoutExpired) as exc:
            note('ADO process error', exc)
            ado_ok = False
        provider_trace = check_trace(provider, db, note, readonly=False)
        require(snapshot(db) == before, 'Database changed before Altium. Check ADO rollback.')
        note('ADO transaction', ado_ok, 'ADO trace', provider_trace, 'database unchanged')
        if not (ado_ok and provider_trace):
            note('Проверка ADO неполная. Продолжите независимую проверку Altium.')
        trace(client)
        replies = edit(folder, name, token, note)
    note('PASS removed temporary DSN', name)
    after = snapshot(db)
    expected = expected_changes(before)
    for field in after:
        if after[field] != expected[field]:
            note('Mismatch', field, 'expected', expected[field], 'actual', after[field])
        elif field in ('Resistors', 'Capacitors'):
            note('PASS stored rows', field, after[field])
    if client.is_file():
        sql = client.read_text(encoding='utf-8', errors='replace')
        writes = re.findall(r'^\s*(UPDATE|INSERT|DELETE|REPLACE)\b', sql, re.I | re.M)
        note('Altium traced write statements', writes)
    client_trace = check_trace(client, db, note, readonly=False)
    require(after == expected, 'Review stored rows, SQLite types and schema')
    require(client_trace and replies == ['Y'] * 3, 'Review Altium trace, replies and screenshots')
    note('PASS two edits, reopen, native BIGINT, text, NULLs, controls and integrity')
    require(ado_ok and provider_trace, 'Review separate ADO diagnostics')


if __name__ == '__main__':
    logged(run, 'ALTIUM PRESET AND EDIT')
