"""Verify narrow calls under legacy locale names that musl reports as UTF-8."""
import argparse
import ctypes as C
import locale
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from test_international import CursorAPI, P, require
from test_unixodbc_connections import LOCALES, connect, statements


def check(package, sample):
    code = os.environ['CIS_ODBC_CHARSET']
    active = locale.setlocale(locale.LC_CTYPE, '')
    require(active == os.environ['LC_ALL'], f'Unexpected active locale {active}')
    reported = locale.nl_langinfo(locale.CODESET)
    require(reported == 'UTF-8', f'Unexpected locale codeset {reported}')
    driver, = package.glob('sqlite3odbc-cis-*.so')
    with tempfile.TemporaryDirectory(prefix='cis-named-') as t:
        d = Path(t)
        os.environ.update(HOME=t, ODBCSYSINI=t, ODBCINI=str(d/'odbc.ini'), ODBCINSTINI='odbcinst.ini')
        dbfile, saved, trace = d/(sample+'.db'), d/(sample+'.dsn'), d/'trace.log'
        dbfile.touch()
        (d/'odbcinst.ini').write_text(f'[ODBC]\nPooling=Yes\n[Cis]\nDriver={driver}\nCPTimeout=60\n')
        (d/'odbc.ini').write_text(f'[Test{sample}]\nDriver=Cis\nDatabase={dbfile}\nNoCreat=1\nTracefile={trace}\n',
                                   encoding='utf-8')
        api = CursorAPI(C.CDLL(str(package/'libodbc.so.2')), 'A', False)
        api.encoding = code
        with api.handle(1) as env:
            api.ok(api.setenv(env, 200, P(380), 0), 'ODBC 3.8')
            first = None
            for attempt in range(2):
                with connect(api, env, f'DSN=Test{sample};') as (db, raw, n):
                    require(n == len(raw) and str(dbfile) in raw.decode(code), 'Wrong lease output')
                    statements(api, db, sample, None)
                    if not attempt:
                        first = raw
                    require(first == raw, 'Completed output changed at checkout')
            lines = trace.read_bytes().splitlines()
            require(lines.count(b'-- pool connection opened') == 1 and
                    lines.count(b'-- pool reset rc=0') == 2 and b'-- pool connection dead=0' in lines,
                    'Expected two resets and one physical connection')
            with connect(api, env, f'SAVEFILE={saved};DRIVER=Cis;Database={dbfile};NoCreat=1;'):
                require(str(dbfile) in saved.read_text(encoding='utf-8'), 'Wrong saved path')
            with connect(api, env, f'FILEDSN={saved};') as (db, raw, n):
                require(n == len(raw) and str(dbfile) in raw.decode(code), 'Wrong completed path')
                statements(api, db, sample, None)
        print('PASS', active, reported, code, 'A ODBC 3.8 pool, SAVEFILE, FILEDSN and SQL')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', required=True, type=Path)
    parser.add_argument('--sample', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.sample:
        check(args.linux.resolve(), args.sample)
        return
    for name, code, sample in (*LOCALES, ('ja_JP', 'ISO-2022-JP', '日本')):
        if code in ('EUC-KR', 'BIG5', 'GB18030'):
            continue
        subprocess.run([sys.executable, '-B', __file__, '--linux', args.linux, '--sample', sample],
                       env=dict(os.environ, LC_ALL=f'{name}.{code}', PYTHONUTF8='1',
                                CIS_ODBC_CHARSET=code), check=True)


if __name__ == '__main__':
    main()
