"""Check a trusted Linux test build after relocation, with private unixODBC profiles."""
import argparse
import ctypes as C
from functools import lru_cache
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from test_cursor_values import CursorAPI, require
from test_engine_features import VERSION, digest, run as compare_engines
from test_engine_options import scalar
from test_linux_multifile import verify as verify_multifile
from test_linux_preview import verify as verify_preview
from test_odbc_inventory import UNIX_EXPORTS
from test_port_libraries import DRIVER, ROOT, check_connect, info_text, profiles

# Package name, musl interpreter suffix and Alpine libc suffix.
MACHINES = {(1, 3): ('i386', 'i386', 'x86'), (2, 62): ('amd64', 'x86_64', 'x86_64'),
            (2, 183): ('arm64', 'aarch64', 'aarch64'), (1, 40): ('armhf', 'armhf', 'armv7'),
            (2, 243): ('riscv64', 'riscv64', 'riscv64')}
PACKAGE = os.environ.get('CIS_BUILD_VERSION') or (ROOT / 'cis-fork/VERSION').read_text().strip()
LIBRARY = f'sqlite3odbc-cis-{PACKAGE}.so'
UPSTREAM = (DRIVER / 'VERSION').read_text().strip()
MAJOR, MINOR, PATCH = PACKAGE.split('-', 1)[0].split('.')
ODBC_VERSION = f'{int(MAJOR):02}.{int(MINOR):02}.{int(PATCH):04}'
FILES = {LIBRARY, 'sqlite3', 'cis-snapshot', 'README.md', 'license.terms', 'UNICODE-LICENSE.txt',
         'odbc.ini.example', 'build-info.txt', 'deploy-linux.py',
         'cis-odbc', 'libodbc.so.2', 'unixODBC-LICENSE.txt', 'unixODBC-source.tar.gz'}


@lru_cache(maxsize=1)
def target():
    with open(sys.executable, 'rb') as stream:
        header = stream.read(20)
    machine = header[18:20]
    key = header[4], int.from_bytes(machine, 'little')
    require(key in MACHINES and header[4] * 4 == C.sizeof(C.c_void_p), f'Unsupported Python ABI {key}')
    arch, loader, _ = MACHINES[key]
    program = subprocess.check_output(['readelf', '-l', sys.executable], text=True, env={**os.environ, 'LC_ALL': 'C'})
    if f'ld-musl-{loader}.so.1' in program:
        arch += '-musl'
    else:
        require('ld-linux' in program, 'Expected glibc or musl Python')
    return arch, machine


def select_manager(package, mode):
    """Start the test interpreter with one manager and verify the actual mapping."""
    name = 'libodbc.so.2'
    if mode == 'bundled':
        directory = package.resolve()
    else:
        # Debian multiarch paths, including a private target root under QEMU.
        triple = {'amd64': 'x86_64-linux-gnu', 'arm64': 'aarch64-linux-gnu',
                  'i386': 'i386-linux-gnu', 'armhf': 'arm-linux-gnueabihf',
                  'riscv64': 'riscv64-linux-gnu'}.get(target()[0], '')
        directory = Path('/usr/lib') / triple
        if os.environ.get('QEMU_LD_PREFIX') and os.environ.get('PYTHONHOME'):
            directory = Path(os.environ['PYTHONHOME']) / 'lib' / triple
    expected = (directory / name).resolve(strict=True)
    require(':' not in str(directory) and ';' not in str(directory), 'Invalid loader directory')
    if not os.environ.pop('CIS_MANAGER_RESTART', None):
        env = dict(os.environ, CIS_MANAGER_RESTART='1')
        previous = env.get('LD_LIBRARY_PATH', '')
        env['LD_LIBRARY_PATH'] = str(directory) + (os.pathsep + previous if previous else '')
        result = subprocess.run([sys.executable, '-B', *sys.argv], env=env)
        raise SystemExit(result.returncode)
    C.CDLL(name)
    check_loaded_manager(expected)
    print(f'ODBC manager {mode} {expected} SHA256 {digest(expected)}', flush=True)
    return expected


def check_loaded_manager(expected):
    """Check the actual mapping after the client has loaded its manager."""
    paths = [line.split(None, 5)[-1] for line in Path('/proc/self/maps').read_text().splitlines()]
    managers = {path for path in paths if Path(path).name.startswith('libodbc.so.2')}
    require(managers == {str(expected)}, f'Expected {expected}, loaded {managers}')


