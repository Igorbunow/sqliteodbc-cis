"""Run statement regression suites on Windows x64 or a direct Linux Unicode build."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from functools import partial
from hashlib import sha256
from pathlib import Path
import sys
import traceback

import test_windows_arrays as arrays
import test_windows_cancel as cancel
import test_windows_readonly as readonly
import test_windows_timeout as timeout
from test_windows_odbc import require
from test_windows_trace import ROOT, main as fixture, verified_driver


def detached_rows():
    # All six variations restore both application descriptors before SQLFreeHandle.
    for mode in arrays.SAFE_CASES:
        arrays.implicit_dm_rows(mode)


def windows_suites(package, dll):
    def temporary(checks, **options):
        return partial(fixture, partial(checks, **options), package=package)

    return (
        ('direct', 204, partial(arrays.direct_rows, dll)),
        ('manager', 142, temporary(arrays.manager_checks)),
        ('detach', 6, detached_rows),
        ('cancel', 6, temporary(cancel.checks)),
        ('timeout', 6, temporary(timeout.checks)),
        ('dsn-timeout', 10, temporary(timeout.checks, dsn=True, interactive=False)),
        ('readonly', 13, temporary(readonly.checks, interactive=False)),
    )


def run_suite(path, expected, check):
    with path.open('x', encoding='utf-8', buffering=1) as log:
        with redirect_stdout(log), redirect_stderr(log):
            try:
                check()
            except Exception:
                traceback.print_exc()
                raise
    lines = path.read_text(encoding='utf-8').splitlines()
    passed = sum(line.startswith('PASS ') for line in lines)
    require(passed == expected, f'Expected {expected} checks, got {passed}')
    require(not any(line.startswith(('FAIL', 'Traceback')) for line in lines),
            'Unexpected failure record')
    if check is detached_rows:
        for index in (0, 1):
            require(lines.count(f'Detached ARD {index}') == expected,
                    f'Incomplete detach for statement {index}')


def run(report, folder):
    parser = argparse.ArgumentParser(description=__doc__)
    if sys.platform == 'win32':
        parser.add_argument('--package', required=True)
        package = parser.parse_args().package
        require(C.WinDLL('kernel32').GetACP() == 1251, 'Use Windows ACP 1251')
        report('Windows build', sys.getwindowsversion().build, 'package', package)
        dll = verified_driver(package)
        suites = windows_suites(package, dll)
    else:
        parser.add_argument('--library', type=Path, required=True)
        dll = parser.parse_args().library.resolve(strict=True)
        suites = (('direct', 195, partial(arrays.direct_rows, dll)),)
    report('Library SHA256', sha256(dll.read_bytes()).hexdigest())
    failed = []
    for label, expected, check in suites:
        report('Running', label)
        try:
            run_suite(folder / (label + '.log'), expected, check)
        except Exception as exc:
            report('FAIL', label, str(exc))
            failed.append(label)
        else:
            report('PASS', label, expected)
    require(not failed, 'Failed suites: ' + ', '.join(failed))
    report('PASS STATEMENT REGRESSION', sum(count for _, count, _ in suites),
           'checks in', len(suites), 'suites')


def main():
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('statements-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    path = folder / 'session.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as log:
        def report(*args):
            print(*args, file=log)
            print(*args, flush=True)

        try:
            with redirect_stderr(log):
                run(report, folder)
        except SystemExit as exc:
            if exc.code:
                report('FAIL STATEMENT REGRESSION', 'Check command arguments')
            return exc.code
        except Exception:
            traceback.print_exc(file=log)
            report('FAIL STATEMENT REGRESSION')
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
