"""Compare matched DBC and ODBC types in Capture CIS with the installed alpha.4 kit."""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
import sys
import traceback
from typing import NamedTuple
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
KIT = ROOT.parent / 'cis-0ee7773'
DATA = KIT.parents[1] / 'acceptance' / KIT.name
PIN = '57fd54e9322c26496fc4452eccf6eb138930b384789009d9f88e81124671f923'
FIELDS = ('PartNumber', 'PartType', 'SchematicPart', 'PCBFootprint', 'Value', 'Description', 'Note')
QUERY = ('SELECT ' + ', '.join(f'"{field}"' for field in FIELDS) +
         """ FROM "Component" WHERE "PartType" = 'Resistor' ORDER BY "PartNumber" """).strip()


class Profile(NamedTuple):
    label: str
    declaration: str
    nowchar: int
    sql_type: int
    size: int
    searches: tuple = ()
    transfer: bool = False


# Each term is pasted separately into Description / Contains.
SEARCHES = (
    ('Resistor', ('ML-01',)),
    ('電子', ('ML-04',)),
    ('コンデンサ', ('ML-07',)),
    ('電', ('ML-03', 'ML-04')),
    ('デン', ('ML-07',)),
    ('電源', ()),
    ('Резистор', ('ML-02',)),
)
FOLLOW_UP = (
    ('デン', ('ML-07',)),
    ('電源', ()),
    ('зис', ('ML-02',)),
)

