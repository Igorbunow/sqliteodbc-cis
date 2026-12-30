"""Run with unittest discover. No Windows console or subprocess required."""
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch, Mock

import test_cli_keyboard as cli


def screen(bits=64):
    prompt = 'SQLite-3.55 memory->'
    return [prompt] * 3 + [prompt + ' .version', f'gcc ({bits}-bit)', prompt + ' SELECT 40',
                           '                 ;-> +2;', '42', prompt + ' ' + cli.SQL, 'Привет|6',
                           prompt + ' .prompt --no-color', prompt + ' .print PLAIN_OK', 'PLAIN_OK',
                           prompt + ' .quit']


class KeyboardTests(unittest.TestCase):
    def test_screen(self):
        lines = screen()
        self.assertTrue(cli.assess(lines, 'x64').startswith('PASS'))
        self.assertTrue(cli.assess(screen(32), 'x86').startswith('PASS'))
        for partial in (None, lines[1:], lines[-1:], screen(32), lines[:6] + lines[7:]):
            self.assertTrue(cli.assess(partial, 'x64').startswith('OPEN'))
        for bad in (lines[0] + ' ' + lines[0], ';-> ;->', lines[0] + ' ;->'):
            self.assertTrue(cli.assess([bad, *lines[1:]], 'x64').startswith('FAIL'))
        for index in (7, 9, 12):
            wrong = lines.copy()
            wrong[index] = '??????'
            self.assertTrue(cli.assess(wrong, 'x64').startswith('FAIL'))

    def test_extra_enters(self):
        lines = screen()
        prompt = lines[0]
        rows = (lines[1:5] + [prompt] * 2 + [lines[5], '  ;->', '  ;->'] +
                lines[6:8] + [prompt] * 3 + lines[8:10] + [prompt] * 2 +
                [lines[10]] + [prompt] * 2 + lines[11:13] + [prompt] * 2 + lines[13:])
        self.assertIn('PASS 19 single main prompts (13 empty), 2 empty continuations',
                      cli.assess(rows, 'x64'))
        rows[4] += ' ' + prompt
        self.assertTrue(cli.assess(rows, 'x64').startswith('FAIL'))

    def test_marked_console_region(self):
        def info(handle, ptr):
            ptr._obj.size.X = 100
            ptr._obj.cursor.Y = 60
            return True

        def read(handle, line, width, origin, count):
            self.assertGreaterEqual(origin.Y, 12)
            line.value = 'BEGIN' if origin.Y == 12 else str(origin.Y)
            count._obj.value = len(line.value)
            return True

        console = cli.Console.__new__(cli.Console)
        console.stdout = 1
        console.api = SimpleNamespace(GetConsoleScreenBufferInfo=info, ReadConsoleOutputCharacterW=read)
        self.assertEqual(console.rows('BEGIN'), [str(i) for i in range(13, 61)])

    def test_real_handles_only(self):
        def launch(command, **kwargs):
            work = Path(kwargs['cwd'])
            self.assertEqual((work / 'sqlite3.exe').read_bytes(), b'test')
            self.assertFalse({'stdin', 'stdout', 'input', 'stderr', 'capture_output'} & kwargs.keys())
            self.assertFalse({'SQLITE_PS1', 'SQLITE_PS2', 'NO_COLOR'} & kwargs['env'].keys())
            return SimpleNamespace(returncode=0)

        def system(buf, size):
            buf.value = 'System32'
            return len(buf.value)

        api = SimpleNamespace(GetSystemDirectoryW=system)
        with tempfile.TemporaryDirectory() as tmp, patch.object(cli.C, 'WinDLL', return_value=api, create=True), \
                patch.object(cli.subprocess, 'run', side_effect=launch) as run, \
                patch.dict(os.environ, NO_COLOR='1', SQLITE_PS1='bad', SQLITE_PS2='bad'), patch('builtins.print'):
            exe = Path(tmp) / 'space & more' / 'x64' / 'sqlite3.exe'
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b'test')
            digest = hashlib.sha256(b'test').hexdigest()
            for host in ('cmd', 'powershell'):
                commands = cli.shell_commands(host)
                test = SimpleNamespace(modes=Mock(return_value=(7, 3)), restore=Mock(), rows=lambda _: screen())
                args = exe, digest, commands, test, 'BEGIN', Mock()
                self.assertTrue(cli.trial(*args).startswith('PASS'))
                control, = run.call_args_list[-2].args
                actual, = run.call_args.args
                self.assertEqual(control[0], actual[0])
                self.assertNotIn('sqlite3', ' '.join(control))
                self.assertTrue(' '.join(control).endswith('exit 0'))
                self.assertEqual(Path(actual[0]).name, host + '.exe')
                self.assertIn('/d' if host == 'cmd' else '-NoProfile', actual)
                self.assertIn(r'.\sqlite3.exe -noinit -list -noheader', ' '.join(actual))
                self.assertIn(':memory:', ' '.join(actual))
                self.assertNotIn(str(exe), ' '.join(actual))
                self.assertEqual(test.restore.call_count, 2)
            run.reset_mock()
            exe.write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError, 'changed'):
                cli.trial(*args)
            run.assert_not_called()

    def test_shell_control_and_cleanup(self):
        original = (503, 3)
        shell = (487, 7)
        console = cli.Console.__new__(cli.Console)
        console.stdin, console.stdout = 0, 1
        modes = list(original)
        console.modes = lambda: tuple(modes)
        console.rows = lambda marker: screen()

        def change(handle, mode):
            modes[handle] = mode
            return True

        console.api = SimpleNamespace(SetConsoleMode=change)
        with tempfile.TemporaryDirectory() as tmp, patch('builtins.print'):
            exe = Path(tmp) / 'x64' / 'sqlite3.exe'
            exe.parent.mkdir()
            exe.write_bytes(b'bytes')
            args = exe, hashlib.sha256(b'bytes').hexdigest(), ('control', 'test'), console, 'BEGIN', Mock()

            def launch(command, **kwargs):
                self.assertEqual(console.modes(), original)
                modes[:] = shell if command == 'control' else outcome
                if command == 'test' and cancel:
                    raise KeyboardInterrupt
                return SimpleNamespace(returncode=0)

            with patch.object(cli.subprocess, 'run', side_effect=launch):
                cancel = False
                for outcome, expected in [(shell, 'PASS'), ((487, 3), 'FAIL'), ((503, 7), 'FAIL')]:
                    self.assertTrue(cli.trial(*args).startswith(expected))
                    self.assertEqual(console.modes(), original)
                cancel = True
                with self.assertRaises(KeyboardInterrupt):
                    cli.trial(*args)
                self.assertEqual(console.modes(), original)
                console.api.SetConsoleMode = lambda *args: True
                with self.assertRaisesRegex(RuntimeError, 'Cannot restore'):
                    cli.trial(*args)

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
                        patch.object(cli, 'shell_commands', return_value=(['cmd.exe'], ['cmd.exe'])), \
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
