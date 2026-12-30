"""Check the ARM64 package on Linux or exercise it with an ARM64 Windows client."""
import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from test_sqlite_sources import check_windows_series
from test_engine_features import VERSION, digest, require
from test_odbc_inventory import EXPORTS
from test_win32_abi import PROBE, case
from test_win32_engine import CLI, DLL, FILES
import test_dbc_bigint as dbc

ROOT = Path(__file__).resolve().parents[2]
DBC = 'cis-dbc.exe'
GUI = 'cis-dbc-gui.exe'
CONTENTS = (FILES - {'pe-info.txt'}) | {DBC, GUI, 'DBC.md', 'EXPAT-LICENSE.txt'}


def machine(path):
    data = path.read_bytes()
    offset, = struct.unpack_from('<I', data, 60)
    signature, cpu, flags, magic = struct.unpack_from('<4sH16xHH', data, offset)
    require(data.startswith(b'MZ') and signature == b'PE\0\0' and (cpu, magic) == (0xaa64, 0x20b),
            f'Expected ARM64 PE32+ in {path.name}')
    require(flags & 2 and bool(flags & 0x2000) == (path.name == DLL), 'Wrong PE type')
    subsystem, = struct.unpack_from('<H', data, offset + 24 + 68)
    require(subsystem == (2 if path.name in (GUI, DLL) else 3), 'Unexpected subsystem')
    if path.name in (DBC, GUI):
        # Keep the pinned UCRT toolchain's subsystem version on both DBC programs.
        require(struct.unpack_from('<HH', data, offset + 24 + 48) == (6, 0),
                'Unexpected DBC subsystem version')
    if path.name in (DLL, CLI, 'cis-snapshot.exe'):
        source_id = re.search(rb'^#define SQLITE_SOURCE_ID\s+"([^"]+)"',
                              (ROOT / 'third_party/sqlite/sqlite3.h').read_bytes(), re.M)[1]
        require(source_id in data, 'SQLite source ID mismatch')
    print('PASS ARM64', path.name, digest(path))


def manifest(package, commit):
    files = list(package.iterdir())
    require({p.name for p in files} == CONTENTS | {'SHA256SUMS'} and
            all(p.is_file() and not p.is_symlink() for p in files), 'Unexpected package contents')
    expected = sorted(f'{digest(package / name)}  {name}' for name in CONTENTS)
    require(sorted((package / 'SHA256SUMS').read_text(encoding='ascii').splitlines()) == expected,
            'Checksum mismatch')
    version = os.environ.get('CIS_BUILD_VERSION') or (ROOT / 'cis-fork/VERSION').read_text().strip()
    info = (package / 'build-info.txt').read_text(encoding='ascii').splitlines()
    check_windows_series(info, staged=True)
    require(re.fullmatch('[0-9a-f]{40}', commit), 'Expected full source revision')
    for field in ('tree=clean', 'target=windows-arm64', 'mode=local', 'sqlite_source=bundled',
                  'compiler_target=aarch64-w64-windows-gnu', 'authenticode=unsigned',
                  f'package={version}', f'commit={commit}'):
        key = field.split('=')[0] + '='
        require([line for line in info if line.startswith(key)] == [field], f'Expected {field}')
    for source in (ROOT / 'cis-fork/packaging/sqlite-features.rsp', ROOT / 'third_party/sqlite/sqlite3.c'):
        require(f'{digest(source)}  {source.name}' in info, f'Unexpected input {source.name}')
    for name in (DLL, CLI, DBC, GUI):
        machine(package / name)
    return version


