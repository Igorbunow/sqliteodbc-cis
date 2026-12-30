"""Check the combined NSIS archive and all three payloads without installing it."""
import argparse
from pathlib import Path
import re
import struct
import subprocess
import tempfile

import test_winarm64
from test_sqlite_sources import check_windows_series
from test_engine_features import digest, require
from test_win32_package import PACKAGE, ROOT, check_language_imports, check_pe, resources

SETUP = f'sqliteodbc-cis-windows-{PACKAGE}.exe'
TOOLS = ('cis-dbc.exe', 'cis-dbc-gui.exe')
PROGRAMS = ('sqlite3odbc-cis.dll', 'sqlite3.exe', 'cis-snapshot.exe', *TOOLS)
DOCS = {'license.terms', 'UNICODE-LICENSE.txt', 'README.md', 'README-upstream.txt',
        'DBC.md', 'EXPAT-LICENSE.txt'}
ARCHES = ('x86', 'x64', 'arm64')
PAYLOAD = DOCS | {f'{arch}/{name}' for arch in ARCHES for name in PROGRAMS}
FILES = PAYLOAD | {SETUP, 'setup.log', 'build-info.txt'} | {f'{arch}/build.log' for arch in ARCHES}


def win7_image(path, machine=0x14c):
    """Reject newer PE subsystem targets and known post-Windows 7 hard imports."""
    data = path.read_bytes()
    pe, = struct.unpack_from('<I', data, 60)
    require(data[pe:pe+4] == b'PE\0\0' and
            struct.unpack_from('<H', data, pe + 4)[0] == machine, f'Wrong CPU: {path}')
    require(struct.unpack_from('<HH', data, pe + 24 + 48) <= (6, 1), f'Newer subsystem: {path}')
    prefix = 'i686' if machine == 0x14c else 'x86_64'
    table = subprocess.check_output([prefix + '-w64-mingw32-objdump', '-p', path], text=True)
    if path.name == 'cis-dbc-gui.exe':
        check_language_imports(table)
    if path.name in PROGRAMS[:3]:
        require('TryAcquireSRWLockExclusive' in table, f'{path} missing native SQLite try-lock')
    for symbol in ('GetSystemTimePreciseAsFileTime',
                   'IsWow64Process2', 'GetMachineTypeAttributes', 'GetDpiForWindow'):
        require(not re.search(r'\b' + symbol + r'\b', table), f'{path} requires {symbol}')


def check(package, commit, *, mode='local', signing='unsigned'):
    paths = list(package.rglob('*'))
    require(not any(p.is_symlink() for p in paths), 'Unexpected link')
    require({p.relative_to(package).as_posix() for p in paths if not p.is_dir()} == FILES | {'SHA256SUMS'},
            'Unexpected package contents')
    entries = (package / 'SHA256SUMS').read_text(encoding='ascii').splitlines()
    require(sorted(entries) == sorted(f'{digest(package / name)}  {name}' for name in FILES),
            'Package checksum mismatch')
    info = (package / 'build-info.txt').read_text(encoding='ascii').splitlines()
    check_windows_series(info)
    expected = {f'package={PACKAGE}', f'mode={mode}', f'commit={commit}', 'tree=clean',
                'sqlite_source=bundled', f'authenticode={signing}', 'target=windows-x86-x64-arm64'}
    require(re.fullmatch('[0-9a-f]{40}', commit) and expected <= set(info), 'Wrong build identity')
    inputs = ['sqliteodbc-0.99991/cis_win_utf8.h', 'cis-fork/packaging/installer-windows.nsi', 'cis-fork/packaging/sqlite-features.rsp',
              'third_party/sqlite/sqlite3.c', 'third_party/sqlite/shell.c']
    inputs.extend('cis-fork/packaging/' + name for name in
                  ('windows-core.sh', 'installer-options.nsh', 'installer-components.nsh', 'installer-shell.cpp', 'installer-known.h', 'build-installer.sh', 'sqlite-cli-clock.h'))
    inputs.extend('cis-fork/tools/snapshot/' + name for name in
                  ('link.sh', 'snapshot.c', 'storage.c', 'storage.h'))
    for name in inputs:
        require(f'{digest(ROOT / name)}  {name}' in info, f'Unexpected input {name}')
    win7_image(package / SETUP)
    baseline = None
    for arch in ('x86', 'x64'):
        for name in PROGRAMS:
            win7_image(package / arch / name, 0x8664 if arch == 'x64' else 0x14c)
        driver = package / arch / 'sqlite3odbc-cis.dll'
        names = check_pe(driver, True, arch == 'x64')
        check_pe(package / arch / 'sqlite3.exe', False, arch == 'x64')
        check_pe(package / arch / 'cis-snapshot.exe', False, arch == 'x64')
        signature = names, resources(driver, PACKAGE)
        require(baseline is None or signature == baseline, 'Dialog or export differences')
        baseline = signature
        for tool, subsystem in zip(TOOLS, (3, 2)):
            data = (package / arch / tool).read_bytes()
            start, = struct.unpack_from('<I', data, 60)
            machine, = struct.unpack_from('<H', data, start + 4)
            subsystem_id, = struct.unpack_from('<H', data, start + 24 + 68)
            require(data[start:start+4] == b'PE\0\0' and subsystem_id == subsystem and
                    machine == (0x8664 if arch == 'x64' else 0x14c), f'Unexpected {arch}/{tool}')
    for name in PROGRAMS:
        test_winarm64.machine(package / 'arm64' / name)
    test_winarm64.inspect(package / 'arm64', PACKAGE, ('cis-snapshot.exe',))
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['7z', 'x', '-y', '-o' + tmp, package / SETUP], check=True, stdout=subprocess.DEVNULL)
        files = Path(tmp) / '$PLUGINSDIR'
        extracted = {p.relative_to(files).as_posix() for p in files.rglob('*') if p.is_file()}
        require(extracted == PAYLOAD | {'modern-wizard.bmp', 'nsDialogs.dll', 'System.dll', 'CisSetup.dll'},
                f'Unexpected installer inventory {sorted(extracted)}')
        for name in ('nsDialogs.dll', 'System.dll', 'CisSetup.dll'):
            win7_image(files / name)
        print('PASS x86 installer, plug-ins and x86/x64 Windows 7 PE import checks')
        for name in sorted(PAYLOAD):
            require(digest(files / name) == digest(package / name), f'Archive mismatch {name}')
    print('PASS combined package, 15 native programs, 6 shared documents, dialogs and ODBC exports')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--mode', choices=('local', 'test', 'release'), default='local')
    parser.add_argument('--signing', choices=('unsigned', 'test-signed'), default='unsigned')
    args = parser.parse_args()
    check(args.package.resolve(strict=True), args.commit, mode=args.mode, signing=args.signing)
