"""Check private installation, rollback and removal with trusted Linux test packages."""
import argparse
from contextlib import closing
import fcntl
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from test_cursor_values import DRIVER, require
from test_engine_features import digest
from test_linux_package import PACKAGE, check_loaded_manager, manifest, select_manager, target

BIG = 9007199254740993


def client(manager, driver=None, expected=None):
    """Use a fresh manager and actual client for each change of active version."""
    import pyodbc

    check_loaded_manager(manager)
    print('PASS client manager', manager, flush=True)
    pyodbc.pooling = False
    if not driver:
        try:
            with closing(pyodbc.connect('DSN=Search;')):
                raise AssertionError('Unexpected fallback driver')
        except pyodbc.Error as error:
            require(error.args[0] in ('IM002', 'IM003', '01000'), str(error))
        print('PASS no fallback after driver removal or before installation')
        return
    require(DRIVER in pyodbc.drivers(), 'Missing private driver')
    require(digest(driver) == expected, 'Wrong installed driver')
    for dsn in ('Plain', 'Browse', 'Search'):
        preview, readonly = dsn == 'Search', dsn != 'Plain'
        text = f'DSN={dsn};UnicodeSearch={int(not preview)};ReadOnly=0;'
        with closing(pyodbc.connect(text, autocommit=False)) as db, closing(db.cursor()) as cur:
            require(str(driver) in Path('/proc/self/maps').read_text(), 'Unexpected loaded library')
            require(db.getinfo(pyodbc.SQL_DATA_SOURCE_READ_ONLY) == readonly, dsn)
            require([r.column_name for r in cur.columns(table='Parts')] == ['id', 'label'], 'Columns')
            rows = cur.execute('SELECT id FROM Parts WHERE label LIKE ?', 'ёж').fetchall()
            require([r[0] for r in rows] == ([BIG] if preview else []), 'Bound LIKE')
            if readonly:
                try:
                    cur.execute('DELETE FROM Parts')
                    raise AssertionError('Write accepted')
                except pyodbc.Error as error:
                    require(('(23)' if preview else '(8)') in str(error), str(error))
            else:
                cur.execute("UPDATE Parts SET label='changed'")
                require(cur.rowcount == 1, 'Update count')
            db.rollback()
            require(cur.execute('SELECT label FROM Parts').fetchval() == 'ЁЖ', 'Rollback')
    print('PASS pyodbc', pyodbc.version, 'plain, read-only and preview', driver.name)


def preflight(home, package):
    """Check the current helper on a real package, including an absent ELF loader."""
    helper = Path(__file__).resolve().parents[1] / 'packaging' / 'deploy-linux.py'
    check = [sys.executable, '-B', helper, 'check']
    subprocess.run([*check, package], check=True)
    # A separate dynamically linked ELF can represent the actual ODBC process.
    report = subprocess.check_output([*check, package, '--client', package / 'cis-snapshot'], text=True)
    arch, _ = target()
    require(f'Package linux-{arch}, client linux-{arch}' in report, report)
    for options in ([], ['--client', package / 'sqlite3']):
        name = subprocess.check_output([sys.executable, '-B', helper, 'target', *options], text=True)
        require(name.strip() == f'linux-{arch}', name)
    copy = shutil.copytree(package, home / 'no-loader')
    program = copy / 'sqlite3'
    headers = subprocess.check_output(['readelf', '-lW', program], env={**os.environ, 'LC_ALL': 'C'})
    loader = headers.split(b'Requesting program interpreter: ', 1)[1].split(b']', 1)[0]
    missing = b'/missing/' + b'x' * (len(loader) - len(b'/missing/'))
    original = program.read_bytes()
    sums = copy / 'SHA256SUMS'

    def change_loader(value):
        program.write_bytes(original.replace(loader + b'\0', value, 1))
        sums.write_text((package / sums.name).read_text().replace(digest(package / program.name), digest(program)))

    change_loader(missing + b'\0')
    prefix = home / 'preflight-prefix'
    for cmd in ([*check, copy], [sys.executable, '-B', helper, '--prefix', prefix, 'install', copy]):
        result = subprocess.run(cmd, capture_output=True)
        require(result.returncode == 1 and missing in result.stderr and not prefix.exists(),
                f'Expected missing interpreter before deployment, got {result}')
    change_loader(loader + b'x')
    result = subprocess.run([*check, copy], capture_output=True)
    require(result.returncode == 1 and b'Invalid SQLite CLI interpreter' in result.stderr, str(result))
    print('PASS interpreter diagnostics before installation')


