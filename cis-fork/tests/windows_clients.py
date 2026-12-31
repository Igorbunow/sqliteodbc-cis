"""Check the installed Windows drivers with two isolated, portable clients. Never run setup."""
import argparse
from contextlib import closing
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import traceback
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ARCHES = {'x64': (64, 'amd64', 'win_amd64'), 'x86': (32, 'win32', 'win32')}
DLL = 'sqlite3odbc-cis.dll'
DRIVER = 'SQLite3 ODBC Driver (CIS fork)'
PROBES = {
    'baseline': [],
    'memory': ['--issue-zip'],
    'file': ['--self-test', '--issue-zip'],
    'step': ['--self-test', '--step-api', '--issue-zip'],
    'revision': ['--self-test', '--issue-zip', '--expect-revision', '0'*40],
    'invalid': ['--issue-zip', '--unknown-option', 'CIS_PRIVATE_MARKER'],
    'keys': [],
}
FLAGS = ['-I', '-B', '-X', 'utf8', '-u']


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(pin):
    data = (HERE / 'clients.json').read_bytes()
    check(sha256(data).hexdigest() == pin, 'Client manifest changed. Use the matching kit and command.')
    plan = json.loads(data)
    expected_files = set(plan['files']) | {'clients.json'}
    actual = {p.relative_to(HERE).as_posix() for p in HERE.iterdir() if p.name not in ('logs', 'deps')}
    actual.update(p.relative_to(HERE).as_posix() for p in (HERE / 'deps').iterdir())
    check(actual == expected_files,
          f'Kit inventory mismatch. Missing {sorted(expected_files - actual)}. Additional {sorted(actual - expected_files)}.')
    for name, expected in plan['files'].items():
        check(digest(HERE / name) == expected, f'Changed kit file {name}. Restore the verified copy.')
    return plan


def installation(plan):
    import winreg
    import windows_pair as pair

    record = plan['driver']
    root = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS'
    package = HERE.parents[1] / 'packs' / pair.tag(record)
    check(pair.observed(package, record['manifest'], root, record.get('receipt')) == record,
          'Package or installation changed. Leave the installation intact and report the mismatch.')
    for arch, view in [('x64', winreg.KEY_WOW64_64KEY), ('x86', winreg.KEY_WOW64_32KEY)]:
        key = 'SOFTWARE\\ODBC\\ODBCINST.INI\\' + DRIVER
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_READ | view) as handle:
            for field in ('Driver', 'Setup'):
                path, kind = winreg.QueryValueEx(handle, field)
                check(kind == winreg.REG_SZ and (root / arch / DLL).samefile(path),
                      f'Unexpected {arch} {field} registration. Do not reinstall.')
    return root


def runtime(folder, arch):
    _, cpu, platform = ARCHES[arch]
    deps = HERE / 'deps'
    with ZipFile(deps / f'python-3.12.10-embed-{cpu}.zip') as z:
        z.extractall(folder)
    with ZipFile(deps / f'pyodbc-5.5.0-cp312-cp312-{platform}.whl') as z:
        for name in z.namelist():
            if name.endswith(('.pyd', '.dll')):
                with (folder / Path(name).name).open('xb') as out:
                    out.write(z.read(name))
    return folder / 'python.exe'


def probe(case):
    import pyodbc
    import odbc_probe
    check(Path(pyodbc.__file__).resolve().parent.samefile(Path(sys.executable).parent)
          and pyodbc.version == '5.5.0', 'Wrong private provider')
    if case != 'keys':
        return odbc_probe.main(PROBES[case])
    pyodbc.pooling = False
    cs = f'Driver={{{DRIVER}}};Database=:memory:;NoWCHAR=0;CatalogMode=Standard;StepAPI=0;'
    with closing(pyodbc.connect(cs, autocommit=True, timeout=5)) as db:
        with closing(db.cursor()) as cur:
            cur.execute('CREATE TABLE Probe(id INTEGER PRIMARY KEY, label VARCHAR(80), code BIGINT)')
        passed = 0
        for catalog in (None, ''):
            for schema in (None, ''):
                opts = dict(catalog=catalog, schema=schema)
                with closing(db.cursor()) as cur:
                    try:
                        rows = cur.primaryKeys(table='Probe', **{k: v for k, v in opts.items() if v is not None})
                        ok = [r.column_name for r in rows] == ['id']
                    except pyodbc.Error as error:
                        print('OPEN primary key', opts, error.args[0])
                    else:
                        print('PASS primary key' if ok else 'OPEN primary key', opts)
                        passed += int(ok)
        check(passed == 4, 'Primary key control failed')
    return 0


