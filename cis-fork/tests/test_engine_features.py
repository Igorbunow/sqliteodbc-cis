"""Compare the packaged SQLite CLI and ODBC engine using a fresh shared database."""
import argparse
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import traceback

from test_windows_diagnostics import API, L, P, S, SQL_ERROR, SQL_NO_DATA, require
from test_windows_trace import ROOT, verified_driver

WINDOWS = sys.platform == 'win32'
VERSION = '3.55.0'
# pragma_function_list signature for the deterministic, innocuous built-in.
NATIVE_SOUNDEX = '1|soundex|1|s|utf8|2099200'
# Force lazy JSON modules into the same connection before reading module_list.
# Each SELECT returns one ASCII column, independent of the console code page.
INVENTORY = """
SELECT 'version|'||sqlite_version()||'|'||sqlite_source_id()
UNION ALL SELECT 'option|'||compile_options FROM pragma_compile_options
UNION ALL SELECT 'collation|'||name FROM pragma_collation_list
UNION ALL SELECT 'function|'||builtin||'|'||name||'|'||narg||'|'||type||'|'||enc||'|'||flags
  FROM pragma_function_list
UNION ALL SELECT 'json_each|'||sum(value) FROM json_each('[10,32]')
UNION ALL SELECT 'json_tree|'||sum(atom) FROM json_tree('[[10],32]')
UNION ALL SELECT 'jsonb_each|'||sum(value) FROM jsonb_each(jsonb('[10,32]'))
UNION ALL SELECT 'jsonb_tree|'||sum(atom) FROM jsonb_tree(jsonb('[[10],32]'))
UNION ALL SELECT 'module|'||name FROM pragma_module_list
"""
CHECKS = (
    ("SELECT sqrt(81)=9 AND pow(2,5)=32 AND sqrt(-1) IS NULL", '1'),
    ("SELECT typeof(payload)='blob' AND json_valid(payload,8) AND NOT json_valid('[')"
     " AND json_extract(payload,'$[0]')=9007199254740993 FROM parts WHERE id=1", '1'),
    ("SELECT hex(label) FROM parts WHERE label=char(1105,1078)", 'D081D096'),
    ("SELECT cis_like_u16_0(char(1105)||'%',char(1025,1046))"
     " AND cis_like_u16_0('a!%','A%','!') AND NOT (char(1025) LIKE char(1105))"
     " AND cis_lower_u16_0(char(1025))=char(1105) AND cis_upper_u16_0(char(1105))=char(1025)"
     " AND cis_casefold_u16_0(char(223))='ss'", '1'),
)
SOUNDEX = "SELECT soundex('Robert')||'|'||soundex('Ashcraft')||'|'||soundex(NULL)"
UNICODE = {'cis_like_u16_0|2', 'cis_like_u16_0|3', 'cis_casefold_u16_0|1',
           'cis_lower_u16_0|1', 'cis_upper_u16_0|1'}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def installed(args):
    require(re.fullmatch('cis-[0-9a-f]{7,40}', args.package), 'Expected cis-<revision>')
    pack = ROOT.parents[1] / 'packs' / args.package
    manifest = pack / 'SHA256SUMS'
    data = manifest.read_bytes()
    require(sha256(data).hexdigest() == args.manifest, 'Unexpected package manifest')
    entries = data.decode('ascii').splitlines()
    dll = verified_driver(args.package)
    cli = dll.with_name('sqlite3.exe')
    installers = list(pack.glob('sqliteodbc-cis-win64-*.exe'))
    installers.extend(pack.glob('sqliteodbc-cis-windows-*.exe'))
    require(len(installers) == 1, 'Expected one installer')
    for path in (dll, cli, installers[0]):
        require(digest(path) + '  ' + path.name in entries,
                f'Unexpected {path.name}')
    return dll, cli, installers[0]


