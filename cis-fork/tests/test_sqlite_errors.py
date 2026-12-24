"""Check SQLite constraint details, UTF-8 syntax offsets and statement reuse."""
import argparse
from contextlib import closing, redirect_stderr, redirect_stdout
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys
import traceback

from test_windows_diagnostics import (API, DRIVER, I, L, P, S, U, SQL_DIAG_MESSAGE_TEXT,
                                      SQL_ERROR, SQL_INFO, SQL_NO_DATA, SQL_SUCCESS, require)
from test_windows_trace import ROOT, verified_driver

WINDOWS = sys.platform == 'win32'
SYNTAX = "SELECT 'Ё', FROM t"
# Extended results from the independent SQLite 3.55.0 comparison in AUDIT-0.3.0.md.
CASES = (
    ('primary', "INSERT INTO t VALUES(1,'b',2,NULL)", 1555, 'UNIQUE constraint failed: t.id'),
    ('unique', "INSERT INTO t VALUES(2,'a',2,NULL)", 2067, 'UNIQUE constraint failed: t.u'),
    ('not-null', "INSERT INTO t VALUES(2,NULL,2,NULL)", 1299, 'NOT NULL constraint failed: t.u'),
    ('check', "INSERT INTO t VALUES(2,'b',0,NULL)", 275, 'CHECK constraint failed: x>0'),
    ('foreign', "INSERT INTO t VALUES(2,'b',1,8)", 787, 'FOREIGN KEY constraint failed'),
    ('datatype', "INSERT INTO t VALUES(2,'b','other',NULL)", 3091,
     'cannot store TEXT value in INT column t.x'),
    ('syntax', SYNTAX, 1, 'near "FROM": syntax error'),
)


def sql_buffer(api, sql):
    if api.mode == 'W':
        return api.text(sql)
    encoding = 'mbcs' if WINDOWS else 'utf-8'
    raw = sql.encode(encoding)
    require(raw.decode(encoding) == sql, f'Cannot represent test input in {encoding}')
    return C.create_string_buffer(raw)


def scalar(api, dbc, sql, expected):
    with api.handle(3, dbc) as st:
        api.ok(api.exec(st, sql_buffer(api, sql), -3), sql)
        api.ok(api.fetch(st), 'fetch')
        value, size = I(), L()
        api.ok(api.getdata(st, 1, 4, C.byref(value), C.sizeof(value), C.byref(size)), 'SQL_C_LONG')
        require(size.value == C.sizeof(value) and value.value == expected,
                f'{sql} returned {value.value} bytes={size.value}, expected {expected}')
        require(api.fetch(st) == SQL_NO_DATA, 'Unexpected extra row')


