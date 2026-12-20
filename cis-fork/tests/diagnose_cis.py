"""Compare a saved DSN, a replayed connection and Capture on disposable data."""
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import sqlite3
import sys
import traceback

from make_orcad_unicode_fixture import create
from test_windows_odbc import DRIVER, ODBC_INST, ODBC_INI, ODBC, P, require, user_dsn, textbuf
from test_windows_trace import dialog

ROOT = Path(__file__).resolve().parent


def prepare(folder, name):
    template = (ROOT / 'template.DBC').read_bytes()
    require(sha256(template).hexdigest() == '73ac9447c46bf1941cca39184d5e3d4c1a8bca38c453f6f7594d8c8bf273a6e5',
            'Unexpected DBC template')
    content, count = re.subn(b'<DSNName>CIS_TEST_[a-f0-9]+</DSNName>',
                             f'<DSNName>{name}</DSNName>'.encode(), template)
    require(count == 1, 'DBC DSN')
    (folder / 'Probe.DBC').write_bytes(content)
    for tag in 'AB':
        db = folder / (tag + '.db')
        create(db)
        with closing(sqlite3.connect(db)) as conn:
            with conn:
                conn.execute("UPDATE Component SET PartNumber=replace(PartNumber,'U7-',?)", (tag+'-',))


def policy_matrix(api, env, name, first, second, options, note):
    """Replay a stale path with independent access and path settings."""
    target = second.with_name('База B.db')
    second.rename(target)

    def rows(path):
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as conn:
            return conn.execute('SELECT * FROM Component ORDER BY PartNumber').fetchall()

    before = rows(first), rows(target)
    count = 0
    for mode in 'AW':
        for force in (0, 1):
            for advisory in (0, 1):
                for stored, explicit, hint in ((0, 0, 0), (0, 0, 1), (1, 0, 0), (0, 1, 0)):
                    options(Database=target, ForceDSNDatabase=force,
                            AdvisoryAccessMode=advisory, ReadOnly=stored)
                    # Deliberately contradict both DSN-only switches.
                    text = (f'DSN={name};Database={first};ReadOnly={explicit};'
                            f'ForceDSNDatabase={1-force};AdvisoryAccessMode={1-advisory};')
                    tag = 'B' if force else 'A'
                    ro = stored or explicit or (hint and not advisory)
                    note(mode, 'force/advisory/stored/explicit/hint', force, advisory,
                         stored, explicit, hint, 'expect', tag, 'RO' if ro else 'RW')
                    with api.handle(2, env) as h:
                        api.ok(api.setattr(h, 101, P(hint), 0), 2, h, 'Access hint')
                        rc = api.driverconnect[mode](h, None, textbuf(text, mode), -3, None, 0, None, 0)
                        api.ok(rc, 2, h, 'Replay', (0, 1))
                        try:
                            flag = C.create_string_buffer(8)
                            api.ok(api.info['A'](h, 25, flag, 8, None), 2, h, 'Read-only info')
                            require(flag.value == (b'Y' if ro else b'N'), 'Wrong reported access')
                            api.value(h, 'SELECT min(PartNumber) FROM Component', (tag+'-C001').encode())
                            api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Manual commit')
                            try:
                                key = f"WHERE PartNumber='{tag}-R001'"
                                sql = "UPDATE Component SET Value='47k' " + key
                                with api.handle(3, h) as st:
                                    rc = api.direct[mode](st, textbuf(sql, mode), -3)
                                    api.ok(rc, 3, st, 'Write', (-1,) if ro else (0,))
                                    if ro:
                                        note('Denied', api.diagnostics(3, st))
                                api.value(h, 'SELECT Value FROM Component ' + key, b'10k' if ro else b'47k')
                            finally:
                                api.ok(api.endtran(2, h, 1), 2, h, 'Rollback')
                        finally:
                            api.ok(api.disconnect(h), 2, h, 'Disconnect')
                    count += 1
        missing = first.with_name('missing.db')
        for path in ('', str(missing)):
            options(Database=path, NoCreat=1, ForceDSNDatabase=1, ReadOnly=0)
            with api.handle(2, env) as h:
                text = f'DSN={name};Database={first};'
                rc = api.driverconnect[mode](h, None, textbuf(text, mode), -3, None, 0, None, 0)
                if rc in (0, 1):
                    api.disconnect(h)
                require(rc == -1 and not missing.exists(), 'Unexpected fallback or creation')
                note(mode, 'Missing path rejected', api.diagnostics(2, h))
                count += 1
    require((rows(first), rows(target)) == before, 'Unexpected persistent changes')
    note('PASS CIS POLICIES', count)


