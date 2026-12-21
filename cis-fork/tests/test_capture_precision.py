"""Check Capture edits, derived parts and the optional text metadata comparison."""
from contextlib import closing
import ctypes as C
from pathlib import Path
import re
import sqlite3
import sys
import uuid

from test_capture_live import (FIXTURES, WRITE, capture, mapped_dbc, session, snapshot,
                               station_tools, temporary)
from test_cis_bigint import DB_HASH, DBC_HASH, Probe, copy_dbc, fixture_file, wide
from test_windows_odbc import I, L, ODBC, P, S, U, UL, require

NUMBER = 9007199254740993
MAXIMUM = 9223372036854775807
TEXT = dict(WRITE, ReadOnly=1, AdvisoryAccessMode=0, IgnoreConnectionReadOnly=0, BigIntAsText=1)
DESCRIPTION = 'CIS-EDIT-375'


def make_database(source, path, key):
    with path.open('xb') as out:
        out.write(fixture_file(source / 'orcad_cis_types.db', DB_HASH))
    with closing(sqlite3.connect(path)) as db, db:
        count = db.execute('UPDATE EdgeTypes SET PartNumber=?, "Value"=?, Description=?, '
                           'Integer64=?, RealValue=1, DecimalValue=1 WHERE PartNumber=?',
                           (key, '47k', 'BEFORE', NUMBER, 'CIS-N-005')).rowcount
        require(count == 1, 'Expected one fixture row')
    return snapshot(path)


def changed(before, key, description):
    result = dict(before)
    rows = result['EdgeTypes'] = before['EdgeTypes'].copy()
    index, = [i for i, row in enumerate(rows) if row[0] == key]
    rows[index] = rows[index][:5] + (description,) + rows[index][6:]
    return result


def exact(path, key, description, number=NUMBER):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        actual = db.execute('SELECT Description, Integer64, typeof(Integer64) '
                            'FROM EdgeTypes WHERE PartNumber=?', (key,)).fetchall()
        require(actual == [(description, number, 'integer')], f'Unexpected {key} values {actual!r}')


def update(probe, connection, key, commit):
    """Change only Description, verify the affected row and read the 64-bit value before ending."""
    with probe.handle(1) as env:
        probe.ok(probe.fn('SetEnvAttr', P, I, P, I)(env, 200, P(3), 0), 1, env, 'ODBC 3')
        with probe.handle(2, env) as dbc:
            connect = probe.fn('DriverConnectW', P, P, P, S, P, S, P, U)
            probe.ok(connect(dbc, None, wide(connection), -3, None, 0, None, 0), 2, dbc, 'Connect')
            try:
                probe.ok(probe.fn('SetConnectAttrW', P, I, P, I)(dbc, 102, None, 0),
                         2, dbc, 'Disable autocommit')
                end = probe.fn('EndTran', S, P, S)
                try:
                    with probe.handle(3, dbc) as st:
                        sql = 'UPDATE EdgeTypes SET Description=? WHERE PartNumber=? AND Description=?'
                        prepare = probe.fn('PrepareW', P, P, I)
                        probe.ok(prepare(st, wide(sql), -3), 3, st, 'Prepare UPDATE')
                        bind = probe.fn('BindParameter', P, U, S, S, S, UL, S, P, L, P)
                        buffers = [C.create_string_buffer(v.encode('ascii')) for v in
                                   ('ODBC-375', key, 'BEFORE')]
                        lengths = [L(len(b.value)) for b in buffers]
                        for i, buf in enumerate(buffers):
                            probe.ok(bind(st, i + 1, 1, 1, 12, 64, 0, buf, len(buf), C.byref(lengths[i])),
                                     3, st, 'Bind UPDATE')
                        rc = probe.fn('Execute', P)(st)
                        require(rc != 100, 'Expected one update, got SQL_NO_DATA')
                        probe.ok(rc, 3, st, 'Execute UPDATE')
                        count = L()
                        probe.ok(probe.fn('RowCount', P, P)(st, C.byref(count)), 3, st, 'SQLRowCount')
                        require(count.value == 1, f'Expected one update, got {count.value}')
                    with probe.handle(3, dbc) as st:
                        query = "SELECT PartNumber, Integer64 FROM EdgeTypes WHERE Description='ODBC-375'"
                        probe.ok(probe.fn('ExecDirectW', P, P, I)(st, wide(query), -3), 3, st, 'Read back')
                        fetch = probe.fn('Fetch', P)
                        probe.ok(fetch(st), 3, st, 'Fetch changed part')
                        require(probe.text(st, 1) == key.encode() and probe.text(st, 2) == str(NUMBER).encode()
                                and fetch(st) == 100, 'Unexpected row after UPDATE')
                except BaseException:
                    probe.ok(end(2, dbc, 1), 2, dbc, 'Rollback after failure')
                    raise
                probe.ok(end(2, dbc, 0 if commit else 1), 2, dbc, 'End transaction')
            finally:
                probe.ok(probe.fn('Disconnect', P)(dbc), 2, dbc, 'Disconnect')


