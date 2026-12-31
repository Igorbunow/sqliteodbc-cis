"""Verify a self-contained Windows test pair before importing any station code."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import stat
import struct
import sys
import traceback

HERE = Path(__file__).resolve().parent
PLAN = 'transition.json'
RECEIPT = 'release.publ'
SUMS = 'TEST-SHA256SUMS'
FIXTURES = 'FIXTURE-SHA256SUMS'
MACHINES = {'x86': 0x14C, 'x64': 0x8664, 'arm64': 0xAA64}
PROGRAMS = ('sqlite3odbc-cis.dll', 'sqlite3.exe', 'cis-dbc.exe', 'cis-dbc-gui.exe', 'cis-snapshot.exe')
DOCUMENTS = {
    'license.terms',
    'UNICODE-LICENSE.txt',
    'README.md',
    'README-upstream.txt',
    'DBC.md',
    'EXPAT-LICENSE.txt',
}
# Fixed qualification profile. A different selection requires its own tests.
PROFILE = {'architectures': ['x64', 'x86'], 'tools': 7, 'components': 31}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ordinary(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(
        kind(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
        f'Unexpected file type or redirected path: {path}',
    )


def read(path):
    ordinary(path)
    return path.read_bytes()


def digest(path):
    return hashlib.sha256(read(path)).hexdigest()


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)


def index(folder, name, pin):
    """Check a pinned list of regular files below a trusted directory on both host OSes."""
    ordinary(folder, True)
    data = read(folder / name)
    require(hashlib.sha256(data).hexdigest() == pin, f'Wrong digest for {folder / name}')
    entries = {}
    seen = set()
    for line in data.decode('ascii').splitlines():
        expected, _, relative = line.partition('  ')
        parts = relative.split('/')
        require(
            valid_hash(expected)
            and relative.lower() not in seen
            and all(re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_+.-]*', p) and not p.endswith('.') for p in parts),
            f'Invalid or duplicate entry in {name}: {relative!r}',
        )
        seen.add(relative.lower())
        path = folder
        for part in parts[:-1]:
            path /= part
            ordinary(path, True)
        require(digest(folder / relative) == expected, f'Changed {folder / relative}')
        entries[relative] = expected
    require(entries, f'Empty index {folder / name}')
    return entries


def check_pe(path, arch):
    data = read(path)
    require(len(data) >= 64 and data[:2] == b'MZ', f'Expected a Windows binary: {path}')
    (offset,) = struct.unpack_from('<I', data, 60)
    require(
        data[offset : offset + 6] == b'PE\0\0' + struct.pack('<H', MACHINES[arch]),
        f'Expected {arch} binary: {path}',
    )


def release_receipt(path, pin):
    """Read a separately pinned publ.sh snapshot, including hashes of both Windows assets."""
    data = read(path)
    require(valid_hash(pin) and hashlib.sha256(data).hexdigest() == pin, 'Wrong release receipt digest')
    repo, tag_name, commit, snapshot, *rows = data.decode('ascii').splitlines()
    require(
        repo == 'Igorbunow/sqliteodbc-cis'
        and re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9]+(?:[.-][a-zA-Z0-9]+)*)?', tag_name)
        and re.fullmatch('[0-9a-f]{40}', commit),
        'Invalid release identity',
    )
    require(
        re.fullmatch(r'(draft|pre-release|stable)\t[1-9][0-9]*\t[1-9][0-9]*(?:,[1-9][0-9]*)*', snapshot),
        'Invalid release snapshot',
    )
    ids = [int(i) for i in snapshot.split('\t')[2].split(',')]
    require(ids == sorted(set(ids)) and len(ids) == len(rows), 'Invalid release asset IDs')
    assets = {}
    for row in rows:
        checksum, _, name = row.partition('  ')
        require(
            valid_hash(checksum) and re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_+.-]*', name)
            and name not in assets,
            'Invalid release asset row',
        )
        assets[name] = checksum
    version = tag_name[1:]
    stem = f'sqliteodbc-cis-windows-{version}'
    require(
        list(assets) == sorted(assets)
        and {'SHA256SUMS', 'build-info.txt', stem + '.zip', stem + '.exe'} <= assets.keys(),
        'Unsorted or incomplete release receipt',
    )
    return version, commit, assets


def package(folder, pin, receipt=None):
    """Return the deterministic package record and expected installed file hashes."""
    items = index(folder, 'SHA256SUMS', pin)
    require('build-info.txt' in items, 'Missing build record')
    meta = {}
    for line in read(folder / 'build-info.txt').decode('utf-8').splitlines():
        key, _, value = line.partition('=')
        if key in ('package', 'commit', 'target', 'mode', 'tree', 'sqlite_source',
                   'authenticode', 'authenticode_timestamp'):
            require(key not in meta, f'Duplicate build field {key}')
            meta[key] = value
    version = meta.get('package', '')
    require(
        re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9]+(?:[.-][a-zA-Z0-9]+)*)?', version)
        and re.fullmatch('[0-9a-f]{40}', meta.get('commit', '')),
        'Invalid package version or commit',
    )
    release = receipt is not None
    for key, wanted in dict(
        mode='release' if release else 'local',
        tree='clean',
        target='windows-x86-x64-arm64',
        sqlite_source='bundled',
        authenticode='test-signed' if release else 'unsigned',
    ).items():
        require(meta.get(key) == wanted, f'Expected {key}={wanted} for {version}')
    setup = f'sqliteodbc-cis-windows-{version}.exe'
    require(setup in items and DOCUMENTS <= items.keys(), f'Incomplete combined package {version}')
    if release:
        require(meta.get('authenticode_timestamp') == 'rfc3161-verified', 'Expected verified timestamp')
        published, revision, assets = release_receipt(folder / RECEIPT, receipt)
        require((version, meta['commit']) == (published, revision), 'Wrong release for this package')
        require(assets[setup] == items[setup], 'Release installer differs from receipt')
    check_pe(folder / setup, 'x86')  # NSIS bootstrap
    installed = {name: items[name] for name in DOCUMENTS}
    for arch in MACHINES:
        for program in PROGRAMS:
            name = f'{arch}/{program}'
            require(name in items, f'Missing payload {name}')
            check_pe(folder / name, arch)
            if arch in PROFILE['architectures']:
                installed[name] = items[name]
    record = dict(
        version=version,
        commit=meta['commit'],
        manifest=pin,
        installer=setup,
        installer_sha256=items[setup],
        installed=installed,
    )
    if release:
        record['receipt'] = receipt
    return record


def observed(folder, pin, installed, receipt=None):
    """Take the uninstaller digest only from a matching trial installation."""
    record = package(folder, pin, receipt)
    ordinary(installed, True)
    for arch in PROFILE['architectures']:
        ordinary(installed / arch, True)
    names = {p.relative_to(installed).as_posix() for p in installed.rglob('*')}
    expected = set(record['installed']) | {'uninstall.exe', *PROFILE['architectures']}
    require(
        names == expected,
        f'Installation mismatch. Missing: {sorted(expected - names)}. '
        f'Additional: {sorted(names - expected)}',
    )
    for name, wanted in record['installed'].items():
        require(digest(installed / name) == wanted, f'Installed file mismatch {name}')
    check_pe(installed / 'uninstall.exe', 'x86')
    record['uninstaller'] = digest(installed / 'uninstall.exe')
    return record


def tag(record):
    revision = record['commit']
    require(isinstance(revision, str) and re.fullmatch('[0-9a-f]{40}', revision), 'Invalid commit')
    return 'cis-' + revision[:7]


def encode(plan):
    return (json.dumps(plan, sort_keys=True, indent=2) + '\n').encode('ascii')


def check_modules(folder, entries):
    expected = {name for name in entries if name.endswith('.py')}
    actual = set()
    for p in folder.iterdir():
        if p.suffix.lower() in ('.py', '.pyc', '.pyd', '.pyw', '.zip') or (p / '__init__.py').is_file():
            actual.add(p.name)
    require(not (folder / '__pycache__').exists(), f'Unexpected bytecode cache in {folder}')
    require(expected == actual, f'Unexpected or missing modules in {folder}')


def verify(here, pin):
    """Verify the externally pinned plan, then all its inputs. No registry or UAC."""
    ordinary(here, True)
    data = read(here / PLAN)
    require(valid_hash(pin) and hashlib.sha256(data).hexdigest() == pin, 'Wrong transition digest')
    plan = json.loads(data)
    fields = {'schema', 'profile', 'previous', 'candidate', 'tests', 'ui', 'fixtures'}
    if plan.get('schema') == 2:
        fields.add('test_commit')
        revision = plan.get('test_commit')
        require(isinstance(revision, str) and re.fullmatch('[0-9a-f]{40}', revision)
                and revision != plan['candidate']['commit'], 'Invalid resume test revision')
    require(
        data == encode(plan)
        and set(plan) == fields
        and plan['schema'] in (1, 2)
        and plan['profile'] == PROFILE,
        'Unsupported plan or component selection',
    )
    base = here.parents[1]
    old, new = plan['previous'], plan['candidate']
    require(
        here.name == tag(new) and tag(old) != tag(new) and old['version'] != new['version'],
        'Expected distinct previous and candidate packages in the matching kit',
    )
    for parent in ('packs', 'tests', 'acceptance'):
        ordinary(base / parent, True)
    for item in (old, new):
        actual = package(base / 'packs' / tag(item), item['manifest'], item.get('receipt'))
        require(
            valid_hash(item['uninstaller']) and item == dict(actual, uninstaller=item['uninstaller']),
            f'Package record mismatch for {item["version"]}',
        )
    files = index(here, SUMS, plan['tests'])
    require(
        {'windows_pair.py', 'transition_windows.py', 'windows_station.py', FIXTURES} <= files.keys(),
        'Incomplete station kit',
    )
    check_modules(here, files)
    require(files[FIXTURES] == plan['fixtures'], 'Fixture index mismatch')
    index(base / 'acceptance' / here.name, FIXTURES, plan['fixtures'])
    ui = here.parent / ('ui-icu-' + new['commit'][:7])
    ui_files = index(ui, SUMS, plan['ui'])
    check_modules(ui, ui_files)
    for arch in PROFILE['architectures']:
        if plan['schema'] == 2 or any(key.endswith('/identifiers.exe') for key in files):
            name = f'{arch}/identifiers.exe'
            require(name in files, f'Missing client {name}')
            check_pe(here / name, arch)
        for folder, entries, name in [
            (here, files, f'{arch}/win32-abi.exe'),
            (here, files, f'{arch}/version.exe'),
            (ui, ui_files, f'installed-{arch}.exe'),
        ]:
            require(name in entries, f'Missing client {name}')
            check_pe(folder / name, arch)
    return plan, files


def check_action(plan, action):
    if plan['schema'] == 2:
        require(action in ('verify', 'check', 'resume-international', 'identifier-control',
                           'capabilities', '_caps', '_caps_step', 'numeric-writes', 'metadata-consistency',
                           'metadata', '_intl', '_ui', '_memory', '_file', '_step'),
                'Resume kit only. No install, removal or live CAD actions are allowed.')


def main():
    if len(sys.argv) != 3 or not sys.flags.isolated or not sys.dont_write_bytecode:
        sys.exit('Use Python with -I -B windows_pair.py ACTION TRANSITION-SHA256')
    action, pin = sys.argv[1:]
    try:
        plan, files = verify(HERE, pin)
        check_action(plan, action)
    except Exception as exc:
        print('STOP before setup. Check both packages and the trusted digest.', exc, file=sys.stderr)
        if getattr(exc, 'winerror', None) in (32, 33, 170, 1224):
            print('Save your work, close the application using the file and retry.', file=sys.stderr)
        if sys.platform == 'win32':
            try:
                logs = HERE / 'logs'
                logs.mkdir(exist_ok=True)
                ordinary(logs, True)
                path = logs / datetime.now(timezone.utc).strftime('preflight-%Y%m%dT%H%M%S.%fZ.log')
                with path.open('x', encoding='utf-8') as stream:
                    traceback.print_exc(file=stream)
                print('Details are in', path, file=sys.stderr)
            except (OSError, ValueError) as error:
                print('Could not save the log.', error, file=sys.stderr)
        return 1
    print('PASS transition manifest', pin, plan['previous']['version'], '->', plan['candidate']['version'])
    if action == 'verify':
        return 0
    if sys.platform != 'win32':
        sys.exit('Only verify can run outside Windows.')
    logs = HERE / 'logs'
    logs.mkdir(exist_ok=True)
    ordinary(logs, True)
    sys.path.insert(0, str(HERE))
    import windows_station

    return windows_station.main(action, pin, plan, files)


if __name__ == '__main__':
    sys.exit(main())
