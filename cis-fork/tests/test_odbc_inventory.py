"""Audit the accepted Windows DLL directly. No DSN or persistent database."""
import ctypes as C
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parent
P, S, U, I = C.c_void_p, C.c_short, C.c_ushort, C.c_int
EXPORTS = """
SQLAllocConnect
SQLAllocEnv
SQLAllocHandle
SQLAllocStmt
SQLBindCol
SQLBindParam
SQLBindParameter
SQLBrowseConnectW
SQLBulkOperations
SQLCancel
SQLCancelHandle
SQLCloseCursor
SQLColAttributeW
SQLColAttributesW
SQLColumnPrivilegesW
SQLColumnsW
SQLConnectW
SQLCopyDesc
SQLDataSourcesW
SQLDescribeColW
SQLDescribeParam
SQLDisconnect
SQLDriverConnectW
SQLDriversW
SQLEndTran
SQLErrorW
SQLExecDirectW
SQLExecute
SQLExtendedFetch
SQLFetch
SQLFetchScroll
SQLForeignKeysW
SQLFreeConnect
SQLFreeEnv
SQLFreeHandle
SQLFreeStmt
SQLGetConnectAttrW
SQLGetConnectOptionW
SQLGetCursorNameW
SQLGetData
SQLGetDescFieldW
SQLGetDescRecW
SQLGetDiagFieldW
SQLGetDiagRecW
SQLGetEnvAttr
SQLGetFunctions
SQLGetInfoW
SQLGetStmtAttrW
SQLGetStmtOption
SQLGetStmtOptionW
SQLGetTypeInfoW
SQLMoreResults
SQLNativeSqlW
SQLNumParams
SQLNumResultCols
SQLParamData
SQLParamOptions
SQLPrepareW
SQLPrimaryKeysW
SQLProcedureColumnsW
SQLProceduresW
SQLPutData
SQLRowCount
SQLSetConnectAttrW
SQLSetConnectOptionW
SQLSetCursorNameW
SQLSetDescFieldW
SQLSetDescRec
SQLSetEnvAttr
SQLSetParam
SQLSetPos
SQLSetScrollOptions
SQLSetStmtAttrW
SQLSetStmtOption
SQLSetStmtOptionW
SQLSpecialColumnsW
SQLStatisticsW
SQLTablePrivilegesW
SQLTablesW
SQLTransact
""".split()

# Both Unix drivers export the Windows entry points and six narrow wrappers.
UNIX_EXPORTS = frozenset(EXPORTS) | {
    'SQLColumnPrivileges', 'SQLGetDiagRec', 'SQLGetInfo',
    'SQLGetStmtAttr', 'SQLSetStmtAttr', 'SQLTablePrivileges',
}


def windows_cancel_ids(major, minor, service_pack):
    """Prefer the SDK ID for this release. A serviced manager can differ."""
    return (1022, 1550) if (major, minor, service_pack) < (6, 1, 1) else (1550, 1022)


if sys.platform == 'win32':
    win = sys.getwindowsversion()
    CANCEL_IDS = windows_cancel_ids(win.major, win.minor, win.service_pack_major)
else:
    CANCEL_IDS = (1022,)


