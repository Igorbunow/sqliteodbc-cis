"""Offline Windows transition checks. No real registry, UAC or installer."""
from contextlib import nullcontext, redirect_stdout
from hashlib import sha256
from io import StringIO
from itertools import product
from pathlib import Path
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import ANY, Mock, patch

import test_altium_plain as altium
import transition_windows as transition


class RemovalTests(unittest.TestCase):
    def setUp(self):
        reg = SimpleNamespace(KEY_WOW64_64KEY=64, KEY_WOW64_32KEY=32, REG_DWORD=4)
        odbc = SimpleNamespace(ODBC_INST='ODBC', DRIVER='CIS')
        registry = patch.multiple(transition, reg=reg, odbc=odbc, create=True,
                                  exists=Mock(return_value=False), value=Mock(return_value=None))
        registry.start()
        self.addCleanup(registry.stop)

    def test_only_setup_can_review_a_remaining_folder(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0)
            with patch.object(Path, 'lstat', return_value=info):
                transition.state(root, None, before_setup=True)
                with self.assertRaisesRegex(RuntimeError, 'directory still present'):
                    transition.state(root, None)
                pending = root / 'uninstall.exe.cis-remove'
                pending.write_bytes(b'untouched')
                transition.state(root, None, before_setup=True)
                self.assertEqual(pending.read_bytes(), b'untouched')
                info.st_file_attributes = stat.FILE_ATTRIBUTE_REPARSE_POINT
                with self.assertRaisesRegex(RuntimeError, 'redirect'):
                    transition.state(root, None, before_setup=True)

    def test_registry_checks_precede_recovery(self):
        for view in (32, 64):
            for key in (transition.PRODUCT, transition.LEGACY, r'ODBC\CIS'):
                transition.exists.side_effect = lambda k, v, expected=(key, view): (k, v) == expected
                with self.assertRaisesRegex(RuntimeError, 'Unexpected'):
                    transition.state(Path('unused'), None, before_setup=True)
            transition.exists.side_effect = None
            transition.value.side_effect = lambda k, n, v, expected=view: 'Installed' if v == expected else None
            with self.assertRaisesRegex(RuntimeError, 'ODBC registration'):
                transition.state(Path('unused'), None, before_setup=True)
            transition.value.side_effect = None

    def test_busy_wizard_can_outlive_startup_deadline(self):
        kernel = Mock()
        kernel.OpenMutexW.side_effect = [7, 7, None]
        with patch.object(transition.C, 'WinDLL', create=True, return_value=kernel), \
                patch.object(transition.C, 'get_last_error', create=True, return_value=2), \
                patch.object(transition.time, 'monotonic', side_effect=[0, 1, 300]), \
                patch.object(transition.time, 'sleep') as wait:
            transition.wait_combined_removal()
            self.assertEqual(wait.call_count, 2)
            self.assertEqual(kernel.CloseHandle.call_count, 2)

    def test_access_is_only_informational(self):
        for admin in (False, True):
            output = StringIO()
            shell = SimpleNamespace(IsUserAnAdmin=lambda: admin)
            with patch.object(transition.C, 'WinDLL', create=True, return_value=shell), redirect_stdout(output):
                transition.report_access()
                print('next check')
            self.assertEqual('WARNING' in output.getvalue(), admin)
            self.assertTrue(output.getvalue().endswith('next check\n'))

    def test_lock_guidance_is_specific_to_sharing_errors(self):
        for code in (16, 32, 33, 170, 1224, 5, 1223):
            error = PermissionError()
            error.winerror = code
            error.filename = 'example.dll'
            output = StringIO()
            with redirect_stdout(output):
                transition.explain_failure(error, 'transition.log')
            message = output.getvalue()
            self.assertIn('transition.log', message)
            self.assertEqual('Retry' in message, code not in (5, 1223))
            if code == 5:
                self.assertIn('denied', message)
            elif code == 1223:
                self.assertIn('cancelled', message)
            else:
                for word in ('example.dll', '.exit', 'terminal'):
                    self.assertIn(word, message)

    def test_snapshot_in_both_pinned_manifests_without_version_registration(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(transition, 'check_path'):
            previous, candidate = (Path(temp) / name for name in ('old', 'new'))
            for folder in (previous, candidate):
                folder.mkdir()
                manifest = folder / 'SHA256SUMS'
                for arches in ((), ('x64',), ('x86',), ('x86', 'x64')):
                    data = ''.join('0' * 64 + f'  {a}/cis-snapshot.exe\n' for a in arches).encode()
                    manifest.write_bytes(data)
                    with patch.dict(transition.PACKAGES, {folder: (sha256(data).hexdigest(),)}):
                        if len(arches) == 1:
                            with self.assertRaisesRegex(RuntimeError, 'Incomplete'):
                                transition.has_snapshot(folder)
                        else:
                            self.assertEqual(transition.has_snapshot(folder), bool(arches))
                        manifest.write_bytes(data + b'changed')
                        with self.assertRaisesRegex(RuntimeError, 'Unexpected manifest'):
                            transition.has_snapshot(folder)

    def test_report_missing_and_additional_entries(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'other').touch()
            transition.check_inventory(root, {Path('other')})
            with self.assertRaisesRegex(RuntimeError, r"Missing: 'tool.exe'\nAdditional: 'other'"):
                transition.check_inventory(root, {Path('tool.exe')})

    def test_missing_test_dsn_is_distinct_from_changed_value(self):
        transition.reg.HKEY_CURRENT_USER = 1
        transition.reg.REG_SZ = 1
        transition.odbc.ODBC_INI = 'ODBC'
        for entry, status in [(None, 'missing'), (('other', 1), 'changed')]:
            transition.value.return_value = entry
            with self.assertRaisesRegex(RuntimeError, f'Temporary User DSN trial is {status}'):
                transition.profile_snapshot('trial')


class AltiumBrowseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.db = self.folder / 'Parts.db'
        self.trace = self.folder / 'driver-browse.log'

    def write_trace(self, *, readonly=1, second='Capacitors', extra=''):
        self.trace.write_text(
            f"-- sqlite3_open: '{self.db}'\n"
            f'-- access app_ro=0 unicode_search=0 actual_ro={readonly}\n'
            f'Select * From Resistors;\nSelect * From {second};\n{extra}', encoding='utf-8')

    def run_client(self, *options, reply='Y'):
        dll = self.folder / 'driver.dll'
        dll.write_bytes(b'test')
        reg, name = object(), 'disposable'
        with patch.dict(sys.modules, winreg=reg), \
                patch.object(sys, 'argv', ['test_altium_plain.py', 'cis-1234567', *options]), \
                patch.multiple(altium, verified_live_driver=Mock(return_value=dll),
                               verified_driver=Mock(return_value=dll), update=Mock(),
                               provider_check=Mock(), user_dsn=Mock(return_value=nullcontext(name)),
                               profile=Mock(), odbc=Mock(),
                               library=Mock(return_value=self.folder / 'Plain.DbLib')), \
                patch('builtins.input', side_effect=[reply]) as read:
            altium.run(self.folder, Mock())
            altium.update.assert_not_called()
            if options:
                read.assert_not_called()
                altium.provider_check.assert_called_once()
                altium.library.assert_not_called()
            else:
                read.assert_called_once()
                altium.provider_check.assert_not_called()
                altium.odbc.assert_called_once_with(name, ANY, readonly=True)
                altium.profile.assert_called_with(reg, name, self.db, self.trace, readonly=True)

    def test_one_confirmation_for_both_screenshots(self):
        self.write_trace()
        self.run_client(reply='y')

    def test_acknowledgement_does_not_replace_evidence(self):
        self.write_trace(second='Resistors')
        with self.assertRaisesRegex(AssertionError, 'table reads'):
            self.run_client()

    def test_reject_writable_open_or_write_sql(self):
        self.write_trace(readonly=0)
        with self.assertRaisesRegex(AssertionError, 'access mode'):
            altium.inspect(self.trace, self.db, Mock())
        self.write_trace(extra='UPDATE Resistors SET Description=NULL;')
        with self.assertRaisesRegex(AssertionError, 'Unexpected write'):
            altium.inspect(self.trace, self.db, Mock())

    def test_confirmation_does_not_accept_changed_data(self):
        self.write_trace()
        with patch.object(altium, 'snapshot', side_effect=[{}, {}, {'changed': True}]):
            with self.assertRaisesRegex(AssertionError, 'Unexpected change during Altium'):
                self.run_client()

    def test_stop_before_trace_review(self):
        with self.assertRaisesRegex(RuntimeError, 'Stopped at'):
            self.run_client(reply='!')

    def test_providers_only_has_no_interactive_step(self):
        self.run_client('--providers-only')


class InternationalTests(unittest.TestCase):
    def test_candidate_identity(self):
        for target, previous in ((transition.ALPHA121, transition.DRAFT11),
                                 (transition.ALPHA122, transition.ALPHA121),
                                 (transition.RC12, transition.ALPHA126),
                                 (transition.RC122, transition.RC12),
                                 (transition.RC123, transition.RC122),
                                 (transition.DRAFT12, transition.RC123)):
            self.assertEqual(transition.PREVIOUS[target], previous)
            self.assertIn(target, transition.INTERNATIONAL_KITS)
            self.assertIn(target, transition.SNAPSHOT_KITS)
            self.assertEqual(transition.LABEL[target], transition.PACKAGES[target][2])
            self.assertEqual(transition.INSTALLER[target].parent, target)
            self.assertRegex(transition.REMOVERS[target], '^[a-f0-9]{64}$')
            self.assertRegex(transition.PACKAGES[target][0], '^[a-f0-9]{64}$')

    def test_live_draft_only_runs_verified_client_and_restores_arguments(self):
        draft = transition.DRAFT12
        folder = draft.parents[1] / 'tests' / draft.name
        inputs = {'CIS_TYPES.DBC', 'orcad_cis_types.db', 'template.DBC', 'Template.DbLib'}
        files = {'FIXTURE-SHA256SUMS': 'pin'}
        original = sys.argv
        with patch.multiple(transition, HERE=folder, packages=Mock(), state=Mock(),
                            verify=Mock(return_value=dict.fromkeys(inputs))), patch('runpy.run_path') as run:
            for name, (script, *args) in transition.LIVE12.items():
                files[script] = 'hash'
                observed = []
                run.side_effect = lambda *a, **kw: observed.extend(sys.argv)
                transition.live12('root', files, name)
                self.assertEqual(observed, [str(folder / script), draft.name, *args])
                self.assertIs(original, sys.argv)
            transition.packages.assert_called_with(draft)
            transition.state.assert_called_with('root', draft)
            run.reset_mock()
            transition.verify.return_value = {}
            with self.assertRaisesRegex(RuntimeError, 'Missing live CAD fixture'):
                transition.live12('root', files, 'altium')
            run.assert_not_called()

    def test_rc12_switch_and_resume(self):
        for rc in transition.RC_UI:
            with self.subTest(rc=rc):
                self.check_switch(rc, transition.PREVIOUS[rc])

    def check_switch(self, rc, previous):
        root, log = Path('installed'), Path('logs')
        reg = SimpleNamespace(KEY_WOW64_64KEY=64, REG_SZ=1)
        for rollback, source, target in ((False, previous, rc), (True, rc, previous)):
            for start, result in ((source, True), (None, None), (target, False)):
                with self.subTest(rollback=rollback, start=start):
                    installed = (transition.LABEL.get(start), reg.REG_SZ)
                    wizard, packages, state = Mock(), Mock(), Mock()
                    with patch.multiple(transition, create=True, reg=reg, wizard=wizard, packages=packages,
                                        state=state, verify=Mock(), exists=Mock(return_value=bool(start)),
                                        value=Mock(return_value=installed), create_marker=Mock(),
                                        digest=Mock(return_value='unchanged'), connect=Mock(),
                                        profile=Mock(return_value=nullcontext('test')),
                                        profile_snapshot=Mock(return_value={}), wait_combined_removal=Mock(),
                                        abi=SimpleNamespace(DLL='driver.dll')):
                        self.assertIs(transition.upgrade_pair(root, log, 'pin', {'FIXTURE-SHA256SUMS': 'pin'},
                                                              rc, rollback=rollback), result)
                    self.assertGreater(packages.call_count, 0)
                    for check in packages.call_args_list:
                        self.assertEqual(check.args, (rc,))
                    self.assertEqual(state.call_args_list[0].args, (root, start))
                    self.assertEqual(state.call_args.args, (root, target))
                    calls = [entry.args[0] for entry in wizard.call_args_list]
                    expected = [] if start == target else [transition.INSTALLER[target]]
                    if start == source:
                        expected.insert(0, root / 'uninstall.exe')
                    self.assertEqual(calls, expected)

    def test_rc12_rejects_unverified_source_before_removal(self):
        reg = SimpleNamespace(KEY_WOW64_64KEY=64, REG_SZ=1)
        for rc, rollback in product(transition.RC_UI, (False, True)):
            with patch.multiple(transition, create=True, reg=reg, wizard=Mock(), verify=Mock(),
                                exists=Mock(return_value=True), value=Mock(return_value=('other', 1)),
                                packages=Mock(), state=Mock(side_effect=RuntimeError('unknown installation'))):
                with self.assertRaisesRegex(RuntimeError, 'unknown installation'):
                    transition.upgrade_pair(Path('installed'), Path('logs'), 'pin',
                                            {'FIXTURE-SHA256SUMS': 'pin'}, rc, rollback=rollback)
                transition.wizard.assert_not_called()

    def test_both_architectures_and_required_terminators(self):
        files = {arch + '/probe.exe': 'pin' for arch in transition.ARCHES}
        root, log = Path('installed'), Path('logs')
        for error in ('', 'missing-char', 'missing-catalogue', 'exit'):
            calls = []

            def run(cmd, **options):
                self.assertEqual(options['cwd'], log)
                if cmd[-1] == 'pin':
                    line = '' if error == 'missing-catalogue' else 'PASS Windows international'
                else:
                    calls.append((Path(cmd[0]).parent.name, *cmd[1:]))
                    line = '' if error == 'missing-char' else f'PASS {cmd[1]} StepAPI={cmd[2]}'
                return SimpleNamespace(stdout=line.encode(), returncode=int(error == 'exit'))

            with patch.multiple(transition, create=True, abi=SimpleNamespace(PROBE='probe.exe'),
                                verify=Mock(), packages=Mock(), state=Mock(), digest=Mock(return_value='pin')), \
                    patch.object(transition.subprocess, 'run', side_effect=run), patch('builtins.print'):
                if error:
                    with self.assertRaises(RuntimeError):
                        transition.international(root, log, 'pin', files, transition.ALPHA122)
                else:
                    transition.international(root, log, 'pin', files, transition.ALPHA122)
                    self.assertCountEqual(calls, [(a, mode, step) for a in ('x86', 'x64')
                                                  for mode in ('intl-installed', 'strict-installed')
                                                  for step in ('0', '1')])


if __name__ == '__main__':
    unittest.main()
