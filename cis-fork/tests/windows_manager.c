/* One isolated Windows process per case. No named DSN or on-disk database.
 * Use the same W entry points through the manager and directly through the DLL. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

_Static_assert(sizeof(SQLULEN) == sizeof(void *) && sizeof(SQLWCHAR) == 2, "Windows ABI");
#define DLL L"sqlite3odbc-cis.dll"
#define API_LIST(F) F(SQLAllocHandle) F(SQLSetEnvAttr) F(SQLDriverConnectW) F(SQLGetInfoW) \
    F(SQLSetStmtAttrW) F(SQLGetStmtAttrW) F(SQLFreeHandle) F(SQLDisconnect) \
    F(SQLExecDirectW) F(SQLFetch) F(SQLGetData) F(SQLFreeStmt)
#define DECLARE(name) static __typeof__(&name) p##name;
API_LIST(DECLARE)
DECLARE(SQLGetInfo)
#define REQUIRE(expr) do { \
    if (!(expr)) { printf("FAIL line=%d %s\n", __LINE__, #expr); return 1; } \
} while (0)
#define LOAD(name) do { \
    FARPROC addr = GetProcAddress(module, #name); \
    REQUIRE(addr); \
    memcpy(&p##name, &addr, sizeof(addr)); \
} while (0);
#define CALL(expr) do { \
    SQLRETURN result = (expr); \
    if (!SQL_SUCCEEDED(result)) { \
        printf("FAIL line=%d rc=%d %s\n", __LINE__, (int)result, #expr); return 1; \
    } \
    if (result == SQL_SUCCESS_WITH_INFO) printf("INFO line=%d %s\n", __LINE__, #expr); \
} while (0)

static void manager_build(const WCHAR *path)
{
    DWORD ignored;
    UINT len;
    void *block;
    VS_FIXEDFILEINFO *v;
    DWORD size = GetFileVersionInfoSizeW(path, &ignored);
    if (!size || !(block = malloc(size))) return;
    if (GetFileVersionInfoW(path, 0, size, block) &&
        VerQueryValueW(block, L"\\", (void **)&v, &len) && len >= sizeof(*v)) {
        printf("Manager file version %u.%u.%u.%u\n",
               HIWORD(v->dwFileVersionMS), LOWORD(v->dwFileVersionMS),
               HIWORD(v->dwFileVersionLS), LOWORD(v->dwFileVersionLS));
    }
    free(block);
}

static int version_control(SQLHDBC dbc, const WCHAR *expected, int ansi)
{
    SQLSMALLINT bytes = -1;
    SQLWCHAR version[64] = {0};
    puts("STEP SQLGetInfoW SQL_DRIVER_VER");
    CALL(pSQLGetInfoW(dbc, SQL_DRIVER_VER, version, sizeof(version), &bytes));
    REQUIRE(bytes == 2 * (SQLSMALLINT)wcslen(expected) && !wcscmp(version, expected));
    printf("W bytes=%d version=%ls\n", bytes, version);
    if (ansi) {
        /* The manager can answer this ANSI request without calling the driver. */
        SQLCHAR odbc[64] = {0};
        puts("STEP SQLGetInfo SQL_ODBC_VER");
        CALL(pSQLGetInfo(dbc, SQL_ODBC_VER, odbc, sizeof(odbc), &bytes));
        REQUIRE(bytes > 0 && bytes < (SQLSMALLINT)sizeof(odbc) && odbc[bytes] == 0);
        REQUIRE((size_t)bytes == strlen((char *)odbc) && !strncmp((char *)odbc, "03.", 3));
        printf("ODBC bytes=%d version=%s\n", bytes, (char *)odbc);
    }
    return 0;
}

static int row_size(SQLHSTMT stmt, SQLULEN wanted)
{
    SQLULEN size = 0;
    CALL(pSQLGetStmtAttrW(stmt, SQL_ATTR_ROW_ARRAY_SIZE, &size, sizeof(size), NULL));
    printf("size=%llu expected=%llu\n", (unsigned long long)size, (unsigned long long)wanted);
    REQUIRE(size == wanted);
    return 0;
}