# Count the API once even when multiple SDK numbers address it.
FUNCTIONS = dict(pair.split() for pair in """
1 SQLALLOCCONNECT
2 SQLALLOCENV
3 SQLALLOCSTMT
4 SQLBINDCOL
5 SQLCANCEL
6 SQLCOLATTRIBUTE
7 SQLCONNECT
8 SQLDESCRIBECOL
9 SQLDISCONNECT
10 SQLERROR
11 SQLEXECDIRECT
12 SQLEXECUTE
13 SQLFETCH
14 SQLFREECONNECT
15 SQLFREEENV
16 SQLFREESTMT
17 SQLGETCURSORNAME
18 SQLNUMRESULTCOLS
19 SQLPREPARE
20 SQLROWCOUNT
21 SQLSETCURSORNAME
22 SQLSETPARAM
23 SQLTRANSACT
24 SQLBULKOPERATIONS
40 SQLCOLUMNS
41 SQLDRIVERCONNECT
42 SQLGETCONNECTOPTION
43 SQLGETDATA
44 SQLGETFUNCTIONS
45 SQLGETINFO
46 SQLGETSTMTOPTION
47 SQLGETTYPEINFO
48 SQLPARAMDATA
49 SQLPUTDATA
50 SQLSETCONNECTOPTION
51 SQLSETSTMTOPTION
52 SQLSPECIALCOLUMNS
53 SQLSTATISTICS
54 SQLTABLES
55 SQLBROWSECONNECT
56 SQLCOLUMNPRIVILEGES
57 SQLDATASOURCES
58 SQLDESCRIBEPARAM
59 SQLEXTENDEDFETCH
60 SQLFOREIGNKEYS
61 SQLMORERESULTS
62 SQLNATIVESQL
63 SQLNUMPARAMS
64 SQLPARAMOPTIONS
65 SQLPRIMARYKEYS
66 SQLPROCEDURECOLUMNS
67 SQLPROCEDURES
68 SQLSETPOS
69 SQLSETSCROLLOPTIONS
70 SQLTABLEPRIVILEGES
71 SQLDRIVERS
72 SQLBINDPARAMETER
73 SQLALLOCHANDLESTD
1001 SQLALLOCHANDLE
1002 SQLBINDPARAM
1003 SQLCLOSECURSOR
1004 SQLCOPYDESC
1005 SQLENDTRAN
1006 SQLFREEHANDLE
1007 SQLGETCONNECTATTR
1008 SQLGETDESCFIELD
1009 SQLGETDESCREC
1010 SQLGETDIAGFIELD
1011 SQLGETDIAGREC
1012 SQLGETENVATTR
1014 SQLGETSTMTATTR
1016 SQLSETCONNECTATTR
1017 SQLSETDESCFIELD
1018 SQLSETDESCREC
1019 SQLSETENVATTR
1020 SQLSETSTMTATTR
1021 SQLFETCHSCROLL
""".splitlines() if pair)
FUNCTIONS[str(CANCEL_IDS[0])] = 'SQLCANCELHANDLE'
# SQLColAttributes shares ID 6 with SQLColAttribute.
INFO = dict(pair.split() for pair in """
0 SQL_MAX_DRIVER_CONNECTIONS
1 SQL_MAX_CONCURRENT_ACTIVITIES
2 SQL_DATA_SOURCE_NAME
6 SQL_DRIVER_NAME
7 SQL_DRIVER_VER
8 SQL_FETCH_DIRECTION
9 SQL_ODBC_API_CONFORMANCE
10 SQL_ODBC_VER
11 SQL_ROW_UPDATES
12 SQL_ODBC_SAG_CLI_CONFORMANCE
13 SQL_SERVER_NAME
14 SQL_SEARCH_PATTERN_ESCAPE
15 SQL_ODBC_SQL_CONFORMANCE
16 SQL_DATABASE_NAME
17 SQL_DBMS_NAME
18 SQL_DBMS_VER
19 SQL_ACCESSIBLE_TABLES
20 SQL_ACCESSIBLE_PROCEDURES
21 SQL_PROCEDURES
22 SQL_CONCAT_NULL_BEHAVIOR
23 SQL_CURSOR_COMMIT_BEHAVIOR
24 SQL_CURSOR_ROLLBACK_BEHAVIOR
25 SQL_DATA_SOURCE_READ_ONLY
26 SQL_DEFAULT_TXN_ISOLATION
27 SQL_EXPRESSIONS_IN_ORDERBY
28 SQL_IDENTIFIER_CASE
29 SQL_IDENTIFIER_QUOTE_CHAR
30 SQL_MAX_COLUMN_NAME_LEN
31 SQL_MAX_CURSOR_NAME_LEN
32 SQL_MAX_SCHEMA_NAME_LEN
33 SQL_MAX_PROCEDURE_NAME_LEN
34 SQL_MAX_CATALOG_NAME_LEN
35 SQL_MAX_TABLE_NAME_LEN
36 SQL_MULT_RESULT_SETS
37 SQL_MULTIPLE_ACTIVE_TXN
38 SQL_OUTER_JOINS
39 SQL_OWNER_TERM
40 SQL_PROCEDURE_TERM
41 SQL_QUALIFIER_NAME_SEPARATOR
42 SQL_QUALIFIER_TERM
43 SQL_SCROLL_CONCURRENCY
44 SQL_SCROLL_OPTIONS
45 SQL_TABLE_TERM
46 SQL_TXN_CAPABLE
47 SQL_USER_NAME
48 SQL_CONVERT_FUNCTIONS
49 SQL_NUMERIC_FUNCTIONS
50 SQL_STRING_FUNCTIONS
51 SQL_SYSTEM_FUNCTIONS
52 SQL_TIMEDATE_FUNCTIONS
53 SQL_CONVERT_BIGINT
54 SQL_CONVERT_BINARY
55 SQL_CONVERT_BIT
56 SQL_CONVERT_CHAR
57 SQL_CONVERT_DATE
58 SQL_CONVERT_DECIMAL
59 SQL_CONVERT_DOUBLE
60 SQL_CONVERT_FLOAT
61 SQL_CONVERT_INTEGER
62 SQL_CONVERT_LONGVARCHAR
63 SQL_CONVERT_NUMERIC
64 SQL_CONVERT_REAL
65 SQL_CONVERT_SMALLINT
66 SQL_CONVERT_TIME
67 SQL_CONVERT_TIMESTAMP
68 SQL_CONVERT_TINYINT
69 SQL_CONVERT_VARBINARY
70 SQL_CONVERT_VARCHAR
71 SQL_CONVERT_LONGVARBINARY
72 SQL_TXN_ISOLATION_OPTION
73 SQL_INTEGRITY
74 SQL_CORRELATION_NAME
75 SQL_NON_NULLABLE_COLUMNS
77 SQL_DRIVER_ODBC_VER
78 SQL_LOCK_TYPES
79 SQL_POS_OPERATIONS
80 SQL_POSITIONED_STATEMENTS
81 SQL_GETDATA_EXTENSIONS
82 SQL_BOOKMARK_PERSISTENCE
83 SQL_STATIC_SENSITIVITY
84 SQL_FILE_USAGE
85 SQL_NULL_COLLATION
86 SQL_ALTER_TABLE
87 SQL_COLUMN_ALIAS
88 SQL_GROUP_BY
89 SQL_KEYWORDS
90 SQL_ORDER_BY_COLUMNS_IN_SELECT
91 SQL_OWNER_USAGE
92 SQL_QUALIFIER_USAGE
93 SQL_QUOTED_IDENTIFIER_CASE
94 SQL_SPECIAL_CHARACTERS
95 SQL_SUBQUERIES
96 SQL_UNION
97 SQL_MAX_COLUMNS_IN_GROUP_BY
98 SQL_MAX_COLUMNS_IN_INDEX
99 SQL_MAX_COLUMNS_IN_ORDER_BY
100 SQL_MAX_COLUMNS_IN_SELECT
101 SQL_MAX_COLUMNS_IN_TABLE
102 SQL_MAX_INDEX_SIZE
103 SQL_MAX_ROW_SIZE_INCLUDES_LONG
104 SQL_MAX_ROW_SIZE
105 SQL_MAX_STATEMENT_LEN
106 SQL_MAX_TABLES_IN_SELECT
107 SQL_MAX_USER_NAME_LEN
108 SQL_MAX_CHAR_LITERAL_LEN
109 SQL_TIMEDATE_ADD_INTERVALS
110 SQL_TIMEDATE_DIFF_INTERVALS
111 SQL_NEED_LONG_DATA_LEN
112 SQL_MAX_BINARY_LITERAL_LEN
113 SQL_LIKE_ESCAPE_CLAUSE
114 SQL_QUALIFIER_LOCATION
115 SQL_OJ_CAPABILITIES
116 SQL_ACTIVE_ENVIRONMENTS
117 SQL_ALTER_DOMAIN
118 SQL_SQL_CONFORMANCE
119 SQL_DATETIME_LITERALS
120 SQL_BATCH_ROW_COUNT
121 SQL_BATCH_SUPPORT
122 SQL_CONVERT_WCHAR
123 SQL_CONVERT_INTERVAL_DAY_TIME
124 SQL_CONVERT_INTERVAL_YEAR_MONTH
125 SQL_CONVERT_WLONGVARCHAR
126 SQL_CONVERT_WVARCHAR
127 SQL_CREATE_ASSERTION
128 SQL_CREATE_CHARACTER_SET
129 SQL_CREATE_COLLATION
130 SQL_CREATE_DOMAIN
131 SQL_CREATE_SCHEMA
132 SQL_CREATE_TABLE
133 SQL_CREATE_TRANSLATION
134 SQL_CREATE_VIEW
136 SQL_DROP_ASSERTION
137 SQL_DROP_CHARACTER_SET
138 SQL_DROP_COLLATION
139 SQL_DROP_DOMAIN
140 SQL_DROP_SCHEMA
141 SQL_DROP_TABLE
142 SQL_DROP_TRANSLATION
143 SQL_DROP_VIEW
144 SQL_DYNAMIC_CURSOR_ATTRIBUTES1
145 SQL_DYNAMIC_CURSOR_ATTRIBUTES2
146 SQL_FORWARD_ONLY_CURSOR_ATTRIBUTES1
147 SQL_FORWARD_ONLY_CURSOR_ATTRIBUTES2
148 SQL_INDEX_KEYWORDS
149 SQL_INFO_SCHEMA_VIEWS
150 SQL_KEYSET_CURSOR_ATTRIBUTES1
151 SQL_KEYSET_CURSOR_ATTRIBUTES2
152 SQL_ODBC_INTERFACE_CONFORMANCE
153 SQL_PARAM_ARRAY_ROW_COUNTS
154 SQL_PARAM_ARRAY_SELECTS
155 SQL_SQL92_DATETIME_FUNCTIONS
156 SQL_SQL92_FOREIGN_KEY_DELETE_RULE
157 SQL_SQL92_FOREIGN_KEY_UPDATE_RULE
158 SQL_SQL92_GRANT
159 SQL_SQL92_NUMERIC_VALUE_FUNCTIONS
160 SQL_SQL92_PREDICATES
161 SQL_SQL92_RELATIONAL_JOIN_OPERATORS
162 SQL_SQL92_REVOKE
163 SQL_SQL92_ROW_VALUE_CONSTRUCTOR
164 SQL_SQL92_STRING_FUNCTIONS
165 SQL_SQL92_VALUE_EXPRESSIONS
166 SQL_STANDARD_CLI_CONFORMANCE
167 SQL_STATIC_CURSOR_ATTRIBUTES1
168 SQL_STATIC_CURSOR_ATTRIBUTES2
169 SQL_AGGREGATE_FUNCTIONS
170 SQL_DDL_INDEX
172 SQL_INSERT_STATEMENT
173 SQL_CONVERT_GUID
10000 SQL_XOPEN_CLI_YEAR
10001 SQL_CURSOR_SENSITIVITY
10002 SQL_DESCRIBE_PARAMETER
10003 SQL_CATALOG_NAME
10004 SQL_COLLATION_SEQ
10005 SQL_MAX_IDENTIFIER_LEN
10021 SQL_ASYNC_MODE
10022 SQL_MAX_ASYNC_CONCURRENT_STATEMENTS
10023 SQL_ASYNC_DBC_FUNCTIONS
10024 SQL_DRIVER_AWARE_POOLING_SUPPORTED
10025 SQL_ASYNC_NOTIFICATION
""".splitlines() if pair)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