def check_database(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT * FROM t ORDER BY id').fetchall()
        require(rows == [(1, 'a', 1, None), (3, 'c', 3, None)], f'Persisted rows {rows}')
        require(db.execute('SELECT * FROM parent').fetchall() == [], 'Unexpected parent rows')
        require(db.execute('PRAGMA foreign_key_check').fetchall() == [], 'Broken foreign key')
        require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Integrity check failed')
        print('READBACK', path.name, rows, 'integrity ok')


def unix_short_field(api, st):
    """Inspect all three bytes, including a missing NUL, without decoding the buffer."""
    buf = C.create_string_buffer(b'\xa5' * 19, 19)
    size = S(-1)
    rc = api.diagfield(3, st, 1, SQL_DIAG_MESSAGE_TEXT, buf, 3, C.byref(size))
    require(buf.raw[3:] == b'\xa5' * 16, 'ANSI field guard changed')
    return rc, buf.raw[:3], size.value


def report_unix_fields(api, st):
    """Compare the raw short ANSI result with W on the same statement after a failure."""
    peer = API(C.CDLL('libodbc.so.2'), 'W', False)
    print('unixODBC fields', 'A/3', unix_short_field(api, st),
          'A/NULL', api.field(3, st, SQL_DIAG_MESSAGE_TEXT, cap=0, null=True),
          'W/6', peer.field(3, st, SQL_DIAG_MESSAGE_TEXT, cap=6),
          'W/NULL', peer.field(3, st, SQL_DIAG_MESSAGE_TEXT, cap=0, null=True))


class UnixAnsiAPI(API):
    """Explicit Linux acceptance for the manager's paired ANSI field deviations."""

    def check_message_buffers(self, typ, h, full):
        rc, state, native, msg, length = full
        peer = self.wide_peer
        require(sys.platform == 'linux' and not self.direct and self.mode == 'A' and typ == 3
                and peer.mode == 'W' and not peer.direct, 'Expected unixODBC A/W statement')
        require(rc == SQL_SUCCESS and msg.isascii() and length == len(msg) and length > 3,
                f'Unexpected ANSI record {full!r}')
        null = self.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=0, null=True)
        short = unix_short_field(self, h)
        prefix = msg[:3].encode('ascii')
        if (null in ((SQL_SUCCESS, None, length), (SQL_INFO, None, length))
                and short == (SQL_INFO, prefix[:2] + b'\0', length)):
            return  # A conforming manager needs no exception.
        detail = f'{self.label} NULL/0={null!r} A/3={short!r}'
        require(null == (SQL_SUCCESS, None, 2*length) and short == (SQL_INFO, prefix, length),
                f'Unexpected unixODBC fields {detail}')
        # Validate the alternative ANSI record API and W on this same statement.
        # Common checks also cover SQLSTATE, native code, full field and retries.
        for cap in (1, 3, 5):
            require(self.rec(typ, h, cap=cap) == (SQL_INFO, state, native, msg[:cap-1], length),
                    f'Incorrect ANSI record at capacity {cap}')
        require(self.rec(typ, h, cap=length+1) == full, 'Incorrect ANSI record retry')
        require(peer.rec(typ, h) == full, 'Wide record differs on the same statement')
        for cap, expected in ((0, (SQL_SUCCESS, None, 2*length)),
                              (6, (SQL_INFO, msg[:2], 2*length)),
                              (2*(length+1), (SQL_SUCCESS, msg, 2*length))):
            result = peer.field(typ, h, SQL_DIAG_MESSAGE_TEXT, cap=cap, null=not cap)
            require(result == expected, f'Incorrect W field at capacity {cap}: {result!r}')
        self.ansi_field_reports.append(detail)
        print('unixODBC ANSI FIELD XFAIL', detail, flush=True)


