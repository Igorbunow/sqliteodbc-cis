"""Check the combined NSIS archive and both native payloads without installing it."""
import argparse
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from test_engine_features import digest, require
from test_win32_package import PACKAGE, ROOT, check_pe, resources

SETUP = f'sqliteodbc-cis-windows-{PACKAGE}.exe'
TOOLS = ('cis-dbc.exe', 'cis-dbc-gui.exe')
PROGRAMS = ('sqlite3odbc-cis.dll', 'sqlite3.exe', *TOOLS)
DOCS = {'license.terms', 'UNICODE-LICENSE.txt', 'README.md', 'README-upstream.txt',
        'DBC.md', 'EXPAT-LICENSE.txt'}
PAYLOAD = DOCS | {f'{arch}/{name}' for arch in ('x86', 'x64') for name in PROGRAMS}
FILES = PAYLOAD | {SETUP, 'setup.log', 'build-info.txt', 'x64/build.log', 'x86/build.log'}


def check(package, commit, *, mode='local', signing='unsigned'):
    paths = list(package.rglob('*'))
    require(not any(p.is_symlink() for p in paths), 'Unexpected link')
    require({p.relative_to(package).as_posix() for p in paths if not p.is_dir()} == FILES | {'SHA256SUMS'},
            'Unexpected package contents')
    entries = (package / 'SHA256SUMS').read_text(encoding='ascii').splitlines()
    require(sorted(entries) == sorted(f'{digest(package / name)}  {name}' for name in FILES),
            'Package checksum mismatch')
    info = (package / 'build-info.txt').read_text(encoding='ascii').splitlines()
    expected = {f'package={PACKAGE}', f'mode={mode}', f'commit={commit}', 'tree=clean',
                'sqlite_source=bundled', f'authenticode={signing}', 'target=windows-x86-x64'}
    require(re.fullmatch('[0-9a-f]{40}', commit) and expected <= set(info), 'Wrong build identity')
    inputs = ['cis-fork/packaging/installer-windows.nsi', 'cis-fork/packaging/sqlite-features.rsp',
              'third_party/sqlite/sqlite3.c', 'third_party/sqlite/shell.c']
    inputs.extend('cis-fork/packaging/' + name for name in
                  ('installer-options.nsh', 'installer-shell.cpp', 'installer-known.h', 'build-installer.sh'))
    for name in inputs:
        require(f'{digest(ROOT / name)}  {name}' in info, f'Unexpected input {name}')
    baseline = None
    for arch in ('x86', 'x64'):
        driver = package / arch / 'sqlite3odbc-cis.dll'
        names = check_pe(driver, True, arch == 'x64')
        check_pe(package / arch / 'sqlite3.exe', False, arch == 'x64')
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
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['7z', 'x', '-y', '-o' + tmp, package / SETUP], check=True, stdout=subprocess.DEVNULL)
        files = Path(tmp) / '$PLUGINSDIR'
        extracted = {p.relative_to(files).as_posix() for p in files.rglob('*') if p.is_file()}
        require(extracted == PAYLOAD | {'modern-wizard.bmp', 'nsDialogs.dll', 'System.dll', 'CisSetup.dll'},
                f'Unexpected installer inventory {sorted(extracted)}')
        for name in sorted(PAYLOAD):
            require(digest(files / name) == digest(package / name), f'Archive mismatch {name}')
    print('PASS combined package, 8 native programs, 6 shared documents, matching dialogs and exports')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--mode', choices=('local', 'test', 'release'), default='local')
    parser.add_argument('--signing', choices=('unsigned', 'test-signed'), default='unsigned')
    args = parser.parse_args()
    check(args.package.resolve(strict=True), args.commit, mode=args.mode, signing=args.signing)
