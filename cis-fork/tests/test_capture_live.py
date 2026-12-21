"""Live Capture CIS 25.1 acceptance on two disposable User DSNs."""
from contextlib import closing, contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import traceback

import make_orcad_unicode_fixture as search
from test_cis_bigint import (DB_HASH, DBC_HASH, MAPPED_HASH, Probe, copy_dbc,
                             fixture_file, inspect_copy)
from test_windows_odbc import ODBC, ODBC_INI, P, require, user_dsn
from test_windows_trace import dialog, verified_driver

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT.parents[1] / 'acceptance' / ROOT.name
SEARCH_DBC = '73ac9447c46bf1941cca39184d5e3d4c1a8bca38c453f6f7594d8c8bf273a6e5'
SOURCES = {'CIS_TYPES.DBC': DBC_HASH, 'orcad_cis_types.db': DB_HASH, 'template.DBC': SEARCH_DBC}
WRITE = dict(ReadOnly=0, UnicodeSearch=0, ForceDSNDatabase=1, AdvisoryAccessMode=1,
             IgnoreConnectionReadOnly=1, BigInt=0, BigIntAsText=0, DecimalTypes=0,
             CatalogMode='Standard')
READ = dict(WRITE, ReadOnly=1, UnicodeSearch=1, AdvisoryAccessMode=0, IgnoreConnectionReadOnly=0)


def fixtures(source):
    return {name: fixture_file(source / name, digest) for name, digest in SOURCES.items()}


def mapped_dbc(folder, source, cli, note):
    original = fixture_file(source / 'CIS_TYPES.DBC', DBC_HASH)
    mapped = folder / 'Mapped.DBC'
    result = subprocess.run([str(cli), str(source / 'CIS_TYPES.DBC'), '--field', 'EdgeTypes',
                             'Integer64', '--output', str(mapped)], capture_output=True)
    note('Converter exit', result.returncode, result.stdout, result.stderr)
    result.check_returncode()
    template = original, fixture_file(mapped, MAPPED_HASH)
    note('PASS native DBC mapping of EdgeTypes.Integer64')
    return template


def prepare(folder, source, cli, note):
    files = fixtures(source)
    template = mapped_dbc(folder, source, cli, note)
    for tag in 'AB':
        path = folder / (tag + '.db')
        with path.open('xb') as out:
            out.write(files['orcad_cis_types.db'])
        with closing(sqlite3.connect(path)) as db, db:
            changed = db.execute("UPDATE EdgeTypes SET PartNumber=replace(PartNumber,'CIS-',?)",
                                 (tag + '-',)).rowcount
            require(changed == 5, 'Unexpected EdgeTypes fixture')
    search.create(folder / 'Search.db')
    return template, files['template.DBC']


def snapshot(path):
    """Compare complete table contents, including tables outside the DBC mapping."""
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], f'Integrity {path.name}')
        tables = db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        return {name: db.execute('SELECT * FROM "' + name.replace('"', '""') +
                                 '" ORDER BY rowid').fetchall() for name, in tables}


def verify_write(path, before, note):
    after = snapshot(path)
    links = after.pop('TMPPRTS')
    rows = after['EdgeTypes']
    require(len(rows) == 6, f'Expected five original parts and one new part, got {len(rows)}')
    part = rows.pop()
    note('New EdgeTypes row', part)
    expected = dict(before)
    require(not expected.pop('TMPPRTS') and after == expected, 'Original data changed')
    require(re.fullmatch(r'TMP-\d+', part[0]) and part[1:] ==
            ('Resistor', 'R', 'RES_0603', '33k', 'TEST-375', 123, 2147483648, 1.0, 1, 'Ёж'),
            'Check the new part values')
    require(len(links) == 1 and links[0][0] == part[0], 'Expected a single matching TMPPRTS link')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        storage = db.execute('SELECT typeof(Integer64) FROM EdgeTypes WHERE PartNumber=?',
                             (part[0],)).fetchone()
        require(storage == ('integer',), 'Integer64 storage class')
    note('PASS B integer 2147483648, Cyrillic, TMPPRTS and original rows')


def trace_check(trace, path, tag, note, *, read_only=False):
    """Only Capture uses this trace. Harness probes run with tracing off."""
    data = trace.read_bytes().decode('utf8', errors='replace')
    opens = re.findall(r"^-- sqlite3_open: '(.+)'", data, re.M)
    access = re.findall(r'^-- access app_ro=\d unicode_search=(\d) actual_ro=(\d)', data, re.M)
    unicode_search = '1' if tag == 'U' else '0'
    expected = '1' if read_only or tag == 'U' else '0'
    post = re.findall(r'^-- access post_connect_ro=\d actual_ro=(\d)', data, re.M)
    note('Trace', tag, 'opens', len(opens), 'access', sorted(set(access)), 'post-connect', len(post))
    require(opens and all(Path(p) == path for p in opens), f'Wrong or missing file in {trace.name}')
    require(len(access) == len(opens) and set(access) == {(unicode_search, expected)}
            and all(value == expected for value in post),
            f'Unexpected access mode in {trace.name}')
    if tag == 'U':
        predicates = re.findall(r"""(?im)^SELECT .+ FROM "Component".*?"Description"\s+LIKE\s+'%([^%]+)%'""", data)
        note('Observed Description LIKE', predicates)
        for term, _, _ in search.CASES:
            require(term in predicates, f'Missing Contains query for {term!r}')
    else:
        require(re.search(r'(?im)^SELECT .*"PartNumber".*FROM "EdgeTypes"', data),
                'No part selection in trace')
        if tag == 'B':
            for table in ('TMPPRTS', 'EdgeTypes'):
                require(re.search(rf'(?im)^INSERT INTO "{table}"', data), f'Missing INSERT into {table}')
            require(re.search(r'(?im)^COMMIT\b', data), 'Missing commit')
    note('PASS Capture trace', tag)


