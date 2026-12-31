"""Prepare an offline, read-only installation check from a verified local transition kit."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from windows_clients import HERE, check, digest, signature

# Official CPython embeddable ZIPs and regular CPython 3.12 wheels from PyPI.
DEPENDENCIES = {
    'python-3.12.10-embed-amd64.zip': '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3',
    'python-3.12.10-embed-win32.zip': '084b9eb24cb848605c895d05b738fbc2572efc8b4c18c415a824065864a2b853',
    'pyodbc-5.5.0-cp312-cp312-win_amd64.whl': '42093f86f5132eca861a21b01b3871c766973b569aeb5716b4ba4a48409228fa',
    'pyodbc-5.5.0-cp312-cp312-win32.whl': '88bd0b5f65c8dab24fc63be3dc3a274c8ca4091eaab9de8a8210ea6d27f57f90',
}
MODULES = """
windows_clients windows_pair windows_metadata international_data test_catalog_state
test_cursor_values test_decimal_types test_diagnostics_ard test_engine_features
test_engine_options test_international test_metadata_options test_sqlite_errors
test_virtual_catalog test_windows_arrays test_windows_compatibility test_windows_default_ctype
test_windows_diagnostics test_windows_odbc test_windows_trace
""".split()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('transition', 'deps', 'logs', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--pin', required=True)
    args = parser.parse_args()
    check(digest(args.transition) == args.pin, 'Wrong transition manifest')
    record = json.loads(args.transition.read_bytes())['candidate']
    repo = HERE.parents[1]
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip()
    files = {}
    for module in MODULES + ['odbc_probe']:
        source = (HERE.parent / 'tools' if module == 'odbc_probe' else HERE) / (module + '.py')
        committed = subprocess.check_output(['git', 'show', revision + ':' + source.relative_to(repo).as_posix()],
                                            cwd=repo)
        check(committed == source.read_bytes(), f'Uncommitted changes in {source}')
        files[source.name] = source
    for name, expected in DEPENDENCIES.items():
        check(digest(args.deps / name) == expected, 'Wrong dependency ' + name)
        files['deps/' + name] = args.deps / name
    baseline = {}
    for case, pattern, count in [('basic', 'clients-*/diagnostics.log', 6),
                                 ('retry', 'contracts-*.log', 9), ('errors', '*/sqlite-errors.log', 42)]:
        path, = args.logs.glob(pattern)
        baseline[case] = signature(path.read_text(encoding='utf-8-sig'))
        check(len(baseline[case]) == count, 'Unexpected ANSI baseline ' + case)
    args.out.mkdir(parents=True)
    (args.out / 'deps').mkdir()
    plan = dict(tests=revision, driver=record, ansi=baseline, files={})
    for name, source in files.items():
        plan['files'][name] = digest(source)
        shutil.copyfile(source, args.out / name)
        check(digest(args.out / name) == plan['files'][name], 'Copy differs ' + name)
    manifest = args.out / 'clients.json'
    manifest.write_text(json.dumps(plan, indent=2) + '\n', encoding='ascii')
    print('Client kit SHA-256', digest(manifest))


if __name__ == '__main__':
    main()
