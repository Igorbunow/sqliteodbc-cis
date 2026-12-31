"""Windows x64 qualification using the independently verified windows_pair.py plan."""

from contextlib import redirect_stdout, redirect_stderr
import ctypes as C
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

import transition_windows as t
import windows_pair as pair
from windows_pair import require as check

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / 'acceptance' / HERE.name
NEW = HERE.parents[1] / 'packs' / HERE.name


def register(plan):
    """Adapt one pair in this process without rewriting historical package tables on disk."""
    global PREV, VERSION, REV, UI, UI_PIN, PACK_PIN, TEST_PIN
    previous, candidate = plan['previous'], plan['candidate']
    TEST_PIN = plan['tests']
    PREV = NEW.parent / pair.tag(previous)
    VERSION, REV = candidate['version'], candidate['commit']
    UI = HERE.parent / ('ui-icu-' + REV[:7])
    UI_PIN, PACK_PIN = plan['ui'], candidate['manifest']
    check(
        plan['profile']['components'] == t.BOTH_TOOLS and tuple(plan['profile']['architectures']) == t.ARCHES,
        'Unexpected controller profile',
    )
    for directory, item in ((PREV, previous), (NEW, candidate)):
        mode = 'release' if 'receipt' in item else 'local'
        t.PACKAGES[directory] = item['manifest'], item['commit'], item['version'], mode
        t.INSTALLER[directory] = directory / item['installer']
        t.REMOVERS[directory] = item['uninstaller']
        t.LABEL[directory] = item['version']
    t.PREVIOUS[NEW] = PREV
    t.PROFILE_KITS += (PREV, NEW)
    t.INTERNATIONAL_KITS += (PREV, NEW)
    t.SNAPSHOT_KITS += (PREV, NEW)
    t.RC_UI[NEW] = UI, UI_PIN, '--candidate'


def driver_version(version):
    major, minor, patch = map(int, version.split('-', 1)[0].split('.'))
    if (major, minor, patch) < (0, 13, 0):
        return '0.99991'
    return f'{major:02}.{minor:02}.{patch:04}'


