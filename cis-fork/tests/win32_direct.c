/* Direct Windows x86 ABI check for test_win32_engine.py. Run only in the
 * disposable test folder. Read one ASCII test statement from the harness. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

_Static_assert(sizeof(void *) == 4 && sizeof(SQLLEN) == 4 &&
               sizeof(SQLULEN) == 4 && sizeof(SQLBIGINT) == 8 && sizeof(SQLWCHAR) == 2, "Expected Win32 ODBC");

/* Use the MinGW ODBC declarations, including their stdcall convention.
 * Resolve against the test DLL itself, without installing a driver. */
#define LOAD(name) \
    __typeof__(&name) call_##name; \
    do { \
        FARPROC address = GetProcAddress(driver, #name); \
        CHECK(address != NULL); \
        memcpy(&call_##name, &address, sizeof(address)); \
    } while (0)
#define CHECK(test) do { \
    if (!(test)) { \
        fprintf(stderr, "Win32 check failed at %d: %s\n", __LINE__, #test); \
        return 1; \
    } \
} while (0)
#define OK(fn, ...) CHECK(call_##fn(__VA_ARGS__) == SQL_SUCCESS)

int main(int argc, char **argv)
{
    HMODULE driver;
    WCHAR path[MAX_PATH];
    DWORD size;
    SQLHENV env;
    SQLHDBC db;
    SQLHSTMT st;
    SQLWCHAR sql[4096];
    SQLSMALLINT columns;
    SQLRETURN rc;
    SQLBIGINT key = 0;
    struct {
        SQLLEN value;
        uint32_t guard;
    } length = {0, 0x12345678};
    char input[4096], text[512];
    size_t n;
    SQLWCHAR settings[80];

    CHECK(argc == 2 && (!strcmp(argv[1], "0") || !strcmp(argv[1], "1")));
    CHECK(swprintf(settings, 80, L"Database=engine.db;NoCreat=1;BigInt=1;StepAPI=%d;",
                   argv[1][0] - '0') > 0);
    n = fread(input, 1, sizeof(input), stdin);
    CHECK(n > 0 && n < sizeof(input) && feof(stdin) && !ferror(stdin));
    input[n] = 0;
    CHECK(MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, input, -1, sql, 4096) > 0);
    size = GetFullPathNameW(L"sqlite3odbc-cis.dll", MAX_PATH, path, NULL);
    CHECK(size && size < MAX_PATH);
    driver = LoadLibraryW(path);
    if (!driver) {
        fprintf(stderr, "LoadLibraryW failed with %lu\n", GetLastError());
        return 1;
    }
    LOAD(SQLAllocHandle);
    LOAD(SQLSetEnvAttr);
    LOAD(SQLDriverConnectW);
    LOAD(SQLExecDirectW);
    LOAD(SQLNumResultCols);
    LOAD(SQLRowCount);
    LOAD(SQLFetch);
    LOAD(SQLGetData);
    LOAD(SQLGetDiagRecW);
    LOAD(SQLFreeStmt);
    LOAD(SQLFreeHandle);
    LOAD(SQLDisconnect);

    OK(SQLAllocHandle, SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env);
    OK(SQLSetEnvAttr, env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0);
    OK(SQLAllocHandle, SQL_HANDLE_DBC, env, &db);
    OK(SQLDriverConnectW, db, NULL, settings, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT);
    OK(SQLAllocHandle, SQL_HANDLE_STMT, db, &st);
    OK(SQLExecDirectW, st, L"SELECT json_extract(payload,'$[0]') FROM parts WHERE id=1", SQL_NTS);
    OK(SQLFetch, st);
    OK(SQLGetData, st, 1, SQL_C_SBIGINT, &key, sizeof(key), &length.value);
    CHECK(key == INT64_C(9007199254740993) && length.value == 8 && length.guard == 0x12345678);
    CHECK(call_SQLFetch(st) == SQL_NO_DATA);
    OK(SQLFreeStmt, st, SQL_CLOSE);
    rc = call_SQLExecDirectW(st, sql, SQL_NTS);
    if (rc != SQL_SUCCESS) {
        SQLWCHAR state[6], message[512];
        SQLINTEGER native;
        SQLSMALLINT size;
        if (call_SQLGetDiagRecW(SQL_HANDLE_STMT, st, 1, state, &native, message, 512, &size) == SQL_SUCCESS)
            fwprintf(stderr, L"%ls (%ld) %ls\n", state, (long)native, message);
        return 1;
    }
    OK(SQLNumResultCols, st, &columns);
    CHECK(columns == 0 || columns == 1);
    if (!columns) {
        OK(SQLRowCount, st, &length.value);
        CHECK(length.value == 1 && length.guard == 0x12345678);
    } else {
        while ((rc = call_SQLFetch(st)) == SQL_SUCCESS) {
            OK(SQLGetData, st, 1, SQL_C_CHAR, text, sizeof(text), &length.value);
            CHECK(length.guard == 0x12345678 && length.value >= 0 &&
                  (size_t)length.value < sizeof(text) && text[length.value] == 0);
            CHECK(puts(text) >= 0);
        }
        CHECK(rc == SQL_NO_DATA);
    }
    OK(SQLFreeHandle, SQL_HANDLE_STMT, st);
    OK(SQLDisconnect, db);
    OK(SQLFreeHandle, SQL_HANDLE_DBC, db);
    OK(SQLFreeHandle, SQL_HANDLE_ENV, env);
    CHECK(FreeLibrary(driver));
    return 0;
}
