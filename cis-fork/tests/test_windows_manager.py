"""Offline controller checks. No Windows, registry writes or ODBC clients needed."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

import windows_manager as m


class ManagerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.kit = self.base / 'tests'
        self.root = self.base / 'SQLiteODBC-CIS'
        for file in m.client_files():
            path = self.kit / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(file.encode())
        for arch in m.ARCHES:
            (self.root / arch).mkdir(parents=True)
            (self.root / arch / m.DLL).write_bytes(arch.encode())
        self.plan = {
            'package': '1.2.3-alpha.1', 'commit': '1' * 40,
            'files': {name: m.digest(self.kit / name) for name in m.client_files()},
            'dll': {a: m.digest(self.root / a / m.DLL) for a in m.ARCHES},
        }
        path = self.kit / m.PLAN
        path.write_text(json.dumps(self.plan))
        self.pin = m.digest(path)

    def test_integrity(self):
        self.assertEqual(m.verify(self.kit, self.pin), self.plan)
        with self.assertRaisesRegex(ValueError, 'digest'):
            m.verify(self.kit, '0' * 64)
        for filename in m.client_files():
            path = self.kit / filename
            previous = path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Changed'):
                m.verify(self.kit, self.pin)
            path.write_bytes(previous)
        (self.kit / 'x86' / 'extra.dll').touch()
        with self.assertRaisesRegex(ValueError, 'Unexpected'):
            m.verify(self.kit, self.pin)

    def test_exit_and_markers(self):
        def check(code, output):
            return m.classify('manager', 'implicit', 'x64', code, output, '01.02.0003')
        good = ('PASS exact DLL bits=64 route=manager case=implicit\n'
                'PASS restored sizes 2 3 and reused statements 17 23\nPASS isolated client cleanup')
        self.assertEqual(check(0, good), 'PASS')
        self.assertEqual(check(0, good.replace('17 23', '0 0')), 'INCOMPLETE')
        self.assertEqual(check(0, good.replace('bits=64', 'bits=32')), 'INCOMPLETE')
        self.assertEqual(check(0, good + '\nSTEP explicit detach'), 'WRONG RELEASE')
        self.assertEqual(check(None, good), 'TIMEOUT')
        self.assertEqual(check(-1073741819, good), 'EXIT 0xC0000005')
        text = ('client=32 mode=WA expected=01.02.0003\nW bytes=20 version=01.02.0003\n'
                'A bytes=10 version=01.02.0003\nPASS version bytes and installed DLL')
        for data, expected in [(text, 'PASS'), (text.replace('bytes=10', 'bytes=20'), 'INCOMPLETE')]:
            self.assertEqual(m.classify('manager', 'WA', 'x86', 0, data, '01.02.0003'), expected)

    def test_timeout_isolated(self):
        with patch.object(m, 'HERE', self.kit), patch.object(
            subprocess, 'run', side_effect=subprocess.TimeoutExpired('client', 20)
        ), redirect_stdout(StringIO()):
            self.assertEqual(m.run_case(self.plan, self.root, 'x64', 'manager', 'A', self.base, None),
                             'TIMEOUT')

    def test_station(self):
        for admin in (False, True):
            for problem in ('none', 'timeout', 'wrong-dll', 'wrong-registry'):
                with self.subTest(admin=admin, problem=problem):
                    self.simulate(admin, problem)

    def simulate(self, admin, problem):
        import ctypes
        output = StringIO()
        reg = MagicMock(KEY_WOW64_64KEY=64, KEY_WOW64_32KEY=32, KEY_READ=0, REG_SZ=1)
        dll = self.root / 'x86' / m.DLL
        dll.write_bytes(b'changed' if problem == 'wrong-dll' else b'x86')
        values = [(str(self.root / 'x64' / m.DLL), 1),
                  (str(self.root / 'x64' / m.DLL if problem == 'wrong-registry' else dll), 1)]
        reg.QueryValueEx.side_effect = values * 2
        cases = [('PASS' if problem != 'timeout' or n else 'TIMEOUT') for n in range(18)]
        with patch.object(m, 'HERE', self.kit), patch.object(m, 'installation', return_value=self.root), \
                patch.object(m, 'run_case', side_effect=cases) as run, \
                patch.object(ctypes, 'WinDLL', create=True, return_value=SimpleNamespace(
                    IsUserAnAdmin=lambda: admin)), patch.dict(m.sys.modules, winreg=reg), \
                patch.object(m.sys, 'getwindowsversion', create=True, return_value=SimpleNamespace(build=0)), \
                redirect_stdout(output):
            if problem.startswith('wrong'):
                with self.assertRaisesRegex(ValueError, 'Unexpected'):
                    m.exercise(self.pin, None)
                run.assert_not_called()
            else:
                self.assertEqual(m.exercise(self.pin, None), 2 if problem == 'timeout' else 0)
                self.assertEqual(len(set(call.args[2:5] for call in run.call_args_list)), 18)
                self.assertEqual('WARNING Administrator' in output.getvalue(), admin)


if __name__ == '__main__':
    unittest.main()
