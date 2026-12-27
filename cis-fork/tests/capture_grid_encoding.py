"""Compare Capture rendering with UTF-8 byte patterns on a CP932 station.

Run via transition_windows --capture-grid. Its verified inputs and log
directory are specific to this run. The reference decoders are hypotheses.
"""
from contextlib import closing
import ctypes as C
from hashlib import sha256
from pathlib import Path
import re
import sqlite3

from test_windows_odbc import ODBC, ODBC_INI, P, require, user_dsn

# The fifth row has continuation bytes 80, 8E, 93 and 9C respectively.
WORDS = ('Resistor', 'Резистор', 'Café', '電子', 'À Î Ó Ü', 'Ω', 'コンデンサ', '€')


def database(path):
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE Component(PartNumber TEXT NOT NULL PRIMARY KEY, PartType TEXT, '
                   'SchematicPart TEXT, PCBFootprint TEXT, Value TEXT NOT NULL, Description TEXT, Note TEXT)')
        for i, text in enumerate(WORDS, 1):
            db.execute('INSERT INTO Component VALUES(?,?,?,?,?,?,?)',
                       (f'ML-{i:02}', 'Resistor', 'R', 'RES_0603', '10k', text + ' 10k', 'ML'))


def make_dbc(template, name):
    content, count = re.subn(b'<DSNName>CIS_TEST_[a-f0-9]+</DSNName>',
                             f'<DSNName>{name}</DSNName>'.encode(), template.read_bytes())
    require(count == 1 and content.count('Примечание'.encode()) == 1, 'Unexpected DBC template')
    content = content.replace('Примечание'.encode(), b'Note')
    require(content.isascii(), 'Expected ASCII identifiers')
    return content


def references(folder):
    lines = ['ID\tUTF-8\tCP1252\tCP1251\tCP932']
    for i, word in enumerate(WORDS, 1):
        raw = word.encode()
        lines.append('\t'.join([f'ML-{i:02}', word] + [
            raw.decode(codec, errors='replace') for codec in ('cp1252', 'cp1251', 'cp932')]))
        print(f'ML-{i:02} UTF-8', raw.hex())
    (folder / 'Reference.txt').write_text('\n'.join(lines), encoding='utf-8-sig')
    (folder / 'Terms.txt').write_text(WORDS[0] + '\n' + WORDS[3], encoding='utf-8-sig')


def control(dll, name):
    from test_windows_international import loaded_driver

    api = ODBC()
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC3')
        with api.connection(env, name, 'SQLConnectW', None, 0, 1) as (h, _):
            loaded_driver(dll)
            flag = C.create_string_buffer(8)
            api.ok(api.info['A'](h, 25, flag, 8, None), 2, h, 'ReadOnly')
            require(flag.value == b'Y', 'ReadOnly')
            for i, word in enumerate(WORDS, 1):
                sql = f"SELECT Description FROM Component WHERE PartNumber='ML-{i:02}'"
                for mode in 'AW':
                    for ctype, codec, capacity in ((1, 'utf-8', 255), (-8, 'utf-16le', 256)):
                        with api.handle(3, h) as st:
                            api.exec(st, sql, mode)
                            api.data(st, 1, ctype, (word + ' 10k').encode(codec), True, capacity)
                            require(api.fetch(st) == 100, 'Duplicate part number')
    print('PASS Python control, all A/W queries and UTF-8/UTF-16 bindings')


def review(trace, path):
    data = trace.read_text(encoding='utf-8', errors='replace')
    opened = re.findall(r"^-- sqlite3_open: '(.+)'", data, re.M)
    access = re.findall(r'^-- access app_ro=\d unicode_search=(\d) actual_ro=(\d)', data, re.M)
    require(opened and all(Path(item) == path for item in opened), 'Missing or unexpected connection')
    require(access == [('0', '1')] * len(opened) and 'actual_ro=0' not in data, 'Expected read-only')
    grid = (r'^-- sqlite3_prepare_v2: SELECT "PartNumber".*"Description".*'
            r"""FROM "Component" WHERE "PartType" = 'Resistor'""")
    require(re.search(grid, data, re.M | re.I), 'No Explore query for Resistor')
    queries = [line for line in data.splitlines() if line.startswith('SELECT ') and 'LIKE' in line.upper()]
    for word in (WORDS[0], WORDS[3]):
        print('Search literal', ascii(word), 'in LIKE', any(word in query for query in queries))
    print('PASS read-only Capture grid query. Review the screenshot and searches separately.')


def trial(folder, dll, template):
    import winreg

    kernel = C.windll.kernel32
    print('Python ACP', kernel.GetACP(), 'OEM', kernel.GetOEMCP(), 'LCID', hex(kernel.GetThreadLocale()))
    path = folder / 'Grid.db'
    dbc = folder / 'Grid.DBC'
    trace = folder / 'Grid.log'
    database(path)
    references(folder)
    before = sha256(path.read_bytes()).hexdigest()
    print('Fixture SHA256', before)
    with user_dsn(winreg, path, dll, 0, 0, 1) as name:
        print('Temporary User DSN', name)
        content = make_dbc(template, name)
        dbc.write_bytes(content)
        keypath = ODBC_INI + '\\' + name
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, keypath, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            for field, value in dict(ReadOnly=1, ForceDSNDatabase=1, IgnoreConnectionReadOnly=0,
                                     AdvisoryAccessMode=0, StrictOEMCP=0, CatalogMode='Standard',
                                     UnicodeSearch=0, Tracefile='').items():
                winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(value))
            control(dll, name)
            winreg.SetValueEx(key, 'Tracefile', 0, winreg.REG_SZ, str(trace))
        print('READY. Keep global ODBC tracing OFF. Start Capture and select', dbc)
        print('Explore > Component > Resistor. Save the grid screenshot as', folder / 'Grid.png')
        print('Compare with Reference.txt in Notepad. Optional Description Contains tests using Terms.txt.')
        input('Restore the original DBC and close Capture completely. Press Enter here > ')
    print('Removed', name)
    require(sha256(path.read_bytes()).hexdigest() == before and dbc.read_bytes() == content, 'Fixture changed')
    review(trace, path)
    print('DONE. Keep Windows on Japanese (Japan).')
