/* The isolated installer test and the Windows System DSN check use
 * separate native clients to confirm the DLL chosen by each manager. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
/* -municode selects wmain. Keep the original unsuffixed ANSI ODBC entry
 * point alongside SQLGetInfoW. Wine 10 exports SQLGetInfoA as a stub. */
#undef SQLGetInfo
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <wchar.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Failed at %d: %s\n", __LINE__, #test); return 1; } } while (0)
#define OK(call) CHECK((call) == SQL_SUCCESS)

/* Never log unrelated data source names or descriptions. */
static int visibility(SQLHENV env, const WCHAR *own, const WCHAR *other, int present,
                      SQLUSMALLINT first)
{
    SQLWCHAR name[SQL_MAX_DSN_LENGTH + 1], description[512];
    SQLUSMALLINT direction = first;
    unsigned found = 0;
    for (;;) {
        SQLSMALLINT name_size, desc_size;
        SQLRETURN rc = SQLDataSourcesW(env, direction, name, SQL_MAX_DSN_LENGTH + 1, &name_size,
                                       description, 512, &desc_size);
        if (rc == SQL_NO_DATA) break;
        if (!SQL_SUCCEEDED(rc)) {
            SQLWCHAR state[6] = {0}, message[256];
            SQLINTEGER native = 0;
            SQLGetDiagRecW(SQL_HANDLE_ENV, env, 1, state, &native, message, 256, NULL);
            fprintf(stderr, "SQLDataSourcesW direction %u returned %d, state %.5ls\n",
                    (unsigned)direction, (int)rc, state);
            return 1;
        }
        CHECK(_wcsicmp(name, other));
        if (!_wcsicmp(name, own)) ++found;
        direction = SQL_FETCH_NEXT;
    }
    CHECK(found == (unsigned)present);
    printf("PASS %s visibility %u-bit own=%u other=0\n",
           first == SQL_FETCH_FIRST_SYSTEM ? "system" : "all", (unsigned)sizeof(void *) * 8, found);
    return 0;
}

/* Only the explicit "icu" mode runs this query. Probe the platform after
 * the driver call so the test cannot help the driver locate the library. */
static int check_icu(SQLHSTMT st)
{
    /* U+30A2 (katakana A) follows U+3044 (hiragana I) in binary order.
     * The Japanese sort keys should reverse this one comparison. */
    SQLWCHAR query[] =
        L"SELECT (cis_sortkey_icu(char(228),'de-DE') < cis_sortkey_icu('z','de-DE')), "
        L"(cis_sortkey_icu(char(228),'sv-SE') > cis_sortkey_icu('z','sv-SE')), "
        L"(cis_sortkey_icu(char(233),'fr') = cis_sortkey_icu(char(101,769),'fr')), "
        L"(char(12450) > char(12356) AND typeof(cis_sortkey_icu(char(12450),'ja'))='blob' "
        L"AND cis_sortkey_icu(char(12450),'ja') < cis_sortkey_icu(char(12356),'ja'))";
    const char *checks[] = {"de-DE", "sv-SE", "fr", "ja kana"};
    SQLRETURN rc = SQLExecDirectW(st, query, SQL_NTS);
    HMODULE icu = LoadLibraryExW(L"icu.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!icu) icu = LoadLibraryExW(L"icuin.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!icu || !GetProcAddress(icu, "ucol_open")) {
        SQLWCHAR state[6], message[512];
        CHECK(rc == SQL_ERROR);
        OK(SQLGetDiagRecW(SQL_HANDLE_STMT, st, 1, state, NULL, message, 512, NULL));
        CHECK(wcsstr(message, L"CIS system ICU collation unavailable") != NULL);
        printf("OPEN system ICU unavailable, expected SQL error %.5ls\n", state);
    } else {
        typedef void (__cdecl *Version)(unsigned char *);
        FARPROC address = GetProcAddress(icu, "u_getVersion");
        if (address) {
            Version get_version;
            unsigned char v[4] = {0};
            memcpy(&get_version, &address, sizeof(get_version));
            get_version(v);
            printf("System ICU %u.%u.%u.%u\n", v[0], v[1], v[2], v[3]);
        }
        CHECK(rc == SQL_SUCCESS);
        OK(SQLFetch(st));
        for (SQLUSMALLINT i = 0; i < 4; ++i) {
            SQLINTEGER value = 0;
            SQLLEN length = 0;
            OK(SQLGetData(st, i + 1, SQL_C_SLONG, &value, sizeof(value), &length));
            printf("ICU %s result %ld\n", checks[i], (long)value);
            CHECK(length == sizeof(value) && value == 1);
        }
        CHECK(SQLFetch(st) == SQL_NO_DATA);
        printf("PASS system ICU comparisons\n");
    }
    if (icu) CHECK(FreeLibrary(icu));
    OK(SQLFreeStmt(st, SQL_CLOSE));
    return 0;
}

