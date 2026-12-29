"""Run the installed alpha.4 Windows clients on a real UTF-8 system profile."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import traceback

KIT = Path(__file__).resolve().parent.parent / 'cis-0ee7773'
PIN = '57fd54e9322c26496fc4452eccf6eb138930b384789009d9f88e81124671f923'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def check_kit(folder):
    manifest = (folder / 'TEST-SHA256SUMS').read_bytes()
    require(sha256(manifest).hexdigest() == PIN, 'Unexpected alpha.4 manifest')
    files = {}
    for line in manifest.decode('ascii').splitlines():
        expected, name = line.split('  ', 1)
        require(sha256((folder / name).read_bytes()).hexdigest() == expected, f'Changed {name}')
        files[name] = expected
    require({f.name for f in folder.glob('*.py')} == {n for n in files if n.endswith('.py')},
            'Unexpected alpha.4 Python inventory')
    return files


def check_probe(lines, mode, step, width):
    require(f'PASS exact DLL path, SQLLEN={width}' in lines, 'Driver or SQLLEN mismatch')
    require(f'PASS {mode} StepAPI={step}' in lines, 'Incomplete ABI probe')
    # The thread probe precedes the ACP line. The OEM probe follows it.
    positions = [i for i, line in enumerate(lines) if line.startswith('ACP=')]
    require(len(positions) == 1, 'Missing or ambiguous ACP line')
    acp = positions[0]
    require(lines[acp].startswith('ACP=65001 OEM=65001 '), 'Unexpected native code pages')
    marker = 'PASS CHAR CP65001 width=3 bound, streamed and partial'
    require(marker in lines[:acp] and marker in lines[acp+1:], 'Expected thread and OEM UTF-8 coverage')


def utf8_queries(api, db):
    """Exercise literal SQLExecDirectA input separately from parameter transport."""
    from test_international import CHAR, SAMPLES, chunks, literal, quote
    for tag, value in SAMPLES.items():
        # SQL_NTS statements cannot include a literal U+0000.
        operand = literal(value) if '\0' in value else quote(value)
        sql = f'SELECT value FROM parts WHERE tag={quote(tag)} AND value={operand} COLLATE BINARY'
        try:
            chunks(api, db, sql, value, CHAR)
        except Exception as exc:
            raise RuntimeError(f'UTF-8 SQL or chunk mismatch for {tag}') from exc
    print('PASS ManagerA UTF-8 filters and chunk reads', len(SAMPLES))


def run(folder):
    require(sys.platform == 'win32' and C.sizeof(C.c_void_p) == 8 and sys.flags.isolated
            and os.environ.get('PROCESSOR_ARCHITECTURE') == 'AMD64', 'Use Windows x64 Python with -I')
    kernel = C.windll.kernel32
    print('ACP', kernel.GetACP(), 'OEM', kernel.GetOEMCP(), 'thread', hex(kernel.GetThreadLocale()),
          'UI', hex(kernel.GetUserDefaultUILanguage()))
    require(kernel.GetACP() == kernel.GetOEMCP() == 65001, 'Expected Beta UTF-8 after restart')
    files = check_kit(KIT)
    sys.path.append(str(KIT))
    import transition_windows as kit
    import winreg
    import test_win32_abi
    import test_windows_odbc
    from test_cursor_values import CursorAPI
    from test_international import SAMPLES, profile, verify_rows
    from test_windows_international import loaded_driver, windows
    from test_windows_trace import verified_live_driver

    # Use the original transition controller's installed-state checks only.
    kit.reg, kit.abi, kit.odbc = winreg, test_win32_abi, test_windows_odbc
    root = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS'
    kit.packages(kit.ALPHA124)
    kit.state(root, kit.ALPHA124)
    dll = verified_live_driver(KIT.name)
    # Collect all process-local conversion results even if one profile fails.
    failures = []
    for arch, width in (('x64', 8), ('x86', 4)):
        name = f'{arch}/{test_win32_abi.PROBE}'
        for mode in ('intl-installed', 'strict-installed'):
            for step in ('0', '1'):
                require(kit.digest(KIT / name) == files[name], 'Changed probe')
                print('Testing', arch, mode, step)
                proc = subprocess.run([str(KIT / name), mode, step], cwd=folder, timeout=90,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                lines = proc.stdout.decode('utf-8', errors='replace').splitlines()
                print(*lines, sep='\n')
                try:
                    require(proc.returncode == 0, f'Probe exited {proc.returncode}')
                    check_probe(lines, mode, step, width)
                except RuntimeError as exc:
                    failures.append(f'{arch} {mode} StepAPI={step}: {exc}')
                    print('FAIL', failures[-1])
    print('Testing the x64 catalogue. Let the Compatibility dialogs close automatically.',
          file=sys.__stdout__, flush=True)
    windows(folder, dll)
    # The normal legacy test allows a representable subset. UTF-8 must carry every sample.
    verify_rows(folder / 'Legacy.db', SAMPLES)
    print('PASS active CHAR full UTF-8 catalogue', len(SAMPLES))
    with tempfile.TemporaryDirectory(prefix='cis-utf8-') as tmp:
        path = Path(tmp) / 'query.db'
        shutil.copyfile(folder / 'Legacy.db', path)
        api = CursorAPI(C.WinDLL('odbc32.dll'), 'A', False)
        api.encoding = 'utf-8'
        with profile(path.parent, dll, path, legacy=True) as name, api.opened(name, login=True) as db:
            loaded_driver(dll)
            utf8_queries(api, db)
        verify_rows(path, SAMPLES)
    check_kit(KIT)
    kit.state(root, kit.ALPHA124)
    require(not failures, 'Failed native checks: ' + ', '.join(failures))


def main():
    folder = KIT / 'logs' / datetime.now(timezone.utc).strftime('utf8-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir()
    path = folder / 'international.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as log, redirect_stdout(log), redirect_stderr(log):
        try:
            run(folder)
            print('PASS alpha.4 CP65001')
        except Exception:
            traceback.print_exc()
            print('FAIL alpha.4 CP65001', file=sys.__stderr__)
            raise
    print('PASS alpha.4 CP65001')


if __name__ == '__main__':
    main()
