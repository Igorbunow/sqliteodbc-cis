"""Install the Windows x64 candidate and verify one disposable DSN across the upgrade."""
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback

from test_cis_replay import check_database, fixture
from test_windows_odbc import DRIVER, ODBC, ODBC_INI, ODBC_INST, P, require, user_dsn

ROOT = Path(__file__).resolve().parent


def snapshot(reg, name):
    """Read only the test DSN and its list entry, including registry value types."""
    with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + r'\ODBC Data Sources') as key:
        entry = reg.QueryValueEx(key, name)
        require(entry == (DRIVER, reg.REG_SZ), 'Test DSN registration changed')
    with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
        return sorted(reg.EnumValue(key, i) for i in range(reg.QueryInfoKey(key)[1]))


def registration(reg):
    try:
        with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER) as key:
            return Path(reg.QueryValueEx(key, 'Driver')[0])
    except FileNotFoundError:
        return None


def powershell(script, output, *args):
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    command = [str(shell), '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / script), *args]
    # Parameter binding can fail before PowerShell starts its own transcript.
    with output.open('xb') as log:
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
            for line in child.stdout:
                log.write(line)
                log.flush()
                print(line.decode('oem', errors='replace').rstrip(), flush=True)
        if child.returncode:
            raise RuntimeError(f'PowerShell exited with {child.returncode}. See {log.name}')


def install(pin, folder, recovery):
    # The PowerShell runner validates the entire package before starting either
    # wizard. Its Python checks run in separate processes and release the DLL.
    args = ['-Candidate', ROOT.name, '-ManifestHash', pin, '-Install']
    if recovery:
        args.extend(['-Previous', recovery])
    powershell('Test-DBC.ps1', folder / 'powershell.log', *args)


def verify_connection(name):
    api = ODBC()
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 1, env, 'ODBC version')
        for route in ('SQLConnectW', 'SQLDriverConnectA'):
            with api.connection(env, name, route, None, 1, 1) as (h, _):
                status = C.create_unicode_buffer(8)
                api.ok(api.info['W'](h, 25, status, C.sizeof(status), None), 2, h, 'Read-only status')
                require(status.value == 'Y', f'{route} lost DSN read-only protection')
                api.value(h, 'SELECT PartNumber FROM Component', b'UPGRADE')
                api.value(h, 'SELECT "Value" FROM Component', b'10k')


def installed_suite(reg, folder, source, scripts, report):
    """Isolate this run's observed DLL hash from all release manifests."""
    dll = registration(reg)
    require(dll and dll.is_absolute() and dll.is_file(), 'Missing registered CIS driver')
    digest = sha256(dll.read_bytes()).hexdigest()
    report('Installed DLL SHA256', digest)
    name = 'cis-' + digest[:12]
    tests = folder / 'tests' / name
    pack = folder / 'packs' / name
    data = folder / 'acceptance' / name
    for directory in (tests, pack, data / 'wheels'):
        directory.mkdir(parents=True)
    # Existing children independently compare the registered DLL to this
    # snapshot. It identifies a run, never authorizes an installation.
    (pack / 'SHA256SUMS').write_text(digest + '  sqlite3odbc-cis.dll\n', encoding='ascii')
    for script in set(scripts):
        shutil.copyfile(ROOT / script, tests / script)
    shutil.copyfile(source, data / source.name)
    tag = f'cp{sys.version_info.major}{sys.version_info.minor}'
    wheel = f'pyodbc-5.5.0-{tag}-{tag}-win_amd64.whl'
    shutil.copyfile(source.parent / 'wheels' / wheel, data / 'wheels' / wheel)
    report('Runtime logs', tests / 'logs')
    subprocess.run([sys.executable, '-X', 'utf8', str(tests / 'test_cis_replay.py')], check=True)
    return tests, dll, digest


