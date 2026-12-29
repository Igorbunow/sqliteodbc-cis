#!/usr/bin/env python3
"""Stage trusted Linux CIS packages in a dedicated private directory."""
import argparse
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import sys
import tempfile

VERSION = re.compile(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9a-zA-Z]+(?:[.-][0-9a-zA-Z]+)*)?')
COMMON = {'sqlite3', 'license.terms', 'UNICODE-LICENSE.txt', 'README.md',
          'odbc.ini.example', 'build-info.txt'}
# Little-endian ELF class and machine, followed by the Alpine libc name.
TARGETS = {(1, 3): ('i386', 'x86'), (2, 62): ('amd64', 'x86_64'),
           (2, 183): ('arm64', 'aarch64'), (1, 40): ('armhf', 'armv7'),
           (2, 243): ('riscv64', 'riscv64')}
REGISTRY = 'odbcinst.ini'
ACTIVE = 'current'
ALIAS = 'driver.so'
RECEIPT = '.manifest-sha256'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    check(stat.S_ISREG(path.lstat().st_mode), f'Expected a regular file at {path}')
    return path.read_bytes()


def library(version):
    return f'sqlite3odbc-cis-{version}.so'


def elf_target(data, name):
    """Identify a dynamic ELF by class, machine and DT_NEEDED without executing it."""
    error = f'Unsupported Linux ELF file for {name}'
    check(len(data) >= 64 and data[:4] == b'\x7fELF' and data[5] == 1, error)
    key = data[4], int.from_bytes(data[18:20], 'little')
    check(key in TARGETS, error)
    arch, cpu = TARGETS[key]
    # e_machine alone also admits incompatible floating-point calling conventions.
    if arch == 'armhf':
        flags = struct.unpack_from('<I', data, 36)[0]
        check(flags & 0xff000600 == 0x05000400, error)  # EABI5, hard float
    elif arch == 'riscv64':
        flags = struct.unpack_from('<I', data, 48)[0]
        check(flags & 0x0e == 0x04, error)  # LP64D, no reduced register ABI
    # Both ELF classes have the same section order but different word sizes.
    word = 'I' if data[4] == 1 else 'Q'
    offset = struct.unpack_from('<' + word, data, 32 if word == 'I' else 40)[0]
    size, count = struct.unpack_from('<HH', data, 46 if word == 'I' else 58)
    section = struct.Struct('<II' + word * 4 + 'II' + word * 2)
    check(size == section.size and offset + count * size <= len(data), error)
    sections = list(section.iter_unpack(data[offset:offset + count * size]))
    dynamic = [row for row in sections if row[1] == 6]  # SHT_DYNAMIC
    check(len(dynamic) == 1, error)
    start, length, link = dynamic[0][4:7]
    check(link < count and sections[link][1] == 3, error)  # SHT_STRTAB
    base, limit = sections[link][4:6]
    entry = struct.Struct('<' + word * 2)
    check(start + length <= len(data) and length % entry.size == 0 and base + limit <= len(data), error)
    libraries = []
    for tag, value in entry.iter_unpack(data[start:start + length]):
        if tag == 0:
            break
        if tag == 1:
            end = data.find(b'\0', base + value, base + limit)
            check(end != -1, error)
            libraries.append(data[base + value:end])
    libc = [lib for lib in libraries if lib.startswith(b'libc.')]
    if libc == [b'libc.so.6']:
        return arch
    check(libc == [f'libc.musl-{cpu}.so.1'.encode()], error)
    return arch + '-musl'


def verify(folder, installed=False):
    """Validate a fixed file list. Never use paths supplied by the checksum file."""
    check(stat.S_ISDIR(folder.lstat().st_mode), f'Expected a directory at {folder}')
    lines = regular(folder / 'build-info.txt').decode('utf-8').splitlines()
    versions = [line[8:] for line in lines if line.startswith('package=')]
    check(len(versions) == 1 and VERSION.fullmatch(versions[0]), 'Invalid CIS package version')
    version = versions[0]
    # A 32-bit interpreter on an amd64 kernel still needs i386 libraries.
    arch = elf_target(Path(sys.executable).read_bytes(), 'Python')
    libc = 'musl' if arch.endswith('-musl') else 'glibc'
    declared = [line for line in lines if line.startswith('libc=')]
    check(declared == [f'libc={libc}'] or (not declared and arch in ('amd64', 'arm64')),
          f'Expected libc={libc}')
    for field in (f'target=linux-{arch}', 'sqlite_source=bundled', 'driver_ver=0.99991'):
        key = field.split('=')[0] + '='
        check([line for line in lines if line.startswith(key)] == [field], f'Expected {field}')
    files = COMMON | {library(version)}
    if tuple(map(int, version.split('-')[0].split('.'))) >= (0, 11, 0) and not re.fullmatch(
            r'0\.11\.0-alpha\.[1-5](?:\.test\..+)?', version):
        files.add('cis-snapshot')
        check(os.access(folder / 'cis-snapshot', os.X_OK), 'Missing executable snapshot tool')
    managers = [line for line in lines if line.startswith('manager=')]
    if managers:
        check(managers in ([f'manager=unixODBC-2.3.12-cis{revision}'] for revision in (1, 2, 3, 4, 5)),
              'Unexpected manager')
        files.update({'cis-odbc', 'libodbc.so.2', 'unixODBC-LICENSE.txt', 'unixODBC-source.tar.gz'})
        check(os.access(folder / 'cis-odbc', os.X_OK), 'Missing executable launcher')
    # The first two Linux packages predate this helper.
    if version not in ('0.8.0-alpha.1', '0.8.0-alpha.2'):
        files.add('deploy-linux.py')
    names = files | {'SHA256SUMS'}
    if installed:
        names.update((ALIAS, RECEIPT))
    check({p.name for p in folder.iterdir()} == names, f'Unexpected files in {folder}')
    sums = regular(folder / 'SHA256SUMS')
    expected = []
    for name in files:
        data = regular(folder / name)
        if name in ('sqlite3', 'cis-snapshot', library(version), 'libodbc.so.2'):
            check(elf_target(data, name) == arch,
                  f'Expected a Linux {arch} ELF file for {name}')
        expected.append(f'{sha256(data).hexdigest()}  {name}')
    check(os.access(folder / 'sqlite3', os.X_OK), 'The packaged CLI is not executable')
    check(sorted(sums.decode('ascii').splitlines()) == sorted(expected), f'Checksum mismatch in {folder}')
    receipt = sha256(sums).hexdigest().encode('ascii') + b'\n'
    if installed:
        check(folder.name == version and os.readlink(folder / ALIAS) == library(version)
              and regular(folder / RECEIPT) == receipt, f'Changed installation in {folder}')
    return version, receipt, names


