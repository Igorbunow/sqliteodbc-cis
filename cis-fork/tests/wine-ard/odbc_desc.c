/* Reproduce explicit descriptor allocation without a statement or a DSN.
 * Use a registered test driver supporting Database=:memory: and ODBC 3
 * descriptors. Example: odbc_desc.exe DuckDB [std] */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdio.h>
#include <wchar.h>

#define CHECK(call) do { SQLRETURN r = (call); if (!SQL_SUCCEEDED(r)) { \
    printf("%s returned %d\n", #call, (int)r); return 1; } } while (0)

int wmain(int argc, WCHAR **argv)
{
    SQLHENV env;
    SQLHDBC dbc;
    SQLHDESC desc = SQL_NULL_HDESC;
    SQLWCHAR connect[256];
    SQLRETURN rc;

    if ((argc != 2 && (argc != 3 || wcscmp(argv[2], L"std"))) ||
        !*argv[1] || wcslen(argv[1]) > 128 || wcspbrk(argv[1], L"{};")) return 1;
    swprintf(connect, 256, L"DRIVER={%ls};Database=:memory:;", argv[1]);
    CHECK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    CHECK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    CHECK(SQLAllocHandle(SQL_HANDLE_DBC, env, &dbc));
    CHECK(SQLDriverConnectW(dbc, NULL, connect, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));

    if (argc == 3)
        rc = SQLAllocHandleStd(SQL_HANDLE_DESC, dbc, &desc);
    else
        rc = SQLAllocHandle(SQL_HANDLE_DESC, dbc, &desc);
    printf("Connected. SQLAllocHandle%s(SQL_HANDLE_DESC, dbc, &desc) = %d, handle %s\n",
           argc == 3 ? "Std" : "", (int)rc, desc ? "set" : "null");
    if (SQL_SUCCEEDED(rc) && desc) CHECK(SQLFreeHandle(SQL_HANDLE_DESC, desc));
    CHECK(SQLDisconnect(dbc));
    CHECK(SQLFreeHandle(SQL_HANDLE_DBC, dbc));
    CHECK(SQLFreeHandle(SQL_HANDLE_ENV, env));
    return SQL_SUCCEEDED(rc) && desc ? 0 : 2;
}