# SQLGetInfoW reports text lengths in bytes, excluding the terminator.
# All other successful items in INFO return a SQLUINTEGER.
TEXT_INFO = {2, 6, 7, 10, 11, 13, 14, 16, 17, 18, 19, 20, 21, 25, 27, 29,
             36, 37, 38, 39, 40, 41, 42, 45, 47, 73, 77, 87, 89, 90, 94,
             103, 111, 113, 10000, 10002, 10003, 10004}
SHORT_INFO = {0, 1, 9, 12, 15, 22, 23, 24, 28, 30, 31, 32, 33, 34, 35, 46,
              74, 75, 84, 85, 88, 93, 97, 98, 99, 100, 101, 106, 107, 114, 116, 10005}


def check_info_layout(info, dbc, code, raw, size):
    name = INFO[str(code)]
    length = S(-1)
    require(info(dbc, code, None, 0, C.byref(length)) == 0 and length.value == size,
            f'{name} length-only call {length.value} vs {size}')
    if code in TEXT_INFO:
        require(size % 2 == 0 and raw[size:size+2] == b'\0\0', f'{name} UTF-16 terminator')
        used = size + 2
        value = raw[:size].decode('utf-16le')
        require('\0' not in value, f'{name} embedded terminator')
    else:
        used = 2 if code in SHORT_INFO else 4
        require(size == used, f'{name} width {size} vs {used}')
        value = int.from_bytes(raw[:size], sys.byteorder)
    require(raw[used:] == b'\xa5' * (len(raw)-used), f'{name} guard changed')
    return value


