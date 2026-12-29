"""Check Capture locales and reproduce isolated Windows font trials."""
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
# Use the precise baseline observed on the test station. Never substitute
# a missing protected entry or overwrite another installation's settings.
LOCALES = {
    'ja-JP': 932, 'zh-CN': 936, 'zh-TW': 950, 'ko-KR': 949,
    'en-US': 1252, 'pl-PL': 1250, 'el-GR': 1253, 'tr-TR': 1254,
    'lt-LT': 1257, 'ru-RU': 1251, 'he-IL': 1255, 'ar-SA': 1256,
    'th-TH': 874, 'vi-VN': 1258,
}
SAMPLES = {
    'ja-JP': (128, 'Резистор 10k', '電子 10k'),
    'he-IL': (177, 'נגד 10k', 'נגד R12 25 ₪ 10k'),
    'ar-SA': (178, 'مقاومة 10k', 'جهد R12 25 V 10k'),
    'th-TH': (222, 'ตัวต้านทาน 10k', 'แรงดัน R12 25 V 10k'),
}
PRESERVE = {
    'ar-SA': {'MS Sans Serif,0': 'MS Sans Serif,178'},
    'th-TH': {'MS Sans Serif,0': 'MS Sans Serif,222', 'MS Shell Dlg,0': 'MS Sans Serif,222'},
}
ROOT = Path(__file__).resolve().parent
LOGS = ROOT / 'logs'


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_locale(kernel, locale):
    def read_name(function):
        name = C.create_unicode_buffer(85)
        check(function(name, len(name)), 'Cannot read Windows locale')
        return name.value

    acp = kernel.GetACP()
    user = read_name(kernel.GetUserDefaultLocaleName)
    system = read_name(kernel.GetSystemDefaultLocaleName)
    print('Expected', locale, 'ACP', LOCALES[locale])
    print('Actual ACP', acp, 'format', user, 'system', system,
          'UI language ID', hex(kernel.GetUserDefaultUILanguage() & 0xffff))
    check((acp, user, system) == (LOCALES[locale], locale, locale),
          'Check both settings in intl.cpl, turn off Beta UTF-8 and restart.')


def settings(locale, profile):
    check(locale in SAMPLES, 'No font trial for this locale. Use check only.')
    check(profile == 'tips' or (profile == 'base' and locale in ('he-IL', 'ja-JP')),
          'The base profile is for Hebrew and Japanese only.')
    names = BASE if locale == 'ja-JP' and profile == 'base' else ALL
    original = {**dict.fromkeys(names), **PRESERVE.get(locale, {})}
    if locale == 'he-IL':
        plan = BASE if profile == 'base' else ALL
    elif locale == 'ja-JP':
        plan = dict.fromkeys(names, 'MS UI Gothic,128')
    elif locale == 'ar-SA':
        plan = {k: v.replace(',177', ',178') for k, v in ALL.items() if original[k] is None}
    else:
        plan = {k: 'Tahoma,222' for k in ALL if original[k] is None}
    check(all(original[name] is None for name in plan), 'Protected mapping in plan')
    return original, plan


def snapshot(keys, names):
    data = {}
    for name in names:
        a, b = (keys.get((bits, name)) for bits in (64, 32))
        check(a == b, 'Views disagree for ' + name)
        data[name] = a
    return data


def remove_owned(keys, plan):
    errors = []
    for name, value in reversed(list(plan.items())):
        try:
            now = keys.get((64, name))
            check(keys.get((32, name)) == now, 'Views disagree for ' + name)
            if now is None:
                continue
            check(now == value, 'Changed externally, preserved ' + name)
            keys.remove((64, name))
            print('Removed', name)
        except Exception as exc:
            errors.append(str(exc))
    check(not errors, 'Check remaining mappings: ' + repr(errors))


