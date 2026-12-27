/* Windows ODBC checks in a disposable folder, one client per process.
 * Only installed-* and dsn-W use the machine's CIS registration. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

_Static_assert(sizeof(SQLLEN) == sizeof(void *) && sizeof(SQLULEN) == sizeof(void *) &&
               sizeof(SQLBIGINT) == 8 && sizeof(SQLWCHAR) == 2, "Expected Windows ODBC");

#define DLL L"sqlite3odbc-cis.dll"
#define SENTINEL 0xc15a1234u
#define CHECK(expr) do { \
    if (!(expr)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #expr); return 1; } \
} while (0)
#define LOAD(name) do { \
    FARPROC address = GetProcAddress(module, #name); \
    CHECK(address != NULL); \
    memcpy(&p##name, &address, sizeof(address)); \
} while (0)
#define DECLARE(name) static __typeof__(&name) p##name;
#define COMMON(F) F(SQLAllocHandle) F(SQLFreeHandle) F(SQLSetEnvAttr) F(SQLDisconnect) \
    F(SQLGetDiagRecW) F(SQLSetConnectAttrW) F(SQLEndTran) F(SQLRowCount) \
    F(SQLBindParameter) F(SQLExecute) F(SQLParamData) F(SQLPutData) F(SQLCancel) \
    F(SQLGetStmtAttrW) F(SQLGetDescFieldW) F(SQLBindCol) F(SQLFetch) F(SQLGetData) F(SQLFreeStmt)
#define WIDE(F) F(SQLDriverConnectW) F(SQLExecDirectW) F(SQLPrepareW) F(SQLTablesW) F(SQLColumnsW)
/* The unsuffixed manager entry points use ANSI text. */
#define ANSI(F) F(SQLDriverConnect) F(SQLExecDirect) F(SQLPrepare) F(SQLTables) F(SQLColumns)
DECLARE(SQLConnectW)
DECLARE(SQLGetInfoW)
COMMON(DECLARE)
WIDE(DECLARE)
ANSI(DECLARE)

static int ansi;
static SQLHSTMT st;
typedef struct { SQLLEN value; uint32_t guard; } Length;

static int diagnostic(SQLSMALLINT kind, SQLHANDLE handle, SQLRETURN rc, int line)
{
    SQLWCHAR state[6], message[256];
    SQLINTEGER native;
    fprintf(stderr, "ODBC return %d at %d\n", rc, line);
    for (int i = 1; i <= 4; ++i) {
        SQLRETURN result = pSQLGetDiagRecW(kind, handle, i, state, &native, message, 256, NULL);
        if (!SQL_SUCCEEDED(result)) break;
        fprintf(stderr, "SQLSTATE %ls, native %ld\n", state, (long)native);
    }
    return 1;
}

