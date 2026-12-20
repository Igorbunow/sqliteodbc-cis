"""Exercise Capture-style DSN changes with a live reader and disposable component files."""
import argparse
from contextlib import closing, contextmanager
import ctypes as C
from hashlib import sha256
from itertools import product
from pathlib import Path
import sqlite3
import sys
import tempfile
import traceback

from test_windows_odbc import DRIVER, ODBC, ODBC_INST, I, L, P, S, UL, require, textbuf, user_dsn
from test_windows_unicode_preview import setting

MIN_ID, MAX_ID, NEW_ID = -(1 << 63), (1 << 63) - 1, (1 << 53) + 1
# The first three settings must all be enabled to ignore a replayed ReadOnly=1.
POLICIES = {
    'editable': {},
    'keep-path': {'ForceDSNDatabase': 0},
    'honor-mode': {'AdvisoryAccessMode': 0},
    'honor-string': {'IgnoreConnectionReadOnly': 0},
    'stored-ro': {'ReadOnly': 1},
    'preview': {'UnicodeSearch': 1},
}


def create(path, part, value):
    with path.open('xb'):
        pass
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE Parts(PartNumber TEXT PRIMARY KEY, Integer64 BIGINT, Rating TEXT)')
        db.execute("INSERT INTO Parts VALUES(?, ?, '10k')", (part, value))


def verify_file(path, part, value, edited=False):
    expected = [(part, value, '22k' if edited else '10k', 'integer')]
    if edited:
        expected.append(('NEW', NEW_ID, '33k', 'integer'))
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT *, typeof(Integer64) FROM Parts ORDER BY PartNumber').fetchall()
        require(rows == expected, f'{path.name}: got {rows!r}, expected {expected!r}')
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], f'{path.name} integrity')


@contextmanager
def connected(o, h, mode, *, dsn=None, connection=None):
    if connection is None:
        rc = o.connect[mode](h, textbuf(dsn, mode), -3, None, 0, None, 0)
        out = None
    else:
        out = C.create_unicode_buffer(4096) if mode == 'W' else C.create_string_buffer(4096)
        size = S()
        rc = o.driverconnect[mode](h, None, textbuf(connection, mode), -3,
                                   out, len(out), C.byref(size), 0)
    o.ok(rc, 2, h, 'Connect ' + mode, (0, 1))
    try:
        result = None
        if out is not None:
            result = out.value if mode == 'W' else out.value.decode('cp1251')
            require(len(result) == size.value, 'Incomplete connection string')
            require('bigintastext=' not in result.lower(), 'Cached inherited BigIntAsText')
        yield result
    finally:
        o.ok(o.disconnect(h), 2, h, 'Disconnect')


def inspect(o, h, mode, version, part, as_text, readonly):
    flag, access = C.create_string_buffer(8), I(-1)
    o.ok(o.info['A'](h, 25, flag, len(flag), None), 2, h, 'SQL_DATA_SOURCE_READ_ONLY')
    o.ok(o.getattr(h, 101, C.byref(access), C.sizeof(access), None), 2, h, 'SQL_ATTR_ACCESS_MODE')
    require((flag.value, access.value) == (b'Y' if readonly else b'N', int(readonly)),
            f'Expected readonly={readonly}, got {flag.value!r}/{access.value}')
    o.value(h, "SELECT PartNumber FROM Parts WHERE PartNumber <> 'NEW'", part.encode(), mode=mode)
    expected = (12, 20) if as_text else (-5, 19)
    with o.handle(3, h) as st:
        o.ok(o.columns[mode](st, None, 0, None, 0, textbuf('Parts', mode), -3,
                             textbuf('Integer64', mode), -3), 3, st, 'SQLColumns')
        o.ok(o.fetch(st), 3, st, 'Catalog row')
        for col, want in zip((5, 7), expected):
            val, n = I(), L()
            o.ok(o.get(st, col, 4, C.byref(val), 4, C.byref(n)), 3, st, 'Catalog value')
            require(n.value == 4 and val.value == want, f'SQLColumns {col}: {val.value} != {want}')
        require(o.fetch(st) == 100, 'Extra column')
    sql = "SELECT Integer64 FROM Parts WHERE PartNumber <> 'NEW'"
    number = MIN_ID if part == 'A' else MAX_ID
    with o.handle(3, h) as st:
        o.exec(st, sql, mode)
        typ, size = S(), UL()
        name = C.create_string_buffer(128)
        o.ok(o.describe[mode](st, 1, name, 64, C.byref(S()), C.byref(typ), C.byref(size),
                              C.byref(S()), C.byref(S())), 3, st, 'SQLDescribeCol')
        require((typ.value, size.value) == expected,
                f'SQLDescribeCol {typ.value}/{size.value}, expected {expected!r}')
        o.data(st, 1, 1, str(number).encode(), binding=True)
        require(o.fetch(st) == 100, 'Extra BIGINT row')
    if version != 2:
        o.value(h, sql, number.to_bytes(8, 'little', signed=True), ctype=-25, mode=mode)


