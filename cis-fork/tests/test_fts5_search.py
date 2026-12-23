"""Exercise bound FTS5 queries and the Windows DSN-only Unicode preview."""
import argparse
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import traceback

from test_virtual_catalog import CursorAPI, DRIVER, L, ROOT, S, WIN, catalog, require

PARTS = (
    ('R-100', 'Резистор Резистор Ёж ток 10кОм'),
    ('R-100A', 'Резистор для платы Еж ток'),
    ('C-220', 'Конденсатор ЁЖ керамика X7R'),
    ('AB-123', 'Контроллер STM32F103'),
    ('АB-123', 'Разъём STM32F407'),  # Cyrillic А, Latin B
    ('X-301', 'Катушка café'),
    ('D-401', 'Диод cafe'),
    ('LM-358', 'Датчик ёжик'),
)
WORDS = (
    ('резистор', [1, 2]),
    ('ЁЖ', [1, 3]),
    ('ёж', [1, 3]),
    ('ЕЖ', [2]),
    ('ёж*', [1, 3, 8]),
    ('"резистор ёж"', [1]),
    ('NEAR(резистор ток, 1)', [1]),
    ('NEAR(резистор ток, 3)', [1, 2]),
    ('code : "R-100"', [1]),
    ('descr : "R-100"', []),
    ('"AB-123"', [4]),
    ('"АB-123"', [5]),
    ('stm32*', [4, 5]),
    ('32f', []),
    ('cafe', [6, 7]),
)
TRIGRAM = (
    ('32f', [4, 5]),
    ('100', [1, 2]),
    ('10', []),
    ('ёж', []),
    ('ЖИК', [8]),
    ('"B-1"', [4, 5]),
    ('"R-100"', [1, 2]),
    ('cafe', [7]),
)


def fixture(api, connection):
    with api.opened(connection) as db:
        api.sql(db, 'CREATE TABLE Parts(code TEXT, descr TEXT)')
        for code, description in PARTS:
            api.sql(db, f"INSERT INTO Parts VALUES('{code}','{description}')")
        for name, tokenizer in [('Words', 'unicode61'), ('Fragments', 'trigram')]:
            api.sql(db, f"CREATE VIRTUAL TABLE {name} USING fts5(code, descr, tokenize='{tokenizer}')")
            api.sql(db, f'INSERT INTO {name}(rowid, code, descr) SELECT rowid, * FROM Parts')
            api.sql(db, f"INSERT INTO {name}({name}) VALUES('integrity-check')")


def bound(api, db, sql, cases, wide, ranked=False):
    """Reuse one binding with exact byte lengths, including no-hit executions."""
    ctype, target, codec = (-8, -9, 'utf-16le') if wide else (1, 12, 'utf-8')
    with api.handle(3, db) as st:
        api.ok(api.prepare(st, api.inbuf(sql), -3), 'Prepare ' + sql)
        before = api.metadata(st, 1, param=True)
        require(before == (-10 if wide else -1, 65536, 0, 2), f'{sql} unbound {before}')
        value, length = C.create_string_buffer(512), L()
        api.ok(api.bindparam(st, 1, 1, ctype, target, 128, 0, value, len(value), C.byref(length)), 'Bind')
        after = api.metadata(st, 1, param=True)
        require(after == (target, 128, 0, 2), f'{sql} bound {after}')
        for expression, expected in cases:
            data = expression.encode(codec)
            length.value = len(data)
            value.raw = data + bytes(len(value) - len(data))
            api.ok(api.execute(st), f'Execute {sql} {expression}')
            rows = api.rows(st, 3 if ranked else 1)
            require([int(r[0]) for r in rows] == expected, f'{sql} {expression} got {rows}, wanted {expected}')
            if ranked:
                scores = [float(r[1]) for r in rows]
                require(scores[0] < scores[1] < 0 and all(r[2] == '1' for r in rows),
                        f'Expected rank = bm25 in relevance order, got {rows}')
            api.ok(api.close(st, 0), 'Close result')
        require(api.metadata(st, 1, param=True) == after, 'Descriptor changed on reuse')


def search(api, db, wide):
    for name, cases in [('Words', WORDS), ('Fragments', TRIGRAM)]:
        bound(api, db, f'SELECT rowid FROM {name} WHERE {name} MATCH ? ORDER BY rowid', cases, wide)
    bound(api, db, 'SELECT rowid, rank, rank=bm25(Words) FROM Words WHERE Words MATCH ? '
          'ORDER BY rank, rowid DESC', [('резистор', [1, 2])], wide, ranked=True)
    bound(api, db, 'SELECT rowid FROM Words(?) ORDER BY rowid', [('stm32*', [4, 5])], wide)
    bound(api, db, 'SELECT rowid FROM Words WHERE code MATCH ? ORDER BY rowid',
          [('"AB-123"', [4]), ('"АB-123"', [5])], wide)


