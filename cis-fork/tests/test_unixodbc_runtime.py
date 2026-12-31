"""Exercise optional Linux manager features outside the package timing test."""
import argparse
from contextlib import contextmanager
import ctypes as C
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from test_international import CursorAPI, P, S, require, result
from test_unixodbc_connections import LOCALES, connect, reject, statements


@contextmanager
def environment(lib, mode):
    api = CursorAPI(lib, mode, False)
    if mode == 'A':
        api.encoding = 'utf-8'
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(3), 0), 'ODBC 3')
        yield api, env


def convert(dest, src, data):
    """Check complete strings with the target libc, including the final shift."""
    libc = C.CDLL(None)
    libc.iconv_open.restype = P
    libc.iconv.restype = C.c_size_t
    cd = libc.iconv_open(dest.encode(), src.encode())
    if cd == P(-1).value:
        return None
    try:
        buf = C.create_string_buffer(len(data)*8 + 64)
        inp, out = C.c_char_p(data), P(C.addressof(buf))
        n, left = C.c_size_t(len(data)), C.c_size_t(len(buf))
        for a, b in ((C.byref(inp), C.byref(n)), (None, None)):
            require(libc.iconv(P(cd), a, b, C.byref(out), C.byref(left)) == 0,
                    f'Invalid {src} to {dest} conversion')
        require(not n.value, 'Incomplete conversion')
        return buf.raw[:len(buf)-left.value]
    finally:
        libc.iconv_close(P(cd))


def unavailable(lib):
    with environment(lib, 'A') as (api, env):
        reject(api, env, 'DRIVER=Cis;Database=:memory:;', 'HYC00')
        with api.handle(2, env) as db:
            api.expect_state(db, api.login(db, b'DEFAULT', -3, None, 0, None, 0), 'HYC00', kind=2)
    with environment(lib, 'W') as (wide, env):
        with connect(wide, env, 'DRIVER=Cis;Database=:memory:;') as (db, _, _):
            with api.handle(3, db) as st:
                for call in (api.exec, api.prepare):
                    api.expect_state(st, call(st, b'SELECT 1', -3), 'HYC00')
            require(result(wide, db, 'SELECT 42') == ['42'], 'W request failed')


def identifier_bytes(api, db, code, value):
    """Measure before truncating, including each encoder's final shift."""
    name = 'x'*255 + value
    full = convert(code, 'UTF-8', name.encode())
    with api.handle(3, db) as st:
        api.ok(api.exec(st, api.inbuf(f'SELECT 42 AS "{name}"'), -3), 'Identifier query')
        for field in ('describe', 'name', 'label'):
            for cap in (None, 1, 256, len(full), len(full)+1):
                size = S(-1)
                out = None if cap is None else C.create_string_buffer(b'!'*(cap+8), cap+8)
                args = (out, cap or 0, C.byref(size))
                if field == 'describe':
                    rc = api.describe(st, 1, *args, None, None, None, None)
                elif field == 'name':
                    rc = api.attr3(st, 1, 1011, *args, None)
                else:
                    rc = api.colattr(st, 1, 18, *args, None)
                label = f'{code} {field} cap={cap} rc={rc} bytes={size.value}'
                require(size.value == len(full), label)
                if cap is None:
                    require(rc == 0, label)
                    continue
                require(out.raw[cap:] == b'!'*8 and b'\0' in out.raw[:cap], label)
                if cap > len(full):
                    require(rc == 0 and out.value == full, label)
                else:
                    require(rc == 1, label)
                    api.expect_state(st, rc, '01004')
                    part = convert('UTF-8', code, out.value)
                    require(name.encode().startswith(part), label)
                    require(not part or convert(code, 'UTF-8', part) == out.value, label)
                    next_char = name.encode()[len(part):].decode()[0].encode()
                    require(len(convert(code, 'UTF-8', part+next_char)) >= cap, label)
        require(api.rows(st, 1) == [('42',)], 'Metadata changed result')