def registry(prefix):
    return (f'; Private SQLite ODBC CIS deployment v1\n[SQLite3 ODBC Driver (CIS fork)]\n'
            f'Driver={prefix / ACTIVE / ALIAS}\n').encode('utf-8')


def select(prefix, version):
    """Switch new clients and the CLI together, leaving the old version available."""
    check(VERSION.fullmatch(version), 'Invalid version')
    verify(prefix / version, installed=True)
    if version == '0.8.0-alpha.1':
        print('Warning: alpha.1 ignores UnicodeSearch. Set ReadOnly=1 explicitly before connecting.')
    with tempfile.TemporaryDirectory(dir=prefix) as tmp:
        link = Path(tmp) / ACTIVE
        link.symlink_to(version)
        link.replace(prefix / ACTIVE)
    print('Active', version, prefix / ACTIVE / ALIAS)


def install(prefix, source, package):
    version, receipt, names = package
    destination = prefix / version
    if os.path.lexists(destination):
        check(verify(destination, installed=True)[1] == receipt,
              'Different package already installed under this version')
    else:
        with tempfile.TemporaryDirectory(dir=prefix) as tmp:
            stage = Path(tmp) / version
            stage.mkdir()
            for name in names:
                shutil.copy(source / name, stage / name, follow_symlinks=False)
            (stage / ALIAS).symlink_to(library(version))
            (stage / RECEIPT).write_bytes(receipt)
            verify(stage, installed=True)
            stage.rename(destination)
    select(prefix, version)


def deploy(prefix, command, source=None, version=None):
    check(prefix.name not in ('', '.', '..'), 'Supply a dedicated private prefix')
    prefix = prefix.parent.resolve(strict=True) / prefix.name
    check(not any(c in str(prefix) for c in '\r\n;{}[]#'), 'Unsupported INI path')
    package = verify(source) if command == 'install' else None
    created = command == 'install' and not os.path.lexists(prefix)
    if created:
        prefix.mkdir(mode=0o700)
    check(not prefix.is_symlink(), 'Refusing a symbolic link as the private prefix')
    fd = os.open(prefix, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError('Deployment already in progress') from error
        info = os.fstat(fd)
        check(info.st_uid == os.getuid() and not info.st_mode & 0o077
              and os.path.samestat(info, prefix.lstat()), 'Expected a private directory owned by this user')
        config = prefix / REGISTRY
        if created:
            with config.open('xb') as stream:
                stream.write(registry(prefix))
        check(os.path.lexists(config) and regular(config) == registry(prefix),
              'Not a managed prefix or modified private registry')
        active = prefix / ACTIVE
        versions = {p.name for p in prefix.iterdir()} - {ACTIVE, REGISTRY}
        check(all(VERSION.fullmatch(v) for v in versions), 'Unexpected files in private prefix')
        current = os.readlink(active) if os.path.lexists(active) else None
        check(current is None or current in versions, 'Unexpected active link')
        if command == 'install':
            # A private registry and its rollback slots belong to one architecture.
            for previous in versions:
                verify(prefix / previous, installed=True)
            install(prefix, source, package)
        elif command == 'activate':
            check(version in versions, 'Unknown installed version')
            select(prefix, version)
        else:
            # Check every release before removing even one link. Never recursively
            # delete a supplied path, or follow a link to another directory.
            inventory = {v: verify(prefix / v, installed=True)[2] for v in sorted(versions)}
            if command == 'status':
                print('Installed', *inventory)
                print('Active', current or 'none')
                return
            check(command == 'remove', 'Unknown operation')
            if current:
                active.unlink()
            for release, names in inventory.items():
                for name in names:
                    (prefix / release / name).unlink()
                (prefix / release).rmdir()
            config.unlink()
            prefix.rmdir()
            print('Removed private installation', prefix)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path, required=True, help='Dedicated private directory')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('install', help='Copy and activate a trusted package').add_argument('source', type=Path)
    commands.add_parser('activate', help='Switch to an installed version').add_argument('version')
    commands.add_parser('status', help='Check files and list installed versions')
    commands.add_parser('remove', help='Remove all verified versions from this private prefix')
    try:
        deploy(**vars(parser.parse_args()))
    except (OSError, ValueError) as error:
        parser.exit(1, f'Cannot deploy SQLite ODBC CIS: {error}\n')


if __name__ == '__main__':
    main()
