"""Run with unittest discover. No Windows console or subprocess required."""
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch, Mock

import test_cli_keyboard as cli


def screen():
    prompt = 'SQLite-3.55 memory->'
    return [prompt] * 3 + [prompt + ' .version', 'SQLite 3.55.0 ...', prompt + ' SELECT 40',
                           '                 ;-> +2;', '42', prompt + ' ' + cli.SQL, 'Привет|6',
                           prompt + ' .prompt --no-color', prompt + ' .print PLAIN_OK', 'PLAIN_OK',
                           prompt + ' .quit']


class KeyboardTests(unittest.TestCase):
    def test_screen(self):
        lines = screen()
        self.assertTrue(cli.assess(lines).startswith('PASS'))
        self.assertTrue(cli.assess(None).startswith('OPEN'))
        self.assertTrue(cli.assess(lines[1:]).startswith('OPEN'))
        self.assertTrue(cli.assess([lines[0] + ' ' + lines[0], *lines[1:]]).startswith('FAIL'))
        self.assertTrue(cli.assess([s.replace('Привет|6', '??????|6') for s in lines]).startswith('FAIL'))

    def test_real_handles_only(self):
        test = SimpleNamespace(modes=Mock(side_effect=[(7, 3), (7, 3)]), rows=lambda _: screen())
        with patch.object(cli.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as run:
            with patch.dict(os.environ, NO_COLOR='1', SQLITE_PS1='bad', SQLITE_PS2='bad'):
                self.assertTrue(cli.trial(Path('sqlite3.exe'), test, 'BEGIN').startswith('PASS'))
            command, = run.call_args.args
            self.assertIn(':memory:', command)
            self.assertIn('-noinit', command)
            self.assertFalse({'stdin', 'stdout', 'input', 'stderr', 'capture_output'} & run.call_args.kwargs.keys())
            self.assertFalse({'SQLITE_PS1', 'SQLITE_PS2', 'NO_COLOR'} & run.call_args.kwargs['env'].keys())
            test.modes.side_effect = [(7, 3), (7, 7)]
            self.assertIn('FAIL console modes', cli.trial(Path('sqlite3.exe'), test, 'BEGIN'))

    def test_verified_pair_and_retries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lines = []
            for name in ('build-info.txt', 'x64/sqlite3.exe', 'x86/sqlite3.exe'):
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(name.encode())
                lines.append(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + name)
            data = '\n'.join(lines).encode()
            (root / 'SHA256SUMS').write_bytes(data)
            args = SimpleNamespace(package=root, arch='both', host='cmd', sha256=hashlib.sha256(data).hexdigest())
            for admin in (0, 1):
                events = []
                shell = SimpleNamespace(IsUserAnAdmin=lambda: admin)
                with patch.object(cli.sys, 'platform', 'win32'), \
                        patch.object(cli.C, 'WinDLL', return_value=shell, create=True), \
                        patch.object(cli, 'Console'), patch('builtins.print'), \
                        patch('builtins.input', side_effect=['R', 'Y', 'Y']), \
                        patch.object(cli, 'trial', side_effect=['OPEN', 'PASS', 'PASS']) as trial:
                    self.assertEqual(cli.run(args, events.append), 0)
                self.assertEqual([c.args[0].parent.name for c in trial.call_args_list], ['x64', 'x64', 'x86'])
                self.assertEqual(sum(line.startswith('WARNING') for line in events), admin)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                cli.verify(root, args.sha256, ['x64', 'x86'])


if __name__ == '__main__':
    unittest.main()