def cursor_directions(fn, dbc, log):
    # Use the ODBC 2.x API described by SQL_FETCH_DIRECTION. Read back a
    # real fixed bookmark rather than assuming a particular numbering.
    alloc = fn('SQLAllocHandle', S, P, P)
    free = fn('SQLFreeHandle', S, P)
    change = fn('SQLSetStmtAttrW', P, I, P, I)
    execute = fn('SQLExecDirectW', P, P, I)
    bind = fn('SQLBindCol', P, U, S, P, C.c_ssize_t, P)
    fetch = fn('SQLExtendedFetch', P, U, C.c_ssize_t, P, P)
    st, count, status = P(), C.c_size_t(), U()
    mark, value, m, n = C.c_size_t(), I(), C.c_ssize_t(), C.c_ssize_t()
    require(alloc(3, dbc, C.byref(st)) == 0, 'Allocate direction probe')
    try:
        require(change(st, 6, P(3), 0) == 0 and change(st, 12, P(1), 0) == 0,
                'Static cursor with fixed bookmarks')
        bookmark_type = -27 if C.sizeof(mark) == 8 else -18
        require(bind(st, 0, bookmark_type, C.byref(mark), C.sizeof(mark), C.byref(m)) == 0,
                'Bind bookmark')
        require(bind(st, 1, 4, C.byref(value), 4, C.byref(n)) == 0, 'Bind sort result')
        # Default BINARY ordering distinguishes case and trailing spaces.
        sql = "WITH v(i,k) AS (VALUES(3,'a '),(2,'a'),(1,'A')) SELECT i FROM v ORDER BY k"
        require(execute(st, (sql+'\0').encode('utf-16le'), -3) == 0, 'Order text with default collation')
        saved = None
        for direction, offset, expected in ((1, 0, 1), (3, 0, 3), (4, 0, 2), (2, 0, 1),
                                            (5, 3, 3), (6, -2, 1), (8, None, 2)):
            if offset is None:
                offset = saved
            require(fetch(st, direction, offset, C.byref(count), C.byref(status)) == 0,
                    f'Extended fetch {direction} offset {offset}')
            require(count.value == 1 and status.value == 0 and value.value == expected
                    and n.value == 4 and m.value == C.sizeof(mark), f'Direction {direction} got {value.value}')
            if direction == 4:
                saved = mark.value
        log('PASS EXTENDED FETCH 7')
    finally:
        require(free(3, st) == 0, 'Free direction probe')


