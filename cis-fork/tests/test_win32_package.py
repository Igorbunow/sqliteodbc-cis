"""Inspect the local x86 package on Debian, optionally comparing the accepted v0.7.0 DLL and CLI."""
import argparse
import os
from pathlib import Path
import re
import struct
import subprocess

from test_sqlite_sources import check_windows_series
from test_odbc_inventory import EXPORTS
from test_port_libraries import check_exports
from test_engine_features import VERSION, digest, require
from test_win32_engine import CLI, DLL, manifest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = os.environ.get('CIS_BUILD_VERSION') or (ROOT / 'cis-fork/VERSION').read_text().strip()
SOURCE = ROOT / 'third_party/sqlite'
RELEASE = {DLL: 'b2d98ecf0da0826be966b6b492bbc68955ac0719b2e7b38dcb9ad3434ee7c610',
           CLI: 'a61b1a5a8f0885c50f30419259ad9375d3baa08e0abfea84ee141212d0a73808'}
IMPORTS = {'kernel32.dll', 'msvcrt.dll'}
DRIVER_IMPORTS = IMPORTS | {'comctl32.dll', 'comdlg32.dll', 'odbccp32.dll', 'user32.dll'}


def check_language_imports(table):
    """Both Windows dialogs persist one user preference using Unicode registry APIs."""
    for symbol in ('RegOpenKeyExW', 'RegQueryValueExW', 'RegCreateKeyExW', 'RegSetValueExW', 'RegCloseKey'):
        require(re.search(r'\b' + symbol + r'\b', table), f'Missing language preference import {symbol}')


def check_pe(path, driver, x64=False, *, legacy=False, source=SOURCE):
    data = path.read_bytes()
    offset, = struct.unpack_from('<I', data, 60)
    signature, machine, flags, magic = struct.unpack_from('<4sH16xHH', data, offset)
    expected = (0x8664, 0x20b) if x64 else (0x14c, 0x10b)
    require(data.startswith(b'MZ') and signature == b'PE\0\0' and (machine, magic) == expected,
            f'Wrong PE architecture for {path.name}')
    require(flags & 2 and bool(flags & 0x2000) == driver, f'Wrong binary type for {path.name}')
    require(struct.unpack_from('<H', data, offset + 24 + 68)[0] == 3, 'Unexpected subsystem')
    prefix = 'x86_64' if x64 else 'i686'
    pe = subprocess.check_output([prefix + '-w64-mingw32-objdump', '-p', path.name],
                                 cwd=path.parent, text=True, env=dict(os.environ, LC_ALL='C'))
    imports = {name.lower() for name in re.findall(r'DLL Name:\s*(\S+)', pe)}
    expected_imports = DRIVER_IMPORTS if driver else IMPORTS
    if driver and not legacy:
        expected_imports = expected_imports | {'advapi32.dll', 'gdi32.dll', 'shell32.dll'}
        check_language_imports(pe)
        for symbol in ('GetDeviceCaps', 'ShellExecuteW'):
            require(re.search(r'\b' + symbol + r'\b', pe), f'Missing Windows UI import {symbol}')
    require(imports == expected_imports, f'{path.name} imports {sorted(imports)}')
    source_id = re.search(rb'^#define SQLITE_SOURCE_ID\s+"([^"]+)"',
                          (source / 'sqlite3.h').read_bytes(), re.M)[1]
    require(source_id in data, f'SQLite source ID missing from {path.name}')
    names = check_exports(pe) if driver else set()
    if driver:
        require({name for name in names if name.startswith('SQL')} == set(EXPORTS),
                'Unexpected ODBC export inventory')
        require(not any('@' in name for name in names), 'Decorated exports')
    print('PASS', prefix, path.name, 'imports', sorted(imports), 'exports', len(names))
    return names


def resource(path, kind, number):
    content = subprocess.check_output(['wrestool', '-x', '-R', f'-t{kind}', f'-n{number}', path])
    require(content, f'Missing resource {kind}/{number}')
    return content


def resources(path, version, engine=VERSION):
    data = resource(path, 16, 1)
    for field in ('CIS compatibility fork ' + version, 'SQLite3 ODBC Driver (CIS compatibility fork)',
                  f'ODBC Driver for SQLite3 {engine}', '0.99991'):
        require((field + '\0').encode('utf-16-le') in data, f'Missing version value {field}')
    dialogs = [resource(path, 5, n) for n in (104, 105)]
    require(dialogs[0] != dialogs[1], 'Identical connection and setup dialogs')
    if version == PACKAGE:
        strict = 'Reject lossy conversion (StrictOEMCP)'.encode('utf-16-le')
        override = 'Ignore ReadOnly=1 in connection string'.encode('utf-16-le')
        require(all(page.count(strict) == 1 for page in dialogs), 'Missing StrictOEMCP checkbox')
        require(override not in dialogs[0] and dialogs[1].count(override) == 1,
                'ReadOnly override belongs only in the DSN editor')
    print('PASS version and both dialog resources', version)
    return dialogs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--commit', help='Require a clean build from this revision')
    parser.add_argument('--x64', type=Path, help='Verified Windows x64 0.7.0 release folder')
    args = parser.parse_args()
    package = args.package.resolve(strict=True)
    manifest(package)
    info = (package / 'build-info.txt').read_text(encoding='ascii').splitlines()
    check_windows_series(info, staged=True)
    fields = ['target=windows-x86', 'mode=local', 'sqlite_source=bundled', f'package={PACKAGE}',
              'compiler_target=i686-w64-mingw32', 'authenticode=unsigned']
    if args.commit:
        fields.extend(['tree=clean', f'commit={args.commit}'])
    for field in fields:
        require(field in info, f'Missing {field}')
    for source in (ROOT / 'cis-fork/packaging/sqlite-features.rsp', SOURCE / 'sqlite3.c'):
        require(f'{digest(source)}  {source.name}' in info, f'Unexpected source {source.name}')
    names = check_pe(package / DLL, True)
    check_pe(package / CLI, False)
    dialogs = resources(package / DLL, PACKAGE)
    if args.x64:
        for name, checksum in RELEASE.items():
            require(digest(args.x64 / name) == checksum, f'Expected accepted v0.7.0 {name}')
        require(names == check_pe(args.x64 / DLL, True, True, legacy=True), 'x64 export differences')
        check_pe(args.x64 / CLI, False, True)
        require(all(old != new for old, new in zip(resources(args.x64 / DLL, '0.7.0'), dialogs)),
                'Expected redesigned dialogs since 0.7.0')
        print('PASS matching 0.7.0 exports and redesigned dialogs')


if __name__ == '__main__':
    main()