def paired_writes(api, env, name, first, second, options, note):
    """Keep A open while new connections replay its completed string against B."""
    def snapshot(path):
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity')
            return tuple(db.execute(f'SELECT * FROM {table} ORDER BY 1').fetchall()
                         for table in ('Component', 'TMPPRTS'))

    def execute(h, sql, *values, duplicate=False):
        with api.handle(3, h) as st:
            api.ok(api.prepare['A'](st, sql.encode('ascii'), -3), 3, st, 'Prepare')
            buffers = []
            for i, value in enumerate(values, 1):
                raw = value.encode('utf-16le')
                buf, size = C.create_string_buffer(raw + b'\0\0'), C.c_ssize_t(len(raw))
                buffers.append((buf, size))
                api.ok(api.param(st, i, 1, -8, -9, 128, 0, buf, C.sizeof(buf),
                                 C.byref(size)), 3, st, 'Bind text')
            rc = api.execute(st)
            if duplicate:
                diag = api.diagnostics(3, st)
                note('Duplicate key', diag)
                require(rc == -1 and any(x[0] == '23000' for x in diag), 'Expected 23000')
            else:
                api.ok(rc, 3, st, 'Execute')

    def transaction(h, action, rollback=False):
        api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Manual commit')
        try:
            action()
        except Exception:
            api.endtran(2, h, 1)
            raise
        api.ok(api.endtran(2, h, int(rollback)), 2, h, 'End transaction')

    options(ForceDSNDatabase=1, AdvisoryAccessMode=1)
    a, b = snapshot(first), snapshot(second)
    part = ('TMP-901', 'Resistor', 'R', 'RES_0603', '47k', "Резистор 'Ёж'", 'проверка Ω')
    link = (part[0], None, 'CIS test', '2026-12-17')
    insert = 'INSERT INTO Component VALUES (?,?,?,?,?,?,?)'
    marker = 'SELECT min(PartNumber) FROM Component'
    with api.connection(env, name, 'SQLDriverConnectW', None, 1, 1) as (old, replay):
        require(str(first) in replay, 'Expected completed A path')
        options(Database=second)
        for phase in ('rollback', 'commit', 'edit', 'delete'):
            note('Start', phase)
            with api.connection(env, name, 'SQLDriverConnectW', None, 1, 1, replay) as (h, result):
                require(str(second) in result, 'Completed path did not follow DSN')
                api.value(old, marker, b'A-C001')
                api.value(h, marker, b'B-C001')

                def change():
                    if phase in ('rollback', 'commit'):
                        execute(h, insert, *part)
                        execute(h, 'INSERT INTO TMPPRTS VALUES (?,NULL,?,?)', link[0], *link[2:])
                        api.value(h, 'SELECT count(*) FROM Component JOIN TMPPRTS ON PartNumber=TMPPRTNO', b'1')
                        if phase == 'rollback':
                            execute(h, insert, *part, duplicate=True)
                    elif phase == 'edit':
                        execute(h, 'UPDATE Component SET Value=? WHERE PartNumber=?', '68k', part[0])
                    else:
                        execute(h, 'DELETE FROM TMPPRTS WHERE TMPPRTNO=?', part[0])
                        execute(h, 'DELETE FROM Component WHERE PartNumber=?', part[0])

                transaction(h, change, phase == 'rollback')
            expected = b
            if phase in ('commit', 'edit'):
                row = part if phase == 'commit' else part[:4] + ('68k',) + part[5:]
                expected = (b[0] + [row], [link])
            require(snapshot(second) == expected, 'Unexpected B contents after ' + phase)
            require(snapshot(first) == a, 'Unexpected changes in A')
            note('PASS', phase)
    note('PASS CIS PAIRS')


