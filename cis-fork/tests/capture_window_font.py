"""Sample JP01 window font hints without reading control text or changing focus."""
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
from pathlib import Path
import sys
import time
import winreg
import winsound

LOGS = Path(__file__).resolve().parent.parent / 'cis-0ee7773' / 'logs'


class Gui(C.Structure):
    _fields_ = [('size', W.DWORD), ('flags', W.DWORD), ('active', W.HWND),
                ('focus', W.HWND), ('others', W.HWND * 4), ('rect', W.RECT)]


class Font(C.Structure):
    _fields_ = [('height', W.LONG), ('metrics', W.LONG * 4), ('style', C.c_byte * 3),
                ('charset', C.c_ubyte), ('other', C.c_byte * 4), ('face', W.WCHAR * 32)]


def api(lib, name, result, *args):
    func = getattr(lib, name)
    func.restype, func.argtypes = result, args
    return func


u, k = C.windll.user32, C.windll.kernel32
cursor = api(u, 'GetCursorPos', W.BOOL, C.POINTER(W.POINT))
point_window = api(u, 'WindowFromPoint', W.HWND, W.POINT)
foreground = api(u, 'GetForegroundWindow', W.HWND)
owner = api(u, 'GetWindowThreadProcessId', W.DWORD, W.HWND, C.POINTER(W.DWORD))
ancestor = api(u, 'GetAncestor', W.HWND, W.HWND, W.UINT)
gui = api(u, 'GetGUIThreadInfo', W.BOOL, W.DWORD, C.POINTER(Gui))
classname = api(u, 'GetClassNameW', C.c_int, W.HWND, W.LPWSTR, C.c_int)
send = api(u, 'SendMessageTimeoutW', C.c_ssize_t, W.HWND, W.UINT, W.WPARAM,
           W.LPARAM, W.UINT, W.UINT, C.POINTER(C.c_size_t))
get_font = api(C.windll.gdi32, 'GetObjectW', C.c_int, W.HANDLE, C.c_int, C.c_void_p)
open_process = api(k, 'OpenProcess', W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
image = api(k, 'QueryFullProcessImageNameW', W.BOOL, W.HANDLE, W.DWORD,
            W.LPWSTR, C.POINTER(W.DWORD))
close = api(k, 'CloseHandle', W.BOOL, W.HANDLE)


def is_capture(pid):
    handle = open_process(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        path = C.create_unicode_buffer(32768)
        size = W.DWORD(len(path))
        return bool(image(handle, 0, path, C.byref(size))
                    and Path(path.value).name.lower() == 'capture.exe')
    finally:
        close(handle)


def describe(hwnd):
    name = C.create_unicode_buffer(128)
    classname(hwnd, name, len(name))
    value = C.c_size_t()
    # WM_GETFONT, SMTO_BLOCK | SMTO_ABORTIFHUNG | SMTO_ERRORONEXIT
    if not send(hwnd, 0x31, 0, 0, 0x23, 300, C.byref(value)):
        return name.value, 'message unavailable'
    if not value.value:
        return name.value, 'no font handle'
    font = Font()
    if get_font(value.value, C.sizeof(font), C.byref(font)) != C.sizeof(font):
        return name.value, 'font unavailable across processes'
    return name.value, f'{font.face!r} height={font.height} charset={font.charset}'


def sample(log):
    pid, other = W.DWORD(), W.DWORD()
    fg = foreground()
    thread = owner(fg, C.byref(pid)) if fg else 0
    if not thread or not is_capture(pid.value):
        print('Capture.exe must be foreground.', file=log)
        return False
    pt = W.POINT()
    target = point_window(pt) if cursor(C.byref(pt)) else None
    info = Gui()
    info.size = C.sizeof(info)
    if not gui(thread, C.byref(info)) or not target or foreground() != fg:
        print('Unstable selection.', file=log)
        return False
    seen = {}
    for label, hwnd in [('pointer', target), ('focus', info.focus)]:
        for depth in range(7):
            if not hwnd:
                break
            if not owner(hwnd, C.byref(other)) or other.value != pid.value:
                print(label, 'outside Capture', file=log)
                return False
            if hwnd in seen:
                print(label, depth, 'same as', seen[hwnd], file=log)
                break
            seen[hwnd] = (label, depth)
            print(label, depth, *describe(hwnd), file=log)
            if hwnd == fg:
                break
            hwnd = ancestor(hwnd, 1)
    return bool(info.focus) and foreground() == fg


def main():
    folder = LOGS / datetime.now(timezone.utc).strftime('live-font-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Results', folder, flush=True)
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        ok = True
        try:
            print('Window hints only. Custom drawing may use another font.', file=log)
            for key in ('MS Shell Dlg', 'MS Shell Dlg 2'):
                try:
                    sub = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes'
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub) as reg:
                        print(key, repr(winreg.QueryValueEx(reg, key)[0]), file=log)
                except OSError:
                    print(key, 'unavailable', file=log)
            for state in ('Color selected', 'Description selected'):
                input('Press Enter then switch to Capture and point at Description. '
                      + state + ' (12 seconds) ')
                time.sleep(12)
                print(state, file=log)
                ok = sample(log) and ok
                print('Sample finished.', flush=True)
                winsound.MessageBeep()
        except (Exception, KeyboardInterrupt) as exc:
            print(type(exc).__name__, file=log)
            ok = False
        result = 'DONE sampling. Check font availability in log.' if ok else 'CHECK session.log'
        print(result, file=log)
        print(result)
        return int(not ok)


if __name__ == '__main__':
    sys.exit(main())