PROFILES = {
    'A': Profile('WLong', 'TEXT', 0, -10, 65536),
    'B': Profile('W64', 'VARCHAR(64)', 0, -9, 64),
    'C': Profile('Char64', 'VARCHAR(64)', 1, 12, 64),
    'D': Profile('Japan64', 'VARCHAR(64)', 1, 12, 64),
    'E': Profile('Search64', 'VARCHAR(64)', 1, 12, 64, SEARCHES, transfer=True),
    'F': Profile('Follow64', 'VARCHAR(64)', 1, 12, 64, FOLLOW_UP, transfer=True),
    'CN936': Profile('China64', 'VARCHAR(64)', 1, 12, 64, (
        ('电池', ('ML-03',)), ('电子', ('ML-04',)), ('电容器', ('ML-07',)),
        ('电', ('ML-03', 'ML-04', 'ML-06', 'ML-07')), ('电源', ()),
        ('Резистор', ('ML-02',)),
    ), transfer=True),
    'CP950': Profile('Taiwan64', 'VARCHAR(64)', 1, 12, 64, (
        ('電池', ('ML-03',)), ('電子', ('ML-04',)), ('電容器', ('ML-07',)),
        ('電', ('ML-03', 'ML-04', 'ML-06', 'ML-07')), ('電源', ()),
        ('功率', ('ML-02',)), ('繁體', ('ML-05',)), ('連接器', ('ML-08',)),
    ), transfer=True),
    'CP949': Profile('Korea64', 'VARCHAR(64)', 1, 12, 64, (
        ('전지', ('ML-03',)), ('전자', ('ML-04',)), ('콘덴서', ('ML-07',)),
        ('전', ('ML-03', 'ML-04', 'ML-06')), ('전원', ()),
        ('힣', ('ML-02',)), ('R', ('ML-01',)), ('커넥터', ('ML-08',)),
    ), transfer=True),
    'CP1252': Profile('West64', 'VARCHAR(64)', 1, 12, 64, (
        ('Straße', ('ML-02',)), ('é', ('ML-03', 'ML-04')), ('€', ('ML-04',)),
        ('ñ', ('ML-05',)), ('Ø', ('ML-06',)), ('œ', ('ML-07',)),
        ('Å', ('ML-08',)), ('Strasse', ()),
    ), transfer=True),
    'CP1250': Profile('Central64', 'VARCHAR(64)', 1, 12, 64, (
        ('Łódź', ('ML-02',)), ('ř', ('ML-03',)), ('ę', ('ML-04',)),
        ('ő', ('ML-05',)), ('ľ', ('ML-06',)), ('č', ('ML-03', 'ML-07')),
        ('Đ', ('ML-08',)), ('Lodz', ()),
    ), transfer=True),
    'CP1253': Profile('Greek64', 'VARCHAR(64)', 1, 12, 64, (
        ('Αντίσταση', ('ML-02',)), ('Πυκνωτής', ('ML-03',)),
        ('ά', ('ML-04', 'ML-05')), ('€', ('ML-04',)), ('σ', ('ML-02', 'ML-04', 'ML-05')),
        ('ς', ('ML-03', 'ML-07')), ('Ω', ('ML-08',)), ('Ταση', ()),
    ), transfer=True),
    'CP1254': Profile('Turkish64', 'VARCHAR(64)', 1, 12, 64, (
        ('I', ('ML-01', 'ML-02', 'ML-03')), ('i', ('ML-01', 'ML-02', 'ML-03')),
        ('İ', ('ML-04',)), ('ı', ('ML-02', 'ML-05', 'ML-08')), ('ğ', ('ML-06',)),
        ('ş', ('ML-02', 'ML-07', 'ML-08')), ('Ç', ('ML-08',)), ('Iletken', ()),
    ), transfer=True),
    'CP1257': Profile('Baltic64', 'VARCHAR(64)', 1, 12, 64, (
        ('Varža', ('ML-02',)), ('ė', ('ML-03', 'ML-04')), ('€', ('ML-04',)),
        ('ā', ('ML-05', 'ML-06')), ('ņ', ('ML-06',)), ('õ', ('ML-07',)),
        ('ü', ('ML-08',)), ('Varza', ()),
    ), transfer=True),
    'CP1251': Profile('Cyrillic64', 'VARCHAR(64)', 1, 12, 64, (
        ('ё', ('ML-02', 'ML-03')), ('Разъем', ()), ('ї', ('ML-04',)),
        ('ґ', ('ML-05',)), ('ў', ('ML-06',)), ('љ', ('ML-07',)),
        ('ъ', ('ML-02', 'ML-08')), ('№', ('ML-04',)),
    ), transfer=True),
    'CP1255': Profile('Hebrew64', 'VARCHAR(64)', 1, 12, 64, (
        ('נגד', ('ML-02', 'ML-04')), ('קבל', ('ML-03',)), ('R12', ('ML-04',)),
        ('₪', ('ML-04',)), ('ם', ('ML-05',)), ('מ', ('ML-06', 'ML-07')),
        ('חיבור', ('ML-08',)), ('זרמ', ()),
    ), transfer=True),
    'CP1256': Profile('Arabic64', 'VARCHAR(64)', 1, 12, 64, (
        ('مقاومة', ('ML-02',)), ('مكثف', ('ML-03',)), ('R12', ('ML-04',)),
        ('جهد', ('ML-04',)), ('ة', ('ML-02',)), ('ه', ('ML-04',)),
        ('ص', ('ML-06', 'ML-07')), ('مقاومه', ()),
    ), transfer=True),
    'CP874': Profile('Thai64', 'VARCHAR(64)', 1, 12, 64, (
        ('ตัว', ('ML-02', 'ML-03')), ('ต้าน', ('ML-02',)), ('เก็บ', ('ML-03',)),
        ('แรงดัน', ('ML-04',)), ('R12', ('ML-04',)), ('สวิตช์', ('ML-07',)),
        ('฿', ('ML-08',)), ('ตาน', ()),
    ), transfer=True),
    'CP1258': Profile('Vietnam64', 'VARCHAR(64)', 1, 12, 64, (
        ('ê\u0323', ('ML-02', 'ML-03')), ('ơ\u0309', ('ML-02',)),
        ('Nguô\u0300n', ('ML-04',)), ('R12', ('ML-04',)),
        ('Đươ\u0300ng', ('ML-06',)), ('tă\u0301c', ('ML-07',)),
        ('₫', ('ML-08',)), ('Nguôn', ()),
    ), transfer=True),
    'Placement': Profile('Transfer64', 'VARCHAR(64)', 1, 12, 64, transfer=True),
}


CATALOG_ACP = {'CN936': 936, 'CP950': 950, 'CP949': 949, 'CP1252': 1252, 'CP1250': 1250, 'CP1253': 1253, 'CP1254': 1254, 'CP1257': 1257, 'CP1251': 1251, 'CP1255': 1255, 'CP1256': 1256, 'CP874': 874, 'CP1258': 1258}


