#!/usr/bin/env python3
"""Focused acceptance for the statically extended CLI; disposable databases only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

COLL = 'CIS_NOCASE_U16_0'
ROOT = Path(__file__).resolve().parent.parent.parent


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_native(work, profile):
    packaging = ROOT / 'cis-fork' / 'packaging'
    unicode = ROOT / 'cis-fork' / 'unicode'
    source = work / 'sqlite3'
    subprocess.run([sys.executable, str(packaging / 'prepare-sqlite.py'),
                    os.environ.get('SQLITE_SOURCE', 'bundled'), '--profile', profile,
                    '--output', str(source)], check=True)
    require('SQLITE_SHELL_INIT_PROC();' in (source / 'shell.c').read_text(encoding='utf-8'),
            'SQLite shell initialization hook not found')
    cli = work / 'sqlite3-native'
    subprocess.run(['cc', '-O0', '@'+str(packaging/'sqlite-features.rsp'),
                    '-DHAVE_READLINE=0', '-DSQLITE_SHELL_INIT_PROC=cis_cli_init',
                    '-I'+str(source), str(source/'shell.c'), str(source/'sqlite3.c'),
                    str(unicode/'cis_cli_init.c'), str(unicode/'cis_unicode.c'),
                    '-o', str(cli), '-ldl', '-lpthread', '-lm'], check=True)
    return cli


def run_cli(cli, work, sql, expected=None, db=':memory:', error=None):
    # ASCII SQL and hex output deliberately avoid terminal code page assumptions.
    p = subprocess.run([str(cli), '-batch', '-bail', '-init', 'empty.rc',
                        '-list', '-noheader', db], input=sql.encode('ascii'),
                       cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=30)
    output = p.stdout.decode('ascii', errors='replace').splitlines()
    stderr = p.stderr.decode('utf-8', errors='replace')
    if error is not None:
        require(p.returncode != 0 and error.lower() in stderr.lower(),
                f'expected {error!r}, got rc={p.returncode}, stdout={output!r}, stderr={stderr!r}')
    else:
        require(p.returncode == 0, f'CLI failed ({p.returncode}): {stderr}')
        require(output == expected, f'CLI output {output!r}, expected {expected!r}; {stderr}')


def windows_interop(cli, work, expected_dll, version):
    import ctypes as C
    import winreg
    from test_windows_odbc import DRIVER, ODBC_INST, ODBC, P, user_dsn
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST+'\\'+DRIVER, 0,
                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
    actual = digest(dll)
    print(f'Driver: {dll}\nDLL SHA256: {actual}', flush=True)
    require(actual.lower() == expected_dll.lower(), 'Unexpected installed DLL')
    require(str(work).isascii() and not any(c in str(work) for c in ';{}'),
            'Use an ASCII test directory without ; or braces')
    path = work/'interop.db'
    run_cli(cli, work, f'CREATE TABLE t(v TEXT COLLATE {COLL} UNIQUE);\n'
            'INSERT INTO t VALUES(char(1025,1046));\n', [], db=path.name)
    o = ODBC()
    with o.handle(1) as env:
        o.ok(o.setenv(env, 200, P(3), 0), 1, env, 'ODBC3')
        with user_dsn(winreg, path, dll, 0, 0, 0) as dsn:
            with o.connection(env, dsn, 'SQLDriverConnectW', None, 0, 0) as (h, _):
                o.value(h, 'SELECT sqlite_version()', version.encode('ascii'))
                o.value(h, 'SELECT hex(v) FROM t WHERE v=char(1105,1078)', b'D081D096')
                with o.handle(3, h) as st:
                    o.exec(st, 'INSERT INTO t VALUES(char(1040,1073))')
    run_cli(cli, work, 'SELECT hex(v) FROM t WHERE v=char(1072,1073);\n'
            'PRAGMA integrity_check;\n', ['D090D0B1', 'ok'], db=path.name)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--cli', type=Path, help='Path to built sqlite3 executable')
    src.add_argument('--build-native', action='store_true', help='Build from verified project SQLite sources (Linux)')
    ap.add_argument('--expect-version', default=None)
    ap.add_argument('--expected-cli-sha256')
    ap.add_argument('--expected-dll-sha256', help='Also check Windows CLI/ODBC index interoperability')
    args = ap.parse_args()
    if args.expected_dll_sha256 and (os.name != 'nt' or struct.calcsize('P') != 8 or args.build_native):
        ap.error('ODBC interoperability requires Windows x64 Python and --cli')
    profile = os.environ.get('SQLITE_PROFILE', 'current') if args.build_native else 'current'
    with tempfile.TemporaryDirectory(prefix='cis_cli_', dir=os.getcwd()) as tmp:
        work = Path(tmp).resolve()
        (work/'empty.rc').touch()
        cli = build_native(work, profile) if args.build_native else args.cli.resolve(strict=True)
        suffix = '' if profile == 'current' else '-' + profile
        pin = ROOT/'cis-fork'/'packaging'/f'sqlite-source{suffix}.json'
        version = args.expect_version or (json.loads(pin.read_text())['version'] if pin.is_file() else '3.55.0')
        actual = digest(cli)
        print(f'CLI: {cli}\nCLI SHA256: {actual}', flush=True)
        if args.expected_cli_sha256:
            require(actual.lower() == args.expected_cli_sha256.lower(), 'Unexpected CLI binary')
        run_cli(cli, work, 'SELECT sqlite_version();\n', [version])
        if args.build_native:
            run_cli(cli, work, "SELECT soundex('Ashcraft'),sqrt(81)=9,"
                    "sqlite_compileoption_used('ENABLE_COLUMN_METADATA'),"
                    "sqlite_compileoption_used('THREADSAFE=1');\n", ['A226|1|1|1'])
        print('PASS: SQLite runtime version', flush=True)
        run_cli(cli, work, f'SELECT char(1025,1046)=char(1105,1078) COLLATE {COLL};\n'
                "SELECT cis_like_u16_0('%'||char(1105,1078)||'%',char(1025,1046));\n"
                "SELECT hex(cis_lower_u16_0(char(927,931))),hex(cis_upper_u16_0('Stra'||char(223)||'e')),hex(cis_casefold_u16_0(char(931,962)));\n"
                'SELECT cis_lower_u16_0(NULL) IS NULL;\n',
                ['1', '1', 'CEBFCF82|53545241535345|CF83CF83', '1'])
        run_cli(cli, work, "SELECT hex(cis_nfc_u16_0(char(1077,776))),hex(cis_nfd_u16_0(char(233)));\n"
                ".open :memory:\nSELECT hex(cis_nfc_u16_0(char(101,769)));\n",
                ['D191|65CC81', 'C3A9'])
        print('PASS: NFC and NFD, including CLI reopen', flush=True)
        print('PASS: Unicode collation, LIKE and all case functions', flush=True)
        run_cli(cli, work, 'SELECT char(1025)=char(1105) COLLATE NOCASE, char(1025) LIKE char(1105), hex(lower(char(1025))), hex(upper(char(1105)));\n',
                ['0|0|D081|D191'])
        run_cli(cli, work, 'CREATE VIEW v AS SELECT cis_lower_u16_0(\'A\');\nSELECT * FROM v;\n',
                error='unsafe use')
        print('PASS: unchanged built-ins and DIRECTONLY', flush=True)
        run_cli(cli, work, f'CREATE TABLE t(v TEXT COLLATE {COLL} UNIQUE);\n'
                'INSERT INTO t VALUES(char(1025,1046));\n', [], db='index.db')
        run_cli(cli, work, '.open index.db\nSELECT hex(v) FROM t WHERE v=char(1105,1078);\n'
                'PRAGMA integrity_check;\n.open :memory:\nSELECT cis_like_u16_0(\'a\',\'A\');\n',
                ['D081D096', 'ok', '1'])
        run_cli(cli, work, 'INSERT INTO t VALUES(char(1105,1078));\n',
                db='index.db', error='UNIQUE constraint failed')
        run_cli(cli, work, 'SELECT count(*) FROM t;\nPRAGMA integrity_check;\n', ['1','ok'], db='index.db')
        print('PASS: persisted index, UNIQUE, reopen and integrity', flush=True)
        if args.expected_dll_sha256:
            windows_interop(cli, work, args.expected_dll_sha256, version)
            print('PASS: CLI-created index queried and updated through ODBC, reopened by CLI', flush=True)
        print(f'SUMMARY: {5 if args.expected_dll_sha256 else 4} PASS, 0 FAIL', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
