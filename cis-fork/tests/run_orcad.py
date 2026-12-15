"""Interactive OrCAD comparison using two isolated User DSNs."""
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import traceback

import make_orcad_unicode_fixture as fixture
from test_windows_odbc import DRIVER, ODBC_INST, ODBC_INI, ODBC, P, require, user_dsn

ROOT = Path(__file__).resolve().parent
DLL = '6d3951a139f51982bf09733029d97cbb12c589e0e6c9d651f6a9f5bf5ae3b42e'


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
        print('READY 12/12', folder, names)
        print('OrCAD', input('Версия OrCAD: '), file=log)
        for step, mode in enumerate(('OFF', 'ON', 'OFF')):
            print(mode, names[mode], folder / (mode + '.dbc'))
            print(mode, names[mode], file=log)
            terms = fixture.CASES[:1] if step == 2 else fixture.CASES
            for term, _, _ in terms:
                answer = input(term + ' (номера, 0 или !ошибка): ').strip()
                while not answer:
                    answer = input('Введите номера, 0 или !ошибка: ').strip()
                print(term, answer, file=log)
                if answer.startswith('!'):
                    input('Закройте Capture и нажмите Enter для завершения. ')
                    raise RuntimeError('OrCAD stopped: ' + answer)
            input('Закройте OrCAD и нажмите Enter. ')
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