def vietnam_terms(folder):
    """Write complete and base-only controls for copying via Select All."""
    for index, (word, _) in enumerate(PROFILES['CP1258'].searches[:2], 1):
        for kind, term in (('full', word), ('base', word[0])):
            (folder / f'Q{index}-{kind}.txt').write_bytes(term.encode('utf-8-sig'))


def catalog_markers(folder, codec):
    if codec == 'cp1258':
        # Keep CP1258 base vowels and separate tone marks stable in source control.
        words = ('Resistor', 'Điê\u0323n trơ\u0309', 'Tu\u0323 điê\u0323n', 'Nguô\u0300n R12 25 V',
                 'Cuô\u0323n ca\u0309m', 'Đươ\u0300ng dây', 'Công tă\u0301c', 'Giá 25 ₫')
        require(words[1].encode(codec).hex() == 'd069eaf26e207472f5d2', 'Unexpected CP1258 marker')
    elif codec == 'cp874':
        words = ('Resistor', 'ตัวต้านทาน', 'ตัวเก็บประจุ', 'แรงดัน R12 25 V',
                 'กระแส', 'สายไฟ', 'สวิตช์', 'ราคา 25 ฿')
    elif codec == 'cp1256':
        words = ('Resistor', 'مقاومة', 'مكثف', 'جهد R12 25 V', 'تيار', 'موصل', 'صمام', 'مفتاح')
    elif codec == 'cp1255':
        words = ('Resistor', 'נגד', 'קבל', 'נגד R12 25 ₪', 'זרם', 'מתח', 'מפסק', 'חיבור')
    elif codec == 'cp1251':
        words = ('Resistor', 'Разъём', 'Плёнка', 'Пристрій №1 для лінії', 'Підґрунтя', 'Супраціў', 'Управљање', 'Съпротивление')
    elif codec == 'cp1257':
        words = ('Resistor', 'Varža', 'Srovė', 'Įtampa ir srovė €', 'Strāva', 'Maiņstrāva', 'Võimsus', 'Lüliti')
    elif codec == 'cp1254':
        words = ('Resistor', 'Işık', 'Direnç', 'İletken €', 'Akım', 'Bağ', 'Kuş', 'Çıkış')
    elif codec == 'cp1253':
        words = ('Resistor', 'Αντίσταση', 'Πυκνωτής', 'Τάση €', 'Ασφάλεια', 'Ρεύμα', 'Διακόπτης', 'Ωμ')
    elif codec == 'cp1250':
        words = ('Resistor', 'Łódź', 'Spínač přepětí', 'Napięcie €', 'Erősítő', 'Kľuka', 'Vodič', 'Đakovo')
    elif codec == 'cp1252':
        words = ('Resistor', 'Straße', 'Café', 'Précision €', 'Señal', 'Øresund', 'Cœur', 'Ångström')
    elif codec == 'cp949':
        # The last Hangul syllable ends in 0x52. An ASCII R query must not match it.
        words = ('Resistor', '한글힣', '전지', '전자', '테스트', '전압', '콘덴서', '커넥터')
        require(words[1].encode(codec) == bytes.fromhex('c7d1b1dbc652'), 'Unexpected CP949 marker')
    elif codec == 'cp950':
        # Big5 encodes 功 as A5 5C. The second byte belongs to the character.
        words = ('Resistor', '功率', '電池', '電子', '繁體測試', '電阻', '電容器', '連接器')
        require(words[1].encode(codec) == bytes.fromhex('a55cb276'), 'Unexpected Big5 marker')
    elif codec == 'cp936':
        words = ('Resistor', 'Резистор', '电池', '电子', '测试', '电阻', '电容器', '连接器')
    else:
        raise ValueError(f'No catalog markers for {codec}')
    lines = [f'ID\tStored text\t{codec.upper()} bytes']
    for i, word in enumerate(words, 1):
        raw = word.encode(codec)
        require(raw.decode(codec) == word, f'Lossy {codec} test input')
        lines.append(f'ML-{i:02}\t{word}\t{raw.hex()}')
    (folder / 'Reference.txt').write_text('\n'.join(lines), encoding='utf-8-sig')
    return words


