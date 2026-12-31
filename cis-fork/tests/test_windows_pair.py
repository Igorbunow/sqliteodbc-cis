"""Offline replay using real transition checks with simulated registry, DSN and wizards."""

from contextlib import contextmanager, redirect_stdout
from io import StringIO
from pathlib import Path
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import prepare_windows_pair as prepare
import test_windows_international as international
import transition_windows as t
import windows_pair as pair
import windows_station as station

REPLAY = None


def binary(path, arch):
    """Tiny non-executable PE header fixture for the machine check."""
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(
        b'MZ' + bytes(58) + (64).to_bytes(4, 'little') + b'PE\0\0' + pair.MACHINES[arch].to_bytes(2, 'little')
    )


def fixture(base):
    packages, trials = [], []
    for i in (1, 2):
        revision = str(i) * 40
        version = f'1.2.3-alpha.{i}'
        root = base / 'packs' / ('cis-' + revision[:7])
        root.mkdir(parents=True)
        (root / 'build-info.txt').write_text(
            f'package={version}\ncommit={revision}\nmode=local\ntree=clean\ntarget=windows-x86-x64-arm64\n'
            'sqlite_source=bundled\nauthenticode=unsigned\n'
        )
        binary(root / f'sqliteodbc-cis-windows-{version}.exe', 'x86')
        for name in pair.DOCUMENTS:
            (root / name).write_text(version)
        for arch in pair.MACHINES:
            for name in pair.PROGRAMS:
                binary(root / arch / name, arch)
        pin = prepare.manifest(root)
        (root / pair.SUMS).rename(root / 'SHA256SUMS')
        trial = base / ('trial' + str(i))
        for name in pair.package(root, pin)['installed']:
            (trial / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy(root / name, trial / name)
        binary(trial / 'uninstall.exe', 'x86')
        packages.append(pair.observed(root, pin, trial))
        trials.append(trial)
    here = base / 'tests' / pair.tag(packages[1])
    data = base / 'acceptance' / here.name
    ui = here.parent / ('ui-icu-' + packages[1]['commit'][:7])
    data.mkdir(parents=True)
    here.mkdir(parents=True)
    for name in ('CIS_TYPES.DBC', 'template.DBC', 'orcad_cis_types.db', 'Template.DbLib'):
        (data / name).write_bytes(b'evidence')
    fix = prepare.manifest(data)
    (data / pair.SUMS).rename(data / pair.FIXTURES)
    shutil.copy(data / pair.FIXTURES, here / pair.FIXTURES)
    for name in ('windows_pair.py', 'windows_station.py', 'transition_windows.py',
                 'test_capture_live.py', 'test_capture_precision.py', 'test_altium_plain.py'):
        (here / name).touch()
    for arch in t.ARCHES:
        for tool in ('win32-abi.exe', 'version.exe', 'identifiers.exe'):
            binary(here / arch / tool, arch)
        binary(ui / f'installed-{arch}.exe', arch)
    plan = dict(
        schema=1,
        profile=pair.PROFILE,
        previous=packages[0],
        candidate=packages[1],
        tests=prepare.manifest(here),
        ui=prepare.manifest(ui),
        fixtures=fix,
    )
    (here / pair.PLAN).write_bytes(pair.encode(plan))
    return here, pair.digest(here / pair.PLAN), *trials


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.here, pin, *self.trials = fixture(self.base)
        self.plan, _ = pair.verify(self.here, pin)

    def release(self, role, stamp='rfc3161-verified'):
        record = self.plan[role]
        root = self.base / 'packs' / pair.tag(record)
        info = root / 'build-info.txt'
        info.write_text(info.read_text().replace('mode=local', 'mode=release').replace(
            'authenticode=unsigned', f'authenticode=test-signed\nauthenticode_timestamp={stamp}'))
        sums = root / 'SHA256SUMS'
        names = [line.split('  ')[1] for line in sums.read_text().splitlines()]
        sums.write_text(''.join(f'{pair.digest(root / name)}  {name}\n' for name in names))
        record['manifest'] = pair.digest(sums)
        receipt = root / pair.RECEIPT
        names = ['SHA256SUMS', 'build-info.txt', record['installer'], Path(record['installer']).with_suffix('.zip').name]
        header = f"Igorbunow/sqliteodbc-cis\nv{record['version']}\n{record['commit']}\ndraft\t123\t1,2,3,4\n"
        receipt.write_text(header + ''.join(f"{record['installer_sha256']}  {name}\n" for name in names))
        record['receipt'] = pair.digest(receipt)
        return root, receipt, record

    def test_release_either_side_and_changed_receipt(self):
        for role, trial in zip(('previous', 'candidate'), self.trials):
            root, receipt, record = self.release(role)
            path = self.here / pair.PLAN
            path.write_bytes(pair.encode(self.plan))
            pin = pair.digest(path)
            self.assertEqual(pair.verify(self.here, pin)[0], self.plan)
            self.assertEqual(pair.observed(root, record['manifest'], trial, record['receipt']), record)
            with self.assertRaisesRegex(ValueError, 'mode=local'):
                pair.package(root, record['manifest'])
            original = receipt.read_bytes()
            receipt.write_bytes(original + b'x')
            with self.assertRaisesRegex(ValueError, 'receipt digest'):
                pair.verify(self.here, pin)
            receipt.write_bytes(original)

    def test_release_rejects_bad_metadata_even_with_new_pin(self):
        root, receipt, record = self.release('previous')
        original = receipt.read_text()
        for before, after, error in [
            ('Igorbunow/', 'other/', 'identity'), ('1,2,3,4', '1,1,3,4', 'asset IDs'),
            ('1,2,3,4', '1,2,3', 'asset IDs'), ('SHA256SUMS', '../bad', 'asset row'),
            ('build-info.txt', 'SHA256SUMS', 'asset row'), ('.zip', '.zzz', 'incomplete'),
            (record['commit'], 'a' * 40, 'Wrong release'),
            (record['installer_sha256'], '0' * 64, 'installer differs'),
        ]:
            with self.subTest(error=error):
                receipt.write_text(original.replace(before, after))
                with self.assertRaisesRegex(ValueError, error):
                    pair.package(root, record['manifest'], pair.digest(receipt))
        root, receipt, record = self.release('candidate', stamp='none')
        with self.assertRaisesRegex(ValueError, 'timestamp'):
            pair.package(root, record['manifest'], record['receipt'])

    def test_download_checks_source_and_all_assets_before_unpacking(self):
        _, receipt, record = self.release('previous')
        folder = self.base / 'download'
        folder.mkdir()
        receipt.rename(self.base / 'download.publ')
        with patch.object(prepare.subprocess, 'run') as run, patch.object(
            prepare.subprocess, 'check_output', return_value='0' * 40
        ) as target:
            def reject(work, error):
                with self.assertRaisesRegex(ValueError, error):
                    prepare.release_input(folder, record['receipt'], self.base / work)
                self.assertEqual(run.call_args.args[0], ['git', 'verify-tag', 'refs/tags/v' + record['version']])

            reject('tag', 'Signed tag')
            target.return_value = record['commit']
            reject('missing', 'inventory')
            for name in pair.release_receipt(self.base / 'download.publ', record['receipt'])[2]:
                (folder / name).touch()
            reject('bytes', 'asset changed')
            (folder / 'additional').touch()
            reject('extra', 'inventory')
            self.assertEqual(run.call_count, 4)

    def test_international_kit_inventory(self):
        with redirect_stdout(StringIO()):
            international.verify_files(self.plan['tests'], self.here)
        (self.here / 'x86/identifiers.exe').write_bytes(b'changed')
        with self.assertRaisesRegex(RuntimeError, 'Changed x86/identifiers.exe'):
            international.verify_files(self.plan['tests'], self.here)
        index = self.here / pair.SUMS
        index.write_text(index.read_text().replace('x86/identifiers.exe', 'x86/unlisted.exe'))
        with self.assertRaisesRegex(RuntimeError, 'Invalid .*x86/unlisted.exe'):
            international.verify_files(pair.digest(index), self.here)

    def test_probe_only_changes(self):
        tool = 'cis-fork/tools/odbc_probe.py'
        self.assertTrue(prepare.valid_test_changes([tool, 'docs/TROUBLESHOOTING.md']))
        self.assertFalse(prepare.valid_test_changes([tool, 'cis-fork/VERSION']))
        self.assertFalse(prepare.valid_test_changes([tool, 'cis-fork/tools/other.py']))
        self.assertFalse(prepare.valid_test_changes([tool, 'sqliteodbc-0.99991/sqlite3odbc.c']))

    def test_resume_linux_delta(self):
        changes = prepare.CIS7_FILES | {'cis-fork/tests/test_metadata_consistency.py'}
        with patch.object(prepare.subprocess, 'run') as git:
            for candidate, paths in (
                ('f' * 40, changes),
                (prepare.ALPHA1, prepare.CIS7_FILES),
                (prepare.ALPHA1, changes - {'cis-fork/tools/unixodbc/both.c'}),
                (prepare.ALPHA1, changes | {'cis-fork/packaging/build-windows.sh'}),
                (prepare.ALPHA1, changes | {'cis-fork/tools/unixodbc/extra.c'}),
                (prepare.ALPHA1, changes | {'sqliteodbc-0.99991/sqlite3odbc.c'}),
            ):
                self.assertFalse(prepare.resume_changes(paths, candidate, 'HEAD'))
            git.assert_not_called()
            for rc in (1, 128, 0):
                git.return_value.returncode = rc
                self.assertEqual(prepare.resume_changes(changes, prepare.ALPHA1, 'HEAD'), rc == 0)
                self.assertEqual(git.call_args.args[0], ['git', 'diff', '--quiet', prepare.CIS7,
                                                         'HEAD', '--', *sorted(prepare.CIS7_FILES)])

    def test_capability_reports(self):
        result = dict(status='supported', revision_matches=True, completion='HY008', reuse=True,
                      connection_cancel='not_tested', table_limit=0, column_limit=0, identifier_limit=0)
        routes = {key: dict(result) for key in ('manager_a', 'manager_w', 'direct_w')}
        record = dict(step_api_requested=True, capabilities=routes)
        routes['manager_a']['status'] = 'different'
        self.assertTrue(station.check_capabilities(record, True))
        self.assertFalse(station.check_capabilities(record, False))
        for key, value in [('completion', None), ('connection_cancel', 'supported'),
                           ('revision_matches', False), ('column_limit', 255), ('status', 'failed')]:
            with self.subTest(key=key), patch.dict(routes['manager_a'], {key: value}):
                self.assertFalse(station.check_capabilities(record, True))
        del routes['direct_w']
        self.assertFalse(station.check_capabilities(record, True))

    def test_resume_plan(self):
        path = self.here / pair.PLAN
        for revision in ('invalid', self.plan['candidate']['commit'], '3' * 40):
            path.write_bytes(pair.encode(dict(self.plan, schema=2, test_commit=revision)))
            if revision != '3' * 40:
                with self.assertRaisesRegex(ValueError, 'test revision'):
                    pair.verify(self.here, pair.digest(path))
                continue
            plan, _ = pair.verify(self.here, pair.digest(path))
            for action in ('verify', 'check', 'resume-international', 'identifier-control',
                           'capabilities', '_caps', '_caps_step', 'numeric-writes', 'metadata-consistency',
                           'metadata', '_intl', '_ui', '_memory', '_file', '_step'):
                pair.check_action(plan, action)
            for action in ('cycle', 'upgrade', 'rollback', 'capture', 'derive', 'altium', 'unknown'):
                with self.assertRaisesRegex(ValueError, 'Resume kit only'):
                    pair.check_action(plan, action)
            binary(self.here / 'x86/identifiers.exe', 'x64')
            index = self.here / pair.SUMS
            index.write_text(''.join(
                f'{pair.digest(self.here / name)}  {name}\n'
                for name in (line.split('  ')[1] for line in index.read_text().splitlines())
            ))
            path.write_bytes(pair.encode(dict(plan, tests=pair.digest(index))))
            with self.assertRaisesRegex(ValueError, 'Expected x86'):
                pair.verify(self.here, pair.digest(path))

    def test_identifiers_for_installed_versions(self):
        files = pair.index(self.here, pair.SUMS, self.plan['tests'])
        root = self.trials[0]
        with patch.object(station, 'HERE', self.here), patch.object(t, 'state'), \
                patch.object(t, 'abi', SimpleNamespace(DLL='sqlite3odbc-cis.dll'), create=True), \
                patch.object(t, 'LABEL', {root: '0.13.0'}), patch.object(station, 'probe') as probe, \
                redirect_stdout(StringIO()):
            station.identifiers(root, self.base, root, files)
            self.assertEqual([c.args[0][-1] for c in probe.call_args_list], ['baseline'] * 6)
            probe.reset_mock()
            station.identifiers(root, self.base, root, files, control=True)
            self.assertEqual([c.args[0][-2] for c in probe.call_args_list], ['managerPair'] * 2)
            t.LABEL[root] = '0.14.0-alpha.1'
            probe.reset_mock()
            probe.side_effect = [False] + [True]*5
            with self.assertRaisesRegex(ValueError, 'directW'):
                station.identifiers(root, self.base, root, files)
            self.assertEqual([c.args[0][-1] for c in probe.call_args_list], ['current'] * 6)
            (self.here / 'x64/identifiers.exe').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Changed identifier'):
                station.identifiers(root, self.base, root, files)

    def test_driver_version_boundary(self):
        self.assertEqual(station.driver_version('0.12.0'), '0.99991')
        self.assertEqual(station.driver_version('0.13.0-alpha.1'), '00.13.0000')
        self.assertEqual(station.driver_version('1.2.3'), '01.02.0003')


class PairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        base = Path(temp.name)
        if REPLAY:
            source, pin, old, new = REPLAY
            plan, _ = pair.verify(source, pin)
            here = base / 'tests' / source.name
            for record, trial in ((plan['previous'], old), (plan['candidate'], new)):
                folder = source.parents[1] / 'packs' / pair.tag(record)
                if pair.observed(folder, record['manifest'], trial, record.get('receipt')) != record:
                    raise ValueError('Wrong trial installation')
                shutil.copytree(folder, base / 'packs' / folder.name)
            for d in (
                source,
                source.parent / ('ui-icu-' + plan['candidate']['commit'][:7]),
                source.parents[1] / 'acceptance' / source.name,
            ):
                shutil.copytree(d, base / d.parent.name / d.name, ignore=shutil.ignore_patterns('logs'))
        else:
            here, pin, old, new = fixture(base)
        plan, files = pair.verify(here, pin)
        cls.here, cls.pin, cls.plan, cls.files = here, pin, plan, files
        cls.new = base / 'packs' / here.name
        cls.old = cls.new.parent / pair.tag(plan['previous'])
        cls.trials = {cls.old: old, cls.new: new}

    def test_refuse_inputs(self):
        p = self.here / pair.PLAN
        with self.assertRaisesRegex(ValueError, 'digest'):
            pair.verify(self.here, '0' * 64)
        ui = self.here.parent / ('ui-icu-' + self.plan['candidate']['commit'][:7])
        data = self.here.parents[1] / 'acceptance' / self.here.name
        for path in (
            p,
            self.old / self.plan['previous']['installer'],
            self.new / 'x86/sqlite3odbc-cis.dll',
            self.here / 'transition_windows.py',
            ui / 'installed-x64.exe',
            data / pair.FIXTURES,
        ):
            with self.subTest(path=path):
                original = path.read_bytes()
                try:
                    path.write_bytes(original + b'x')
                    with self.assertRaises(ValueError):
                        pair.verify(self.here, self.pin)
                finally:
                    path.write_bytes(original)
        saved = self.old.with_name('unavailable')
        self.old.rename(saved)
        try:
            with self.assertRaises(FileNotFoundError):
                pair.verify(self.here, self.pin)
        finally:
            saved.rename(self.old)

    def test_wrong_machine_and_components(self):
        with self.assertRaisesRegex(ValueError, 'x64'):
            pair.check_pe(self.old / 'x86/sqlite3.exe', 'x64')
        path = self.here / pair.PLAN
        original = path.read_bytes()
        try:
            path.write_bytes(pair.encode(dict(self.plan, profile=dict(pair.PROFILE, components=16))))
            with self.assertRaisesRegex(ValueError, 'component'):
                pair.verify(self.here, pair.digest(path))
        finally:
            path.write_bytes(original)

    def test_registered_driver_from_combined_pair(self):
        '''Exercise the international child lookup, including its actual path and hash checks.'''
        import test_windows_trace as trace

        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, ProgramFiles=d), patch.multiple(
            station, HERE=self.here, NEW=self.new
        ), patch.object(trace, 'ROOT', self.here), patch.object(
            t, 'INTERNATIONAL_KITS', ()
        ), redirect_stdout(StringIO()):
            station.register(self.plan)
            root = Path(d) / 'SQLiteODBC-CIS'
            dll = root / 'x64' / 'sqlite3odbc-cis.dll'
            for package in (self.old, self.new):
                with self.subTest(package=package.name), patch.object(
                    trace, 'registered_driver', return_value=dll
                ):
                    shutil.copytree(self.trials[package], root, dirs_exist_ok=True)
                    self.assertEqual(trace.verified_live_driver(package.name, 'sqlite3.exe'), dll)
                    dll.write_bytes(b'changed')
                    with self.assertRaisesRegex(AssertionError, 'Wrong installed x64'):
                        trace.verified_live_driver(package.name)
                with patch.object(trace, 'registered_driver', return_value=root / 'x86' / dll.name):
                    with self.assertRaisesRegex(AssertionError, 'registered x64 driver'):
                        trace.verified_live_driver(package.name)

    def test_index_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'file').touch()
            key = pair.digest(root / 'file')
            for path in ('../file', '/file', 'C:/file', r'..\file', 'file:stream', 'file', 'FILE'):
                index = root / 'index'
                index.write_text(f'{key}  file\n{key}  {path}\n')
                with self.assertRaisesRegex(ValueError, 'Invalid or duplicate'):
                    pair.index(root, 'index', pair.digest(index))

    def replay(self, admin, start, action, fault=None):
        with tempfile.TemporaryDirectory() as d:
            parent = Path(d)
            root = parent / 'SQLiteODBC-CIS'
            if start:
                shutil.copytree(self.trials[start], root)
            package = start
            calls, connections, profiles = [], [], []
            reg = SimpleNamespace(KEY_WOW64_64KEY=64, KEY_WOW64_32KEY=32, REG_DWORD=4, REG_SZ=1)

            def exists(key, view, hive=None):
                return bool(package) and (
                    key not in (t.PRODUCT, t.LEGACY) or (key == t.PRODUCT and view == 64)
                )

            def value(key, name, view, hive=None):
                if not package:
                    return None
                dll = str(root / ('x64' if view == 64 else 'x86') / 'sqlite3odbc-cis.dll')
                result = {
                    'DisplayName': 'SQLite3 ODBC CIS fork',
                    'DisplayVersion': t.LABEL[package],
                    'InstallLocation': str(root),
                    'UninstallString': f'"{root / "uninstall.exe"}"',
                    'Components': 16 if fault == 'mask' else 31,
                    t.odbc.DRIVER: 'Installed',
                    'Driver': dll,
                    'Setup': dll,
                    'DriverODBCVer': '03.80',
                    'UsageCount': 1,
                }[name]
                return result, reg.REG_DWORD if isinstance(result, int) else reg.REG_SZ

            def wizard(path, switches):
                nonlocal package
                calls.append(path)
                if package:
                    self.assertEqual((path, switches), (root / 'uninstall.exe', '/CISREMOVE=all'))
                    root.rename(parent / f'removed-{len(calls)}')
                    package = None
                    if fault == 'marker':
                        profiles[0].write_bytes(b'changed')
                else:
                    self.assertEqual(switches, '/CISARCH=both /CISCOMPONENTS=7')
                    package = path.parent
                    self.assertEqual(path, t.INSTALLER[package])
                    shutil.copytree(self.trials[package], root)

            @contextmanager
            def profile(marker, dll):
                profiles.append(marker)
                if fault != 'recovery':
                    yield 'temporary'
                    return
                # The first checkpoint passed. Lose the return installer before removal.
                installer = t.INSTALLER[self.old]
                saved = installer.with_suffix('.missing')
                installer.rename(saved)
                try:
                    yield 'temporary'
                finally:
                    saved.rename(installer)

            def connect(arch, name, work):
                self.assertEqual((arch, name), ('x64', 'temporary'))
                connections.append(package)

            def snapshot(name):
                return 'changed' if fault == 'dsn' and calls else 'unchanged'

            if fault == 'missing':
                (root / 'x86/cis-snapshot.exe').rename(parent / 'missing')
            if fault == 'extra':
                (root / 'extra.txt').touch()
            if fault in ('dll', 'uninstall'):
                (root / ('uninstall.exe' if fault == 'uninstall' else 'x64/sqlite3odbc-cis.dll')).write_bytes(
                    b'x'
                )
            kernel = SimpleNamespace(
                GetACP=lambda: 1251, GetThreadLocale=lambda: 0x419, AreFileApisANSI=lambda: 1
            )
            output = StringIO()
            stubs = dict(
                exists=exists,
                value=value,
                wizard=wizard,
                wait_combined_removal=Mock(),
                connect=connect,
                profile=profile,
                profile_snapshot=snapshot,
                HERE=self.here,
            )
            shell = SimpleNamespace(IsUserAnAdmin=lambda: admin)
            with patch.multiple(t, **stubs), patch.dict(sys.modules, winreg=reg), patch.multiple(
                station,
                HERE=self.here,
                NEW=self.new,
                DATA=self.here.parents[1] / 'acceptance' / self.here.name,
                compare=Mock(return_value=['x86 W'] if fault == 'identity' else []),
                regression=Mock(),
                remaining_checks=Mock(),
                diagnostic=Mock(),
                installed_cli=Mock(),
            ), patch('test_pyodbc.checked_wheel'), patch.dict(
                os.environ, ProgramFiles=d, PROCESSOR_ARCHITECTURE='AMD64'
            ), patch.object(t.C, 'WinDLL', create=True, return_value=shell), patch.object(
                t.C, 'windll', create=True, new=SimpleNamespace(kernel32=kernel)
            ), patch.object(
                sys, 'getwindowsversion', create=True, return_value=SimpleNamespace(build=0)
            ), redirect_stdout(output):
                errors = {
                    'missing': 'Missing:',
                    'extra': 'Additional:',
                    'mask': 'Components',
                    'dll': 'Installed file mismatch',
                    'uninstall': 'uninstaller',
                    'dsn': 'marker changed before setup',
                    'marker': 'marker changed before setup',
                    'restart': 'Cycle must start',
                    'identity': 'Stopped before removal',
                    'recovery': self.plan['previous']['installer'],
                    'resume': 'Resume requires the verified installed candidate',
                }
                if fault:
                    error = dict(identity=ValueError, resume=ValueError, recovery=FileNotFoundError).get(
                        fault, RuntimeError
                    )
                    with self.assertRaisesRegex(error, errors[fault]):
                        station.execute(action, self.pin, parent, self.plan, self.files)
                    self.assertEqual(len(calls), int(fault in ('marker', 'dsn')))
                else:
                    station.execute(action, self.pin, parent, self.plan, self.files)
                    if action in t.LIVE_CLIENTS:
                        self.assertEqual((calls, profiles, connections), ([], [], []))
                        self.assertIn('PASS verified live client ' + action, output.getvalue())
                    elif action == 'resume-international':
                        self.assertEqual((calls, profiles, connections), ([], [], []))
                        station.compare.assert_not_called()
                        station.regression.assert_not_called()
                        station.remaining_checks.assert_called_once()
                        station.diagnostic.assert_called_once()
                        station.installed_cli.assert_called_once()
                        self.assertIn('remaining checks from international', output.getvalue())
                        self.assertNotIn('cycle and regression', output.getvalue())
                    elif action == 'cycle':
                        self.assertEqual(connections, [self.old, self.new, self.old, self.new])
                        self.assertEqual((len(profiles), len(calls)), (1, 6))
                    else:
                        expected = self.old if action == 'rollback' else self.new
                        self.assertEqual(package, expected)
                        if action == 'rollback':
                            self.assertEqual(station.compare.call_args.args[-1], self.old)
                        self.assertEqual(len(calls), 0 if start == expected else 2 if start else 1)
                self.assertEqual('WARNING Administrator' in output.getvalue(), admin)

    def test_live_clients_without_wizards(self):
        if self.plan['schema'] == 2:
            for action in t.LIVE_CLIENTS:
                with self.assertRaisesRegex(ValueError, 'Resume kit only'):
                    self.replay(True, self.new, action)
            return
        original = sys.argv
        for action, (script, *args) in t.LIVE_CLIENTS.items():
            with self.subTest(action=action), patch('runpy.run_path') as run:
                argv = []
                run.side_effect = lambda *a, **kw: argv.extend(sys.argv)
                self.replay(True, self.new, action)
                self.assertEqual(argv, [str(self.here / script), self.new.name, *args])
                self.assertIs(sys.argv, original)
                run.reset_mock()
                self.replay(False, self.new, action, 'dll')
                run.assert_not_called()
                run.side_effect = SystemExit(1)
                with self.assertRaisesRegex(RuntimeError, 'ended early'):
                    self.replay(False, self.new, action)
                self.assertIs(sys.argv, original)

    def test_resume_without_wizards(self):
        for admin in (False, True):
            for start in (self.old, self.new, None):
                with self.subTest(admin=admin, start=start):
                    self.replay(admin, start, 'resume-international', None if start == self.new else 'resume')
            self.replay(admin, self.new, 'resume-international', 'dll')

    def test_transition(self):
        if self.plan['schema'] == 2:
            for admin in (False, True):
                for action in ('cycle', 'upgrade', 'rollback'):
                    with self.assertRaisesRegex(ValueError, 'Resume kit only'):
                        self.replay(admin, self.new, action)
                for fault in ('missing', 'extra', 'mask', 'dll', 'uninstall'):
                    self.replay(admin, self.new, 'resume-international', fault)
            return
        for admin in (False, True):
            for start in (self.old, self.new, None):
                for action in ('upgrade', 'rollback', 'cycle'):
                    with self.subTest(admin=admin, action=action, start=start):
                        self.replay(
                            admin,
                            start,
                            action,
                            'restart' if action == 'cycle' and start != self.old else None,
                        )
                if start:
                    for fault in ('missing', 'extra', 'mask', 'dll', 'uninstall'):
                        with self.subTest(admin=admin, start=start, fault=fault):
                            self.replay(admin, start, 'upgrade', fault)
            self.replay(admin, self.old, 'upgrade', 'identity')
            self.replay(admin, self.new, 'rollback', 'recovery')
            self.replay(admin, self.old, 'cycle', 'recovery')
            for fault in ('marker', 'dsn'):
                self.replay(admin, self.old, 'cycle', fault)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--replay']:
        _, _, folder, pin, previous, candidate = sys.argv
        REPLAY = Path(folder).resolve(), pin, Path(previous).resolve(), Path(candidate).resolve()
        del sys.argv[1:]
    unittest.main()