def inspect(package, version, extra=()):
    from test_win32_package import check_language_imports, resource, resources
    ui = {'advapi32.dll', 'comctl32.dll', 'comdlg32.dll', 'gdi32.dll', 'shell32.dll', 'user32.dll'}
    for name in (DLL, CLI, DBC, GUI, *extra):
        text = subprocess.check_output(['llvm-readobj', '--coff-imports', package / name], text=True)
        deps = {x.lower() for x in re.findall(r'^  Name: (\S+)', text, re.M)}
        expected = {'kernel32.dll'}
        if name in (DLL, GUI):
            expected |= ui
            check_language_imports(text)
        if name == DLL:
            expected.add('odbccp32.dll')
        crt = {x for x in deps if re.fullmatch(r'api-ms-win-crt-[a-z]+-l1-1-0\.dll', x)}
        require(crt and deps - crt == expected, f'Unexpected imports for {name}: {sorted(deps)}')
    text = subprocess.check_output(['llvm-readobj', '--coff-exports', package / DLL], text=True)
    symbols = re.findall(r'^  Name: (\S+)', text, re.M)
    require('ConfigDSN' in symbols and sorted(s for s in symbols if s.startswith('SQL')) == sorted(EXPORTS),
            'Expected ConfigDSN and the full ODBC inventory')
    resources(package / DLL, version)
    resource(package / GUI, 5, 100)
    resource(package / GUI, 24, 1)
    print('PASS imports, DBC resources, ConfigDSN and', len(EXPORTS), 'ODBC exports')


def utilities(args, work):
    def call(name, *params):
        exe = work / name
        shutil.copyfile(args.package / name, exe)
        runner = [str(args.wine)] if args.wine else []
        result = subprocess.run([*runner, str(exe), *params], cwd=work, stdout=subprocess.PIPE,
                                check=True, timeout=90)
        return result.stdout.decode('utf-8').strip()

    query = ("SELECT sqlite_version(),json_extract('[9007199254740993]','$[0]'),"
             "hex(cis_nfc_u16_0(char(1077,776))),sqlite_compileoption_used('ENABLE_FTS5');")
    require(call(CLI, '-batch', '-bail', '-init', 'NUL', ':memory:', query) == VERSION + '|9007199254740993|D191|1', 'CLI smoke check')
    source = work / 'parts.dbc'
    source.write_bytes(dbc.DATA)
    call(DBC, source.name, '--field', *dbc.FIELD, '--output', 'copy.dbc')
    converted = dbc.table('A', '12').replace('>19<', '>20<')
    expected = dbc.fixture(converted, dbc.table('B'), dbc.table('C', '4'))
    require(source.read_bytes() == dbc.DATA and (work / 'copy.dbc').read_bytes() == expected,
            'Unexpected DBC conversion')
    print('PASS SQLite CLI and DBC Unicode field conversion')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--probe', type=Path, help='Run the separate ARM64 ABI client')
    parser.add_argument('--probe-sha256')
    parser.add_argument('--wine', type=Path, help='Isolated Wine ARM64 launcher on Linux')
    parser.add_argument('--manager', action='store_true', help='Also use a temporary volatile test profile')
    args = parser.parse_args()
    args.package = args.package.resolve(strict=True)
    version = manifest(args.package, args.commit)
    if not args.probe:
        require(not (args.manager or args.wine or args.probe_sha256), 'Missing ABI client')
        inspect(args.package, version)
        return
    args.probe = args.probe.resolve(strict=True)
    require(args.probe.name == PROBE and digest(args.probe) == args.probe_sha256, 'Wrong test program')
    machine(args.probe)
    if sys.platform == 'win32':
        require(not args.wine, 'Use the native client on Windows')
    else:
        require(args.wine and args.wine.is_absolute(), 'Provide an isolated Wine ARM64 launcher')
    routes = ['direct-W']
    if args.manager:
        routes.extend(['manager-W', 'manager-A'])
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        evidence = work / 'evidence'
        evidence.mkdir()
        failures = []
        try:
            utilities(args, work)
        except (AssertionError, subprocess.SubprocessError, OSError) as exc:
            print('FAIL utilities', exc, flush=True)
            failures.append('utilities')
        for route in routes:
            for step in (0, 1):
                try:
                    case(args, evidence, work, route, step)
                except (AssertionError, subprocess.SubprocessError, OSError, ValueError) as exc:
                    print('FAIL', route, step, exc, flush=True)
                    failures.append(f'{route}-{step}')
    manifest(args.package, args.commit)
    require(not failures, f'ARM64 failures {failures}')
    print('PASS Windows ARM64 client', len(routes) * 2, 'cases')


if __name__ == '__main__':
    main()
