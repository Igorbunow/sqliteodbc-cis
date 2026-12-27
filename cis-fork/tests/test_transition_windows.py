"""Offline Windows transition checks. No real registry, UAC or installer."""
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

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


class InternationalTests(unittest.TestCase):
    def test_candidate_identity(self):
        for target, previous in ((transition.ALPHA121, transition.DRAFT11),
                                 (transition.ALPHA122, transition.ALPHA121)):
            self.assertEqual(transition.PREVIOUS[target], previous)
            self.assertIn(target, transition.INTERNATIONAL_KITS)
            self.assertIn(target, transition.SNAPSHOT_KITS)
            self.assertEqual(transition.LABEL[target], transition.PACKAGES[target][2])
            self.assertEqual(transition.INSTALLER[target].parent, target)
            self.assertRegex(transition.REMOVERS[target], '^[a-f0-9]{64}$')
            self.assertRegex(transition.PACKAGES[target][0], '^[a-f0-9]{64}$')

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
