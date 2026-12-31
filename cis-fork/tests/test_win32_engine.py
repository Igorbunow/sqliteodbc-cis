"""Run the portable x86 CLI and a direct x86 ODBC client on Windows or under Wine."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import traceback

from test_engine_features import compare, digest, exercise, require

HERE = Path(__file__).resolve().parent
DLL, CLI = 'sqlite3odbc-cis.dll', 'sqlite3.exe'
FILES = {DLL, CLI, 'README.md', 'README-upstream.txt', 'license.terms', 'UNICODE-LICENSE.txt',
         'build-info.txt', 'build.log', 'pe-info.txt'}
# Sorted JSON from the x64 CLI and ODBC in 79d22b3 (Wine 11).
# Review the x64 inventory delta before refreshing these independent pins.
# See WINDOWS-ACCEPTANCE.md, "Windows 0.13.0 RC1 local qualification".
X64 = {'cli': 'ff6f07569428e4d90a7bcca82899e116544f615294409ea83510c209d38cd6e8',
       'odbc': '3879b0bdbed181f1f6cee7ceb42272a0323a1e9c3983f70ab07ce90c007c97c8'}


def manifest(package, pin=None):
    files = list(package.iterdir())
    require({p.name for p in files} == FILES | {'SHA256SUMS'} and
            all(p.is_file() and not p.is_symlink() for p in files), 'Unexpected package contents')
    path = package / 'SHA256SUMS'
    actual = digest(path)
    require(pin is None or actual == pin, 'Unexpected manifest SHA256')
    expected = sorted(f'{digest(package / name)}  {name}' for name in FILES)
    require(sorted(path.read_text(encoding='ascii').splitlines()) == expected, 'Package checksum mismatch')
    print('PASS manifest', actual)


def reference(engine, result):
    # SQLite selects this limit from pointer width. Do not mask other differences.
    options = result['option']
    x86 = 'MAX_MMAP_SIZE=0x7fff0000'
    require(options.count(x86) == 1, f'Unexpected {engine} mapping limit')
    normalized = dict(result, option=sorted('MAX_MMAP_SIZE=0x1000000000' if opt == x86 else opt
                                            for opt in options))
    checksum = sha256(json.dumps(normalized, sort_keys=True).encode('ascii')).hexdigest()
    require(checksum == X64[engine], f'{engine} differs from accepted x64 inventory, see JSON')
    print('PASS accepted x64 inventory except the x86 mapping limit', engine, x86)


def run(args, log, work):
    package = args.package.resolve(strict=True)
    manifest(package, args.manifest)
    info = (package / 'build-info.txt').read_text(encoding='utf-8').splitlines()
    for value in ('target=windows-x86', 'mode=local', 'sqlite_source=bundled', 'tree=clean'):
        require(value in info, f'Missing {value}')
    commit, = [v[7:] for v in info if v.startswith('commit=')]
    require(re.fullmatch('[a-f0-9]{40}', commit), 'Invalid build revision')
    require(args.probe.name == 'win32-direct.exe' and digest(args.probe) == args.probe_sha256,
            'Wrong x86 test program')
    print('Build', commit, 'platform', sys.platform, 'probe', args.probe_sha256)
    if sys.platform == 'win32':
        print('Windows', sys.getwindowsversion().build)
    else:
        require(os.environ.get('WINEPREFIX') and os.environ.get('WINEARCH') == 'win32',
                'Set an isolated win32 WINEPREFIX')
    for source in (package / DLL, package / CLI, args.probe):
        target = work / source.name
        shutil.copy(source, target)
        require(digest(target) == digest(source), f'Copy changed {source.name}')
        print(source.name, source.stat().st_size, digest(target))
    (work / 'empty.rc').touch()
    runner = [str(args.wine.resolve(strict=True))] if args.wine else []

    def invoke(exe, options, text):
        result = subprocess.run([*runner, str(work / exe), *options], cwd=work,
                                input=text.encode('ascii'), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=90)
        if result.stderr:
            print(result.stderr.decode('utf-8', errors='replace').rstrip())
        require(result.returncode == 0, f'{exe} exited {result.returncode} for {text[:80]}')
        return result.stdout.decode('ascii').splitlines()

    def shell(sql):
        return invoke(CLI, ['-batch', '-bail', '-init', 'empty.rc', '-noheader', '-list', 'engine.db'],
                      sql + ';\n')

    shell('CREATE TABLE parts(id INTEGER PRIMARY KEY, label TEXT COLLATE CIS_NOCASE_U16_0 UNIQUE,'
          " payload BLOB); INSERT INTO parts VALUES(1,char(1025,1046),jsonb('[9007199254740993]'));"
          "CREATE VIRTUAL TABLE library USING fts5(body); INSERT INTO library VALUES('resistor')")
    command = exercise('cli', shell, log, False)
    reference('cli', command)
    for step in (0, 1):
        def direct(sql):
            return invoke(args.probe.name, [str(step)], sql)

        driver = exercise(f'odbc-{step}', direct, log, False)
        compare(driver, command, False)
        reference('odbc', driver)
        require(direct("SELECT {fn SOUNDEX('Ashcraft')}||'|'||({fn SOUNDEX(NULL)} IS NULL)")
                == ['A261|1'], 'ODBC SOUNDEX escape')
        direct(f"INSERT INTO library VALUES('capacitor {step}')")
        print('PASS direct x86 SQLLEN=4, BIGINT, row count, StepAPI', step)
    direct("INSERT INTO parts VALUES(2,char(1040,1073),jsonb('[42]'))")
    require(shell("INSERT INTO library(library) VALUES('integrity-check');"
                  "SELECT body FROM library WHERE library MATCH 'capacitor' ORDER BY rowid")
            == ['capacitor 0', 'capacitor 1'], 'FTS5 readback')
    require(shell("SELECT hex(label)||'|'||json(payload) FROM parts ORDER BY id; PRAGMA integrity_check")
            == ['D081D096|[9007199254740993]', 'D090D0B1|[42]', 'ok'], 'CLI readback')
    shutil.copyfile(work / 'engine.db', log / 'engine.db')
    print('PASS CLI to DLL to CLI', digest(log / 'engine.db'))
    manifest(package, args.manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=HERE.parents[1] / 'packs' / HERE.name)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--probe', type=Path, default=HERE / 'win32-direct.exe')
    parser.add_argument('--probe-sha256', required=True)
    if sys.platform != 'win32':
        parser.add_argument('--wine', type=Path, required=True)
    else:
        parser.set_defaults(wine=None)
    args = parser.parse_args()
    log = HERE / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    log.mkdir(parents=True)
    path = log / 'engine-x86.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                with tempfile.TemporaryDirectory(prefix='cis-x86-') as tmp:
                    run(args, log, Path(tmp).resolve())
            except Exception:
                traceback.print_exc()
                result = 'FAIL Windows x86 engines'
            else:
                result = 'PASS Windows x86 engines'
            print(result)
    print(result)
    return int(result.startswith('FAIL'))


if __name__ == '__main__':
    sys.exit(main())
