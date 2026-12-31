/* Read-only C89 viewer. Native Windows (including 98/2000/XP), classic
 * compilers and macOS verification pending. No device access or polling. */
#define EXAMPLE_FILE "C:\\DATA\\METER.DB"
#define EXAMPLE_NAME "DemoMeter"
#include "../../languages/native.h"
#include <string.h>

static int display(SQLHSTMT stmt)
{
    SQLCHAR query[] = "SELECT Seq, RecordedUTC, Channel, Microvolts, Quality "
                      "FROM Reading ORDER BY Seq";
    SQLCHAR utc[21], channel[17], quality[13];
    SQLINTEGER seq, uv, previous = 0;
    ExampleLength lengths[5];
    SQLRETURN rc;
    unsigned long count = 0, gaps = 0;

    if (!checked(SQLExecDirect(stmt, query, SQL_NTS), SQL_HANDLE_STMT, stmt, "query"))
        return 0;
    if (!checked(SQLBindCol(stmt, 1, SQL_C_SLONG, &seq, sizeof(seq), &lengths[0]),
                 SQL_HANDLE_STMT, stmt, "bind sequence") ||
        !checked(SQLBindCol(stmt, 2, SQL_C_CHAR, utc, sizeof(utc), &lengths[1]),
                 SQL_HANDLE_STMT, stmt, "bind source time") ||
        !checked(SQLBindCol(stmt, 3, SQL_C_CHAR, channel, sizeof(channel), &lengths[2]),
                 SQL_HANDLE_STMT, stmt, "bind channel") ||
        !checked(SQLBindCol(stmt, 4, SQL_C_SLONG, &uv, sizeof(uv), &lengths[3]),
                 SQL_HANDLE_STMT, stmt, "bind value") ||
        !checked(SQLBindCol(stmt, 5, SQL_C_CHAR, quality, sizeof(quality), &lengths[4]),
                 SQL_HANDLE_STMT, stmt, "bind quality")) return 0;
    for (;;) {
        rc = SQLFetch(stmt);
        if (rc == SQL_NO_DATA) break;
        if (!checked(rc, SQL_HANDLE_STMT, stmt, "fetch") || rc != SQL_SUCCESS) return 0;
        if (lengths[0] < 0 || lengths[1] != 20 || lengths[2] < 1 ||
            lengths[2] > 16 || lengths[4] < 1 || lengths[4] > 12 || seq <= previous) {
            fprintf(stderr, "Invalid sequence or incomplete row\n");
            return 0;
        }
        previous = seq;
        printf("%ld %s %s ", (long)seq, (char *)utc, (char *)channel);
        if (lengths[3] == SQL_NULL_DATA && !strcmp((char *)quality, "MISSING")) {
            puts("MISSING");
            ++gaps;
        } else if (lengths[3] >= 0 && !strcmp((char *)quality, "OK")) {
            printf("%ld uV OK\n", (long)uv);
        } else {
            fprintf(stderr, "Inconsistent value and quality\n");
            return 0;
        }
        ++count;
    }
    if (!count) {
        fprintf(stderr, "No samples\n");
        return 0;
    }
    printf("PASS %lu samples, %lu missing\n", count, gaps);
    return 1;
}

int main(void)
{
    SQLHENV env = SQL_NULL_HENV;
    SQLHDBC db = SQL_NULL_HDBC;
    SQLHSTMT stmt = SQL_NULL_HSTMT;
    SQLCHAR connection[] = EXAMPLE_DSN "ReadOnly=1;NoCreat=1;";
    SQLCHAR completed[2048];
    int connected = 0, result = 1;

    if (!checked(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env),
                 SQL_HANDLE_ENV, SQL_NULL_HANDLE, "allocate environment")) return 1;
    if (!checked(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0),
                 SQL_HANDLE_ENV, env, "set ODBC 3")) goto done;
    if (!checked(SQLAllocHandle(SQL_HANDLE_DBC, env, &db),
                 SQL_HANDLE_ENV, env, "allocate connection")) goto done;
    if (!checked(SQLDriverConnect(db, NULL, connection, SQL_NTS, completed, sizeof(completed),
                                  NULL, SQL_DRIVER_NOPROMPT),
                 SQL_HANDLE_DBC, db, "connect")) goto done;
    connected = 1;
    if (!checked(SQLAllocHandle(SQL_HANDLE_STMT, db, &stmt),
                 SQL_HANDLE_DBC, db, "allocate statement")) goto done;
    if (display(stmt)) result = 0;
done:
    if (stmt) SQLFreeHandle(SQL_HANDLE_STMT, stmt);
    if (connected) SQLDisconnect(db);
    if (db) SQLFreeHandle(SQL_HANDLE_DBC, db);
    SQLFreeHandle(SQL_HANDLE_ENV, env);
    return result;
}
