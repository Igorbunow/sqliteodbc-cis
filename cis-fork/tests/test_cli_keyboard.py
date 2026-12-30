"""Check keyboard input in the operator's Windows console, one CLI at a time."""
import argparse
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import traceback

HERE = Path(__file__).resolve().parent
PROMPT = re.compile(r'SQLite-\d+\.\d+ memory->|;->')
SQL = "SELECT 'Привет', length('Привет');"
STEPS = ['.version', 'SELECT 40', '+2;', SQL, '.prompt --no-color', '.print PLAIN_OK', '.quit']


class Info(C.Structure):
    _fields_ = [('size', W._COORD), ('cursor', W._COORD), ('attributes', W.WORD),
                ('window', W.SMALL_RECT), ('max_window', W._COORD)]


class Console:
    def __init__(self):
        self.api = k = C.WinDLL('kernel32', use_last_error=True)
        k.GetStdHandle.argtypes, k.GetStdHandle.restype = [W.DWORD], W.HANDLE
        k.GetConsoleMode.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
        k.GetConsoleScreenBufferInfo.argtypes = [W.HANDLE, C.POINTER(Info)]
        k.ReadConsoleOutputCharacterW.argtypes = [W.HANDLE, W.LPWSTR, W.DWORD, W._COORD, C.POINTER(W.DWORD)]
        self.stdin, self.stdout = k.GetStdHandle(-10), k.GetStdHandle(-11)

    def modes(self):
        values = []
        for handle in (self.stdin, self.stdout):
            mode = W.DWORD()
            if not self.api.GetConsoleMode(handle, C.byref(mode)):
                raise RuntimeError('Use a real console. Remove pipes and redirection.')
            values.append(mode.value)
        return tuple(values)

    def rows(self, marker):
        """Inspect only the marked test region. Never log console text."""
        info = Info()
        if not self.api.GetConsoleScreenBufferInfo(self.stdout, C.byref(info)):
            return None
        width = info.size.X
        if width < 64:
            return None
        line = C.create_unicode_buffer(width + 1)
        count = W.DWORD()
        rows = []
        for y in range(info.cursor.Y, max(-1, info.cursor.Y - 128), -1):
            if not self.api.ReadConsoleOutputCharacterW(self.stdout, line, width,
                                                       W._COORD(0, y), C.byref(count)):
                return None
            text = line[:count.value].rstrip()
            if text == marker:
                return rows[::-1]
            rows.append(text)
        return None


def assess(rows, arch):
    """Check prompt placement separately from the number of empty inputs."""
    if rows is None:
        return 'OPEN screen not available. Review the screenshot.'
    commands, results = [], []
    main = empty_main = empty_cont = 0
    for row in rows:
        prompts = list(PROMPT.finditer(row))
        if len(prompts) > 1:
            return 'FAIL two prompts on the same row'
        if not prompts:
            if row.strip() in ('42', 'Привет|6', 'PLAIN_OK'):
                results.append((len(commands), row.strip()))
            continue
        prompt = prompts[0]
        continuation = prompt.group() == ';->'
        if row[:prompt.start()].strip() or continuation != (commands == STEPS[:2]):
            return 'OPEN unexpected prompt position. Review the screenshot.'
        command = row[prompt.end():].strip()
        if not continuation:
            main += 1
        if command:
            commands.append(command)
        elif continuation:
            empty_cont += 1
        else:
            empty_main += 1
    if commands != STEPS:
        return 'OPEN input differs from the test. Check the input sequence.'
    if empty_main < 3:
        return f'OPEN expected at least 3 empty main prompts, saw {empty_main}'
    bits = {'x64': '64-bit', 'x86': '32-bit'}[arch]
    if not any(f'({bits})' in row for row in rows):
        return f'OPEN check the {bits} version line'
    if results != [(3, '42'), (4, 'Привет|6'), (6, 'PLAIN_OK')]:
        return 'FAIL missing or unexpected SQL or plain output'
    return (f'PASS {main} single main prompts ({empty_main} empty), {empty_cont} empty continuations, '
            f'{bits}, multiline SQL, Unicode and plain output')


def verify(folder, pin, arches):
    manifest = (folder / 'SHA256SUMS').read_bytes()
    if hashlib.sha256(manifest).hexdigest() != pin:
        raise RuntimeError('Wrong package checksum. Use the command supplied with this kit.')
    entries = {}
    for line in manifest.decode('ascii').splitlines():
        digest, name = line.split('  ', 1)
        if name in entries:
            raise RuntimeError('Duplicate package entry')
        entries[name] = digest
    for name in ['build-info.txt', *(a + '/sqlite3.exe' for a in arches)]:
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != entries.get(name):
            raise RuntimeError(f'Package file has changed: {name}. Do not run it.')
    return entries


