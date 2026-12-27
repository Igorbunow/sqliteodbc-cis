"""Exercise the bundled Linux manager in an isolated process with pooling enabled."""
import argparse
from contextlib import contextmanager
import ctypes as C
import locale
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

from test_international import CursorAPI, GUARD, P, S, quote, require, result

# All file paths and file DSNs on disk are UTF-8. Legacy encodings apply to A APIs.
LOCALES = (
    ('ru_RU', 'CP1251', 'Ёж'), ('ru_RU', 'KOI8-R', 'Ёж'), ('uk_UA', 'KOI8-U', 'Київ'),
    ('en_US', 'ISO-8859-1', 'café'), ('en_US', 'CP1252', '€uro'),
    ('ja_JP', 'EUC-JP', '日本'), ('ko_KR', 'EUC-KR', '한글'),
    ('zh_TW', 'BIG5', '電子'), ('zh_CN', 'GB18030', '電子🔌'),
)


@contextmanager
def connect(api, env, text, capacity=4096, state=None, exact=False):
    with api.handle(2, env) as db:
        unit = api.unit
        data = api.encode(text)
        buf = C.create_string_buffer(b'\xa5' * ((capacity or 0) * unit) + GUARD)
        length = S(-7)
        rc = api.connect(db, None, data + (api.encode('ignored') if exact else bytes(unit)),
                         len(data)//unit if exact else -3, None if capacity is None else buf,
                         capacity or 0, C.byref(length), 0)
        try:
            if state:
                api.expect_state(db, rc, state, kind=2)
            else:
                api.ok(rc, f'{api.mode} connect with capacity {capacity}')
            size = (capacity or 0) * unit
            require(buf.raw[size:size+len(GUARD)] == GUARD, 'Output guard')
            value = b''
            if size:
                stop = next(i for i in range(0, size, unit) if buf.raw[i:i+unit] == bytes(unit))
                value = buf.raw[:stop]
                value.decode(api.encoding)
            yield db, value, length.value
        finally:
            if rc in (0, 1):
                api.ok(api.disconnect(db), 'Disconnect')


def reject(api, env, text, state):
    with api.handle(2, env) as db:
        data = api.encode(text) if isinstance(text, str) else text
        api.expect_state(db, api.connect(db, None, data, len(data)//api.unit,
                                         None, 0, None, 0), state, kind=2)


