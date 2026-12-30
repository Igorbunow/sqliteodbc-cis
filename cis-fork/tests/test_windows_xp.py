"""Check the isolated experimental XP installer, portable ZIP and both PE sets."""
import argparse
from hashlib import sha256
from pathlib import Path
import os
import re
import struct
import subprocess
import tempfile
import zipfile

from test_sqlite_sources import check_windows_series
from test_engine_features import require
from test_win32_package import check_pe, resource, resources

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'third_party/sqlite-windows-xp'
FILES = {'sqlite3odbc-cis.dll', 'sqlite3.exe', 'cis-dbc.exe', 'cis-dbc-gui.exe', 'cis-snapshot.exe'}
DOCS = {'README.md', 'license.terms', 'DBC.md', 'UNICODE-LICENSE.txt', 'EXPAT-LICENSE.txt', 'build-info.txt'}
CPUS = ('x86', 'x64')
NEW_API = re.compile(r'\b(?:TrySubmitThreadpoolCallback|CallbackMayRunLong|FreeLibraryWhenCallbackReturns|'
                     r'GetTickCount64|GetSystemTimePreciseAsFileTime|InitOnce\w+|\w+SRWLock\w*|'
                     r'GetFinalPathNameByHandle\w|RegGetValue[AW]|RegDeleteTree[AW]|GetFileInformationByHandleEx|'
                     r'InitializeCriticalSectionEx|GetThreadUILanguage|GetDpiForWindow|CancelIoEx|'
                     r'GetUserDefaultLocaleName|IsWow64Process2|SetThreadErrorMode|BCrypt\w+)\b')


def inspect(path, minor, *, installer=False):
    data = path.read_bytes()
    pe, = struct.unpack_from('<I', data, 60)
    magic, machine = struct.unpack_from('<4sH', data, pe)
    require(data[:2] == b'MZ' and magic == b'PE\0\0' and machine == (0x14c if minor == 1 else 0x8664),
            f'Wrong architecture in {path.name}')
    os_major, os_minor, _, _, major, sub = struct.unpack_from('<6H', data, pe + 24 + 40)
    subsystem, = struct.unpack_from('<H', data, pe + 24 + 68)
    expected = (5, minor)
    versions = [(os_major, os_minor), (major, sub)]
    require(all(v <= expected if installer else v == expected for v in versions), f'Wrong PE versions {versions}')
    require(subsystem == (2 if installer or path.name == 'cis-dbc-gui.exe' else 3), 'Wrong subsystem')
    dump = subprocess.check_output(['objdump', '-p', path], text=True)
    imports = dump.partition('The Export Tables')[0]
    require(not NEW_API.search(imports), f'Post-XP API dependency in {path}')
    libs = {s.lower() for s in re.findall(r'DLL Name:\s*(\S+)', imports)}
    allowed = {'kernel32.dll', 'msvcrt.dll', 'user32.dll', 'shell32.dll', 'advapi32.dll', 'gdi32.dll',
               'comctl32.dll', 'comdlg32.dll', 'odbccp32.dll'}
    if installer:
        allowed.update(('ole32.dll', 'version.dll', 'shlwapi.dll'))
    require(libs and libs <= allowed, f'Unexpected DLLs in {path}: {libs - allowed}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--tree', choices=('clean', 'modified'), default='clean')
    args = parser.parse_args()
    folder = args.folder.resolve(strict=True)
    version = os.getenv('CIS_BUILD_VERSION') or (ROOT / 'cis-fork/VERSION').read_text().strip()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    name = 'sqliteodbc-cis-windows-xp-experimental-' + version
    installer = folder / (name + '.exe')
    outer = {name + ext for ext in ('.exe', '.zip')}
    require({p.name for p in folder.iterdir()} == outer | {'SHA256SUMS'}, 'Unexpected package layout')
    payload = DOCS | {f'{cpu}/{file}' for cpu in CPUS for file in FILES}
    portable = payload | {f'{cpu}/check-xp.exe' for cpu in CPUS}

    def check(folder, names):
        require(all(not (folder / f).is_symlink() for f in names | {'SHA256SUMS'}), 'No links allowed')
        expected = sorted(f'{sha256((folder / f).read_bytes()).hexdigest()}  {f}' for f in names)
        require(sorted((folder / 'SHA256SUMS').read_text().splitlines()) == expected, 'Unexpected manifest')

    check(folder, outer)
    inspect(installer, 1, installer=True)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        with zipfile.ZipFile(folder / (name + '.zip')) as z:
            require(sorted(z.namelist()) == sorted(f'{name}/{f}' for f in portable | {'SHA256SUMS'}),
                    'Wrong XP ZIP layout')
            z.extractall(base)
        pkg = base / name
        check(pkg, portable)
        lines = (pkg / 'build-info.txt').read_text().splitlines()
        check_windows_series(lines, 'windows-xp')
        info = set(lines)
        require({f'package={version}', f'commit={commit}', f'tree={args.tree}', 'target=windows-xp-x86-x64',
                 'mode=experimental', 'sqlite_source=bundled', 'sqlite_profile=windows-xp',
                 'sqlite_version=3.53.4', 'authenticode=unsigned'} <= info, 'Wrong XP identity')
        for file in ('sqlite3.c', 'sqlite3.h', 'sqlite3ext.h', 'shell.c'):
            f = SOURCE / file
            require(f'{sha256(f.read_bytes()).hexdigest()}  {f.relative_to(ROOT)}' in info, 'Source mismatch')
        extracted = base / 'nsis'
        subprocess.run(['7z', 'x', '-y', '-o' + str(extracted), installer], check=True, stdout=subprocess.PIPE)
        actual = {p.relative_to(extracted).as_posix() for p in extracted.rglob('*') if p.is_file()
                  and '$PLUGINSDIR' not in p.parts and p.name != 'uninstall.exe'}
        require(actual == payload, f'Wrong NSIS contents: {actual ^ payload}')
        for f in payload:
            require((extracted / f).read_bytes() == (pkg / f).read_bytes(), f'Setup mismatch {f}')
        for cpu in CPUS:
            part = pkg / cpu
            for file in FILES | {'check-xp.exe'}:
                inspect(part / file, 1 if cpu == 'x86' else 2)
            for file in ('sqlite3odbc-cis.dll', 'sqlite3.exe', 'cis-snapshot.exe'):
                check_pe(part / file, file.endswith('.dll'), cpu == 'x64', source=SOURCE)
            resources(part / 'sqlite3odbc-cis.dll', version, '3.53.4')
            resource(part / 'cis-dbc-gui.exe', 5, 100)
    print('PASS XP ZIP, setup, both CPUs, engine identities, exports, dialogs and known import limits')


if __name__ == '__main__':
    main()