def check_keywords(text, version):
    # SQLite 3.55.0 bundled in the acceptance build, minus ODBC Appendix C.
    expected = set("""ABORT AFTER ALWAYS ANALYZE ATTACH AUTOINCREMENT BEFORE CONFLICT DATABASE
        DETACH DO EACH EXCLUDE EXCLUSIVE EXPLAIN FAIL FILTER FOLLOWING GENERATED GLOB GROUPS
        IF IGNORE INDEXED INSTEAD ISNULL LIMIT MATERIALIZED NOTHING NOTNULL NULLS OFFSET
        OTHERS OVER PARTITION PLAN PRAGMA PRECEDING QUERY RAISE RANGE RECURSIVE REGEXP
        REINDEX RELEASE RENAME REPLACE RETURNING ROW SAVEPOINT TEMP TIES TRIGGER UNBOUNDED
        VACUUM VIRTUAL WINDOW WITHOUT""".split())
    words = text.split(',') if text else []
    require(len(words) == len(set(words)) and all(w.isascii() and w.isupper() for w in words),
            'Empty, duplicate or malformed SQLite keyword')
    if version == '03.55.0000':
        require(set(words) == expected,
                f'Keywords missing={sorted(expected-set(words))} extra={sorted(set(words)-expected)}')
    else:
        # Other SQLite profiles may have a different parser.
        require(not set(words).intersection({'SELECT', 'CREATE', 'ROWS', 'INDEX', 'TABLE'}),
                'Unexpected ODBC keyword')
    return len(words)