def deployment(home, package, previous, old, manager, bundled):
    prefix = home / 'Драйвер 1'
    database = home / 'Библиотека 1.db'
    ini = home / '.odbc.ini'
    with closing(sqlite3.connect(database)) as db, db:
        db.execute('CREATE TABLE Parts(id BIGINT PRIMARY KEY,label TEXT)')
        db.execute('INSERT INTO Parts VALUES(?, ?)', (BIG, 'ЁЖ'))
    ini.write_text(''.join(f'[{name}]\nDriver={DRIVER}\nDatabase={database}\nBigInt=1\n'
                           f'NoCreat=1\n{settings}\n\n' for name, settings in
                           [('Plain', 'StepAPI=0'), ('Browse', 'ReadOnly=1'),
                            ('Search', 'UnicodeSearch=1\nStepAPI=1')]), encoding='utf-8')
    registry = prefix / 'odbcinst.ini'
    original = digest(database), digest(ini)
    env = dict(os.environ, HOME=str(home), ODBCINI=str(ini), ODBCSYSINI=str(prefix),
               ODBCINSTINI='odbcinst.ini')

    def unchanged():
        require((digest(database), digest(ini)) == original, 'Database or DSN changed')

    def deploy(*args, refusal=None, target=prefix):
        cmd = [sys.executable, '-B', package / 'deploy-linux.py', '--prefix', target, *args]
        result = subprocess.run(cmd, capture_output=True, text=True, env=env)
        if refusal:
            require(result.returncode == 1 and refusal in result.stderr,
                    f'Expected {refusal}, got {result}')
            print('PASS refused', refusal)
        else:
            require(result.returncode == 0, f'{args} failed: {result.stderr}')
        unchanged()
        return result.stdout

    def probe(source=None):
        cmd = [sys.executable, '-B', Path(__file__).resolve(), '--client']
        expected_manager = manager
        if source:
            require(digest(registry) == initial_registry, 'Private registry changed')
            driver, = source.glob('*.so')
            active = (prefix / 'current').resolve(strict=True)
            target = (active / 'driver.so').resolve(strict=True)
            require(target == active / driver.name, 'Wrong driver alias')
            cli = active / 'sqlite3'
            require(digest(cli) == digest(source / 'sqlite3'), 'Wrong CLI')
            if (source / 'cis-snapshot').exists():
                require(digest(active / 'cis-snapshot') == digest(source / 'cis-snapshot'), 'Wrong snapshot tool')
                subprocess.run([active / 'cis-snapshot', '--version'], check=True)
            sql = 'SELECT id,hex(label) FROM Parts; PRAGMA integrity_check; PRAGMA foreign_key_check;'
            result = subprocess.check_output([cli, '-batch', '-bail', '-readonly', '-init',
                                              '/dev/null', database, sql], env=env, text=True)
            require(result.splitlines() == [f'{BIG}|D081D096', 'ok'], 'CLI readback')
            # Older packages have no launcher. Keep the selected manager for those probes.
            if bundled and (source / 'libodbc.so.2').is_file():
                expected_manager = active / 'libodbc.so.2'
                require(digest(expected_manager) == digest(source / 'libodbc.so.2'),
                        'Wrong installed manager')
                cmd.insert(0, prefix / 'current' / 'cis-odbc')
            cmd += [expected_manager, target, digest(driver)]
        else:
            cmd.append(expected_manager)
        subprocess.run(cmd, check=True, env=env)
        unchanged()

    probe()
    deploy('install', package, target=home, refusal='Not a managed prefix')
    if previous:
        deploy('install', previous)
        initial_registry = digest(registry)
        probe(previous)

    def rejected():
        if previous:
            require(os.readlink(prefix / 'current') == old and not (prefix / PACKAGE).exists(),
                    'Rejected update changed the active package')
        else:
            require(not prefix.exists(), 'Rejected first install created a prefix')

    # Keep the manifest valid so only the manager declaration causes the refusal.
    invalid = shutil.copytree(package, home / 'invalid-manager')
    info = invalid / 'build-info.txt'
    original_info = info.read_text()
    manager_line, = (line for line in original_info.splitlines() if line.startswith('manager='))
    sums = invalid / 'SHA256SUMS'
    original_sums = sums.read_text()
    for replacement in ('manager=unixODBC-2.3.12-cis999', manager_line + '\n' + manager_line):
        info.write_text(original_info.replace(manager_line, replacement))
        sums.write_text(original_sums.replace(digest(package / info.name), digest(info)))
        deploy('install', invalid, refusal='Unexpected manager')
        rejected()

    # Recompute receipts so architecture errors are independent of checksum errors.
    arch, machine = target()
    other, foreign = ('arm64', b'\xb7\x00') if arch.startswith('amd64') else ('amd64', b'\x3e\x00')
    for name in ('build-info.txt', 'sqlite3', 'cis-snapshot', 'libodbc.so.2', f'sqlite3odbc-cis-{PACKAGE}.so'):
        mixed = shutil.copytree(package, home / ('mixed-' + name))
        file = mixed / name
        original_bytes = file.read_bytes()
        if name == 'build-info.txt':
            file.write_bytes(original_bytes.replace(f'target=linux-{arch}'.encode(), f'target=linux-{other}'.encode()))
            error = f'Expected target=linux-{arch}'
        else:
            require(original_bytes[18:20] == machine, 'Invalid original machine type')
            file.write_bytes(original_bytes[:18] + foreign + original_bytes[20:])
            error = 'Unsupported Linux ELF' if arch.endswith('-musl') or arch in ('i386', 'armhf') else f'Expected a Linux {arch} ELF file'
        sums = mixed / 'SHA256SUMS'
        sums.write_text(sums.read_text().replace(digest(package / name), digest(file)))
        deploy('install', mixed, refusal=error)
        rejected()
        if name == 'build-info.txt':
            continue
        # Refresh checksums for each incompatible class, libc or calling convention.
        mutations = [original_bytes[:4] + bytes([3 - original_bytes[4]]) + original_bytes[5:],
                     original_bytes.replace(b'libc.', b'libX.')]
        if arch.startswith(('armhf', 'riscv64')):
            # Substitute a soft-float EABI or LP64 without changing the CPU or libc.
            offset, mask = (36, 0x600) if arch.startswith('armhf') else (48, 0x4)
            flags = int.from_bytes(original_bytes[offset:offset+4], 'little') ^ mask
            mutations.append(original_bytes[:offset] + flags.to_bytes(4, 'little') + original_bytes[offset+4:])
        for bad in mutations:
            require(bad != original_bytes, 'Fixture mutation did not change the binary')
            file.write_bytes(bad)
            sums.write_text((package / 'SHA256SUMS').read_text().replace(digest(package / name), digest(file)))
            deploy('install', mixed, refusal='Unsupported Linux ELF')
            rejected()
    broken = shutil.copytree(package, home / 'broken')
    (broken / 'sqlite3').write_bytes((broken / 'sqlite3').read_bytes() + b'x')
    deploy('install', broken, refusal='Checksum mismatch')
    rejected()
    probe(previous)
    deploy('install', package)
    if not previous:
        initial_registry = digest(registry)
    deploy('install', package)
    require(f'Active {PACKAGE}\n' in deploy('status'), 'Unexpected active version')
    probe(package)
    # A different build under the same version must not replace the installed one.
    sums = broken / 'SHA256SUMS'
    sums.write_text(sums.read_text().replace(digest(package / 'sqlite3'), digest(broken / 'sqlite3')))
    deploy('install', broken, refusal='Different package already installed')
    deploy('activate', '../outside', refusal='Unknown installed version')
    shortcut = home / 'shortcut'
    shortcut.symlink_to(prefix)
    deploy('remove', target=shortcut, refusal='symbolic link')
    # An altered active CLI must not prevent switching back to a verified release.
    cli = prefix / PACKAGE / 'sqlite3'
    cli.write_bytes(cli.read_bytes() + b'x')
    deploy('status', refusal='Checksum mismatch')
    if previous:
        deploy('activate', old)
        probe(previous)
    deploy('activate', PACKAGE, refusal='Checksum mismatch')
    deploy('remove', refusal='Checksum mismatch')
    require(digest(cli) == digest(broken / 'sqlite3'), 'Modified CLI removed')
    shutil.copyfile(package / 'sqlite3', cli)
    deploy('activate', PACKAGE)
    probe(package)

    # Refusals must preserve the installed files and active link.
    foreign = prefix / old / 'notes.txt'
    foreign.write_text('preserve')
    deploy('remove', refusal='Unexpected files')
    require(foreign.read_text() == 'preserve', 'Unrelated file removed')
    foreign.unlink()
    saved = registry.read_bytes()
    registry.write_bytes(saved + b'; user edit\n')
    deploy('remove', refusal='modified private registry')
    require(registry.read_bytes() == saved + b'; user edit\n', 'Registry overwritten')
    registry.write_bytes(saved)
    alias = prefix / old / 'driver.so'
    original_link = os.readlink(alias)
    alias.unlink()
    alias.symlink_to(database)
    deploy('activate', old, refusal='Changed installation')
    deploy('remove', refusal='Changed installation')
    alias.unlink()
    alias.symlink_to(original_link)
    fd = os.open(prefix, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        deploy('remove', refusal='Deployment already in progress')
    finally:
        os.close(fd)
    probe(package)
    deploy('remove')
    require(not prefix.exists(), 'Installation left behind')
    probe()
    deploy('install', package)
    probe(package)
    deploy('remove')
    require(not prefix.exists(), 'Reinstallation left behind')
    if previous:
        print('PASS clean install, failed update, upgrade, rollback, refusal checks, removal and reinstall')
    else:
        print('PASS first install, refusal checks, removal and reinstall. Upgrade and rollback pending.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--manager', choices=('bundled', 'system'), default='bundled',
                        help='Select the patched package manager (default) or the system manager')
    baseline = parser.add_mutually_exclusive_group(required=True)
    baseline.add_argument('--previous', type=Path, help='Distinct clean package for upgrade and rollback')
    baseline.add_argument('--first', action='store_true', help='New target without an earlier package')
    parser.add_argument('--commit', help='Require this clean source commit for the new package')
    args = parser.parse_args()
    package = args.package.resolve(strict=True)
    previous = args.previous.resolve(strict=True) if args.previous else None
    manifest(package, args.commit)
    manager = select_manager(package, args.manager)
    old = PACKAGE
    if previous:
        lines = (previous / 'build-info.txt').read_text().splitlines()
        old, = [v[8:] for v in lines if v.startswith('package=')]
        require(old != PACKAGE and 'tree=clean' in lines, 'Expected a distinct clean previous package')
    with tempfile.TemporaryDirectory(prefix='cis-deployment-') as tmp:
        preflight(Path(tmp), package)
        deployment(Path(tmp).resolve(), package, previous, old, manager, args.manager == 'bundled')
    manifest(package, args.commit)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--client']:
        if len(sys.argv) == 5:
            client(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
        else:
            require(len(sys.argv) == 3, 'Expected a manager path and optional driver and hash')
            client(Path(sys.argv[2]))
    else:
        main()
