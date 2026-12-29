"""Exercise named UnicodeSearch profiles with a bundled Linux driver and unixODBC."""
import argparse
from contextlib import closing
import ctypes as C
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch

from test_cursor_values import CursorAPI, I, L, P, S, require
from test_engine_options import failure, scalar
from test_port_libraries import info_text
from test_virtual_catalog import catalog


def search(api, lib, db, enabled, readonly=False):
    expected = 'Y' if enabled or readonly else 'N'
    require(info_text(api, db, 25) == expected, 'SQL_DATA_SOURCE_READ_ONLY')
    for expression, ordinary, preview in (
            ("hex('ЁЖ')", 'D081D096', 'D081D096'),
            ("'ЁЖ' LIKE 'ёж'", '0', '1'),
            ("hex(upper('ё'))", 'D191', 'D081'),
            ("hex(lower('Ё'))", 'D081', 'D191'),
            ("'Ё'='ё' COLLATE NOCASE", '0', '0'),
            ("'Ё'='ё' COLLATE CIS_NOCASE_U16_0", '1', '1'),
            ("cis_like_u16_0('ёж', 'ЁЖ')", '1', '1'),
            ("'A%B' LIKE 'a!%b' ESCAPE '!'", '1', '1')):
        value = scalar(api, db, 'SELECT ' + expression)
        require(value == (preview if enabled else ordinary), f'{expression} returned {value}')
    rows = catalog(api, lib, db, 'Columns', 18, (None, '', 'Parts', '%'))
    require([row[3] for row in rows] == ['id', 'label'], 'SQLColumns')
    with api.handle(3, db) as stmt:
        api.ok(api.prepare(stmt, api.inbuf('SELECT id FROM Parts WHERE label LIKE ?'), -3), 'Prepare')
        pattern = api.inbuf('%Резистор%ёж%')
        length = L(C.sizeof(pattern) - api.unit)
        ctype, sqltype = (-8, -9) if api.mode == 'W' else (1, 12)
        api.ok(api.bindparam(stmt, 1, 1, ctype, sqltype, 64, 0, pattern, C.sizeof(pattern),
                             C.byref(length)), 'Bind LIKE pattern')
        api.ok(api.execute(stmt), 'Execute')
        if enabled:
            api.ok(api.fetch(stmt), 'Fetch Unicode match')
            api.read(stmt, 1, 4, (bytes(I(1)), 4))
        require(api.fetch(stmt) == 100, 'Unexpected match')


def exercise(api, lib, db, driver, path, step, login):
    output = C.create_string_buffer(4096 * api.unit)

    def connect(name, extra=''):
        if login:
            return api.login(db, api.inbuf(name), -3, None, 0, None, 0)
        base = f'DSN={name};' if name else f'Driver={{{driver}}};Database={path};StepAPI={step};'
        return api.connect(db, None, api.inbuf(base + extra), -3, output, 4096, C.byref(S()), 0)

    def check(name, enabled, readonly=False, nfc=False):
        api.ok(connect(name, f'UnicodeSearch={int(not enabled)};UnicodeSearchNFC={int(not nfc)};ReadOnly=0;'), f'Connect {name}')
        try:
            if not login:
                replay = output.raw.decode(api.encoding).split('\0', 1)[0].split(';')
                require(f'ReadOnly={int(enabled or readonly)}' in replay, 'Wrong completed access mode')
                require(not any(v.lower().startswith(('unicodesearch=', 'unicodesearchnfc=')) for v in replay),
                        'DSN-only setting leaked into completed connection string')
            search(api, lib, db, enabled, readonly)
            for expr in ("char(101,769) LIKE char(233)", "char(233) LIKE char(101,769) ESCAPE '!'"):
                require(scalar(api, db, 'SELECT ' + expr) == str(int(nfc)), 'Wrong LIKE NFC policy')
            if enabled:
                for sql in ('DELETE FROM Parts', 'CREATE TEMP TABLE scratch(a)',
                            "ATTACH ':memory:' AS other", 'PRAGMA case_sensitive_like=1'):
                    failure(api, db, sql, 23)
                if api.direct:
                    api.ok(api.setdb(db, 116, P(1), 0), 'SQL_ATTR_RESET_CONNECTION')
                    search(api, lib, db, True)
                    failure(api, db, 'DELETE FROM Parts', 23)
                require(scalar(api, db, 'SELECT count(*) FROM Parts') == '2', 'Preview recovery')
            elif not readonly:
                api.sql(db, 'CREATE TEMP TABLE scratch(a)')
        finally:
            api.ok(api.disconnect(db), 'Disconnect')

    # Reuse the same HDBC through mode changes and rejected connections.
    check(f'NFC{step}', True, nfc=True)
    check(f'Preview{step}', True)
    if not login:
        check('', False)
    check(f'Plain{step}', False)
    check(f'ReadOnly{step}', False, True)
    for option, value in (('LoadExt', 'unused'), ('AttachAs', 'other'), ('JournalMode', 'WAL'),
                          ('Schema', '')):
        name = option if login or option == 'Schema' else f'Preview{step}'
        rc = connect(name, f'{option}={value};' if value else '')
        api.expect_state(db, rc, 'HY000', 2)
        message = C.create_string_buffer(1024)
        api.ok(api.rec(2, db, 1, C.create_string_buffer(6 * api.unit), C.byref(I()),
                       message, 512, C.byref(S())), 'Read refusal')
        reason = 'refused' if option == 'Schema' else 'does not support'
        require('Unicode search preview ' + reason in message.raw.decode(api.encoding), option)
    check(f'NFC{step}', True, nfc=True)
    check(f'Preview{step}', True)
    check(f'Plain{step}', False)
    check('OrdinaryIndex', False)


