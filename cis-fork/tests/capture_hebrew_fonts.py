"""Controlled CP1255 font test for the disposable Windows acceptance station."""
import argparse
import ctypes as C
import json
import os
import sys
import traceback
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

KEY = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes'
BASE = {'MS Sans Serif,0': 'Arial,177', 'Arial,0': 'Arial,177',
        'Tahoma,0': 'Tahoma,177', 'MS UI Gothic,0': 'Arial,177'}
EXTRA = {'Segoe UI,0': 'Segoe UI,177', 'MS Shell Dlg,0': 'Arial,177',
         'MS Shell Dlg 2,0': 'Tahoma,177'}
ALL = {**BASE, **EXTRA}
ROOT = Path(__file__).resolve().parent
LOGS = ROOT.parent / 'cis-0ee7773' / 'logs'


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def snapshot(keys):
    data = {}
    for name in ALL:
        a, b = (keys.get((bits, name)) for bits in (64, 32))
        check(a == b, 'Views disagree for ' + name)
        data[name] = a
    return data


def remove_owned(keys, plan):
    errors = []
    for name, value in reversed(list(plan.items())):
        try:
            now = keys.get((64, name))
            if now is None:
                continue
            check(now == value, 'Changed externally, preserved ' + name)
            keys.remove((64, name))
            print('Removed', name)
        except Exception as exc:
            errors.append(str(exc))
    check(not errors, 'Check remaining mappings: ' + repr(errors))


