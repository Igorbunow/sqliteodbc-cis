"""Legacy handles, environment options and transaction scope on private databases."""
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import traceback

P, S, U, I, L = C.c_void_p, C.c_short, C.c_ushort, C.c_int, C.c_ssize_t
ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def exercise(lib, driver, version, log, masks_only=False):
    def fn(name, *types):
        f = getattr(lib, name)
        f.argtypes, f.restype = types, S
        return f

    def ok(f, *args):
        rc = f(*args)
        require(rc in (0, 1), f'{f.__name__} rc={rc}')

    def wide(text):
        return C.create_string_buffer((text + '\0').encode('utf-16le'))

    alloc_env, free_env = fn('SQLAllocEnv', P), fn('SQLFreeEnv', P)
    alloc_db, free_db = fn('SQLAllocConnect', P, P), fn('SQLFreeConnect', P)
    alloc_st, free_st = fn('SQLAllocStmt', P, P), fn('SQLFreeStmt', P, U)
    get_env = fn('SQLGetEnvAttr', P, I, P, I, P)
    set_env = fn('SQLSetEnvAttr', P, I, P, I)
    transact = fn('SQLTransact', P, P, U)
    connect = fn('SQLDriverConnectW', P, P, P, S, P, S, P, U)
    disconnect = fn('SQLDisconnect', P)
    attr = fn('SQLSetConnectAttrW', P, I, P, I)
    execute = fn('SQLExecDirectW', P, P, I)
    fetch, data = fn('SQLFetch', P), fn('SQLGetData', P, U, S, P, L, P)
    env = P()
    dbs = []
    route = 'manager' if driver else 'direct'
    log('Start', route, version)
    def diagnostic(kind, handle, expected):
        diag = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
        state, msg = C.create_string_buffer(12), C.create_string_buffer(512)
        ok(diag, kind, handle, 1, state, None, msg, 256, None)
        actual = state.raw[:10].decode('utf-16le')
        require(actual == expected, f'{kind} expected {expected}, got {actual}')

    def command_header(st, code, label, rc=0):
        field = fn('SQLGetDiagFieldW', S, P, S, S, P, S, P)
        if driver:
            result = S(-99)
            ok(field, 3, st, 0, 1, C.byref(result), 0, None)
            if result.value != rc:
                log("Manager SQL_DIAG_RETURNCODE", label, result.value, "API returned", rc)
            if rc == -1:
                require(result.value == rc, "Manager error return code")
        number = (I * 2)(999, 4321)
        length = S(-1)
        buf = C.create_string_buffer(96)
        ok(field, 3, st, 0, 12, number, 0, None)
        require(list(number) == [code, 4321], f'{label} code {list(number)}')
        ok(field, 3, st, 0, 7, buf, len(buf), C.byref(length))
        raw = label.encode('utf-16le')
        require(length.value == len(raw) and buf.raw[:len(raw)+2] == raw + b'\0\0',
                f'{label} length {length.value}, got {buf.raw[:48]!r}')
        if not driver and label:
            C.memset(buf, 0x55, len(buf))
            require(field(3, st, 9, 7, buf, 6, C.byref(length)) == 1, 'Header truncation')
            require(length.value == len(raw) and buf.raw[:8] == raw[:4] + b'\0\0UU',
                    'Header byte count or guard')
            ok(field, 3, st, 0, 7, None, 0, C.byref(length))
            require(length.value == len(raw), 'Header length only')

    def cursor_masks(db, step):
        info = fn('SQLGetInfoW', P, U, P, S, P)
        change = fn('SQLSetStmtAttrW', P, I, P, I)
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        scroll = fn('SQLFetchScroll', P, S, L)
        bind = fn('SQLBindCol', P, U, S, P, L, P)
        position = fn('SQLSetPos', P, C.c_size_t, U, U)
        bulk = fn('SQLBulkOperations', P, S)
        errors = []

        def flags(key, expected):
            value, length = (C.c_uint32 * 2)(0, 9876), S()
            ok(info, db, key, value, 4, C.byref(length))
            require(length.value == 4 and value[1] == 9876, f'Info buffer {key}')
            if value[0] != expected:
                errors.append(f'{key}={value[0]:#x} expected {expected:#x}')

        flags(44, 0x17)  # forward, keyset, dynamic and static
        flags(43, 9)     # read-only or optimistic value comparison
        flags(78, 1)     # no row reservation or unlock
        flags(79, 31)    # position, refresh, update, delete, add
        flags(80, 3)     # positioned update and delete
        flags(10021, 2)
        flags(10022, 1)
        if not driver:
            flags(10023, int(sys.platform == 'win32'))
            flags(10025, int(sys.platform == 'win32'))
        for kind, key, sensitivity in ((0, 146, 0), (1, 150, 96), (2, 144, 112), (3, 167, 0)):
            # NEXT only, or all scroll directions, no-change locking,
            # position, refresh, both positioned writes and all bulk operations.
            flags(key, 1 if not kind else 0xf7e4f)
            # MAX_ROWS limits SELECT and catalogs. A live forward stream has no total yet.
            exact = 0 if step and not kind else 0x1000
            flags(key + 1, (9 if kind else 1) | sensitivity | 0x880 | exact)
            table = f'cursor_probe_{kind}'
            sql(db, f'CREATE TABLE {table}(id INTEGER PRIMARY KEY, v INTEGER)')
            sql(db, f'INSERT INTO {table} VALUES(11,101),(22,202)')
            st, effective = P(), C.c_size_t()
            ident, value, n, m = I(), I(), L(), L()
            bookmark = C.c_int64(11)
            ok(alloc_st, db, C.byref(st))
            try:
                ok(change, st, 6, P(kind), 0)
                ok(change, st, 12, P(2), 0)
                ok(change, st, 16, C.byref(bookmark), 0)
                ok(bind, st, 1, 4, C.byref(ident), 4, C.byref(n))
                ok(bind, st, 2, 4, C.byref(value), 4, C.byref(m))
                ok(execute, st, wide(f'SELECT id,v FROM {table} ORDER BY id'), -3)
                ok(get, st, 6, C.byref(effective), C.sizeof(effective), None)
                require(effective.value == kind, f'Cursor {kind} downgraded to {effective.value}')
                ok(scroll, st, 1, 0)
                require(ident.value == 11 and value.value == 101, 'Next row')
                if not kind:
                    if not driver:
                        require(scroll(st, 8, 0) == -1, 'Forward bookmark fetch')
                        diagnostic(3, st, 'HY106')
                    ok(scroll, st, 1, 0)
                    require(ident.value == 22, 'Forward next after rejection')
                    continue
                for direction, offset, expected in ((5, 2, 22), (6, -1, 11), (8, 0, 11)):
                    ok(scroll, st, direction, offset)
                    require(ident.value == expected, f'Cursor {kind} direction {direction}')
                ok(position, st, 1, 0, 0)
                ok(position, st, 1, 1, 0)
                value.value = 303
                ok(position, st, 1, 2, 0)
                sql(db, f'SELECT v FROM {table} WHERE id=11', 303)
                ok(scroll, st, 5, 2)
                ok(position, st, 1, 3, 0)
                sql(db, f'SELECT count(*) FROM {table} WHERE id=22', 0)
                ident.value, value.value, n.value, m.value = 33, 404, 4, 4
                ok(bulk, st, 4)
                sql(db, f'SELECT v FROM {table} WHERE id=33', 404)
                # Keyset membership stays fixed after the insert. Use the original key.
                width = L(8)
                bookmark.value = 11
                ok(bind, st, 0, -2, C.byref(bookmark), 8, C.byref(width))
                ok(bulk, st, 7)
                require(ident.value == 11, f'Cursor {kind} bulk fetch')
                value.value = 505
                ok(bulk, st, 5)
                sql(db, f'SELECT v FROM {table} WHERE id=11', 505)
                ok(bulk, st, 6)
                sql(db, f'SELECT count(*) FROM {table} WHERE id=11', 0)
                sql(db, f'SELECT count(*) FROM {table} WHERE id=33', 1)
            finally:
                ok(free_st, st, 1)
        if errors:
            log("Cursor mask differences", route, step, errors)
        require(not errors, str(errors))
        log('PASS cursor masks', route, step, 'four cursors, position refresh update delete, four bulk operations')

    def positioned_keys(db, step):
        change = fn('SQLSetStmtAttrW', P, I, P, I)
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        position = fn('SQLSetPos', P, C.c_size_t, U, U)
        scroll = fn('SQLFetchScroll', P, S, L)
        bind = fn('SQLBindCol', P, U, S, P, L, P)
        count = fn('SQLRowCount', P, P)
        for kind in (3, 1):  # Static and keyset
            for coll, neighbor in (('NOCASE', 'a'), ('RTRIM', 'A ')):
                for composite in (False, True):
                    detail = f'{route} StepAPI={step} cursor={kind} {coll} composite={composite}'
                    key = 'code COLLATE BINARY'
                    if composite:
                        key += ', tenant'
                    suffix = ' WITHOUT ROWID' if composite else ''
                    sql(db, f'CREATE TABLE cases(code TEXT COLLATE {coll} NOT NULL, '
                            f'tenant INTEGER NOT NULL, v INT, qty INT, PRIMARY KEY({key})){suffix}')
                    sql(db, f"INSERT INTO cases VALUES ('A',1,11,111),('{neighbor}',1,22,222)")
                    if composite:
                        sql(db, "INSERT INTO cases VALUES ('A',2,44,444)")
                    target = "code COLLATE BINARY='A' AND tenant=1"
                    other = f"code COLLATE BINARY='{neighbor}' AND tenant=1"

                    def verify(v, qty):
                        sql(db, f'SELECT count(*) FROM cases WHERE {other} AND v=22 AND qty=222', 1)
                        if composite:
                            sql(db, "SELECT count(*) FROM cases WHERE code COLLATE BINARY='A' "
                                    "AND tenant=2 AND v=44 AND qty=444", 1)
                        if v is not None:
                            sql(db, f'SELECT count(*) FROM cases WHERE {target} AND v={v} AND qty={qty}', 1)
                        sql(db, 'SELECT count(*) FROM cases', 1 + int(composite) + int(v is not None))

                    st, actual, n = P(), C.c_size_t(), L()
                    v, qty, size1, size2 = I(), I(), L(), L()
                    status = U(99)
                    query = wide('SELECT v,tenant,code,qty FROM cases ORDER BY v')
                    ok(alloc_st, db, C.byref(st))
                    try:
                        ok(change, st, 6, P(kind), 0)
                        ok(change, st, 25, C.byref(status), 0)
                        ok(bind, st, 1, 4, C.byref(v), 4, C.byref(size1))
                        ok(bind, st, 4, 4, C.byref(qty), 4, C.byref(size2))
                        ok(execute, st, query, -3)
                        ok(get, st, 6, C.byref(actual), C.sizeof(actual), None)
                        require(actual.value == kind, 'Unexpected fallback ' + detail)
                        ok(fetch, st)
                        require((v.value, qty.value) == (11, 111), 'Initial fetch ' + detail)
                        sql(db, f'UPDATE cases SET v=12, qty=112 WHERE {target}')
                        ok(position, st, 1, 1, 0)
                        require((v.value, qty.value) == (12, 112), 'Refresh ' + detail)
                        v.value, qty.value = 33, 333
                        ok(position, st, 1, 2, 0)
                        ok(count, st, C.byref(n))
                        require(n.value == 1, 'Update count ' + detail)
                        verify(33, 333)
                        ok(position, st, 1, 3, 0)
                        ok(count, st, C.byref(n))
                        require(n.value == 1, 'Delete count ' + detail)
                        verify(None, None)

                        # After an independent delete, a collation-equivalent
                        # neighbor must never replace the original cursor row.
                        ok(free_st, st, 0)
                        sql(db, "INSERT INTO cases VALUES('A',1,11,111)")
                        ok(execute, st, query, -3)
                        ok(fetch, st)
                        require(v.value == 11, 'Stale target ' + detail)
                        sql(db, f'DELETE FROM cases WHERE {target}')
                        for op in (2, 3):
                            require(position(st, 1, op, 0) == -1, f'Stale write {op} ' + detail)
                            diagnostic(3, st, 'HY109')
                            verify(None, None)
                        ok(position, st, 1, 1, 0)
                        require(status.value == 1, 'Expected SQL_ROW_DELETED ' + detail)
                        ok(fetch, st)
                        require((v.value, qty.value) == (22, 222), 'Next row ' + detail)
                    finally:
                        ok(free_st, st, 1)
                    sql(db, 'DROP TABLE cases')
                    log('PASS positioned keys', detail)

                # Even if the primary index treats the new spelling as
                # equivalent, the exact key saved by this cursor is gone.
                detail = f'{route} StepAPI={step} cursor={kind} {coll}'
                sql(db, f'CREATE TABLE renamed(code TEXT COLLATE {coll} PRIMARY KEY NOT NULL, v INT)')
                sql(db, "INSERT INTO renamed VALUES('A',11)")
                st, actual, status = P(), C.c_size_t(), U(99)
                v, size = I(), L()
                ok(alloc_st, db, C.byref(st))
                try:
                    ok(change, st, 6, P(kind), 0)
                    ok(change, st, 25, C.byref(status), 0)
                    ok(bind, st, 1, 4, C.byref(v), 4, C.byref(size))
                    ok(execute, st, wide('SELECT v,code FROM renamed ORDER BY v'), -3)
                    ok(get, st, 6, C.byref(actual), C.sizeof(actual), None)
                    require(actual.value == kind, 'Renamed key cursor ' + detail)
                    ok(fetch, st)
                    require(v.value == 11, 'Before rename ' + detail)
                    sql(db, f"UPDATE renamed SET code='{neighbor}',v=22")
                    v.value = 33
                    for op in (2, 3):
                        require(position(st, 1, op, 0) == -1, f'Renamed key write {op} ' + detail)
                        diagnostic(3, st, 'HY109')
                    status.value = 99
                    if kind == 1:
                        ok(scroll, st, 2, 0)  # SQL_FETCH_FIRST reloads the keyset row.
                    else:
                        ok(position, st, 1, 1, 0)
                    require(status.value == 1, 'Renamed key expected SQL_ROW_DELETED ' + detail)
                    sql(db, f"SELECT count(*) FROM renamed WHERE code COLLATE BINARY='{neighbor}' AND v=22", 1)
                finally:
                    ok(free_st, st, 1)
                sql(db, 'DROP TABLE renamed')
                log('PASS renamed key', detail)

    def function_masks(db, step, prepared):
        info = fn('SQLGetInfoW', P, U, P, S, P)
        errors = []

        def mask(key, expected):
            bits, size = (C.c_uint32 * 2)(0, 123456), S()
            ok(info, db, key, bits, 4, C.byref(size))
            require(size.value == 4 and bits[1] == 123456, f'Info {key} buffer')
            if bits[0] != expected:
                errors.append(f'Info {key}: {bits[0]:#x} expected {expected:#x}')

        def check(expression, predicate):
            try:
                sql(db, 'SELECT CASE WHEN (' + expression + ') ' + predicate +
                    ' THEN 1 ELSE 0 END', 1, prepared=prepared)
            except AssertionError as exc:
                errors.append(f'{expression} {predicate}: {exc}')

        # ODBC sqlext.h bit order, starting at the least significant bit.
        groups = {
            48: [("CONVERT('42',SQL_INTEGER)", '=42')],
            49: [('ABS(-3)', '=3'), ('ACOS(1)', '=0'), ('ASIN(0)', '=0'),
                 ('ATAN(0)', '=0'), ('ATAN2(0,1)', 'BETWEEN 1.57079 AND 1.57080'),
                 ('CEILING(1.1)', '=2'), ('COS(0)', '=1'),
                 ('COT(0.7853981633974483)', 'BETWEEN 0.99999 AND 1.00001'),
                 ('EXP(0)', '=1'), ('FLOOR(-1.2)', '=-2'),
                 ('LOG(2.718281828459045)', 'BETWEEN 0.99999 AND 1.00001'),
                 ('MOD(-17,5)', '=-2'), ('SIGN(-2)', '=-1'), ('SIN(0)', '=0'),
                 ('SQRT(9)', '=3'), ('TAN(0)', '=0'), ('PI()', 'BETWEEN 3.14159 AND 3.14160'),
                 ('RAND()', 'BETWEEN 0 AND 1'), ('DEGREES(0)', '=0'), ('LOG10(100)', '=2'),
                 ('POWER(2,3)', '=8'), ('RADIANS(180)', 'BETWEEN 3.14159 AND 3.14160'),
                 ('ROUND(1.26,1)', '=1.3'), ('TRUNCATE(-1.29,1)', '=-1.2')],
            50: [("CONCAT('a','b')", "='ab'"), ("INSERT('abc',2,1,'X')", "='aXc'"),
                 ("LEFT('abc',2)", "='ab'"), ("LTRIM(' x')", "='x'"),
                 ("LENGTH('abc ')", '=3'), ("LOCATE('b','abc')", '=2'),
                 ("LCASE('A')", "='a'"), ("REPEAT('ab',2)", "='abab'"),
                 ("REPLACE('abc','b','X')", "='aXc'"), ("RIGHT('abc',2)", "='bc'"),
                 ("RTRIM('x ')", "='x'"), ("SUBSTRING('abc',2,1)", "='b'"),
                 ("UCASE('a')", "='A'"), ("ASCII('A')", '=65'), ('CHAR(65)', "='A'"),
                 ("DIFFERENCE('Robert','Rupert')", '=4'), ("LOCATE('a','aba',2)", '=3'),
                 ("SOUNDEX('Robert')", "='R163'"), ('SPACE(2)', "='  '"),
                 ("BIT_LENGTH('Ж')", '=16'), ("CHAR_LENGTH('Ж')", '=1'),
                 ("CHARACTER_LENGTH('Ж')", '=1'), ("OCTET_LENGTH('Ж')", '=2'),
                 ("POSITION('b' IN 'abc')", '=2')],
            51: [('USER()', "=''"), ('DATABASE()', "=':memory:'"), ('IFNULL(NULL,7)', '=7')],
            52: [('NOW()', "LIKE '____-__-__ __:__:__%'"), ('CURDATE()', "LIKE '____-__-__'"),
                 ("DAYOFMONTH('2024-02-29')", '=29'), ("DAYOFWEEK('2024-02-29')", '=5'),
                 ("DAYOFYEAR('2024-02-29')", '=60'), ("MONTH('2024-02-29')", '=2'),
                 ("QUARTER('2024-10-01')", '=4'), ("WEEK('2021-01-01')", '=53'),
                 ("YEAR('2024-02-29')", '=2024'), ('CURTIME()', "LIKE '__:__:__'"),
                 ("HOUR('12:34:56')", '=12'), ("MINUTE('12:34:56')", '=34'),
                 ("SECOND('12:34:56')", '=56'),
                 ("TIMESTAMPADD(SQL_TSI_DAY,1,'2024-02-28')", "LIKE '2024-02-29%'"),
                 ("TIMESTAMPDIFF(SQL_TSI_DAY,'2024-02-28','2024-03-01')", '=2'),
                 ("DAYNAME('2024-02-29')", "='Thursday'"), ("MONTHNAME('2024-02-29')", "='February'"),
                 ('CURRENT_DATE()', "LIKE '____-__-__'"), ('CURRENT_TIME()', "LIKE '__:__:__%'"),
                 ('CURRENT_TIMESTAMP()', "LIKE '____-__-__ __:__:__%'"),
                 ("EXTRACT(DAY FROM '2024-02-29')", '=29')],
        }
        for key, cases in groups.items():
            mask(key, (1 << len(cases)) - 1)
            for call, predicate in cases:
                check('{fn ' + call + '}', predicate)
        mask(109, 511)
        mask(110, 511)
        for unit, end in zip('FRAC_SECOND SECOND MINUTE HOUR DAY WEEK MONTH QUARTER YEAR'.split(),
                             ['2024-01-01 00:00:00.000000001', '2024-01-01 00:00:01',
                              '2024-01-01 00:01:00', '2024-01-01 01:00:00', '2024-01-02 00:00:00',
                              '2024-01-08 00:00:00', '2024-02-01 00:00:00', '2024-04-01 00:00:00',
                              '2025-01-01 00:00:00']):
            check("{fn TIMESTAMPADD(SQL_TSI_" + unit + ",1,'2024-01-01')}", "='" + end + "'")
            check("{fn TIMESTAMPDIFF(SQL_TSI_" + unit + ",'2024-01-01','" + end + "')}", '=1')

        # Each source is converted first so the test exercises nested escapes.
        targets = ('CHAR NUMERIC DECIMAL INTEGER SMALLINT FLOAT REAL DOUBLE VARCHAR '
                   'LONGVARCHAR BINARY VARBINARY BIT TINYINT BIGINT DATE TIME TIMESTAMP '
                   'LONGVARBINARY INTERVAL_YEAR_MONTH INTERVAL_DAY_TIME WCHAR WLONGVARCHAR '
                   'WVARCHAR GUID').split()
        sources = ('BIGINT BINARY BIT CHAR DATE DECIMAL DOUBLE FLOAT INTEGER LONGVARCHAR '
                   'NUMERIC REAL SMALLINT TIME TIMESTAMP TINYINT VARBINARY VARCHAR '
                   'LONGVARBINARY WCHAR WLONGVARCHAR WVARCHAR GUID').split()
        chars = set('CHAR VARCHAR LONGVARCHAR WCHAR WVARCHAR WLONGVARCHAR'.split())
        blobs = set('BINARY VARBINARY LONGVARBINARY'.split())
        dates = dict(DATE='2024-02-29', TIME='12:34:56', TIMESTAMP='2024-02-29 12:34:56')
        numbers = set(sources) - chars - blobs - dates.keys() - {'GUID'}
        guid = '12345678-1234-5678-9012-123456789012'
        pairs = 0
        for key, src in zip([*range(53, 72), 122, 125, 126, 173], sources):
            if src in chars:
                allowed = set(sources)
            elif src in blobs:
                allowed = blobs
            elif src in dates:
                allowed = chars | ({src, 'TIMESTAMP'} if src != 'TIMESTAMP' else dates.keys())
            elif src == 'GUID':
                allowed = chars | {'GUID'}
            else:
                allowed = chars | numbers
            mask(key, sum(1 << targets.index(t) for t in allowed))
            for dst in sorted(allowed):
                pairs += 1
                sample = dates.get(src, dates.get(dst, guid if 'GUID' in (src, dst) else '1'))
                inner = "{fn CONVERT('" + sample + "',SQL_" + src + ')}'
                expr = '{fn CONVERT(' + inner + ',SQL_' + dst + ')}'
                if dst in numbers or (src in numbers and dst in chars):
                    check('CAST(' + expr + ' AS REAL)', '=1')
                elif dst in blobs:
                    check('hex(' + expr + ')', "='31'")
                elif src == 'TIME' and dst == 'TIMESTAMP':
                    check(expr, "LIKE '____-__-__ 12:34:56'")
                else:
                    want = dates.get(dst, sample)
                    if src == 'DATE' and dst == 'TIMESTAMP':
                        want = sample + ' 00:00:00'
                    check(expr, "='" + want + "'")
        for error in errors:
            log('Mask mismatch', route, error)
        require(not errors, f'{len(errors)} SQLGetInfo mismatches')
        log('PASS function masks', route, f"StepAPI={step}",
            "SQLPrepare" if prepared else "SQLExecDirect", sum(map(len, groups.values())),
            'scalar, 18 interval,', pairs, 'conversion cases')

    def run_masks(step):
        peer = P()
        ok(alloc_db, env, C.byref(peer))
        try:
            ok(connect, peer, None, wide(driver + f'Database=:memory:;StepAPI={step};'), -3, None, 0, None, 0)
            try:
                cursor_masks(peer, step)
                positioned_keys(peer, step)
                for prepared in (False, True):
                    function_masks(peer, step, prepared)
            finally:
                ok(disconnect, peer)
        finally:
            ok(free_db, peer)

    def writable_ipd(first, second):
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        setfield = fn('SQLSetDescFieldW', P, S, S, P, I)
        field = fn('SQLGetDescFieldW', P, S, S, P, I, P)
        record = fn('SQLSetDescRec', P, S, S, S, L, S, S, P, P, P)
        copy = fn('SQLCopyDesc', P, P)
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        prepare = fn('SQLPrepareW', P, P, I)
        describe = fn('SQLDescribeParam', P, U, P, P, P, P)
        src, dst, ipd, other, ird = P(), P(), P(), P(), P()
        raw, length = C.create_string_buffer(b'123.456'), L(7)

        def metadata(kind, size, scale):
            t, n, digits = S(), C.c_size_t(), S()
            ok(describe, dst, 1, C.byref(t), C.byref(n), C.byref(digits), None)
            actual = t.value, n.value, digits.value
            require(actual == (kind, size, scale), f'IPD metadata {actual}')
            for key, expected in ((2, kind), (1006, scale)):
                value = S()
                ok(field, ipd, 1, key, C.byref(value), 0, None)
                require(value.value == expected, f'IPD field {key}={value.value}')

        try:
            ok(alloc_st, first, C.byref(src))
            ok(alloc_st, second, C.byref(dst))
            ok(get, dst, 10013, C.byref(ipd), 0, None)
            ok(get, src, 10013, C.byref(other), 0, None)
            ok(get, src, 10012, C.byref(ird), 0, None)
            if not driver:
                # Grow an empty IPD before preparation without inventing a type.
                ok(setfield, ipd, 2, 33, P(1), 0)
                total = S()
                ok(field, ipd, 0, 1001, C.byref(total), 0, None)
                require(total.value == 2, 'Sparse IPD count')
                ok(prepare, dst, wide('SELECT ?,CAST(? AS DECIMAL(12,3))'), -3)
                second_type = S()
                ok(describe, dst, 2, C.byref(second_type), None, None, None)
                require(second_type.value == 3, 'Sparse IPD suppressed inference')
                ok(free_st, dst, 3)
            # Default direction and consistency checks do not supply a SQL type.
            def param_type():
                kind = S()
                ok(describe, dst, 1, C.byref(kind), None, None, None)
                return kind.value

            ok(prepare, dst, wide('SELECT CAST(? AS INTEGER)'), -3)
            first_type = param_type()
            ok(setfield, ipd, 1, 33, P(1), 0)
            ok(prepare, dst, wide('SELECT CAST(? AS DECIMAL(12,3))'), -3)
            require(param_type() == 3 and first_type != 3, f'IPD direction froze type {param_type()}')
            metadata(3, 12, 3)
            ok(setfield, ipd, 1, 1012, P(1), 0)
            probe = I(99)
            ok(setfield, ipd, 1, 1010, C.byref(probe), 0)
            ok(prepare, dst, wide('SELECT CAST(? AS INTEGER)'), -3)
            require(param_type() == first_type, 'IPD check froze inferred type')
            if not driver:
                for key, argument, state in ((1012, None, 'HY091'), (1011, wide('p'), 'HYC00'),
                                             (33, P(2), 'HYC00'), (33, P(4), 'HYC00'),
                                             (33, P(8), 'HYC00'), (33, P(16), 'HYC00'),
                                             (33, P(99), 'HY024')):
                    require(setfield(ipd, 1, key, argument, -3 if key == 1011 else 0) == -1,
                            f'Unexpected IPD write {key}')
                    diagnostic(4, ipd, state)
                for key, expected in ((33, 1), (1012, 1)):
                    flag = S(-1)
                    ok(field, ipd, 1, key, C.byref(flag), 0, None)
                    require(flag.value == expected, f'IPD field changed {key}')
                name, used = C.create_string_buffer(32), I(-1)
                ok(field, ipd, 1, 1011, name, 32, C.byref(used))
                require(used.value == 0 and name.raw[:2] == bytes(2), 'Unexpected IPD name')
            bound = I(73)
            ok(bind, dst, 1, 1, 4, 4, 10, 0, C.byref(bound), 4, None)
            ok(setfield, ipd, 1, 1010, C.byref(probe), 0)
            ok(fn('SQLExecute', P), dst)
            ok(fetch, dst)
            out, width = I(), L()
            ok(data, dst, 1, 4, C.byref(out), 4, C.byref(width))
            require(out.value == 73 and probe.value == 99, 'IPD pointer replaced APD')
            ok(free_st, dst, 0)
            ok(free_st, dst, 3)
            log('PASS positional IPD', route, 'reprepare unnamed pointer isolation')
            ok(prepare, src, wide('SELECT CAST(1 AS INTEGER)'), -3)
            ok(prepare, dst, wide('SELECT ?'), -3)
            ok(bind, dst, 1, 1, 1, 12, 32, 0, raw, len(raw), C.byref(length))
            ok(copy, ird, ipd)
            ok(record, other, 1, 3, 0, 0, 8, 3, None, None, None)
            ok(copy, other, ipd)
            metadata(3, 8, 3)
            ok(setfield, ipd, 1, 33, P(1), 0)
            ok(setfield, ipd, 1, 1005, P(7), 0)
            ok(setfield, ipd, 1, 1006, P(2), 0)
            if not driver:
                for key, value, state in ((1005, 39, 'HY104'), (33, 4, 'HYC00'),
                                          (2, 999, 'HY021')):
                    require(setfield(ipd, 1, key, P(value), 0) == -1, 'IPD invalid field')
                    diagnostic(4, ipd, state)
            metadata(3, 7, 2)
            ok(prepare, dst, wide('SELECT ? AS edited'), -3)
            metadata(3, 7, 2)
            require(fn("SQLExecute", P)(dst) == -1, "IPD must reject text digit loss")
            diagnostic(3, dst, "22001")
            raw.value, length.value = b"123.45", 6
            ok(fn('SQLExecute', P), dst)
            ok(fetch, dst)
            result, size = C.create_string_buffer(64), L()
            ok(data, dst, 1, 1, result, len(result), C.byref(size))
            require(result.value == b'123.45', f'IPD decimal conversion {result.value!r}')
            ok(free_st, dst, 0)
            ok(bind, dst, 1, 1, 1, 12, 32, 0, raw, len(raw), C.byref(length))
            metadata(12, 32, 0)
            ok(setfield, ipd, 1, 2, P(12), 0)
            ok(setfield, ipd, 1, 1003, P(17), 0)
            metadata(12, 17, 0)
            ok(free_st, dst, 3)
            t = S()
            ok(describe, dst, 1, C.byref(t), None, None, None)
            require(t.value != 12, 'IPD override survived reset')
            # Copying the APD after the IPD must not replace the SQL type.
            src_apd, dst_apd = P(), P()
            ok(get, src, 10011, C.byref(src_apd), 0, None)
            ok(get, dst, 10011, C.byref(dst_apd), 0, None)
            ok(prepare, src, wide('SELECT ?'), -3)
            ok(bind, src, 1, 1, 1, 12, 32, 0, raw, len(raw), C.byref(length))
            ok(record, ipd, 1, 3, 0, 0, 8, 2, None, None, None)
            ok(copy, src_apd, dst_apd)
            metadata(3, 8, 2)
            ok(fn('SQLExecute', P), dst)
            ok(fetch, dst)
            result.value = b''
            ok(data, dst, 1, 1, result, len(result), C.byref(size))
            require(result.value == b'123.45', 'APD after IPD conversion')
            ok(free_st, dst, 0)
            if not driver:
                ok(setfield, ipd, 1, 2, P(-9), 0)
                big = (1 << 32) + 19
                ok(setfield, ipd, 1, 1003, P(big), 0)
                octets = L()
                ok(field, ipd, 1, 1013, C.byref(octets), 0, None)
                require(octets.value == big * 2, 'Full width IPD octets')
                ok(setfield, ipd, 0, 1001, None, 0)
                metadata(12, 0, 0)
            ok(free_st, dst, 3)
            log('PASS writable IPD', route, 'copy fields decimal 123.45 reprepare rebind reset')
            def read_field(key, typ=S):
                result = typ(-1)
                ok(field, ipd, 1, key, C.byref(result), 0, None)
                return result.value

            for family, total in ((9, 3), (10, 13)):
                for code in range(1, total + 1):
                    concise = (90 if family == 9 else 100) + code
                    precision = 6 if (family == 9 and code == 3 or
                                      family == 10 and code in (6, 10, 12, 13)) else 0
                    ok(setfield, other, 1, 1002, P(family), 0)
                    ok(setfield, other, 1, 1007, P(code), 0)
                    ok(copy, other, ipd)
                    for key, expected in ((1002, family), (1007, code), (2, concise),
                                          (1005, precision)):
                        actual = read_field(key)
                        require(actual == expected, f'IPD {concise} field {key} got {actual}')
                    if family == 10:
                        require(read_field(26, I) == 2, 'Default interval leading precision')
                    kind, digits = S(), S()
                    ok(describe, dst, 1, C.byref(kind), None, C.byref(digits), None)
                    require((kind.value, digits.value) == (concise, precision), 'IPD subtype')
                    ok(setfield, ipd, 1, 2, P(concise), 0)
                    require(read_field(1007) == code, 'Concise to subtype')
            if not driver:
                for key, bad, state in ((1007, 14, 'HY021'), (26, 11, 'HY104'),
                                        (1005, 10, 'HY104')):
                    require(setfield(ipd, 1, key, P(bad), 0) == -1, 'Invalid interval edit')
                    diagnostic(4, ipd, state)
                require(read_field(2) == 113 and read_field(26, I) == 2, 'IPD error atomicity')
            raw.value, length.value = b'123', 3
            ok(bind, dst, 1, 1, 1, 12, 32, 0, raw, len(raw), C.byref(length))
            ok(setfield, ipd, 1, 2, P(103), 0)  # SQL_INTERVAL_DAY
            require(fn('SQLExecute', P)(dst) == -1, 'Interval leading precision')
            diagnostic(3, dst, '22015')
            ok(setfield, ipd, 1, 26, P(3), 0)
            ok(fn('SQLExecute', P), dst)
            ok(fetch, dst)
            ok(data, dst, 1, 1, result, len(result), C.byref(size))
            require(result.value == b'123', 'Interval recovery')
            ok(free_st, dst, 0)
            # 5 days fit the APD but conversion to 120 hours exceeds two digits.
            days = (I * 7)(3, 0, 5, 0, 0, 0, 0)
            for ctype, source, target, want in ((4, I(-123), 103, b'-123'),
                                                 (103, days, 104, b'120')):
                length.value = C.sizeof(source)
                ok(bind, dst, 1, 1, ctype, 12, 32, 0, C.byref(source), length.value, C.byref(length))
                ok(setfield, ipd, 1, 2, P(target), 0)
                require(fn('SQLExecute', P)(dst) == -1, f'Interval width for {ctype}')
                diagnostic(3, dst, '22015')
                ok(setfield, ipd, 1, 26, P(3), 0)
                ok(fn('SQLExecute', P), dst)
                ok(fetch, dst)
                ok(data, dst, 1, 1, result, len(result), C.byref(size))
                require(result.value == want, f'Interval conversion {ctype}: {result.value!r}')
                ok(free_st, dst, 0)
            log('PASS IPD subtypes', route, '3 datetime 13 interval 22015 retry')
        finally:
            for handle in (src, dst):
                if handle:
                    ok(free_st, handle, 1)

    def descriptor_copies(first, second, scope):
        copy = fn('SQLCopyDesc', P, P)
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        column = fn('SQLBindCol', P, U, S, P, L, P)
        src, dst = P(), P()
        values, lengths = (I * 2)(-1, -1), (L * 2)()
        number, length = I(41), L(4)

        def desc(stmt, kind):
            h = P()
            ok(get, stmt, 10010 + kind, C.byref(h), 0, None)
            return h

        def rejected(a, b, state):
            require(copy(a, b) == -1, f'Copy expected {state}')
            diagnostic(4, b, state)

        try:
            ok(alloc_st, first, C.byref(src))
            ok(alloc_st, second, C.byref(dst))
            ard, apd, ird = [desc(src, k) for k in range(3)]
            rows, params = desc(dst, 0), desc(dst, 1)
            ok(fn('SQLSetStmtAttrW', P, I, P, I), src, 27, P(2), 0)
            ok(column, src, 1, 4, values, 4, lengths)
            ok(bind, src, 1, 1, 4, 4, 10, 0, C.byref(number), 4, C.byref(length))
            ok(copy, ard, rows)
            ok(copy, apd, params)
            if not driver:
                rejected(ird, rows, 'HY007')
                rejected(ard, desc(dst, 2), 'HY016')
                ok(copy, rows, rows)
                length.value = -2  # SQL_DATA_AT_EXEC
                require(execute(src, wide("SELECT ?"), -3) == 99, "Copy needs data")
                rejected(apd, params, "HY010")
                rejected(params, apd, "HY010")
                ok(fn("SQLCancel", P), src)
                length.value = 4
                ok(copy, apd, params)
                log("PASS descriptor diagnostics", scope, "HY007 HY016 HY010 cancel retry")
                ok(fn('SQLPrepareW', P, P, I), src, wide('SELECT 1'), -3)
                extra = P()
                ok(fn('SQLAllocHandle', S, P, P), 4, second, C.byref(extra))
                try:
                    ok(copy, ird, extra)
                    count = S()
                    ok(fn('SQLGetDescFieldW', P, S, S, P, I, P), extra, 0, 1001,
                       C.byref(count), 0, None)
                    require(count.value == 1, 'Prepared IRD record count')
                finally:
                    ok(fn('SQLFreeHandle', S, P), 4, extra)
            ok(free_st, src, 1)
            src = P()
            number.value = 42
            ok(execute, dst, wide('SELECT ? UNION ALL SELECT 73'), -3)
            ok(fetch, dst)
            require(list(values) == [42, 73] and list(lengths) == [4, 4],
                    f'Copy {scope}: {list(values)}, {list(lengths)}')
            log('PASS descriptor copy', route, scope, 'ARD APD source released')
        finally:
            for handle in (src, dst):
                if handle:
                    ok(free_st, handle, 1)

    def copy_environments(first):
        other, peer = P(), P()
        release = fn('SQLFreeHandle', S, P)
        ok(fn('SQLAllocHandle', S, P, P), 1, None, C.byref(other))
        try:
            ok(set_env, other, 200, P(3), 0)
            ok(alloc_db, other, C.byref(peer))
            try:
                ok(connect, peer, None, wide(driver + 'Database=:memory:;'), -3, None, 0, None, 0)
                try:
                    descriptor_copies(first, peer, 'different environments')
                finally:
                    ok(disconnect, peer)
            finally:
                ok(free_db, peer)
        finally:
            ok(release, 1, other)

    def floating_decimals(connection, exact):
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        prepare, repeat = fn('SQLPrepareW', P, P, I), fn('SQLExecute', P)
        db, st = P(), P()
        ok(alloc_db, env, C.byref(db))
        try:
            completed = C.create_string_buffer(8192)
            ok(connect, db, None, wide(connection), -3, completed, 4096, None, 0)
            if not driver:
                options = completed.raw.decode("utf-16le").split("\0", 1)[0].split(";")
                actual = [v for v in options if v.startswith("ExactBinaryDecimal=")]
                log("Returned decimal mode", actual)
                require(actual == [f"ExactBinaryDecimal={int(exact)}"], "Wrong decimal option")
            ok(alloc_st, db, C.byref(st))
            ok(prepare, st, wide('SELECT ?'), -3)

            def check(code, value, precision, scale, want):
                src = (C.c_float if code == 7 else C.c_double)(value)
                ok(bind, st, 1, 1, code, 3 if code == 8 else 2, precision, scale,
                   C.byref(src), C.sizeof(src), None)
                if want is None:
                    require(repeat(st) == -1, 'Expected decimal overflow')
                    diagnostic(3, st, '22003')
                    return
                ok(repeat, st)
                ok(fetch, st)
                text, n = C.create_string_buffer(200), L()
                ok(data, st, 1, 1, text, 200, C.byref(n))
                require(text.value.decode('ascii') == want,
                        f'Exact={exact} C={code} {value} expected {want} got {text.value}')
                ok(free_st, st, 0)

            for code in (7, 8):
                check(code, 1.15, 5, 2, '1.14' if exact else '1.15')
                check(code, -1.15, 5, 2, '-1.14' if exact else '-1.15')
                check(code, 0.125, 4, 2, '0.12')
                check(code, -0.0, 5, 3, '0.000')
                check(code, 12345, 3, -2, '12300')
                check(code, 1000, 5, 2, None)
            check(8, 0.1, 38, 20, '0.10000000000000000555' if exact else '0.10000000000000000000')
            check(7, 0.1, 38, 12, '0.100000001490' if exact else '0.100000000000')
            check(8, 5e-324, 38, 8, '0.00000000')
            check(8, sys.float_info.max, 38, 0, None)
            log('PASS floating decimal', route, int(exact))
            # Shortest round-trip spelling can change integer units.
            for code, whole in ((8, 2**63-1024), (8, 2**64-2048),
                                (7, 2**31-128), (7, 2**32-256)):
                digits = len(str(whole))
                check(code, whole, digits, 0, str(whole))
                check(code, -whole, digits+2, 2, f'-{whole}.00')
                check(code, whole, digits-1, -1, str(whole//10*10))
                check(code, whole, digits-1, 0, None)
            for code, kind in ((7, C.c_float), (8, C.c_double)):
                stored = int(kind(1e38).value)
                check(code, 1e38, 38, 0, str(stored))
            log('PASS whole decimal', route, int(exact))
            ok(prepare, st, wide('SELECT typeof(x), x FROM (SELECT ? AS x)'), -3)

            def check_text(code, value, target, width, want):
                src = (C.c_float if code == 7 else C.c_double)(value)
                ok(bind, st, 1, 1, code, target, width, 0, C.byref(src), C.sizeof(src), None)
                if want is None:
                    require(repeat(st) == -1, f'Accepted {value} at width {width}')
                    diagnostic(3, st, '22001')
                    return
                ok(repeat, st)
                ok(fetch, st)
                for i, expected in enumerate(('text', want), 1):
                    text, n = C.create_string_buffer(100), L()
                    ok(data, st, i, 1, text, 100, C.byref(n))
                    require(text.value.decode('ascii') == expected and n.value == len(expected),
                            f'C={code} target={target} {value}: expected {expected}, got {text.value}')
                ok(free_st, st, 0)

            for target in (1, 12, -1, -8, -9, -10):
                check_text(7, 1.15, target, 4, '1.15')
                check_text(8, -1.15, target, 4, None)
                check_text(8, -1.15, target, 5, '-1.15')
                check_text(8, 1.0000000000000002, target, 18, '1.0000000000000002')
                check_text(7, 2147483520, target, 10, '2147483520')
                check_text(7, -2147483520, target, 11, '-2147483520')
                check_text(8, 2**63-1024, target, 19, '9223372036854774784')
                check_text(8, 2**64-2048, target, 20, '18446744073709549568')
            check_text(8, 1e18, 12, 4, '1e18')
            check_text(8, 1e18, 12, 3, None)
            check_text(8, 2**64, 12, 32, '18446744073709551616')
            check_text(8, 1e38, 12, 38, str(int(1e38)))
            check_text(8, 1e39, 12, 40, '1e39')
            log('PASS whole text', route, int(exact))
            check_text(8, -0.0, 12, 1, '0')
            check_text(8, 1000000, 12, 3, '1e6')
            check_text(8, 1000000, 12, 7, '1000000')
            check_text(8, 1.23e-10, 12, 7, "123e-12")
            check_text(8, 1.23e-10, 12, 6, None)
            check_text(8, 123456789012345680.0, 12, 18, "123456789012345680")
            check_text(8, 5e-324, 12, 6, '5e-324')
            check_text(8, sys.float_info.max, 12, 32, '1.7976931348623157e308')
            check_text(8, 0.03, 12, 4, "0.03")
            check_text(7, 1.401298464324817e-45, 12, 8, '1e-45')
            log('PASS floating text', route, int(exact))
            ok(prepare, st, wide('SELECT ?'), -3)
            for code, kind, power in ((-25, C.c_int64, 62), (-27, C.c_uint64, 63)):
                base, step = 1 << power, 1 << (power-23)
                for sign in ((1, -1) if code == -25 else (1,)):
                    for index in (0, 1):
                        lower = base + index*step
                        for delta in (-1, 0, 1):
                            src = kind(sign*(lower + step//2 + delta))
                            upper = delta > 0 or (delta == 0 and index == 1)
                            expected = sign*(lower + (step if upper else 0))
                            ok(bind, st, 1, 1, code, 7, 7, 0, C.byref(src), 8, None)
                            ok(repeat, st)
                            ok(fetch, st)
                            out, size = C.c_double(), L()
                            ok(data, st, 1, 8, C.byref(out), 8, C.byref(size))
                            require(out.value == expected and size.value == 8,
                                    f'REAL {src.value} expected {expected} got {out.value}')
                            ok(free_st, st, 0)
            log('PASS BIGINT REAL', route, int(exact))
            ok(prepare, st, wide('SELECT ?'), -3)
            for number in (1.0000000000000002, 1.2345678901234567, sys.float_info.max, 5e-324):
                source = C.c_double(number)
                ok(bind, st, 1, 1, 8, 8, 0, 0, C.byref(source), 8, None)
                ok(repeat, st)
                ok(fetch, st)
                got, n = C.c_double(), L()
                ok(data, st, 1, 8, C.byref(got), 8, C.byref(n))
                require(got.value == number, f'REAL {number} got {got.value}')
                ok(free_st, st, 0)
            def real_integer(number, code, expected, state=None):
                src = C.c_double(number)
                ok(bind, st, 1, 1, 8, 8, 0, 0, C.byref(src), 8, None)
                ok(repeat, st)
                ok(fetch, st)
                result, n = C.c_uint64(777), L()
                rc = data(st, 1, code, C.byref(result), 8, C.byref(n))
                require(rc == (-1 if expected is None else 1 if state else 0),
                        f'REAL {number} target {code} rc={rc}')
                if state:
                    diagnostic(3, st, state)
                if expected is None:
                    require(result.value == 777, 'Overflow changed result')
                else:
                    require(n.value == 8 and result.value == expected % (1 << 64),
                            f'REAL {number} expected {expected} got {result.value}')
                ok(free_st, st, 0)

            real_integer(2**63-1024, -25, 2**63-1024)
            real_integer(-2**63, -25, -2**63)
            real_integer(2**63, -25, None, '22003')
            real_integer(2**64-2048, -27, 2**64-2048)
            real_integer(2**64, -27, None, '22003')
            real_integer(-3.75, -25, -3, '01S07')
            real_integer(5e-324, -25, 0, '01S07')
            log('PASS REAL integer', route, int(exact))
            ard = P()
            get = fn('SQLGetStmtAttrW', P, I, P, I, P)
            set_field = fn('SQLSetDescFieldW', P, S, S, P, I)
            ok(get, st, 10010, C.byref(ard), C.sizeof(P), None)
            ok(set_field, ard, 1, 2, 2, 0)
            for number, scale, expected, warning in (
                    (2**63-1024, 0, 2**63-1024, False),
                    (2**64-2048, 0, 2**64-2048, False),
                    (-1.15, 2, -114 if exact else -115, exact),
                    (0.1, 20, 10000000000000000555 if exact else 10**19, exact),
                    (125.0, -1, 12, True)):
                ok(set_field, ard, 1, 1006, scale, 0)
                src = C.c_double(number)
                ok(bind, st, 1, 1, 8, 8, 0, 0, C.byref(src), 8, None)
                ok(repeat, st)
                ok(fetch, st)
                raw, n = C.create_string_buffer(19), L()
                rc = data(st, 1, -99, raw, 19, C.byref(n))
                require(rc == int(warning), f'REAL to numeric {number} rc={rc}')
                if warning:
                    diagnostic(3, st, '01S07')
                packed = bytes([38, scale & 255, int(expected >= 0)]) + abs(expected).to_bytes(16, 'little')
                require(n.value == 19 and raw.raw == packed, f'REAL numeric {number}: {raw.raw.hex()}')
                ok(free_st, st, 0)
            log('PASS REAL numeric', route, int(exact))
            # Check text on both sides of each conversion: SQLExecute
            # converts numeric parameters, SQLGetData converts VARCHAR.
            for code, kind, precision, cases in (
                    (7, C.c_float, 7, (
                        ('7e-46', None), ('8e-46', 2**-149),
                        ('1.17549435e-38', 2**-126),
                        ('3.4028235e38', (2**24-1)*2**104),
                        ('3.4028236e38', None))),
                    (8, C.c_double, 15, (
                        ('2e-324', None), ('3e-324', 2**-1074),
                        ('2.2250738585072014e-308', 2**-1022),
                        ('1.7976931348623157e308', sys.float_info.max),
                        ('1.7976931348623159e308', None)))):
                for digits, expected in cases + (('0e-9999', 0), ('1e9999', None),
                                                  ('1e-9999', None), ('1.25', 1.25)):
                    for sign in (1, -1):
                        literal = ('-' if sign < 0 else '') + digits
                        src = C.create_string_buffer(literal.encode('ascii'))
                        for target in (code, 12):
                            context = f'{route} SQL={target} C={code} {literal}'
                            ok(bind, st, 1, 1, 1, target, 64 if target == 12 else precision,
                               0, src, len(src), None)
                            rc = repeat(st)
                            if target == code and expected is None:
                                require(rc == -1, f'{context} execute rc={rc}')
                                diagnostic(3, st, '22003')
                                continue
                            require(rc == 0, f'{context} execute rc={rc}')
                            ok(fetch, st)
                            out, n = kind(42), L()
                            rc = data(st, 1, code, C.byref(out), C.sizeof(out), C.byref(n))
                            if expected is None:
                                require(rc == -1 and out.value == 42, f'{context} read rc={rc} got {out.value}')
                                diagnostic(3, st, '22003')
                            else:
                                require(rc == 0 and n.value == C.sizeof(out) and out.value == sign*expected,
                                        f'{context} read rc={rc} got {out.value}')
                            ok(free_st, st, 0)
                log('PASS floating limits', route, code, int(exact))
            # Halfway between adjacent binary32 values. The last decimal
            # digit must survive until the one rounding to single precision.
            midpoint = '1.000000059604644775390625'
            for literal, want in (
                    (midpoint, 1.0),
                    (midpoint + '1', 1.0 + 2**-23),
                    ('-' + midpoint + '1', -1.0 - 2**-23),
                    ('1.0000001788139343261718749', 1.0 + 2**-23),
                    ('1.000000178813934326171875', 1.0 + 2**-22)):
                src = C.create_string_buffer(literal.encode('ascii'))
                for target in (12, 7):
                    ok(bind, st, 1, 1, 1, target, 64 if target == 12 else 7, 0,
                       src, len(src), None)
                    ok(repeat, st)
                    ok(fetch, st)
                    out, n = C.c_float(), L()
                    ok(data, st, 1, 7, C.byref(out), 4, C.byref(n))
                    require(n.value == 4 and out.value == want,
                            f'SQL type {target} input {literal}: expected {want}, got {out.value}')
                    ok(free_st, st, 0)
            for code, kind in ((7, C.c_float), (8, C.c_double)):
                for target in (7, 8, 3, 12):
                    src, length = kind(), L(C.sizeof(kind))
                    ok(bind, st, 1, 1, code, target, 15, 2 if target == 3 else 0,
                       C.byref(src), C.sizeof(src), C.byref(length))
                    for value in (float('inf'), -float('inf'), float('nan')):
                        src.value = value
                        require(repeat(st) == -1, f'Accepted {value} C={code} SQL={target}')
                        diagnostic(3, st, '22003')
                    # NULL must take precedence over the NaN still in the buffer.
                    length.value = -1
                    ok(repeat, st)
                    ok(fetch, st)
                    result, size = kind(42), L()
                    ok(data, st, 1, code, C.byref(result), C.sizeof(result), C.byref(size))
                    require(size.value == -1, 'Expected SQL_NULL_DATA')
                    ok(free_st, st, 0)
                    length.value, src.value = C.sizeof(src), 1.25
                    ok(repeat, st)
                    ok(fetch, st)
                    ok(data, st, 1, code, C.byref(result), C.sizeof(result), C.byref(size))
                    require(result.value == 1.25 and size.value == C.sizeof(result),
                            f'Reuse after NaN C={code} SQL={target}')
                    ok(free_st, st, 0)
                for raw in (b'NaN', b'Inf', b'-Infinity', b'1,25', b'0x1p2',
                            b'1e+', b'1.2.3', b'1\x002', b'  ', b'.'):
                    for ctype, src, count in ((1, C.create_string_buffer(raw), len(raw)),
                                              (-8, wide(raw.decode('ascii')), 2*len(raw))):
                        length = L(count)
                        for target in (code, 12):
                            context = f'{raw!r} C={ctype} SQL={target} result={code}'
                            ok(bind, st, 1, 1, ctype, target, 15, 0, src, C.sizeof(src), C.byref(length))
                            if target == code:
                                require(repeat(st) == -1, 'Accepted parameter ' + context)
                            else:
                                ok(repeat, st)
                                ok(fetch, st)
                                result, size = kind(42), L()
                                rc = data(st, 1, code, C.byref(result), C.sizeof(result), C.byref(size))
                                require(rc == -1 and result.value == 42, 'Invalid read ' + context)
                            diagnostic(3, st, '22018')
                            if target == 12:
                                ok(free_st, st, 0)
                log('PASS special numbers', route, code, int(exact))
            # Exercise mixed storage classes and repeated bound fetches.
            ok(free_st, st, 3)
            column = fn('SQLBindCol', P, U, S, P, L, P)
            flag = fn('SQLSetStmtAttrW', P, I, P, I)
            ok(free_st, st, 1)
            st = P()
            ok(alloc_st, db, C.byref(st))
            ok(flag, st, 6, 0 if 'StepAPI=1' in connection else 3, 0)
            ok(execute, st, wide('CREATE TABLE read_fp(id INTEGER PRIMARY KEY, v)'), -3)
            ok(prepare, st, wide('INSERT INTO read_fp(v) VALUES(?)'), -3)
            source = C.c_double()
            ok(bind, st, 1, 1, 8, 8, 0, 0, C.byref(source), 8, None)
            values = [1.0 + 2**-24, 1.0 + 3*2**-24, -1.0 - 2**-24, 1.0000000000000002]
            for value in values:
                source.value = value
                ok(repeat, st)
            ok(free_st, st, 3)
            ok(execute, st, wide("INSERT INTO read_fp(v) VALUES('1.0000000596046447753906251'),(NULL)"), -3)
            out, n = C.c_float(), L()
            ok(column, st, 2, 7, C.byref(out), 4, C.byref(n))
            ok(execute, st, wide('SELECT id,v FROM read_fp ORDER BY id'), -3)
            for want in [C.c_float(v).value for v in values] + [1.0 + 2**-23]:
                ok(fetch, st)
                require(n.value == 4 and out.value == want, f'Bound FLOAT {out.value} != {want}')
            ok(fetch, st)
            require(n.value == -1 and fetch(st) == 100, 'Bound NULL and end of REAL rows')
            log('PASS bound REAL', route, 'step' if 'StepAPI=1' in connection else 'static')
            ok(free_st, st, 0)
            ok(free_st, st, 2)
            ok(column, st, 1, 7, C.byref(out), 4, C.byref(n))
            # Integer arithmetic keeps the test oracle independent of binary64.
            rows = []
            for power in range(24, 63):
                step = 1 << (power - 23)
                for index in (0, 1):
                    lower = (1 << power) + index*step
                    for delta in (-1, 0, 1):
                        x = lower + step//2 + delta
                        upper = delta > 0 or (delta == 0 and index == 1)
                        for sign in (1, -1):
                            rows.append((sign*x, sign*(lower + (step if upper else 0))))
            rows.extend([(-2**63, -2**63), (2**63-1, 2**63)])
            # Exercise both SQLite INTEGER and its decimal TEXT equivalent.
            for expr in ('x', 'CAST(x AS TEXT)'):
                literals = ','.join(f'({i},{v})' for i, (v, _) in enumerate(rows))
                query = (f'WITH t(i,x) AS (VALUES {literals}) '
                         f'SELECT {expr},{expr} FROM t ORDER BY i')
                ok(execute, st, wide(query), -3)
                for value, expected in rows:
                    ok(fetch, st)
                    got, size = C.c_float(), L()
                    ok(data, st, 2, 7, C.byref(got), 4, C.byref(size))
                    require(n.value == size.value == 4 and out.value == got.value == expected,
                            f'{expr} {value} expected {expected} bound {out.value} get {got.value}')
                require(fetch(st) == 100, 'Extra integer rows')
                ok(free_st, st, 0)
            log('PASS integer FLOAT', route, 'step' if 'StepAPI=1' in connection else 'static')
            ok(free_st, st, 2)
            for literal in ('1e999', '-1e999'):
                for code, kind in ((7, C.c_float), (8, C.c_double), (-25, C.c_int64)):
                    ok(execute, st, wide('SELECT ' + literal), -3)
                    ok(fetch, st)
                    result, size = kind(42), L()
                    rc = data(st, 1, code, C.byref(result), C.sizeof(result), C.byref(size))
                    require(rc == -1 and result.value == 42, f'Infinite REAL {literal} C={code}')
                    diagnostic(3, st, '22003')
                    ok(free_st, st, 0)
            log('PASS infinite REAL', route, 'step' if 'StepAPI=1' in connection else 'static')
            # Mixed rowsets must preserve valid neighbors and advance past errors.
            status, count = (U * 4)(), C.c_size_t()
            ok(flag, st, 27, 4, 0)
            ok(flag, st, 25, status, 0)
            ok(flag, st, 26, C.byref(count), 0)
            for code, kind in ((7, C.c_float), (8, C.c_double)):
                class Row(C.Structure):
                    _fields_ = [('value', kind), ('length', L)]

                for stride in (0, C.sizeof(Row)):
                    rows = (Row * 4)()
                    values, lengths = (kind * 4)(), (L * 4)()
                    ok(flag, st, 5, stride, 0)
                    ok(column, st, 1, code, C.byref(rows) if stride else values, C.sizeof(kind),
                       C.byref(rows, Row.length.offset) if stride else lengths)
                    sql = ("WITH t(i,x) AS (VALUES (1,'1.25'),(2,'bad'),(3,NULL),(4,'-2.5'),"
                           "(5,'1e999'),(6,'3.5'),(7,'-1e999'),(8,'4'),(9,'bad'),(10,'bad'),(11,'bad'),(12,'bad'),(13,'5'),(14,NULL)) "
                           "SELECT x FROM t ORDER BY i")
                    ok(execute, st, wide(sql), -3)
                    for batch, (states, expected, error) in enumerate((
                            ([0, 5, 0, 0], [1.25, None, None, -2.5], '22018'),
                            ([5, 0, 5, 0], [None, 3.5, None, 4], '22003'),
                            ([5, 5, 5, 5], [None]*4, '22018'),
                            ([0, 0, 3, 3], [5, None], None))):
                        rc = fetch(st)
                        context = f'{route} C={code} stride={stride} batch={batch}'
                        require(rc == (-1 if states == [5]*4 else int(bool(error))) and count.value == len(expected)
                                and list(status) == states,
                                f'{context} rc={rc} count={count.value} status={list(status)}')
                        if error:
                            diagnostic(3, st, error)
                        for i, want in enumerate(expected):
                            if states[i] == 5:
                                continue
                            value = rows[i].value if stride else values[i]
                            length = rows[i].length if stride else lengths[i]
                            require(length == -1 if want is None else
                                    length == C.sizeof(kind) and value == want,
                                    f'{context} slot={i} value={value} length={length}')
                    require(fetch(st) == 100 and count.value == 0, 'Mixed rowset EOF')
                    ok(free_st, st, 0)
                    ok(free_st, st, 2)
            log('PASS mixed rowsets', route, 'step' if 'StepAPI=1' in connection else 'static')
            # Read every record in both directions without consuming it.
            field = fn('SQLGetDiagFieldW', S, P, S, S, P, S, P)
            record = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
            ansi = fn('SQLGetDiagRec', S, P, S, P, P, P, S, P) if driver else None

            def verify_records(expected):
                total = I(-1)
                ok(field, 3, st, 0, 2, C.byref(total), 0, None)
                require(total.value == len(expected), f'{route} records={total.value} expected {expected}')
                state, msg = C.create_string_buffer(12), C.create_string_buffer(512)
                for order in (range(1, len(expected)+1), range(len(expected), 0, -1)):
                    for index in order:
                        row, col = L(-1), I(-1)
                        ok(record, 3, st, index, state, None, msg, 256, None)
                        ok(field, 3, st, index, -1248, C.byref(row), 0, None)
                        ok(field, 3, st, index, -1247, C.byref(col), 0, None)
                        actual = (state.raw[:10].decode('utf-16le'), row.value, col.value)
                        if ansi:
                            ok(ansi, 3, st, index, state, None, msg, 256, None)
                            require(state.value.decode('ascii') == actual[0], 'ANSI and Unicode SQLSTATE differ')
                        require(actual == expected[index-1],
                                f'{route} record {index} got {actual} expected {expected[index-1]}')
                require(record(3, st, len(expected)+1, state, None, msg, 256, None) == 100,
                        'Unexpected extra fetch diagnostic')

            ok(flag, st, 5, 0, 0)
            left, right = (C.c_float * 4)(), (C.c_double * 4)()
            lens1, lens2 = (L * 4)(), (L * 4)()
            ok(column, st, 1, 7, left, 4, lens1)
            ok(column, st, 2, 8, right, 8, lens2)
            query = ("WITH t(i,x,y) AS (VALUES (1,'1','bad'),(2,'1e99','2'),"
                     "(3,'3','4'),(4,'4','1e999'),(5,'bad','5'),(6,'6','bad'),"
                     "(7,'1e99','7'),(8,'8','1e999'),(9,'9','10')) "
                     "SELECT x,y FROM t ORDER BY i")
            ok(execute, st, wide(query), -3)
            require(fetch(st) == 1 and list(status) == [5, 5, 0, 5], 'Partial fetch diagnostics')
            verify_records([('22018', 1, 2), ('22003', 2, 1), ('22003', 4, 2)])
            require(fetch(st) == -1 and list(status) == [5]*4, 'Failed fetch diagnostics')
            verify_records([('22018', 1, 1), ('22018', 2, 2), ('22003', 3, 1), ('22003', 4, 2)])
            require(fetch(st) == 0 and count.value == 1 and left[0] == 9 and right[0] == 10,
                    'Successful fetch after diagnostics')
            verify_records([])
            ok(free_st, st, 0)
            ok(free_st, st, 2)
            log('PASS row diagnostics', route, 'step' if 'StepAPI=1' in connection else 'static')
            # A warning in one column must not hide an error in the next.
            for text_type, unit, encoding in ((1, 1, 'ascii'), (-8, 2, 'utf-16le')):
                width = 4*unit
                strings = C.create_string_buffer(width*4)
                integers = (I * 4)(-99, -99, -99, -99)
                ok(column, st, 1, text_type, strings, width, lens1)
                ok(column, st, 2, -16, integers, C.sizeof(I), None)
                query = ("WITH t(i,x,y) AS (VALUES (1,'abcdef','1.75'),(2,'ok','bad'),"
                         "(3,'xyz','3'),(4,'four',NULL),(5,'five','-5.5'),"
                         "(6,NULL,'6'),(7,'7','7.5'),(8,'eight','8'),(9,'ok','9')) "
                         "SELECT x,y FROM t ORDER BY i")
                ok(execute, st, wide(query), -3)
                context = f'{route} text type {text_type}'
                for batch, (states, lengths, numbers, messages) in enumerate((
                        ([6, 5, 0, 5], [6, 2, 3, 4], [1, -99, 3, -99],
                         [('01004', 1, 1), ('01S07', 1, 2), ('22018', 2, 2),
                          ('01004', 4, 1), ('22002', 4, 2)]),
                        ([6, 0, 6, 6], [4, -1, 1, 5], [-5, 6, 7, 8],
                         [('01004', 1, 1), ('01S07', 1, 2), ('01S07', 3, 2), ('01004', 4, 1)]),
                        ([0, 3, 3, 3], [2], [9], []))):
                    rc = fetch(st)
                    require(rc == int(bool(messages)) and list(status) == states and count.value == len(numbers),
                            f'{context} batch {batch} rc={rc} status={list(status)} count={count.value}')
                    verify_records(messages)
                    expected = [n*unit if n >= 0 else n for n in lengths]
                    require(lens1[:len(expected)] == expected and integers[:len(numbers)] == numbers,
                            f'{context} batch {batch} lengths={list(lens1)} integers={list(integers)}')
                    prefix = ('abc', 'fiv', 'ok')[batch]
                    require(strings.raw.startswith((prefix+'\0').encode(encoding)), context + ' prefix')
                ok(free_st, st, 0)
                ok(free_st, st, 2)
            log('PASS mixed warnings', route, 'step' if 'StepAPI=1' in connection else 'static')
            # Keep each UTF-16 chunk independently decodable.
            ok(flag, st, 27, 1, 0)
            pair = chr(0x1f642)
            query = "SELECT 'A'||char(128578)||'B'"
            ok(execute, st, wide(query), -3)
            ok(fetch, st)
            for capacity, remaining, payload, rc in (
                    (7, 8, 'A', 1), (4, 6, '', 1), (6, 6, pair, 1), (4, 2, 'B', 0)):
                buf, length = C.create_string_buffer(12), L()
                C.memset(buf, 165, 12)
                result = data(st, 1, -8, buf, capacity, C.byref(length))
                prefix = (payload + '\0').encode('utf-16le')
                require(result == rc and length.value == remaining and buf.raw.startswith(prefix)
                        and buf.raw[capacity:] == b'\xa5'*(12-capacity),
                        f'UTF16 chunk {capacity} rc={result} length={length.value} {buf.raw.hex()}')
                if rc:
                    diagnostic(3, st, '01004')
            require(data(st, 1, -8, buf, 12, C.byref(length)) == 100, 'UTF16 end')
            ok(free_st, st, 0)
            for capacity, payload in ((6, 'A'), (8, 'A'+pair), (10, 'A'+pair+'B')):
                buf = C.create_string_buffer(12)
                ok(column, st, 1, -8, buf, capacity, C.byref(length))
                ok(execute, st, wide(query), -3)
                result = fetch(st)
                require(result == int(capacity < 10) and length.value == 8
                        and buf.raw.startswith((payload+'\0').encode('utf-16le')),
                        f'UTF16 bound {capacity} rc={result} length={length.value} {buf.raw.hex()}')
                if result:
                    diagnostic(3, st, '01004')
                ok(free_st, st, 0)
                ok(free_st, st, 2)
            log('PASS UTF16 chunks', route, 'step' if 'StepAPI=1' in connection else 'static')
            if 'OEMCP=0;' in connection:
                for point in (0x416, 0x20ac, 0x1f642):
                    raw = chr(point).encode('utf-8')
                    query = f"SELECT 'A'||char({point})||'B'"
                    ok(execute, st, wide(query), -3)
                    ok(fetch, st)
                    for capacity, remaining, payload, rc in (
                            (len(raw)+1, len(raw)+2, b'A', 1),
                            (len(raw), len(raw)+1, b'', 1),
                            (len(raw)+1, len(raw)+1, raw, 1), (2, 1, b'B', 0)):
                        buf = C.create_string_buffer(12)
                        C.memset(buf, 165, len(buf))
                        result = data(st, 1, 1, buf, capacity, C.byref(length))
                        require(result == rc and length.value == remaining and buf.value == payload
                                and buf.raw[capacity:] == b'\xa5'*(12-capacity),
                                f'UTF8 {point} size={capacity} rc={result} n={length.value} {buf.raw.hex()}')
                        if rc:
                            diagnostic(3, st, '01004')
                    require(data(st, 1, 1, buf, 12, C.byref(length)) == 100, 'UTF8 end')
                    ok(free_st, st, 0)
                    for capacity in range(2, len(raw)+4):
                        buf = C.create_string_buffer(capacity)
                        ok(column, st, 1, 1, buf, capacity, C.byref(length))
                        ok(execute, st, wide(query), -3)
                        result = fetch(st)
                        full = b'A'+raw+b'B'
                        prefix = full[:capacity-1].decode('utf-8', 'ignore').encode('utf-8')
                        require(result == int(capacity <= len(full)) and buf.value == prefix
                                and length.value == len(full), f'UTF8 bound {capacity} {buf.raw.hex()}')
                        ok(free_st, st, 0)
                        ok(free_st, st, 2)
                log('PASS UTF8 chunks', route, 'step' if 'StepAPI=1' in connection else 'static')
                # The cap counts source bytes before text conversion. Binary
                # retrieval retains every byte, including partial characters.
                raw = (pair + '\0' + chr(0x416) + chr(0x20ac) + 'Z').encode('utf-8')
                ok(execute, st, wide('CREATE TABLE capped(t TEXT, b BLOB)'), -3)
                blob = f"X'{raw.hex()}'"
                ok(execute, st, wide(f'INSERT INTO capped VALUES(CAST({blob} AS TEXT),{blob})'), -3)
                for cap in [*range(1, len(raw)+2), 0]:
                    ok(flag, st, 3, cap, 0)
                    source = raw[:cap] if cap else raw
                    text = source.decode('utf-8', 'ignore')
                    for expr, code, codec, term, capacity in (
                            ('t', 1, 'utf-8', 1, 5), ('t', -8, 'utf-16le', 2, 6),
                            ('t', -2, None, 0, 3), ('b', -2, None, 0, 3)):
                        expected = text.encode(codec) if codec else source
                        context = f'{route} cap={cap} {expr} C={code}'
                        original = expected
                        query = wide(f"SELECT {expr},'Z' FROM capped")
                        buf = C.create_string_buffer(40)
                        ok(column, st, 1, code, buf, len(buf), C.byref(length))
                        ok(execute, st, query, -3)
                        rc = fetch(st)
                        require(rc == 0 and length.value == len(expected)
                                and buf.raw.startswith(expected + bytes(term)),
                                f'{context} bound rc={rc} n={length.value} {buf.raw.hex()}')
                        ok(free_st, st, 0)
                        ok(free_st, st, 2)
                        ok(execute, st, query, -3)
                        ok(fetch, st)
                        while True:
                            if expected:
                                # Neither repeated length probes nor a terminator-only
                                # text buffer may consume any part of the next scalar.
                                for size in ((0, 0, term) if term else (0, 0)):
                                    C.memset(buf, 165, len(buf))
                                    length.value = -99
                                    rc = data(st, 1, code, buf, size, C.byref(length))
                                    require(rc == 1 and length.value == len(expected)
                                            and buf.raw == bytes(size) + b'\xa5'*(len(buf)-size),
                                            f'{context} probe {size} rc={rc} n={length.value} {buf.raw.hex()}')
                                    diagnostic(3, st, '01004')
                            C.memset(buf, 165, len(buf))
                            rc = data(st, 1, code, buf, capacity, C.byref(length))
                            part = expected[:capacity-term]
                            if codec:
                                part = part.decode(codec, 'ignore').encode(codec)
                            more = len(part) < len(expected)
                            require(rc == int(more) and length.value == len(expected)
                                    and buf.raw.startswith(part + bytes(term))
                                    and buf.raw[capacity:] == b'\xa5'*(len(buf)-capacity),
                                    f'{context} chunk rc={rc} n={length.value} {buf.raw.hex()}')
                            if not more:
                                break
                            require(part, context + ' no progress')
                            diagnostic(3, st, '01004')
                            expected = expected[len(part):]
                        require(data(st, 1, code, buf, capacity, C.byref(length)) == 100, context + ' EOF')
                        require(data(st, 1, code, buf, capacity, C.byref(length)) == 100,
                                context + ' repeated EOF')
                        marker = "Z".encode(codec or "ascii")
                        for index, wanted in ((2, marker), (1, original)):
                            C.memset(buf, 165, len(buf))
                            rc = data(st, index, code, buf, len(buf), C.byref(length))
                            require(rc == 0 and length.value == len(wanted)
                                    and buf.raw.startswith(wanted + bytes(term)),
                                    f'{context} restart column {index} rc={rc} n={length.value}')
                        ok(free_st, st, 0)
                log('PASS capped chunks', route, 'step' if 'StepAPI=1' in connection else 'static')
                log('PASS length probes', route, 'step' if 'StepAPI=1' in connection else 'static')
                # Rejected calls must not consume a pending stream or reopen
                # a completed one. Fetching another row starts at offset zero.
                for code, unit, codec in ((1, 1, 'ascii'), (-8, 2, 'utf-16le'), (-2, 1, None)):
                    query = ("SELECT 'abcdef','bad','999999999999',NULL "
                             "UNION ALL SELECT 'UVWXYZ','bad','999999999999',NULL")
                    ok(execute, st, wide(query), -3)
                    for text in ('abcdef', 'UVWXYZ'):
                        ok(fetch, st)
                        raw = text.encode(codec or 'ascii')
                        term = unit if codec else 0
                        capacity = 2*unit + term
                        buf = C.create_string_buffer(32)
                        context = f'{route} C={code} row={text}'
                        for part in range(3):
                            C.memset(buf, 165, len(buf))
                            rc = data(st, 1, code, buf, capacity, C.byref(length))
                            start = part*2*unit
                            require(rc == int(part < 2) and length.value == len(raw)-start
                                    and buf.raw[:capacity] == raw[start:start+2*unit] + bytes(term),
                                    f'{context} part={part} rc={rc} n={length.value} {buf.raw.hex()}')
                            if rc:
                                diagnostic(3, st, '01004')
                            for col, target, size, state in ((1, code, -1, 'HY090'),
                                                             (2, -16, 4, '22018'),
                                                             (3, -16, 4, '22003'),
                                                             (4, code, 16, '22002')):
                                indicator = None if col == 4 else C.byref(length)
                                rc = data(st, col, target, buf, size, indicator)
                                require(rc == -1, f'{context} col={col} expected {state} rc={rc}')
                                diagnostic(3, st, state)
                        require(data(st, 1, code, buf, 32, C.byref(length)) == 100,
                                context + ' completed stream reopened')
                        require(data(st, 4, code, buf, 32, C.byref(length)) == 0 and length.value == -1,
                                context + ' NULL retry')
                        require(data(st, 1, code, buf, 32, C.byref(length)) == 0
                                and length.value == len(raw) and buf.raw[:len(raw)] == raw,
                                context + ' restart after NULL')
                    ok(free_st, st, 0)
                log('PASS stream recovery', route, 'step' if 'StepAPI=1' in connection else 'static')
                scroll = fn('SQLFetchScroll', P, S, L)
                position = fn('SQLSetPos', P, C.c_size_t, U, U)
                stepped = 'StepAPI=1' in connection
                samples = ('abcdef', 'GHIJKL', 'mnopqr', 'STUVWX', 'yz0123')
                for code, codec, term in ((1, 'utf-8', 1), (-8, 'utf-16le', 2), (-2, 'ascii', 0)):
                    expr = 'CAST(x AS BLOB)' if code == -2 else 'x'
                    literals = ','.join(f"({i},'{v}')" for i, v in enumerate(samples))
                    query = f'WITH t(i,x) AS (VALUES {literals}) SELECT {expr} FROM t ORDER BY i'

                    def fragment(index, offset=0):
                        expected = samples[index][offset:].encode(codec)
                        size = len(samples[index][:2].encode(codec))
                        buf = C.create_string_buffer(16)
                        rc = data(st, 1, code, buf, size+term, C.byref(length))
                        require(rc == int(len(expected) > size) and length.value == len(expected)
                                and buf.raw[:size+term] == expected[:size]+bytes(term),
                                f'{route} C={code} row={index} offset={offset} rc={rc} '
                                f'length={length.value} value={buf.raw.hex()}')
                        if rc:
                            diagnostic(3, st, '01004')

                    ok(prepare, st, wide(query), -3)
                    ok(repeat, st)
                    for index in range(len(samples)):
                        ok(fetch, st)
                        fragment(index)
                    ok(free_st, st, 0)
                    ok(repeat, st)
                    ok(fetch, st)
                    fragment(0)
                    fragment(0, 2)
                    if not stepped:
                        for orientation, distance, index in (
                                (5, 4, 3), (4, 0, 2), (6, 0, 2), (3, 0, 4), (2, 0, 0)):
                            ok(scroll, st, orientation, distance)
                            fragment(index)
                    ok(free_st, st, 0)
                    if not stepped:
                        ok(flag, st, 27, 3, 0)
                        ok(repeat, st)
                        ok(fetch, st)
                        for slot in (3, 1, 2, 2):
                            ok(position, st, slot, 0, 0)
                            fragment(slot-1)
                        ok(fetch, st)
                        require(count.value == 2, 'Expected short final rowset')
                        ok(position, st, 2, 0, 0)
                        fragment(4)
                        require(position(st, 3, 0, 0) == -1, 'Position beyond final rowset')
                        diagnostic(3, st, 'HY107')
                        fragment(4, 2)
                        fragment(4, 4)
                        ok(position, st, 1, 0, 0)
                        fragment(3)
                        ok(free_st, st, 0)
                        ok(flag, st, 27, 1, 0)
                log('PASS stream movement', route, 'step' if stepped else 'static')
                for raw in (b'A\x80B', b'\xc0\x80', b'\xe0\x80\x80', b'\xed\xa0\x80',
                            b'\xf4\x90\x80\x80', b'\xf0\x90\x80', b'\x80'*8):
                    ok(execute, st, wide(f"SELECT CAST(X'{raw.hex()}' AS TEXT)"), -3)
                    ok(fetch, st)
                    for i, value in enumerate(raw):
                        result = data(st, 1, 1, buf, 2, C.byref(length))
                        require(result == int(i+1 < len(raw)) and buf.raw[0] == value,
                                f'Malformed UTF8 {raw} offset={i}')
                    ok(free_st, st, 0)
            log('PASS floating reads', route, int(exact))
        finally:
            if st.value:
                free_st(st, 1)
            disconnect(db)
            free_db(db)

    def numeric_writes():
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        prepare, repeat = fn('SQLPrepareW', P, P, I), fn('SQLExecute', P)
        request, put = fn('SQLParamData', P, P), fn('SQLPutData', P, P, L)
        attribute = fn('SQLGetStmtAttrW', P, I, P, I, P)
        setting = fn('SQLSetStmtAttrW', P, I, P, I)
        field = fn('SQLSetDescFieldW', P, S, S, P, I)
        db, st, apd = P(), P(), P()
        raw, lengths = C.create_string_buffer(90), (L * 5)()
        expected = []

        def pack(number, offset=0):
            # The APD supplies precision and scale independently of these bytes.
            value = bytes([38, 0, int(number >= 0)]) + abs(number).to_bytes(16, 'little')
            C.memmove(C.addressof(raw) + 1 + offset, value, 19)

        def parameter(scale, target=12, size=200, places=0):
            ok(bind, st, 1, 1, 2, target, size, places, C.byref(raw, 1), 19, lengths)
            if scale:
                ok(field, apd, 1, 1006, scale, 0)

        def reject(state):
            require(repeat(st) == -1, 'Expected numeric failure ' + state)
            diagnostic(3, st, state)

        ok(alloc_db, env, C.byref(db))
        try:
            ok(connect, db, None, wide(driver + 'Database=:memory:;MultiStatements=1;'), -3, None, 0, None, 0)
            ok(alloc_st, db, C.byref(st))
            ok(execute, st, wide('CREATE TABLE amounts(v TEXT)'), -3)
            ok(prepare, st, wide('INSERT INTO amounts VALUES(?)'), -3)
            ok(attribute, st, 10011, C.byref(apd), C.sizeof(P), None)
            # A character buffer still follows the character conversion rules.
            text_input = C.create_string_buffer(b"127.9")
            lengths[0] = 5
            ok(bind, st, 1, 1, 1, -6, 3, 0, text_input, 6, lengths)
            reject("22001")
            lengths[0] = 0
            # Bind decimal literals as ANSI and UTF-16, using byte lengths.
            for ctype, encoding, target in ((1, 'ascii', 3), (-8, 'utf-16le', 2)):
                for literal, precision, scale, result in (
                        ('12x', 5, 2, '22018'), ('12\0x', 5, 2, '22018'),
                        ('', 5, 2, '22018'), ('1e+', 5, 2, '22018'),
                        ('1234', 5, 2, '22001'), ('1.201', 5, 2, '22001'),
                        ('12345', 3, -2, '22001'), ('1e999999', 38, 0, '22001'),
                        ('  +001.2300e1 ', 5, 2, '12.30'), ('-.0', 3, 2, '0.00'),
                        ('-12300', 3, -2, '-12300'), ('9'*38, 38, 0, '9'*38)):
                    payload = literal.encode(encoding)
                    text_input = C.create_string_buffer(payload + bytes(2))
                    lengths[0] = len(payload)
                    ok(bind, st, 1, 1, ctype, target, precision, scale,
                       text_input, len(text_input), lengths)
                    if result in ('22018', '22001'):
                        reject(result)
                    else:
                        ok(repeat, st)
                        expected.append(result)
                lengths[0] = -2
                token = P()
                ok(bind, st, 1, 1, ctype, target, 8, 3, text_input, len(text_input), lengths)
                require(repeat(st) == 99, 'Deferred decimal text')
                require(request(st, C.byref(token)) == 99, 'Deferred decimal token')
                for part in ('-12.', '34e', '-1'):
                    chunk = part.encode(encoding)
                    ok(put, st, C.create_string_buffer(chunk), len(chunk))
                ok(request, st, C.byref(token))
                expected.append('-1.234')
            lengths[0] = 0
            # SQL_C_DEFAULT maps to character input for SQL_DECIMAL.
            literals = C.create_string_buffer(b'1.2\0xxxx-34e-1\0xignored\0')
            lengths[:3] = [-3, -3, -1]
            ok(setting, st, 22, 3, 0)
            ok(bind, st, 1, 1, 99, 3, 5, 2, literals, 8, lengths)
            ok(repeat, st)
            expected.extend(['1.20', '-3.40', None])
            ok(setting, st, 22, 1, 0)
            lengths[0] = 0
            # Check both ends after truncation, including BIGINT beyond 2**53.
            for target, bits, size in ((-6, 8, 3), (5, 16, 5), (4, 32, 10), (-5, 64, 19)):
                limit = 1 << (bits - 1)
                parameter(1, target, size)
                for number, want in ((10*limit-1, limit-1), (-10*limit-9, -limit), (-9, 0)):
                    pack(number)
                    require(repeat(st) == 0, f'Integer conversion {bits} bits, {number}/10')
                    expected.append(str(want))
                for overflow in (limit, -limit-1):
                    pack(overflow*10)
                    reject('22003')
            parameter(-1, 4, 10)
            pack(-123)
            ok(repeat, st)
            expected.append('-1230')
            parameter(0, -5, 19)
            pack(10**38-1)
            reject('22003')
            pack(9007199254740993)
            ok(repeat, st)
            expected.append('9007199254740993')
            # Integer C types have no APD scale. SQL target scale applies.
            def integer(value, code, ctype, target, size, scale, want=None, error=None):
                source = ctype(value)
                ok(bind, st, 1, 1, code, target, size, scale,
                   C.byref(source), C.sizeof(source), lengths)
                if error:
                    reject(error)
                else:
                    require(repeat(st) == 0, f'Integer source {value} target {target}')
                    expected.append(want)

            maximum = 2**64 - 1
            integer(maximum, -27, C.c_uint64, 2, 20, 0, str(maximum))
            integer(maximum, -27, C.c_uint64, 12, 20, 0, str(maximum))
            integer(maximum, -27, C.c_uint64, -9, 20, 0, str(maximum))
            integer(maximum, -27, C.c_uint64, 3, 23, 3, str(maximum) + '.000')
            integer(maximum, -27, C.c_uint64, 2, 19, 0, error='22003')
            integer(maximum, -27, C.c_uint64, -5, 19, 0, error='22003')
            integer(maximum, -27, C.c_uint64, 12, 19, 0, error='22001')
            for code, ctype in ((-28, C.c_uint8), (-17, C.c_uint16),
                                (-18, C.c_uint32), (-27, C.c_uint64),
                                (-26, C.c_int8), (-15, C.c_int16),
                                (-16, C.c_int32), (-25, C.c_int64)):
                bits = 8*C.sizeof(ctype)
                v = 2**bits-1 if ctype(-1).value > 0 else -(2**(bits-1))
                integer(v, code, ctype, 3, 22, 2, str(v) + '.00')
            integer(-12345, -16, C.c_int32, 2, 3, -2, '-12300')
            integer(-1000, -15, C.c_int16, 2, 4, 1, error='22003')
            integer(-100, -15, C.c_int16, 12, 3, 0, error='22001')
            pack(10**38-1)
            parameter(0, 2, 38)
            ok(repeat, st)
            expected.append('9'*38)
            pack(10**38)
            reject('22003')
            pack(-12345)
            parameter(3, 3, 4, 2)
            ok(repeat, st)
            expected.append('-12.34')
            pack(7958610642538242)
            parameter(0, 2, 16, -1)
            ok(repeat, st)
            expected.append("7958610642538240")
            parameter(3, 3, 4, 2)
            pack(100000)
            reject('22003')
            pack(-1200)
            parameter(3, 2, 8, 4)
            ok(repeat, st)
            expected.append('-1.2000')
            parameter(3, 12, 4)
            reject('22001')
            parameter(3)
            raw[3] = 2
            reject('22018')
            pack(1)
            parameter(127)
            ok(repeat, st)
            expected.append('0.' + '0'*126 + '1')
            pack(1-10**38)
            parameter(-128)
            ok(repeat, st)
            expected.append('-' + '9'*38 + '0'*128)
            parameter(2)
            lengths[0] = -2
            token = P()
            require(repeat(st) == 99, 'Numeric SQL_NEED_DATA')
            require(request(st, C.byref(token)) == 99 and token.value == C.addressof(raw)+1,
                    'Numeric parameter token')
            pack(-456)
            ok(put, st, C.byref(raw, 1), 19)
            ok(request, st, C.byref(token))
            expected.append('-4.56')
            lengths[:3] = [0, 0, -1]
            ok(setting, st, 22, 3, 0)
            pack(120)
            pack(-1, 19)
            ok(repeat, st)
            expected.extend(['1.20', '-0.01', None])
            ok(setting, st, 22, 2, 0)
            ok(setting, st, 18, 32, 0)
            parameter(0)
            pack(9007199254740993)
            pack(-17, 32)
            ok(repeat, st)
            expected.extend(['9007199254740993', '-17'])
            ok(free_st, st, 3)
            ok(setting, st, 22, 1, 0)
            ok(setting, st, 18, 0, 0)
            more = fn('SQLMoreResults', P)
            ok(prepare, st, wide('INSERT INTO amounts VALUES(?); INSERT INTO amounts VALUES(?)'), -3)
            parameter(1)
            pack(45)
            ok(bind, st, 2, 1, 2, 12, 200, 0, C.byref(raw, 33), 19, lengths)
            ok(field, apd, 2, 1006, 3, 0)
            pack(-700, 32)
            ok(repeat, st)
            pack(777, 32)
            ok(more, st)
            require(more(st) == 100, 'Numeric batch end')
            expected.extend(['4.5', '-0.700'])
            ok(free_st, st, 3)
            column = fn('SQLBindCol', P, U, S, P, L, P)
            bulk = fn('SQLBulkOperations', P, S)
            ard = P()
            ok(free_st, st, 1)
            st = P()
            ok(alloc_st, db, C.byref(st))
            ok(setting, st, 6, 3, 0)
            ok(execute, st, wide('SELECT v FROM amounts'), -3)
            ok(column, st, 1, 2, C.byref(raw, 1), 19, lengths)
            ok(attribute, st, 10010, C.byref(ard), C.sizeof(P), None)
            ok(field, ard, 1, 1006, 2, 0)
            pack(-321)
            lengths[0] = 19
            ok(bulk, st, 4)
            expected.append('-3.21')
            ok(free_st, st, 0)
            ok(free_st, st, 2)
            ok(execute, st, wide('SELECT v FROM amounts ORDER BY rowid'), -3)
            for i, want in enumerate(expected):
                ok(fetch, st)
                text, n = C.create_string_buffer(200), L()
                ok(data, st, 1, 1, text, 200, C.byref(n))
                got = None if n.value == -1 else text.value.decode('ascii')
                require(got == want, f'Numeric row {i} expected {want}, got {got}')
            require(fetch(st) == 100, 'Unexpected numeric writes')
            ok(free_st, st, 0)
            ok(prepare, st, wide('SELECT typeof(x), x = 18446744073709551616.0 '
                                 'FROM (SELECT ? AS x)'), -3)
            source = C.c_uint64(maximum)
            lengths[0] = 8
            for target in (7, 6, 8):  # REAL, FLOAT, DOUBLE round UINT64_MAX to 2**64.
                ok(bind, st, 1, 1, -27, target, 0, 0, C.byref(source), 8, lengths)
                ok(repeat, st)
                ok(fetch, st)
                text, n = C.create_string_buffer(16), L()
                ok(data, st, 1, 1, text, 16, C.byref(n))
                require(text.value == b'real', 'Expected SQLite REAL')
                ok(data, st, 2, 1, text, 16, C.byref(n))
                require(text.value == b'1', f'Unsigned to floating target {target}')
                ok(free_st, st, 0)
            log('PASS numeric writes', route, len(expected))
        finally:
            if st.value:
                free_st(st, 1)
            disconnect(db)
            free_db(db)

    def exact_numbers():
        bind = fn('SQLBindCol', P, U, S, P, L, P)
        attribute = fn('SQLGetStmtAttrW', P, I, P, I, P)
        setting = fn('SQLSetStmtAttrW', P, I, P, I)
        field = fn('SQLSetDescFieldW', P, S, S, P, I)
        db, st, ard = P(), P(), P()
        out, length = (C.c_ubyte * 40)(), (L * 2)()

        def packed(value, precision=38, scale=0):
            return bytes([precision, scale & 255, int(value >= 0)]) + abs(value).to_bytes(16, 'little')

        def read(expr, expected, state=None, target=2):
            ok(execute, st, wide('SELECT ' + expr), -3)
            ok(fetch, st)
            C.memset(out, 165, 40)
            rc = data(st, 1, target, C.byref(out, 1), 19, length)
            wanted = 1 if state == '01S07' else -1 if state else 0
            require(rc == wanted, f'{expr} numeric rc={rc}, expected {wanted}')
            if state:
                diagnostic(3, st, state)
            if expected is not None:
                require(length[0] == 19 and bytes(out[1:20]) == expected,
                        f'{expr} got {bytes(out[1:20]).hex()} length {length[0]}')
            elif not state:
                require(length[0] == -1, 'NULL indicator')
            else:
                require(bytes(out) == bytes([165])*40, 'Error modified buffer')
            require(out[0] == out[20] == 165, 'Numeric buffer guard')
            ok(free_st, st, 0)

        ok(alloc_db, env, C.byref(db))
        try:
            ok(connect, db, None, wide(driver + 'Database=:memory:;'), -3, None, 0, None, 0)
            ok(alloc_st, db, C.byref(st))
            read("'" + '9'*38 + "'", packed(10**38-1))
            read("'-9007199254740993.99'", packed(-9007199254740993), '01S07')
            read('NULL', None)
            read("'1e38'", None, '22003')
            read("'1e9999999999'", None, '22003')
            read("'1e-9999999999'", packed(0), '01S07')
            read("'1.2.3'", None, '22018')
            read("'-0.000'", packed(0))
            ok(attribute, st, 10010, C.byref(ard), C.sizeof(P), None)
            ok(field, ard, 1, 2, 2, 0)
            ok(field, ard, 1, 1005, 5, 0)
            ok(field, ard, 1, 1006, 2, 0)
            read("'-1.234e1'", packed(-1234, 5, 2), target=-99)
            read("'1234'", None, '22003', -99)
            read("'1234'", packed(1234))
            ok(field, ard, 1, 1006, -2, 0)
            read("'12345'", packed(123, 5, -2), '01S07', -99)
            ok(setting, st, 27, 2, 0)
            ok(bind, st, 1, 2, C.byref(out, 1), 19, length)
            ok(field, ard, 1, 1005, 6, 0)
            ok(field, ard, 1, 1006, 3, 0)
            ok(execute, st, wide("SELECT '0.001' UNION ALL SELECT '-123.456'"), -3)
            C.memset(out, 165, 40)
            require(fetch(st) == 0, 'Numeric rowset')
            require(list(length) == [19, 19] and bytes(out) ==
                    b'\xa5' + packed(1, 6, 3) + packed(-123456, 6, 3) + b'\xa5',
                    f'Numeric array {list(length)} {bytes(out).hex()}')
            ok(free_st, st, 0)
            ok(setting, st, 27, 1, 0)
            ok(bind, st, 1, 2, C.byref(out, 1), 0, length)
            ok(execute, st, wide("SELECT '42'"), -3)
            require(fetch(st) == 0 and bytes(out[1:20]) == packed(42),
                    "Rebinding must reset numeric precision and scale")
            log('PASS exact numeric', route)
        finally:
            if st.value:
                free_st(st, 1)
            disconnect(db)
            free_db(db)

    def dynamic_headers():
        db, st = P(), P()
        ok(alloc_db, env, C.byref(db))
        try:
            ok(connect, db, None, wide(driver + 'Database=:memory:;MultiStatements=1;'),
               -3, None, 0, None, 0)
            ok(alloc_st, db, C.byref(st))
            prepare = fn('SQLPrepareW', P, P, I)
            repeat = fn('SQLExecute', P)
            more = fn('SQLMoreResults', P)
            for text, code, name in (
                    ('/* DELETE */ CREATE TEMP TABLE d(i INTEGER PRIMARY KEY)', 77, 'CREATE TABLE'),
                    ('CREATE UNIQUE INDEX di ON d(i)', -1, 'CREATE INDEX'),
                    ('CREATE TEMP VIEW dv AS SELECT i FROM d', 84, 'CREATE VIEW'),
                    ('-- SELECT\nINSERT INTO d VALUES(1)', 50, 'INSERT'),
                    ('WITH x(n) AS (SELECT 1), y AS (SELECT n FROM x) '
                     'UPDATE d SET i=2 WHERE i IN (SELECT n FROM y)', 82, 'UPDATE WHERE'),
                    ("SELECT 'WHERE CURRENT OF x' FROM d", 85, 'SELECT CURSOR'),
                    ('DELETE FROM d WHERE i=2', 19, 'DELETE WHERE'),
                    ('DROP VIEW dv', 36, 'DROP VIEW'),
                    ('DROP INDEX di', -2, 'DROP INDEX'),
                    ('ALTER TABLE d ADD COLUMN note TEXT', 4, 'ALTER TABLE'),
                    ('PRAGMA user_version', 0, '')):
                rc = execute(st, wide(text), -3)
                require(rc == 0, f"{name} rc={rc}")
                command_header(st, code, name, rc)
                ok(free_st, st, 0)
                if not driver:
                    command_header(st, 0, '')
            ok(prepare, st, wide('INSERT INTO d(i) VALUES(3); SELECT i FROM d; '
                                 'INSERT INTO d(i) VALUES(3)'), -3)
            if not driver:
                command_header(st, 0, '')
            ok(repeat, st)
            command_header(st, 50, 'INSERT')
            ok(more, st)
            command_header(st, 85, 'SELECT CURSOR')
            require(more(st) == -1, 'Expected duplicate key')
            command_header(st, 50, 'INSERT', -1)
            if not driver:
                diagnostic(3, st, '23000')
            ok(free_st, st, 0)
            ok(execute, st, wide('DROP TABLE d'), -3)
            command_header(st, 32, 'DROP TABLE')
            log('PASS dynamic headers', route)
        finally:
            if st.value:
                free_st(st, 1)
            disconnect(db)
            free_db(db)

    def invalid_c_types(db):
        """Direct calls expose errors that a manager may intercept first."""
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        column = fn('SQLBindCol', P, U, S, P, L, P)
        st = P()
        ok(alloc_st, db, C.byref(st))

        def reject(func, *args):
            require(func(st, *args) == -1, f'{func.__name__} accepted invalid C type')
            diagnostic(3, st, 'HY003' if version == 3 else 'S1003')

        try:
            src, dest, size = I(41), I(-1), L(-1)
            spare, marker = C.create_string_buffer(b'untouched', 64), L(123)
            ok(bind, st, 1, 1, 99, 4, 10, 0, C.byref(src), 4, None)
            ok(column, st, 1, 4, C.byref(dest), 4, C.byref(size))
            for code in (0, -99, 0x4000, 32767, -32768):
                reject(bind, 1, 1, code, 4, 10, 0, spare, len(spare), None)
                reject(column, 1, code, spare, len(spare), C.byref(marker))
            for name in ('SQLBindParam', 'SQLSetParam'):
                legacy = fn(name, P, U, S, S, C.c_size_t, S, P, P)
                reject(legacy, 1, 0x4000, 4, 10, 0, spare, None)
            ok(execute, st, wide("SELECT ? + 1, 'abcdef', NULL, 77"), -3)
            ok(fetch, st)
            require((dest.value, size.value) == (42, 4), 'Failed rebind replaced valid binding')

            part = C.create_string_buffer(4)
            require(data(st, 2, 1, part, len(part), C.byref(size)) == 1, 'Expected truncation')
            require(part.value == b'abc', 'First chunk')
            # Even a failed request on another column must not reset the stream.
            for col, code in ((2, 0x4000), (3, 32767), (4, -32768)):
                reject(data, col, code, spare, len(spare), C.byref(marker))
            require(spare.value == b'untouched' and marker.value == 123, 'Rejected call wrote output')
            ok(data, st, 2, 1, part, len(part), C.byref(size))
            require(part.value == b'def', 'Lost continuation after invalid C type')
            reject(data, 2, 0x4000, spare, len(spare), C.byref(marker))
            require(data(st, 2, 1, part, len(part), C.byref(size)) == 100, 'Lost end of data')
            ok(data, st, 3, 1, spare, len(spare), C.byref(marker))
            require(marker.value == -1, 'NULL retry')
            ok(data, st, 4, 4, C.byref(dest), 4, C.byref(size))
            require(dest.value == 77, 'Integer retry')
            log('PASS invalid C types and binding recovery', route, version)
        finally:
            ok(free_st, st, 1)

    def asynchronous():
        import time
        change = fn('SQLSetStmtAttrW', P, I, P, I)
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        repeat = fn('SQLExecute', P)
        prepare = fn('SQLPrepareW', P, P, I)
        cancel = fn('SQLCancel', P)
        info = fn('SQLGetInfoW', P, U, P, S, P)
        db, st, peer = P(), P(), P()

        def poll(func, args, expected=0):
            limit = time.monotonic() + 10
            while True:
                rc = func(*args)
                if rc != 2:
                    require(rc == expected, f'{func.__name__} final {rc}, expected {expected}')
                    return
                if time.monotonic() >= limit:
                    cancel(args[0])
                    raise AssertionError('Async poll timeout')
                time.sleep(0.002)

        # Optional second native library exercises the Windows polling path directly.
        poll_results = sys.platform == 'win32' or (not driver and len(sys.argv) == 3)

        def complete(func, *args, expected=0):
            rc = func(*args)
            if not poll_results and func.__name__ in ('SQLFetch', 'SQLFetchScroll', 'SQLMoreResults'):
                require(rc == expected, f'{func.__name__} inline {rc}, expected {expected}')
                return
            require(rc == 2, f"{func.__name__} expected SQL_STILL_EXECUTING, got {rc}")
            poll(func, args, expected)

        def start(text):
            args = (st, wide(text), -3)
            rc = execute(*args)
            require(rc == 2, f'Expected SQL_STILL_EXECUTING, got {rc}')
            return args

        ok(alloc_db, env, C.byref(db))
        try:
            ok(connect, db, None, wide(driver + 'Database=:memory:;MultiStatements=1;'), -3, None, 0, None, 0)
            for code, expected in ((10021, 2), (10022, 1)):
                out = I(-1)
                ok(info, db, code, C.byref(out), 4, None)
                require(out.value == expected, f'Async info {code} got {out.value}')
            ok(alloc_st, db, C.byref(peer))
            ok(alloc_st, db, C.byref(st))
            enabled = C.c_size_t(99)
            ok(get, st, 4, C.byref(enabled), C.sizeof(enabled), None)
            require(enabled.value == 0, 'Default async')
            ok(change, st, 6, P(3), 0)  # SQL_CURSOR_STATIC
            ok(change, st, 4, P(1), 0)
            poll(execute, start('CREATE TABLE once_only(n INTEGER)'))
            poll(execute, start('INSERT INTO once_only VALUES(1)'))
            complete(prepare, st, wide('UPDATE once_only SET n=n+1'), -3)
            for _ in range(5):
                require(repeat(st) == 2, 'Async prepared start')
                poll(repeat, (st,))
            sql(db, 'SELECT sum(n) FROM once_only', 6)
            poll(execute, start('SELECT 42'))
            command_header(st, 85, "SELECT CURSOR")
            complete(fetch, st)
            out, size = I(), L()
            ok(data, st, 1, 4, C.byref(out), 4, C.byref(size))
            require(out.value == 42, 'Async result')
            ok(free_st, st, 0)
            poll(execute, start('SELECT * FROM absent_table'), -1)
            args = start('WITH RECURSIVE t(x) AS (VALUES(0) UNION ALL SELECT x+1 FROM t '
                         'WHERE x<100000000) SELECT sum(x) FROM t')
            time.sleep(0.015)
            require(execute(*args) == 2, 'Long query should still be running')
            # Another DBC can finish while the first is still executing.
            other, second = P(), P()
            ok(alloc_db, env, C.byref(other))
            try:
                ok(connect, other, None, wide(driver + 'Database=:memory:;MultiStatements=1;StepAPI=1;'), -3, None, 0, None, 0)
                ok(attr, other, 4, P(1), 0)
                ok(alloc_st, other, C.byref(second))
                second_args = (second, wide('SELECT 12 UNION ALL SELECT abs(-9223372036854775808)'), -3)
                require(execute(*second_args) == 2, 'Connection default inheritance')
                poll(execute, second_args)
                complete(fetch, second)
                complete(fetch, second, expected=-1)
            finally:
                if second.value:
                    free_st(second, 1)
                disconnect(other)
                free_db(other)
            if not driver:
                for func, params, handle in ((free_st, (st, 1), st), (repeat, (st,), st),
                                             (execute, (peer, wide('SELECT 1'), -3), peer),
                                             (disconnect, (db,), db)):
                    require(func(*params) == -1, f'Busy {func.__name__}')
                    diagnostic(2 if handle is db else 3, handle, 'HY010')
                diagnostic(3, peer, "HY010")
                diagnostic(3, st, "HY010")
            ok(cancel, st)
            poll(execute, args, -1)
            if not driver:
                diagnostic(3, peer, "HY010")
                diagnostic(2, db, "HY010")
                number = fn("SQLGetDiagFieldW", S, P, S, S, P, S, P)
                count = I()
                ok(number, 3, peer, 0, 2, C.byref(count), 0, None)
                require(count.value == 1, "Peer diagnostic count")
                ok(free_st, peer, 0)
                ok(number, 3, peer, 0, 2, C.byref(count), 0, None)
                require(count.value == 0, "Peer diagnostics not cleared")
            diagnostic(3, st, 'HY008')
            poll(execute, start('INSERT INTO once_only VALUES(2)'))
            more = fn('SQLMoreResults', P)
            scroll = fn('SQLFetchScroll', P, S, L)
            batch = wide('SELECT 10 UNION ALL SELECT 20 UNION ALL SELECT 30; '
                         'INSERT INTO once_only VALUES(7); SELECT sum(n) FROM once_only')
            complete(prepare, st, batch, -3)
            complete(repeat, st)
            for orient, offset, expected in ((5, 2, 20), (6, -1, 10), (3, 0, 30)):
                complete(scroll, st, orient, offset)
                ok(data, st, 1, 4, C.byref(out), 4, C.byref(size))
                require(out.value == expected, f'Scroll {orient}: {out.value}')
            complete(fetch, st, expected=100)
            if poll_results and not driver:
                require(more(st) == 2, 'Async batch advance')
                require(fetch(st) == -1, 'Fetch stole pending SQLMoreResults')
                diagnostic(3, st, 'HY010')
                poll(more, (st,))
            else:
                complete(more, st)
            complete(more, st)
            complete(fetch, st)
            ok(data, st, 1, 4, C.byref(out), 4, C.byref(size))
            require(out.value == 15, f'Batch sum {out.value}')
            complete(more, st, expected=100)
            if poll_results:
                poll(execute, start('SELECT 1; WITH RECURSIVE t(x) AS (VALUES(0) UNION ALL '
                                    'SELECT x+1 FROM t WHERE x<100000000) SELECT sum(x) FROM t; '
                                    'INSERT INTO once_only VALUES(99)'))
                require(more(st) == 2, 'Async long batch advance')
                time.sleep(0.015)
                ok(cancel, st)
                poll(more, (st,), -1)
                diagnostic(3, st, 'HY008')
                if not driver:
                    complete(more, st, expected=100)
                sql(db, 'SELECT sum(n) FROM once_only', 15)
            poll(execute, start('SELECT 1; SELECT * FROM absent_table; INSERT INTO once_only VALUES(99)'))
            complete(more, st, expected=-1)
            sql(db, 'SELECT sum(n) FROM once_only', 15)
            log('PASS async prepare fetch scroll more', route, 'poll' if poll_results else 'inline')
            bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
            request = fn('SQLParamData', P, P)
            put = fn('SQLPutData', P, P, L)
            value, indicator, token = I(17), L(-2), P()
            complete(prepare, st, wide('INSERT INTO once_only VALUES(?)'), -3)
            ok(bind, st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(indicator))
            require(repeat(st) == 2, 'Deferred execution start')
            time.sleep(0.05)
            ok(cancel, st)
            poll(repeat, (st,), -1)
            diagnostic(3, st, 'HY008')
            sql(db, 'SELECT sum(n) FROM once_only', 15)
            complete(repeat, st, expected=99)
            require(request(st, C.byref(token)) == 99 and token.value == C.addressof(value),
                    'Deferred retry token')
            ok(put, st, C.byref(value), 4)
            ok(request, st, C.byref(token))
            ok(free_st, st, 3)
            sql(db, 'SELECT sum(n) FROM once_only', 32)
            log('PASS async deferred cancellation', route)
            ok(change, st, 4, None, 0)
            log('PASS async execution', route)
            # Compare every cell against the synchronous catalog on the same DBC.
            sql(db, 'CREATE TABLE "Детали" ("Код" INTEGER PRIMARY KEY, label TEXT UNIQUE)')
            sql(db, 'CREATE TABLE links (id INTEGER PRIMARY KEY, part INTEGER REFERENCES "Детали"("Код"))')
            ok(change, st, 4, P(1), 0)
            columns = fn('SQLNumResultCols', P, P)

            def catalog_rows(handle, func, params):
                if handle is st:
                    complete(func, handle, *params)
                else:
                    ok(func, handle, *params)
                width = S()
                ok(columns, handle, C.byref(width))
                rows = []
                while True:
                    rc = fetch(handle)
                    if handle is st and poll_results:
                        require(rc == 2, f'{func.__name__} expected async fetch, got {rc}')
                        limit = time.monotonic() + 10
                        while rc == 2:
                            require(time.monotonic() < limit, 'Catalog fetch timeout')
                            time.sleep(0.001)
                            rc = fetch(handle)
                    if rc == 100:
                        break
                    require(rc == 0, f'{func.__name__} fetch {rc}')
                    row = []
                    for index in range(1, width.value + 1):
                        buf, length = C.create_string_buffer(2048), L()
                        rc = data(handle, index, -8, buf, len(buf), C.byref(length))
                        require(rc == 0, f'{func.__name__} column {index} rc={rc}')
                        row.append(None if length.value == -1 else
                                   buf.raw[:length.value].decode('utf-16le'))
                    rows.append(row)
                ok(free_st, handle, 0)
                return width.value, rows

            absent = (None, 0)
            table = absent * 2 + (wide('ДеталиXYZ'), 6)
            pattern = (wide('%'), -3)
            args3 = (P, S) * 3
            args4 = (P, S) * 4
            cases = (
                ('Tables', args4, table + (wide('TABLE'), -3), 5, 'Детали'),
                ('Columns', args4, table + (wide('КодXYZ'), 3), 18, 'Код'),
                ('PrimaryKeys', args3, table, 6, 'Код'),
                ('ForeignKeys', args3 * 2, table + absent * 2 + (wide('links'), -3), 14, 'part'),
                ('Statistics', args3 + (U, U), table + (1, 1), 13, 'label'),
                ('SpecialColumns', (U,) + args3 + (U, U), (1,) + table + (2, 1), 9, 'Код'),
                ('TablePrivileges', args3, table, 7, 'SELECT'),
                ('ColumnPrivileges', args4, table + pattern, 8, 'SELECT'),
                ('GetTypeInfo', (S,), (4,), 19, 'integer'),
                ('Procedures', args3, absent * 2 + pattern, 8, None),
                ('ProcedureColumns', args4, absent * 2 + pattern * 2, 19, None),
            )
            for name, types, params, width, marker in cases:
                func = fn('SQL' + name + 'W', P, *types)
                baseline = catalog_rows(peer, func, params)
                actual = catalog_rows(st, func, params)
                require(actual == baseline, f'Async {name} differs from synchronous result')
                count, rows = actual
                require(count == width, f'{name} width {count}')
                require((not rows) if marker is None else any(marker in row for row in rows),
                        f'{name} missing {marker}: {rows!r}')
                log('PASS catalog', route, name, len(rows))
            log('PASS async catalogs', route, len(cases))

        finally:
            if st.value:
                free_st(st, 1)
            if peer.value:
                free_st(peer, 1)
            disconnect(db)
            free_db(db)


        # Use an independent ODBC connection to hold a real writer lock.
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'async-lock.db'
            owner = P()
            ok(alloc_db, env, C.byref(owner))
            try:
                ok(connect, owner, None, wide(driver + f'Database={path};Timeout=8000;'),
                   -3, None, 0, None, 0)
                sql(owner, 'CREATE TABLE writes(n INTEGER)')
                db, st = P(), P()
                ok(alloc_db, env, C.byref(db))
                try:
                    ok(connect, db, None, wide(driver + f'Database={path};Timeout=8000;'),
                       -3, None, 0, None, 0)
                    ok(alloc_st, db, C.byref(st))
                    ok(change, st, 4, P(1), 0)
                    ok(change, st, 0, P(1), 0)
                    ok(attr, owner, 102, None, 0)
                    sql(owner, 'INSERT INTO writes VALUES(0)')
                    before = time.monotonic()
                    poll(execute, start('INSERT INTO writes VALUES(1)'), -1)
                    elapsed = time.monotonic() - before
                    diagnostic(3, st, 'HYT00')
                    diagnostic(3, st, 'HYT00')
                    require(0.8 <= elapsed < 6, f'Query timeout took {elapsed:.3f}s')
                    ok(change, st, 0, None, 0)
                    args = start('INSERT INTO writes VALUES(2)')
                    time.sleep(0.05)
                    require(execute(*args) == 2, 'Writer did not wait')
                    ok(cancel, st)
                    ok(cancel, st)
                    poll(execute, args, -1)
                    diagnostic(3, st, 'HY008')
                    ok(transact, None, owner, 1)
                    ok(attr, owner, 102, P(1), 0)
                    sql(owner, 'SELECT count(*) FROM writes', 0)
                    args = start('INSERT INTO writes VALUES(3)')
                    limit = time.monotonic() + 5
                    while not sql(owner, 'SELECT count(*) FROM writes', read=True):
                        require(time.monotonic() < limit, 'Committed write not visible')
                        time.sleep(0.005)
                    ok(cancel, st)
                    poll(execute, args)
                    sql(owner, 'SELECT count(*) FROM writes', 1)
                    sql(owner, 'SELECT n FROM writes', 3)
                    log('PASS async lock timeout and cancellation', route, f'{elapsed:.3f}s')
                    tables = fn('SQLTablesW', P, *args4)
                    filters = absent * 2 + (wide('writes'), -3) + absent
                    sql(owner, 'BEGIN EXCLUSIVE')
                    try:
                        ok(change, st, 0, P(1), 0)
                        complete(tables, st, *filters, expected=-1)
                        diagnostic(3, st, "HYT00")
                        ok(change, st, 0, None, 0)
                        require(tables(st, *filters) == 2, 'Async locked catalog start')
                        time.sleep(0.05)
                        require(tables(st, *filters) == 2, 'Catalog did not wait for lock')
                        if not driver:
                            wrong = fn('SQLColumnsW', P, *args4)
                            require(wrong(st, *filters) == -1, 'Wrong catalog poll accepted')
                            diagnostic(3, st, 'HY010')
                        ok(cancel, st)
                        poll(tables, (st, *filters), -1)
                        diagnostic(3, st, 'HY008')
                    finally:
                        sql(owner, 'ROLLBACK')
                    width, rows = catalog_rows(st, tables, filters)
                    require(width == 5 and len(rows) == 1 and rows[0][2] == 'writes',
                            'Catalog retry after cancellation')
                    log('PASS async catalog cancellation', route)
                finally:
                    if st.value:
                        free_st(st, 1)
                    disconnect(db)
                    free_db(db)
            finally:
                transact(None, owner, 1)
                disconnect(owner)
                free_db(owner)

    def cursor_visibility(opened):
        import tempfile
        from contextlib import contextmanager

        change = fn('SQLSetStmtAttrW', P, I, P, I)
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        bind = fn('SQLBindCol', P, U, S, P, L, P)
        scroll = fn('SQLFetchScroll', P, S, L)
        pos = fn('SQLSetPos', P, C.c_size_t, U, U)
        close = fn('SQLCloseCursor', P)
        more = fn('SQLMoreResults', P)

        @contextmanager
        def cursor(db, kind):
            st = P()
            ok(alloc_st, db, C.byref(st))
            try:
                ok(change, st, 6, P(kind), 0)
                yield st
            finally:
                ok(free_st, st, 1)

        def effective(st, expected):
            out = C.c_size_t(99)
            ok(get, st, 6, C.byref(out), C.sizeof(out), None)
            require(out.value == expected, f'Cursor type {out.value}, expected {expected}')

        def fallback(reader, writer, kind):
            queries = ('SELECT a,v FROM pairs ORDER BY a,b',
                       'SELECT a,b,v+1 FROM pairs ORDER BY a,b',
                       'SELECT a,sum(v) FROM pairs GROUP BY a',
                       'SELECT p.a,p.b,q.v FROM pairs p JOIN pairs q ON p.b=q.b',
                       'SELECT a,b,v FROM pairs UNION ALL SELECT a,b,v FROM pairs')
            with cursor(reader, kind) as st:
                for index, query in enumerate(queries):
                    rc = execute(st, wide(query), -3)
                    require(rc == 1, f'Fallback {kind} rc={rc}: {query}')
                    diagnostic(3, st, '01S02')
                    effective(st, 3)
                    ok(fetch, st)
                    if index == 0:
                        require(pos(st, 1, 3, 0) == -1, 'Partial-key delete accepted')
                        sql(writer, 'SELECT count(*) FROM pairs WHERE a=1', 2)
                    if index % 2:
                        require(more(st) == 100, 'Unexpected extra result')
                    else:
                        ok(close, st)
                    effective(st, kind)
                ok(execute, st, wide('SELECT id,v FROM items ORDER BY id'), -3)
                effective(st, kind)
                ok(fetch, st)

        def composite(reader, writer):
            with cursor(reader, 1) as st:
                value, size = I(), L()
                ok(bind, st, 1, 4, C.byref(value), 4, C.byref(size))
                ok(execute, st, wide('SELECT v,b,a FROM pairs ORDER BY b'), -3)
                effective(st, 1)
                ok(attr, writer, 102, None, 0)
                try:
                    sql(writer, 'UPDATE pairs SET v=900 WHERE a=1 AND b=2')
                    sql(writer, 'SELECT v FROM pairs WHERE a=1 AND b=2', 900)
                    ok(fetch, st)
                    require(value.value == 20, 'Dirty read through composite key')
                    ok(transact, None, writer, 1)
                    ok(scroll, st, 6, 0)
                    require(value.value == 20, 'Rollback changed visible row')
                    sql(writer, 'UPDATE pairs SET v=800 WHERE a=1 AND b=3')
                    ok(transact, None, writer, 0)
                    ok(fetch, st)
                    require(value.value == 800, 'Composite key missed committed update')
                finally:
                    ok(transact, None, writer, 1)
                    ok(attr, writer, 102, P(1), 0)

        def live(reader, writer, kind, descending):
            with cursor(reader, kind) as st:
                key, value, n, m, status = I(), I(), L(), L(), U(99)
                ok(change, st, 25, C.byref(status), 0)
                ok(bind, st, 1, 4, C.byref(key), 4, C.byref(n))
                ok(bind, st, 2, 4, C.byref(value), 4, C.byref(m))
                order = 'DESC' if descending else 'ASC'
                first, last = (40, 10) if descending else (10, 40)
                sql(writer, 'DELETE FROM items')
                sql(writer, 'INSERT INTO items VALUES(10,100),(40,400)')
                ok(execute, st, wide('SELECT id,v FROM items ORDER BY id ' + order), -3)
                effective(st, kind)

                def row(k, v):
                    ok(fetch, st)
                    require((key.value, value.value) == (k, v) and status.value != 1,
                            f'{kind} {order} expected {k},{v} got {key.value},{value.value},{status.value}')

                row(first, first * 10)
                sql(writer, f'UPDATE items SET v=777 WHERE id={last}')
                sql(writer, f'DELETE FROM items WHERE id={first}')
                sql(writer, 'INSERT INTO items VALUES(25,250)')
                if kind == 1:
                    ok(scroll, st, 6, 0)
                    require(status.value == 1, 'Deleted keyset slot')
                if kind == 2:
                    row(25, 250)
                row(last, last * 10 if kind == 3 else 777)
                require(fetch(st) == 100, 'Membership changed')
                if kind == 2:
                    sql(writer, 'INSERT INTO items VALUES(5,50),(45,450)')
                    row(5 if descending else 45, 50 if descending else 450)
                    require(fetch(st) == 100, 'Dynamic revisited earlier key')

        for journal in ('DELETE', 'WAL'):
            for step in (0, 1):
                log('Cursor visibility start', route, journal, step)
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / 'cursor.db'
                    settings = f'Database={path};JournalMode={journal};Timeout=1500;StepAPI={step};'
                    with opened(settings) as writer:
                        sql(writer, 'CREATE TABLE items(id INTEGER PRIMARY KEY,v INTEGER)')
                        sql(writer, 'INSERT INTO items VALUES(10,100)')
                        sql(writer, 'CREATE TABLE pairs(a INTEGER,b INTEGER,v INTEGER,PRIMARY KEY(a,b)) WITHOUT ROWID')
                        sql(writer, 'INSERT INTO pairs VALUES(1,2,20),(1,3,30)')
                        with opened(settings) as reader:
                            for db in (reader, writer):
                                sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                            composite(reader, writer)
                            for kind in (1, 2):
                                fallback(reader, writer, kind)
                            for kind in (1, 2, 3):
                                for descending in (False, True):
                                    live(reader, writer, kind, descending)
                log('PASS cursor visibility', route, journal, step, '10 fallbacks 6 live scans composite rollback commit')

    def batch_visibility():
        import tempfile
        from contextlib import contextmanager

        more = fn('SQLMoreResults', P)

        @contextmanager
        def opened(settings):
            db = P()
            ok(alloc_db, env, C.byref(db))
            try:
                ok(connect, db, None, wide(driver + settings), -3, None, 0, None, 0)
                try:
                    yield db
                finally:
                    ok(disconnect, db)
            finally:
                ok(free_db, db)

        cursor_visibility(opened)

        def keys(db, expected):
            # Exact set comparison for unique positive keys, including the skipped tail.
            sql(db, "SELECT coalesce(group_concat(id),'')='" + expected +
                "' FROM (SELECT id FROM changes ORDER BY id)", 1)

        for journal in ('DELETE', 'WAL'):
            for step in (0, 1):
                for action, expected in (('commit', '1,2,4'), ('rollback', '1'), ('savepoint', '1,4')):
                    with tempfile.TemporaryDirectory() as folder:
                        path = Path(folder) / 'visibility.db'
                        settings = (f'Database={path};JournalMode={journal};Timeout=2000;'
                                    f'MultiStatements=1;StepAPI={step};')
                        with opened(settings) as writer:
                            sql(writer, 'CREATE TABLE changes(id INTEGER PRIMARY KEY)')
                            sql(writer, 'INSERT INTO changes VALUES(1)')
                            with opened(settings) as reader:
                                for db in (writer, reader):
                                    sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                keys(reader, '1')
                                ok(attr, writer, 102, None, 0)
                                if action == 'savepoint':
                                    sql(writer, 'SAVEPOINT batch_start')
                                st = P()
                                ok(alloc_st, writer, C.byref(st))
                                try:
                                    query = ('INSERT INTO changes VALUES(2); INSERT INTO changes VALUES(1); '
                                             'INSERT INTO changes VALUES(8)')
                                    ok(execute, st, wide(query), -3)
                                    keys(reader, '1')
                                    require(more(st) == -1, 'Expected duplicate key')
                                    diagnostic(3, st, '23000')
                                    ok(free_st, st, 0)
                                finally:
                                    ok(free_st, st, 1)
                                keys(writer, '1,2')
                                keys(reader, '1')
                                if action == 'savepoint':
                                    sql(writer, 'ROLLBACK TO batch_start')
                                    sql(writer, 'RELEASE batch_start')
                                sql(writer, 'INSERT INTO changes VALUES(4)')
                                keys(writer, '1,4' if action == 'savepoint' else '1,2,4')
                                keys(reader, '1')
                                ok(transact, None, writer, int(action == 'rollback'))
                                keys(reader, expected)
                                ok(attr, writer, 102, P(1), 0)
                        with opened(settings) as reopened:
                            keys(reopened, expected)
                        log('PASS batch visibility', route, journal, step, action, expected)

                for rollback in (0, 1):
                    with tempfile.TemporaryDirectory() as folder:
                        path = Path(folder) / 'contention.db'
                        settings = (f'Database={path};JournalMode={journal};Timeout=100;'
                                    f'MultiStatements=1;StepAPI={step};')
                        context = f'{route} {journal} step={step} rollback={rollback}'
                        with opened(settings) as owner:
                            sql(owner, 'CREATE TABLE changes(id INTEGER PRIMARY KEY)')
                            sql(owner, 'INSERT INTO changes VALUES(1)')
                            with opened(settings) as peer:
                                for db in (owner, peer):
                                    sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                ok(attr, owner, 102, None, 0)
                                sql(owner, 'INSERT INTO changes VALUES(2)')
                                st = P()
                                ok(alloc_st, peer, C.byref(st))
                                try:
                                    record = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
                                    insert = 'INSERT INTO changes VALUES(4)'
                                    for prefix in ('', 'SELECT 1; '):
                                        batch = prefix + insert + '; INSERT INTO changes VALUES(8)'
                                        rc = execute(st, wide(batch), -3)
                                        if prefix:
                                            require(rc == 0 and fetch(st) == 0, context + ' initial read')
                                            rc = more(st)
                                        require(rc == -1, f'{context} blocked write rc={rc}')
                                        state, native, msg = C.create_string_buffer(12), I(), C.create_string_buffer(512)
                                        ok(record, 3, st, 1, state, C.byref(native), msg, 256, None)
                                        actual = state.raw[:10].decode('utf-16le')
                                        require(actual == 'HY000' and native.value == 5,
                                                f'{context} {prefix} {actual} native={native.value}')
                                        ok(free_st, st, 0)
                                        keys(peer, '1')
                                        keys(owner, '1,2')
                                    ok(transact, None, owner, rollback)
                                    ok(attr, owner, 102, P(1), 0)
                                    keys(peer, '1' if rollback else '1,2')
                                    ok(execute, st, wide(insert), -3)
                                finally:
                                    ok(free_st, st, 1)
                                expected = '1,4' if rollback else '1,2,4'
                                keys(peer, expected)
                                keys(owner, expected)
                        with opened(settings) as reopened:
                            keys(reopened, expected)
                        log('PASS writer contention', context, expected)

                # A read transaction outlives its statement. DELETE requires
                # the reader to finish before commit, WAL retains its snapshot.
                end = fn('SQLEndTran', S, P, S)
                get_mode = fn('SQLGetConnectAttrW', P, I, P, I, P)
                record = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
                for method in ('end', 'transact', 'auto'):
                    for action in (('retry', 'rollback') if journal == 'DELETE' else ('snapshot',)):
                        with tempfile.TemporaryDirectory() as folder:
                            path = Path(folder) / 'reader.db'
                            settings = f'Database={path};JournalMode={journal};Timeout=100;StepAPI={step};'
                            context = f'{route} {journal} step={step} {method} {action}'
                            with opened(settings) as writer:
                                sql(writer, 'CREATE TABLE changes(id INTEGER PRIMARY KEY)')
                                sql(writer, 'INSERT INTO changes VALUES(1)')
                                with opened(settings) as reader:
                                    for db in (writer, reader):
                                        sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                        ok(attr, db, 102, None, 0)
                                    keys(reader, '1')
                                    sql(writer, 'INSERT INTO changes VALUES(2)')

                                    def commit():
                                        if method == 'auto':
                                            return attr(writer, 102, P(1), 0)
                                        if method == 'end':
                                            return end(2, writer, 0)
                                        return transact(None, writer, 0)

                                    rc = commit()
                                    if journal == 'DELETE':
                                        require(rc == -1, f'{context} blocked commit rc={rc}')
                                        state, native, msg = C.create_string_buffer(12), I(), C.create_string_buffer(512)
                                        ok(record, 2, writer, 1, state, C.byref(native), msg, 256, None)
                                        actual = state.raw[:10].decode('utf-16le')
                                        require(actual == 'HY000' and native.value == 5,
                                                f'{context} {actual} native={native.value}')
                                        mode = C.c_uint32(99)
                                        ok(get_mode, writer, 102, C.byref(mode), 4, None)
                                        require(mode.value == 0, context + ' lost manual commit mode')
                                        keys(writer, '1,2')
                                    else:
                                        require(rc == 0, f'{context} WAL commit rc={rc}')
                                    keys(reader, '1')
                                    ok(end, 2, reader, 1)
                                    if action == 'retry':
                                        require(commit() == 0, context + ' commit retry')
                                    elif action == 'rollback':
                                        ok(end, 2, writer, 1)
                                    expected = '1' if action == 'rollback' else '1,2'
                                    keys(reader, expected)
                                    ok(end, 2, reader, 1)
                                    ok(attr, writer, 102, P(1), 0)
                            with opened(settings) as reopened:
                                keys(reopened, expected)
                            log('PASS active reader', context, expected)

                # Distinguish a live writer from a WAL snapshot that has
                # already become stale. A rolled-back peer is the control.
                cases = ('busy', 'released', 'stale') if journal == 'WAL' else ('busy', 'released')
                repeat = fn('SQLExecute', P)
                prepare = fn('SQLPrepareW', P, P, I)
                for case in cases:
                    for batch in (0, 1):
                        with tempfile.TemporaryDirectory() as folder:
                            path = Path(folder) / 'upgrade.db'
                            settings = (f'Database={path};JournalMode={journal};Timeout=100;'
                                        f'MultiStatements=1;StepAPI={step};')
                            context = f'{route} {journal} step={step} {case} batch={batch}'
                            with opened(settings) as peer:
                                sql(peer, 'CREATE TABLE changes(id INTEGER PRIMARY KEY)')
                                sql(peer, 'INSERT INTO changes VALUES(1)')
                                with opened(settings) as reader:
                                    for db in (peer, reader):
                                        sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                        ok(attr, db, 102, None, 0)
                                    keys(reader, '1')
                                    sql(peer, 'INSERT INTO changes VALUES(2)')
                                    if case != 'busy':
                                        ok(end, 2, peer, int(case == 'released'))
                                    st = P()
                                    ok(alloc_st, reader, C.byref(st))
                                    try:
                                        query = ('SELECT 1; ' if batch else '') + 'INSERT INTO changes VALUES(4)'
                                        ok(prepare, st, wide(query), -3)

                                        def attempt():
                                            rc = repeat(st)
                                            if batch:
                                                require(rc == 0 and fetch(st) == 0, context + ' batch read')
                                                return more(st)
                                            return rc

                                        if case != 'released':
                                            require(attempt() == -1, context + ' unexpected write')
                                            state, native, msg = C.create_string_buffer(12), I(), C.create_string_buffer(512)
                                            ok(record, 3, st, 1, state, C.byref(native), msg, 256, None)
                                            actual = state.raw[:10].decode('utf-16le')
                                            require(actual == 'HY000' and native.value & 255 == 5,
                                                    f'{context} {actual} native={native.value}')
                                            ok(free_st, st, 0)
                                            keys(reader, '1')
                                            if case == 'busy':
                                                ok(end, 2, peer, 1)
                                            ok(end, 2, reader, 1)
                                            keys(reader, '1,2' if case == 'stale' else '1')
                                        require(attempt() == 0, context + ' write failed')
                                        ok(free_st, st, 0)
                                    finally:
                                        ok(free_st, st, 1)
                                    ok(end, 2, reader, 0)
                                    expected = '1,2,4' if case == 'stale' else '1,4'
                                    keys(peer, expected)
                                    ok(end, 2, peer, 1)
                            with opened(settings) as reopened:
                                keys(reopened, expected)
                            log('PASS read upgrade', context, expected)

                # Distinguish rollback of the transaction, the statement,
                # or neither. The duplicate is deliberately the second row.
                for policy, retained in (('ROLLBACK', '1'), ('TRIGGER', '1'), ('ABORT', '1,2'),
                                         ('FAIL', '1,2,3'), ('IGNORE', '1,2,3,4,8'),
                                         ('REPLACE', '1,2,3,4,8')):
                    for rollback in (0, 1):
                        with tempfile.TemporaryDirectory() as folder:
                            path = Path(folder) / 'conflict.db'
                            settings = (f'Database={path};JournalMode={journal};Timeout=500;'
                                        f'MultiStatements=1;StepAPI={step};')
                            context = f'{route} {journal} step={step} {policy.lower()} rollback={rollback}'
                            with opened(settings) as writer:
                                sql(writer, 'CREATE TABLE changes(id INTEGER PRIMARY KEY, v INTEGER DEFAULT 0)')
                                sql(writer, 'INSERT INTO changes VALUES(1,10)')
                                if policy == 'TRIGGER':
                                    sql(writer, 'CREATE TRIGGER stop BEFORE INSERT ON changes WHEN new.id=1 '
                                        "BEGIN SELECT RAISE(ROLLBACK,'stop'); END")
                                with opened(settings) as peer:
                                    sql(peer, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                    ok(attr, writer, 102, None, 0)
                                    rule = 'ABORT' if policy == 'TRIGGER' else policy
                                    batch = ('INSERT INTO changes(id) VALUES(2); '
                                             f'INSERT OR {rule} INTO changes VALUES(3,30),(1,99),(4,40); '
                                             'INSERT INTO changes(id) VALUES(8)')
                                    st = P()
                                    ok(alloc_st, writer, C.byref(st))
                                    try:
                                        ok(execute, st, wide(batch), -3)
                                        rc = more(st)
                                        if policy in ('IGNORE', 'REPLACE'):
                                            require(rc == 0, context)
                                            ok(more, st)
                                            require(more(st) == 100, context + ' end')
                                        else:
                                            require(rc == -1, context)
                                            diagnostic(3, st, '23000')
                                            ok(free_st, st, 0)
                                        mode = C.c_uint32(99)
                                        ok(get_mode, writer, 102, C.byref(mode), 4, None)
                                        require(mode.value == 0, context + ' manual mode lost')
                                        keys(writer, retained)
                                        keys(peer, '1')
                                        ok(execute, st, wide('INSERT INTO changes(id) VALUES(9)'), -3)
                                    finally:
                                        ok(free_st, st, 1)
                                    keys(peer, '1')
                                    sql(peer, 'SELECT v FROM changes WHERE id=1', 10)
                                    sql(writer, 'SELECT v FROM changes WHERE id=1', 99 if policy == 'REPLACE' else 10)
                                    ok(end, 2, writer, rollback)
                                    expected = '1' if rollback else retained + ',9'
                                    keys(peer, expected)
                            with opened(settings) as reopened:
                                keys(reopened, expected)
                                sql(reopened, 'SELECT v FROM changes WHERE id=1',
                                    99 if policy == 'REPLACE' and not rollback else 10)
                            log('PASS conflict policy', context, expected)

                # A batch can finish successfully with two deferred violations.
                # Repairing only one must not make the next commit succeed.
                for method in ('end', 'transact', 'auto'):
                    for action in ('repair', 'rollback', 'savepoint'):
                        with tempfile.TemporaryDirectory() as folder:
                            path = Path(folder) / 'deferred.db'
                            settings = (f'Database={path};JournalMode={journal};FKSupport=1;'
                                        f'MultiStatements=1;StepAPI={step};')
                            context = f'{route} {journal} step={step} {method} {action}'
                            with opened(settings) as writer:
                                sql(writer, 'CREATE TABLE changes(id INTEGER PRIMARY KEY)')
                                sql(writer, 'CREATE TABLE child(ref INTEGER REFERENCES changes(id) '
                                    'DEFERRABLE INITIALLY DEFERRED)')
                                with opened(settings) as peer:
                                    for db in (writer, peer):
                                        sql(db, 'PRAGMA foreign_keys', 1)
                                        sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                    ok(attr, writer, 102, None, 0)
                                    sql(writer, 'INSERT INTO changes VALUES(1)')
                                    sql(writer, 'SAVEPOINT before_children')
                                    st = P()
                                    ok(alloc_st, writer, C.byref(st))
                                    try:
                                        query = 'INSERT INTO child VALUES(2); INSERT INTO child VALUES(3)'
                                        ok(prepare, st, wide(query), -3)
                                        ok(repeat, st)
                                        ok(more, st)
                                        require(more(st) == 100, context + ' batch end')
                                    finally:
                                        ok(free_st, st, 1)

                                    def finish():
                                        if method == 'auto':
                                            return attr(writer, 102, P(1), 0)
                                        if method == 'end':
                                            return end(2, writer, 0)
                                        return transact(None, writer, 0)

                                    for missing in (2, 1):
                                        sql(writer, 'SELECT count(*) FROM pragma_foreign_key_check', missing)
                                        require(finish() == -1, context + ' premature commit')
                                        state, native, msg = C.create_string_buffer(12), I(), C.create_string_buffer(512)
                                        ok(record, 2, writer, 1, state, C.byref(native), msg, 256, None)
                                        actual = state.raw[:10].decode('utf-16le')
                                        require(actual == 'HY000' and (native.value & 255) == 19,
                                                f'{context} {actual} native={native.value}')
                                        mode = C.c_uint32(99)
                                        ok(get_mode, writer, 102, C.byref(mode), 4, None)
                                        require(mode.value == 0, context + ' manual mode lost')
                                        keys(peer, '')
                                        sql(peer, 'SELECT count(*) FROM child', 0)
                                        sql(writer, 'SELECT count(*) FROM child', 2)
                                        if missing == 2:
                                            sql(writer, 'INSERT INTO changes VALUES(2)')
                                    if action == 'rollback':
                                        ok(end, 2, writer, 1)
                                    else:
                                        if action == 'repair':
                                            sql(writer, 'INSERT INTO changes VALUES(3)')
                                        else:
                                            sql(writer, 'ROLLBACK TO before_children')
                                            sql(writer, 'RELEASE before_children')
                                        require(finish() == 0, context + ' final commit')
                                    expected = {'repair': '1,2,3', 'rollback': '', 'savepoint': '1'}[action]
                                    children = 2 if action == 'repair' else 0
                                    keys(peer, expected)
                                    sql(peer, 'SELECT count(*) FROM child', children)
                            with opened(settings) as reopened:
                                keys(reopened, expected)
                                sql(reopened, 'SELECT count(*) FROM child', children)
                                sql(reopened, 'SELECT count(*) FROM pragma_foreign_key_check', 0)
                            log('PASS deferred keys', context, children)

                # A rejected disconnect must not commit, roll back or invalidate
                # an existing statement on the connection.
                for case in ('write', 'savepoint', 'deferred'):
                    for rollback in (0, 1):
                        with tempfile.TemporaryDirectory() as folder:
                            path = Path(folder) / 'disconnect.db'
                            settings = (f'Database={path};JournalMode={journal};FKSupport=1;'
                                        f'Timeout=500;StepAPI={step};')
                            context = f'{route} {journal} step={step} {case} rollback={rollback}'
                            with opened(settings) as writer:
                                sql(writer, 'CREATE TABLE changes(id INTEGER PRIMARY KEY)')
                                sql(writer, 'CREATE TABLE child(ref INTEGER REFERENCES changes(id) '
                                    'DEFERRABLE INITIALLY DEFERRED)')
                                sql(writer, 'INSERT INTO changes VALUES(1)')
                                with opened(settings) as peer:
                                    sql(peer, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                    ok(attr, writer, 102, None, 0)
                                    sql(writer, 'INSERT INTO changes VALUES(2)')
                                    if case == 'savepoint':
                                        sql(writer, 'SAVEPOINT keep_two')
                                        sql(writer, 'INSERT INTO changes VALUES(3)')
                                    if case == 'deferred':
                                        sql(writer, 'INSERT INTO child VALUES(4)')
                                        require(end(2, writer, 0) == -1, context + ' premature commit')
                                        diagnostic(2, writer, 'HY000')
                                    st = P()
                                    ok(alloc_st, writer, C.byref(st))
                                    try:
                                        ok(prepare, st, wide('INSERT INTO changes VALUES(4)'), -3)
                                        require(disconnect(writer) == -1, context + ' disconnect accepted')
                                        diagnostic(2, writer, '25000')
                                        mode = C.c_uint32(99)
                                        ok(get_mode, writer, 102, C.byref(mode), 4, None)
                                        require(mode.value == 0, context + ' manual mode lost')
                                        keys(peer, '1')
                                        keys(writer, '1,2,3' if case == 'savepoint' else '1,2')
                                        if case == 'savepoint':
                                            sql(writer, 'ROLLBACK TO keep_two')
                                            sql(writer, 'RELEASE keep_two')
                                        ok(repeat, st)
                                    finally:
                                        ok(free_st, st, 1)
                                    keys(writer, '1,2,4')
                                    keys(peer, '1')
                                    ok(end, 2, writer, rollback)
                                    expected = '1' if rollback else '1,2,4'
                                    keys(peer, expected)
                            with opened(settings) as reopened:
                                keys(reopened, expected)
                                sql(reopened, 'SELECT count(*) FROM child', int(case == 'deferred' and not rollback))
                                sql(reopened, 'SELECT count(*) FROM pragma_foreign_key_check', 0)
                            log('PASS disconnect recovery', context, expected)

                # Reuse one ODBC connection handle across two distinct files.
                # Check actual writes as well as the advertised access mode.
                with tempfile.TemporaryDirectory() as folder:
                    paths = [Path(folder) / name for name in ('first.db', 'second.db')]
                    for index, path in enumerate(paths):
                        with opened(f'Database={path};JournalMode={journal};') as seed:
                            sql(seed, 'CREATE TABLE changes(id INTEGER PRIMARY KEY)')
                            sql(seed, f'INSERT INTO changes VALUES({index+1})')
                    handle = P()
                    ok(alloc_db, env, C.byref(handle))
                    try:
                        info = fn('SQLGetInfoW', P, U, P, S, P)
                        for turn, (index, readonly) in enumerate(((0, 0), (1, 1), (0, 1), (1, 0), (0, 0))):
                            context = f'{route} {journal} step={step} turn={turn}'
                            if turn == 3:
                                missing = Path(folder) / 'missing.db'
                                rc = connect(handle, None, wide(driver + f'Database={missing};ReadOnly=1;'),
                                             -3, None, 0, None, 0)
                                require(rc == -1 and not missing.exists(), context + ' missing file')
                            settings = (f'Database={paths[index]};ReadOnly={readonly};'
                                        f'FKSupport={index};StepAPI={step};')
                            ok(connect, handle, None, wide(driver + settings), -3, None, 0, None, 0)
                            try:
                                mode = C.create_string_buffer(8)
                                ok(info, handle, 25, mode, 8, None)
                                require(mode.raw[:2] == ('Y' if readonly else 'N').encode('utf-16le'),
                                        context + ' SQL_DATA_SOURCE_READ_ONLY')
                                sql(handle, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                                sql(handle, 'PRAGMA foreign_keys', index)
                                sql(handle, "SELECT count(*) FROM sqlite_temp_master WHERE name='scratch'", 0)
                                sql(handle, 'CREATE TEMP TABLE scratch(x)')
                                sql(handle, 'INSERT INTO scratch VALUES(7)')
                                sql(handle, 'SELECT x FROM scratch', 7)
                                keys(handle, ('1', '2', '1,10', '2', '1,10')[turn])
                                st = P()
                                ok(alloc_st, handle, C.byref(st))
                                try:
                                    rc = execute(st, wide(f'INSERT INTO changes VALUES({10+turn})'), -3)
                                    require(rc == (-1 if readonly else 0), f'{context} write rc={rc}')
                                    if readonly:
                                        diagnostic(3, st, '25006')
                                finally:
                                    ok(free_st, st, 1)
                            finally:
                                ok(disconnect, handle)
                    finally:
                        ok(free_db, handle)
                    for path, expected in zip(paths, ('1,10,14', '2,13')):
                        with opened(f'Database={path};ReadOnly=1;') as reopened:
                            keys(reopened, expected)
                    log('PASS file switch', route, journal, step)

    def intervals():
        import struct
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        column = fn('SQLBindCol', P, U, S, P, L, P)
        prepare = fn('SQLPrepareW', P, P, I)
        repeat = fn('SQLExecute', P)
        setting = fn('SQLSetStmtAttrW', P, I, P, I)
        attribute = fn('SQLGetStmtAttrW', P, I, P, I, P)
        field = fn('SQLSetDescFieldW', P, S, S, P, I)
        getfield = fn('SQLGetDescFieldW', P, S, S, P, I, P)
        db, st, ard, apd = P(), P(), P(), P()
        size, length = 28, L(28)
        out = C.create_string_buffer(30)
        samples = [
            ('12', (12, 0)), ('13', (0, 13)), ('14', (14, 0, 0, 0)),
            ('25', (0, 25, 0, 0)), ('61', (0, 0, 61, 0)),
            ('62.123456', (0, 0, 0, 62, 123456000)), ('2-06', (2, 6)),
            ('3 04', (3, 4)), ('3 04:05', (3, 4, 5)),
            ('3 04:05:06.12', (3, 4, 5, 6, 120000000)),
            ('25:04', (0, 25, 4)), ('25:04:05.01', (0, 25, 4, 5, 10000000)),
            ('61:02.000001', (0, 0, 61, 2, 1000))]

        def packed(code, sign, parts):
            return struct.pack('=ih2x5I', code - 100, sign, *(parts + (0,) * (5 - len(parts))))

        def read(expr, code, expected, state=None):
            ok(execute, st, wide('SELECT ' + expr), -3)
            ok(fetch, st)
            C.memset(out, 165, 30)
            rc = data(st, 1, code, C.byref(out, 1), size, C.byref(length))
            want = 1 if state == '01S07' else -1 if state else 0
            require(rc == want, f'Interval {code} {expr} rc={rc} expected {want}')
            if state:
                diagnostic(3, st, state)
            if expected is not None:
                require(length.value == size and out.raw[1:29] == expected,
                        f'Interval {code} {expr} {length.value} {out.raw.hex()}')
            elif state:
                require(out.raw == bytes([165])*30, 'Interval error overwrote output')
            else:
                require(length.value == -1, 'Interval NULL')
            require(out.raw[0] == out.raw[-1] == 165, 'Interval guard')
            ok(free_st, st, 0)

        ok(alloc_db, env, C.byref(db))
        try:
            ok(connect, db, None, wide(driver + 'Database=:memory:;'), -3, None, 0, None, 0)
            ok(alloc_st, db, C.byref(st))
            ok(attribute, st, 10010, C.byref(ard), C.sizeof(P), None)
            ok(attribute, st, 10011, C.byref(apd), C.sizeof(P), None)
            for code, (sample, parts) in enumerate(samples, 101):
                log('Interval type', route, code)
                raw = packed(code, 1, parts)
                read("'-" + sample + "'", code, raw)
                read('NULL', code, None)
                value = C.create_string_buffer(raw)
                # Input type is selected by the APD even if the tag differs.
                value[0] = 0
                length.value = size
                ok(prepare, st, wide('SELECT ?'), -3)
                ok(bind, st, 1, 1, code, 12, 64, 0, value, 0, C.byref(length))
                ok(repeat, st)
                ok(fetch, st)
                text = C.create_string_buffer(64)
                ok(data, st, 1, 1, text, 64, None)
                require(text.value == ('-' + sample).encode(), f'Canonical {code} {text.value}')
                ok(free_st, st, 0)
                ok(column, st, 1, code, C.byref(out, 1), size, C.byref(length))
                ok(repeat, st)
                ok(fetch, st)
                require(length.value == size and out.raw[1:29] == raw, f'Bound interval {code}')
                ok(free_st, st, 0)
                ok(free_st, st, 2)
                ok(free_st, st, 3)
            log('PASS interval round trips', route, len(samples))
            def quoted(value):
                return "'" + value.replace("'", "''") + "'"

            names = ['YEAR', 'MONTH', 'DAY', 'HOUR', 'MINUTE', 'SECOND', 'YEAR TO MONTH',
                     'DAY TO HOUR', 'DAY TO MINUTE', 'DAY TO SECOND', 'HOUR TO MINUTE',
                     'HOUR TO SECOND', 'MINUTE TO SECOND']
            for code, (sample, parts) in enumerate(samples, 101):
                literal = f"INTERVAL -'{sample}' {names[code - 101]}"
                read(quoted(literal), code, packed(code, 1, parts))
                read(quoted('{' + literal + '}'), code, packed(code, 1, parts))
            read(quoted(" interval '25' hour "), 108, packed(108, 0, (1, 1)))
            read(quoted("INTERVAL -'2-06' YEAR TO MONTH"), 102, packed(102, 1, (0, 30)))
            read(quoted("INTERVAL '13' MONTH"), 101, packed(101, 0, (1,)), '01S07')
            read(quoted("INTERVAL -'1 02:03:04' DAY TO SECOND"), 104,
                 packed(104, 1, (0, 26)), '01S07')
            read(quoted("INTERVAL '1 02:00:00' DAY TO SECOND"), 104, packed(104, 0, (0, 26)))
            read(quoted("INTERVAL '5' DAY"), 104, None, '22015')
            read(quoted("INTERVAL '1' YEAR"), 103, None, '07006')
            read(quoted("INTERVAL '3.123456789' SECOND(1,9)"), 106,
                 packed(106, 0, (0, 0, 0, 3, 123456000)), '01S07')
            for bad in ("INTERVAL '2-12' YEAR TO MONTH", "INTERVAL '1' DAY extra",
                        "{INTERVAL '1' DAY", "INTERVAL '1' DAY}", "INTERVAL '1' DAY; SELECT 1"):
                read(quoted(bad), 103, None, '22018')
            log('PASS qualified interval reads', route, 39)

            def text_parameter(value, target, expected, wide_input):
                raw = value.encode('utf-16le' if wide_input else 'ascii')
                buf = C.create_string_buffer(raw, len(raw))
                length.value = len(raw)
                ok(prepare, st, wide('SELECT ?'), -3)
                ok(bind, st, 1, 1, -8 if wide_input else 1, target, 32, 0,
                   buf, length.value, C.byref(length))
                rc = repeat(st)
                if isinstance(expected, str):
                    require(rc == -1, f'Interval input {value} rc={rc}')
                    diagnostic(3, st, expected)
                else:
                    require(rc == 0, f'Interval input {value} rc={rc}')
                    ok(fetch, st)
                    ok(data, st, 1, 1, text, 64, None)
                    require(text.value == expected, f'Interval input {value}: {text.value}')
                    ok(free_st, st, 0)
                ok(free_st, st, 3)

            for utf16 in (False, True):
                text_parameter("INTERVAL -'25' HOUR", 108, b'-1 01', utf16)
                text_parameter("{interval '2-03' year to month}", 102, b'27', utf16)
                text_parameter("INTERVAL '13' MONTH", 101, '22015', utf16)
                text_parameter("INTERVAL '1' DAY", 101, '07006', utf16)
                text_parameter("INTERVAL '1' DAY extra", 103, '22018', utf16)
            log('PASS qualified interval parameters', route, 10)
            rows = C.create_string_buffer(3 * size)
            lengths = (L * 3)()
            ok(setting, st, 27, P(3), 0)
            ok(column, st, 1, 108, rows, size, lengths)
            query = "SELECT 'INTERVAL ''25'' HOUR' UNION ALL SELECT NULL UNION ALL SELECT '-2 03'"
            ok(execute, st, wide(query), -3)
            ok(fetch, st)
            require(rows.raw[:size] == packed(108, 0, (1, 1)) and
                    rows.raw[2*size:] == packed(108, 1, (2, 3)) and
                    list(lengths) == [size, -1, size], 'Qualified interval rowset')
            ok(free_st, st, 0)
            ok(free_st, st, 2)
            ok(setting, st, 27, P(1), 0)
            request = fn('SQLParamData', P, P)
            put = fn('SQLPutData', P, P, L)
            token = P()
            length.value = -2
            ok(prepare, st, wide('SELECT ?'), -3)
            ok(bind, st, 1, 1, 1, 102, 32, 0, text, 64, C.byref(length))
            require(repeat(st) == 99, 'Deferred qualified interval')
            require(request(st, C.byref(token)) == 99 and token.value == C.addressof(text),
                    'Qualified interval token')
            for chunk in (b"INTERVAL -'2-", b"03' YEAR TO MONTH"):
                ok(put, st, C.create_string_buffer(chunk), len(chunk))
            ok(request, st, C.byref(token))
            ok(fetch, st)
            ok(data, st, 1, 1, text, 64, None)
            require(text.value == b'-27', 'Deferred qualified interval result')
            ok(free_st, st, 0)
            ok(free_st, st, 3)
            log('PASS qualified interval transfer', route)
            for sample, code in [('1-12', 107), ('1 24', 108), ('1:60', 113), ('100', 103)]:
                read(repr(sample), code, None, '22015')
            read("'1:2x'", 113, None, '22018')
            read("'2.123456789'", 106, packed(106, 0, (0, 0, 0, 2, 123456000)), '01S07')
            ok(field, ard, 1, 2, P(110), 0)
            for key, cls, expected in [(1002, S, 10), (1007, S, 10), (1005, S, 6), (26, I, 2)]:
                got = cls()
                ok(getfield, ard, 1, key, C.byref(got), 0, None)
                require(got.value == expected, f'Interval descriptor {key}: {got.value}')
            ok(field, ard, 1, 26, P(10), 0)
            ok(field, ard, 1, 1005, P(9), 0)
            full = packed(110, 1, (4294967295, 23, 59, 59, 123456789))
            read("'-4294967295 23:59:59.123456789'", -99, full)
            read(quoted("{INTERVAL -'4294967295 23:59:59.123456789' DAY(10) TO SECOND(9)}"), -99, full)
            read("'4294967296 00:00:00'", -99, None, '22015')
            log('PASS interval precision', route)
            sql(db, 'CREATE TABLE durations(id INTEGER PRIMARY KEY, v TEXT)')
            ok(prepare, st, wide('INSERT INTO durations(v) VALUES(?)'), -3)
            bad = C.create_string_buffer(packed(107, 0, (3, 12)))
            length.value = size
            ok(bind, st, 1, 1, 107, 12, 64, 0, bad, size, C.byref(length))
            require(repeat(st) == -1, 'Invalid trailing month accepted')
            diagnostic(3, st, '22015')
            sql(db, 'SELECT count(*) FROM durations', 0)
            ok(free_st, st, 3)
            ok(prepare, st, wide('SELECT ?'), -3)
            valid = C.create_string_buffer(packed(107, 0, (3, 11)))
            ok(bind, st, 1, 1, 99, 107, 2, 0, valid, size, C.byref(length))
            ok(repeat, st)
            ok(fetch, st)
            ok(data, st, 1, 1, text, 64, None)
            require(text.value == b'3-11', 'Default C interval')
            ok(free_st, st, 0)
            ok(free_st, st, 3)
            log('PASS interval input', route)
            def convert(source, parts, target, expect, scale=0, sign=1, digits=32):
                raw = C.create_string_buffer(packed(source, sign, parts))
                length.value = size
                ok(prepare, st, wide('SELECT ?'), -3)
                ok(bind, st, 1, 1, source, target, digits, scale, raw, size, C.byref(length))
                if source == 106 and len(parts) == 5:
                    ok(field, apd, 1, 1005, P(9), 0)
                if max(parts[:4]) > 99:
                    ok(field, apd, 1, 26, P(10), 0)
                rc = repeat(st)
                if isinstance(expect, str):
                    require(rc == -1, f'Interval {source}->{target} expected {expect}, got {rc}')
                    diagnostic(3, st, expect)
                else:
                    require(rc == 0, f'Interval {source}->{target} returned {rc}')
                    ok(fetch, st)
                    ok(data, st, 1, 1, text, 64, None)
                    require(text.value == expect, f'Interval {source}->{target} got {text.value}')
                    ok(free_st, st, 0)
                ok(free_st, st, 3)

            convert(104, (0, 25), 108, b'-1 01')
            convert(107, (2, 6), 102, b'-30')
            convert(102, (0, 24), 101, b'-2')
            convert(102, (0, 25), 107, b'-2-01')
            convert(101, (2,), 107, b'-2-00')
            convert(103, (2,), 110, b'-2 00:00:00', 6)
            convert(109, (1, 2, 3), 105, b'-1563')
            convert(110, (1, 2, 3, 4, 123456000), 106, b'-93784.123456', 6)
            convert(106, (0, 0, 0, 61, 125000000), 113, b'-1:01.125', 3)
            convert(112, (0, 25, 12, 1), 110, b'-1 01:12:01', 6)
            convert(111, (0, 25, 12), 112, b'-25:12:00', 6)
            convert(108, (3, 1), 103, '22015')
            convert(107, (3, 1), 101, '22015')
            convert(113, (0, 0, 1, 0, 1000), 105, '22015')
            convert(106, (0, 0, 0, 1, 123456000), 110, '22015', 3)
            convert(102, (0, 1), 103, '07006')
            convert(103, (1,), 102, '07006')
            convert(110, (49710, 6, 28, 15), 106, b'-4294967295')
            convert(110, (49710, 6, 28, 16), 106, '22015')
            convert(101, (4294967295,), 102, '22015')
            log('PASS interval conversions', route, 20)
            for source in range(101, 107):
                parts = (0,) * (source - (101 if source < 103 else 103)) + (42,)
                for target in (-6, 5, 4, -5, 2, 3):
                    convert(source, parts, target, b'-42')
            convert(101, (128,), -6, b'-128')
            convert(101, (129,), -6, '22003')
            convert(102, (0, 32768), 5, b'-32768')
            convert(102, (0, 32769), 5, '22003')
            convert(103, (2147483648,), 4, b'-2147483648')
            convert(103, (2147483649,), 4, '22003')
            convert(104, (0, 4294967295), -5, b'4294967295', sign=0)
            convert(105, (0, 0, 128), -6, '22003', sign=0)
            seconds = (0, 0, 0, 12, 123456789)
            convert(106, seconds, 4, b'-12')
            convert(106, seconds, 3, b'-12.123456789', 9)
            convert(106, seconds, 2, b'12.123', 3, sign=0)
            convert(106, seconds, 3, '22003', 3, digits=4)
            convert(106, seconds, 3, b'-12.123456789000', 12)
            convert(107, (2, 3), 4, '07006')
            convert(110, (1, 2, 3, 4), 3, '07006')
            convert(103, (1,), 8, '07006')
            log('PASS interval numeric', route, 52)
            sql(db, 'CREATE TABLE totals(v TEXT)')
            ok(prepare, st, wide('INSERT INTO totals VALUES(?)'), -3)
            raw = C.create_string_buffer(packed(106, 1, seconds) + bytes(size))
            lengths = (L * 2)(size, -1)
            ok(setting, st, 22, P(2), 0)
            ok(bind, st, 1, 1, 106, 3, 19, 9, raw, size, lengths)
            ok(field, apd, 1, 1005, P(9), 0)
            ok(field, apd, 1, 26, P(10), 0)
            ok(repeat, st)
            maximum = packed(106, 0, (0, 0, 0, 4294967295, 999999999))
            raw[:size] = maximum
            ok(repeat, st)
            ok(free_st, st, 3)
            ok(setting, st, 22, P(1), 0)
            sql(db, "SELECT count(*) FROM totals WHERE v='-12.123456789'", 1)
            sql(db, "SELECT count(*) FROM totals WHERE v='4294967295.999999999'", 1)
            sql(db, 'SELECT count(*) FROM totals WHERE v IS NULL', 2)
            request = fn('SQLParamData', P, P)
            put = fn('SQLPutData', P, P, L)
            token = P()
            length.value = -2
            ok(bind, st, 1, 1, 106, -5, 19, 0, raw, size, C.byref(length))
            ok(field, apd, 1, 1005, P(9), 0)
            ok(field, apd, 1, 26, P(10), 0)
            require(repeat(st) == 99, 'Deferred seconds')
            require(request(st, C.byref(token)) == 99 and token.value == C.addressof(raw),
                    'Deferred seconds token')
            ok(put, st, raw, size)
            ok(request, st, C.byref(token))
            ok(free_st, st, 3)
            sql(db, "SELECT count(*) FROM totals WHERE v='4294967295'", 1)
            log('PASS interval numeric transfer', route)

            def decimal(value):
                return C.create_string_buffer(bytes([38, 0, int(value >= 0)]) +
                                              abs(value).to_bytes(16, 'little'), 19)

            def to_interval(code, raw, target, expected, scale=0, places=0):
                length.value = C.sizeof(raw)
                ok(prepare, st, wide('SELECT ?'), -3)
                ok(bind, st, 1, 1, code, target, 32, places, C.byref(raw),
                   length.value, C.byref(length))
                if scale:
                    ok(field, apd, 1, 1006, scale, 0)
                rc = repeat(st)
                label = f'Numeric interval {code}->{target} rc={rc}'
                if isinstance(expected, str):
                    require(rc == -1, label)
                    diagnostic(3, st, expected)
                else:
                    require(rc == 0, label)
                    ok(fetch, st)
                    ok(data, st, 1, 1, text, 64, None)
                    require(text.value == expected, f'{label} got {text.value}')
                    ok(free_st, st, 0)
                ok(free_st, st, 3)

            for target in range(101, 107):
                for code, cls in [(-26, C.c_int8), (-28, C.c_uint8), (-15, C.c_int16),
                                  (-17, C.c_uint16), (-16, C.c_int32), (-18, C.c_uint32),
                                  (-25, C.c_int64), (-27, C.c_uint64)]:
                    value = -42 if cls(-1).value == -1 else 42
                    to_interval(code, cls(value), target, str(value).encode())
                to_interval(2, decimal(-4200), target, b'-42', 2)
            to_interval(-18, C.c_uint32(4294967295), 103, b'4294967295')
            to_interval(-16, C.c_int32(-2147483648), 101, b'-2147483648')
            to_interval(-25, C.c_int64(-4294967295), 105, b'-4294967295')
            to_interval(-25, C.c_int64(-2**63), 103, '22015')
            to_interval(-27, C.c_uint64(2**64-1), 104, '22015')
            to_interval(2, decimal(4294967296), 103, '22015')
            to_interval(2, decimal(-123), 102, b'-12300', -2)
            to_interval(2, decimal(-1), 106, b'-0.000000001', 9, 9)
            to_interval(2, decimal(4294967295999999999), 106, b'4294967295.999999999', 9, 9)
            to_interval(2, decimal(1212300), 106, b'12.123', 5, 3)
            to_interval(2, decimal(1212301), 106, '22015', 5, 3)
            to_interval(2, decimal(-151), 104, '22015', 1)
            to_interval(2, decimal(1), 107, '07006')
            to_interval(-16, C.c_int32(1), 110, '07006')
            to_interval(7, C.c_float(1), 101, '07006')
            to_interval(8, C.c_double(1), 106, '07006')
            log('PASS numeric to interval', route, 70)
            sql(db, 'CREATE TABLE units(v TEXT)')
            ok(prepare, st, wide('INSERT INTO units VALUES(?)'), -3)
            raw = (C.c_int64 * 3)(-4294967295, 0, 7)
            lengths = (L * 3)(8, -1, 8)
            ok(setting, st, 22, P(3), 0)
            ok(bind, st, 1, 1, -25, 103, 32, 0, raw, 8, lengths)
            ok(repeat, st)
            ok(free_st, st, 3)
            ok(setting, st, 22, P(1), 0)
            sql(db, "SELECT count(*) FROM units WHERE typeof(v)='text' AND v IN ('-4294967295','7')", 2)
            sql(db, 'SELECT count(*) FROM units WHERE v IS NULL', 1)
            length.value = -2
            ok(bind, st, 1, 1, 2, 106, 32, 3, raw, 19, C.byref(length))
            ok(field, apd, 1, 1006, 5, 0)
            for value in (1212301, 1212300):
                require(repeat(st) == 99, 'Deferred numeric interval')
                require(request(st, C.byref(token)) == 99 and token.value == C.addressof(raw),
                        'Deferred numeric interval token')
                ok(put, st, decimal(value), 19)
                if value == 1212301:
                    require(request(st, C.byref(token)) == -1, 'Fractional loss accepted')
                    diagnostic(3, st, '22015')
                    sql(db, 'SELECT count(*) FROM units', 3)
                else:
                    ok(request, st, C.byref(token))
            ok(free_st, st, 3)
            sql(db, "SELECT count(*) FROM units WHERE v='12.123'", 1)
            log('PASS numeric interval transfer', route)
            values = C.create_string_buffer(full + packed(110, 0, (0, 1, 2, 3, 0)) + bytes(size))
            lengths = (L * 3)(size, size, -1)
            ok(setting, st, 22, P(3), 0)
            ok(prepare, st, wide('INSERT INTO durations(v) VALUES(?)'), -3)
            ok(bind, st, 1, 1, 110, 12, 64, 0, values, size, lengths)
            ok(field, apd, 1, 26, P(10), 0)
            ok(field, apd, 1, 1005, P(9), 0)
            ok(repeat, st)
            ok(free_st, st, 3)
            ok(setting, st, 22, P(1), 0)
            sql(db, "SELECT count(*) FROM durations WHERE v='-4294967295 23:59:59.123456789'", 1)
            sql(db, 'SELECT count(*) FROM durations WHERE v IS NULL', 1)
            ok(setting, st, 27, P(3), 0)
            rows = C.create_string_buffer(86)
            ok(column, st, 1, 110, C.byref(rows, 1), size, lengths)
            ok(field, ard, 1, 26, P(10), 0)
            ok(field, ard, 1, 1005, P(9), 0)
            ok(execute, st, wide('SELECT v FROM durations ORDER BY id'), -3)
            ok(fetch, st)
            require(rows.raw[1:57] == values.raw[:56] and list(lengths) == [28, 28, -1],
                    'Interval arrays')
            log('PASS interval arrays', route)
        finally:
            if st: free_st(st, 1)
            if db:
                disconnect(db)
                free_db(db)

    def native_escapes(db):
        """Compare translation, direct execution and preparation on the same connection."""
        native = fn('SQLNativeSqlW', P, P, I, P, I, P)
        prepare = fn('SQLPrepareW', P, P, I)
        count = fn('SQLNumParams', P, P)
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        run = fn('SQLExecute', P)
        length = I()

        def translated(query):
            raw = query.encode('utf-16le')
            source = wide(query + ' {bad trailing text}')
            saved = source.raw
            units = len(raw) // 2
            if not driver:
                ok(native, db, source, units, None, 0, C.byref(length))
                needed = length.value
                require(0 <= needed <= units, f'Native length {needed}')
            output = C.create_string_buffer(len(raw) + 4)
            ok(native, db, source, units, output, units + 1, C.byref(length))
            require(source.raw == saved and 0 <= length.value <= units and
                    output.raw[length.value * 2:][:2] == b'\0\0', 'Native SQL buffers')
            if not driver:
                require(length.value == needed, 'Length changed on output')
            return output.raw[:length.value * 2].decode('utf-16le')

        bad = ['{}', '{ /* empty */ }', '{fn }', '{oj /* empty */}', '{fn ABS(1)',
               '{fn ABS(1)}}', '1 }', '{fn ABS({fn ABS(1))}', '{fn ABS(1; SELECT 2)}',
               '{fn ABS(1}', '{fn ABS(1) extra}', '{fn (1)}', '{fn ABS}',
               '{call p(?)}', '{ ? /* result */ = CALL p(?)}', '{unknown 1}',
               '{fn ABS({bogus 2})}', "{escape ''}", "{escape 'ab'}", "{escape '🌙!'}",
               "{escape 'a''b'}", "{fn ABS({d ?})}", "{fn ABS({guid 'oops'})}",
               "{fn LENGTH({interval '2-12' YEAR TO MONTH})}",
               '{fn ABS(' * 65 + '1' + ')}' * 65]
        if not driver:
            accepted = [item for item in bad
                        if native(db, wide('SELECT ' + item), -3, None, 0, C.byref(length)) != -1]
            require(not accepted, f'Invalid native SQL accepted {accepted!r}')
            st = P()
            ok(alloc_st, db, C.byref(st))
            try:
                for item in bad:
                    text = wide('SELECT ' + item)
                    out = C.create_string_buffer(2048)
                    require(native(db, text, -3, out, 1024, C.byref(length)) == -1 and
                            length.value == 0, f'Native SQL accepted {item}')
                    diagnostic(2, db, 'HY000')
                    for operation in (prepare, execute):
                        require(operation(st, text, -3) == -1,
                                f'{operation.__name__} accepted {item}')
                        # The default batch policy rejects a second statement before scanning.
                        diagnostic(3, st, 'HYC00' if ';' in item else 'HY000')
                ok(execute, st, wide('SELECT {fn ABS(-7)}'), -3)
                ok(fetch, st)
            finally:
                ok(free_st, st, 1)
            log('PASS rejected escapes', route, len(bad), 'native, prepare, execute and reuse')

        cases = [
            ("{fn CONCAT({fn UCASE('ab')},{fn LCASE('CD')})} = 'ABcd'", 'cis_cat'),
            ("{fn POSITION('b' IN-- ? } \n {fn LCASE('ABC')})} = 2", 'cis_loc'),
            ("{fn CONVERT({fn ABS(-23)},SQL_INTEGER)} = 23", 'cis_cv'),
            ("{fn EXTRACT(DAY FROM {fn TIMESTAMPADD(SQL_TSI_DAY,1,{d '2024-02-28'})})} = 29", 'cis_dom'),
            ("{fn LENGTH({interval -'2-06' YEAR TO MONTH})} = 5", 'cis_len'),
            ("{fn LENGTH({guid 'fedcba98-7654-abcd-9876-0123456789ab'})} = 36", 'cis_len'),
            ("{fn IFNULL({fn USER()},'')} IS NOT NULL", 'cis_user'),
            ("{fn coalesce(NULL,{fn ABS(-3)})} = 3", 'coalesce'),
            ("'x%y' LIKE 'x🌙%y' {escape '🌙'}", 'ESCAPE'),
            ("'x%y' LIKE 'x''%y' {escape ''''}", 'ESCAPE'),
            ("'x_' LIKE 'xЖ_' {escape'Ж'}", 'ESCAPE'),
            ("{fn LENGTH('}''{?')} = 4 /* } */", 'cis_len'),
            ("{fn ABS(-1)} = 1 AS [} { ?]", 'ABS'),
            ("count(*) FROM {oj (SELECT 1 x) a LEFT JOIN (SELECT 1 x) b "
             "ON a.x = {fn ABS({fn ABS(-1)})}} WHERE b.x = 1", 'LEFT JOIN')]
        for expression, token in cases:
            query = 'SELECT ' + expression
            result = translated(query)
            require(token in result and translated(result) == result, f'Native SQL {query}: {result}')
            sql(db, result, 1)
            sql(db, query, 1)
        for depth, width in ((64, 1), (2, 256)):
            term = '{fn ABS(' * depth + '?' + ')}' * depth
            result = translated('SELECT ' + ','.join([term] * width))
            require(result.count('?') == width and result.count('ABS(') == depth * width and
                    '{' not in result and '}' not in result, f'Native nesting {depth} x {width}')
        sql(db, 'CREATE TABLE native_guard(v INTEGER)')
        insert = translated('INSERT INTO native_guard VALUES({fn ABS(-9)})')
        sql(db, 'SELECT count(*) FROM native_guard', 0)
        sql(db, insert)
        sql(db, 'SELECT sum(v) FROM native_guard', 9)
        log('PASS native escapes', route, len(cases), 'depth 64, width 256, translation without execution')

        query = ("SELECT {fn ABS({fn CONVERT(?, SQL_INTEGER)})} * 100 + "
                 "{fn ABS(/* ? } */ ?)} * 10 + {fn LENGTH({fn REPEAT('?',?)})}")
        for text in (query, translated(query)):
            st, markers, result, size = P(), S(), I(), L(4)
            values = (I * 3)(-3, -2, 1)
            ok(alloc_st, db, C.byref(st))
            try:
                ok(prepare, st, wide(text), -3)
                ok(count, st, C.byref(markers))
                require(markers.value == 3, f'Nested marker count {markers.value}')
                for i in range(3):
                    ok(bind, st, i + 1, 1, 4, 4, 10, 0, C.byref(values, i * 4), 4, C.byref(size))
                ok(run, st)
                ok(fetch, st)
                ok(data, st, 1, 4, C.byref(result), 4, C.byref(size))
                require(result.value == 321, f'Nested marker order {result.value}')
            finally:
                ok(free_st, st, 1)
        log('PASS native marker order', route, '3 parameters, result 321')

    def commented_escapes():
        native = fn('SQLNativeSqlW', P, P, I, P, I, P)
        prepare = fn('SQLPrepareW', P, P, I)
        count = fn('SQLNumParams', P, P)
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        run = fn('SQLExecute', P)
        db = P()
        ok(alloc_db, env, C.byref(db))
        try:
            ok(connect, db, None, wide(driver + 'Database=:memory:;'), -3, None, 0, None, 0)
            try:
                cases = [
                    ("{fn UCASE /* ? } */ ('ab')} = 'AB'", 'upper'),
                    ("{fn /* ? */ LCASE('ABC')} = 'abc'", 'lower'),
                    ("{fn CONCAT('X', {fn UCASE -- ?\n ('y')})} = 'XY'", 'upper'),
                    ("{fn POSITION /* ? */ ('b' IN 'abc')} = 2", 'cis_loc'),
                    ("{fn CONVERT /* ? */ ('12', /* x */ SQL_INTEGER /* } */)} = 12", 'cis_cv'),
                    ("{fn EXTRACT /* ? */ (YEAR /* x */ FROM '2024-02-29')} = 2024", 'cis_y'),
                    ("{fn TIMESTAMPDIFF(/* x */ SQL_TSI_DAY /* y */, '2024-02-28', '2024-03-01')} = 2", 'cis_dif'),
                    ("{d /* 'wrong' ? */ '2024-02-29' /* 'wrong' */} = '2024-02-29'", "'2024-02-29'"),
                    ("{ /* ? */ t -- 'wrong'\n '12:34:56' /* } */} = '12:34:56'", "'12:34:56'"),
                    ("{fn YEAR({ts/* ' */'2024-02-29 12:34:56'/* ' */})} = 2024", 'cis_y'),
                    ("{guid/* ? */'FEDCBA98-7654-ABCD-9876-0123456789AB'/* } */} = "
                     "'fedcba98-7654-abcd-9876-0123456789ab'", 'fedcba98'),
                    ("'a%b' LIKE 'a!%b' {escape/* ? */'!' -- }\n}", 'ESCAPE'),
                    ("{ /* } */ fn UCASE('test')} = 'TEST'", 'upper'),
                    ("count(*) FROM {oj/* ? */ (SELECT 1 AS x) a LEFT JOIN "
                     "(SELECT 2 AS x) b ON a.x=b.x} WHERE b.x IS NULL", 'LEFT JOIN'),
                    ("{fn/* ? */UCASE('/*abc*/')} = '/*ABC*/'", 'upper')]
                for index, (expression, target) in enumerate(cases):
                    query = 'SELECT ' + expression + ' /* {fn UCASE(?)} */'
                    out, length = C.create_string_buffer(4096), I()
                    ok(native, db, wide(query), -3, out, 2048, C.byref(length))
                    translated = out.raw[:2 * length.value].decode('utf-16le')
                    require(target in translated and translated.endswith(' /* {fn UCASE(?)} */'),
                            f'Native escape {index}: {translated}')
                    sql(db, translated, 1)
                    sql(db, query, 1)
                st, markers, value, size = P(), S(), I(12), L(4)
                ok(alloc_st, db, C.byref(st))
                try:
                    ok(prepare, st, wide('SELECT {fn CONVERT(?, /* ? */ SQL_INTEGER)}'), -3)
                    ok(count, st, C.byref(markers))
                    require(markers.value == 1, 'Marker inside comment counted')
                    ok(bind, st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(size))
                    ok(run, st)
                    ok(fetch, st)
                    result = I()
                    ok(data, st, 1, 4, C.byref(result), 4, C.byref(size))
                    require(result.value == 12, 'Prepared conversion')
                finally:
                    ok(free_st, st, 1)
                log('PASS commented escapes', route, len(cases), markers.value)
                native_escapes(db)
                literals = [
                    ("'326' YEAR(4)", '326'), ("'326' MONTH(3)", '326'),
                    ("'3261' DAY(4)", '3261'), ("'25' HOUR", '25'),
                    ("'61' MINUTE", '61'), ("'62.123456' SECOND", '62.123456'),
                    ("'2-06' YEAR TO MONTH", '2-06'), ("'3 04' DAY TO HOUR", '3 04'),
                    ("'3 04:05' DAY TO MINUTE", '3 04:05'),
                    ("-'163 12:39:59.163' DAY(3) TO SECOND(3)", '-163 12:39:59.163'),
                    ("'25:04' HOUR TO MINUTE", '25:04'),
                    ("'25:04:05.01' HOUR TO SECOND(2)", '25:04:05.01'),
                    ("'61:02.000001' MINUTE TO SECOND", '61:02.000001'),
                    ("+ '4294967295.123456789' SECOND(10,9)", '4294967295.123456789'),
                    ("/* ? */ - /* } */ '2 03:04:05' dAy /* ? */ TO SeConD(0)", '-2 03:04:05')]
                for literal, expected in literals:
                    query = "SELECT {InTeRvAl " + literal + "} = '" + expected + "'"
                    ok(native, db, wide(query), -3, out, 2048, C.byref(length))
                    translated = out.raw[:2 * length.value].decode('utf-16le')
                    require(translated == f"SELECT '{expected}' = '{expected}'",
                            f'Interval translation {literal}: {translated}')
                    sql(db, query, 1)
                    sql(db, translated, 1)
                sql(db, "SELECT {fn LENGTH({interval -'2-06' YEAR TO MONTH})}", 5)
                log('PASS interval literals', route, len(literals))
                st = P()
                ok(alloc_st, db, C.byref(st))
                try:
                    query = "SELECT {fn LENGTH({interval /* ? */ -'2-06' YEAR TO MONTH})} + ?"
                    ok(prepare, st, wide(query), -3)
                    ok(count, st, C.byref(markers))
                    require(markers.value == 1, 'Interval marker count')
                    value.value, size.value = 12, 4
                    ok(bind, st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(size))
                    ok(run, st)
                    ok(fetch, st)
                    ok(data, st, 1, 4, C.byref(result), 4, C.byref(size))
                    require(result.value == 17, 'Prepared interval result')
                    log('PASS prepared interval', route)
                finally:
                    ok(free_st, st, 1)
                if not driver:
                    invalid = ["'223' YEAR", "'223.16' SECOND(3,1)", "'22.1234567' SECOND",
                               "'3-12' YEAR TO MONTH", "'1 24' DAY TO HOUR",
                               "'1:60' MINUTE TO SECOND", "'1:000' HOUR TO MINUTE",
                               "'1' YEAR TO DAY", "'1' DAY TO DAY", "'1' SECOND TO YEAR",
                               "'1' HOUR(2,1)", "'1' DAY(0)", "'1' SECOND(2,10)",
                               "'4294967296' DAY(10)", "'1.0' SECOND(2,0)", "'-1' YEAR",
                               "'1' DAY extra", "? DAY", "'1' DAY(2", "'1' DAY TO",
                               "'1' DAYTOHOUR", "'1' MONTH TO YEAR", "'1' DAY(1234567890123)"]
                    for bad in invalid:
                        query = 'SELECT {interval ' + bad + '}'
                        require(native(db, wide(query), -3, out, 2048, C.byref(length)) == -1,
                                f'Invalid interval accepted: {bad}')
                        diagnostic(2, db, 'HY000')
                    query = "SELECT {fn LENGTH({interval '1-12' YEAR TO MONTH})}"
                    require(native(db, wide(query), -3, out, 2048, C.byref(length)) == -1,
                            'Invalid nested interval accepted')
                    diagnostic(2, db, 'HY000')
                    log('PASS malformed interval literals', route, len(invalid) + 1)
                if not driver:
                    for bad in ("{d /* ? */ ?}", "{t '12:00' extra}", "{ts 'unclosed}",
                                "{fn YEAR({d '2024-01-01' extra})}", "{escape /* ? */ !}",
                                "{guid /* ? */ 'bad'}"):
                        rc = native(db, wide('SELECT ' + bad), -3, out, 2048, C.byref(length))
                        require(rc == -1, f'Accepted malformed escape {bad}')
                        diagnostic(2, db, 'HY000')
                    log('PASS malformed literal escapes', route, 6)
            finally:
                ok(disconnect, db)
        finally:
            ok(free_db, db)

    def parameter_api(db):
        """Exercise SQLDescribeParam itself on the direct ODBC 2/3 handles."""
        st = P()
        prepare = fn('SQLPrepareW', P, P, I)
        describe = fn('SQLDescribeParam', P, U, P, P, P, P)
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        ok(alloc_st, db, C.byref(st))
        try:
            def invalid(number, expected):
                code = S(777)
                require(describe(st, number, C.byref(code), None, None, None) == -1,
                        f'Describe accepted index {number}')
                diagnostic(3, st, expected)
                require(code.value == 777, 'Describe changed output on error')

            def partial(number, expected):
                for mask in range(16):
                    fields = S(777), C.c_size_t(777), S(777), S(777)
                    args = [C.byref(v) if mask & (1 << i) else None for i, v in enumerate(fields)]
                    ok(describe, st, number, *args)
                    got = tuple(v.value for v in fields)
                    want = tuple(value if args[i] else 777 for i, value in enumerate(expected))
                    require(got == want, f'ODBC {version} mask {mask} index {number}: {got} expected {want}')

            invalid(1, 'HY010' if version == 3 else 'S1010')
            ok(prepare, st, wide('SELECT CAST(? AS DATE),CAST(? AS TIME(3)),CAST(? AS TIMESTAMP(6)),'
                                 'CAST(? AS NUMERIC(19,4))'), -3)
            state = '07009' if version == 3 else 'S1093'
            for number in (0, 5, 65535):
                invalid(number, state)
            date = 91 if version == 3 else 9
            partial(1, (date, 10, 0, 2))
            partial(2, (date+1, 12, 3, 2))
            partial(3, (date+2, 26, 6, 2))
            partial(4, (2, 19, 4, 2))
            value, length = I(17), L(4)
            ok(bind, st, 4, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length))
            partial(4, (4, 10, 0, 2))
            ok(prepare, st, wide('SELECT CAST(? AS BIGINT)'), -3)
            invalid(4, state)
            ok(free_st, st, 3)
            partial(1, (-5, 19, 0, 2))
            length.value = -2  # SQL_DATA_AT_EXEC
            token = P()
            request = fn('SQLParamData', P, P)
            ok(bind, st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length))
            require(fn('SQLExecute', P)(st) == 99, 'Expected deferred input')
            invalid(1, 'HY010' if version == 3 else 'S1010')
            require(request(st, C.byref(token)) == 99 and token.value == C.addressof(value),
                    'Deferred token changed after SQLDescribeParam')
            ok(fn('SQLPutData', P, P, L), st, C.byref(value), 4)
            invalid(1, 'HY010' if version == 3 else 'S1010')
            ok(request, st, C.byref(token))
            ok(fetch, st)
            received = I()
            ok(data, st, 1, 4, C.byref(received), 4, C.byref(length))
            require(received.value == value.value and length.value == 4, 'Wrong deferred input')
            ok(free_st, st, 0)
            ok(free_st, st, 3)
            partial(1, (-5, 19, 0, 2))
            log('PASS DescribeParam API', route, version, '16 masks, indices, reprepare, deferred input')
        finally:
            ok(free_st, st, 1)

    def parameter_types():
        prepare = fn('SQLPrepareW', P, P, I)
        describe = fn('SQLDescribeParam', P, U, P, P, P, P)
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        field = fn('SQLGetDescFieldW', P, S, S, P, I, P)
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        integer, price, label = (4, 10, 0, 0), (3, 10, 2, 1), (-9, 40, 0, 1)
        page = (-5, 19, 0, 0)
        offset_type = page[:3] + (2,)
        double_type = (8, 15, 0, 2)
        fallback = (-10, 65536, 0, 2)

        def check(index, expected):
            fields = S(), C.c_size_t(), S(), S()
            ok(describe, stmt, index, *(C.byref(v) for v in fields))
            actual = tuple(v.value for v in fields)
            require(actual == expected, f'Parameter {index}: {actual} expected {expected}')
            digits_field = 1005 if actual[0] in (92, 93) else 1006
            for code, value in zip((2, 1003, digits_field, 1008), fields):
                value.value = 99
                ok(field, ipd, index, code, C.byref(value), 0, None)
            actual = tuple(v.value for v in fields)
            require(actual == expected, f'IPD {index}: {actual} expected {expected}')

        def run(settings, legacy):
            nonlocal stmt, ipd
            db, stmt, ipd = P(), P(), P()
            ok(alloc_db, env, C.byref(db))
            try:
                out = C.create_string_buffer(8192)
                ok(connect, db, None, wide(settings), -3, out, 4096, None, 0)
                try:
                    result = out.raw.decode('utf-16le').split('\0', 1)[0]
                    if settings.startswith('DSN=') and 'ParameterMetadata=' not in settings:
                        require('ParameterMetadata=' not in result, 'Replayed inherited parameter metadata')
                    else:
                        require('ParameterMetadata=' + ('Legacy' if legacy else 'Auto') + ';' in result,
                                'Completed parameter metadata mode')
                    sql(db, 'CREATE TEMP TABLE "order lines"(id INTEGER NOT NULL, '
                            'price DECIMAL(10,2), "item name" VARCHAR(40))')
                    ok(alloc_st, db, C.byref(stmt))
                    try:
                        ok(get, stmt, 10013, C.byref(ipd), C.sizeof(P), None)
                        cases = [
                            ('INSERT INTO "order lines" VALUES(?,?,?)', (integer, price, label)),
                            ('INSERT INTO [order lines](price,id) VALUES(?,?),(?,?)',
                             (price, integer, price, integer)),
                            ('UPDATE temp."order lines" AS x SET price=? WHERE x.id=?', (price, integer)),
                            ('DELETE FROM "order lines" WHERE id >= ? AND price <> ?', (integer, price)),
                            ("SELECT '?' FROM [order lines] t WHERE t.[item name] LIKE /* ? */ ?", (label,)),
                            ('SELECT CAST(? AS INTEGER), CAST(? AS DECIMAL(12,3))',
                             ((4, 10, 0, 2), (3, 12, 3, 2))),
                            ('SELECT ?', (fallback,)),
                            ('SELECT * FROM [order lines] WHERE id + 1 = ?', (fallback,)),
                            ('SELECT * FROM [order lines] a JOIN [order lines] b ON a.id=b.id WHERE a.id=?',
                             (integer,)),
                            ('SELECT * FROM [order lines] WHERE id IN (?, /* ? */ ?, ?)',
                             (integer, integer, integer)),
                            ('SELECT * FROM [order lines] x WHERE x.price BETWEEN ? AND ?',
                             (price, price)),
                            ('SELECT * FROM [order lines] WHERE ? = id', (integer,)),
                            ('SELECT * FROM [order lines] AS x WHERE ? <= x.price AND ? <> x.id',
                             (price, integer)),
                            ('DELETE FROM [order lines] WHERE [item name] NOT IN (?,?) AND id IS ?',
                             (label, label, integer)),
                            ('UPDATE [order lines] SET price=? WHERE id NOT BETWEEN ? AND ?',
                             (price, integer, integer)),
                            ('SELECT * FROM [order lines] WHERE ? IS NOT [item name] OR price IS NOT ?',
                             (label, price)),
                            ('SELECT * FROM [order lines] WHERE [item name] NOT LIKE ? LIMIT ?',
                             (label, page)),
                            ('SELECT * FROM [order lines] WHERE (id IN (?) OR ? >= price) ORDER BY id',
                             (integer, price)),
                            ('SELECT * FROM [order lines] WHERE ? = id + 1', (fallback,)),
                            ('SELECT * FROM [order lines] WHERE price + id IN (?,?)', (fallback, fallback)),
                            ('SELECT * FROM [order lines] WHERE id IN (?, ? + 1)', (integer, fallback)),
                            ('SELECT * FROM [order lines] WHERE price BETWEEN ? AND ? + 1',
                             (fallback, fallback)),
                            ('SELECT * FROM [order lines] WHERE id IN (SELECT ?)', (fallback,)),
                            ('SELECT * FROM [order lines] WHERE ? LIKE [item name]', (fallback,)),
                            ('SELECT * FROM [order lines] WHERE id BETWEEN ? AND ? AND price IN (?,?)',
                             (integer, integer, price, price)),
                            ('SELECT * FROM [order lines] WHERE NOT (id = ?)', (integer,)),
                            ('UPDATE [order lines] SET price=?, [item name]=? WHERE ? == id',
                             (price, label, integer)),
                            ('SELECT * FROM [order lines] WHERE ? + 1 = price', (fallback,)),
                            ('SELECT * FROM [order lines] WHERE ? IS id GROUP BY id', (integer,)),
                            ('SELECT * FROM [order lines] WHERE id IN (' + ','.join(['?'] * 252) + ')',
                             (integer,) * 252),
                            ('SELECT * FROM [order lines] WHERE id IN (' + ','.join(['?'] * 253) + ')',
                             (fallback,) * 253),
                            ('SELECT * FROM [order lines] WHERE id=?', (integer,))]
                        for idx, (query, types) in enumerate(cases):
                            log('Parameter case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS predicate metadata', route, 'Legacy' if legacy else 'Auto', len(cases))
                        value, length = I(1), L(4)
                        ok(bind, stmt, 1, 1, 4, 5, 5, 0, C.byref(value), 4, C.byref(length))
                        check(1, (5, 5, 0, 2))
                        ok(free_st, stmt, 3)
                        check(1, fallback if legacy else integer)
                        sql(db, 'SELECT count(*) FROM [order lines]', 0)
                        sql(db, 'CREATE TEMP TABLE parts('
                                'v TEXT GENERATED ALWAYS AS (id + 1) VIRTUAL, '
                                'id INTEGER NOT NULL, '
                                's INTEGER AS (id * 2) STORED, '
                                'price DECIMAL(10,2), "item name" VARCHAR(40))')
                        sql(db, 'CREATE TABLE IF NOT EXISTS main.parts(price DECIMAL(10,2), '
                                'g TEXT AS (price), id INTEGER NOT NULL)')
                        sql(db, "ATTACH ':memory:' AS [other db]")
                        sql(db, 'CREATE TABLE [other db].[p q]("item name" VARCHAR(40), '
                                'g INTEGER AS (length("item name")), id INTEGER NOT NULL)')
                        layout_cases = [
                            ('INSERT INTO parts VALUES(?,?,?)', (integer, price, label)),
                            ('REPLACE INTO temp.parts VALUES(?,?,?),(?,?,?)', (integer, price, label) * 2),
                            ('INSERT OR IGNORE INTO parts VALUES(1,?,?),(?,2,?)',
                             (price, label, integer, label)),
                            ('INSERT INTO temp.parts([item name],price,id) VALUES(?,?,?)',
                             (label, price, integer)),
                            ('INSERT INTO main.parts VALUES(?,?)', (price, integer)),
                            ('INSERT INTO [other db].[p q] VALUES(?,?)', (label, integer)),
                            ('INSERT INTO parts VALUES(?,coalesce(?,0),?)', (integer, fallback, label)),
                            ('INSERT INTO parts VALUES(?,?,?) RETURNING s', (integer, price, label)),
                            ('INSERT INTO parts VALUES(?,?,?) RETURNING coalesce(?,s)',
                             (integer, price, label, (4, 10, 0, 1))),
                            ('UPDATE parts SET price=? WHERE id=? RETURNING ?',
                             (price, integer, fallback)),
                            ('DELETE FROM parts WHERE id IN (?,?) RETURNING v', (integer, integer))]
                        for idx, (query, types) in enumerate(layout_cases):
                            log('Layout case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        sql(db, 'SELECT count(*) FROM temp.parts', 0)
                        sql(db, 'SELECT count(*) FROM main.parts', 0)
                        sql(db, 'SELECT count(*) FROM [other db].[p q]', 0)
                        log('PASS layout metadata', route, 'Legacy' if legacy else 'Auto', len(layout_cases))
                        # Execute once after the metadata-only checks. The first
                        # writable position must be id despite the leading v.
                        query = "INSERT INTO parts VALUES(?,12.50,'probe') RETURNING s"
                        ok(prepare, stmt, wide(query), -3)
                        check(1, fallback if legacy else integer)
                        value, length = I(17), L(4)
                        ok(bind, stmt, 1, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length))
                        ok(fn('SQLExecute', P), stmt)
                        ok(fetch, stmt)
                        actual = I()
                        ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                        require(actual.value == 34, f'Generated RETURNING value {actual.value}')
                        require(fetch(stmt) == 100, 'Unexpected second RETURNING row')
                        ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        sql(db, "SELECT count(*) FROM temp.parts WHERE id=17 AND v='18' AND s=34 "
                                "AND price=12.5 AND [item name]='probe'", 1)
                        sql(db, 'SELECT count(*) FROM main.parts', 0)
                        log('PASS generated insert', route, actual.value)
                        sql(db, 'CREATE UNIQUE INDEX temp.parts_id ON parts(id)')
                        sql(db, 'CREATE UNIQUE INDEX temp.parts_label ON parts("item name")')
                        base = 'INSERT INTO parts VALUES(?,?,?) ON CONFLICT'
                        row = (integer, price, label)
                        upserts = [
                            (base + '(id) DO NOTHING', row),
                            (base + ' DO NOTHING RETURNING ?', row + (fallback,)),
                            (base + '(id) DO UPDATE SET price=?, [item name]=? WHERE id=?',
                             row + (price, label, integer)),
                            (base + ' DO UPDATE SET price=excluded.price WHERE excluded.id IN (?,?)',
                             row + (integer, integer)),
                            (base + '(id) DO UPDATE SET price=coalesce(?,price) WHERE ? < excluded.price',
                             row + (price, price)),
                            (base + '(id) DO UPDATE SET price=price+? WHERE id BETWEEN ? AND ?',
                             row + (fallback, integer, integer)),
                            (base + '(id) DO UPDATE SET price=? ON CONFLICT DO NOTHING',
                             row + (price,)),
                            (base + '(id) DO NOTHING ON CONFLICT([item name]) DO UPDATE SET id=?',
                             row + (integer,)),
                            ('INSERT INTO temp.parts AS p(price,id) VALUES(?,?),(?,?) '
                             'ON /* ? */ CONFLICT(id) DO UPDATE SET price=? WHERE p.id=? RETURNING ?',
                             (price, integer, price, integer, price, integer, fallback)),
                            (base + '(id) DO UPDATE SET price=CAST(? AS DECIMAL(9,3))',
                             row + ((3, 9, 3, 2),)),
                            (base + '(id) DO UPDATE SET price=? WHERE excluded.price>? '
                             'ON CONFLICT DO UPDATE SET [item name]=? RETURNING s',
                             row + (price, price, label))]
                        for idx, (query, types) in enumerate(upserts):
                            log('UPSERT case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        sql(db, 'SELECT count(*) FROM temp.parts', 1)
                        log('PASS upsert metadata', route, 'Legacy' if legacy else 'Auto', len(upserts))
                        query = ("INSERT INTO parts VALUES(?,?,'new') ON CONFLICT(id) "
                                 "DO UPDATE SET price=? WHERE excluded.price>? RETURNING price")
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, price, price, price)
                        values = [I() for _ in expected]
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]),
                               4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for params, result in [((17, 20, 31, 10), 31), ((18, 22, 99, 10), 22)]:
                            for value, number in zip(values, params):
                                value.value = number
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(actual.value == result, f'UPSERT returned {actual.value}')
                            require(fetch(stmt) == 100, 'Unexpected second UPSERT row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        sql(db, "SELECT count(*) FROM temp.parts WHERE id=17 AND price=31 "
                                "AND [item name]='probe' AND s=34", 1)
                        sql(db, "SELECT count(*) FROM temp.parts WHERE id=18 AND price=22 "
                                "AND [item name]='new' AND s=36", 1)
                        query = "INSERT INTO parts VALUES(17,1,'skip') ON CONFLICT(id) DO NOTHING"
                        require(execute(stmt, wide(query), -3) == 100, 'Expected SQL_NO_DATA on conflict')
                        sql(db, "SELECT count(*) FROM temp.parts WHERE id=17 AND price=31 "
                                "AND [item name]='probe'", 1)
                        sql(db, "SELECT count(*) FROM temp.parts", 2)
                        sql(db, "SELECT count(*) FROM main.parts", 0)
                        log('PASS upsert execution', route, 31, 22)
                        sql(db, 'CREATE TEMP TABLE prices(id VARCHAR(40), cost DECIMAL(10,2), qty INTEGER NOT NULL)')
                        sql(db, "INSERT INTO prices VALUES('probe', 31, 17)")
                        joined = 'SELECT p.id FROM parts p JOIN prices q ON p.[item name]=q.id '
                        join_cases = [
                            (joined + 'WHERE p.id=? AND q.id=?', (integer, label)),
                            (joined + 'WHERE ? <= q.cost AND p.id IN (?,?)', (price, integer, integer)),
                            (joined + 'AND q.qty=? WHERE p.price BETWEEN ? AND ?', (integer, price, price)),
                            (joined + 'WHERE cost=? AND p.id=?', (price, integer)),
                            (joined + 'WHERE q.qty+1=? AND q.id LIKE ?', (fallback, label)),
                            ('SELECT * FROM parts LEFT OUTER JOIN prices ON prices.qty=? '
                             'WHERE parts.id=? AND prices.id=?', (integer, integer, label)),
                            ('SELECT * FROM parts AS [one x] INNER JOIN temp.prices AS "two y" '
                             'ON [one x].id="two y".qty AND "two y".cost=? WHERE [one x].id=?',
                             (price, integer)),
                            ('SELECT * FROM temp.parts a CROSS JOIN main.parts b '
                             'WHERE a.[item name]=? AND b.price=?', (label, price)),
                            (joined + 'AND p.id=? LEFT JOIN [other db].[p q] r ON r.id=? '
                             'WHERE r.[item name]=? AND q.cost=?', (integer, integer, label, price)),
                            ('SELECT * FROM parts p JOIN prices q USING(id) WHERE id=?', (fallback,)),
                            ('SELECT * FROM parts p JOIN (SELECT * FROM prices) q ON q.qty=p.id '
                             'WHERE p.id=?', (integer,)),
                            ('SELECT * FROM parts p, prices q WHERE p.id=?', (integer,)),
                            (joined + 'WHERE p.id=? AND q.id IN (SELECT ?)', (integer, fallback))]
                        for idx, (query, types) in enumerate(join_cases):
                            log('Join case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS join metadata', route, 'Legacy' if legacy else 'Auto', len(join_cases))
                        sql(db, 'CREATE TEMP VIEW price_view AS SELECT id,qty,cost FROM prices')
                        unique_cases = [
                            (joined + 'WHERE cost=? AND qty=?', (price, integer)),
                            (joined + 'WHERE ? <= COST AND [item name] LIKE ?', (price, label)),
                            (joined + 'AND qty=? WHERE price BETWEEN ? AND ?', (integer, price, price)),
                            (joined + 'WHERE cost IN (?,?,?) AND qty IS NOT ?',
                             (price, price, price, integer)),
                            ('SELECT * FROM parts p JOIN prices q USING(id) WHERE id=? AND cost=?',
                             (fallback, price)),
                            ('SELECT * FROM parts NATURAL JOIN prices WHERE id=? AND qty=?',
                             (fallback, integer)),
                            ('SELECT * FROM parts a JOIN parts b USING(id) WHERE id=? AND b.id=?',
                             (fallback, integer)),
                            ('SELECT * FROM parts p LEFT JOIN prices q ON qty=? WHERE s=?',
                             (integer, (4, 10, 0, 1))),
                            ('SELECT * FROM [other db].[p q] r, temp.prices q WHERE qty=? AND [item name]=?',
                             (integer, label)),
                            ('SELECT * FROM parts p JOIN price_view q USING(id) WHERE id=? AND price=?',
                             (fallback, price)),
                            (joined + 'WHERE cost+1=? OR price=?', (fallback, price)),
                            (joined + 'JOIN [other db].[p q] r ON r.id=p.id WHERE qty=? AND r.id=?',
                             (integer, integer)),
                            (joined + 'WHERE qty IN (' + ','.join(['?'] * 100) + ')', (integer,) * 100)]
                        for idx, (query, types) in enumerate(unique_cases):
                            log('Unique join case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS unique join metadata', route, 'Legacy' if legacy else 'Auto', len(unique_cases))
                        query = joined + 'AND qty=? WHERE q.id=?'
                        ok(prepare, stmt, wide(query), -3)
                        check(1, fallback if legacy else integer)
                        check(2, fallback if legacy else label)
                        key, key_len = I(17), L(4)
                        name, name_len = C.create_string_buffer(b'probe'), L(5)
                        ok(bind, stmt, 1, 1, 4, 4, 10, 0, C.byref(key), 4, C.byref(key_len))
                        ok(bind, stmt, 2, 1, 1, 12, 12, 0, name, 6, C.byref(name_len))
                        check(2, (12, 12, 0, 2))
                        ok(fn('SQLExecute', P), stmt)
                        ok(fetch, stmt)
                        ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                        require(actual.value == 17, 'Joined row mismatch')
                        require(fetch(stmt) == 100, 'Unexpected second joined row')
                        ok(free_st, stmt, 0)
                        key.value = 18
                        ok(fn('SQLExecute', P), stmt)
                        require(fetch(stmt) == 100, 'Joined row returned for changed key')
                        ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        check(1, fallback if legacy else integer)
                        check(2, fallback if legacy else label)
                        log('PASS join execution', route, actual.value)
                        sql(db, 'CREATE TEMP VIEW renamed(code, amount, next_qty) AS SELECT id,cost,qty+1 FROM price_view')
                        sql(db, 'CREATE VIEW [other db].[v q] AS SELECT [item name],id FROM [p q]')
                        vi, vp, vl = (item[:3] + (2,) for item in (integer, price, label))
                        mixed = 'SELECT * FROM parts p JOIN price_view q ON p.id=q.qty '
                        view_cases = [
                            ('SELECT * FROM price_view WHERE cost=?', (vp,)),
                            ('SELECT * FROM temp.price_view v WHERE v.id=? AND ?<v.qty', (vl, vi)),
                            ('SELECT * FROM renamed WHERE code=? AND amount BETWEEN ? AND ?', (vl, vp, vp)),
                            ('SELECT * FROM renamed WHERE next_qty=?', (fallback,)),
                            ('SELECT * FROM [other db].[v q] WHERE [item name]=? AND id=?', (vl, vi)),
                            (mixed + 'WHERE q.id=? AND p.id=?', (vl, integer)),
                            (mixed + 'WHERE cost=? AND qty=? AND price=?', (vp, vi, price)),
                            ('SELECT * FROM parts JOIN price_view USING(id) WHERE id=?', (fallback,)),
                            ('SELECT * FROM renamed r JOIN price_view v ON r.code=v.id WHERE next_qty=? AND qty=?', (fallback, vi)),
                            ('SELECT * FROM price_view WHERE qty IN (' + ','.join(['?'] * 100) + ')', (vi,) * 100)]
                        for idx, (query, types) in enumerate(view_cases):
                            if idx in (0, 5):
                                sql(db, 'PRAGMA short_column_names=' + ('OFF' if idx else 'ON'))
                                sql(db, 'PRAGMA full_column_names=' + ('ON' if idx else 'OFF'))
                            log('View case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS view metadata', route, 'Legacy' if legacy else 'Auto', len(view_cases))
                        ok(prepare, stmt, wide('SELECT qty FROM price_view WHERE cost=?'), -3)
                        check(1, fallback if legacy else vp)
                        key.value, key_len.value = 31, 4
                        ok(bind, stmt, 1, 1, 4, 4, 10, 0, C.byref(key), 4, C.byref(key_len))
                        check(1, (4, 10, 0, 2))
                        ok(fn('SQLExecute', P), stmt)
                        ok(fetch, stmt)
                        actual = I()
                        ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                        require(actual.value == 17, 'View row mismatch')
                        require(fetch(stmt) == 100, 'Unexpected second view row')
                        ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        check(1, fallback if legacy else vp)
                        log('PASS view execution', route, actual.value)
                        sql(db, 'CREATE TEMP VIEW edit_prices(code, units, amount, doubled) '
                                'AS SELECT id,qty,cost,qty*2 FROM prices')
                        sql(db, 'CREATE TEMP TRIGGER add_price INSTEAD OF INSERT ON edit_prices '
                                'BEGIN INSERT INTO prices VALUES(new.code,new.amount,new.units); END')
                        sql(db, 'CREATE TEMP TRIGGER change_price INSTEAD OF UPDATE ON edit_prices '
                                'BEGIN UPDATE prices SET cost=new.amount,qty=new.units WHERE id=old.code; END')
                        sql(db, 'CREATE TEMP TRIGGER remove_price INSTEAD OF DELETE ON edit_prices '
                                'BEGIN DELETE FROM prices WHERE id=old.code; END')
                        writes = [
                            ('INSERT INTO edit_prices(amount,code,units) VALUES(?,?,?)', (vp, vl, vi)),
                            ('INSERT INTO temp.edit_prices VALUES(?,?,?,?)', (vl, vi, vp, fallback)),
                            ('INSERT INTO edit_prices(code,units) VALUES(?,?),(?,?)', (vl, vi, vl, vi)),
                            ('UPDATE temp.edit_prices SET amount=?,units=? WHERE code=?', (vp, vi, vl)),
                            ('UPDATE edit_prices AS e SET units=? WHERE e.amount BETWEEN ? AND ?', (vi, vp, vp)),
                            ('UPDATE edit_prices SET doubled=? WHERE units=?', (fallback, vi)),
                            ('DELETE FROM temp.edit_prices WHERE code=? AND amount=?', (vl, vp)),
                            ('DELETE FROM edit_prices WHERE units IN (?,?)', (vi, vi))]
                        for idx, (query, types) in enumerate(writes):
                            log('View write case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS view write metadata', route, 'Legacy' if legacy else 'Auto', len(writes))
                        for query, item, number, count in [
                                ("INSERT INTO edit_prices(code,amount,units) VALUES('new',?,42)", vp, 23, 1),
                                ("UPDATE edit_prices SET amount=? WHERE code='new'", vp, 37, 1),
                                ("DELETE FROM edit_prices WHERE units=?", vi, 42, 0)]:
                            ok(prepare, stmt, wide(query), -3)
                            check(1, fallback if legacy else item)
                            key.value, key_len.value = number, 4
                            ok(bind, stmt, 1, 1, 4, 4, 10, 0, C.byref(key), 4, C.byref(key_len))
                            check(1, (4, 10, 0, 2))
                            ok(fn('SQLExecute', P), stmt)
                            affected = L(999)
                            ok(fn('SQLRowCount', P, P), stmt, C.byref(affected))
                            require(affected.value == -1, f'Indirect count {affected.value}')
                            ok(free_st, stmt, 0)
                            ok(free_st, stmt, 3)
                            check(1, fallback if legacy else item)
                            sql(db, "SELECT count(*) FROM prices WHERE id='new'", count)
                            if count:
                                sql(db, "SELECT cost FROM prices WHERE id='new' AND qty=42", number)
                        sql(db, "SELECT count(*) FROM prices WHERE id='probe' AND qty=17 AND cost=31", 1)

                        for query, rc, rows in [
                                ("DELETE FROM edit_prices WHERE units=42", 100, 0),
                                ("UPDATE edit_prices SET amount=99 WHERE code='missing'", 100, 0),
                                ("UPDATE prices SET cost=32 WHERE id='probe'", 0, 1)]:
                            ok(prepare, stmt, wide(query), -3)
                            result = fn('SQLExecute', P)(stmt)
                            require(result == rc, f'{query} rc={result}')
                            ok(fn('SQLRowCount', P, P), stmt, C.byref(affected))
                            require(affected.value == rows, f'{query} count={affected.value}')
                            ok(free_st, stmt, 0)
                        log('PASS view triggers', route, 'insert update delete')
                        row_cases = [
                            ('SELECT * FROM prices WHERE (id,cost)=(?,?)', (label, price)),
                            ('SELECT * FROM prices p WHERE (?, ?, ?) <= (p.qty,p.id,p.cost)', (integer, label, price)),
                            ('SELECT * FROM prices WHERE NOT ((cost,qty) <> (?,?))', (price, integer)),
                            ('SELECT * FROM prices WHERE (qty,id) IS NOT DISTINCT FROM (?,?)', (integer, label)),
                            ('SELECT * FROM prices WHERE cost IS DISTINCT FROM ? AND ? IS NOT DISTINCT FROM id', (price, label)),
                            ('SELECT * FROM price_view WHERE (qty,cost) IS (?,?)', (vi, vp)),
                            ('SELECT * FROM [other db].[p q] WHERE ([item name],id) >= (?,?)', (label, integer)),
                            (joined + 'WHERE (p.id,q.cost,qty) > (?,?,?)', (integer, price, integer)),
                            ('SELECT * FROM parts p JOIN prices q ON (q.id,p.price)=(?,?) WHERE p.id=?', (label, price, integer)),
                            ('UPDATE prices SET (qty,cost)=(?,?) WHERE (id,qty)=(?,?)', (integer, price, label, integer)),
                            ('DELETE FROM prices WHERE (id,qty) != (?,?)', (label, integer)),
                            ('SELECT * FROM prices WHERE (qty,1)=(?,?)', (integer, fallback)),
                            ('SELECT * FROM prices WHERE (NULL,id) IS (?,?)', (fallback, label)),
                            ('SELECT * FROM prices WHERE (qty+1,id)=(?,?) AND cost=?', (fallback, fallback, price)),
                            ('SELECT * FROM prices WHERE (qty,id)=(?,upper(?))', (fallback, fallback)),
                            ('SELECT * FROM prices WHERE (?,?)=(qty,cost+1)', (fallback, fallback))]
                        for idx, (query, types) in enumerate(row_cases):
                            log('Row value case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS row value metadata', route, 'Legacy' if legacy else 'Auto', len(row_cases))
                        query = 'UPDATE prices SET (qty,cost)=(?,?) WHERE (qty,cost)=(?,?)'
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, price, integer, price)
                        values = [I(v) for v in (19, 44, 17, 32)]
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        ok(fn('SQLExecute', P), stmt)
                        ok(free_st, stmt, 0)
                        sql(db, "SELECT count(*) FROM prices WHERE id='probe' AND qty=19 AND cost=44", 1)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS row value update', route, 19, 44)
                        ranges = [
                            ('SELECT * FROM prices WHERE (id,cost) BETWEEN (?,?) AND (?,?)', (label, price) * 2),
                            ('SELECT * FROM prices p WHERE (p.qty,p.id,p.cost) NOT BETWEEN (?,?,?) AND (?,?,?)',
                             (integer, label, price) * 2),
                            ('SELECT * FROM prices WHERE (qty,id) IN (VALUES (?,?),(?,?),(?,?))', (integer, label) * 3),
                            ('SELECT * FROM prices WHERE (qty,cost) NOT IN ((?,?),(?,?))', (integer, price) * 2),
                            ('SELECT * FROM price_view WHERE (qty,cost) NOT IN (VALUES (?,?))', (vi, vp)),
                            ('SELECT * FROM [other db].[p q] WHERE ([item name],id) BETWEEN (?,?) AND (?,?)',
                             (label, integer) * 2),
                            (joined + 'WHERE (qty,price) IN (VALUES (?,?),(?,?))', (integer, price) * 2),
                            (joined + 'WHERE (p.id,q.cost) BETWEEN (?,?) AND (?,?) AND qty=?', (integer, price) * 2 + (integer,)),
                            ('SELECT * FROM parts JOIN prices USING(id) WHERE (id,cost) IN (VALUES (?,?),(?,?))',
                             (fallback, price) * 2),
                            ('UPDATE prices SET cost=? WHERE (qty,id) NOT IN (VALUES (?,?),(?,?))', (price,) + (integer, label) * 2),
                            ('DELETE FROM prices WHERE (qty,id) BETWEEN (?,?) AND (?,?)', (integer, label) * 2),
                            ('SELECT * FROM prices WHERE (qty,id) IN (VALUES (?,?),(?,upper(?))) AND cost=?',
                             (fallback,) * 4 + (price,)),
                            ('SELECT * FROM prices WHERE (qty,id) BETWEEN (?,?) AND (?+1,?)', (fallback,) * 4),
                            ('SELECT * FROM prices WHERE (qty,id) IN (VALUES ' + ','.join(['(?,?)'] * 60) + ')',
                             (integer, label) * 60)]
                        for idx, (query, types) in enumerate(ranges):
                            log('Row range case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS row range metadata', route, 'Legacy' if legacy else 'Auto', len(ranges))
                        query = 'SELECT qty FROM prices WHERE (qty,cost) IN (VALUES (?,?),(?,?))'
                        ok(prepare, stmt, wide(query), -3)
                        values = [I(v) for v in (19, 45, 19, 44)]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                        ok(fn('SQLExecute', P), stmt)
                        ok(fetch, stmt)
                        ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                        require(actual.value == 19 and fetch(stmt) == 100, 'Wrong row list result')
                        ok(free_st, stmt, 0)
                        values[3].value = 43
                        ok(fn('SQLExecute', P), stmt)
                        require(fetch(stmt) == 100, 'Stale second tuple')
                        ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS row list execution', route, 19, 'then empty')
                        search_cases = [
                            ('SELECT * FROM prices WHERE id COLLATE NOCASE = ?', (label,)),
                            ('SELECT * FROM prices WHERE ? COLLATE NOCASE = id COLLATE BINARY', (label,)),
                            ('SELECT * FROM prices WHERE id = ? COLLATE "NOCASE"', (label,)),
                            ("SELECT * FROM prices WHERE id LIKE ? ESCAPE '!'", (label,)),
                            ("SELECT * FROM prices WHERE id NOT LIKE ? {escape '!'}", (label,)),
                            ('SELECT * FROM prices WHERE id LIKE ? ESCAPE ? AND qty=?', (label, fallback, integer)),
                            ('SELECT * FROM prices WHERE id GLOB ?', (label,)),
                            ('SELECT * FROM price_view v WHERE v.id NOT GLOB ? COLLATE BINARY', (vl,)),
                            ('SELECT * FROM [other db].[p q] WHERE [item name] COLLATE [NOCASE] LIKE ?', (label,)),
                            (joined + "WHERE p.[item name] COLLATE NOCASE NOT LIKE ? ESCAPE '!' AND q.qty=?", (label, integer)),
                            (joined + 'WHERE [item name] GLOB ? AND cost=?', (label, price)),
                            ('SELECT * FROM prices WHERE id COLLATE NOCASE IN (?,? COLLATE BINARY,?)', (label,) * 3),
                            ('SELECT * FROM prices WHERE id COLLATE NOCASE NOT BETWEEN ? COLLATE NOCASE AND ?', (label,) * 2),
                            ('UPDATE prices SET cost=? WHERE id COLLATE RTRIM = ?', (price, label)),
                            ('DELETE FROM prices WHERE id NOT GLOB ?', (label,)),
                            ("SELECT * FROM prices WHERE id LIKE ? || '%' ESCAPE '!'", (fallback,)),
                            ('SELECT * FROM prices WHERE ? GLOB id OR upper(id) COLLATE NOCASE=?', (fallback, fallback)),
                            ('SELECT * FROM prices WHERE id COLLATE NOCASE IN (?,upper(?)) AND qty=?', (label, fallback, integer))]
                        for idx, (query, types) in enumerate(search_cases):
                            log('Search case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS search metadata', route, 'Legacy' if legacy else 'Auto', len(search_cases))
                        sql(db, "INSERT INTO prices VALUES('a_b',7,53),('axb',8,54)")
                        query = "SELECT qty FROM prices WHERE id COLLATE NOCASE LIKE ? {escape '!'}"
                        ok(prepare, stmt, wide(query), -3)
                        check(1, fallback if legacy else label)
                        pattern, size = C.create_string_buffer(b'a!_b'), L(4)
                        ok(bind, stmt, 1, 1, 1, 12, 20, 0, pattern, 5, C.byref(size))
                        check(1, (12, 20, 0, 2))
                        for pattern.value, size.value, want in [(b'a!_b', 4, 53), (b'axb', 3, 54)]:
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(actual.value == want and fetch(stmt) == 100, 'Wrong escaped LIKE result')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        check(1, fallback if legacy else label)
                        log('PASS search execution', route, 53, 54)
                        page_cases = [
                            ('SELECT * FROM prices LIMIT ?', (page,)),
                            ('SELECT * FROM prices LIMIT ? OFFSET ?', (page, page)),
                            ('SELECT * FROM prices LIMIT ?, ?', (page, page)),
                            ('SELECT * FROM prices LIMIT 2 OFFSET ((?))', (page,)),
                            ('SELECT * FROM prices LIMIT (?) /* gap */ , 3', (page,)),
                            ('SELECT ? LIMIT ? OFFSET ?', (fallback, page, page)),
                            ('SELECT * FROM prices WHERE cost=? ORDER BY qty LIMIT ? OFFSET ?', (price, page, page)),
                            (joined + 'WHERE qty=? ORDER BY p.id LIMIT ?,?', (integer, page, page)),
                            ('SELECT * FROM price_view WHERE id=? LIMIT -1 OFFSET ?', (vl, page)),
                            ('SELECT * FROM prices LIMIT ?+1 OFFSET ?', (fallback, page)),
                            ('SELECT * FROM prices LIMIT ? OFFSET (?+1)', (page, fallback)),
                            ('SELECT * FROM prices LIMIT max(?,?) OFFSET ?', (fallback, fallback, page)),
                            ('SELECT * FROM prices LIMIT CAST(? AS INTEGER) OFFSET ?', ((4, 10, 0, 2), page)),
                            ('SELECT qty AS "limit", ? AS "offset" FROM prices ORDER BY qty, ?', (fallback, fallback)),
                            ("SELECT 'LIMIT ?' FROM prices WHERE id=? /* OFFSET ? */ LIMIT ?", (label, page))]
                        for idx, (query, types) in enumerate(page_cases):
                            log('Page case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS page metadata', route, 'Legacy' if legacy else 'Auto', len(page_cases))
                        for clause, comma in [('LIMIT ? OFFSET ?', False), ('LIMIT ?, ?', True)]:
                            ok(prepare, stmt, wide('SELECT qty FROM prices ORDER BY qty ' + clause), -3)
                            limit, offset, size = C.c_int64(), C.c_int64(), L(8)
                            for number, value in enumerate((offset, limit) if comma else (limit, offset), 1):
                                check(number, fallback if legacy else page)
                                ok(bind, stmt, number, 1, -25, -5, 19, 0, C.byref(value), 8, C.byref(size))
                                check(number, (-5, 19, 0, 2))
                            for count, skip, want in [(1, 1, [53]), (1, 1 << 32, []), (0, 0, []),
                                                      (-1, 1, [53, 54]), (1, -1, [19])]:
                                limit.value, offset.value = count, skip
                                ok(fn('SQLExecute', P), stmt)
                                for qty in want:
                                    ok(fetch, stmt)
                                    ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                    require(actual.value == qty, f'Page expected {qty}, got {actual.value}')
                                require(fetch(stmt) == 100, 'Unexpected extra page row')
                                ok(free_st, stmt, 0)
                            ok(free_st, stmt, 3)
                            for number in (1, 2):
                                check(number, fallback if legacy else page)
                        log('PASS page execution', route, 2, 5)
                        sql(db, 'CREATE TEMP TABLE copies(id INTEGER NOT NULL, code VARCHAR(40), '
                                'total DECIMAL(10,2), twice INTEGER GENERATED ALWAYS AS (id*2))')
                        sql(db, 'CREATE TEMP TABLE pair(a INTEGER, b INTEGER)')
                        copy_cases = [
                            ('INSERT INTO copies SELECT pair.*,? FROM pair WHERE a=?', (fallback, (4, 10, 0, 1))),
                            ('INSERT INTO copies SELECT ?,pair.* FROM pair', (integer,)),
                            ('INSERT INTO copies SELECT ?,id,? FROM prices WHERE qty=? ON CONFLICT DO NOTHING',
                             (integer, price, integer)),
                            ('INSERT INTO copies SELECT ALL ?,id,? FROM prices ORDER BY qty LIMIT ?,?',
                             (integer, price, page, page)),
                            ('INSERT INTO copies SELECT ?,?,?', (integer, label, price)),
                            ('INSERT INTO copies(total,id,code) SELECT ?,?,?', (price, integer, label)),
                            ('INSERT OR IGNORE INTO temp.copies SELECT DISTINCT ? AS n, id, ? FROM prices WHERE id=?',
                             (integer, price, label)),
                            ('REPLACE INTO copies SELECT ?,id,cost FROM prices WHERE qty=? LIMIT ?', (integer, integer, page)),
                            ('INSERT INTO copies SELECT qty,?,cost FROM price_view WHERE cost=?', (label, vp)),
                            ('INSERT INTO copies SELECT ?,q.id,? FROM parts p JOIN prices q ON p.id=? WHERE q.id=?',
                             (integer, price, integer, label)),
                            ('INSERT INTO copies SELECT ?,id,? FROM prices WHERE (qty,cost)=(?,?)',
                             (integer, price, integer, price)),
                            ('INSERT INTO copies SELECT ?,coalesce(?,id),? FROM prices WHERE qty=?',
                             (integer, label, price, integer)),
                            ('INSERT INTO copies SELECT ?+1,?,CAST(? AS INTEGER)', (fallback, label, (4, 10, 0, 2))),
                            ('INSERT INTO copies SELECT ?,?,? RETURNING id,?', (integer, label, price, fallback)),
                            ('INSERT INTO edit_prices(code,units,amount) SELECT ?,?,?', (vl, vi, vp)),
                            ('INSERT INTO copies SELECT ?,?,? UNION ALL SELECT ?,?,?', (integer, label, price) * 2),
                            ('INSERT INTO copies SELECT ?,id,(SELECT ?) FROM prices', (integer, fallback)),
                            ('INSERT INTO copies SELECT * FROM prices WHERE qty=?', (integer,))]
                        for idx, (query, types) in enumerate(copy_cases):
                            log('Insert select case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS insert select metadata', route, 'Legacy' if legacy else 'Auto', len(copy_cases))
                        query = 'INSERT INTO copies(total,code,id) SELECT ?,id,? FROM prices WHERE qty=?'
                        ok(prepare, stmt, wide(query), -3)
                        values = [I() for _ in range(3)]
                        expected = (price, integer, integer)
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args in [(23, 101, 53), (37, 102, 54)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        sql(db, 'SELECT count(*) FROM copies', 2)
                        sql(db, "SELECT count(*) FROM copies WHERE id=101 AND code='a_b' AND total=23 AND twice=202", 1)
                        sql(db, "SELECT count(*) FROM copies WHERE id=102 AND code='axb' AND total=37 AND twice=204", 1)
                        log('PASS insert select execution', route, 101, 102)
                        sql(db, 'CREATE TEMP TABLE merge_rows(id INTEGER NOT NULL UNIQUE, '
                                'code VARCHAR(40) UNIQUE, total DECIMAL(10,2))')
                        merge = 'INSERT INTO merge_rows SELECT ?,id,? FROM prices WHERE qty=? '
                        upsert = 'ON CONFLICT(id) DO UPDATE SET total=? WHERE excluded.total>?'
                        merge_cases = [
                            (merge + upsert, (integer, price, integer, price, price)),
                            (merge + 'ON CONFLICT DO NOTHING', (integer, price, integer)),
                            (merge + 'LIMIT ? OFFSET ? ' + upsert, (integer, price, integer, page, page, price, price)),
                            ('INSERT INTO merge_rows SELECT ?,?,? ' + upsert, (integer, label, price, price, price)),
                            ('INSERT INTO merge_rows AS dst(code,total,id) SELECT ?,cost,? FROM prices WHERE id=? '
                             'ON CONFLICT(code) DO UPDATE SET total=? WHERE dst.id=? AND excluded.code=?',
                             (label, integer, label, price, integer, label)),
                            ('INSERT INTO merge_rows SELECT ?,q.id,? FROM parts p JOIN prices q ON p.id=? '
                             'WHERE qty=? ON CONFLICT(id) DO UPDATE SET code=?,total=? WHERE id=?',
                             (integer, price, integer, integer, label, price, integer)),
                            ('INSERT INTO merge_rows SELECT ?,id,cost FROM price_view WHERE qty=? '
                             'ON CONFLICT(id) DO UPDATE SET (total,code)=(?,?) WHERE excluded.id=?',
                             (integer, vi, price, label, integer)),
                            (merge + 'ON CONFLICT(code) DO NOTHING ON CONFLICT(id) DO UPDATE SET code=?',
                             (integer, price, integer, label)),
                            (merge + 'ON CONFLICT(id) DO UPDATE SET total=total+? WHERE code LIKE ? RETURNING id,?',
                             (integer, price, integer, fallback, label, fallback)),
                            (merge + 'ON CONFLICT(id) DO UPDATE SET code=? WHERE excluded.id IN (?,?)',
                             (integer, price, integer, label, integer, integer)),
                            ('INSERT INTO merge_rows SELECT ?,id,(SELECT ?) FROM prices WHERE qty=? ' + upsert,
                             (integer, fallback, integer, price, price))]
                        for idx, (query, types) in enumerate(merge_cases):
                            log('Select upsert case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS select upsert metadata', route, 'Legacy' if legacy else 'Auto', len(merge_cases))
                        ok(prepare, stmt, wide(merge + upsert), -3)
                        expected = merge_cases[0][1]
                        values = [I() for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args, rc, total in [((201, 11, 53, 99, 0), 0, 11),
                                                ((201, 22, 54, 35, 20), 0, 35),
                                                ((201, 12, 54, 88, 20), 100, 35)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            result = fn('SQLExecute', P)(stmt)
                            require(result == rc, f'Select upsert rc={result}, expected {rc}')
                            ok(free_st, stmt, 0)
                            sql(db, 'SELECT count(*) FROM merge_rows', 1)
                            sql(db, "SELECT total FROM merge_rows WHERE id=201 AND code='a_b'", total)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS select upsert execution', route, 11, 35, 35)
                        compound_cases = [
                            ('REPLACE INTO copies SELECT ?,id,? FROM prices WHERE qty=? UNION ALL '
                             'SELECT ?,code,? FROM merge_rows WHERE id=?', (integer, price, integer) * 2),
                            ('INSERT INTO merge_rows SELECT ?,id,? FROM prices WHERE qty=? UNION ALL '
                             'SELECT ?,id,? FROM price_view WHERE qty=? ON CONFLICT(id) DO UPDATE SET code=?',
                             (integer, price, integer, integer, price, vi, label)),
                            ('SELECT id FROM copies WHERE id=? UNION SELECT id FROM prices WHERE qty IN (SELECT ?)',
                             (integer, fallback)),
                            (' UNION ALL '.join(['SELECT qty FROM prices WHERE id=?',
                                                'SELECT id FROM copies WHERE id=?'] * 20), (label, integer) * 20),
                            ('SELECT id FROM prices x WHERE x.id=? UNION ALL SELECT id FROM copies x WHERE x.id=?',
                             (label, integer)),
                            ('SELECT id FROM copies WHERE total=? UNION SELECT id FROM prices WHERE qty=?',
                             (price, integer)),
                            ('SELECT qty FROM prices WHERE cost=? INTERSECT SELECT id FROM copies WHERE code=?',
                             (price, label)),
                            ('SELECT id FROM copies WHERE id=? EXCEPT SELECT qty FROM price_view WHERE cost=?',
                             (integer, vp)),
                            ('SELECT 1 UNION ALL SELECT qty FROM prices WHERE id=? UNION ALL SELECT 2 LIMIT ? OFFSET ?',
                             (label, page, page)),
                            ('SELECT ? UNION SELECT CAST(? AS INTEGER) UNION SELECT ?',
                             (fallback, (4, 10, 0, 2), fallback)),
                            ("SELECT 'UNION ?' AS [except] UNION /* ? */ ALL SELECT id FROM prices WHERE cost=?", (price,)),
                            (joined + 'WHERE qty=? UNION ALL SELECT id FROM copies WHERE code=?', (integer, label)),
                            ('INSERT INTO copies(code,total,id) SELECT ?,?,? UNION SELECT ?,?,?',
                             (label, price, integer) * 2),
                            ('INSERT INTO copies SELECT ?,id,cost FROM prices WHERE qty=? UNION ALL '
                             'SELECT ?,id,? FROM price_view WHERE id=?', (integer, integer, integer, price, vl)),
                            ('INSERT INTO copies SELECT ?,?,? UNION ALL SELECT ?,?,? RETURNING id,?',
                             (integer, label, price) * 2 + (fallback,)),
                            ('SELECT id FROM prices WHERE qty IN (SELECT ? UNION SELECT ?) UNION SELECT id FROM copies WHERE id=?',
                             (fallback, fallback, integer))]
                        for idx, (query, types) in enumerate(compound_cases):
                            log('Compound case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS compound metadata', route, 'Legacy' if legacy else 'Auto', len(compound_cases))
                        query = ('INSERT INTO copies SELECT ?,id,? FROM prices WHERE qty=? '
                                 'UNION ALL SELECT ?,id,? FROM prices WHERE qty=?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, price, integer) * 2
                        values = [I() for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args in [(301, 51, 53, 302, 62, 54), (303, 73, 54, 304, 84, 53)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        sql(db, 'SELECT count(*) FROM copies WHERE id>=301', 4)
                        sql(db, "SELECT count(*) FROM copies WHERE (id,code,total) IN "
                                "(VALUES (301,'a_b',51),(302,'axb',62),(303,'axb',73),(304,'a_b',84))", 4)
                        log('PASS compound execution', route, 301, 304)
                        nested_cases = [
                            ('SELECT CASE id WHEN ? THEN CASE total WHEN ? THEN 1 END WHEN ? THEN 2 END, '
                             'id AS [end] FROM copies ORDER BY [end]', (integer, price, integer)),
                            ('SELECT CASE id WHEN ? THEN CASE total WHEN ? THEN 1 END WHEN ? THEN 2 END, '
                             'id AS [end] FROM copies ORDER BY end', (integer, price, integer)),
                            ('WITH prices AS (SELECT id FROM copies WHERE total=?) SELECT id FROM prices WHERE id=?',
                             (price, vi)),
                            ('SELECT * FROM copies WHERE id=? AND EXISTS (WITH prices AS (SELECT 1 AS id) '
                             'SELECT id FROM prices WHERE id=?)', (integer, fallback)),
                            ('SELECT ' + '(SELECT ' * 20 + 'qty FROM prices WHERE id=?' + ')' * 20, (label,)),
                            ('SELECT (SELECT qty FROM prices WHERE id=?) UNION ALL '
                             'SELECT (SELECT id FROM copies WHERE total=?) LIMIT ?', (label, price, page)),
                            ('SELECT id FROM prices WHERE qty IN (SELECT id FROM copies WHERE total=?) AND id=?',
                             (price, label)),
                            ('SELECT id FROM copies x WHERE x.id=? AND EXISTS '
                             '(SELECT 1 FROM prices x WHERE x.id=? AND x.cost=?)', (integer, label, price)),
                            ('SELECT (SELECT cost FROM prices WHERE qty=?) FROM copies WHERE code=? LIMIT ?',
                             (integer, label, page)),
                            ('SELECT * FROM copies c WHERE NOT EXISTS '
                             '(SELECT 1 FROM prices p WHERE p.id=c.code AND p.cost>? AND c.id=?) AND c.total=?',
                             (price, integer, price)),
                            ('SELECT * FROM copies WHERE id=? AND code IN (SELECT id FROM prices WHERE cost=? '
                             'AND qty IN (SELECT id FROM merge_rows WHERE code=?)) AND total=?',
                             (integer, price, label, price)),
                            ('SELECT * FROM copies WHERE id IN (SELECT qty FROM prices WHERE id=? '
                             'UNION ALL SELECT id FROM merge_rows WHERE total=?) AND code=?', (label, price, label)),
                            ('SELECT * FROM copies WHERE id IN (SELECT qty FROM prices WHERE id=?) '
                             'OR code IN (SELECT id FROM prices WHERE qty=?)', (label, integer)),
                            ('SELECT * FROM prices WHERE qty=(SELECT qty FROM price_view WHERE cost=? LIMIT ?) '
                             'AND cost=?', (vp, page, price)),
                            ('SELECT * FROM (SELECT id FROM prices WHERE qty=?) x WHERE x.id=?', (integer, vl)),
                            ('UPDATE copies SET total=(SELECT cost FROM prices WHERE id=?) WHERE id=?', (label, integer)),
                            ('DELETE FROM copies WHERE code IN (SELECT id FROM prices WHERE qty=?) AND total<?',
                             (integer, price)),
                            ('INSERT INTO copies VALUES(?,(SELECT id FROM prices WHERE cost=?),?)',
                             (integer, price, price)),
                            ('INSERT INTO copies SELECT ?,(SELECT id FROM prices WHERE qty=?),? FROM prices WHERE id=?',
                             (integer, integer, price, label)),
                            ('SELECT * FROM prices WHERE qty IN (SELECT ?)', (fallback,)),
                            ("SELECT '(SELECT ?)' FROM prices WHERE cost=? AND EXISTS (SELECT 1)", (price,)),
                            ('SELECT * FROM copies WHERE code IN (SELECT q.id FROM prices q JOIN parts p '
                             'ON q.qty=p.id WHERE p.price=? AND qty=?) AND id=?', (price, integer, integer))]
                        for idx, (query, types) in enumerate(nested_cases):
                            log('Nested case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS nested metadata', route, 'Legacy' if legacy else 'Auto', len(nested_cases))
                        query = ('SELECT c.id FROM copies c WHERE c.id>? AND EXISTS '
                                 '(SELECT 1 FROM prices p WHERE p.id=c.code AND p.qty=?) AND c.total<?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, integer, price)
                        values = [I(v) for v in (300, 53, 70)]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for qty, want in [(53, 301), (54, 302)]:
                            values[1].value = qty
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(actual.value == want and fetch(stmt) == 100, 'Nested row mismatch')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS nested execution', route, 301, 302)
                        sql(db, 'CREATE TEMP VIEW local_ids AS SELECT qty+1 AS id FROM prices')
                        correlated_cases = [
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM local_ids c WHERE c.id=?)',
                             (fallback,)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM local_ids c WHERE EXISTS '
                             '(SELECT 1 WHERE c.id=?))', (fallback,)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM prices WHERE total=?)',
                             (price,)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM prices WHERE c.id BETWEEN ? AND ? '
                             'AND c.code LIKE ?)', (integer, integer, label)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM prices p WHERE c.id=? AND p.id=?)',
                             (integer, label)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 WHERE ?=c.total)', (price,)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE copies.code LIKE ?)', (label,)),
                            ('SELECT (SELECT 1 WHERE c.id=?) FROM copies c WHERE c.total>?', (integer, price)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM prices c WHERE c.id=?)', (label,)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM prices p WHERE EXISTS '
                             '(SELECT 1 FROM pair z WHERE c.id=? AND p.id=? AND z.a=?))',
                             (integer, label, (4, 10, 0, 1))),
                            ('SELECT * FROM copies x WHERE EXISTS (SELECT 1 FROM prices x WHERE EXISTS '
                             '(SELECT 1 FROM pair z WHERE x.id=?))', (label,)),
                            (joined + 'WHERE EXISTS (SELECT 1 FROM copies c WHERE p.id=? AND q.id=? AND c.total=?)',
                             (integer, label, price)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM parts p JOIN prices q ON q.qty=? '
                             'WHERE c.id=? AND p.price=?)', (integer, integer, price)),
                            ('SELECT * FROM price_view v WHERE EXISTS (SELECT 1 FROM copies WHERE v.qty=? AND v.cost=?)',
                             (vi, vp)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 WHERE c.id=? UNION ALL SELECT 2 WHERE c.code=?)',
                             (integer, label)),
                            ('SELECT id FROM copies x WHERE EXISTS (SELECT 1 WHERE x.id=?) UNION ALL '
                             'SELECT id FROM prices x WHERE EXISTS (SELECT 1 WHERE x.id=?)', (integer, label)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 WHERE (c.id,c.code)=(?,?))', (integer, label)),
                            ('UPDATE copies AS c SET total=? WHERE EXISTS (SELECT 1 FROM prices WHERE c.code=?)',
                             (price, label)),
                            ('DELETE FROM copies AS c WHERE EXISTS (SELECT 1 FROM prices p WHERE c.id IN (?,?))',
                             (integer, integer)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 FROM prices WHERE c.id+1=?)', (fallback,))]
                        for idx, (query, types) in enumerate(correlated_cases):
                            log('Correlated case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS correlated metadata', route, 'Legacy' if legacy else 'Auto', len(correlated_cases))
                        query = ('SELECT c.id FROM copies c WHERE EXISTS '
                                 '(SELECT 1 FROM prices p WHERE p.id=c.code AND c.id=? AND p.qty=?)')
                        ok(prepare, stmt, wide(query), -3)
                        values = [I(), I()]
                        for number, value in enumerate(values, 1):
                            check(number, fallback if legacy else integer)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length))
                        for key, qty in [(301, 53), (302, 54), (301, 54)]:
                            values[0].value, values[1].value = key, qty
                            ok(fn('SQLExecute', P), stmt)
                            if (key, qty) != (301, 54):
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == key, 'Wrong correlated key')
                            require(fetch(stmt) == 100, 'Unexpected correlated row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in (1, 2):
                            check(number, fallback if legacy else integer)
                        log('PASS correlated execution', route, 301, 302, 'empty')
                        outer_cases = [
                            ("SELECT * FROM copies WHERE EXISTS (SELECT qty AS 'total' FROM prices WHERE total=?)",
                             (fallback,)),
                            ("SELECT * FROM copies WHERE EXISTS (SELECT qty 'total' FROM prices WHERE total=?)",
                             (fallback,)),
                            ("SELECT * FROM copies WHERE EXISTS (SELECT 'literal' FROM prices WHERE total=?)",
                             (price,)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE cost=? '
                             'AND EXISTS (SELECT 1 FROM pair WHERE total=?))', (price, price)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE total=? AND qty=?)',
                             (price, integer)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 WHERE ?=code)', (label,)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE id=?)', (label,)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM local_ids WHERE id=?)', (fallback,)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT qty AS total FROM prices WHERE total=?)', (integer,)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT qty total FROM prices WHERE total=?)', (integer,)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE EXISTS '
                             '(SELECT 1 FROM pair WHERE id=? AND total=? AND b=?))', (label, price, (4, 10, 0, 1))),
                            (joined + 'WHERE EXISTS (SELECT 1 FROM pair WHERE qty=? AND price=?)', (integer, price)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices q JOIN parts p ON p.id=q.qty '
                             'WHERE total=? AND price=?)', (price, price)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM parts JOIN prices USING(id) WHERE id=?)',
                             (fallback,)),
                            ('SELECT * FROM price_view WHERE EXISTS (SELECT 1 FROM pair WHERE qty=? AND cost=?)', (vi, vp)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE total BETWEEN ? AND ? '
                             'AND code IN (?,?))', (price, price, label, label)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE (code,total)=(?,?))', (label, price)),
                            ('SELECT * FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE total+1=?)', (fallback,)),
                            ('SELECT id FROM copies WHERE EXISTS (SELECT 1 WHERE id=?) UNION ALL '
                             'SELECT id FROM prices WHERE EXISTS (SELECT 1 WHERE id=?)', (integer, label)),
                            ('UPDATE copies SET total=? WHERE EXISTS (SELECT 1 FROM prices WHERE code=?)', (price, label)),
                            ('DELETE FROM copies WHERE EXISTS (SELECT 1 FROM pair WHERE id=?)', (integer,)),
                            ('SELECT * FROM (SELECT total FROM copies) x WHERE EXISTS (SELECT 1 WHERE total=?)', (vp,))]
                        for idx, (query, types) in enumerate(outer_cases):
                            log('Outer column case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS outer column metadata', route, 'Legacy' if legacy else 'Auto', len(outer_cases))
                        query = ('SELECT c.id FROM copies c WHERE EXISTS '
                                 '(SELECT 1 FROM prices p WHERE p.id=code AND total=? AND qty=?)')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, integer)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for amount, qty, want in [(51, 53, 301), (62, 54, 302), (51, 54, None)]:
                            values[0].value, values[1].value = amount, qty
                            ok(fn('SQLExecute', P), stmt)
                            if want is not None:
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == want, 'Wrong unqualified outer key')
                            require(fetch(stmt) == 100, 'Unexpected unqualified outer row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS outer column execution', route, 301, 302, 'empty')
                        cte_cases = [
                            ('WITH later AS (SELECT id FROM src WHERE qty=?), src AS '
                             '(SELECT id,qty FROM prices WHERE cost=?) SELECT id FROM later WHERE id=?', (vi, price, vl)),
                            ('WITH "a""b" AS (SELECT qty AS "q.id" FROM prices) -- ?\n'
                             'SELECT * FROM "a""b" WHERE "q.id"=?', (vi,)),
                            ('WITH x AS (SELECT id,cost FROM prices) SELECT * FROM x JOIN copies USING(id) '
                             'WHERE id=? AND cost=? AND total=?', (fallback, vp, price)),
                            ('WITH x AS (SELECT qty AS id FROM prices WHERE id=?) SELECT * FROM x WHERE id IN '
                             '(SELECT id FROM copies WHERE total=?) AND id=?', (label, price, vi)),
                            ('WITH x AS (SELECT id FROM prices WHERE qty=?) SELECT * FROM x WHERE id IN (' +
                             ','.join(['?'] * 100) + ')', (integer,) + (vl,) * 100),
                            ('WITH x(v) AS (VALUES (?)) SELECT * FROM x WHERE v=?', (fallback, fallback)),
                            ('WITH prices AS (SELECT id FROM copies WHERE total=?) SELECT * FROM prices WHERE id=?',
                             (price, vi)),
                            ('WITH x AS (SELECT id,qty,cost FROM prices WHERE id LIKE ?) SELECT qty FROM x WHERE cost=?',
                             (label, vp)),
                            ('WITH x(k,v) AS (SELECT qty,cost FROM prices WHERE qty=?) SELECT * FROM x WHERE k=? AND v=?',
                             (integer, vi, vp)),
                            ('WITH [q q] AS (SELECT [item name] AS [label.x] FROM [other db].[p q] WHERE id=?) '
                             'SELECT * FROM [q q] q WHERE q.[label.x]=?', (integer, vl)),
                            ('WITH x AS (SELECT id,qty FROM prices WHERE cost=?), y AS (SELECT id FROM x WHERE qty=?) '
                             'SELECT id FROM y WHERE id=?', (price, vi, vl)),
                            ('WITH prices AS (SELECT id FROM copies WHERE id=?) SELECT p.id FROM prices p '
                             'JOIN temp.prices r ON r.qty=p.id WHERE r.id=? AND p.id=?', (integer, label, vi)),
                            ('WITH x AS (SELECT qty,cost FROM prices WHERE id=?) SELECT * FROM x JOIN copies '
                             'ON qty=id WHERE cost=? AND code=?', (label, vp, label)),
                            ('WITH x AS (SELECT qty+1 AS id, cost FROM prices) SELECT * FROM x WHERE id=? AND cost=?',
                             (fallback, vp)),
                            ('WITH x AS MATERIALIZED (SELECT id FROM copies WHERE total>?) SELECT * FROM x WHERE id IN (?,?)',
                             (price, vi, vi)),
                            ('WITH x AS NOT MATERIALIZED (SELECT qty FROM prices WHERE id=?) SELECT * FROM x LIMIT ? OFFSET ?',
                             (label, page, page)),
                            ('WITH x AS (SELECT id FROM copies WHERE total=?) SELECT * FROM x WHERE id=? '
                             'UNION ALL SELECT qty FROM prices WHERE id=?', (price, vi, label)),
                            ('WITH x AS (SELECT id FROM copies WHERE total=?) SELECT * FROM prices WHERE EXISTS '
                             '(SELECT 1 FROM x WHERE x.id=? AND prices.qty=?)', (price, vi, integer)),
                            ('WITH x AS (SELECT id,qty FROM prices WHERE cost=?) INSERT INTO copies '
                             'SELECT ?,id,? FROM x WHERE qty=?', (price, integer, price, vi)),
                            ('WITH x AS (SELECT id FROM prices WHERE qty=?) UPDATE copies SET total=? WHERE code IN '
                             '(SELECT id FROM x WHERE id=?)', (integer, price, vl)),
                            ('WITH x AS (SELECT id FROM copies WHERE code=?) DELETE FROM prices WHERE qty IN '
                             '(SELECT id FROM x WHERE id=?)', (label, vi)),
                            ('WITH RECURSIVE x(n) AS (SELECT ? UNION ALL SELECT n+1 FROM x WHERE n<?) SELECT n FROM x',
                             (fallback, fallback))]
                        for idx, (query, types) in enumerate(cte_cases):
                            if idx in (0, 8):
                                sql(db, 'PRAGMA short_column_names=' + ('OFF' if idx else 'ON'))
                                sql(db, 'PRAGMA full_column_names=' + ('ON' if idx else 'OFF'))
                            log('CTE case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS CTE metadata', route, 'Legacy' if legacy else 'Auto', len(cte_cases))
                        query = ('WITH prices AS (SELECT id,total FROM copies WHERE id>?) '
                                 'SELECT id FROM prices WHERE total=?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, vp)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for low, total, want in [(300, 51, 301), (301, 62, 302), (302, 62, None)]:
                            values[0].value, values[1].value = low, total
                            ok(fn('SQLExecute', P), stmt)
                            if want is not None:
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == want, 'Wrong CTE row')
                            require(fetch(stmt) == 100, 'Unexpected CTE row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS CTE execution', route, 301, 302, 'empty')
                        query = ('WITH chosen AS (SELECT id FROM copies WHERE total=?) '
                                 'UPDATE copies SET total=? WHERE id IN (SELECT id FROM chosen WHERE id=?)')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, price, vi)
                        values = [I(v) for v in (51, 91, 301)]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                        sql(db, 'SELECT total FROM copies WHERE id=301', 51)
                        ok(fn('SQLExecute', P), stmt)
                        ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        sql(db, 'SELECT total FROM copies WHERE id=301', 91)
                        sql(db, 'SELECT total FROM copies WHERE id=302', 62)
                        sql(db, 'SELECT count(*) FROM copies WHERE total=91', 1)
                        log('PASS CTE update', route, 91, 62)
                        walk = ('WITH RECURSIVE walk(n) AS (SELECT qty FROM prices WHERE id=? '
                                'UNION ALL SELECT n+1 FROM walk WHERE n<?) ')
                        seed = ('WITH RECURSIVE seq(n) AS (VALUES(CAST(? AS INTEGER)) '
                                'UNION ALL SELECT n+1 FROM seq WHERE n<CAST(? AS INTEGER)) ')
                        recursive_cases = [
                            ('WITH x AS (SELECT id FROM prices WHERE (qty,cost) IN (VALUES (?,?),(?,?))) '
                             'SELECT * FROM x WHERE id=?', (integer, price, integer, price, vl)),
                            ('WITH x(v) AS (VALUES (?)) SELECT * FROM prices WHERE (qty,cost) IN (VALUES (?,?))',
                             (fallback, integer, price)),
                            ('VALUES (CAST(? AS INTEGER),?),(?,CAST(? AS DECIMAL(10,2)))',
                             (vi, fallback, fallback, vp)),
                            ('WITH a(v) AS (VALUES (?)), b(w) AS (VALUES (CAST(? AS INTEGER))) '
                             'SELECT qty FROM prices WHERE id=? AND qty IN (SELECT w FROM b)', (fallback, vi, label)),
                            ('WITH x(v) AS (VALUES (CAST(? AS INTEGER)),(?)) SELECT v FROM x LIMIT ?',
                             (vi, fallback, page)),
                            ('WITH x(v) AS (VALUES (?), (?)) SELECT qty FROM prices WHERE qty=? LIMIT ?',
                             (fallback, fallback, integer, page)),
                            ('WITH x(v) AS (VALUES (CAST(? AS DECIMAL(10,2)))) SELECT * FROM x WHERE v=?',
                             (vp, fallback)),
                            ('WITH prices(id) AS (VALUES (?)) SELECT * FROM prices WHERE id=? LIMIT ?',
                             (fallback, fallback, page)),
                            ('WITH x(v) AS (VALUES (?)), y AS (SELECT id FROM prices WHERE cost=?) '
                             'SELECT id FROM y WHERE id=?', (fallback, price, vl)),
                            ('WITH x(v) AS (VALUES (?)) UPDATE copies SET total=? WHERE id=?',
                             (fallback, price, integer)),
                            ('WITH x(v) AS (VALUES (?)) INSERT INTO copies SELECT ?,?,? FROM x',
                             (fallback, integer, label, price)),
                            ('WITH RECURSIVE x AS (SELECT id FROM copies WHERE total=?) SELECT * FROM x WHERE id=?',
                             (price, vi)),
                            (walk + 'SELECT n FROM walk WHERE n>=? LIMIT ?', (label, fallback, fallback, page)),
                            (walk + 'SELECT n FROM walk UNION ALL SELECT id FROM copies WHERE code=?', (label, fallback, label)),
                            (seed + 'SELECT n FROM seq ORDER BY n LIMIT ? OFFSET ?', (vi, vi, page, page)),
                            ('WITH RECURSIVE prices(id) AS (VALUES (?) UNION ALL SELECT id+1 FROM prices WHERE id<?) '
                             'SELECT id FROM prices WHERE id=? LIMIT ?', (fallback, fallback, fallback, page)),
                            ('WITH RECURSIVE x(n) AS (VALUES (1) UNION SELECT n+1 FROM x WHERE n<4 LIMIT ?) '
                             'SELECT id FROM copies WHERE total=?', (page, price)),
                            ('WITH RECURSIVE x(n) AS (VALUES (1) UNION ALL SELECT n+1 FROM x WHERE n<3), '
                             'y AS (SELECT id FROM prices WHERE cost=?) SELECT * FROM y WHERE id=?', (price, vl)),
                            ('WITH x(v) AS (VALUES ((SELECT qty FROM prices WHERE id=?))) '
                             'SELECT * FROM copies WHERE total=?', (label, price)),
                            ('WITH x AS (SELECT qty FROM prices WHERE cost=? UNION ALL VALUES (CAST(? AS INTEGER))) '
                             'SELECT * FROM x LIMIT ?', (price, vi, page))]
                        for idx, (query, types) in enumerate(recursive_cases):
                            log('Recursive case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS recursive metadata', route, 'Legacy' if legacy else 'Auto', len(recursive_cases))
                        ok(prepare, stmt, wide(seed + 'SELECT n FROM seq ORDER BY n LIMIT ? OFFSET ?'), -3)
                        expected = (vi, vi, page, page)
                        values = [I() for _ in expected]
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args, want in [((3, 7, 3, 1), [4, 5, 6]), ((8, 9, 4, 0), [8, 9]), ((1, 2, 1, 2), [])]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            for number in want:
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == number, f'Recursive value {actual.value} expected {number}')
                            require(fetch(stmt) == 100, 'Unexpected extra recursive row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS recursive execution', route, '4-6 8-9 empty')
                        nested_cases = [
                            ('SELECT CASE id WHEN ? THEN CASE total WHEN ? THEN 1 END WHEN ? THEN 2 END, '
                             'id AS [end] FROM copies ORDER BY [end]', (integer, price, integer)),
                            ('SELECT CASE id WHEN ? THEN CASE total WHEN ? THEN 1 END WHEN ? THEN 2 END, '
                             'id AS [end] FROM copies ORDER BY end', (integer, price, integer)),
                            ('SELECT * FROM copies WHERE id=? AND EXISTS (WITH prices AS (SELECT 1 AS id) '
                             'SELECT id FROM prices WHERE id=?)', (integer, fallback)),
                            ('SELECT * FROM prices WHERE id=? AND EXISTS (WITH prices AS (SELECT id FROM copies '
                             'WHERE total=?) SELECT * FROM prices WHERE id=?) AND cost=?', (label, price, vi, price)),
                            ('WITH x AS (SELECT id FROM prices WHERE qty=?) SELECT * FROM x WHERE id=? AND EXISTS '
                             '(WITH x AS (SELECT id FROM copies WHERE code=?) SELECT * FROM x WHERE id=?) AND id=?',
                             (integer, vl, label, vi, vl)),
                            ('WITH x AS (SELECT id FROM copies WHERE code=?) SELECT * FROM x WHERE EXISTS '
                             '(WITH y AS (SELECT id FROM x WHERE id=?) SELECT * FROM y WHERE id=?)', (label, vi, vi)),
                            ('WITH x AS (WITH y AS (SELECT id FROM copies WHERE total=?) SELECT id FROM y WHERE id=?) '
                             'SELECT * FROM x WHERE id=?', (price, vi, vi)),
                            ('SELECT (WITH x AS (SELECT id FROM prices) SELECT id FROM x WHERE id=?), '
                             '(WITH x AS (SELECT id FROM copies) SELECT id FROM x WHERE id=?)', (vl, vi)),
                            ('SELECT (WITH x AS (SELECT id FROM copies) SELECT id FROM x WHERE id=?), '
                             '(WITH x AS (SELECT id FROM prices) SELECT id FROM x WHERE id=?)', (vi, vl)),
                            ('SELECT * FROM copies WHERE id IN (WITH x(n) AS (VALUES (CAST(? AS INTEGER)),(?)) '
                             'SELECT n FROM x LIMIT ?) AND total=?', (vi, fallback, page, price)),
                            ('SELECT * FROM copies WHERE id IN (' + seed + 'SELECT n FROM seq LIMIT ?) AND code=?',
                             (vi, vi, page, label)),
                            ('UPDATE copies SET total=? WHERE id IN (WITH x AS (SELECT id FROM copies WHERE code=?) '
                             'SELECT id FROM x WHERE id=?)', (price, label, vi)),
                            ('SELECT (WITH x AS (SELECT id FROM copies WHERE total=?) SELECT id FROM x WHERE id=? '
                             'UNION ALL SELECT qty FROM prices WHERE cost=? LIMIT ?)', (price, vi, price, page)),
                            ('SELECT (WITH x AS (SELECT id FROM copies) SELECT (WITH y AS (SELECT id FROM x) '
                             'SELECT id FROM y WHERE id=?) FROM x WHERE id=?)', (vi, vi)),
                            ('SELECT (WITH x AS (SELECT id FROM prices WHERE (qty,cost) IN (VALUES (?,?))) '
                             'SELECT id FROM x WHERE id=?)', (integer, price, vl)),
                            ('WITH x AS (SELECT id FROM prices) SELECT (WITH y AS (SELECT id FROM x) '
                             'SELECT id FROM y WHERE id=?) FROM x WHERE id=?', (vl, vl))]
                        for idx, (query, types) in enumerate(nested_cases):
                            if idx in (0, 6):
                                sql(db, 'PRAGMA short_column_names=' + ('OFF' if idx else 'ON'))
                                sql(db, 'PRAGMA full_column_names=' + ('ON' if idx else 'OFF'))
                            log('Nested WITH case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS nested WITH metadata', route, 'Legacy' if legacy else 'Auto', len(nested_cases))
                        def check_repeated_source(kind, query, expected):
                            ok(prepare, stmt, wide(query), -3)
                            values = [I() for _ in expected]
                            length = L(4)
                            for number, item in enumerate(expected, 1):
                                check(number, fallback if legacy else item)
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            for args, want in [((300, 91, 301), 301), ((301, 62, 302), 302), ((302, 62, 302), None)]:
                                for value, arg in zip(values, args):
                                    value.value = arg
                                ok(fn('SQLExecute', P), stmt)
                                if want is not None:
                                    ok(fetch, stmt)
                                    ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                    require(actual.value == want, f'Wrong {kind} row')
                                require(fetch(stmt) == 100, f'Unexpected {kind} row')
                                ok(free_st, stmt, 0)
                            ok(free_st, stmt, 3)
                            for number, item in enumerate(expected, 1):
                                check(number, fallback if legacy else item)
                            log(f'PASS {kind} execution', route, 301, 302, 'empty')

                        query = ('WITH x AS (SELECT id FROM copies WHERE id>?) SELECT id FROM x WHERE id IN '
                                 '(WITH x AS (SELECT id FROM copies WHERE total=?) SELECT id FROM x WHERE id=?)')
                        check_repeated_source('nested WITH', query, (integer, price, vi))
                        derived_cases = [
                            ('SELECT * FROM (SELECT id FROM prices WHERE qty=?) x WHERE x.id=?', (integer, vl)),
                            ('SELECT * FROM (SELECT total AS cost FROM copies) WHERE cost BETWEEN ? AND ?', (vp, vp)),
                            ('SELECT * FROM (SELECT id AS [part no] FROM copies WHERE code=?) AS [q x] '
                             'WHERE [q x].[part no]=? LIMIT ?', (label, vi, page)),
                            ('SELECT * FROM (SELECT id, total FROM copies) d JOIN prices p ON p.qty=d.id '
                             'AND d.total=? WHERE p.id=? AND d.id=?', (vp, label, vi)),
                            ('SELECT * FROM prices p JOIN (SELECT id,total FROM copies WHERE code=?) d '
                             'ON d.id=p.qty WHERE total=? AND qty=?', (label, vp, integer)),
                            ('SELECT * FROM (SELECT id FROM copies) x, (SELECT id FROM prices) y '
                             'WHERE x.id=? AND y.id=?', (vi, vl)),
                            ('SELECT * FROM (SELECT id FROM copies) x JOIN (SELECT id FROM prices) y '
                             'USING(id) WHERE id=?', (fallback,)),
                            ('SELECT * FROM (SELECT id+1 AS id FROM copies WHERE code=?) prices WHERE id=?',
                             (label, fallback)),
                            ('SELECT * FROM (SELECT id FROM copies) d WHERE EXISTS (SELECT 1 WHERE d.id=?)', (vi,)),
                            ('SELECT * FROM (SELECT z.id FROM (SELECT id FROM copies WHERE total=?) z '
                             'WHERE z.id=?) x WHERE x.id=?', (price, vi, vi)),
                            ('WITH x AS (SELECT id FROM prices WHERE qty=?) SELECT * FROM (SELECT id FROM x '
                             'WHERE id=?) d WHERE d.id=?', (integer, vl, vl)),
                            ('SELECT * FROM (WITH x AS (SELECT id FROM copies WHERE total=?) SELECT id FROM x '
                             'WHERE id=?) d WHERE d.id=?', (price, vi, vi)),
                            ('SELECT * FROM (SELECT id FROM copies WHERE total=? UNION ALL SELECT id FROM copies '
                             'WHERE code=?) x WHERE id=?', (price, label, vi)),
                            ('SELECT * FROM (VALUES (CAST(? AS INTEGER)),(?)) x WHERE x.column1=? LIMIT ?',
                             (vi, fallback, fallback, page)),
                            ('INSERT INTO copies SELECT ?,?,? FROM (SELECT qty FROM prices WHERE id=?) d '
                             'WHERE d.qty=?', (integer, label, price, label, vi)),
                            ('SELECT * FROM (SELECT id,total FROM copies) d WHERE (d.id,d.total) IN (VALUES (?,?))',
                             (vi, vp))]
                        for names in (0, 1):
                            sql(db, f'PRAGMA short_column_names={1-names}')
                            sql(db, f'PRAGMA full_column_names={names}')
                            for idx, (query, types) in enumerate(derived_cases):
                                log('Derived case', route, legacy, names, idx)
                                ok(prepare, stmt, wide(query), -3)
                                for number, item in enumerate(types, 1):
                                    check(number, fallback if legacy else item)
                        log('PASS derived metadata', route, 'Legacy' if legacy else 'Auto', len(derived_cases) * 2)
                        query = ('SELECT d.id FROM (SELECT id,total FROM copies WHERE id>?) AS d '
                                 'WHERE d.total=? AND d.id=?')
                        check_repeated_source('derived', query, (integer, vp, vi))
                        aggregate_cases = [
                            ('SELECT count(*) FILTER(WHERE qty=?), 1 AND id=? FROM prices', (integer, label)),
                            ('SELECT id FROM prices GROUP BY id HAVING id=? ORDER BY 1 AND id=?', (label, label)),
                            ('SELECT count(*) FILTER(WHERE qty IS NOT DISTINCT FROM ?) FROM prices '
                             'GROUP BY cost HAVING cost=?', (integer, price)),
                            ('SELECT sum(qty) FILTER(WHERE cost BETWEEN ? AND ?) OVER w FROM prices '
                             'WINDOW w AS (ORDER BY qty), v AS (ORDER BY cost)', (price, price)),
                            ('SELECT id,count(*) FROM prices GROUP BY id HAVING id=?', (label,)),
                            ('SELECT qty FROM prices WHERE id=? GROUP BY qty HAVING ?<=qty LIMIT ?', (label, integer, page)),
                            ('SELECT cost,count(*) FROM prices GROUP BY cost HAVING cost BETWEEN ? AND ? '
                             'ORDER BY cost LIMIT ? OFFSET ?', (price, price, page, page)),
                            ('SELECT count(*) FROM prices HAVING count(*)>?', (offset_type,)),
                            ('SELECT count(*) AS hits FROM prices HAVING hits>?', (offset_type,)),
                            ('SELECT qty,count(*) FROM prices GROUP BY qty HAVING qty+1=? OR qty IN (?,?)',
                             (fallback, integer, integer)),
                            ('SELECT p.id,count(*) FROM prices p JOIN copies c ON p.qty=c.id '
                             'GROUP BY p.id HAVING p.id LIKE ? AND sum(c.total)>?', (label, fallback)),
                            ('SELECT id FROM (SELECT id FROM copies WHERE total=?) d GROUP BY id HAVING id=?',
                             (price, vi)),
                            ('SELECT count(*) FILTER (WHERE qty=?) FROM prices', (integer,)),
                            ('SELECT sum(cost) FILTER (WHERE id=? AND qty>?) FROM prices WHERE cost>?',
                             (label, integer, price)),
                            ('SELECT count(*) FILTER(WHERE qty IS DISTINCT FROM ?) FROM prices WHERE id=?',
                             (integer, label)),
                            ('SELECT count(*) FILTER (WHERE qty=?), sum(qty) FILTER (WHERE cost<? OR id=?) '
                             'FROM prices GROUP BY id HAVING id=?', (integer, price, label, label)),
                            ('SELECT count(*) FILTER (WHERE qty+1=? OR id=?) FROM prices HAVING count(*)>?',
                             (fallback, label, offset_type)),
                            ('SELECT count(*) FILTER (WHERE qty>?) OVER w FROM prices WHERE cost=? '
                             'WINDOW w AS (ORDER BY id)', (integer, price)),
                            ('SELECT qty FROM prices GROUP BY qty HAVING sum(cost) FILTER (WHERE id=?)>? AND qty=?',
                             (label, fallback, integer)),
                            ('SELECT count(*) FILTER (WHERE (qty,cost) IN (VALUES (?,?))) FROM prices',
                             (integer, price)),
                            ('SELECT count(*) FILTER (WHERE p.id=? AND c.total>?) FROM prices p '
                             'JOIN copies c ON p.qty=c.id WHERE c.code=?', (label, price, label)),
                            ('WITH x AS (SELECT id,total FROM copies WHERE code=?) SELECT count(*) FILTER '
                             '(WHERE total>?) FROM x GROUP BY id HAVING id=?', (label, vp, vi)),
                            ('SELECT id FROM copies GROUP BY id HAVING id=? UNION ALL SELECT qty FROM prices '
                             'GROUP BY qty HAVING qty=? LIMIT ?', (integer, integer, page)),
                            ('INSERT INTO copies SELECT ?,?,sum(cost) FILTER(WHERE qty>?) FROM prices '
                             'GROUP BY id HAVING id=?', (integer, label, integer, label))]
                        for idx, (query, types) in enumerate(aggregate_cases):
                            log('Aggregate case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS aggregate metadata', route, 'Legacy' if legacy else 'Auto', len(aggregate_cases))
                        query = ('SELECT id FROM copies WHERE id>? GROUP BY id,total '
                                 'HAVING count(*) FILTER (WHERE total=?)>0 AND id=?')
                        check_repeated_source('aggregate', query, (integer, price, integer))
                        update_sources = [
                            ('UPDATE copies SET total=? FROM prices WHERE prices.id=? AND copies.id=?',
                             (price, label, integer)),
                            ('UPDATE copies AS c SET id=?,code=? FROM prices AS p WHERE c.total=? AND p.cost=?',
                             (integer, label, price, price)),
                            ('UPDATE copies SET (code,total)=(?,?) FROM prices WHERE qty=? AND code=?',
                             (label, price, integer, label)),
                            ('UPDATE OR IGNORE prices AS p SET id=? FROM copies c WHERE c.id=? AND p.id=?',
                             (label, integer, label)),
                            ('UPDATE copies AS c SET total=? FROM copies AS d WHERE d.code=? AND c.id=?',
                             (price, label, integer)),
                            ('UPDATE copies SET total=? FROM price_view AS p WHERE p.cost=? AND p.qty=?',
                             (price, vp, vi)),
                            ('UPDATE copies SET total=? FROM [other db].[p q] AS q WHERE q.[item name]=?',
                             (price, label)),
                            ('UPDATE copies AS c SET total=? FROM prices p JOIN parts r ON r.id=p.qty AND r.id=? '
                             'WHERE p.id=? AND c.id=?', (price, integer, label, integer)),
                            ('UPDATE copies AS c SET code=? FROM prices p, parts r WHERE p.cost=? AND r.id=?',
                             (label, price, integer)),
                            ('UPDATE copies SET total=? FROM (SELECT id,qty FROM prices WHERE cost=?) p '
                             'WHERE p.id=? AND qty=?', (price, price, vl, vi)),
                            ('WITH x AS (SELECT id,qty FROM prices WHERE cost=?) UPDATE copies AS c SET total=? '
                             'FROM x WHERE x.id=? AND qty=? AND c.code=?', (price, price, vl, vi, label)),
                            ('UPDATE copies AS c SET total=? FROM prices p WHERE (p.id,c.id) IN (VALUES (?,?))',
                             (price, label, integer)),
                            ('UPDATE copies SET total=total+? FROM prices WHERE prices.qty BETWEEN ? AND ?',
                             (fallback, integer, integer)),
                            ('UPDATE copies SET total=? FROM prices WHERE prices.id LIKE ? RETURNING total,?',
                             (price, label, fallback)),
                            ('UPDATE copies SET total=? FROM prices p WHERE p.qty IS DISTINCT FROM ?',
                             (price, integer)),
                            ('UPDATE copies SET total=? WHERE id IS NOT DISTINCT FROM ?', (price, integer)),
                            ('UPDATE copies SET total=? FROM prices p WHERE EXISTS (SELECT 1 WHERE p.qty=?)',
                             (price, integer)),
                            ('UPDATE copies AS c SET total=(SELECT cost FROM prices WHERE id=?) '
                             'FROM copies AS d WHERE d.code=? AND c.id=?', (label, label, integer))]
                        for idx, (query, types) in enumerate(update_sources):
                            log('Update source case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS update source metadata', route, 'Legacy' if legacy else 'Auto', len(update_sources))
                        query = ('UPDATE copies AS c SET total=? FROM copies AS d '
                                 'WHERE c.id=? AND d.id=? AND d.total=?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, integer, integer, price)
                        values = [I() for _ in expected]
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args, want, count in [((71, 301, 302, 62), 71, 1), ((88, 301, 302, 63), 71, 0),
                                           ((91, 301, 302, 62), 91, 1)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            rc = fn('SQLExecute', P)(stmt)
                            require(rc == (0 if count else 100), f'Update source rc={rc} expected count {count}')
                            affected = L(-1)
                            ok(fn('SQLRowCount', P, P), stmt, C.byref(affected))
                            require(affected.value == count, f'Update source rows {affected.value} expected {count}')
                            ok(free_st, stmt, 0)
                            sql(db, 'SELECT total FROM copies WHERE id=301', want)
                            sql(db, 'SELECT total FROM copies WHERE id=302', 62)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS update source execution', route, 71, 71, 91, 'source 62')
                        cast_cases = [
                            ('SELECT CAST(? AS DECIMAL(10,0000000002))', (vp,)),
                            ('SELECT CAST(? AS DECIMAL(0000000010,2))', (vp,)),
                            ('SELECT CAST(? AS VARCHAR(0000000040))', (vl,)),
                            ('SELECT CAST(? AS DECIMAL(10,1000000000))', (fallback,)),
                            ('UPDATE copies SET total=? WHERE id=? RETURNING CAST(? AS INTEGER),?',
                             (price, integer, vi, fallback)),
                            ('DELETE FROM copies WHERE code=? RETURNING CAST(? AS DECIMAL(10,2))', (label, vp)),
                            ('INSERT INTO copies VALUES(?,?,?) RETURNING ?,CAST(? AS VARCHAR(40)),?',
                             (integer, label, price, fallback, vl, fallback)),
                            ('INSERT INTO copies SELECT ?,?,? UNION ALL SELECT ?,?,? RETURNING CAST(? AS INTEGER)',
                             (integer, label, price, integer, label, price, vi)),
                            ('UPDATE copies SET total=? FROM prices p WHERE p.id=? RETURNING CAST((?) AS INTEGER)',
                             (price, label, vi)),
                            ('WITH x AS (SELECT id FROM copies WHERE total=?) DELETE FROM copies WHERE id IN '
                             '(SELECT id FROM x WHERE id=?) RETURNING coalesce(CAST(? AS VARCHAR(40)),code)',
                             (price, vi, vl)),
                            ('UPDATE copies SET total=? RETURNING (SELECT CAST(? AS INTEGER)),CAST(? AS DECIMAL(12,3))',
                             (price, vi, (3, 12, 3, 2))),
                            ('SELECT CAST(((?)) AS INTEGER),CAST((?) AS VARCHAR(40))', (vi, vl)),
                            ('SELECT CAST( /* ? */ ( ? ) AS DECIMAL(10, 2)),?', (vp, fallback)),
                            ('SELECT CAST(CAST(? AS INTEGER) AS DECIMAL(10,2))', (vi,)),
                            ('SELECT CAST((?+1) AS INTEGER),CAST(? || ? AS VARCHAR(40))',
                             (fallback, fallback, fallback)),
                            ('SELECT CAST((?) + 1 AS INTEGER),CAST(coalesce(?,0) AS INTEGER)', (fallback, fallback)),
                            ('SELECT CAST(? AS DECIMAL(39,2)),CAST(? AS DECIMAL(3,5))', (fallback, fallback)),
                            ("SELECT 'CAST(? AS INTEGER)',? /* CAST(? AS INTEGER) */", (fallback,)),
                            ('SELECT CAST(? AS INTEGER),? FROM json_each(?)', (vi, fallback, fallback)),
                            ('SELECT CAST((?) AS INTEGER) FROM prices WHERE id=? LIMIT ?', (vi, label, page)),
                            ('VALUES(CAST((?) AS INTEGER),?),(?,CAST(((?)) AS DECIMAL(10,2)))',
                             (vi, fallback, fallback, vp)),
                            ('SELECT (SELECT CAST((?) AS VARCHAR(40)) FROM copies WHERE total=?) '
                             'FROM prices WHERE qty=?', (vl, price, integer)),
                            ('UPDATE copies SET total=? RETURNING CAST(total+? AS INTEGER),CAST(? AS INTEGER)',
                             (price, fallback, vi)),
                            ('UPDATE copies SET total=? RETURNING CAST((?) AS INTEGER)+CAST(? AS DECIMAL(10,2))',
                             (price, vi, vp))]
                        for idx, (query, types) in enumerate(cast_cases):
                            log('Cast scope case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS cast scope metadata', route, 'Legacy' if legacy else 'Auto', len(cast_cases))
                        query = ('UPDATE copies SET total=? WHERE id=? '
                                 'RETURNING total+CAST((?) AS INTEGER),CAST(? AS INTEGER)')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, integer, vi, vi)
                        values = [I() for _ in expected]
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args, want in [((70, 301, 3, 17), (73, 17)), ((91, 301, 5, 29), (96, 29))]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number, result in enumerate(want, 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == result, f'CAST returned {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Unexpected extra CAST row')
                            ok(free_st, stmt, 0)
                            sql(db, 'SELECT total FROM copies WHERE id=301', args[0])
                            sql(db, 'SELECT total FROM copies WHERE id=302', 62)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS cast scope execution', route, '73/17 96/29')
                        frame_cases = [
                            ('SELECT ? preceding, ? following', (fallback, fallback)),
                            ('SELECT count(*) OVER (ROWS BETWEEN (1+?) PRECEDING AND (?) FOLLOWING)',
                             (fallback, page)),
                            ('SELECT count(*) OVER (ORDER BY 1 RANGE BETWEEN CURRENT ROW AND (?) FOLLOWING), '
                             'count(*) OVER (GROUPS BETWEEN CURRENT ROW AND ? FOLLOWING)', (fallback, page)),
                            ('SELECT count(*) OVER (ROWS BETWEEN 1 PRECEDING AND CAST(? AS INTEGER) FOLLOWING)', (vi,)),
                            ('SELECT sum(qty) OVER (ORDER BY qty ROWS ? PRECEDING) FROM prices', (page,)),
                            ('SELECT sum(qty) OVER (ORDER BY qty GROUPS ((?)) PRECEDING) FROM prices', (page,)),
                            ('SELECT count(*) OVER (ROWS BETWEEN ? PRECEDING AND ? FOLLOWING)', (page, page)),
                            ('SELECT count(*) OVER (ROWS BETWEEN ? PRECEDING AND ? PRECEDING)', (page, page)),
                            ('SELECT count(*) OVER (ROWS BETWEEN ? FOLLOWING AND ? FOLLOWING)', (page, page)),
                            ('SELECT count(*) OVER (GROUPS BETWEEN UNBOUNDED PRECEDING AND ? FOLLOWING)', (page,)),
                            ('SELECT sum(qty) OVER w FROM prices WHERE id=? WINDOW w AS '
                             '(ORDER BY qty GROUPS BETWEEN CURRENT ROW AND (?) FOLLOWING) LIMIT ?', (label, page, page)),
                            ('SELECT count(*) OVER (ROWS BETWEEN ? PRECEDING AND CURRENT ROW EXCLUDE CURRENT ROW)',
                             (page,)),
                            ('SELECT count(*) OVER (GROUPS BETWEEN ? PRECEDING AND ? FOLLOWING EXCLUDE TIES)',
                             (page, page)),
                            ('SELECT sum(qty) FILTER(WHERE cost>?) OVER (PARTITION BY id ORDER BY qty '
                             'ROWS BETWEEN ? PRECEDING AND ? FOLLOWING) FROM prices WHERE id=?',
                             (price, page, page, label)),
                            ('SELECT sum(?) OVER (ORDER BY ? ROWS ? PRECEDING),?', (fallback, fallback, page, fallback)),
                            ('SELECT count(*) OVER (ORDER BY 1 RANGE BETWEEN ? PRECEDING AND ? FOLLOWING)',
                             (fallback, fallback)),
                            ('SELECT count(*) OVER (ROWS BETWEEN ?+1 PRECEDING AND ? FOLLOWING)', (fallback, page)),
                            ('SELECT count(*) OVER (ROWS BETWEEN ? PRECEDING AND (?)+1 FOLLOWING)', (page, fallback)),
                            ('SELECT count(*) OVER (ROWS BETWEEN CAST(? AS INTEGER) PRECEDING AND ? FOLLOWING)', (vi, page)),
                            ('SELECT count(*) OVER (ROWS /* ? */ BETWEEN (?) PRECEDING AND ((?)) FOLLOWING)',
                             (page, page)),
                            ('SELECT ? AS preceding, ? AS [following], ? AS [rows]', (fallback, fallback, fallback)),
                            ("SELECT 'ROWS ? PRECEDING', ? /* GROUPS ? FOLLOWING */", (fallback,)),
                            ('SELECT (SELECT count(*) OVER (ROWS ? PRECEDING)) FROM copies WHERE total=?', (page, price)),
                            ('WITH x AS (SELECT count(*) OVER (ROWS ? PRECEDING) n FROM copies WHERE id=?) '
                             'SELECT n FROM x LIMIT ?', (page, integer, page))]
                        for idx, (query, types) in enumerate(frame_cases):
                            log('Window frame case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS window frame metadata', route, 'Legacy' if legacy else 'Auto', len(frame_cases))
                        frame_data = 'WITH v(k,x) AS (VALUES(1,2),(1,3),(2,5),(3,7)) '
                        query = (frame_data + 'SELECT sum(x) OVER (ORDER BY k,x ROWS BETWEEN ? PRECEDING AND ? FOLLOWING),'
                                 'sum(x) OVER (ORDER BY k GROUPS BETWEEN ? PRECEDING AND ? FOLLOWING) '
                                 'FROM v ORDER BY k,x')
                        ok(prepare, stmt, wide(query), -3)
                        values = [I() for _ in range(4)]
                        length = L(4)
                        for number, value in enumerate(values, 1):
                            check(number, fallback if legacy else page)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(value), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args, rows, groups in [((1, 0), [2, 5, 8, 12], [5, 5, 10, 12]),
                                                   ((0, 1), [5, 8, 12, 7], [10, 10, 12, 7])]:
                            for value, arg in zip(values, args * 2):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            for pair in zip(rows, groups):
                                ok(fetch, stmt)
                                for number, want in enumerate(pair, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(actual.value == want, f'Window frame {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Unexpected extra window row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 5):
                            check(number, fallback if legacy else page)
                        log('PASS window frame execution', route, 'ROWS GROUPS')
                        query = (frame_data + 'SELECT sum(x) OVER (ORDER BY k RANGE ? PRECEDING) '
                                 'FROM v ORDER BY k,x')
                        ok(prepare, stmt, wide(query), -3)
                        check(1, fallback)
                        distance = C.c_double()
                        ok(bind, stmt, 1, 1, 8, 8, 0, 0, C.byref(distance), 8, None)
                        for amount, totals in [(0.5, [5, 5, 5, 7]), (1.5, [5, 5, 10, 12])]:
                            distance.value = amount
                            ok(fn('SQLExecute', P), stmt)
                            for want in totals:
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == want, f'RANGE returned {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Unexpected extra RANGE row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        check(1, fallback)
                        log('PASS window frame range', route, '0.5 1.5')
                        window_args = [
                            ('SELECT lead(1,?+coalesce(?,1),?) OVER ()', (fallback, fallback, fallback)),
                            ('SELECT nth_value(1,CAST((?) AS INTEGER)) OVER (),ntile((?)+1) OVER ()', (vi, fallback)),
                            ('SELECT lag(x,?,?) OVER w, ntile(?) OVER w FROM (SELECT 1 AS x) '
                             'WINDOW w AS (ORDER BY x)', (offset_type, fallback, page)),
                            ('SELECT nth_value(coalesce(?,?),?) OVER (ORDER BY 1 GROUPS '
                             'BETWEEN ? PRECEDING AND ? FOLLOWING)', (fallback, fallback, page, page, page)),
                            ('SELECT lag(id,?) OVER (ORDER BY qty) FROM prices', (offset_type,)),
                            ('SELECT lead(?, ?, ?) OVER ()', (fallback, offset_type, fallback)),
                            ('SELECT nth_value(?,?) OVER ()', (fallback, page)),
                            ('SELECT ntile(?) OVER (ORDER BY ?)', (page, fallback)),
                            ('SELECT lag(?) OVER (),lead(?) OVER ()', (fallback, fallback)),
                            ('SELECT lag(coalesce(?,?),((?)),?) OVER w FROM prices WHERE id=? '
                             'WINDOW w AS (ORDER BY qty)', (fallback, fallback, offset_type, fallback, label)),
                            ('SELECT LEAD(round(?,?), /* ? */ (?) , coalesce(?,?)) OVER ()',
                             (double_type, vi, offset_type, fallback, fallback)),
                            ('SELECT ntile((?)) OVER (),nth_value(1,((?))) OVER ()', (page, page)),
                            ('SELECT lag(1,?+1) OVER (),lead(1,(?)+1) OVER ()', (fallback, fallback)),
                            ('SELECT ntile(abs(?)) OVER (),nth_value(1,coalesce(?,1)) OVER ()', (fallback, fallback)),
                            ('SELECT lag(1,CAST(? AS INTEGER)) OVER (),ntile(CAST(? AS INTEGER)) OVER ()', (vi, vi)),
                            ('SELECT nth_value(1,?) OVER (ORDER BY 1 ROWS BETWEEN ? PRECEDING AND ? FOLLOWING)',
                             (page, page, page)),
                            ('SELECT lead(qty,?,?) OVER w FROM prices WHERE cost=? WINDOW w AS (ORDER BY qty) '
                             'LIMIT ? OFFSET ?', (offset_type, integer, price, page, page)),
                            ('SELECT first_value(?) OVER (), last_value(?) OVER ()', (fallback, fallback)),
                            ("SELECT 'ntile(?) OVER ()', ? AS [lead], ? /* lag(x,?) */", (fallback, fallback)),
                            ('SELECT lag((SELECT id FROM copies WHERE code=?),?) OVER ()', (label, offset_type)),
                            ('SELECT ntile(?) OVER () UNION ALL SELECT lead(1,?) OVER ()', (page, offset_type)),
                            ('WITH x AS (SELECT nth_value(id,?) OVER () FROM copies WHERE total=?) SELECT * FROM x',
                             (page, price)),
                            ('SELECT lag(?,1,?) OVER (),lead(?,1,?) OVER ()', (fallback,) * 4),
                            ('SELECT ntile(?) OVER (PARTITION BY ? ORDER BY ?), lag(1,?) OVER ()',
                             (page, fallback, fallback, offset_type))]
                        for idx, (query, types) in enumerate(window_args):
                            log('Window argument case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS window argument metadata', route, 'Legacy' if legacy else 'Auto', len(window_args))
                        query = (frame_data + 'SELECT lag(x,?,-1) OVER w, lead(x,?,-2) OVER w, '
                                 'nth_value(x,?) OVER w, ntile(?) OVER w FROM v WINDOW w AS '
                                 '(ORDER BY x ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) ORDER BY x')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (offset_type, offset_type, page, page)
                        values = [I() for _ in expected]
                        lengths = [L(4) for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(lengths[number-1]))
                            check(number, (4, 10, 0, 2))
                        for args, rows in [
                                ((1, 1, 2, 2), [(-1,3,3,1), (2,5,3,1), (3,7,3,2), (5,-2,3,2)]),
                                ((0, 2, 3, 3), [(2,5,5,1), (3,7,5,1), (5,-2,5,2), (7,-2,5,3)]),
                                ((None, None, 1, 1), [(-1,-2,2,1)] * 4)]:
                            for value, size, arg in zip(values, lengths, args):
                                value.value = arg or 0
                                size.value = -1 if arg is None else 4
                            ok(fn('SQLExecute', P), stmt)
                            for row in rows:
                                ok(fetch, stmt)
                                for number, want in enumerate(row, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Window argument {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Unexpected extra window argument row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS window argument execution', route, 'lag lead nth_value ntile')
                        scalar_args = [
                            ('SELECT substr(?,?,?)', (fallback, offset_type, offset_type)),
                            ('SELECT substring(?,?)', (fallback, offset_type)),
                            ('SELECT substr(id,?,?) FROM prices WHERE qty=?', (offset_type, offset_type, integer)),
                            ('SELECT round(?,?),round(?)', (double_type, vi, double_type)),
                            ('SELECT length(zeroblob(?)),length(randomblob(?))', (offset_type, offset_type)),
                            ('SELECT char(?, ?, 65, (?))', (vi, vi, vi)),
                            ('SELECT substr(char(?,?),?,?)', (vi, vi, offset_type, offset_type)),
                            ('SELECT substr(zeroblob(?),((?)),?)', (offset_type,) * 3),
                            ('SELECT substr(?,?+1,?)', (fallback, fallback, offset_type)),
                            ('SELECT substring(?,?,(?)*2)', (fallback, offset_type, fallback)),
                            ('SELECT round(coalesce(?,?),?)', (fallback, fallback, vi)),
                            ('SELECT char(?+1,?,abs(?))', (fallback, vi, fallback)),
                            ('SELECT randomblob(?+1),zeroblob(coalesce(?,1))', (fallback, fallback)),
                            ('SELECT substr(?,CAST(? AS INTEGER),CAST(? AS DECIMAL(10,2)))', (fallback, vi, vp)),
                            ('SELECT substr(?,abs(?),coalesce(?,?))', (fallback,) * 4),
                            ("SELECT 'round(?,?)',? AS [char] /* randomblob(?) */", (fallback,)),
                            ('SELECT substr((SELECT code FROM copies WHERE id=?),?,?)', (integer, offset_type, offset_type)),
                            ('SELECT round(cost,?) FROM prices WHERE id=? LIMIT ?', (vi, label, page)),
                            ('SELECT lag(substr(id,?,?),?,?) OVER () FROM prices',
                             (offset_type, offset_type, offset_type, fallback)),
                            ('WITH x AS (SELECT substr(id,?) FROM prices WHERE cost=?) SELECT * FROM x LIMIT ?',
                             (offset_type, price, page)),
                            ('UPDATE copies SET total=? WHERE id=? RETURNING substr(code,?,?)',
                             (price, integer, offset_type, offset_type)),
                            ('SELECT char(?),round(1,?) UNION ALL SELECT char(?),round(2,?)', (vi,) * 4),
                            ('SELECT substr(?,?,?),?,char(?)', (fallback, offset_type, offset_type, fallback, vi)),
                            ('SELECT length(?),abs(?),coalesce(?,?)', (fallback,) * 4)]
                        for idx, (query, types) in enumerate(scalar_args):
                            log('Scalar argument case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS scalar argument metadata', route, 'Legacy' if legacy else 'Auto', len(scalar_args))
                        query = ("SELECT unicode(substr('AЖ中Z',?,?)), length(substring(x'01020304',?,?)), "
                                 "round(123.456,?)=?,length(zeroblob(?)),length(randomblob(?)),unicode(char(?))")
                        ok(prepare, stmt, wide(query), -3)
                        expected = (offset_type,) * 4 + (vi, double_type, offset_type, offset_type, vi)
                        values = [I() for _ in expected]
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args, want in [((2, 1, 1, 3, 0, 123, 4, 7, 1046), (1046, 3, 1, 4, 7, 1046)),
                                           ((-2, 1, 4, -2, 1, 123, 0, 2, 20013), (20013, 2, 0, 0, 2, 20013))]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number, result in enumerate(want, 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == result,
                                        f'Scalar column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Unexpected extra scalar row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS scalar argument execution', route, '1046 20013')
                        wrapped = [
                            ('SELECT * FROM prices WHERE id=(?)', (label,)),
                            ('SELECT * FROM prices WHERE ((?))=qty', (integer,)),
                            ('SELECT * FROM prices p WHERE (((p.cost))>=((?)))', (price,)),
                            ('SELECT * FROM prices p WHERE (?) < ((p.qty)) AND (p.id)=(?)', (integer, label)),
                            ('SELECT * FROM prices WHERE NOT ((id) IS NOT DISTINCT FROM (?))', (label,)),
                            ('SELECT * FROM prices WHERE (qty) BETWEEN ((?)) AND (?)', (integer, integer)),
                            ('SELECT * FROM prices WHERE cost NOT BETWEEN (?) AND ((?))', (price, price)),
                            ('SELECT * FROM prices WHERE ((id)) IN ((?), ?, ((?)))', (label,) * 3),
                            ('SELECT * FROM prices WHERE (qty) NOT IN ((?),((?)))', (integer, integer)),
                            ('SELECT * FROM prices WHERE (id COLLATE NOCASE) LIKE ((?)) ESCAPE ?', (label, fallback)),
                            ('SELECT * FROM prices WHERE (id) GLOB (? COLLATE BINARY)', (label,)),
                            ('SELECT * FROM prices WHERE (id) IN ((? COLLATE NOCASE),(?) COLLATE BINARY)', (label, label)),
                            ('SELECT * FROM prices p JOIN copies c ON (c.id)=(?) WHERE ((p.id))=(?)', (integer, label)),
                            ('SELECT * FROM copies c WHERE EXISTS (SELECT 1 WHERE ((c.code))=(?))', (label,)),
                            ('WITH x AS (SELECT id FROM copies WHERE total=(?)) SELECT * FROM x WHERE (id)=(?)',
                             (price, vi)),
                            ('UPDATE copies SET total=((?)),code=(?) WHERE (id)=(?)', (price, label, integer)),
                            ('UPDATE copies AS c SET total=(?) FROM prices p WHERE ((p.id))=(?) AND c.id=(?)',
                             (price, label, integer)),
                            ('DELETE FROM copies WHERE ((id) IN ((?), (?)))', (integer, integer)),
                            ('SELECT * FROM prices WHERE ((qty)+1)=(?) OR ((id))=(?)', (fallback, label)),
                            ('SELECT * FROM prices WHERE id=(?)||? AND qty=(?)', (fallback, fallback, integer)),
                            ('SELECT * FROM prices WHERE ((?)+1)=qty OR (?)=(cost+1)', (fallback, fallback)),
                            ('SELECT * FROM prices WHERE id IN ((?),upper(?)) AND qty=(?)', (label, fallback, integer)),
                            ('SELECT * FROM prices WHERE cost BETWEEN (?) AND (?)+1', (fallback, fallback)),
                            ('SELECT * FROM prices WHERE qty=(SELECT ?) AND cost=(CAST(? AS INTEGER))', (fallback, vi)),
                            ('SELECT * FROM prices WHERE ((qty,id)=(?,?))', (integer, label)),
                            ('SELECT * FROM prices WHERE ((qty)=(?)) OR NOT ((?)=(id))', (integer, label)),
                            ('SELECT * FROM prices WHERE (qty)=(?) AND (cost)=(?) AND (id)=(?)', (integer, price, label)),
                            ('SELECT * FROM copies WHERE ((id))=(/* ? */(?)) LIMIT ?', (integer, page))]
                        for idx, (query, types) in enumerate(wrapped):
                            log('Wrapped case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS wrapped metadata', route, 'Legacy' if legacy else 'Auto', len(wrapped))
                        query = ('SELECT id FROM copies WHERE ((?)) < (id) AND ((total))=(?) '
                                 'AND (id) IN (((?)))')
                        check_repeated_source('wrapped', query, (integer, price, integer))
                        query = ('UPDATE copies SET total=((?)) WHERE ((id) IN ((?), (?))) '
                                 'AND (total) BETWEEN ((?)) AND (?)')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, integer, integer, price, price)
                        values = [I() for _ in expected]
                        length = L(4)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, (4, 10, 0, 2))
                        for args, count, want in [((74, 302, 301, 90, 92), 1, 74),
                                                  ((83, 301, 302, 90, 92), 0, 74),
                                                  ((91, 301, 302, 74, 74), 1, 91)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            rc = fn('SQLExecute', P)(stmt)
                            require(rc == (0 if count else 100), f'Wrapped UPDATE rc={rc} count={count}')
                            affected = L(-1)
                            ok(fn('SQLRowCount', P, P), stmt, C.byref(affected))
                            require(affected.value == count, f'Wrapped UPDATE rows {affected.value}')
                            ok(free_st, stmt, 0)
                            sql(db, 'SELECT total FROM copies WHERE id=301', want)
                            sql(db, 'SELECT total FROM copies WHERE id=302', 62)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS wrapped update', route, '74 74 91 unchanged 62')
                        inserts = [
                            ('INSERT INTO copies VALUES((?),((?)),(?))', (integer, label, price)),
                            ('INSERT INTO copies(total,id) VALUES(((?)),(?))', (price, integer)),
                            ('REPLACE INTO copies(code,id) VALUES((?),((?)))', (label, integer)),
                            ('INSERT OR IGNORE INTO temp.copies VALUES((?),?,((?))), (?,(?),?)',
                             (integer, label, price) * 2),
                            ('INSERT INTO copies VALUES(1,(? COLLATE NOCASE),((?)))', (label, price)),
                            ('INSERT INTO copies VALUES((?),((?) COLLATE BINARY),3)', (integer, label)),
                            ('INSERT INTO copies VALUES((?),upper(?),abs(?))', (integer, fallback, fallback)),
                            ('INSERT INTO copies VALUES((?)+1,(?)||?,(?))', (fallback, fallback, fallback, price)),
                            ('INSERT INTO copies VALUES((?),NULL,(CAST(? AS INTEGER)))', (integer, vi)),
                            ('INSERT INTO copies VALUES((?),coalesce(?,?),((?)))', (integer, fallback, fallback, price)),
                            ('INSERT INTO copies VALUES((?),NULL,(?)) RETURNING (?)', (integer, price, fallback)),
                            ('INSERT INTO copies VALUES((?),NULL,(?)) ON CONFLICT DO NOTHING', (integer, price)),
                            ('INSERT INTO copies SELECT ((?)),(?),((?))', (integer, label, price)),
                            ('REPLACE INTO copies(total,id) SELECT (?) AS value,((?)) AS n', (price, integer)),
                            ('INSERT INTO copies SELECT DISTINCT (?),id,(?) FROM prices WHERE qty=(?)',
                             (integer, price, integer)),
                            ('INSERT INTO copies SELECT ALL (?),((?) COLLATE NOCASE) AS c,(?) LIMIT ?',
                             (integer, label, price, page)),
                            ('INSERT INTO copies SELECT (?),coalesce(?,?),((?))', (integer, fallback, fallback, price)),
                            ('INSERT INTO copies SELECT abs(?),(?),((?)+1)', (fallback, label, fallback)),
                            ('INSERT INTO copies SELECT pair.*,(?) FROM pair', (fallback,)),
                            ('INSERT INTO copies SELECT (?),pair.* FROM pair', (integer,)),
                            ('INSERT INTO copies SELECT (?),NULL,CAST(? AS INTEGER)', (integer, vi)),
                            ('INSERT INTO copies SELECT (/* ? */(?)),(?),? FROM prices WHERE cost=(?)',
                             (integer, label, price, price)),
                            ('INSERT INTO copies SELECT (?),NULL,(?) RETURNING (?)', (integer, price, fallback)),
                            ('VALUES ((?),((?)))', (fallback, fallback))]
                        for idx, (query, types) in enumerate(inserts):
                            log('Insert wrapper case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS insert wrapper metadata', route, 'Legacy' if legacy else 'Auto', len(inserts))
                        for form in ['VALUES (((?)),(?))', 'SELECT (?) AS amount,((?)) AS n']:
                            query = 'INSERT INTO copies(total,id) ' + form
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate((price, integer), 1):
                                check(number, fallback if legacy else item)
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                                check(number, vi)
                            for key, amount in [(401, 83), (402, 94)]:
                                values[0].value, values[1].value = amount, key
                                ok(fn('SQLExecute', P), stmt)
                                ok(free_st, stmt, 0)
                                sql(db, f'SELECT total FROM copies WHERE id={key}', amount)
                            ok(free_st, stmt, 3)
                            for number, item in enumerate((price, integer), 1):
                                check(number, fallback if legacy else item)
                            sql(db, 'DELETE FROM copies WHERE id IN (401,402)')
                        log('PASS insert wrapper execution', route, 'VALUES SELECT 83 94')
                        row_wrappers = [
                            ('SELECT * FROM prices WHERE (qty,id)=((?),((?)))', (integer, label)),
                            ('SELECT * FROM prices WHERE ((qty),((cost)))=(?,?)', (integer, price)),
                            ('SELECT * FROM prices p WHERE ((?),?,(?))<=((p.qty),p.id,(p.cost))', (integer, label, price)),
                            ('SELECT * FROM prices WHERE ((id COLLATE NOCASE),cost) IS ((?),(?))', (label, price)),
                            ('SELECT * FROM prices WHERE (id,qty) IS NOT DISTINCT FROM ((? COLLATE BINARY),?)',
                             (label, integer)),
                            ('SELECT * FROM prices WHERE NOT (((?),?)<>((cost),id))', (price, label)),
                            ('SELECT * FROM prices WHERE ((qty),id) BETWEEN ((?),?) AND (?,(?))', (integer, label) * 2),
                            ('SELECT * FROM prices WHERE (cost,(qty)) NOT BETWEEN (?,(?)) AND (((?)),?)',
                             (price, integer) * 2),
                            ('SELECT * FROM prices WHERE ((id),cost) IN (VALUES ((?),?), (?,((?))))', (label, price) * 2),
                            ('SELECT * FROM prices WHERE (qty,(cost)) NOT IN (((?),?), (?,(?)))', (integer, price) * 2),
                            ('SELECT * FROM price_view WHERE ((qty),cost) IN (VALUES ((?),(?)))', (vi, vp)),
                            ('SELECT * FROM [other db].[p q] WHERE (([item name]),id)>=((?),(?))', (label, integer)),
                            ('SELECT * FROM prices p JOIN copies c ON ((p.id),c.id)=((?),?) WHERE (c.total)=(?)',
                             (label, integer, price)),
                            ('DELETE FROM copies WHERE (id,(code)) IN (VALUES ((?),?), (?,(?)))', (integer, label) * 2),
                            ('UPDATE copies SET (code,total)=((?),((?))) WHERE ((id),total)=(?,(?))',
                             (label, price, integer, price)),
                            ('SELECT * FROM prices WHERE ((qty)+1,id)=((?),?) AND cost=?', (fallback, fallback, price)),
                            ('SELECT * FROM prices WHERE (id,qty)=((?),abs(?))', (fallback, fallback)),
                            ('SELECT * FROM prices WHERE ((?),?)=((id),cost+1)', (fallback, fallback)),
                            ('SELECT * FROM prices WHERE (id,qty) IN (VALUES ((?),?), (?,(?)+1))', (fallback,) * 4),
                            ('SELECT * FROM prices WHERE (id,qty) BETWEEN ((?),?) AND (upper(?),(?))', (fallback,) * 4),
                            ('SELECT * FROM prices WHERE (id,qty)=((?),CAST(? AS INTEGER))', (label, vi)),
                            ('SELECT * FROM prices WHERE ((qty),cost) IN (VALUES ' + ','.join(['((?),?)'] * 50) + ')',
                             (integer, price) * 50)]
                        for idx, (query, types) in enumerate(row_wrappers):
                            log('Row wrapper case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS row wrapper metadata', route, 'Legacy' if legacy else 'Auto', len(row_wrappers))
                        query = 'UPDATE copies SET (id,total)=((?),((?))) WHERE ((id),total) IN (VALUES ((?),?))'
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, price) * 2
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, count in [((403, 76, 301, 91), 1), ((404, 77, 301, 91), 0), ((301, 91, 403, 76), 1)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            rc = fn('SQLExecute', P)(stmt)
                            require(rc == (0 if count else 100), f'Row wrapper UPDATE rc={rc}')
                            affected = L(-1)
                            ok(fn('SQLRowCount', P, P), stmt, C.byref(affected))
                            require(affected.value == count, f'Row wrapper count={affected.value}')
                            ok(free_st, stmt, 0)
                            key, amount = args[:2] if count else (403, 76)
                            sql(db, f'SELECT total FROM copies WHERE id={key}', amount)
                            sql(db, 'SELECT total FROM copies WHERE id=302', 62)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS row wrapper execution', route, 'rows 1 0 1 totals 76 76 91 unchanged 62')
                        collated = [
                            ('SELECT CAST(? COLLATE BINARY AS INTEGER)', (vi,)),
                            ('SELECT CAST(((?) COLLATE NOCASE) AS DECIMAL(10,2))', (vp,)),
                            ('SELECT CAST((? COLLATE "binary") COLLATE NOCASE AS VARCHAR(40))', (vl,)),
                            ('SELECT CAST(? COLLATE BINARY + 1 AS INTEGER)', (fallback,)),
                            ('SELECT CAST(abs(? COLLATE BINARY) AS INTEGER)', (fallback,)),
                            ('SELECT substr(?,? COLLATE BINARY,(? COLLATE NOCASE))', (fallback, offset_type, offset_type)),
                            ('SELECT round(1,(?) COLLATE BINARY),char(? COLLATE NOCASE,?)', (vi, vi, vi)),
                            ('SELECT zeroblob(((? COLLATE NOCASE))),randomblob(? COLLATE BINARY)', (offset_type,) * 2),
                            ('SELECT char((? COLLATE BINARY)+1,abs(? COLLATE BINARY))', (fallback, fallback)),
                            ('SELECT substr(?,CAST(? COLLATE BINARY AS INTEGER),?)', (fallback, vi, offset_type)),
                            ('SELECT lag(id,? COLLATE BINARY,?) OVER () FROM copies', (offset_type, integer)),
                            ('SELECT ntile((?) COLLATE NOCASE) OVER () FROM copies', (page,)),
                            ('SELECT sum(id) OVER (ROWS (? COLLATE BINARY) PRECEDING) FROM copies', (page,)),
                            ('SELECT sum(id) OVER (ORDER BY id GROUPS BETWEEN ? COLLATE BINARY PRECEDING '
                             'AND ((?) COLLATE NOCASE) FOLLOWING) FROM copies', (page, page)),
                            ('SELECT sum(id) OVER (ORDER BY id RANGE ? COLLATE BINARY PRECEDING) FROM copies', (fallback,)),
                            ('SELECT sum(id) OVER (ROWS (? COLLATE BINARY)+1 PRECEDING) FROM copies', (fallback,)),
                            ('SELECT * FROM copies LIMIT ? COLLATE BINARY OFFSET (? COLLATE NOCASE)', (page, page)),
                            ('SELECT * FROM copies LIMIT ((?) COLLATE BINARY),? COLLATE NOCASE', (page, page)),
                            ('SELECT * FROM copies LIMIT ? COLLATE BINARY+1 OFFSET ? COLLATE BINARY', (fallback, page)),
                            ('SELECT * FROM copies LIMIT CAST(? COLLATE NOCASE AS INTEGER)', (vi,)),
                            ('SELECT (SELECT id FROM copies LIMIT (? COLLATE BINARY)) LIMIT ? COLLATE NOCASE', (page, page)),
                            ('SELECT id FROM copies WHERE total=? LIMIT (? COLLATE BINARY)', (price, page)),
                            ('SELECT char(?,(? COLLATE NOCASE) COLLATE BINARY),? COLLATE NOCASE', (vi, vi, fallback)),
                            ('SELECT ? COLLATE NOCASE,abs(? COLLATE BINARY)', (fallback, fallback))]
                        for idx, (query, types) in enumerate(collated):
                            log('Collated case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS collated metadata', route, 'Legacy' if legacy else 'Auto', len(collated))
                        query = ('SELECT id, length(zeroblob(? COLLATE BINARY)), CAST((? COLLATE NOCASE) AS INTEGER), '
                                 'sum(id) OVER (ORDER BY id ROWS (? COLLATE BINARY) PRECEDING) '
                                 'FROM copies WHERE id IN (301,302) ORDER BY id LIMIT ? COLLATE BINARY OFFSET (?) COLLATE NOCASE')
                        expected = (offset_type, vi, page, page, page)
                        for batch in ([False, True] if 'MultiStatements=1;' in settings else [False]):
                            ok(prepare, stmt, wide(('SELECT 1; ' if batch else '') + query), -3)
                            values = [I() for _ in expected]
                            for number, item in enumerate(expected, 1):
                                check(number, fallback if legacy else item)
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                                check(number, vi)
                            for args, want in [((6, 41, 0, 1, 0), (301, 6, 41, 301)),
                                               ((9, 53, 1, 1, 1), (302, 9, 53, 603))]:
                                for value, arg in zip(values, args):
                                    value.value = arg
                                ok(fn('SQLExecute', P), stmt)
                                if batch:
                                    ok(fetch, stmt)
                                    ok(fn('SQLMoreResults', P), stmt)
                                ok(fetch, stmt)
                                for number, result in enumerate(want, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == result,
                                            f'Collated column {number} got {actual.value} expected {result}')
                                require(fetch(stmt) == 100, 'Extra collated row')
                                if batch:
                                    require(fn('SQLMoreResults', P)(stmt) == 100, 'Extra collated result')
                                else:
                                    ok(free_st, stmt, 0)
                            ok(free_st, stmt, 3)
                            for number, item in enumerate(expected, 1):
                                check(number, fallback if legacy else item)
                            log('PASS collated execution', route, 'batch' if batch else 'single', '301 603')
                        case_tests = [
                            ('SELECT CASE WHEN qty=? THEN ? ELSE ? END FROM prices', (integer, fallback, fallback)),
                            ('SELECT CASE id WHEN ? THEN 1 WHEN (?) THEN ? END FROM prices', (label, label, fallback)),
                            ('SELECT CASE ((p.cost) COLLATE BINARY) WHEN (? COLLATE BINARY) THEN 1 END FROM prices p',
                             (price,)),
                            ('SELECT CASE WHEN ?<cost THEN 1 WHEN (id)=(?) THEN 2 END FROM prices', (price, label)),
                            ('SELECT CASE WHEN qty=? AND cost>? OR id LIKE ? THEN 1 END FROM prices', (integer, price, label)),
                            ('SELECT CASE WHEN (qty,id)=((?),?) THEN ? END FROM prices', (integer, label, fallback)),
                            ('SELECT CASE WHEN cost BETWEEN ? AND ? THEN 1 ELSE 0 END FROM prices', (price, price)),
                            ('SELECT CASE WHEN id NOT IN ((?),?) THEN 1 END FROM prices', (label, label)),
                            ('SELECT CASE WHEN qty=? THEN CASE WHEN cost=? THEN ? END ELSE ? END FROM prices',
                             (integer, price, fallback, fallback)),
                            ('SELECT CASE WHEN p.id=? THEN c.total ELSE ? END FROM prices p JOIN copies c ON c.id=?',
                             (label, vp, integer)),
                            ('SELECT CASE WHEN qty=? THEN 1 END FROM price_view', (vi,)),
                            ('WITH x AS (SELECT id,total FROM copies) SELECT CASE id WHEN ? THEN ? END FROM x', (vi, fallback)),
                            ('SELECT CASE WHEN [item name]=? THEN 1 END FROM [other db].[p q]', (label,)),
                            ('SELECT count(*) FROM copies WHERE CASE WHEN id=? THEN total ELSE 0 END>?', (integer, fallback)),
                            ('SELECT id FROM copies ORDER BY CASE WHEN total=? THEN ? ELSE id END LIMIT ?', (price, vi, page)),
                            ('UPDATE copies SET total=CASE WHEN id=? THEN ? ELSE total END WHERE code=?', (integer, vp, label)),
                            ('DELETE FROM copies WHERE CASE code WHEN ? THEN 1 ELSE 0 END', (label,)),
                            ('INSERT INTO copies SELECT ?,CASE WHEN qty=? THEN ? ELSE id END,? FROM prices',
                             (integer, integer, vl, price)),
                            ('SELECT CASE qty+1 WHEN ? THEN ? END FROM prices', (fallback, fallback)),
                            ('SELECT CASE qty WHEN ?+1 THEN ? WHEN ? THEN 2 END FROM prices', (fallback, fallback, integer)),
                            ('SELECT CASE WHEN cost+1=? THEN ? ELSE CAST(? AS INTEGER) END FROM prices', (fallback, vi, vi)),
                            ('SELECT CASE WHEN id=?||? THEN 1 END FROM prices WHERE cost=?', (fallback, fallback, price)),
                            ('SELECT CASE WHEN ? THEN ? ELSE ? END FROM prices', (fallback,) * 3),
                            ('SELECT CASE WHEN id=? THEN ? ELSE ? END,CASE cost WHEN ? THEN ? END FROM prices',
                             (label, fallback, fallback, price, fallback))]
                        for idx, (query, types) in enumerate(case_tests):
                            log('Case expression', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS case metadata', route, 'Legacy' if legacy else 'Auto', len(case_tests))
                        query = ('SELECT CASE id WHEN ? THEN ? WHEN ? THEN 2 ELSE 3 END, '
                                 'CASE WHEN total BETWEEN ? AND ? THEN 4 ELSE 5 END FROM copies WHERE id=?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, fallback, integer, price, price, integer)
                        values = [I() for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, want in [((301, 7, 302, 90, 92, 301), (7, 4)),
                                           ((301, 8, 302, 90, 92, 302), (2, 5)),
                                           ((303, 9, 304, 60, 63, 302), (3, 4))]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number, result in enumerate(want, 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == result,
                                        f'CASE column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra CASE row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS case execution', route, '7 4, 2 5, 3 4')
                        update_cases = [
                            ('UPDATE copies SET total=CASE WHEN qty=? THEN ? ELSE total END FROM prices',
                             (integer, vp)),
                            ('UPDATE copies SET code=CASE cost WHEN ? THEN ? WHEN ? THEN code END FROM prices',
                             (price, vl, price)),
                            ('UPDATE copies AS c SET total=CASE c.id WHEN ? THEN ? END FROM prices p WHERE p.id=?',
                             (integer, fallback, label)),
                            ('UPDATE copies AS c SET total=CASE WHEN p.id=? AND c.id=? THEN ? END FROM prices p',
                             (label, integer, fallback)),
                            ('UPDATE copies SET total=CASE WHEN ?<cost OR code LIKE ? THEN 1 END FROM prices',
                             (price, label)),
                            ('UPDATE copies SET total=CASE WHEN qty BETWEEN ? AND ? THEN ? END FROM prices',
                             (integer, integer, fallback)),
                            ('UPDATE copies SET code=CASE WHEN (qty,cost) IN (VALUES (?,?)) THEN ? END FROM prices',
                             (integer, price, fallback)),
                            ('UPDATE copies SET code=CASE WHEN (code,qty)=(?,?) THEN ? END FROM prices',
                             (label, integer, fallback)),
                            ('UPDATE copies SET id=?,code=CASE WHEN cost=? THEN ? END,total=? FROM prices',
                             (integer, price, fallback, price)),
                            ('UPDATE copies SET total=CASE WHEN qty=? THEN ? END,(id,code)=(?,?) FROM prices',
                             (integer, fallback, integer, label)),
                            ('UPDATE copies SET code=CASE WHEN qty=? THEN CASE cost WHEN ? THEN ? END END FROM prices',
                             (integer, price, fallback)),
                            ('UPDATE copies SET total=CASE WHEN qty=? THEN ? END FROM price_view', (vi, fallback)),
                            ('UPDATE copies SET code=CASE q.[item name] WHEN ? THEN ? END FROM [other db].[p q] q',
                             (label, fallback)),
                            ('UPDATE copies SET total=CASE WHEN qty=? THEN ? END FROM (SELECT qty FROM prices) p',
                             (vi, fallback)),
                            ('WITH x AS (SELECT cost FROM prices) UPDATE copies SET code=CASE cost WHEN ? THEN ? END '
                             'FROM x WHERE copies.id=?', (vp, fallback, integer)),
                            ('UPDATE copies AS c SET total=CASE WHEN d.code=? THEN ? END FROM copies d WHERE c.id=?',
                             (label, fallback, integer)),
                            ('UPDATE copies AS c SET total=CASE WHEN p.id=? THEN ? END FROM prices p '
                             'JOIN parts r ON r.id=p.qty AND r.id=? WHERE c.id=?', (label, fallback, integer, integer)),
                            ('UPDATE copies SET total=CASE WHEN qty+1=? THEN ? END FROM prices WHERE code=?',
                             (fallback, fallback, label)),
                            ('UPDATE copies SET code=CASE cost WHEN ?+1 THEN ? END FROM prices', (fallback, fallback)),
                            ('UPDATE copies SET total=CASE WHEN qty=? THEN CAST(? AS INTEGER) ELSE ? END FROM prices',
                             (integer, vi, vi))]
                        for idx, (query, types) in enumerate(update_cases):
                            log('Update case expression', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS update case metadata', route, 'Legacy' if legacy else 'Auto', len(update_cases))
                        query = ("UPDATE copies AS c SET total=CASE WHEN qty=? AND c.id=? THEN ? ELSE ? END "
                                 "FROM prices p WHERE p.id='probe' AND c.id=?")
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, integer, fallback, fallback, integer)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, want, count in [((19, 301, 73, 84, 301), 73, 1), ((18, 301, 73, 84, 301), 84, 1),
                                                  ((19, 301, 90, 88, 404), 84, 0), ((19, 301, 91, 88, 301), 91, 1)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            rc = fn('SQLExecute', P)(stmt)
                            require(rc == (0 if count else 100), f'UPDATE CASE rc={rc}')
                            affected = L(-1)
                            ok(fn('SQLRowCount', P, P), stmt, C.byref(affected))
                            require(affected.value == count, f'UPDATE CASE rows={affected.value}')
                            ok(free_st, stmt, 0)
                            sql(db, 'SELECT total FROM copies WHERE id=301', want)
                            sql(db, 'SELECT total FROM copies WHERE id=302', 62)
                            sql(db, "SELECT qty FROM prices WHERE id='probe'", 19)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS update case execution', route, '73 84 84 91 unchanged 62 19')
                        nested_cases = [
                            ('SELECT CASE id WHEN ? THEN CASE total WHEN ? THEN 1 END WHEN ? THEN 2 END, '
                             'id AS [end] FROM copies ORDER BY [end]', (integer, price, integer)),
                            ('SELECT CASE id WHEN ? THEN CASE total WHEN ? THEN 1 END WHEN ? THEN 2 END, '
                             'id AS [end] FROM copies ORDER BY end', (integer, price, integer)),
                            ('SELECT CASE id WHEN ? THEN CASE qty WHEN ? THEN 1 END WHEN ? THEN 2 END FROM prices',
                             (label, integer, label)),
                            ('SELECT CASE cost WHEN ? THEN CASE WHEN id=? THEN ? ELSE ? END WHEN ? THEN 1 END FROM prices',
                             (price, label, fallback, fallback, price)),
                            ('SELECT CASE qty WHEN ? THEN CASE id WHEN ? THEN CASE cost WHEN ? THEN 1 END '
                             'WHEN ? THEN 2 END WHEN ? THEN 3 END FROM prices', (integer, label, price, label, integer)),
                            ('SELECT CASE qty WHEN CASE id WHEN ? THEN ? END THEN 1 WHEN ? THEN 2 END FROM prices',
                             (label, fallback, integer)),
                            ('SELECT CASE id WHEN ? THEN CASE WHEN ? THEN ? END WHEN ? THEN ? END FROM prices',
                             (label, fallback, fallback, label, fallback)),
                            ('SELECT CASE WHEN id=? AND CASE qty WHEN ? THEN 1 ELSE 0 END THEN 2 END FROM prices',
                             (label, integer)),
                            ('SELECT CASE WHEN CASE qty WHEN ? THEN 0 ELSE 1 END OR cost=? THEN 1 END FROM prices',
                             (integer, price)),
                            ('SELECT CASE WHEN CASE WHEN id=? THEN ? END AND (qty,cost)=(?,?) THEN 1 END FROM prices',
                             (label, fallback, integer, price)),
                            ('SELECT CASE id WHEN ? THEN coalesce(CASE qty WHEN ? THEN 1 END,0) '
                             'WHEN ((?)) THEN 2 END FROM prices', (label, integer, label)),
                            ('SELECT CASE id WHEN ? THEN CASE cost WHEN ? THEN 1 END + CASE qty WHEN ? THEN 2 END '
                             'WHEN ? THEN 3 END FROM prices', (label, price, integer, label)),
                            ('SELECT CASE p.id WHEN ? THEN CASE c.id WHEN ? THEN 1 END WHEN ? THEN 2 END '
                             'FROM prices p JOIN copies c ON c.total=?', (label, integer, label, price)),
                            ('SELECT CASE qty WHEN ? THEN CASE cost WHEN ? THEN 1 END WHEN ? THEN 2 END FROM price_view',
                             (vi, vp, vi)),
                            ('SELECT CASE qty WHEN ? THEN CASE id WHEN ? THEN 1 END WHEN ?+1 THEN 2 END FROM prices',
                             (integer, label, fallback)),
                            ('SELECT CASE cost WHEN ? THEN CASE id WHEN ? THEN 1 END WHEN CAST(? AS INTEGER) THEN 2 END '
                             'FROM prices', (price, label, vi)),
                            ('SELECT CASE qty WHEN ? THEN CASE cost WHEN ? THEN 1 END ELSE ? END, '
                             'CASE id WHEN ? THEN 1 END FROM prices', (integer, price, fallback, label)),
                            ("SELECT CASE qty WHEN ? THEN CASE id WHEN ? THEN 'END CASE' END /* END */ "
                             "WHEN ? THEN 'WHEN' END FROM prices", (integer, label, integer)),
                            ('UPDATE copies AS c SET total=CASE p.id WHEN ? THEN CASE c.id WHEN ? THEN ? END '
                             'WHEN ? THEN ? END FROM prices p WHERE c.id=?', (label, integer, fallback, label, fallback, integer)),
                            ('SELECT CASE qty WHEN ? THEN CASE WHEN id=? THEN ? ELSE ? END WHEN ? THEN 1 END '
                             'FROM prices WHERE cost=? LIMIT ?', (integer, label, fallback, fallback, integer, price, page))]
                        for idx, (query, types) in enumerate(nested_cases):
                            log('Nested case expression', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS nested case metadata', route, 'Legacy' if legacy else 'Auto', len(nested_cases))
                        query = ('SELECT CASE id WHEN ? THEN CASE total WHEN ? THEN 11 ELSE 12 END '
                                 'WHEN ? THEN 13 ELSE 14 END FROM copies WHERE id=?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, price, integer, integer)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, want in [((301, 91, 302, 301), 11), ((301, 92, 302, 301), 12),
                                           ((301, 91, 302, 302), 13), ((301, 91, 303, 302), 14)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(length.value == 4 and actual.value == want, f'Nested CASE got {actual.value}')
                            require(fetch(stmt) == 100, 'Extra nested CASE row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS nested case execution', route, '11 12 13 14')
                        sql(db, 'CREATE TEMP TABLE endings([end] INTEGER NOT NULL, code VARCHAR(40), total DECIMAL(10,2))')
                        sql(db, "INSERT INTO endings VALUES(41,'test',82)")
                        nested = 'CASE code WHEN ? THEN CASE total WHEN ? THEN 1 END WHEN ? THEN 2 END'
                        types3 = (label, price, label)
                        end_cases = [
                            ('SELECT ' + nested + ' FROM endings ORDER BY end', types3),
                            ('SELECT end,' + nested + ' FROM endings', types3),
                            ('SELECT ' + nested + ',end FROM endings', types3),
                            ('SELECT ' + nested + ' AS end FROM endings', types3),
                            ('SELECT ' + nested + ' FROM endings AS end WHERE end.code=?', types3 + (label,)),
                            ('SELECT ' + nested + ' FROM endings WHERE end=?', types3 + (integer,)),
                            ('SELECT ' + nested + ' FROM endings WHERE ?=end', types3 + (integer,)),
                            ('SELECT ' + nested + ' FROM endings GROUP BY end', types3),
                            ('SELECT CASE end WHEN ? THEN CASE code WHEN ? THEN 1 END WHEN ? THEN 2 END FROM endings',
                             (integer, label, integer)),
                            ('SELECT CASE code WHEN ? THEN end WHEN ? THEN 2 END FROM endings', (label, label)),
                            ('SELECT CASE code WHEN ? THEN e.end WHEN ? THEN 2 END FROM endings e', (label, label)),
                            ('SELECT CASE code WHEN ? THEN (end) WHEN ? THEN 2 END FROM endings', (label, label)),
                            ('SELECT CASE code WHEN ? THEN coalesce(total,end) WHEN ? THEN 2 END FROM endings', (label, label)),
                            ('SELECT CASE code WHEN ? THEN 1+end WHEN ? THEN 2 END FROM endings', (label, label)),
                            ('SELECT CASE code WHEN ? THEN CASE total WHEN ? THEN end ELSE end END WHEN ? THEN 2 END '
                             'FROM endings', types3),
                            ('SELECT CASE code WHEN ? THEN CASE WHEN end=? THEN 1 END WHEN ? THEN 2 END FROM endings',
                             (label, integer, label)),
                            ('SELECT CASE code WHEN ? THEN CASE end WHEN ? THEN end END WHEN ? THEN 2 END FROM endings',
                             (label, integer, label)),
                            ('SELECT CASE code WHEN ? THEN CASE total WHEN ? THEN [end] END WHEN ? THEN 2 END '
                             'FROM endings ORDER BY "end"', types3),
                            ('UPDATE endings SET end=' + nested + ' WHERE end=?', types3 + (integer,)),
                            ('SELECT ' + nested + ' FROM endings WHERE code=? AND end=?', types3 + (label, integer))]
                        for idx, (query, types) in enumerate(end_cases):
                            log('End identifier', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS end identifier metadata', route, 'Legacy' if legacy else 'Auto', len(end_cases))
                        query = ('SELECT CASE end WHEN ? THEN CASE total WHEN ? THEN end ELSE 42 END '
                                 'WHEN ? THEN 43 ELSE 44 END FROM endings ORDER BY end')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, price, integer)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, want in [((41, 82, 40), 41), ((41, 83, 40), 42),
                                           ((40, 82, 41), 43), ((40, 82, 39), 44)]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(length.value == 4 and actual.value == want, f'End identifier got {actual.value}')
                            require(fetch(stmt) == 100, 'Extra end identifier row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS end identifier execution', route, '41 42 43 44')
                        conditional_cases = [
                            ('SELECT iif(qty=?, ?, ?) FROM prices', (integer, fallback, fallback)),
                            ('SELECT if(id=?, ?) FROM prices', (label, fallback)),
                            ('SELECT IIF(?<cost,1,0) FROM prices', (price,)),
                            ('SELECT if(qty=?, ?, id=?, ?, cost=?, ?, ?) FROM prices',
                             (integer, fallback, label, fallback, price, fallback, fallback)),
                            ('SELECT iif(qty=?,1,cost=?,2) FROM prices', (integer, price)),
                            ('SELECT iif(qty=? AND cost>? OR id LIKE ?,1,0) FROM prices', (integer, price, label)),
                            ('SELECT if(cost BETWEEN ? AND ?,1,0) FROM prices', (price, price)),
                            ('SELECT iif(id IN ((?),?,?),1,0) FROM prices', (label,) * 3),
                            ('SELECT iif((qty,cost) IN (VALUES (?,?),(?,?)),?,?) FROM prices',
                             (integer, price) * 2 + (fallback, fallback)),
                            ('SELECT if(((id) COLLATE NOCASE)=(?),?,?) FROM prices', (label, fallback, fallback)),
                            ('SELECT iif(qty=?,if(id=?,?,?),iif(cost=?,1,0)) FROM prices',
                             (integer, label, fallback, fallback, price)),
                            ('SELECT if(qty=?,coalesce(?,?),cost=?,abs(?),?) FROM prices',
                             (integer, fallback, fallback, price, fallback, fallback)),
                            ('SELECT iif(CASE WHEN qty=? THEN 1 ELSE 0 END AND cost=?,1,0) FROM prices', (integer, price)),
                            ('SELECT CASE WHEN id=? THEN if(qty=?,1,2) ELSE 3 END FROM prices', (label, integer)),
                            ('SELECT if(p.id=?,c.total,c.id=?,0,?) FROM prices p JOIN copies c ON c.total=?',
                             (label, integer, fallback, price)),
                            ('SELECT iif(qty=?,1,0) FROM price_view', (vi,)),
                            ('WITH x AS (SELECT cost FROM prices) SELECT if(cost=?,1,0) FROM x', (vp,)),
                            ('UPDATE copies SET total=iif(id=?, ?,total) WHERE code=?', (integer, vp, label)),
                            ('UPDATE copies AS c SET total=if(qty=?, ?, c.total) FROM prices WHERE c.id=?',
                             (integer, vp, integer)),
                            ('INSERT INTO copies SELECT ?,iif(qty=?, ?,id),? FROM prices', (integer, integer, vl, price)),
                            ('SELECT if(qty+1=?, ?, id=?||?, ?, ?) FROM prices', (fallback,) * 5),
                            ('SELECT iif(?,qty=?,cost=?) FROM prices', (fallback, integer, price)),
                            ('SELECT if(?,CAST(? AS INTEGER),?) FROM prices', (fallback, vi, vi)),
                            ('SELECT iif(id=?,1,qty=?) FROM prices WHERE cost=? LIMIT ?', (label, integer, price, page))]
                        for idx, (query, types) in enumerate(conditional_cases):
                            log('Conditional function case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS conditional metadata', route, 'Legacy' if legacy else 'Auto', len(conditional_cases))
                        query = ('SELECT iif(id=?, ?, total=?, ?, 53), if(total BETWEEN ? AND ?,54,55) '
                                 'FROM copies WHERE id=?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, fallback, price, fallback, price, price, integer)
                        values = [I() for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, want in [((301, 51, 91, 52, 90, 92, 301), (51, 54)),
                                           ((301, 51, 62, 52, 90, 92, 302), (52, 55)),
                                           ((301, 51, 63, 52, 60, 64, 302), (53, 54))]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number, result in enumerate(want, 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == result,
                                        f'Conditional column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra conditional row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS conditional execution', route, '51 54, 52 55, 53 54')
                        comparison_cases = [
                            ('SELECT nullif(qty,?) FROM prices', (integer,)),
                            ('SELECT nullif(?,cost) FROM prices', (price,)),
                            ('SELECT NULLIF((p.id COLLATE NOCASE),((?))) FROM prices p', (label,)),
                            ('SELECT nullif((? COLLATE BINARY),((qty))) FROM prices', (integer,)),
                            ('SELECT like(?,id),glob(?,id) FROM prices', (label, label)),
                            ("SELECT LIKE(?,p.id,'!'),glob((?),p.id) FROM prices p", (label, label)),
                            ('SELECT like(?,id,?) FROM prices', (label, fallback)),
                            ('SELECT like((?),id COLLATE NOCASE,(?)) FROM prices', (label, fallback)),
                            ('SELECT like(id,?),glob(id,?) FROM prices', (fallback, fallback)),
                            ('SELECT like(?,upper(id)),glob(?,id||?) FROM prices', (fallback,) * 3),
                            ('SELECT nullif(?,?),nullif(qty+1,?),nullif(cost,?+1) FROM prices', (fallback,) * 4),
                            ('SELECT nullif(abs(?),qty),nullif(?,cost+?) FROM prices', (fallback,) * 3),
                            ('SELECT nullif(qty,CAST(? AS DECIMAL(10,2))),nullif(CAST(? AS INTEGER),id) FROM prices',
                             (vp, vi)),
                            ('SELECT coalesce(nullif(qty,?),?),ifnull(nullif(?,cost),?) FROM prices',
                             (integer, vi, price, fallback)),
                            ('SELECT iif(like(?,id),nullif(qty,?),nullif(?,cost)) FROM prices', (label, integer, price)),
                            ('SELECT CASE WHEN glob(?,id) THEN nullif(cost,?) END FROM prices', (label, price)),
                            ('SELECT nullif(p.id,?),nullif(?,c.id) FROM prices p JOIN copies c ON c.total=?',
                             (label, integer, price)),
                            ('SELECT nullif(qty,?),nullif(?,cost) FROM price_view', (vi, vp)),
                            ('WITH x AS (SELECT id,qty FROM prices) SELECT like(?,id),nullif(qty,?) FROM x', (vl, vi)),
                            ('SELECT glob(?,[item name]),nullif(?,id) FROM [other db].[p q]', (label, integer)),
                            ('SELECT id FROM prices WHERE like(?,id) AND qty=? ORDER BY nullif(cost,?) LIMIT ?',
                             (label, integer, price, page)),
                            ('UPDATE copies SET total=nullif(total,?) WHERE glob(?,code)', (price, label)),
                            ('UPDATE copies AS c SET total=nullif(qty,?) FROM prices p WHERE like(?,p.id) AND c.id=?',
                             (integer, label, integer)),
                            ('INSERT INTO copies SELECT ?,nullif(id,?),nullif(?,cost) FROM prices WHERE qty=?',
                             (integer, label, price, integer)),
                            ('DELETE FROM copies WHERE like(?,code) AND nullif(id,?) IS NULL', (label, integer)),
                            ('SELECT nullif(?,1),like(?,?),glob(?,?)', (fallback,) * 5)]
                        for idx, (query, types) in enumerate(comparison_cases):
                            log('Comparison function case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS comparison metadata', route, 'Legacy' if legacy else 'Auto', len(comparison_cases))
                        query = ("SELECT coalesce(nullif(qty,?),-1),coalesce(nullif(?,qty),-2),"
                                 "like(?,id,'!'),glob(?,id) FROM prices WHERE id='a_b'")
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, integer, label, label)
                        patterns = [C.create_string_buffer(16) for _ in range(2)]
                        sizes = [L(), L()]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            if number <= 2:
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                                check(number, vi)
                            else:
                                ok(bind, stmt, number, 1, 1, 12, 15, 0, patterns[number-3], 16, C.byref(sizes[number-3]))
                                check(number, (12, 15, 0, 2))
                        for qty, pat, mask, want in [(53, b'a!_b', b'a?b', (-1, -2, 1, 1)),
                                                     (54, b'axb', b'a*x', (53, 54, 0, 0)),
                                                     (55, b'a%', b'A*', (53, 55, 1, 0))]:
                            values[0].value = values[1].value = qty
                            for buf, size, raw in zip(patterns, sizes, (pat, mask)):
                                buf.value, size.value = raw, len(raw)
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number, result in enumerate(want, 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == result,
                                        f'Comparison column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra comparison row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS comparison execution', route, '-1 -2 1 1, 53 54 0 0, 53 55 1 0')
                        returning_cases = [
                            ('UPDATE copies SET total=? WHERE id=? RETURNING id=?,total=?', (price, integer, integer, price)),
                            ('DELETE FROM copies WHERE id=? RETURNING ?=code AS matched', (integer, label)),
                            ('INSERT INTO copies VALUES(?,?,?) RETURNING nullif(id,?),nullif(?,code)',
                             (integer, label, price, integer, label)),
                            ('REPLACE INTO copies(id,total) VALUES(?,?) RETURNING CASE id WHEN ? THEN ? END',
                             (integer, price, integer, fallback)),
                            ('INSERT INTO copies SELECT ?,id,cost FROM prices WHERE id=? RETURNING id=?',
                             (integer, label, integer)),
                            ('INSERT INTO copies SELECT ?,?,? RETURNING code LIKE ?',
                             (integer, label, price, label)),
                            ('INSERT INTO copies SELECT ?,?,? UNION ALL SELECT ?,?,? RETURNING total BETWEEN ? AND ?',
                             (integer, label, price) * 2 + (price, price)),
                            ('INSERT INTO copies VALUES(?,?,?) ON CONFLICT DO NOTHING RETURNING glob(?,code)',
                             (integer, label, price, label)),
                            ('UPDATE copies AS c SET total=? FROM prices p WHERE p.id=? RETURNING id=?',
                             (price, label, integer)),
                            ('UPDATE copies SET total=? FROM prices WHERE copies.id=? RETURNING id IN (?,?)',
                             (price, integer, integer, integer)),
                            ('DELETE FROM copies RETURNING (id,total)=(?,?)', (integer, price)),
                            ('DELETE FROM copies RETURNING (id,code) IN (VALUES (?,?),(?,?))', (integer, label) * 2),
                            ('UPDATE copies SET code=? RETURNING CASE WHEN total>? AND id=? THEN ? ELSE ? END',
                             (label, price, integer, fallback, fallback)),
                            ('UPDATE copies SET total=? RETURNING iif(code=?, ?,id=?, ?,?)',
                             (price, label, fallback, integer, fallback, fallback)),
                            ('UPDATE copies SET total=? RETURNING like(?,code,?),glob(?,code)', (price, label, fallback, label)),
                            ('DELETE FROM copies RETURNING copies.id=(?),code COLLATE NOCASE LIKE ?', (integer, label)),
                            ('DELETE FROM copies RETURNING *,?,?,CAST(? AS INTEGER)', (fallback, fallback, vi)),
                            ('DELETE FROM copies RETURNING id+?,? AS id,total+? AS total', (fallback,) * 3),
                            ('UPDATE copies SET total=? RETURNING total=?+1,code=?||?', (price,) + (fallback,) * 3),
                            ('DELETE FROM copies RETURNING nullif(id+1,?),coalesce(?,total)', (fallback, price)),
                            ('DELETE FROM copies RETURNING (SELECT qty FROM prices WHERE id=?),id=?', (label, integer)),
                            ('DELETE FROM copies RETURNING (SELECT 1 WHERE copies.total=?),code=?', (price, label)),
                            ('WITH x AS (SELECT qty FROM prices WHERE cost=?) DELETE FROM copies WHERE id IN '
                             '(SELECT qty FROM x) RETURNING nullif(id,?)', (price, integer)),
                            ('UPDATE copies SET total=? RETURNING CAST(? AS INTEGER),?,id=? AS same_id',
                             (price, vi, fallback, integer))]
                        for idx, (query, types) in enumerate(returning_cases):
                            log('Returning case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS returning metadata', route, 'Legacy' if legacy else 'Auto', len(returning_cases))
                        query = ('UPDATE copies SET total=? WHERE id=? RETURNING id=? AS same_id, '
                                 'coalesce(nullif(total,?),-1),CASE WHEN total>? THEN 1 ELSE 0 END')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, integer, integer, price, price)
                        values = [I() for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, want in [((72, 301, 301, 72, 70), (1, -1, 1)),
                                           ((91, 301, 302, 72, 95), (0, 91, 0))]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number, result in enumerate(want, 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == result,
                                        f'RETURNING column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra RETURNING row')
                            ok(free_st, stmt, 0)
                            sql(db, 'SELECT total FROM copies WHERE id=301', args[0])
                            sql(db, 'SELECT total FROM copies WHERE id=302', 62)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS returning execution', route, '1 -1 1, 0 91 0 unchanged 62')
                        projection_cases = [
                            ('SELECT 1 AND id=? FROM prices', (label,)),
                            ('SELECT 1 AND id=? FROM copies', (integer,)),
                            ('SELECT 1 AND id+1=? FROM copies', (fallback,)),
                            ('SELECT count(*) FILTER(WHERE qty=?), 1 AND id+1=? FROM prices', (integer, fallback)),
                            ('SELECT qty=?,cost>? FROM prices', (integer, price)),
                            ('SELECT ?=id AS matched,?<=qty AS available FROM prices', (label, integer)),
                            ('SELECT DISTINCT ((qty)=(?)) AS flag FROM prices', (integer,)),
                            ('SELECT ALL p.id COLLATE NOCASE LIKE ?,p.cost BETWEEN ? AND ? FROM prices p',
                             (label, price, price)),
                            ('SELECT qty IS DISTINCT FROM ?,? IS NOT DISTINCT FROM id FROM prices', (integer, label)),
                            ('SELECT id NOT IN ((?),?),cost=? FROM prices WHERE qty=?', (label, label, price, integer)),
                            ('SELECT (id,qty)=(?,?),cost<>? AS x FROM prices', (label, integer, price)),
                            ('SELECT (qty,cost) IN (VALUES (?,?),(?,?)) FROM prices', (integer, price) * 2),
                            ('SELECT id GLOB ? AND qty>? OR cost=? AS flag FROM prices', (label, integer, price)),
                            ('SELECT *,qty=?,? AS extra FROM prices', (integer, fallback)),
                            ('SELECT p.*,p.id=?,c.id=? FROM prices p JOIN copies c ON c.total=?', (label, integer, price)),
                            ('SELECT qty=?,cost=? FROM price_view', (vi, vp)),
                            ('WITH x AS (SELECT qty,id FROM prices WHERE cost=?) SELECT id=?,qty=? FROM x',
                             (price, vl, vi)),
                            ('SELECT [item name]=?,id=? FROM [other db].[p q]', (label, integer)),
                            ('SELECT id=? FROM copies UNION ALL SELECT id=? FROM prices LIMIT ?', (integer, label, page)),
                            ('SELECT (SELECT id=? FROM prices WHERE qty=?),id=? FROM copies', (label, integer, integer)),
                            ('SELECT (SELECT c.id=?),c.total=? FROM copies c', (integer, price)),
                            ('INSERT INTO copies SELECT ?,id=?,cost=? FROM prices WHERE qty=?',
                             (integer, label, price, integer)),
                            ('INSERT INTO copies SELECT id=? AS flag,?,? FROM prices RETURNING id=?',
                             (label, label, price, integer)),
                            ('SELECT qty+1=?,id=?||?,cost=? FROM prices', (fallback, fallback, fallback, price)),
                            ('SELECT ?,? AS id,qty+? FROM prices', (fallback,) * 3),
                            ('SELECT ?=?,qty=CAST(? AS DECIMAL(10,2)),id=? FROM prices', (fallback, fallback, vp, label)),
                            ('SELECT CASE WHEN qty=? THEN ? END,cost=? FROM prices', (integer, fallback, price)),
                            ('SELECT id=? AS code,total>? AS id FROM copies WHERE id=? LIMIT ?',
                             (integer, price, integer, page))]
                        for idx, (query, types) in enumerate(projection_cases):
                            log('Projection case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS projection metadata', route, 'Legacy' if legacy else 'Auto', len(projection_cases))
                        query = ('SELECT id=? AS same_id, total BETWEEN ? AND ? AS in_range, ?<total AS above '
                                 'FROM copies WHERE id=?')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (integer, price, price, price, integer)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, want in [((301, 90, 92, 91, 301), (1, 1, 0)),
                                           ((301, 90, 92, 61, 302), (0, 0, 1)),
                                           ((302, 62, 62, 60, 302), (1, 1, 1))]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number, result in enumerate(want, 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == result,
                                        f'Projection column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra projection row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS projection execution', route, '1 1 0, 0 0 1, 1 1 1')
                        ordering_cases = [
                            ('SELECT id FROM copies ORDER BY id=?', (integer,)),
                            ('SELECT id FROM prices ORDER BY id=? DESC,qty>? ASC', (label, integer)),
                            ('SELECT id FROM copies ORDER BY ?<total DESC NULLS LAST,id=? NULLS FIRST', (price, integer)),
                            ('SELECT id FROM prices ORDER BY ((qty)=(?)) ASC NULLS FIRST LIMIT ? OFFSET ?',
                             (integer, page, page)),
                            ('SELECT id FROM prices WHERE qty=? ORDER BY id LIKE ? DESC,cost BETWEEN ? AND ?',
                             (integer, label, price, price)),
                            ('SELECT id FROM prices ORDER BY (id,qty) IN (VALUES (?,?),(?,?)) DESC', (label, integer) * 2),
                            ('SELECT id FROM prices ORDER BY 1 AND id=?', (label,)),
                            ('SELECT id FROM prices ORDER BY 1 AND id+1=?', (fallback,)),
                            ('SELECT count(*) FROM copies GROUP BY id=?', (integer,)),
                            ('SELECT count(*) FROM prices GROUP BY qty>?,id GLOB ? HAVING cost>? ORDER BY id=?',
                             (integer, label, price, label)),
                            ('SELECT count(*) FROM copies GROUP BY (total BETWEEN ? AND ?) ORDER BY count(*)>? LIMIT ?',
                             (price, price, offset_type, page)),
                            ('SELECT p.id FROM prices p JOIN copies c ON c.total=? ORDER BY p.id=?,c.id=?',
                             (price, label, integer)),
                            ('SELECT qty FROM price_view GROUP BY qty=? ORDER BY cost>? DESC', (vi, vp)),
                            ('WITH x AS (SELECT qty,id FROM prices) SELECT id FROM x ORDER BY qty=?,id=?', (vi, vl)),
                            ('SELECT id FROM copies ORDER BY (SELECT qty FROM prices WHERE cost=?),id=?', (price, integer)),
                            ('SELECT id FROM copies ORDER BY CASE WHEN total=? THEN ? END,id=?', (price, fallback, integer)),
                            ('SELECT id FROM prices ORDER BY qty+1=?,? DESC,cost>?+1', (fallback,) * 3),
                            ('SELECT id AS flag FROM copies ORDER BY flag=?', (integer,)),
                            ('SELECT row_number() OVER (ORDER BY id=? DESC,total>?) FROM copies', (integer, price)),
                            ('SELECT count(*) OVER (PARTITION BY qty>? ORDER BY id=? ROWS ? PRECEDING) FROM prices',
                             (integer, label, page)),
                            ('SELECT sum(total) OVER w FROM copies WINDOW w AS (PARTITION BY id=? ORDER BY total>? '
                             'GROUPS BETWEEN ? PRECEDING AND CURRENT ROW) ORDER BY id=?', (integer, price, page, integer)),
                            ('SELECT count(*) OVER (PARTITION BY id IN (?,?)) FROM prices', (label, label)),
                            ('SELECT group_concat(id ORDER BY qty=? DESC) FROM prices', (integer,)),
                            ('INSERT INTO copies SELECT ?,id,cost FROM prices ORDER BY id=? DESC LIMIT ? RETURNING id=?',
                             (integer, label, page, integer))]
                        for idx, (query, types) in enumerate(ordering_cases):
                            log('Ordering case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS ordering metadata', route, 'Legacy' if legacy else 'Auto', len(ordering_cases))
                        query = ('SELECT id,count(*) OVER (PARTITION BY total>?),row_number() OVER (ORDER BY id=? DESC) '
                                 'FROM copies WHERE id IN (301,302) ORDER BY id=? DESC')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, integer, integer)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, rows in [((70, 302, 301), [(301, 1, 2), (302, 1, 1)]),
                                           ((50, 302, 302), [(302, 2, 1), (301, 2, 2)])]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            for row in rows:
                                ok(fetch, stmt)
                                for number, result in enumerate(row, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == result,
                                            f'Ordering column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra ordering row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS ordering execution', route, '301 302 then 302 301 partitions 1 2')
                        query = ('SELECT min(id),count(*) FROM copies WHERE id IN (301,302) '
                                 'GROUP BY total>? ORDER BY min(id)')
                        ok(prepare, stmt, wide(query), -3)
                        check(1, fallback if legacy else price)
                        ok(bind, stmt, 1, 1, 4, 4, 10, 0, C.byref(values[0]), 4, C.byref(length))
                        check(1, vi)
                        for threshold, groups in [(70, [(301, 1), (302, 1)]), (50, [(301, 2)])]:
                            values[0].value = threshold
                            ok(fn('SQLExecute', P), stmt)
                            for group in groups:
                                ok(fetch, stmt)
                                for number, result in enumerate(group, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == result,
                                            f'Group column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra group')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        check(1, fallback if legacy else price)
                        log('PASS grouping execution', route, 'two groups of 1 then one group of 2')
                        alias_cases = [
                            ('SELECT qty AS units FROM prices WHERE units=?', (integer,)),
                            ('SELECT cost amount FROM prices WHERE ?<amount', (price,)),
                            ('SELECT p.id AS [part name] FROM prices p WHERE [part name] LIKE ?', (label,)),
                            ('SELECT ((qty)) AS n FROM prices WHERE N BETWEEN ? AND ?', (integer, integer)),
                            ('SELECT id COLLATE NOCASE AS part FROM prices WHERE part IN (?,?)', (label, label)),
                            ('SELECT DISTINCT id AS part FROM prices ORDER BY part=? DESC', (label,)),
                            ('SELECT qty AS n,count(*) FROM prices GROUP BY n HAVING n>? ORDER BY n=?', (integer, integer)),
                            ('SELECT qty AS n,cost AS v FROM prices WHERE (n,v)=(?,?)', (integer, price)),
                            ('SELECT id AS qty FROM prices WHERE qty=?', (integer,)),
                            ('SELECT total AS id FROM copies ORDER BY id=?', (integer,)),
                            ('SELECT qty+1 AS units FROM prices WHERE units=?', (fallback,)),
                            ('SELECT count(*) AS hits FROM prices HAVING hits>?', (offset_type,)),
                            ('SELECT qty AS n,cost AS n FROM prices WHERE n=?', (fallback,)),
                            ('SELECT qty+1 AS n,cost AS n FROM prices WHERE n=?', (fallback,)),
                            ('SELECT p.id AS part,c.id AS num FROM prices p JOIN copies c ON p.qty=c.id '
                             'WHERE part=? AND num=?', (label, integer)),
                            ('SELECT p.cost AS code FROM prices p JOIN copies c ON p.qty=c.id WHERE code=?', (label,)),
                            ('SELECT qty AS n FROM price_view WHERE n=?', (vi,)),
                            ('WITH x AS (SELECT qty FROM prices) SELECT qty AS n FROM x WHERE n=?', (vi,)),
                            ('SELECT id AS num FROM (SELECT id FROM copies) d WHERE num=?', (vi,)),
                            ('SELECT [item name] AS part FROM [other db].[p q] WHERE part=?', (label,)),
                            ('SELECT id AS k FROM prices WHERE k=? UNION ALL SELECT id AS k FROM copies WHERE k=?',
                             (label, integer)),
                            ('SELECT qty AS n FROM prices WHERE n=? AND cost=? LIMIT ?', (integer, price, page)),
                            ('INSERT INTO copies SELECT qty AS n,id,cost FROM prices WHERE n=? RETURNING id=?',
                             (integer, integer)),
                            ('SELECT id AS k FROM copies WHERE k+1=? OR k=?', (fallback, integer))]
                        for idx, (query, types) in enumerate(alias_cases):
                            log('Alias case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS alias metadata', route, 'Legacy' if legacy else 'Auto', len(alias_cases))
                        query = ('SELECT id AS num,total AS amount FROM copies WHERE amount>=? '
                                 'AND num IN (301,302) ORDER BY num=? DESC')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (price, integer)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, rows in [((60, 302), [(302, 62), (301, 91)]), ((70, 301), [(301, 91)]), ((92, 301), [])]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            for row in rows:
                                ok(fetch, stmt)
                                for number, result in enumerate(row, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == result,
                                            f'Alias column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra alias row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS alias execution', route, '302 301 then 301 then empty')
                        sql(db, 'SELECT count(*) FROM copies WHERE id IN (301,302) AND EXISTS '
                                '(SELECT qty AS total FROM prices WHERE total=19)', 2)
                        sql(db, 'SELECT count(*) FROM copies WHERE id IN (301,302) AND EXISTS '
                                '(SELECT qty total FROM prices WHERE total=91)', 0)
                        sql(db, 'SELECT total AS id FROM copies WHERE id IN (301,302) ORDER BY id=302 DESC LIMIT 1', 62)
                        sql(db, 'SELECT total AS id FROM copies WHERE id=301', 91)
                        log('PASS alias precedence', route, '2 0 62 91')
                        cast_comparisons = [
                            ('SELECT * FROM prices WHERE CAST(cost AS INTEGER)=?', (vi,)),
                            ('SELECT * FROM prices WHERE ?<=CAST(qty AS DECIMAL(10,2))', (vp,)),
                            ('SELECT * FROM prices WHERE ((CAST(qty AS VARCHAR(40))) COLLATE NOCASE) LIKE (?)', (vl,)),
                            ('SELECT * FROM prices WHERE CAST(qty AS DECIMAL(10,2)) BETWEEN (?) AND ?', (vp, vp)),
                            ('SELECT * FROM prices WHERE CAST(id AS INTEGER) NOT IN (?,((?)),?)', (vi,) * 3),
                            ('SELECT * FROM prices WHERE CAST(qty AS VARCHAR(40)) IS NOT DISTINCT FROM ?', (vl,)),
                            ('SELECT * FROM prices WHERE (CAST(id AS INTEGER),cost)=(?,?)', (vi, price)),
                            ('SELECT * FROM prices WHERE (?,?)=(qty,CAST(cost AS VARCHAR(40)))', (integer, vl)),
                            ('SELECT * FROM prices WHERE (CAST(cost AS INTEGER),id) IN (VALUES (?,?),(?,?))',
                             (vi, label) * 2),
                            ('SELECT CAST(qty AS DECIMAL(10,2))=? AS matched,?=CAST(cost AS INTEGER) FROM prices', (vp, vi)),
                            ('SELECT CAST(cost AS INTEGER) AS units FROM prices WHERE units=?', (vi,)),
                            ('SELECT CAST(qty AS DECIMAL(10,2)) amount FROM prices ORDER BY amount>? DESC', (vp,)),
                            ('SELECT CAST(cost AS INTEGER) AS id FROM prices WHERE id=?', (label,)),
                            ('SELECT CAST(qty AS INTEGER) AS n,cost AS n FROM prices WHERE n=?', (fallback,)),
                            ('SELECT CAST(cost AS INTEGER)+1 AS n FROM prices WHERE n=?', (fallback,)),
                            ('SELECT CASE CAST(qty AS VARCHAR(40)) WHEN ? THEN ? WHEN ? THEN 1 END FROM prices',
                             (vl, fallback, vl)),
                            ('SELECT iif(CAST(id AS INTEGER)>?, ?, ?) FROM prices', (vi, fallback, fallback)),
                            ('SELECT nullif(CAST(qty AS DECIMAL(10,2)),?),like(?,CAST(cost AS VARCHAR(40))) FROM prices',
                             (vp, vl)),
                            ('SELECT p.id FROM prices p JOIN copies c ON CAST(p.qty AS VARCHAR(40))=? '
                             'WHERE c.id=? AND CAST(c.total AS INTEGER)>?', (vl, integer, vi)),
                            ('SELECT id FROM copies WHERE EXISTS (SELECT 1 FROM prices WHERE CAST(qty AS DECIMAL(10,2))=?)',
                             (vp,)),
                            ('SELECT CAST(qty AS INTEGER)=? FROM prices UNION ALL SELECT CAST(id AS VARCHAR(40))=? FROM copies',
                             (vi, vl)),
                            ('INSERT INTO copies SELECT ?,id,cost FROM prices WHERE CAST(qty AS DECIMAL(10,2))>?',
                             (integer, vp)),
                            ('UPDATE copies SET total=? WHERE CAST(id AS VARCHAR(40))=? RETURNING CAST(total AS INTEGER)=?',
                             (price, vl, vi)),
                            ('DELETE FROM copies WHERE ?=CAST(total AS INTEGER) RETURNING nullif(CAST(id AS DECIMAL(10,2)),?)',
                             (vi, vp)),
                            ('SELECT CAST(CAST(? AS INTEGER) AS DECIMAL(10,2))=?', (vi, vp)),
                            ('SELECT CAST(coalesce(?,qty) AS INTEGER)=? FROM prices', (integer, vi)),
                            ('SELECT CAST(qty+? AS INTEGER)=? FROM prices', (fallback, vi)),
                            ('SELECT CAST(qty AS INTEGER)=CAST(? AS DECIMAL(10,2)) FROM prices', (vp,)),
                            ('SELECT CAST(qty AS INTEGER)+1=?,?=CAST(cost AS INTEGER)+1 FROM prices', (fallback, fallback)),
                            ('SELECT CAST(qty AS INTEGER) IN (?,abs(?)) FROM prices', (vi, fallback)),
                            ('SELECT CAST(qty AS DECIMAL(39,2))=?,CAST(qty AS DECIMAL(3,5))=? FROM prices', (fallback,) * 2),
                            ('SELECT CAST(qty AS DECIMAL(10,0002))=?,CAST(qty AS VARCHAR(00040))=? FROM prices', (vp, vl))]
                        for idx, (query, types) in enumerate(cast_comparisons):
                            log('Cast comparison case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS cast comparison metadata', route, 'Legacy' if legacy else 'Auto', len(cast_comparisons))
                        query = ('SELECT CAST(id AS INTEGER) AS num, CAST(total AS INTEGER)=?, '
                                 '?<CAST(id AS DECIMAL(10,2)) FROM copies WHERE num BETWEEN ? AND ? ORDER BY num')
                        ok(prepare, stmt, wide(query), -3)
                        expected = (vi, vp, vi, vi)
                        values = [I() for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for args, rows in [((91, 301, 301, 302), [(301, 1, 0), (302, 0, 1)]),
                                           ((62, 302, 302, 302), [(302, 1, 0)]),
                                           ((73, 303, 303, 304), [(303, 1, 0), (304, 0, 1)]),
                                           ((91, 301, 304, 303), [])]:
                            for value, arg in zip(values, args):
                                value.value = arg
                            ok(fn('SQLExecute', P), stmt)
                            for row in rows:
                                ok(fetch, stmt)
                                for number, result in enumerate(row, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == result,
                                            f'Cast comparison column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, f'Extra cast comparison row for {args}')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS cast comparison execution', route, '301 302 then 302 then 303 304 then empty')
                        count_cases = [
                            ('SELECT count(*)>? FROM prices', (offset_type,)),
                            ('SELECT ?<=count(id) FROM prices', (offset_type,)),
                            ('SELECT count(DISTINCT qty) BETWEEN ? AND ? FROM prices', (offset_type,) * 2),
                            ('SELECT count(coalesce(code,?)) IN (?,?) FROM copies', (label, offset_type, offset_type)),
                            ('SELECT count(?)=? FROM copies', (fallback, offset_type)),
                            ('SELECT count(*) AS n FROM copies HAVING n>?', (offset_type,)),
                            ('SELECT count(*) n FROM copies ORDER BY n=?', (offset_type,)),
                            ('SELECT count(*) AS id FROM copies GROUP BY id HAVING id=?', (integer,)),
                            ('SELECT count(*) FILTER (WHERE qty=?)>? FROM prices', (integer, offset_type)),
                            ('SELECT count(*) FILTER (WHERE cost>?) AS n FROM prices HAVING n=?', (price, offset_type)),
                            ('SELECT count(*) OVER ()=? FROM copies', (offset_type,)),
                            ('SELECT count(*) FILTER (WHERE total>?) OVER (ORDER BY id ROWS ? PRECEDING)>? FROM copies',
                             (price, page, offset_type)),
                            ('SELECT row_number() OVER (ORDER BY id)<=? FROM copies', (offset_type,)),
                            ('SELECT ?<rank() OVER (ORDER BY total) FROM copies', (offset_type,)),
                            ('SELECT dense_rank() OVER w=? FROM prices WINDOW w AS (ORDER BY qty)', (offset_type,)),
                            ('SELECT row_number() OVER w AS n FROM copies WINDOW w AS (ORDER BY id) ORDER BY n=?',
                             (offset_type,)),
                            ('SELECT CASE count(*) WHEN ? THEN ? END FROM copies', (offset_type, fallback)),
                            ('SELECT iif(count(*)>?, ?, ?) FROM prices', (offset_type, fallback, fallback)),
                            ('SELECT count(*)+1=?,?=count(*)*2 FROM copies', (fallback, fallback)),
                            ('SELECT sum(qty)>?,avg(qty)<? FROM prices', (fallback, double_type)),
                            ('SELECT CAST(count(*) AS INTEGER)=?,count(*)=CAST(? AS DECIMAL(10,2)) FROM copies', (vi, vp)),
                            ('SELECT count(*) FROM prices WHERE qty>? HAVING count(*)>? LIMIT ?', (integer, offset_type, page)),
                            ('SELECT id FROM copies WHERE EXISTS (SELECT count(*) FROM prices HAVING count(*)>?)',
                             (offset_type,)),
                            ('SELECT count(*)=? FROM copies UNION ALL SELECT count(*)<? FROM prices', (offset_type,) * 2)]
                        for idx, (query, types) in enumerate(count_cases):
                            log('Count comparison case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS count comparison metadata', route, 'Legacy' if legacy else 'Auto', len(count_cases))
                        query = ('SELECT id,count(*) OVER ()>?,row_number() OVER (ORDER BY id)<=?, '
                                 'rank() OVER w=?,dense_rank() OVER w=? FROM copies WHERE id IN (301,302) '
                                 'WINDOW w AS (ORDER BY total) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        for number in range(1, 5):
                            check(number, fallback if legacy else offset_type)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for threshold, rows in [(1, [(301, 1, 1, 0, 0), (302, 1, 0, 1, 1)]),
                                                (2, [(301, 0, 1, 1, 1), (302, 0, 1, 0, 0)])]:
                            for value in values:
                                value.value = threshold
                            ok(fn('SQLExecute', P), stmt)
                            for row in rows:
                                ok(fetch, stmt)
                                for number, result in enumerate(row, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == result,
                                            f'Count column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra count row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 5):
                            check(number, fallback if legacy else offset_type)
                        log('PASS count comparison execution', route, '301 302 thresholds 1 2')
                        numeric_cases = [
                            ('SELECT avg(qty)>? FROM prices', (double_type,)),
                            ('SELECT ?<=total(qty) FROM prices', (double_type,)),
                            ('SELECT avg(DISTINCT qty) BETWEEN ? AND ? FROM prices', (double_type,) * 2),
                            ('SELECT total(coalesce(qty,?)) IN (?,?) FROM prices', (integer, double_type, double_type)),
                            ('SELECT avg(?)=? FROM copies', (fallback, double_type)),
                            ('SELECT avg(total) AS n FROM copies HAVING n>?', (double_type,)),
                            ('SELECT total(total) n FROM copies ORDER BY n=?', (double_type,)),
                            ('SELECT avg(total) AS id FROM copies GROUP BY id HAVING id=?', (integer,)),
                            ('SELECT total(qty) FILTER (WHERE qty=?)>? FROM prices', (integer, double_type)),
                            ('SELECT avg(qty) FILTER (WHERE cost>?) AS n FROM prices HAVING n=?', (price, double_type)),
                            ('SELECT avg(total) OVER ()=? FROM copies', (double_type,)),
                            ('SELECT total(id) FILTER (WHERE total>?) OVER (ORDER BY id ROWS ? PRECEDING)>? FROM copies',
                             (price, page, double_type)),
                            ('SELECT percent_rank() OVER (ORDER BY id)<=? FROM copies', (double_type,)),
                            ('SELECT ?<cume_dist() OVER (ORDER BY total) FROM copies', (double_type,)),
                            ('SELECT percent_rank() OVER w=? FROM prices WINDOW w AS (ORDER BY qty)', (double_type,)),
                            ('SELECT cume_dist() OVER w AS n FROM copies WINDOW w AS (ORDER BY id) ORDER BY n=?',
                             (double_type,)),
                            ('SELECT CASE avg(qty) WHEN ? THEN ? END FROM prices', (double_type, fallback)),
                            ('SELECT iif(total(qty)>?, ?, ?) FROM prices', (double_type, fallback, fallback)),
                            ('SELECT avg(qty)+1=?,?=total(qty)*2 FROM prices', (fallback, fallback)),
                            ('SELECT min(qty)>?,max(qty)<? FROM prices', (vi, vi)),
                            ('SELECT CAST(avg(id) AS INTEGER)=?,total(id)=CAST(? AS DECIMAL(10,2)) FROM copies', (vi, vp)),
                            ('SELECT ntile(?) OVER (ORDER BY id)=? FROM copies', (page, offset_type)),
                            ('SELECT ntile(coalesce(?,2)) OVER w AS n FROM copies WINDOW w AS (ORDER BY id) ORDER BY n=?',
                             (fallback, offset_type)),
                            ('SELECT avg(id)=? FROM copies UNION ALL SELECT ntile(2) OVER ()<? FROM prices',
                             (double_type, offset_type))]
                        for idx, (query, types) in enumerate(numeric_cases):
                            log('Numeric comparison case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS numeric comparison metadata', route, 'Legacy' if legacy else 'Auto', len(numeric_cases))
                        query = ('SELECT id,avg(id) OVER ()>?,total(id) OVER ()>?,percent_rank() OVER w>?, '
                                 'cume_dist() OVER w>?,ntile(2) OVER w>? FROM copies WHERE id IN (301,302) '
                                 'WINDOW w AS (ORDER BY id) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        thresholds = (C.c_double * 5)()
                        size = L(C.sizeof(C.c_double))
                        for number in range(1, 6):
                            check(number, fallback if legacy else double_type if number < 5 else offset_type)
                            ok(bind, stmt, number, 1, 8, 8, 15, 0, C.byref(thresholds, (number-1)*8), 8, C.byref(size))
                        for limits, rows in [
                                ((301.25, 602.5, 0.5, 0.25, 1), [(301, 1, 1, 0, 1, 0), (302, 1, 1, 1, 1, 1)]),
                                ((301.5, 603, 1, 0.5, 2), [(301, 0, 0, 0, 0, 0), (302, 0, 0, 0, 1, 0)])]:
                            thresholds[:] = limits
                            ok(fn('SQLExecute', P), stmt)
                            for row in rows:
                                ok(fetch, stmt)
                                for number, result in enumerate(row, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == result,
                                            f'Numeric column {number} got {actual.value} expected {result}')
                            require(fetch(stmt) == 100, 'Extra numeric row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 6):
                            check(number, fallback if legacy else double_type if number < 5 else offset_type)
                        log('PASS numeric comparison execution', route, '301 302 fractional and equal thresholds')
                        scalar_cases = [
                            ('SELECT length(code)>? FROM copies', (offset_type,)),
                            ('SELECT ?<=octet_length(code) FROM copies', (offset_type,)),
                            ("SELECT instr(code,'b') BETWEEN ? AND ? FROM copies", (offset_type,) * 2),
                            ('SELECT unicode(coalesce(code,?)) IN (?,?) FROM copies', (label, offset_type, offset_type)),
                            ('SELECT length(?)=?', (fallback, offset_type)),
                            ('SELECT length(code) AS n FROM copies WHERE n>?', (offset_type,)),
                            ('SELECT round(total,?) n FROM copies ORDER BY n=?', (vi, double_type)),
                            ('SELECT length(code) AS id FROM copies WHERE id=?', (integer,)),
                            ('SELECT length(substr(code,?,?))>? FROM copies', (offset_type,) * 3),
                            ('SELECT length(zeroblob(?))=?', (offset_type,) * 2),
                            ('SELECT unicode(char(?))=?', (vi, offset_type)),
                            ('SELECT instr(?,?)>?', (fallback, fallback, offset_type)),
                            ('SELECT changes()=?', (offset_type,)),
                            ('SELECT ?<total_changes()', (offset_type,)),
                            ('SELECT last_insert_rowid()=?', (offset_type,)),
                            ('SELECT random()>?', (offset_type,)),
                            ('SELECT CASE sign(total) WHEN ? THEN ? END FROM copies', (offset_type, fallback)),
                            ('SELECT iif(round(total)>?, ?, ?) FROM copies', (double_type, fallback, fallback)),
                            ('SELECT length(code)+1=?,?=round(total)*2 FROM copies', (fallback, fallback)),
                            ('SELECT abs(total)>?,typeof(id)<? FROM copies', (fallback, fallback)),
                            ('SELECT CAST(length(code) AS INTEGER)=?,round(id)=CAST(? AS DECIMAL(10,2)) FROM copies',
                             (vi, vp)),
                            ("SELECT julianday('2000-01-01')>?", (double_type,)),
                            ('SELECT julianday(?)=?', (fallback, double_type)),
                            ('SELECT length(code)=? FROM copies UNION ALL SELECT round(qty)<? FROM prices',
                             (offset_type, double_type)),
                            ('SELECT unixepoch(?)=?,coalesce(length(?),0)=?', (fallback,) * 4),
                            ("SELECT length('?)') /* ) */ = ?, instr('a,b',',')=?", (offset_type,) * 2),
                            ('SELECT * FROM copies WHERE length(code)>? AND total>? LIMIT ?', (offset_type, price, page)),
                            ('SELECT (length(code),round(total))=(?,?) FROM copies', (offset_type, double_type))]
                        for idx, (query, types) in enumerate(scalar_cases):
                            log('Scalar comparison case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS scalar comparison metadata', route, 'Legacy' if legacy else 'Auto', len(scalar_cases))
                        query = ("SELECT length('AЖ中')=?,octet_length('AЖ中')=?,instr('AЖ中','中')=?,"
                                 "unicode('Ж')=?,round(12.75,0)=?,julianday('2000-01-01 12:00')=?")
                        ok(prepare, stmt, wide(query), -3)
                        expected = (offset_type,) * 4 + (double_type,) * 2
                        values = [I() for _ in expected]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            check(number, vi)
                        for delta in (0, 1):
                            for value, arg in zip(values, (3, 6, 3, 1046, 13, 2451545)):
                                value.value = arg + delta
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number in range(1, 7):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == 1-delta,
                                        f'Scalar comparison {number} got {actual.value} for delta {delta}')
                            require(fetch(stmt) == 100, 'Extra scalar comparison row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS scalar comparison execution', route, 'six matches then none')
                        binary_type = (-4, 65536, 0, 2)
                        binary_cases = [
                            ('SELECT zeroblob(?)=?', (offset_type, binary_type)),
                            ('SELECT ?<>randomblob(?)', (binary_type, offset_type)),
                            ('SELECT unhex(?) BETWEEN ? AND ?', (fallback, binary_type, binary_type)),
                            ("SELECT unhex('41-00-42','-') IN (?,?)", (binary_type,) * 2),
                            ('SELECT zeroblob(id) AS b FROM copies WHERE b=?', (binary_type,)),
                            ('SELECT unhex(code) b FROM copies ORDER BY b=?', (binary_type,)),
                            ('SELECT zeroblob(1) AS id FROM copies WHERE id=?', (integer,)),
                            ('SELECT length(zeroblob(?))=?', (offset_type,) * 2),
                            ('SELECT CAST(zeroblob(3) AS INTEGER)=?,unhex(?)=CAST(? AS DECIMAL(10,2))',
                             (vi, fallback, vp)),
                            ('SELECT (zeroblob(1),round(total))=(?,?) FROM copies', (binary_type, double_type)),
                            ('SELECT CASE zeroblob(1) WHEN ? THEN ? END', (binary_type, fallback)),
                            ('SELECT zeroblob(1)=? UNION ALL SELECT unhex(?)=?', (binary_type, fallback, binary_type)),
                            ('SELECT jsonb(?)=?', (fallback, binary_type)),
                            ('SELECT ?=jsonb_array(1,2)', (binary_type,)),
                            ("SELECT jsonb_object('a',?)=?", (fallback, binary_type)),
                            ("SELECT jsonb_set('[]','$[0]',1)=?", (binary_type,)),
                            ("SELECT jsonb_insert('[]','$[0]',1)=?", (binary_type,)),
                            ("SELECT jsonb_replace('[1]','$[0]',2)=?", (binary_type,)),
                            ("SELECT jsonb_remove('[1]','$[0]')=?", (binary_type,)),
                            ("SELECT jsonb_patch('{}','{}')=?", (binary_type,)),
                            ('SELECT jsonb_group_array(id)=? FROM copies', (binary_type,)),
                            ('SELECT jsonb_group_object(id,total) FILTER (WHERE id>?)=? FROM copies',
                             (integer, binary_type)),
                            ('SELECT jsonb_group_array(id) OVER (ORDER BY id ROWS ? PRECEDING)=? FROM copies',
                             (page, binary_type)),
                            ("SELECT jsonb_extract('[1]','$[0]')=?,hex(zeroblob(1))=?", (fallback, fallback)),
                            ("SELECT substr(zeroblob(3),1)=?,coalesce(unhex('00'),1)=?", (fallback, fallback)),
                            ("SELECT zeroblob(1)||zeroblob(2)=?,unhex('FF')+1=?", (fallback, fallback))]
                        for idx, (query, types) in enumerate(binary_cases):
                            log('Binary comparison case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS binary comparison metadata', route, 'Legacy' if legacy else 'Auto', len(binary_cases))
                        ok(prepare, stmt, wide("SELECT unhex('410042')=?,zeroblob(0)=?,?=zeroblob(3)"), -3)
                        buffers = [C.create_string_buffer(3) for _ in range(3)]
                        lengths = [L(3), L(0), L(3)]
                        for number, buf in enumerate(buffers, 1):
                            check(number, fallback if legacy else binary_type)
                            ok(bind, stmt, number, 1, -2, -3, 3, 0, buf, 3, C.byref(lengths[number-1]))
                            check(number, (-3, 3, 0, 2))
                        for match in (1, 0):
                            buffers[0].raw = b'A\x00B' if match else b'A\x00C'
                            lengths[1].value = 0 if match else 1
                            buffers[2].raw = bytes((0, 0, 1-match))
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number in range(1, 4):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == match,
                                        f'Binary comparison {number} got {actual.value} expected {match}')
                            require(fetch(stmt) == 100, 'Extra binary comparison row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 4):
                            check(number, fallback if legacy else binary_type)
                        log('PASS binary comparison execution', route, 'three matches then none')
                        function_cases = [
                            ('SELECT json_array_length(?)=?', (fallback, offset_type)),
                            ("SELECT ?<json_array_length('[1,2]','$')", (offset_type,)),
                            ('SELECT json_valid(?,?)=?', (fallback, vi, offset_type)),
                            ("SELECT json_error_position('{') BETWEEN ? AND ?", (offset_type,) * 2),
                            ('SELECT like(?,id)=? FROM prices', (label, offset_type)),
                            ('SELECT ?=glob(?,code) FROM copies', (offset_type, label)),
                            ("SELECT sqlite_compileoption_used('ENABLE_MATH_FUNCTIONS')=?", (offset_type,)),
                            ('SELECT json_valid(code) AS v FROM copies WHERE v=?', (offset_type,)),
                            ("SELECT json_extract('[1]','$[0]')=?,json_type('1')=?", (fallback, fallback)),
                            ('SELECT json_valid(code)+1=?,?=glob(?,code)*2 FROM copies', (fallback, fallback, label)),
                            ('SELECT CAST(json_valid(code) AS INTEGER)=? FROM copies', (vi,)),
                            ('SELECT json_array_length(code)=? FROM copies UNION ALL SELECT like(?,id)=? FROM prices',
                             (offset_type, label, offset_type))]
                        ok(prepare, stmt, wide("SELECT sqlite_compileoption_used('ENABLE_MATH_FUNCTIONS')"), -3)
                        ok(fn('SQLExecute', P), stmt)
                        ok(fetch, stmt)
                        ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                        math_enabled = bool(actual.value)
                        ok(free_st, stmt, 0)
                        if math_enabled:
                            for name in ('ln log log10 log2 exp acos asin atan cos sin tan cosh sinh tanh '
                                         'acosh asinh atanh sqrt radians degrees').split():
                                function_cases.append((f'SELECT {name}(?)>?', (double_type, double_type)))
                            for name in ('pow', 'power', 'mod', 'atan2', 'log'):
                                function_cases.append((f'SELECT ?<={name}(?,2)', (double_type, double_type)))
                            function_cases.extend([
                                ('SELECT pi() BETWEEN ? AND ?', (double_type,) * 2),
                                ('SELECT sqrt(total) AS root FROM copies ORDER BY root=?', (double_type,)),
                                ('SELECT pow(round(total,?),2)>? FROM copies', (vi, double_type)),
                                ('SELECT ceil(1)=?,floor(1)=?,trunc(1)=?,ceiling(1)=?', (fallback,) * 4),
                                ('SELECT (sqrt(id),json_valid(code))=(?,?) FROM copies', (double_type, offset_type))])
                        for idx, (query, types) in enumerate(function_cases):
                            log('Function comparison case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS function comparison metadata', route, 'Legacy' if legacy else 'Auto', len(function_cases))
                        query = ("SELECT json_array_length('[1,2]')=?,json_valid('bad')=?,"
                                 "like('a%','abc')=?,glob('A*','abc')=?")
                        targets = [2, 0, 1, 0]
                        if math_enabled:
                            query += ',sqrt(2.25)=?,power(2,3)=?,mod(5.5,2)=?'
                            targets.extend([1.5, 8, 1.5])
                        ok(prepare, stmt, wide(query), -3)
                        params = [C.c_double() for _ in targets]
                        size = L(C.sizeof(C.c_double))
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else offset_type if number <= 4 else double_type)
                            ok(bind, stmt, number, 1, 8, 8, 15, 0, C.byref(param), size.value, C.byref(size))
                        for delta in (0, 1):
                            for param, target in zip(params, targets):
                                param.value = target + delta
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            for number in range(1, len(targets)+1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(length.value == 4 and actual.value == 1-delta,
                                        f'Function comparison {number} got {actual.value} for delta {delta}')
                            require(fetch(stmt) == 100, 'Extra function comparison row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        log('PASS function comparison execution', route, len(targets), 'matches then none')
                        column_functions = [
                            ('SELECT min(ALL qty)>?,max(DISTINCT qty)<? FROM prices', (vi, vi)),
                            ('SELECT ?<=max(p.cost) FROM prices p', (vp,)),
                            ('SELECT min(DISTINCT id) BETWEEN ? AND ? FROM prices', (vl, vl)),
                            ('SELECT max(total) AS m FROM copies HAVING m>?', (vp,)),
                            ('SELECT min(code) m FROM copies ORDER BY m=?', (vl,)),
                            ('SELECT min(code) AS id FROM copies GROUP BY id HAVING id=?', (integer,)),
                            ('SELECT max(cost) FILTER (WHERE qty>?)=? FROM prices', (integer, vp)),
                            ('SELECT min(id COLLATE NOCASE)=? FROM prices', (vl,)),
                            ('SELECT max(p.cost)=?,min(c.id)=? FROM prices p JOIN copies c ON p.id=c.code', (vp, vi)),
                            ('SELECT max(qty)=? FROM prices p JOIN copies c ON p.id=c.code', (vi,)),
                            ('SELECT min(cost)=? FROM price_view', (vp,)),
                            ('WITH x AS (SELECT qty FROM prices) SELECT max(qty)=? FROM x', (vi,)),
                            ('SELECT first_value(code) OVER (ORDER BY id)=? FROM copies', (vl,)),
                            ('SELECT ?<last_value(total) OVER (ORDER BY id) FROM copies', (vp,)),
                            ('SELECT nth_value(id,?) OVER w=? FROM copies WINDOW w AS (ORDER BY id)', (page, vi)),
                            ('SELECT lag(code,?) OVER (ORDER BY id)=? FROM copies', (offset_type, vl)),
                            ('SELECT lead(total) OVER (ORDER BY id)=? FROM copies', (vp,)),
                            ('SELECT lag(id) OVER w AS n FROM copies WINDOW w AS (ORDER BY id) ORDER BY n=?', (vi,)),
                            ('SELECT max(id) FILTER (WHERE total>?) OVER (ORDER BY id ROWS ? PRECEDING)=? FROM copies',
                             (price, page, vi)),
                            ('SELECT (min(id),max(cost))=(?,?) FROM prices', (vl, vp)),
                            ('SELECT min(id)=? FROM prices UNION ALL SELECT max(id)=? FROM copies', (vl, vi)),
                            ('SELECT min(qty+1)=?,max(abs(qty))=? FROM prices', (fallback, fallback)),
                            ('SELECT min(qty,cost)=?,max(qty,?)=? FROM prices', (fallback, integer, fallback)),
                            ('SELECT lag(id,?,code) OVER ()=? FROM copies', (offset_type, fallback)),
                            ('SELECT lead(?,1) OVER ()=? FROM copies', (fallback, fallback)),
                            ('SELECT first_value(id+1) OVER ()=?,last_value(1) OVER ()=? FROM copies',
                             (fallback, fallback)),
                            ('SELECT sum(qty)=?,min(qty)*2=? FROM prices', (fallback, fallback)),
                            ('SELECT CAST(max(cost) AS INTEGER)=?,min(qty)=CAST(? AS DECIMAL(10,2)) FROM prices',
                             (vi, vp))]
                        for idx, (query, types) in enumerate(column_functions):
                            log('Column function case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS column function metadata', route, 'Legacy' if legacy else 'Auto', len(column_functions))
                        query = ('SELECT min(id) OVER w=?,max(id) OVER w=?,first_value(id) OVER w=?,'
                                 'last_value(id) OVER w=?,nth_value(id,2) OVER w=?,'
                                 'lag(id) OVER w IS ?,lead(id) OVER w IS ? FROM copies WHERE id IN (301,302) '
                                 'WINDOW w AS (ORDER BY id ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) '
                                 'ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I(v) for v in (301, 302, 301, 302, 302, 301, 302)]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else vi)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for match in (1, 0):
                            ok(fn('SQLExecute', P), stmt)
                            for row in (0, 1):
                                ok(fetch, stmt)
                                expected = [match] * 5 + [match * row, match * (1-row)]
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Column function {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra column function row')
                            ok(free_st, stmt, 0)
                            for param in params:
                                param.value += 10
                        ok(free_st, stmt, 3)
                        log('PASS column function execution', route, '301 302 then no matches')
                        nested_functions = [
                            ('SELECT min(CAST(qty AS DECIMAL(10,2)))>? FROM prices', (vp,)),
                            ('SELECT ?<=max(CAST(cost AS INTEGER)) FROM prices', (vi,)),
                            ('SELECT min(DISTINCT CAST(id AS VARCHAR(40))) BETWEEN ? AND ? FROM prices', (vl, vl)),
                            ('SELECT max(CAST(? AS INTEGER)) AS m FROM copies HAVING m>?', (vi, vi)),
                            ('SELECT min(((code COLLATE NOCASE))) m FROM copies ORDER BY m=?', (vl,)),
                            ('SELECT min(((p.cost)))=? FROM prices p', (vp,)),
                            ('SELECT max(round(cost,?)) FILTER (WHERE qty>?)=? FROM prices', (vi, integer, double_type)),
                            ('SELECT min(length(code))=? FROM copies', (offset_type,)),
                            ('SELECT max(zeroblob(?))=? FROM prices', (offset_type, binary_type)),
                            ('SELECT first_value(CAST(id AS VARCHAR(40))) OVER (ORDER BY id)=? FROM copies', (vl,)),
                            ('SELECT ?<last_value(round(total,?)) OVER (ORDER BY id) FROM copies', (double_type, vi)),
                            ('SELECT nth_value(CAST(id AS DECIMAL(10,2)),?) OVER w=? FROM copies WINDOW w AS (ORDER BY id)',
                             (page, vp)),
                            ('SELECT lag(code,?,NULL) OVER (ORDER BY id)=? FROM copies', (offset_type, vl)),
                            ('SELECT lead((total),1,(NULL)) OVER (ORDER BY id)=? FROM copies', (vp,)),
                            ('SELECT lag(CAST(id AS INTEGER),1,NULL) OVER w AS n FROM copies '
                             'WINDOW w AS (ORDER BY id) ORDER BY n=?', (vi,)),
                            ('SELECT lead(length(code),coalesce(?,1),NULL) OVER ()=? FROM copies', (fallback, offset_type)),
                            ('SELECT max((CAST(qty AS INTEGER)) COLLATE BINARY)=? FROM prices', (vi,)),
                            ('SELECT (min(length(code)),max(round(total)))=(?,?) FROM copies', (offset_type, double_type)),
                            ('SELECT min(CAST(id AS INTEGER))=? FROM prices UNION ALL SELECT max(length(code))=? FROM copies',
                             (vi, offset_type)),
                            ('SELECT min(CAST(qty AS INTEGER)+1)=?,max((qty)+1)=? FROM prices', (fallback, fallback)),
                            ('SELECT min(length(code),id)=?,max(round(id),?)=? FROM copies', (fallback, double_type, fallback)),
                            ('SELECT lag(CAST(id AS INTEGER),?,code) OVER ()=? FROM copies', (offset_type, fallback)),
                            ('SELECT lead(total,1,?) OVER ()=? FROM copies', (price, fallback)),
                            ('SELECT lag(id,1,NULL+1) OVER ()=?,lead(id,1,(NULL)+1) OVER ()=? FROM copies',
                             (fallback, fallback)),
                            ('SELECT min(CAST(id AS DECIMAL(39,2)))=?,max(abs(id))=? FROM copies', (fallback, fallback)),
                            ('SELECT min(CAST(CAST(id AS INTEGER) AS DECIMAL(10,2)))=? FROM copies', (vp,)),
                            ('SELECT max((length(code)+1))=?,min((id*2))=? FROM copies', (fallback, fallback)),
                            ('SELECT CAST(min(length(code)) AS INTEGER)=?,max(round(id))=CAST(? AS DECIMAL(10,2)) '
                             'FROM copies', (vi, vp))]
                        for idx, (query, types) in enumerate(nested_functions):
                            log('Nested function case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS nested function metadata', route, 'Legacy' if legacy else 'Auto', len(nested_functions))
                        query = ('SELECT min(CAST(id AS INTEGER)) OVER w=?,max(length(id)) OVER w=?,'
                                 'lag((id),1,NULL) OVER w IS ?,lead(CAST(id AS INTEGER),1,NULL) OVER w IS ? '
                                 'FROM copies WHERE id IN (301,302) WINDOW w AS (ORDER BY id) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        types = (vi, offset_type, vi, vi)
                        params = [I(v) for v in (301, 3, 301, 302)]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else types[number-1])
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                            check(number, vi)
                        for match in (1, 0):
                            ok(fn('SQLExecute', P), stmt)
                            for row in (0, 1):
                                ok(fetch, stmt)
                                expected = [match, match, match * row, match * (1-row)]
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Nested function {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra nested function row')
                            ok(free_st, stmt, 0)
                            for param in params:
                                param.value += 10
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(types, 1):
                            check(number, fallback if legacy else item)
                        log('PASS nested function execution', route, '301 302 then no matches')
                        nullable_functions = [
                            ('SELECT nullif(qty,?)>? FROM prices', (integer, vi)),
                            ('SELECT ?<=nullif(p.cost,0) FROM prices p', (vp,)),
                            ('SELECT nullif(id,?) BETWEEN ? AND ? FROM prices', (label, vl, vl)),
                            ('SELECT nullif(CAST(qty AS DECIMAL(10,2)),?)=? FROM prices', (vp, vp)),
                            ('SELECT nullif(length(code),?)=? FROM copies', (offset_type, offset_type)),
                            ('SELECT nullif(total,coalesce(?,?))=? FROM copies', (fallback, fallback, vp)),
                            ('SELECT nullif(?,qty)=? FROM prices', (integer, fallback)),
                            ('SELECT nullif(code,?) AS n FROM copies WHERE n=?', (label, vl)),
                            ('SELECT nullif(code,?) AS id FROM copies WHERE id=?', (label, integer)),
                            ('SELECT ifnull(id,NULL)=? FROM copies', (vi,)),
                            ('SELECT ?=ifnull(NULL,total) FROM copies', (vp,)),
                            ('SELECT coalesce(NULL,code,(NULL)) IN (?,?) FROM copies', (vl, vl)),
                            ('SELECT coalesce(NULL,((p.cost)),NULL,NULL)=? FROM prices p', (vp,)),
                            ('SELECT coalesce(CAST(? AS INTEGER),NULL)=?', (vi, vi)),
                            ('SELECT ifnull(NULL,zeroblob(?))=?', (offset_type, binary_type)),
                            ('SELECT coalesce(NULL,round(total,?),NULL)=? FROM copies', (vi, double_type)),
                            ('SELECT likely(qty)=?,unlikely(cost)=? FROM prices', (vi, vp)),
                            ('SELECT likelihood(id,0.25)=? FROM prices', (vl,)),
                            ('SELECT likely((code COLLATE NOCASE))=? FROM copies', (vl,)),
                            ('SELECT unlikely(CAST(total AS INTEGER))=? FROM copies', (vi,)),
                            ('SELECT likelihood(length(code),0.5)=? FROM copies', (offset_type,)),
                            ('SELECT (nullif(id,0),ifnull(total,NULL))=(?,?) FROM copies', (vi, vp)),
                            ('SELECT nullif(id,0)=? FROM prices UNION ALL SELECT likely(id)=? FROM copies', (vl, vi)),
                            ('SELECT coalesce(NULL,NULL)=?,ifnull(NULL,?)=?', (fallback,) * 3),
                            ('SELECT coalesce(id,total)=?,ifnull(code,0)=? FROM copies', (fallback, fallback)),
                            ('SELECT coalesce(NULL,id,NULL+1)=?,ifnull((NULL)+1,total)=? FROM copies',
                             (fallback, fallback)),
                            ('SELECT likely(id+1)=?,nullif(total*2,0)=? FROM copies', (fallback, fallback)),
                            ('SELECT coalesce(NULL,id,?)=?,ifnull(?,total)=? FROM copies', (vi, fallback, price, fallback)),
                            ('SELECT nullif(id,0)+1=?,?=unlikely(total)*2 FROM copies', (fallback, fallback)),
                            ('SELECT CAST(nullif(total,0) AS INTEGER)=?,likely(id)=CAST(? AS DECIMAL(10,2)) '
                             'FROM copies', (vi, vp))]
                        for idx, (query, types) in enumerate(nullable_functions):
                            log('Nullable function case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS nullable function metadata', route, 'Legacy' if legacy else 'Auto', len(nullable_functions))
                        query = ('SELECT nullif(id,?) IS ?,ifnull(NULL,id)=?,coalesce(NULL,id,NULL)=?,'
                                 'likely(id)=?,unlikely(id)=?,likelihood(id,0.25)=? '
                                 'FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        types = (integer,) + (vi,) * 6
                        params = [I() for _ in types]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else types[number-1])
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for target in (301, 302):
                            for param in params:
                                param.value = target
                            params[1].value = 603 - target
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                for number in range(1, 7):
                                    want = int(key != target if number == 1 else key == target)
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Nullable function {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra nullable function row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(types, 1):
                            check(number, fallback if legacy else item)
                        log('PASS nullable function execution', route, '301 then 302')
                        choice_functions = [
                            ('SELECT coalesce(qty,qty)>? FROM prices', (vi,)),
                            ('SELECT ?<=ifnull(cost,CAST(0 AS DECIMAL(10,2))) FROM prices', (vp,)),
                            ('SELECT coalesce(NULL,code,CAST(? AS VARCHAR(40)),(NULL))=? FROM copies', (vl, vl)),
                            ('SELECT coalesce(p.id,c.code)=? FROM prices p JOIN copies c ON p.id=c.code', (vl,)),
                            ('SELECT ifnull(length(code),instr(code,?))=? FROM copies', (fallback, offset_type)),
                            ('SELECT coalesce(round(total,?),julianday(?))=? FROM copies', (vi, fallback, double_type)),
                            ('SELECT ifnull(unhex(code),zeroblob(?))=? FROM copies', (offset_type, binary_type)),
                            ('SELECT coalesce(id,CAST(? AS INTEGER)) AS n FROM copies WHERE n=?', (vi, vi)),
                            ('SELECT iif(qty>?,cost,NULL)>? FROM prices', (integer, vp)),
                            ('SELECT if(id=?,NULL,qty)=? FROM prices', (label, vi)),
                            ('SELECT iif(qty>?,id)=? FROM prices', (integer, vl)),
                            ('SELECT if(qty>?,cost,qty<?,cost,NULL)=? FROM prices', (integer, integer, vp)),
                            ('SELECT iif(id=?,code,id<?,code)=? FROM copies', (integer, integer, vl)),
                            ('SELECT iif(id>?,CAST(? AS INTEGER),id) AS n FROM copies ORDER BY n=?', (integer, vi, vi)),
                            ('SELECT iif(length(code)>?,length(code),instr(code,?))=? FROM copies',
                             (offset_type, fallback, offset_type)),
                            ('SELECT iif(id>0,round(total,2),round(total,1)) BETWEEN ? AND ? FROM copies',
                             (double_type, double_type)),
                            ('SELECT (ifnull(id,id),iif(id>0,total,total))=(?,?) FROM copies', (vi, vp)),
                            ('SELECT ifnull(id,id)=? FROM prices UNION ALL SELECT coalesce(id,id)=? FROM copies',
                             (vl, vi)),
                            ('SELECT ifnull(id,total)=?,iif(id>0,id,code)=? FROM copies', (fallback, fallback)),
                            ('SELECT coalesce(code,CAST(? AS VARCHAR(41)))=? FROM copies', ((-9, 41, 0, 2), fallback)),
                            ('SELECT ifnull(total,CAST(0 AS DECIMAL(10,3)))=? FROM copies', (fallback,)),
                            ('SELECT coalesce(total,CAST(0 AS DECIMAL(11,2)))=? FROM copies', (fallback,)),
                            ('SELECT coalesce(id,id,?)=?,iif(id>0,?,id)=? FROM copies', (vi, fallback, vi, fallback)),
                            ('SELECT iif(id>0,NULL,NULL)=?,if(id>0,NULL)=? FROM copies', (fallback, fallback)),
                            ('SELECT iif(id>0,id,id<0,id,code)=? FROM copies', (fallback,)),
                            ('SELECT coalesce(id+1,id)=?,ifnull(id,id)+1=? FROM copies', (fallback, fallback)),
                            ('SELECT if(id>0,id,0)=?,coalesce(id,0)=? FROM copies', (fallback, fallback)),
                            ('SELECT CAST(iif(id>0,id,code) AS INTEGER)=?,ifnull(id,id)=CAST(? AS DECIMAL(10,2)) '
                             'FROM copies', (vi, vp))]
                        for idx, (query, types) in enumerate(choice_functions):
                            log('Choice function case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS choice function metadata', route, 'Legacy' if legacy else 'Auto', len(choice_functions))
                        query = ('SELECT iif(id=?,id,CAST(0 AS INTEGER))=?,if(id=?,id) IS ?,'
                                 'coalesce(CAST(NULL AS INTEGER),id)=?,ifnull(CAST(NULL AS INTEGER),id)=? '
                                 'FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        types = (integer, vi, integer, vi, vi, vi)
                        params = [I() for _ in types]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else types[number-1])
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for target in (301, 302):
                            for param in params:
                                param.value = target
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                for number in range(1, 5):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == int(key == target),
                                            f'Choice function {number} got {actual.value} for {key} and {target}')
                            require(fetch(stmt) == 100, 'Extra choice function row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(types, 1):
                            check(number, fallback if legacy else item)
                        log('PASS choice function execution', route, '301 then 302')
                        case_results = [
                            ('SELECT CASE WHEN qty>? THEN cost END>? FROM prices', (integer, vp)),
                            ('SELECT ?<=CASE id WHEN ? THEN qty ELSE NULL END FROM prices', (vi, label)),
                            ('SELECT CASE id WHEN ? THEN code WHEN ? THEN code END=? FROM copies', (integer, integer, vl)),
                            ('SELECT CASE WHEN id=? THEN NULL ELSE total END BETWEEN ? AND ? FROM copies',
                             (integer, vp, vp)),
                            ('SELECT CASE WHEN qty>0 THEN id ELSE CAST(? AS VARCHAR(40)) END IN (?,?) FROM prices',
                             (vl, vl, vl)),
                            ('SELECT CASE WHEN id>0 THEN (code COLLATE NOCASE) ELSE (NULL) END=? FROM copies', (vl,)),
                            ('SELECT CASE WHEN id>0 THEN round(total,?) ELSE julianday(?) END=? FROM copies',
                             (vi, fallback, double_type)),
                            ('SELECT CASE WHEN id>0 THEN unhex(code) ELSE zeroblob(?) END=? FROM copies',
                             (offset_type, binary_type)),
                            ('SELECT CASE WHEN id>0 THEN length(code) ELSE instr(code,?) END=? FROM copies',
                             (fallback, offset_type)),
                            ('SELECT CASE WHEN id>0 THEN total END AS n FROM copies ORDER BY n=?', (vp,)),
                            ('SELECT CASE WHEN id>0 THEN total END AS id FROM copies WHERE id=?', (integer,)),
                            ('SELECT CASE WHEN p.qty>0 THEN p.id ELSE c.code END=? FROM prices p JOIN copies c ON p.id=c.code',
                             (vl,)),
                            ('SELECT (CASE WHEN id>0 THEN code END,total)=(?,?) FROM copies', (vl, price)),
                            ('SELECT CASE WHEN qty>0 THEN qty END=? FROM prices UNION ALL '
                             'SELECT CASE WHEN id>0 THEN code END=? FROM copies', (vi, vl)),
                            ('SELECT CASE WHEN CASE WHEN qty>? THEN 1 ELSE 0 END THEN cost ELSE NULL END=? FROM prices',
                             (integer, vp)),
                            ('SELECT CASE WHEN id>0 THEN CAST(? AS DECIMAL(10,2)) ELSE total END=? FROM copies', (vp, vp)),
                            ('SELECT CASE WHEN id>0 THEN id ELSE code END=? FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN total ELSE CAST(0 AS DECIMAL(10,3)) END=? FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN code ELSE CAST(NULL AS VARCHAR(41)) END=? FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN ? ELSE id END=? FROM copies', (vi, fallback)),
                            ('SELECT CASE WHEN id>0 THEN NULL ELSE NULL END=? FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN id+1 ELSE id END=? FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN id END+1=?,?=CASE WHEN id>0 THEN id END*2 FROM copies',
                             (fallback, fallback)),
                            ('SELECT CASE WHEN id>0 THEN CASE WHEN id>1 THEN total ELSE id END ELSE id END=? FROM copies',
                             (fallback,)),
                            ('SELECT CAST(CASE WHEN id>0 THEN code ELSE id END AS INTEGER)=? FROM copies', (vi,)),
                            ('SELECT CASE WHEN id>0 THEN total END=CAST(? AS INTEGER) FROM copies', (vi,)),
                            ("SELECT CASE WHEN code='ELSE' THEN code /* WHEN */ ELSE NULL END=? FROM copies", (vl,)),
                            ('SELECT CASE WHEN id=? THEN total ELSE total END>? FROM copies WHERE code=?',
                             (integer, vp, label))]
                        for idx, (query, types) in enumerate(case_results):
                            log('Case result case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS case result metadata', route, 'Legacy' if legacy else 'Auto', len(case_results))
                        query = ('SELECT CASE id WHEN ? THEN id END IS ?,'
                                 'CASE WHEN id=? THEN CAST(id AS INTEGER) ELSE NULL END IS ?,'
                                 '?=CASE WHEN id>0 THEN id ELSE id END '
                                 'FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        types = (integer, vi, integer, vi, vi)
                        params = [I() for _ in types]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else types[number-1])
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for target in (301, 302):
                            for param in params:
                                param.value = target
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                for number in range(1, 4):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == int(key == target),
                                            f'Case result {number} got {actual.value} for {key} and {target}')
                            require(fetch(stmt) == 100, 'Extra CASE row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(types, 1):
                            check(number, fallback if legacy else item)
                        log('PASS case result execution', route, '301 then 302')
                        nested_choices = [
                            ('SELECT CASE WHEN qty>? THEN CASE WHEN id=? THEN cost END ELSE cost END>? FROM prices',
                             (integer, label, vp)),
                            ('SELECT ?=CASE id WHEN ? THEN code ELSE CASE id WHEN ? THEN code END END FROM copies',
                             (vl, integer, integer)),
                            ('SELECT CASE WHEN id>0 THEN ((CASE WHEN id>1 THEN total ELSE total END)) END=? FROM copies',
                             (vp,)),
                            ('SELECT CASE WHEN id>0 THEN iif(id=?,code,NULL) ELSE code END=? FROM copies', (integer, vl)),
                            ('SELECT CASE WHEN id>0 THEN coalesce(total,CAST(? AS DECIMAL(10,2))) END=? FROM copies',
                             (vp, vp)),
                            ('SELECT CASE WHEN id>0 THEN ifnull(code,NULL) ELSE if(id>1,code) END=? FROM copies', (vl,)),
                            ('SELECT iif(id>?,CASE WHEN id=? THEN total END,total)=? FROM copies', (integer, integer, vp)),
                            ('SELECT if(id>0,ifnull(code,NULL),iif(id<0,NULL,code))=? FROM copies', (vl,)),
                            ('SELECT coalesce(CASE WHEN id>0 THEN id END,id)=? FROM copies', (vi,)),
                            ('SELECT ifnull(CASE WHEN id>0 THEN code END,CAST(? AS VARCHAR(40)))=? FROM copies', (vl, vl)),
                            ('SELECT coalesce(NULL,ifnull(NULL,iif(id>?,total,NULL)))=? FROM copies', (integer, vp)),
                            ('SELECT CASE WHEN id>0 THEN CASE WHEN id>1 THEN NULL ELSE NULL END ELSE id END=? FROM copies',
                             (vi,)),
                            ('SELECT coalesce(iif(id>0,NULL,NULL),code)=? FROM copies', (vl,)),
                            ('SELECT CASE WHEN id>0 THEN CASE WHEN id>1 THEN length(code) END ELSE instr(code,?) END=? '
                             'FROM copies', (fallback, offset_type)),
                            ('SELECT ifnull(iif(id>0,unhex(code),NULL),zeroblob(?))=? FROM copies', (offset_type, binary_type)),
                            ('SELECT iif(id>0,coalesce(round(total,?),julianday(?)),NULL)=? FROM copies',
                             (vi, fallback, double_type)),
                            ('SELECT CASE WHEN p.qty>0 THEN ifnull(p.id,c.code) ELSE c.code END=? '
                             'FROM prices p JOIN copies c ON p.id=c.code', (vl,)),
                            ('SELECT CASE WHEN id>0 THEN ifnull(code,NULL) END AS n FROM copies ORDER BY n=?', (vl,)),
                            ('SELECT ifnull(CASE WHEN id>0 THEN total END,total) BETWEEN ? AND ? FROM copies', (vp, vp)),
                            ('SELECT coalesce(id,CASE WHEN id>0 THEN code ELSE id END)=? FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN id ELSE ifnull(id,?) END=? FROM copies', (integer, fallback)),
                            ('SELECT ifnull(total,iif(id>0,total,CAST(0 AS DECIMAL(10,3))))=? FROM copies', (fallback,)),
                            ('SELECT coalesce(code,ifnull(code,CAST(NULL AS VARCHAR(41))))=? FROM copies', (fallback,)),
                            ('SELECT iif(id>0,id,CASE WHEN id>1 THEN id END+1)=? FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN ifnull(id,id)*2 ELSE id END=? FROM copies', (fallback,)),
                            ('SELECT coalesce(iif(id>0,NULL,NULL),NULL)=? FROM copies', (fallback,)),
                            ('SELECT coalesce(id,ifnull(id,NULL),iif(id>0,code,NULL))=? FROM copies', (fallback,)),
                            ('SELECT ' + 'ifnull(NULL,' * 32 + 'total' + ')' * 32 + '=? FROM copies', (vp,))]
                        for idx, (query, types) in enumerate(nested_choices):
                            log('Nested choice case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS nested choice metadata', route, 'Legacy' if legacy else 'Auto', len(nested_choices))
                        query = ('SELECT CASE WHEN id=? THEN CASE id WHEN ? THEN id END END IS ?,'
                                 'coalesce(CASE WHEN id=? THEN id END,CAST(0 AS INTEGER))=?,'
                                 'iif(id=?,ifnull(NULL,id),NULL) IS ? '
                                 'FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        types = (integer, integer, vi, integer, vi, integer, vi)
                        params = [I() for _ in types]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else types[number-1])
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for target in (301, 302):
                            for param in params:
                                param.value = target
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                for number in range(1, 4):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == int(key == target),
                                            f'Nested choice {number} got {actual.value} for {key} and {target}')
                            require(fetch(stmt) == 100, 'Extra nested choice row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(types, 1):
                            check(number, fallback if legacy else item)
                        log('PASS nested choice execution', route, '301 then 302')
                        choice_operands = [
                            ('SELECT coalesce(max(total),min(total))>? FROM copies', (vp,)),
                            ('SELECT ?<=ifnull(avg(qty),total(qty)) FROM prices', (double_type,)),
                            ('SELECT CASE WHEN count(*)>? THEN max(cost) ELSE min(cost) END=? FROM prices',
                             (offset_type, vp)),
                            ('SELECT iif(count(*)>?,count(id),NULL)=? FROM copies', (offset_type,) * 2),
                            ('SELECT ifnull(count(*) FILTER (WHERE qty>?),NULL)=? FROM prices', (integer, offset_type)),
                            ('SELECT coalesce(min(DISTINCT code),max(code)) IN (?,?) FROM copies', (vl, vl)),
                            ('SELECT coalesce(max(CAST(id AS DECIMAL(10,2))),min(total))=? FROM copies', (vp,)),
                            ('SELECT coalesce(max(total),min(total)) AS n FROM copies HAVING n=?', (vp,)),
                            ('SELECT coalesce(row_number() OVER (),rank() OVER ())=? FROM copies', (offset_type,)),
                            ('SELECT if(id>?,lag(code,?) OVER w,lead(code) OVER w)=? FROM copies WINDOW w AS (ORDER BY id)',
                             (integer, offset_type, vl)),
                            ('SELECT CASE id WHEN ? THEN first_value(total) OVER w ELSE last_value(total) OVER w END=? '
                             'FROM copies WINDOW w AS (ORDER BY id)', (integer, vp)),
                            ('SELECT ifnull(nth_value(id,?) OVER (ORDER BY id),id)=? FROM copies', (page, vi)),
                            ('SELECT coalesce(max(total) OVER (ORDER BY id ROWS ? PRECEDING),total)=? FROM copies',
                             (page, vp)),
                            ('SELECT iif(id>0,percent_rank() OVER (),cume_dist() OVER ())=? FROM copies', (double_type,)),
                            ('SELECT coalesce(jsonb_group_array(id),jsonb_array())=? FROM copies', (binary_type,)),
                            ('SELECT ifnull(nullif(code,?),code)=? FROM copies', (label, vl)),
                            ('SELECT CASE WHEN id>0 THEN likely(total) ELSE unlikely(total) END=? FROM copies', (vp,)),
                            ('SELECT ifnull(likelihood(id,0.25),id)=? FROM copies', (vi,)),
                            ('SELECT CASE WHEN count(*)>0 THEN coalesce(max(total),min(total)) END=? FROM copies', (vp,)),
                            ('SELECT coalesce((CASE WHEN id>0 THEN code END) COLLATE NOCASE,code)=? FROM copies', (vl,)),
                            ('SELECT coalesce(max(id),count(*))=? FROM copies', (fallback,)),
                            ('SELECT ifnull(sum(total),max(total))=? FROM copies', (fallback,)),
                            ('SELECT coalesce(max(total)+1,min(total))=? FROM copies', (fallback,)),
                            ('SELECT ifnull(lag(id,1,code) OVER (),id)=? FROM copies', (fallback,)),
                            ('SELECT iif(id>0,row_number() OVER (),total)=? FROM copies', (fallback,)),
                            ('SELECT coalesce(max(id,total),id)=? FROM copies', (fallback,)),
                            ('SELECT ifnull(max(total),CAST(0 AS DECIMAL(10,3)))=? FROM copies', (fallback,)),
                            ('SELECT ifnull(max(id),min(id))=? FROM copies UNION ALL SELECT coalesce(count(*),NULL)=? '
                             'FROM prices', (vi, offset_type))]
                        for idx, (query, types) in enumerate(choice_operands):
                            log('Choice operand case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS choice operand metadata', route, 'Legacy' if legacy else 'Auto', len(choice_operands))
                        query = ('SELECT coalesce(lag(id) OVER w,id)=?,ifnull(lead(id) OVER w,id)=?,'
                                 'CASE WHEN id=? THEN max(id) OVER w ELSE min(id) OVER w END=?,'
                                 'ifnull(row_number() OVER w,NULL)=? FROM copies WHERE id IN (301,302) '
                                 'WINDOW w AS (ORDER BY id) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        types = (vi, vi, integer, vi, offset_type)
                        params = [I() for _ in types]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else types[number-1])
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for target in (301, 302):
                            for param in params:
                                param.value = target
                            params[-1].value = target - 300
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (target == 301, target == 302, target == 301 or key == 302, key == target)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == int(want),
                                            f'Choice operand {number} got {actual.value} for {key} and {target}')
                            require(fetch(stmt) == 100, 'Extra choice operand row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(types, 1):
                            check(number, fallback if legacy else item)
                        log('PASS choice operand execution', route, '301 then 302')
                        choice_arguments = [
                            ('SELECT max(CASE WHEN qty>? THEN cost END)>? FROM prices', (integer, vp)),
                            ('SELECT ?<=min(CASE id WHEN ? THEN qty ELSE NULL END) FROM prices', (vi, label)),
                            ('SELECT min(DISTINCT coalesce(code,CAST(? AS VARCHAR(40))))=? FROM copies', (vl, vl)),
                            ('SELECT max(ifnull(total,NULL)) AS m FROM copies HAVING m=?', (vp,)),
                            ('SELECT min(iif(id=?,code,NULL)) FILTER (WHERE total>?)=? FROM copies', (integer, price, vl)),
                            ('SELECT max(if(id>?,total,id<?,total,NULL)) BETWEEN ? AND ? FROM copies', (integer, integer, vp, vp)),
                            ('SELECT min(((CASE WHEN id>0 THEN code END) COLLATE NOCASE))=? FROM copies', (vl,)),
                            ('SELECT max(CASE WHEN qty>0 THEN CAST(? AS DECIMAL(10,2)) ELSE cost END)=? FROM prices',
                             (vp, vp)),
                            ('SELECT max(coalesce(length(code),instr(code,?)))=? FROM copies', (fallback, offset_type)),
                            ('SELECT min(ifnull(round(total,?),julianday(?)))=? FROM copies', (vi, fallback, double_type)),
                            ('SELECT max(ifnull(unhex(code),zeroblob(?)))=? FROM copies', (offset_type, binary_type)),
                            ('SELECT first_value(CASE WHEN id=? THEN code END) OVER w=? FROM copies WINDOW w AS (ORDER BY id)',
                             (integer, vl)),
                            ('SELECT ?=last_value(coalesce(total,NULL)) OVER (ORDER BY id) FROM copies', (vp,)),
                            ('SELECT nth_value(iif(id>0,id,NULL),?) OVER (ORDER BY id)=? FROM copies', (page, vi)),
                            ('SELECT lag(ifnull(code,NULL),?,NULL) OVER (ORDER BY id)=? FROM copies', (offset_type, vl)),
                            ('SELECT lead(CASE WHEN id>0 THEN total END,1,(NULL)) OVER ()=? FROM copies', (vp,)),
                            ('SELECT max(ifnull(total,NULL)) OVER (ORDER BY id ROWS ? PRECEDING)=? FROM copies', (page, vp)),
                            ('SELECT nullif(coalesce(code,NULL),?)=? FROM copies', (vl, vl)),
                            ('SELECT likely(CASE WHEN id>0 THEN total END)=?,likelihood(ifnull(id,NULL),0.5)=? FROM copies',
                             (vp, vi)),
                            ('SELECT coalesce(max(CASE WHEN id>0 THEN total END),min(ifnull(total,NULL)))=? FROM copies',
                             (vp,)),
                            ('SELECT max(CASE WHEN p.qty>0 THEN p.id ELSE c.code END)=? FROM prices p JOIN copies c ON p.id=c.code',
                             (vl,)),
                            ('SELECT max(iif(id>0,id,code))=?,min(coalesce(id,total))=? FROM copies', (fallback, fallback)),
                            ('SELECT min(ifnull(total,CAST(0 AS DECIMAL(10,3))))=? FROM copies', (fallback,)),
                            ('SELECT max(CASE WHEN id>0 THEN id END+1)=?,min(coalesce(id,id)*2)=? FROM copies',
                             (fallback, fallback)),
                            ('SELECT min(ifnull(id,NULL),id)=?,max(coalesce(id,id),?)=? FROM copies', (vi, vi, fallback)),
                            ('SELECT lag(iif(id>0,id,NULL),?,code) OVER ()=? FROM copies', (offset_type, fallback)),
                            ('SELECT max(CASE WHEN id>0 THEN ? ELSE total END)=? FROM copies', (vp, fallback)),
                            ('SELECT max(CASE WHEN id>0 THEN coalesce(total,NULL) END)=? FROM copies UNION ALL '
                             'SELECT min(ifnull(qty,NULL))=? FROM prices', (vp, vi))]
                        for idx, (query, types) in enumerate(choice_arguments):
                            log('Choice argument case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS choice argument metadata', route, 'Legacy' if legacy else 'Auto', len(choice_arguments))
                        query = ('SELECT max(CASE WHEN id=? THEN id END) OVER () IS ?,'
                                 'min(iif(id=?,id,NULL)) OVER () IS ?,'
                                 'lag(coalesce(id,NULL),1,NULL) OVER w IS ?,'
                                 'lead(ifnull(id,NULL)) OVER w IS ? FROM copies WHERE id IN (301,302) '
                                 'WINDOW w AS (ORDER BY id) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        types = (integer, vi, integer, vi, vi, vi)
                        params = [I() for _ in types]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else types[number-1])
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for target in (301, 302):
                            for param in params:
                                param.value = target
                            params[3].value = 603 - target
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (1, 0, key == 302 and target == 301, key == 301 and target == 302)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == int(want),
                                            f'Choice argument {number} got {actual.value} for {key} and {target}')
                            require(fetch(stmt) == 100, 'Extra choice argument row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(types, 1):
                            check(number, fallback if legacy else item)
                        log('PASS choice argument execution', route, '301 then 302')
                        shared_values = [
                            ('SELECT min(qty,qty)>? FROM prices', (vi,)),
                            ('SELECT ?<=max(cost,CAST(0 AS DECIMAL(10,2))) FROM prices', (vp,)),
                            ('SELECT min(code,CAST(? AS VARCHAR(40)),code) BETWEEN ? AND ? FROM copies', (vl, vl, vl)),
                            ('SELECT max(p.id,c.code)=? FROM prices p JOIN copies c ON p.id=c.code', (vl,)),
                            ('SELECT min(length(code),instr(code,?))=? FROM copies', (fallback, offset_type)),
                            ('SELECT max(round(total,?),julianday(?))=? FROM copies', (vi, fallback, double_type)),
                            ('SELECT max(unhex(code),zeroblob(?))=? FROM copies', (offset_type, binary_type)),
                            ('SELECT min(ifnull(id,NULL),id)=? FROM copies', (vi,)),
                            ('SELECT max(CASE WHEN qty>? THEN cost END,cost)=? FROM prices', (integer, vp)),
                            ('SELECT min(id,max(id,id)) AS n FROM copies ORDER BY n=?', (vi,)),
                            ('SELECT lag(code,?,code) OVER (ORDER BY id)=? FROM copies', (offset_type, vl)),
                            ('SELECT ?=lead(total,1,CAST(? AS DECIMAL(10,2))) OVER () FROM copies', (vp, vp)),
                            ('SELECT lag(id,coalesce(?,1),CAST(0 AS INTEGER)) OVER ()=? FROM copies', (fallback, vi)),
                            ('SELECT lead(length(code),?,instr(code,?)) OVER ()=? FROM copies',
                             (offset_type, fallback, offset_type)),
                            ('SELECT lag(code,1,ifnull(code,NULL)) OVER w=? FROM copies WINDOW w AS (ORDER BY id)', (vl,)),
                            ('SELECT lag(CASE WHEN id>0 THEN total END,1,total) OVER ()=? FROM copies', (vp,)),
                            ('SELECT lead(total,1,CASE WHEN id>0 THEN total END) OVER ()=? FROM copies', (vp,)),
                            ('SELECT coalesce(lag(id,1,id) OVER (),min(id,id))=? FROM copies', (vi,)),
                            ('SELECT max(nullif(total,?))=? FROM copies', (price, vp)),
                            ('SELECT nullif(max(total),?)=? FROM copies', (vp, vp)),
                            ('SELECT max(id,id,code)=?,min(code,id)=? FROM copies', (fallback, fallback)),
                            ('SELECT min(total,CAST(0 AS DECIMAL(10,3)))=? FROM copies', (fallback,)),
                            ('SELECT max(code,CAST(NULL AS VARCHAR(41)))=? FROM copies', (fallback,)),
                            ('SELECT lag(code,1,CAST(NULL AS VARCHAR(41))) OVER ()=? FROM copies', (fallback,)),
                            ('SELECT lead(total,1,CAST(0 AS DECIMAL(11,2))) OVER ()=? FROM copies', (fallback,)),
                            ('SELECT lag(id,1,?) OVER ()=?,max(id,?)=? FROM copies', (integer, fallback, integer, fallback)),
                            ('SELECT lead(id,1,id+1) OVER ()=?,min(id,id+1)=? FROM copies', (fallback, fallback)),
                            ('SELECT max(id,id)=? FROM copies UNION ALL SELECT min(id,id)=? FROM prices', (vi, vl))]
                        for idx, (query, types) in enumerate(shared_values):
                            log('Shared value case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS shared value metadata', route, 'Legacy' if legacy else 'Auto', len(shared_values))
                        query = ('SELECT min(id,CAST(? AS INTEGER))=?,max(id,CAST(? AS INTEGER))=?,'
                                 'lag(id,1,CAST(? AS INTEGER)) OVER w=?,lead(id,1,CAST(? AS INTEGER)) OVER w=? '
                                 'FROM copies WHERE id IN (301,302) WINDOW w AS (ORDER BY id) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in range(8)]
                        length = L(4)
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else vi)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(length))
                        for target in (301, 302):
                            for param in params:
                                param.value = target
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (key >= target, key <= target, key == 301 or target == 301,
                                            key == 302 or target == 302)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == int(want),
                                            f'Shared value {number} got {actual.value} for {key} and {target}')
                            require(fetch(stmt) == 100, 'Extra shared value row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 9):
                            check(number, fallback if legacy else vi)
                        log('PASS shared value execution', route, '301 then 302')
                        peer_arguments = [
                            ('SELECT lag(total,1,?) OVER (ORDER BY id) FROM copies', (price,)),
                            ('SELECT lead(code,?,?) OVER w FROM copies WINDOW w AS (ORDER BY id)', (offset_type, label)),
                            ('SELECT lag(?,1,id) OVER () FROM copies', (integer,)),
                            ('SELECT lead(?,coalesce(?,1),total) OVER () FROM copies', (price, fallback)),
                            ('SELECT lag(code,abs(coalesce(?,1)),((?))) OVER () FROM copies', (fallback, label)),
                            ('SELECT lag(CAST(id AS DECIMAL(10,2)),?,?) OVER () FROM copies', (offset_type, vp)),
                            ('SELECT lead(length(code),1,?) OVER () FROM copies', (offset_type,)),
                            ('SELECT lag(iif(id>0,code,NULL),1,?) OVER () FROM copies', (vl,)),
                            ('SELECT min(id,?),max(?,total) FROM copies', (integer, price)),
                            ('SELECT min(?,max(total,total)) FROM copies', (vp,)),
                            ('SELECT max(round(total,?),?) FROM copies', (vi, double_type)),
                            ('SELECT min(zeroblob(?),?)', (offset_type, binary_type)),
                            ('SELECT ifnull(?,code),coalesce(total,?) FROM copies', (label, price)),
                            ('SELECT coalesce(?,p.id),ifnull(c.total,?) FROM prices p JOIN copies c ON p.id=c.code',
                             (label, price)),
                            ('SELECT coalesce(CASE WHEN id=? THEN total END,?) FROM copies', (integer, vp)),
                            ('SELECT ifnull(?,CAST(0 AS INTEGER)),coalesce(?,count(*)) FROM copies', (vi, offset_type)),
                            ('SELECT min((? COLLATE NOCASE),code COLLATE NOCASE) FROM copies', (label,)),
                            ('SELECT max(?,qty) FROM price_view', (vi,)),
                            ('WITH x AS (SELECT qty FROM prices) SELECT coalesce(qty,?) FROM x', (vi,)),
                            ('SELECT min(?,qty) FROM prices UNION ALL SELECT max(code,?) FROM copies', (integer, label)),
                            ('SELECT lag(?,1,?) OVER (),lead(?,?) OVER ()', (fallback, fallback, fallback, offset_type)),
                            ('SELECT max(id+1,?),min(?,id*2) FROM copies', (fallback, fallback)),
                            ('SELECT min(id,?,total),coalesce(?,code,total) FROM copies', (fallback, fallback)),
                            ('SELECT ifnull(?,?),coalesce(NULL,?)', (fallback,) * 3),
                            ('SELECT lag(id,1,?+1) OVER (),lead(?,1,id+1) OVER () FROM copies', (fallback, fallback)),
                            ('SELECT lag(id,1,CAST(? AS DECIMAL(10,2))) OVER () FROM copies', (vp,)),
                            ('SELECT coalesce(id,CAST(? AS VARCHAR(40))) FROM copies', (vl,)),
                            ('UPDATE copies SET total=ifnull(?,total) WHERE id=? RETURNING min(id,?)',
                             (price, integer, integer))]
                        peer_count = fn("SQLNumParams", P, P)
                        reported_count = S()
                        for idx, (query, types) in enumerate(peer_arguments):
                            log('Peer argument case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            ok(peer_count, stmt, C.byref(reported_count))
                            require(reported_count.value == len(types),
                                    f"Peer case {idx} has {reported_count.value} parameters, expected {len(types)}")
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS peer argument metadata', route, 'Legacy' if legacy else 'Auto', len(peer_arguments))
                        query = ('SELECT lag(id,1,?) OVER w,lead(id,1,?) OVER w,min(id,?),max(?,id),'
                                 'coalesce(?,id),ifnull(?,id) FROM copies WHERE id IN (301,302) '
                                 'WINDOW w AS (ORDER BY id) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in range(6)]
                        sizes = [L(4) for _ in params]
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else integer)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(sizes[number-1]))
                            check(number, vi)
                        for target in (300, 303):
                            for param in params:
                                param.value = target
                            sizes[4].value, sizes[5].value = (-1, 4) if target == 300 else (4, -1)
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (target if key == 301 else 301, target if key == 302 else 302,
                                            min(key, target), max(key, target), key if target == 300 else target,
                                            target if target == 300 else key)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Peer argument {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra peer argument row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 7):
                            check(number, fallback if legacy else integer)
                        log('PASS peer argument execution', route, '300 then 303 with NULL')
                        variadic_arguments = [
                            ('SELECT min(id,?,?) FROM copies', (vi, vi)),
                            ('SELECT max(?,total,?) FROM copies', (vp, vp)),
                            ('SELECT coalesce(?,?,code) FROM copies', (vl, vl)),
                            ('SELECT coalesce(NULL,?,id,NULL,?) FROM copies', (vi, vi)),
                            ('SELECT max(id,?,CAST(1 AS INTEGER)) FROM copies', (vi,)),
                            ('SELECT min(code,((?)),code) FROM copies', (vl,)),
                            ('SELECT max(?,round(total,?),round(total,2)) FROM copies', (double_type, vi)),
                            ('SELECT min(?,length(code),count(*)) FROM copies', (offset_type,)),
                            ('SELECT coalesce(?,NULL,zeroblob(?))', (binary_type, offset_type)),
                            ('SELECT max(?,iif(id>0,total,NULL),total) FROM copies', (vp,)),
                            ('SELECT min(CASE WHEN id=? THEN code END,?,code) FROM copies', (integer, vl)),
                            ('SELECT min(?,coalesce(id,id,id),NULL) FROM copies', (vi,)),
                            ('SELECT coalesce(?,c.id,p.qty) FROM prices p JOIN copies c ON p.id=c.code', (vi,)),
                            ('SELECT max(?,c.code,p.id) FROM prices p JOIN copies c ON p.id=c.code', (vl,)),
                            ('WITH x AS (SELECT qty FROM prices) SELECT min(qty,NULL,?) FROM x', (vi,)),
                            ('SELECT min(?,qty,qty) FROM prices UNION ALL SELECT max(code,?,NULL) FROM copies', (vi, vl)),
                            ('SELECT coalesce(?,NULL,NULL)', (fallback,)),
                            ('SELECT min(?,?,?),max(?,?,?)', (fallback,) * 6),
                            ('SELECT max(?,id,total) FROM copies', (fallback,)),
                            ('SELECT min(total,?,CAST(0 AS DECIMAL(11,2))) FROM copies', (fallback,)),
                            ('SELECT coalesce(total,CAST(0 AS DECIMAL(10,3)),?) FROM copies', (fallback,)),
                            ('SELECT min(id+1,?,id) FROM copies', (fallback,)),
                            ('SELECT max(?,code,upper(code)||code) FROM copies', (fallback,)),
                            ('SELECT max(id,?+1,?) FROM copies', (fallback, fallback)),
                            ('SELECT min(?,max(?,id,id),id) FROM copies', (fallback, vi)),
                            ('SELECT coalesce(?,id,id)=? FROM copies', (vi, fallback)),
                            ('SELECT min(?,id,id),max(?,code,NULL) FROM copies', (vi, vl)),
                            ('UPDATE copies SET total=max(total,?,NULL) WHERE id=? RETURNING min(id,?,?)',
                             (vp, integer, vi, vi))]
                        for idx, (query, types) in enumerate(variadic_arguments):
                            log('Variadic argument case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            ok(peer_count, stmt, C.byref(reported_count))
                            require(reported_count.value == len(types), f"Variadic case {idx} parameter count")
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS variadic argument metadata', route, 'Legacy' if legacy else 'Auto', len(variadic_arguments))
                        query = ('SELECT min(id,?,?),max(?,id,?),coalesce(?,?,id) FROM copies '
                                 'WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in range(6)]
                        sizes = [L(4) for _ in params]
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else vi)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(sizes[number-1]))
                            check(number, vi)
                        for target in (300, 303):
                            for param in params:
                                param.value = target
                            sizes[4].value, sizes[5].value = (-1, -1) if target == 300 else (-1, 4)
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (min(key, target), max(key, target), key if target == 300 else target)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Variadic argument {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra variadic argument row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 7):
                            check(number, fallback if legacy else vi)
                        log('PASS variadic argument execution', route, '300 then 303 with NULL')
                        conditional_results = [
                            ('SELECT CASE WHEN id>0 THEN ? ELSE total END FROM copies', (vp,)),
                            ('SELECT CASE id WHEN ? THEN code ELSE ? END FROM copies', (integer, vl)),
                            ('SELECT CASE WHEN code=? THEN ? WHEN id=? THEN total ELSE ? END FROM copies',
                             (label, vp, integer, vp)),
                            ('SELECT CASE WHEN id>0 THEN ((?)) WHEN id<0 THEN id END FROM copies', (vi,)),
                            ('SELECT CASE WHEN id>0 THEN ? WHEN id<0 THEN NULL ELSE code END FROM copies', (vl,)),
                            ('SELECT CASE WHEN id>0 THEN CASE WHEN id=1 THEN total END ELSE ? END FROM copies', (vp,)),
                            ('SELECT CASE WHEN id>0 THEN ? ELSE CAST(0 AS INTEGER) END FROM copies', (vi,)),
                            ('SELECT CASE WHEN id>0 THEN ? ELSE length(code) END FROM copies', (offset_type,)),
                            ('SELECT iif(code=?,id,?) FROM copies', (label, vi)),
                            ('SELECT if(id=?, ?,code) FROM copies', (integer, vl)),
                            ('SELECT if(id>0,?,id<0,total) FROM copies', (vp,)),
                            ('SELECT iif(id>0,?,id<0,?,total) FROM copies', (vp, vp)),
                            ('SELECT if(id>0,code,id<0,NULL,?) FROM copies', (vl,)),
                            ('SELECT iif(id>0,?,round(total,?)) FROM copies', (double_type, vi)),
                            ('SELECT iif(id>0,?,coalesce(code,code,NULL)) FROM copies', (vl,)),
                            ('SELECT if(c.id=p.qty,?,p.cost) FROM copies c JOIN prices p ON c.id=p.qty', (vp,)),
                            ('WITH x AS (SELECT qty FROM prices) SELECT iif(qty>0,?,qty) FROM x', (vi,)),
                            ('SELECT if(qty,?,qty) FROM prices UNION ALL SELECT iif(id,code,?) FROM copies', (vi, vl)),
                            ('SELECT CASE WHEN id=? THEN ? END FROM copies', (integer, fallback)),
                            ('SELECT CASE WHEN id>0 THEN ? WHEN id<0 THEN code ELSE total END FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN ?+1 ELSE id END FROM copies', (fallback,)),
                            ('SELECT CASE WHEN id>0 THEN ? ELSE id*2 END FROM copies', (fallback,)),
                            ('SELECT if(id>0,?),iif(id>0,?,?) FROM copies', (fallback,) * 3),
                            ('SELECT iif(id>0,?,id<0,total,CAST(0 AS DECIMAL(10,3))) FROM copies', (fallback,)),
                            ('SELECT if(id>0,?,id<0,code,id) FROM copies', (fallback,)),
                            ('SELECT iif(id>0,?,CASE WHEN id>1 THEN ? ELSE id END) FROM copies', (fallback, vi)),
                            ('SELECT CASE WHEN id>0 THEN ? ELSE id END=?,if(id,?,code)=? FROM copies',
                             (vi, fallback, vl, fallback)),
                            ('UPDATE copies SET total=iif(id>0,?,total) WHERE id=? RETURNING CASE id WHEN ? THEN ? ELSE code END',
                             (vp, integer, integer, vl))]
                        for idx, (query, types) in enumerate(conditional_results):
                            log('Conditional result case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            ok(peer_count, stmt, C.byref(reported_count))
                            require(reported_count.value == len(types), f"Conditional case {idx} parameter count")
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS conditional result metadata', route, 'Legacy' if legacy else 'Auto', len(conditional_results))
                        query = ('SELECT CASE WHEN id=301 THEN ? ELSE id END,iif(id=302,?,id),'
                                 'coalesce(if(id=301,?,id),id) FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in range(3)]
                        sizes = [L(4) for _ in params]
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else vi)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(sizes[number-1]))
                            check(number, vi)
                        for target in (300, 303):
                            for param in params:
                                param.value = target
                            sizes[2].value = -1 if target == 300 else 4
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (target if key == 301 else key, target if key == 302 else key,
                                            target if key == 301 and target == 303 else key)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Conditional result {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra conditional result row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 4):
                            check(number, fallback if legacy else vi)
                        log('PASS conditional result execution', route, '300 then 303 with NULL')
                        reverse_comparisons = [
                            ('SELECT ? IN (id,id) FROM copies', (vi,)),
                            ('SELECT ? NOT IN (NULL,total,CAST(0 AS DECIMAL(10,2))) FROM copies', (vp,)),
                            ('SELECT ((?)) IN (code COLLATE NOCASE) FROM copies', (vl,)),
                            ('SELECT ? IN (length(code),count(*)) FROM copies', (offset_type,)),
                            ('SELECT ? IN (id,coalesce(id,NULL)) FROM copies', (vi,)),
                            ('SELECT ? IN (c.id,p.qty) FROM copies c JOIN prices p ON p.qty=c.id', (vi,)),
                            ('SELECT id FROM copies WHERE ? IN (id,id) AND code=?', (vi, label)),
                            ('SELECT ? BETWEEN id AND id FROM copies', (vi,)),
                            ('SELECT ? NOT BETWEEN total AND CAST(0 AS DECIMAL(10,2)) FROM copies', (vp,)),
                            ('SELECT code FROM copies WHERE ? BETWEEN code AND code AND id=?', (vl, integer)),
                            ('SELECT ? BETWEEN min(id,id) AND max(id,id) FROM copies', (vi,)),
                            ('SELECT ? BETWEEN CASE WHEN code=? AND id>? THEN id END AND id FROM copies', (vi, label, integer)),
                            ('SELECT CASE ? WHEN id THEN code END FROM copies', (vi,)),
                            ('SELECT CASE (?) WHEN total THEN ? WHEN total THEN code END FROM copies', (vp, vl)),
                            ('SELECT CASE ? WHEN NULL THEN 0 WHEN code THEN 1 END FROM copies', (vl,)),
                            ('SELECT CASE ? WHEN CASE WHEN code=? THEN id END THEN total ELSE ? END FROM copies',
                             (vi, label, vp)),
                            ('SELECT CASE ? WHEN id THEN CASE ? WHEN code THEN 1 END ELSE 0 END FROM copies', (vi, vl)),
                            ('WITH x AS (SELECT qty FROM prices) SELECT ? IN (qty,qty) FROM x', (vi,)),
                            ('SELECT ? IN (qty,qty) FROM prices UNION ALL SELECT ? BETWEEN code AND code FROM copies',
                             (vi, vl)),
                            ('SELECT ? IN (id,total),? BETWEEN code AND id FROM copies', (fallback, fallback)),
                            ('SELECT ? IN (id,id+1),? BETWEEN total AND total+1 FROM copies', (fallback, fallback)),
                            ('SELECT ? IN (NULL,NULL),? IN (id,?) FROM copies', (fallback,) * 3),
                            ('SELECT ? BETWEEN ? AND id FROM copies', (fallback, fallback)),
                            ('SELECT ? IN (total,CAST(0 AS DECIMAL(11,2))) FROM copies', (fallback,)),
                            ('SELECT CASE ? WHEN id THEN 1 WHEN code THEN 2 END FROM copies', (fallback,)),
                            ('SELECT CASE ? WHEN ? THEN id ELSE ? END FROM copies', (fallback, fallback, vi)),
                            ('SELECT CASE ? WHEN id+1 THEN 1 END,CASE ? WHEN NULL THEN id END FROM copies',
                             (fallback, fallback)),
                            ('UPDATE copies SET total=? WHERE ? IN (id,id) RETURNING CASE ? WHEN code THEN id END',
                             (price, vi, vl))]
                        for idx, (query, types) in enumerate(reverse_comparisons):
                            log('Reverse comparison case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            ok(peer_count, stmt, C.byref(reported_count))
                            require(reported_count.value == len(types), f"Reverse case {idx} parameter count")
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS reverse comparison metadata', route, 'Legacy' if legacy else 'Auto', len(reverse_comparisons))
                        query = ('SELECT ? IN (id,CAST(300 AS INTEGER)),? BETWEEN id AND CAST(303 AS INTEGER),'
                                 'CASE ? WHEN CAST(303 AS INTEGER) THEN id ELSE 0 END '
                                 'FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in range(3)]
                        sizes = [L(4) for _ in params]
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else vi)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(sizes[number-1]))
                            check(number, vi)
                        for target in (300, 303):
                            for param in params:
                                param.value = target
                            sizes[2].value = -1 if target == 300 else 4
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (1, 0, 0) if target == 300 else (0, 1, key)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Reverse comparison {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra reverse comparison row')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 4):
                            check(number, fallback if legacy else vi)
                        log('PASS reverse comparison execution', route, '300 then 303 with NULL')
                        mixed_rows = [
                            ('SELECT (id,?)=(?,total) FROM copies', (price, integer)),
                            ('SELECT (?,code)<>(id,?) FROM copies', (integer, label)),
                            ('SELECT (id,?,total)<(?,code,?) FROM copies', (label, integer, price)),
                            ('SELECT (?,code,?)>=(total,?,id) FROM copies', (price, integer, label)),
                            ('SELECT (id,code) IS (id,?) FROM copies', (label,)),
                            ('SELECT (id,?) IS NOT (id,code) FROM copies', (label,)),
                            ('SELECT (id,?) IS DISTINCT FROM (?,code) FROM copies', (label, integer)),
                            ('SELECT (id,?) IS NOT DISTINCT FROM (?,total) FROM copies', (price, integer)),
                            ('SELECT (id,?,?)=(?,code,?) FROM copies', (label, fallback, integer, fallback)),
                            ('SELECT (id,((?)))=(?,code COLLATE NOCASE) FROM copies', (label, integer)),
                            ('SELECT (length(code),?)=(?,round(total,2)) FROM copies', (double_type, offset_type)),
                            ('SELECT (?,id)=(CAST(0 AS DECIMAL(10,2)),?) FROM copies', (vp, integer)),
                            ('SELECT (c.id,?)=(?,p.id) FROM copies c JOIN prices p ON p.qty=c.id', (label, integer)),
                            ('WITH x AS (SELECT qty,cost FROM prices) SELECT (qty,?)=(?,cost) FROM x', (vp, vi)),
                            ('SELECT id FROM copies WHERE (code,?)=(?,total) AND id=?', (price, label, integer)),
                            ('SELECT (id,code) IN ((?,code),(id,?)) FROM copies', (integer, label)),
                            ('SELECT (id,total) NOT IN (VALUES (id,?),(?,total)) FROM copies', (price, integer)),
                            ('SELECT (id,total) BETWEEN (?,total) AND (id,?) FROM copies', (integer, price)),
                            ('SELECT (id,code) NOT BETWEEN (id,?) AND (?,code) FROM copies', (label, integer)),
                            ('SELECT (id,?) IN (VALUES (?,code)) FROM copies', (label, integer)),
                            ('SELECT (id,?) IN ((?,code),(?,total)) FROM copies', (fallback, integer, integer)),
                            ('SELECT (?,code) BETWEEN (total,?) AND (id,?) FROM copies', (fallback, label, label)),
                            ('SELECT (id,?)=(?,total+1) FROM copies', (fallback, fallback)),
                            ('SELECT (id,?)=(?+1,total) FROM copies', (fallback, fallback)),
                            ('SELECT (id,total) IN ((?,total),(id+1,?)) FROM copies', (fallback, fallback)),
                            ('SELECT (id,total) BETWEEN (?,total) AND (id+1,?) FROM copies', (fallback, fallback)),
                            ('SELECT (id,?)=(?,code) FROM copies UNION ALL SELECT (?,qty)=(cost,?) FROM prices',
                             (label, integer, price, integer)),
                            ('UPDATE copies SET total=? WHERE (id,?)=(?,code) RETURNING (code,?)=(?,total)',
                             (price, label, integer, price, label))]
                        for idx, (query, types) in enumerate(mixed_rows):
                            log('Mixed row case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            ok(peer_count, stmt, C.byref(reported_count))
                            require(reported_count.value == len(types), f"Mixed row case {idx} parameter count")
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS mixed row metadata', route, 'Legacy' if legacy else 'Auto', len(mixed_rows))
                        query = ('SELECT (id,?)>(?,id),(id,id) IN ((id,?),(id,id)),'
                                 '(id,id) BETWEEN (id,?) AND (id,id) FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in range(4)]
                        sizes = [L(4) for _ in params]
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else integer)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(sizes[number-1]))
                            check(number, vi)
                        for target in (300, 303):
                            for param in params:
                                param.value = target
                            sizes[2].value = -1 if target == 300 else 4
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (1, 1, 1) if target == 300 else (0, 1, 0)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Mixed row {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra mixed row result')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 5):
                            check(number, fallback if legacy else integer)
                        log('PASS mixed row execution', route, '300 then 303 with NULL')
                        row_consensus = [
                            ('SELECT (?,?) IN ((id,code),(id,code)) FROM copies', (vi, vl)),
                            ('SELECT (?,?) NOT IN (VALUES (total,id),(total,id)) FROM copies', (vp, vi)),
                            ('SELECT (?,?) BETWEEN (code,total) AND (code,total) FROM copies', (vl, vp)),
                            ('SELECT (?,?) NOT BETWEEN (id,total) AND (id,total) FROM copies', (vi, vp)),
                            ('SELECT (id,?) IN ((?,code),(?,code)) FROM copies', (vl, integer, integer)),
                            ('SELECT (?,code) BETWEEN (total,?) AND (total,?) FROM copies', (vp, label, label)),
                            ('SELECT (?,?,?) IN ((id,total,code),(id,total,code),(id,total,code)) FROM copies',
                             (vi, vp, vl)),
                            ('SELECT (((?)),?) IN (((id),code),(id,code COLLATE NOCASE)) FROM copies', (vi, vl)),
                            ('SELECT (?,?) IN ((id,code),(CAST(0 AS INTEGER),CAST(0 AS VARCHAR(40)))) FROM copies',
                             (vi, vl)),
                            ('SELECT (?,?) IN ((length(code),round(total,2)),(length(code),round(total,?))) FROM copies',
                             (offset_type, double_type, vi)),
                            ('SELECT (?,?) IN ((id,code),(coalesce(id,id),ifnull(code,code))) FROM copies', (vi, vl)),
                            ('SELECT (?,?) BETWEEN (id,total) AND (CASE WHEN code=? THEN id END,total) FROM copies',
                             (vi, vp, label)),
                            ('SELECT (?,?) IN ((c.id,p.cost),(p.qty,c.total)) FROM copies c JOIN prices p ON c.id=p.qty',
                             (vi, vp)),
                            ('WITH x AS (SELECT qty,cost FROM prices) SELECT (?,?) IN ((qty,cost),(qty,cost)) FROM x',
                             (vi, vp)),
                            ('SELECT id FROM copies WHERE (?,?) IN ((id,code),(id,code)) AND total=?', (vi, vl, price)),
                            ('SELECT (?,?) IN ((id,total),(code,total)) FROM copies', (fallback, vp)),
                            ('SELECT (?,?) IN ((id,total),(id,code),(id,total)) FROM copies', (vi, fallback)),
                            ('SELECT (?,?) BETWEEN (total,id) AND (CAST(0 AS DECIMAL(11,2)),id) FROM copies',
                             (fallback, vi)),
                            ('SELECT (?,?) IN ((id,total),(id,CAST(0 AS DECIMAL(10,3)))) FROM copies', (vi, fallback)),
                            ('SELECT (?,?) IN ((id,total),(?,total)) FROM copies', (fallback, vp, fallback)),
                            ('SELECT (?,?) BETWEEN (?,code) AND (id,code) FROM copies', (fallback, vl, fallback)),
                            ('SELECT (?,?) IN ((id,code),(coalesce(id,?),code)) FROM copies', (fallback, vl, integer)),
                            ('SELECT (?,?) IN ((id,code),(id+1,code)) FROM copies', (fallback, fallback)),
                            ('SELECT (?,?) BETWEEN (id,code) AND (id,code||code) FROM copies', (fallback, fallback)),
                            ('SELECT (?,?) IN (VALUES ' + ','.join(['(id,code)'] * 60) + ') FROM copies', (vi, vl)),
                            ('SELECT (?,?) IN ((id,code),(id,code)) FROM copies UNION ALL '
                             'SELECT (?,?) BETWEEN (cost,qty) AND (cost,qty) FROM prices', (vi, vl, vp, vi)),
                            ('SELECT (?,?) IN ((id,total),(id,iif(id>0,total,code))) FROM copies', (vi, fallback)),
                            ('UPDATE copies SET total=? WHERE (?,?) BETWEEN (id,code) AND (id,code) '
                             'RETURNING (?,?) IN ((code,total),(code,total))', (price, vi, vl, vl, vp))]
                        for idx, (query, types) in enumerate(row_consensus):
                            log('Row consensus case', route, legacy, idx)
                            ok(prepare, stmt, wide(query), -3)
                            ok(peer_count, stmt, C.byref(reported_count))
                            require(reported_count.value == len(types), f"Row consensus case {idx} parameter count")
                            for number, item in enumerate(types, 1):
                                check(number, fallback if legacy else item)
                        log('PASS row consensus metadata', route, 'Legacy' if legacy else 'Auto', len(row_consensus))
                        query = ('SELECT (?,?) IN ((id,id),(CAST(300 AS INTEGER),CAST(300 AS INTEGER))),'
                                 'CASE WHEN (?,?) BETWEEN (id,id) AND (CAST(303 AS INTEGER),CAST(303 AS INTEGER)) THEN 1 ELSE 0 END,'
                                 'id FROM copies WHERE id IN (301,302) ORDER BY id')
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in range(4)]
                        sizes = [L(4) for _ in params]
                        for number, param in enumerate(params, 1):
                            check(number, fallback if legacy else vi)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(param), 4, C.byref(sizes[number-1]))
                            check(number, vi)
                        for target in (300, 303):
                            for param in params:
                                param.value = target
                            sizes[2].value = -1 if target == 300 else 4
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                expected = (1, 0, key) if target == 300 else (0, 1, key)
                                for number, want in enumerate(expected, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == want,
                                            f'Row consensus {number} got {actual.value} expected {want}')
                            require(fetch(stmt) == 100, 'Extra row consensus result')
                            ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number in range(1, 5):
                            check(number, fallback if legacy else vi)
                        log('PASS row consensus execution', route, '300 then 303 with NULL')
                        # Cross product of operators, operand order and statement contexts.
                        extended = []
                        def scenario(group, query, *types):
                            extended.append((group, query, types))

                        for name, decl in [('id', integer), ('total', price), ('code', label)]:
                            for op in ('IN', 'NOT IN'):
                                for items in ('?,NULL,?', "1,?,2.5,?", "'a',?,CAST(? AS INTEGER),?",
                                              f'{name},?,coalesce({name},{name}),?'):
                                    scenario('list', f'SELECT {name} {op} ({items}) FROM copies',
                                             *((decl, vi, decl) if 'CAST' in items else (decl, decl)))
                            for op in ('BETWEEN', 'NOT BETWEEN'):
                                for bounds in ('? AND 10', '-1 AND ?', 'NULL AND ?', "? AND 'z'",
                                               f'{name} AND ?', f'? AND max({name},{name})'):
                                    scenario('bounds', f'SELECT {name} {op} {bounds} FROM copies', decl)
                        for op in ('=', '<>', '<=', '>=', 'IS', 'IS NOT', 'IS DISTINCT FROM', 'IS NOT DISTINCT FROM'):
                            scenario('row', f'SELECT (id,code,total) {op} (?,NULL,?) FROM copies', integer, price)
                            scenario('row', f"SELECT (?,code,?) {op} (total,'x',id) FROM copies", price, integer)
                            scenario('subquery', f'SELECT ? {op} (SELECT total FROM copies WHERE id=?)', vp, integer)
                            scenario('subquery', f'SELECT (SELECT code FROM copies WHERE total=?) {op} ?', price, vl)
                            scenario('subquery', f'SELECT (?,?) {op} (SELECT id,total FROM copies WHERE code=?)',
                                     vi, vp, label)
                        for op in ('IN', 'NOT IN'):
                            scenario('subquery', f'SELECT ? {op} (SELECT code FROM copies WHERE id=?)', vl, integer)
                            scenario('subquery', f'SELECT (?,?) {op} (SELECT total,id FROM copies WHERE code=?)',
                                     vp, vi, label)
                            scenario('row', f"SELECT (id,code) {op} ((?,'a'),(42,?)) FROM copies", integer, label)
                            scenario('row', f'SELECT (?,?) {op} ((id,NULL),(NULL,code)) FROM copies', vi, vl)
                        scenario('row', 'SELECT (id,total) BETWEEN (0,?) AND (?,200.5) FROM copies', price, integer)
                        scenario('row', 'SELECT (?,?) IN ((NULL,total),(NULL,total)) FROM copies', fallback, vp)
                        scenario('row', 'SELECT (?,?) IN ((id,total),(1,total)) FROM copies', fallback, vp)
                        scenario('list', 'SELECT total IN (round(1,?),?,CAST(? AS INTEGER)) FROM copies', vi, price, vi)
                        scenario('list', 'SELECT id IN (?,coalesce(?,id),?) FROM copies', integer, integer, integer)
                        scenario('list', 'SELECT total BETWEEN CAST(? AS INTEGER) AND ? FROM copies', vi, price)
                        scenario('list', 'SELECT id IN (?,abs(?),?+1) FROM copies', integer, fallback, fallback)
                        scenario('list', 'SELECT id IN (SELECT ?) FROM copies', fallback)
                        scenario('list', 'SELECT id IN (VALUES (?),(?)) FROM copies', integer, integer)
                        scenario('list', 'SELECT ? IN (VALUES (id),(id)) FROM copies', vi)
                        scenario('list', 'SELECT ? IN (VALUES (id),(total)) FROM copies', fallback)
                        scenario('list', 'SELECT id IN (VALUES (?),(CAST(? AS INTEGER))) FROM copies', integer, vi)
                        scenario('list', 'SELECT id NOT IN (?,?,?) + 1 FROM copies', fallback, fallback, fallback)
                        scenario('subquery', 'WITH x AS (SELECT id,code FROM copies) SELECT (?,?) IN (SELECT * FROM x)', vi, vl)
                        scenario('subquery', 'SELECT ? IN (SELECT qty FROM price_view)', vi)
                        scenario('subquery', 'SELECT ? IN (SELECT id FROM copies UNION SELECT code FROM copies)', fallback)
                        scenario('subquery', 'SELECT ? IN (SELECT id+1 FROM copies)', fallback)
                        scenario('subquery', 'SELECT (?,?) IN (SELECT code,total+1 FROM copies)', vl, fallback)
                        scenario('subquery', 'SELECT ?=(SELECT c.id) FROM copies c', fallback)
                        scenario('subquery', 'SELECT ?=(SELECT total FROM copies WHERE id=? ORDER BY id LIMIT ?)', vp, integer, page)
                        scenario('subquery', 'SELECT ?=(SELECT qty FROM prices WHERE id=c.code) FROM copies c', fallback)
                        scenario('subquery', 'SELECT ?=(SELECT id FROM copies)+1', fallback)
                        scenario('subquery', 'SELECT ? BETWEEN (SELECT id FROM copies) AND (SELECT qty FROM prices)', vi)
                        scenario('subquery', 'SELECT (SELECT total FROM copies) IN (?,?)', vp, vp)
                        scenario('subquery', 'SELECT ?=(SELECT qty FROM prices) UNION ALL SELECT ? IN (SELECT id FROM prices)', vi, vl)
                        scenario('subquery', 'UPDATE copies SET total=? WHERE ? IN (SELECT qty FROM prices) RETURNING id=?',
                                 price, vi, integer)
                        for op in ('&', '|', '<<', '>>'):
                            scenario('bits', f'SELECT ? {op} ?, ((?)) {op} 1, 1 {op} ((?))', *([offset_type] * 4))
                            scenario('bits', f'SELECT (?+1) {op} ?, ? {op} (?*2)', fallback, offset_type, offset_type, fallback)
                            scenario('bits', f'SELECT ?+1 {op} ?, ? {op} ?*2', fallback, offset_type, offset_type, fallback)
                        scenario('bits', 'SELECT ~?,~((?)),~(?+1),? || ?,? < ?', offset_type, offset_type, *([fallback] * 5))
                        scenario('bits', 'SELECT CAST(? AS INTEGER) & CAST(? AS DECIMAL(10,2))', vi, vp)
                        scenario('bits', "SELECT '? & ?', ? /* << ? */ ,? <> ?, ? <= ?, ? >= ?", *([fallback] * 7))
                        scenario('args', 'SELECT round(?),round(?,?),round(?+1,?)', double_type, double_type, vi, fallback, vi)
                        scenario('args', 'SELECT sqlite_compileoption_get(?), json_valid(?,?)', vi, fallback, vi)
                        scenario('args', "SELECT x'ABCD'=?,?=X'',X'00' IN (?,?)", *([binary_type] * 4))
                        scenario('args', "SELECT coalesce(x'00',zeroblob(?))=?,min(?,x'0102')", offset_type, binary_type, binary_type)
                        if math_enabled:
                            for name in ('ln log log10 log2 exp acos asin atan cos sin tan cosh sinh tanh '
                                         'acosh asinh atanh sqrt radians degrees ceil ceiling floor trunc').split():
                                scenario('math', f'SELECT {name}(?),{name}(((?))),{name}(?+1)', double_type, double_type, fallback)
                            for name in ('pow', 'power', 'mod', 'atan2', 'log'):
                                scenario('math', f'SELECT {name}(?,?),{name}(CAST(? AS INTEGER),?)',
                                         double_type, double_type, vi, double_type)
                        for expr, decl in [('CAST(1 AS INTEGER)', vi), ('length(1)', offset_type),
                                           ('round(1)', double_type), ('zeroblob(1)', binary_type)]:
                            scenario('values', f'VALUES ({expr}=?),(?={expr})', decl, decl)
                            scenario('values', f'INSERT INTO copies VALUES (?, ?, {expr}=?)', integer, label, decl)
                            scenario('values', f'INSERT INTO copies SELECT ?,?,coalesce(?,{expr})', integer, label, decl)
                            scenario('values', f'VALUES (CASE WHEN {expr}=? THEN ? ELSE {expr} END)', decl, decl)
                            scenario('values', f'WITH x(v) AS (VALUES ({expr}=?)) SELECT * FROM x', decl)
                            scenario('nested', f'SELECT abs({expr}=?),coalesce(1,?={expr})', decl, decl)
                            scenario('nested', f'SELECT ({expr}=?) AS matched FROM copies WHERE id=?', decl, integer)
                            if 'MultiStatements=1;' in settings:
                                scenario('batch', f'SELECT ?; SELECT {expr}=?; VALUES (?={expr})', fallback, decl, decl)
                                scenario('batch', f'SELECT 1; SELECT coalesce(?,{expr}),total=? FROM copies', decl, fallback)
                        scenario('nested', 'SELECT count(id=?) FROM copies WHERE code=?', integer, label)
                        scenario('nested', 'SELECT coalesce(id=?,total=?),abs(code=?) FROM copies', integer, price, label)
                        scenario('nested', 'SELECT CASE WHEN id=? THEN total=? ELSE code=? END FROM copies', integer, price, label)
                        scenario('nested', 'SELECT iif(id=?,total=?,code=?) FROM copies', integer, price, label)
                        scenario('nested', 'UPDATE copies SET total=(id=?) WHERE code=? RETURNING abs(total=?)', integer, label, price)
                        scenario('nested', 'SELECT abs(id+1=?),coalesce(1,code=?||code) FROM copies', fallback, fallback)
                        scenario('nested', 'SELECT total=? matched,code=? [flag] FROM copies', price, label)
                        scenario('nested', 'SELECT ? IS DISTINCT FROM total matched FROM copies', price)
                        scenario('nested', 'SELECT id=? AND code=? both_match FROM copies', integer, label)
                        scenario('nested', 'SELECT ? IN (SELECT ?),CASE WHEN ? THEN ? END', *([fallback] * 4))
                        scenario('nested', 'SELECT ?, ?, ?, ? FROM copies', *([fallback] * 4))
                        if 'MultiStatements=1;' in settings:
                            scenario('batch', 'SELECT 1; SELECT round(?,?),?<<?,json_valid(?,?)',
                                     double_type, vi, offset_type, offset_type, fallback, vi)
                            scenario('batch', 'SELECT 1; SELECT ?=(SELECT id FROM copies),?=length(1)', fallback, offset_type)
                            scenario('batch', 'SELECT 1; SELECT ?=id FROM copies WHERE code=?', fallback, fallback)
                        # Check column size and decimal digits in both directions, including
                        # the time precision field that is distinct from numeric scale.
                        declarations = {
                            'INTEGER': vi, 'SMALLINT': (5, 5, 0, 2), 'TINYINT': (-6, 3, 0, 2),
                            'BOOLEAN': (-7, 1, 0, 2), 'BIGINT': offset_type,
                            'BIG INT': offset_type, 'UNSIGNED BIG INT': offset_type,
                            'REAL': double_type, 'DOUBLE PRECISION': double_type,
                            'NUMERIC(38,18)': (2, 38, 18, 2), 'DECIMAL(38,0)': (3, 38, 0, 2),
                            'DECIMAL(1,1)': (3, 1, 1, 2), 'DECIMAL(39,2)': fallback,
                            'NUMERIC(4,5)': fallback, 'VARCHAR(40)': vl, 'CHARACTER VARYING(40)': vl,
                            'NATIVE CHARACTER(40)': vl, 'NATIONAL CHARACTER VARYING(40)': vl,
                            'VARYING CHARACTER(40)': vl, 'BLOB(30)': (-2, 30, 0, 2),
                            'VARBINARY(12)': (-3, 12, 0, 2), 'LONGVARBINARY': binary_type,
                            'DATE': (91, 10, 0, 2), 'TIME': (92, 8, 0, 2),
                            'TIMESTAMP': (93, 23, 3, 2), 'DATETIME': (93, 23, 3, 2),
                        }
                        for digits in range(10):
                            declarations[f'TIME({digits})'] = (92, 9+digits if digits else 8, digits, 2)
                            declarations[f'TIMESTAMP({digits})'] = (93, 20+digits if digits else 19, digits, 2)
                        for declaration, item in declarations.items():
                            scenario('type', f'SELECT CAST(? AS {declaration}),CAST(1 AS {declaration})=?,'
                                     f'?=CAST(1 AS {declaration})', item, item, item)
                            if 'MultiStatements=1;' in settings:
                                scenario('batch type', f'SELECT 1; SELECT CAST(? AS {declaration}),'
                                         f'CAST(1 AS {declaration})=?', item, item)
                        sql(db, 'CREATE TEMP TABLE precision_test(d DATE NOT NULL, t TIME(3), ts TIMESTAMP(6),'
                                ' amount NUMERIC(19,4), b VARBINARY(12))')
                        temporal = ((91, 10, 0, 0), (92, 12, 3, 1), (93, 26, 6, 1), (2, 19, 4, 1), (-3, 12, 0, 1))
                        scenario('table', 'INSERT INTO precision_test VALUES(?,?,?,?,?)', *temporal)
                        scenario('table', 'INSERT INTO precision_test(t,amount,ts,d,b) VALUES(?,?,?,?,?)',
                                 *(temporal[num] for num in (1, 3, 2, 0, 4)))
                        scenario('table', 'UPDATE precision_test SET d=?,t=?,ts=?,amount=? WHERE b=?', *temporal)
                        scenario('table', 'SELECT (d,t,ts,amount,b)=(?,?,?,?,?) FROM precision_test', *temporal)
                        scenario('table', 'SELECT * FROM precision_test WHERE d=? AND t=? AND ts=? AND amount=? AND b=?',
                                 *temporal)
                        for name, item in [('id', integer), ('code', label), ('total', price)]:
                            col = f'temp.copies.[{name}]'
                            scenario('qualified', f'SELECT {col}=?,?={col} FROM temp.copies', item, item)
                            scenario('qualified', f'SELECT * FROM copies WHERE {col} BETWEEN ? AND ?', item, item)
                            scenario('qualified', f'SELECT {col} IN (1,?,NULL,?) FROM copies', item, item)
                            scenario('qualified', f'SELECT coalesce({col},NULL)=? FROM copies', item[:3] + (2,))
                        scenario('qualified', 'SELECT [other db].[p q].[item name]=? FROM [other db].[p q]', label)
                        scenario('qualified', 'SELECT (temp.copies.id,temp.copies.total)=(?,?) FROM copies', integer, price)
                        scenario('qualified', 'SELECT * FROM prices JOIN copies ON temp.prices.qty=? WHERE temp.copies.code=?',
                                 integer, label)
                        scenario('guard', 'SELECT abs(?) & 1,length(?) | 2, ? || ? & 1, 1 & ? || ?', *([fallback] * 6))
                        scenario('guard', "SELECT 'x''01''',? AS [x],? AS [<<],'? << ?'", fallback, fallback)
                        scenario('guard', 'SELECT id IS DISTINCT FROM code,? IS NOT DISTINCT FROM code FROM copies', label)
                        scenario('guard', 'SELECT id=? COLLATE BINARY,?=code COLLATE NOCASE FROM copies', integer, label)
                        scenario('guard', 'SELECT abs(id)=?, (?+id)*2=total FROM copies', fallback, fallback)
                        scenario('guard', 'SELECT ? IN (SELECT ? UNION ALL SELECT id FROM copies)', fallback, fallback)
                        scenario('guard', 'SELECT coalesce((SELECT id FROM copies),NULL)=?', vi)
                        scenario('guard', 'SELECT ? = (SELECT code FROM copies WHERE id IN (SELECT qty FROM prices WHERE cost=?))',
                                 vl, price)
                        scenario('guard', 'SELECT ? IN (SELECT id FROM copies WHERE code=? ORDER BY id LIMIT ?)', vi, label, page)
                        for idx, (group, query, types) in enumerate(extended):
                            try:
                                ok(prepare, stmt, wide(query), -3)
                                ok(peer_count, stmt, C.byref(reported_count))
                                require(reported_count.value == len(types), f'Extended case {idx} parameter count')
                                for number, item in enumerate(types, 1):
                                    check(number, fallback if legacy else item)
                            except Exception:
                                log('Extended metadata case', route, legacy, idx, group, query)
                                raise
                        log('PASS extended metadata', route, 'Legacy' if legacy else 'Auto', len(extended))
                        # Prepare once, bind different SQL types, execute twice and
                        # check that SQL_RESET_PARAMS restores the inferred IPD.
                        batch_run = 'MultiStatements=1;' in settings
                        query = ("SELECT CASE WHEN id IN (?,NULL,300) THEN 1 ELSE 0 END,"
                                 "? IN (SELECT id FROM copies WHERE id=?),? << 1,round(?,?),"
                                 "json_valid('[]',?),coalesce(?,CAST(0 AS INTEGER)),abs(id=?) "
                                 "FROM copies WHERE id IN (301,302) ORDER BY id")
                        expected = (integer, vi, integer, offset_type, double_type, vi, vi, vi, integer)
                        if batch_run:
                            query += '; SELECT CAST(302 AS INTEGER)=?,? & 7'
                            expected += (vi, offset_type)
                        ok(prepare, stmt, wide(query), -3)
                        params = [I() for _ in expected]
                        sizes = [L(4) for _ in params]
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                            ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(params[number-1]),
                               4, C.byref(sizes[number-1]))
                            check(number, vi)
                        for target in (301, 302):
                            args = (target, target, 301, target, target, 0, 1, target, target)
                            if batch_run:
                                args += (target, target)
                            for param, arg in zip(params, args):
                                param.value = arg
                            sizes[7].value = -1 if target == 301 else 4
                            ok(fn('SQLExecute', P), stmt)
                            for key in (301, 302):
                                ok(fetch, stmt)
                                want = (key == target, target == 301, target*2, target, 1,
                                        0 if target == 301 else target, key == target)
                                for number, value in enumerate(want, 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == value,
                                            f'Extended column {number}: {actual.value} expected {value}')
                            require(fetch(stmt) == 100, 'Extra extended row')
                            if batch_run:
                                more_results = fn('SQLMoreResults', P)
                                ok(more_results, stmt)
                                ok(fetch, stmt)
                                for number, value in enumerate((target == 302, target & 7), 1):
                                    ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                    require(length.value == 4 and actual.value == value, 'Wrong deferred value')
                                require(more_results(stmt) == 100, 'Extra extended result')
                            else:
                                ok(free_st, stmt, 0)
                        ok(free_st, stmt, 3)
                        for number, item in enumerate(expected, 1):
                            check(number, fallback if legacy else item)
                        log('PASS extended execution', route, 'batch' if batch_run else 'single',
                            '301 then 302, NULL and reset')
                        if 'MultiStatements=1;' in settings:
                            batch_casts = [
                                ('SELECT CAST(? AS INTEGER); SELECT CAST(? AS DECIMAL(10,2))', (vi, vp)),
                                ('SELECT 1; SELECT CAST((?) AS VARCHAR(40)),?', (vl, fallback)),
                                ('SELECT ?,CAST(? AS INTEGER); SELECT ?; SELECT CAST(? AS VARCHAR(40))',
                                 (fallback, vi, fallback, vl)),
                                ("SELECT '?;'; /* ?; */ SELECT CAST(? AS INTEGER); -- ?;\n SELECT ?", (vi, fallback)),
                                ('; SELECT CAST(? AS INTEGER); ; SELECT CAST(? AS DECIMAL(10,2)); ;', (vi, vp)),
                                ('SELECT CAST(?+1 AS INTEGER); SELECT CAST(((?)) AS INTEGER)', (fallback, vi)),
                                ('SELECT ?; SELECT CAST(? AS DECIMAL(39,2)); SELECT CAST(? AS INTEGER)',
                                 (fallback, fallback, vi)),
                                ('SELECT 1; CREATE TEMP TABLE later(v INTEGER); '
                                 'INSERT INTO later VALUES(CAST(? AS INTEGER)); SELECT v FROM later', (vi,)),
                                ('SELECT 1; UPDATE copies SET total=? RETURNING CAST(? AS INTEGER)', (fallback, vi)),
                                ('SELECT id FROM copies WHERE total=?; SELECT CAST(? AS INTEGER)', (price, vi)),
                                ('SELECT CAST(? AS INTEGER); SELECT 2; SELECT 3', (vi,)),
                                ('SELECT 1; SELECT CAST(? AS VARCHAR(40)); SELECT CAST(? AS INTEGER)', (vl, vi))]
                            for idx, (query, types) in enumerate(batch_casts):
                                log('Batch cast case', route, legacy, idx)
                                ok(prepare, stmt, wide(query), -3)
                                for number, item in enumerate(types, 1):
                                    check(number, fallback if legacy else item)
                            log('PASS batch cast metadata', route, 'Legacy' if legacy else 'Auto', len(batch_casts))
                            sql(db, "SELECT count(*) FROM sqlite_temp_master WHERE name='later'", 0)
                            more = fn('SQLMoreResults', P)
                            query = ('SELECT CAST(? AS INTEGER); UPDATE copies SET total=CAST(? AS DECIMAL(10,2)) '
                                     'WHERE id=301; SELECT total+CAST(? AS INTEGER) FROM copies WHERE id=301')
                            ok(prepare, stmt, wide(query), -3)
                            expected = (vi, vp, vi)
                            values = [I() for _ in expected]
                            length = L(4)
                            for args, before in [((6, 88, 1), 91), ((7, 71, 2), 91), ((8, 91, 5), 71)]:
                                for number, item in enumerate(expected, 1):
                                    check(number, fallback if legacy else item)
                                    values[number-1].value = args[number-1]
                                    ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                                    check(number, (4, 10, 0, 2))
                                ok(fn('SQLExecute', P), stmt)
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == args[0], 'Wrong first batch value')
                                sql(db, 'SELECT total FROM copies WHERE id=301', before)
                                if args[0] == 6:
                                    ok(free_st, stmt, 0)
                                    sql(db, 'SELECT total FROM copies WHERE id=301', before)
                                    ok(free_st, stmt, 3)
                                    log('PASS batch cast close', route, before)
                                    continue
                                ok(more, stmt)
                                sql(db, 'SELECT total FROM copies WHERE id=301', args[1])
                                ok(more, stmt)
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == args[1] + args[2], 'Wrong final batch value')
                                require(more(stmt) == 100, 'Unexpected extra batch result')
                                ok(free_st, stmt, 3)
                                for number, item in enumerate(expected, 1):
                                    check(number, fallback if legacy else item)
                            ok(prepare, stmt, wide('SELECT ?'), -3)
                            check(1, fallback)
                            log('PASS batch cast execution', route, '7/73 8/96')
                            batch_sources = [
                                ('SELECT id FROM copies WHERE total=?; SELECT id FROM copies WHERE total=?',
                                 (price, fallback)),
                                ('SELECT id FROM prices WHERE id=? LIMIT ?; SELECT ? LIMIT ? OFFSET ?',
                                 (label, page, fallback, page, page)),
                                ('INSERT INTO copies VALUES(?,?,?); SELECT CAST(? AS INTEGER) LIMIT ?,?',
                                 (integer, label, price, vi, page, page)),
                                ('UPDATE copies SET total=? WHERE id=?; DELETE FROM copies WHERE id=?',
                                 (price, integer, fallback)),
                                ('DELETE FROM copies WHERE id=? RETURNING CAST(? AS INTEGER); SELECT ? LIMIT (?)',
                                 (integer, vi, fallback, page)),
                                ('WITH x AS (SELECT id FROM prices WHERE qty=?) SELECT * FROM x WHERE id=?; '
                                 'SELECT CAST(? AS VARCHAR(40)) LIMIT ?', (integer, vl, vl, page)),
                                ('SELECT d.id FROM (SELECT id FROM copies WHERE total=?) d WHERE d.id=?; '
                                 'SELECT ? LIMIT 2 OFFSET ?', (price, vi, fallback, page)),
                                ('SELECT id FROM copies WHERE code=? UNION ALL SELECT id FROM copies WHERE total=?; '
                                 'SELECT 1 UNION ALL SELECT 2 LIMIT ?', (label, price, page)),
                                ('SELECT id FROM copies WHERE id=?; SELECT 1 LIMIT ?+1 OFFSET ?', (integer, fallback, page)),
                                ('SELECT 1; SELECT ? LIMIT ((?)) OFFSET (?); SELECT ? LIMIT ?',
                                 (fallback, page, page, fallback, page)),
                                ("; /* ? */ SELECT id FROM copies WHERE id=?; -- ?;\n SELECT 'LIMIT ?' LIMIT ?",
                                 (integer, page)),
                                ('SELECT 1; CREATE TEMP TABLE later(v INTEGER); SELECT v FROM later WHERE v=? LIMIT ?',
                                 (fallback, page)),
                                ('SELECT 1; SELECT (SELECT 1 LIMIT ?) LIMIT ?', (page, page)),
                                ('SELECT 1; SELECT 1 LIMIT CAST(? AS INTEGER) OFFSET ?', (vi, page)),
                                ('SELECT 1; SELECT 1 LIMIT ?,?+1; SELECT ?', (page, fallback, fallback)),
                                ('SELECT * FROM json_each(?); SELECT CAST(? AS INTEGER) LIMIT ?', (fallback, vi, page))]
                            for idx, (query, types) in enumerate(batch_sources):
                                log('Batch source case', route, legacy, idx)
                                ok(prepare, stmt, wide(query), -3)
                                for number, item in enumerate(types, 1):
                                    check(number, fallback if legacy else item)
                            log('PASS batch source metadata', route, 'Legacy' if legacy else 'Auto', len(batch_sources))
                            sql(db, "SELECT count(*) FROM sqlite_temp_master WHERE name='later'", 0)
                            query = ('SELECT total FROM copies WHERE id=?; '
                                     'SELECT id FROM copies WHERE id IN (301,302) ORDER BY id LIMIT ? OFFSET ?')
                            ok(prepare, stmt, wide(query), -3)
                            expected = (integer, page, page)
                            for args, want in [((301, 1, 1), (91, 302)), ((302, 1, 0), (62, 301))]:
                                for number, item in enumerate(expected, 1):
                                    check(number, fallback if legacy else item)
                                    values[number-1].value = args[number-1]
                                    ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                                    check(number, (4, 10, 0, 2))
                                ok(fn('SQLExecute', P), stmt)
                                for pos, result in enumerate(want):
                                    if pos:
                                        ok(more, stmt)
                                    ok(fetch, stmt)
                                    ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                    require(actual.value == result, f'Batch source {actual.value} expected {result}')
                                    require(fetch(stmt) == 100, 'Unexpected extra batch source row')
                                require(more(stmt) == 100, 'Unexpected extra batch source result')
                                ok(free_st, stmt, 3)
                                for number, item in enumerate(expected, 1):
                                    check(number, fallback if legacy else item)
                            log('PASS batch source execution', route, '91/302 62/301')
                            query = ('SELECT 1; CREATE TEMP TABLE batch_later(v INTEGER); '
                                     'INSERT INTO batch_later VALUES(?); SELECT v FROM batch_later LIMIT ?')
                            ok(prepare, stmt, wide(query), -3)
                            check(1, fallback)
                            check(2, fallback if legacy else page)
                            sql(db, "SELECT count(*) FROM sqlite_temp_master WHERE name='batch_later'", 0)
                            for number, value in enumerate((47, 1), 1):
                                values[number-1].value = value
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            sql(db, "SELECT count(*) FROM sqlite_temp_master WHERE name='batch_later'", 0)
                            ok(more, stmt)
                            sql(db, 'SELECT count(*) FROM batch_later', 0)
                            ok(more, stmt)
                            sql(db, 'SELECT count(*) FROM batch_later WHERE v=47', 1)
                            ok(more, stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(actual.value == 47, 'Wrong deferred table value')
                            require(more(stmt) == 100, 'Unexpected extra DDL result')
                            ok(free_st, stmt, 3)
                            check(1, fallback)
                            check(2, fallback if legacy else page)
                            log('PASS batch deferred table', route, 'absent empty 47')
                            batch_pages = [
                                ('SELECT -1' + '+1' * 252 + ' LIMIT ?', (page,)),
                                ('SELECT -1' + '+1' * 253 + ' LIMIT ?', (fallback,)),
                                ('SELECT 1 LIMIT (SELECT 1 LIMIT ?)+? OFFSET (?)', (page, fallback, page)),
                                ('INSERT INTO batch_later SELECT id FROM copies LIMIT ? RETURNING v,?,?',
                                 (page, fallback, fallback)),
                                ('SELECT (SELECT 1 LIMIT ?) LIMIT ?', (page, page)),
                                ('SELECT (SELECT ? LIMIT ? OFFSET ?), (SELECT ? LIMIT ?,?)',
                                 (fallback, page, page, fallback, page, page)),
                                ('SELECT * FROM (SELECT id FROM copies LIMIT ((?))) x LIMIT ? OFFSET ?',
                                 (page, page, page)),
                                ('WITH x AS (SELECT id FROM copies LIMIT ?) SELECT id FROM x LIMIT ?,?',
                                 (page, page, page)),
                                ('WITH x AS (SELECT ? LIMIT ?), y AS (SELECT * FROM x LIMIT ?) '
                                 'SELECT * FROM y LIMIT ? OFFSET ?', (fallback, page, page, page, page)),
                                ('WITH RECURSIVE x(n) AS (VALUES(1) UNION ALL SELECT n+1 FROM x LIMIT ?) '
                                 'SELECT n FROM x LIMIT ?', (page, page)),
                                ('INSERT INTO batch_later SELECT id FROM copies ORDER BY id LIMIT ? OFFSET ?',
                                 (page, page)),
                                ('INSERT INTO batch_later SELECT id FROM copies LIMIT ? RETURNING v,?', (page, fallback)),
                                ('REPLACE INTO batch_later SELECT id FROM copies LIMIT ?,?', (page, page)),
                                ('UPDATE copies SET total=(SELECT qty FROM prices LIMIT ?) WHERE id=?', (page, fallback)),
                                ('DELETE FROM copies WHERE id IN (SELECT id FROM copies LIMIT ? OFFSET ?)',
                                 (page, page)),
                                ('VALUES ((SELECT ? LIMIT ?)), ((SELECT 1 LIMIT ?))', (fallback, page, page)),
                                ('SELECT 1 LIMIT (SELECT ? LIMIT ?) OFFSET ?', (fallback, page, page)),
                                ('SELECT (SELECT 1 LIMIT ?+1) LIMIT (?)+1 OFFSET ?', (fallback, fallback, page)),
                                ('SELECT (SELECT ? LIMIT CAST(? AS INTEGER)) LIMIT CAST(? AS DECIMAL(10,2))',
                                 (fallback, vi, vp)),
                                ("SELECT 'LIMIT ?' AS [limit], ? /* LIMIT ? */ LIMIT ?; SELECT ?", (fallback, page, fallback)),
                                ('SELECT (SELECT 1 LIMIT ?), ? AS [offset]; SELECT ?,?', (page, fallback, fallback, fallback)),
                                ('SELECT 1 LIMIT coalesce(?,2) OFFSET (?); SELECT 1 LIMIT ?',
                                 (fallback, page, page)),
                                ('SELECT 1 LIMIT (SELECT 1 LIMIT ?), (SELECT ? LIMIT ?)', (page, fallback, page)),
                                ('SELECT ' + '(SELECT ' * 12 + '1' + ' LIMIT ?)' * 12 + ' LIMIT ?', (page,) * 13)]
                            for idx, (query, types) in enumerate(batch_pages):
                                log('Batch page case', route, legacy, idx)
                                ok(prepare, stmt, wide('SELECT 1; ' + query), -3)
                                for number, item in enumerate(types, 1):
                                    check(number, fallback if legacy else item)
                            log('PASS batch page metadata', route, 'Legacy' if legacy else 'Auto', len(batch_pages))
                            query = ('SELECT 1; WITH x AS (SELECT id FROM copies WHERE id IN (301,302) '
                                     'ORDER BY id LIMIT ? OFFSET ?) INSERT INTO batch_later SELECT id FROM x ORDER BY id LIMIT ?; '
                                     'SELECT v FROM batch_later ORDER BY rowid DESC LIMIT ?')
                            ok(prepare, stmt, wide(query), -3)
                            values = [I() for _ in range(4)]
                            length = L(4)
                            for args, want, count in [((1, 1, 1, 1), 302, 1), ((2, 0, 1, 1), 301, 2)]:
                                for number, arg in enumerate(args, 1):
                                    check(number, fallback if legacy else page)
                                    values[number-1].value = arg
                                    ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                                    check(number, (4, 10, 0, 2))
                                ok(fn('SQLExecute', P), stmt)
                                ok(fetch, stmt)
                                sql(db, 'SELECT count(*) FROM batch_later', count)
                                ok(more, stmt)
                                sql(db, 'SELECT count(*) FROM batch_later', count+1)
                                ok(more, stmt)
                                ok(fetch, stmt)
                                ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == want, f'Batch page {actual.value} expected {want}')
                                require(fetch(stmt) == 100, 'Unexpected second page row')
                                require(more(stmt) == 100, 'Unexpected extra page result')
                                ok(free_st, stmt, 3)
                                for number in range(1, 5):
                                    check(number, fallback if legacy else page)
                            sql(db, 'SELECT count(*) FROM batch_later WHERE v=47', 1)
                            log('PASS batch page execution', route, '47 302 301')
                            query = ('SELECT 1; ' + frame_data + 'SELECT sum(x) OVER (ORDER BY k GROUPS '
                                     'BETWEEN ? PRECEDING AND ? FOLLOWING) FROM v ORDER BY k,x LIMIT ? OFFSET ?')
                            ok(prepare, stmt, wide(query), -3)
                            for number, arg in enumerate((1, 0, 1, 2), 1):
                                check(number, fallback if legacy else page)
                                values[number-1].value = arg
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(more, stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(actual.value == 10, f'Deferred GROUPS result {actual.value}')
                            require(fetch(stmt) == 100, 'Unexpected extra GROUPS row')
                            require(more(stmt) == 100, 'Unexpected extra GROUPS result')
                            ok(free_st, stmt, 3)
                            log('PASS window frame batch', route, 10)
                            query = ('SELECT 1; ' + frame_data + 'SELECT lag(x,?) OVER w + lead(x,?) OVER w '
                                     'FROM v WINDOW w AS (ORDER BY x) ORDER BY x LIMIT ? OFFSET ?')
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate((offset_type, offset_type, page, page), 1):
                                check(number, fallback if legacy else item)
                                values[number-1].value = 1
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(more, stmt)
                            ok(fetch, stmt)
                            ok(data, stmt, 1, 4, C.byref(actual), 4, C.byref(length))
                            require(actual.value == 7, f'Deferred window result {actual.value}')
                            require(fetch(stmt) == 100, 'Unexpected extra window batch row')
                            require(more(stmt) == 100, 'Unexpected extra window batch result')
                            ok(free_st, stmt, 3)
                            log('PASS window argument batch', route, 7)
                            query = ('SELECT 1; SELECT unicode(substr(char(65,?),?,?)),length(zeroblob(?))')
                            ok(prepare, stmt, wide(query), -3)
                            for number, item in enumerate((vi, offset_type, offset_type, offset_type), 1):
                                check(number, fallback if legacy else item)
                                values[number-1].value = (1046, 2, 1, 8)[number-1]
                                ok(bind, stmt, number, 1, 4, 4, 10, 0, C.byref(values[number-1]), 4, C.byref(length))
                            ok(fn('SQLExecute', P), stmt)
                            ok(fetch, stmt)
                            ok(more, stmt)
                            ok(fetch, stmt)
                            for number, want in enumerate((1046, 8), 1):
                                ok(data, stmt, number, 4, C.byref(actual), 4, C.byref(length))
                                require(actual.value == want, f'Deferred scalar result {actual.value}')
                            require(more(stmt) == 100, 'Unexpected extra scalar batch result')
                            ok(free_st, stmt, 3)
                            log('PASS scalar argument batch', route, '1046 8')
                    finally:
                        ok(free_st, stmt, 1)
                finally:
                    ok(disconnect, db)
            finally:
                ok(free_db, db)

        stmt = ipd = None
        for option in ('', 'Legacy', 'Auto'):
            run(driver + 'Database=:memory:;' + (f'ParameterMetadata={option};MultiStatements=1;' if option else ''),
                option == 'Legacy')
        log('PASS parameter metadata', route)
        if driver and sys.platform == 'win32':
            import winreg
            import tempfile
            import sqlite3
            from test_windows_odbc import ODBC_INI, user_dsn
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r'SOFTWARE\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)') as key:
                dll = winreg.QueryValueEx(key, 'Driver')[0]
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / 'metadata.db'
                sqlite3.connect(path).close()
                with user_dsn(winreg, path, dll, 0, 0, 0) as name:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + chr(92) + name,
                                        0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
                        winreg.SetValueEx(key, 'ParameterMetadata', 0, winreg.REG_SZ, 'Legacy')
                    run(f'DSN={name};', True)
                    run(f'DSN={name};ParameterMetadata=Auto;', False)
            log('PASS parameter metadata DSN')

    def ansi_replay():
        import sqlite3
        import tempfile

        ansi = fn('SQLDriverConnectA', P, P, P, S, P, S, P, U)
        info = fn('SQLGetInfoW', P, U, P, S, P)
        encoding = 'mbcs' if sys.platform == 'win32' else 'utf-8'
        handle = P()

        def open_checked(text, api, counted, marker):
            narrow = api == 'A'
            codec = encoding if narrow else 'utf-16le'
            unit = 1 if narrow else 2
            raw = text.encode(codec)
            require(raw.decode(codec) == text, 'Path cannot round-trip through the active code page')
            # A counted call must stop before the malformed suffix.
            buf = C.create_string_buffer(raw + ('Database={' if counted else '').encode(codec)
                                         + bytes(unit))
            out, length = C.create_string_buffer(4096 * unit), S()
            size = len(raw) // unit if counted else -3
            ok(ansi if narrow else connect, handle, None, buf, size, out, 4096, C.byref(length), 0)
            try:
                sql(handle, 'SELECT id FROM target', marker)
                mode = C.create_string_buffer(8)
                ok(info, handle, 25, mode, 8, None)
                require(mode.raw[:2] == b'Y\0', 'ANSI replay lost ReadOnly')
                result = out.raw.decode(codec).split('\0', 1)[0]
                require(len(result.encode(codec)) == length.value * unit,
                        f'{api} output length {length.value} for marker {marker}')
                return result
            finally:
                ok(disconnect, handle)

        with tempfile.TemporaryDirectory() as folder:
            names = ['test};ReadOnly=0;A.db']
            sample = 'База};ReadOnly=0;Б.db'
            if sys.platform == 'win32':
                log('ANSI code page', C.windll.kernel32.GetACP())
                if sample.encode(encoding, 'replace').decode(encoding) == sample:
                    names.append(sample)
            ok(alloc_db, env, C.byref(handle))
            try:
                for marker, name in enumerate(names, 1):
                    path = Path(folder) / name
                    fixture = sqlite3.connect(path)
                    try:
                        fixture.execute('CREATE TABLE target(id INTEGER PRIMARY KEY)')
                        fixture.execute('INSERT INTO target VALUES (?)', (marker,))
                        fixture.commit()
                    finally:
                        fixture.close()
                    value = '{' + str(path).replace('}', '}}') + '}'
                    settings = driver + 'NoCreat={1};Database=' + value + ';ReadOnly={1};'
                    for counted in (False, True):
                        for first, second in ('AA', 'AW', 'WA'):
                            log('ANSI replay', marker, first, second, counted)
                            saved = open_checked(settings, first, counted, marker)
                            open_checked(saved, second, not counted, marker)
                log('PASS ANSI replay manager', len(names) * 6)
            finally:
                ok(free_db, handle)

    def quoted_connections():
        import sqlite3
        import tempfile

        info = fn('SQLGetInfoW', P, U, P, S, P)
        browse = fn('SQLBrowseConnectW', P, P, S, P, S, P)

        def check_target(key):
            sql(handle, 'SELECT id FROM target', key)
            mode = C.create_string_buffer(8)
            ok(info, handle, 25, mode, 8, None)
            require(mode.raw[:2] == b'Y\0', 'Quoted ReadOnly lost')

        with tempfile.TemporaryDirectory() as folder:
            handle, length = P(), S()
            out = C.create_string_buffer(8192)
            files = []
            ok(alloc_db, env, C.byref(handle))
            try:
                for key, name in enumerate(('plain.db', 'part;A.db', 'part}A.db',
                                            'База 東};ReadOnly=0;{A.db'), 1):
                    log('Quoted path', route, key)
                    path = Path(folder) / name
                    if key >= 3:
                        files.append(path)
                    fixture = sqlite3.connect(path)
                    try:
                        fixture.execute('CREATE TABLE target(id INTEGER PRIMARY KEY)')
                        fixture.execute('INSERT INTO target VALUES (?)', (key,))
                        fixture.commit()
                    finally:
                        fixture.close()
                    value = '{' + str(path).replace('}', '}}') + '}'
                    settings = driver + 'NoCreat={1};Database=' + value + ';ReadOnly={1};'
                    ok(connect, handle, None, wide(settings), -3, out, 4096, C.byref(length), 0)
                    try:
                        check_target(key)
                        result = out.raw.decode('utf-16le').split('\0', 1)[0]
                        require(len(result.encode('utf-16le')) == 2 * length.value, 'Wrong output length')
                        if key > 1:
                            require('Database=' + value + ';' in result, 'Missing path quoting')
                    finally:
                        ok(disconnect, handle)
                    ok(connect, handle, None, wide(result), -3, None, 0, None, 0)
                    try:
                        check_target(key)
                    finally:
                        ok(disconnect, handle)
                if not driver:
                    rc = connect(handle, None, wide(settings), -3, out, 8, C.byref(length), 0)
                    require(rc == 1 and length.value > 8 and out.raw[14:16] == b'\0\0',
                            'Short connection buffer')
                    diagnostic(2, handle, '01004')
                    ok(disconnect, handle)
                    for bad in (value[:-1], value + 'extra'):
                        rc = connect(handle, None, wide('NoCreat=1;Database=' + bad), -3,
                                     None, 0, None, 0)
                        require(rc == -1, 'Malformed value accepted')
                        diagnostic(2, handle, 'HY090')
                    rc = browse(handle, wide('ReadOnly={1};Database=?;'), -3, out, 4096, None)
                    require(rc == 99, f'Browse expected SQL_NEED_DATA, got {rc}')
                    ok(browse, handle, wide('Database=' + value + ';NoCreat={1}'), -3,
                       out, 4096, C.byref(length))
                    try:
                        check_target(key)
                    finally:
                        ok(disconnect, handle)
                    log('PASS quoted browse and boundaries', route)
                log('PASS quoted reconnect', route, key)
                # Replay the actual completed string after changing the DSN.
                # Keep the original string intact across all policy changes.
                from contextlib import nullcontext
                registered = sys.platform == 'win32' and bool(driver)
                registration = nullcontext()
                if registered:
                    import winreg
                    from test_windows_odbc import ODBC_INI, user_dsn
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                        r'SOFTWARE\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)') as key:
                        dll = winreg.QueryValueEx(key, 'Driver')[0]
                    registration = user_dsn(winreg, files[0], dll, 0, 0, 0)

                def select_file(index, force, protected):
                    if registered:
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + chr(92) + dsn,
                                            0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
                            for field, setting in (('Database', files[index]), ('ReadOnly', protected),
                                                   ('ForceDSNDatabase', force)):
                                winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(setting))
                        return f'DSN={dsn};'
                    value = str(files[index]).replace('}', '}}')
                    return driver + 'NoCreat=1;Database={' + value + '};ReadOnly=0;'

                def rejected_write(marker):
                    st = P()
                    ok(alloc_st, handle, C.byref(st))
                    try:
                        rc = execute(st, wide(f'INSERT INTO target VALUES({marker})'), -3)
                        require(rc == -1, 'Replay bypassed ReadOnly')
                        diagnostic(3, st, '25006')
                    finally:
                        ok(free_st, st, 1)

                expected = [[3], [4]]
                with registration as dsn:
                    for source in range(2):
                        initial = select_file(source, 0, 0)
                        ok(connect, handle, None, wide(initial), -3, out, 4096, C.byref(length), 0)
                        try:
                            sql(handle, 'SELECT min(id) FROM target', source + 3)
                            cached = out.raw.decode('utf-16le').split('\0', 1)[0]
                            if registered:
                                require(f'DSN={dsn};' in cached, 'Returned string lost DSN')
                        finally:
                            ok(disconnect, handle)
                        other = 1 - source
                        fresh = select_file(other, 0, 0)
                        ok(connect, handle, None, wide(fresh), -3, None, 0, None, 0)
                        try:
                            sql(handle, 'SELECT min(id) FROM target', other + 3)
                        finally:
                            ok(disconnect, handle)
                        policies = [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)] if registered else [(0, 0)]
                        for turn, (force, protected) in enumerate(policies):
                            select_file(other, force, protected)
                            target = other if force else source
                            marker = 100 + source * 10 + turn
                            log('Cached replay', route, source, force, protected, marker)
                            ok(connect, handle, None, wide(cached), -3, out, 4096, C.byref(length), 0)
                            try:
                                sql(handle, 'SELECT min(id) FROM target', target + 3)
                                completed = out.raw.decode('utf-16le').split('\0', 1)[0]
                                require(len(completed.encode('utf-16le')) == 2 * length.value,
                                        'Completed replay length mismatch')
                                if registered:
                                    require(f'DSN={dsn};' in completed, 'Replay lost DSN')
                                if protected:
                                    rejected_write(marker)
                                else:
                                    sql(handle, f'INSERT INTO target VALUES({marker})')
                                    expected[target].append(marker)
                            finally:
                                ok(disconnect, handle)
                            # Remove both policies and move the DSN back. The
                            # new string must retain the effective path and mode.
                            select_file(source, 0, 0)
                            log('Completed replay', route, source, target, protected, marker)
                            ok(connect, handle, None, wide(completed), -3, None, 0, None, 0)
                            try:
                                sql(handle, 'SELECT min(id) FROM target', target + 3)
                                mode = C.create_string_buffer(8)
                                ok(info, handle, 25, mode, 8, None)
                                require(mode.raw[:2] == (b'Y\0' if protected else b'N\0'),
                                        'Completed replay changed access')
                                if protected:
                                    rejected_write(marker + 100)
                                else:
                                    sql(handle, f'SELECT count(*) FROM target WHERE id={marker}', 1)
                            finally:
                                ok(disconnect, handle)
                for path, keys in zip(files, expected):
                    reader = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
                    try:
                        actual = [row[0] for row in reader.execute('SELECT id FROM target ORDER BY id')]
                        require(actual == keys, f'Cached replay expected {keys}, got {actual}')
                    finally:
                        reader.close()
                log('PASS cached replay', route, 'registered' if registered else 'explicit', expected)
                log('PASS completed replay', route, 'registered' if registered else 'explicit',
                    len(policies) * len(files))
            finally:
                ok(free_db, handle)

    def redirected_files(label=None, suffixes=None):
        import sqlite3
        import tempfile
        from contextlib import nullcontext

        registered = sys.platform == 'win32' and bool(driver)
        if registered:
            import winreg
            from test_windows_odbc import ODBC_INI, user_dsn
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r'SOFTWARE\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)') as key:
                dll = winreg.QueryValueEx(key, 'Driver')[0]
            by_name = fn('SQLConnectW', P, P, S, P, S, P, S)

        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / f'route {i}.db' for i in range(2)]
            if suffixes:
                # Only the directory distinguishes the two databases.
                paths = [Path(folder) / ("База " + suffix) / "Компоненты.db"
                         for suffix in suffixes]
                for path in paths:
                    path.parent.mkdir()
                log(label, "routing", route, "registered" if registered else "explicit")
            expected = [[], []]
            for i, path in enumerate(paths):
                fixture = sqlite3.connect(path)
                try:
                    fixture.execute('CREATE TABLE target(id INTEGER PRIMARY KEY)')
                    fixture.execute(f'INSERT INTO target VALUES({i+1})')
                    fixture.commit()
                    expected[i].append(i+1)
                finally:
                    fixture.close()

            registration = user_dsn(winreg, paths[0], dll, 0, 0, 0) if registered else nullcontext()
            with registration as name:
                db = P()
                ok(alloc_db, env, C.byref(db))
                try:
                    # Saved path, forced routing, saved read-only, requested path,
                    # expected file. Reuse the same HDBC for every reconnect.
                    cases = ((0, 0, 0, None, 0), (1, 0, 0, None, 1),
                             (1, 0, 0, 0, 0), (1, 1, 0, 0, 1),
                             (0, 1, 1, 1, 0), (1, 1, 0, 0, 1),
                             (0, 0, 0, 1, 1), (0, 0, 0, None, 0))
                    for turn, (saved, force, readonly, requested, target) in enumerate(cases):
                        if registered:
                            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + chr(92) + name,
                                                0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
                                for field, value in (('Database', paths[saved]), ('ForceDSNDatabase', force),
                                                     ('ReadOnly', readonly)):
                                    winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(value))
                            settings = f'DSN={name};ReadOnly=0;'
                            if requested is not None:
                                settings += f'Database={paths[requested]};'
                        else:
                            settings = driver + f'Database={paths[target]};ReadOnly={readonly};'
                        log('File routing', route, turn, saved, force, readonly, requested, target)
                        if registered and requested is None and turn != 0:
                            ok(by_name, db, wide(name), -3, None, 0, None, 0)
                        else:
                            ok(connect, db, None, wide(settings), -3, None, 0, None, 0)
                        try:
                            sql(db, 'SELECT min(id) FROM target', target+1)
                            st = P()
                            ok(alloc_st, db, C.byref(st))
                            try:
                                rc = execute(st, wide(f'INSERT INTO target VALUES({10+turn})'), -3)
                                require(rc == (-1 if readonly else 0), f'Routing turn={turn} rc={rc}')
                                if readonly:
                                    diagnostic(3, st, '25006')
                                else:
                                    expected[target].append(10+turn)
                            finally:
                                ok(free_st, st, 1)
                        finally:
                            ok(disconnect, db)
                    # A stored advisory policy may ignore an application hint,
                    # but must never relax explicit or stored file protection.
                    import itertools
                    info = fn('SQLGetInfoW', P, U, P, S, P)
                    options = itertools.product((0, 1) if registered else (0,),
                                                (0, 1) if registered else (0,), (0, 1), (0, 1))
                    written = []
                    for turn, (advisory, stored, explicit, hint) in enumerate(options):
                        if registered:
                            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + chr(92) + name,
                                                0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
                                for field, value in (('Database', paths[1]), ('ForceDSNDatabase', 1),
                                                     ('AdvisoryAccessMode', advisory), ('ReadOnly', stored)):
                                    winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(value))
                            settings = f'DSN={name};Database={paths[0]};ReadOnly={explicit};'
                        else:
                            settings = driver + f'Database={paths[1]};ReadOnly={explicit};'
                        protected = bool(stored or explicit or (hint and not advisory))
                        context = f'{route} advisory={advisory} stored={stored} explicit={explicit} hint={hint}'
                        log('Access policy', context, 'expected read-only', protected)
                        ok(attr, db, 101, P(hint), 0)
                        ok(connect, db, None, wide(settings), -3, None, 0, None, 0)
                        try:
                            sql(db, 'SELECT min(id) FROM target', 2)
                            mode = C.create_string_buffer(8)
                            ok(info, db, 25, mode, 8, None)
                            require(mode.raw[:2] == ('Y' if protected else 'N').encode('utf-16le'),
                                    context + ' effective mode')
                            st = P()
                            ok(alloc_st, db, C.byref(st))
                            try:
                                rc = execute(st, wide(f'INSERT INTO target VALUES({100+turn})'), -3)
                                require(rc == (-1 if protected else 0), f'{context} write rc={rc}')
                                if protected:
                                    diagnostic(3, st, '25006')
                                else:
                                    written.append(100+turn)
                            finally:
                                ok(free_st, st, 1)
                        finally:
                            ok(disconnect, db)
                    expected[1].extend(written)
                finally:
                    ok(free_db, db)
                # DSN edits apply on the next open, including when another
                # connection still owns a transaction on the original file.
                from contextlib import contextmanager

                @contextmanager
                def session(index, protected):
                    if registered:
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + chr(92) + name,
                                            0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
                            for field, value in (('Database', paths[index]), ('ReadOnly', protected),
                                                 ('AdvisoryAccessMode', 0), ('ForceDSNDatabase', 1)):
                                winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(value))
                        settings = f'DSN={name};Database={paths[1-index]};ReadOnly=0;'
                    else:
                        settings = driver + f'Database={paths[index]};ReadOnly={protected};'
                    handle = P()
                    ok(alloc_db, env, C.byref(handle))
                    try:
                        ok(connect, handle, None, wide(settings), -3, None, 0, None, 0)
                        try:
                            yield handle
                        finally:
                            ok(disconnect, handle)
                    finally:
                        ok(free_db, handle)

                def verify(handle, index, protected):
                    sql(handle, 'SELECT min(id) FROM target', index+1)
                    mode = C.create_string_buffer(8)
                    ok(info, handle, 25, mode, 8, None)
                    require(mode.raw[:2] == ('Y' if protected else 'N').encode('utf-16le'),
                            f'Live access changed for file {index}')

                for index in (0, 1):
                    other = 1-index
                    base = 200 + index*10
                    with session(index, 0) as original:
                        ok(attr, original, 102, None, 0)
                        sql(original, f'INSERT INTO target VALUES({base})')
                        with session(other, 1) as locked:
                            verify(original, index, 0)
                            verify(locked, other, 1)
                            sql(original, f'INSERT INTO target VALUES({base+1})')
                            ok(transact, None, original, index)
                            ok(attr, original, 102, P(1), 0)
                            if not index:
                                expected[index].extend([base, base+1])
                            with session(other, 0) as writable:
                                verify(writable, other, 0)
                                sql(writable, f'INSERT INTO target VALUES({base+2})')
                                expected[other].append(base+2)
                                verify(locked, other, 1)
                                sql(locked, f'SELECT count(*) FROM target WHERE id={base+2}', 1)
                                st = P()
                                ok(alloc_st, locked, C.byref(st))
                                try:
                                    rc = execute(st, wide(f'INSERT INTO target VALUES({base+3})'), -3)
                                    require(rc == -1, 'DSN edit relaxed an existing read-only connection')
                                    diagnostic(3, st, '25006')
                                finally:
                                    ok(free_st, st, 1)
                                verify(original, index, 0)
                                sql(original, f'SELECT count(*) FROM target WHERE id={base+2}', 0)

                # A stale but valid connection-string path must never rescue
                # an invalid forced DSN. Retry on the very same HDBC.
                absent = Path(folder) / 'absent.db'
                cases = ['nocreate', 'readonly']
                if registered:
                    cases.extend(['empty', 'missing-key'])
                handle = P()
                ok(alloc_db, env, C.byref(handle))
                try:
                    for index in range(2):
                        for case in cases:
                            protected = int(case == 'readonly')
                            flags = f'NoCreat={1-protected};ReadOnly={protected};'
                            if registered:
                                subkey = ODBC_INI + chr(92) + name
                                access = winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY
                                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, access) as key:
                                    for field, value in (('ForceDSNDatabase', 1), ('ReadOnly', protected),
                                                         ('NoCreat', 1-protected)):
                                        winreg.SetValueEx(key, field, 0, winreg.REG_SZ, str(value))
                                    if case == 'missing-key':
                                        winreg.DeleteValue(key, 'Database')
                                    else:
                                        value = '' if case == 'empty' else str(absent)
                                        winreg.SetValueEx(key, 'Database', 0, winreg.REG_SZ, value)
                                settings = f'DSN={name};Database={paths[1-index]};ReadOnly=0;'
                            else:
                                settings = driver + f'Database={absent};' + flags
                            log('Missing path', route, index, case)
                            rc = connect(handle, None, wide(settings), -3, None, 0, None, 0)
                            require(rc == -1 and not absent.exists(), f'Unexpected open {case}: {rc}')
                            diagnostic(2, handle, '08001' if case in ('empty', 'missing-key') else 'HY000')
                            if registered:
                                # Retry by DSN alone without clearing the failed HDBC.
                                rc = by_name(handle, wide(name), -3, None, 0, None, 0)
                                require(rc == -1 and not absent.exists(), f"SQLConnectW {case}: {rc}")
                                state = "08001" if case in ("empty", "missing-key") else "HY000"
                                diagnostic(2, handle, state)
                                log("SQLConnectW rejected", case, index, state)
                            if registered:
                                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, access) as key:
                                    winreg.SetValueEx(key, 'Database', 0, winreg.REG_SZ, str(paths[index]))
                            else:
                                settings = driver + f'Database={paths[index]};' + flags
                            if registered:
                                ok(by_name, handle, wide(name), -3, None, 0, None, 0)
                                try:
                                    verify(handle, index, protected)
                                finally:
                                    ok(disconnect, handle)
                            ok(connect, handle, None, wide(settings), -3, None, 0, None, 0)
                            try:
                                verify(handle, index, protected)
                            finally:
                                ok(disconnect, handle)
                finally:
                    ok(free_db, handle)
            for i, path in enumerate(paths):
                check = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
                try:
                    actual = [row[0] for row in check.execute('SELECT id FROM target ORDER BY id')]
                    require(actual == expected[i], f'File {i} expected {expected[i]} got {actual}')
                finally:
                    check.close()
            log('PASS file routing', route, 'registered' if registered else 'explicit', expected)
            log("PASS access policy", route, "registered" if registered else "explicit", written)
            log("PASS live routing", route, "registered" if registered else "explicit")
            log("PASS missing path", route, "registered" if registered else "explicit")
            if registered:
                log("PASS SQLConnectW path recovery", route, len(cases) * len(paths))
            if suffixes:
                log("PASS", label, "routing", route, "registered" if registered else "explicit")

    def batches():
        more = fn('SQLMoreResults', P)
        native = fn('SQLNativeSqlW', P, P, I, P, I, P)
        rowcount = fn('SQLRowCount', P, P)
        prepare = fn('SQLPrepareW', P, P, I)
        close = fn('SQLCloseCursor', P)
        info = fn('SQLGetInfoW', P, U, P, S, P)
        db, st = P(), P()

        def run(text, expected=0):
            rc = execute(st, wide(text), -3)
            require(rc == expected, f'{text} expected {expected}, got {rc}')

        def value(expected):
            out, size = I(), L()
            require(fetch(st) == 0, f'Fetch {expected}')
            ok(data, st, 1, 4, C.byref(out), 4, C.byref(size))
            require(out.value == expected, f'Expected {expected}, got {out.value}')

        def advance(expected=0):
            rc = more(st)
            require(rc == expected, f'More expected {expected}, got {rc}')

        def count(expected):
            n = L(-1)
            ok(rowcount, st, C.byref(n))
            require(n.value == expected, f'Expected row count {expected}, got {n.value}')

        def native_batches():
            def translate(text, allowed):
                buf, size = C.create_string_buffer(4096), I(-1)
                source = wide(text)
                saved = source.raw
                rc = native(db, source, -3, buf, 2048, C.byref(size))
                require(source.raw == saved, 'Native batch input changed')
                require(rc == (0 if allowed else -1), f'Native batch {setting!r} {rc} {text!r}')
                if not allowed:
                    if not driver:
                        require(size.value == 0, 'Native batch error length')
                        diagnostic(2, db, 'HY000')
                    return
                return buf.raw[:2 * size.value].decode('utf-16le')

            trigger = ('CREATE TRIGGER native_tr AFTER INSERT ON t BEGIN '
                       'INSERT INTO audit VALUES({fn ABS(-1)}); INSERT INTO audit VALUES(2); END;')
            require('ABS(-1)' in translate(trigger, True), 'Trigger body split')
            single = "SELECT {fn LENGTH('a;b')} AS [x;y]; /* ? ; */ ; -- ;"
            require(translate(single, True).endswith('[x;y]; /* ? ; */ ; -- ;'), 'Single SQL tail')
            if not setting:
                for text in ('SELECT 1; SELECT 2', 'CREATE TABLE nt(i); SELECT 2',
                             trigger + ' SELECT 2', ';; SELECT 1; SELECT 2'):
                    translate(text, False)
            else:
                text = ("SELECT {fn ABS(-7)}; /* ? ; */ ; -- ;\n "
                        "INSERT INTO audit VALUES({fn LENGTH('a;b')}); SELECT sum(x) FROM audit")
                translated = translate(text, True)
                require('/* ? ; */ ; -- ;\n' in translated and '{' not in translated,
                        'Native batch translation')
                for invalid in ('SELECT ?1; SELECT 2', 'SELECT 1; SELECT :arg',
                                'SELECT 1; SELECT {fn ABS(1)'):
                    translate(invalid, False)
                for alias in ("price$usd", "_$x", "цена$руб", "x1$$"):
                    query = f"SELECT 4 AS {alias}; SELECT {alias} FROM (SELECT 5 AS {alias})"
                    require(translate(query, True) == query, "Dollar identifier translation")
                    run(query)
                    value(4)
                    advance()
                    value(5)
                    advance(100)
                for param in ("$arg", "@arg", ":arg", "?2", "$имя", "\ufeff$arg"):
                    translate(f"SELECT 1 AS x$y; SELECT {param}", False)
                log("PASS dollar identifiers", route, setting)
                prepared = translate('SELECT {fn ABS(?)}; SELECT {fn LENGTH(?)}', True)
                markers = S()
                ok(prepare, st, wide(prepared), -3)
                ok(fn('SQLNumParams', P, P), st, C.byref(markers))
                require(markers.value == 2, 'Native batch markers')
                ok(free_st, st, 0)
                run('SELECT count(*) FROM audit')
                value(0)
                advance(100)
                run(translated)
                value(7)
                advance()
                count(1)
                advance()
                value(3)
                advance(100)
                run('DELETE FROM audit')
            log('PASS native batch', route, setting or 'disabled')

        def interrupted_results():
            repeat = fn('SQLExecute', P)
            run('CREATE TABLE stream_log(id INTEGER PRIMARY KEY)')

            def chunk(code, text, partial=False):
                codec = 'utf-16le' if code == -8 else 'ascii'
                raw = text.encode(codec)
                term = {-8: 2, 1: 1, -2: 0}[code]
                capacity = len(raw)//2 + term if partial else len(raw)+term
                buf, length = C.create_string_buffer(32), L()
                require(fetch(st) == 0, f'Fetch {text}')
                rc = data(st, 1, code, buf, capacity, C.byref(length))
                require(rc == int(partial) and length.value == len(raw)
                        and buf.raw[:capacity] == raw[:capacity-term] + bytes(term),
                        f'{route} {setting} {code} {text} rc={rc} n={length.value} {buf.raw.hex()}')
                if partial:
                    diagnostic(3, st, '01004')
                else:
                    require(data(st, 1, code, buf, capacity, C.byref(length)) == 100, 'Batch EOF')

            for code in (1, -8, -2):
                def select(text):
                    return f"SELECT CAST('{text}' AS BLOB)" if code == -2 else f"SELECT '{text}'"

                first = select('abcdef') + ' UNION ALL ' + select('unused')
                query = '; '.join((first, select('UVWXYZ'), select('123456'),
                                   'INSERT INTO stream_log DEFAULT VALUES', select('finish')))
                ok(prepare, st, wide(query), -3)
                for attempt in range(2):
                    ok(repeat, st)
                    chunk(code, 'abcdef', True)
                    advance()
                    chunk(code, 'UVWXYZ')
                    advance()
                    chunk(code, '123456', True)
                    if not attempt:
                        ok(close, st)
                        continue
                    advance()
                    count(1)
                    advance()
                    chunk(code, 'finish')
                    advance(100)
                run('SELECT count(*) FROM stream_log')
                value(1)
                advance(100)
                run(first + '; INSERT INTO stream_log VALUES(1); INSERT INTO stream_log VALUES(2)')
                chunk(code, 'abcdef', True)
                advance(-1)
                diagnostic(3, st, '23000')
                if not driver:
                    advance(100)
                else:
                    ok(free_st, st, 0)
                run('SELECT count(*) FROM stream_log')
                value(1)
                advance(100)
                run('DELETE FROM stream_log')
            log('PASS interrupted results', route, setting)
            # Compare immediate reuse with an explicit SQL_CLOSE control.
            # A manager can retain cursor state after SQLMoreResults fails.
            for api in (execute, prepare):
                for explicit_close in (True, False):
                    run('INSERT INTO stream_log VALUES(1)')
                    run("SELECT 'abcdef'; INSERT INTO stream_log VALUES(1); "
                        "INSERT INTO stream_log VALUES(2)")
                    chunk(1, 'abcdef', True)
                    advance(-1)
                    diagnostic(3, st, '23000')
                    if explicit_close:
                        ok(free_st, st, 0)
                    query = wide('SELECT count(*) FROM stream_log')
                    rc = api(st, query, -3)
                    context = (route, setting, api.__name__, 'close' if explicit_close else 'immediate')
                    if rc == -1 and driver and not explicit_close:
                        record = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
                        state, message = C.create_string_buffer(12), C.create_string_buffer(512)
                        ok(record, 3, st, 1, state, None, message, 256, None)
                        actual = state.raw[:10].decode('utf-16le')
                        log('Reuse after 23000', *context, actual,
                            message.raw.decode('utf-16le').split(chr(0), 1)[0])
                        require(actual in ('24000', 'HY010'), f'Unexpected reuse diagnostic {actual}')
                        ok(free_st, st, 0)
                        rc = api(st, query, -3)
                    else:
                        log('Reuse after 23000', *context, 'rc', rc)
                    require(rc == 0, f'{context} reuse rc={rc}')
                    if api is prepare:
                        ok(repeat, st)
                    value(1)
                    advance(100)
                    run('DELETE FROM stream_log')
            log('PASS batch reuse', route, setting)
            # Closing an errored batch must leave the transaction to the caller.
            for action in ('commit', 'rollback', 'savepoint'):
                ok(attr, db, 102, None, 0)
                run('INSERT INTO stream_log VALUES(1)')
                if action == 'savepoint':
                    run('SAVEPOINT before_batch')
                run("INSERT INTO stream_log VALUES(2); SELECT 'abcdef'; "
                    "INSERT INTO stream_log VALUES(1); INSERT INTO stream_log VALUES(8)")
                count(1)
                advance()
                chunk(1, 'abcdef', True)
                advance(-1)
                diagnostic(3, st, '23000')
                ok(free_st, st, 0)
                sql(db, 'SELECT sum(id) FROM stream_log', 3)
                if action == 'savepoint':
                    run('ROLLBACK TO before_batch')
                    run('RELEASE before_batch')
                    sql(db, 'SELECT sum(id) FROM stream_log', 1)
                run('INSERT INTO stream_log VALUES(4)')
                count(1)
                ok(transact, None, db, 1 if action == 'rollback' else 0)
                ok(attr, db, 102, P(1), 0)
                expected = {'commit': '1,2,4', 'rollback': '', 'savepoint': '1,4'}[action]
                run("SELECT coalesce(group_concat(id), '') FROM "
                    "(SELECT id FROM stream_log ORDER BY id)")
                chunk(1, expected)
                advance(100)
                if expected:
                    run('DELETE FROM stream_log')
                log('PASS batch transaction', route, setting, action)

        # The short-transfer diagnostics below require exact byte counts.
        for setting in ('', 'MultiStatements=1;StrictDataLength=1;',
                        'MultiStatements=1;StepAPI=1;StrictDataLength=1;'):
            ok(alloc_db, env, C.byref(db))
            try:
                ok(connect, db, None, wide(driver + 'Database=:memory:;' + setting),
                   -3, None, 0, None, 0)
                ok(alloc_st, db, C.byref(st))
                try:
                    supported = C.create_string_buffer(8)
                    ok(info, db, 36, supported, 8, None)
                    require(supported.raw[:2] == ("Y" if setting else "N").encode("utf-16le"),
                            "SQL_MULT_RESULT_SETS")
                    for code, flags in ((120, 2), (121, 3)):
                        mask = C.c_uint32(99)
                        ok(info, db, code, C.byref(mask), 4, None)
                        require(mask.value == (flags if setting else 0), f'Info {code}: {mask.value}')
                    run('CREATE TABLE t(x INTEGER UNIQUE)')
                    run('CREATE TABLE audit(x INTEGER)')
                    run('CREATE TRIGGER tr AFTER INSERT ON t BEGIN '
                        'INSERT INTO audit VALUES(new.x); INSERT INTO audit VALUES(0); END;')
                    native_batches()
                    if not setting:
                        require(prepare(st, wide("SELECT 1; SELECT 2"), -3) == -1, "Disabled batch")
                        run('SELECT 1; SELECT 2', -1)
                        run('CREATE TABLE unwanted(i); INSERT INTO t VALUES(42)', -1)
                        run("SELECT count(*) FROM sqlite_master WHERE name='unwanted'")
                        value(0)
                        advance(100)
                        log('PASS single statement policy', route)
                        continue
                    if "StepAPI" in setting:
                        run("SELECT 1 UNION ALL SELECT abs(-9223372036854775808); INSERT INTO t VALUES(11)")
                        value(1)
                        require(fetch(st) == -1, "Expected SQLite overflow")
                        advance(100)
                        run("SELECT count(*) FROM t")
                        value(0)
                        advance(100)
                    interrupted_results()
                    # DDL, close, error and replacement must isolate pending writes.
                    run('CREATE TABLE u(x); INSERT INTO u VALUES(5); SELECT x FROM u')
                    advance()
                    count(1)
                    advance()
                    value(5)
                    advance(100)
                    run("SELECT 1; INSERT INTO u VALUES(8)")
                    ok(free_st, st, 0)
                    run("SELECT count(*) FROM u")
                    value(1)
                    advance(100)
                    run('SELECT 1; SELECT ? FROM missing', -1)
                    run("SELECT 1; SELECT * FROM missing; INSERT INTO u VALUES(9)")
                    advance(-1)
                    run('SELECT count(*) FROM u')
                    value(1)
                    advance(100)
                    if not driver:
                        run('SELECT 1; INSERT INTO u VALUES(10)')
                        run('SELECT count(*) FROM u', -1)
                        diagnostic(3, st, '24000')
                        value(1)
                        ok(free_st, st, 0)
                        run('SELECT count(*) FROM u')
                        value(1)
                        advance(100)
                    run("SELECT length('a;?') AS [x;y]; /* ?; */ ; -- ;\n SELECT 42, 13;")
                    columns = fn("SQLNumResultCols", P, P)
                    width = S()
                    ok(columns, st, C.byref(width))
                    require(width.value == 1, "First result columns")
                    value(3)
                    advance()
                    ok(columns, st, C.byref(width))
                    require(width.value == 2, "Second result columns")
                    value(42)
                    advance(100)
                    if not driver:
                        advance(100)
                    run('SELECT 1 UNION ALL SELECT 2; INSERT INTO t VALUES(7)')
                    value(1)
                    ok(close, st)
                    run('SELECT count(*) FROM t')
                    value(0)
                    advance(100)
                    run('INSERT INTO t VALUES(8); SELECT ? ', -1)
                    num = fn("SQLNumParams", P, P)
                    markers = S(-1)
                    repeat = fn("SQLExecute", P)
                    bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
                    describe = fn('SQLDescribeParam', P, U, P, P, P, P)
                    if not driver:
                        # A rejected replacement must leave the previous input intact.
                        original, replacement = I(73), I(91)
                        ok(prepare, st, wide('SELECT ?'), -3)
                        ok(bind, st, 1, 1, 4, 4, 10, 0, C.byref(original), 4, None)
                        for direction, state in ((4, 'HYC00'), (8, 'HYC00'), (16, 'HYC00'),
                                                 (0, 'HY105'), (99, 'HY105')):
                            rc = bind(st, 1, direction, 4, 4, 10, 0, C.byref(replacement), 4, None)
                            require(rc == -1, f'Accepted parameter direction {direction}: {rc}')
                            diagnostic(3, st, state)
                        ok(repeat, st)
                        value(73)
                        advance(100)
                        ok(bind, st, 1, 2, 4, 4, 10, 0, C.byref(replacement), 4, None)
                        ok(repeat, st)
                        value(91)
                        advance(100)
                        ok(free_st, st, 3)
                        log('PASS parameter directions', setting)
                    query = "SELECT ? + ?; SELECT '?' /* ? */; SELECT ? + ?"
                    ok(prepare, st, wide(query), -3)
                    ok(num, st, C.byref(markers))
                    require(markers.value == 4, 'Global marker count')
                    dtype = S()
                    ok(describe, st, 4, C.byref(dtype), None, None, None)
                    require(dtype.value != 0, 'Last parameter metadata')
                    inputs = [I(i) for i in (1, 2, 3, 4)]
                    for index, item in enumerate(inputs, 1):
                        ok(bind, st, index, 1, 4, 4, 10, 0, C.byref(item), 4, None)
                    for delta in (0, 10):
                        ok(repeat, st)
                        inputs[3].value = 14
                        value(3)
                        advance()
                        ok(num, st, C.byref(markers))
                        require(markers.value == 4, 'Marker count during batch')
                        advance()
                        value(7 + delta)
                        advance(100)
                    ok(attr, db, 102, None, 0)
                    ok(prepare, st, wide('INSERT INTO t VALUES(?); SELECT x + ? FROM t'), -3)
                    ok(repeat, st)
                    count(1)
                    inputs[1].value = 55
                    advance()
                    value(3)
                    advance(100)
                    ok(transact, None, db, 1)
                    ok(attr, db, 102, P(1), 0)
                    ok(free_st, st, 3)
                    log('PASS batch parameters', route, setting)
                    request = fn('SQLParamData', P, P)
                    put = fn('SQLPutData', P, P, L)
                    cancel = fn('SQLCancel', P)
                    token = P()
                    flags = [L(-2), L(4), L(-103)]
                    for i, (ctype, target) in enumerate(((-8, -9), (4, 4), (-2, -3))):
                        ok(bind, st, i + 1, 1, ctype, target, 32, 0, C.byref(inputs[i]), 4,
                           C.byref(flags[i]))
                    text = "SELECT length(?); SELECT ?; SELECT hex(?)='410042'"
                    ok(prepare, st, wide(text), -3)
                    for direct in (False, True):
                        inputs[1].value = 17
                        rc = execute(st, wide(text), -3) if direct else repeat(st)
                        require(rc == 99, f'Deferred start {rc}')
                        inputs[1].value = 42
                        require(request(st, C.byref(token)) == 99 and
                                token.value == C.addressof(inputs[0]), 'Text token')
                        ok(put, st, wide('Ё'), 2)
                        ok(put, st, wide('ж'), 2)
                        require(request(st, C.byref(token)) == 99 and
                                token.value == C.addressof(inputs[2]), 'Binary token')
                        ok(put, st, C.create_string_buffer(b'A\0'), 2)
                        ok(put, st, C.create_string_buffer(b'B'), 1)
                        require(request(st, C.byref(token)) == 0, 'Deferred execution')
                        for i, expected in enumerate((2, 17, 1)):
                            value(expected)
                            advance(100 if i == 2 else 0)
                    ok(free_st, st, 3)
                    log('PASS deferred batches', route, setting)
                    if not driver:
                        query = 'INSERT INTO t VALUES(81); SELECT ?'
                        ok(prepare, st, wide(query), -3)
                        require(repeat(st) == -1, 'Missing trailing input')
                        diagnostic(3, st, '07002')
                        indicator = L(-2)
                        ok(bind, st, 1, 1, 4, 4, 10, 0, C.byref(inputs[0]), 4, C.byref(indicator))
                        require(repeat(st) == 99, "Deferred batch input")
                        require(request(st, C.byref(token)) == 99, "Cancel token")
                        ok(cancel, st)
                        indicator.value = -104
                        ok(bind, st, 1, 1, -2, -3, 10, 0, C.byref(inputs[0]), 4, C.byref(indicator))
                        require(repeat(st) == 99, "Retry")
                        require(request(st, C.byref(token)) == 99, "Retry token")
                        ok(put, st, C.create_string_buffer(b"AB"), 2)
                        require(request(st, C.byref(token)) == -1, "Short input")
                        diagnostic(3, st, "22026")
                        ok(free_st, st, 3)
                        run('SELECT count(*) FROM t')
                        value(0)
                        advance(100)
                    change = fn('SQLSetStmtAttrW', P, I, P, I)
                    ops, status, done = (U * 3)(0, 1, 0), (U * 3)(99, 99, 99), C.c_size_t()
                    a, b = (I * 3)(11, 12, 13), (I * 3)(100, 200, 300)
                    run('CREATE TABLE chunks(id INTEGER PRIMARY KEY, payload BLOB)')
                    query = 'INSERT INTO chunks VALUES(?, ?); SELECT length(?) + max(id) FROM chunks'
                    ids = (I * 3)(10, 20, 30)
                    lengths = (L * 3)(-103, -103, -103)
                    strings = (L * 3)(-2, -2, -2)
                    tokens = (I * 3)()
                    words = (I * 3)()
                    ok(prepare, st, wide(query), -3)
                    for code, ptr in ((19, ops), (20, status), (21, C.byref(done)), (22, P(3))):
                        ok(change, st, code, ptr, 0)
                    ok(bind, st, 1, 1, 4, 4, 10, 0, ids, 4, None)
                    ok(bind, st, 2, 1, -2, -3, 32, 0, tokens, 4, lengths)
                    ok(bind, st, 3, 1, -8, -9, 32, 0, words, 4, strings)

                    def token_for(buf, index):
                        rc = request(st, C.byref(token))
                        require(rc == 99 and token.value == C.addressof(buf) and done.value == index,
                                f'Array token set {index}, got {done.value}, rc={rc}')

                    for attempt in ('cancel', 'short', 'complete'):
                        if driver and attempt != 'complete':
                            continue
                        ids[2] = 30
                        require(repeat(st) == 99, 'Expected deferred batch array')
                        ids[2] = 99
                        token_for(tokens, 1)
                        ok(put, st, C.create_string_buffer(b'A\0B'), 3)
                        token_for(words, 1)
                        ok(put, st, wide('Ёж'), 4)
                        token_for(tokens, 3)
                        if attempt == 'cancel':
                            ok(cancel, st)
                            sql(db, 'SELECT count(*) FROM chunks', 0)
                            continue
                        if attempt == 'short':
                            ok(put, st, C.create_string_buffer(b'A'), 1)
                            require(request(st, C.byref(token)) == -1, 'Short array data')
                            diagnostic(3, st, '22026')
                            require(list(status) == [7, 7, 5], f'Error status {list(status)}')
                            sql(db, 'SELECT count(*) FROM chunks', 0)
                            continue
                        ok(put, st, None, -1)
                        token_for(words, 3)
                        ok(put, st, wide('я'), 2)
                        require(request(st, C.byref(token)) == 0, 'Finish deferred array')
                        for expected in (12, 31):
                            count(1)
                            advance()
                            value(expected)
                            advance(100 if expected == 31 else 0)
                        require(list(status) == [0, 7, 0] and done.value == 3, 'Deferred status')
                    ok(free_st, st, 3)
                    class DeferredRow(C.Structure):
                        _fields_ = [('amount', I), ('size', L)]
                    records = (DeferredRow * 4)(DeferredRow(-1, -2), DeferredRow(17, 4),
                                                DeferredRow(-1, -2), DeferredRow(77, -2))
                    offset = C.c_size_t(C.sizeof(DeferredRow))
                    ok(change, st, 18, P(offset.value), 0)
                    ok(change, st, 17, C.byref(offset), 0)
                    ok(bind, st, 1, 1, 4, 4, 10, 0, records, 4,
                       C.byref(records, DeferredRow.size.offset))
                    run('SELECT 9; SELECT ?', 99)
                    records[1].amount = 88
                    token_for(records, 3)
                    number = I(42)
                    ok(put, st, C.byref(number), 4)
                    require(request(st, C.byref(token)) == 0, 'Row-wise completion')
                    for expected in (17, 42):
                        value(9)
                        advance()
                        value(expected)
                        advance(100 if expected == 42 else 0)
                    ok(free_st, st, 3)
                    ok(change, st, 17, None, 0)
                    ok(change, st, 18, None, 0)
                    for code in (19, 20, 21, 22):
                        ok(change, st, code, P(1) if code == 22 else None, 0)
                    sql(db, "SELECT count(*) FROM chunks WHERE hex(payload)='410042' OR payload IS NULL", 2)
                    log('PASS deferred arrays', route, setting)
                    if not driver:
                        # Measure live allocations in the exact SQLite linked to this driver.
                        used = lib.sqlite3_memory_used
                        used.argtypes, used.restype = [], C.c_int64
                        size = 65536
                        payload = C.create_string_buffer(size * 4)
                        text = C.create_string_buffer(('ж' * 256).encode('utf-16le') * 4, 2048)
                        sizes = (L * 4)(size, size, -1, size)
                        units = (L * 4)(512, 512, 512, 512)
                        mask = (U * 4)(0, 1, 0, 0)
                        ok(change, st, 22, P(4), 0)
                        ok(change, st, 19, mask, 0)
                        ok(bind, st, 1, 1, -2, -4, size, 0, payload, size, sizes)
                        ok(bind, st, 2, 1, -8, -9, 256, 0, text, 512, units)

                        def check_memory(mode):
                            units[3] = {'cancel': -2, 'invalid': 511}.get(mode, 512)
                            query = 'SELECT coalesce(length(?), -1); SELECT length(?)'
                            if mode == 'error':
                                query += ' FROM missing_table'
                            ok(prepare, st, wide(query), -3)
                            for cycle in range(7):
                                rc = repeat(st)
                                expected = {'cancel': 99, 'invalid': -1}.get(mode, 0)
                                require(rc == expected, f'{mode} execution returned {rc}')
                                if mode == 'invalid':
                                    diagnostic(3, st, 'HY090')
                                elif mode == 'cancel':
                                    ok(cancel, st)
                                    ok(free_st, st, 0)
                                elif mode == 'close':
                                    ok(free_st, st, 0)
                                elif mode == 'error':
                                    advance(-1)
                                else:
                                    for index_row, length in enumerate((size, -1, size)):
                                        value(length)
                                        advance()
                                        value(256)
                                        advance(100 if index_row == 2 else 0)
                                if cycle == 0:
                                    baseline = used()
                                    require(baseline > 0, 'SQLite memory accounting disabled')
                            growth = used() - baseline
                            log('Batch memory bytes', setting, mode, growth)
                            require(growth < 4096, f'{mode} retained {growth} bytes')

                        for mode in ('drain', 'close', 'error', 'cancel', 'invalid'):
                            check_memory(mode)
                        ok(free_st, st, 3)
                        ok(change, st, 19, None, 0)
                        ok(change, st, 22, P(1), 0)
                        log('PASS batch memory', setting)
                    if "StepAPI" in setting:
                        run("CREATE TABLE streamed(x INTEGER)")
                        for code, ptr in ((19, ops), (20, status), (21, C.byref(done)), (22, P(3))):
                            ok(change, st, code, ptr, 0)
                        ok(bind, st, 1, 1, 4, 4, 10, 0, a, 4, None)
                        ok(prepare, st, wide("INSERT INTO streamed VALUES(?); SELECT 1 UNION ALL "
                                             "SELECT abs(-9223372036854775808)"), -3)
                        for attempt in (1, 2):
                            ok(repeat, st)
                            advance()
                            value(1)
                            require(fetch(st) == -1, "Expected array fetch error")
                            require(list(status) == [5, 7, 7] and done.value == 1,
                                    f"Fetch status {list(status)}, processed {done.value}")
                            advance(100)
                            sql(db, "SELECT count(*) FROM streamed", attempt)
                        ok(free_st, st, 3)
                        for code in (19, 20, 21, 22):
                            ok(change, st, code, P(1) if code == 22 else None, 0)
                        log("PASS streaming batch errors", route, setting)
                    run('CREATE TABLE arr(x INTEGER UNIQUE)')
                    ok(prepare, st, wide('INSERT INTO arr VALUES(?); SELECT ? + max(x) FROM arr'), -3)
                    for code, ptr in ((19, ops), (20, status), (21, C.byref(done)), (22, P(3))):
                        ok(change, st, code, ptr, 0)
                    for index, buf in enumerate((a, b), 1):
                        ok(bind, st, index, 1, 4, 4, 10, 0, buf, 4, None)
                    ok(repeat, st)
                    b[2] = 999
                    for expected in (111, 313):
                        count(1)
                        advance()
                        value(expected)
                        advance(100 if expected == 313 else 0)
                    require(list(status) == [0, 7, 0] and done.value == 3,
                            f'Array status {list(status)}, processed {done.value}')
                    if not driver:
                        ops[:] = (1, 1, 1)
                        run('SELECT ?; SELECT ?', 100)
                        require(list(status) == [7, 7, 7] and done.value == 3, 'All ignored')
                        ops[:] = (1, 0, 1)
                        run(' /* comment */ SELECT ?; SELECT ?')
                        value(12)
                        advance()
                        value(200)
                        advance(100)
                        require(list(status) == [7, 0, 7] and done.value == 3, 'Outer ignored')
                        ops[:] = (0, 1, 0)
                        ok(prepare, st, wide("INSERT INTO arr VALUES(?); SELECT ? + max(x) FROM arr"), -3)
                    class Pair(C.Structure):
                        _fields_ = [('id', I), ('delta', I)]
                    rows = (Pair * 4)(Pair(-1, -1), Pair(21, 1), Pair(22, 2), Pair(23, 3))
                    offset = C.c_size_t(C.sizeof(Pair))
                    ok(change, st, 18, P(C.sizeof(Pair)), 0)
                    ok(change, st, 17, C.byref(offset), 0)
                    for i in range(2):
                        ok(bind, st, i + 1, 1, 4, 4, 10, 0, C.byref(rows, i * 4), 4, None)
                    ops[1] = 0
                    ok(repeat, st)
                    for expected in (22, 24, 26):
                        count(1)
                        advance()
                        value(expected)
                        advance(100 if expected == 26 else 0)
                    require(list(status) == [0, 0, 0] and done.value == 3, 'Row-wise array')
                    ok(attr, db, 102, None, 0)
                    rows[1].id, rows[2].id, rows[3].id = 31, 21, 33
                    ok(repeat, st)
                    count(1)
                    advance()
                    value(32)
                    advance(-1)
                    require(list(status) == [0, 5, 7] and done.value == 2,
                            f'Partial error {list(status)}, processed {done.value}')
                    ok(free_st, st, 0)
                    sql(db, "SELECT sum(x) FROM arr", 121)
                    ok(transact, None, db, 1)
                    ok(attr, db, 102, P(1), 0)
                    ok(change, st, 17, None, 0)
                    ok(change, st, 18, None, 0)
                    ok(free_st, st, 3)
                    for code in (19, 20, 21, 22):
                        ok(change, st, code, P(1) if code == 22 else None, 0)
                    ok(free_st, st, 0)
                    run('SELECT sum(x) FROM arr')
                    value(90)
                    advance(100)
                    log('PASS batch arrays', route, setting)
                    raw = C.create_string_buffer(b'A\x00B')
                    text = wide('Ёж')
                    sizes = [L(3), L(4), L(-1)]
                    for i, (ctype, sqltype, item) in enumerate(((-2, -3, raw), (-8, -9, text),
                                                              (4, 4, inputs[0]))):
                        ok(bind, st, i + 1, 1, ctype, sqltype, 10, 0, C.byref(item),
                           C.sizeof(item), C.byref(sizes[i]))
                    run("SELECT hex(?)='410042'; SELECT length(?); SELECT ? IS NULL")
                    C.memset(text, 0, C.sizeof(text))
                    sizes[2].value = 4
                    for i, expected in enumerate((1, 2, 1)):
                        value(expected)
                        advance(100 if i == 2 else 0)
                    ok(free_st, st, 3)
                    run('CREATE TABLE counter(n INTEGER)')
                    run('INSERT INTO counter VALUES(0)')
                    text = wide('UPDATE counter SET n=n+1; SELECT n FROM counter; SELECT 99')
                    ok(prepare, st, text, -3)
                    C.memset(text, 0, C.sizeof(text))
                    for i in range(1, 5):
                        ok(num, st, C.byref(markers))
                        require(markers.value == 0, "Prepared batch marker count")
                        ok(repeat, st)
                        count(1)
                        advance()
                        value(i)
                        if i == 2:
                            ok(close, st)
                        elif i == 3:
                            ok(free_st, st, 0)
                        else:
                            advance()
                            value(99)
                            advance(100)
                    if not driver:
                        ok(prepare, st, wide('SELECT 11; SELECT * FROM missing'), -3)
                        for _ in range(2):
                            ok(repeat, st)
                            value(11)
                            advance(-1)
                        require(prepare(st, wide('SELECT ?1; SELECT 1'), -3) == -1, 'Invalid replacement')
                        require(repeat(st) == -1, 'Replayed obsolete batch')
                    ok(prepare, st, wide(" /* leading */ SELECT 12; SELECT 13;"), -3)
                    for _ in range(2):
                        ok(repeat, st)
                        value(12)
                        advance()
                        value(13)
                        advance(100)
                    ok(prepare, st, wide('SELECT 33'), -3)
                    ok(repeat, st)
                    value(33)
                    advance(100)
                    log('PASS prepared batches', route, setting)
                    run('INSERT INTO t VALUES(7); UPDATE t SET x=8 WHERE x=9; SELECT count(*) FROM audit')
                    count(1)
                    advance()
                    count(0)
                    advance()
                    value(2)
                    advance(100)
                    run('SELECT 1; INSERT INTO t VALUES(7); INSERT INTO t VALUES(99)')
                    advance(-1)
                    if not driver:
                        advance(100)
                    run('SELECT count(*) FROM t')
                    value(1)
                    advance(100)
                    ok(attr, db, 102, None, 0)
                    run('INSERT INTO t VALUES(9); SELECT sum(x) FROM t')
                    advance()
                    value(16)
                    advance(100)
                    ok(transact, None, db, 1)
                    run('SELECT sum(x) FROM t')
                    value(7)
                    advance(100)
                    ok(transact, None, db, 1)
                    log('PASS batches', route, setting)
                finally:
                    free_st(st, 1)
                    disconnect(db)
            finally:
                free_db(db)

        if sys.platform == 'win32' and driver:
            import winreg
            from test_windows_odbc import ODBC_INI, user_dsn
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r'SOFTWARE\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)') as k:
                dll = winreg.QueryValueEx(k, 'Driver')[0]
            with user_dsn(winreg, ':memory:', dll, 0, 0, 0) as name:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name,
                                    0, winreg.KEY_WRITE) as key:
                    winreg.SetValueEx(key, 'MultiStatements', 0, winreg.REG_SZ, '1')
                    winreg.SetValueEx(key, "ExactBinaryDecimal", 0, winreg.REG_SZ, "1")
                    winreg.SetValueEx(key, 'NoCreat', 0, winreg.REG_SZ, '0')
                floating_decimals(f"DSN={name};", True)
                floating_decimals(f"DSN={name};ExactBinaryDecimal=0;", False)
                floating_decimals(f"DSN={name};", True)
                log("PASS decimal DSN and override")
                if '--decimal-gui' in sys.argv:
                    log('Temporary User DSN', name)
                    for state in (0, 1):
                        log('Advanced > Use exact binary value:', 'ON' if state else 'OFF')
                        input('Save with OK, close ODBC Administrator, then press Enter here: ')
                        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ODBC_INI + '\\' + name) as key:
                            saved = winreg.QueryValueEx(key, 'ExactBinaryDecimal')[0]
                        require(saved == str(state), f'Saved ExactBinaryDecimal={saved}')
                        floating_decimals(f'DSN={name};', bool(state))
                        log('PASS decimal GUI', state)
                for override in ('', 'MultiStatements=0;', ''):
                    ok(alloc_db, env, C.byref(db))
                    try:
                        ok(connect, db, None, wide(f'DSN={name};' + override), -3, None, 0, None, 0)
                        ok(alloc_st, db, C.byref(st))
                        try:
                            run('SELECT 1; SELECT 2', -1 if override else 0)
                            if not override:
                                advance()
                                value(2)
                                advance(100)
                        finally:
                            free_st(st, 1)
                            disconnect(db)
                    finally:
                        free_db(db)
            log('PASS batch DSN and override')

    def reset_connection():
        """Emulate the manager's write-only reset request directly on the driver."""
        from contextlib import contextmanager
        import sqlite3
        import tempfile

        reset = 116
        get = fn('SQLGetConnectAttrW', P, I, P, I, P)
        oldset = fn('SQLSetConnectOptionW', P, U, C.c_size_t)
        allocate = fn('SQLAllocHandle', S, P, P)
        release = fn('SQLFreeHandle', S, P)

        def refuse(db, state, value=1):
            require(attr(db, reset, P(value), 0) == -1, f'Reset should fail with {state}')
            diagnostic(2, db, state)

        def value(db, code):
            out = C.c_size_t()
            ok(get, db, code, C.byref(out), C.sizeof(out), None)
            return out.value

        def check_dead(db, expected):
            out, size = I(-1), I(-1)
            ok(get, db, 1209, C.byref(out), C.sizeof(out), C.byref(size))
            require((out.value, size.value) == (expected, 4),
                    f'CONNECTION_DEAD expected {expected}, got {out.value} size {size.value}')

        def blocked(db):
            check_dead(db, 1)
            for kind in (3, 4, None):
                h = P(1)
                rc = allocate(kind, db, C.byref(h)) if kind else alloc_st(db, C.byref(h))
                require(rc == -1 and not h.value, f'Allocated child {kind} on failed reset')
                diagnostic(2, db, '08003')
            check_dead(db, 1)

        @contextmanager
        def session(name, options='', login_timeout=0):
            db = P()
            ok(alloc_db, env, C.byref(db))
            try:
                refuse(db, '08003')
                if login_timeout:
                    ok(attr, db, 103, P(login_timeout), 0)
                ok(connect, db, None, wide(f'Database={name};{options}'), -3, None, 0, None, 0)
                check_dead(db, 0)
                try:
                    yield db
                finally:
                    disconnect(db)
            finally:
                ok(free_db, db)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'reset-Ω.db'
            seed = sqlite3.connect(path)
            seed.execute('CREATE TABLE saved(n INTEGER)')
            seed.execute('INSERT INTO saved VALUES (42)')
            seed.commit()
            seed.close()
            for step, journal in ((0, 'DELETE'), (1, 'WAL')):
                options = f'StepAPI={step};FKSupport=1;SyncPragma=FULL;JournalMode={journal};'
                timeout = 23 if step else 0
                options += f'QueryTimeout={timeout};'
                with session(path, options, login_timeout=27) as db:
                    require(value(db, 103) == 27, 'Login timeout at open')
                    require(get(db, reset, C.byref(I()), 4, None) == -1, 'Readable reset')
                    diagnostic(2, db, 'HY092')
                    require(oldset(db, reset, 1) == -1, 'Legacy reset accepted')
                    diagnostic(2, db, 'HY092')
                    for bad in (0, 2, 0x100000001):
                        refuse(db, 'HY024', bad)
                        check_dead(db, 0)
                    for kind in (3, 4):
                        child = P()
                        ok(allocate, kind, db, C.byref(child))
                        try:
                            refuse(db, 'HY010')
                            check_dead(db, 0)
                        finally:
                            ok(release, kind, child)
                    sql(db, 'BEGIN')
                    sql(db, 'UPDATE saved SET n=99')
                    refuse(db, '25000')
                    check_dead(db, 0)
                    sql(db, 'SELECT n FROM saved', 99)
                    sql(db, 'ROLLBACK')
                    sql(db, 'SELECT n FROM saved', 42)
                    sql(db, 'CREATE TEMP TABLE scratch(v)')
                    sql(db, "ATTACH ':memory:' AS aux")
                    sql(db, 'PRAGMA foreign_keys=OFF')
                    sql(db, 'PRAGMA synchronous=OFF')
                    sql(db, 'PRAGMA query_only=ON')
                    temp = "SELECT count(*) FROM sqlite_temp_master WHERE name='scratch'"
                    attached = "SELECT count(*) FROM pragma_database_list WHERE name='aux'"
                    for query in (temp, attached, 'PRAGMA query_only'):
                        sql(db, query, 1)
                    sql(db, 'PRAGMA foreign_keys', 0)
                    sql(db, 'PRAGMA synchronous', 0)
                    changes = {0: 17, 1: 3, 2: 1, 3: 100, 4: 1, 5: 48, 6: 3 if step else 0,
                               7: 1, 9: 2, 11: 0, 12: 2, 18: 32, 10014: 1, 111: 123,
                               113: 11, 102: 0}
                    if sys.platform == 'win32':
                        changes[117] = 1  # Async DBC mode must not survive a reset.
                    defaults = {code: value(db, code) for code in changes}
                    require(defaults[0] == timeout, 'Initial QueryTimeout')
                    for code, changed in changes.items():
                        ok(attr, db, code, P(changed), 0)
                        require(value(db, code) == changed, f'Setting {code}')
                    for repeat in range(2):
                        ok(attr, db, reset, P(1), 0)
                        check_dead(db, 0)
                        require(value(db, 103) == 0, 'Login timeout survived reset')
                        for code, expected in defaults.items():
                            require(value(db, code) == expected, f'Reset {code} expected {expected}')
                        st, seconds = P(), C.c_size_t()
                        ok(alloc_st, db, C.byref(st))
                        try:
                            ok(fn('SQLGetStmtAttrW', P, I, P, I, P), st, 0,
                               C.byref(seconds), C.sizeof(seconds), None)
                            require(seconds.value == timeout, 'Statement did not inherit QueryTimeout')
                        finally:
                            ok(free_st, st, 1)
                        for query in (temp, attached, 'PRAGMA query_only', 'SELECT total_changes()'):
                            sql(db, query, 0)
                        sql(db, 'PRAGMA foreign_keys', 1)
                        sql(db, 'PRAGMA synchronous', 2)
                        sql(db, f"SELECT upper(journal_mode)='{journal}' FROM pragma_journal_mode", 1)
                        sql(db, 'SELECT n FROM saved', 42)
                        sql(db, "SELECT {fn YEAR('2026-01-02')}", 2026)
                    log('PASS pool reset file', journal, 'StepAPI', step, 'defaults', len(defaults))
                    log('PASS pool QueryTimeout', timeout, 'override 17 two resets and new statements')
                    log('PASS pool login and connection timeouts cleared')

            with session(path, 'ReadOnly=1;') as db:
                ok(attr, db, reset, P(1), 0)
                require(value(db, 101) == 1, 'ReadOnly lost')
                sql(db, 'SELECT n FROM saved', 42)
                st = P()
                ok(alloc_st, db, C.byref(st))
                try:
                    require(execute(st, wide('UPDATE saved SET n=5'), -3) == -1, 'ReadOnly write')
                finally:
                    ok(free_st, st, 1)
            with session(path) as db:
                ok(attr, db, 102, None, 0)
                sql(db, 'UPDATE saved SET n=8')
                refuse(db, '25000')
                sql(db, 'SELECT n FROM saved', 8)
                ok(transact, None, db, 1)
                ok(attr, db, reset, P(1), 0)
                sql(db, 'SELECT n FROM saved', 42)
            # A transient lock permits a later reset on the same DBC. In the
            # meantime even a manager that ignores the error cannot run SQL.
            with session(path, 'JournalMode=DELETE;Timeout=100;') as db, session(path) as locker:
                sql(db, 'CREATE TEMP TABLE scratch(v)')
                ok(attr, db, 0, P(17), 0)
                sql(locker, 'BEGIN EXCLUSIVE')
                try:
                    refuse(db, 'HY000')
                    blocked(db)
                    refuse(db, 'HY024', 0)
                    blocked(db)
                    require(value(db, 0) == 17, 'Failed reset changed timeout')
                finally:
                    sql(locker, 'ROLLBACK')
                ok(attr, db, reset, P(1), 0)
                check_dead(db, 0)
                sql(db, temp, 0)
                require(value(db, 0) == 0, 'Reset retry did not clear timeout')
                log('PASS pool reset failed replacement and retry')
            # Never change the persistent WAL policy to return a handle.
            with session(path, 'JournalMode=DELETE;') as db:
                sql(db, 'CREATE TEMP TABLE scratch(v)')
                sql(db, 'PRAGMA journal_mode=WAL')
                sql(db, "SELECT upper(journal_mode)='WAL' FROM pragma_journal_mode", 1)
                refuse(db, 'HY000')
                blocked(db)
            with session(path) as peer:
                sql(peer, "SELECT upper(journal_mode)='WAL' FROM pragma_journal_mode", 1)
                sql(peer, 'PRAGMA journal_mode=DELETE')
            if sys.platform != 'win32':
                # The Windows VFS normally prevents renaming an open file.
                with session(path) as db:
                    moved = path.with_suffix('.moved')
                    path.rename(moved)
                    try:
                        refuse(db, '08001')
                        require(not path.exists(), 'Reset created a database')
                        blocked(db)
                    finally:
                        moved.rename(path)
                    ok(attr, db, reset, P(1), 0)
                    check_dead(db, 0)
                    sql(db, 'SELECT n FROM saved', 42)
                    log('PASS pool reset missing file')
            with session(':memory:') as db:
                sql(db, 'CREATE TABLE keep(n)')
                sql(db, 'INSERT INTO keep VALUES(31)')
                refuse(db, 'HYC00')
                blocked(db)
                ok(disconnect, db)
                ok(connect, db, None, wide('Database=:memory:;'), -3, None, 0, None, 0)
                check_dead(db, 0)
                sql(db, "SELECT count(*) FROM sqlite_master WHERE name='keep'", 0)
            for name, options in ((path.as_uri() + '?mode=ro', ''), (path, 'AttachAs=copydb;')):
                with session(name, options) as db:
                    refuse(db, 'HYC00')
                    blocked(db)
            log('PASS pool failed resets report dead, reject children and recover on reconnect')
            log('PASS pool reset guardrails transactions handles ReadOnly memory URI AttachAs')

    def check_ipd(db, st):
        get = fn('SQLGetStmtAttrW', P, I, P, I, P)
        change = fn('SQLSetStmtAttrW', P, I, P, I)
        conn = fn('SQLGetConnectAttrW', P, I, P, I, P)
        field = fn('SQLGetDescFieldW', P, S, S, P, I, P)
        prepare = fn('SQLPrepareW', P, P, I)
        describe = fn('SQLDescribeParam', P, U, P, P, P, P)
        num = fn('SQLNumParams', P, P)
        bad = 'HY092' if version == 3 else 'S1092'
        out, length = I(), I()
        ok(conn, db, 10001, C.byref(out), 4, C.byref(length))
        require((out.value, length.value) == (1, 4), 'Auto IPD support')
        require(attr(db, 10001, None, 0) == -1, 'Read-only capability')
        diagnostic(2, db, bad)
        ipd = P()
        ok(get, st, 10013, C.byref(ipd), C.sizeof(P), None)

        def count(expected):
            actual = S(-1)
            ok(field, ipd, 0, 1001, C.byref(actual), 0, None)
            require(actual.value == expected, f'IPD count {actual.value}, expected {expected}')

        def enabled(expected):
            value = C.c_size_t(99)
            ok(get, st, 15, C.byref(value), C.sizeof(value), C.byref(length))
            require((value.value, length.value) == (expected, C.sizeof(value)), 'IPD mode')

        enabled(1)
        ok(prepare, st, wide('SELECT ?, ?'), -3)
        count(2)
        require(change(st, 15, P(9), 0) == -1, 'Invalid IPD mode')
        diagnostic(3, st, 'HY024' if version == 3 else 'S1009')
        enabled(1)
        ok(change, st, 15, None, 0)
        enabled(0)
        count(2)
        ok(prepare, st, wide('SELECT ?, ?, ?'), -3)
        count(0)
        markers, dtype = S(), S()
        ok(num, st, C.byref(markers))
        require(markers.value == 3, 'Marker count')
        ok(describe, st, 2, C.byref(dtype), None, None, None)
        require(dtype.value != 0, 'Explicit parameter metadata')
        bind = fn('SQLBindParameter', P, U, S, S, S, C.c_size_t, S, P, L, P)
        value, result, size = I(41), I(), L()
        ok(prepare, st, wide('SELECT ? + 1'), -3)
        count(0)
        ok(bind, st, 1, 1, 4, 4, 10, 0, C.byref(value), 4, None)
        count(1)
        ok(fn('SQLExecute', P), st)
        ok(fetch, st)
        ok(data, st, 1, 4, C.byref(result), 4, C.byref(size))
        require(result.value == 42 and size.value == 4, 'Explicit binding with auto IPD off')
        ok(free_st, st, 0)
        ok(free_st, st, 3)
        count(0)
        ok(change, st, 15, P(1), 0)
        ok(prepare, st, wide('SELECT ?'), -3)
        count(1)
        require(prepare(st, wide('SELECT ? FROM'), -3) == -1, 'Malformed query')
        count(0)
        log('PASS automatic IPD', version)

    def check_invalid(st):
        pos = fn('SQLSetPos', P, C.c_size_t, U, U)
        bulk = fn('SQLBulkOperations', P, S)
        bad = 'HY092' if version == 3 else 'S1092'
        for f, args in ((pos, (1, 99, 0)), (pos, (1, 0, 99)),
                        (bulk, (99,)), (free_st, (99,))):
            require(f(st, *args) == -1, f'Invalid {f.__name__}')
            diagnostic(3, st, bad)
        for lock in (1, 2):
            require(pos(st, 1, 0, lock) == -1, 'Unsupported lock')
            diagnostic(3, st, 'HYC00' if version == 3 else 'S1C00')
        ok(fetch, st)
        log('PASS operation diagnostics', version)

    def check_index_text(db, sql):
        statistics = fn('SQLStatisticsW', P, P, S, P, S, P, S, U, U)
        primary = fn('SQLPrimaryKeysW', P, P, S, P, S, P, S)
        bind = fn('SQLBindCol', P, U, S, P, L, P)

        def rows(table, columns, unique=None, catalog=None, bound=False):
            st = P()
            ok(alloc_st, db, C.byref(st))
            try:
                cat = (None, 0) if catalog is None else (wide(catalog), -3)
                args = (*cat, None, 0, wide(table), -3)
                if unique is None:
                    ok(primary, st, *args)
                else:
                    ok(statistics, st, *args, unique, 0)
                fields = [(n, C.create_string_buffer(4096), L()) for n in columns]
                if bound:
                    for n, buf, size in fields:
                        ok(bind, st, n, -8, buf, len(buf), C.byref(size))
                result = []
                while True:
                    rc = fetch(st)
                    if rc == 100:
                        return result
                    require(rc == 0, f'index metadata fetch {rc}')
                    row = []
                    for n, buf, size in fields:
                        if not bound:
                            ok(data, st, n, -8, buf, len(buf), C.byref(size))
                        row.append(None if size.value == -1 else buf.raw[:size.value].decode('utf-16le'))
                    result.append(tuple(row))
            finally:
                ok(free_st, st, 1)

        columns = (4, 6, 8, 9, 10, 13)
        sql(db, 'CREATE TABLE Revisions(rev INTEGER, part INTEGER, name TEXT, '
                'PRIMARY KEY(part,rev)) WITHOUT ROWID')
        expected = [('part', '1'), ('rev', '2')]
        sql(db, 'CREATE TABLE Stock(label TEXT, qty INTEGER, "x,y" TEXT)')
        expr = """coalesce(substr("x,y", 1, 2), 'a,''b) WHERE Ω')"""
        condition = """qty > 0 AND label <> 'WHERE , )' AND length("x,y") > 2"""
        long_expr = "lower(label || '" + 'Ж' * 270 + "')"
        long_filter = "label <> '" + '字' * 270 + "'"
        sql(db, f'CREATE UNIQUE INDEX "A (WHERE)" ON Stock({expr} DESC, qty ASC) '
                f'/* WHERE () */ wHeRe {condition}')
        sql(db, f'CREATE INDEX B ON Stock({long_expr} ASC) WHERE {long_filter}')
        sql(db, 'CREATE INDEX C ON Stock(label, (qty + 1) /* ) , */ DESC, lower(label))')
        sql(db, 'CREATE INDEX D ON Stock(qty) WHERE qty IS NOT NULL')
        sql(db, """CREATE INDEX "E""(()" ON Stock( [x,y] DESC,
                   (qty * 2) COLLATE BINARY -- , WHERE
                   ASC, 'WHERE , )' || label DESC) WHERE(label <> 'x''y')""")
        wanted = [('0', 'A (WHERE)', '1', expr, 'D', condition),
                  ('0', 'A (WHERE)', '2', 'qty', 'A', condition),
                  ('1', 'B', '1', long_expr, 'A', long_filter),
                  ('1', 'C', '1', 'label', 'A', None),
                  ('1', 'C', '2', '(qty + 1)', 'D', None),
                  ('1', 'C', '3', 'lower(label)', 'A', None),
                  ('1', 'D', '1', 'qty', 'A', 'qty IS NOT NULL'),
                  ('1', 'E"(()', '1', 'x,y', 'D', "(label <> 'x''y')"),
                  ('1', 'E"(()', '2', '(qty * 2) COLLATE BINARY', 'A', "(label <> 'x''y')"),
                  ('1', 'E"(()', '3', "'WHERE , )' || label", 'D', "(label <> 'x''y')")]
        for bound in (False, True):
            require(rows('Revisions', (4, 5), bound=bound) == expected, 'primary key order')
            require(rows('Revisions', (8, 9, 13), 0, bound=bound) ==
                    [(pos, col, None) for col, pos in expected], 'index key order')
            for unique in (0, 1):
                actual = rows('Stock', columns, unique, bound=bound)
                require(actual == (wanted if unique else wanted[:2]), f'index text {actual!r}')
        sql(db, "ATTACH ':memory:' AS aux")
        sql(db, 'CREATE TABLE aux.Stock(other TEXT)')
        sql(db, 'CREATE INDEX aux.B ON Stock(length(other)) WHERE other IS NOT NULL')
        sql(db, 'CREATE TEMP TABLE Stock(other TEXT)')
        sql(db, 'CREATE INDEX temp.B ON Stock(upper(other)) WHERE other IS NULL')
        shadow = [('B', 'upper(other)', 'other IS NULL')]
        require(rows('Stock', (6, 9, 13), 1) == shadow, 'temp precedence')
        require(rows('Stock', columns, 1, 'main') == wanted, 'qualified main indexes')
        require(rows('Stock', (6, 9, 13), 1, 'aux') ==
                [('B', 'length(other)', 'other IS NOT NULL')], 'qualified attached indexes')
        sql(db, 'DROP TABLE temp.Stock')
        require(rows('Stock', columns, 1) == wanted, 'main after temp drop')
        sql(db, 'CREATE TEMP TABLE OtherTable(different INTEGER)')
        sql(db, 'CREATE INDEX temp.B ON OtherTable(different DESC)')
        require(rows('Stock', columns, 1) == wanted, 'same index name in unrelated temp table')
        sql(db, 'CREATE TABLE Edge(qty INTEGER, asc INTEGER, desc INTEGER)')
        sql(db, 'CREATE INDEX edgeOrder ON Edge(qty IS asc, qty IS NOT desc, '
                'qty + asc DESC, qty + desc ASC)')
        require(rows('Edge', (9, 10), 1) == [('qty IS asc', 'A'), ('qty IS NOT desc', 'A'),
                                             ('qty + asc', 'D'), ('qty + desc', 'A')],
                'column name versus sort direction')
        sql(db, 'DETACH aux')
        log('PASS SQLStatistics expressions, filters and composite keys', route, version)

    def check_strings(db, catalog):
        get = fn('SQLGetConnectAttrW', P, I, P, I, P)
        oldget = fn('SQLGetConnectOptionW', P, U, P)
        oldset = fn('SQLSetConnectOptionW', P, U, C.c_size_t)
        invalid = 'HY024' if version == 3 else 'S1009'
        for code, text in ((109, catalog), (105, ''), (106, '')):
            raw = text.encode('utf-16le')
            n = I(-1)
            ok(get, db, code, None, 0, C.byref(n))
            require(n.value == len(raw), f'Length probe {code}: {n.value}')
            for size in (0, 1, 2, 6, 8, 10, 16):
                buf = C.create_string_buffer(b'X' * 16, 16)
                rc = get(db, code, buf, size, C.byref(n))
                require(rc == int(size < len(raw) + 2), f'Buffer {code}/{size} rc={rc}')
                if rc:
                    diagnostic(2, db, '01004')
                prefix = raw[:size // 2 * 2 - 2] + bytes(2) if size >= 2 else b''
                require(n.value == len(raw) and buf.raw == prefix.ljust(16, b'X'),
                        f'Output {code}/{size}: {buf.raw!r} length {n.value}')
            require(get(db, code, buf, -1, None) == -1, 'Negative output length')
            diagnostic(2, db, 'HY090' if version == 3 else 'S1090')
            out = C.create_string_buffer(512)
            ok(oldget, db, code, out)
            require(out.raw.startswith(raw + bytes(2)), 'Legacy catalog')
        name = wide(catalog.upper())
        require(attr(db, 109, name, len(catalog) * 2) == 0, 'Current catalog')
        require(oldset(db, 109, C.addressof(name)) == 0, 'Legacy catalog')
        require(attr(db, 109, wide('other'), -3) == -1, 'Catalog switch')
        diagnostic(2, db, '3D000')
        for code in (105, 106):
            require(attr(db, code, wide(''), -3) == -1, 'Empty filename')
            diagnostic(2, db, invalid)
            require(attr(db, code, wide('unused'), -3) == -1, 'Unsupported filename')
            diagnostic(2, db, 'HYC00' if version == 3 else 'S1C00')
        require(attr(db, 104, None, 0) == 0, 'Trace off')
        require(attr(db, 104, P(9), 0) == -1, 'Invalid trace')
        diagnostic(2, db, invalid)
        for code in (104, 107):
            require(attr(db, code, P(1), 0) == -1, 'Unsupported feature')
            diagnostic(2, db, 'HYC00' if version == 3 else 'S1C00')
        for value in (0x123456789, 0):
            require(attr(db, 111, P(value), 0) == 0, 'Quiet mode')
            out, n = C.c_size_t(99), I()
            ok(get, db, 111, C.byref(out), C.sizeof(out), C.byref(n))
            require(out.value == value and n.value == C.sizeof(P), 'Window handle width')
        log('PASS string attributes', version, catalog or 'standard')

    def check_defaults(db, phase):
        get = fn('SQLGetConnectAttrW', P, I, P, I, P)
        oldget = fn('SQLGetConnectOptionW', P, U, P)
        oldset = fn('SQLSetConnectOptionW', P, U, C.c_size_t)
        timing = 'HY011' if version == 3 else 'S1011'
        invalid = 'HY024' if version == 3 else 'S1009'
        cases = [(108, 8, 8, timing if phase == 'active' else None)]
        if phase != 'active':
            cases += [(108, 8, v, invalid) for v in (0, 1, 2, 4, 12)]
            for code, actual, other in ((110, 2, 1), (112, 16384, 1024)):
                cases.append((code, actual, actual, timing if phase == 'connected' else None))
                cases.append((code, actual, other, timing if phase == 'connected' else '01S02'))
            if phase == 'allocated':
                cases.append((110, 2, 9, invalid))
                cases += [(103, 0, 0, None), (103, 30, 30, None)]
            else:
                cases += [(103, 30, v, timing) for v in (0, 30, 77)]
        for code in ([103, 113] if phase == 'allocated' else [113]):
            cases.append((code, 0xffffffff, 0xffffffff, None))
            if C.sizeof(P) > 4:
                cases.append((code, 0xffffffff, 0x100000001, '01S02'))
            cases.append((code, 30, 30, None))
        cases.append((113, 0, 0, None))
        for code, actual, value, state in cases:
            for legacy in (False, True):
                rc = oldset(db, code, value) if legacy else attr(db, code, P(value), 0)
                expected = 0 if not state else (1 if state == '01S02' else -1)
                require(rc == expected, f'{phase} {code}={value} legacy={legacy} rc={rc}')
                if state:
                    diagnostic(2, db, state)
                out, length = C.c_uint32(99), I()
                if legacy:
                    ok(oldget, db, code, C.byref(out))
                else:
                    ok(get, db, code, C.byref(out), 4, C.byref(length))
                    require(length.value == 4, f'Length {code}: {length.value}')
                require(out.value == actual, f'{phase} {code} read {out.value}')
        log('PASS connection defaults', version, phase)

    def check_options(db, manual):
        invalid = 'HY024' if version == 3 else 'S1009'
        st = P()
        ok(alloc_st, db, C.byref(st))
        try:
            for handle, kind, name, code, expected in (
                    (db, 2, 'Connect', 102, int(not manual)),
                    (db, 2, 'Connect', 4, 0), (st, 3, 'Stmt', 4, 0)):
                get = fn('SQLGet' + name + 'AttrW', P, I, P, I, P)
                setter = fn('SQLSet' + name + 'AttrW', P, I, P, I)
                option = fn('SQLSet' + name + 'OptionW', P, U, C.c_size_t)
                for legacy in (False, True):
                    def change(v):
                        return option(handle, code, v) if legacy else setter(handle, code, P(v), 0)

                    rc = change(9)
                    require(rc == -1, f'{name} attr {code} invalid rc={rc}')
                    diagnostic(kind, handle, invalid)
                    if code == 4:
                        require(change(1) == 0, 'Async on')
                        enabled = C.c_size_t()
                        ok(get, handle, code, C.byref(enabled), C.sizeof(enabled), None)
                        require(enabled.value == 1, 'Async readback')
                        require(change(0) == 0, 'Async off')
                    out = C.c_size_t()
                    ok(get, handle, code, C.byref(out), C.sizeof(out), None)
                    require(out.value == expected, f'{code} changed to {out.value}')
            check_ipd(db, st)
            bad_attr = 'HY092' if version == 3 else 'S1092'
            for h, kind, name in ((db, 2, 'Connect'), (st, 3, 'Stmt')):
                setter = fn('SQLSet' + name + 'AttrW', P, I, P, I)
                getter = fn('SQLGet' + name + 'AttrW', P, I, P, I, P)
                legacy_set = fn('SQLSet' + name + 'OptionW', P, U, C.c_size_t)
                legacy_get = fn('SQLGet' + name + 'OptionW', P, U, P)
                for code in ((1209, 9999) if kind == 2 else (14, 10012, 10013)):
                    require(setter(h, code, None, 0) == -1, f'Unexpected write {code}')
                    diagnostic(kind, h, bad_attr)
                for f, args in ((getter, (P(), 0, None)), (setter, (None, 0)),
                                (legacy_get, (C.byref(C.c_size_t()),)), (legacy_set, (0,))):
                    require(f(h, 9999, *args) == -1, f"Unknown option {f.__name__}")
                    diagnostic(kind, h, bad_attr)
                for mode, rc, state in ((0, 0, None), (1, 1, '01S02'),
                                        (2, 1, '01S02'), (9, -1, invalid)):
                    for old in (False, True):
                        result = legacy_set(h, 10, mode) if old else setter(h, 10, P(mode), 0)
                        require(result == rc, f'{name} simulate {mode} legacy={old} rc={result}')
                        if state:
                            diagnostic(kind, h, state)
                        out = C.c_size_t(99)
                        ok(getter, h, 10, C.byref(out), C.sizeof(out), None)
                        require(out.value == 0, 'Simulation readback')
                        out.value = 99
                        ok(legacy_get, h, 10, C.byref(out))
                        require(out.value == 0, 'Legacy simulation readback')
            ok(execute, st, wide('SELECT 1'), -3)
            require(setter(st, 10, None, 0) == -1, 'Open cursor change')
            diagnostic(3, st, '24000')
            check_invalid(st)
            log('PASS simulation and read-only attributes', version)
        finally:
            ok(free_st, st, 1)
        log('PASS options', version, 'manual', manual)

    if version == 2:
        ok(alloc_env, C.byref(env))
    else:
        ok(fn('SQLAllocHandle', S, P, P), 1, None, C.byref(env))
    try:
        if version == 3:
            ok(set_env, env, 200, P(3), 0)

        def check_env(code, expected):
            out, size = I(-1), I(-1)
            ok(get_env, env, code, C.byref(out), 4, C.byref(size))
            require(out.value == expected, f'attribute {code} expected {expected}, got {out.value}')
            if not driver:
                require(size.value == 4, f'attribute size {size.value}')

        if not driver or version == 3:
            check_env(200, version)
        if not driver:
            if version == 3:
                number = fn('SQLGetDiagFieldW', S, P, S, S, P, S, P)
                for code, value, original in ((200, 99, 3), (201, 99, 0), (202, 99, 0), (10001, 9, 1)):
                    require(set_env(env, code, P(value), 0) == -1, f'Invalid env {code}')
                    diagnostic(1, env, 'HY024')
                    n = I()
                    ok(number, 1, env, 0, 2, C.byref(n), 0, None)
                    require(n.value == 1, 'Missing environment diagnostic')
                    check_env(code, original)
                    ok(number, 1, env, 0, 2, C.byref(n), 0, None)
                    require(n.value == 0, 'Stale environment diagnostic')
                require(get_env(env, 9999, None, 0, None) == -1, 'Unknown attribute')
                diagnostic(1, env, 'HY092')
                log('PASS environment diagnostics')
            check_env(202, 0)
            ok(set_env, env, 202, P(1), 0)
            check_env(202, 1)
            require(set_env(env, 202, P(9), 0) == -1, 'Invalid match accepted')
            check_env(202, 1)
            ok(set_env, env, 202, P(0), 0)
            check_env(202, 0)
            other = P()
            ok(alloc_env, C.byref(other))
            try:
                ok(set_env, other, 202, P(1), 0)
                check_env(202, 0)
            finally:
                ok(free_env, other)
            log('PASS CP_MATCH', version)

        def sql(db, text, expected=None, read=False, prepared=False):
            st = P()
            ok(alloc_st, db, C.byref(st))
            try:
                if prepared:
                    ok(fn("SQLPrepareW", P, P, I), st, wide(text), -3)
                    ok(fn("SQLExecute", P), st)
                else:
                    ok(execute, st, wide(text), -3)
                if read or expected is not None:
                    ok(fetch, st)
                    out, size = I(), L()
                    ok(data, st, 1, 4, C.byref(out), 4, C.byref(size))
                    if read:
                        return out.value
                    require(out.value == expected and size.value == 4, f'{text} got {out.value}')
            finally:
                ok(free_st, st, 1)

        if masks_only:
            run_masks(0)
            run_masks(1)
            return

        if version == 3:
            if not driver:
                reset_connection()
                ok(set_env, env, 200, P(380), 0)
                check_env(200, 380)
                reset_connection()
                ok(set_env, env, 200, P(3), 0)
                check_env(200, 3)
                log('PASS pool direct resets ODBC 3.0 and 3.8')
            floating_decimals(driver + "Database=:memory:;OEMCP=0;", False)
            floating_decimals(driver + "Database=:memory:;OEMCP=0;StepAPI=1;ExactBinaryDecimal=1;", True)
            if not driver:
                floating_decimals("Database=:memory:;eXaCtBiNaRyDeCiMaL=1;", True)
                floating_decimals("Database=:memory:;ExactBinaryDecimalX=1;", False)
            exact_numbers()
            numeric_writes()
            dynamic_headers()
            batches()
            batch_visibility()
            intervals()
            commented_escapes()
            parameter_types()
            quoted_connections()
            if driver:
                ansi_replay()
            redirected_files()
            redirected_files("Unicode", ("東", "西"))
            # Same high surrogate, different low surrogates.
            redirected_files("Supplementary", ("\U00020000", "\U00020001"))
            # Canonically equivalent spellings must retain distinct identities.
            redirected_files("NFC-NFD", ("\u00e9", "e\u0301"))
            asynchronous()
        for mode in ("Standard", "Main"):
            db = P()
            ok(alloc_db, env, C.byref(db))
            try:
                if not driver:
                    check_defaults(db, "allocated")
                ok(connect, db, None, wide(driver + f'Database=:memory:;CatalogMode={mode};'), -3, None, 0, None, 0)
            except Exception:
                free_db(db)
                raise
            dbs.append(db)
            if mode == "Main":
                check_index_text(db, sql)
            if not driver and mode == "Standard":
                invalid_c_types(db)
                parameter_api(db)
            sql(db, 'CREATE TABLE sample(x INTEGER)')
            if not driver:
                check_strings(db, "main" if sys.platform == "win32" and mode == "Main" else "")
                check_options(db, False)
                check_defaults(db, "connected")
            ok(attr, db, 102, P(0), 0)
            sql(db, 'INSERT INTO sample VALUES(1)')
            if not driver:
                check_options(db, True)
                check_defaults(db, "active")
        if version == 3:
            run_masks(0)
            run_masks(1)
            writable_ipd(dbs[0], dbs[1])
            descriptor_copies(dbs[0], dbs[1], "same environment")
            copy_environments(dbs[0])
        ok(transact, env, dbs[0], 0)
        if not driver:
            check_defaults(dbs[0], "connected")
        ok(transact, env, None, 1)
        for db, expected in zip(dbs, (1, 0)):
            sql(db, 'SELECT count(*) FROM sample', expected)
            sql(db, 'INSERT INTO sample VALUES(2)')
        ok(transact, env, None, 0)
        for db, expected in zip(dbs, (3, 2)):
            sql(db, 'SELECT sum(x) FROM sample', expected)
            sql(db, 'INSERT INTO sample VALUES(10)')
            ok(transact, None, db, 1)
            sql(db, 'SELECT sum(x) FROM sample', expected)
        ok(transact, env, None, 1)
    finally:
        for db in dbs:
            ok(disconnect, db)
            ok(free_db, db)
        ok(free_env, env)
    log('PASS handles', route, version)


def main():
    masks_only = "--masks-only" in sys.argv
    folder = ROOT / 'logs'
    folder.mkdir(exist_ok=True)
    prefix = "masks-" if masks_only else "attributes-"
    path = folder / datetime.now(timezone.utc).strftime(prefix + '%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path)
    with path.open('x', encoding='utf-8') as stream:
        def log(*args):
            print(*args, file=stream, flush=True)
            print(*args)
        try:
            if sys.platform == 'win32':
                import winreg
                require(C.sizeof(P) == 8, 'Use x64 Python')
                name = 'SQLite3 ODBC Driver (CIS fork)'
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, 'SOFTWARE\\ODBC\\ODBCINST.INI\\' + name) as key:
                    dll = Path(winreg.QueryValueEx(key, 'Driver')[0])
                digest = sha256(dll.read_bytes()).hexdigest()
                log('DLL SHA256', digest)
                manifest = ROOT.parents[1] / 'packs' / ROOT.name / 'SHA256SUMS'
                require(digest + '  sqlite3odbc-cis.dll' in manifest.read_text().splitlines(), 'Wrong DLL')
                direct, manager = C.WinDLL(str(dll)), C.WinDLL('odbc32.dll')
                driver = 'DRIVER={' + name + '};'
            else:
                libraries = [arg for arg in sys.argv[1:] if arg != "--masks-only"]
                direct, manager = C.CDLL(libraries[-1]), C.CDLL('libodbc.so.2')
                driver = 'DRIVER=' + libraries[0] + ';'
            if not masks_only:
                from test_odbc_inventory import EXPORTS, audit
                if sys.platform == "win32":
                    for symbol in EXPORTS:
                        require(hasattr(direct, symbol), f"Missing export {symbol}")
                    log("PASS EXPORTS", len(EXPORTS))
                baseline = audit(direct, log)
                audit(manager, log, driver, baseline)
                log("PASS INVENTORY")
            for lib, prefix in ((direct, ''), (manager, driver)):
                for version in ((3,) if masks_only else (2, 3)):
                    exercise(lib, prefix, version, log, masks_only)
            log("PASS FUNCTION MASKS" if masks_only else "PASS ATTRIBUTES")
        except Exception:
            traceback.print_exc(file=stream)
            log("FAIL FUNCTION MASKS" if masks_only else "FAIL ATTRIBUTES")
            raise


if __name__ == '__main__':
    main()
