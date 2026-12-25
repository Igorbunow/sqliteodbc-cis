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


if __name__ == '__main__':
    unittest.main()
