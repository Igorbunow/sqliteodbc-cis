"""Exercise the Excel controller without opening Office or touching real DSNs."""
from contextlib import contextmanager, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.append(str(Path(__file__).resolve().parent))
import test_excel_import as excel


class Shutdown(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.log = io.StringIO()
        output = redirect_stdout(self.log)
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def observe(self, host, app):
        (self.folder / 'process.txt').write_text('17 345', encoding='ascii')
        held = set()
        clock = iter([0, 1, 16, 90])

        @contextmanager
        def times(pid, created=None):
            self.assertEqual((pid, created), (17, 345) if pid == 17 else (34, None))
            held.add(pid)
            try:
                yield iter(app if pid == 17 else host).__next__
            finally:
                held.remove(pid)

        with patch.object(excel, 'process_times', times), patch.object(excel, 'sleep'), \
                patch.object(excel, 'monotonic', clock.__next__):
            result = excel.monitor(self.folder, SimpleNamespace(pid=34))
        self.assertEqual(held, set())
        self.assertTrue((self.folder / 'observing').exists())
        return result

    def test_excel_first(self):
        self.assertEqual(self.observe([0, 30000], [10000]), {'Excel': 10000, 'PowerShell': 30000})
        self.assertIn('-2.000 ms', self.log.getvalue())

    def test_powershell_first(self):
        self.assertEqual(self.observe([10000], [0, 20000]), {'Excel': 20000, 'PowerShell': 10000})
        self.assertIn('+1.000 ms', self.log.getvalue())

    def test_unconfirmed_exit_is_not_a_pass(self):
        self.assertEqual(self.observe([10000], [0, 0, 0]), {'PowerShell': 10000})
        self.assertIn('Still waiting after 15s', self.log.getvalue())

    def test_stalled_helper_only(self):
        (self.folder / 'import.log').write_text('0ms Helper completed Blank\n')
        with patch.object(excel.subprocess, 'Popen') as launch, \
                patch.object(excel, 'monitor', return_value={'Excel': 30000}):
            helper = launch.return_value
            helper.poll.return_value = None
            helper.wait.side_effect = [subprocess.TimeoutExpired('test', 12), 1]
            result = excel.refresh(self.folder, ['test'], 'Blank')
            helper.terminate.assert_called_once_with()
            self.assertIn('Exit unconfirmed for PowerShell', result)

    def test_failed_control_stops_before_queries(self):
        with patch.object(excel, 'verify'), patch.object(excel, 'installation', return_value=('app', 'dll')), \
                patch.object(excel, 'refresh', return_value='Excel open'), patch.object(excel, 'query_tables') as query, \
                patch.dict(os.environ, SystemRoot='windows'), patch.object(sys, 'path', sys.path.copy()):
            with self.assertRaisesRegex(RuntimeError, 'Excel open'):
                excel.run(self.folder, 'pin', 'Both')
            query.assert_not_called()

    def test_all_rows_and_cleanup_after_timeout(self):
        active = []
        original = excel.catalog

        @contextmanager
        def profile(path, dll, mode):
            active.append(mode)
            try:
                yield mode
            finally:
                active.remove(mode)

        def capture(path):
            data = original(path)
            for mode, flags in excel.MODES.items():
                rows = [dict(zip(excel.COLUMNS, (k, v, *['yes' if i else 'no' for i in flags])))
                        for k, v in sorted(data.items())]
                if mode != 'Plain':
                    rows.insert(0, {k: k for k in excel.COLUMNS})
                (self.folder / (mode + '.json')).write_text(json.dumps(rows), encoding='ascii')
            return data

        with patch.object(excel, 'catalog', capture), patch.object(excel, 'profile', profile), \
                patch.object(excel, 'refresh', return_value='timeout'):
            with self.assertRaisesRegex(RuntimeError, 'timeout'):
                excel.query_tables(self.folder, 'dll', [])
        self.assertFalse(active)
        for mode in excel.MODES:
            self.assertIn('PASS Excel ' + mode, self.log.getvalue())
        path = self.folder / 'Plain.json'
        rows = json.loads(path.read_text())
        rows[0]['Description'] += ' '
        path.write_text(json.dumps(rows))
        expected = original(self.folder / 'second.db')
        with self.assertRaisesRegex(RuntimeError, 'mismatched'):
            excel.compare(self.folder, 'Plain', expected)

    def test_kit_checks_every_file(self):
        with patch.object(excel, 'ROOT', self.folder):
            package = self.folder / excel.PACKAGE
            package.write_text('{"version":"test","commit":"test"}')
            for name in excel.FILES:
                (self.folder / name).touch()
            index = self.folder / 'TEST-SHA256SUMS'
            index.write_text(''.join(f'{excel.digest(self.folder / n)}  {n}\n'
                                     for n in sorted(excel.FILES | {excel.PACKAGE})))
            pin = excel.digest(index)
            excel.verify(pin)
            package.write_text('{}')
            with self.assertRaisesRegex(RuntimeError, 'Changed package.json'):
                excel.verify(pin)
            with self.assertRaisesRegex(RuntimeError, 'manifest'):
                excel.verify('0' * 64)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows process timestamps')
    def test_real_process_handle(self):
        with subprocess.Popen([sys.executable, '-I', '-B', '-c', 'import sys; sys.stdin.read()'],
                              stdin=subprocess.PIPE) as child:
            try:
                with self.assertRaisesRegex(RuntimeError, 'PID changed'):
                    with excel.process_times(child.pid, 1):
                        self.fail('Accepted a different creation time')
                with excel.process_times(child.pid) as read:
                    self.assertEqual(read(), 0)
                    child.stdin.close()
                    self.assertEqual(child.wait(timeout=20), 0)
                    self.assertGreater(read(), 0)
            finally:
                child.stdin.close()


if __name__ == '__main__':
    unittest.main()
