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
    (data / 'fixture').write_bytes(b'evidence')
    fix = prepare.manifest(data)
    (data / pair.SUMS).rename(data / pair.FIXTURES)
    shutil.copy(data / pair.FIXTURES, here / pair.FIXTURES)
    for name in ('windows_pair.py', 'windows_station.py', 'transition_windows.py'):
        (here / name).touch()
    for arch in t.ARCHES:
        for tool in ('win32-abi.exe', 'version.exe'):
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
                if pair.observed(folder, record['manifest'], trial) != record:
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
                yield 'temporary'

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
                compare=Mock(return_value=[]),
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
                    'resume': 'Resume requires the verified installed candidate',
                }
                if fault:
                    with self.assertRaisesRegex(ValueError if fault == 'resume' else RuntimeError, errors[fault]):
                        station.execute(action, self.pin, parent, self.plan, self.files)
                    self.assertEqual(len(calls), int(fault in ('marker', 'dsn')))
                else:
                    station.execute(action, self.pin, parent, self.plan, self.files)
                    if action == 'resume-international':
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
                        self.assertEqual(len(calls), 0 if start == expected else 2 if start else 1)
                self.assertEqual('WARNING Administrator' in output.getvalue(), admin)

    def test_resume_without_wizards(self):
        for admin in (False, True):
            for start in (self.old, self.new, None):
                with self.subTest(admin=admin, start=start):
                    self.replay(admin, start, 'resume-international', None if start == self.new else 'resume')
            self.replay(admin, self.new, 'resume-international', 'dll')

    def test_transition(self):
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
            for fault in ('marker', 'dsn'):
                self.replay(admin, self.old, 'cycle', fault)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--replay']:
        _, _, folder, pin, previous, candidate = sys.argv
        REPLAY = Path(folder).resolve(), pin, Path(previous).resolve(), Path(candidate).resolve()
        del sys.argv[1:]
    unittest.main()