def previous_cli(pin):
    require(re.fullmatch(r'cis-[0-9a-f]{7,40}:[0-9a-fA-F]{64}', pin), 'Invalid previous manifest pin')
    package, expected = pin.split(':')
    folder = ROOT.parents[1] / 'packs' / package
    manifest = folder / 'SHA256SUMS'
    cli = folder / 'sqlite3.exe'
    data = manifest.read_bytes()
    require(sha256(data).hexdigest() == expected.lower(), 'Previous manifest changed')
    require(digest(cli) + '  sqlite3.exe' in data.decode('ascii').splitlines(), 'Previous CLI changed')
    return cli


def shell(cli, db, sql, error=None, *, readonly=False):
    mode = ['-readonly'] if readonly else []
    proc = subprocess.run([str(cli), *mode, '-batch', '-bail', '-init', 'empty.rc',
                           '-noheader', '-list', db.name], cwd=db.parent,
                          input=(sql+';\n').encode('ascii'), capture_output=True, timeout=30)
    message = proc.stderr.decode('utf-8', errors='replace')
    if error:
        require(proc.returncode != 0 and error in message, f'{sql}: expected {error}, got {message}')
        return []
    require(proc.returncode == 0, f'{sql}: {message}')
    return proc.stdout.decode('ascii').splitlines()


def odbc(api, dbc, sql, error=None):
    with api.handle(3, dbc) as st:
        rc = api.exec(st, api.text(sql), -3)
        if rc == SQL_ERROR:
            record = api.rec(3, st)
            require(error and record[2] == 1 and error in record[3], f'{sql}: {record}')
            return []
        api.ok(rc, sql)
        require(not error, f'Expected {error} for {sql}')
        count = S()
        api.ok(api.numcols(st, C.byref(count)), 'SQLNumResultCols')
        require(count.value in (0, 1), f'Unexpected column count {count.value}')
        if not count.value:
            return []
        rows = []
        while True:
            rc = api.fetch(st)
            if rc == SQL_NO_DATA:
                return rows
            api.ok(rc, 'fetch')
            buf, n = C.create_string_buffer(512), L()
            api.ok(api.getdata(st, 1, 1, buf, len(buf), C.byref(n)), 'SQL_C_CHAR')
            require(n.value == len(buf.value), f'Unexpected field length {n.value}')
            rows.append(buf.value.decode('ascii'))