/* Exercise a real manager, reusing the handle after changing version policy. */
static int identity(SQLHDBC db, wchar_t **argv)
{
    const WCHAR *options[] = {L"", L"LegacyDriverVer=1;", L"LegacyDriverVer=0;", L""};
    for (int i = 0; i < 4; ++i) {
        SQLWCHAR spec[256], value[256];
        SQLCHAR ansi[32];
        SQLSMALLINT length = -1;
        SQLHSTMT stmt;
        const WCHAR *expected = i == 1 ? L"0.99991" : argv[4];
        CHECK(swprintf(spec, 256, L"DRIVER={SQLite3 ODBC Driver (CIS fork)};"
                       L"Database=:memory:;StepAPI=%d;%ls", i % 2, options[i]) > 0);
        OK(SQLDriverConnectW(db, NULL, spec, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
        HMODULE loaded = GetModuleHandleW(L"sqlite3odbc-cis.dll");
        WCHAR path[MAX_PATH];
        CHECK(loaded && GetModuleFileNameW(loaded, path, MAX_PATH) && !_wcsicmp(path, argv[1]));
        OK(SQLGetInfoW(db, SQL_DRIVER_VER, value, sizeof(value), &length));
        CHECK(length == (SQLSMALLINT)(2 * wcslen(expected)) && !wcscmp(value, expected));
        /* A separate process can time out the ANSI manager probe independently. */
        if (!wcscmp(argv[2], L"identity-ansi")) {
            OK(SQLGetInfo(db, SQL_DRIVER_VER, ansi, sizeof(ansi), &length));
            CHECK(length == (SQLSMALLINT)wcslen(expected) && ansi[length] == 0);
            for (int j = 0; j < length; ++j) CHECK(ansi[j] == expected[j]);
        }
        OK(SQLAllocHandle(SQL_HANDLE_STMT, db, &stmt));
        OK(SQLExecDirectW(stmt, L"SELECT cis_driver_version(), cis_driver_revision()", SQL_NTS));
        OK(SQLFetch(stmt));
        for (int col = 1; col <= 2; ++col) {
            SQLLEN bytes;
            OK(SQLGetData(stmt, col, SQL_C_WCHAR, value, sizeof(value), &bytes));
            CHECK(bytes == (SQLLEN)(2 * wcslen(argv[col == 1 ? 3 : 5])));
            CHECK(!wcscmp(value, argv[col == 1 ? 3 : 5]));
        }
        OK(SQLFreeHandle(SQL_HANDLE_STMT, stmt));
        OK(SQLDisconnect(db));
    }
    printf("PASS SQL_DRIVER_VER %s, legacy override, build and reconnect\n",
           !wcscmp(argv[2], L"identity-ansi") ? "A/W" : "W");
    return 0;
}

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
    int check_build = argc == 6 && (!wcscmp(argv[2], L"identity") || !wcscmp(argv[2], L"identity-ansi"));
    int system_dsn = argc == 5;
    int icu = argc == 3 && !wcscmp(argv[2], L"icu");
    CHECK((argc == 2 || icu || system_dsn || check_build) && sizeof(SQLLEN) == sizeof(void *));
    if (system_dsn) {
        CHECK(!wcscmp(argv[2], L"absent") || !wcscmp(argv[2], L"present") ||
              !wcscmp(argv[2], L"maintenance"));
        for (int i = 3; i <= 4; ++i) {
            const WCHAR *prefix = ((i == 3) == (sizeof(void *) == 8)) ? L"CIS_SYS_x64_" : L"CIS_SYS_x86_";
            CHECK(!wcsncmp(argv[i], prefix, 12) && wcslen(argv[i]) == 28 &&
                  wcsspn(argv[i] + 12, L"0123456789abcdef") == 16);
        }
        CHECK(!wcscmp(argv[3] + 12, argv[4] + 12));

        /* Record the actual client context before touching either manager. */
        BYTE admins[SECURITY_MAX_SID_SIZE];
        DWORD size = sizeof(admins);
        BOOL member;
        CHECK(CreateWellKnownSid(WinBuiltinAdministratorsSid, NULL, admins, &size));
        CHECK(CheckTokenMembership(NULL, admins, &member));
        printf("Client access %u-bit %s\n", (unsigned)sizeof(void *) * 8,
               member ? "administrator" : "standard");
    }
    CHECK(GetModuleHandleW(L"sqlite3odbc-cis.dll") == NULL);
    OK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    OK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    /* Maintenance checks the ordinary list and the actual connection.
     * The dedicated visibility test additionally requests the system-only list. */
    int present = system_dsn && wcscmp(argv[2], L"absent") != 0;
    int failed = system_dsn && visibility(env, argv[3], argv[4], present, SQL_FETCH_FIRST);
    if (present && !wcscmp(argv[2], L"present"))
        failed |= visibility(env, argv[3], argv[4], 1, SQL_FETCH_FIRST_SYSTEM);
    if (system_dsn && !present) {
        OK(SQLFreeHandle(SQL_HANDLE_ENV, env));
        return failed;
    }
    OK(SQLAllocHandle(SQL_HANDLE_DBC, env, &db));
    if (check_build) {
        CHECK(!identity(db, argv));
        OK(SQLFreeHandle(SQL_HANDLE_DBC, db));
        OK(SQLFreeHandle(SQL_HANDLE_ENV, env));
        return 0;
    }
    if (system_dsn) {
        SQLWCHAR status[8] = {0};
        OK(SQLConnectW(db, argv[3], SQL_NTS, NULL, 0, NULL, 0));
        OK(SQLGetInfoW(db, SQL_DATA_SOURCE_READ_ONLY, status, sizeof(status), NULL));
        CHECK(!wcscmp(status, L"Y"));
    } else {
        OK(SQLDriverConnectW(db, NULL, (SQLWCHAR *)
#ifdef CIS_WINDOWS_XP
            L"DRIVER={SQLite3 ODBC Driver (CIS XP experimental)};Database=:memory:;BigInt=1;",
#else
            L"DRIVER={SQLite3 ODBC Driver (CIS fork)};Database=:memory:;BigInt=1;",
#endif
            SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
    }
    driver = GetModuleHandleW(L"sqlite3odbc-cis.dll");
    CHECK(driver && GetModuleFileNameW(driver, path, MAX_PATH) && !_wcsicmp(path, argv[1]));
    OK(SQLAllocHandle(SQL_HANDLE_STMT, db, &st));
    if (icu) CHECK(!check_icu(st));  /* Reuse this statement for NFC and BIGINT. */
    SQLWCHAR *query = system_dsn ? L"SELECT n FROM marker" :
                      L"SELECT 9007199254740993 WHERE cis_nfc_u16_0(char(1077,776))=char(1105)";
    OK(SQLExecDirectW(st, query, SQL_NTS));
    OK(SQLFetch(st));
    OK(SQLGetData(st, 1, SQL_C_SBIGINT, &value, sizeof(value), &bytes));
    int64_t expected = INT64_C(9007199254740993) + (system_dsn && sizeof(void *) == 4 ? 2 : 0);
    CHECK(value == expected && bytes == 8 && SQLFetch(st) == SQL_NO_DATA);
    if (system_dsn) printf("PASS read-only SQLConnectW marker %lld\n", (long long)value);
    OK(SQLFreeHandle(SQL_HANDLE_STMT, st));
    OK(SQLDisconnect(db));
    OK(SQLFreeHandle(SQL_HANDLE_DBC, db));
    OK(SQLFreeHandle(SQL_HANDLE_ENV, env));
    CHECK(!failed);
    printf("PASS installed ODBC %d-bit\n", (int)sizeof(void *) * 8);
    return 0;
}