def japanese_markers(folder):
    # Synthetic probe only. Make the same bytes with CP932 or CP1251 output.
    raw = '電池'.encode('cp932')
    marker = raw.decode('cp1251')
    require(raw.hex() == '93649272' and marker.encode('cp1252') == raw, 'Unexpected marker')
    words = ('Resistor', 'Резистор', '電池', '電子', marker, '日本', 'コンデンサ', 'カナ')
    lines = ['ID\tStored text\tCP932 bytes\tCP1251 bytes (with substitution)']
    for index, word in enumerate(words, 1):
        jp = word.encode('cp932')
        require(jp.decode('cp932') == word, 'Lossy CP932 test input')
        ru = word.encode('cp1251', errors='replace')
        lines.append(f'ML-{index:02}\t{word}\t{jp.hex()}\t{ru.hex()}')
        print(f'ML-{index:02} reference CP932 {jp.hex()} CP1251 {ru.hex()}')
    (folder / 'Reference.txt').write_text('\n'.join(lines), encoding='utf-8-sig')
    return words


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs():
    """Check the previous kit before importing any of its client code."""
    manifest = (KIT / 'TEST-SHA256SUMS').read_bytes()
    require(sha256(manifest).hexdigest() == PIN, 'Unexpected alpha.4 test manifest')
    files = {}
    for line in manifest.decode('ascii').splitlines():
        expected, name = line.split('  ', 1)
        require(digest(KIT / name) == expected, f'Changed alpha.4 file {name}')
        files[name] = expected
    require({p.name for p in KIT.glob('*.py')} == {n for n in files if n.endswith('.py')},
            'Unexpected Python inventory in the original kit')
    sys.path.insert(0, str(KIT))
    from transition_windows import verify
    from test_windows_trace import verified_live_driver
    fixtures = verify(DATA, 'FIXTURE-SHA256SUMS', files['FIXTURE-SHA256SUMS'])
    require('template.DBC' in fixtures, 'Missing synthetic DBC template')
    return verified_live_driver(KIT.name), DATA / 'template.DBC'


def fixture(path, words, profile, symbol='R'):
    rows = [(f'ML-{i:02}', 'Resistor', symbol, 'RES_0603', '10k', word + ' 10k', 'ML')
            for i, word in enumerate(words, 1)]
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db, db:
        kind = profile.declaration
        db.execute(f'CREATE TABLE Component(PartNumber {kind} NOT NULL PRIMARY KEY, PartType {kind}, '
                   f'SchematicPart {kind}, PCBFootprint {kind}, Value {kind} NOT NULL, '
                   f'Description {kind}, Note {kind})')
        db.executemany('INSERT INTO Component VALUES(?,?,?,?,?,?,?)', rows)
        require(db.execute(QUERY).fetchall() == rows, 'Wrong fixture rows')
        for i in (0, 3, 6):
            found = db.execute('SELECT PartNumber FROM Component WHERE Description LIKE ?',
                               ('%' + words[i] + '%',)).fetchall()
            require(found == [(rows[i][0],)], f'Unexpected SQLite matches {found}')
    return rows


def mapping(content, dsn, profile):
    root = ET.fromstring(content)
    require(root.findtext('DSNName') == dsn and root.findtext('DbTableCfg/TableName') == 'Component',
            'Wrong DBC source')
    fields = [(f.findtext('DBFieldName'), int(f.findtext('DBFieldType')), int(f.findtext('DBFieldLength')))
              for f in root.findall('DbTableCfg/DbFieldDef')]
    require(fields == [(name, profile.sql_type, profile.size) for name in FIELDS],
            f'Unexpected DBC fields {fields}')
    return fields


def write_dbc(path, template, dsn, profile):
    from capture_grid_encoding import make_dbc
    content = make_dbc(template, dsn)
    for field, value in [('DBFieldType', profile.sql_type), ('DBFieldLength', profile.size)]:
        content, count = re.subn(fr'<{field}>-?\d+</{field}>'.encode(),
                                 f'<{field}>{value}</{field}>'.encode(), content)
        require(count == len(FIELDS), f'Wrong count of {field}')
    if profile.transfer:
        # Preserve the template byte for byte except for the Description transfer flag.
        blocks = re.findall(rb'<DbFieldDef\b.*?</DbFieldDef>', content, re.S)
        descriptions = [b for b in blocks if b'<DBFieldName>Description</DBFieldName>' in b]
        require(len(descriptions) == 1, 'Expected one Description field')
        block = descriptions[0]
        require(block.count(b'<Ignore>1</Ignore>') == 1 and b'<FieldName>Description</FieldName>' in block,
                'Unexpected Description transfer settings')
        content = content.replace(block, block.replace(b'<Ignore>1</Ignore>', b'<Ignore>0</Ignore>'))
        print('Description Ignore=0. Verify Transfer to Design in Capture.')
    with path.open('xb') as stream:
        stream.write(content)
    return mapping(path.read_bytes(), dsn, profile)