def validate(case, result, folder, out, record, bits, reports):
    text = result.stdout
    check('CIS_PRIVATE_MARKER' not in text + result.stderr, 'Private marker in output')
    if case == 'keys':
        check(result.returncode == 0 and text.count('PASS primary key ') == 4, 'Primary key control failed')
        return
    doc = json.loads(text)
    check(doc['process_bits'] == bits, 'Unexpected client bitness')
    expected = {'invalid': 2, 'revision': 1}.get(case, 0)
    if case in ('baseline', 'invalid'):
        check(not list(folder.glob('*.zip')), 'Unexpected archive')
    else:
        archive, = folder.glob('*.zip')
        with ZipFile(archive) as z:
            check(z.namelist() == ['report.json', 'summary.txt'] and not z.comment and
                  all(not f.extra and not f.comment and f.date_time == (1980, 1, 1, 0, 0, 0)
                      for f in z.infolist()), 'Unexpected ZIP content or metadata')
            check(z.read('report.json').decode() == text, 'JSON differs from console')
            summary = z.read('summary.txt').decode()
            check(('PASS' if doc['ok'] else 'FAIL') in summary, 'Summary verdict mismatch')
            forbidden = ('cis_private_marker', 'private.log', 'pwd=', 'uid=', 'dsn=', 'select ',
                         '.dll', ':\\', 'traceback', DRIVER.lower(), str(folder).lower())
            check(not any(token in (text + summary).lower() for token in forbidden), 'Private data in ZIP')
        copy = out / (case + '.zip')
        shutil.copyfile(archive, copy)
        check(digest(archive) == digest(copy), 'ZIP copy mismatch')
    check(result.returncode == expected and doc['ok'] is (expected == 0),
          f"Unexpected probe result, SQLSTATE {doc.get('sqlstate', 'unavailable')}. Check {case}.log.")
    if case == 'invalid':
        check('connected' not in doc, 'Invalid argument reached ODBC')
        return
    check(doc['connected'] and doc['package_version'] == record['version'] and
          doc['revision'] == record['commit'] and doc['provider_version'] == '5.5.0', 'Wrong loaded build')
    major, minor, patch = map(int, record['version'].split('-')[0].split('.'))
    check(doc['driver_version'] == f'{major:02d}.{minor:02d}.{patch:04d}', 'SQL_DRIVER_VER mismatch')
    if case == 'revision':
        check(doc['revision_matches'] is False and 'cleanup' not in doc, 'Late revision rejection')
        return
    check(doc['step_api_requested'] is (case == 'step'), 'Wrong StepAPI')
    if case == 'memory':
        check(doc == reports['baseline'], 'Opt-in ZIP changed the report')
    if case in ('file', 'step'):
        check(all(doc[k] for k in ('catalog', 'unicode', 'bigint_exact', 'commit', 'updated',
                                   'rollback', 'cleanup')), 'Incomplete file probe')
    reports[case] = doc


def ansi(case):
    # Only the three ANSI manager sweeps. Never release a shared descriptor here.
    from test_windows_diagnostics import API, run_group
    from test_diagnostics_ard import diagnostics
    import test_sqlite_errors as errors
    manager = C.WinDLL('odbc32.dll')
    reports = []
    api = API(manager, 'A', False, wide_peer=API(manager, 'W', False), ansi_field_reports=reports)
    for version in (2, 3, 380):
        if case == 'basic':
            if version != 380:
                run_group(api, version, ':memory:', lambda label, test: test())
        elif case == 'retry':
            diagnostics(manager, 'manager-A', version, reports)
        else:
            for step in (0, 1):
                label = f'manager-A-{version}-step{step}'
                print('START', label)
                errors.group(api, manager, DRIVER, version, step, Path.cwd() / (label + '.db'), False)
                print('PASS', label)
    print('Completed ANSI checks', case, len(reports))