def reject_write(o, h, mode, preview):
    statuses = []
    for sql in ("UPDATE Parts SET Rating='bad'", "INSERT INTO Parts VALUES('BAD',0,'bad')"):
        with o.handle(3, h) as st:
            rc = o.direct[mode](st, textbuf(sql, mode), -3)
            diag = o.diagnostics(3, st) if rc == -1 else []
            require(rc == -1 and diag, f'Expected rejected {sql}, rc={rc}')
            state, native, message = diag[0]
            if preview:
                require((native & 255) == 23 or 'not authorized' in message.lower(), repr(diag))
            else:
                require(state == '25006' or (native & 255) == 8, repr(diag))
            statuses.append(f'{state}/{native}')
    return ','.join(statuses)


def edit(o, h, mode, as_text, path):
    o.ok(o.setattr(h, 102, P(0), 0), 2, h, 'Autocommit off')
    try:
        for rollback in (1, 0):
            with o.handle(3, h) as st:
                o.exec(st, "UPDATE Parts SET Rating='22k' WHERE PartNumber='B'", mode)
            with o.handle(3, h) as st:
                sql = "INSERT INTO Parts VALUES('NEW', ?, '33k')"
                o.ok(o.prepare[mode](st, textbuf(sql, mode), -3), 3, st, 'Prepare insert')
                if as_text:
                    data = C.create_string_buffer(str(NEW_ID).encode())
                    ctype, sqltype, width, length = 1, 12, 20, L(len(data.value))
                else:
                    data = C.c_int64(NEW_ID)
                    ctype, sqltype, width, length = -25, -5, 19, L(8)
                o.ok(o.param(st, 1, 1, ctype, sqltype, width, 0, C.byref(data), C.sizeof(data),
                             C.byref(length)), 3, st, 'Bind inserted integer')
                o.ok(o.execute(st), 3, st, 'Insert')
            o.value(h, "SELECT Rating FROM Parts WHERE PartNumber='B'", b'22k', mode=mode)
            o.value(h, "SELECT Integer64 FROM Parts WHERE PartNumber='NEW'", str(NEW_ID).encode(), mode=mode)
            verify_file(path, 'B', MAX_ID)
            o.ok(o.endtran(2, h, rollback), 2, h, 'Rollback' if rollback else 'Commit')
            verify_file(path, 'B', MAX_ID, edited=not rollback)
    except BaseException:
        o.endtran(2, h, 1)
        raise
    o.ok(o.setattr(h, 102, P(1), 0), 2, h, 'Autocommit on')


