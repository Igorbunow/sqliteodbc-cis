"""List, create or verify release files using the Python standard library."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import stat
import struct
import tarfile
import tempfile
import zipfile

SUMS = 'SHA256SUMS'
INFO = 'build-info.txt'
RUN = 'https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/'
COMMON = {INFO, 'README.md', 'license.terms', 'UNICODE-LICENSE.txt'}
WINDOWS_LEGACY = COMMON | {'README-upstream.txt', 'DBC.md', 'EXPAT-LICENSE.txt', 'setup.log'} | {
    f'{arch}/{name}' for arch in ('x64', 'x86')
    for name in ('sqlite3odbc-cis.dll', 'sqlite3.exe', 'cis-dbc.exe', 'cis-dbc-gui.exe', 'build.log')}
WINDOWS = WINDOWS_LEGACY | {name.replace('x64/', 'arm64/', 1) for name in WINDOWS_LEGACY if name.startswith('x64/')}
TRIAL_DOCS = COMMON | {'DBC.md', 'EXPAT-LICENSE.txt'}
TRIAL_TOOLS = {'sqlite3odbc-cis.dll', 'sqlite3.exe', 'cis-dbc.exe', 'cis-dbc-gui.exe', 'cis-snapshot.exe'}
TRIALS = {
    'xp': ('windows-xp-x86-x64', TRIAL_DOCS | {
        f'{cpu}/{file}' for cpu in ('x86', 'x64') for file in TRIAL_TOOLS | {'check-xp.exe'}}),
    'legacy': ('windows-legacy-x86', TRIAL_DOCS | {'win98/sqlite3odbc-cis.dll', 'win98/cischeck.exe'} |
               {f'win2000/{file}' for file in TRIAL_TOOLS | {'cischeck.exe'}}),
}
MAC_PROGRAMS = {'sqlite3', 'sqlite3odbc-cis.dylib'}
MAC_FILES = COMMON | MAC_PROGRAMS
LINUX = COMMON | {'sqlite3', 'deploy-linux.py', 'odbc.ini.example'}
MANAGER = {'cis-odbc', 'libodbc.so.2', 'unixODBC-LICENSE.txt', 'unixODBC-source.tar.gz'}


ALPHA1 = ('amd64', 'arm64', 'i386', 'amd64-musl', 'arm64-musl', 'i386-musl')
PLATFORMS = ALPHA1 + ('armhf', 'riscv64', 'armhf-musl', 'riscv64-musl')


def has_snapshots(version):
    return tuple(map(int, version.split('-')[0].split('.'))) >= (0, 11, 0) and not re.fullmatch(
        r'0\.11\.0-alpha\.[1-5](?:\.test\..+)?', version)


def windows_layout(version):
    # The first three 0.10 development versions still shipped a two-CPU setup.
    core = tuple(map(int, version.split('-')[0].split('.')))
    if core < (0, 10, 0) or re.fullmatch(r'0\.10\.0-alpha\.[123](?:\.test\..+)?', version):
        return 'windows-x86-x64', WINDOWS_LEGACY
    extra = {f'{arch}/cis-snapshot.exe' for arch in ('arm64', 'x64', 'x86')} if has_snapshots(version) else set()
    return 'windows-x86-x64-arm64', WINDOWS | extra


def linux_targets(version):
    major, minor, _ = map(int, version.split('-')[0].split('.'))
    if (major, minor) == (0, 8):
        return ('amd64',)
    if (major, minor) == (0, 9):
        return ('amd64', 'arm64')
    if version == '0.10.0-alpha.1' or version.startswith('0.10.0-alpha.1.test.'):
        return ALPHA1
    return PLATFORMS


def macos_name(version):
    core = tuple(map(int, version.split('-')[0].split('.')))
    if core < (0, 12, 0) or version.startswith('0.12.0-alpha.'):
        return None
    return 'sqliteodbc-cis-macos-universal2-experimental-' + version


def windows_trials(version):
    """RC3 introduced the unsigned XP and 98/2000 assets alongside the regular setup."""
    if not macos_name(version) or re.fullmatch(r'0\.12\.0-rc\.[12](?:\.test\..+)?', version):
        return {}
    return {key: f'sqliteodbc-cis-windows-{key}-experimental-{version}' for key in TRIALS}


def trial_assets(key, name):
    return {name + '.zip', name + '.exe'} if key == 'xp' else {name + '.zip'}


def asset_names(version):
    """Return the complete public layout independently of the files on disk."""
    win = 'sqliteodbc-cis-windows-' + version
    mac = macos_name(version)
    trials = [file for key, name in windows_trials(version).items() for file in trial_assets(key, name)]
    return sorted(trials + [INFO, SUMS, win + '.exe', win + '.zip'] + ([mac + '.zip'] if mac else []) +
                  [f'sqliteodbc-cis-linux-{target}-{version}.tar.gz' for target in linux_targets(version)])


def linux_files_for(version):
    # Select the exact layout by the requested version, never by missing archive members.
    files = LINUX | {f'sqlite3odbc-cis-{version}.so'}
    if has_snapshots(version):
        files.add('cis-snapshot')
    return files if version == '0.8.0' else files | MANAGER


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sums(folder, names):
    return [f'{sha256((folder / name).read_bytes()).hexdigest()}  {name}' for name in sorted(names)]


def write_sums(folder, names):
    (folder / SUMS).write_text(''.join(line + '\n' for line in sums(folder, names)), encoding='ascii')


def check(folder, names):
    paths = list(folder.rglob('*'))
    require(not any(p.is_symlink() for p in paths), f'Unexpected link in {folder}')
    require({p.relative_to(folder).as_posix() for p in paths if not p.is_dir()} == names | {SUMS}
            and all(p.is_dir() or p.is_file() for p in paths), f'Unexpected files in {folder}')
    require(sorted((folder / SUMS).read_text(encoding='ascii').splitlines()) == sorted(sums(folder, names)),
            f'Checksum mismatch in {folder}')


def field(lines, key):
    values = [line[len(key)+1:] for line in lines if line.startswith(key + '=')]
    require(len(values) == 1, f'Missing or repeated {key}')
    return values[0]


def identity(folder, args, mode, target=None):
    lines = (folder / INFO).read_text(encoding='utf-8').splitlines()
    expected = dict(package=args.version, commit=args.commit, mode=mode, tree='clean', sqlite_source='bundled')
    if target:
        expected['target'] = target
        if target.startswith('linux-') and 'i386' in linux_targets(args.version):
            expected['libc'] = 'musl' if target.endswith('-musl') else 'glibc'
    for key, value in expected.items():
        require(field(lines, key) == value, f'Wrong {key} in {folder}')
    return lines


def signature(lines, mode):
    signed = field(lines, 'authenticode')
    stamp = field(lines, 'authenticode_timestamp')
    require((signed, stamp) in {('test-signed', 'rfc3161-verified'), ('test-signed', 'none'),
                                 ('unsigned', 'not-applicable')}, 'Unknown signing status')
    require(mode != 'release' or signed == 'test-signed', 'Release requires signed Windows programs')
    return signed, stamp


def check_universal(data, kind):
    """Check the lipo FAT32 table and both 64-bit Mach-O headers without executing them."""
    require(len(data) >= 48 and struct.unpack_from('>II', data) == (0xcafebabe, 2),
            'Expected Universal 2 header')
    remaining = {0x01000007, 0x0100000c}  # CPU_TYPE_X86_64 and CPU_TYPE_ARM64
    for pos in (8, 28):
        cpu, _, offset, size, _ = struct.unpack_from('>IIIII', data, pos)
        require(cpu in remaining and offset >= 48 and size >= 32 and offset + size <= len(data),
                'Invalid or repeated Mac slice')
        remaining.remove(cpu)
        magic, arch, _, filetype = struct.unpack_from('<IIII', data, offset)
        require((magic, arch, filetype) == (0xfeedfacf, cpu, kind), 'Unexpected Mach-O header')


def verify_macos(archive_path, dest, args, sqlite):
    """Inspect the exact statically checked ZIP. Never repackage signed Mach-O files."""
    name = macos_name(args.version)
    expected = {f'{name}/{file}' for file in MAC_FILES | {SUMS}}
    with zipfile.ZipFile(archive_path) as archive:
        require(sorted(archive.namelist()) == sorted(expected), 'Unexpected macOS ZIP contents')
        dest.mkdir()
        for entry in archive.infolist():
            mode = entry.external_attr >> 16
            require(stat.S_ISREG(mode), 'Expected regular macOS file')
            file = dest / Path(entry.filename).name
            data = archive.read(entry)
            file.write_bytes(data)
            if file.name in MAC_PROGRAMS:
                require(mode & 0o111, 'macOS program lacks execute permission')
                check_universal(data, 2 if file.name == 'sqlite3' else 6)
                file.chmod(0o755)
    check(dest, MAC_FILES)
    info = identity(dest, args, 'experimental', 'macos-universal2')
    require(field(info, 'sqlite_version') == sqlite, 'macOS SQLite version differs')
    require(field(info, 'minimum') == '14.0', 'Unexpected macOS deployment target')


def unpack_windows(assets, folder, win, windows_files):
    """Write only expected regular files into a new directory. Never follow archive links."""
    expected = {f'{win}/{name}' for name in windows_files | {SUMS}}
    with zipfile.ZipFile(assets / (win + '.zip')) as archive:
        require(sorted(archive.namelist()) == sorted(expected), 'Unexpected Windows ZIP contents')
        for entry in archive.infolist():
            require(stat.S_ISREG(entry.external_attr >> 16), 'Expected regular Windows file')
            path = folder / entry.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.read(entry))
    check(folder / win, windows_files)


def unpack(assets, folder, win, linux_packages, windows_files, linux_files):
    folder.mkdir()
    unpack_windows(assets, folder, win, windows_files)
    for linux in linux_packages:
        expected = {f'{linux}/{name}' for name in linux_files | {SUMS}}
        with tarfile.open(assets / (linux + '.tar.gz'), 'r:gz') as archive:
            require(sorted(archive.getnames()) == sorted(expected), 'Unexpected Linux archive contents')
            for entry in archive.getmembers():
                require(entry.isfile(), 'Expected regular Linux file')
                path = folder / entry.name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.extractfile(entry).read())
                if path.name in ('sqlite3', 'cis-odbc', 'cis-snapshot'):
                    require(entry.mode & 0o111, f'{path.name} lacks execute permission')
                    path.chmod(0o755)


def copy_trials(args, trials):
    for key, name in trials.items():
        source = getattr(args, key)
        receipt = getattr(args, key + '_sha256')
        require(source and source.is_dir() and not source.is_symlink(), f'Missing {key} package')
        files = trial_assets(key, name)
        check(source, files)
        require(sha256((source / SUMS).read_bytes()).hexdigest() == receipt, f'{key} receipt differs')
        for file in files:
            shutil.copyfile(source / file, args.assets / file)


def verify_trials(args, root, trials, lines):
    for key, name in trials.items():
        target, files = TRIALS[key]
        unpack_windows(args.assets, root, name, files)
        info = identity(root / name, args, 'experimental', target)
        require(field(info, 'sqlite_profile') == 'windows-xp' and field(info, 'sqlite_version') == '3.53.4',
                f'Wrong {key} SQLite profile')
        require(field(info, 'authenticode') == 'unsigned', f'Wrong {key} signing status')
        # Keep the independent builder receipt in the attested build record.
        manifest = ''.join(line + '\n' for line in sums(args.assets, trial_assets(key, name)))
        require(sha256(manifest.encode('ascii')).hexdigest() == field(lines, key + '_sha256'),
                f'{key} build manifest differs')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('list', 'create', 'verify'))
    parser.add_argument('assets', type=Path, nargs='?')
    parser.add_argument('--architectures', action='store_true', help='List Linux build jobs as JSON')
    parser.add_argument('--version', required=True)
    parser.add_argument('--commit')
    parser.add_argument('--mode', choices=('test', 'release'), default='release')
    parser.add_argument('--run', help='GitHub Actions run ID')
    parser.add_argument('--windows', type=Path)
    for key in TRIALS:
        parser.add_argument('--' + key, type=Path, help='Directory with the experimental files and SHA256SUMS')
        parser.add_argument('--' + key + '-sha256', help='SHA-256 of the experimental SHA256SUMS file')
    parser.add_argument('--macos', type=Path, help='Universal 2 ZIP checked by the Linux builder')
    parser.add_argument('--macos-sha256', help='ZIP receipt from the Linux builder')
    parser.add_argument('--linux-root', type=Path, help='Parent of one build directory per Linux target')
    parser.add_argument('--linux', type=Path)
    for platform in PLATFORMS[1:]:
        parser.add_argument('--' + platform, type=Path)
    parser.add_argument('--extract', type=Path, help='New directory for inspection after verification')
    args = parser.parse_args()
    require(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?', args.version),
            'Invalid version')
    targets = linux_targets(args.version)
    if args.action == 'list':
        if args.architectures:
            print(json.dumps([t for t in targets if not t.endswith('-musl')]))
        else:
            print(*asset_names(args.version), sep='\n')
        return
    require(not args.architectures and args.assets, 'Creation and verification need an asset directory')
    require(args.commit and re.fullmatch('[0-9a-f]{40}', args.commit), 'Invalid commit')
    win = 'sqliteodbc-cis-windows-' + args.version
    linux_packages = {}
    if args.linux_root:
        require(args.action == 'create' and {p.name for p in args.linux_root.iterdir()} == set(targets),
                'Expected exactly the selected Linux targets')
    for platform in PLATFORMS:
        source = args.linux if platform == 'amd64' else getattr(args, platform.replace('-', '_'))
        if args.linux_root:
            require(not source, 'Select either --linux-root or individual build paths')
        if platform in targets:
            if args.linux_root:
                source = args.linux_root / platform
                require(source.is_dir() and not source.is_symlink(), 'Expected a Linux package directory')
            target = 'linux-' + platform
            linux_packages[f'sqliteodbc-cis-{target}-{args.version}'] = target, source
        else:
            require(not source, f'Unexpected {platform} package for {args.version}')
    setup = win + '.exe'
    windows_target, payload = windows_layout(args.version)
    windows_files = payload | {setup}
    linux_files = linux_files_for(args.version)
    outer = set(asset_names(args.version)) - {SUMS}
    assets = args.assets
    trials = windows_trials(args.version)
    for key in TRIALS:
        if args.action != 'create' or key not in trials:
            require(getattr(args, key) is None and getattr(args, key + '_sha256') is None,
                    f'Unexpected {key} input')
    mac = macos_name(args.version)
    if mac and args.action == 'create':
        require(args.macos and args.macos.name == mac + '.zip' and
                args.macos.is_file() and not args.macos.is_symlink(), 'Expected checked macOS ZIP')
        require(args.macos_sha256 and re.fullmatch('[0-9a-f]{64}', args.macos_sha256),
                'Expected macOS build receipt')
    else:
        require(args.macos is None and args.macos_sha256 is None, 'Unexpected macOS input')
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        if args.action == 'create':
            require(args.windows and args.run and re.fullmatch('[1-9][0-9]*', args.run),
                    'Creation needs all builds and a run ID')
            sources = [(args.windows, windows_target, win, windows_files)]
            for name, (target, source) in linux_packages.items():
                require(source, f'Missing {target} package')
                sources.append((source, target, name, linux_files))
            for source, target, name, names in sources:
                check(source, names)
                lines = identity(source, args, 'local', target)
                dest = stage / name
                shutil.copytree(source, dest)
                lines[lines.index('mode=local')] = 'mode=' + args.mode
                (dest / INFO).write_text('\n'.join(lines) + '\n', encoding='utf-8')
                write_sums(dest, names)
            signed, stamp = signature(identity(stage / win, args, args.mode), args.mode)
            sqlite = field(identity(stage / next(iter(linux_packages)), args, args.mode), 'sqlite_version')
            assets.mkdir()
            copy_trials(args, trials)
            receipts = ''.join(f"{key}_sha256={getattr(args, key + '_sha256')}\n" for key in trials)
            if mac:
                data = args.macos.read_bytes()
                require(sha256(data).hexdigest() == args.macos_sha256, 'macOS receipt differs')
                (assets / (mac + '.zip')).write_bytes(data)
            shutil.copyfile(stage / win / setup, assets / setup)
            with zipfile.ZipFile(assets / (win + '.zip'), 'x', zipfile.ZIP_DEFLATED) as archive:
                for name in sorted(windows_files | {SUMS}):
                    archive.write(stage / win / name, f'{win}/{name}')
            for linux in linux_packages:
                with tarfile.open(assets / (linux + '.tar.gz'), 'x:gz') as archive:
                    for name in sorted(linux_files | {SUMS}):
                        archive.add(stage / linux / name, f'{linux}/{name}', recursive=False)
            (assets / INFO).write_text(
                f'package={args.version}\nmode={args.mode}\ncommit={args.commit}\ntree=clean\n'
                f'sqlite_source=bundled\nsqlite_version={sqlite}\nrun={RUN}{args.run}\n'
                f'authenticode={signed}\nauthenticode_timestamp={stamp}\n{receipts}', encoding='ascii')
            write_sums(assets, outer)
        check(assets, outer)
        lines = identity(assets, args, args.mode)
        run = field(lines, 'run')
        require(re.fullmatch(re.escape(RUN) + '[1-9][0-9]*', run)
                and (not args.run or run == RUN + args.run), 'Wrong build URL')
        root = stage / 'unpacked'
        unpack(assets, root, win, linux_packages, windows_files, linux_files)
        if mac:
            verify_macos(assets / (mac + '.zip'), root / mac, args, field(lines, 'sqlite_version'))
        verify_trials(args, root, trials, lines)
        wi = identity(root / win, args, args.mode, windows_target)
        require((root / win / setup).read_bytes() == (assets / setup).read_bytes(), 'Installer differs')
        require(signature(wi, args.mode) == signature(lines, args.mode), 'Signing status differs')
        for linux, (target, _) in linux_packages.items():
            check(root / linux, linux_files)
            li = identity(root / linux, args, args.mode, target)
            require(field(li, 'sqlite_version') == field(lines, 'sqlite_version'), 'SQLite version differs')
        if args.extract:
            shutil.copytree(root, args.extract)
        print(f'PASS {len(outer)+1} assets, all archive manifests, identical installer and build identity')


if __name__ == '__main__':
    main()