def check_sqlite_info(info, diag, dbc, values, log):
    log('Reported fetch mask', hex(values[8]), 'collation', repr(values[10004]))
    count = check_keywords(values[89], values[18])
    require(values[8] == 0xbf, f'Fetch mask {values[8]:#x}')
    require(values[10004] == 'BINARY', f'Collation {values[10004]!r}')
    raw = values[89].encode('utf-16le')
    for capacity in (0, 2, min(16, len(raw)), len(raw), len(raw)+2):
        buf, length = C.create_string_buffer(b'\xa5' * (capacity+8)), S(-1)
        rc = info(dbc, 89, buf, capacity, C.byref(length))
        expected_rc = int(capacity <= len(raw))
        payload = raw[:max(0, capacity-2)] + (b'\0\0' if capacity else b'')
        require(rc == expected_rc and length.value == len(raw) and
                buf.raw[:capacity+8] == payload + b'\xa5'*8, f'Keyword buffer {capacity}')
        if expected_rc:
            state, msg = C.create_string_buffer(12), C.create_string_buffer(512)
            require(diag(2, dbc, 1, state, None, msg, 256, None) == 0 and
                    state.raw[:10].decode('utf-16le') == '01004', 'Keyword truncation diagnostic')
    log('PASS SQLITE INFO', count, 'keywords, BINARY, fetch mask, 5 buffers')


def manager_strings(fn, dbc, log):
    # SQLGetInfo on unixODBC and SQLGetInfoA on Windows expose narrow text.
    previous = None
    for suffix, codec in (('W', 'utf-16le'), ('A' if sys.platform == 'win32' else '', 'ascii')):
        info = fn('SQLGetInfo' + suffix, P, U, P, S, P)
        values = []
        for code in (18, 89, 10004):
            buf, size = C.create_string_buffer(8192), S(-1)
            rc = info(dbc, code, buf, len(buf), C.byref(size))
            require(rc == 0 and 0 <= size.value < len(buf), f'Manager {codec} info {code}')
            values.append(buf.raw[:size.value].decode(codec))
        version, words, collation = values
        count = check_keywords(words, version)
        require(collation == 'BINARY' and (previous is None or previous == values),
                f'Manager {codec} keyword or collation mismatch')
        previous = values
        log('PASS MANAGER TEXT', codec, count, 'keywords,', collation)