def profile(lib, folder, code, value):
    # Use distinct handles for each profile. No pooling or live handles across changes.
    os.environ['CIS_ODBC_CHARSET'] = code
    pairs = (('UTF-16LE', code), (code, 'UTF-8'))
    if code == 'unknown' or any(convert(*pair, b'') is None for pair in pairs):
        unavailable(lib)
        print('PASS', code, 'HYC00, W available', flush=True)
        return
    path = folder / (value + '.db')
    path.touch()
    (folder/'odbc.ini').write_text(f'[Test{value}]\nDriver=Cis\nDatabase={path}\nNoCreat=1\n',
                                   encoding='utf-8')
    with environment(lib, 'A') as (api, env):
        # SQLSTATE and the hexadecimal result are ASCII. Use known wire bytes for
        # the CN example, which has no Python codec.
        # Byte-level validation below decodes non-ASCII output with target iconv.
        api.encoding = 'latin1'
        if code == 'ISO-2022-CN':
            api.encode = lambda s: b'\x1b$)A\x0eVPND\x0f'.join(t.encode() for t in s.split('中文'))
        else:
            api.encode = lambda s: s.encode(code)
        with api.handle(2, env) as db:
            api.ok(api.login(db, api.inbuf('Test' + value), -3, None, 0, None, 0), 'SQLConnectA')
            try:
                require(result(api, db, "SELECT hex(file) FROM pragma_database_list WHERE name='main'")
                        == [str(path).encode().hex().upper()], 'Wrong named database')
            finally:
                api.ok(api.disconnect(db), 'Disconnect')
        text = f'DRIVER=Cis;Database={path};NoCreat=1;'
        shifted = code.startswith('ISO-2022-')
        if shifted:
            reject(api, env, b'DRIVER=Cis;Database=:memory:;X=\x1b$', '22018')
        # The shared connection helper validates the terminator and a trailing guard.
        with connect(api, env, text, exact=True) as (db, raw, length):
            full = convert('UTF-8', code, raw)
            require(str(path).encode() in full and length == len(raw), 'Wrong path or length')
            statements(api, db, value, None)
            identifier_bytes(api, db, code, value)
            if code == 'CP1251':
                wide = CursorAPI(lib, 'W', False)
                with api.handle(3, db) as st:
                    api.ok(wide.exec(st, wide.inbuf('SELECT 42 AS "東京"'), -3), 'Unicode name')
                    size = S(-1)
                    rc = api.attr3(st, 1, 1011, None, 0, C.byref(size), None)
                    api.expect_state(st, rc, '22018')
                    require(api.rows(st, 1) == [('42',)], 'Conversion error changed result')
            if shifted:
                with api.handle(3, db) as st:
                    for call in (api.exec, api.prepare):
                        malformed = b"SELECT '\x1b$"
                        api.expect_state(st, call(st, malformed, len(malformed)), '22018')
                # Leave the decoder shifted at EOF inside a harmless SQL comment.
                shifted_sql = api.encode('SELECT 7 -- ' + value)
                end_shift = b'\x1b(B' if code == 'ISO-2022-JP' else b'\x0f'
                require(shifted_sql.endswith(end_shift), 'Unexpected test vector')
                with api.handle(3, db) as st:
                    api.ok(api.exec(st, shifted_sql, len(shifted_sql)-len(end_shift)), 'Shifted EOF')
                    require(api.rows(st, 1) == [('7',)], 'Wrong result before shift reset')
                require(result(api, db, 'SELECT 42') == ['42'], 'State leaked between statements')
        if shifted:
            before = full.index(value.encode())
            start = len(convert(code, 'UTF-8', full[:before]))
            end = len(convert(code, 'UTF-8', full[:before+len(value.encode())]))
            for cap in (1, *range(start, end+4), length):
                with connect(api, env, text, cap, '01004') as (_, part, n):
                    decoded = convert('UTF-8', code, part)
                    require(n == length and full.startswith(decoded), f'Wrong prefix at {cap}')
                    require(not part or convert(code, 'UTF-8', decoded) == part, f'Missing shift at {cap}')
                    next_char = full[len(decoded):].decode()[:1].encode()
                    require(len(convert(code, 'UTF-8', decoded+next_char)) >= cap,
                            f'Premature truncation at {cap}')
        if code != 'UTF-8' and code != 'GB18030':
            (folder/'wide.dsn').write_text(f'[ODBC]\nDriver=Cis\nDatabase={folder}/🔌.db\n',
                                           encoding='utf-8')
            with connect(api, env, f'FILEDSN={folder}/wide.dsn;', state='01004') as (db, raw, n):
                require(not raw and n == -4 and result(api, db, 'SELECT 1') == ['1'],
                        'Lossy substitution or closed connection')
    print('PASS', code, 'SQLConnect, SQLDriverConnect, execute, prepare and identifier lengths', flush=True)