def catalog(api, h):
    from test_windows_odbc import L
    with api.handle(3, h) as st:
        def text(column):
            buf, used = C.create_string_buffer(128), L()
            api.ok(api.get(st, column, 1, buf, len(buf), C.byref(used)), 3, st, 'SQLGetData')
            require(0 <= used.value < len(buf), 'Missing catalog value')
            return buf.raw[:used.value].decode('ascii')

        table = C.create_unicode_buffer('Component')
        api.ok(api.columns['W'](st, None, 0, None, 0, table, -3, None, 0), 3, st, 'SQLColumnsW')
        fields = []
        for _ in FIELDS:
            api.ok(api.fetch(st), 3, st, 'Catalog fetch')
            fields.append((text(4), int(text(5)), int(text(7))))
        require(api.fetch(st) == 100, 'Extra catalog field')
        return fields


def grid_control(api, h, fields, rows, ctype, codec, capacity):
    from test_windows_odbc import L, S, UL
    with api.handle(3, h) as st:
        api.exec(st, QUERY, 'W')
        buffers = []
        for col, expected in enumerate(fields, 1):
            label = C.create_unicode_buffer(128)
            n, code, size, scale, nullable = S(), S(), UL(), S(), S()
            rc = api.describe['W'](st, col, label, len(label), C.byref(n), C.byref(code),
                                   C.byref(size), C.byref(scale), C.byref(nullable))
            api.ok(rc, 3, st, 'SQLDescribeColW')
            actual = (label.value, code.value, size.value)
            require(actual == expected, f'Column {col} {actual} differs from DBC {expected}')
            buf, used = C.create_string_buffer(capacity), L()
            buffers.append((buf, used))
            api.ok(api.bind(st, col, ctype, buf, capacity, C.byref(used)), 3, st, 'SQLBindCol')
        for row in rows:
            api.ok(api.fetch(st), 3, st, 'Grid fetch')
            for field, value, (buf, used) in zip(FIELDS, row, buffers):
                raw = value.encode(codec)
                end = b'\0' if ctype == 1 else b'\0\0'
                require(used.value == len(raw) and buf.raw[:len(raw) + len(end)] == raw + end,
                        f'Unexpected {codec} data at {row[0]} {field}, length {used.value}')
        require(api.fetch(st) == 100, 'Extra grid row')
        print('PASS SQLDescribeColW and bound data', codec, len(rows), 'rows x', len(fields), 'fields')


def search_control(api, h, searches, codec, labels=()):
    # Use only fixed synthetic terms. The Capture trace is still disabled here.
    for i, (word, expected) in enumerate(searches, 1):
        label = labels[i - 1] if labels else f'Q{i}'
        sql = ("SELECT PartNumber FROM Component WHERE Description LIKE '%" +
               word.replace("'", "''") + "%' ORDER BY PartNumber")
        with api.handle(3, h) as st:
            api.exec(st, sql, 'W')
            for part in expected:
                api.data(st, 1, 1, part.encode('ascii'))
            require(api.fetch(st) == 100, f'Unexpected extra row for {label}')
        print(f'PASS SQLExecDirectW {label}', word.encode(codec).hex(), expected)


def control(dll, dsn, fields, rows, codec, searches=(), labels=()):
    from test_windows_international import loaded_driver
    from test_windows_odbc import ODBC, P
    api = ODBC()
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC3')
        with api.handle(2, env) as h:
            rc = api.connect['W'](h, C.create_unicode_buffer(dsn), -3, None, 0, None, 0)
            api.ok(rc, 2, h, 'SQLConnectW')
            try:
                loaded_driver(dll)
                flag = C.create_unicode_buffer(8)
                api.ok(api.info['W'](h, 25, flag, C.sizeof(flag), None), 2, h, 'SQL_DATA_SOURCE_READ_ONLY')
                require(flag.value == 'Y', 'Expected a read-only DSN')
                actual = catalog(api, h)
                print('SQLColumnsW', actual)
                require(actual == fields, f'Catalog differs from DBC {fields}')
                grid_control(api, h, fields, rows, 1, codec, 255)
                grid_control(api, h, fields, rows, -8, 'utf-16le', 256)
                if searches:
                    search_control(api, h, searches, codec, labels)
            finally:
                api.ok(api.disconnect(h), 2, h, 'SQLDisconnect')


