/* One operation per Windows process. The parent creates a disposable peak.db,
 * verifies the installed package and independently checks each completed write. */
#include <windows.h>
#include <psapi.h>
#include <sql.h>
#include <sqlext.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>

_Static_assert(sizeof(SQLLEN) == sizeof(void *), "Unexpected ODBC length width");
enum { CHUNK = 65536, TOTAL = 16 * 1024 * 1024 + 3 };
static unsigned char block[CHUNK + 1];

#define CHECK(expr) do { \
    if (!(expr)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #expr); return 1; } \
} while (0)
#define OK(expr) CHECK((expr) == SQL_SUCCESS)

static int peak(SIZE_T *bytes)
{
    PROCESS_MEMORY_COUNTERS counters;
    CHECK(GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof(counters)));
    *bytes = counters.PeakWorkingSetSize;
    return 0;
}

/* Offset the byte pattern for each chunk so reordering is visible. */
static int transfer(SQLHSTMT st, int reading)
{
    SQLLEN length = SQL_LEN_DATA_AT_EXEC(TOTAL);
    SQLPOINTER token = NULL;
    if (reading) {
        OK(SQLExecDirectW(st, (SQLWCHAR *)L"SELECT payload FROM files WHERE rowid=1", SQL_NTS));
        OK(SQLFetch(st));
    } else {
        OK(SQLPrepareW(st, (SQLWCHAR *)L"UPDATE files SET payload=? WHERE rowid=1", SQL_NTS));
        OK(SQLBindParameter(st, 1, SQL_PARAM_INPUT, SQL_C_BINARY, SQL_LONGVARBINARY,
                            TOTAL, 0, block, CHUNK, &length));
        CHECK(SQLExecute(st) == SQL_NEED_DATA);
        CHECK(SQLParamData(st, &token) == SQL_NEED_DATA && token == block);
    }
    for (int pos = 0; pos < TOTAL; pos += CHUNK) {
        int remaining = TOTAL - pos;
        int size = remaining < CHUNK ? remaining : CHUNK;
        if (reading) {
            block[CHUNK] = 0x5a;
            SQLRETURN rc = SQLGetData(st, 1, SQL_C_BINARY, block, CHUNK, &length);
            CHECK(rc == (remaining > CHUNK ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS));
            CHECK(length == remaining && block[CHUNK] == 0x5a);
        }
        for (int i = 0; i < size; ++i) {
            unsigned char byte = (unsigned char)(i + pos / CHUNK);
            if (reading) {
                CHECK(block[i] == byte);
            } else {
                block[i] = byte;
            }
        }
        if (!reading) OK(SQLPutData(st, block, size));
    }
    if (reading) {
        CHECK(SQLGetData(st, 1, SQL_C_BINARY, block, CHUNK, &length) == SQL_NO_DATA);
        CHECK(SQLFetch(st) == SQL_NO_DATA);
    } else {
        OK(SQLParamData(st, &token));
        OK(SQLRowCount(st, &length));
        CHECK(length == 1);
    }
    return 0;
}

int wmain(int argc, wchar_t **argv)
{
    SQLHENV env;
    SQLHDBC db;
    SQLHSTMT st;
    WCHAR settings[512], actual[MAX_PATH];
    SIZE_T before, after;
    CHECK(argc == 4 && (!wcscmp(argv[2], L"read") || !wcscmp(argv[2], L"write")));
    CHECK(!wcscmp(argv[3], L"0") || !wcscmp(argv[3], L"1"));
    int reading = !wcscmp(argv[2], L"read");
    int enabled = argv[3][0] == L'1';
    CHECK(swprintf(settings, 512, L"Driver={SQLite3 ODBC Driver (CIS fork)};Database=peak.db;"
          L"NoCreat=1;CacheSize=-512;MmapSize=0;StepAPI=1;StrictDataLength=1;"
          L"ReadOnly=%d;IncrementalBlob=%d;", reading, enabled) > 0);
    CHECK(!GetModuleHandleW(L"sqlite3odbc-cis.dll"));
    OK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    OK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    OK(SQLAllocHandle(SQL_HANDLE_DBC, env, &db));
    OK(SQLDriverConnectW(db, NULL, settings, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
    HMODULE driver = GetModuleHandleW(L"sqlite3odbc-cis.dll");
    CHECK(driver);
    DWORD size = GetModuleFileNameW(driver, actual, MAX_PATH);
    CHECK(size && size < MAX_PATH && !_wcsicmp(actual, argv[1]));
    OK(SQLAllocHandle(SQL_HANDLE_STMT, db, &st));
    OK(SQLSetStmtAttrW(st, SQL_ATTR_CURSOR_TYPE, (SQLPOINTER)SQL_CURSOR_FORWARD_ONLY, 0));
    CHECK(!peak(&before));
    CHECK(!transfer(st, reading));
    CHECK(!peak(&after));
    OK(SQLFreeHandle(SQL_HANDLE_STMT, st));
    OK(SQLDisconnect(db));
    OK(SQLFreeHandle(SQL_HANDLE_DBC, db));
    OK(SQLFreeHandle(SQL_HANDLE_ENV, env));
    printf("PASS %u %s %d %d %d %llu %llu\n", (unsigned)sizeof(void *) * 8,
           reading ? "read" : "write", enabled, TOTAL, CHUNK,
           (unsigned long long)before, (unsigned long long)after);
    return 0;
}
