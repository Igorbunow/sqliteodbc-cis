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
PROMPT = re.compile(r'SQLite-\d+\.\d+ memory->')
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
        for y in range(info.cursor.Y, max(-1, info.cursor.Y - 32), -1):
            if not self.api.ReadConsoleOutputCharacterW(self.stdout, line, width,
                                                       W._COORD(0, y), C.byref(count)):
                return None
            text = line[:count.value].rstrip()
            if text == marker:
                return rows[::-1]
            rows.append(text)
        return None


def assess(rows):
    """Count the initial prompt and one new main prompt per completed input."""
    if rows is None:
        return 'OPEN screen not available. Review the screenshot.'
    counts = [len(PROMPT.findall(line)) for line in rows]
    if any(n > 1 for n in counts):
        return 'FAIL two main prompts on the same row'
    if sum(counts) != 9:
        return f'OPEN expected 9 main prompts, saw {sum(counts)}. Check the input sequence.'
    commands = [PROMPT.split(row, 1)[1].strip() for row in rows if PROMPT.match(row)]
    if commands != ['', '', '', STEPS[0], STEPS[1], *STEPS[3:]]:
        return 'OPEN input differs from the test. Check for typing mistakes.'
    if not any(row.rstrip().endswith('-> +2;') for row in rows):
        return 'OPEN check the continuation prompt'
    if not {'42', 'Привет|6', 'PLAIN_OK'} <= {row.strip() for row in rows}:
        return 'FAIL missing SQL or plain output'
    return 'PASS 9 single main prompts, continuation, Unicode and plain output'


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


def trial(exe, console, marker):
    env = os.environ.copy()
    for name in ('SQLITE_PS1', 'SQLITE_PS2', 'NO_COLOR', 'SQLITE_DEBUG_BREAK'):
        env.pop(name, None)
    with tempfile.TemporaryDirectory(prefix='cis-keys-') as work:
        env['SQLITE_HISTORY'] = str(Path(work) / 'history')
        before = console.modes()
        print(marker, flush=True)
        # The child inherits all three handles. Do not pipe, paste or synthesize input.
        child = subprocess.run([str(exe), '-noinit', '-list', '-noheader', ':memory:'],
                               cwd=work, env=env)
        after = console.modes()
        if child.returncode:
            return f'FAIL SQLite exited with {child.returncode}'
        if after != before:
            return f'FAIL console modes changed from {before} to {after}'
        return assess(console.rows(marker))


def run(args, note):
    if sys.platform != 'win32':
        raise RuntimeError('Use a Windows console.')
    if C.WinDLL('shell32').IsUserAnAdmin():
        note('WARNING Administrator session accepted. Standard-user access is untested.')
    console = Console()
    note(f'Console modes {console.modes()}  Host selected: {args.host}')
    arches = ['x64', 'x86'] if args.arch == 'both' else [args.arch]
    folder = args.package.resolve()
    results = []
    for arch in arches:
        while True:
            hashes = verify(folder, args.sha256, arches)
            note(f'{arch} sqlite3.exe {hashes[arch + "/sqlite3.exe"]}')
            print('At the SQLite prompt press empty Enter THREE times, then type each line:')
            print(*STEPS, sep='\n', flush=True)
            result = trial(folder / arch / 'sqlite3.exe', console, 'BEGIN ' + secrets.token_hex(6))
            note(result)
            print(f'Save {args.host}-{arch}.png now. Check one prompt per line, 42, Привет|6 and PLAIN_OK.')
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
    parser.add_argument('host', choices=['cmd', 'powershell'], help='Shell you are using')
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