def exercise(api, dbc, version, baseline):
    # Check the bytes that reached SQLite, including through the ANSI manager.
    scalar(api, dbc, "SELECT hex('Ё')='D081'", 1)
    scalar(api, dbc, 'PRAGMA foreign_keys', 1)
    differences = []
    with api.handle(3, dbc) as st:
        def execute(sql):
            api.ok(api.exec(st, sql_buffer(api, sql), -3), sql)

        execute('CREATE TABLE parent(id INTEGER PRIMARY KEY)')
        execute('CREATE TABLE t(id INTEGER PRIMARY KEY,u TEXT UNIQUE NOT NULL,'
                'x INT CHECK(x>0),ref INT REFERENCES parent) STRICT')
        execute("INSERT INTO t VALUES(1,'a',1,NULL)")
        for name, sql, extended, fragment in CASES:
            execute('BEGIN')
            api.label = f'{api.mode} ODBC{version} {name}'
            print('CASE', name, flush=True)
            require(api.exec(st, sql_buffer(api, sql), -3) == SQL_ERROR, 'Expected SQL_ERROR')
            full = api.rec(3, st)
            rc, state, native, message, length = full
            api.ok(rc, 'SQLGetDiagRec')
            print('RECORD', name, state, native, length, repr(message))
            require(api.number(3, st) == 1, 'Unexpected extra diagnostic')
            syntax = sql == SYNTAX
            expected_state = ('S1000' if version == 2 else 'HY000') if syntax else '23000'
            require((state, native) == (expected_state, extended & 255), 'SQLSTATE or native changed')
            if api.direct:
                # SQL_DIAG_ROW_NUMBER and SQL_DIAG_COLUMN_NUMBER identify bindings.
                for ident, value in ((-1248, L()), (-1247, I())):
                    api.ok(api.diagfield(3, st, 1, ident, C.byref(value), 0, None), 'location')
                    require(value.value == -1, f'Unexpected location {ident}={value.value}')
            # Keep collecting exact retries and rollback evidence on a short-buffer
            # failure. Every failed buffer check still fails this configuration.
            try:
                require(api.check_record(3, st, fragment) == full, 'Record changed')
            except AssertionError as exc:
                print('BUFFER FAILURE', name, str(exc))
                differences.append((name, str(exc)))
                if not WINDOWS and not api.direct and api.mode == 'A':
                    report_unix_fields(api, st)
            require(api.rec(3, st, cap=length + 1) == full, 'Record retry changed')
            field = api.field(3, st, SQL_DIAG_MESSAGE_TEXT, cap=(length + 1) * api.unit)
            require(field == (SQL_SUCCESS, message, length * api.unit), f'Field retry {field!r}')
            expected = f'{fragment} ({native})'
            if not baseline:
                offset = sql.encode('utf-8').index(b'FROM') if syntax else None
                expected += (f' [SQL byte offset {offset}]' if syntax else
                             f' [SQLite extended code {extended}]')
            if message != expected:
                print('MISMATCH', name, 'expected', repr(expected))
                differences.append(name)
            execute("INSERT INTO t VALUES(2,'b',2,NULL)")
            require(api.number(3, st) == 0 and api.rec(3, st)[0] == SQL_NO_DATA,
                    'Stale diagnostic after retry')
            scalar(api, dbc, "SELECT count(*) FROM t WHERE id=2 AND u='b' AND x=2", 1)
            execute('ROLLBACK')
            scalar(api, dbc, 'SELECT count(*) FROM t', 1)
        execute("INSERT INTO t VALUES(3,'c',3,NULL)")
    return differences


