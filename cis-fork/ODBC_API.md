# ODBC programming reference

[Documentation](../docs/README.md) · [Connection policies](COMPATIBILITY.md) · [API test records](tests/ODBC-ACCEPTANCE.md)

Check the [minimum feature levels](../docs/PLATFORMS.md#feature-requirements) before selecting a test.
The packaged driver reports `03.80` through `SQL_DRIVER_ODBC_VER`.
Applications can also use ODBC 2.x and 3.0 modes. Query `SQLGetFunctions`
and `SQLGetInfo` through the actual driver manager. Check behavior on the
chosen connection before relying on optional features.

## Identify a loaded driver

Requires a packaged build with [driver identification](../docs/PLATFORMS.md#feature-requirements).
Run this direct query on the **same ODBC connection** the application
uses. No table or write access is required.

~~~sql
SELECT cis_driver_version() AS package_version,
       cis_driver_revision() AS source_commit,
       sqlite_version() AS engine_version;
~~~

The first value includes any alpha, RC or test suffix. The second is the
source commit recorded at build time. A source archive without Git metadata
returns SQL NULL for a missing revision. Unpackaged builds can also lack
the package version. These values are descriptive. Verify the package
against its checksums and build record before trusting it. A locally
modified tree can have the same commit as a clean build.

The driver registers these functions for direct use only. A stored view
or trigger cannot call them. A standalone SQLite shell, an earlier driver
or another provider may report **no such function**. Inspect
`SQL_DRIVER_NAME`, the client architecture, DSN, manager and installed
package before assuming which DLL or shared library was loaded.

| Interface | Meaning |
| --- | --- |
| `SQL_DRIVER_VER` | Numeric package major, minor and patch in [ODBC format](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function) with two, two and four digits. Pre-release and stable builds can share this number. |
| `SQL_DRIVER_ODBC_VER` | Supported ODBC interface level. |
| `SQL_DBMS_VER` | SQLite engine version formatted for ODBC. |
| `SQL_DM_VER` | Driver manager version, when available through the manager. |

**Upgrade compatibility.** Older packages returned `0.99991`.
Clients that check that exact string or compare the old minor number
may reject the new format. Set **Advanced → Report version 0.99991**
on a dedicated Windows DSN, add `LegacyDriverVer=1` to a Unix DSN or
use the following string for one connection.

~~~text
DSN=CISDemo;LegacyDriverVer=1;
~~~

`LegacyDriverVer=0` explicitly requests the current numeric format.
A string value takes precedence over the DSN. SQLConnect reads the
saved setting. Reconnect after changes. This switch affects only
`SQL_DRIVER_VER`. SQL build functions always report the loaded build.
Use a fresh string to follow later changes to a DSN.

## Transactions and results

- With autocommit enabled, successful commands can commit independently.
  For a unit of work leave `NoTXN=0`, disable autocommit and call
  `SQLEndTran` with `SQL_COMMIT` or `SQL_ROLLBACK` on the connection.
  Finish the transaction before disconnecting or returning a handle to a pool.
  `NoTXN=1` rejects manual ODBC commit mode.
- Bind positional `?` markers in statement order. Specify the C type,
  SQL type, column size, scale and byte counts explicitly. For streamed
  input use `SQLParamData` and `SQLPutData`. Check [declared lengths](COMPATIBILITY.md#deferred-input-length-policy)
  separately from parameter width.
- `MultiStatements` defaults off. With explicit batches, `SQLMoreResults`
  can execute the next statement, including writes. Check each return and
  result separately. A row count is distinct from an open cursor. Use
  `SQLLEN` for affected counts and allow -1 for an unknown count.
- For arrays inspect processed counts and row or parameter status as well
  as the function return. To update through a cursor, include all key
  columns and check [optimistic concurrency](COMPATIBILITY.md#concurrent-positioned-updates).

## Text and diagnostics

The A/W entry point controls SQL text and names. Each bound value has
its own C type. Prefer `SQL_C_WCHAR` for multilingual data. On the tested
two-byte SQLWCHAR builds, use UTF-16 code units for W statement lengths
and **bytes** for SQLBindCol and SQLGetData buffer sizes. Allow space for
the terminator. Check diagnostics on `SQL_SUCCESS_WITH_INFO`. A truncated
output can end before the next complete character.

Use `SQLGetDiagRec` on the handle that returned the error. Read all
records before another operation replaces them. Preserve SQLSTATE,
native code, row and column attribution where available. See
[SQLite offsets](COMPATIBILITY.md#sqlite-errors) and [known manager behavior](#remaining-work).

## Remaining work

| Area | Practical boundary |
| --- | --- |
| Long names | The global maximum can be unknown. Use the [length and retry procedure](#identifier-lengths) even when an older driver reports 255. |
| Descriptors | Explicitly detach shared ARDs from **every** associated statement before freeing them. [Windows manager observations](COMPATIBILITY.md#windows-shared-ard-lifetime) |
| Diagnostic lengths | The Windows manager has known ANSI length differences. Compare direct and manager routes. [Diagnostic checks](tests/DIAGNOSTIC-ACCEPTANCE.md) |
| Async | Polling and Windows notifications depend on the function and manager. Test cancellation, timeouts and completion on the actual client. [Statement notifications](tests/ODBC-ACCEPTANCE.md#statement-notifications--alpha346) |
| Pooling | Leave pooling disabled unless the manager can reset and safely reuse the session. [Bundled Linux manager](packaging/LINUX.md#character-sets-pooling-and-file-dsns) |
| Portability | Check [platform coverage](../docs/PLATFORMS.md) before assuming the same ABI or manager behavior. |

## Identifier lengths

From 0.14.0-alpha.1, SQLGetInfo returns the following values as
`SQLUSMALLINT`. [Older drivers](AUDIT-0.13.0.md#identifier-length-reproduction)
could return 255 even for a table with a 300-character name.

| Information type | Value | Interpretation |
| --- | --- | --- |
| SQL_MAX_TABLE_NAME_LEN and SQL_MAX_COLUMN_NAME_LEN | 0 | The maximum is unknown, as specified for these fields by [SQLGetInfo](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function). |
| SQL_MAX_IDENTIFIER_LEN | 0 | The specification describes the general maximum separately. This driver uses zero to signal that it cannot supply a finite character bound in this field. |

SQLite limits the [SQL statement size](https://www.sqlite.org/limits.html)
in bytes. This does not give a character limit specific to names.
Zero is neither a buffer capacity nor a promise of unlimited length.
Per-result catalog widths can still start at 255 and expand with the rows.
This change does not enlarge DSN fields, permission rules or cursor names.
`LegacyDriverVer` changes only the reported version string.

### Read a complete column name

Use the following pattern after successful execution on a statement
with a result set. This example accepts a one-based column number and
returns an owned buffer, released by the caller with `free`. It expects
a stable statement while measuring and reading. Treat NULL as a failure.
A client that logs diagnostics should retrieve them on the same handle
before making another call.

~~~c
#ifdef _WIN32
#include <windows.h>
#endif
#include <limits.h>
#include <stdlib.h>
#include <sql.h>
#include <sqlext.h>

SQLWCHAR *read_column_name(SQLHSTMT stmt, SQLUSMALLINT column)
{
    SQLSMALLINT length = -1, actual = -1;
    SQLRETURN rc;
    SQLWCHAR *name;
    rc = SQLDescribeColW(stmt, column, NULL, 0, &length, NULL, NULL, NULL, NULL);
    if (rc != SQL_SUCCESS || length < 0 || length >= SHRT_MAX)
        return NULL;
    name = calloc((size_t)length + 1, sizeof(*name));
    if (!name)
        return NULL;
    rc = SQLDescribeColW(stmt, column, name, (SQLSMALLINT)(length + 1),
                         &actual, NULL, NULL, NULL, NULL);
    if (rc != SQL_SUCCESS || actual != length || name[length] != 0) {
        free(name);
        return NULL;
    }
    return name;
}
~~~

If a fixed-buffer read returns `SQL_SUCCESS_WITH_INFO` and 01004,
discard the partial name and run the above procedure. Do not use
a prefix to identify a column. Two labels may share the first 255
characters and still select different values.

- [SQLDescribeColW](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldescribecol-function)
  measures SQLWCHAR units. Reserve an additional unit for the terminator.
  A supplementary character takes two units in the packaged UTF-16 ABI.
- [SQLColAttributeW](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcolattribute-function)
  uses bytes for string attributes. Add `sizeof(SQLWCHAR)` for the
  terminator and check that the resulting byte capacity fits SQLSMALLINT.
  The narrow functions use bytes in the client's encoding.
- Keep checks on signed lengths. If the result cannot be represented in
  the API's length type, stop and choose a shorter, unique SQL alias.
  A global maximum of zero does not remove per-call limits.

See [identifier tests and manager differences](tests/README.md#identifier-length-checks).

## Feature reference

[Unicode query options](#unicode-query-options) · [BLOB writes](#incremental-blob-writes) ·
[BLOB reads](#incremental-blob-reads) · [Engine settings](#sqlite-engine-settings) ·
[Query metrics](#query-metrics) · [STAT4](#stat4) · [Spatial indexes](#spatial-indexes) ·
[Full-text search](#fts5-index-maintenance-and-portability) · [Virtual tables](#virtual-tables-and-exact-shadow-metadata)

## Case conversion limits

The explicit Unicode 16 lower, upper and casefold functions now count
UTF-8 payload bytes the same way as NFC and NFD. A result exactly at
MaxValueLength fits. An expansion beyond the limit yields SQLITE_TOOBIG.
The trailing zero occupies a separate byte. Embedded zeros are data.
The [0.8.0 reproducer](AUDIT-0.8.0.md#exact-utf-8-length) covers the
previous behavior. No change to mappings, comparisons or index order.

## Unicode query options

Both SQLConnect and SQLDriverConnect read `UnicodeSearchNFC` from a
named profile. The default is 0. It takes effect only with `UnicodeSearch=1`
and retains the read-only restrictions. Neither key can be set or
overridden in an application connection string. The Windows DSN editor
stores both options on Compatibility. No new connection attribute is needed.

The driver and bundled CLI register `cis_like_nfc_u16_0`, `cis_nfkc_u16_0`,
`cis_nfkd_u16_0`, the two-argument lower, upper and casefold functions
and `cis_sortkey_icu`. See [SQL signatures, limits and examples](unicode/README.md#search-and-sorting-options).
Only the last function needs system ICU. Its opaque binary keys have no
cross-version stability guarantee. The existing versioned collation and
single-argument functions retain their original behavior.

## Linux UnicodeSearch

SQLConnect and SQLDriverConnect read UnicodeSearch from the named
unixODBC profile on every connection. The default is 0. Setting 1 forces
SQL_DATA_SOURCE_READ_ONLY=Y and ReadOnly=1 in the completed connection
string. The completed string omits UnicodeSearch. Reconnecting by DSN
reads the policy again. A string option alone cannot change this policy.
Use [ordinary ReadOnly](packaging/LINUX.md#experimental-unicode-search)
when the SQLite built-ins must retain their default semantics.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#linux-preview-probes)

## Incremental BLOB writes

Set both [IncrementalBlob and
StrictDataLength](README.md#incremental-blob-writes)
to 1 to opt in. Both default to 0. Strict length checking affects
other deferred text and binary parameters on the same connection too.

### Write eligibility

- Bind one SQL_C_BINARY input to SQL_BINARY, SQL_VARBINARY or
  SQL_LONGVARBINARY with `SQL_LEN_DATA_AT_EXEC(n)`. Send exactly n
  bytes, including a zero-length SQLPutData for an empty BLOB.
  SQL_NULL_DATA uses the existing NULL binding. A length hint in
  non-strict mode and SQL_DATA_AT_EXEC both keep buffering.
- Use one parameter set and either `INSERT INTO files(id,payload)
  VALUES(?,?)` or `UPDATE files SET payload=? WHERE id=?`. The key
  accepts a signed decimal integer literal or a bound integer, including
  SQL_C_SBIGINT. Use a rowid name or an INTEGER PRIMARY KEY alias.
  Ordinary and double-quoted identifiers and explicit `main.` work.
- The driver checks the schema inside the write savepoint. It requires
  a regular main rowid table, a declared BLOB and an unambiguous key.
  Any index, generated column, table trigger (including TEMP triggers)
  or occurrence of CHECK, REFERENCES or CONFLICT in the table definition
  selects buffering. This deliberately includes some harmless matches.
  Shadow tables, views, unqualified TEMP overrides, additional clauses,
  result columns, parameter arrays, batches, NoTXN, journal mode OFF
  and active streaming cursors also keep the normal path.

### Write lifetime and errors

The first non-NULL SQLPutData binds a zeroblob to the original statement
and executes it once. A matching row gets a writable sqlite3_blob handle.
Each sqlite3_blob_write copies up to 65,536 bytes. A missing UPDATE row
consumes the input and returns SQL_NO_DATA under ODBC 3. The driver
never retries a stepped write through the buffered path. Prepare for
busy or constraint errors at SQLPutData as well as SQLParamData.

Complete the transfer promptly. The write lock spans client calls.
Another statement on this connection or an attempt to end the transaction
can receive HY010. Final SQLParamData closes the handle and releases
the savepoint. In autocommit that release commits the change. Inside an
existing transaction the application retains control of commit and rollback.
Other connections under normal isolation see the previous committed
value until commit. SQLite's own change counters can include rolled-back
work. ODBC reports the affected count of a completed statement.

Short input (22026), excess bytes (22001), concatenated NULL (HY020),
cancellation, statement drop or a failed release roll back the write.
After SQLCancel between chunks, close, drop or reuse the statement
promptly so the locked driver call can roll back. A cancel during a
write is checked between SQLite calls. The driver avoids interrupting
the placeholder DML inside the caller's transaction. SQLite itself can
still abort an entire transaction on a fatal error. If rollback to the
private savepoint fails the driver attempts a full rollback.

Tracefile on synthetic data shows open, first nonempty write and close.
QueryMetrics measures the DML through release or abort, including
time the client spends supplying subsequent chunks.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#blob-write-checks)

## Incremental BLOB reads

The [connection setting](README.md#incremental-blob-reads)
`IncrementalBlob` defaults to 0. The GUI, ConfigDSN, SQLConnect and
SQLDriverConnect share the setting. A connection string can override the
DSN, including explicit 0. Replaying a completed string inherits omitted
values again. The driver uses the existing ODBC API and read-only SQLite
BLOB handles.

### Eligibility and lifetime

- Use a single forward-only row without bookmarks or forced snapshot
  sensitivity. A client can set SQL_ATTR_CURSOR_TYPE explicitly with
  StepAPI off. The normal StepAPI path defers the lookup to first fetch.
  Capped StepAPI streams keep the existing early lock release behavior.
- Select one ordinary column declared BLOB in main. The grammar accepts
  plain or double-quoted identifiers, optional `main.` qualification
  and one equality on rowid, _rowid_, oid or an INTEGER PRIMARY KEY
  alias. Use a decimal integer literal or one integer parameter set.
- The driver checks SQLite column origin, table classification, hidden
  columns and key metadata, including DESC primary keys and masked
  rowid names. It pins the schema and checks the storage class in the
  same snapshot as sqlite3_blob_open. A missing row, NULL, text storage,
  computed column, TEMP override, join, batch or ambiguous origin keeps
  the ordinary query path. The UnicodeSearch preview also uses that path.
- Ownership stays with the statement. Binary SQLGetData releases the
  reader on completion. Bound fetches retain it for SQLGetData.
  Advancing, closing or dropping the cursor releases partial reads.
  A rollback journal reader can delay other writers. A WAL reader can
  keep an older snapshot while a peer commits. An update on the same
  connection can expire a handle. Read failures are sticky for that row.
  Close and execute again to obtain a fresh value.
- SQL_C_BINARY copies up to 64 KiB per SQLite call and observes
  SQL_ATTR_MAX_LENGTH. The indicator gives bytes remaining at the start
  of each call. Truncation reports 01004. NULL and a zero-byte BLOB
  remain distinct. Other conversions can materialize the X'...' string.
  QueryMetrics records the lookup separately from subsequent client
  reads. Tracefile can show open, initial read and close on test data.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#blob-read-checks)

## Unicode normalization

The driver and bundled CLI register `cis_nfc_u16_0(text)` and
`cis_nfd_u16_0(text)` for explicit [Unicode 16 normalization](unicode/README.md#canonical-normalization).
Both take one SQL value, preserve NULL and embedded NUL, and use SQLite's
UTF-8 text conversion for other values. Malformed UTF-8 raises an error.
Use them in direct queries. SQLite 3.55.0 rejects execution through a
persistent view under SQLITE_DIRECTONLY. A TEMP view can still call them.
No DSN switch is required. Existing comparison and search behavior stays
in effect, including in the read-only UnicodeSearch preview.

MaxValueLength bounds the result in UTF-8 bytes, excluding the terminating
zero. At 128 bytes, NFD returned 127 and 128 bytes, rejected 129 with
SQLITE_TOOBIG and allowed a subsequent query. Through 0.8.0 the case functions
used SQLite's string builder. A 128-byte `cis_lower_u16_0` result at the
same limit can fail because that builder counts the terminator.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#normalization-probes)

## SQLite Engine settings

The [option reference](README.md#sqlite-engine-settings)
lists names, ranges and units. Settings are per connection. They are
independent of the packaged CLI. The supported x64 builds have a 64 GiB
mapping ceiling. The corresponding ceiling for the 32-bit Linux probes
is 2147418112 bytes. The driver uses 64-bit integers for mapping and
journal sizes on both architectures.

- SQLConnect uses the saved DSN. SQLDriverConnect uses the DSN for
  omitted fields. An explicitly empty value requests the SQLite default.
  A noninteractive completed string retains only explicitly supplied
  engine fields. Replaying it reads inherited values from the DSN again.
  A prompted connection uses the eight choices in the dialog.
- Invalid ranges and syntax fail before opening the database or trace
  with HY024 in ODBC 3. Duplicate engine keys and oversized attribute
  buffers fail with HY090. ConfigDSN validates supplied engine fields
  before updating the profile. Check the effective settings after a
  successful connection. Unsupported or clamped values fail setup.
- The driver applies and reads back `main.cache_size`, `main.mmap_size`,
  `temp_store`, `wal_autocheckpoint` and `main.journal_size_limit`
  during connection setup. It never issues a checkpoint or changes
  journal mode on behalf of these settings. User SQL can change these
  pragmas later on ordinary connections. The read-only UnicodeSearch
  preview keeps its authorizer restrictions.
- After startup SQL the driver sets SQLite limits for SQL length, value
  length and variable number, then checks the effective values. The
  corresponding SQLGetInfo fields for statement length and row size
  reflect the new limits. Limits apply to subsequent driver SQL as
  well as client SQL. An encoded row can exceed MaxValueLength even
  when each column fits. A streaming execution can report the failure
  on fetch. These settings do not bound total process memory.
- SQL_ATTR_RESET_CONNECTION uses the original resolved settings on
  the replacement SQLite connection. Disconnect and a new connect
  resolve all eight fields afresh.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#sqlite-setting-checks)

## Query metrics

Collection is off by default. Enable `QueryMetrics=1` in the DSN or
connection string, or use the Metrics tab. Set `QueryMetricsDir` to an
existing writable absolute folder (drive path on Windows). Leave it
empty for the Windows temporary folder or TMPDIR on Unix with /tmp as
the default. Explicit options override the DSN and survive replay.
Inherited options follow the DSN on reconnect.

Each connection opens a new `cis-metrics-<24 hex digits>.csv` exclusively.
A successful pool reset starts a separate file. An unavailable destination
disables collection with a connection warning (01000 on an otherwise
clean connect). There is no retry in another directory. A later write
failure stops collection and leaves SQL results intact. The driver flushes
each record and leaves files for the user to review and remove. Limit
collection to a diagnostic session. TraceFile is independent and can
include SQL. The metrics CSV excludes SQL, parameters, identifiers,
file paths and diagnostic text.

One record covers one execution of a SQLite statement in the buffered
or streaming query path. Preparation failures before the first step and
separate internal operations such as catalog lookups have no record.
A batch or parameter array can produce multiple records.

| Field | Meaning |
| --- | --- |
| status | `done`, `partial` for early close while streaming, `error` or `interrupted` (timeout or cancellation). |
| elapsed_us | Microseconds from the first step through completion or close. Includes waits between streaming fetches and excludes writing the record. |
| rows_returned | Rows produced by SQLite. A buffered result can finish before the application reads it. |
| rows_affected | Direct SQLite changes at completion, excluding trigger effects. Zero for reads or unchanged totals. −1 for incomplete execution or an indeterminate count. A later transaction rollback does not revise the record. |
| fullscan_steps, sorts, autoindex_rows | SQLite full-scan steps, sort operations and rows added to transient indexes. |
| vm_steps, reprepares | VM operations and automatic recompilations for this execution. Metadata refresh still sees the reprepare count. |
| statement_bytes | Approximate SQLite memory for the prepared statement at the end of measurement. |
| cache_hits, cache_misses | Connection cache deltas during this interval, including interleaved work. −1 if unavailable or the counter decreased. |

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#metrics-overhead)

## STAT4

Both bundled engines enable `SQLITE_ENABLE_STAT4`. Existing samples
can affect plans when opening a database. The driver performs no
automatic ANALYZE or migration. Full ANALYZE writes samples of indexed
values to sqlite_stat4. Handle them with the same care as the source
data. Plans can change on rebinding, including on read-only connections.

SQLite reports sqlite_stat1 and sqlite_stat4 as tables. The driver applies
the [exact shadow metadata policy](#virtual-tables-and-exact-shadow-metadata)
to these two reserved names as well. Patterns omit both, even with
`ExactShadowTables=1`. For an exact metadata query, enable the option
and escape the underscore or use SQL_ATTR_METADATA_ID. Privilege rows
expose SELECT only. SQLSpecialColumns supplies no best row identifier.
Driver-generated cursor writes are blocked. Direct SQL is unchanged.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#planner-regression)

## FTS3 and FTS4

The bundled SQLite build enables `SQLITE_ENABLE_FTS4`, which
also enables FTS3. The DLL and CLI must both report FTS3, FTS4 and FTS5
and expose fts3, fts4, fts4aux and fts3tokenize. Keep the default
restrictions on fts3_tokenizer. No enhanced query parser is requested.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#legacy-fts-fixture-and-checks)

## Spatial indexes

The bundled build enables `SQLITE_ENABLE_RTREE`. The driver and CLI expose
`rtree`, `rtree_i32`, `rtreecheck`, `rtreedepth` and `rtreenode`.
[Spatial acceptance](tests/test_rtree.py) runs as stage 32 of
`--combined`. The focused `--rtree` suite first runs engine parity,
statistics and virtual catalogs. With a pinned previous package it
also runs the previous CLI read-only against a copy.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#spatial-tests)

## DBSTAT and percentiles

The [shared build flags](packaging/sqlite-features.rsp) enable
`SQLITE_ENABLE_DBSTAT_VTAB` and `SQLITE_ENABLE_PERCENTILE` in the driver
and CLI. DBPAGE remains disabled. These changes add no DSN settings
or ODBC exports. Use ordinary SQLite SQL. The two-argument functions
take the value first and a constant fraction or percentage second.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#statistics-tests)

## FTS5 index maintenance and portability

Keep the index synchronized when inserting, updating or deleting rows.
Test rollback and reopened search results on a copy. Never edit shadow
tables directly. Keep a compatible FTS5 build available for all writers.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#fts-index-lifecycle-checks)

**Opening a copy with an older client.** The optional comparison uses a
pinned CLI without FTS5 in read-only mode. It must read the independent
Parts table, report `no such module: fts5` for Words and Fragments and
leave the copy unchanged. This does not establish general compatibility.
A view or trigger referring to FTS5 may also require the module. Use
an FTS5-enabled client to maintain these databases. For clients without
the module, export the ordinary application data into a separate plain
database and verify it independently. Never edit shadow tables directly.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#fts-portability-probes)

## FTS5 search

Bind the query expression as text in
`SELECT rowid FROM notes WHERE notes MATCH ? ORDER BY rank`.
The tokenizer controls term matching. See the [SQL example](../docs/SQLITE.md#full-text-search-on-a-writable-copy)
for a disposable table.

[Test procedure and measurements](tests/ODBC-ACCEPTANCE.md#fts-query-regression)

## Virtual tables and exact shadow metadata

SQLite 3.37 and newer classify objects with the schema-specific
`PRAGMA table_list`. Older engines keep their legacy catalog behavior.
The driver uses the SQLite classification, never a name suffix.
The matrix below describes the default [CatalogObjects=Filtered](../docs/SETTINGS.md#metadata).
Selecting CatalogObjects=All also allows pattern discovery of shadow and
planner tables. Access and column policies, cursor write restrictions
and the SELECT-only privilege limit apply with either setting. SQLTables
reports a user FTS5 object as TABLE. SQLColumns includes visible and
generated columns and excludes hidden columns such as rank.

| Table argument | Default or `ExactShadowTables=0` | `ExactShadowTables=1` |
| --- | --- | --- |
| Pattern such as `Search%` or `Search_data` | Omit shadow tables | Omit shadow tables |
| Literal pattern `Search\_data` or identifier `Search_data` with SQL_ATTR_METADATA_ID | Empty for a shadow table | Return matching metadata |
| Non-pattern table argument in a key, statistics or column privilege call | Empty for a shadow table | Inspect the named table |

SQLTables, SQLColumns and SQLTablePrivileges distinguish an escaped
literal from an unescaped wildcard. SQLColumnPrivileges always takes a
literal table name and may still use a column pattern. SQLForeignKeys
requires the shadow endpoint itself to be named. A request for the other
endpoint alone cannot enumerate shadow tables.

Shadow privileges are limited to SELECT. SQLSpecialColumns offers no
best row identifier for a shadow object. Column descriptors report
read-only and the driver rejects cursor mutations in both modes.
The option governs ODBC discovery only. Direct SQL remains available
and modifying internal tables can damage an index.

In the Windows DSN editor and connection prompt, use **Metadata →
Allow shadow metadata by exact name**. Only 1, yes and true enable the
option, ignoring case. Explicit connection values take precedence over
the saved DSN. A completed connection string omits an inherited value
so replay reads the current DSN. An explicit value is returned as 1 or 0.
See the [catalog checks](tests/test_virtual_catalog.py).
