#ifndef CIS_EXAMPLES_READER_HPP
#define CIS_EXAMPLES_READER_HPP
// C++98. Verification pending on native Windows, MSVC, C++Builder, legacy guests and macOS.
#include "../native.h"

static void require(bool condition, const char *failure)
{
    if (!condition) throw failure;
}

// Each scope owns exactly one handle. The connection is closed before release.
class Handle {
    SQLSMALLINT kind;
    SQLHANDLE value;
    bool connected;
    Handle(const Handle &);
    Handle &operator=(const Handle &);
public:
    Handle(SQLSMALLINT type, const Handle *parent = 0)
        : kind(type), value(SQL_NULL_HANDLE), connected(false)
    {
        SQLHANDLE source = parent ? parent->value : SQL_NULL_HANDLE;
        SQLRETURN rc = SQLAllocHandle(kind, source, &value);
        require(checked(rc, parent ? parent->kind : kind, source, "allocate"), "Allocation failed");
    }

    ~Handle()
    {
        if (connected) SQLDisconnect(value);
        SQLFreeHandle(kind, value);
    }

    SQLHANDLE get() const { return value; }

    void check(SQLRETURN rc, const char *operation) const
    {
        require(checked(rc, kind, value, operation) != 0, "ODBC call failed");
    }

    void connect()
    {
        SQLCHAR completed[2048];
        SQLCHAR text[] = EXAMPLE_DSN "ReadOnly=1;NoCreat=1;";
        check(SQLDriverConnect(value, NULL, text, SQL_NTS, completed,
                               sizeof(completed), NULL, SQL_DRIVER_NOPROMPT),
              "connect");
        connected = true;
    }
};

typedef SQLWCHAR Label[64];

// Read one non-NULL label into the caller's buffer and return UTF-16 code units.
// The sample is bounded. A general client should loop on truncation.
static size_t readLabel(Label &label)
{
    Handle env(SQL_HANDLE_ENV);
    env.check(SQLSetEnvAttr(env.get(), SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0),
              "set ODBC 3");
    Handle db(SQL_HANDLE_DBC, &env);
    db.connect();
    Handle stmt(SQL_HANDLE_STMT, &db);
    SQLCHAR sql[] = "SELECT label FROM sample WHERE id = 1";
    ExampleLength bytes = 0;
    stmt.check(SQLExecDirect(stmt.get(), sql, SQL_NTS), "select");
    stmt.check(SQLFetch(stmt.get()), "fetch id 1");
    stmt.check(SQLGetData(stmt.get(), 1, SQL_C_WCHAR, label, sizeof(label), &bytes),
               "read wide text");
    require(sizeof(SQLWCHAR) == 2 && bytes >= 0 && bytes % 2 == 0 &&
            (size_t)bytes < sizeof(label), "Missing or truncated UTF-16 label");
    require(SQLFetch(stmt.get()) == SQL_NO_DATA, "Expected end of result set");
    return (size_t)bytes / 2;
}
#endif
