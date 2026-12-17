# ODBC API inventory — alpha.219 audit of alpha.218

Baseline commit 6a5ee75, Windows x64 Unicode DLL, driver ODBC 03.50.
The Windows acceptance run 20261217T183125Z passed 42 recovery scenarios,
659 cancellation checks (29 direct), and 17010 foreign key checks.
This audit adds no binary changes.

## Evidence and boundaries

* The PE export table of the accepted DLL contains 79 SQL symbols. All
  resolve to source definitions below. The .def file alone is incomplete.
* The function universe is the union of SQL_API_SQL* IDs in the local
  MinGW and unixODBC sql.h and sqlext.h headers. It includes 79 names
  and 78 IDs. SQLColAttribute and SQLColAttributes share ID 6. Two option
  functions export both suffixed and unsuffixed symbols. Later SDK-only
  APIs such as SQLCompleteAsync are outside this inventory.
* The flag column comes from the direct local Unicode build. Individual
  calls, the 100-entry array and all 4000 bitmap positions agree.
  74 distinct IDs are advertised. No advertised ID lacks a Windows export.
  Run the [inventory probe](tests/test_odbc_inventory.py) for independent
  Windows confirmation. It uses an in-memory database and checks the DLL hash.
* Implemented means a code path exists. Partial marks a bounded subset.
  Test files counts literal function references in the existing Python
  tests before adding this probe. A reference does not prove execution,
  and zero can miss wrappers. This is a coverage triage, not certification.

## Priorities

1. Verify legacy allocation, release, transaction and environment calls
   directly and through the Windows manager. Include ODBC 2 and 3 handles.
2. Verify the SQLGetInfo gaps below against the target ODBC version.
   Check types, value semantics, short buffers and diagnostics before
   changing any capability. Keep manager-provided values separate.
3. Exercise unsupported attribute and option branches, descriptor sharing,
   cursor downgrade warnings and conversion boundaries. Keep the Windows
   shared ARD issue in the [compatibility record](COMPATIBILITY.md).
4. Run the broader application and installer matrix before beta. Treat
   multiple results and async execution as separate design decisions.

## SQLGetInfoW

The local direct probe returned success for 173 of 179 numeric IDs.
It records return status and length only. It excludes driver handle
translations and SQL_DM_VER. Success does not verify the reported value.
The following six requests were rejected. The baseline probe detects drift.

| ID | Name | Follow-up |
|---:|---|---|
| 116 | SQL_ACTIVE_ENVIRONMENTS | Verify environment limits |
| 10000 | SQL_XOPEN_CLI_YEAR | Determine applicable CLI declaration |
| 10022 | SQL_MAX_ASYNC_CONCURRENT_STATEMENTS | Check against SQL_AM_NONE |
| 10023 | SQL_ASYNC_DBC_FUNCTIONS | Later API, no async claim |
| 10024 | SQL_DRIVER_AWARE_POOLING_SUPPORTED | Later pooling capability |
| 10025 | SQL_ASYNC_NOTIFICATION | Later API, no async claim |

## Functions

