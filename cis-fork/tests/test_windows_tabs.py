"""Interactive Win64 checks for the DSN editor and connection-only tabs."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
import threading
import traceback

from test_windows_odbc import require, textbuf
from test_windows_trace import ROOT, dialog, main as with_fixture


def prompt(odbc, handle, name, cancel):
    user = C.WinDLL('user32')
    user.GetDesktopWindow.restype = W.HWND
    user.MessageBoxW.argtypes = [W.HWND, W.LPCWSTR, W.LPCWSTR, W.UINT]
    step = ('4/5. Connection only. Inspect three tabs and click Cancel.' if cancel else
            '5/5. Compatibility: select Main catalog. Click OK.')
    print(step, flush=True)
    user.MessageBoxW(None, step, 'Alpha.16.1', 64)
    output = C.create_unicode_buffer(2048)
    size = C.c_short()
    rc = odbc.driverconnect['W'](handle, user.GetDesktopWindow(), textbuf(f'DSN={name};', 'W'),
                                 -3, output, len(output), C.byref(size), 2)
    print('SQLDriverConnectW returned', rc)
    if rc in (0, 1):
        try:
            require(not cancel, 'Expected Cancel')
            require('catalogmode=main' in output.value.lower().split(';'), 'Expected Main catalog')
            odbc.value(handle, 'SELECT 16042', b'16042')
        finally:
            odbc.ok(odbc.disconnect(handle), 2, handle, 'SQLDisconnect')
    else:
        require(cancel and rc == 100, f'Unexpected prompt result {rc}')


def observe_editor(thread, stop):
    """Log dimensions and selection indexes only for our own editor."""
    user = C.WinDLL('user32')
    callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    user.EnumThreadWindows.argtypes = [W.DWORD, callback, W.LPARAM]
    user.GetDlgItem.argtypes = [W.HWND, C.c_int]
    user.GetDlgItem.restype = W.HWND
    user.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
    user.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    previous = None

    @callback
    def inspect(hwnd, unused):
        nonlocal previous
        catalog = user.GetDlgItem(hwnd, 430)
        sync = user.GetDlgItem(hwnd, 410)
        rect = W.RECT()
        if catalog and sync and user.GetWindowRect(hwnd, C.byref(rect)):
            # CB_GETCURSEL in the order used by ConfigDlgProc.
            state = (rect.right - rect.left, rect.bottom - rect.top,
                     user.SendMessageW(catalog, 0x147, 0, 0),
                     user.SendMessageW(sync, 0x147, 0, 0))
            if previous != state:
                previous = state
                print('Width/height, catalog (Auto=0 Standard=1 Main=2),'
                      ' sync (NORMAL=0 OFF=1 FULL=2):', state, flush=True)
        return True

    while not stop.wait(0.2):
        user.EnumThreadWindows(thread, inspect, 0)


def check_tabs(reg, key, odbc, handle, name):
    def snapshot():
        return sorted(reg.EnumValue(key, i) for i in range(reg.QueryInfoKey(key)[1]))

    reg.SetValueEx(key, 'TabTestMarker', 0, reg.REG_SZ, 'keep')
    initial = snapshot()
    dialog(name, '1/5. Try Default, hover and F1. Visit all tabs. Cancel.', False, 'Alpha.16.1')
    require(snapshot() == initial, 'Cancel changed the profile')
    print('PASS Configure Cancel')

    stop = threading.Event()
    observer = threading.Thread(target=observe_editor,
                                args=(threading.get_native_id(), stop), daemon=True)
    observer.start()
    try:
        dialog(name, '2/5. General: Tabs16 and Default.\nCompatibility: Auto -> Standard.\n'
                     'Advanced: NORMAL -> FULL.\nDiagnostics: Test database, then OK.',
               True, 'Alpha.16.1')
    finally:
        stop.set()
        observer.join(timeout=2)
    print('Saved CatalogMode and SyncPragma:',
          reg.QueryValueEx(key, 'CatalogMode')[0], reg.QueryValueEx(key, 'SyncPragma')[0])
    expected = {'Description': 'Tabs16', 'Timeout': '100000', 'CatalogMode': 'Standard',
                'SyncPragma': 'FULL', 'TabTestMarker': 'keep', 'NoCreat': '1',
                'OEMCP': '0', 'ForceOEMCP': '0', 'NoWCHAR': '0'}
    for field, value in expected.items():
        actual = reg.QueryValueEx(key, field)[0]
        require(actual == value, f'{field} expected {value}, got {actual!r}')
        print('PASS', field, value)
    saved = snapshot()
    require(not any(k.lower() == 'tracefile' and v for k, v, _ in saved), 'Unexpected trace')
    dialog(name, '3/5. Verify saved fields, then press Escape.', False, 'Alpha.16.1')
    require(snapshot() == saved, 'Reopen or Escape changed the profile')
    print('PASS Configure reopen and Escape')
    for cancel in (True, False):
        prompt(odbc, handle, name, cancel)
        require(snapshot() == saved, 'Connection prompt changed the profile')
        print('PASS prompt', 'Cancel' if cancel else 'Main and query')


if __name__ == '__main__':
    logs = ROOT / 'logs'
    logs.mkdir(exist_ok=True)
    log = logs / datetime.now(timezone.utc).strftime('tabs-%Y%m%dT%H%M%S.%fZ.log')
    print('Log:', log)
    with log.open('x', encoding='utf8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                with_fixture(check_tabs)
                print('PASS database integrity')
                print('PASS alpha.16.1')
            except Exception:
                traceback.print_exc()
                print('FAIL alpha.16.1')
                failed = True
            else:
                failed = False
    if failed:
        print('FAIL alpha.16.1 - see', log)
        raise SystemExit(1)
    print('PASS alpha.16.1')