def manifest(folder, commit):
    files = list(folder.iterdir())
    require({p.name for p in files} == FILES | {'SHA256SUMS'} and
            all(p.is_file() and not p.is_symlink() for p in files), 'Unexpected package layout')
    expected = sorted(digest(folder / name) + '  ' + name for name in FILES)
    require(sorted((folder / 'SHA256SUMS').read_text().splitlines()) == expected, 'Checksum mismatch')
    lines = (folder / 'build-info.txt').read_text().splitlines()
    require([s for s in lines if s.startswith('manager=')] == ['manager=unixODBC-2.3.12-cis7'],
            'Missing UTF-8 manager')
    for name in ('ansi-message', 'utf8', 'connections', 'runtime', 'identifiers', 'diag-integers'):
        patch_file = ROOT / f'cis-fork/tools/unixodbc/unixODBC-2.3.12-{name}.patch'
        require(digest(patch_file) + '  ' + patch_file.name in lines, f'{name} patch mismatch')
    elf(folder / 'libodbc.so.2', False)
    modes = [line for line in lines if line.startswith('mode=')]
    require(len(modes) == 1 and modes[0] in ('mode=local', 'mode=test', 'mode=release'), 'Build mode')
    require([line for line in lines if line.startswith('target=')] == [f'target=linux-{target()[0]}'],
            'Mismatched Linux architecture')
    for item in (f'package={PACKAGE}', 'sqlite_source=bundled',
                 f'sqlite_version={VERSION}', f'driver_ver={UPSTREAM}', f'sql_driver_ver={ODBC_VERSION}'):
        require(item in lines, f'Missing {item}')
    if commit:
        require('tree=clean' in lines and f'commit={commit}' in lines, 'Wrong source revision or dirty tree')
    print('PASS package and checksums', digest(folder / 'SHA256SUMS'))


