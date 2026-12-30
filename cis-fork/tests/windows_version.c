/* One native Windows manager path per process. No persistent database or DSN. */
#include <windows.h>
#include <sql.h>
#include <sqlext.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>
#undef SQLDriverConnect
#undef SQLGetInfo
#define SPEC "DRIVER={SQLite3 ODBC Driver (CIS fork)};Database=:memory:;"
#define WIDE_LITERAL_IMPL(s) L##s
#define WIDE_LITERAL(s) WIDE_LITERAL_IMPL(s)
#define CHECK(e) do { if (!(e)) { fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#e); return 1; } } while (0)
#define CALL(e) do { SQLRETURN r_ = (e); if (!SQL_SUCCEEDED(r_)) { \
    SQLWCHAR state_[6] = {0}, msg_[64]; SQLINTEGER native_; SQLSMALLINT size_; \
    if (db) SQLGetDiagRecW(SQL_HANDLE_DBC, db, 1, state_, &native_, msg_, 64, &size_); \
    fprintf(stderr,"FAIL line %d rc=%d SQLSTATE=%.5ls\n",__LINE__,(int)r_,state_); return 1; } } while (0)

int wmain(int argc, wchar_t **argv)
{
    SQLHENV env = SQL_NULL_HENV;
    SQLHDBC db = SQL_NULL_HDBC;
    SQLWCHAR w[80] = {0};
    SQLCHAR a[80] = {0};
    SQLSMALLINT len = -1;
    WCHAR path[MAX_PATH];
    CHECK(argc == 4);
    const WCHAR *mode = argv[2], *want = argv[3];
    const int login_a = !wcscmp(mode,L"A");
    CHECK(login_a || !wcscmp(mode,L"W") || !wcscmp(mode,L"WA"));
    CHECK(wcslen(want) < 70);
    setvbuf(stdout,NULL,_IONBF,0);
    printf("client=%u mode=%ls expected=%ls\n",(unsigned)sizeof(void *)*8,mode,want);
    CALL(SQLAllocHandle(SQL_HANDLE_ENV,SQL_NULL_HANDLE,&env));
    CALL(SQLSetEnvAttr(env,SQL_ATTR_ODBC_VERSION,(SQLPOINTER)SQL_OV_ODBC3,0));
    CALL(SQLAllocHandle(SQL_HANDLE_DBC,env,&db));
    printf("SQLDriverConnect %s\n",login_a ? "ANSI" : "W");
    if (login_a) {
        CALL(SQLDriverConnect(db,NULL,(SQLCHAR *)SPEC,SQL_NTS,NULL,0,NULL,SQL_DRIVER_NOPROMPT));
    } else {
        CALL(SQLDriverConnectW(db,NULL,(SQLWCHAR *)WIDE_LITERAL(SPEC),SQL_NTS,NULL,0,NULL,SQL_DRIVER_NOPROMPT));
    }
    HMODULE lib = GetModuleHandleW(L"sqlite3odbc-cis.dll");
    CHECK(lib && GetModuleFileNameW(lib,path,MAX_PATH) && !_wcsicmp(path,argv[1]));
    if (!login_a) {
        puts("SQLGetInfoW");
        CALL(SQLGetInfoW(db,SQL_DRIVER_VER,w,sizeof(w),&len));
        printf("W bytes=%d version=%.64ls\n",len,w);
        CHECK(len == (SQLSMALLINT)(2*wcslen(want)) && !wcscmp(w,want));
    }
    if (wcscmp(mode,L"W")) {
        puts("SQLGetInfo ANSI");
        CALL(SQLGetInfo(db,SQL_DRIVER_VER,a,sizeof(a),&len));
        printf("A bytes=%d version=%.64s\n",len,(char *)a);
        CHECK(len == (SQLSMALLINT)wcslen(want) && a[len] == 0);
        for (int i=0; i<len; ++i) CHECK(a[i]==want[i]);
    }
    CALL(SQLDisconnect(db));
    CALL(SQLFreeHandle(SQL_HANDLE_DBC,db));
    db = SQL_NULL_HDBC;
    CALL(SQLFreeHandle(SQL_HANDLE_ENV,env));
    puts("PASS version bytes and installed DLL");
    return 0;
}
