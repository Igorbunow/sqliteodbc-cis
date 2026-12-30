"""Verify a Windows 98/2000 ZIP, its two x86 profiles and known import limits."""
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
from test_odbc_inventory import EXPORTS
from test_windows_xp import ROOT, SOURCE, FILES, DOCS, NEW_API
from test_win32_package import check_pe, resource, resources

DRIVER = 'sqlite3odbc-cis.dll'
CHECK = 'cischeck.exe'
PROFILES = {'win98': {DRIVER, CHECK}, 'win2000': FILES | {CHECK}}
NT_ONLY = re.compile(r'\b(?:TryEnterCriticalSection|GetCPInfoEx[AW]|CreateFileMapping[AW]|'
                     r'MapViewOfFile|UnmapViewOfFile|_wopen|\w+W)\b')
NEW_CRT = re.compile(r'\b(?:_w?stat64|_fstat64|_localtime64|_time64|_aligned_malloc|rand_s)\b')


def inspect(path, profile):
    data = path.read_bytes()
    pe, = struct.unpack_from('<I', data, 60)
    magic, machine, flags, opt = struct.unpack_from('<4sH16xHH', data, pe)
    require(data[:2] == b'MZ' and (magic, machine, opt) == (b'PE\0\0', 0x14c, 0x10b)
            and flags & 2 and bool(flags & 0x2000) == (path.name == DRIVER), f'Wrong PE {path}')
    os_major, os_minor, _, _, major, minor = struct.unpack_from('<6H', data, pe+24+40)
    expected = (4, 10) if profile == 'win98' else (5, 0)
    require((os_major, os_minor) == (major, minor) == expected, f'Wrong OS floor in {path}')
    sub, = struct.unpack_from('<H', data, pe+24+68)
    require(sub == (2 if path.name == 'cis-dbc-gui.exe' else 3), 'Wrong subsystem')
    dump = subprocess.check_output(['i686-w64-mingw32-objdump', '-p', path],
                                   text=True, env=dict(os.environ, LC_ALL='C'))
    imports = re.split('The Export Tables|PE File Base Relocations|The Function Table',
                       dump.partition('The Import Tables')[2], maxsplit=1)[0]
    libs = {s.lower() for s in re.findall(r'DLL Name:\s*(\S+)', imports)}
    allowed = {'kernel32.dll', 'msvcrt.dll'}
    if path.name == CHECK:
        allowed.add('advapi32.dll')
    elif profile == 'win2000':
        allowed.update({'user32.dll', 'shell32.dll', 'advapi32.dll', 'gdi32.dll',
                        'comctl32.dll', 'comdlg32.dll', 'odbccp32.dll'})
    require(libs and libs <= allowed, f'Unexpected imports in {path}: {libs - allowed}')
    for rule in (NEW_API, NEW_CRT):
        require(not rule.search(imports), f'Newer APIs in {path}: {rule.findall(imports)}')
    if profile == 'win98':
        # MinGW probes the CRT with GetModuleHandleW. No driver path may
        # depend on wide Win32 file, GUI or registry entry points.
        bad = NT_ONLY.findall(imports.replace('GetModuleHandleW', ''))
        require(not bad, f'NT imports in {path}: {bad}')
    if path.name == DRIVER:
        rows = dump.partition('[Ordinal/Name Pointer] Table')[2].split('\n\n')[0].splitlines()
        names = {r.split()[-1] for r in rows if r.lstrip().startswith('[')}
        require({n for n in names if n.startswith('SQL')} == set(EXPORTS), 'ODBC exports changed')
        require(('ConfigDSN' in names) == (profile == 'win2000'), 'Unexpected setup exports')
        require(not {'install', 'uninstall'} & names, 'Unexpected built-in installer')
        source_id = re.search(rb'^#define SQLITE_SOURCE_ID\s+"([^"]+)"',
                              (SOURCE / 'sqlite3.h').read_bytes(), re.M)[1]
        require(source_id in data, 'Wrong SQLite source ID')
    elif path.name in ('sqlite3.exe', 'cis-snapshot.exe'):
        check_pe(path, False, source=SOURCE)


def manifest(folder, names):
    require(all(not (folder / n).is_symlink() for n in names | {'SHA256SUMS'}), 'No links allowed')
    expected = sorted(f'{sha256((folder / n).read_bytes()).hexdigest()}  {n}' for n in names)
    require(sorted((folder / 'SHA256SUMS').read_text().splitlines()) == expected, 'Manifest mismatch')


def verify(folder, tree='clean'):
    version = os.getenv('CIS_BUILD_VERSION') or (ROOT / 'cis-fork/VERSION').read_text().strip()
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    name = 'sqliteodbc-cis-windows-legacy-experimental-' + version
    archive = folder / (name + '.zip')
    require({p.name for p in folder.iterdir()} == {archive.name, 'SHA256SUMS'}, 'Wrong output set')
    manifest(folder, {archive.name})
    files = DOCS | {f'{profile}/{f}' for profile, names in PROFILES.items() for f in names}
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(archive) as z:
        require(sorted(z.namelist()) == sorted(f'{name}/{f}' for f in files | {'SHA256SUMS'}),
                'Wrong legacy ZIP layout')
        z.extractall(tmp)
        pkg = Path(tmp) / name
        manifest(pkg, files)
        lines = (pkg / 'build-info.txt').read_text().splitlines()
        check_windows_series(lines, 'windows-xp')
        info = set(lines)
        require({f'package={version}', f'commit={commit}', f'tree={tree}', 'target=windows-legacy-x86',
                 'mode=experimental', 'sqlite_source=bundled', 'sqlite_profile=windows-xp',
                 'sqlite_version=3.53.4', 'authenticode=unsigned'} <= info, 'Wrong identity')
        for file in ('sqlite3.c', 'sqlite3.h', 'sqlite3ext.h', 'shell.c'):
            f = SOURCE / file
            require(f'{sha256(f.read_bytes()).hexdigest()}  {f.relative_to(ROOT)}' in info, 'Source mismatch')
        for profile, names in PROFILES.items():
            for file in sorted(names):
                inspect(pkg / profile / file, profile)
            resources(pkg / profile / DRIVER, version, '3.53.4')
        resource(pkg / 'win2000/cis-dbc-gui.exe', 5, 100)
    print('PASS legacy ZIP, manifests, x86 PE versions, exports, resources and known import limits')
    return archive


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--tree', choices=('clean', 'modified'), default='clean')
    args = parser.parse_args()
    verify(args.folder.resolve(strict=True), args.tree)
