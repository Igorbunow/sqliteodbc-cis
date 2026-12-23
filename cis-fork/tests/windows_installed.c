/* Run only in the isolated installer test. Check the DLL chosen by the
 * process-native manager, then read a 64-bit value through ODBC. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Failed at %d: %s\n", __LINE__, #test); return 1; } } while (0)
#define OK(call) CHECK((call) == SQL_SUCCESS)

int wmain(int argc, wchar_t **argv)
{
    SQLHENV env;
    SQLHDBC db;
    SQLHSTMT st;
    HMODULE driver;
    WCHAR path[MAX_PATH];
    SQLBIGINT value = 0;
    SQLLEN bytes = 0;

    if (argc == 3 && !wcscmp(argv[2], L"hold")) {
        /* Block removal of one file until the parent has checked rollback. */
        HANDLE file = CreateFileW(argv[1], GENERIC_READ, FILE_SHARE_READ, NULL,
                                  OPEN_EXISTING, 0, NULL);
        CHECK(file != INVALID_HANDLE_VALUE);
        FILE *ready = fopen("held", "w");
        CHECK(ready);
        fclose(ready);
        for (int i = 0; i < 950 && GetFileAttributesW(L"release") == INVALID_FILE_ATTRIBUTES; ++i)
            Sleep(100);
        CHECK(CloseHandle(file));
        return 0;
    }
    CHECK(argc == 2 && sizeof(SQLLEN) == sizeof(void *));
    CHECK(GetModuleHandleW(L"sqlite3odbc-cis.dll") == NULL);
    OK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    OK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    OK(SQLAllocHandle(SQL_HANDLE_DBC, env, &db));
    OK(SQLDriverConnectW(db, NULL, (SQLWCHAR *)
        L"DRIVER={SQLite3 ODBC Driver (CIS fork)};Database=:memory:;BigInt=1;",
        SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
    driver = GetModuleHandleW(L"sqlite3odbc-cis.dll");
    CHECK(driver && GetModuleFileNameW(driver, path, MAX_PATH) && !_wcsicmp(path, argv[1]));
    OK(SQLAllocHandle(SQL_HANDLE_STMT, db, &st));
    OK(SQLExecDirectW(st, (SQLWCHAR *)L"SELECT 9007199254740993 WHERE cis_nfc_u16_0(char(1077,776))=char(1105)",
                      SQL_NTS));
    OK(SQLFetch(st));
    OK(SQLGetData(st, 1, SQL_C_SBIGINT, &value, sizeof(value), &bytes));
    CHECK(value == INT64_C(9007199254740993) && bytes == 8 && SQLFetch(st) == SQL_NO_DATA);
    OK(SQLFreeHandle(SQL_HANDLE_STMT, st));
    OK(SQLDisconnect(db));
    OK(SQLFreeHandle(SQL_HANDLE_DBC, db));
    OK(SQLFreeHandle(SQL_HANDLE_ENV, env));
    printf("PASS installed ODBC %d-bit\n", (int)sizeof(void *) * 8);
    return 0;
}