def trace_report(path, db, baseline=(), searches=(), selected=None):
    """A rejected DBC can produce no SQL. Do not mistake this for a passing grid."""
    if not path.is_file():
        return 'NO TRACE. Check the screenshot for a DBC rejection or a connection error.'
    data = path.read_text(encoding='utf-8', errors='replace')
    opened = re.findall(r"^-- sqlite3_open: '(.+)'", data, re.M)
    access = re.findall(r'^-- access app_ro=\d unicode_search=(\d) actual_ro=(\d)', data, re.M)
    require(all(Path(p) == db for p in opened), 'Unexpected database in the trace')
    require('actual_ro=0' not in data and access == [('0', '1')] * len(opened), 'Read-only check failed')
    if not opened:
        return 'NO DATABASE OPEN. Review the connection or DBC error.'
    selects = [s for s in data.splitlines() if re.match(r'^\s*SELECT\b', s, re.I)]
    filters = [s for s in selects if re.search(r'\bLIKE\b', s, re.I)]
    print('Read-only opens', len(opened), 'LIKE statements', len(filters))
    field = '' if baseline else r'\bDescription"?\s+'
    pattern = field + r"\bLIKE\s+'((?:[^']|'')*)'"
    literals = [s.replace("''", "'") for query in filters for s in re.findall(pattern, query, re.I)]
    if selected:
        for label, (word, _) in selected.items():
            count = literals.count('%' + word + '%')
            print(label, 'exact trace matches', count)
            require(count, f'Missing exact {label} input in Capture trace')
    elif searches:
        # A logged literal does not establish which rows were displayed.
        for i, (word, _) in enumerate(searches, 1):
            print(f'Q{i} {word} exact Description LIKE pattern count', literals.count('%' + word + '%'))
        if searches == PROFILES['CP1258'].searches:
            import unicodedata
            for i, (word, _) in enumerate(searches, 1):
                if i <= 2:
                    print(f'Q{i} base only count', literals.count('%' + word[0] + '%'))
                nfc = unicodedata.normalize('NFC', word)
                if nfc != word:
                    print(f'Q{i} composed NFC pattern count', literals.count('%' + nfc + '%'))
        print('Check the screenshots for input, results and schematic transfer.')
    elif baseline and filters:
        for i in (0, 3, 6):
            print(f'ML-{i+1:02} exact text in quoted LIKE pattern', any(baseline[i] in s for s in literals))
    elif filters:
        print('Description LIKE literals', literals)
    if not any(re.search(r'FROM\s+"?Component"?\s+WHERE\s+"?PartType"?\s*=\s*\'Resistor\'', s, re.I)
               and 'Description' in s for s in selects):
        return 'NO EXPLORE QUERY. Review the screenshot and trace.'
    return 'Read-only Explore query recorded. Review the screenshot separately.'


def removed(winreg, name, section):
    view = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, section + '\\' + name, 0, view):
            raise RuntimeError('Temporary profile still exists')
    except FileNotFoundError:
        pass
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, section + r'\ODBC Data Sources', 0, view) as key:
        try:
            winreg.QueryValueEx(key, name)
            raise RuntimeError('Temporary DSN listing still exists')
        except FileNotFoundError:
            pass
    print('Removed', name)