def audit(lib, log, driver="", baseline=None):
    def fn(name, *args):
        f = getattr(lib, name)
        f.restype, f.argtypes = S, args
        return f

    def check(rc, label):
        require(rc in (0, 1), f'{label} rc={rc}')

    alloc = fn('SQLAllocHandle', S, P, P)
    free = fn('SQLFreeHandle', S, P)
    env_attr = fn('SQLSetEnvAttr', P, I, P, I)
    connect = fn('SQLDriverConnectW', P, P, P, S, P, S, P, U)
    disconnect = fn('SQLDisconnect', P)
    functions = fn('SQLGetFunctions', P, U, P)
    info = fn('SQLGetInfoW', P, U, P, S, P)
    diag = fn('SQLGetDiagRecW', S, P, S, P, P, P, S, P)
    env, dbc = P(), P()
    check(alloc(1, None, C.byref(env)), 'allocate env')
    connected = False
    try:
        check(env_attr(env, 200, P(3), 0), 'ODBC 3')
        check(alloc(2, env, C.byref(dbc)), 'allocate dbc')
        text = C.create_string_buffer((driver + 'Database=:memory:;\0').encode('utf-16le'))
        check(connect(dbc, None, text, -3, None, 0, None, 0), 'connect')
        connected = True
        if driver:
            # The manager owns the CLI year. Record its answer separately.
            buf, size = C.create_string_buffer(1024), S(-1)
            rc = info(dbc, 10000, buf, len(buf), C.byref(size))
            if rc == 0:
                require(0 <= size.value < len(buf) and size.value % 2 == 0, 'CLI year length')
                log('Manager CLI year', buf.raw[:size.value].decode('utf-16le'))
            else:
                state, msg = C.create_string_buffer(12), C.create_string_buffer(1024)
                check(diag(2, dbc, 1, state, None, msg, 512, None), 'Manager CLI year')
                log('Manager CLI year', rc, state.raw[:10].decode('utf-16le'))
            manager_strings(fn, dbc, log)
            # A manager can expose its own APIs and filter driver features.
            # Record those differences without attributing them to the DLL.
            def state_for(rc):
                require(rc == -1, f'Unexpected manager return {rc}')
                state, msg = C.create_string_buffer(12), C.create_string_buffer(1024)
                check(diag(2, dbc, 1, state, None, msg, 512, None), 'Manager diagnostic')
                return state.raw[:10].decode('utf-16le')

            flags, statuses = {}, {}
            for key, name in FUNCTIONS.items():
                flag = U(99)
                rc = functions(dbc, int(key), C.byref(flag))
                if rc in (0, 1):
                    require(flag.value in (0, 1), f'Manager {name} invalid flag')
                    flags[key] = flag.value
                else:
                    flags[key] = state_for(rc)
                log('Function', key, name, flags[key], 'manager')
            for key, name in INFO.items():
                buf, size = C.create_string_buffer(8192), S(-1)
                rc = info(dbc, int(key), buf, len(buf), C.byref(size))
                if rc in (0, 1):
                    require(0 <= size.value < len(buf), f'Manager {name} length {size.value}')
                    statuses[key] = 'OK' if rc == 0 else 'WITH_INFO'
                else:
                    statuses[key] = state_for(rc)
                log('Info', key, name, statuses[key], size.value, 'manager')
            for label, names, direct, observed in (
                    ('functions', FUNCTIONS, baseline[0], flags),
                    ('info', INFO, baseline[1], statuses)):
                differences = [f'{names[k]}={direct[k]}->{v}' for k, v in observed.items()
                               if direct[k] != v]
                log('Manager', label, len(observed), 'differences', len(differences), *differences)
            return
        for code in (116, 10021, 10022, 10023, 10024, 10025):
            width = 2 if code == 116 else 4
            out, length = C.c_uint64(0xffffffffffffffff), S(-1)
            require(info(dbc, code, C.byref(out), width, C.byref(length)) == 0, f'Info {code}')
            expected = {10021: 2, 10022: 1, 10023: int(sys.platform == 'win32'),
                        10025: int(sys.platform == 'win32')}.get(code, 0)
            expected = expected.to_bytes(width, "little")
            require(length.value == width and bytes(out) == expected + b'\xff' * (8 - width),
                    f'{code} size={length.value} data={bytes(out).hex()}')
            length.value = -1
            require(info(dbc, code, None, 0, C.byref(length)) == 0 and length.value == width,
                    f'Length only {code}')
        log('PASS NUMERIC INFO 6')
        old, new = (U * 100)(), (U * 250)()
        check(functions(dbc, 0, old), 'legacy')
        check(functions(dbc, 999, new), 'bitmap')
        expected = {int(i) for i in FUNCTIONS} - {57, 71, 73}
        for key, name in FUNCTIONS.items():
            i, flag = int(key), U(99)
            check(functions(dbc, i, C.byref(flag)), name)
            log('Function', i, name, flag.value)
            require(flag.value == int(i in expected), name)
        require(list(old) == [int(i in expected) for i in range(100)], 'legacy flags')
        for key in CANCEL_IDS:
            flag = U()
            check(functions(dbc, key, C.byref(flag)), 'SQLCancelHandle')
            require(flag.value == 1, f'Unsupported SQLCancelHandle ID {key}')
        require({i for i in range(4000) if new[i >> 4] & (1 << (i & 15))} ==
                expected.union(CANCEL_IDS), 'bitmap')
        log('PASS SQLCancelHandle individual and bitmap', *CANCEL_IDS)
        log('PASS FUNCTIONS', len(FUNCTIONS), 'supported', len(expected))
        failures = []
        statuses, values = {}, {}
        for key, name in INFO.items():
            buf, size = C.create_string_buffer(8192), S(-1)
            C.memset(buf, 0xa5, len(buf))
            rc = info(dbc, int(key), buf, len(buf), C.byref(size))
            if rc == -1:
                state, msg = C.create_string_buffer(12), C.create_string_buffer(1024)
                check(diag(2, dbc, 1, state, None, msg, 512, None), name)
                status = state.raw[:10].decode('utf-16le')
                require(status in ('HYC00', 'HY096'), f'{name} {status}')
                failures.append(name)
            else:
                require(rc == 0 and 0 <= size.value < len(buf), f'{name} {rc} {size.value}')
                status = 'OK'
                values[int(key)] = check_info_layout(info, dbc, int(key), buf.raw, size.value)
            statuses[key] = status
            log('Info', key, name, status, size.value)
        log('Info totals', len(INFO), 'unsupported', len(failures), *failures)
        require(failures == ["SQL_XOPEN_CLI_YEAR"], "Unexpected driver information gap")
        log('PASS INFO LAYOUT', len(values))
        cursor_directions(fn, dbc, log)
        check_sqlite_info(info, diag, dbc, values, log)
        return {k: int(int(k) in expected) for k in FUNCTIONS}, statuses
    finally:
        if connected:
            check(disconnect(dbc), 'disconnect')
        if dbc:
            check(free(2, dbc), 'free dbc')
        check(free(1, env), 'free env')


