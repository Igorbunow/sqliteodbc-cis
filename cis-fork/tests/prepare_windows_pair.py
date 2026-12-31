"""Stage verified local Windows acceptance inputs in a new directory on Debian."""

import argparse
from pathlib import Path
import shutil
import subprocess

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
test_metadata_options.py test_client_bindings.py test_client_regression.py test_cursor_close.py test_cursor_lifetime.py
test_cursor_limits.py test_cursor_replacement.py test_cursor_retrieval.py test_cursor_values.py
test_dbc_bigint.py test_decimal_types.py test_default_reuse.py test_deferred_lengths.py
test_diagnostics_ard.py test_engine_features.py test_engine_options.py test_engine_statistics.py
test_fts5_lifecycle.py test_fts5_search.py test_guid_convert.py test_international.py
test_join_metadata.py test_legacy_fts.py test_legacy_handles.py test_managed_odbc.py
test_normalization.py test_numeric_metadata.py test_odbc_inventory.py test_process_recovery.py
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
    """Use only files from the candidate checkout. Compile fresh x86 and x64 clients."""

    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()

    pair.require(
        git('rev-parse', 'HEAD') == commit and not git('status', '--porcelain', '--untracked-files=no'),
        'Use a clean checkout at the candidate commit',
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
            ('windows_version.c', ['-municode', '-lodbc32'], tests / arch / 'version.exe'),
            ('windows_installed.c', ['-municode', '-lodbc32'], ui / f'installed-{arch}.exe'),
        ):
            subprocess.run([*cc, name, *flags, '-o', out], cwd=ROOT / 'cis-fork/tests', check=True)
    return manifest(tests), manifest(ui)


def generate(args):
    old = pair.observed(args.previous, args.previous_sha256, args.previous_installed)
    new = pair.observed(args.candidate, args.candidate_sha256, args.candidate_installed)
    pair.require(
        pair.tag(old) != pair.tag(new) and old['version'] != new['version'], 'Expected two distinct builds'
    )
    check_windows_series((args.candidate / 'build-info.txt').read_text(encoding='utf-8').splitlines())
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
    for source, record in [(args.previous, old), (args.candidate, new)]:
        copy_inputs(source, base / 'packs' / pair.tag(record), 'SHA256SUMS', record['manifest'])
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ('previous', 'candidate'):
        parser.add_argument('--' + role, required=True, type=Path, help='Verified combined package directory')
        parser.add_argument(
            '--' + role + '-sha256', required=True, help='Trusted digest of package SHA256SUMS'
        )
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