def trial(folder, tag, dll, template, check_only, strict=False):
    import winreg
    from capture_grid_encoding import WORDS as baseline, references
    from test_windows_odbc import ODBC_INI, user_dsn

    profile = PROFILES[tag]
    folder = folder / (tag + '-' + profile.label)
    folder.mkdir()
    db, dbc, trace = [folder / (profile.label + ext) for ext in ('.db', '.DBC', '.log')]
    print('\nCASE', tag, profile, folder)
    searches = profile.searches
    legacy = int(tag in ('D', 'E', 'F', 'Placement') or tag in CATALOG_ACP)
    if tag in CATALOG_ACP:
        codec = f'cp{CATALOG_ACP[tag]}'
        words = catalog_markers(folder, codec)
        if tag == 'CP1258':
            vietnam_terms(folder)
    else:
        words = japanese_markers(folder) if legacy else baseline
        codec = 'cp932' if legacy else 'utf-8'
    rows = fixture(db, words, profile)
    before = digest(db)
    print('Database SHA256', before)
    if searches:
        (folder / 'Terms.txt').write_text('\n'.join(word for word, _ in searches), encoding='utf-8-sig')
    if tag == 'Placement' or tag in CATALOG_ACP:
        expected = [f'{rows[i][0]}\t{rows[i][5]}' for i in (3, 1)]
        (folder / 'Expected.txt').write_text('\n'.join(expected), encoding='utf-8-sig')
    elif not legacy:
        references(folder)
        (folder / 'Terms.txt').write_text('\n'.join(words[i] for i in (0, 3, 6)), encoding='utf-8-sig')
    with user_dsn(winreg, db, dll, legacy, legacy, profile.nowchar) as name:
        print('Temporary User DSN', name, flush=True)
        fields = write_dbc(dbc, template, name, profile)
        original = digest(dbc)
        print('DBC SHA256', original, 'mapping', fields)
        section = ODBC_INI + '\\' + name
        flags = winreg.KEY_SET_VALUE | winreg.KEY_READ | winreg.KEY_WOW64_64KEY
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, section, 0, flags) as key:
            for field, value in dict(ReadOnly=1, ForceDSNDatabase=1, IgnoreConnectionReadOnly=0,
                                     AdvisoryAccessMode=0, StrictOEMCP=int(strict), CatalogMode='Standard',
                                     UnicodeSearch=0, Tracefile='').items():
                winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(value))
        print('OEMCP and ForceOEMCP', legacy, 'NoWCHAR', profile.nowchar, 'StrictOEMCP', int(strict))
        control(dll, name, fields, rows, codec, searches)
        print('PASS control', tag, 'DBC, SQLColumnsW, SQLDescribeColW, CHAR and WCHAR')
        if not check_only:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, section, 0, flags) as key:
                winreg.SetValueEx(key, 'Tracefile', 0, winreg.REG_SZ, str(trace))
            print('READY', tag, name)
            print('Select this file in CIS Configuration', dbc)
            print('Explore > Component > Resistor. Save screenshots in\n', folder)
            if strict:
                print('Grid only. Save Grid.png and any new Session Log error. No placement or searches.')
            elif tag == 'Placement':
                print('No queries. Check Description > Transfer to Design. Use a disposable project only.')
                print('Place ML-04 and ML-02. Compare Description with Expected.txt in Property Editor.')
                print('Save Placed.png. Save and reopen the test project. Save Reopened.png or Error.png.')
            else:
                print('Save Grid.png or Error.png.')
            if searches and not strict:
                if tag == 'CP1258':
                    print('For Q1 and Q2 select all text in Q1-full.txt and Q2-full.txt separately.')
                print('Query > Description > Contains. Paste one line of Terms.txt, without wildcards.')
                print('Clear the previous filter each time. Include the input and result in each screenshot.')
                for i, (word, expected) in enumerate(searches, 1):
                    result = ', '.join(expected) if expected else 'no rows'
                    print(f'Q{i}.png  Paste [{word}] without brackets  Expected {result}')
                if tag in CATALOG_ACP and tag not in ('CN936', 'CP950', 'CP949'):
                    print('Clear filters. Z for ML-04, P and Link Database Part for ML-02.')
                    print('Compare Expected.txt before and after reopening. Avoid Note.')
                elif tag == 'CP949':
                    print('Clear the filter. Try Z for ML-04 and P then Link Database Part for ML-02.')
                    print('If Z fails, capture Session Log and use two links. See README.en.txt.')
                    print('Save the new project and check Expected.txt again after reopening.')
                elif tag == 'CP950':
                    print('Clear the filter. Use P and Link Database Part with ML-04 and ML-02.')
                    print('Compare Expected.txt before and after reopening. See README.en.txt.')
                elif tag == 'CN936':
                    print('Clear the filter. Place ML-04 and ML-02. Check Expected.txt before and after reopening.')
                else:
                    print('Check ML-04 Description on a disposable schematic only. See README.en.txt.')
            elif tag == 'D':
                print('Widen Description. Include ML-03, ML-04, ML-05 and ML-07 in Grid.png.')
                print('If cell copy is supported, paste ML-03 to ML-05 into Notepad and save Copy.txt as UTF-8.')
            elif not legacy:
                print('Description Contains using Terms.txt. Expected ML-01, ML-04, ML-07.')
            print('Restore the original DBC and close Capture completely before continuing.')
            note = input('Optional result (OK, blank, garbled, rejected, skipped). Press Enter to continue > ')
            print('Operator observation', ascii(note))
    removed(winreg, name, ODBC_INI)
    require(db.is_file() and digest(db) == before, 'Database changed')
    if not dbc.is_file() or digest(dbc) != original:
        return 'DBC CHANGED. Keep this folder and repeat the case without saving the DBC.'
    if check_only:
        return 'Control only. No Capture test.'
    print('Screenshots', sorted(p.name for p in folder.glob('*.png')))
    return trace_report(trace, db, baseline=() if legacy else baseline, searches=searches)


