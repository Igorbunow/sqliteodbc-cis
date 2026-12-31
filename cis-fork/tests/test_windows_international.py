"""Run multilingual ODBC checks on a verified Windows x64 installation."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parent


def verify_files(pin, root=ROOT):
    data = (root / 'TEST-SHA256SUMS').read_bytes()
    if sha256(data).hexdigest() != pin:
        raise RuntimeError('Test manifest mismatch')
    names = set()
    for line in data.decode('ascii').splitlines():
        digest, name = line.split('  ', 1)
        auxiliary = name == 'FIXTURE-SHA256SUMS' or name in {
            f'{arch}/{tool}' for arch in ('x86', 'x64')
            for tool in ('win32-abi.exe', 'version.exe', 'identifiers.exe')
        }
        script = Path(name).name == name and name.endswith(('.py', '.ps1'))
        if not (auxiliary or script) or name in names:
            raise RuntimeError(f'Invalid or duplicate kit entry: {name!r}')
        if sha256((root / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f'Changed {name}')
        names.add(name)
    if {name for name in names if name.endswith('.py')} != {path.name for path in root.glob('*.py')}:
        raise RuntimeError('Test inventory mismatch')
    print('PASS kit', pin, len(names), 'files')


def exact_bytes(kernel, cp, text):
    """Return bytes only after an exact Win32 round trip, including embedded zeros."""
    if not text:
        return b''
    wide = text.encode('utf-16le')
    buf = C.create_string_buffer(4 * len(wide))
    n = kernel.WideCharToMultiByte(cp, 0, wide, len(wide)//2, buf, len(buf), None, None)
    if not n:
        raise C.WinError()
    check = C.create_string_buffer(4*n)
    count = kernel.MultiByteToWideChar(cp, 0, buf, n, check, len(check)//2)
    if not count:
        raise C.WinError()
    return buf.raw[:n] if check.raw[:2*count] == wide else None


def legacy(dll, folder, evidence):
    from international_data import PAGES, SAMPLES
    from test_international import CHAR, WIDE, SCHEMA, bound, parameter, profile, quote, verify_rows
    from test_cursor_values import CursorAPI, require

    kernel = C.WinDLL('kernel32')
    kernel.WideCharToMultiByte.argtypes = [C.c_uint, C.c_uint, C.c_void_p, C.c_int,
                                          C.c_void_p, C.c_int, C.c_void_p, C.c_void_p]
    kernel.MultiByteToWideChar.argtypes = kernel.WideCharToMultiByte.argtypes[:6]
    print('ACP', kernel.GetACP(), 'OEM', kernel.GetOEMCP(), 'LCID', hex(kernel.GetThreadLocale()),
          'ANSI file APIs', kernel.AreFileApisANSI())
    controls = {1250: 'Ł', 1251: 'Ё', 1252: 'œ', 1253: 'Σ', 1254: 'ı', 1255: 'ש',
                1256: 'ش', 1257: 'Ā', 1258: 'ư', 874: 'ก', 932: 'あ', 936: '电',
                949: '한', 950: '電', 437: 'ü', 850: 'ü', 852: 'Ł', 866: 'Я', 65001: '🔌'}
    for page in PAGES:
        if not kernel.IsValidCodePage(page):
            print('UNAVAILABLE Win32 page', page)
            continue
        require(exact_bytes(kernel, page, controls[page]) is not None, f'CP{page} round trip')
        exact = [key for key, value in SAMPLES.items() if exact_bytes(kernel, page, value) is not None]
        require('en' in exact and ('supplementary' in exact) == (page == 65001), f'CP{page} controls')
        if page == 65001:
            require(len(exact) == len(SAMPLES), 'UTF-8 losses')
        print('Win32 only CP', page, 'exact', len(exact), ','.join(exact))

    # Match wmb_to_utf_sized on modern Windows. Do not change the thread locale.
    cp = 3 if kernel.AreFileApisANSI() else 1  # CP_THREAD_ACP or CP_OEMCP
    path = folder / 'legacy.db'
    path.touch()
    api = CursorAPI(C.WinDLL('odbc32.dll'), 'A', False)
    accepted = {}
    with profile(folder, dll, path, legacy=True) as name, api.opened(name, login=True) as db:
        loaded_driver(dll)
        api.sql(db, SCHEMA)
        for tag, text in SAMPLES.items():
            raw = exact_bytes(kernel, cp, text)
            if raw is None:
                continue
            key = quote(tag)
            parameter(api, db, f'INSERT INTO parts VALUES({key},?)', CHAR, raw)
            select = 'SELECT value FROM parts WHERE tag=' + key
            bound(api, db, select, WIDE, text.encode('utf-16le'))
            bound(api, db, select, CHAR, raw)
            accepted[tag] = text
    verify_rows(path, accepted, evidence)
    print('PASS active Windows CHAR OEMCP=1', len(accepted), ','.join(accepted))


def loaded_driver(dll):
    """Reject silent fallback to an installed copy of the same driver."""
    kernel = C.WinDLL('kernel32', use_last_error=True)
    modules, size = (C.c_void_p * 2048)(), C.c_ulong()
    enum = C.WinDLL('psapi').EnumProcessModules
    enum.argtypes = [C.c_void_p, C.c_void_p, C.c_ulong, C.c_void_p]
    if not enum(C.c_void_p(-1), modules, C.sizeof(modules), C.byref(size)) or size.value > C.sizeof(modules):
        raise RuntimeError('Cannot check loaded modules')
    kernel.GetModuleFileNameW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_ulong]
    paths = set()
    for handle in modules[:size.value // C.sizeof(C.c_void_p)]:
        buf = C.create_unicode_buffer(32768)
        if not kernel.GetModuleFileNameW(handle, buf, len(buf)):
            raise C.WinError(C.get_last_error())
        file = Path(buf.value)
        if file.name.lower() == dll.name.lower():
            paths.add(file.resolve())
    if paths != {dll.resolve()}:
        raise RuntimeError(f'Expected only {dll}, found {paths}')


def windows(evidence, dll=None):
    from test_international import run
    if dll is None:
        from test_windows_trace import verified_live_driver
        dll = verified_live_driver(ROOT.name)
    print('Windows build', sys.getwindowsversion().build, 'Python', sys.version.split()[0])
    with tempfile.TemporaryDirectory(prefix='cis-intl-') as tmp:
        folder = Path(tmp).resolve()
        if (ROOT / 'test_windows_compatibility.py').is_file():
            from test_windows_compatibility import exercise
            exercise(folder, dll)
        run(folder, dll, 'odbc32.dll', evidence)
        legacy_dir = folder / 'Legacy'
        legacy_dir.mkdir()
        legacy(dll, legacy_dir, evidence)


def main():
    if sys.platform != 'win32' or C.sizeof(C.c_void_p) != 8 or not sys.flags.isolated:
        raise RuntimeError('Use Windows x64 Python -I')
    directory = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    directory.mkdir(parents=True)
    path = directory / 'international.log'
    print(path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as log, redirect_stdout(log), redirect_stderr(log):
        try:
            if len(sys.argv) != 2:
                raise RuntimeError('Use Windows x64 Python -I and the test manifest hash')
            verify_files(sys.argv[1])
            sys.path.append(str(ROOT))
            windows(directory)
            print('PASS Windows international')
        except Exception:
            traceback.print_exc()
            print('FAIL Windows international')
            raise
    print('PASS Windows international')


if __name__ == '__main__':
    main()
