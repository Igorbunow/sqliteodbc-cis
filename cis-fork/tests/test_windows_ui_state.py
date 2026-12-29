"""Check language switching on the verified installed driver and DBC dialogs using disposable inputs."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parent
UI = r'Software\SQLiteODBC-CIS\UI'
TAGS = ('auto', 'en', 'ru', 'de', 'es', 'ja', 'zh-Hans', 'zh-Hant')
OPEN = ('Open DBC…', 'Открыть DBC…', 'DBC öffnen…', 'Abrir DBC…',
        'DBC を開く…', '打开 DBC…', '開啟 DBC…')
ORDER = (2, 3, 4, 5, 6, 7, 1, 0)
PROBES = {'installed-x86.exe', 'installed-x64.exe'}
BINARIES = {
    'x64/sqlite3odbc-cis.dll': 'c40e4fd624747e4970db09548d867054c78cde6244b2361c0c7ae0db5f4652a3',
    'x64/cis-dbc-gui.exe': '2397a953520de5828ac11427efbb33f5048aabcc0a4d730b72203ece7d21a1c7',
    'x86/sqlite3odbc-cis.dll': 'a6126a7e6b2a333019e7ba23aacbec94b0f903138d9a8674f7a433b757a0a84a',
    'x86/cis-dbc-gui.exe': '20cb0114cf6bc9001baa67028caa06c5ff657fa8808c5df206e22d3314c153c0',
}
RC12_BINARIES = {
    'x64/sqlite3odbc-cis.dll': '95cd177d2b8086636d4072459e47bb3e7a81de047723f4c75855f1dda819f1c3',
    'x64/cis-dbc-gui.exe': '25b22c295f4fa14c0ae3dd7b11bd5009d8a0c219aaeac64d6fb84b407edd417d',
    'x86/sqlite3odbc-cis.dll': '38c599a0f94e3bc1a621f31255b4062c6c159565910bb2ae813f00fc93db8130',
    'x86/cis-dbc-gui.exe': '6720e8e5d338be0c1fcf286675d2eb944736d824298e034cef82c4c0a232027d',
}
RC122_BINARIES = {
    'x64/sqlite3odbc-cis.dll': 'c44abd784dae709d58c4e87a1a190dc810b0caae99408c875716bc74a66d7215',
    'x64/cis-dbc-gui.exe': 'bfb98230612d487f7adf7b559d245dbb5f8d6e01675d3ba8329b0946bdb80cba',
    'x86/sqlite3odbc-cis.dll': 'ce836b94864e16f519e032f08ff42df829b88a8815546281e4840a2b6615b757',
    'x86/cis-dbc-gui.exe': 'beffe741197ec977a5006896e44291e2c0a9cbb334ef5d678054171ea201c255',
}
RC123_BINARIES = {
    'x64/sqlite3odbc-cis.dll': 'ad49b5ba8705d38ad89688e6c163e9c3afed4ddfad2612598020eb56ca969200',
    'x64/cis-dbc-gui.exe': '95951a5fcc8a9d7f6f3b4dbd1cbba32563fc077e3efebf5c31186dde882e2d8d',
    'x86/sqlite3odbc-cis.dll': '25fbfb123b17bce219db324aa9dc58d1861285fd67707b815c22dada3231afc0',
    'x86/cis-dbc-gui.exe': 'cd618d866cf905b1b2bfceccd1cb05b28f830270ba96ead8213dbf8970dbb9bd',
}
DRAFT12_BINARIES = {
    'x64/sqlite3odbc-cis.dll': '5ba5e93664a9af83145128b1a97fb81d556b67651608acad4a3a261d64265202',
    'x64/cis-dbc-gui.exe': '0857decc49e6629b9c4f3fe06cdabd1d297972afdf9c05ce497d4e1056498cdb',
    'x86/sqlite3odbc-cis.dll': '38723eaaf3c71906d6e17fc6831b0068254b7b390561cc45f4e131a2b764a892',
    'x86/cis-dbc-gui.exe': 'fdae64b65605f2455f636126d163c3aff580be5a7de1e36d73cdf35f48beae7c',
}
CANDIDATES = {
    '--draft12': ('0.12.0', DRAFT12_BINARIES),
    '--rc12': ('0.12.0-rc.1', RC12_BINARIES),
    '--rc12-2': ('0.12.0-rc.2', RC122_BINARIES),
    '--rc12-3': ('0.12.0-rc.3', RC123_BINARIES),
}


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def verify(base, pin, icu, *, candidate=None):
    manifest = (ROOT / 'TEST-SHA256SUMS').read_bytes()
    check(sha256(manifest).hexdigest() == pin, 'Unexpected test manifest')
    names = set()
    for line in manifest.decode('ascii').splitlines():
        digest, name = line.split('  ', 1)
        allowed = name.endswith('.py') or name == 'cis_strings.inc' or name in PROBES
        check(Path(name).name == name and allowed and name not in names, 'Invalid kit')
        names.add(name)
        check(sha256((ROOT / name).read_bytes()).hexdigest() == digest, f'Changed {name}')
    scripts = {p.name for p in ROOT.glob('*.py')}
    check(names - PROBES == scripts | {'cis_strings.inc'}, 'Unexpected kit inventory')
    check(not icu or PROBES <= names, 'Missing probe hashes')
    version, binaries = CANDIDATES[candidate] if candidate else ('alpha.6', BINARIES)
    for name, digest in binaries.items():
        if icu or name != 'x86/sqlite3odbc-cis.dll':
            check(sha256((base / name).read_bytes()).hexdigest() == digest, f'Expected {version} {name}')
    print(f'PASS kit and installed {version} files', pin)


def catalog_text(key):
    """Read the seven literal strings for this control from the pinned source."""
    source = (ROOT / 'cis_strings.inc').read_text(encoding='utf-8')
    rows = source.split('CIS_STRING(CIS_T_' + key + ',\n')[1].splitlines()[:len(TAGS) - 1]
    check(len(rows) == len(TAGS) - 1 and rows[-1].endswith(')'), 'Catalog layout')
    return [json.loads(row.strip()[1:-1]) for row in rows]


def check_icu(base):
    failed = []
    with tempfile.TemporaryDirectory(prefix='cis-icu-') as tmp:
        for arch, bits in (('x86', 32), ('x64', 64)):
            print('Checking installed ODBC', arch)
            try:
                result = subprocess.run([ROOT / f'installed-{arch}.exe',
                                         base / arch / 'sqlite3odbc-cis.dll', 'icu'],
                                        cwd=tmp, timeout=45, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, encoding='ascii', errors='replace')
                print(result.stdout, end='')
                if result.returncode or f'PASS installed ODBC {bits}-bit' not in result.stdout:
                    failed.append(arch)
            except (OSError, subprocess.TimeoutExpired) as error:
                print(error)
                failed.append(arch)
    return failed


def preference():
    import winreg as reg
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, UI) as key:
            try:
                return True, reg.QueryValueEx(key, 'Language')
            except FileNotFoundError:
                return True, None
    except FileNotFoundError:
        return False, None


@contextmanager
def restore_language():
    import winreg as reg
    existed, original = preference()
    check(original is None or original[1] == reg.REG_SZ, 'Unexpected language value type')
    print('Original Language', repr(original), 'UI key existed', existed)
    try:
        yield
    finally:
        present, current = preference()
        if current != original:
            with reg.OpenKey(reg.HKEY_CURRENT_USER, UI, 0, reg.KEY_SET_VALUE) as key:
                if original is None:
                    reg.DeleteValue(key, 'Language')
                else:
                    reg.SetValueEx(key, 'Language', 0, original[1], original[0])
        if present and not existed:
            with reg.OpenKey(reg.HKEY_CURRENT_USER, UI) as key:
                check(reg.QueryInfoKey(key)[:2] == (0, 0), 'Unexpected new UI settings')
            reg.DeleteKey(reg.HKEY_CURRENT_USER, UI)
        check(preference() == (existed, original), 'UI preference restore failed')
        print('PASS original Language restored')


def settings(name):
    import winreg as reg
    from test_windows_odbc import ODBC_INI
    with reg.OpenKey(reg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
        return sorted(reg.EnumValue(key, i) for i in range(reg.QueryInfoKey(key)[1]))


class Dialogs:
    def __init__(self, images):
        self.images = images
        self.notes = catalog_text('LANGUAGE_NOTE')
        self.saved = catalog_text('LANGUAGE_SAVED')
        from test_windows_compatibility import automatic
        self.langid = C.windll.kernel32.GetUserDefaultUILanguage()
        self.auto = automatic(self.langid)
        self.user = C.WinDLL('user32', use_last_error=True)
        # Only the disposable Python host opts in. Never change the user's scale.
        self.user.SetProcessDPIAware()
        self.dpi = self.user.GetDpiForSystem()
        print(f'Windows UI LANGID 0x{self.langid:04x}, system DPI {self.dpi}, '
              f'Automatic expects {TAGS[self.auto + 1]}')
        self.item = self.api('GetDlgItem', W.HWND, W.HWND, C.c_int)
        self.visible = self.api('IsWindowVisible', W.BOOL, W.HWND)
        self.enabled = self.api('IsWindowEnabled', W.BOOL, W.HWND)
        self.pid = self.api('GetWindowThreadProcessId', W.DWORD, W.HWND, C.POINTER(W.DWORD))
        self.post = self.api('PostMessageW', W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        self.message = self.api('SendMessageTimeoutW', C.c_ssize_t, W.HWND, W.UINT,
                                W.WPARAM, W.LPARAM, W.UINT, W.UINT, C.POINTER(C.c_size_t))
        self.rect = self.api('GetWindowRect', W.BOOL, W.HWND, C.POINTER(W.RECT))
        self.dpi_for = self.api('GetDpiForWindow', W.UINT, W.HWND)

    def api(self, name, result, *args):
        fn = getattr(self.user, name)
        fn.restype, fn.argtypes = result, args
        return fn

    def send(self, hwnd, message, w=0, l=0):
        result = C.c_size_t()
        check(hwnd and self.message(hwnd, message, w, l, 2, 3000, C.byref(result)),
              f'Missing control or timeout, message {message:#x}')
        return result.value

    def text(self, hwnd):
        buf = C.create_unicode_buffer(1024)
        self.send(hwnd, 13, len(buf), C.addressof(buf))
        return buf.value

    def bounds(self, hwnd, controls):
        outer = W.RECT()
        check(self.rect(hwnd, C.byref(outer)), 'Dialog rectangle')
        print('Dialog DPI', self.dpi_for(hwnd), 'size', outer.right - outer.left, outer.bottom - outer.top)
        for control in controls:
            child = self.item(hwnd, control)
            r = W.RECT()
            check(self.visible(child) and self.rect(child, C.byref(r)) and
                  outer.left <= r.left < r.right <= outer.right and
                  outer.top <= r.top < r.bottom <= outer.bottom, f'Control {control} outside dialog')

    def capture(self, hwnd, name):
        """Render only the test dialog's Settings page, never desktop pixels."""
        if self.images is None:
            return
        check(self.visible(self.item(hwnd, 1732)), 'Expected the Settings page')
        area = W.RECT()
        check(self.rect(hwnd, C.byref(area)), 'Window bounds')
        w, h = area.right - area.left, area.bottom - area.top
        check(0 < w <= 4096 and 0 < h <= 4096, 'Unexpected test dialog size')
        size = w * h * 4
        info = struct.pack('<IiiHHIIiiII', 40, w, h, 1, 32, 0, size, 0, 0, 0, 0)
        gdi = C.WinDLL('gdi32')
        gdi.CreateCompatibleDC.restype = gdi.CreateDIBSection.restype = W.HANDLE
        gdi.SelectObject.restype = W.HANDLE
        dc = W.HANDLE(gdi.CreateCompatibleDC(None))
        check(dc, 'Memory DC')
        pixels = C.c_void_p()
        bitmap = old = None
        try:
            bitmap = W.HANDLE(gdi.CreateDIBSection(dc, info, 0, C.byref(pixels), None, 0))
            check(bitmap and pixels, 'Dialog bitmap')
            old = W.HANDLE(gdi.SelectObject(dc, bitmap))
            check(old, 'Select dialog bitmap')
            render = self.api('PrintWindow', W.BOOL, W.HWND, W.HDC, W.UINT)
            redraw = self.api('RedrawWindow', W.BOOL, W.HWND, W.LPVOID, W.HANDLE, W.UINT)
            redraw(hwnd, None, None, 0x585)  # Paint the frame and children before collecting pixels.
            print('Rendering Settings', name)
            time.sleep(.55)
            # Request a synchronous window repaint. Inspect the actual strings
            # independently because a nonblank bitmap can still omit a label.
            if not render(hwnd, dc, 0):
                print('OPEN take a manual Settings screenshot', name)
                return
            gdi.GdiFlush()
            data = C.string_at(pixels, size)
            # PrintWindow can report success for a uniformly blank surface.
            colors = set()
            for i in range(0, size, 16):
                colors.add(data[i:i+3])
                if len(colors) > 4:
                    break
            if len(colors) <= 4:
                print('OPEN blank Settings image, visual review needed', name)
                return
            header = struct.pack('<2sIHHI', b'BM', 54 + size, 0, 0, 54)
            (self.images / (name + '.bmp')).write_bytes(header + info + data)
            print('Saved Settings for visual review', name)
        finally:
            if old:
                gdi.SelectObject(dc, old)
            if bitmap:
                gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)

    def apply(self, hwnd, choice):
        from test_windows_compatibility import APPLY_LANGUAGE
        combo, button = self.item(hwnd, 1731), self.item(hwnd, 1732)
        check(self.visible(combo) and self.send(combo, 0x146) == len(TAGS), 'Language selector')
        check(self.send(combo, 0x14e, choice) == choice, 'Select language')
        self.send(button, 0xf5)
        pos = choice - 1 if choice else self.auto
        check(self.send(combo, 0x147) == choice and self.text(button) == APPLY_LANGUAGE[pos],
              'Settings translation ' + TAGS[choice])
        for control, expected in ((1733, self.notes[pos]), (1734, self.saved[pos])):
            label = self.item(hwnd, control)
            actual = self.text(label)
            check(self.visible(label) and actual == expected,
                  f'{TAGS[choice]} control {control}: expected {expected!r}, got {actual!r}')
        print('PASS visible note and saved status', TAGS[choice], 'as', TAGS[pos + 1])
        stored = preference()[1]
        check(stored and stored[0] == TAGS[choice], 'Shared language preference')
        return pos

    def driver(self, dll, name):
        from test_windows_compatibility import DRIVER, DSN_TITLE, Header, STRICT, TABS
        timer = C.WINFUNCTYPE(None, W.HWND, W.UINT, C.c_size_t, W.DWORD)
        active = self.api('GetActiveWindow', W.HWND)
        schedule = self.api('SetTimer', C.c_size_t, W.HWND, C.c_size_t, W.UINT, timer)
        cancel = self.api('KillTimer', W.BOOL, W.HWND, C.c_size_t)
        driver = C.WinDLL(str(dll))
        driver.ConfigDSN.argtypes = [W.HWND, W.WORD, C.c_char_p, C.c_char_p]
        driver.ConfigDSN.restype = W.BOOL
        seen, errors = [], []

        @timer
        def visit(_wnd, _msg, token, _time):
            hwnd = active()
            if not hwnd or not self.visible(hwnd) or not self.item(hwnd, 400):
                return
            cancel(None, token)
            try:
                check(self.text(self.item(hwnd, 400)) == name, 'Unexpected DSN dialog')
                tab = self.item(hwnd, TABS)

                def page(index):
                    self.send(tab, 0x130c, index)
                    self.send(hwnd, 0x4e, TABS, C.addressof(Header(tab, TABS, -551)))

                timeout = self.item(hwnd, 405)
                value = C.create_unicode_buffer('13791')
                self.send(timeout, 12, 0, C.addressof(value))
                page(1)
                strict = self.item(hwnd, STRICT)
                self.send(strict, 0xf5)
                check(self.send(strict, 0xf0) == 1, 'StrictOEMCP edit')
                for choice in ORDER:
                    page(self.send(tab, 0x1304) - 2)
                    pos = self.apply(hwnd, choice)
                    check(self.text(hwnd) == DSN_TITLE[pos], 'DSN title')
                    if not seen:
                        self.bounds(hwnd, [1731, 1732, 1733, 1734, 2])
                    if choice in (3, 0) or (choice == 1 and self.auto != 0):
                        self.capture(hwnd, 'dsn-' + TAGS[choice])
                    page(0)
                    check(self.visible(timeout) and self.text(timeout) == '13791', 'Unsaved timeout')
                    page(1)
                    check(self.send(strict, 0xf0) == 1, 'Unsaved StrictOEMCP')
                    seen.append(choice)
                    print('PASS x64 DSN edits', TAGS[choice])
            except Exception as exc:
                errors.append(exc)
            finally:
                self.post(hwnd, 0x111, 2, 0)  # Cancel only.

        token = schedule(None, 0, 200, visit)
        check(token, 'SetTimer')
        try:
            saved = driver.ConfigDSN(self.api('GetDesktopWindow', W.HWND)(), 2, DRIVER.encode('ascii'),
                                     f'DSN={name}\0\0'.encode('ascii'))
        finally:
            cancel(None, token)
        if errors:
            raise errors[0]
        check(not saved and tuple(seen) == ORDER, 'Incomplete ConfigDSN check')

    def dbc(self, base, arch, fixture):
        from test_dbc_bigint import DATA
        from test_windows_compatibility import APPLY_LANGUAGE
        find = self.api('FindWindowExW', W.HWND, W.HWND, W.HWND, W.LPCWSTR, W.LPCWSTR)
        fixture.write_bytes(DATA)
        process = subprocess.Popen([base / arch / 'cis-dbc-gui.exe', fixture])
        hwnd = None
        try:
            deadline = time.monotonic() + 20
            while not hwnd and time.monotonic() < deadline:
                window = None
                while True:
                    window = find(None, window, '#32770', 'Capture CIS — BIGINT')
                    if not window:
                        break
                    owner = W.DWORD()
                    self.pid(window, C.byref(owner))
                    if owner.value == process.pid and self.visible(window) and self.item(window, 105):
                        hwnd = window
                        break
                check(process.poll() is None, 'DBC process exited early')
                time.sleep(.1)
            check(hwnd, f'No {arch} DBC dialog')
            check(self.text(self.item(hwnd, 107)) == OPEN[self.auto], 'Inherited Automatic')
            self.send(self.item(hwnd, 102), 0xf5)  # Select both synthetic fields.
            table, tab = self.item(hwnd, 101), self.item(hwnd, 105)
            check(self.send(table, 0x1004) == 2, 'Expected two BIGINT fields')
            for choice in ORDER:
                self.send(tab, 0x100, 0x27)  # Right to Settings
                if choice == ORDER[0]:
                    check(self.send(self.item(hwnd, 1731), 0x147) == 0, 'Missing shared Automatic')
                    check(self.text(self.item(hwnd, 1732)) == APPLY_LANGUAGE[self.auto], 'Inherited label')
                    self.bounds(hwnd, [1731, 1732, 1733, 1734, 2])
                pos = self.apply(hwnd, choice)
                if choice in (3, 0) or (choice == 1 and self.auto != 0):
                    self.capture(hwnd, f'dbc-{arch}-{TAGS[choice]}')
                self.send(tab, 0x100, 0x25)  # Left to fields
                check(self.text(self.item(hwnd, 107)) == OPEN[pos], 'Translated DBC button')
                check(self.visible(table) and self.enabled(self.item(hwnd, 1)), 'Lost DBC selection')
                for row in range(2):
                    check(self.send(table, 0x102c, row, 0xf000) == 0x2000, 'Unchecked DBC field')
                check(self.text(self.item(hwnd, 104)) == str(fixture), 'Changed DBC path')
                print('PASS', arch, 'DBC path and both selections', TAGS[choice])
        finally:
            if hwnd and process.poll() is None:
                self.post(hwnd, 0x111, 2, 0)
            try:
                process.wait(timeout=6)
            except subprocess.TimeoutExpired:
                process.terminate()  # Only our disposable DBC process.
                process.wait(timeout=6)
                raise
        check(fixture.read_bytes() == DATA and not fixture.with_name(fixture.stem + '_Integer64.DBC').exists(),
              'DBC Cancel changed files')