#define EXPECT(kind, handle, call, expected) do { \
    SQLRETURN status = (call); \
    if (status != (expected)) return diagnostic(kind, handle, status, __LINE__); \
} while (0)
#define DB(call) EXPECT(SQL_HANDLE_DBC, db, call, SQL_SUCCESS)
#define ST(call) EXPECT(SQL_HANDLE_STMT, st, call, SQL_SUCCESS)
#define DIRECT(sql) (ansi ? pSQLExecDirect(st, (SQLCHAR *)sql, SQL_NTS) : \
                            pSQLExecDirectW(st, (SQLWCHAR *)L##sql, SQL_NTS))
#define EXEC(sql) ST(DIRECT(sql))
#define PREPARE(sql) ST(ansi ? pSQLPrepare(st, (SQLCHAR *)sql, SQL_NTS) : \
                               pSQLPrepareW(st, (SQLWCHAR *)L##sql, SQL_NTS))

static int affected(SQLLEN expected)
{
    Length n = {-99, SENTINEL};
    ST(pSQLRowCount(st, &n.value));
    CHECK(n.value == expected && n.guard == SENTINEL);
    return 0;
}

static int binding(SQLHDBC db)
{
    SQLBIGINT value = 0;
    SQLHDESC ard = NULL;
    SQLPOINTER data = NULL;
    Length n = {-99, SENTINEL};
    EXEC("INSERT INTO edits VALUES(2)");
    CHECK(!affected(-1));
    EXPECT(SQL_HANDLE_STMT, st, DIRECT("UPDATE files SET id=id WHERE id=3"), SQL_NO_DATA);
    CHECK(!affected(0));
    DB(pSQLSetConnectAttrW(db, SQL_ATTR_AUTOCOMMIT, (SQLPOINTER)SQL_AUTOCOMMIT_OFF, 0));
    EXEC("UPDATE files SET n=9007199254740993 WHERE id=1");
    CHECK(!affected(1));
    DB(pSQLEndTran(SQL_HANDLE_DBC, db, SQL_COMMIT));
    EXEC("UPDATE files SET n=0 WHERE id=1");
    CHECK(!affected(1));
    DB(pSQLEndTran(SQL_HANDLE_DBC, db, SQL_ROLLBACK));
    DB(pSQLSetConnectAttrW(db, SQL_ATTR_AUTOCOMMIT, (SQLPOINTER)SQL_AUTOCOMMIT_ON, 0));
    EXEC("SELECT n FROM files WHERE id=1 AND cis_nfc_u16_0(char(1077,776))=char(1105) "
         "AND cis_nfd_u16_0(char(44033))=char(4352,4449,4520)");
    ST(pSQLBindCol(st, 1, SQL_C_SBIGINT, &value, sizeof(value), &n.value));
    ST(pSQLGetStmtAttrW(st, SQL_ATTR_APP_ROW_DESC, &ard, sizeof(ard), NULL));
    CHECK(ard != NULL);
    EXPECT(SQL_HANDLE_DESC, ard, pSQLGetDescFieldW(ard, 1, SQL_DESC_DATA_PTR,
           &data, sizeof(data), NULL), SQL_SUCCESS);
    CHECK(data == &value);
    ST(pSQLFetch(st));
    CHECK(value == INT64_C(9007199254740993) && n.value == 8 && n.guard == SENTINEL);
    CHECK(pSQLFetch(st) == SQL_NO_DATA);
    ST(pSQLFreeStmt(st, SQL_UNBIND));
    ST(pSQLFreeStmt(st, SQL_CLOSE));
    puts("PASS counts -1/0/1, transactions, ARD, BIGINT, NFC/NFD");
    return 0;
}

static int tables(void)
{
    Length n = {-99, SENTINEL};
    char name[32];
    puts("Checking SQLTables");
    ST(ansi ? pSQLTables(st, NULL, 0, NULL, 0, (SQLCHAR *)"files", SQL_NTS, NULL, 0) :
              pSQLTablesW(st, NULL, 0, NULL, 0, (SQLWCHAR *)L"files", SQL_NTS, NULL, 0));
    ST(pSQLFetch(st));
    ST(pSQLGetData(st, 3, SQL_C_CHAR, name, sizeof(name), &n.value));
    CHECK(n.value == 5 && n.guard == SENTINEL && !strcmp(name, "files"));
    CHECK(pSQLFetch(st) == SQL_NO_DATA);
    ST(pSQLFreeStmt(st, SQL_CLOSE));
    puts("PASS SQLTables");
    return 0;
}

static int columns(void)
{
    const char *names[] = {"id", "n", "payload"};
    Length n = {-99, SENTINEL};
    char name[32];
    puts("Checking SQLColumns");
    ST(ansi ? pSQLColumns(st, NULL, 0, NULL, 0, (SQLCHAR *)"files", SQL_NTS, NULL, 0) :
              pSQLColumnsW(st, NULL, 0, NULL, 0, (SQLWCHAR *)L"files", SQL_NTS, NULL, 0));
    for (int i = 0; i < 3; ++i) {
        ST(pSQLFetch(st));
        ST(pSQLGetData(st, 4, SQL_C_CHAR, name, sizeof(name), &n.value));
        CHECK(n.value == (SQLLEN)strlen(names[i]) && n.guard == SENTINEL && !strcmp(name, names[i]));
    }
    CHECK(pSQLFetch(st) == SQL_NO_DATA);
    ST(pSQLFreeStmt(st, SQL_CLOSE));
    puts("PASS SQLColumns");
    return 0;
}

enum { TOTAL = 131071, CHUNK = 4093 };

static int write_blob(int cancel)
{
    unsigned char block[CHUNK];
    Length length = {SQL_LEN_DATA_AT_EXEC(TOTAL), SENTINEL};
    SQLPOINTER token = NULL;
    PREPARE("UPDATE files SET payload=? WHERE rowid=1");
    ST(pSQLBindParameter(st, 1, SQL_PARAM_INPUT, SQL_C_BINARY, SQL_LONGVARBINARY,
                         TOTAL, 0, block, sizeof(block), &length.value));
    EXPECT(SQL_HANDLE_STMT, st, pSQLExecute(st), SQL_NEED_DATA);
    EXPECT(SQL_HANDLE_STMT, st, pSQLParamData(st, &token), SQL_NEED_DATA);
    CHECK(token == block);
    for (int pos = 0; pos < TOTAL; pos += CHUNK) {
        int count = TOTAL - pos < CHUNK ? TOTAL - pos : CHUNK;
        for (int j = 0; j < count; ++j) block[j] = (unsigned char)(pos + j);
        ST(pSQLPutData(st, block, count));
        if (cancel) {
            ST(pSQLCancel(st));
            ST(pSQLFreeStmt(st, SQL_CLOSE));
            break;
        }
    }
    if (!cancel) {
        ST(pSQLParamData(st, &token));
        CHECK(!affected(1));
    }
    CHECK(length.guard == SENTINEL);
    ST(pSQLFreeStmt(st, SQL_RESET_PARAMS));
    return 0;
}

static int blobs(void)
{
    unsigned char block[CHUNK];
    Length n = {-99, SENTINEL};
    CHECK(!write_blob(1));
    EXEC("SELECT payload FROM files WHERE rowid=1");
    ST(pSQLFetch(st));
    ST(pSQLGetData(st, 1, SQL_C_BINARY, block, sizeof(block), &n.value));
    CHECK(n.value == 1 && n.guard == SENTINEL && block[0] == 0xab);
    ST(pSQLFreeStmt(st, SQL_CLOSE));
    CHECK(!write_blob(0));
    EXEC("SELECT payload FROM files WHERE rowid=1");
    ST(pSQLFetch(st));
    for (int pos = 0; pos < TOTAL; pos += CHUNK) {
        int count = TOTAL - pos < CHUNK ? TOTAL - pos : CHUNK;
        EXPECT(SQL_HANDLE_STMT, st, pSQLGetData(st, 1, SQL_C_BINARY, block, sizeof(block), &n.value),
               TOTAL - pos > CHUNK ? SQL_SUCCESS_WITH_INFO : SQL_SUCCESS);
        CHECK(n.value == TOTAL - pos && n.guard == SENTINEL);
        for (int j = 0; j < count; ++j) CHECK(block[j] == (unsigned char)(pos + j));
    }
    CHECK(pSQLGetData(st, 1, SQL_C_BINARY, block, sizeof(block), &n.value) == SQL_NO_DATA);
    CHECK(pSQLFetch(st) == SQL_NO_DATA);
    ST(pSQLFreeStmt(st, SQL_CLOSE));
    puts("PASS cancelled write, preserved byte, retry, 131071 bytes in 4093-byte chunks");
    return 0;
}

/* Only the test thread changes locale. Check the actual conversion against
 * a numeric page before attributing any result to that page. */
static int international, strict;

static int conversion_error(SQLRETURN rc)
{
    WCHAR state[6];
    CHECK(rc == SQL_ERROR);
    CHECK(SQL_SUCCEEDED(pSQLGetDiagRecW(SQL_HANDLE_STMT, st, 1, state, NULL, NULL, 0, NULL)));
    CHECK(!wcscmp(state, L"22018"));
    return 0;
}

static int legacy_loss(UINT page, int width)
{
    /* Retrying as WCHAR must start at the first character. */
    WCHAR wide[16];
    char out[32];
    SQLLEN n = -99;
    SQLRETURN rc;
    memset(out, 0x55, sizeof(out));
    EXEC("SELECT 'A'||char(0)||char(128268)");
    ST(pSQLFetch(st));
    rc = pSQLGetData(st, 1, SQL_C_CHAR, out, sizeof(out), &n);
    if (strict) {
        CHECK(!conversion_error(rc));
        CHECK(n == -99 && out[0] == 0x55);
        ST(pSQLGetData(st, 1, SQL_C_WCHAR, wide, sizeof(wide), &n));
        CHECK(n == 8 && wide[0] == 'A' && !wide[1] && wide[2] == 0xd83d && wide[3] == 0xdd0c);
    } else {
        CHECK(rc == SQL_SUCCESS && n > 2 && out[0] == 'A' && !out[1]);
    }
    ST(pSQLFreeStmt(st, SQL_CLOSE));
    if (strict && page == 1252) {
        EXEC("SELECT char(0xff21)");
        ST(pSQLFetch(st));
        CHECK(!conversion_error(pSQLGetData(st, 1, SQL_C_CHAR, out, sizeof(out), &n)));
        ST(pSQLFreeStmt(st, SQL_CLOSE));
    }
    if (strict && width == 2) {
        SQLPOINTER token;
        char broken[] = {'X', 0, (char)0x81};
        CHECK(IsDBCSLeadByteEx(page, 0x81));
        for (int stream = 0; stream <= 1; ++stream) {
            PREPARE("INSERT INTO reject_loss VALUES(?)");
            n = stream ? SQL_LEN_DATA_AT_EXEC(3) : 3;
            ST(pSQLBindParameter(st, 1, SQL_PARAM_INPUT, SQL_C_CHAR, SQL_VARCHAR, 32, 0,
                                 broken, 3, &n));
            if (stream) {
                EXPECT(SQL_HANDLE_STMT, st, pSQLExecute(st), SQL_NEED_DATA);
                EXPECT(SQL_HANDLE_STMT, st, pSQLParamData(st, &token), SQL_NEED_DATA);
                ST(pSQLPutData(st, broken, 3));
                CHECK(!conversion_error(pSQLParamData(st, &token)));
            } else {
                CHECK(!conversion_error(pSQLExecute(st)));
            }
            ST(pSQLFreeStmt(st, SQL_RESET_PARAMS));
        }
        EXEC("SELECT * FROM reject_loss");
        CHECK(pSQLFetch(st) == SQL_NO_DATA);
        ST(pSQLFreeStmt(st, SQL_CLOSE));
    }
    return 0;
}

static int legacy_page(UINT cp, WCHAR ch)
{
    char raw[16], out[32];
    WCHAR text[] = {L'A', ch, ch, 0, L'Z'}, decoded[8], state[6];
    SQLLEN n, size;
    SQLPOINTER token;
    int width = WideCharToMultiByte(cp, 0, text + 1, 1, raw, sizeof(raw), NULL, NULL);
    int bytes = WideCharToMultiByte(cp, 0, text, 5, raw, sizeof(raw), NULL, NULL);
    CHECK(bytes == 3 + width * 2 && width > 0);
    CHECK(MultiByteToWideChar(AreFileApisANSI() ? CP_THREAD_ACP : CP_OEMCP,
                              0, raw, bytes, decoded, 8) == 5);
    CHECK(!memcmp(text, decoded, sizeof(text)));
    for (int stream = 0; stream <= 1; ++stream) {
        PREPARE("SELECT ?");
        size = stream ? SQL_LEN_DATA_AT_EXEC(bytes) : bytes;
        ST(pSQLBindParameter(st, 1, SQL_PARAM_INPUT, SQL_C_CHAR, SQL_VARCHAR, 32, 0,
                             raw, sizeof(raw), &size));
        if (stream) {
            EXPECT(SQL_HANDLE_STMT, st, pSQLExecute(st), SQL_NEED_DATA);
            EXPECT(SQL_HANDLE_STMT, st, pSQLParamData(st, &token), SQL_NEED_DATA);
            CHECK(token == raw);
            for (int i = 0; i < bytes; ++i) ST(pSQLPutData(st, raw + i, 1));
            ST(pSQLParamData(st, &token));
        } else {
            ST(pSQLExecute(st));
        }
        ST(pSQLFetch(st));
        ST(pSQLGetData(st, 1, SQL_C_WCHAR, decoded, sizeof(decoded), &n));
        CHECK(n == sizeof(text) && !memcmp(decoded, text, sizeof(text)));
        ST(pSQLFreeStmt(st, SQL_CLOSE));
        ST(pSQLFreeStmt(st, SQL_RESET_PARAMS));
    }
    for (int bind = 0; bind <= 1; ++bind) {
        for (int cut = 1; cut < bytes; ++cut) {
            int prefix = cut <= 1 + width * 2 ? 1 + (cut - 1) / width * width : cut;
            memset(out, 0x55, sizeof(out));
            PREPARE("SELECT ?");
            size = sizeof(text);
            ST(pSQLBindParameter(st, 1, SQL_PARAM_INPUT, SQL_C_WCHAR, SQL_WVARCHAR,
                                 32, 0, text, sizeof(text), &size));
            ST(pSQLExecute(st));
            if (bind) {
                ST(pSQLBindCol(st, 1, SQL_C_CHAR, out, cut + 1, &n));
                EXPECT(SQL_HANDLE_STMT, st, pSQLFetch(st), SQL_SUCCESS_WITH_INFO);
            } else {
                ST(pSQLFetch(st));
                EXPECT(SQL_HANDLE_STMT, st, pSQLGetData(st, 1, SQL_C_CHAR, out, cut + 1, &n),
                       SQL_SUCCESS_WITH_INFO);
            }
            CHECK(SQL_SUCCEEDED(pSQLGetDiagRecW(SQL_HANDLE_STMT, st, 1, state, NULL, NULL, 0, NULL)));
            CHECK(!wcscmp(state, L"01004"));
            CHECK(n == bytes && !memcmp(out, raw, prefix) && !out[prefix] && out[cut + 1] == 0x55);
            if (!bind) {
                ST(pSQLGetData(st, 1, SQL_C_CHAR, out, sizeof(out), &n));
                CHECK(n == bytes - prefix && !memcmp(out, raw + prefix, n) && !out[n]);
                CHECK(pSQLGetData(st, 1, SQL_C_CHAR, out, sizeof(out), &n) == SQL_NO_DATA);
            }
            ST(pSQLFreeStmt(st, SQL_UNBIND));
            ST(pSQLFreeStmt(st, SQL_CLOSE));
            ST(pSQLFreeStmt(st, SQL_RESET_PARAMS));
        }
    }
    if (cp != CP_UTF8) CHECK(!legacy_loss(cp, width));
    printf("PASS CHAR CP%u width=%d bound, streamed and partial\n", cp, width);
    return 0;
}

static int legacy_profiles(void)
{
    static const struct { LCID locale; UINT page; WCHAR ch; } pages[] = {
        {0x409, 1252, 0x0153}, {0x419, 1251, 0x0401}, {0x415, 1250, 0x0141},
        {0x408, 1253, 0x03a3}, {0x41f, 1254, 0x0131}, {0x40d, 1255, 0x05e9},
        {0x401, 1256, 0x0634}, {0x426, 1257, 0x0100}, {0x42a, 1258, 0x01b0},
        {0x41e, 874, 0x0e01}, {0x411, 932, 0x96fb}, {0x804, 936, 0x7535},
        {0x412, 949, 0xd55c}, {0x404, 950, 0x96fb}
    };
    LCID saved = GetThreadLocale();
    int failed = 0, tested = 0;
    CPINFOEXW info;
    CHECK(AreFileApisANSI());
    CHECK(GetCPInfoExW(CP_THREAD_ACP, 0, &info));
    if (info.CodePage == CP_UTF8) {
        CHECK(!legacy_page(CP_UTF8, 0x96fb));
        ++tested;
    }
    EXEC("CREATE TABLE reject_loss(v TEXT)");
    ST(pSQLFreeStmt(st, SQL_CLOSE));
    printf("ACP=%u OEM=%u LCID=%lx\n", GetACP(), GetOEMCP(), (long)saved);
    for (unsigned i = 0; i < sizeof(pages) / sizeof(pages[0]); ++i) {
        char actual[8], expected[8];
        UINT cp = pages[i].page;
        int n = WideCharToMultiByte(cp, 0, &pages[i].ch, 1, expected, 8, NULL, NULL);
        if (!n || !SetThreadLocale(pages[i].locale) ||
            WideCharToMultiByte(CP_THREAD_ACP, 0, &pages[i].ch, 1, actual, 8, NULL, NULL) != n ||
            memcmp(actual, expected, n)) {
            printf("UNAVAILABLE thread CP%u\n", cp);
            continue;
        }
        printf("Testing CP%u\n", cp);
        ++tested;
        if (legacy_page(cp, pages[i].ch)) { failed = 1; break; }
    }
    CHECK(SetThreadLocale(saved));
    CHECK(tested && !failed);
    /* Only this disposable client process switches to the OEM file API. */
    SetFileApisToOEM();
    {
        UINT cp = GetOEMCP();
        WCHAR ch = cp == CP_UTF8 || cp == 932 || cp == 950 ? 0x96fb :
                   cp == 936 ? 0x7535 : cp == 949 ? 0xd55c : cp == 866 ? 0x042f :
                   cp == 437 || cp == 850 || cp == 852 ? 0xfc : L'Z';
        failed = legacy_page(cp, ch);
    }
    SetFileApisToANSI();
    CHECK(!failed);
    return 0;
}

static int exercise(HMODULE module, const WCHAR *path, const char *driver, int step, const char *dsn)
{
    SQLHENV env;
    SQLHDBC db;
    SQLCHAR settings[512];
    SQLWCHAR wide[512], result_w[2048];
    SQLCHAR result_a[2048];
    SQLSMALLINT length = 0;
    WCHAR actual[MAX_PATH];
    DWORD size;
    HMODULE loaded;
    int count, failed;
#define RESOLVE(fn) LOAD(fn);
    COMMON(RESOLVE)
    if (ansi) {
        ANSI(RESOLVE)
    } else {
        WIDE(RESOLVE)
    }
#undef RESOLVE
    count = snprintf((char *)settings, sizeof(settings),
                     "%sDatabase=abi.db;NoCreat=1;BigInt=1;StepAPI=%d;"
                     "IncrementalBlob=1;StrictDataLength=1;QueryMetrics=1;", driver, step);
    if (international)
        count = snprintf((char *)settings, sizeof(settings),
                         "%sDatabase=:memory:;OEMCP=1;StepAPI=%d;%s", driver, step,
                         strict ? "StrictOEMCP=1;" : "");
    CHECK(count > 0 && count < (int)sizeof(settings));
    CHECK(MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, (char *)settings, -1, wide, 512));
    CHECK(pSQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env) == SQL_SUCCESS);
    CHECK(pSQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0) == SQL_SUCCESS);
    CHECK(pSQLAllocHandle(SQL_HANDLE_DBC, env, &db) == SQL_SUCCESS);
    if (dsn) {
        LOAD(SQLConnectW);
        CHECK(MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, dsn, -1, wide, 512));
        DB(pSQLConnectW(db, wide, SQL_NTS, NULL, 0, NULL, 0));
    } else {
        DB(ansi ? pSQLDriverConnect(db, NULL, settings, SQL_NTS, result_a, 2048, &length, SQL_DRIVER_NOPROMPT) :
                  pSQLDriverConnectW(db, NULL, wide, SQL_NTS, result_w, 2048, &length, SQL_DRIVER_NOPROMPT));
        CHECK(length > 0 && length < 2048);
    }
    loaded = GetModuleHandleW(DLL);
    CHECK(loaded != NULL);
    size = GetModuleFileNameW(loaded, actual, MAX_PATH);
    CHECK(size && size < MAX_PATH && !_wcsicmp(path, actual));
    printf("PASS exact DLL path, SQLLEN=%u\n", (unsigned)sizeof(SQLLEN));
    DB(pSQLAllocHandle(SQL_HANDLE_STMT, db, &st));
    if (international) {
        CHECK(!strict || wcsstr(result_w, L"StrictOEMCP=1;"));
        failed = legacy_profiles();
    } else if (dsn) {
        SQLBIGINT marker = 0;
        SQLWCHAR readonly[8] = {0};
        LOAD(SQLGetInfoW);
        DB(pSQLGetInfoW(db, SQL_DATA_SOURCE_READ_ONLY, readonly, sizeof(readonly), NULL));
        CHECK(!wcscmp(readonly, L"Y"));
        SQLLEN bytes = 0;
        EXEC("SELECT n FROM marker");
        ST(pSQLFetch(st));
        ST(pSQLGetData(st, 1, SQL_C_SBIGINT, &marker, sizeof(marker), &bytes));
        CHECK(marker == INT64_C(9007199254740993) && bytes == 8 && pSQLFetch(st) == SQL_NO_DATA);
        failed = 0;
    } else {
        CHECK(!binding(db));
        CHECK(!blobs());
        /* A failed metadata call must not hide the other result. */
        failed = tables();
        DB(pSQLFreeHandle(SQL_HANDLE_STMT, st));
        DB(pSQLAllocHandle(SQL_HANDLE_STMT, db, &st));
        failed |= columns();
    }
    DB(pSQLFreeHandle(SQL_HANDLE_STMT, st));
    DB(pSQLDisconnect(db));
    CHECK(pSQLFreeHandle(SQL_HANDLE_DBC, db) == SQL_SUCCESS);
    CHECK(pSQLFreeHandle(SQL_HANDLE_ENV, env) == SQL_SUCCESS);
    return failed;
}