def controls(probe, connection, path, key, initial, note):
    for commit in (False, True):
        update(probe, connection, key, commit)
        description = 'ODBC-375' if commit else 'BEFORE'
        expected = changed(initial, key, description)
        require(snapshot(path) == expected, 'Unrelated data changed during ODBC control')
        exact(path, key, description)
        note('PASS ODBC UPDATE', 'commit' if commit else 'rollback', 'one row, all other fields exact')
    return expected


def check_profile(name, key, settings, note):
    """Check metadata, access and the marker before the Capture-only trace."""
    manager = C.WinDLL('odbc32.dll')
    api = ODBC(manager)
    probe = Probe(manager, note)
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
        with api.connection(env, name, 'SQLConnectW', None, 1, 1) as (dbc, _):
            probe.catalog(dbc, (12, 20) if settings['BigIntAsText'] else (-5, 19))
            info = C.create_string_buffer(16)
            api.ok(api.info['W'](dbc, 25, info, len(info), None), 2, dbc, 'Read-only status')
            require(info.raw[:2] == (b'Y\0' if settings['ReadOnly'] else b'N\0'), 'DSN access')
            with api.handle(3, dbc) as st:
                api.exec(st, "SELECT PartNumber, Integer64 FROM EdgeTypes WHERE [Value]='47k'")
                api.ok(api.fetch(st), 3, st, 'Marker')
                require(probe.text(st, 1) == key.encode() and probe.text(st, 2) == str(NUMBER).encode()
                        and api.fetch(st) == 100, 'Unexpected marker or integer')
    note('PASS profile and exact text read, BigIntAsText', settings['BigIntAsText'])


def observe(prompt, expected, note):
    note(prompt, 'Введите показанное значение без исправлений, ? если не видно, ! при ошибке.')
    while True:
        value = input('> ').strip()
        if value.startswith('!'):
            raise RuntimeError('Operator stopped the Capture check')
        if value == '?' or re.fullmatch(r'[-+0-9.,eE \u00a0\u202f]{1,50}', value):
            break
        note('Введите число с экрана, ? или !.')
    digits = re.sub(r'\s', '', value)
    matches = digits == str(expected)
    note('Display', repr(value), 'expected', expected, 'exact digits', matches)
    return matches


def browse(key, note):
    note('Place → Database Part → Explore → EdgeTypes → Resistor. Не создавайте деталь.')
    note('Найдите Value = 47k. Введите её PartNumber полностью или ! для остановки.')
    answer = input('> ').strip().upper()
    require(answer == key, 'Wrong part or database. Do not save anything.')
    note('Confirmed marker', key)
    first = observe('Строка 47k, столбец Integer64.', NUMBER, note)
    second = observe('Строка Maximum, столбец Integer64.', MAXIMUM, note)
    return first and second