def run(folder):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', choices=PROFILES,
                        help='D for display, E or F for searches, Placement for JP properties, '
                             'CN936 for Simplified Chinese, CP950 for Traditional Chinese, CP949 for Korean, CP1252 for Western Europe, '
                             'CP1250 for Central Europe, CP1253 for Greek, CP1254 for Turkish, '
                             'CP1257 for Baltic languages, CP1251 for Cyrillic, CP1255 for Hebrew, '
                             'CP1256 for Arabic, CP874 for Thai, CP1258 for Vietnamese')
    parser.add_argument('--check', action='store_true', help='Check selected profiles without opening Capture')
    parser.add_argument('--strict-kr', action='store_true',
                        help='Enable StrictOEMCP only on the temporary CP949 test DSN')
    args = parser.parse_args()
    require(not args.strict_kr or args.only == 'CP949', 'Use --strict-kr with --only CP949')
    require(sys.platform == 'win32' and C.sizeof(C.c_void_p) == 8 and sys.flags.isolated,
            'Use Windows x64 Python with -I')
    kernel = C.windll.kernel32
    print('Python ACP', kernel.GetACP(), 'OEM', kernel.GetOEMCP(), 'LCID', hex(kernel.GetThreadLocale()),
          'Windows UI', hex(kernel.GetUserDefaultUILanguage()))
    if args.only in CATALOG_ACP:
        print('User default LCID', hex(kernel.GetUserDefaultLCID()),
              'System default LCID', hex(kernel.GetSystemDefaultLCID()))
        print('These values describe the test process. Capture may use another thread locale.')
    acp = CATALOG_ACP.get(args.only, 932)
    require(kernel.GetACP() == acp, f'Expected ACP {acp}. Stop and keep the log.')
    dll, template = inputs()
    print('Leave Windows settings unchanged. Use the test project only. Global ODBC tracing must be OFF.')
    reports = {}
    for tag in [args.only] if args.only else ('A', 'B', 'C'):
        reports[tag] = trial(folder, tag, dll, template, args.check, args.strict_kr)
        print(tag, reports[tag])
    print('\nSUMMARY')
    for tag, message in reports.items():
        print(tag, message)
    print(f'DONE. Keep ACP {acp} and leave this session folder in place for review.')


class Tee:
    def __init__(self, log):
        self.log = log

    def write(self, text):
        sys.__stdout__.write(text)
        return self.log.write(text)

    def flush(self):
        sys.__stdout__.flush()
        self.log.flush()


if __name__ == '__main__':
    folder = KIT / 'logs' / datetime.now(timezone.utc).strftime('types-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        tee = Tee(log)
        with redirect_stdout(tee), redirect_stderr(tee):
            print('Session', folder)
            print('Runner', Path(__file__).resolve(), 'profiles', ', '.join(PROFILES))
            try:
                run(folder)
            except (Exception, KeyboardInterrupt):
                traceback.print_exc()
                print('STOP. Restore the original DBC, close Capture and keep the logs.')
                sys.exit(1)