def transaction(keys, mode, profile, state, host, measure, locale='he-IL'):
    original, plan = settings(locale, profile)
    expected = {**original, **plan}
    header = dict(host=host, key=KEY, profile=profile, original=original, expected=expected)
    journal = state.with_suffix('.writes')
    retired = state.with_suffix('.undone')
    if mode == 'before':
        check(not journal.exists() and not retired.exists() and not state.exists(), 'Finish the existing run first')
        current = snapshot(keys, original)
        print('Original', current)
        print('Required baseline', original)
        check(current == original, 'Unexpected baseline. Preserve existing settings.')
        print('To create', plan)
        baseline = measure()
        with state.open('x', encoding='ascii') as stream:
            json.dump([header, baseline], stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        return
    check(state.is_file(), 'Missing backup. Check folder, locale and before log.')
    record, baseline = json.loads(state.read_text(encoding='ascii'))
    # Older Japanese runs labeled the four-entry plan "tips". Allow only
    # cleanup against that exact backup, never a seven-entry apply or undo.
    if (record != header and locale == 'ja-JP' and profile == 'tips'
            and mode in ('undo', 'restored')):
        original, plan = settings(locale, 'base')
        header.update(original=original, expected={**original, **plan})
    check(record == header, 'Wrong backup, host or profile')
    check(not (retired.exists() and journal.exists()), 'Conflicting journals. Inspect manually.')
    if mode == 'undo':
        if journal.exists():
            names = journal.read_text(encoding='ascii').splitlines()
            check(names == list(plan)[:len(names)], 'Unexpected journal. Inspect manually.')
            remove_owned(keys, {name: plan[name] for name in names})
    current = snapshot(keys, original)
    print('Registry', current)
    if mode == 'apply':
        check(not retired.exists(), 'Finish restored before another trial.')
        check(current == original, 'Existing mapping. No changes.')
        made = {}
        try:
            with journal.open('x', encoding='ascii') as out:
                for name, value in plan.items():
                    check(snapshot(keys, [name])[name] is None, 'Conflict: ' + name)
                    keys.put((64, name), value)
                    made[name] = value
                    # Only journal completed writes. A crash before recording
                    # one leaves a baseline mismatch for manual review.
                    print(name, file=out)
                    out.flush()
                    os.fsync(out.fileno())
                    print('Created', name, value)
            check(snapshot(keys, original) == expected, 'Readback failed')
        except BaseException:
            remove_owned(keys, made)
            raise
    elif mode == 'after':
        check(current == expected, 'Unexpected mappings. Run undo.')
        actual = measure()
        for name in plan:
            prefix = 'test ' + repr(name[:-2]) + '/0 -> '
            row = next(s for s in actual if s.startswith(prefix))
            charset = SAMPLES[locale][0]
            result = 'MATCH' if f'/{charset} ' in row else 'UNCHANGED OR OTHER'
            print('GDI', name, charset, result)
    elif mode in ('undo', 'restored'):
        check(current == original, 'Registry differs from baseline')
        if mode == 'undo' and journal.exists():
            # A repeated undo must never remove new, identical external values.
            journal.rename(retired)
        if mode == 'restored':
            check(measure() == baseline, 'Registry restored but GDI differs. Check reboot and logs.')
            archived = state.with_name('verified-' + stamp() + '.json')
            source = retired if retired.exists() else journal
            if source.exists():
                source.rename(archived.with_suffix('.writes'))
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


def windows_fonts(locale):
    """Probe system defaults and requested fonts in our own memory DC, never Capture."""
    from ctypes import wintypes as W
    charset, first, second = SAMPLES[locale]
    acp = LOCALES[locale]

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
        for charset in (0, charset):
            control = Font.from_buffer_copy(icon)
            control.charset = charset
            samples.append(('icon-control', control))
    else:
        raise OSError('Windows icon title font unavailable')
    faces = ('MS Shell Dlg', 'MS Shell Dlg 2', 'Segoe UI', 'Tahoma', 'MS UI Gothic', 'Meiryo UI')
    faces += ('MS Sans Serif', 'Arial')
    for face in faces:
        for charset in (1, 0, charset):
            samples.append(('test', Font(height=-14, weight=400, charset=charset, face=face)))
    yield f'GDI requested face/charset -> selected face/charset. Widths = CP{acp} A / Unicode W / Western W'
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
                for part, word in [('ML02', first), ('ML04', second)]:
                    raw = word.encode(f'cp{acp}')
                    widths.append(f"{part} {width(raw)}/{width(word)}/{width(raw.decode('cp1252'))}")
                yield (f'{label} {ascii(spec.face)}/{spec.charset} -> {ascii(face.value)}/{selected}  '
                       + '  '.join(widths))
            finally:
                if old:
                    gdi.SelectObject(dc, old)
                gdi.DeleteObject(font)
    finally:
        gdi.DeleteDC(dc)


def measure(locale):
    rows = list(windows_fonts(locale))
    for line in rows:
        print(line)
    return rows


def main(default_locale=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('check', 'before', 'apply', 'after', 'undo', 'restored'))
    parser.add_argument('--locale', choices=LOCALES, default=default_locale,
                        required=default_locale is None)
    parser.add_argument('--profile', choices=('base', 'tips'), default='tips',
                        help='tips includes dialog fonts (default). Use base for the original '
                             'four Japanese or Hebrew substitutions.')
    args = parser.parse_args()
    mode, locale = args.mode, args.locale
    prefix = locale.split('-')[0]
    # Preserve the original Hebrew launcher's log location.
    logs = ROOT.parent / 'cis-0ee7773' / 'logs' if default_locale else LOGS
    folder = logs / (prefix + '-reg-' + stamp())
    folder.mkdir(parents=True)
    print('Log:', folder / 'session.log')
    with (folder / 'session.log').open('x', encoding='utf-8', buffering=1) as log:
        try:
            print(mode, locale, args.profile, file=log)
            check(sys.platform == 'win32' and C.sizeof(C.c_void_p) == 8, 'Requires x64 Windows Python')
            write = mode in ('apply', 'undo')
            if mode not in ('undo', 'restored'):
                with redirect_stdout(log):
                    check_locale(C.windll.kernel32, locale)
            if mode != 'check':
                settings(locale, args.profile)
                state = ROOT / (prefix + '-active.json')
                if mode == 'before':
                    check(not any(ROOT.glob('*-active.*')),
                          'Finish the existing run first')
                if write:
                    check(C.windll.shell32.IsUserAnAdmin(), 'Administrator PowerShell required')
                with ExitStack() as stack, redirect_stdout(log):
                    keys = Keys(stack, write)
                    transaction(keys, mode, args.profile, state, os.environ['COMPUTERNAME'],
                                lambda: measure(locale), locale)
            result = 'DONE ' + mode + ('. Restart Windows.' if write else '')
            print(result, file=log)
            print(result)
            return 0
        except Exception as exc:
            traceback.print_exc(file=log)
            print('STOP:', exc)
            return 1
        finally:
            log.flush()
            for line in (folder / 'session.log').read_text(encoding='utf-8').splitlines():
                if line.startswith(('Expected ', 'Actual ', 'To create ', 'GDI ')):
                    print(line)


if __name__ == '__main__':
    sys.exit(main())
