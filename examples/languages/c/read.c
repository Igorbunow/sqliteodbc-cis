/* Verification pending on native Windows, MSVC, Borland, legacy guests and macOS. */
#include "../native.h"
#include <string.h>

int main(void)
{
    SQLHENV env = SQL_NULL_HENV;
    SQLHDBC db = SQL_NULL_HDBC;
    SQLHSTMT stmt = SQL_NULL_HSTMT;
    SQLCHAR connection[] = EXAMPLE_DSN "ReadOnly=1;NoCreat=1;";
    SQLCHAR sql[] = "SELECT hex(label) FROM sample WHERE id = ?";
    SQLINTEGER id = 1;
    SQLCHAR hex[64], completed[2048];
    ExampleLength length = 0;
    int connected = 0, result = 1;
    const char expected[] = "436166C3A920E69DB1E4BAAC";

    if (!checked(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env),
                 SQL_HANDLE_ENV, SQL_NULL_HANDLE, "allocate environment")) return 1;
    if (!checked(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0),
                 SQL_HANDLE_ENV, env, "set ODBC 3")) goto done;
    if (!checked(SQLAllocHandle(SQL_HANDLE_DBC, env, &db),
                 SQL_HANDLE_ENV, env, "allocate connection")) goto done;
    if (!checked(SQLDriverConnect(db, NULL, connection, SQL_NTS, completed, sizeof(completed), NULL, SQL_DRIVER_NOPROMPT),
                 SQL_HANDLE_DBC, db, "connect")) goto done;
    connected = 1;
    if (!checked(SQLAllocHandle(SQL_HANDLE_STMT, db, &stmt),
                 SQL_HANDLE_DBC, db, "allocate statement")) goto done;
    if (!checked(SQLPrepare(stmt, sql, SQL_NTS), SQL_HANDLE_STMT, stmt, "prepare")) goto done;
    if (!checked(SQLBindParameter(stmt, 1, SQL_PARAM_INPUT, SQL_C_SLONG, SQL_INTEGER,
                                  10, 0, &id, sizeof(id), NULL),
                 SQL_HANDLE_STMT, stmt, "bind id")) goto done;
    if (!checked(SQLExecute(stmt), SQL_HANDLE_STMT, stmt, "execute")) goto done;
    if (!checked(SQLFetch(stmt), SQL_HANDLE_STMT, stmt, "fetch id 1")) goto done;
    if (!checked(SQLGetData(stmt, 1, SQL_C_CHAR, hex, sizeof(hex), &length),
                 SQL_HANDLE_STMT, stmt, "read hex")) goto done;
    if (length != (ExampleLength)(sizeof(expected) - 1) || strcmp((char *)hex, expected)) {
        fprintf(stderr, "Unexpected demo value. Check the database and id.\n");
        goto done;
    }
    if (SQLFetch(stmt) != SQL_NO_DATA) {
        fprintf(stderr, "Expected end of result set\n");
        goto done;
    }
    printf("PASS %s\n", (char *)hex);
    result = 0;
done:
    if (stmt) SQLFreeHandle(SQL_HANDLE_STMT, stmt);
    if (connected) SQLDisconnect(db);
    if (db) SQLFreeHandle(SQL_HANDLE_DBC, db);
    SQLFreeHandle(SQL_HANDLE_ENV, env);
    return result;
}
