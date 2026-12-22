"""Interactive recovery check on the dedicated Windows x64 acceptance station."""
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import traceback

from install_cis_acceptance import registration, snapshot, verify_connection
from test_cis_replay import fixture, check_database
from test_windows_odbc import ODBC_INI, require, user_dsn

ROOT = Path(__file__).resolve().parent
STEPS = (
    ('Check', ''),
    ('RemoveRC', 'Удалите {target} через Uninstall и Close.'),
    ('Cancel', 'На первой странице установки {target} нажмите Cancel и подтвердите отмену.'),
    ('Restore', 'Установите {previous} только с драйвером. Снимите три дополнительных флажка.'),
    ('RemoveAlpha', 'Удалите {previous} через Uninstall и Close.'),
    ('Reinstall', 'Установите {target} со всеми тремя дополнительными компонентами.'),
)


def wizard(step, folder, note, alpha7):
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    cmd = [str(shell), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
           str(ROOT / 'Test-CisRecovery.ps1'), '-Step', step]
    if alpha7:
        cmd.append('-Alpha7')
    with (folder / (step + '.log')).open('xb') as output:
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
            for line in child.stdout:
                output.write(line)
                print(line.decode('oem', errors='replace').rstrip(), flush=True)
        require(child.returncode == 0, f'{step} failed. See {output.name}')
    note('PASS', step)


def run(reg, folder, note, alpha7):
    target, previous = ('alpha.7', 'alpha.6') if alpha7 else ('RC1', 'alpha.376')
    note('Recovery', target, 'via', previous)
    dll = registration(reg)
    require(dll and dll.is_file(), f'Expected installed {target}')
    db = folder / 'Control.db'
    fixture(db, 'UPGRADE')
    original = sha256(db.read_bytes()).digest()
    with user_dsn(reg, db, dll, 1, 1, 1) as name:
        note('Temporary User DSN', name)
        with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0, reg.KEY_SET_VALUE) as key:
            reg.SetValueEx(key, 'ReadOnly', 0, reg.REG_SZ, '1')
        before = snapshot(reg, name)
        for step, instruction in STEPS:
            note('Stage', step, instruction.format(target=target, previous=previous))
            if instruction:
                require(input('Enter = открыть мастер, ! = остановиться: ') == '', 'Stopped by operator')
            wizard(step, folder, note, alpha7)
            require(snapshot(reg, name) == before, 'Test DSN changed')
            if step in ('Check', 'Restore', 'Reinstall'):
                # Do not hold a driver DLL across the next uninstall.
                subprocess.run([sys.executable, '-X', 'utf8', str(Path(__file__).resolve()),
                                '--connect', name], check=True)
                note('PASS SQLConnectW and SQLDriverConnectA read-only', step)
            check_database(db, [('UPGRADE', '10k')])
            require(sha256(db.read_bytes()).digest() == original, 'Control database changed')
            note('PASS DSN and database unchanged', step)
    note('PASS temporary DSN cleanup')
    note(f'PASS CIS {target} recovery')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'session.log', flush=True)
    with (folder / 'session.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*values):
            print(*values, file=log)
            print(*values, flush=True)

        try:
            require(sys.platform == 'win32' and sys.maxsize > 2**32, 'Use Windows x64 Python')
            import winreg
            if len(sys.argv) == 3 and sys.argv[1] == '--connect' and sys.argv[2].startswith('CIS_TEST_'):
                verify_connection(sys.argv[2])
                report('PASS connection', sys.argv[2])
            else:
                require(sys.argv[1:] in ([], ['--alpha7']), 'Unexpected arguments')
                run(winreg, folder, report, alpha7=sys.argv[1:] == ['--alpha7'])
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL recovery. See', folder / 'session.log')
            sys.exit(1)