def choose(note):
    note('Вернитесь к строке 47k. Откройте окно по разделу 3 инструкции. Пока не сохраняйте.')
    note('E = редактирование исходной записи, D = производная копия, N = нет подходящей команды.')
    note('При отсутствии команды сохраните скриншот меню в папке screenshots текущего запуска.')
    while True:
        action = input('E / D / N / ! > ').strip().upper()
        if action == '!':
            raise RuntimeError('Operator stopped the Capture check')
        if action in ('E', 'D', 'N'):
            break
    note('Capture action', action)
    if action == 'N':
        note('Ничего не записывайте. Если окно открыто, нажмите Cancel.')
        return action, True
    precise = observe('В открытом окне прочитайте Integer64 до изменения полей.', NUMBER, note)
    note('Только в тестовой базе измените одно поле Description на', DESCRIPTION)
    note('Остальные поля, включая Integer64, не исправляйте. Сохраните один раз по инструкции.')
    note('После сохранения нажмите Enter. Если запись недоступна, нажмите Cancel и введите N.')
    result = input('Enter / N / ! > ').strip().upper()
    require(result in ('', 'N'), 'Capture write stopped')
    if result == 'N':
        note('Canceled without saving')
        action = 'N'
    return action, precise


def derive_text(note):
    note('Выделите 47k → Edit → Derive New Database Part. Проверьте EdgeTypes и новый номер TMP-…')
    note('Сохраните снимок формы. Не исправляйте Integer64 и не меняйте номер детали.')
    precise = observe('В окне New Database Part прочитайте Integer64 до изменения полей.', NUMBER, note)
    note('Измените только Description в Contents на', DESCRIPTION)
    note('Нажмите Place Part один раз. Если появился символ, поставьте его на тестовый лист и нажмите Esc.')
    note('Успех — Enter. При ошибке запишите код ORCIS цифрами, например 6245. Для остановки введите !.')
    while True:
        reply = input('Enter / ORCIS / ! > ').strip().upper()
        if reply == '!':
            raise RuntimeError('Operator stopped the Capture check')
        if not reply:
            return precise, ''
        match = re.fullmatch(r'(?:ORCIS-)?([0-9]{4,6})', reply)
        if match:
            code = match.group(1)
            note('Capture reported ORCIS-' + code)
            note('Сохраните снимок ошибки. Нажмите OK и Cancel. Не повторяйте запись.')
            note('Сохраните в screenshots фрагмент вкладки Session Log с этой ошибкой и строками ODBC.')
            return precise, code
        note('Введите только цифры кода, Enter без текста при успехе или ! для остановки.')


def verify_action(path, before, key, action, trace, note, *, error=''):
    after = snapshot(path)
    data = trace.read_bytes().decode('utf-8', errors='replace')
    writes = re.findall(r'(?im)^\s*(UPDATE|INSERT\s+INTO|DELETE\s+FROM)\s+"?EdgeTypes\b', data)
    note('Capture EdgeTypes writes', writes)
    exact(path, 'CIS-N-002', 'Maximum', MAXIMUM)
    if action == 'E':
        require(any(w.upper() == 'UPDATE' for w in writes), 'No Capture UPDATE in trace')
        exact(path, key, DESCRIPTION)
        require(after == changed(before, key, DESCRIPTION), 'Unexpected changes outside Description')
        note('PASS Capture UPDATE one existing row, Integer64 and all other data exact')
    elif action == 'D':
        events = re.findall(r'(?m)^(BEGIN|INSERT INTO "(?:TMPPRTS|EDGETYPES)"|COMMIT|ROLLBACK)(?=[\s;])',
                            data.upper())
        note('Derive transaction', events, 'parts', len(after['EdgeTypes']), 'links', len(after['TMPPRTS']))
        if error:
            require(after == before, 'Data changed despite ORCIS-' + error)
            note('PASS unchanged tables after ORCIS-' + error)
            raise AssertionError('Capture failed to derive a part, ORCIS-' + error)
        rows = after['EdgeTypes']
        require(len(rows) == len(before['EdgeTypes']) + 1, 'Expected one derived part')
        derived = rows.pop()
        links = after.pop('TMPPRTS')
        require(re.fullmatch(r'TMP-\d+', derived[0]) and len(links) == 1 and links[0][0] == derived[0],
                'Derived part or TMPPRTS link missing')
        require(not before['TMPPRTS'] and dict(after, TMPPRTS=[]) == before, 'Original rows changed')
        original, = [row for row in rows if row[0] == key]
        note('Derived part', derived)
        exact(path, derived[0], DESCRIPTION)
        require(derived[1:5] == original[1:5] and derived[6:] == original[6:], 'Derived fields changed')
        require(events == ['BEGIN', 'INSERT INTO "TMPPRTS"', 'INSERT INTO "EDGETYPES"', 'COMMIT']
                and len(writes) == 1, 'Expected one committed Capture derivation')
        note('PASS Capture INSERT derived copy exact. Existing-row UI UPDATE untested.')
    else:
        require(action == 'N' and not writes and after == before, 'Unexpected writes while browsing')
        note('No UI write attempted. Existing-row UI UPDATE untested.')