def verify(driver):
    with tempfile.TemporaryDirectory(prefix='cis-preview-') as tmp:
        folder = Path(tmp).resolve()
        path, unsafe = folder / 'Детали 1.db', folder / 'Indexed.db'
        for file in (path, unsafe):
            with closing(sqlite3.connect(file)) as conn, conn:
                conn.execute('CREATE TABLE Parts(id INTEGER PRIMARY KEY, label TEXT)')
                conn.execute("INSERT INTO Parts VALUES(1,'резистор ЁЖ'), (2,'диод')")
                if file == unsafe:
                    conn.execute('CREATE INDEX expr ON Parts(lower(label))')
        before = [sha256(file.read_bytes()).digest() for file in (path, unsafe)]
        ini = folder / '.odbc.ini'
        with ini.open('w', encoding='utf-8') as out:
            def profile(name, options, file=path):
                print(f'[{name}]\nDriver={driver}\nDatabase={file}\nNoCreat=1\n{options}\n', file=out)
            for step in (0, 1):
                profile(f'Preview{step}', f'StepAPI={step}\nUnicodeSearch=1')
                profile(f'NFC{step}', f'StepAPI={step}\nUnicodeSearch=1\nUnicodeSearchNFC=1')
                profile(f'Plain{step}', f'StepAPI={step}\nUnicodeSearch=0\nUnicodeSearchNFC=1')
                profile(f'ReadOnly{step}', f'StepAPI={step}\nReadOnly=1')
            profile('Schema', 'UnicodeSearch=1', unsafe)
            profile('OrdinaryIndex', 'UnicodeSearch=0', unsafe)
            profile('LoadExt', 'UnicodeSearch=1\nLoadExt=unused')
            profile('AttachAs', 'UnicodeSearch=1\nAttachAs=other')
            profile('JournalMode', 'UnicodeSearch=1\nJournalMode=WAL')
        with patch.dict(os.environ, HOME=tmp, ODBCSYSINI=tmp, ODBCINI=str(ini),
                        ODBCINSTINI='odbcinst.ini'):
            for direct, mode in ((True, 'W'), (False, 'W'), (False, 'A')):
                lib = C.CDLL(str(driver) if direct else 'libodbc.so.2')
                api = CursorAPI(lib, mode, direct)
                if mode == 'A':
                    api.encoding = 'utf-8'
                with api.handle(1) as env:
                    api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
                    for step in (0, 1):
                        for login in (True, False):
                            with api.handle(2, env) as db:
                                exercise(api, lib, db, driver, path, step, login)
                print('PASS', 'direct' if direct else 'unixODBC', mode, 'both APIs, StepAPI=0/1')
        require(before == [sha256(file.read_bytes()).digest() for file in (path, unsafe)],
                'Changed database content')
    print('PASS UnicodeSearch profiles, aliases, restrictions, reuse and database hashes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', required=True, type=Path)
    verify(parser.parse_args().library.resolve(strict=True))