def exercise(name, query, folder, baseline):
    soundex = name == 'odbc' or not baseline
    result = {}
    for row in query(INVENTORY.strip()):
        key, value = row.split('|', 1)
        result.setdefault(key, []).append(value)
    for values in result.values():
        values.sort()
    (folder / (name+'.json')).write_text(json.dumps(result, indent=2)+'\n', encoding='ascii')
    print(name, result['version'], 'options', len(result['option']), 'functions',
          len(result['function']), 'modules', result['module'])
    require(len(result['version']) == 1 and result['version'][0].startswith(VERSION+'|'), 'SQLite version')
    options = set(result['option'])
    require({'ENABLE_COLUMN_METADATA', 'ENABLE_MATH_FUNCTIONS', 'THREADSAFE=1'} <= options,
            f'{name} missing shared flags')
    require(('SOUNDEX' in options) == soundex, f'{name} unexpected SOUNDEX setting')
    require('CIS_NOCASE_U16_0' in result['collation'], 'Missing Unicode collation')
    functions = {'|'.join(f.split('|')[1:3]) for f in result['function'] if f.startswith('0|')}
    require(UNICODE <= functions, f'{name} missing {UNICODE-functions}')
    for module in ('json_each', 'json_tree', 'jsonb_each', 'jsonb_tree'):
        require(result[module] == ['42'] and module in result['module'], f'{name} {module}')
    for sql, expected in CHECKS:
        rows = query(sql)
        require(rows == [expected], f'{name} {sql}: {rows}')
    require(('ENABLE_FTS5' in options) == ('fts5' in result['module']) == (not baseline),
            f'{name} FTS5 availability')
    if baseline:
        query('CREATE VIRTUAL TABLE temp.probe USING fts5(body)', 'no such module: fts5')
        query('CREATE VIRTUAL TABLE temp.probe USING rtree(id,x,y)', 'no such module: rtree')
    else:
        require({'cis_nfc_u16_0|1', 'cis_nfd_u16_0|1'} <= functions, f'{name} missing normalization')
        require(query('SELECT hex(cis_nfc_u16_0(char(1077,776)))||hex(cis_nfd_u16_0(char(233)))')
                == ['D19165CC81'], f'{name} canonical normalization')
        require(query("SELECT count(*) FROM library WHERE library MATCH 'resistor'") == ['1'],
                f'{name} FTS5 search')
        require({'ENABLE_DBSTAT_VTAB', 'ENABLE_PERCENTILE'} <= options
                and 'dbstat' in result['module'], f'{name} missing statistics features')
        stats = {tuple(f.split('|')[1:4]) for f in result['function'] if f.startswith('1|')}
        require({('median', '1', 'w'), ('percentile', '2', 'w'), ('percentile_cont', '2', 'w'),
                 ('percentile_disc', '2', 'w')} <= stats, f'{name} missing window aggregates')
        require({'ENABLE_FTS3', 'ENABLE_FTS4'} <= options
                and {'fts3', 'fts4', 'fts4aux', 'fts3tokenize'} <= set(result['module']),
                f'{name} missing FTS3/4 support')
        require('ENABLE_FTS3_TOKENIZER' not in options, f'{name} unexpected tokenizer override')
        require('ENABLE_RTREE' in options and {'rtree', 'rtree_i32'} <= set(result['module']),
                f'{name} missing spatial indexes')
        helpers = {tuple(f.split('|')[1:4]) for f in result['function'] if f.startswith('0|')}
        require({('rtreecheck', '-1', 's'), ('rtreedepth', '1', 's'), ('rtreenode', '2', 's')} <= helpers,
                f'{name} missing R-Tree functions')
        require('ENABLE_STAT4' in options, f'{name} missing STAT4')
        require('ENABLE_GEOPOLY' not in options, f'{name} unexpected Geopoly')
    require('ENABLE_DBPAGE_VTAB' not in options and 'sqlite_dbpage' not in result['module'],
            f'{name} unexpected raw page access')
    require((NATIVE_SOUNDEX in result['function']) == soundex, f'{name} soundex signature')
    if soundex:
        codes = query(SOUNDEX)
        print(name, 'SQLite soundex Robert, Ashcraft, NULL', codes)
        require(codes == ['R163|A226|?000'], f'{name} native soundex')
    else:
        query(SOUNDEX, 'no such function: soundex')
    print('PASS', name, 'math, JSONB and Unicode. R-Tree and FTS5', not baseline, 'native SOUNDEX', soundex)
    return result


def shared_functions(items):
    # Keep client helpers in the reports, but only compare SQLite and shared Unicode functions.
    return {f for f in items if f.startswith('1|') or '_u16_0|' in f}


def compare(driver, cli, baseline):
    require(driver['version'] == cli['version'], 'Different SQLite source IDs')
    for key in ('option', 'function', 'module', 'collation'):
        left, right = set(driver[key]), set(cli[key])
        if key == 'module':
            # PRAGMA virtual tables register on demand, including during ODBC metadata queries.
            left = {m for m in left if not m.startswith('pragma_')}
            right = {m for m in right if not m.startswith('pragma_')}
        if key == 'function':
            left, right = shared_functions(left), shared_functions(right)
        print(key, 'ODBC only', sorted(left-right), 'CLI only', sorted(right-left))
        if key == 'function':
            expected = {NATIVE_SOUNDEX} if baseline else set()
            require(left-right == expected and right <= left, 'Unexpected function differences')
        elif key == 'option':
            expected = {'SOUNDEX'} if baseline else set()
            require(left-right == expected and right <= left, 'Compile options differ')
        elif key == 'module':
            require(left <= right and right-left == {'completion', 'fsdir', 'generate_series'},
                    'Unexpected module differences')
        else:
            require(left <= right and right-left == {'decimal', 'uint'}, 'Unexpected collations')


