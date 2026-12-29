"""Build a single synthetic Capture catalog or test it via the installed CIS driver."""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from pathlib import Path
import re
import sqlite3
import sys
import traceback
import xml.etree.ElementTree as ET

if __name__ == '__main__' and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import capture_field_types as cases
from capture_locale_fonts import LOCALES, check_locale

TAGS = {932: 'E', **{acp: tag for tag, acp in cases.CATALOG_ACP.items()}}
SYMBOLS = ('R', r'DISCRETE\R', 'RESISTOR', r'DISCRETE\RESISTOR')


def choose(profile, requested, all_queries):
    queries = {f'Q{i}': pair for i, pair in enumerate(profile.searches, 1)}
    if all_queries:
        return queries
    for label in requested:
        cases.require(label in queries, f'Unknown {label}. Choose from {", ".join(queries)}')
    return {label: queries[label] for label in requested}


def generate(folder, acp, profile, queries, symbol):
    codec = f'cp{acp}'
    words = (cases.japanese_markers(folder) if acp == 932
             else cases.catalog_markers(folder, codec))
    path = folder / 'catalog.db'
    rows = cases.fixture(path, words, profile, symbol)
    expected = ['\t'.join(cases.FIELDS)] + ['\t'.join(row) for row in rows]
    (folder / 'Expected.tsv').write_text('\n'.join(expected), encoding='utf-8-sig')
    answers = ['ID\tContains\tExpected PartNumber\tInput bytes']
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        cases.require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
        for label, (word, ids) in queries.items():
            raw = word.encode(codec)
            cases.require(raw.decode(codec) == word, f'Lossy input {label}')
            found = db.execute('SELECT PartNumber FROM Component WHERE Description LIKE ? '
                               'ORDER BY PartNumber', ('%' + word + '%',))
            cases.require(tuple(r[0] for r in found) == ids, f'Unexpected SQLite result for {label}')
            (folder / (label + '.txt')).write_bytes(word.encode('utf-8-sig'))
            answers.append('\t'.join((label, word, ', '.join(ids) or 'no rows', raw.hex())))
            print('PASS SQLite', answers[-1])
    if queries:
        (folder / 'Queries.tsv').write_text('\n'.join(answers), encoding='utf-8-sig')
    print('PASS catalog', len(rows), 'rows', cases.digest(path))
    return path, rows


def supported(version):
    # Compare the package release, not the upstream SQLite ODBC file version.
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(?:-([A-Za-z0-9.-]+))?', version)
    if not match:
        return False
    release = tuple(map(int, match.group(1, 2, 3)))
    if release != (0, 12, 0):
        return release > (0, 12, 0)
    suffix = match.group(4)
    if not suffix or suffix.startswith(('beta.', 'rc.', 'sqlite-')):
        return True
    alpha = re.match(r'alpha\.(\d+)(?:[.-]|$)', suffix)
    return bool(alpha and int(alpha.group(1)) >= 4)


