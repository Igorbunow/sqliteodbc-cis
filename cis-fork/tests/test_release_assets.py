"""Offline release layout checks with synthetic inputs and no signing or network access."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import shutil
from pathlib import Path
import runpy
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

assets = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'packaging/release-assets.py'))
VERSION = '0.12.0'
COMMIT = 'a' * 40
SETUP = f'sqliteodbc-cis-windows-{VERSION}.exe'
LIBRARY = f'sqlite3odbc-cis-{VERSION}.so'


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / 'assets'
        self.win = self.root / 'windows'
        self.linux = self.root / 'linux'
        self.windows_files = assets['WINDOWS'] | {SETUP, 'x86/cis-snapshot.exe',
                                                   'x64/cis-snapshot.exe', 'arm64/cis-snapshot.exe'}
        self.fixture(self.win, self.windows_files, 'windows-x86-x64-arm64',
                     'authenticode=test-signed\nauthenticode_timestamp=none')
        self.linux_files = assets['LINUX'] | {LIBRARY, 'cis-snapshot', 'cis-odbc', 'libodbc.so.2',
                                               'unixODBC-LICENSE.txt', 'unixODBC-source.tar.gz'}
        self.arm = self.root / 'arm64'
        extra = ('i386', 'amd64-musl', 'arm64-musl', 'i386-musl',
                 'armhf', 'riscv64', 'armhf-musl', 'riscv64-musl')
        self.extra = {key: self.root / key for key in extra}
        for key, folder in dict(amd64=self.linux, arm64=self.arm, **self.extra).items():
            libc = 'musl' if key.endswith('-musl') else 'glibc'
            self.fixture(folder, self.linux_files, 'linux-' + key, f'sqlite_version=3.55.0\nlibc={libc}')
            (folder / 'cis-odbc').chmod(0o755)
            (folder / 'sqlite3').chmod(0o755)
            (folder / 'cis-snapshot').chmod(0o755)

        self.mac = self.root / assets['macos_name'](VERSION)
        self.zip = self.mac.with_suffix(self.mac.suffix + '.zip')
        self.make_mac()
        self.trials = assets['windows_trials'](VERSION)
        self.receipts = {}
        for key in self.trials:
            self.make_trial(key)

    def make_trial(self, key, *, commit=COMMIT, sqlite='3.53.4'):
        name = self.trials[key]
        target, files = assets['TRIALS'][key]
        folder = self.root / key
        folder.mkdir(exist_ok=True)
        pkg = self.root / name
        self.fixture(pkg, files, target,
                     f'sqlite_profile=windows-xp\nsqlite_version={sqlite}\nauthenticode=unsigned')
        info = pkg / 'build-info.txt'
        info.write_text(info.read_text().replace('mode=local', 'mode=experimental').replace(COMMIT, commit))
        assets['write_sums'](pkg, files)
        with zipfile.ZipFile(folder / (name + '.zip'), 'w') as archive:
            for path in pkg.rglob('*'):
                if path.is_file():
                    archive.write(path, path.relative_to(self.root))
        if key == 'xp':
            (folder / (name + '.exe')).write_bytes(b'XP setup')
        assets['write_sums'](folder, assets['trial_assets'](key, name))
        self.receipts[key] = sha256((folder / 'SHA256SUMS').read_bytes()).hexdigest()

    def trial_inputs(self):
        options = []
        for key, receipt in self.receipts.items():
            options.extend(['--' + key, str(self.root / key), '--' + key + '-sha256', receipt])
        return options

    def make_mac(self, *, cpu=0x0100000c, commit=COMMIT, executable=True):
        self.fixture(self.mac, assets['MAC_FILES'], 'macos-universal2',
                     'sqlite_version=3.55.0\nminimum=14.0')
        info = self.mac / 'build-info.txt'
        info.write_text(info.read_text().replace('mode=local', 'mode=experimental').replace(COMMIT, commit))
        for name in assets['MAC_PROGRAMS']:
            file = self.mac / name
            # Header-only Mach-O fixtures, never executed.
            header = struct.pack('>II', 0xcafebabe, 2)
            slices = b''
            for arch in (0x01000007, cpu):
                header += struct.pack('>IIIII', arch, 0, 48 + len(slices), 32, 0)
                kind = 2 if name == 'sqlite3' else 6
                slices += struct.pack('<IIII16x', 0xfeedfacf, arch, 0, kind)
            file.write_bytes(header + slices)
            file.chmod(0o755 if executable else 0o644)
        assets['write_sums'](self.mac, assets['MAC_FILES'])
        with zipfile.ZipFile(self.zip, 'w') as archive:
            for file in self.mac.iterdir():
                archive.write(file, f'{self.mac.name}/{file.name}')
        self.receipt = sha256(self.zip.read_bytes()).hexdigest()

    def fixture(self, folder, names, target, status):
        for name in names:
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        (folder / 'build-info.txt').write_text(
            f'package={VERSION}\nmode=local\ncommit={COMMIT}\ntree=clean\nsqlite_source=bundled\n'
            f'target={target}\n{status}\n')
        assets['write_sums'](folder, names)

    def invoke(self, action, *options, commit=COMMIT):
        args = ['release-assets.py', action, str(self.output), '--commit', commit,
                '--version', VERSION, '--run', '1234', *options]
        if action == 'create':
            args.extend(self.trial_inputs())
            args.extend(['--macos', str(self.zip), '--macos-sha256', self.receipt])
            args.extend(['--windows', str(self.win), '--linux', str(self.linux), '--arm64', str(self.arm)])
            for name, folder in self.extra.items():
                args.extend(['--' + name, str(folder)])
        with patch.object(sys, 'argv', args), redirect_stdout(io.StringIO()):
            assets['main']()

    def refresh(self):
        assets['write_sums'](self.output, {p.name for p in self.output.iterdir()} - {'SHA256SUMS'})

    def test_round_trip(self):
        self.invoke('create')
        extracted = self.root / 'unpacked'
        self.invoke('verify', '--extract', str(extracted))
        self.assertEqual(len(list(self.output.iterdir())), 18)
        for key, name in self.trials.items():
            for file in assets['trial_assets'](key, name):
                self.assertEqual((self.output / file).read_bytes(), (self.root / key / file).read_bytes())
        self.assertEqual((self.output / self.zip.name).read_bytes(), self.zip.read_bytes())
        self.assertTrue((extracted / self.mac.name / 'sqlite3').stat().st_mode & 0o111)
        for arch in ('amd64', 'i386', 'arm64', 'armhf', 'riscv64'):
            for suffix in ('', '-musl'):
                name = f'sqliteodbc-cis-linux-{arch}{suffix}-{VERSION}.tar.gz'
                self.assertTrue((self.output / name).is_file(), name)
        self.assertEqual(next(extracted.rglob(SETUP)).read_bytes(), (self.output / SETUP).read_bytes())
        tools = list(extracted.rglob('cis-snapshot'))
        self.assertEqual(len(tools), 10)
        self.assertTrue(all(tool.stat().st_mode & 0o111 for tool in tools))
        self.assertEqual(len(list(extracted.rglob('cis-snapshot.exe'))), 6)
        self.assertTrue(next(extracted.rglob('sqlite3')).stat().st_mode & 0o111)
        self.assertTrue(next(extracted.rglob('cis-odbc')).stat().st_mode & 0o111)
        self.assertIn('mode=local', (self.win / 'build-info.txt').read_text())

    def test_list_for_download_and_attestation(self):
        for version, count in [('0.8.0', 5), ('0.9.0', 6), ('0.10.0-alpha.1', 10),
                               ('0.10.0-alpha.4.test.1234.1', 14), ('0.10.0', 14),
                               ('0.11.0-test.1234.1', 14), ('0.11.0', 14), ('0.12.0-alpha.6', 14),
                               ('0.12.0-rc.1.test.1234.1', 15), ('0.12.0-rc.2', 15),
                               ('0.12.0-rc.3.test.1234.1', 18), (VERSION, 18), ('0.13.0', 18)]:
            argv = ['release-assets.py', 'list', '--version', version]
            with patch.object(sys, 'argv', argv), redirect_stdout(io.StringIO()) as out:
                assets['main']()
            files = out.getvalue().splitlines()
            self.assertEqual(len(files), count)
            self.assertEqual(files, sorted(set(files)))
            self.assertIn('SHA256SUMS', files)
            with patch.object(sys, 'argv', argv + ['--architectures']), redirect_stdout(io.StringIO()) as out:
                assets['main']()
            arches = json.loads(out.getvalue())
            self.assertEqual(arches, [a for a in assets['linux_targets'](version) if not a.endswith('-musl')])
            if version == VERSION:
                self.invoke('create')
                self.assertEqual(files, sorted(p.name for p in self.output.iterdir()))

    def test_trial_receipt(self):
        self.receipts['legacy'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'legacy receipt differs'):
            self.invoke('create')

    def test_missing_xp(self):
        del self.receipts['xp']
        with self.assertRaisesRegex(ValueError, 'Missing xp package'):
            self.invoke('create')

    def test_trial_commit(self):
        self.make_trial('xp', commit='b' * 40)
        with self.assertRaisesRegex(ValueError, 'Wrong commit'):
            self.invoke('create')

    def test_trial_engine(self):
        self.make_trial('legacy', sqlite='3.55.0')
        with self.assertRaisesRegex(ValueError, 'Wrong legacy SQLite profile'):
            self.invoke('create')

    def test_setup_substitution(self):
        self.invoke('create')
        (self.output / (self.trials['xp'] + '.exe')).write_bytes((self.output / SETUP).read_bytes())
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'xp build manifest differs'):
            self.invoke('verify')

    def test_legacy_extra_member(self):
        self.invoke('create')
        with zipfile.ZipFile(self.output / (self.trials['legacy'] + '.zip'), 'a') as archive:
            archive.writestr('../extra', b'x')
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'Windows ZIP contents'):
            self.invoke('verify')

    def test_mac_requires_both_architectures(self):
        self.make_mac(cpu=0x01000007)
        with self.assertRaisesRegex(ValueError, 'repeated Mac slice'):
            self.invoke('create')

    def test_mac_requires_build_receipt(self):
        self.receipt = '0' * 64
        with self.assertRaisesRegex(ValueError, 'macOS receipt differs'):
            self.invoke('create')

    def test_mac_wrong_revision(self):
        self.make_mac(commit='b' * 40)
        with self.assertRaisesRegex(ValueError, 'Wrong commit'):
            self.invoke('create')

    def test_mac_bad_permissions(self):
        self.make_mac(executable=False)
        with self.assertRaisesRegex(ValueError, 'lacks execute permission'):
            self.invoke('create')

    def test_mac_missing_from_download(self):
        self.invoke('create')
        (self.output / self.zip.name).unlink()
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'Unexpected files'):
            self.invoke('verify')

    def test_mac_extra_member(self):
        self.invoke('create')
        with zipfile.ZipFile(self.output / self.zip.name, 'a') as archive:
            archive.writestr('../extra', b'x')
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'macOS ZIP contents'):
            self.invoke('verify')

    def test_snapshot_requires_execute_permission(self):
        (self.extra['riscv64-musl'] / 'cis-snapshot').chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'cis-snapshot lacks execute permission'):
            self.invoke('create')

    def test_ci_linux_root(self):
        root = self.root / 'transfer'
        root.mkdir()
        for arch, source in dict(amd64=self.linux, arm64=self.arm, **self.extra).items():
            shutil.copytree(source, root / arch)
        args = ['release-assets.py', 'create', str(self.output), '--version', VERSION, '--commit', COMMIT,
                '--macos', str(self.zip), '--macos-sha256', self.receipt,
                '--windows', str(self.win), '--linux-root', str(root), '--run', '1234', *self.trial_inputs()]
        with patch.object(sys, 'argv', args), redirect_stdout(io.StringIO()):
            (root / 'riscv64-musl').rename(root / 'other')
            with self.assertRaisesRegex(ValueError, 'exactly the selected'):
                assets['main']()
            (root / 'other').rename(root / 'riscv64-musl')
            assets['main']()
        self.invoke('verify')

    def test_previous_targets(self):
        for version in ('0.9.0', '0.9.0-rc.3', '0.9.0-test.42'):
            self.assertEqual(assets['linux_targets'](version), ('amd64', 'arm64'))
        self.assertEqual(assets['linux_targets']('0.8.0'), ('amd64',))

        self.assertEqual(len(assets['linux_targets']('0.10.0-alpha.1')), 6)
        self.assertEqual(len(assets['linux_targets']('0.10.0-alpha.2')), 10)

    def test_snapshot_boundary(self):
        for version, included in [('0.10.0', False), ('0.11.0-alpha.5.test.1', False),
                                  ('0.11.0-alpha.6', True), ('0.11.0-alpha.10', True),
                                  ('0.11.0-rc.1', True), ('0.11.0', True)]:
            _, files = assets['windows_layout'](version)
            for arch in ('x86', 'x64', 'arm64'):
                self.assertEqual(f'{arch}/cis-snapshot.exe' in files, included)
            self.assertEqual('cis-snapshot' in assets['linux_files_for'](version), included)

    def test_windows_arm64_boundary(self):
        for version in ('0.8.0', '0.9.0', '0.10.0-alpha.3', '0.10.0-alpha.2.test.9'):
            target, files = assets['windows_layout'](version)
            self.assertEqual(target, 'windows-x86-x64')
            self.assertNotIn('arm64/sqlite3.exe', files)
        for version in ('0.10.0-alpha.4', '0.10.0-alpha.10', '0.10.0-rc.1', VERSION):
            target, files = assets['windows_layout'](version)
            self.assertEqual(target, 'windows-x86-x64-arm64')
            self.assertIn('arm64/sqlite3.exe', files)
        (self.win / 'arm64/sqlite3odbc-cis.dll').unlink()
        with self.assertRaisesRegex(ValueError, 'Unexpected files'):
            self.invoke('create')

    def test_incompatible_new_targets(self):
        for name in ('armhf', 'riscv64', 'armhf-musl', 'riscv64-musl'):
            with self.subTest(target=name):
                self.extra[name] = self.arm
                with self.assertRaisesRegex(ValueError, 'Wrong target'):
                    self.invoke('create')
                self.extra[name] = self.root / name

    def test_missing_musl_build(self):
        del self.extra['i386-musl']
        with self.assertRaisesRegex(ValueError, 'Missing linux-i386-musl'):
            self.invoke('create')

    def test_mislabeled_libc(self):
        folder = self.extra['arm64-musl']
        info = folder / 'build-info.txt'
        info.write_text(info.read_text().replace('libc=musl', 'libc=glibc'))
        assets['write_sums'](folder, self.linux_files)
        with self.assertRaisesRegex(ValueError, 'Wrong libc'):
            self.invoke('create')

    def test_wrong_arm_target(self):
        self.arm = self.linux
        with self.assertRaisesRegex(ValueError, 'Wrong target'):
            self.invoke('create')

    def test_missing_arm_archive(self):
        self.invoke('create')
        next(self.output.glob('*arm64*.tar.gz')).unlink()
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'Unexpected files'):
            self.invoke('verify')

    def test_original_linux_layout(self):
        self.assertEqual(assets['linux_files_for']('0.8.0'), {
            'build-info.txt', 'README.md', 'license.terms', 'UNICODE-LICENSE.txt',
            'sqlite3', 'deploy-linux.py', 'odbc.ini.example', 'sqlite3odbc-cis-0.8.0.so'})

    def test_manager_files_required(self):
        for name in ('cis-odbc', 'libodbc.so.2', 'unixODBC-LICENSE.txt', 'unixODBC-source.tar.gz'):
            with self.subTest(name=name):
                item = self.linux / name
                item.rename(self.root / name)
                assets['write_sums'](self.linux, self.linux_files - {name})
                with self.assertRaisesRegex(ValueError, 'Unexpected files'):
                    self.invoke('create')
                (self.root / name).rename(item)

    def test_launcher_must_be_executable(self):
        (self.linux / 'cis-odbc').chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'cis-odbc lacks execute permission'):
            self.invoke('create')

    def test_unsigned_requires_test_mode(self):
        self.fixture(self.win, self.windows_files, 'windows-x86-x64-arm64',
                     'authenticode=unsigned\nauthenticode_timestamp=not-applicable')
        with self.assertRaisesRegex(ValueError, 'signed Windows'):
            self.invoke('create')
        self.invoke('create', '--mode', 'test')
        with self.assertRaisesRegex(ValueError, 'Wrong mode'):
            self.invoke('verify')

    def test_wrong_source_revision(self):
        self.invoke('create')
        with self.assertRaisesRegex(ValueError, 'Wrong commit'):
            self.invoke('verify', commit='b' * 40)

    def test_different_standalone_installer(self):
        self.invoke('create')
        (self.output / SETUP).write_bytes(b'other build')
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'Installer differs'):
            self.invoke('verify')

    def test_changed_input_or_extra_file(self):
        (self.win / 'x86/sqlite3.exe').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Checksum mismatch'):
            self.invoke('create')
        (self.win / 'other.txt').touch()
        with self.assertRaisesRegex(ValueError, 'Unexpected files'):
            self.invoke('create')

    def test_unexpected_archive_entry(self):
        self.invoke('create')
        with zipfile.ZipFile(next(self.output.glob('*windows*.zip')), 'a') as archive:
            archive.writestr('extra.txt', b'not part of this build')
        self.refresh()
        with self.assertRaisesRegex(ValueError, 'ZIP contents'):
            self.invoke('verify')


if __name__ == '__main__':
    unittest.main()
