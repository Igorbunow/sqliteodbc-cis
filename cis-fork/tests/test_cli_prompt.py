"""Check the packaged SQLite CLI's prompt separately from SQL value escaping."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


PLAIN = ['-cmd', '.prompt --no-color']
QUERY = b"SELECT 40\n+2, 'OK';\n.quit\n"
CONTROL = b"SELECT 'a'||char(1)||'b';\n.quit\n"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(command, args, sql=QUERY, *, no_color=False, display=False, error=False, transient=False):
    env = os.environ.copy()
    for name in ('NO_COLOR', 'SQLITE_PS1', 'SQLITE_PS2'):
        env.pop(name, None)
    if no_color:
        env['NO_COLOR'] = '1'
    database = [] if transient else [':memory:']
    with tempfile.TemporaryDirectory(prefix='cis-prompt-') as work:
        env['SQLITE_HISTORY'] = 'history'
        child = subprocess.run([*command, '-noinit', '-bail', '-list', '-noheader', *args, *database],
                               input=sql, cwd=work, env=env, timeout=20, stderr=subprocess.PIPE,
                               stdout=None if display else subprocess.PIPE)
    check(child.returncode == (1 if error else 0), f'CLI exit {child.returncode}, stderr {child.stderr[:240]!r}')
    return (child.stdout or b'').replace(b'\r\n', b'\n')


def probe(command, windows_vt=False):
    """Use only synthetic data. Keep raw control characters inside pipes."""
    interactive = ['-interactive']
    help_text = run(command, ['-batch'], b'.help prompt\n')
    check(b'--no-color' in help_text, 'This shell lacks .prompt --no-color')
    normal = run(command, interactive)
    plain = run(command, interactive + PLAIN)
    env = run(command, interactive, no_color=True)
    escape = run(command, interactive + ['-escape', 'off'])
    for out in (normal, plain, env, escape):
        check(b'42|OK\n' in out, 'Wrong multiline query result')
    check(b'\x1b[' not in plain and plain == env, 'Plain prompts differ or contain ESC')
    check(escape == normal, '-escape off changed the prompt')
    if windows_vt:
        check(normal == plain, 'Windows redirected prompt should be plain')
        # The transient database warning itself requires argc==1.
        banner = run(command, interactive, transient=True)
        check(b'SQLite version ' in banner and b'42|OK' in banner and b'\x1b[' not in banner,
              'Redirected banner')
        again = run(command, interactive + ['-cmd', '.prompt --color'], no_color=True)
        check(again == plain, 'Color override leaked to a pipe')
        custom = run(command, interactive + ['-cmd', '.prompt "CUSTOM> " "MORE> "'])
        check(b'CUSTOM> ' in custom and b'MORE> ' in custom, 'Custom prompts lost')
        print('PASS plain redirected defaults, banner, --color and custom prompts')
    print('Default prompt ESC count', normal.count(b'\x1b['))
    print('PASS plain main and continuation prompts, NO_COLOR and -escape off comparison')
    changed = run(command, interactive, b'.prompt --no-color\n'+QUERY)
    check(changed.endswith(plain.split(b'\n', 2)[-1]), 'In-session prompt change failed')
    safe = run(command, interactive + PLAIN + ['-escape', 'ascii'], CONTROL)
    raw = run(command, interactive + PLAIN + ['-escape', 'off'], CONTROL)
    check(b'a^Ab' in safe and b'\x01' not in safe and b'a\x01b' in raw, 'SQL value escaping')
    check(b'\x1b[' not in safe + raw, 'Color returned with explicit result escaping')
    check(run(command, ['-batch']) == b'42|OK\n', 'Unexpected batch output')
    print('PASS in-session change, result escaping and prompt-free batch output')


def console_trial(current, change, show, windows_vt=False):
    """Limit VT processing changes to the live comparison, including on Ctrl+C."""
    processed, vt = 0x0001, 0x0004
    original = current()
    print('Starting stdout mode', hex(original), 'VT', bool(original & vt),
          'processed', bool(original & processed))
    def trial(label, options, error=False):
        before = current()
        show(label, options, error)
        check(current() == before, 'Child changed the parent console mode')

    try:
        if windows_vt:
            change((original | processed) & ~vt)
            check(not current() & vt, 'Cannot start with VT off')
        trial('A  Default prompt', [])
        trial('B  Plain prompt', PLAIN)
        if windows_vt:
            trial('Error  Expected SQL error, check cleanup', [], True)
        try:
            change(original | processed | vt)
        except OSError as exc:
            print('OPEN This host refused VT processing, Win32 error', exc.winerror)
            return
        check(current() == (original | processed | vt), 'Could not confirm console flag change')
        trial('C  Default prompt, inherited VT', [])
    finally:
        if current() != original:
            change(original)
        check(current() == original, 'Console mode did not return to the initial value')
        print('PASS console mode restored', hex(original))


def windows_console(exe, windows_vt):
    from runpy import run_path

    example = Path(__file__).resolve().parents[2] / 'docs/examples/with_vt.py'
    current, change = run_path(str(example))['output_mode']()

    def show(label, options, error):
        print('\n' + label, 'mode', hex(current()), flush=True)
        sql = b"SELECT FROM;\n.exit 1\n" if error else QUERY
        run([exe], ['-interactive', *options], sql, display=True, error=error)
        print('\nExit', int(error), 'mode after child', hex(current()), flush=True)

    try:
        current()
    except OSError as exc:
        print('OPEN No Windows output console. Use a PowerShell window without redirection.', exc.winerror)
        return
    console_trial(current, change, show, windows_vt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sqlite', type=Path)
    parser.add_argument('--wine', type=Path, help='Optional path to the matching Wine loader')
    parser.add_argument('--console', action='store_true',
                        help='Show Windows prompts, temporarily enabling VT for the last one')
    parser.add_argument("--windows-vt", action="store_true",
                        help="Require patched Windows behavior and exercise VT off and error cleanup")
    args = parser.parse_args()
    if args.console and (os.name != 'nt' or args.wine):
        parser.error('--console requires a native Windows terminal without --wine')
    prefix = [args.wine.resolve(strict=True)] if args.wine else []
    exe = args.sqlite.resolve(strict=True)
    probe([*prefix, exe], args.windows_vt)
    if args.console:
        windows_console(exe, args.windows_vt)
