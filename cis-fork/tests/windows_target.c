/* Exercise the adjacent DLL directly, without installing it or editing a DSN. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdio.h>
#include <string.h>
#include "../../sqliteodbc-0.99991/cis_win_utf8.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed line %d: %s\n", __LINE__, #x); return 1; } } while (0)
#define LOAD(fn) __typeof__(&fn) p##fn; do { \
    FARPROC address = GetProcAddress(module, #fn); \
    CHECK(address); memcpy(&p##fn, &address, sizeof(address)); \
} while (0)
#define OK(x) do { SQLRETURN status = (x); CHECK(SQL_SUCCEEDED(status)); } while (0)

int main(int argc, char **argv)
{
    SQLHENV env;
    SQLHDBC dbc;
    SQLHSTMT stmt;
    SQLUINTEGER notification = 99;
    SQLRETURN rc;
    SQLLEN bytes;
    SQLWCHAR conn[] = L"Database=:memory:;BigInt=1;";
    SQLWCHAR query[] = L"SELECT sqlite_version(),cis_nfkc_u16_0(char(65313)),9007199254740993";
    SQLWCHAR path[MAX_PATH];
    SQLBIGINT id;
    char text[64];
    WCHAR valid[] = {0xd83d, 0xde80, 0}, bad[] = {0xd800, 0}, low[] = {0xdc00, 0};
    DWORD start;
    CHECK(argc == 3 && (!strcmp(argv[1], "xp") || !strcmp(argv[1], "current")));
    int xp = !strcmp(argv[1], "xp");
    CHECK(cisWideToUtf8(valid, NULL, 0) == 5);
    CHECK(cisWideToUtf8(valid, text, sizeof(text)) == 5 && !memcmp(text, "\xf0\x9f\x9a\x80", 5));
    CHECK(!cisWideToUtf8(bad, text, sizeof(text)) && !cisWideToUtf8(low, NULL, 0));
    DWORD len = GetModuleFileNameW(NULL, path, MAX_PATH);
    CHECK(len && len < MAX_PATH && wcsrchr(path, L'\\') != NULL);
    WCHAR *base = wcsrchr(path, L'\\') + 1;
    CHECK(base - path + sizeof(L"sqlite3odbc-cis.dll") / sizeof(WCHAR) <= MAX_PATH);
    wcscpy(base, L"sqlite3odbc-cis.dll");
    HMODULE module = LoadLibraryW(path);
    CHECK(module);
    LOAD(SQLAllocHandle); LOAD(SQLSetEnvAttr); LOAD(SQLDriverConnectW);
    LOAD(SQLGetInfoW); LOAD(SQLSetStmtAttrW); LOAD(SQLSetConnectAttrW);
    LOAD(SQLExecDirectW); LOAD(SQLFetch); LOAD(SQLGetData); LOAD(SQLFreeHandle); LOAD(SQLDisconnect);
    OK(pSQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    OK(pSQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    OK(pSQLAllocHandle(SQL_HANDLE_DBC, env, &dbc));
    OK(pSQLDriverConnectW(dbc, NULL, conn, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
    OK(pSQLGetInfoW(dbc, 10025, &notification, sizeof(notification), NULL));
    CHECK(notification == (SQLUINTEGER)!xp);
    OK(pSQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt));
    if (xp) {
        CHECK(pSQLSetStmtAttrW(stmt, 30, (SQLPOINTER)1, 0) == SQL_ERROR);
        CHECK(pSQLSetConnectAttrW(dbc, 120, (SQLPOINTER)1, 0) == SQL_ERROR);
    }
    OK(pSQLSetStmtAttrW(stmt, SQL_ATTR_ASYNC_ENABLE, (SQLPOINTER)SQL_ASYNC_ENABLE_ON, 0));
    start = GetTickCount();
    rc = pSQLExecDirectW(stmt, query, SQL_NTS);
    CHECK(rc == SQL_STILL_EXECUTING);
    do {
        Sleep(1);
        CHECK(GetTickCount() - start < 10000);
        rc = pSQLExecDirectW(stmt, query, SQL_NTS);
    } while (rc == SQL_STILL_EXECUTING);
    CHECK(SQL_SUCCEEDED(rc));
    OK(pSQLSetStmtAttrW(stmt, SQL_ATTR_ASYNC_ENABLE, (SQLPOINTER)SQL_ASYNC_ENABLE_OFF, 0));
    OK(pSQLFetch(stmt));
    OK(pSQLGetData(stmt, 1, SQL_C_CHAR, text, sizeof(text), &bytes));
    CHECK(!strcmp(text, argv[2]));
    OK(pSQLGetData(stmt, 2, SQL_C_CHAR, text, sizeof(text), &bytes));
    CHECK(!strcmp(text, "A"));
    OK(pSQLGetData(stmt, 3, SQL_C_SBIGINT, &id, sizeof(id), &bytes));
    CHECK(id == 9007199254740993LL && bytes == 8);
    OK(pSQLFreeHandle(SQL_HANDLE_STMT, stmt));
    OK(pSQLDisconnect(dbc));
    OK(pSQLFreeHandle(SQL_HANDLE_DBC, dbc));
    OK(pSQLFreeHandle(SQL_HANDLE_ENV, env));
    CHECK(FreeLibrary(module));
    printf("PASS %s SQLite %s %u-bit polling, notification=%lu, UTF-16, NFKC, BIGINT\n",
           argv[1], argv[2], (unsigned)(8 * sizeof(void *)), (unsigned long)notification);
    return 0;
}
