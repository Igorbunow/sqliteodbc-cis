"""Create or verify the five release files using the Python standard library."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
import stat
import tarfile
import tempfile
import zipfile

SUMS = 'SHA256SUMS'
INFO = 'build-info.txt'
RUN = 'https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/'
COMMON = {INFO, 'README.md', 'license.terms', 'UNICODE-LICENSE.txt'}
WINDOWS = COMMON | {'README-upstream.txt', 'DBC.md', 'EXPAT-LICENSE.txt', 'setup.log'} | {
    f'{arch}/{name}' for arch in ('x64', 'x86')
    for name in ('sqlite3odbc-cis.dll', 'sqlite3.exe', 'cis-dbc.exe', 'cis-dbc-gui.exe', 'build.log')}
LINUX = COMMON | {'sqlite3', 'deploy-linux.py', 'odbc.ini.example'}
MANAGER = {'cis-odbc', 'libodbc.so.2', 'unixODBC-LICENSE.txt', 'unixODBC-source.tar.gz'}


def linux_files_for(version):
    # Select the exact layout by the requested version, never by missing archive members.
    files = LINUX | {f'sqlite3odbc-cis-{version}.so'}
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


def unpack(assets, folder, win, linux, windows_files, linux_files):
    """Write only expected regular files into a new directory. Never follow archive links."""
    folder.mkdir()
    expected = {f'{win}/{name}' for name in windows_files | {SUMS}}
    with zipfile.ZipFile(assets / (win + '.zip')) as archive:
        require(sorted(archive.namelist()) == sorted(expected), 'Unexpected Windows ZIP contents')
        for entry in archive.infolist():
            require(stat.S_ISREG(entry.external_attr >> 16), 'Expected regular Windows file')
            path = folder / entry.filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.read(entry))
    expected = {f'{linux}/{name}' for name in linux_files | {SUMS}}
    with tarfile.open(assets / (linux + '.tar.gz'), 'r:gz') as archive:
        require(sorted(archive.getnames()) == sorted(expected), 'Unexpected Linux archive contents')
        for entry in archive.getmembers():
            require(entry.isfile(), 'Expected regular Linux file')
            path = folder / entry.name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.extractfile(entry).read())
            if path.name in ('sqlite3', 'cis-odbc'):
                require(entry.mode & 0o111, f'{path.name} lacks execute permission')
                path.chmod(0o755)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('create', 'verify'))
    parser.add_argument('assets', type=Path)
    parser.add_argument('--version', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--mode', choices=('test', 'release'), default='release')
    parser.add_argument('--run', help='GitHub Actions run ID')
    parser.add_argument('--windows', type=Path)
    parser.add_argument('--linux', type=Path)
    parser.add_argument('--extract', type=Path, help='New directory for inspection after verification')
    args = parser.parse_args()
    require(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?', args.version),
            'Invalid version')
    require(re.fullmatch('[0-9a-f]{40}', args.commit), 'Invalid commit')
    win = 'sqliteodbc-cis-windows-' + args.version
    linux = 'sqliteodbc-cis-linux-amd64-' + args.version
    setup = win + '.exe'
    windows_files = WINDOWS | {setup}
    linux_files = linux_files_for(args.version)
    outer = {INFO, setup, win + '.zip', linux + '.tar.gz'}
    assets = args.assets
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        if args.action == 'create':
            require(args.windows and args.linux and args.run and re.fullmatch('[1-9][0-9]*', args.run),
                    'Creation needs both builds and a run ID')
            for source, target, name, names in ((args.windows, 'windows-x86-x64', win, windows_files),
                                                (args.linux, 'linux-amd64', linux, linux_files)):
                check(source, names)
                lines = identity(source, args, 'local', target)
                dest = stage / name
                shutil.copytree(source, dest)
                lines[lines.index('mode=local')] = 'mode=' + args.mode
                (dest / INFO).write_text('\n'.join(lines) + '\n', encoding='utf-8')
                write_sums(dest, names)
            signed, stamp = signature(identity(stage / win, args, args.mode), args.mode)
            sqlite = field(identity(stage / linux, args, args.mode), 'sqlite_version')
            assets.mkdir()
            shutil.copyfile(stage / win / setup, assets / setup)
            with zipfile.ZipFile(assets / (win + '.zip'), 'x', zipfile.ZIP_DEFLATED) as archive:
                for name in sorted(windows_files | {SUMS}):
                    archive.write(stage / win / name, f'{win}/{name}')
            with tarfile.open(assets / (linux + '.tar.gz'), 'x:gz') as archive:
                for name in sorted(linux_files | {SUMS}):
                    archive.add(stage / linux / name, f'{linux}/{name}', recursive=False)
            (assets / INFO).write_text(
                f'package={args.version}\nmode={args.mode}\ncommit={args.commit}\ntree=clean\n'
                f'sqlite_source=bundled\nsqlite_version={sqlite}\nrun={RUN}{args.run}\n'
                f'authenticode={signed}\nauthenticode_timestamp={stamp}\n', encoding='ascii')
            write_sums(assets, outer)
        check(assets, outer)
        lines = identity(assets, args, args.mode)
        run = field(lines, 'run')
        require(re.fullmatch(re.escape(RUN) + '[1-9][0-9]*', run)
                and (not args.run or run == RUN + args.run), 'Wrong build URL')
        root = stage / 'unpacked'
        unpack(assets, root, win, linux, windows_files, linux_files)
        check(root / win, windows_files)
        check(root / linux, linux_files)
        wi = identity(root / win, args, args.mode, 'windows-x86-x64')
        li = identity(root / linux, args, args.mode, 'linux-amd64')
        require((root / win / setup).read_bytes() == (assets / setup).read_bytes(), 'Installer differs')
        require(signature(wi, args.mode) == signature(lines, args.mode), 'Signing status differs')
        require(field(li, 'sqlite_version') == field(lines, 'sqlite_version'), 'SQLite version differs')
        if args.extract:
            shutil.copytree(root, args.extract)
        print('PASS five assets, both archive manifests, identical installer and build identity')


if __name__ == '__main__':
    main()