def driver_version(dll):
    # See the PrivateBuild resource in sqlite3odbc.rc.
    api = C.WinDLL('version', winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    size = api.GetFileVersionInfoSizeW(str(dll), None)
    cases.require(size > 0, 'Missing Windows version resource')
    data = C.create_string_buffer(size)
    cases.require(api.GetFileVersionInfoW(str(dll), 0, size, data), 'Cannot read DLL version')
    text, length = C.c_wchar_p(), C.c_uint()
    key = r'\StringFileInfo\040904e4\PrivateBuild'
    cases.require(api.VerQueryValueW(data, key, C.byref(text), C.byref(length)), 'Missing PrivateBuild')
    prefix = 'CIS compatibility fork '
    cases.require(text.value and text.value.startswith(prefix), 'Unexpected driver build')
    return text.value[len(prefix):]


def validate_dbc(content, name, profile):
    cases.mapping(content, name, profile)
    root = ET.fromstring(content)
    cases.require(len(root.findall('DbTableCfg')) == 1, 'Select only Component')
    roles = {'PartNumber': '1', 'PartType': '2', 'SchematicPart': '3', 'PCBFootprint': '4'}
    transfer = {'PartNumber': 'PartNumber', 'PCBFootprint': 'PCB Footprint',
                'Value': 'Value', 'Description': 'Description'}
    for field in root.findall('DbTableCfg/DbFieldDef'):
        column = field.findtext('DBFieldName')
        cases.require(field.findtext('PropertyType') == roles.get(column, '0') and
                      field.findtext('Ignore') == ('0' if column in transfer else '1') and
                      (column not in transfer or field.findtext('FieldName') == transfer[column]) and
                      field.findtext('Key') == ('1' if column == 'Value' else '0'),
                      f'Check the DBC role, transfer flag and key for {column}')


def check_dbc(path, name, profile):
    validate_dbc(path.read_bytes(), name, profile)
    print('PASS DBC', cases.digest(path))


def copy_test_dbc(template, path, name, profile):
    """Reuse a trusted synthetic mapping without modifying the original."""
    content = template.read_bytes()
    root = ET.fromstring(content)
    old = root.findtext('DSNName', '')
    cases.require(root.tag == 'CFGManager' and len(root.findall('.//DSNName')) == 1
                  and re.fullmatch(r'CIS_TEST_[a-f0-9]{16}', old), 'Expected one synthetic test DSN')
    source = f'<DSNName>{old}</DSNName>'.encode()
    cases.require(content.count(source) == 1, 'Expected a plain UTF-8 DSNName')
    updated = content.replace(source, f'<DSNName>{name}</DSNName>'.encode())
    validate_dbc(updated, name, profile)
    with path.open('xb') as stream:
        stream.write(updated)
    check_dbc(path, name, profile)


def windows(args, profile, queries, db, rows):
    import winreg
    from test_windows_odbc import ODBC_INI, user_dsn
    from test_windows_trace import registered_driver

    print('Windows build', sys.getwindowsversion().build)
    check_locale(C.windll.kernel32, args.locale)
    dll = registered_driver()
    cases.require(dll.name.lower() == 'sqlite3odbc-cis.dll' and dll.is_file(), 'Check x64 CIS driver')
    version = driver_version(dll)
    print('CIS package', version, 'DLL SHA256', cases.digest(dll))
    cases.require(supported(version), 'Requires CIS 0.12.0-alpha.4 or later')
    settings = dict(ReadOnly=1, ForceDSNDatabase=1, IgnoreConnectionReadOnly=0,
                    AdvisoryAccessMode=0, CatalogMode='Standard', UnicodeSearch=0,
                    StrictOEMCP=int(args.strict), StepAPI=args.step_api, Tracefile='')
    fields = [(field, profile.sql_type, profile.size) for field in cases.FIELDS]
    trace = db.with_suffix('.log')
    name = None
    try:
        with user_dsn(winreg, db, dll, 1, 1, profile.nowchar) as name:
            print('Temporary User DSN', name, 'OEMCP=1 ForceOEMCP=1 NoWCHAR=1', settings)
            access = winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0, access) as key:
                for field, value in settings.items():
                    winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(value))
            cases.control(dll, name, fields, rows, f'cp{LOCALES[args.locale]}',
                          tuple(queries.values()), tuple(queries))
            print('PASS ODBC read-only metadata and CHAR/WCHAR')
            if args.mode == 'capture':
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0, access) as key:
                    winreg.SetValueEx(key, 'Tracefile', 0, winreg.REG_SZ, str(trace))
                dbc = db.with_suffix('.DBC')
                if args.dbc_template:
                    copy_test_dbc(args.dbc_template, dbc, name, profile)
                    print('READY. Select the generated DBC in CIS Configuration:', dbc)
                else:
                    print('READY. Choose', name, 'and only Component. Save the new DBC as', dbc)
                print('Use Expected.tsv and the selected Q files. Record the actions tested separately.')
                input('Restore the original DBC, close Capture, then press Enter > ')
    finally:
        if name:
            cases.removed(winreg, name, ODBC_INI)
    if args.mode == 'capture':
        report = cases.trace_report(trace, db, selected=queries)
        print(report)
        cases.require(report.startswith('Read-only Explore'), 'Check the Capture trace')
        check_dbc(dbc, name, profile)
        print('Review Capture results, placement and reopen screenshots separately.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--list', action='store_true', help='show locales and numbered search terms')
    parser.add_argument('--locale', choices=LOCALES)
    parser.add_argument('--out', type=Path, help='new directory for this run only')
    parser.add_argument('--mode', choices=('catalog', 'odbc', 'capture'), default='catalog')
    parser.add_argument('--dbc-template', type=Path, help='reuse a trusted synthetic CIS_TEST_ DBC in capture mode')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--query', action='append', type=str.upper, default=[], help='Q number, repeatable')
    selection.add_argument('--all-queries', action='store_true', help='all terms of this locale only')
    parser.add_argument('--symbol', choices=SYMBOLS, default='R')
    parser.add_argument('--strict', action='store_true', help='set StrictOEMCP=1 on the test DSN')
    parser.add_argument('--step-api', type=int, choices=(0, 1), default=0)
    args = parser.parse_args(argv)
    if args.list:
        for locale, acp in LOCALES.items():
            profile = cases.PROFILES[TAGS[acp]]
            print(locale, acp, ' '.join(f'{k}={v[0]}' for k, v in choose(profile, [], True).items()))
        return 0
    if not args.locale or not args.out:
        parser.error('Choose --locale and --out, or use --list')
    if args.dbc_template and args.mode != 'capture':
        parser.error('--dbc-template requires --mode capture')
    if args.mode == 'catalog' and (args.strict or args.step_api):
        parser.error('Driver settings require --mode odbc or capture')
    if args.mode != 'catalog' and (sys.platform != 'win32' or C.sizeof(C.c_void_p) != 8):
        parser.error('Live checks need x64 Windows Python')
    acp = LOCALES[args.locale]
    profile = cases.PROFILES[TAGS[acp]]
    folder = args.out.resolve()
    if args.mode != 'catalog' and not str(folder).isascii():
        parser.error('Use an ASCII path for the legacy client')
    if folder.exists():
        parser.error('Output already exists. Choose a new directory.')
    try:
        queries = choose(profile, args.query, args.all_queries)
    except RuntimeError as exc:
        parser.error(str(exc))
    folder.mkdir(parents=True)
    print('Results', folder)
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        tee = cases.Tee(log)
        with redirect_stdout(tee), redirect_stderr(tee):
            try:
                print('Conditions', args, 'ACP', acp, 'Python', sys.version.split()[0],
                      'SQLite', sqlite3.sqlite_version)
                db, rows = generate(folder, acp, profile, queries, args.symbol)
                if args.mode != 'catalog':
                    before = cases.digest(db)
                    windows(args, profile, queries, db, rows)
                    cases.require(before == cases.digest(db), 'Test database changed')
                print('DONE', args.mode)
                return 0
            except (Exception, KeyboardInterrupt):
                traceback.print_exc()
                print('STOP. Keep the log. Check temporary DSN cleanup after a live run.')
                return 1


if __name__ == '__main__':
    sys.exit(main())