def run(reg, folder, pin, note, recovery=None):
    require(re.fullmatch('[0-9a-fA-F]{64}', pin), 'Expected SHA-256 of SHA256SUMS')
    manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
    require(sha256(manifest.read_bytes()).hexdigest() == pin.lower(), 'Wrong manifest')
    old = registration(reg)
    if old is None:
        require(not recovery, 'Expected the pinned previous installation')
        note('No previous registration. Checking installation only.')
        install(pin, folder, recovery)
    else:
        # Never load the old DLL into this process. A live ODBC handle could
        # prevent the uninstaller from removing it.
        previous = sha256(old.read_bytes()).hexdigest()
        note('Previous DLL SHA256', previous)
        db = folder / 'Before.db'
        fixture(db, 'UPGRADE')
        with user_dsn(reg, db, old, 1, 1, 1) as name:
            note('Temporary User DSN', name)
            with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name, 0, reg.KEY_SET_VALUE) as key:
                for field in ('ReadOnly', 'BigIntAsText', 'ForceDSNDatabase', 'AdvisoryAccessMode'):
                    reg.SetValueEx(key, field, 0, reg.REG_SZ, '1')
            before = snapshot(reg, name)
            install(pin, folder, recovery)
            current = registration(reg)
            require(current is not None, 'Missing driver after installation')
            digest = sha256(current.read_bytes()).hexdigest()
            note('Current DLL SHA256', digest)
            require(snapshot(reg, name) == before, 'Temporary DSN settings changed')
            verify_connection(name)
            check_database(db, [('UPGRADE', '10k')])
            note('PASS DSN preserved', len(before), 'settings, read-only SQLConnectW and SQLDriverConnectA')
            note('DLL changed' if previous != digest else 'Same DLL, verification only')
        note('PASS temporary DSN cleanup')
    subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'test_cis_replay.py')], check=True)
    note('PASS CIS installation and replay')


