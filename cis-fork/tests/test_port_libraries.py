"""Build disposable CIS libraries on Debian. No installation or machine DSNs."""
import argparse
from contextlib import closing
import ctypes as C
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from unittest.mock import patch

from test_cursor_values import CursorAPI, P, S, require
from test_engine_options import info, scalar
from test_odbc_inventory import EXPORTS
from test_portable_driver import DRIVER, ROOT
from test_unix_driverconnect import check as check_connect

PACKAGING = ROOT / 'cis-fork/packaging'
UNICODE = ROOT / 'cis-fork/unicode'
BIGINT = 9007199254740993


def info_text(api, dbc, code):
    buf, length = C.create_string_buffer(128), S()
    api.ok(api.info(dbc, code, buf, len(buf), C.byref(length)), 'SQLGetInfo')
    return buf.raw[:length.value].decode(api.encoding)


def read_bigint(api, dbc, value):
    with api.handle(3, dbc) as stmt:
        api.query(stmt, 'SELECT n FROM parts WHERE id=1')
        api.ok(api.fetch(stmt), 'Fetch BIGINT')
        api.read(stmt, 1, -25, (bytes(C.c_int64(value)), 8))


def profiles(folder, library, version):
    # A private user profile and driver registry, including a UTF-8 database path.
    db = folder / 'Проверка 1.db'
    with closing(sqlite3.connect(db)) as conn:
        conn.execute('CREATE TABLE commits(id INTEGER PRIMARY KEY)')
        conn.execute('CREATE TABLE parts(id INTEGER PRIMARY KEY, n BIGINT)')
        conn.execute('INSERT INTO parts VALUES(1, ?)', (BIGINT,))
        conn.commit()
    (folder / 'odbcinst.ini').write_text(f'[CISProbe]\nDriver={library}\n', encoding='utf-8')
    (folder / '.odbc.ini').write_text(''.join(
        f'[Probe{ro}]\nDriver=CISProbe\nDatabase={db}\nNoCreat=1\nReadOnly={ro}\nMaxSQLLength=12345\n'
        for ro in (0, 1)) +
        f'[LegacyProbe]\nDriver=CISProbe\nDatabase={db}\nNoCreat=1\nReadOnly=1\nLegacyDriverVer=1\n',
        encoding='utf-8')
    sqlite = json.loads((PACKAGING / 'sqlite-source.json').read_text())['version']
    commits = 0
    manager = C.CDLL('libodbc.so.2')
    for mode in ('A', 'W'):
        api = CursorAPI(manager, mode, False)
        if mode == 'A':
            # Completed connections include the UTF-8 path from the profile.
            api.encoding = 'utf-8'
        for login in (True, False):
            label = ('SQLConnect' if login else 'SQLDriverConnect') + mode
            for ro in (0, 1):
                text = f'Probe{ro}' if login else f'DSN=Probe{ro};'
                with api.opened(text, login=login) as dbc:
                    require(info_text(api, dbc, 7) == version, 'Wrong driver version')
                    require(scalar(api, dbc, 'SELECT sqlite_version()') == sqlite, 'Wrong engine version')
                    require(info_text(api, dbc, 25) == 'NY'[ro], 'Unexpected read-only mode')
                    require(info(api, dbc, 105) == 12345, 'Missing profile limit')
                    require(scalar(api, dbc, 'SELECT cis_like_u16_0(char(1025),char(1105))') == '1',
                            'Missing CIS Unicode function')
                    read_bigint(api, dbc, BIGINT)
                    if ro:
                        with api.handle(3, dbc) as stmt:
                            rc = api.exec(stmt, api.inbuf('UPDATE parts SET n=0'), -3)
                            api.expect_state(stmt, rc, '25006')
                    else:
                        api.ok(api.setdb(dbc, 102, P(0), 0), 'Manual commit')
                        api.sql(dbc, 'INSERT INTO commits DEFAULT VALUES')
                        api.ok(api.end(2, dbc, 0), 'Commit')
                        commits += 1
                        api.sql(dbc, 'UPDATE parts SET n=3')
                        read_bigint(api, dbc, 3)
                        api.ok(api.end(2, dbc, 1), 'Rollback')
                        read_bigint(api, dbc, BIGINT)
                        api.ok(api.end(2, dbc, 1), 'End read')
            print('PASS', label, 'named DSNs, limits, BIGINT, Unicode, commit, rollback, read-only')
    with closing(sqlite3.connect(db)) as conn:
        require(conn.execute('SELECT count(*) FROM commits').fetchone() == (commits,), 'Commit count')
        require(conn.execute('SELECT * FROM parts').fetchall() == [(1, BIGINT)], 'Unexpected data')
        require(conn.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Database integrity')


def linux_amd64(folder):
    library = folder / 'sqlite3odbc-cis.so'
    version = (DRIVER / 'VERSION').read_text().strip()
    subprocess.run(['gcc', '-std=gnu11', '-fPIC', '-shared', '-Wl,-Bsymbolic,--no-undefined',
                    '-Isqlite3', '@' + str(PACKAGING / 'linux-odbc.rsp'),
                    f'-DDRIVER_VER_INFO="{version}"', '@sqlite-features.rsp', DRIVER / 'sqlite3odbc.c',
                    UNICODE / 'cis_unicode.c', 'sqlite3/sqlite3.c', '-o', library,
                    '-lodbcinst', '-ldl', '-lm', '-pthread'], cwd=folder, check=True)
    with library.open('rb') as stream:
        header = stream.read(20)
    require(header[:6] == b'\x7fELF\x02\x01' and header[16:] == b'\x03\x00\x3e\x00',
            'Expected an amd64 ELF shared object')
    with patch.dict(os.environ, dict(HOME=str(folder), ODBCSYSINI=str(folder),
                                     ODBCINI=str(folder / '.odbc.ini'), ODBCINSTINI='odbcinst.ini')):
        check_connect(library, sys.stdout)
        profiles(folder, library, version)


def win32(folder):
    prefix = 'i686-w64-mingw32-'
    for name in ('Makefile.mingw64-cross', 'VERSION', 'sqlite3odbc.c', 'sqlite3odbc.h',
                 'sqlite3odbc.rc', 'sqlite3dialog.rcinc', 'cis_dialog.h', 'cis_win_utf8.h', 'cis_strings.inc', 'resource.h.in', 'sqliteodbc.ico'):
        shutil.copyfile(DRIVER / name, folder / name)
    subprocess.run([prefix + 'gcc', '-Wall', '-Wextra', '-Werror', '-Isqlite3',
                    '-c', UNICODE / 'cis_unicode.c', '-o', 'cis_unicode.o'], cwd=folder, check=True)
    # Use the current CIS make rules with the i686 compiler and resource tools.
    subprocess.run(['make', '-f', 'Makefile.mingw64-cross', 'MINGW=' + prefix,
                    'CC=' + prefix + 'gcc -static-libgcc', 'SQLITE3_A10N_O=sqlite3a10n.o cis_unicode.o',
                    'SQLITE3_FEATURE_FLAGS=@sqlite-features.rsp',
                    'ADD_CFLAGS=-DWITHOUT_SHELL=1 -DCIS_UNICODE=1', 'sqlite3odbc.dll'],
                   cwd=folder, check=True)
    pe = subprocess.check_output([prefix + 'objdump', '-p', 'sqlite3odbc.dll'], cwd=folder,
                                 env={**os.environ, 'LC_ALL': 'C'}, text=True)
    require('file format pei-i386' in pe, 'Expected Windows x86 DLL')
    require('libgcc_s' not in pe.lower(), 'Unexpected dynamic GCC dependency')
    check_exports(pe)
    print('PASS Windows x86 DLL, ConfigDSN and', len(EXPORTS), 'ODBC exports (no execution)')


def check_exports(pe):
    # Binutils versions differ in the number of columns before the name.
    _, marker, data = pe.partition('[Ordinal/Name Pointer] Table')
    require(marker, 'PE export table not found')
    table = data.split('\n\n', 1)[0]
    names = {row.split()[-1] for row in table.splitlines() if row.lstrip().startswith('[')}
    missing = (set(EXPORTS) | {'ConfigDSN'}) - names
    require(not missing, f'Missing exports {sorted(missing)}')
    return names


def main():
    targets = {'linux-amd64': linux_amd64, 'win32': win32}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('targets', choices=targets, nargs='+')
    for name in parser.parse_args().targets:
        with tempfile.TemporaryDirectory(prefix='cis-library-') as tmp:
            folder = Path(tmp).resolve()
            subprocess.run([sys.executable, PACKAGING / 'prepare-sqlite.py', 'bundled',
                            '--output', folder / 'sqlite3'], check=True)
            shutil.copyfile(PACKAGING / 'sqlite-features.rsp', folder / 'sqlite-features.rsp')
            targets[name](folder)


if __name__ == '__main__':
    main()