def scenario(reg, dll, o, env, version, modes, policy, as_text, folder):
    first, second = folder / 'База А;1.db', folder / 'База Б;2.db'
    create(first, 'A', MIN_ID)
    create(second, 'B', MAX_ID)
    before = sha256(first.read_bytes()).digest()
    source, target = modes
    editable = policy == 'editable'
    part = 'A' if policy == 'keep-path' else 'B'
    with user_dsn(reg, first, dll, 1, 1, 1) as dsn, o.handle(2, env) as reader, o.handle(2, env) as peer:
        setting(reg, dsn, 'BigIntAsText', 1 - as_text)
        o.ok(o.setattr(reader, 101, P(1), 0), 2, reader, 'Initial read-only hint')
        with connected(o, reader, source, connection=f'DSN={dsn};') as saved:
            require(str(first) in saved and 'ReadOnly=1;' in saved, 'Missing original path or ReadOnly')
            inspect(o, reader, source, version, 'A', not as_text, True)
            options = dict(Database=second, BigIntAsText=as_text, ReadOnly=0, UnicodeSearch=0,
                           ForceDSNDatabase=1, AdvisoryAccessMode=1, IgnoreConnectionReadOnly=1)
            options.update(POLICIES[policy])
            for field, value in options.items():
                setting(reg, dsn, field, value)
            with connected(o, peer, target, connection=saved) as completed:
                require(str(first if part == 'A' else second) in completed, 'Wrong replay path')
                require(f'ReadOnly={int(not editable)};' in completed, 'Wrong replay access')
                inspect(o, peer, target, version, part, as_text, not editable)
                if editable:
                    # ODBC 2 clients can use text input without a 64-bit C binding.
                    edit(o, peer, target, as_text or version == 2, second)
                    outcome = 'rollback+commit'
                else:
                    outcome = reject_write(o, peer, target, policy == 'preview')
            # The peer reuses its handle without the cached string. The reader stays open.
            with connected(o, peer, target, dsn=dsn):
                protected = policy in ('stored-ro', 'preview')
                inspect(o, peer, target, version, 'B', as_text, protected)
                if protected:
                    reject_write(o, peer, target, policy == 'preview')
                o.value(peer, 'SELECT count(*) FROM Parts', b'2' if editable else b'1', mode=target)
            inspect(o, reader, source, version, 'A', not as_text, True)
            original = reject_write(o, reader, source, False)
    require(sha256(first.read_bytes()).digest() == before, 'Original file changed')
    verify_file(first, 'A', MIN_ID)
    verify_file(second, 'B', MAX_ID, edited=editable)
    print(f'Verified original=A {original} replay={part} {outcome} fresh=B integrity=ok')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-dll-sha256', required=True)
    args = parser.parse_args()
    require(sys.platform == 'win32' and C.sizeof(P) == 8, 'Windows x64 Python required')
    import winreg
    require(C.WinDLL('kernel32').GetACP() == 1251, 'Expected Windows ACP 1251')
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, ODBC_INST + '\\' + DRIVER) as key:
        dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
    digest = sha256(dll.read_bytes()).hexdigest()
    print('DLL SHA256:', digest)
    require(digest == args.expected_dll_sha256, 'Installed DLL mismatch')
    o = ODBC()
    passed = failed = 0
    for version in (2, 3, 380):
        with o.handle(1) as env:
            o.ok(o.setenv(env, 200, P(version), 0), 1, env, 'ODBC version')
            for modes, policy, as_text in product(('AA', 'AW', 'WA', 'WW'), POLICIES, (0, 1)):
                label = f'ODBC{version} {modes} {policy} BigIntAsText={as_text}'
                try:
                    with tempfile.TemporaryDirectory(prefix='switch_', dir=Path.cwd()) as tmp:
                        scenario(winreg, dll, o, env, version, modes, policy, as_text, Path(tmp))
                except Exception as exc:
                    failed += 1
                    print('FAIL:', label, repr(exc), flush=True)
                    traceback.print_exc()
                else:
                    passed += 1
                    print('PASS:', label, flush=True)
    print(f'SUMMARY: {passed} PASS, {failed} FAIL')
    return int(bool(failed))


if __name__ == '__main__':
    sys.exit(main())
