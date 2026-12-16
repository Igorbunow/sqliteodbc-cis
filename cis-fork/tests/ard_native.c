/* Isolated ODBC client. No SQL, bindings, DSNs or direct driver calls. */
#ifdef _WIN32
#include <windows.h>
#endif
#include <sql.h>
#include <sqlext.h>
#include <stdio.h>
#include <string.h>
#ifdef _WIN64
#include <dbghelp.h>

/* Record only module labels for this single-threaded test process. */
static const char *module_label(DWORD64 pc)
{
    HMODULE owner = NULL;
    if (!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                            GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            (LPCSTR)(ULONG_PTR)pc, &owner)) return "unknown";
    if (owner == GetModuleHandleA(NULL)) return "client";
    if (owner == GetModuleHandleA("ntdll.dll")) return "ntdll";
    if (owner == GetModuleHandleA("odbc32.dll")) return "ODBC32";
    if (owner == GetModuleHandleA("sqlite3odbc-cis.dll")) return "CIS";
    if (owner == GetModuleHandleA("kernelbase.dll")) return "KernelBase";
    if (owner == GetModuleHandleA("kernel32.dll")) return "Kernel32";
    return "other";
}

static void report_modules(const CONTEXT *source)
{
    CONTEXT ctx = *source;
    STACKFRAME64 frame = {0};
    int i;
    frame.AddrPC.Offset = ctx.Rip;
    frame.AddrStack.Offset = ctx.Rsp;
    frame.AddrFrame.Offset = ctx.Rbp;
    frame.AddrPC.Mode = frame.AddrStack.Mode = frame.AddrFrame.Mode = AddrModeFlat;
    printf("origin %s\n", module_label(ctx.Rip));
    for (i = 0; i < 32; ++i) {
        if (!StackWalk64(IMAGE_FILE_MACHINE_AMD64, GetCurrentProcess(), GetCurrentThread(),
                         &frame, &ctx, NULL, SymFunctionTableAccess64, SymGetModuleBase64,
                         NULL) || !frame.AddrPC.Offset) break;
        printf("frame %d %s\n", i, module_label(frame.AddrPC.Offset));
    }
    puts("end modules");
}

static LONG WINAPI report_failure(EXCEPTION_POINTERS *fault)
{
    puts("exception modules");
    report_modules(fault->ContextRecord);
    return EXCEPTION_CONTINUE_SEARCH;
}
#endif


#define CHECK(call) do { \
    SQLRETURN rc; \
    puts(#call); \
    rc = (call); \
    if (!SQL_SUCCEEDED(rc)) { printf("FAIL rc=%d\n", (int)rc); return 1; } \
} while (0)

int main(int argc, char **argv)
{
    SQLHENV env;
    SQLHDBC dbc;
    SQLHSTMT stmt[2];
    SQLHDESC shared;
    SQLULEN size;
    SQLCHAR version[64] = {0};
    int i, control;
    setbuf(stdout, NULL);
    if (argc != 2) return 2;
    control = !strcmp(argv[1], "explicit");
    if (!control && strcmp(argv[1], "implicit")) return 2;
    CHECK(SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env));
    CHECK(SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0));
    CHECK(SQLAllocHandle(SQL_HANDLE_DBC, env, &dbc));
#ifdef _WIN32
    CHECK(SQLDriverConnectW(dbc, NULL,
        (SQLWCHAR *)L"DRIVER={SQLite3 ODBC Driver (CIS fork)};Database=:memory:;",
        SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
#else
    CHECK(SQLDriverConnect(dbc, NULL, (SQLCHAR *)"DRIVER={" TEST_DRIVER "};Database=:memory:;",
                           SQL_NTS, NULL, 0, NULL, SQL_DRIVER_NOPROMPT));
#define SQLSetStmtAttrW SQLSetStmtAttr
#define SQLGetStmtAttrW SQLGetStmtAttr
#endif
    CHECK(SQLGetInfo(dbc, SQL_DM_VER, version, sizeof(version), NULL));
    printf("DM %s\n", (char *)version);
#ifdef _WIN64
    {
        CONTEXT sample;
        SymSetOptions(SYMOPT_DEFERRED_LOADS | SYMOPT_FAIL_CRITICAL_ERRORS | SYMOPT_NO_PROMPTS);
        if (!SymInitialize(GetCurrentProcess(), ".", TRUE)) return 4;
        puts("control modules");
        RtlCaptureContext(&sample);
        report_modules(&sample);
        SetUnhandledExceptionFilter(report_failure);
    }
#endif
    for (i = 0; i < 2; ++i) {
        CHECK(SQLAllocHandle(SQL_HANDLE_STMT, dbc, &stmt[i]));
    }
    CHECK(SQLAllocHandle(SQL_HANDLE_DESC, dbc, &shared));
    for (i = 0; i < 2; ++i) {
        CHECK(SQLSetStmtAttrW(stmt[i], SQL_ATTR_APP_ROW_DESC, shared, 0));
    }
    CHECK(SQLSetStmtAttrW(stmt[1], SQL_ATTR_ROW_ARRAY_SIZE, (SQLPOINTER)2, 0));
    if (control) {
        for (i = 0; i < 2; ++i) {
            CHECK(SQLSetStmtAttrW(stmt[i], SQL_ATTR_APP_ROW_DESC, SQL_NULL_HDESC, 0));
        }
    }
    CHECK(SQLFreeHandle(SQL_HANDLE_DESC, shared));
    for (i = 0; i < 2; ++i) {
        printf("checking statement %d\n", i);
        size = 0;
        CHECK(SQLGetStmtAttrW(stmt[i], SQL_ATTR_ROW_ARRAY_SIZE, &size, sizeof(size), NULL));
        if (size != 1) return 3;
        puts("size 1");
    }
    for (i = 0; i < 2; ++i) {
        CHECK(SQLFreeHandle(SQL_HANDLE_STMT, stmt[i]));
    }
    CHECK(SQLDisconnect(dbc));
    CHECK(SQLFreeHandle(SQL_HANDLE_DBC, dbc));
    CHECK(SQLFreeHandle(SQL_HANDLE_ENV, env));
#ifdef _WIN64
    SymCleanup(GetCurrentProcess());
#endif
    puts("PASS native ARD");
    return 0;
}