def comparison(api, db, preview):
    # The preview changes LIKE. Neither FTS tokenizer inherits the aliases.
    api.sql(db, "SELECT char(1025) LIKE char(1105)", int(preview))
    api.sql(db, "SELECT cis_like_u16_0(char(1105),char(1025))", 1)
    api.sql(db, "SELECT cis_casefold_u16_0(char(1025))=char(1105)", 1)
    api.sql(db, "SELECT char(1025)=char(1045) COLLATE CIS_NOCASE_U16_0", 0)
    api.sql(db, "SELECT count(*) FROM Parts WHERE cis_like_u16_0('%32f%',descr)", 2)
    api.sql(db, "SELECT count(*) FROM Parts WHERE cis_like_u16_0('%cafe%',descr)", 1)


def check_preview(api, lib, db):
    status = C.create_string_buffer(16)
    api.ok(api.info(db, 25, status, len(status), C.byref(S())), 'SQL_DATA_SOURCE_READ_ONLY')
    require(status.raw.decode(api.encoding).rstrip('\0') == 'Y', 'Preview is not read-only')
    comparison(api, db, True)
    for fn, width, tail in [('Tables', 5, (None,)), ('Columns', 18, ('%',)), ('TablePrivileges', 7, ())]:
        data = catalog(api, lib, db, fn, width, (None, '', '%', *tail))
        require({row[2] for row in data} == {'Parts', 'Words', 'Fragments'}, f'{fn}: {data}')
        if fn == 'TablePrivileges':
            require({row[5] for row in data} == {'SELECT'}, 'Writable preview privilege')
    search(api, db, True)
    with api.handle(3, db) as st:
        api.query(st, 'PRAGMA integrity_check')
        require(api.rows(st, 1) == [('ok',)], 'Preview integrity')
    for sql in ("INSERT INTO Parts VALUES('X','X')", "DELETE FROM Words", 'CREATE TEMP TABLE tmp(id)',
                "ATTACH ':memory:' AS other", 'PRAGMA user_version=3', 'PRAGMA data_version=1'):
        with api.handle(3, db) as st:
            rc = api.exec(st, api.inbuf(sql), -3)
            require(rc == -1, f'Preview accepted {sql}')
            code = C.c_int32()
            api.ok(api.rec(3, st, 1, C.create_string_buffer(12), C.byref(code),
                           C.create_string_buffer(1024), 512, C.byref(S())), 'Preview diagnostic')
            require(code.value == 23, f'{sql} native {code.value}, expected SQLITE_AUTH')
    api.sql(db, 'SELECT count(*) FROM Parts', len(PARTS))


def windows_preview(dm, dll, path, note, check=check_preview):
    import winreg as reg
    from test_windows_odbc import ODBC_INI, user_dsn

    api = CursorAPI(dm, 'W', False)
    with user_dsn(reg, path, dll, 0, 0, 0) as name:
        note('Temporary User DSN', name)
        with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                         reg.KEY_SET_VALUE | reg.KEY_WOW64_64KEY) as key:
            reg.SetValueEx(key, 'UnicodeSearch', 0, reg.REG_SZ, '1')
        for login in (True, False):
            # A connection string cannot disable this DSN policy.
            with api.opened(name if login else f'DSN={name};UnicodeSearch=0;', login=login) as db:
                check(api, dm, db)
            note('PASS preview catalogs, MATCH and denied writes', 'SQLConnectW' if login else 'SQLDriverConnectW')
    note('PASS temporary preview DSN cleanup')


def run(folder, note):
    parser = argparse.ArgumentParser(description=__doc__)
    if WIN:
        from test_windows_trace import verified_driver
        parser.add_argument('--package', required=True)
        dll = verified_driver(parser.parse_args().package)
        direct, dm = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        direct, dm = C.CDLL(str(dll)), C.CDLL('libodbc.so.2')
    note('Driver SHA256', sha256(dll.read_bytes()).hexdigest())
    path = folder / 'search.db'
    require(not path.exists() and str(path).isascii() and not any(c in str(path) for c in ';{}'),
            'Expected fresh database and simple ASCII path')
    options = f'Driver={{{DRIVER if WIN else dll}}};Database={path};OEMCP=0;'
    fixture(CursorAPI(direct, 'W', True), options)
    before = sha256(path.read_bytes()).hexdigest()
    count = 0
    for lib, mode, label in ((direct, 'W', 'directW'), (dm, 'W', 'managerW'), (dm, 'A', 'managerA')):
        api = CursorAPI(lib, mode, lib is direct)
        wide = mode == 'W'
        for step in (0, 1):
            note('Testing', label, 'StepAPI', step)
            with api.opened(options + f'NoCreat=1;ReadOnly=1;StepAPI={step};NoWCHAR={int(not wide)};') as db:
                comparison(api, db, False)
                search(api, db, wide)
            count += len(WORDS) + len(TRIGRAM) + 4
            note('PASS bound MATCH, SQLDescribeParam, rank and Unicode', label, 'StepAPI', step)
    if WIN:
        windows_preview(dm, dll, path, note)
    require(sha256(path.read_bytes()).hexdigest() == before, 'Search fixture changed')
    note('PASS unchanged search.db SHA256', before)
    note('PASS FTS5 search', count, 'bound executions outside preview')


if __name__ == '__main__':
    folder = ROOT / 'logs' / ('fts5-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args, flush=True)

        try:
            run(folder, report)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL FTS5 search')
            sys.exit(1)
