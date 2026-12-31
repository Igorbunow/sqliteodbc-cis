/* Test the same ODBC calls on the released and candidate drivers.
 * One process per route. No persistent DSN or database. */
#ifdef _WIN32
#include <windows.h>
#undef UNICODE
#include <wchar.h>
#else
#include <dlfcn.h>
#endif
#include <sql.h>
#include <sqlext.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(sizeof(SQLWCHAR) == 2, "These tests require UTF-16 SQLWCHAR");
_Static_assert(sizeof(SQLLEN) == sizeof(void *), "ODBC ABI");
#define COMMON(F) F(SQLAllocHandle) F(SQLSetEnvAttr) F(SQLFreeHandle) \
    F(SQLDisconnect) F(SQLFetch) F(SQLGetData)
#define TEXT_API(F) F(SQLDriverConnect) F(SQLGetInfo) F(SQLExecDirect) F(SQLDescribeCol) \
    F(SQLColAttribute) F(SQLGetDiagRec) F(SQLTables) F(SQLColumns) F(SQLPrimaryKeys)
#define DECLARE(f) static __typeof__(&f) p##f;
#define BOTH(f) DECLARE(f) DECLARE(f##W)
COMMON(DECLARE)
TEXT_API(BOTH)

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); exit(1); \
} } while (0)
#define OK(x) do { SQLRETURN r_ = (x); if (!SQL_SUCCEEDED(r_)) { \
    fprintf(stderr, "FAIL line %d rc=%d: %s\n", __LINE__, (int)r_, #x); exit(1); \
} } while (0)
#ifdef _WIN32
#define LOAD(f) do { FARPROC a_ = GetProcAddress(module, #f); \
    CHECK(a_); memcpy(&p##f, &a_, sizeof(a_)); } while (0);
#else
#define LOAD(f) do { void *a_ = dlsym(module, #f); \
    CHECK(a_); memcpy(&p##f, &a_, sizeof(a_)); } while (0);
#endif
#define LOAD_TEXT(f) if (wide) { LOAD(f##W) } else { LOAD(f) }

static int wide, version, step, expected_limit;
static SQLHDBC db;
static unsigned cases, mismatches, pairs, retained;
static int paired;
#ifndef _WIN32
static int allow_unix_length;
static unsigned exceptions;
#endif

/* Templates are ASCII except for three placeholders, each one UTF-16
 * unit. The last two units in the supplementary test form one scalar. */
static void expand(const char *src, SQLWCHAR *out, size_t cap)
{
    CHECK(strlen(src) < cap);
    do {
        *out++ = *src == '@' ? 0x0416 : *src == '#' ? 0x540d :
                 *src == '{' ? 0xd83d : *src == '}' ? 0xde80 : (unsigned char)*src;
    } while (*src++);
}

static SQLHSTMT open_statement(void)
{
    SQLHSTMT st = SQL_NULL_HSTMT;
    OK(pSQLAllocHandle(SQL_HANDLE_STMT, db, &st));
    return st;
}

static void execute(SQLHSTMT st, const char *sql)
{
    SQLWCHAR text[4096];
    if (wide) {
        expand(sql, text, 4096);
        OK(pSQLExecDirectW(st, text, SQL_NTS));
    } else {
        OK(pSQLExecDirect(st, (SQLCHAR *)sql, SQL_NTS));
    }
}

static void limits(void)
{
    SQLUSMALLINT fields[] = {SQL_MAX_TABLE_NAME_LEN, SQL_MAX_COLUMN_NAME_LEN,
                             SQL_MAX_IDENTIFIER_LEN};
    for (int i = 0; i < 3; ++i) {
        SQLSMALLINT len = -1;
        SQLUSMALLINT out[2] = {1234, 5678};
        SQLRETURN r = wide ? pSQLGetInfoW(db, fields[i], out, sizeof(*out), &len)
                           : pSQLGetInfo(db, fields[i], out, sizeof(*out), &len);
        printf("info %u rc=%d length=%d value=%u\n", fields[i], r, len, out[0]);
        CHECK(r == SQL_SUCCESS && len == 2 && out[1] == 5678 && out[0] == expected_limit);
    }
}

static void truncated(SQLHSTMT st)
{
    SQLCHAR state[6] = {0}, msg[512];
    SQLWCHAR ws[6] = {0}, wm[512];
    SQLINTEGER native;
    SQLSMALLINT len;
    if (wide) {
        OK(pSQLGetDiagRecW(SQL_HANDLE_STMT, st, 1, ws, &native, wm, 512, &len));
        for (int i = 0; i < 6; ++i) state[i] = (SQLCHAR)ws[i];
    } else {
        OK(pSQLGetDiagRec(SQL_HANDLE_STMT, st, 1, state, &native, msg, 512, &len));
    }
    CHECK(!strcmp((char *)state, "01004"));
}

static void check_name(SQLHSTMT st, SQLUSMALLINT col, int attr, const char *want)
{
    SQLWCHAR full[512], buf[520];
    int unit = wide ? 2 : 1, scale = attr ? unit : 1, n = (int)strlen(want);
    int capacities[] = {0, n, n + 1, 256, n + 1};
    expand(want, full, 512);
    for (int j = 0; j < 5; ++j) {
        int cap = capacities[j], cut = cap && cap <= n;
        int expected = n * scale;
        SQLPOINTER dest = cap ? buf : NULL;
        SQLSMALLINT len = -1;
        SQLLEN num = 0;
        SQLRETURN rc;
        memset(buf, 0xa5, sizeof(buf));
        if (paired) {
            /* Same statement and character capacity, W length in bytes.
             * The separate strict managerA route never accepts this difference. */
            SQLWCHAR wbuf[520];
            SQLSMALLINT wlen = -1;
            int used = cut ? cap - 1 : n;
            CHECK(attr && !wide);
            memset(wbuf, 0xa5, sizeof(wbuf));
            rc = pSQLColAttributeW(st, col, attr, cap ? wbuf : NULL, cap * 2, &wlen, &num);
            CHECK(rc == (cut ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS) && wlen == 2 * n);
            if (cut) truncated(st);
            if (cap) {
                CHECK(!memcmp(wbuf, full, used * sizeof(*wbuf)) && !wbuf[used]);
                for (size_t k = cap; k < sizeof(wbuf)/sizeof(*wbuf); ++k)
                    CHECK(wbuf[k] == 0xa5a5);
            }
            ++pairs;
        }
        if (attr) {
            rc = wide ? pSQLColAttributeW(st, col, attr, dest, cap * scale, &len, &num)
                      : pSQLColAttribute(st, col, attr, dest, cap, &len, &num);
        } else {
            rc = wide ? pSQLDescribeColW(st, col, dest, cap, &len, NULL, NULL, NULL, NULL)
                      : pSQLDescribeCol(st, col, dest, cap, &len, NULL, NULL, NULL, NULL);
        }
#ifndef _WIN32
        /* Only the known unixODBC W-to-A fallback on an ASCII attribute.
         * Length-only and short calls can retain the W byte count. */
        if (allow_unix_length && attr && (!cap || cut) && len == 2 * n) {
            ++exceptions;
            expected = 2 * n;
        }
#endif
        if (paired && (!cap || cut) && len == 2 * n) {
            ++retained;
            expected = 2 * n;
        }
        if (rc != (cut ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS) || len != expected) {
            printf("col=%u attr=%d cap=%d rc=%d len=%d expected=%d\n",
                    col, attr, cap, rc, len, expected);
            /* Keep collecting other buffer sizes. Never accept this route. */
            ++mismatches;
            continue;
        }
        if (cut) truncated(st);
        if (!cap) continue;
        int used = cut ? cap - 1 : n;
        if (wide && cut && full[used - 1] == 0xd83d) --used;
        CHECK(!memcmp(buf, wide ? (void *)full : (const void *)want, used * unit));
        CHECK(wide ? buf[used] == 0 : ((SQLCHAR *)buf)[used] == 0);
        for (size_t k = cap * unit; k < sizeof(buf); ++k)
            CHECK(((unsigned char *)buf)[k] == 0xa5);
    }
}

static void read_field(SQLHSTMT st, int col, const char *want)
{
    SQLWCHAR full[512], data[512];
    SQLLEN len = -1;
    int bytes = (int)strlen(want) * (wide ? 2 : 1);
    expand(want, full, 512);
    memset(data, 0xa5, sizeof(data));
    CHECK(pSQLGetData(st, col, wide ? SQL_C_WCHAR : SQL_C_CHAR, data, sizeof(data), &len)
          == SQL_SUCCESS);
    CHECK(len == bytes);
    CHECK(!memcmp(data, wide ? (void *)full : (const void *)want, bytes + (wide ? 2 : 1)));
}

static void catalog(int kind, char *table, char *col)
{
    SQLHSTMT st = open_statement();
    SQLWCHAR t[512];
    SQLCHAR *a = (SQLCHAR *)table;
    expand(table, t, 512);
    if (kind == 0) {
        OK(wide ? pSQLTablesW(st, NULL, 0, NULL, 0, t, SQL_NTS, NULL, 0)
                : pSQLTables(st, NULL, 0, NULL, 0, a, SQL_NTS, NULL, 0));
    } else if (kind == 1) {
        OK(wide ? pSQLColumnsW(st, NULL, 0, NULL, 0, t, SQL_NTS, NULL, 0)
                : pSQLColumns(st, NULL, 0, NULL, 0, a, SQL_NTS, NULL, 0));
    } else {
        /* Empty qualifiers isolate identifier lengths from WineHQ #61162. */
        SQLWCHAR we[] = {0};
        SQLCHAR ae[] = {0};
        OK(wide ? pSQLPrimaryKeysW(st, we, SQL_NTS, we, SQL_NTS, t, SQL_NTS)
                : pSQLPrimaryKeys(st, ae, SQL_NTS, ae, SQL_NTS, a, SQL_NTS));
    }
    for (int i = 3; i <= (kind ? 4 : 3); ++i) {
        SQLULEN width = 0;
        SQLWCHAR label[64];
        SQLSMALLINT len, type, scale, nullable;
        OK(wide ? pSQLDescribeColW(st, i, label, 64, &len, &type, &width, &scale, &nullable)
                : pSQLDescribeCol(st, i, (SQLCHAR *)label, 64, &len, &type, &width, &scale, &nullable));
        CHECK(width >= strlen(i == 3 ? table : col));
    }
    CHECK(pSQLFetch(st) == SQL_SUCCESS);
    read_field(st, 3, table);
    if (kind) read_field(st, 4, col);
    CHECK(pSQLFetch(st) == SQL_NO_DATA);
    OK(pSQLFreeHandle(SQL_HANDLE_STMT, st));
}

static void exercise(int n, const char *suffix)
{
    char table[512], col[512], alias[512], sql[4096];
    SQLHSTMT st;
    printf("name units=%d suffix=%s\n", n, suffix);
    CHECK(n < 512 && n > (int)strlen(suffix) + 2);
    memset(table, 'x', n);
    table[0] = 'T';
    table[1] = ' ';
    strcpy(table + n - strlen(suffix), suffix);
    strcpy(col, table);
    col[0] = 'C';
    strcpy(alias, col);
    if (n > 255 && !strcmp(suffix, "a")) alias[n - 1] = 'b';
    else alias[0] = 'A';
    st = open_statement();
    snprintf(sql, sizeof(sql), "CREATE TABLE \"%s\" (\"%s\" INTEGER PRIMARY KEY)", table, col);
    execute(st, sql);
    OK(pSQLFreeHandle(SQL_HANDLE_STMT, st));
    st = open_statement();
    snprintf(sql, sizeof(sql), "INSERT INTO \"%s\" VALUES(42)", table);
    execute(st, sql);
    OK(pSQLFreeHandle(SQL_HANDLE_STMT, st));
    st = open_statement();
    snprintf(sql, sizeof(sql), "SELECT \"%s\", 43 AS \"%s\" FROM \"%s\"", col, alias, table);
    execute(st, sql);
    for (int i = 1; i <= 2; ++i) {
        const char *want = i == 1 ? col : alias;
        if (!paired) check_name(st, i, 0, want);
        check_name(st, i, version == 2 ? SQL_COLUMN_NAME : SQL_DESC_NAME, want);
    }
    CHECK(pSQLFetch(st) == SQL_SUCCESS);
    read_field(st, 1, "42");
    read_field(st, 2, "43");
    CHECK(pSQLFetch(st) == SQL_NO_DATA);
    OK(pSQLFreeHandle(SQL_HANDLE_STMT, st));
    if (!paired) for (int kind = 0; kind < 3; ++kind) catalog(kind, table, col);
    ++cases;
}

#ifdef _WIN32
int wmain(int argc, wchar_t **argv)
{
    CHECK(argc == 4);
    int direct = !wcscmp(argv[2], L"directW");
    wide = direct || !wcscmp(argv[2], L"managerW");
    paired = !wcscmp(argv[2], L"managerPair");
    CHECK(wide || paired || !wcscmp(argv[2], L"managerA"));
    expected_limit = !wcscmp(argv[3], L"baseline") ? 255 : 0;
    CHECK(expected_limit || !wcscmp(argv[3], L"current"));
    HMODULE module = LoadLibraryW(direct ? argv[1] : L"odbc32.dll");
    const char *driver = "{SQLite3 ODBC Driver (CIS fork)}";
#else
int main(int argc, char **argv)
{
    CHECK(argc == 4 || argc == 5);
    int direct = !strcmp(argv[2], "directW");
    wide = direct || !strcmp(argv[2], "managerW");
    paired = !strcmp(argv[2], "managerPair");
    CHECK(wide || paired || !strcmp(argv[2], "managerA"));
    if (argc == 5) {
        CHECK(!wide && !paired && !strcmp(argv[4], "--allow-unixodbc-ansi-length"));
        allow_unix_length = 1;
    }
    expected_limit = !strcmp(argv[3], "baseline") ? 255 : 0;
    CHECK(expected_limit || !strcmp(argv[3], "current"));
    void *module = dlopen(direct ? argv[1] : "libodbc.so.2", RTLD_NOW | RTLD_LOCAL);
    const char *driver = argv[1];
    CHECK(driver[0] == '/' && !strpbrk(driver, ";{}"));
#endif
    setvbuf(stdout, NULL, _IONBF, 0);
    CHECK(module);
    COMMON(LOAD)
    TEXT_API(LOAD_TEXT)
    if (paired) { LOAD(SQLColAttributeW) }
    const int versions[] = {2, 3, 380};
    for (int i = 0; i < 3; ++i) for (step = 0; step <= 1; ++step) {
        SQLHENV env = SQL_NULL_HENV;
        char cs[2048];
        SQLWCHAR text[2048];
        version = versions[i];
        printf("ODBC=%d step=%d direct=%d wide=%d\n", version, step, direct, wide);
        OK(pSQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
        OK(pSQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)(intptr_t)version, 0));
        OK(pSQLAllocHandle(SQL_HANDLE_DBC, env, &db));
        int n = snprintf(cs, sizeof(cs), "%s%s%sDatabase=:memory:;NoWCHAR=0;CatalogMode=Standard;StepAPI=%d;",
                         direct ? "" : "DRIVER=", direct ? "" : driver, direct ? "" : ";", step);
        CHECK(n > 0 && n < (int)sizeof(cs));
        for (int j = 0; j <= n; ++j) text[j] = (unsigned char)cs[j];
        OK(wide ? pSQLDriverConnectW(db, NULL, text, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT)
                : pSQLDriverConnect(db, NULL, (SQLCHAR *)cs, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
#ifdef _WIN32
        WCHAR path[MAX_PATH];
        HMODULE loaded = GetModuleHandleW(L"sqlite3odbc-cis.dll");
        DWORD length = loaded ? GetModuleFileNameW(loaded, path, MAX_PATH) : 0;
        CHECK(length && length < MAX_PATH && !_wcsicmp(path, argv[1]));
#endif
        limits();
        exercise(12, "a");
        exercise(127, "a");
        exercise(255, "a");
        exercise(256, "a");
        exercise(300, "a");
        if (wide) {
            exercise(255, "@#");
            exercise(256, "@#{}");
            exercise(300, "@#{}");
        }
        OK(pSQLDisconnect(db));
        OK(pSQLFreeHandle(SQL_HANDLE_DBC, db));
        OK(pSQLFreeHandle(SQL_HANDLE_ENV, env));
    }
#ifndef _WIN32
    if (allow_unix_length) printf("unixODBC ANSI attribute length XFAIL %u\n", exceptions);
#endif
    if (paired) {
        printf("Compared %u W/ANSI pairs. ANSI retained the W byte count on %u of 144 short or NULL reads.\n",
               pairs, retained);
        CHECK(!mismatches && pairs == 300 && (retained == 0 || retained == 144));
        printf("PASS paired attributes %u cases. Control only, see strict managerA separately.\n", cases);
        return 0;
    }
    CHECK(!mismatches);
    printf("PASS identifier lengths %u cases\n", cases);
    return 0;
}
