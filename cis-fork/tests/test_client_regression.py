"""Run the original Windows x64 application compatibility suites on disposable data."""
import argparse
from contextlib import contextmanager
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import traceback

from test_windows_odbc import DRIVER, ODBC_INST, require, user_dsn
from test_windows_unicode_preview import setting

ROOT = Path(__file__).resolve().parent
TYPES_HASH = 'e917ab7028209a24f3c58be78fc8b1a137b1574c80086adda1c93a4322b83220'
# label, script, required group count, temporary DSN profile, additional arguments
SUITES = (
    ('diagnostics', 'diagnostics', 33, 'preview', ('--allow-dm-ansi-field-length',)),
    ('translation', 'sqlnativesql', 25, None, ()),
    ('noscan', 'noscan', 29, None, ()),
    ('default-types', 'default_ctype', 67, None, ()),
    ('encoding', 'odbc', 62, None, ()),
    ('unicode', 'unicode', 4, None, ()),
    ('preview', 'unicode_preview', 6, None, ()),
    ('cis-values', 'cis_types', 21, 'preview', ()),
    ('cis-catalog', 'cis_types', 12, 'preview', ('--catalog-only',)),
    ('cis-like', 'cis_types', 4, 'preview', ('--escape-only',)),
    ('standard-like', 'cis_types', 4, 'standard', ('--escape-only', '--standard-mode')),
    ('catalog-mode', 'catalog_mode', 93, None, ()),
    ('cis-switch', 'cis_switch', 144, None, ()),
)


def installed_driver(package):
    require(sys.platform == 'win32' and C.sizeof(C.c_void_p) == 8, 'Use Windows x64 Python')
    import winreg
    require(re.fullmatch(r'(?:attr|cis)-[0-9a-f]{7,40}', package), 'Expected package folder')
    manifest = ROOT.parents[1] / 'packs' / package / 'SHA256SUMS'
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
    return dll, digest


@contextmanager
def fixture_options(profile, script, dll, work):
    if not profile:
        yield []
        return
    import winreg
    source = ROOT.parents[1] / 'acceptance' / ROOT.name / 'types.db'
    data = source.read_bytes()
    require(sha256(data).hexdigest() == TYPES_HASH, 'Wrong synthetic CIS fixture')
    path = work / 'types.db'
    with path.open('xb') as stream:
        stream.write(data)
    preview = int(profile == 'preview')
    with user_dsn(winreg, path, dll, preview, preview, preview) as name:
        setting(winreg, name, 'CatalogMode', 'Standard')
        setting(winreg, name, 'UnicodeSearch', preview)
        if script == 'diagnostics':
            yield ['--cis-dsn', name]
        else:
            yield ['--dsn', name, '--database', str(path)]
    require(path.read_bytes() == data, 'CIS fixture changed')


def check_output(text, script, digest, expected):
    lines = text.splitlines()
    require(any(line in ('DLL SHA256: ' + digest, 'SHA256: ' + digest) for line in lines),
            'Missing expected DLL hash')
    summaries = [line for line in lines if line.startswith('SUMMARY:')]
    require(summaries == [f'SUMMARY: {expected} PASS, 0 FAIL'], f'Unexpected totals {summaries}')
    require(sum(line.startswith('PASS:') for line in lines) == expected, 'Missing PASS records')
    require(not any(line.startswith(('FAIL:', 'Traceback', 'FAILED GROUPS:')) for line in lines),
            'Child reported failure')
    # The original diagnostics suite checks ANSI text, guards and same-handle
    # Unicode results before classifying a double-length discrepancy.
    count = sum(line.startswith('DM ANSI FIELD-LENGTH XFAIL:') for line in lines)
    if script == 'diagnostics':
        require(count <= 6 and f'DM ANSI FIELD-LENGTH: {count} XFAIL (verified 2x deviations)' in lines,
                'Unexpected ANSI length report')
    else:
        require(count == 0, 'Unexpected exception outside the diagnostics suite')
    return count


def run_suite(suite, folder, dll, digest):
    label, script, expected, profile, options = suite
    log = folder / (label + '.log')
    with tempfile.TemporaryDirectory(prefix='client_', dir=ROOT) as tmp:
        work = Path(tmp)
        with fixture_options(profile, script, dll, work) as extra:
            command = [sys.executable, '-B', '-u', '-X', 'utf8', str(ROOT / f'test_windows_{script}.py'),
                       '--expected-dll-sha256', digest, *options, *extra]
            with log.open('xb') as stream:
                result = subprocess.run(command, cwd=work, stdout=stream, stderr=subprocess.STDOUT,
                                        timeout=120)
    require(result.returncode == 0, f'Exit {result.returncode}, see {log.name}')
    return check_output(log.read_text(encoding='utf-8'), script, digest, expected)


def main():
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('clients-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    path = folder / 'session.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8') as log:
        def report(*items):
            print(*items, file=log, flush=True)
            print(*items, flush=True)

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--package', required=True)
        parser.add_argument('--suite', choices=[s[0] for s in SUITES],
                            help='Rerun a single suite with its original checks and group count')
        try:
            args = parser.parse_args()
            dll, digest = installed_driver(args.package)
            require(str(ROOT).isascii() and not any(c in str(ROOT) for c in ';{}'),
                    'Use an ASCII test directory without semicolons or braces')
            report('Windows build', sys.getwindowsversion().build, 'package', args.package)
            report('DLL SHA256', digest)
        except SystemExit as exc:
            if exc.code:
                report('FAIL CLIENT SETUP', 'Use --package cis-<revision>')
            return exc.code
        except Exception:
            traceback.print_exc(file=log)
            report('FAIL CLIENT SETUP')
            return 1

        failed, groups, deviations = [], 0, 0
        for suite in SUITES:
            label, _, expected, _, _ = suite
            if args.suite and label != args.suite:
                continue
            report('Running', label)
            try:
                count = run_suite(suite, folder, dll, digest)
            except Exception as exc:
                traceback.print_exc(file=log)
                report('FAIL', label, str(exc))
                failed.append(label)
            else:
                groups += expected
                deviations += count
                report('PASS', label, expected, 'groups')
                if count:
                    report('XFAIL ANSI diagnostic field length', count)
        if failed:
            report('FAIL CLIENT REGRESSION', *failed)
            return 1
        if args.suite:
            report('SUITE PASS', args.suite, groups, 'groups')
        else:
            report('FUNCTIONAL PASS', groups, 'groups', len(SUITES), 'suites')
        if not args.suite or args.suite == 'diagnostics':
            report('ANSI FIELD-LENGTH XFAIL', deviations)
        return 0


if __name__ == '__main__':
    sys.exit(main())