if __name__ == '__main__':
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Log', folder / 'upgrade.log', flush=True)
    with (folder / 'upgrade.log').open('x', encoding='utf8', buffering=1) as log:
        def report(*values):
            print(*values, file=log)
            print(*values, flush=True)
        try:
            require(sys.platform == 'win32' and sys.maxsize > 2**32, 'Use Windows x64 Python')
            suites = {
                '--joins': ('test_join_metadata.py', 'join metadata'),
                '--guid': ('test_guid_convert.py', 'type catalog and GUID'),
                '--default-reuse': ('test_default_reuse.py', 'prepared metadata and default bindings'),
                '--decimal-types': ('test_decimal_types.py', 'decimal types'),
                '--numeric-metadata': ('test_numeric_metadata.py', 'numeric metadata'),
                '--temporal-metadata': ('test_temporal_metadata.py', 'temporal metadata'),
                '--catalog-clients': ('test_client_regression.py', 'client regression'),
                '--computed-integers': ('test_managed_odbc.py', 'computed integer checks'),
                '--odbc-inventory': ('test_odbc_inventory.py', 'ODBC inventory'),
                '--cursor-values': ('test_cursor_values.py', 'cursor value checks'),
                '--cursor-policy': ('test_cursor_values.py', 'cursor policy'),
                '--cursor-limits': ('test_cursor_limits.py', 'cursor limits'),
                '--cursor-retrieval': ('test_cursor_retrieval.py', 'cursor retrieval'),
                '--cursor-lifetime': ('test_cursor_lifetime.py', 'cursor lifetime'),
                '--cursor-replacement': ('test_cursor_replacement.py', 'cursor replacement'),
                '--catalog-state': ('test_catalog_state.py', 'catalog state'),
                '--cursor-close': ('test_cursor_close.py', 'cursor close'),
                '--legacy-handles': ('test_legacy_handles.py', 'legacy handles'),
                '--process-recovery': ('test_process_recovery.py', 'process recovery'),
                '--legacy-fts': ('test_legacy_fts.py', 'FTS3 and FTS4 compatibility'),
                '--fts5': ('test_fts5_search.py', 'FTS5 search'),
                '--fts5-lifecycle': ('test_fts5_lifecycle.py', 'FTS5 lifecycle'),
                '--virtual-catalog': ('test_virtual_catalog.py', 'virtual catalogs'),
                '--engines': ('test_engine_features.py', 'SQLite engine parity'),
                '--statistics': ('test_engine_statistics.py', 'SQLite statistics'),
                '--metrics': ('test_query_metrics.py', 'query metrics'),
                '--settings': ('test_engine_options.py', 'SQLite Engine settings'),
                '--normalization': ('test_normalization.py', 'Unicode normalization'),
                '--blob-read': ('test_blob_read.py', 'incremental BLOB reads'),
                '--blob-write': ('test_blob_write.py', 'incremental BLOB writes'),
                '--rtree': ('test_rtree.py', 'R-Tree'),
                '--row-counts': (None, 'affected row counts'),
                '--sqlite-errors': ('test_sqlite_errors.py', 'SQLite error diagnostics'),
                '--diagnostics-ard': ('test_diagnostics_ard.py', 'diagnostics and shared ARD'),
                '--combined': (None, 'combined runtime regression'),
                '--rc': ('test_altium_plain.py', 'RC automated regression'),
                '--transactions': ('probe_odbc_contracts.py', 'transaction policy'),
                '--timestamps': ('test_timestamp_conversions.py', 'timestamp conversions'),
                '--parameters': ('probe_odbc_contracts.py', 'parameter inputs'),
                '--lengths': ('test_deferred_lengths.py', 'deferred lengths'),
                '--time-text': ('test_temporal_text.py', 'temporal text'),
                '--clients': ('test_client_bindings.py', 'client bindings'),
            }
            options = ' | '.join(suites)
            # Put the suite before the long pin in new instructions. Keep
            # accepting older commands with the suite after the pin.
            args = sys.argv[1:]
            recovery = None
            if args[:1] == ['--previous']:
                require(len(args) == 4 and re.fullmatch(r'cis-[0-9a-f]{7,40}:[0-9a-f]{64}', args[1]),
                        'Expected --previous cis-REV:PREVIOUS_SHA256 SUITE MANIFEST_SHA256')
                recovery, args = args[1], args[2:]
            runtime_combined = args[:2] == ['--installed', '--combined']
            if runtime_combined:
                require(not recovery and len(args) == 3 and re.fullmatch('[0-9a-f]{64}', args[2]),
                        'Expected --installed --combined RUNTIME_MANIFEST_SHA256')
                args = args[1:]
            installed = args == ['--installed']
            if installed:
                selected = '--rc'
            else:
                if len(args) == 2 and args[0] in suites:
                    args.reverse()
                require(len(args) == 1 or (len(args) == 2 and args[1] in suites),
                        f'Usage: install_cis_acceptance.py --installed | [--previous cis-REV:SHA256] '
                        f'[{options}] MANIFEST_SHA256')
                selected = args[1] if len(args) == 2 else None
            if selected:
                report('Selected suite', selected)
                catalogs = ['--temporal-metadata', '--numeric-metadata', '--default-reuse']
                inventory = catalogs + ['--catalog-clients', '--computed-integers', '--odbc-inventory']
                limits = inventory + ['--cursor-policy', '--cursor-limits']
                lifetime = limits + ['--cursor-retrieval', '--cursor-lifetime']
                replacement = lifetime + ['--cursor-replacement']
                catalog_state = replacement + ['--catalog-state']
                cursor_close = catalog_state + ['--cursor-close']
                inputs = ['--lengths', '--parameters', '--timestamps', '--temporal-metadata',
                          '--cursor-lifetime', '--legacy-handles']
                rc_checks = cursor_close + ['--diagnostics-ard', '--joins', '--guid',
                                             '--legacy-handles', '--process-recovery', '--rc']
                checks = {
                    '--numeric-metadata': catalogs[1:],
                    '--temporal-metadata': catalogs,
                    '--catalog-clients': catalogs + [selected],
                    '--computed-integers': catalogs + ['--catalog-clients', selected],
                    '--odbc-inventory': inventory,
                    '--cursor-values': inventory + [selected],
                    '--cursor-policy': inventory + [selected],
                    '--cursor-limits': limits,
                    '--cursor-retrieval': limits + [selected],
                    '--cursor-lifetime': lifetime,
                    '--cursor-replacement': replacement,
                    '--catalog-state': catalog_state,
                    '--cursor-close': cursor_close,
                    '--row-counts': ['--cursor-limits', '--cursor-policy', '--sqlite-errors',
                                     '--diagnostics-ard', '--legacy-handles'],
                    '--sqlite-errors': [selected, '--diagnostics-ard', '--legacy-handles'],
                    '--transactions': [selected, '--cursor-lifetime', '--legacy-handles'],
                    '--timestamps': [selected, '--temporal-metadata', '--transactions',
                                     '--cursor-lifetime', '--legacy-handles'],
                    '--parameters': [selected, '--timestamps', '--temporal-metadata',
                                     '--cursor-lifetime', '--legacy-handles'],
                    '--lengths': inputs,
                    '--time-text': [selected] + inputs,
                    '--clients': ['--time-text'] + inputs + ['--computed-integers', selected],
                    '--rc': rc_checks,
                    '--statistics': ['--engines', selected],
                    '--metrics': ['--engines', '--statistics', selected],
                    '--settings': ['--engines', '--statistics', '--metrics', selected],
                    '--normalization': ['--engines', '--statistics', '--metrics', '--settings', selected],
                    '--blob-read': ['--engines', '--statistics', '--metrics', '--settings',
                                    '--normalization', selected],
                    '--blob-write': ['--engines', '--statistics', '--metrics', '--settings',
                                     '--normalization', '--blob-read', selected],
                    '--rtree': ['--engines', '--statistics', '--virtual-catalog', selected],
                    '--virtual-catalog': ['--engines', selected],
                    '--fts5': ['--engines', '--virtual-catalog', selected],
                    '--fts5-lifecycle': ['--engines', '--virtual-catalog', '--fts5', selected],
                    '--legacy-fts': ['--engines', '--virtual-catalog', '--fts5', '--fts5-lifecycle', selected],
                    '--combined': rc_checks + ['--time-text', '--lengths', '--parameters',
                                               '--timestamps', '--transactions', '--clients',
                                               '--sqlite-errors', '--engines', '--virtual-catalog',
                                               '--fts5', '--fts5-lifecycle', '--statistics', '--rtree',
                                               '--legacy-fts', '--metrics', '--settings', '--normalization', '--blob-read',
                                               '--blob-write'],
                }.get(selected, [selected])
                required = [suites[key][0] for key in checks] + ['test_windows_trace.py']
                if selected not in ('--joins', '--engines'):
                    required.append('test_windows_default_ctype.py')
                if '--numeric-metadata' in checks or '--cursor-limits' in checks:
                    required.append('test_decimal_types.py')
                if '--catalog-clients' in checks:
                    from test_client_regression import SUITES, TYPES_HASH
                    required.extend(f'test_windows_{item[1]}.py' for item in SUITES)
                    source = ROOT.parents[1] / 'acceptance' / ROOT.name / 'types.db'
                    require(sha256(source.read_bytes()).hexdigest() == TYPES_HASH, 'Wrong synthetic CIS fixture')
                if '--computed-integers' in checks:
                    from test_pyodbc import checked_wheel
                    required.extend(['Test-ManagedOdbc.ps1', 'test_pyodbc.py'])
                    wheels = ROOT.parents[1] / 'acceptance' / ROOT.name / 'wheels'
                    checked_wheel(wheels, f'cp{sys.version_info.major}{sys.version_info.minor}')
                    report('PASS pyodbc wheel digest')
                if '--clients' in checks:
                    required.append('Test-ClientBindings.ps1')
                if '--diagnostics-ard' in checks:
                    required.extend(['test_windows_arrays.py', 'test_windows_diagnostics.py'])
                elif '--engines' in checks:
                    required.append('test_windows_diagnostics.py')
                if '--statistics' in checks and '--virtual-catalog' not in checks:
                    required.append('test_virtual_catalog.py')
                if '--virtual-catalog' in checks or '--statistics' in checks:
                    required.extend(['test_catalog_state.py', 'test_cursor_values.py', 'test_decimal_types.py'])
                if '--legacy-handles' in checks:
                    required.append('test_odbc_inventory.py')
                if '--transactions' in checks or '--parameters' in checks:
                    required.extend(['test_cursor_limits.py', 'test_cursor_values.py', 'test_decimal_types.py'])
                if recovery:
                    required.append('Test-CisUpgrade.ps1')
                if '--guid' in checks:
                    required.append('test_join_metadata.py')
                if installed:
                    required.extend(['test_windows_odbc.py', 'test_cis_bigint.py', 'test_cis_replay.py',
                                     'test_altium_dblib.py', 'test_altium_edit.py', 'Test-AltiumAdo.ps1'])
                elif selected in ('--combined', '--engines', '--metrics', '--settings', '--normalization',
                                  '--blob-read', '--blob-write', '--statistics', '--rtree', '--virtual-catalog',
                                  '--fts5', '--fts5-lifecycle', '--legacy-fts',
                                  '--rc', '--sqlite-errors', '--row-counts',
                                  '--transactions', '--timestamps', '--parameters', '--lengths',
                                  '--time-text', '--clients'):
                    from test_cis_bigint import DB_HASH, DBC_HASH, fixture_file
                    if not runtime_combined:
                        required.extend(['CisPackage.psm1', 'Test-DBC.ps1'])
                    required.extend(['test_dbc_bigint.py', 'test_cis_replay.py'])
                    if '--rc' in checks:
                        required.extend(['test_altium_dblib.py', 'test_altium_edit.py', 'Test-AltiumAdo.ps1'])
                    fixture_file(ROOT.parents[1] / 'CIS_TYPES.DBC', DBC_HASH)
                    fixture_file(ROOT.parents[1] / 'orcad_cis_types.db', DB_HASH)
                    report('PASS CIS fixture hashes')
                for script in required:
                    require((ROOT / script).is_file(), f'Missing {script}')
                if '--normalization' in checks:
                    from test_normalization import checked_vectors
                    checked_vectors(ROOT.parents[1] / 'acceptance' / ROOT.name / 'NormalizationTest.txt')
                    report('PASS Unicode 16 fixture hash')
                if '--legacy-fts' in checks:
                    from test_legacy_fts import checked_fixture
                    checked_fixture(ROOT.parents[1] / 'acceptance' / ROOT.name / 'legacy.db')
                    report('PASS FTS3/4 fixture hash')
            import winreg
            tests = ROOT
            if runtime_combined:
                from types import SimpleNamespace
                from test_engine_features import installed as engine_installation
                package = SimpleNamespace(package=ROOT.name, manifest=args[0])
                binaries = engine_installation(package)
                report('Verified installed x64 runtime, no setup', binaries[0], 'stages', len(checks))
                subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT / 'test_cis_bigint.py'),
                                '--verify-only', ROOT.name, '--converter', str(binaries[0].with_name('cis-dbc.exe'))],
                               check=True)
                subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT / 'test_cis_replay.py')], check=True)
                report('PASS installed BIGINT and CIS replay')
            elif installed:
                report('Installed runtime only, no installer or package verification')
                tests, dll, digest = installed_suite(winreg, folder, source, required, report)
            else:
                if recovery:
                    powershell('Test-CisUpgrade.ps1', folder / 'simulation.log')
                    report('PASS upgrade simulation')
                run(winreg, folder, args[0], report, recovery)
            if selected:
                for key in checks:
                    suite, description = suites[key]
                    report('Starting', description)
                    command = [sys.executable, '-X', 'utf8', str(tests / suite)]
                    if key in ('--catalog-clients', '--fts5'):
                        command.extend(['--package', tests.name])
                    elif key == '--virtual-catalog':
                        command.extend(['--package', tests.name])
                        if selected != '--virtual-catalog':
                            command.append('--auto-dsn')
                    elif key in ('--engines', '--fts5-lifecycle', '--statistics', '--rtree',
                                 '--legacy-fts', '--metrics', '--settings', '--normalization', '--blob-read',
                                 '--blob-write'):
                        command.extend(['--package', tests.name, '--manifest', args[0].lower()])
                        if key in ('--rtree', '--legacy-fts') and selected == key and recovery:
                            command.extend(['--previous', recovery])
                    elif key == '--computed-integers':
                        command.append('--with-pyodbc')
                    elif key == '--cursor-policy':
                        command.append('--auto-dsn')
                    elif key in ('--transactions', '--parameters'):
                        command.append(key)
                    elif key in ('--diagnostics-ard', '--sqlite-errors'):
                        command.extend(['--package', tests.name, '--allow-dm-ansi-field-length'])
                    elif key == '--rc':
                        command.extend([tests.name, '--providers-only'])
                    if key == '--legacy-handles':
                        # Keep thousands of detailed checks out of the operator console.
                        with (folder / 'handles-console.log').open('xb') as stream:
                            subprocess.run(command, check=True, stdout=stream, stderr=subprocess.STDOUT)
                        report('PASS legacy handles')
                    else:
                        subprocess.run(command, check=True)
                if runtime_combined:
                    require(engine_installation(package) == binaries, 'Installed x64 runtime changed')
                    report('PASS installed combined runtime regression', len(checks), 'stages')
                elif installed:
                    require(registration(winreg) == dll and sha256(dll.read_bytes()).hexdigest() == digest,
                            'Registered driver changed during testing')
                    report('PASS CIS installed runtime regression')
                else:
                    report('PASS CIS upgrade checks and', suites[selected][1])
            else:
                report('Installation and replay only. No additional test suite selected.')
        except (Exception, KeyboardInterrupt):
            traceback.print_exc(file=log)
            report('FAIL CIS acceptance', 'See', folder / 'upgrade.log')
            sys.exit(1)
