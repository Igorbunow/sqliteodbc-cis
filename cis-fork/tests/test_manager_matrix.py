"""Collect the API inventory, compatibility and cancellation results in one run."""
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    path = logs / datetime.now(timezone.utc).strftime('matrix-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8') as log:
        def report(*items):
            print(*items, file=log, flush=True)
            print(*items, flush=True)

        windows = sys.platform == 'win32'
        if len(sys.argv) != (1 if windows else 2):
            report('Expected no arguments on Windows or a Unicode library path on Linux')
            return 1
        if windows:
            report('Windows build', sys.getwindowsversion().build, 'package', ROOT.name)
        args = [] if windows else [str(Path(sys.argv[1]).resolve())]
        cases = [('test_odbc_inventory.py', args), ('test_odbc38_compat.py', args)]
        if windows:
            cases.append(('test_async_isolation.py', ['--package', ROOT.name]))
        failures = []
        for script, options in cases:
            report('Running', script)
            try:
                result = subprocess.run([sys.executable, '-u', '-X', 'utf8', str(ROOT / script),
                                         *options], stdout=log, stderr=subprocess.STDOUT)
            except OSError as exc:
                report('FAIL', script, exc)
                failures.append(script)
                continue
            if result.returncode:
                report('PARTIAL' if script == 'test_async_isolation.py' and result.returncode == 2 else 'FAIL',
                       script, result.returncode)
                failures.append(script)
            else:
                report('PASS', script)
        if failures:
            report('INCOMPLETE', *failures)
            return 1
        report('PASS WINDOWS ODBC MATRIX' if windows else 'PASS LINUX ODBC BASELINE')
        return 0


if __name__ == '__main__':
    sys.exit(main())