def profile(reg, name, path, settings, **changes):
    with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                     reg.KEY_READ | reg.KEY_SET_VALUE | reg.KEY_WOW64_64KEY) as key:
        for field, value in changes.items():
            reg.SetValueEx(key, field, 0, reg.REG_SZ, str(value))
        require(Path(reg.QueryValueEx(key, 'Database')[0]) == path, 'Wrong saved Database file')
        for field, value in dict(settings, NoCreat=1, NoWCHAR=1, OEMCP=1, ForceOEMCP=1).items():
            require(reg.QueryValueEx(key, field)[0] == str(value), f'Wrong saved {field}')


@contextmanager
def temporary(reg, path, dll, settings, note):
    with user_dsn(reg, path, dll, 1, 1, 1) as name:
        note('Temporary User DSN', name, path)
        profile(reg, name, path, settings, **settings)
        yield name
    note('PASS removed temporary User DSN', name)


def command(prompt, note):
    note(prompt)
    reply = input('> ').strip()
    if reply.startswith('!') or (reply.isdecimal() and len(reply) >= 4):
        note('Stopped by operator', reply if reply.isdecimal() else '!')
        raise RuntimeError('Capture test stopped')
    return reply


@contextmanager
def capture(reg, name, path, dbc, tag, note, *, settings=None):
    if settings is None:
        settings = READ if tag == 'U' else WRITE
    trace = path.with_name('capture-' + tag + '.log')
    require(not trace.exists(), 'Trace already exists')
    profile(reg, name, path, settings, Tracefile=trace)
    note('READY', tag, 'DSN', name)
    note('Теперь откройте Capture CIS 25.1, тестовую схему и Options → CIS Configuration.')
    note('Выберите существующий файл', dbc)
    if tag in ('MAIN', 'TEXT'):
        note('При ошибке сделайте скриншот и введите ! вместо ответа. Не вводите код ошибки как значение.')
    elif tag == 'DERIVE':
        note('Код ORCIS вводите только по запросу после Place Part. До этого при ошибке введите !.')
    else:
        note('При ошибке введите номер ORCIS без букв или ! вместо ответа.')
    try:
        yield
        reply = command('Верните прежний DBC, полностью закройте Capture и только затем нажмите Enter.'
                        if tag != 'A' else
                        'Оставьте Switch.DBC выбранным. Полностью закройте Capture и нажмите Enter.', note)
        require(not reply, 'Unexpected reply')
    except (Exception, KeyboardInterrupt):
        note('СТОП. Ничего не записывайте. Если Capture открыт, верните исходный DBC и закройте Capture.')
        input('После закрытия нажмите Enter для удаления временного DSN. ')
        raise
    finally:
        profile(reg, name, path, settings, Tracefile='')
    trace_check(trace, path, tag, note, read_only=bool(settings['ReadOnly']))


def marker(tag, note):
    note('Place → Database Part → Explore → EdgeTypes → Resistor. Пока ничего не записывайте.')
    answer = command('Введите в PowerShell полный PartNumber строки с Value = Zero и нажмите Enter.',
                     note).upper()
    note('Observed', tag, answer)
    require(answer == tag + '-N-003', 'Unexpected database marker')


def switch(reg, folder, dll, template, note):
    a, b, dbc = folder / 'A.db', folder / 'B.db', folder / 'Switch.DBC'
    first, second = snapshot(a), snapshot(b)
    with temporary(reg, a, dll, WRITE, note) as name:
        copy_dbc(template, name, dbc)
        original = dbc.read_bytes()
        probe = Probe(C.WinDLL('odbc32.dll'), note)
        probe.check(f'DSN={name};', inspect_copy(a, note), False)
        with capture(reg, name, a, dbc, 'A', note):
            marker('A', note)
        require(snapshot(a) == first and snapshot(b) == second, 'Database changed in A')
        require(dbc.read_bytes() == original, 'Switch.DBC changed during A')
        note('PASS A unchanged. Не запускайте Capture до READY B.')
        note('На General нажмите Browse, выберите файл ниже и нажмите OK.', b)
        dialog(name, f'Только для {name}\nGeneral → Database file → Browse → B.db → OK.\n{b}',
               True, 'Capture CIS 25.1')
        profile(reg, name, b, WRITE)
        # A stale path and explicit read-only option must resolve to writable B.
        probe.check(f'DSN={name};Database={a};ReadOnly=1;', inspect_copy(b, note), False)
        require(snapshot(a) == first and snapshot(b) == second, 'Changes after rollback')
        note('PASS Browse A to B and stale connection replay, native BIGINT')
        with capture(reg, name, b, dbc, 'B', note):
            marker('B', note)
            note('Подтверждена B-N-003. Создайте одну деталь по разделу 4 инструкции.')
            note('Value = 33k, Description = TEST-375, Integer64 = 2147483648, Текст64 = Ёж.')
            note('Нажмите Place Part один раз. При ошибке введите код вместо пустого Enter.')
        require(dbc.read_bytes() == original, 'Switch.DBC changed during B')
        require(snapshot(a) == first, 'A changed during B')
        verify_write(b, second, note)