@contextmanager
def connection(dll, db):
    lib = C.WinDLL('odbc32.dll') if WINDOWS else C.CDLL(str(dll))
    api = API(lib, 'W', not WINDOWS)
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 'ODBC version')
        with api.handle(2, env) as dbc:
            rc = api.connection(dbc, db)
            if rc not in (0, 1):
                raise RuntimeError(f'SQLDriverConnectW {rc}: {api.rec(2, dbc)}')
            try:
                yield partial(odbc, api, dbc)
            finally:
                api.ok(api.disconnect(dbc), 'SQLDisconnect')


def run(args, folder):
    print('Mode', 'baseline' if args.baseline else 'parity')
    if WINDOWS:
        require(C.sizeof(P) == 8, 'Use 64-bit Python')
        print('Windows build', sys.getwindowsversion().build, 'manifest', args.manifest)
        dll, cli, installer = installed(args)
        print(installer.name, installer.stat().st_size, digest(installer))
    else:
        dll, cli = args.library.resolve(strict=True), args.cli.resolve(strict=True)
    before = [digest(dll), digest(cli)]
    print('ODBC', dll, dll.stat().st_size, before[0])
    print('CLI', cli, cli.stat().st_size, before[1])
    db = folder / 'engine.db'
    require(str(db).isascii() and not any(c in str(db) for c in ';{}'), 'Use a simple ASCII path')
    (folder / 'empty.rc').touch(exist_ok=False)
    shell(cli, db, 'CREATE TABLE parts(id INTEGER PRIMARY KEY, label TEXT COLLATE CIS_NOCASE_U16_0 UNIQUE,'
          " payload BLOB); INSERT INTO parts VALUES(1,char(1025,1046),jsonb('[9007199254740993]'))")
    if not args.baseline:
        shell(cli, db, "CREATE VIRTUAL TABLE library USING fts5(body); INSERT INTO library VALUES('resistor')")
    command = exercise('cli', partial(shell, cli, db), folder, args.baseline)
    with connection(dll, db) as query:
        driver = exercise('odbc', query, folder, args.baseline)
        escaped = query("SELECT {fn SOUNDEX('Ashcraft')}||'|'||({fn SOUNDEX(NULL)} IS NULL)")
        print('ODBC escape Ashcraft, NULL result is NULL', escaped)
        require(escaped == ['A261|1'], 'ODBC escape semantics changed')
        compare(driver, command, args.baseline)
        if not args.baseline:
            query("INSERT INTO library VALUES('capacitor')")
        query("INSERT INTO parts VALUES(2,char(1040,1073),jsonb('[42]'))")
    if not args.baseline:
        hits = shell(cli, db, "INSERT INTO library(library) VALUES('integrity-check');"
                     "SELECT body FROM library WHERE library MATCH 'capacitor'")
        require(hits == ['capacitor'], f'CLI search after ODBC write {hits}')
        print('PASS FTS5 CLI to ODBC to CLI and index integrity')
    rows = shell(cli, db, "SELECT hex(label)||'|'||json(payload) FROM parts ORDER BY id; PRAGMA integrity_check")
    require(rows == ['D081D096|[9007199254740993]', 'D090D0B1|[42]', 'ok'], f'CLI reopen {rows}')
    print('PASS CLI to ODBC to CLI', rows, 'database SHA256', digest(db))
    if WINDOWS:
        require(installed(args) == (dll, cli, installer), 'Registration changed')
    require(before == [digest(dll), digest(cli)], 'Binary changed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if WINDOWS:
        parser.add_argument('--package', required=True)
        parser.add_argument('--manifest', required=True)
    else:
        parser.add_argument('--library', required=True, type=Path)
        parser.add_argument('--cli', required=True, type=Path)
    parser.add_argument('--baseline', action='store_true', help='Require the 0.4.0 CLI SOUNDEX gap')
    args = parser.parse_args()
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    path = folder / 'engine.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                run(args, folder)
                result = 'PASS engine baseline' if args.baseline else 'PASS engine parity'
            except Exception:
                traceback.print_exc()
                result = 'FAIL engine comparison'
            print(result)
    print(result)
    return int(result.startswith('FAIL'))


if __name__ == '__main__':
    sys.exit(main())
