"""Stage verified local or release Windows acceptance inputs in a new directory on Debian."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from test_sqlite_sources import check_windows_series
import windows_pair as pair

ROOT = Path(__file__).resolve().parents[2]
# These lists describe the current tests, independently of the package pair.
SUITE = """
Test-AltiumAdo.ps1 Test-ClientBindings.ps1 Test-ManagedOdbc.ps1 capture_grid_encoding.py
install_cis_acceptance.py international_data.py make_orcad_unicode_fixture.py
probe_odbc_contracts.py test_altium_dblib.py test_altium_edit.py test_altium_plain.py
test_blob_read.py test_blob_write.py test_capture_live.py test_capture_precision.py
test_catalog_state.py test_cis_bigint.py test_cis_replay.py test_cli_prompt.py
test_metadata_consistency.py test_metadata_options.py
test_client_bindings.py test_client_regression.py test_cursor_close.py test_cursor_lifetime.py
test_cursor_limits.py test_cursor_replacement.py test_cursor_retrieval.py test_cursor_values.py
test_dbc_bigint.py test_decimal_types.py test_default_reuse.py test_deferred_lengths.py
test_diagnostics_ard.py test_engine_features.py test_engine_options.py test_engine_statistics.py
test_fts5_lifecycle.py test_fts5_search.py test_guid_convert.py test_international.py
test_join_metadata.py test_legacy_fts.py test_legacy_handles.py test_managed_odbc.py
test_normalization.py test_numeric_metadata.py test_numeric_writes.py test_odbc_inventory.py test_process_recovery.py
test_pyodbc.py test_query_metrics.py test_rtree.py test_snapshot.py test_sqlite_errors.py
test_temporal_metadata.py test_temporal_text.py test_timestamp_conversions.py
test_virtual_catalog.py test_win32_abi.py test_win32_engine.py test_windows_arrays.py
test_windows_catalog_mode.py test_windows_cis_switch.py test_windows_cis_types.py
test_windows_compatibility.py test_windows_default_ctype.py test_windows_diagnostics.py
test_windows_international.py test_windows_multifile.py test_windows_noscan.py test_windows_odbc.py
test_windows_sqlnativesql.py test_windows_trace.py test_windows_unicode.py
test_windows_unicode_preview.py transition_windows.py windows_pair.py windows_station.py
""".split()
UI = """
international_data.py test_cursor_values.py test_dbc_bigint.py test_decimal_types.py
test_international.py test_windows_compatibility.py test_windows_default_ctype.py
test_windows_odbc.py test_windows_ui_state.py
""".split()


def copy_inputs(source, dest, name, pin):
    entries = pair.index(source, name, pin)
    for relative in [name, *entries]:
        target = dest / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)


def manifest(folder):
    files = sorted(p for p in folder.rglob('*') if p.is_file())
    text = ''.join(f'{pair.digest(p)}  {p.relative_to(folder).as_posix()}\n' for p in files)
    (folder / pair.SUMS).write_bytes(text.encode('ascii'))
    return pair.digest(folder / pair.SUMS)


def stage_tests(tests, ui, fixtures, commit):
    """Use only files from the specified checkout. Compile fresh x86 and x64 clients."""

    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()

    pair.require(
        git('rev-parse', 'HEAD') == commit and not git('status', '--porcelain', '--untracked-files=no'),
        'Use a clean checkout at the requested test commit',
    )
    return compile_suite(tests, ui, fixtures)


def compile_suite(tests, ui, fixtures):
    tests.mkdir(parents=True)
    ui.mkdir()
    for folder, names in ((tests, SUITE), (ui, UI)):
        for name in names:
            shutil.copyfile(ROOT / 'cis-fork/tests' / name, folder / name)
    shutil.copyfile(ROOT / 'cis-fork/tools/odbc_probe.py', tests / 'odbc_probe.py')
    shutil.copyfile(ROOT / 'sqliteodbc-0.99991/cis_strings.inc', ui / 'cis_strings.inc')
    shutil.copyfile(fixtures / pair.FIXTURES, tests / pair.FIXTURES)
    for arch, target in [('x64', 'x86_64'), ('x86', 'i686')]:
        (tests / arch).mkdir()
        cc = [
            target + '-w64-mingw32-gcc',
            '-O2',
            '-Wall',
            '-Wextra',
            '-Werror',
            '-static-libgcc',
            '-Wl,--no-insert-timestamp',
        ]
        for name, flags, out in (
            ('win32_abi.c', ['-ladvapi32'], tests / arch / 'win32-abi.exe'),
            ('identifier_lengths.c', ['-municode'], tests / arch / 'identifiers.exe'),
            ('windows_version.c', ['-municode', '-lodbc32'], tests / arch / 'version.exe'),
            ('windows_installed.c', ['-municode', '-lodbc32'], ui / f'installed-{arch}.exe'),
        ):
            subprocess.run([*cc, name, *flags, '-o', out], cwd=ROOT / 'cis-fork/tests', check=True)
    # Run the nested suite's own inventory check before handing off a kit.
    from test_windows_international import verify_files

    pin = manifest(tests)
    verify_files(pin, tests)
    return pin, manifest(ui)


def release_input(folder, receipt, work):
    """Freeze a complete published download and verify its signed source and payloads offline."""
    pair.ordinary(folder, True)
    work.mkdir()
    snapshot = work / pair.RECEIPT
    snapshot.write_bytes(pair.read(folder.with_name(folder.name + '.publ')))
    version, commit, assets = pair.release_receipt(snapshot, receipt)
    ref = 'refs/tags/v' + version
    subprocess.run(['git', 'verify-tag', ref], cwd=ROOT, check=True)
    target = subprocess.check_output(['git', 'rev-parse', ref + '^{commit}'], cwd=ROOT, text=True).strip()
    pair.require(target == commit, 'Signed tag differs from release receipt')
    pair.require({p.name for p in folder.iterdir()} == assets.keys(), 'Release inventory differs from receipt')
    download = work / 'assets'
    download.mkdir()
    for name, expected in assets.items():
        path = download / name
        path.write_bytes(pair.read(folder / name))
        pair.require(pair.digest(path) == expected, f'Release asset changed: {name}')
    dest = work / 'extracted'
    subprocess.run(
        [sys.executable, '-B', ROOT / 'cis-fork/packaging/release-assets.py', 'verify', download,
         '--version', version, '--commit', commit, '--extract', dest],
        cwd=ROOT, check=True,
    )
    package = dest / f'sqliteodbc-cis-windows-{version}'
    snapshot.rename(package / pair.RECEIPT)
    pin = pair.digest(package / 'SHA256SUMS')
    pair.package(package, pin, receipt)
    return package, pin


def prepare_input(args, role, work):
    source = getattr(args, role)
    receipt = getattr(args, role + '_receipt_sha256')
    pin = getattr(args, role + '_sha256')
    if receipt is not None:
        source, pin = release_input(source, receipt, work / role)
    return source, pair.observed(source, pin, getattr(args, role + '_installed'), receipt)


def generate(args):
    with tempfile.TemporaryDirectory() as temp:
        previous, old = prepare_input(args, 'previous', Path(temp))
        candidate, new = prepare_input(args, 'candidate', Path(temp))
        stage_pair(args, previous, old, candidate, new)


def stage_pair(args, previous, old, candidate, new):
    pair.require(
        pair.tag(old) != pair.tag(new) and old['version'] != new['version'], 'Expected two distinct builds'
    )
    check_windows_series((candidate / 'build-info.txt').read_text(encoding='utf-8').splitlines())
    fixtures = pair.index(args.fixtures, pair.FIXTURES, args.fixtures_sha256)
    required = {
        'legacy.db',
        'types.db',
        'CIS_TYPES.DBC',
        'orcad_cis_types.db',
        'NormalizationTest.txt',
        'template.DBC',
        'Template.DbLib',
    }
    pair.require(
        required <= fixtures.keys() and any(name.startswith('wheels/pyodbc-') for name in fixtures),
        'Incomplete acceptance fixtures',
    )
    base = args.output
    base.mkdir()
    tests = base / 'tests' / pair.tag(new)
    ui = tests.parent / ('ui-icu-' + new['commit'][:7])
    data = base / 'acceptance' / tests.name
    for source, record in [(previous, old), (candidate, new)]:
        dest = base / 'packs' / pair.tag(record)
        copy_inputs(source, dest, 'SHA256SUMS', record['manifest'])
        if 'receipt' in record:
            shutil.copyfile(source / pair.RECEIPT, dest / pair.RECEIPT)
    copy_inputs(args.fixtures, data, pair.FIXTURES, args.fixtures_sha256)
    suite_pin, ui_pin = stage_tests(tests, ui, data, new['commit'])
    plan = dict(
        schema=1,
        profile=pair.PROFILE,
        previous=old,
        candidate=new,
        tests=suite_pin,
        ui=ui_pin,
        fixtures=args.fixtures_sha256,
    )
    (tests / pair.PLAN).write_bytes(pair.encode(plan))
    pin = pair.digest(tests / pair.PLAN)
    pair.verify(tests, pin)
    print('Pair', old['version'], '->', new['version'], tests.name)
    print('Launcher SHA256', pair.digest(tests / 'windows_pair.py'))
    print('Transition SHA256', pin)


def valid_test_changes(paths):
    def is_test(name):
        return name.startswith('cis-fork/tests/') or name == 'cis-fork/tools/odbc_probe.py'

    return any(is_test(p) for p in paths) and all(is_test(p) or p.endswith('.md') for p in paths)


# One reviewed Linux-only delta between the installed candidate and the
# catalog tests. Do not exempt these directories or future manager changes.
ALPHA1 = 'c2f6e4f1176a0a36295441d3d9e7485bc77392ec'
CIS7 = '769a62c7a21bf8d45200d444a655be37aca36e8b'
CIS7_FILES = frozenset("""
cis-fork/packaging/build-linux.sh
cis-fork/packaging/build-manager.sh
cis-fork/packaging/deploy-linux.py
cis-fork/tools/unixodbc/SHA256SUMS
cis-fork/tools/unixodbc/both.c
cis-fork/tools/unixodbc/build-private.sh
cis-fork/tools/unixodbc/check_fields.py
cis-fork/tools/unixodbc/unixODBC-2.3.12-diag-integers.patch
""".split())


def resume_changes(paths, candidate, revision):
    if valid_test_changes(paths):
        return True
    if candidate != ALPHA1 or not CIS7_FILES.issubset(paths):
        return False
    if not valid_test_changes(set(paths) - CIS7_FILES):
        return False
    subprocess.run(['git', 'verify-commit', CIS7], cwd=ROOT, check=True)
    subprocess.run(['git', 'merge-base', '--is-ancestor', CIS7, revision], cwd=ROOT, check=True)
    delta = subprocess.run(['git', 'diff', '--quiet', CIS7, revision, '--', *sorted(CIS7_FILES)], cwd=ROOT)
    return delta.returncode == 0


def resume(source, pin, output):
    """Rebuild only the tests in a fresh tree. Keep the original station and logs intact.

    Use a clean, signed test revision descended from the pinned candidate.
    Transfer the new tree as a unit and check both printed digests independently.
    In tests/cis-<driver> run windows_pair.py check, resume-international and
    identifier-control separately. For a diagnostic-only run use check and
    capabilities. For numeric tests use check and numeric-writes. For catalog
    consistency use check and metadata-consistency.
    Use -I -B and the new plan digest every time.
    """
    plan, _ = pair.verify(source, pin)
    pair.require(plan['schema'] == 1, 'Start with the original transition plan')
    candidate = plan['candidate']['commit']
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    for commit in (candidate, revision):
        subprocess.run(['git', 'verify-commit', commit], cwd=ROOT, check=True)
    subprocess.run(['git', 'merge-base', '--is-ancestor', candidate, revision], cwd=ROOT, check=True)
    paths = subprocess.check_output(
        ['git', 'diff', '--no-renames', '--name-only', '-z', candidate, revision], cwd=ROOT, text=True
    ).strip('\0').split('\0')
    pair.require(
        resume_changes(paths, candidate, revision),
        'Resume permits tests, odbc_probe.py, Markdown and the pinned Alpha.1 Linux cis7 delta only',
    )
    output.mkdir()
    for item in (plan['previous'], plan['candidate']):
        package = source.parents[1] / 'packs' / pair.tag(item)
        target = output / 'packs' / package.name
        copy_inputs(package, target, 'SHA256SUMS', item['manifest'])
        if 'receipt' in item:
            shutil.copyfile(package / pair.RECEIPT, target / pair.RECEIPT)
    data = output / 'acceptance' / source.name
    copy_inputs(source.parents[1] / 'acceptance' / source.name, data, pair.FIXTURES, plan['fixtures'])
    tests = output / 'tests' / source.name
    ui = tests.parent / ('ui-icu-' + candidate[:7])
    suite, dialogs = stage_tests(tests, ui, data, revision)
    plan.update(schema=2, test_commit=revision, tests=suite, ui=dialogs)
    (tests / pair.PLAN).write_bytes(pair.encode(plan))
    digest = pair.digest(tests / pair.PLAN)
    pair.verify(tests, digest)
    print('Resume only. Driver', candidate, 'tests', revision)
    print('Launcher SHA256', pair.digest(tests / 'windows_pair.py'))
    print('Transition SHA256', digest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    if sys.argv[1:2] == ['resume']:
        parser.add_argument('original', type=Path, help='Original verified tests/cis-COMMIT directory')
        parser.add_argument('pin', help='Trusted SHA-256 of the original transition.json')
        parser.add_argument('output', type=Path, help='New, separate resume-only tree')
        args = parser.parse_args(sys.argv[2:])
        resume(args.original.absolute(), args.pin, args.output.absolute())
        sys.exit(0)
    if sys.argv[1:2] == ['verify-release']:
        parser.add_argument('directory', type=Path, help='Complete download with sibling DIR.publ')
        parser.add_argument('receipt_sha256', help='Trusted digest of DIR.publ')
        args = parser.parse_args(sys.argv[2:])
        with tempfile.TemporaryDirectory() as temp:
            source, pin = release_input(args.directory, args.receipt_sha256, Path(temp) / 'verify')
            record = pair.package(source, pin, args.receipt_sha256)
            print('PASS release', record['version'], record['commit'])
            print(record['installer'], record['installer_sha256'])
        sys.exit(0)
    parser.epilog = ('Use verify-release DIR RECEIPT_SHA256 before trial installation. '
                     'To rebuild only the tests use resume ORIGINAL_TESTS_DIR TRANSITION_SHA256 NEW_DIR.')
    for role in ('previous', 'candidate'):
        parser.add_argument('--' + role, required=True, type=Path, help='Local package or complete release download')
        pins = parser.add_mutually_exclusive_group(required=True)
        pins.add_argument('--' + role + '-sha256', help='Trusted digest of local package SHA256SUMS')
        pins.add_argument('--' + role + '-receipt-sha256', help='Trusted digest of sibling release DIR.publ')
        parser.add_argument(
            '--' + role + '-installed',
            required=True,
            type=Path,
            help='Full trial installation including the actual NSIS uninstaller',
        )
    parser.add_argument('--fixtures', required=True, type=Path)
    parser.add_argument('--fixtures-sha256', required=True, help='Trusted digest of FIXTURE-SHA256SUMS')
    parser.add_argument(
        '--output', required=True, type=lambda s: Path(s).absolute(), help='New handoff directory'
    )
    generate(parser.parse_args())