def query_controls(api, h):
    flag = C.create_string_buffer(8)
    api.ok(api.info['A'](h, 25, flag, 8, None), 2, h, 'Read-only info')
    require(flag.value == b'Y', 'Search should be read-only')
    for term, _, on in search.CASES:
        sql = ("SELECT coalesce(group_concat(PartNumber, ','), '-') FROM "
               "(SELECT PartNumber FROM Component WHERE Description LIKE "
               f"'%{term}%' ORDER BY PartNumber)")
        api.value(h, sql, (','.join(on) or '-').encode('ascii'))


def answers(note):
    mismatches = []
    note('CIS Explorer → Query. Property = Description, Compare = Contains.')
    for i, (term, _, on) in enumerate(search.CASES, 1):
        while True:
            value = command(f'{i}/6. Очистите фильтр. В поле Value введите «{term}» без кавычек. Примените запрос. '
                            'Введите номера через запятую или 0, если строк нет.', note).upper()
            if value == '0':
                got = []
                break
            numbers = [part.strip() for part in value.split(',')]
            if all(re.fullmatch(r'(?:U7-)?[RC]\d{3}', item) for item in numbers):
                got = sorted(item if item.startswith('U7-') else 'U7-' + item for item in numbers)
                break
            note('Пример формата ответа для двух строк — R004,R005. Для остановки введите !.')
        note('Observed', term, got)
        if tuple(got) != on:
            mismatches.append(term)
            note('Есть расхождение. Продолжайте до конца проверки.')
    return mismatches


def unicode_search(reg, folder, dll, template, note):
    path, dbc = folder / 'Search.db', folder / 'Search.DBC'
    before = snapshot(path)
    api = ODBC()
    with temporary(reg, path, dll, READ, note) as name:
        data, count = re.subn(b'<DSNName>CIS_TEST_[a-f0-9]+</DSNName>',
                              f'<DSNName>{name}</DSNName>'.encode('ascii'), template)
        require(count == 1, 'Expected one search DSN')
        with dbc.open('xb') as out:
            out.write(data)
        with api.handle(1) as env:
            api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC 3')
            with api.connection(env, name, 'SQLConnectW', None, 1, 1) as (h, _):
                query_controls(api, h)
        note('PASS Unicode ODBC controls 6/6, read-only')
        with capture(reg, name, path, dbc, 'U', note):
            mismatches = answers(note)
        require(dbc.read_bytes() == data and snapshot(path) == before, 'Search fixture changed')
        require(not mismatches, f'Unexpected search results for {mismatches}')
        note('PASS Capture Contains 6/6, database unchanged')


def station_tools(package, note):
    dll = verified_driver(package)
    manifest = ROOT.parents[1] / 'packs' / package / 'SHA256SUMS'
    cli = dll.with_name('cis-dbc.exe')
    require(sha256(cli.read_bytes()).hexdigest() + '  cis-dbc.exe' in manifest.read_text().splitlines(),
            'Installed CLI does not match package')
    note('Package', package, 'DLL SHA256', sha256(dll.read_bytes()).hexdigest())
    require(C.WinDLL('kernel32').GetACP() == 1251, 'This test needs the existing ANSI code page 1251')
    return dll, cli


def run(folder, note):
    import winreg

    require(len(sys.argv) == 2, 'Usage: test_capture_live.py cis-<driver revision>')
    dll, cli = station_tools(sys.argv[1], note)
    try:
        template, unicode_template = prepare(folder, FIXTURES, cli, note)
        switch(winreg, folder, dll, template, note)
        unicode_search(winreg, folder, dll, unicode_template, note)
    finally:
        fixtures(FIXTURES)
        note('Source fixture hashes unchanged')


def session(check, label, success):
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    (folder / 'screenshots').mkdir()
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*values):
            print(*values, file=log)
            print(*values, flush=True)

        report('Log', folder / 'session.log')
        try:
            check(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL', label, folder)
            sys.exit(1)
        report(success)


if __name__ == '__main__':
    session(run, 'CAPTURE LIVE', 'PASS CAPTURE LIVE switch, BIGINT, Unicode and cleanup')
