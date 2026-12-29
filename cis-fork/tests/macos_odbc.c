/* Native unixODBC smoke test. The harness supplies a private DSN and database. */
#include <sql.h>
#include <sqlext.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

_Static_assert(sizeof(SQLWCHAR) == 2, "Expected UTF-16 unixODBC");
_Static_assert(sizeof(SQLLEN) == 8, "Expected a 64-bit ODBC client");

static void check(SQLRETURN rc, SQLSMALLINT type, SQLHANDLE handle, const char *call)
{
    SQLCHAR state[6], message[512];
    SQLINTEGER native;

    if (SQL_SUCCEEDED(rc)) return;
    fprintf(stderr, "%s returned %d\n", call, (int) rc);
    if (handle && SQL_SUCCEEDED(SQLGetDiagRec(type, handle, 1, state, &native,
                                               message, sizeof(message), NULL))) {
        fprintf(stderr, "%s: %s\n", state, message);
    }
    exit(1);
}

#define DBC(call) check((call), SQL_HANDLE_DBC, dbc, #call)
#define STMT(call) check((call), SQL_HANDLE_STMT, stmt, #call)

int main(void)
{
    SQLHENV env = SQL_NULL_HENV;
    SQLHDBC dbc = SQL_NULL_HDBC;
    SQLHSTMT stmt = SQL_NULL_HSTMT;
    SQLCHAR driver[128], utf8[32];
    SQLWCHAR query[128], value[32];
    SQLWCHAR expected[] = {0x6771, 0x4eac, 0xd83d, 0xde80, 0};
    const char *select = "SELECT id, label, label FROM sample ORDER BY id";
    SQLBIGINT id;
    SQLLEN bytes;
    size_t i;

    check(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env), SQL_HANDLE_ENV, NULL, "environment");
    check(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER) SQL_OV_ODBC3, 0),
          SQL_HANDLE_ENV, env, "ODBC 3");
    check(SQLAllocHandle(SQL_HANDLE_DBC, env, &dbc), SQL_HANDLE_ENV, env, "connection");
    DBC(SQLConnect(dbc, (SQLCHAR *) "CISMacTest", SQL_NTS, NULL, 0, NULL, 0));
    DBC(SQLGetInfo(dbc, SQL_DRIVER_NAME, driver, sizeof(driver), NULL));
    printf("SQL_DRIVER_NAME=%s\n", driver);
    if (strcmp((char *) driver, "sqlite3odbc-cis.dylib")) return 1;
    DBC(SQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt));
    DBC(SQLSetConnectAttr(dbc, SQL_ATTR_AUTOCOMMIT, (SQLPOINTER) SQL_AUTOCOMMIT_OFF, 0));
    STMT(SQLExecDirect(stmt, (SQLCHAR *)
        "INSERT INTO sample VALUES(9007199254740993, char(26481,20140,128640))", SQL_NTS));
    DBC(SQLEndTran(SQL_HANDLE_DBC, dbc, SQL_COMMIT));
    STMT(SQLExecDirect(stmt, (SQLCHAR *) "DELETE FROM sample", SQL_NTS));
    DBC(SQLEndTran(SQL_HANDLE_DBC, dbc, SQL_ROLLBACK));
    for (i = 0; i <= strlen(select); ++i) query[i] = (SQLWCHAR) select[i];
    STMT(SQLExecDirectW(stmt, query, SQL_NTS));
    STMT(SQLFetch(stmt));
    STMT(SQLGetData(stmt, 1, SQL_C_SBIGINT, &id, sizeof(id), &bytes));
    if (bytes != sizeof(id) || id != INT64_C(9007199254740993)) {
        fputs("BIGINT mismatch\n", stderr);
        return 1;
    }
    STMT(SQLGetData(stmt, 2, SQL_C_WCHAR, value, sizeof(value), &bytes));
    if (bytes != 8 || memcmp(value, expected, sizeof(expected))) {
        fputs("UTF-16 mismatch\n", stderr);
        return 1;
    }
    STMT(SQLGetData(stmt, 3, SQL_C_CHAR, utf8, sizeof(utf8), &bytes));
    if (bytes != 10 || memcmp(utf8, "\xe6\x9d\xb1\xe4\xba\xac\xf0\x9f\x9a\x80", 11)) {
        fputs("UTF-8 mismatch\n", stderr);
        return 1;
    }
    if (SQLFetch(stmt) != SQL_NO_DATA) return 1;
    STMT(SQLFreeHandle(SQL_HANDLE_STMT, stmt));
    DBC(SQLEndTran(SQL_HANDLE_DBC, dbc, SQL_ROLLBACK));
    DBC(SQLDisconnect(dbc));
    DBC(SQLFreeHandle(SQL_HANDLE_DBC, dbc));
    check(SQLFreeHandle(SQL_HANDLE_ENV, env), SQL_HANDLE_ENV, NULL, "free environment");
    puts("PASS unixODBC DSN, commit, rollback, BIGINT, UTF-8 and UTF-16");
    return 0;
}