def main():
    folder = ROOT / 'logs'
    folder.mkdir(exist_ok=True)
    path = folder / datetime.now(timezone.utc).strftime('inventory-%Y%m%dT%H%M%S.%fZ.log')
    print('Log', path)
    with path.open('x', encoding='utf-8') as stream:
        def log(*args):
            print(*args, file=stream, flush=True)
            if args[0] not in ('Info', 'Function'):
                print(*args)
        try:
            if sys.platform == 'win32':
                import winreg
                require(C.sizeof(P) == 8, 'Use x64 Python')
                key = r'SOFTWARE\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)'
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                    dll = Path(winreg.QueryValueEx(k, 'Driver')[0])
                digest = sha256(dll.read_bytes()).hexdigest()
                log('DLL SHA256', digest)
                manifest = ROOT.parents[1] / "packs" / ROOT.name / "SHA256SUMS"
                require(digest + "  sqlite3odbc-cis.dll" in manifest.read_text().splitlines(), "Wrong DLL")
                lib = C.WinDLL(str(dll))
                for symbol in EXPORTS:
                    require(hasattr(lib, symbol), f"Missing export {symbol}")
                log("PASS EXPORTS", len(EXPORTS))
            else:
                log('Local Unicode driver probe')
                lib = C.CDLL(sys.argv[1])
            baseline = audit(lib, log)
            if sys.platform == "win32":
                audit(C.WinDLL("odbc32.dll"), log, "DRIVER={SQLite3 ODBC Driver (CIS fork)};", baseline)
            else:
                audit(C.CDLL("libodbc.so.2"), log, "DRIVER=" + sys.argv[1] + ";", baseline)
            log('PASS INVENTORY')
        except Exception:
            traceback.print_exc(file=stream)
            log('FAIL INVENTORY')
            raise


if __name__ == '__main__':
    main()