def direct_controls(api, lib, dbc, path, version, step):
    """Check diagnostic origin and transactions without manager state transitions."""
    def fn(name, *args):
        f = getattr(lib, name)
        f.argtypes, f.restype = args, S
        return f

    more = fn('SQLMoreResults', P)
    prepare = fn('SQLPrepareW', P, P, I)
    execute = fn('SQLExecute', P)
    attr = fn('SQLSetConnectAttrW', P, I, P, I)
    end = fn('SQLEndTran', S, P, S)
    generic = 'S1000' if version == 2 else 'HY000'

    def sql(st, text):
        return api.exec(st, api.text(text), -3)

    def failed(handle, rc, native, suffix, state=generic, kind=3):
        require(rc == SQL_ERROR, f'Expected {suffix!r}, got rc={rc}')
        actual = api.rec(kind, handle)
        print('CONTROL', actual)
        require(actual[:3] == (SQL_SUCCESS, state, native)
                and actual[3].endswith(suffix), f'Expected {suffix!r}, got {actual!r}')

    with api.handle(3, dbc) as st:
        # SQLPrepare sees SQLite syntax errors in queries. INSERT is compiled at execution.
        syntax = ' [SQL byte offset 13]'
        failed(st, prepare(st, api.text(SYNTAX), -3), 1, syntax)
        failed(st, prepare(st, api.text('SELECT :arg'), -3), 1, 'parameter marker count incorrect')
        dml = "INSERT INTO t VALUES('Ё', FROM t)"
        api.ok(prepare(st, api.text(dml), -3), 'prepare deferred SQL')
        failed(st, execute(st), 1, f" [SQL byte offset {dml.encode().index(b'FROM')}]")
        escaped = 'SELECT {fn abs(1)}, FROM t'
        translated = 'SELECT  abs(1), FROM t'
        failed(st, sql(st, escaped), 1, f" [translated SQL byte offset {translated.index('FROM')}]")
        batch = 'UPDATE t SET x=x; UPDATE t SET x=x; ' + SYNTAX
        api.ok(sql(st, batch), 'batch first result')
        api.ok(more(st), 'batch second result')
        failed(st, more(st), 1, ' [statement 3]' + syntax)
        failed(st, sql(st, SYNTAX), 1, syntax)
        require('[statement' not in api.rec(3, st)[3], 'Stale batch ordinal')
        # The deferred FK is checked by SQLite at commit, on the connection handle.
        api.ok(sql(st, 'CREATE TABLE child(k INT REFERENCES parent DEFERRABLE INITIALLY DEFERRED)'),
               'create deferred FK')
        api.ok(attr(dbc, 102, P(0), 0), 'autocommit off')
        try:
            api.ok(sql(st, 'INSERT INTO child VALUES(7)'), 'deferred foreign key')
            failed(dbc, end(2, dbc, 0), 19, ' [SQLite extended code 787]', kind=2)
        finally:
            api.ok(end(2, dbc, 1), 'rollback after failed commit')
            api.ok(attr(dbc, 102, P(1), 0), 'autocommit on')
        scalar(api, dbc, 'SELECT count(*) FROM child', 0)

        # Hold an old WAL snapshot and commit from an independent SQLite connection.
        api.ok(sql(st, 'BEGIN'), 'begin snapshot')
        try:
            scalar(api, dbc, 'SELECT count(*) FROM t', 2)
            with closing(sqlite3.connect(path, timeout=1)) as other:
                other.execute('INSERT INTO parent VALUES(9)')
                other.commit()
            failed(st, sql(st, 'INSERT INTO parent VALUES(10)'), 5, ' [SQLite extended code 517]')
        finally:
            api.ok(sql(st, 'ROLLBACK'), 'release snapshot')
        scalar(api, dbc, 'SELECT count(*) FROM parent WHERE id=9', 1)
        api.ok(sql(st, 'DELETE FROM parent'), 'remove peer row')
    print('PASS prepare, translated SQL, batch, failed commit and WAL snapshot')

    stmt_attr = fn('SQLSetStmtAttrW', P, I, P, I)
    bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
    param = fn('SQLParamData', P, P)
    put = fn('SQLPutData', P, P, L)
    primary = ' [SQLite extended code 1555]'
    with api.handle(3, dbc) as st:
        values, sizes = (I * 2)(4, 4), (L * 2)(4, 4)
        api.ok(sql(st, 'BEGIN'), 'begin array')
        try:
            api.ok(stmt_attr(st, 22, P(2), 0), 'array size')
            api.ok(bind(st, 1, 1, 4, 4, 10, 0, values, 4, sizes), 'bind array')
            failed(st, sql(st, 'INSERT INTO parent VALUES(?)'), 19, primary, '23000')
            for ident, value, expected in ((-1248, L(), 2), (-1247, I(), -2)):
                api.ok(api.diagfield(3, st, 1, ident, C.byref(value), 0, None), 'array location')
                require(value.value == expected, f'Array location {ident}={value.value}')
            scalar(api, dbc, 'SELECT count(*) FROM parent WHERE id=4', 1)
        finally:
            with api.handle(3, dbc) as rollback:
                api.ok(api.exec(rollback, api.text('ROLLBACK'), -3), 'rollback array')

    with api.handle(3, dbc) as st:
        token, data, length = P(), I(1), L(-2)
        api.ok(prepare(st, api.text("INSERT INTO t VALUES(?,'d',2,NULL)"), -3), 'prepare DAE')
        api.ok(bind(st, 1, 1, 4, 4, 10, 0, P(71), 4, C.byref(length)), 'bind DAE')
        require(execute(st) == 99 and param(st, C.byref(token)) == 99 and token.value == 71,
                'Expected deferred parameter')
        api.ok(put(st, C.byref(data), 4), 'send duplicate key')
        failed(st, param(st, C.byref(token)), 19, primary, '23000')

    column = fn('SQLBindCol', P, U, S, P, L, P)
    position = fn('SQLSetPos', P, C.c_size_t, U, U)
    bulk = fn('SQLBulkOperations', P, S)
    # ODBC 2 substitutes fixed bookmarks. Updates by bookmark require variable ones.
    for bookmark in ((False,) if version == 2 else (False, True)):
        with api.handle(3, dbc) as st:
            api.ok(stmt_attr(st, 6, P(3), 0), 'static cursor')
            api.ok(stmt_attr(st, 7, P(4), 0), 'SQL_CONCUR_VALUES')
            if bookmark:
                key, size = C.c_int64(), L()
                api.ok(stmt_attr(st, 12, P(2), 0), 'variable bookmarks')
                api.ok(column(st, 0, -2, C.byref(key), 8, C.byref(size)), 'bind bookmark')
            x, length = I(), L()
            api.ok(column(st, 1, 4, C.byref(x), 4, C.byref(length)), 'bind x')
            api.ok(sql(st, 'SELECT x,id FROM t ORDER BY id'), 'open cursor')
            api.ok(api.fetch(st), 'fetch first')
            require(x.value == 1, 'Expected original x')
            x.value = 0
            failed(st, bulk(st, 5) if bookmark else position(st, 1, 2, 0),
                   19, ' [SQLite extended code 275]', '23000')
    print('PASS array attribution, deferred input, positioned update, bulk', version != 2)
    with api.handle(3, dbc) as st:
        rc = sql(st, 'SELECT abs(-9223372036854775808)')
        print('Overflow execute result', rc)
        if step:
            api.ok(rc, 'open streaming cursor')
            rc = api.fetch(st)
        failed(st, rc, 1, 'integer overflow (1)')


