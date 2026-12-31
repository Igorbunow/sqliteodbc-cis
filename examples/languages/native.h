/* Native verification pending on Windows (including legacy) and macOS.
 * Include before other headers. Keep the connection text ASCII.
 * The readers select one of these fixed, read-only test routes. */
#ifndef CIS_EXAMPLES_NATIVE_H
#define CIS_EXAMPLES_NATIVE_H

#ifdef UNICODE
#undef UNICODE
#endif
#ifdef _WIN32
#include <windows.h>
#endif
#ifndef ODBCVER
#define ODBCVER 0x0300
#endif
#include <sql.h>
#include <sqlext.h>
#include <stdio.h>

#if defined(_WIN32) && !defined(_WIN64)
/* Also works with 32-bit ODBC 3 headers that predate SQLLEN. */
typedef SQLINTEGER ExampleLength;
#else
typedef SQLLEN ExampleLength;
#endif

#ifndef EXAMPLE_FILE
#define EXAMPLE_FILE "C:\\DATA\\TEST.DB"
#endif
#ifndef EXAMPLE_NAME
#define EXAMPLE_NAME "CISDemo"
#endif

#if defined(CIS_WIN98)
#define EXAMPLE_DSN "Driver={SQLite3 ODBC Driver (CIS 98)};Database=" EXAMPLE_FILE ";"
#elif defined(CIS_WIN2000)
#define EXAMPLE_DSN "Driver={SQLite3 ODBC Driver (CIS 2000)};Database=" EXAMPLE_FILE ";"
#elif defined(CIS_XP)
#define EXAMPLE_DSN "Driver={SQLite3 ODBC Driver (CIS XP experimental)};Database=" EXAMPLE_FILE ";"
#else
#define EXAMPLE_DSN "DSN=" EXAMPLE_NAME ";"
#endif

static int checked(SQLRETURN rc, SQLSMALLINT type, SQLHANDLE handle, const char *operation)
{
    SQLCHAR state[6], message[512];
    SQLINTEGER code;
    SQLSMALLINT length;

    if (rc == SQL_SUCCESS) return 1;
    fprintf(stderr, "%s returned %d\n", operation, (int)rc);
    if (handle && SQL_SUCCEEDED(SQLGetDiagRec(type, handle, 1, state, &code,
                                             message, sizeof(message), &length)))
        fprintf(stderr, "%s: %s\n", (char *)state, (char *)message);
    return rc == SQL_SUCCESS_WITH_INFO;
}
#endif
