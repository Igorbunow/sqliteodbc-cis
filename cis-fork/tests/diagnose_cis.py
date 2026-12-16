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

        def capture(tag):
            trace = folder / ('capture-' + tag + '.log')
            options(Tracefile=trace)
            note('DSN', name, 'DBC', dbc)
            ask(f'Этап {tag}. Запустите Capture CIS 25.1, откройте тестовую схему. Options → CIS Configuration → выберите {dbc}. В CIS Explorer → Explore → Resistor введите здесь номер первой детали, например {tag}-R001. Если ошибка, напишите её текст.')
            if tag == 'B':
                ask('Повторите вашу команду редактирования на тестовой детали. Измените Value на 12k. Введите название команды и результат или код ошибки.')
                ask('Повторите создание тестовой детали (если доступно, номер TEST-900, Value 33k). Введите результат или ошибку. Сохраните скриншот в папку с Probe.DBC.')
                note('Верните прежний DBC в настройках тестовой схемы.')
            ask('Полностью закройте Capture, затем нажмите Enter. Для остановки после закрытия введите !')
            note('Trace bytes', trace.stat().st_size if trace.exists() else 0)
            for db in (first, second):
                with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as conn:
                    note(db.name, 'rows, edited, added', conn.execute(
                        """SELECT count(*), sum("Value"='12k'), sum(PartNumber='TEST-900') FROM Component""").fetchone())

        options(ReadOnly=0, UnicodeSearch=0, CatalogMode='Standard', Tracefile=folder / 'baseline.log')
        profile(first)
        original = probe('A')
        require('database=' in original.lower(), 'Missing completed path')
        capture('A')
        options(Tracefile=folder / 'baseline.log')
        message = f'На вкладке General нажмите Browse, выберите B.db рядом с A.db и нажмите Открыть, затем OK. Остальные поля не меняйте. Файл: {second}'
        note(message)
        dialog(name, message, True, 'CIS 25.1 A → B')
        profile(second)
        probe('B')
        try:
            probe('A', original)
        except (AssertionError, RuntimeError):
            traceback.print_exc(file=log)
            note('Replay differed from expectation. Continue Capture B.')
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