def readonly(api, env, cs):
    with api.handle(2, env) as dbc:
        api.ok(api.connect(dbc, None, api.text(cs + 'ReadOnly=1;'), -3, None, 0, None, 0),
               'read-only connection')
        try:
            with api.handle(3, dbc) as st:
                require(api.exec(st, api.text('DELETE FROM t'), -3) == SQL_ERROR, 'Read-only write')
                record = api.rec(3, st)
                print('READ ONLY', record)
                require(record[:3] == (SQL_SUCCESS, '25006', 8) and record[3] == 'attempt to write a readonly database (8)',
                        f'Unexpected read-only result {record!r}')
        finally:
            api.ok(api.disconnect(dbc), 'disconnect read-only')


def group(api, lib, driver, version, step, path, baseline):
    cs = f'DRIVER={{{driver}}};Database={path};OEMCP=0;StepAPI={step};FKSupport=1;'
    controls = api.direct and not baseline
    if controls:
        cs += 'MultiStatements=1;JournalMode=WAL;Timeout=500;'
    with api.handle(1) as env:
        api.ok(api.setenv(env, 200, P(version), 0), 'ODBC version')
        with api.handle(2, env) as dbc:
            out, size = C.create_string_buffer(4096 * api.unit), S()
            api.ok(api.connect(dbc, None, sql_buffer(api, cs), -3, out, 4096, C.byref(size), 0), 'connect')
            try:
                require(f'StepAPI={step}' in api.decode(out.raw).split(';'), 'StepAPI readback')
                if not api.direct and version == 3 and not step:
                    buf, n = C.create_string_buffer(128), S()
                    api.ok(api.info(dbc, 171, buf, len(buf), C.byref(n)), 'SQL_DM_VER')
                    print('SQL_DM_VER', api.decode(buf.raw))
                differences = exercise(api, dbc, version, baseline)
                if controls:
                    direct_controls(api, lib, dbc, path, version, step)
            finally:
                api.ok(api.disconnect(dbc), 'disconnect')
        if controls:
            readonly(api, env, cs)
    check_database(path)
    require(not differences, f'Diagnostic mismatches: {differences}')


