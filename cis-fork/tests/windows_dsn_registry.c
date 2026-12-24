/* Elevated phase of the alpha.5 System DSN test. Only write the two
 * disposable profiles. Never load a driver or open a database here. */
#include <windows.h>
#include <string.h>
#include <wchar.h>

_Static_assert(sizeof(void *) == 8, "Build the registry helper for x64");
#define INI L"SOFTWARE\\ODBC\\ODBC.INI"
#define LIST L"ODBC Data Sources"
#define DRIVER L"SQLite3 ODBC Driver (CIS fork)"
#define INST L"SOFTWARE\\ODBC\\ODBCINST.INI\\" DRIVER
#define COUNT(a) (sizeof(a) / sizeof((a)[0]))

static const WCHAR *fields[] = {
    L"Driver", L"Database", L"NoCreat", L"ReadOnly", L"ForceDSNDatabase", L"BigInt"
};

typedef struct {
    REGSAM view;
    const WCHAR *arch;
    WCHAR name[33], dll[MAX_PATH], db[MAX_PATH];
    HKEY base, list, dsn;
    DWORD base_new, list_new, dsn_new;
    unsigned written;
    int listed;
} Profile;

static const WCHAR *data(const Profile *p, unsigned i)
{
    return i == 0 ? p->dll : i == 1 ? p->db : L"1";
}

static int matches(HKEY key, const WCHAR *name, const WCHAR *expected)
{
    WCHAR text[MAX_PATH];
    DWORD size = sizeof(text), type;
    return RegQueryValueExW(key, name, NULL, &type, (BYTE *)text, &size) == ERROR_SUCCESS &&
           type == REG_SZ && size == (wcslen(expected) + 1) * sizeof(WCHAR) &&
           !memcmp(text, expected, size);
}

static int put(HKEY key, const WCHAR *name, const WCHAR *text)
{
    return RegSetValueExW(key, name, 0, REG_SZ, (const BYTE *)text,
                          (DWORD)(wcslen(text) + 1) * sizeof(WCHAR)) == ERROR_SUCCESS;
}

static int create(Profile *p, const WCHAR *folder, const WCHAR *stamp, const WCHAR *token)
{
    WCHAR program[MAX_PATH];
    HKEY installed;
    DWORD n = GetEnvironmentVariableW(L"ProgramFiles", program, MAX_PATH);
    if (!n || n >= MAX_PATH ||
        swprintf(p->name, COUNT(p->name), L"CIS_SYS_%ls_%ls", p->arch, token) < 0 ||
        swprintf(p->dll, MAX_PATH, L"%ls\\SQLiteODBC-CIS\\%ls\\sqlite3odbc-cis.dll",
                 program, p->arch) < 0 ||
        swprintf(p->db, MAX_PATH, L"%ls\\logs\\%ls\\%ls.db", folder, stamp, p->arch) < 0)
        return 10;
    if (RegOpenKeyExW(HKEY_LOCAL_MACHINE, INST, 0, KEY_READ | p->view, &installed)) return 11;
    int valid = matches(installed, L"Driver", p->dll) && matches(installed, L"Setup", p->dll);
    RegCloseKey(installed);
    if (!valid) return 12;

    REGSAM access = KEY_READ | KEY_WRITE | p->view;
    if (RegCreateKeyExW(HKEY_LOCAL_MACHINE, INI, 0, NULL, 0, access, NULL,
                        &p->base, &p->base_new)) return 13;
    if (RegCreateKeyExW(p->base, LIST, 0, NULL, 0, access, NULL,
                        &p->list, &p->list_new)) return 14;
    DWORD bytes = 0;
    if (RegQueryValueExW(p->list, p->name, NULL, NULL, NULL, &bytes) != ERROR_FILE_NOT_FOUND)
        return 15;
    if (RegCreateKeyExW(p->base, p->name, 0, NULL, REG_OPTION_VOLATILE, access, NULL,
                        &p->dsn, &p->dsn_new) || p->dsn_new != REG_CREATED_NEW_KEY) return 16;
    for (unsigned i = 0; i < COUNT(fields); ++i) {
        if (!put(p->dsn, fields[i], data(p, i))) return 17;
        ++p->written;
    }
    if (RegQueryValueExW(p->list, p->name, NULL, NULL, NULL, &bytes) != ERROR_FILE_NOT_FOUND ||
        !put(p->list, p->name, DRIVER)) return 18;
    p->listed = 1;
    return 0;
}

