"""Report font hints from the JP01 test profile without copying private INI data."""
import codecs
import ctypes as C
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sys
import unicodedata

LOGS = Path(__file__).resolve().parent.parent / 'cis-0ee7773' / 'logs'
DEFAULTS = Path(r'C:\Cadence\SPB_25.1\tools\capture\Capture.ini')
# These tokens filter diagnostic output. They are not proposed Capture settings.
LABEL = re.compile(
    r'(?:capture|cis|application|general|global|default|settings?|preferences?|options?|ui|'
    r'prop(?:ert(?:y|ies))?|editor|grid|spread(?:sheet)?|table|sheet|cell|column|row|'
    r'header|display|view|edit|session|log|text|list|part|data|base|explorer|browser|'
    r'fonts?|face|type|size|height|width|name|char(?:acter)?|set|code|page|[ _.-])+',
    re.I | re.ASCII)
FACES = ('MS UI Gothic', 'MS Gothic', 'MS PGothic', 'Meiryo', 'Meiryo UI', 'Yu Gothic',
         'Yu Gothic UI', 'MS Sans Serif', 'Microsoft Sans Serif', 'MS Shell Dlg',
         'MS Shell Dlg 2', 'Segoe UI', 'Arial', 'Tahoma', 'Verdana', 'Calibri',
         'Courier New', 'Consolas', 'System')
FONTS = {s.casefold(): s for s in FACES}
FONTS.update({'ms ゴシック': 'MS Gothic', 'ms pゴシック': 'MS PGothic', 'メイリオ': 'Meiryo'})


def safe_name(name):
    return name if len(name) <= 64 and LABEL.fullmatch(name) else '<other>'


def settings(data):
    """Preserve repeated sections and line numbers, including unknown font entries."""
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = data.decode('utf-16')
    else:
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = data.decode('cp932', errors='replace')
    section = ''
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith((';', '#')):
            continue
        if line.startswith('['):
            section = line[1:].partition(']')[0].strip()
            if re.search('prop(?:erty|erties|edit)|spread|grid', section, re.I):
                yield f'Line {number} [{safe_name(section)}]'
            continue
        key, sep, value = line.partition('=')
        key = key.strip()
        if not sep:
            continue
        if not re.search(r'font|char[ _-]*set|code[ _-]*page|typeface', key, re.I):
            if not (re.search('font|spread|grid|prop', section, re.I) and
                    key.lower() in ('face', 'size', 'height', 'name')):
                continue
        value = unicodedata.normalize('NFKC', value.strip().strip('"'))
        shown = FONTS.get(value.casefold(), '<other>')
        if re.fullmatch(r'-?[0-9]{1,5}', value) and safe_name(key) != '<other>':
            shown = value
        yield f'Line {number} [{safe_name(section)}] {safe_name(key)} = {shown}'


JP_FACES = ('MS Sans Serif', 'Arial', 'Tahoma', 'MS UI Gothic')


def substitutions(reg, cleared=False):
    """Read the eight JP01 test values. Do not log unrelated replacements."""
    path = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes'
    for bits, view in ((64, reg.KEY_WOW64_64KEY), (32, reg.KEY_WOW64_32KEY)):
        for face in JP_FACES:
            try:
                with reg.OpenKey(reg.HKEY_LOCAL_MACHINE, path, 0, reg.KEY_QUERY_VALUE | view) as key:
                    value, kind = reg.QueryValueEx(key, face + ',0')
                match = kind == reg.REG_SZ and value.casefold() == 'ms ui gothic,128'
                status = 'match' if match else 'different'
            except FileNotFoundError:
                status = 'missing'
            except OSError:
                status = 'unreadable'
            yield f'{bits} {face},0 {status}', status == ('missing' if cleared else 'match')


def jp_check(cleared=False):
    folder = LOGS / datetime.now(timezone.utc).strftime('jp-check-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Results folder', folder)
    with (folder / 'session.log').open('x', encoding='ascii', buffering=1) as log:
        try:
            import winreg
            ok = C.sizeof(C.c_void_p) == 8 and (cleared or C.windll.kernel32.GetACP() == 932)
            print('Python bits', C.sizeof(C.c_void_p) * 8, file=log)
            for line, match in substitutions(winreg, cleared):
                print(line, file=log)
                ok = match and ok
            for line in windows_fonts(jp=True):
                print(line, file=log)
        except (ImportError, OSError, RuntimeError, AttributeError, C.ArgumentError) as exc:
            print(type(exc).__name__, file=log)
            ok = False
        expected = 'ABSENT all eight JP entries.' if cleared else 'MATCH x64 CP932 and eight test values.'
        result = expected if ok else 'CHECK configuration.'
        result += ' Review GDI and Capture separately.'
        print(result, file=log)
        print(result)
        return int(not ok)