def probe(command, folder, token, seconds=15):
    # One control process per path. A blocked manager cannot starve the other paths.
    try:
        child = subprocess.run(
            command,
            cwd=folder,
            timeout=seconds,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as exc:
        print((exc.stdout or b'').decode('ascii', 'replace'))
        print('TIMEOUT after', seconds, 'seconds')
        return False
    out = child.stdout.decode('utf-8', 'replace')
    print(out.rstrip(), 'exit', child.returncode)
    return child.returncode == 0 and token in out


def compare(t, root, log, package):
    t.state(root, package)
    tools = t.verify(HERE, pair.SUMS, TEST_PIN)
    ui = t.verify(UI, 'TEST-SHA256SUMS', UI_PIN)
    expected = driver_version(t.LABEL[package])
    issues = []
    for arch in t.ARCHES:
        dll = root / arch / t.abi.DLL
        exe = HERE / arch / 'version.exe'
        check(t.digest(exe) == tools[arch + '/version.exe'], 'Changed version client')
        for mode in ('W', 'A', 'WA'):
            label = ' '.join((t.LABEL[package], arch, mode))
            print('TEST', label, flush=True)
            if not probe([exe, dll, mode, expected], log, 'PASS version bytes and installed DLL'):
                issues.append(label)
        if package == NEW:
            exe = UI / ('installed-' + arch + '.exe')
            check(t.digest(exe) == ui[exe.name], 'Unexpected identity client')
            for mode in ('identity', 'identity-ansi'):
                label = ' '.join((VERSION, arch, mode))
                print('TEST', label, flush=True)
                token = 'PASS SQL_DRIVER_VER ' + ('W,' if mode == 'identity' else 'A/W,')
                if not probe([exe, dll, mode, VERSION, expected, REV], log, token, 25):
                    issues.append(label)
    t.state(root, package)
    print('OPEN identity ' + repr(issues) if issues else 'PASS identity ' + t.LABEL[package])
    return issues


def identifiers(root, log, package, files, control=False):
    """Compare installed binaries without touching the upgrade or recovery state."""
    t.state(root, package)
    # Select by the actual package, including a rollback or a later pair.
    release = tuple(map(int, t.LABEL[package].split('-', 1)[0].split('.')))
    contract = 'baseline' if release < (0, 14, 0) else 'current'
    failures = []
    for arch in t.ARCHES:
        dll = root / arch / t.abi.DLL
        exe = HERE / arch / 'identifiers.exe'
        check(t.digest(exe) == files[arch + '/identifiers.exe'], 'Changed identifier client')
        modes = ('managerPair',) if control else ('directW', 'managerW', 'managerA')
        for mode in modes:
            label = ' '.join((t.LABEL[package], arch, mode, contract))
            print('TEST identifiers', label, flush=True)
            count = 30 if mode == 'managerA' else 48
            token = 'PASS paired attributes 30 cases' if control else f'PASS identifier lengths {count} cases'
            if not probe([exe, dll, mode, contract], log, token, 90):
                failures.append(label)
    t.state(root, package)
    check(not failures, 'Identifier checks failed. Keep station.log for ' + ', '.join(failures))
    print('PASS paired control' if control else 'PASS identifiers', t.LABEL[package], 'x86 and x64')


def subtest(action, log, pin, marker):
    check(
        probe(
            [sys.executable, '-I', '-B', '-X', 'utf8', HERE / 'windows_pair.py', action, pin],
            log,
            marker,
            600,
        ),
        'Check separate ' + action + ' log',
    )


def regression(t, root, log, pin, files, plan):
    from test_windows_multifile import installed

    installed(root / 'x64' / t.abi.DLL, log, snapshots=VERSION)
    pair.verify(HERE, pin)
    t.state(root, NEW)
    for arch in t.ARCHES:
        for mode in ('intl-installed', 'strict-installed'):
            for step in ('0', '1'):
                print('TEST', arch, mode, step, flush=True)
                check(
                    probe(
                        [HERE / arch / t.abi.PROBE, mode, step], log, 'PASS ' + mode + ' StepAPI=' + step, 90
                    ),
                    'International probe failed',
                )
    remaining_checks(t, root, log, pin, files, plan)


def remaining_checks(t, root, log, pin, files, plan):
    subtest('metadata', log, pin, 'PASS metadata managerA')
    subtest('_intl', log, pin, 'PASS Windows international')
    t.run(root, log, plan['tests'], files, True, candidate=NEW)
    t.combined_x64(root, log, plan['tests'], files, candidate=NEW)
    print('Let the language dialogs close automatically.', flush=True)
    subtest('_ui', log, pin, 'PASS Windows UI state')
    pair.verify(HERE, pin)
    t.state(root, NEW)


def installed(t, root):
    view = t.reg.KEY_WOW64_64KEY
    if not t.exists(t.PRODUCT, view):
        t.state(root, None, before_setup=True)
        return None
    package = NEW if t.value(t.PRODUCT, 'DisplayVersion', view) == (VERSION, t.reg.REG_SZ) else PREV
    t.state(root, package)
    return package


def transition(action, root, log, pin, plan, files):
    def revalidate():
        pair.verify(HERE, pin)

    if action == 'rollback':
        result = t.upgrade_pair(root, log, plan['tests'], files, NEW, rollback=True, revalidate=revalidate)
        check(not compare(t, root, log, PREV), 'Previous installation restored. Check its version calls.')
        print(
            'PASS',
            t.LABEL[PREV],
            {True: 'rollback', False: 'already installed', None: 'resumed setup'}[result],
        )
        return

    import test_altium_plain
    import test_altium_edit

    # Resolve both modules before removing the working installation.
    from test_windows_multifile import installed as multifile
    import test_snapshot

    check(callable(multifile) and test_snapshot.__file__, 'Missing regression dependencies')
    from test_pyodbc import checked_wheel

    check(test_altium_plain.verified_driver is test_altium_edit.verified_driver, 'Client verification')
    checked_wheel(DATA / 'wheels', sys.implementation.cache_tag.replace('cpython-', 'cp'))
    k = C.windll.kernel32
    print('ACP', k.GetACP(), 'LCID', hex(k.GetThreadLocale()))
    check(
        k.GetACP() == 1251 and (k.GetThreadLocale() & 0xFFFF) == 0x0419 and k.AreFileApisANSI(),
        'Full suite needs ACP 1251, Russian regional format and ANSI file APIs',
    )
    if action == 'resume-international':
        # Never fall through to upgrade_pair, even with a missing installation.
        check(installed(t, root) == NEW, 'Resume requires the verified installed candidate')
        print('Continuing at the international checks. No setup or removal.', flush=True)
        remaining_checks(t, root, log, pin, files, plan)
        diagnostic(t, root, log, pin)
        installed_cli(t, root)
        print('PASS', VERSION, 'remaining checks from international')
        return

    print('Checking the existing drivers and installation files.', flush=True)
    print(
        'If a wizard reports a file in use, save your work, close the program using it and click Retry.',
        flush=True,
    )
    start = installed(t, root)
    if start == PREV:
        check(not compare(t, root, log, PREV), 'Previous version calls failed. Stopped before removal.')
    result = t.upgrade_pair(
        root, log, plan['tests'], files, NEW, cycle=action == 'cycle', revalidate=revalidate
    )
    if action == 'cycle':
        print('PASS same temporary DSN and database across upgrade, rollback and return')
    issues = compare(t, root, log, NEW)
    regression(t, root, log, pin, files, plan)
    diagnostic(t, root, log, pin)
    installed_cli(t, root)
    check(not issues, 'Runtime regression completed. Identity issues: ' + repr(issues))
    print(
        'PASS',
        VERSION,
        {True: action, False: 'runtime only', None: 'resumed setup'}[result],
        'and regression',
    )


def diagnostic(t, root, log, pin, *, capabilities=False):
    t.state(root, NEW)
    kinds = ('_caps', '_caps_step') if capabilities else ('_memory', '_file', '_step')
    failures = []
    with tempfile.TemporaryDirectory(prefix='cis-probe-') as folder:
        for kind in kinds:
            job = Path(folder) / kind
            job.mkdir()
            # Release pyodbc.pyd in the child before cleaning its private directory.
            result = subprocess.run(
                [sys.executable, '-I', '-B', '-X', 'utf8', HERE / 'windows_pair.py', kind, pin],
                cwd=job,
                timeout=90,
                capture_output=True,
            )
            if result.returncode and capabilities:
                print('Check child station.log for', kind, 'exit', result.returncode)
                failures.append(kind)
                continue
            check(result.returncode == 0, 'Check child station.log for ' + kind)
            record = json.loads(result.stdout.decode('utf-8').splitlines()[-1])
            print('REPORT', kind, json.dumps(record, sort_keys=True))
            required = ['ok', 'revision_matches', 'identity_functions', 'connected']
            if capabilities:
                if not check_capabilities(record, kind == '_caps_step'):
                    failures.append(kind)
            elif kind != '_memory':
                required += ['bigint_exact', 'catalog', 'unicode', 'commit', 'rollback', 'cleanup']
            check(all(record.get(k) is True for k in required), 'Probe failed ' + kind)
            check(
                record['process_bits'] == 64
                and record['package_version'] == VERSION
                and record['driver_version'] == driver_version(VERSION)
                and record['revision'] == REV,
                'Mismatched probe identity',
            )
    t.state(root, NEW)
    check(not failures, 'Inspect capability reports for ' + ', '.join(failures))
    print('PASS', VERSION, 'capabilities StepAPI=0/1' if capabilities else 'diagnostic memory and file StepAPI=0/1')


def check_capabilities(record, step):
    routes = record.get('capabilities', {})
    if record.get('step_api_requested') is not step or set(routes) != {'manager_a', 'manager_w', 'direct_w'}:
        return False
    for route, result in routes.items():
        if (result.get('status') not in ('supported', 'different')
                or result.get('revision_matches') is not True
                or result.get('completion') != 'HY008' or result.get('reuse') is not True
                or result.get('connection_cancel') != 'not_tested'
                or any(result.get(k) != 0 for k in ('table_limit', 'column_limit', 'identifier_limit'))):
            return False
        if route == 'direct_w' and result['status'] != 'supported':
            return False
    return True


def child_report(action, root):
    import test_pyodbc
    import odbc_probe

    # The parent owns a unique empty working directory for this process.
    work = Path.cwd().resolve(strict=True)
    check(
        work.name == action
        and work.parent.name.startswith('cis-probe-')
        and work.parent.parent == Path(tempfile.gettempdir()).resolve()
        and not list(work.iterdir()),
        'Run the parent diagnostic command',
    )
    test_pyodbc.unpack_windows(DATA / 'wheels', work, sys.implementation.cache_tag.replace('cpython-', 'cp'))
    sys.path.insert(0, str(work))
    import pyodbc

    check(Path(pyodbc.__file__).resolve().parent == work, 'Expected verified private provider')
    args = ['--expect-revision', REV]
    if action in ('_caps', '_caps_step'):
        # The controller verified both installed images and the pinned package.
        args.extend(['--capabilities', '--direct-library', str(root / 'x64' / t.abi.DLL)])
    elif action != '_memory':
        args.append('--self-test')
    if action in ('_step', '_caps_step'):
        args.append('--step-api')
    check(odbc_probe.main(args) == 0, 'ODBC report failure')


def installed_cli(t, root):
    """Use the verified executable in Program Files for all pipe tests."""
    import test_cli_prompt as cli

    t.state(root, NEW)
    for arch in t.ARCHES:
        exe = root / arch / 'sqlite3.exe'
        print('TEST installed CLI', exe, t.digest(exe), flush=True)
        cli.probe([exe], windows_vt=True)
        print('PASS installed CLI', arch, 'pipes, multiline SQL and escaping', flush=True)
    t.state(root, NEW)


def execute(action, pin, log, plan, files):
    check(
        C.sizeof(C.c_void_p) == 8 and os.environ.get('PROCESSOR_ARCHITECTURE') == 'AMD64',
        'Use Windows x64 Python with -I -B.',
    )
    t.report_access()
    import winreg
    import test_win32_abi
    import test_windows_odbc

    t.reg, t.abi, t.odbc = winreg, test_win32_abi, test_windows_odbc
    root = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS'
    register(plan)
    print('Action', action, 'Windows', sys.getwindowsversion().build, 'Python', sys.version.split()[0])
    print('Pair', t.LABEL[PREV], VERSION, pin)
    if plan['schema'] == 2:
        pair.check_action(plan, action)
        print('Resume only. Driver', REV, 'tests', plan['test_commit'])
        if action != 'resume-international':
            t.state(root, NEW)  # The resume path checks this before running any tests.
    if action in ('cycle', 'upgrade', 'rollback', 'resume-international'):
        transition(action, root, log, pin, plan, files)
        return
    if action == 'check':
        package = installed(t, root)
        print('PASS verified packages. Installed', t.LABEL.get(package, 'none'))
        return
    if action in ('identifiers', 'identifier-control'):
        package = installed(t, root)
        check(package is not None, 'Neither build installed')
        identifiers(root, log, package, files, control=action == 'identifier-control')
        return
    if action == 'identity':
        package = installed(t, root)
        check(package is not None, 'Neither build installed')
        check(not compare(t, root, log, package), 'See identity details above')
        return
    if action in t.LIVE_CLIENTS:
        try:
            t.live_client(root, files, action, NEW)
        finally:
            pair.verify(HERE, pin)
        print('PASS verified live client', action, VERSION)
        return
    t.state(root, NEW)
    if action == 'metadata':
        import test_metadata_options

        sys.argv = ['test_metadata_options.py', '--library', str(root / 'x64' / t.abi.DLL)]
        test_metadata_options.main()
    elif action == '_intl':
        import test_windows_international

        sys.argv = ['test_windows_international.py', plan['tests']]
        test_windows_international.main()
    elif action == '_ui':
        sys.path.insert(0, str(UI))
        import test_windows_ui_state as ui

        hashes = t.verify(NEW, 'SHA256SUMS', PACK_PIN)
        binaries = {
            a + '/' + n: hashes[a + '/' + n] for a in t.ARCHES for n in (t.abi.DLL, 'cis-dbc-gui.exe')
        }
        ui.CANDIDATES['--candidate'] = VERSION, binaries
        sys.argv = ['test_windows_ui_state.py', UI_PIN, '--candidate', '--screens', '--icu']
        ui.main()
    elif action in ('numeric-writes', 'metadata-consistency'):
        if action == 'numeric-writes':
            from test_numeric_writes import run
        else:
            from test_metadata_consistency import run
        try:
            run(root / 'x64' / t.abi.DLL, temp_dir=log)
        finally:
            t.state(root, NEW)
    elif action == 'diagnostic':
        diagnostic(t, root, log, pin)
    elif action == 'capabilities':
        diagnostic(t, root, log, pin, capabilities=True)
    elif action in ('_memory', '_file', '_step', '_caps', '_caps_step'):
        child_report(action, root)
    else:
        raise ValueError('Use check, cycle, upgrade, rollback, resume-international, metadata, identity, '
                         'identifiers, identifier-control, diagnostic, capabilities, numeric-writes, '
                         'metadata-consistency, capture, derive or altium.')


def main(action, pin, plan, files):
    log = HERE / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log.mkdir(parents=True)
    path = log / ('transition.log' if action in ('cycle', 'upgrade', 'rollback') else 'station.log')
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        output = t.Transcript(stream)
        with redirect_stdout(output), redirect_stderr(output):
            print('Log', path, flush=True)
            try:
                execute(action, pin, log, plan, files)
            except (Exception, KeyboardInterrupt) as exc:
                traceback.print_exc(file=stream)
                print('FAIL', action, file=stream)
                t.explain_failure(exc, path)
                print(
                    'Keep the log and both packages. Do not delete files or registry entries. Run check before retrying.'
                )
                return 1
    return 0