/* Only remove a container we created if no values or subkeys remain. */
static int finish(HKEY key, DWORD created, HKEY parent, const WCHAR *name, REGSAM view)
{
    if (!key) return 1;
    DWORD children = 0, values = 0;
    int empty = created == REG_CREATED_NEW_KEY &&
                !RegQueryInfoKeyW(key, NULL, NULL, NULL, &children, NULL, NULL,
                                  &values, NULL, NULL, NULL, NULL) && !children && !values;
    RegCloseKey(key);
    return created != REG_CREATED_NEW_KEY || (empty && !RegDeleteKeyExW(parent, name, view, 0));
}

static int cleanup(Profile *p)
{
    int ok = 1;
    if (p->listed && (!matches(p->list, p->name, DRIVER) || RegDeleteValueW(p->list, p->name)))
        ok = 0;
    for (unsigned i = 0; i < p->written; ++i) {
        if (!matches(p->dsn, fields[i], data(p, i)) || RegDeleteValueW(p->dsn, fields[i])) ok = 0;
    }
    ok &= finish(p->dsn, p->dsn_new, p->base, p->name, p->view);
    ok &= finish(p->list, p->list_new, p->base, LIST, p->view);
    ok &= finish(p->base, p->base_new, HKEY_LOCAL_MACHINE, INI, p->view);
    return ok;
}

int wmain(int argc, WCHAR **argv)
{
    WCHAR folder[MAX_PATH], event[80];
    int cycle = argc == 4 && !wcscmp(argv[3], L"cycle-x86");
    if ((argc != 3 && !cycle) || wcslen(argv[1]) != 16 || wcsspn(argv[1], L"0123456789abcdef") != 16 ||
        wcslen(argv[2]) != 23 || argv[2][8] != L'T' || argv[2][15] != L'.' || argv[2][22] != L'Z')
        return 2;
    for (int i = 0; i < 22; ++i) {
        if (i != 8 && i != 15 && (argv[2][i] < L'0' || argv[2][i] > L'9')) return 2;
    }
    DWORD length = GetModuleFileNameW(NULL, folder, MAX_PATH);
    if (!length || length >= MAX_PATH || !wcsrchr(folder, L'\\')) return 3;
    *wcsrchr(folder, L'\\') = 0;
    if (swprintf(event, COUNT(event), L"Local\\CIS_DSN_done_%ls", argv[1]) < 0) return 3;
    /* During interactive maintenance the parent owns a mutex. If its
     * thread exits, abandonment triggers cleanup without waiting for a wizard. */
    HANDLE done = cycle ? OpenMutexW(SYNCHRONIZE | MUTEX_MODIFY_STATE, FALSE, event)
                        : OpenEventW(SYNCHRONIZE, FALSE, event);
    if (!done) return 4;
    Profile x64 = {.view = KEY_WOW64_64KEY, .arch = L"x64"};
    Profile x86 = {.view = KEY_WOW64_32KEY, .arch = L"x86"};
    int rc = create(&x64, folder, argv[2], argv[1]);
    if (!rc) {
        rc = create(&x86, folder, argv[2], argv[1]);
        if (rc) rc += 20;
    }
    if (!rc) {
        DWORD result = WaitForSingleObject(done, cycle ? 15 * 60000 : 120000);
        if (result != WAIT_OBJECT_0) rc = 50;
        if (cycle && (result == WAIT_OBJECT_0 || result == WAIT_ABANDONED))
            ReleaseMutex(done);
    }
    if (!cleanup(&x86)) rc = 51;
    if (!cleanup(&x64)) rc = 52;
    CloseHandle(done);
    return rc;
}