def windows_fonts(jp=False):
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
        for charset in (0, 128):
            control = Font.from_buffer_copy(icon)
            control.charset = charset
            samples.append(('icon-control', control))
    else:
        raise OSError('Windows icon title font unavailable')
    faces = ('MS Shell Dlg', 'MS Shell Dlg 2', 'Segoe UI', 'Tahoma', 'MS UI Gothic', 'Meiryo UI')
    if jp:
        faces += ('MS Sans Serif', 'Arial')
    for face in faces:
        for charset in (1, 0, 128):  # DEFAULT, ANSI, SHIFTJIS
            samples.append(('test', Font(height=-14, weight=400, charset=charset, face=face)))
    yield 'GDI requested face/charset -> selected face/charset. Widths = CP932 A / Unicode W / Western W'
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
                for part, word in [('R1', 'Резистор 10k'), ('R2', '電子 10k')]:
                    raw = word.encode('cp932')
                    widths.append(f"{part} {width(raw)}/{width(word)}/{width(raw.decode('cp1252'))}")
                yield (f'{label} {ascii(spec.face)}/{spec.charset} -> {ascii(face.value)}/{selected}  '
                       + '  '.join(widths))
            finally:
                if old:
                    gdi.SelectObject(dc, old)
                gdi.DeleteObject(font)
    finally:
        gdi.DeleteDC(dc)


def profile_snapshot(root, previous, log):
    """Compare only known test INIs. Keep bytes in memory and redact settings."""
    current = {}
    for letter in 'ABCD':
        folder = root / ('JP01-Face-' + letter)
        try:
            files = sorted(p for p in folder.iterdir()
                           if re.fullmatch(r'Capture(?:_[0-9]+)?\.ini', p.name, re.I))
            for path in files:
                try:
                    data = path.read_bytes()
                except OSError as exc:
                    print(letter, path.name, type(exc).__name__, file=log)
                    continue
                key = (letter, path.name.lower())
                state = 'first' if key not in previous else (
                    'same' if previous[key] == data else 'changed')
                current[key] = data
                print(letter, path.name, len(data), state, file=log)
                for line in settings(data):
                    if re.search(r'\[(?:CIS )?Spreadsheet\]', line, re.I):
                        print(line, file=log)
        except OSError as exc:
            print(letter, type(exc).__name__, file=log)
    for key in sorted(previous.keys() - current.keys()):
        print(*key, 'no longer readable', file=log)
    return current


def reopen():
    folder = LOGS / datetime.now(timezone.utc).strftime('reopen-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Results folder', folder)
    with (folder / 'session.log').open('x', encoding='ascii', buffering=1) as log:
        previous = {}
        try:
            root = Path(os.environ['LOCALAPPDATA'])
            for stage in ('Before launch', 'Property Editor visible', 'After Capture exits'):
                input(stage + ' - press Enter to sample INI files: ')
                print(stage, file=log)
                previous = profile_snapshot(root, previous, log)
                if not previous.get(('A', 'capture.ini')):
                    print('Missing or empty A profile', file=log)
                    break
            else:
                print('DONE', file=log)
                print('DONE')
                return 0
        except (EOFError, KeyboardInterrupt, KeyError, OSError) as exc:
            print(type(exc).__name__, file=log)
        print('CHECK', file=log)
        print('CHECK session.log')
        return 1


def main():
    folder = LOGS / datetime.now(timezone.utc).strftime('fonts-%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    print('Results folder', folder)
    local = os.environ.get('LOCALAPPDATA')
    profile = Path(local) / 'CIS-JP-Font' / 'Capture.ini' if local else None
    status = 0
    with (folder / 'session.log').open('x', encoding='ascii', buffering=1) as log:
        print('JP01 font check. Capture runtime fonts are unknown.', file=log)
        for label, path in [('Test profile', profile), ('Optional installation defaults', DEFAULTS)]:
            print(label, file=log)
            try:
                if path is None:
                    raise FileNotFoundError
                lines = list(settings(path.read_bytes()))
            except (OSError, UnicodeError) as exc:
                print(type(exc).__name__, file=log)
                if label == 'Test profile':
                    status = 1
                continue
            print('\n'.join(lines) or 'No matching INI entries.', file=log)
        try:
            for line in windows_fonts():
                print(line, file=log)
        except (OSError, RuntimeError, AttributeError, C.ArgumentError) as exc:
            print('Windows font check incomplete', type(exc).__name__, file=log)
            status = 1
        result = 'CHECK session.log. No settings changed.' if status else 'DONE. No settings changed.'
        print(result, file=log)
        print(result)
    return status


if __name__ == '__main__':
    if sys.argv[1:] == ['--jp-cleared']:
        sys.exit(jp_check(cleared=True))
    if sys.argv[1:] == ['--jp-check']:
        sys.exit(jp_check())
    sys.exit(reopen() if sys.argv[1:] == ['--reopen'] else main())