def signature(text):
    # Bind each full A/W comparison to its StepAPI group, including repeated messages.
    group = ''
    entries = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith('START '):
            group = line if line.startswith('START manager-A-') else ''
        if line.startswith('DM ANSI FIELD-LENGTH XFAIL: '):
            # Errors report SQLSTATE before the comparison. Retries report it after.
            context = [group, line]
            if i and lines[i-1].startswith('RECORD '):
                context.append(lines[i-1])
            if i+1 < len(lines) and lines[i+1].startswith('RETRY Driver Manager '):
                context.append(lines[i+1])
            entries.append(sha256('\n'.join(context).encode()).hexdigest())
    return entries


def differences(reference, observed):
    from itertools import zip_longest
    return [i for i, pair in enumerate(zip_longest(reference, observed), 1) if pair[0] != pair[1]]


def worker(case, arch, dll, expected):
    import windows_metadata as matrix
    check(struct.calcsize('P') * 8 == ARCHES[arch][0], 'Wrong portable process architecture')
    matrix.verify_dll(dll, expected, True)
    if case in PROBES:
        return probe(case)
    if case == 'options':
        import test_metadata_options
        sys.argv = ['test_metadata_options.py', '--library', str(dll)]
        test_metadata_options.main()
    elif case in ('dialogs', 'copy'):
        import test_windows_compatibility
        test_windows_compatibility.exercise(Path.cwd(), dll, network=True, copy=case == 'copy')
    else:
        ansi(case)
    return 0


def explain(error):
    path = getattr(error, 'filename', None) or 'see the run log'
    if getattr(error, 'winerror', None) in (32, 33):
        return f'File in use ({path}). Save work, close the client or viewer using it, then retry.'
    if isinstance(error, PermissionError):
        return f'Access denied ({path}). Check read and write permissions before retrying.'
    if isinstance(error, subprocess.TimeoutExpired):
        return 'Timed out. Check the child log and close only the test dialog if still open.'
    return str(error) or type(error).__name__