/* Supply the manager with a process-local test profile. Only create a
 * new volatile key below HKCU. No writes through HKLM, even if remapping
 * fails. A script must never start this mode implicitly. */
static int managed(const WCHAR *path, int step)
{
    const WCHAR driver_key[] = L"Software\\ODBC\\ODBCINST.INI\\CIS_Probe";
    WCHAR key_path[128], system[MAX_PATH], copy[MAX_PATH];
    HKEY root, key = NULL;
    HMODULE manager;
    DWORD action, length;
    int overridden = 0, failed = 1;
    UINT n = GetSystemDirectoryW(system, MAX_PATH);
    CHECK(n && n + 12 < MAX_PATH);
    wcscat(system, L"\\odbc32.dll");
    manager = LoadLibraryW(system);
    CHECK(manager && !GetModuleHandleW(DLL));
    CHECK(swprintf(key_path, 128, L"Software\\CIS_Test_%lu_%lu",
                   GetCurrentProcessId(), GetTickCount()) > 0);
    CHECK(RegCreateKeyExW(HKEY_CURRENT_USER, key_path, 0, NULL, REG_OPTION_VOLATILE,
                          KEY_READ | KEY_WRITE | DELETE, NULL, &root, &action) == ERROR_SUCCESS);
    if (action != REG_CREATED_NEW_KEY) {
        RegCloseKey(root);
        return 1;
    }
    printf("Private profile HKCU\\%ls\n", key_path);
#define PROFILE(call) do { \
    LSTATUS status = (call); \
    if (status != ERROR_SUCCESS) { \
        fprintf(stderr, "Profile error %ld at %d\n", (long)status, __LINE__); \
        goto cleanup; \
    } \
} while (0)
    PROFILE(RegCreateKeyExW(root, driver_key, 0, NULL, REG_OPTION_VOLATILE,
                            KEY_SET_VALUE, NULL, &key, NULL));
    length = (DWORD)(wcslen(path) + 1) * sizeof(WCHAR);
    PROFILE(RegSetValueExW(key, L"Driver", 0, REG_SZ, (const BYTE *)path, length));
    RegCloseKey(key);
    key = NULL;
    PROFILE(RegOverridePredefKey(HKEY_LOCAL_MACHINE, root));
    overridden = 1;
    length = sizeof(copy);
    PROFILE(RegGetValueW(HKEY_LOCAL_MACHINE, driver_key, L"Driver", RRF_RT_REG_SZ,
                         NULL, copy, &length));