| ID | Function | Windows export and source | Flag | Assessment | Test files |
|---:|---|---|---:|---|---:|
| 1 | SQLAllocConnect | [SQLAllocConnect](../sqliteodbc-0.99991/sqlite3odbc.c#L16877) | 1 | Verify behavior | 0 |
| 2 | SQLAllocEnv | [SQLAllocEnv](../sqliteodbc-0.99991/sqlite3odbc.c#L16743) | 1 | Verify behavior | 0 |
| 3 | SQLAllocStmt | [SQLAllocStmt](../sqliteodbc-0.99991/sqlite3odbc.c#L18624) | 1 | Verify behavior | 0 |
| 4 | SQLBindCol | [SQLBindCol](../sqliteodbc-0.99991/sqlite3odbc.c#L20085) | 1 | Partial. Verify conversion matrix including interval types. | 4 |
| 5 | SQLCancel | [SQLCancel](../sqliteodbc-0.99991/sqlite3odbc.c#L18717) | 1 | Partial. Cooperative cancellation and pending transfers. | 3 |
| 6 | SQLColAttribute | [SQLColAttributeW](../sqliteodbc-0.99991/sqlite3odbc.c#L23367) | 1 | Implemented | 5 |
| 6 | SQLColAttributes | [SQLColAttributesW](../sqliteodbc-0.99991/sqlite3odbc.c#L23123) | 1 | Implemented | 3 |
| 7 | SQLConnect | [SQLConnectW](../sqliteodbc-0.99991/sqlite3odbc.c#L18053) | 1 | Implemented | 8 |
| 8 | SQLDescribeCol | [SQLDescribeColW](../sqliteodbc-0.99991/sqlite3odbc.c#L22865) | 1 | Implemented | 4 |
| 9 | SQLDisconnect | [SQLDisconnect](../sqliteodbc-0.99991/sqlite3odbc.c#L18151) | 1 | Implemented | 10 |
| 10 | SQLError | [SQLErrorW](../sqliteodbc-0.99991/sqlite3odbc.c#L23411) | 1 | Implemented | 3 |
| 11 | SQLExecDirect | [SQLExecDirectW](../sqliteodbc-0.99991/sqlite3odbc.c#L24431) | 1 | Implemented | 6 |
| 12 | SQLExecute | [SQLExecute](../sqliteodbc-0.99991/sqlite3odbc.c#L24383) | 1 | Implemented | 7 |
| 13 | SQLFetch | [SQLFetch](../sqliteodbc-0.99991/sqlite3odbc.c#L22515) | 1 | Implemented | 8 |
| 14 | SQLFreeConnect | [SQLFreeConnect](../sqliteodbc-0.99991/sqlite3odbc.c#L16968) | 1 | Verify behavior | 0 |
| 15 | SQLFreeEnv | [SQLFreeEnv](../sqliteodbc-0.99991/sqlite3odbc.c#L16791) | 1 | Verify behavior | 0 |
| 16 | SQLFreeStmt | [SQLFreeStmt](../sqliteodbc-0.99991/sqlite3odbc.c#L18705) | 1 | Implemented | 4 |
| 17 | SQLGetCursorName | [SQLGetCursorNameW](../sqliteodbc-0.99991/sqlite3odbc.c#L18804) | 1 | Implemented | 1 |
| 18 | SQLNumResultCols | [SQLNumResultCols](../sqliteodbc-0.99991/sqlite3odbc.c#L22651) | 1 | Implemented | 3 |
| 19 | SQLPrepare | [SQLPrepareW](../sqliteodbc-0.99991/sqlite3odbc.c#L24363) | 1 | Implemented | 7 |
| 20 | SQLRowCount | [SQLRowCount](../sqliteodbc-0.99991/sqlite3odbc.c#L22611) | 1 | Implemented | 3 |
| 21 | SQLSetCursorName | [SQLSetCursorNameW](../sqliteodbc-0.99991/sqlite3odbc.c#L18913) | 1 | Implemented | 1 |
| 22 | SQLSetParam | [SQLSetParam](../sqliteodbc-0.99991/sqlite3odbc.c#L8735) | 1 | Implemented | 1 |
| 23 | SQLTransact | [SQLTransact](../sqliteodbc-0.99991/sqlite3odbc.c#L12658) | 1 | Verify behavior | 0 |
| 24 | SQLBulkOperations | [SQLBulkOperations](../sqliteodbc-0.99991/sqlite3odbc.c#L15609) | 1 | Partial. Writes require an eligible target and a usable key where applicable. | 1 |
| 40 | SQLColumns | [SQLColumnsW](../sqliteodbc-0.99991/sqlite3odbc.c#L20957) | 1 | Implemented | 6 |
| 41 | SQLDriverConnect | [SQLDriverConnectW](../sqliteodbc-0.99991/sqlite3odbc.c#L26396) | 1 | Implemented | 17 |
| 42 | SQLGetConnectOption | [SQLGetConnectOptionW](../sqliteodbc-0.99991/sqlite3odbc.c#L17545) | 1 | Implemented | 2 |
| 43 | SQLGetData | [SQLGetData](../sqliteodbc-0.99991/sqlite3odbc.c#L21803) | 1 | Partial. Verify conversion matrix including interval types. | 8 |
| 44 | SQLGetFunctions | [SQLGetFunctions](../sqliteodbc-0.99991/sqlite3odbc.c#L16551) | 1 | Implemented | 3 |
| 45 | SQLGetInfo | [SQLGetInfoW](../sqliteodbc-0.99991/sqlite3odbc.c#L16530) | 1 | Partial. See the six probe gaps below. | 7 |
| 46 | SQLGetStmtOption | [SQLGetStmtOption](../sqliteodbc-0.99991/sqlite3odbc.c#L14288), [SQLGetStmtOptionW](../sqliteodbc-0.99991/sqlite3odbc.c#L14308) | 1 | Implemented | 2 |
| 47 | SQLGetTypeInfo | [SQLGetTypeInfoW](../sqliteodbc-0.99991/sqlite3odbc.c#L21324) | 1 | Partial. Verify conversion matrix including interval types. | 2 |
| 48 | SQLParamData | [SQLParamData](../sqliteodbc-0.99991/sqlite3odbc.c#L8590) | 1 | Implemented | 3 |
| 49 | SQLPutData | [SQLPutData](../sqliteodbc-0.99991/sqlite3odbc.c#L7591) | 1 | Implemented | 3 |
| 50 | SQLSetConnectOption | [SQLSetConnectOptionW](../sqliteodbc-0.99991/sqlite3odbc.c#L17639) | 1 | Implemented | 2 |
| 51 | SQLSetStmtOption | [SQLSetStmtOption](../sqliteodbc-0.99991/sqlite3odbc.c#L14369), [SQLSetStmtOptionW](../sqliteodbc-0.99991/sqlite3odbc.c#L14390) | 1 | Implemented | 2 |
| 52 | SQLSpecialColumns | [SQLSpecialColumnsW](../sqliteodbc-0.99991/sqlite3odbc.c#L11551) | 1 | Implemented | 3 |
| 53 | SQLStatistics | [SQLStatisticsW](../sqliteodbc-0.99991/sqlite3odbc.c#L21765) | 1 | Implemented | 3 |
| 54 | SQLTables | [SQLTablesW](../sqliteodbc-0.99991/sqlite3odbc.c#L20373) | 1 | Implemented | 4 |
| 55 | SQLBrowseConnect | [SQLBrowseConnectW](../sqliteodbc-0.99991/sqlite3odbc.c#L7119) | 1 | Implemented | 1 |
| 56 | SQLColumnPrivileges | [SQLColumnPrivilegesW](../sqliteodbc-0.99991/sqlite3odbc.c#L10492) | 1 | SQLite limit. Derived access, no server grants. | 2 |
| 57 | SQLDataSources | [SQLDataSourcesW](../sqliteodbc-0.99991/sqlite3odbc.c#L6854) | 0 | Manager stub. Direct call returns SQL_ERROR. | 0 |
| 58 | SQLDescribeParam | [SQLDescribeParam](../sqliteodbc-0.99991/sqlite3odbc.c#L8688) | 1 | Partial. IPD metadata, verify inference for untyped markers. | 1 |
| 59 | SQLExtendedFetch | [SQLExtendedFetch](../sqliteodbc-0.99991/sqlite3odbc.c#L22561) | 1 | Partial. Dynamic and keyset eligibility depends on query shape. | 1 |
| 60 | SQLForeignKeys | [SQLForeignKeysW](../sqliteodbc-0.99991/sqlite3odbc.c#L12454) | 1 | Implemented | 3 |
| 61 | SQLMoreResults | [SQLMoreResults](../sqliteodbc-0.99991/sqlite3odbc.c#L23426) | 1 | SQLite driver limit. Closes one result, no next result. | 1 |
| 62 | SQLNativeSql | [SQLNativeSqlW](../sqliteodbc-0.99991/sqlite3odbc.c#L12857) | 1 | Partial. SQLite translation subset. | 5 |
| 63 | SQLNumParams | [SQLNumParams](../sqliteodbc-0.99991/sqlite3odbc.c#L8520) | 1 | Implemented | 3 |
| 64 | SQLParamOptions | [SQLParamOptions](../sqliteodbc-0.99991/sqlite3odbc.c#L8752) | 1 | Implemented | 1 |
| 65 | SQLPrimaryKeys | [SQLPrimaryKeysW](../sqliteodbc-0.99991/sqlite3odbc.c#L10993) | 1 | Implemented | 3 |
| 66 | SQLProcedureColumns | [SQLProcedureColumnsW](../sqliteodbc-0.99991/sqlite3odbc.c#L13056) | 1 | SQLite limit. Empty procedure catalog. | 1 |
| 67 | SQLProcedures | [SQLProceduresW](../sqliteodbc-0.99991/sqlite3odbc.c#L12938) | 1 | SQLite limit. Empty procedure catalog. | 2 |
| 68 | SQLSetPos | [SQLSetPos](../sqliteodbc-0.99991/sqlite3odbc.c#L15559) | 1 | Partial. Writes require an eligible target and a usable key where applicable. | 1 |
| 69 | SQLSetScrollOptions | [SQLSetScrollOptions](../sqliteodbc-0.99991/sqlite3odbc.c#L15622) | 1 | Partial. Dynamic and keyset eligibility depends on query shape. | 1 |
| 70 | SQLTablePrivileges | [SQLTablePrivilegesW](../sqliteodbc-0.99991/sqlite3odbc.c#L10388) | 1 | SQLite limit. Derived access, no server grants. | 2 |
| 71 | SQLDrivers | [SQLDriversW](../sqliteodbc-0.99991/sqlite3odbc.c#L6888) | 0 | Manager stub. Direct call returns SQL_ERROR. | 0 |
| 72 | SQLBindParameter | [SQLBindParameter](../sqliteodbc-0.99991/sqlite3odbc.c#L8466) | 1 | Partial. Verify conversion matrix including interval types. | 6 |
| 73 | SQLAllocHandleStd | — | 0 | Not exported. Check manager mapping before adding. | 0 |
| 1001 | SQLAllocHandle | [SQLAllocHandle](../sqliteodbc-0.99991/sqlite3odbc.c#L18967) | 1 | Implemented | 8 |
| 1002 | SQLBindParam | [SQLBindParam](../sqliteodbc-0.99991/sqlite3odbc.c#L8496) | 1 | Implemented | 1 |
| 1003 | SQLCloseCursor | [SQLCloseCursor](../sqliteodbc-0.99991/sqlite3odbc.c#L18941) | 1 | Implemented | 2 |
| 1004 | SQLCopyDesc | [SQLCopyDesc](../sqliteodbc-0.99991/sqlite3odbc.c#L12686) | 1 | Implemented | 2 |
| 1005 | SQLEndTran | [SQLEndTran](../sqliteodbc-0.99991/sqlite3odbc.c#L12644) | 1 | Implemented | 2 |
| 1006 | SQLFreeHandle | [SQLFreeHandle](../sqliteodbc-0.99991/sqlite3odbc.c#L19025) | 1 | Verify shared descriptor release through Windows DM. | 8 |
| 1007 | SQLGetConnectAttr | [SQLGetConnectAttrW](../sqliteodbc-0.99991/sqlite3odbc.c#L17164) | 1 | Partial. Synchronous driver, check attribute coverage. | 4 |
| 1008 | SQLGetDescField | [SQLGetDescFieldW](../sqliteodbc-0.99991/sqlite3odbc.c#L9822) | 1 | Implemented | 5 |
| 1009 | SQLGetDescRec | [SQLGetDescRecW](../sqliteodbc-0.99991/sqlite3odbc.c#L9877) | 1 | Implemented | 2 |
| 1010 | SQLGetDiagField | [SQLGetDiagFieldW](../sqliteodbc-0.99991/sqlite3odbc.c#L13611) | 1 | Implemented | 3 |
| 1011 | SQLGetDiagRec | [SQLGetDiagRecW](../sqliteodbc-0.99991/sqlite3odbc.c#L13423) | 1 | Implemented | 6 |
| 1012 | SQLGetEnvAttr | [SQLGetEnvAttr](../sqliteodbc-0.99991/sqlite3odbc.c#L13090) | 1 | Verify behavior | 0 |
| 1014 | SQLGetStmtAttr | [SQLGetStmtAttrW](../sqliteodbc-0.99991/sqlite3odbc.c#L13833) | 1 | Partial. Synchronous driver, check attribute coverage. | 7 |
| 1016 | SQLSetConnectAttr | [SQLSetConnectAttrW](../sqliteodbc-0.99991/sqlite3odbc.c#L17409) | 1 | Partial. Synchronous driver, check attribute coverage. | 4 |
| 1017 | SQLSetDescField | [SQLSetDescFieldW](../sqliteodbc-0.99991/sqlite3odbc.c#L9848) | 1 | Implemented | 2 |
| 1018 | SQLSetDescRec | [SQLSetDescRec](../sqliteodbc-0.99991/sqlite3odbc.c#L9892) | 1 | Implemented | 2 |
| 1019 | SQLSetEnvAttr | [SQLSetEnvAttr](../sqliteodbc-0.99991/sqlite3odbc.c#L13159) | 1 | Implemented | 7 |
| 1020 | SQLSetStmtAttr | [SQLSetStmtAttrW](../sqliteodbc-0.99991/sqlite3odbc.c#L14188) | 1 | Partial. Synchronous driver, check attribute coverage. | 6 |
| 1021 | SQLFetchScroll | [SQLFetchScroll](../sqliteodbc-0.99991/sqlite3odbc.c#L22537) | 1 | Partial. Dynamic and keyset eligibility depends on query shape. | 2 |
| 1022 | SQLCancelHandle | — | 0 | Outside advertised 3.50. No handle-level async API. | 0 |