def profiles(lib, folder):
    for _, code, value in (*LOCALES, ('', 'UTF-8', '🔌'), ('', 'ISO-2022-JP', '日本'),
                           ('', 'ISO-2022-KR', '한글'), ('', 'ISO-2022-CN', '中文'),
                           ('', 'unknown', '')):
        profile(lib, folder, code, value)
    os.environ.pop('CIS_ODBC_CHARSET')



def write_loop(lib, mode, text, start):
    with environment(lib, mode) as (api, env):
        start.wait(15)
        for _ in range(16):
            with connect(api, env, text):
                pass


def writers(lib, folder):
    import multiprocessing
    root = folder/'shared'
    root.mkdir()
    path = root/'共通.dsn'
    initial = b'\xef\xbb\xbf[Other]\r\nKeep=yes\r\n[ODBC]\nOld=1\n[Last]\nKeep=again'
    preserved = b'\xef\xbb\xbf[Other]\r\nKeep=yes\r\n[Last]\nKeep=again\n[ODBC]\n'
    path.write_bytes(initial)
    texts = [f'SAVEFILE={path};DRIVER=Cis;Database={folder}/{i}.db;StepAPI={i%2};PWD=example;'
             for i in range(4)]
    snapshots = set()
    with environment(lib, 'A') as (api, env):
        # Holding a separate open file description forces the bounded failure path.
        lock = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
            before = time.monotonic()
            with connect(api, env, texts[0], state='01S08') as (db, _, _):
                require(result(api, db, 'SELECT 42') == ['42'], 'Lock timeout lost connection')
            require(time.monotonic() - before < 8 and path.read_bytes() == initial, 'Lock timeout')
        finally:
            os.close(lock)
        for i, text in enumerate(texts):
            with connect(api, env, text):
                data = path.read_bytes()
                require(data.startswith(preserved) and data.count(b'[ODBC]') == 1, 'Unrelated section')
                require(f'Database={folder}/{i}.db\n'.encode() in data and b'example' not in data,
                        'Invalid saved attributes')
                snapshots.add(data)
        link = root/'alias.dsn'
        link.symlink_to(path)
        with connect(api, env, texts[0].replace(str(path), str(link)), state='01S08'):
            require(link.is_symlink() and path.read_bytes() == data, 'Replaced a link')
        link.unlink()
        large = b'[Other]\n;' + b'x' * 98280
        path.write_bytes(large)
        with connect(api, env, texts[0], state='01S08'):
            require(path.read_bytes() == large, 'Published oversized file')
        path.write_bytes(data)
    ctx = multiprocessing.get_context('fork')
    start = ctx.Barrier(5)
    children = [ctx.Process(target=write_loop, args=(lib, mode, text, start))
                for mode, text in zip('AWAW', texts)]
    for child in children:
        child.start()
    try:
        start.wait(15)
        deadline = time.monotonic() + 30
        while any(child.is_alive() for child in children):
            require(path.read_bytes() in snapshots, 'Torn DSN or modified unrelated section')
            require(time.monotonic() < deadline, 'Stalled writers')
            time.sleep(0.001)
    finally:
        for child in children:
            if child.is_alive():
                child.terminate()
            child.join()
    require(all(child.exitcode == 0 for child in children), 'SAVEFILE worker failed')
    require(path.read_bytes() in snapshots and list(root.iterdir()) == [path], 'Incomplete publication')
    print('PASS SAVEFILE A/W, timeout, symlink, size, four processes x 16 writes', flush=True)



def dialogs(package, folder):
    flags = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'Qt5Widgets', 'Qt5Test'],
                                    text=True).split()
    source = Path(__file__).with_name('unixodbc_prompt_qt.cpp')
    subprocess.run(['g++', '-std=c++17', '-O2', '-fPIC', '-Wall', '-Wextra', '-Werror', '-shared',
                    source, '-o', folder/'libcisPromptTest.so', *flags], check=True)
    # The loader reads its search path at process startup.
    subprocess.run([sys.executable, '-B', __file__, '--linux', package, '--qt-worker'],
                   env=dict(os.environ, LD_LIBRARY_PATH=str(folder), QT_QPA_PLATFORM='offscreen',
                            XDG_RUNTIME_DIR=str(folder)), timeout=60, check=True)