def execute(case, python, arch, dll, plan, out, reports):
    record = plan['driver']
    sha = record['installed'][arch + '/' + DLL]
    env = os.environ.copy()
    with TemporaryDirectory(dir=out) as tmp:
        folder = Path(tmp)
        env.update(TMP=tmp, TEMP=tmp, TMPDIR=tmp)
        cmd = [python, *FLAGS]
        if case == 'matrix':
            cmd += [HERE / 'windows_metadata.py', '--dll', dll, '--sha256', sha]
        else:
            cmd += [HERE / 'windows_clients.py', '--worker', case, arch, dll, sha]
        if case in PROBES:
            (folder / 'private.log').write_text('CIS_PRIVATE_MARKER')
        path = out / (case + '.log')
        with path.open('x', encoding='utf-8') as stream:
            try:
                p = subprocess.run(cmd, env=env, cwd=folder, capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', timeout=1500 if case == 'matrix' else 120)
            except subprocess.TimeoutExpired as error:
                stream.write((error.stdout or b'').decode('utf-8', 'replace'))
                stream.write((error.stderr or b'').decode('utf-8', 'replace'))
                raise
            print('Exit', p.returncode, file=stream)
            stream.write(p.stdout + p.stderr)
        if case in PROBES:
            validate(case, p, folder, out, record, ARCHES[arch][0], reports)
            return
        if p.returncode and case == 'matrix':
            summary = [line for line in p.stdout.splitlines() if line.startswith('METADATA ')]
            raise RuntimeError((summary[-1] if summary else 'Matrix stopped') + '. See matrix.log.')
        check(p.returncode == 0, f'{case} returned {p.returncode}. See {path.name}.')
        if case == 'matrix':
            check('METADATA PASS pass=384 open=0 incomplete=0 total=384' in p.stdout
                  and p.stdout.count('CLEANUP OK') == 48, 'Incomplete metadata matrix')
        elif case == 'options':
            check(all('PASS metadata ' + route in p.stdout for route in ('directW', 'managerW', 'managerA')),
                  'Incomplete metadata options')
        elif case in ('copy', 'dialogs'):
            check('PASS Network preset saved and reopened with ReadOnly' in p.stdout and
                  (case != 'copy' or 'PASS Unicode clipboard' in p.stdout), 'Incomplete dialog test')
        elif case in plan['ansi']:
            current = signature(p.stdout)
            changed = differences(plan['ansi'][case], current)
            check(not changed, f'ANSI differences at {case} positions {changed}. Review {path.name}.')


def session(elevated):
    return ('WARNING Elevated session accepted. All checks will run.' if elevated else
            'Non-elevated session. All checks will run.')


def run(args, folder, stream):
    def log(*fields):
        print(*fields, file=stream, flush=True)
        print(*fields, flush=True)

    def failure(name, error):
        log('OPEN', name, explain(error))
        traceback.print_exc(file=stream)

    try:
        check(sys.platform == 'win32' and struct.calcsize('P') == 8, 'Use the x64 Windows Python launcher.')
        plan = verify(args.sha256)
        sys.path.insert(0, str(HERE))
        log(session(C.WinDLL('shell32').IsUserAnAdmin()))
        log('Windows', sys.getwindowsversion().build, 'ACP', C.WinDLL('kernel32').GetACP())
        log('Installed build', plan['driver']['version'], plan['driver']['commit'], 'tests', plan['tests'])
        log('Client bundle', args.sha256)
        if args.copy:
            log('Clipboard will be replaced by the synthetic preview.')
        if C.WinDLL('kernel32').GetACP() != 1251:
            log('WARNING Original ANSI reference used ACP 1251. Keep current settings and report differences.')
        cases = [*PROBES, 'matrix', 'options', *plan['ansi'], 'copy' if args.copy else 'dialogs']
        root = installation(plan)
        log('PASS installed files and both registry views', root)
        complete = True
        for arch in ([args.arch] if args.arch else ARCHES):
            out = folder / arch
            out.mkdir()
            dll = root / arch / DLL
            log(arch, 'SHA-256', digest(dll))
            reports, passed = {}, set()
            try:
                with TemporaryDirectory(dir=out) as tmp:
                    python = runtime(Path(tmp), arch)
                    for case in cases:
                        log('START', arch, case)
                        try:
                            execute(case, python, arch, dll, plan, out, reports)
                        except Exception as error:
                            failure(case, error)
                        else:
                            passed.add(case)
                            log('PASS', arch, case)
            except Exception as error:
                failure(arch, error)
                complete = False
            count = len(passed.intersection(PROBES))
            log(arch, f'probes {count}/7', 'matrix 384/384' if 'matrix' in passed else 'matrix OPEN',
                'options 3/3' if 'options' in passed else 'options OPEN',
                'ANSI baseline matched (known XFAIL)' if passed.issuperset(plan['ansi']) else 'ANSI review required')
            complete &= passed == set(cases)
            verify(args.sha256)
            installation(plan)
            log('PASS inventory after', arch)
        log('Clipboard check', 'requested' if args.copy else 'not requested')
        log('FINAL', 'PASS' if complete else 'OPEN', args.arch or 'x64 + x86', folder)
        return 0 if complete else 1
    except Exception as error:
        failure('station', error)
        log('FINAL OPEN. Leave the installation unchanged.', folder)
        return 1


def main():
    if sys.argv[1:2] == ['--worker']:
        _, _, case, arch, dll, sha = sys.argv
        sys.path.insert(0, str(HERE))
        return worker(case, arch, Path(dll), sha)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sha256', help='Trusted SHA-256 of clients.json')
    parser.add_argument('--arch', choices=ARCHES, help='Repeat just this client')
    parser.add_argument('--copy', action='store_true', help='Replace clipboard contents with a synthetic preview')
    args = parser.parse_args()
    out = HERE / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    print('Run folder', out, flush=True)
    try:
        out.mkdir(parents=True)
        with (out / 'run.log').open('x', encoding='utf-8') as stream:
            return run(args, out, stream)
    except OSError as error:
        print('Cannot write the run log.', explain(error))
        return 1


if __name__ == '__main__':
    sys.exit(main())
