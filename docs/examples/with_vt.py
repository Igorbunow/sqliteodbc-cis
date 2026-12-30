"""Enable VT output while one console program runs. No persistent settings."""
import ctypes as C
import os
import subprocess
import sys


def output_mode():
    """Return a reader and writer for this console output buffer."""
    from ctypes import wintypes as W

    kernel = C.WinDLL('kernel32', use_last_error=True)
    kernel.GetStdHandle.argtypes, kernel.GetStdHandle.restype = [W.DWORD], W.HANDLE
    kernel.GetConsoleMode.argtypes = [W.HANDLE, C.POINTER(W.DWORD)]
    kernel.GetConsoleMode.restype = W.BOOL
    kernel.SetConsoleMode.argtypes = [W.HANDLE, W.DWORD]
    kernel.SetConsoleMode.restype = W.BOOL
    out = kernel.GetStdHandle(-11)  # STD_OUTPUT_HANDLE

    def read():
        mode = W.DWORD()
        if not kernel.GetConsoleMode(out, C.byref(mode)):
            raise C.WinError(C.get_last_error())
        return mode.value

    def write(mode):
        if not kernel.SetConsoleMode(out, mode):
            raise C.WinError(C.get_last_error())

    return read, write


def run(command, read, write):
    original = read()
    requested = original | 0x0001 | 0x0004  # Processed output and VT processing
    try:
        if original != requested:
            write(requested)
        if read() != requested:
            raise RuntimeError('Could not enable VT output')
        return subprocess.call(command)
    finally:
        if read() != original:
            write(original)
        if read() != original:
            raise RuntimeError('Could not restore the initial console mode')


def main(args):
    if os.name != 'nt' or not args:
        raise SystemExit('Usage on Windows: with_vt.py --status | program.exe [args ...]')
    read, write = output_mode()
    if args == ['--status']:
        flags = read()
        print(f'stdout {flags:#x}, processed={bool(flags & 1)}, VT={bool(flags & 4)}')
        return 0
    return run(args, read, write)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, RuntimeError) as error:
        sys.exit(f'Check the program path and use a VT-capable console without redirection. {error}')