def qt_worker(lib, folder):
    plugin = C.CDLL('libcisPromptTest.so')
    plugin.cis_dialog_owner.restype = P
    name = '選択🔌'
    (folder/'odbc.ini').write_text(''.join(
        f'[{dsn}]\nDriver=Cis\nDatabase={folder}/{dsn}.db\nNoCreat=1\n' for dsn in ('DEFAULT', name)),
        encoding='utf-8')
    for dsn in ('DEFAULT', name):
        (folder/f'{dsn}.db').touch()
    path = folder/'chosen.dsn'
    path.write_text(f'[ODBC]\nDriver=Cis\nDatabase={folder}/{name}.db\nNoCreat=1\n', encoding='utf-8')
    for mode in ('A', 'W'):
        with environment(lib, mode) as (api, env), api.handle(2, env) as db:
            def request(completion, text, expected, missing=False, selected=name):
                out, length = C.create_string_buffer(8192), S(-1)
                data = api.encode(text)
                rc = api.connect(db, plugin.cis_dialog_owner(missing), data + api.encode('DSN=DEFAULT;'),
                                 len(data)//api.unit, out, 4096, C.byref(length), completion)
                try:
                    if isinstance(expected, str):
                        api.expect_state(db, rc, expected, kind=2)
                    else:
                        require(rc == expected, f'Prompt {mode} expected {expected}, got {rc}')
                    if rc in (0, 1):
                        value = out.raw[:length.value*api.unit].decode(api.encoding)
                        require(f'Database={folder}/{selected}.db;' in value and 'StepAPI=1;' in value,
                                'Wrong DSN or lost caller attributes')
                        require(result(api, db, 'SELECT 42') == ['42'], 'Closed connection')
                finally:
                    if rc in (0, 1):
                        api.ok(api.disconnect(db), 'Disconnect')

            text = 'StepAPI=1;'
            request(2, text, 100, missing=True)
            os.environ.update(CIS_TEST_DSN=name, CIS_TEST_CANCEL='1')
            request(2, text, 100)
            os.environ.pop('CIS_TEST_CANCEL')
            os.environ['CIS_TEST_DSN'] = ''
            for completion in (1, 2, 3):
                request(completion, text, 0, selected='DEFAULT')
            for selection, completion, expected in (
                    ('DSN=DEFAULT;DSN=DEFAULT;', 2, 'IM012'),
                    ('DSN=DEFAULT;DRIVER=Cis;', 1, 'IM012'), (name, 2, 0),
                    (f'DSN={name};', 1, 0), (f'FILEDSN={path};', 3, 0)):
                os.environ['CIS_TEST_DSN'] = selection
                request(completion, text, expected)
            request(0, f'DSN={name};' + text, 0)
            save = folder/f'{mode}.dsn'
            explicit = f'SAVEFILE={save};DRIVER=Cis;Database={folder}/{name}.db;' + text
            request(1, explicit, 0)
            save.write_bytes(b'[Other]\nKeep=yes\n')
            request(1, explicit, '01S08')
            require(save.read_bytes() == b'[Other]\nKeep=yes\n', 'Unconfirmed overwrite')
            require(plugin.cis_dialog_count(int(mode == 'W')) == 9, 'Unexpected Qt dialog count')
        print('PASS Qt offscreen', mode, 'cancel, invalid selection, DSN, FILEDSN and SAVEFILE')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', required=True, type=Path)
    for name in ('profiles', 'writers', 'dialogs'):
        parser.add_argument('--' + name, action='store_true')
    parser.add_argument('--qt-worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    package = args.linux.resolve()
    driver, = package.glob('sqlite3odbc-cis-*.so')
    with tempfile.TemporaryDirectory(prefix='cis-runtime-') as temp:
        folder = Path(temp)
        os.environ.pop('CIS_ODBC_CHARSET', None)
        os.environ.update(HOME=temp, ODBCSYSINI=temp, ODBCINI=str(folder/'odbc.ini'),
                          ODBCINSTINI='odbcinst.ini')
        (folder/'odbcinst.ini').write_text(f'[ODBC]\nPooling=No\n[Cis]\nDriver={driver}\n')
        lib = C.CDLL(str(package/'libodbc.so.2'))
        if args.qt_worker:
            return qt_worker(lib, folder)
        if args.profiles or not (args.writers or args.dialogs):
            profiles(lib, folder)
        if args.writers:
            writers(lib, folder)
        if args.dialogs:
            dialogs(package, folder)


if __name__ == '__main__':
    main()
