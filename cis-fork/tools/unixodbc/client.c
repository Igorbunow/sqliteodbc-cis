#include <sql.h>
#include <sqlext.h>
#include <stdio.h>
#include <string.h>
#define OK(expr) do { if (!SQL_SUCCEEDED(expr)) return 2; } while (0)

int main(int argc, char **argv) {
    SQLHENV env;
    SQLHDBC dbc;
    SQLHSTMT stmt;
    SQLSMALLINT full = -1, short_len = -1, wlen = -1, rec_len = -1;
    SQLCHAR buf[4] = {0xaa, 0xaa, 0xaa, 0xaa}, rec[3], state[6];
    SQLINTEGER native;
    SQLWCHAR wide[4];
    SQLRETURN rc, trunc;
    if (argc != 2) return 2;
    OK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    OK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    OK(SQLAllocHandle(SQL_HANDLE_DBC, env, &dbc));
    OK(SQLDriverConnect(dbc, NULL, (SQLCHAR *)argv[1], SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
    OK(SQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt));
    if (SQLExecDirect(stmt, (SQLCHAR *)"select 1", SQL_NTS) != SQL_ERROR) return 2;
    OK(SQLGetDiagRec(SQL_HANDLE_STMT, stmt, 1, state, &native, rec, 3, &rec_len));
    OK(SQLGetDiagFieldW(SQL_HANDLE_STMT, stmt, 1, SQL_DIAG_MESSAGE_TEXT, wide, sizeof wide, &wlen));
    rc = SQLGetDiagField(SQL_HANDLE_STMT, stmt, 1, SQL_DIAG_MESSAGE_TEXT, NULL, 0, &full);
    trunc = SQLGetDiagField(SQL_HANDLE_STMT, stmt, 1, SQL_DIAG_MESSAGE_TEXT, buf, 3, &short_len);
    printf("length=%d short_length=%d bytes=%02x %02x %02x guard=%02x W_length=%d\n",
           full, short_len, buf[0], buf[1], buf[2], buf[3], wlen);
    SQLFreeHandle(SQL_HANDLE_STMT, stmt);
    SQLDisconnect(dbc);
    SQLFreeHandle(SQL_HANDLE_DBC, dbc);
    SQLFreeHandle(SQL_HANDLE_ENV, env);
    return !(rc == SQL_SUCCESS && full == 9 && trunc == SQL_SUCCESS_WITH_INFO &&
             short_len == 9 && !memcmp(buf, "UN", 3) && buf[3] == 0xaa &&
             wlen == 18 && wide[0]=='U' && wide[1]=='N' && wide[2]=='I' && !wide[3] &&
             rec_len == 9 && !memcmp(rec, "UN", 3));
}