def run(folder, note):
    import winreg

    text_write = sys.argv[2:] == ['--derive-text']
    require(len(sys.argv) == 2 or text_write,
            'Usage: test_capture_precision.py cis-<driver revision> [--derive-text]')
    settings = dict(WRITE, BigIntAsText=1) if text_write else WRITE
    tag = 'DERIVE' if text_write else 'MAIN'
    error = ''
    dll, cli = station_tools(sys.argv[1], note)
    note('Папка для снимков экрана', folder / 'screenshots')
    token = uuid.uuid4().hex[:6].upper()
    key = 'P-' + token
    base = 'Derive' if text_write else 'Edit'
    path, dbc = folder / (base + '.db'), folder / (base + '.DBC')
    try:
        template = mapped_dbc(folder, FIXTURES, cli, note)
        initial = make_database(FIXTURES, path, key)
        with temporary(winreg, path, dll, settings, note) as name:
            copy_dbc(template, name, dbc)
            original = dbc.read_bytes()
            before = controls(Probe(C.WinDLL('odbc32.dll'), note), f'DSN={name};', path, key, initial, note)
            check_profile(name, key, settings, note)
            with capture(winreg, name, path, dbc, tag, note, settings=settings):
                shown = browse(key, note)
                if text_write:
                    action = 'D'
                    dialog, error = derive_text(note)
                else:
                    action, dialog = choose(note)
            require(dbc.read_bytes() == original, f'{dbc.name} changed')
        if text_write:
            note('DERIVE exact digits in list', shown, 'dialog', dialog)
            verify_action(path, before, key, action, folder / 'capture-DERIVE.log', note, error=error)
            require(shown and dialog, 'Derived integer stored exactly, display precision unconfirmed')
            note('PASS Derive with BigIntAsText=1, both list values and prefilled digits exact')
            return
        if not (shown and dialog):
            note('Нужна сверка с BIGINT as text. Дождитесь READY TEXT. Откройте Text.DBC только для просмотра.')
            other, other_dbc = folder / 'Text.db', folder / 'Text.DBC'
            other_key = 'T-' + token
            baseline = make_database(FIXTURES, other, other_key)
            with temporary(winreg, other, dll, TEXT, note) as name:
                copy_dbc(template, name, other_dbc)
                original = other_dbc.read_bytes()
                check_profile(name, other_key, TEXT, note)
                with capture(winreg, name, other, other_dbc, 'TEXT', note, settings=TEXT):
                    alternative = browse(other_key, note)
                    note('Только просмотр. Ничего не создавайте и не меняйте.')
                require(other_dbc.read_bytes() == original and snapshot(other) == baseline,
                        'Read-only copy changed')
                note('BIGINT as text list exact digits', alternative)
        verify_action(path, before, key, action, folder / 'capture-MAIN.log', note)
        note('MAIN exact digits in list', shown, 'dialog', dialog if action != 'N' else 'unavailable')
        if action != 'E' or not (shown and dialog):
            note('REVIEW required. Сохраните журнал и скриншоты. Не повторяйте тест.')
    finally:
        fixture_file(FIXTURES / 'orcad_cis_types.db', DB_HASH)
        fixture_file(FIXTURES / 'CIS_TYPES.DBC', DBC_HASH)
        note('Source fixture hashes unchanged')


if __name__ == '__main__':
    session(run, 'CAPTURE PRECISION', 'COLLECTED Capture precision and cleanup')