def run(pin, images, icu, *, candidate=None):
    base = Path(os.environ['ProgramFiles']) / 'SQLiteODBC-CIS'
    verify(base, pin, icu, candidate=candidate)
    failed = check_icu(base) if icu else []
    sys.path.insert(0, str(ROOT))
    from test_international import profile
    ui = Dialogs(images)
    dll = base / 'x64/sqlite3odbc-cis.dll'
    with restore_language(), tempfile.TemporaryDirectory(prefix='cis-ui-') as tmp:
        folder = Path(tmp)
        with profile(folder, dll, folder / 'synthetic.db') as name:
            before = settings(name)
            ui.driver(dll, name)
            check(settings(name) == before, 'DSN changed after Cancel')
            print('PASS Cancel retained original DSN')
        for arch in ('x64', 'x86'):
            ui.dbc(base, arch, folder / (arch + '.DBC'))
    verify(base, pin, icu, candidate=candidate)
    if ui.auto == 0 and ui.langid & 1023 not in (0, 9):
        print('PASS English fallback on an unsupported display language')
    else:
        print('OPEN English fallback on an unsupported display language')
    print('PASS' if ui.dpi > 96 else 'OPEN', 'enlarged system scale')
    print('Visual clipping and glyph coverage need a separate visual check.')
    check(not failed, f'ICU probe or statement reuse failed for {failed}')


def main():
    if sys.platform != 'win32' or not sys.flags.isolated or C.sizeof(C.c_void_p) != 8:
        raise SystemExit('Use 64-bit Windows Python with -I and the test manifest hash')
    options = set(sys.argv[2:])
    candidates = options & CANDIDATES.keys()
    if len(sys.argv) < 2 or len(candidates) > 1 or options - candidates - {'--screens', '--icu'}:
        raise SystemExit('Supply the manifest hash, optional --screens, --icu and one of ' + ', '.join(CANDIDATES))
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    path = folder / 'ui.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as log, redirect_stdout(log), redirect_stderr(log):
        try:
            run(sys.argv[1], folder if '--screens' in options else None, '--icu' in options,
                candidate=next(iter(candidates), None))
        except BaseException:
            traceback.print_exc()
            print('FAIL Windows UI state')
            raise
        print('PASS Windows UI state')
    print('PASS Windows UI state. See ui.log for the active language, DPI and any open checks.')


if __name__ == '__main__':
    main()