def check_output(api, env, text, full, marker):
    unit = api.unit
    pos = full.index(api.encode(marker))//unit
    for cap in (None, 0, 1, pos+1, pos+2, len(full)//unit, len(full)//unit+1):
        short = cap is not None and cap * unit <= len(full)
        with connect(api, env, text, cap, '01004' if short else None, exact=True) as (_, raw, n):
            limit = max(0, (cap or 0)-1) * unit
            prefix = full[:limit].decode(api.encoding, 'ignore').encode(api.encoding)
            require(n * unit == len(full) and raw == prefix, f'Completed output {n} at {cap}')


def statements(api, db, value, invalid):
    expected = value.encode().hex().upper()
    query = 'SELECT hex(' + quote(value) + ')'
    require(result(api, db, query) == [expected], 'Literal changed')
    with api.handle(3, db) as st:
        for call in (api.exec, api.prepare):
            if invalid:
                bad = b"SELECT '" + invalid + b"'"
                api.expect_state(st, call(st, bad, len(bad)), '22018')
        data = api.encode(query)
        api.ok(api.prepare(st, data + api.encode('ignored'), len(data)//api.unit), 'Prepare')
        api.ok(api.execute(st), 'Execute')
        require(api.rows(st, 1) == [(expected,)], 'Prepared literal changed')


def pool(api, env, folder, value, invalid, login=False):
    name = 'Login' if login else 'Pool'
    text = 'DSN=' + name + ';'
    trace = folder / (name + '.log')
    for attempt in range(2):
        with api.handle(2, env) as dbc:
            if login:
                api.ok(api.login(dbc, api.inbuf(name + value), -3, None, 0, None, 0), 'SQLConnect')
            else:
                out, size = C.create_string_buffer(4096 * api.unit), S()
                data = api.encode(text)
                api.ok(api.connect(dbc, None, data + bytes(api.unit), len(data)//api.unit if attempt else -3, out, 4096, C.byref(size), 0), 'SQLDriverConnect')
                completed = out.raw[:size.value * api.unit]
                require(api.encode(value + '.db') in completed, 'Pool lost completed path')
                if not attempt:
                    first = completed
                require(first == completed, 'Pool lost completed string')
            try:
                statements(api, dbc, value, invalid)
                require(result(api, dbc, "SELECT count(*) FROM sqlite_temp_master WHERE name='scratch'") == ['0'],
                        'TEMP object inherited')
                require(result(api, dbc, "SELECT count(*) FROM pragma_database_list WHERE name='aux'") == ['0'],
                        'ATTACH inherited')
                api.sql(dbc, 'CREATE TEMP TABLE scratch(i)')
                api.sql(dbc, "ATTACH ':memory:' AS aux")
            finally:
                api.ok(api.disconnect(dbc), 'Return to pool')
    events = trace.read_bytes().splitlines()
    require(events.count(b'-- pool connection opened') == 1 and
            events.count(b'-- pool reset rc=0') == 2 and b'-- pool connection dead=0' in events,
            f'{name} requires two resets and one physical DBC')
    if not login:
        check_output(api, env, text, first, value[0])


def access_modes(api, lib, env, value):
    # A pre-connect access mode must reach the driver even with an idle
    # read/write lease for the same DSN. Verify both lookup paths.
    get = getattr(lib, 'SQLGetConnectAttr' + api.mode)
    get.argtypes, get.restype = (P, C.c_int, P, C.c_int, P), S
    for login in (False, True):
        for requested in (1, 0, None):
            with api.handle(2, env) as db:
                if requested is not None:
                    api.ok(api.setdb(db, 101, P(requested), 0), 'Set access mode')
                if login:
                    rc = api.login(db, api.inbuf('Login' + value), -3, None, 0, None, 0)
                else:
                    rc = api.connect(db, None, api.inbuf('DSN=Pool;'), -3, None, 0, None, 0)
                api.ok(rc, 'Connect with access policy')
                try:
                    actual = C.c_uint(99)
                    api.ok(get(db, 101, C.byref(actual), 4, None), 'Get access mode')
                    require(actual.value == (requested or 0), f'Wrong pooled access mode {actual.value}')
                finally:
                    api.ok(api.disconnect(db), 'Disconnect with access policy')


def pending_transaction(api, env):
    with connect(api, env, 'DSN=Pool;') as (db, _, _):
        api.sql(db, 'BEGIN')
        api.sql(db, 'CREATE TABLE pending(i)')
        api.expect_state(db, api.disconnect(db), '25000', kind=2)
        api.sql(db, 'ROLLBACK')
    with connect(api, env, 'DSN=Pool;') as (db, _, _):
        require(result(api, db, "SELECT count(*) FROM sqlite_master WHERE name='pending'") == ['0'],
                'Disconnect committed work')


def files(api, env, folder, value, invalid):
    path = folder / (value + '.db')
    saved = folder / ('saved-' + value + '.dsn')
    saved.write_text('[Other]\nKeep=yes\n[ODBC]\nOld=1\n', encoding='utf-8')
    tail = f'DRIVER=Cis;Database={path};NoCreat=1;'
    save = f'SAVEFILE={saved};' + tail + 'PWD=synthetic;'
    with connect(api, env, save, 1, '01004'):
        pass
    raw = saved.read_bytes()
    require(b'Keep=yes' in raw and b'Old=1' not in raw and str(path).encode() in raw and
            not any(s in raw.lower() for s in (b'pwd=', b'synthetic', b'savefile=', b'filedsn=')),
            'Saved attributes')
    saved.unlink()
    with connect(api, env, save, None) as (_, _, n):
        require(n > len(save), 'Length-only save')
    require(saved.exists(), 'Skipped second save')
    text = f'FILEDSN={saved};'
    with connect(api, env, text) as (db, full, n):
        require(api.encode(str(path)) in full and full.startswith(api.encode(text)) and n * api.unit == len(full),
                'Completed FILEDSN')
        statements(api, db, value, invalid)
    check_output(api, env, text, full, value[0])
    other = folder / 'other.db'
    with sqlite3.connect(other) as cx:
        cx.execute('CREATE TABLE IF NOT EXISTS changed(i)')
    cx.close()
    saved.write_text(f'[ODBC]\nDRIVER=Cis\nDatabase={other}\nNoCreat=1\n', encoding='utf-8')
    with connect(api, env, text, 0, '01004') as (db, _, _):
        require(result(api, db, 'SELECT count(*) FROM changed') == ['0'], 'Stale FILEDSN')
    with connect(api, env, text+f'Database={path};') as (_, full, _):
        require(api.encode(str(path)) in full, 'Explicit override')
    # A writable directory must not allow replacing a read-only destination.
    original = saved.read_bytes()
    saved.chmod(0o400)
    try:
        for spec in (save, f'SAVEFILE={saved};' + text):
            with connect(api, env, spec, state='01S08') as (db, _, _):
                require(result(api, db, 'SELECT 42') == ['42'], 'Read-only save lost connection')
            require(saved.read_bytes() == original, 'Replaced read-only DSN')
    finally:
        saved.chmod(0o600)
    with connect(api, env, f'SAVEFILE={folder}/missing/f.dsn;' + tail, state='01S08') as (db, _, _):
        require(result(api, db, 'SELECT 42') == ['42'], 'Connection after failed save')
    with connect(api, env, 'SAVEFILE=invalid;DSN=Pool;', state='01S09'):
        pass
    require(not (folder / 'invalid.dsn').exists(), 'Invalid save created a file')
    reject(api, env, 'FILEDSN=missing.dsn;', 'IM014')
    require(not (folder / 'missing.dsn').exists(), 'Read created missing file')
    reject(api, env, 'SAVEFILE=;' + tail, 'IM014')
    before = saved.read_bytes()
    reject(api, env, f'SAVEFILE={saved};DRIVER=Cis;Database={folder}/absent.db;NoCreat=1;', 'HY000')
    require(saved.read_bytes() == before, 'Failed connect changed an existing DSN')
    saved.write_text('[ODBC]\nUnknown=value\n')
    reject(api, env, text, 'IM012')
    saved.write_text('[ODBC]\nDSN=Pool\n')
    with connect(api, env, f'FILEDSN={saved.stem};') as (_, full, _):
        require(api.encode(str(path)) in full, 'FileDSNPath or DSN reference')


def supplementary(api, env, folder):
    path = folder / '𠀀.db'
    path.touch()
    (folder/'wide.dsn').write_text(f'[ODBC]\nDRIVER=Cis\nDatabase={path}\nNoCreat=1\n', encoding='utf-8')
    try:
        encoded = api.encode(str(path))
    except UnicodeEncodeError:
        with connect(api, env, 'FILEDSN=wide;', state='01004') as (db, raw, n):
            require(n == -4 and not raw, 'Lossy completed string')
            require(result(api, db, 'SELECT 42') == ['42'], 'Lost open connection')
    else:
        with connect(api, env, 'FILEDSN=wide;') as (db, raw, n):
            require(encoded in raw and n * api.unit == len(raw), 'Lost supplementary path')
            statements(api, db, '𠀀', None)


def run(package, folder, value, version):
    driver, = package.glob('sqlite3odbc-cis-*.so')
    os.environ.update(HOME=str(folder), ODBCSYSINI=str(folder), ODBCINI=str(folder/'odbc.ini'),
                      ODBCINSTINI='odbcinst.ini')
    (folder/'odbcinst.ini').write_text(f'[ODBC]\nPooling=Yes\nFileDSNPath={folder}\n'
                                       f'[Cis]\nDriver={driver}\nCPTimeout=60\n', encoding='utf-8')
    path = folder / (value + '.db')
    path.touch()
    (folder/'odbc.ini').write_text(''.join(f'[{dsn + value if dsn == "Login" else dsn}]\nDriver=Cis\nDatabase={path}\nNoCreat=1\n'
                                           f'Tracefile={folder}/{dsn}.log\n' for dsn in ('Login', 'Pool')) +
                                   f'[Memory]\nDriver=Cis\nDatabase=:memory:\nTracefile={folder}/memory.log\n',
                                   encoding='utf-8')
    lib = C.CDLL(str(package/'libodbc.so.2'))
    codec = locale.getencoding()
    for mode in ('A', 'W'):
        api = CursorAPI(lib, mode, False)
        invalid = None
        if mode == 'A':
            api.encoding = codec
            if codec == 'CP1251':
                invalid = b'\x98'
            if codec in ('EUC-JP', 'EUC-KR', 'BIG5', 'GB18030', 'UTF-8'):
                invalid = b'\xe1'
        for p in folder.glob('*.log'):
            p.unlink()
        with api.handle(1) as env:
            api.ok(api.setenv(env, 200, P(version), 0), 'ODBC 3')
            if invalid:
                reject(api, env, b'DSN=Pool;Description=' + invalid, '22018')
            pool(api, env, folder, value, invalid)
            pool(api, env, folder, value, invalid, login=True)
            for _ in range(2):
                with connect(api, env, 'DSN=Memory;') as (db, _, _):
                    api.sql(db, 'CREATE TEMP TABLE isolated(i)')
            events = (folder/'memory.log').read_bytes().splitlines()
            require(events.count(b'-- pool connection opened') == 2 and b'-- pool reset rc=-1' in events,
                    'Failed reset must reopen')
            access_modes(api, lib, env, value)
            pending_transaction(api, env)
            files(api, env, folder, value, invalid)
            supplementary(api, env, folder)
        print('PASS', version, codec, mode, 'pool reuse, reset refusal, FILEDSN and SAVEFILE', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', required=True, type=Path)
    parser.add_argument('--legacy', action='store_true', help='Generate private glibc locales and test each')
    parser.add_argument('--sample', default='🔌電子')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='cis-conn-') as temp:
        if not args.legacy:
            for version in (3, 380):
                run(args.linux.resolve(), Path(temp), args.sample, version)
            return
        for name, encoding, value in LOCALES:
            loc = name + '.' + encoding
            subprocess.run(['localedef', '--no-archive', '-i', name, '-f', encoding, str(Path(temp)/loc)],
                           check=True)
            subprocess.run([sys.executable, '-B', __file__, '--linux', str(args.linux), '--sample', value],
                           env=dict(os.environ, LC_ALL=loc, LOCPATH=temp, PYTHONUTF8='1'), check=True)


if __name__ == '__main__':
    main()
