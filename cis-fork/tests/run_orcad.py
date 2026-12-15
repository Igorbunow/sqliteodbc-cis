"""Interactive OrCAD comparison using two isolated User DSNs."""
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import traceback
import re

import make_orcad_unicode_fixture as fixture
from test_windows_odbc import DRIVER, ODBC_INST, ODBC_INI, ODBC, P, require, user_dsn

ROOT = Path(__file__).resolve().parent
DLL = '6d3951a139f51982bf09733029d97cbb12c589e0e6c9d651f6a9f5bf5ae3b42e'


def interview(folder, names, log):
    def ask(message):
        print(message, file=log)
        answer = input(message + '\n> ').strip()
        print('>', answer, file=log)
        if answer.startswith('!'):
            input('Закройте Capture и нажмите Enter для завершения теста. ')
            raise RuntimeError('OrCAD stopped: ' + answer)
        return answer

    while not ask('READY 12/12. Пока оставьте Capture закрытым. Введите версию OrCAD, например 25.1, и нажмите Enter.'):
        print('Укажите версию OrCAD.')
    for step, mode in enumerate(('OFF', 'ON', 'OFF')):
        action = 'Выберите ранее созданный' if step == 2 else 'Создайте новый'
        prompt = (
            f'\nЭтап {step + 1}/3 — {mode}. Сейчас запустите Capture CIS.\n'
            f'Откройте тестовую схему и Options → CIS Configuration.\n'
            f'Источник данных: {names[mode]}\n'
            f'{action} DBC: {folder / (mode + ".dbc")}\n'
            'Таблица Component. Step 3: Part_Number → PartNumber, Value → Value.\n'
            'Step 9: только Value. Откройте CIS Explorer, в Explore откройте Resistor (5 строк), затем Capacitor (1 строка).\n'
            'После проверки обеих групп, нажмите Enter. При ошибке введите ! и текст, например !ORCIS-6233.')
        while ask(prompt):
            print('Для продолжения нужен пустой Enter или ! с описанием ошибки.')
        terms = fixture.CASES[:1] if step == 2 else fixture.CASES
        for number, (term, _, _) in enumerate(terms, 1):
            question = (
                f'Поиск {number}/{len(terms)}. В CIS Explorer очистите фильтр.\n'
                f'Query → Property: Description, Compare: Contains, Value: введите «{term}» без кавычек и примените.\n'
                'Здесь в PowerShell введите найденные PartNumber, например U7-R002 или R001,R003.\n'
                'Нет строк — 0. Ошибка — ! и текст. Затем Enter.')
            while True:
                answer = ask(question)
                if answer == "0" or re.fullmatch(r"(?:U7-)?[RC][0-9]{3}(?:, *(?:U7-)?[RC][0-9]{3})*", answer, re.I):
                    break
                print("Введите номера через запятую, 0 или ! с текстом ошибки.")
        restore = 'Восстановите исходный DBC. ' if step == 2 else ''
        ask(restore + 'Полностью закройте Capture. Только после закрытия нажмите Enter.')


def run(folder, log):
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER, 0,
                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
    require(sha256(dll.read_bytes()).hexdigest() == DLL, 'Expected alpha.18 16ed1d1')
    print('DLL', DLL, file=log)
    db = folder / 'parts.db'
    fixture.create(db)
    with redirect_stdout(log):
        fixture.verify(db)
    baseline = sha256(db.read_bytes()).digest()
    o = ODBC()
    names = {}
    with ExitStack() as stack, o.handle(1) as env:
        o.ok(o.setenv(env, 200, P(3), 0), 1, env, 'ODBC3')
        for enabled, mode in enumerate(('OFF', 'ON')):
            name = stack.enter_context(user_dsn(winreg, db, dll, 1, 1, 1))
            names[mode] = name
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0,
                                winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
                for field, value in {'UnicodeSearch': str(enabled), 'ReadOnly': '1',
                                     'CatalogMode': 'Standard'}.items():
                    winreg.SetValueEx(key, field, 0, winreg.REG_SZ, value)
                with o.connection(env, name, 'SQLConnectW', None, 1, 1) as (h, _):
                    o.value(h, """SELECT "Value" FROM Component WHERE PartNumber='U7-R001'""", b'10k')
                    for term, off, on in fixture.CASES:
                        sql = ("SELECT coalesce(group_concat(PartNumber, ','), '-') FROM "
                               "(SELECT PartNumber FROM Component WHERE Description LIKE "
                               f"'%{term}%' ORDER BY PartNumber)")
                        expected = ','.join(on if enabled else off) or '-'
                        o.value(h, sql, expected.encode('ascii'))
                winreg.SetValueEx(key, 'Tracefile', 0, winreg.REG_SZ, str(folder / (mode + '.log')))
            print(mode, name, '6/6', file=log)
        interview(folder, names, log)
    with redirect_stdout(log):
        fixture.verify(db)
    require(sha256(db.read_bytes()).digest() == baseline, 'Fixture changed')
    for mode in names:
        trace = folder / (mode + '.log')
        print(mode, 'trace bytes', trace.stat().st_size if trace.exists() else 0, file=log)


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        try:
            run(folder, log)
        except BaseException:
            traceback.print_exc(file=log)
            print('FAIL', folder)
            raise SystemExit(1)
        print('DONE', file=log)
        print('DONE', folder)