def elf(path, driver):
    with path.open('rb') as stream:
        header = stream.read(20)
    arch, machine = target()
    require(header[:6] == b'\x7fELF' + bytes([C.sizeof(C.c_void_p) // 4, 1]) and header[18:] == machine, f'Expected {arch} ELF: {path}')
    if arch.startswith(('armhf', 'riscv64')):
        detail = subprocess.check_output(['readelf', '-h', path], text=True, env={**os.environ, 'LC_ALL': 'C'})
        abi = 'Version5 EABI, hard-float ABI' if arch.startswith('armhf') else 'double-float ABI'
        require(abi in detail, f'Expected {abi} for {path}')
    dynamic = subprocess.check_output(['readelf', '-d', path], text=True, env={**os.environ, 'LC_ALL': 'C'})
    require('(RPATH)' not in dynamic and '(RUNPATH)' not in dynamic, 'Unexpected library search path')
    needed = set(re.findall(r'\(NEEDED\).*\[(.*?)\]', dynamic))
    expected = {'libc.so.6', 'libm.so.6'}
    if arch.endswith('-musl'):
        cpu = MACHINES[header[4], int.from_bytes(machine, 'little')][2]
        expected = {f'libc.musl-{cpu}.so.1'}
    if path.name == 'libodbc.so.2':
        expected.discard('libm.so.6')
        expected.add('libltdl.so.7')
    if driver:
        expected.add('libodbcinst.so.2')
        require(header[16:18] == b'\x03\x00' and f'[{LIBRARY}]' in dynamic, 'Wrong shared object name')
        symbols = subprocess.check_output(['nm', '-D', '--defined-only', path], text=True)
        names = {row.split()[-1] for row in symbols.splitlines()}
        delta = names ^ UNIX_EXPORTS
        require(not delta, f'Unexpected export differences {sorted(delta)}')
        print('PASS ODBC exports', len(names))
    require(needed == expected, f'{path.name} dependencies {needed}')
    print('PASS ELF', path.name, sorted(needed))


def identity(library, revision):
    # The private Probe1 profile created by profiles() points at the read-only fixture.
    for direct in (True, False):
        module = C.CDLL(str(library) if direct else 'libodbc.so.2')
        # This Unicode build exports only W connection and execution functions.
        for mode in (('W',) if direct else ('A', 'W')):
            api = CursorAPI(module, mode, direct)
            if mode == 'A':
                api.encoding = 'utf-8'
            if direct:
                with api.opened('Database=:memory:;') as dbc:
                    for info, encoding, unit in ((api.info, 'utf-16-le', 2), (module.SQLGetInfo, 'ascii', 1)):
                        info.argtypes, info.restype = api.info.argtypes, api.info.restype
                        length = C.c_short(-1)
                        require(info(dbc, 7, None, 0, C.byref(length)) == 0 and
                                length.value == len(ODBC_VERSION) * unit, 'Version length in bytes')
                        buf = C.create_string_buffer(b'!' * (4 * unit + 1))
                        require(info(dbc, 7, buf, 4 * unit, C.byref(length)) == 1 and
                                length.value == len(ODBC_VERSION) * unit and
                                buf.raw[:4 * unit] == (ODBC_VERSION[:3] + '\0').encode(encoding) and
                                buf.raw[4 * unit] == ord('!'), 'Truncated version and terminator')
                    for name in ('cis_driver_version', 'cis_driver_revision'):
                        with api.handle(3, dbc) as stmt:
                            api.query(stmt, f'CREATE VIEW v_{name} AS SELECT {name}()')
                        with api.handle(3, dbc) as stmt:
                            rc = api.exec(stmt, api.inbuf(f'SELECT * FROM v_{name}'), -3)
                            require(rc == -1, f'Stored view used {name}')
            for login, spec, expected in ((True, 'LegacyProbe', UPSTREAM),
                                          (False, 'DSN=LegacyProbe;', UPSTREAM),
                                          (False, 'DSN=LegacyProbe;LegacyDriverVer=0;', ODBC_VERSION)):
                with api.opened(spec, login=login) as dbc:
                    require(info_text(api, dbc, 7) == expected, 'Saved driver version policy')
                    if not login:
                        require(('LegacyDriverVer=' in api.completed) == ('LegacyDriverVer=' in spec),
                                'Completed string pinned an inherited policy')
            for step in (0, 1):
                for value in ('', '1', '0'):
                    option = f'LegacyDriverVer={value};' if value else ''
                    with api.opened(f'DSN=Probe1;StepAPI={step};{option}') as dbc:
                        require(info_text(api, dbc, 7) == (UPSTREAM if value == '1' else ODBC_VERSION),
                                'Unexpected SQL_DRIVER_VER')
                        require(('LegacyDriverVer=' in api.completed) == bool(value) and
                                option in api.completed, 'LegacyDriverVer replay')
                        require(scalar(api, dbc, 'SELECT cis_driver_version()') == PACKAGE,
                                'Loaded the wrong package')
                        require(scalar(api, dbc, 'SELECT cis_driver_revision()') == revision,
                                'Loaded the wrong revision')
    print('PASS package identity, legacy override, A/W and both StepAPI settings')


def example(folder, package):
    # Use the actual template, connecting to the database created by the engine test.
    text = (package / 'odbc.ini.example').read_text()
    text = text.replace('/absolute/path/example.db', str(folder / 'engine.db'))
    (folder / '.odbc.ini').write_text(text.replace('/absolute/path/', str(package) + '/'))
    api = CursorAPI(C.CDLL('libodbc.so.2'), 'W', False)
    with api.opened('DSN=CISExample;') as dbc:
        require(info_text(api, dbc, 25) == 'Y', 'Example should open read-only')
        require(scalar(api, dbc, "SELECT count(*) FROM library WHERE library MATCH 'capacitor'") == '1',
                'Example did not see the CLI database')
        with api.handle(3, dbc) as stmt:
            api.expect_state(stmt, api.exec(stmt, api.inbuf('DELETE FROM parts'), -3), '25006')
    print('PASS read-only example DSN and FTS5')


def regression(folder, library, cli, fixture, allow_ansi_field=False):
    """Run the existing acceptance programs on the very same relocated driver."""
    failed = []

    def run(suite, *options):
        print('Checking', suite, flush=True)
        test = Path(__file__).with_name(f'test_{suite}.py')
        result = subprocess.run([sys.executable, '-B', test, *options])
        if result.returncode:
            failed.append((suite, result.returncode))

    if fixture is None:
        from test_legacy_fts import make_fixture
        fixture = folder / 'legacy.db'
        make_fixture(fixture)
    diagnostic_options = ['--allow-unixodbc-ansi-field'] if allow_ansi_field else []
    run('sqlite_errors', '--library', library, '--unixodbc', *diagnostic_options)
    for suite in ('cursor_limits', 'catalog_state', 'virtual_catalog', 'fts5_search'):
        run(suite, '--library', library)
    for suite in ('engine_statistics', 'engine_options', 'query_metrics', 'legacy_fts',
                  'fts5_lifecycle', 'rtree', 'normalization', 'blob_read', 'blob_write'):
        extra = ['--fixture', fixture] if suite == 'legacy_fts' else []
        run(suite, '--library', library, '--cli', cli, *extra)
    client = folder / 'client'
    client.mkdir()
    run('pyodbc', library, client)
    return failed


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('package', type=Path)
    parser.add_argument('--manager', choices=('bundled', 'system'), default='bundled',
                        help='Select the patched package manager (default) or the system manager')
    parser.add_argument('--commit', help='Require this exact clean source revision')
    parser.add_argument('--regression', action='store_true', help='Also run driver suites and pyodbc')
    parser.add_argument('--allow-unixodbc-ansi-field', action='store_true',
                        help='Use explicit Linux ANSI field compatibility mode in the diagnostic suite')
    parser.add_argument('--fixture', type=Path, help='Existing pinned 3.46.1 legacy.db for --regression')
    args = parser.parse_args()
    if args.allow_unixodbc_ansi_field and not args.regression:
        parser.error('--allow-unixodbc-ansi-field requires --regression')
    if args.fixture and not args.regression:
        parser.error('--fixture requires --regression')
    if args.allow_unixodbc_ansi_field and args.manager != 'system':
        parser.error('--allow-unixodbc-ansi-field requires --manager system')
    manifest(args.package, args.commit)
    select_manager(args.package, args.manager)
    with tempfile.TemporaryDirectory(prefix='cis-package-') as tmp:
        folder = Path(tmp).resolve()
        package = shutil.copytree(args.package, folder / 'moved package')
        # Exercise the same bare invocation used at a shell, without a TTY or user startup file.
        result = subprocess.run(['./sqlite3'], cwd=package, input="SELECT 40+2, length('Привет');\n.quit\n",
                                env={**os.environ, 'HOME': str(folder)}, capture_output=True,
                                encoding='utf-8', timeout=20, check=True)
        require(result.stdout.splitlines() == ['42|6'], 'Unexpected CLI stdin output')
        print('PASS ./sqlite3 startup and UTF-8 stdin')
        if args.manager == 'bundled':
            if args.regression:
                # A working driver can still ship a helper that rejects its own manager.
                prefix = folder / 'private install'
                subprocess.run([sys.executable, '-B', package / 'deploy-linux.py',
                                '--prefix', prefix, 'install', package], check=True)
                require((prefix / 'current/driver.so').resolve(strict=True) == prefix / PACKAGE / LIBRARY,
                        'Private install did not activate the packaged driver')
                print('PASS private install with packaged helper')
            # A separate client must resolve the relocated manager by SONAME.
            probe = "import ctypes, pathlib, sys; ctypes.CDLL('libodbc.so.2'); " \
                    "sys.exit(sys.argv[1] not in pathlib.Path('/proc/self/maps').read_text())"
            subprocess.run([package / 'cis-odbc', sys.executable, '-c', probe,
                            package / 'libodbc.so.2'], check=True)
        library, cli = package / LIBRARY, package / 'sqlite3'
        elf(library, True)
        elf(cli, False)
        elf(package / 'cis-snapshot', False)
        from test_snapshot import verify as verify_snapshot
        verify_snapshot(package / 'cis-snapshot', PACKAGE, full=args.regression)
        with patch.dict(os.environ, dict(HOME=tmp, ODBCSYSINI=tmp, ODBCINI=str(folder / '.odbc.ini'),
                                         ODBCINSTINI='odbcinst.ini')):
            compare_engines(argparse.Namespace(library=library, cli=cli, baseline=False), folder)
            check_connect(library, sys.stdout)
            if args.manager == 'bundled':
                from test_international import ansi_probe
                ansi_probe(folder, library, 'libodbc.so.2')
                print('PASS bundled manager UTF-8 SQL, path lengths and truncation')
                if args.regression:
                    numeric = Path(__file__).with_name('test_numeric_writes.py')
                    subprocess.run([sys.executable, '-B', numeric, '--library', library], check=True)
                    suite = Path(__file__).with_name('test_international.py')
                    subprocess.run([sys.executable, '-B', suite, '--linux', package], check=True)
                    replay = suite.with_name('test_capture_search.py')
                    subprocess.run([sys.executable, '-B', replay, '--linux', package], check=True)
                    clients = suite.with_name('test_international_clients.py')
                    subprocess.run([sys.executable, '-B', clients, '--linux', package, '--client', 'pyodbc'],
                                   check=True)
                # Pooling and profile caches are process-wide. Start before loading any DSNs.
                probe = Path(__file__).with_name('test_unixodbc_connections.py')
                subprocess.run([sys.executable, '-B', probe, '--linux', package], check=True)
            example(folder, package)
            profiles(folder, library, ODBC_VERSION)
            revision, = [line[7:] for line in (package / 'build-info.txt').read_text().splitlines()
                         if line.startswith('commit=')]
            identity(library, revision)
            verify_preview(library)
            verify_multifile(library, full=args.regression)
            if args.regression:
                failed = regression(folder, library, cli, args.fixture, args.allow_unixodbc_ansi_field)
        manifest(package, args.commit)
    print(f'PASS relocated Linux {target()[0]} package')
    if args.regression:
        require(not failed, f'Linux regression failures (suite, exit code): {failed}')
        mode = 'unixODBC ANSI field compatibility' if args.allow_unixodbc_ansi_field else 'strict'
        print(f'PASS Linux {target()[0]} regression and pyodbc ({mode})')


if __name__ == '__main__':
    main()