def run(folder, log):
    import winreg as reg

    def note(*args):
        print(*args, flush=True)
        print(*args, file=log, flush=True)

    def ask(message):
        note(message)
        reply = input('> ').strip()
        print('>', reply, file=log, flush=True)
        if reply == '!':
            raise RuntimeError('Stopped by operator')
        return reply

    with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + chr(92) + DRIVER) as installed:
        dll = Path(reg.QueryValueEx(installed, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    note('DLL SHA256', digest)
    require(digest + '  sqlite3odbc-cis.dll' in
            (ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS').read_text().splitlines(),
            'Wrong installed DLL')
    api = ODBC()
    first, second = folder / 'A.db', folder / 'B.db'
    dbc = folder / 'Probe.DBC'
    with api.handle(1) as env, user_dsn(reg, first, dll, 1, 1, 1) as name:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC version')
        prepare(folder, name)
        key = ODBC_INI + chr(92) + name

        def options(**values):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, key, 0, reg.KEY_SET_VALUE) as profile:
                for k, value in values.items():
                    reg.SetValueEx(profile, k, 0, reg.REG_SZ, str(value))

        def profile(expected):
            with reg.OpenKey(reg.HKEY_CURRENT_USER, key) as handle:
                saved = Path(reg.QueryValueEx(handle, 'Database')[0])
                note('Saved Database', saved)
                for field in ('ReadOnly', 'UnicodeSearch', 'Tracefile'):
                    note(field, reg.QueryValueEx(handle, field)[0])
            require(expected.samefile(saved), 'Database change not saved by setup')

        def probe(tag, replay=None):
            with api.connection(env, name, 'SQLDriverConnectW', None, 1, 1, replay) as (h, result):
                api.value(h, 'SELECT min(PartNumber) FROM Component', (tag+'-C001').encode())
                flag = C.create_string_buffer(8)
                api.ok(api.info['A'](h, 25, flag, 8, None), 2, h, 'Read-only info')
                note('ODBC marker', tag, 'replay', bool(replay), 'SQL_DATA_SOURCE_READ_ONLY', flag.value)
                if not replay:
                    require(flag.value == b'N', 'Unexpected read-only DSN')
                    with api.handle(3, h) as st:
                        api.exec(st, 'UPDATE Component SET "Value"="Value" WHERE PartNumber LIKE \'%-R001\'')
                    note('PASS test update', tag)
                return result

        def access(route, readonly, extra=''):
            with api.handle(2, env) as h:
                api.ok(api.setattr(h, 101, P(1), 0), 2, h, 'SQL_MODE_READ_ONLY')
                mode = route[-1]
                if route.startswith('SQLDriver'):
                    out = C.create_unicode_buffer(4096) if mode == 'W' else C.create_string_buffer(4096)
                    rc = api.driverconnect[mode](h, None, textbuf(f'DSN={name};{extra}', mode),
                                                 -3, out, len(out), None, 0)
                else:
                    rc = api.connect[mode](h, textbuf(name, mode), -3, None, 0, None, 0)
                api.ok(rc, 2, h, route, (0, 1))
                try:
                    flag = C.create_string_buffer(8)
                    api.ok(api.info['A'](h, 25, flag, 8, None), 2, h, 'Read-only info')
                    note(route, extra, 'SQL_MODE_READ_ONLY →', flag.value)
                    require(flag.value == (b'Y' if readonly else b'N'), 'Wrong access')
                    if route.startswith('SQLDriver'):
                        result = out.value if mode == 'W' else out.value.decode('cp1251')
                        require(f'ReadOnly={int(readonly)};' in result, 'Wrong completed access')
                    with api.handle(3, h) as st:
                        sql = """UPDATE Component SET "Value"="Value" WHERE PartNumber='A-R001'"""
                        rc = api.direct['W'](st, textbuf(sql, 'W'), -3)
                        api.ok(rc, 3, st, 'Write policy', (-1,) if readonly else (0,))
                finally:
                    api.ok(api.disconnect(h), 2, h, 'Disconnect')

        def capture(tag):
            trace = folder / ('capture-' + tag + '.log')
            options(Tracefile=trace)
            note('DSN', name, 'DBC', dbc)
            ask(f'Этап {tag}. Запустите Capture CIS 25.1, откройте тестовую схему. Options → CIS Configuration → выберите {dbc}. В CIS Explorer → Explore → Resistor введите здесь номер первой детали, например {tag}-R001. Если ошибка, напишите её текст.')
            if tag == 'B':
                ask('Повторите вашу команду редактирования на тестовой детали. Измените Value на 12k. Введите название команды и результат или код ошибки.')
                ask('Повторите создание тестовой детали (оставьте автоматический номер, Description TEST-900, Value 33k). Введите результат или ошибку. Сохраните скриншот в папку с Probe.DBC.')
                note('Верните прежний DBC в настройках тестовой схемы.')
            ask('Полностью закройте Capture, затем нажмите Enter. Для остановки после закрытия введите !')
            note('Trace bytes', trace.stat().st_size if trace.exists() else 0)
            for db in (first, second):
                with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as conn:
                    note(db.name, 'rows, edited, added', conn.execute(
                        """SELECT count(*), sum(PartNumber GLOB '[AB]-R00[1-5]' AND "Value"='12k'), sum(Description='TEST-900' AND "Value"='33k') FROM Component""").fetchone())

        options(ReadOnly=0, UnicodeSearch=0, CatalogMode='Standard', Tracefile=folder / 'baseline.log')
        profile(first)
        if sys.argv[1:] == ["--pairs"]:
            paired_writes(api, env, name, first, second, options, note)
            return
        if sys.argv[1:] == ["--policies"]:
            policy_matrix(api, env, name, first, second, options, note)
            return
        if sys.argv[1:] == ['--update-only']:
            options(ForceDSNDatabase=1, AdvisoryAccessMode=1)

            def snapshot(db):
                with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as conn:
                    return dict(conn.execute('SELECT PartNumber, "Value" FROM Component'))

            initial, expected = snapshot(first), snapshot(second)
            require(expected['B-R001'] == '10k', 'Initial value')
            original = probe('A')
            options(Database=second)
            for end, value in ((1, '11k'), (0, '12k')):
                with api.handle(2, env) as h:
                    api.ok(api.setattr(h, 101, P(1), 0), 2, h, 'Read-only hint')
                    rc = api.driverconnect['W'](h, None, textbuf(original, 'W'), -3, None, 0, None, 0)
                    api.ok(rc, 2, h, 'Replay A', (0, 1))
                    try:
                        api.value(h, 'SELECT min(PartNumber) FROM Component', b'B-C001')
                        api.ok(api.setattr(h, 102, P(0), 0), 2, h, 'Manual commit')
                        try:
                            query = """SELECT "Value" FROM Component WHERE PartNumber='B-R001'"""
                            with api.handle(3, h) as st:
                                api.exec(st, f"""UPDATE Component SET "Value"='{value}' WHERE PartNumber='B-R001'""")
                            api.value(h, query, value.encode())
                        except Exception:
                            api.endtran(2, h, 1)
                            raise
                        api.ok(api.endtran(2, h, end), 2, h, 'End transaction')
                    finally:
                        api.ok(api.disconnect(h), 2, h, 'Disconnect')
                if not end:
                    expected['B-R001'] = value
                require(snapshot(first) == initial and snapshot(second) == expected, 'On-disk mismatch')
                note('PASS', 'rollback' if end else 'commit', expected['B-R001'])
            note('PASS CIS UPDATE')
            return
        access('SQLDriverConnectW', True)
        access('SQLDriverConnectW', True, 'AdvisoryAccessMode=1;')
        dialog(name, 'Compatibility → OrCAD CIS → Да. Проверьте три нижних флажка и нажмите OK.', True, 'CIS 25.1')
        def check_policies():
            with reg.OpenKey(reg.HKEY_CURRENT_USER, key) as handle:
                for field in ('ForceDSNDatabase', 'AdvisoryAccessMode', 'IgnoreConnectionReadOnly'):
                    require(reg.QueryValueEx(handle, field)[0] == '1', field)
                    note(field, 'enabled')
        check_policies()
        for route in ('SQLConnectA', 'SQLConnectW', 'SQLDriverConnectA', 'SQLDriverConnectW'):
            access(route, False)
        access('SQLDriverConnectW', False, 'ReadOnly=1;')
        options(IgnoreConnectionReadOnly=0)
        access('SQLDriverConnectW', True, 'ReadOnly=1;IgnoreConnectionReadOnly=1;')
        options(IgnoreConnectionReadOnly=1, ReadOnly=1)
        access('SQLDriverConnectW', True, 'ReadOnly=0;')
        options(ReadOnly=0, UnicodeSearch=1)
        access('SQLConnectW', True)
        options(UnicodeSearch=0)
        original = probe('A')
        require('database=' in original.lower(), 'Missing completed path')
        capture('A')
        options(Tracefile=folder / 'baseline.log')
        message = f'На вкладке General нажмите Browse, выберите B.db рядом с A.db и нажмите Открыть, затем OK. Остальные поля не меняйте. Файл: {second}'
        note(message)
        dialog(name, message, True, 'CIS 25.1 A → B')
        profile(second)
        probe('B')
        check_policies()
        probe('B', original)
        options(ForceDSNDatabase=0)
        probe('A', original)
        options(ForceDSNDatabase=1)
        capture('B')
        note('DONE CIS 25.1 — результаты требуют проверки')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        try:
            run(folder, log)
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            print('STOP CIS — см. session.log')
            sys.exit(1)