def shell_command(host):
    """Use the Windows system shell with fixed arguments and inherited handles."""
    folder = C.create_unicode_buffer(32768)
    size = C.WinDLL('kernel32').GetSystemDirectoryW(folder, len(folder))
    if not 0 < size < len(folder):
        raise RuntimeError('Cannot locate the Windows system directory.')
    system = Path(folder.value)
    if host == 'cmd':
        return [str(system / 'cmd.exe'), '/d', '/q', '/c',
                r'.\sqlite3.exe', '-noinit', '-list', '-noheader', ':memory:']
    return [str(system / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'),
            '-NoLogo', '-NoProfile', '-Command',
            r"& .\sqlite3.exe -noinit -list -noheader ':memory:'; exit $LASTEXITCODE"]


def trial(exe, digest, command, console, marker):
    env = os.environ.copy()
    for name in ('SQLITE_PS1', 'SQLITE_PS2', 'NO_COLOR', 'SQLITE_DEBUG_BREAK'):
        env.pop(name, None)
    with tempfile.TemporaryDirectory(prefix='cis-keys-') as work:
        # Keep paths supplied by the operator out of shell command text.
        data = exe.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError('SQLite changed after package verification. Check the test package.')
        (Path(work) / 'sqlite3.exe').write_bytes(data)
        env['SQLITE_HISTORY'] = str(Path(work) / 'history')
        before = console.modes()
        print(marker, flush=True)
        child = subprocess.run(command, cwd=work, env=env)
        after = console.modes()
        if after != before:
            return f'FAIL console modes changed from {before} to {after}'
        if child.returncode:
            return f'FAIL shell or SQLite exited with {child.returncode}'
        result = assess(console.rows(marker), exe.parent.name)
        return f'{result} | exit 0, console modes restored {after}'


def run(args, note):
    if sys.platform != 'win32':
        raise RuntimeError('Use a Windows console.')
    if C.WinDLL('shell32').IsUserAnAdmin():
        note('WARNING Administrator session accepted. Standard-user access is untested.')
    console = Console()
    command = shell_command(args.host)
    note(f'Console modes {console.modes()}')
    note('Launching ' + subprocess.list2cmdline(command))
    arches = ['x64', 'x86'] if args.arch == 'both' else [args.arch]
    folder = args.package.resolve()
    results = []
    for arch in arches:
        while True:
            hashes = verify(folder, args.sha256, arches)
            digest = hashes[arch + '/sqlite3.exe']
            note(f'{arch} sqlite3.exe {digest}')
            print('At the first SQLite prompt press Enter THREE times on empty lines.')
            print('Then type each line in order. Press Enter ONCE after each line.')
            print(*STEPS, sep='\n', flush=True)
            marker = 'BEGIN ' + secrets.token_hex(6)
            result = trial(folder / arch / 'sqlite3.exe', digest, command, console, marker)
            note(result)
            print(f'Save {args.host}-{arch}.png now. Check one prompt per Enter, 42, Привет|6 and PLAIN_OK.')
            while True:
                reply = input('Y = correct, N = problem, R = repeat this test: ').strip().upper()
                if reply in ('Y', 'N', 'R'):
                    break
            note(f'{arch} visual answer {reply}')
            if reply != 'R':
                results.append('FAIL' if reply == 'N' else result.split()[0])
                break
    status = 'FAIL' if 'FAIL' in results else 'OPEN' if 'OPEN' in results else 'PASS'
    note(f'{status} keyboard {args.host} {", ".join(arches)}')
    return int(status == 'FAIL')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host', choices=['cmd', 'powershell'], help='System shell to launch for each SQLite test')
    parser.add_argument('sha256', help='SHA-256 of the supplied package SHA256SUMS')
    parser.add_argument('--arch', choices=['x64', 'x86', 'both'], default='both')
    parser.add_argument('--package', type=Path, default=HERE.parents[1] / 'packs' / HERE.name)
    parser.add_argument('--logs', type=Path, default=HERE / 'logs')
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    path = args.logs / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ-') + args.host + '.log')
    print('Log', path)
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        def note(text):
            print(text, flush=True)
            print(text, file=stream)
        try:
            return run(args, note)
        except (Exception, KeyboardInterrupt) as exc:
            traceback.print_exc(file=stream)
            if getattr(exc, 'winerror', None) in (16, 32, 33, 170, 1224):
                note(f'Close the application using {exc.filename or "the test folder"} and retry.')
            elif isinstance(exc, KeyboardInterrupt):
                note('Cancelled. Use --arch x86 or --arch x64 to repeat one test.')
            else:
                note(str(exc))
            note(f'FAIL keyboard. Details in {path}')
            return 1


if __name__ == '__main__':
    sys.exit(main())