#undef PROFILE
    if (wcscmp(path, copy)) goto cleanup;
    failed = exercise(manager, path, "Driver={CIS_Probe};", step, NULL);
cleanup:
    if (overridden && RegOverridePredefKey(HKEY_LOCAL_MACHINE, NULL)) failed = 1;
    if (key) RegCloseKey(key);
    if (RegDeleteTreeW(root, NULL)) failed = 1;
    RegCloseKey(root);
    if (RegDeleteKeyW(HKEY_CURRENT_USER, key_path)) failed = 1;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, key_path, 0, KEY_READ, &root) != ERROR_FILE_NOT_FOUND) {
        fputs("Cannot confirm profile cleanup\n", stderr);
        failed = 1;
    } else {
        puts("PASS temporary profile removed");
    }
    FreeLibrary(manager);
    return failed;
}

int main(int argc, char **argv)
{
    WCHAR path[MAX_PATH], cwd[MAX_PATH];
    DWORD n;
    HMODULE module;
    setbuf(stdout, NULL);
    CHECK(argc == 3);
    int installed = !strcmp(argv[1], "intl-installed") || !strcmp(argv[1], "strict-installed");
    strict = !strcmp(argv[1], "strict-installed") || !strcmp(argv[1], "strict-direct") || !strcmp(argv[1], "strict-manager");
    international = installed || strict || !strcmp(argv[1], "intl-direct") || !strcmp(argv[1], "intl-manager");
    int dsn = !strcmp(argv[1], "dsn-W");
    if (dsn) {
        CHECK(!strncmp(argv[2], "CIS_TEST_", 9) && strlen(argv[2]) == 25 &&
              strspn(argv[2] + 9, "0123456789abcdef") == 16);
    } else {
        CHECK(!strcmp(argv[2], "0") || !strcmp(argv[2], "1"));
    }
    n = GetCurrentDirectoryW(MAX_PATH, cwd);
    CHECK(n && n < MAX_PATH && SetEnvironmentVariableW(L"TMP", cwd));
    n = GetFullPathNameW(DLL, MAX_PATH, path, NULL);
    CHECK(n && n < MAX_PATH && GetModuleHandleW(DLL) == NULL);
    if (dsn || installed || !strcmp(argv[1], "installed-W") || !strcmp(argv[1], "installed-A")) {
        const WCHAR key[] = L"Software\\ODBC\\ODBCINST.INI\\SQLite3 ODBC Driver (CIS fork)";
        WCHAR system[MAX_PATH];
        DWORD length = sizeof(path);
        CHECK(RegGetValueW(HKEY_LOCAL_MACHINE, key, L"Driver", RRF_RT_REG_SZ,
                           NULL, path, &length) == ERROR_SUCCESS);
        n = GetSystemDirectoryW(system, MAX_PATH);
        CHECK(n && n + 12 < MAX_PATH);
        wcscat(system, L"\\odbc32.dll");
        module = LoadLibraryW(system);
        CHECK(module != NULL);
        ansi = !strcmp(argv[1], "installed-A");
        CHECK(!exercise(module, path, "Driver={SQLite3 ODBC Driver (CIS fork)};",
                        dsn ? 0 : argv[2][0] - '0', dsn ? argv[2] : NULL));
        CHECK(FreeLibrary(module));
        if (dsn) {
            puts("PASS temporary DSN via SQLConnectW");
            return 0;
        }
    } else if (!strcmp(argv[1], "direct-W") || !strcmp(argv[1], "intl-direct") || !strcmp(argv[1], "strict-direct")) {
        module = LoadLibraryW(path);
        CHECK(module != NULL);
        CHECK(!exercise(module, path, "", argv[2][0] - '0', NULL));
        CHECK(FreeLibrary(module));
    } else {
        CHECK(international || !strcmp(argv[1], "manager-W") || !strcmp(argv[1], "manager-A"));
        ansi = !strcmp(argv[1], "manager-A");
        CHECK(!managed(path, argv[2][0] - '0'));
    }
    printf("PASS %s StepAPI=%s\n", argv[1], argv[2]);
    return 0;
}