static int descriptors(SQLHDBC dbc, int detach)
{
    SQLHSTMT stmt[2];
    SQLHDESC shared;
    int i;
    for (i = 0; i < 2; ++i) {
        CALL(pSQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt[i]));
        CALL(pSQLSetStmtAttrW(stmt[i], SQL_ATTR_ROW_ARRAY_SIZE, (SQLPOINTER)(uintptr_t)(2+i), 0));
        REQUIRE(!row_size(stmt[i], 2+i));
    }
    puts("STEP allocate and share");
    CALL(pSQLAllocHandle(SQL_HANDLE_DESC, dbc, &shared));
    for (i = 0; i < 2; ++i)
        CALL(pSQLSetStmtAttrW(stmt[i], SQL_ATTR_APP_ROW_DESC, shared, 0));
    CALL(pSQLSetStmtAttrW(stmt[1], SQL_ATTR_ROW_ARRAY_SIZE, (SQLPOINTER)4, 0));
    for (i = 0; i < 2; ++i) REQUIRE(!row_size(stmt[i], 4));
    if (detach) {
        puts("STEP explicit detach");
        for (i = 0; i < 2; ++i)
            CALL(pSQLSetStmtAttrW(stmt[i], SQL_ATTR_APP_ROW_DESC, SQL_NULL_HDESC, 0));
    }
    puts("STEP release shared ARD");
    CALL(pSQLFreeHandle(SQL_HANDLE_DESC, shared));
    for (i = 0; i < 2; ++i) {
        printf("STEP restore statement %d\n", i+1);
        REQUIRE(!row_size(stmt[i], 2+i));
    }
    for (i = 0; i < 2; ++i) {
        SQLINTEGER value = 0;
        SQLLEN bytes = -1;
        printf("STEP reuse statement %d\n", i+1);
        CALL(pSQLSetStmtAttrW(stmt[i], SQL_ATTR_ROW_ARRAY_SIZE, (SQLPOINTER)1, 0));
        CALL(pSQLExecDirectW(stmt[i], (SQLWCHAR *)(i ? L"SELECT 23" : L"SELECT 17"), SQL_NTS));
        CALL(pSQLFetch(stmt[i]));
        CALL(pSQLGetData(stmt[i], 1, SQL_C_SLONG, &value, sizeof(value), &bytes));
        REQUIRE(bytes == sizeof(value) && value == (i ? 23 : 17));
        REQUIRE(pSQLFetch(stmt[i]) == SQL_NO_DATA);
        CALL(pSQLFreeStmt(stmt[i], SQL_CLOSE));
    }
    puts("STEP release statements");
    for (i = 0; i < 2; ++i) CALL(pSQLFreeHandle(SQL_HANDLE_STMT, stmt[i]));
    puts("PASS restored sizes 2 3 and reused statements 17 23");
    return 0;
}

int wmain(int argc, WCHAR **argv)
{
    SQLHENV env;
    SQLHDBC dbc;
    HMODULE module, loaded;
    WCHAR system[MAX_PATH], actual[MAX_PATH];
    DWORD n;
    int direct, info, detach;
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    setvbuf(stdout, NULL, _IONBF, 0);
    REQUIRE(argc == 5 && wcslen(argv[4]) < 64);
    direct = !wcscmp(argv[2], L"direct");
    info = !wcscmp(argv[3], L"info");
    detach = !wcscmp(argv[3], L"explicit");
    REQUIRE(direct || !wcscmp(argv[2], L"manager"));
    REQUIRE(info || detach || !wcscmp(argv[3], L"implicit"));
    REQUIRE(!GetModuleHandleW(DLL));
    if (direct) {
        module = LoadLibraryW(argv[1]);
    } else {
        n = GetSystemDirectoryW(system, MAX_PATH);
        REQUIRE(n && n+12 < MAX_PATH);
        wcscat(system, L"\\odbc32.dll");
        manager_build(system);
        module = LoadLibraryW(system);
    }
    REQUIRE(module);
    API_LIST(LOAD)
    if (info && !direct) {
        LOAD(SQLGetInfo)
    }
    CALL(pSQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    CALL(pSQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    CALL(pSQLAllocHandle(SQL_HANDLE_DBC, env, &dbc));
    puts("STEP SQLDriverConnectW");
    CALL(pSQLDriverConnectW(dbc, NULL, (SQLWCHAR *)(direct ? L"Database=:memory:;" :
        L"DRIVER={SQLite3 ODBC Driver (CIS fork)};Database=:memory:;"),
        SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
    loaded = GetModuleHandleW(DLL);
    REQUIRE(loaded && (!direct || loaded == module));
    n = GetModuleFileNameW(loaded, actual, MAX_PATH);
    REQUIRE(n && n < MAX_PATH && !_wcsicmp(actual, argv[1]));
    printf("PASS exact DLL bits=%u route=%ls case=%ls\n", (unsigned)(8*sizeof(void *)), argv[2], argv[3]);
    if (info) REQUIRE(!version_control(dbc, argv[4], !direct));
    else REQUIRE(!descriptors(dbc, detach));
    puts("STEP disconnect and cleanup");
    CALL(pSQLDisconnect(dbc));
    CALL(pSQLFreeHandle(SQL_HANDLE_DBC, dbc));
    CALL(pSQLFreeHandle(SQL_HANDLE_ENV, env));
    REQUIRE(FreeLibrary(module));
    puts("PASS isolated client cleanup");
    return 0;
}