def run(args, folder):
    if WINDOWS:
        require(C.sizeof(P) == 8, 'Use 64-bit Python')
        print('Windows build', sys.getwindowsversion().build, 'ACP', C.WinDLL('kernel32').GetACP())
        dll = verified_driver(args.package)
        driver, direct, manager = DRIVER, C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
    else:
        dll = args.library.resolve(strict=True)
        driver, direct = dll, C.CDLL(str(dll))
        manager = C.CDLL('libodbc.so.2') if args.unixodbc else None
    digest = sha256(dll.read_bytes()).hexdigest()
    print('Driver SHA256', digest, 'baseline', args.baseline)
    reports, failures = [], []
    compat = not WINDOWS and args.allow_unixodbc_ansi_field
    if compat:
        print('Explicit unixODBC ANSI field compatibility mode')
    count = 0
    routes = [('direct-W', direct)]
    if manager is not None:
        routes.extend([('manager-W', manager), ('manager-A', manager)])
    for route, lib in routes:
        peer = API(manager, 'W', False) if (WINDOWS or compat) and route == 'manager-A' else None
        client = UnixAnsiAPI if compat and route == 'manager-A' else API
        api = client(lib, route[-1], lib is direct, wide_peer=peer, ansi_field_reports=reports)
        for version in (2, 3, 380):
            for step in (0, 1):
                label = f'{route}-{version}-step{step}'
                print('START', label, flush=True)
                try:
                    group(api, lib, driver, version, step, folder / (label + '.db'), args.baseline)
                except Exception:
                    traceback.print_exc()
                    failures.append(label)
                else:
                    count += len(CASES)
                    print('PASS', label, flush=True)
    if WINDOWS:
        require(verified_driver(args.package) == dll, 'Driver registration changed')
    require(sha256(dll.read_bytes()).hexdigest() == digest, 'Driver changed during run')
    print('unixODBC ANSI field XFAIL' if compat else 'ANSI FIELD-LENGTH XFAIL', len(reports))
    print('Diagnostic cases passed in complete groups', count, 'failed groups', failures)
    require(not failures, f'Failed groups: {failures}')
    require(count == (126 if manager is not None else 42), f'Incomplete coverage: {count}')
    if compat:
        require(len(reports) in (0, 42), f'Partial unixODBC deviation count {len(reports)}')
        return f'PASS SQLite error details {count} cases, unixODBC ANSI field XFAIL {len(reports)}'
    require(not reports or (WINDOWS and args.allow_dm_ansi_field_length), 'ANSI field length differences')
    mode = 'baseline' if args.baseline else 'details'
    return f'PASS SQLite error {mode} {count} cases, ANSI field length XFAIL {len(reports)}'


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=WINDOWS)
    if WINDOWS:
        parser.add_argument('--package', required=True)
        parser.add_argument('--allow-dm-ansi-field-length', action='store_true',
                            help='Report the known Windows manager ANSI length signature separately')
    else:
        parser.add_argument('--library', required=True, type=Path)
        parser.add_argument('--unixodbc', action='store_true', help='Also check unixODBC W and A')
        parser.add_argument('--allow-unixodbc-ansi-field', action='store_true',
                            help='Accept only the documented Linux ANSI message field deviation')
    parser.add_argument('--baseline', action='store_true', help='Require the original 0.3.0 messages')
    args = parser.parse_args()
    if not WINDOWS and args.allow_unixodbc_ansi_field and (
            sys.platform != 'linux' or not args.unixodbc or args.baseline):
        parser.error('--allow-unixodbc-ansi-field requires Linux and --unixodbc without --baseline')
    folder = ROOT / 'logs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    folder.mkdir(parents=True)
    path = folder / 'sqlite-errors.log'
    print('Log', path, flush=True)
    with path.open('x', encoding='utf-8', buffering=1) as stream:
        with redirect_stdout(stream), redirect_stderr(stream):
            try:
                result = run(args, folder)
            except Exception:
                traceback.print_exc()
                result = 'FAIL SQLite error diagnostics'
            print(result)
    print(result)
    return int(result.startswith('FAIL'))


if __name__ == '__main__':
    sys.exit(main())
