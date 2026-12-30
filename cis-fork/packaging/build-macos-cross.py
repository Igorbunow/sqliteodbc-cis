#!/usr/bin/env python3
"""Build or inspect a macOS Universal 2 trial on Debian 13 with LLVM 19."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DRIVER = 'sqlite3odbc-cis.dylib'
UNICODE = HERE.parent / 'unicode'
SOURCE = ROOT / 'sqliteodbc-0.99991'
SQLITE = json.loads((HERE / 'sqlite-source.json').read_text())['version']
ASSETS = runpy.run_path(str(HERE / 'release-assets.py'))
EXPORTS = runpy.run_path(str(HERE.parent / 'tests/test_odbc_inventory.py'))['UNIX_EXPORTS']
CPUS = {'x86_64': ('sonoma', '/usr/local'), 'arm64': ('arm64_sonoma', '/opt/homebrew')}
LIB = '/opt/unixodbc/lib/libodbcinst.2.dylib'
ZIG = 'zig-0.14.1'
BREW = 'unixodbc/2.3.14'
# Zig source distribution and Homebrew Sonoma bottles. Only link inputs are used.
PINS = {
    ZIG + '.tar.xz': '237f8abcc8c3fd68c70c66cdbf63dce4fb5ad4a2e6225ac925e3d5b4c388f203',
    'unixodbc-sonoma.tar.gz': '6fc56b53e2abd5b38ed655c2c32caae95753e6b6f5a9fe0a10c4b760a3974d2e',
    'unixodbc-arm64_sonoma.tar.gz': '39f022a55a502b3b1d46769705cc46c4aa9f9206b902558ed56cd47aab3d54d8',
}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def download(name, expected):
    if name.startswith('zig-'):
        request = urllib.request.Request('https://ziglang.org/download/0.14.1/' + name)
    else:
        scope = 'repository:homebrew/core/unixodbc:pull'
        with urllib.request.urlopen('https://ghcr.io/token?service=ghcr.io&scope=' + scope, timeout=30) as r:
            token = json.load(r)['token']
        url = 'https://ghcr.io/v2/homebrew/core/unixodbc/blobs/sha256:' + expected
        request = urllib.request.Request(url)
        request.add_unredirected_header('Authorization', 'Bearer ' + token)
    with urllib.request.urlopen(request, timeout=90) as r:
        data = r.read()
    require(sha256(data).hexdigest() == expected, f'Download checksum mismatch for {name}')
    return data


def sources(cache, fetch, work):
    for name, expected in PINS.items():
        path = cache / name
        if fetch and not path.exists():
            cache.mkdir(parents=True, exist_ok=True)
            data = download(name, expected)
            with path.open('xb') as f:
                f.write(data)
        require(path.is_file(), f'Missing {path}. Use --fetch to populate the cache.')
        require(digest(path) == expected, f'Bad SHA256 for {path}')
        if name.startswith('zig-'):
            dest = work
            prefixes = (ZIG + '/lib/libc/include/any-macos-any/', ZIG + '/lib/libc/darwin/')
        else:
            dest = work / name[len('unixodbc-'):-len('.tar.gz')]
            prefixes = (BREW + '/include/', BREW + '/lib/libodbcinst.2.dylib')
        with tarfile.open(path) as archive:
            files = (e for e in archive if e.isfile() and e.name.startswith(prefixes))
            archive.extractall(dest, members=files, filter='data')
        print('PASS SHA256', name, flush=True)


def build_slice(cpu, tag, prefix, work):
    print('Building', cpu, flush=True)
    sdk = work / ZIG / 'lib/libc'
    brew = work / tag / BREW
    sqlite = work / 'sqlite3'
    dest = work / cpu
    dest.mkdir()

    def run(*args):
        subprocess.run(args, cwd=dest, check=True)

    # Change only the install name in the throwaway linker input.
    lib = brew / 'lib/libodbcinst.2.dylib'
    lib.chmod(0o644)
    run('llvm-install-name-tool-19', '-id', prefix + LIB, lib)
    flags = ['clang-19', '-target', cpu + '-apple-macos14.0', '-nostdlibinc', '-isystem',
             sdk / 'include/any-macos-any', '-I', brew / 'include', '-I', sqlite, '-std=gnu11', '-O2', '-c']
    version = (SOURCE / 'VERSION').read_text().strip()
    run(*flags, '-include', work / 'cis-version.h', '@' + str(HERE / 'linux-odbc.rsp'), f'-DDRIVER_VER_INFO="{version}"', SOURCE / 'sqlite3odbc.c')
    run(*flags, UNICODE / 'cis_unicode.c', UNICODE / 'cis_cli_init.c')
    features = '@' + str(HERE / 'sqlite-features.rsp')
    run(*flags, features, '-DSQLITE_SHELL_INIT_PROC=cis_cli_init', sqlite / 'shell.c')
    run(*flags, features, sqlite / 'sqlite3.c')
    link = ['ld64.lld-19', '-arch', cpu, '-platform_version', 'macos', '14.0', '14.0',
            '-adhoc_codesign', '-L' + str(sdk / 'darwin')]
    run(*link, '-dylib', '-install_name', '@rpath/' + DRIVER, '-exported_symbols_list',
        work / 'driver.exports', 'sqlite3odbc.o', 'sqlite3.o', 'cis_unicode.o', lib, '-lSystem', '-o', DRIVER)
    run(*link, 'shell.o', 'sqlite3.o', 'cis_cli_init.o', 'cis_unicode.o', '-lSystem', '-o', 'sqlite3')


def build(args, work):
    require(not args.dest.exists(), 'Choose a new output directory')
    require(not output('git', 'status', '--porcelain', '--', 'cis-fork', 'sqliteodbc-0.99991',
                       'third_party/sqlite'), 'Build from a clean source tree')
    sources(args.sources, args.fetch, work)
    for table in ('casefold', 'case-mapping', 'normalization'):
        subprocess.run([sys.executable, '-B', UNICODE / f'generate-{table}.py', '--check'], cwd=ROOT, check=True)
    subprocess.run([sys.executable, '-B', HERE / 'prepare-sqlite.py', 'bundled',
                    '--output', work / 'sqlite3'], cwd=ROOT, check=True)
    (work / 'cis-version.h').write_bytes(subprocess.check_output(
        [sys.executable, '-B', HERE / 'driver-version.py', args.version, args.commit]))
    (work / 'driver.exports').write_text(''.join(f'_{s}\n' for s in sorted(EXPORTS)))
    for cpu, (tag, prefix) in CPUS.items():
        build_slice(cpu, tag, prefix, work)

    name = ASSETS['macos_name'](args.version)
    pkg = work / name
    pkg.mkdir()
    for file in (DRIVER, 'sqlite3'):
        subprocess.run(['llvm-lipo-19', '-create', *(work / cpu / file for cpu in CPUS),
                        '-output', pkg / file], check=True)
        (pkg / file).chmod(0o755)
    shutil.copyfile(HERE / 'MACOS.md', pkg / 'README.md')
    shutil.copyfile(SOURCE / 'license.terms', pkg / 'license.terms')
    shutil.copyfile(UNICODE / 'UNICODE-LICENSE.txt', pkg / 'UNICODE-LICENSE.txt')
    compiler = output('clang-19', '--version').splitlines()[0]
    (pkg / 'build-info.txt').write_text(
        f'package={args.version}\nmode=experimental\ntree=clean\ncommit={args.commit}\n'
        f'target=macos-universal2\nminimum=14.0\nsqlite_source=bundled\nsqlite_version={SQLITE}\n'
        f'compiler={compiler}\nlinker={output("ld64.lld-19", "--version")}\n'
        f'link_inputs={ZIG} {BREW}\nruntime_tests=separate\n'
        + ''.join(f'sha256.{k}={v}\n' for k, v in PINS.items()))
    (pkg / 'SHA256SUMS').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in sorted(pkg.iterdir())))
    archive = work / (name + '.zip')
    with zipfile.ZipFile(archive, 'w') as z:
        for path in sorted(pkg.iterdir()):
            info = zipfile.ZipInfo(f'{name}/{path.name}')
            info.external_attr = (0o100755 if path.name in ASSETS['MAC_PROGRAMS'] else 0o100644) << 16
            z.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    args.dest.mkdir(parents=True)
    shutil.copyfile(archive, args.dest / archive.name)
    (args.dest / 'SHA256SUMS').write_text(f'{digest(archive)}  {archive.name}\n')


def verify(args, work):
    archive = args.dest / (ASSETS['macos_name'](args.version) + '.zip')
    checksum = f'{digest(archive)}  {archive.name}\n'
    require((args.dest / 'SHA256SUMS').read_text() == checksum, 'ZIP digest mismatch')
    pkg = work / 'unpacked'
    ASSETS['verify_macos'](archive, pkg, args, SQLITE)
    for file in (DRIVER, 'sqlite3'):
        binary = pkg / file
        require(sorted(output('llvm-lipo-19', '-archs', binary).split()) == sorted(CPUS), 'Wrong CPUs')
        for cpu, (_, prefix) in CPUS.items():
            # Inspect a distinct thin file even if otool defaults to the first CPU.
            thin = work / f'{cpu}-{file}'
            subprocess.run(['llvm-lipo-19', '-thin', cpu, binary, '-output', thin], check=True)
            commands = output('llvm-otool-19', '-l', thin)
            require(re.findall(r'\bplatform (\w+)', commands) == ['1'] and
                    re.findall(r'\bminos ([.\d]+)', commands) == ['14.0'] and
                    'cmd LC_CODE_SIGNATURE' in commands, f'Unexpected load commands for {thin.name}')
            libs = {line.split()[0] for line in output('llvm-otool-19', '-L', thin).splitlines()[1:]}
            expected = {'/usr/lib/libSystem.B.dylib'}
            if file == DRIVER:
                expected.update(('@rpath/' + DRIVER, prefix + LIB))
                symbols = output('llvm-nm-19', '-gUj', thin).splitlines()
                require(sorted(symbols) == sorted('_' + s for s in EXPORTS), f'Wrong exports on {cpu}')
            require(libs == expected, f'Unexpected dependencies for {thin.name}: {libs}')
            print(f'PASS static {cpu} {file} minimum 14.0', *sorted(libs))
    print(f'PASS {len(EXPORTS)} driver exports per CPU. Native execution is separate.')
    print(checksum, end='')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest', type=Path, help='New package directory, or existing one for --verify')
    parser.add_argument('--sources', type=Path, help='Pinned source and bottle cache outside the checkout')
    parser.add_argument('--fetch', action='store_true', help='Download missing inputs into the cache')
    parser.add_argument('--verify', action='store_true', help='Inspect an existing ZIP offline without building')
    args = parser.parse_args()
    if args.verify and args.fetch or not args.verify and not args.sources:
        parser.error('Use --sources DIR [--fetch] to build, or --verify for offline checks')
    args.commit = output('git', 'rev-parse', '--verify', 'HEAD')
    args.version = os.getenv('CIS_BUILD_VERSION') or (HERE.parent / 'VERSION').read_text().strip()
    require(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?', args.version)
            and ASSETS['macos_name'](args.version), 'Invalid or unsupported package version')
    with tempfile.TemporaryDirectory() as tmp:
        if not args.verify:
            build(args, Path(tmp))
        verify(args, Path(tmp))


if __name__ == '__main__':
    main()
