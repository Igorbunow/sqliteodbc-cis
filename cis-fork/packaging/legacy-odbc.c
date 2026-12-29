/* Small x86 field check and private ODBC registration for the offline ZIP.
 * Use Win32 A for file/registry access. The ODBC driver itself exports W. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdio.h>
#include <string.h>

#ifdef CIS_WIN98
#define DRIVER "SQLite3 ODBC Driver (CIS 98)"
#define WAL "1"
#define VALUES 1
#elif defined(CIS_WIN2000)
#define DRIVER "SQLite3 ODBC Driver (CIS 2000)"
#define WAL "0"
#define VALUES 2
#else
#error Select exactly one legacy profile
#endif
#define KEY "Software\\ODBC\\ODBCINST.INI\\"
#define DLL "sqlite3odbc-cis.dll"
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed line %d: %s (Win32 %lu)\n", \
    __LINE__, #x, (unsigned long)GetLastError()); return 1; } } while (0)
#define LOAD(fn) __typeof__(&fn) p##fn; do { \
    FARPROC address = GetProcAddress(module, #fn); \
    CHECK(address); memcpy(&p##fn, &address, sizeof(address)); \
} while (0)
#define OK(x) do { SQLRETURN rc = (x); CHECK(SQL_SUCCEEDED(rc)); } while (0)

static int host(void)
{
#ifdef CIS_WIN98
    OSVERSIONINFOA v = { .dwOSVersionInfoSize = sizeof(v) };
    return GetVersionExA(&v) && v.dwPlatformId == VER_PLATFORM_WIN32_WINDOWS &&
        v.dwMajorVersion == 4 && v.dwMinorVersion == 10;
#else
    OSVERSIONINFOEXA v = { .dwOSVersionInfoSize = sizeof(v) };
    return GetVersionExA((OSVERSIONINFOA *)&v) && v.dwPlatformId == VER_PLATFORM_WIN32_NT &&
        v.dwMajorVersion == 5 && v.dwMinorVersion == 0 && v.wServicePackMajor >= 4;
#endif
}

static int local_path(const char *s)
{
    char drive[] = "C:\\";
    if (!s[0] || s[1] != ':' || s[2] != '\\' || strpbrk(s, ";%{}")) return 0;
    drive[0] = s[0];
    while (*s >= 32 && *s < 127) ++s;
    return !*s && GetDriveTypeA(drive) == DRIVE_FIXED;
}

static int matches(HKEY key, const char *name, const char *expected)
{
    char value[MAX_PATH];
    DWORD type, size = sizeof(value);
    return RegQueryValueExA(key, name, NULL, &type, (BYTE *)value, &size) == ERROR_SUCCESS &&
        type == REG_SZ && size == strlen(expected) + 1 && !memcmp(value, expected, size);
}

static int put(HKEY key, const char *name, const char *value)
{
    return RegSetValueExA(key, name, 0, REG_SZ, (const BYTE *)value, strlen(value)+1) == ERROR_SUCCESS;
}

/* Never remove DSNs or another installation. Win9x deletes subkeys
 * recursively, so require an unmodified leaf before RegDeleteKeyA. */
static int registration(const char *dll, int install)
{
    HKEY list, key;
    DWORD disposition, count, subkeys, size = 0;
    CHECK(RegOpenKeyExA(HKEY_LOCAL_MACHINE, KEY "ODBC Drivers", 0,
                        KEY_QUERY_VALUE | KEY_SET_VALUE, &list) == ERROR_SUCCESS);
    if (install) {
        CHECK(RegQueryValueExA(list, DRIVER, NULL, NULL, NULL, &size) == ERROR_FILE_NOT_FOUND);
        CHECK(RegCreateKeyExA(HKEY_LOCAL_MACHINE, KEY DRIVER, 0, NULL, 0,
                              KEY_SET_VALUE, NULL, &key, &disposition) == ERROR_SUCCESS);
        CHECK(disposition == REG_CREATED_NEW_KEY);
        int ok = put(key, "Driver", dll);
#ifdef CIS_WIN2000
        ok = ok && put(key, "Setup", dll);
#endif
        RegCloseKey(key);
        if (!ok || !put(list, DRIVER, "Installed")) {
            CHECK(RegDeleteKeyA(HKEY_LOCAL_MACHINE, KEY DRIVER) == ERROR_SUCCESS);
            return 1;
        }
    } else {
        CHECK(matches(list, DRIVER, "Installed"));
        CHECK(RegOpenKeyExA(HKEY_LOCAL_MACHINE, KEY DRIVER, 0, KEY_READ, &key) == ERROR_SUCCESS);
        CHECK(RegQueryInfoKeyA(key, NULL, NULL, NULL, &subkeys, NULL, NULL,
                              &count, NULL, NULL, NULL, NULL) == ERROR_SUCCESS);
        CHECK(!subkeys && count == VALUES && matches(key, "Driver", dll));
#ifdef CIS_WIN2000
        CHECK(matches(key, "Setup", dll));
#endif
        RegCloseKey(key);
        CHECK(RegDeleteValueA(list, DRIVER) == ERROR_SUCCESS);
        if (RegDeleteKeyA(HKEY_LOCAL_MACHINE, KEY DRIVER) != ERROR_SUCCESS) {
            CHECK(put(list, DRIVER, "Installed"));
            return 1;
        }
    }
    RegCloseKey(list);
    printf("PASS %s %s\n", install ? "install" : "remove", DRIVER);
    return 0;
}