def transaction(keys, mode, profile, state, host, measure):
    plan = BASE if profile == 'base' else ALL
    empty = dict.fromkeys(ALL)
    expected = {**empty, **plan}
    header = dict(host=host, key=KEY, profile=profile, original=empty, expected=expected)
    journal = state.with_suffix('.writes')
    if mode == 'before':
        check(not journal.exists() and not state.exists(), 'Finish the existing run first')
        current = snapshot(keys)
        print('Original', current)
        check(current == empty, 'Existing value. No writes allowed.')
        baseline = measure()
        with state.open('x', encoding='ascii') as stream:
            json.dump([header, baseline], stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        return
    record, baseline = json.loads(state.read_text(encoding='ascii'))
    check(record == header, 'Wrong backup, host or profile')
    if mode == 'undo':
        if journal.exists():
            names = journal.read_text(encoding='ascii').splitlines()
            check(names == list(plan)[:len(names)], 'Unexpected journal. Inspect manually.')
            remove_owned(keys, {name: plan[name] for name in names})
    current = snapshot(keys)
    print('Registry', current)
    if mode == 'apply':
        check(current == empty, 'Existing mapping. No changes.')
        made = {}
        try:
            with journal.open('x', encoding='ascii') as out:
                for name, value in plan.items():
                    check(keys.get((64, name)) is None, 'Conflict: ' + name)
                    print(name, file=out)
                    out.flush()
                    os.fsync(out.fileno())
                    keys.put((64, name), value)
                    made[name] = value
                    print('Created', name, value)
            check(snapshot(keys) == expected, 'Readback failed')
        except BaseException:
            remove_owned(keys, made)
            raise
    elif mode == 'after':
        check(current == expected, 'Unexpected mappings. Run undo.')
        actual = measure()
        for name in plan:
            prefix = 'test ' + repr(name[:-2]) + '/0 -> '
            row = next(s for s in actual if s.startswith(prefix))
            print('GDI', name, 'HEBREW' if '/177 ' in row else 'UNCHANGED OR OTHER')
    elif mode in ('undo', 'restored'):
        check(current == empty, 'Registry differs from baseline')
        if mode == 'restored':
            check(measure() == baseline, 'Registry restored but GDI differs. Check reboot and logs.')
            archived = state.with_name('verified-' + stamp() + '.json')
            if journal.exists():
                journal.rename(archived.with_suffix('.writes'))
            state.rename(archived)
            print('Archive', archived.name)


def stamp():
    return datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')


class Keys:
    def __init__(self, stack, write):
        import winreg as reg
        self.r = reg
        access = reg.KEY_QUERY_VALUE | (reg.KEY_SET_VALUE if write else 0)
        self.views = {bits: stack.enter_context(reg.OpenKey(reg.HKEY_LOCAL_MACHINE, KEY, 0, access | flag))
                      for bits,flag in [(64,reg.KEY_WOW64_64KEY),(32,reg.KEY_WOW64_32KEY)]}

    def get(self, key):
        bits, name = key
        try:
            value, kind = self.r.QueryValueEx(self.views[bits], name)
        except FileNotFoundError:
            return None
        if kind != self.r.REG_SZ:
            raise RuntimeError('Unexpected type for ' + name)
        return value

    def put(self, key, value):
        self.r.SetValueEx(self.views[key[0]],key[1],0,self.r.REG_SZ,value)

    def remove(self, key):
        self.r.DeleteValue(self.views[key[0]],key[1])


def windows_fonts():
    """Probe system defaults and requested fonts in our own memory DC, never Capture."""
    from ctypes import wintypes as W

    class Font(C.Structure):
        _fields_ = [(k, W.LONG) for k in ('height', 'width', 'escapement', 'orientation', 'weight')] + [
            ('style', C.c_ubyte * 3), ('charset', C.c_ubyte), ('options', C.c_ubyte * 4),
            ('face', C.c_wchar * 32)]

    class Metrics(C.Structure):
        _fields_ = [('size', W.UINT), ('dimensions', C.c_int * 5), ('caption', Font),
                    ('small_size', C.c_int * 2), ('small_caption', Font),
                    ('menu_size', C.c_int * 2), ('menu', Font), ('status', Font),
                    ('message', Font), ('padding', C.c_int)]

    if (C.sizeof(Font), C.sizeof(Metrics)) != (92, 504):
        raise RuntimeError('Unexpected Windows structure layout')
    kernel = C.WinDLL('kernel32')
    gdi = C.WinDLL('gdi32')
    user = C.WinDLL('user32')
    yield f'ACP {kernel.GetACP()}  user UI {kernel.GetUserDefaultUILanguage() & 0xffff:04x}'
    handle = C.c_void_p
    for name, result, args in (
        ('CreateCompatibleDC', handle, [handle]),
        ('CreateFontIndirectW', handle, [C.POINTER(Font)]),
        ('SelectObject', handle, [handle, handle]),
        ('DeleteObject', W.BOOL, [handle]),
        ('DeleteDC', W.BOOL, [handle]),
        ('GetTextFaceW', C.c_int, [handle, C.c_int, W.LPWSTR]),
        ('GetTextCharset', C.c_int, [handle]),
        ('GetTextExtentPoint32A', W.BOOL, [handle, C.c_char_p, C.c_int, C.POINTER(W.SIZE)]),
        ('GetTextExtentPoint32W', W.BOOL, [handle, C.c_wchar_p, C.c_int, C.POINTER(W.SIZE)]),
    ):
        fn = getattr(gdi, name)
        fn.restype, fn.argtypes = result, args

    def width(value):
        extent = W.SIZE()
        measure = gdi.GetTextExtentPoint32W if isinstance(value, str) else gdi.GetTextExtentPoint32A
        if not measure(dc, value, len(value), C.byref(extent)):
            raise OSError('Text measurement failed')
        return extent.cx

    metrics = Metrics(size=C.sizeof(Metrics))
    get_metrics = user.SystemParametersInfoW
    get_metrics.argtypes = [W.UINT, W.UINT, C.c_void_p, W.UINT]
    get_metrics.restype = W.BOOL
    if not get_metrics(0x0029, metrics.size, C.byref(metrics), 0):  # SPI_GETNONCLIENTMETRICS
        raise OSError('Windows font metrics unavailable')
    samples = [(name, getattr(metrics, name)) for name in ('caption', 'menu', 'status', 'message')]
    icon = Font()
    if get_metrics(0x001F, C.sizeof(icon), C.byref(icon), 0):  # SPI_GETICONTITLELOGFONT
        yield f'Icon title height={icon.height} weight={icon.weight} pitchFamily={icon.options[3]}'
        samples.append(('icon', icon))
        for charset in (0, 177):
            control = Font.from_buffer_copy(icon)
            control.charset = charset
            samples.append(('icon-control', control))
    else:
        raise OSError('Windows icon title font unavailable')
    faces = ('MS Shell Dlg', 'MS Shell Dlg 2', 'Segoe UI', 'Tahoma', 'MS UI Gothic', 'Meiryo UI')
    faces += ('MS Sans Serif', 'Arial')
    for face in faces:
        for charset in (1, 0, 177):  # DEFAULT, ANSI, HEBREW
            samples.append(('test', Font(height=-14, weight=400, charset=charset, face=face)))
    yield 'GDI requested face/charset -> selected face/charset. Widths = CP1255 A / Unicode W / Western W'
    dc = gdi.CreateCompatibleDC(None)
    if not dc:
        raise OSError('No memory DC')
    try:
        for label, spec in samples:
            font = gdi.CreateFontIndirectW(C.byref(spec))
            if not font:
                raise OSError('Cannot create font')
            old = gdi.SelectObject(dc, font)
            try:
                face = C.create_unicode_buffer(64)
                if not old or not gdi.GetTextFaceW(dc, len(face), face):
                    raise OSError('Cannot query selected font')
                selected = gdi.GetTextCharset(dc)
                widths = []
                for part, word in [('ML02', 'נגד 10k'), ('ML04', 'נגד R12 25 ₪ 10k')]:
                    raw = word.encode('cp1255')
                    widths.append(f"{part} {width(raw)}/{width(word)}/{width(raw.decode('cp1252'))}")
                yield (f'{label} {ascii(spec.face)}/{spec.charset} -> {ascii(face.value)}/{selected}  '
                       + '  '.join(widths))
            finally:
                if old:
                    gdi.SelectObject(dc, old)
                gdi.DeleteObject(font)
    finally:
        gdi.DeleteDC(dc)


def measure():
    rows = list(windows_fonts())
    for line in rows:
        print(line)
    return rows


def main():
    folder = LOGS / ('he-reg-' + stamp())
    folder.mkdir(parents=True)
    print('Log:', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        try:
            parser = argparse.ArgumentParser(description=__doc__)
            parser.add_argument('mode', choices=('before', 'apply', 'after', 'undo', 'restored'))
            parser.add_argument('--profile', choices=('base', 'tips'), default='tips')
            args = parser.parse_args()
            mode = args.mode
            print(mode, args.profile, file=log)
            check(sys.platform == 'win32' and C.sizeof(C.c_void_p) == 8, 'Requires x64 Windows Python')
            write = mode in ('apply', 'undo')
            if write:
                check(C.windll.shell32.IsUserAnAdmin(), 'Administrator PowerShell required')
            if mode not in ('undo', 'restored'):
                check(C.windll.kernel32.GetACP() == 1255, 'Expected ACP 1255')
            with ExitStack() as stack, redirect_stdout(log):
                keys = Keys(stack, write)
                transaction(keys, mode, args.profile, ROOT / 'he-active.json',
                            os.environ['COMPUTERNAME'], measure)
            if mode == 'after':
                for line in (folder / 'session.log').read_text(encoding='utf-8').splitlines():
                    if line.startswith('GDI '):
                        print(line)
            result = 'DONE ' + mode + ('. Restart Windows.' if write else '')
            print(result, file=log)
            print(result)
            return 0
        except Exception as exc:
            traceback.print_exc(file=log)
            print('STOP:', exc)
            return 1


if __name__ == '__main__':
    sys.exit(main())
