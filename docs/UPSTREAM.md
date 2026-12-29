# What changed from SQLite ODBC 0.99991?

[Documentation](README.md) · [Release history](../CHANGELOG.md) · [Try the driver](GETTING-STARTED.md)

This comparison uses Christian Werner's
[imported SQLite ODBC 0.99991 source](https://github.com/Igorbunow/sqliteodbc-cis/tree/upstream-0.99991/sqliteodbc-0.99991)
and the SQLite 3 driver in **this checkout**. It describes that baseline
only. The [original project](http://www.ch-werner.de/sqliteodbc/) develops
independently. The directory `sqliteodbc-0.99991/` in this branch contains
the modified driver. Use the import tag for an unchanged reference.

## What carries over

Both drivers use ordinary SQLite databases and ODBC data sources. The
upstream SQLite 3 driver already had ANSI and wide entry points, parameter
binding, transactions, metadata, cursor operations, timeouts and options
including `OEMCP`, `NoWCHAR`, `NoCreat`, `BigInt` and `AttachAs`.
The fork retains the upstream version string for client compatibility.
Its package version and SQLite engine version are separate.

The initial issue involved an application calling `SQLColumnsW` and
binding metadata as `SQL_C_CHAR`. On a Russian Windows station an upstream
connection with `OEMCP=1` already produced the required CP1251 bytes.
A client could then replay `OEMCP=0`. The fork lets a dedicated DSN
enforce conversion with `ForceOEMCP`. This preserves the stored text and
leaves other connections free to use their own settings.

## Comparison by behavior

| Area | Imported SQLite 3 driver | This fork |
| --- | --- | --- |
| Identity | `SQLite3 ODBC Driver` on Windows | `SQLite3 ODBC Driver (CIS fork)`, separate registration and installer |
| ODBC level | `SQL_DRIVER_ODBC_VER` reports `03.00` | Packaged builds with GUID support report `03.80`. Older application modes remain available. Query individual capabilities. |
| Multiple results | `SQLMoreResults` returns `SQL_NO_DATA` for a valid statement | Opt-in `MultiStatements=1` supports direct and prepared batches. Advancing can execute the next command. |
| Descriptors and arrays | `SQLCopyDesc` returns `SQL_ERROR`. Parameter set attributes already exist. | Descriptor operations, array status and offsets, deferred input, diagnostics and cancellation have dedicated tests. |
| Async | Reports `SQL_AM_NONE` and declines statement async enablement | Statement polling, cancellation, timeouts and Windows notifications on supported paths. Check the manager before relying on completion behavior. |
| Diagnostics | ODBC records and SQLite errors | Extended SQLite codes, available SQL byte offsets, row and column diagnostics, and affected counts using the client ABI |
| Data conversion | SQLite affinity, declared-type mapping and legacy switches | Explicit decimal, timestamp and BIGINT policies, length checks and optional strict Windows ANSI conversion |
| Files | A main database and existing attach options | Named multi-file profiles with per-file modes, typed TEMP views and optional table and column grants |
| Search | SQLite behavior plus upstream options such as `ILike` | Versioned Unicode 16 functions and collation, opt-in read-only search, optional ICU sort keys and explicit normalization |
| Engine | Capabilities depend on how SQLite was built or loaded | Matched driver and shell with FTS3/4/5, R-Tree, STAT4, DBSTAT and percentile functions in the bundled profile |
| Distribution | [Historical upstream packages and instructions](../sqliteodbc-0.99991/README) | [Windows, Linux and experimental macOS targets](PLATFORMS.md), private unixODBC launcher, snapshot publisher, DBC converters and reproducible acceptance suites |

See [ODBC behavior](../cis-fork/ODBC_API.md), [connection policies](../cis-fork/COMPATIBILITY.md)
and [SQL features](SQLITE.md) for limits. The manager, driver and SQLite
engine are different layers. Build-time SQLite options and private
unixODBC changes apply to the packages that include them.

## Try both drivers safely

1. Keep the original registration. Install the fork for the same client
   architecture and create a **different** User DSN. On Linux use separate
   private configurations. Use copies of the same small database.
2. Compare ordinary queries, metadata and application bindings first.
   Leave the compatibility overrides, Unicode search, multiple statements
   and access policies off. Compare the driver name, SQLite runtime,
   row counts, SQLSTATE and round-trip values with the same manager.
3. Enable only the option needed by the client. Reconnect and repeat.
   Test rollback on a writable, disposable copy before migrating writes.
4. Keep the original database and DSN available. To switch back, close
   the clients and select the old DSN. A DSN change cannot undo data edits.

A file remains in SQLite format. Persistent objects can still depend on
specific features. Before adding a custom collation to an index, a function
to a view or a virtual table module, check **every** application that will
open or write that schema. An unmodified SQLite program may lack the
required registration. See [interoperability](../cis-fork/unicode/README.md#cli-integration-and-interoperability).

## Inspect the sources

From a clone containing the import tag, compare the driver and then the
rest of the tree. The second command includes packaging, tools and tests.

~~~sh
git diff upstream-0.99991 HEAD -- sqliteodbc-0.99991/sqlite3odbc.c
git diff --stat upstream-0.99991 HEAD
~~~

Useful starting points are [the driver implementation](../sqliteodbc-0.99991/sqlite3odbc.c),
[the exported functions](../sqliteodbc-0.99991/sqlite3odbc.def) and
[the private manager sources](../cis-fork/tools/unixodbc/README.md).
The [original license](../LICENSE) and attribution remain in force.