static int probe(HMODULE module, int manager, const char *file, const char *dll)
{
    SQLHENV env;
    SQLHDBC dbc;
    SQLHSTMT stmt;
    SQLLEN length;
    char conn[MAX_PATH+96], data[128];
    SQLWCHAR wide[MAX_PATH+96];
    LOAD(SQLAllocHandle); LOAD(SQLSetEnvAttr); LOAD(SQLExecDirectW);
    LOAD(SQLGetData); LOAD(SQLFetch); LOAD(SQLFreeHandle); LOAD(SQLDisconnect);
    LOAD(SQLFreeStmt); LOAD(SQLDriverConnectW);
    OK(pSQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    OK(pSQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    OK(pSQLAllocHandle(SQL_HANDLE_DBC, env, &dbc));
#ifdef CIS_WIN98
    if (!manager) {
        const WCHAR *bad[] = { L"Database=relative.db", L"Database=C:\\\x00e9.db",
            L"Database=:memory:;JournalMode=WAL", L"DSN=unknown;Database=:memory:",
            L"Database=:memory:;LoadExt=absent", L"Database=:memory:;AttachAs=aux" };
        for (unsigned i = 0; i < sizeof(bad)/sizeof(*bad); ++i)
            CHECK(pSQLDriverConnectW(dbc, NULL, (SQLWCHAR *)bad[i], SQL_NTS, NULL, 0,
                                     NULL, SQL_DRIVER_NOPROMPT) == SQL_ERROR);
    }
#endif
    sprintf(conn, "Driver={" DRIVER "};Database=%s;", file);
    CHECK(MultiByteToWideChar(CP_ACP, 0, conn, -1, wide, sizeof(wide)/sizeof(*wide)));
    for (int pass = 0; pass < 2; ++pass) {
        if (manager && !pass) {
            LOAD(SQLDriverConnect);
            OK(pSQLDriverConnect(dbc, NULL, (SQLCHAR *)conn, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
        } else {
            OK(pSQLDriverConnectW(dbc, NULL, wide, SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
        }
        if (manager) {
            HMODULE actual = GetModuleHandleA(DLL);
            char path[MAX_PATH];
            CHECK(actual);
            DWORD n = GetModuleFileNameA(actual, path, MAX_PATH);
            CHECK(n && n < MAX_PATH && !lstrcmpiA(path, dll));
        }
        OK(pSQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt));
#define EXEC(query) do { OK(pSQLExecDirectW(stmt, (SQLWCHAR *)L##query, SQL_NTS)); \
                          OK(pSQLFreeStmt(stmt, SQL_CLOSE)); } while (0)
        if (!pass) {
            EXEC("CREATE TABLE sample(value TEXT)");
            EXEC("INSERT INTO sample VALUES ('\x03a9')");
            EXEC("BEGIN");
            EXEC("INSERT INTO sample VALUES ('extra')");
            EXEC("ROLLBACK");
        }
        OK(pSQLExecDirectW(stmt, (SQLWCHAR *)L"SELECT sqlite_version()||':'||"
           L"sqlite_compileoption_used('OMIT_WAL')||':'||count(*)||':'||hex(min(value)) FROM sample", SQL_NTS));
        OK(pSQLFetch(stmt));
        OK(pSQLGetData(stmt, 1, SQL_C_CHAR, data, sizeof(data), &length));
        CHECK(!strcmp(data, "3.53.4:" WAL ":1:CEA9"));
        OK(pSQLFreeHandle(SQL_HANDLE_STMT, stmt));
        OK(pSQLDisconnect(dbc));
    }
    OK(pSQLFreeHandle(SQL_HANDLE_DBC, dbc));
    OK(pSQLFreeHandle(SQL_HANDLE_ENV, env));
    printf("PASS %s %s SQLite %s commit rollback reopen\n", DRIVER, manager ? "manager A/W" : "direct W", data);
    return 0;
}

int main(int argc, char **argv)
{
    char dll[MAX_PATH], system[MAX_PATH], dir[MAX_PATH], file[MAX_PATH];
    int install = argc == 2 && !strcmp(argv[1], "install");
    int manager = argc == 2 && !strcmp(argv[1], "manager");
    int remove_driver = argc == 2 && !strcmp(argv[1], "remove");
    if (!install && !remove_driver && !manager && (argc != 2 || strcmp(argv[1], "direct"))) {
        fprintf(stderr, "Usage: cischeck direct | install | manager | remove\n");
        return 2;
    }
    CHECK(host());
    DWORD n = GetModuleFileNameA(NULL, dll, MAX_PATH);
    CHECK(n && n < MAX_PATH && local_path(dll));
    char *leaf = strrchr(dll, '\\') + 1;
    CHECK(leaf - dll + sizeof(DLL) <= MAX_PATH);
    strcpy(leaf, DLL);
    if (remove_driver) return registration(dll, 0);
    n = GetSystemDirectoryA(system, MAX_PATH);
    CHECK(n && n < MAX_PATH - sizeof("\\odbc32.dll"));
    strcat(system, "\\odbc32.dll");
    if (install) CHECK(GetFileAttributesA(system) != INVALID_FILE_ATTRIBUTES);
    HMODULE module = LoadLibraryA(manager ? system : dll);
    CHECK(module);
    n = GetCurrentDirectoryA(MAX_PATH, dir);
    CHECK(n && n < MAX_PATH - 32 && local_path(dir));
    CHECK(GetTempFileNameA(dir, "cis", 0, file));
    int status = probe(module, manager, file, dll);
    if (status) {
        fprintf(stderr, "Inspect temporary file %s\n", file);
        return status;
    }
    CHECK(FreeLibrary(module));
    CHECK(DeleteFileA(file));
    return install ? registration(dll, 1) : 0;
}
