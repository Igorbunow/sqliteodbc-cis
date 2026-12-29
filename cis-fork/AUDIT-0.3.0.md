# Audit of 0.3.0 against 0.2.0-alpha.303

**Historical review.** See the [current API reference](ODBC_API.md), [test index](tests/README.md) and [roadmap](ROADMAP.md).

**Reviewed 2026-12-22.** The original audit proposed improvements to the
SQLite engine, ODBC behavior and client support. This review checks them
against the shipped Windows x64 package and the start of development for
0.4.0. The [roadmap](ROADMAP.md) gives the proposed order and acceptance
criteria. Section numbers below refer to the original audit.

| Original stage (§8) | Finding | Next action |
| --- | --- | --- |
| A. Core correctness | Both index items shipped. Legacy modes have regression coverage. Extended errors, error offsets and end-to-end wide counts remain open. | [Core work](../CHANGELOG.md#04-diagnostics-and-row-counts) |
| B. SQLite build | The source pin is shared. The feature flags differ. None of the proposed optional module groups ships enabled. Virtual table handling is partial. | [Build and search](../CHANGELOG.md#05-engine-features-and-search) |
| C. Stabilization | Stable Windows x64 releases 0.2.0 and 0.3.0 passed their release checks. A separate beta is unnecessary to establish this history. | [Repeat for each changed candidate](ROADMAP.md#release-checks) |
| D. Later work | Windows x64 ODBC 3.8 shipped. Linux has native test coverage. The proposed ports, incremental BLOB I/O, performance report and engine controls remain open. | [Conditional work](ROADMAP.md#candidates-for-later-work) |

## Evidence and boundaries

- Original input `AUDIT_0.2.0-alpha.303.md` (627 lines, SHA-256
  `8047987a7086189d7d507622659814ceb145b3c15fe3711d093351720c1f0b36`).
  The historical comparison uses tag `v0.2.0-alpha.303` (`99bb3ab`).
- [Release v0.3.0](tests/WINDOWS-RELEASES.md#github-release-v030)
  is `2346503`, bundled SQLite 3.55.0. All 11 commits from that tag
  through `58c5ccb` on `development/0.4.0` affect tests and documentation.
  The driver, SQLite sources, packaging and version match the release.
  Source locations below refer to `58c5ccb`.
- Rechecked the release package manifest and inspected both PE files
  for SQLite option and function strings. The DLL SHA-256 is
  `43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`.
  The CLI SHA-256 is
  `a6b78c90345c504e426f2c4fb007edd0439ed5218de40ad3a0b6717714a4bc09`.
  Binary inspection corroborates the build recipes. A paired Windows
  runtime capability check remains open.
- Fresh local checks used the Debian x64 test library from `f9a7de7`.
  Its driver, Unicode and bundled engine sources match the reviewed tree.
  The library enables full metadata, math, SOUNDEX and CIS Unicode.
  The direct test compared two independent in-memory connections through
  the SQLite C API and ODBC W. SQL and catalog checks used pyodbc 5.5.0
  through unixODBC, private files and pooling off. Both used StepAPI
  off and on. Windows results below come from existing acceptance records.

## SQL and ODBC baseline (§1)

| Capability | Status and scope |
| --- | --- |
| SELECT, INSERT, UPDATE, DELETE, views, triggers | Exercised locally through ODBC with a trigger log and a view. View writes depend on the schema. |
| Transactions, SAVEPOINT, WAL, foreign keys, composite primary keys | Local rollback to a savepoint, WAL and constraint checks passed with FKSupport enabled. [0.3.0 transaction checks](tests/WINDOWS-RELEASES.md#030-alpha1-transactions) also cover independent readers and NoTXN conflicts. |
| UPSERT, RETURNING, CTEs, recursive CTEs and windows | Local UPSERT returned the updated generated value. The recursive query with a window sum returned 1, 3 and 6. See [parameter inference limits](tests/ODBC-ACCEPTANCE.md#sqldescribeparam-coverage). |
| JSON, JSONB and math | Local jsonb produced a BLOB, json_extract returned 7, json_each returned two rows and sqrt(16) returned 4. No duplicate driver JSON functions needed. |
| Generated columns, STRICT, WITHOUT ROWID, ATTACH | Local stored generated column, strict rejection, composite key and attached schema reads passed. Storage support does not guarantee an editable cursor for every projection. |
| Unicode case folding and extension loading | [Versioned Unicode 16 functions and collation](README.md#experimental-unicode-comparison) work in DLL and CLI. Local Cyrillic folding passed. The regular driver has a [LoadExt path](../sqliteodbc-0.99991/sqlite3odbc.c#L6938). The read-only UnicodeSearch preview rejects LoadExt. No external extension was loaded for this review. |
| Asynchronous calls | [Windows ODBC 3.8](../CHANGELOG.md#odbc-38) supports statement polling, events, SQLCompleteAsync, cancellation and selected noninteractive connection operations. Further coverage depends on operation and platform. |
| Streaming and metadata | Row streaming, chunked transfers and index details are available. See below for the separate SQLite BLOB and virtual table gaps. |

The first local comparison expected an integer from `PRAGMA foreign_keys`
in both modes. The forward-only StepAPI path returned text `'1'`.
The recursive sum, JSON extraction and collation comparison also exposed
numbers as text in that path. The repeat checked both the values and the
mode-specific representations. This matches the [streaming fallback](COMPATIBILITY.md#streaming-expression-types).

## SQLite build (§2 and stage B)

The [build script](packaging/build-win64.sh#L54) passes math support to
the DLL build. The [amalgamation flags](../sqliteodbc-0.99991/Makefile.mingw64-cross#L56)
also set column metadata, thread safety and SOUNDEX. The
[CLI invocation](packaging/build-win64.sh#L59) enables math, column
metadata and thread safety but omits SOUNDEX. Both binaries contain the
expected shared feature strings. Only the DLL contains `SOUNDEX` and
`soundex`. Both use the same [pinned files](packaging/sqlite-source.json)
and CIS Unicode code. Upstream optional make targets do not establish
what the installer contains.

All groups in the table are **disabled in the packaged recipes**.
The [amalgamation](../third_party/sqlite/sqlite3.c#L23680) contains
the relevant compile-time switches. The last column distinguishes
fresh Linux SQL observations from source inspection.

| Feature | Old priority | Evidence and disposition |
| --- | --- | --- |
| FTS5 | P1 | CREATE VIRTUAL TABLE failed with no such module. First search candidate, coupled to catalog work. |
| R-Tree | P2 | No such module. Reuse virtual table checks for spatial queries. |
| DBSTAT | P2 | No such table. Candidate for read-only space reports. |
| DBPAGE | P4 | No such table. Keep raw page access out of the normal build. |
| STAT4 | P2 | Flag absent. Compare plans and representative workloads before proposing a default. |
| Geopoly | P3 | No such module. Consider only with a spatial workload and R-Tree. |
| Percentile | P2 | Both median and percentile were unavailable. Test numeric types and NULL handling if added. |
| CARRAY | P3 | No such table. A useful implementation needs an array binding and lifetime contract. Ordinary ODBC parameter arrays execute sets. |
| Session | P3 | Flag absent. No driver changeset or patchset interface. |
| Preupdate hook | P3 | Flag absent. No driver callback interface. |
| Snapshot API | P4 | Flag absent. No driver API for a chosen WAL snapshot. |
| FTS3 and FTS4 | P2 | Both failed with no such module. Require legacy files or another concrete compatibility need. |

The local driver reported ENABLE_COLUMN_METADATA, ENABLE_MATH_FUNCTIONS,
SOUNDEX and THREADSAFE=1. The module list included json_each after its first use.
A list alone cannot establish all available features. Exercise SQL on
each binary and compare the intended shared subset.

## Driver work (§3)

| Audit item | Finding at 0.3.0 | Evidence |
| --- | --- | --- |
| Extended errors | Partial. execution_state classifies the primary byte. The driver can retain a returned code but does not explicitly capture sqlite3_extended_errcode. | [Classification](../sqliteodbc-0.99991/sqlite3odbc.c#L2262), [cleanup and message retrieval](../sqliteodbc-0.99991/sqlite3odbc.c#L2158), local comparison below |
| Syntax error offset | Open. No sqlite3_error_offset call. Diagnostic row and column locations already describe rowsets and bindings. | [Existing locations](../CHANGELOG.md#alpha72-write-diagnostic-locations), local comparison below |
| 64-bit affected counts | Partial. SQLLEN result fields coexist with int and SQLUINTEGER counters. The driver still calls sqlite3_changes and sqlite3_total_changes. | [Counter review](#counter-review) |
| Partial indexes | Shipped in alpha.351. SQLStatistics returns the predicate without WHERE in field 13 for every key part. An ordinary index returns NULL. Partial uniqueness cannot identify an arbitrary row. | [Index record](tests/ODBC-ACCEPTANCE.md#index-metadata-and-generated-updates--alpha351), [best_row_columns](../sqliteodbc-0.99991/sqlite3odbc.c#L15464) |
| Expression indexes | Shipped in alpha.351. Field 9 contains expression text and field 10 the direction. Unavailable expression or known predicate text yields an empty string. | [index_details call](../sqliteodbc-0.99991/sqlite3odbc.c#L26969), [Windows and native cases](tests/test_legacy_handles.py#L9441) |
| Virtual and shadow tables | Partial. SQLTables uses sqlite_master and upper(type). SQLColumns uses table_xinfo where available and skips hidden=1. Some key and schema lookups use table_list. No unified shadow listing or update policy. | [Tables](../sqliteodbc-0.99991/sqlite3odbc.c#L25503), [columns](../sqliteodbc-0.99991/sqlite3odbc.c#L25774), [schema lookup](../sqliteodbc-0.99991/sqlite3odbc.c#L16527) |
| Named SQLite parameters | Reviewed. The public binding contract is positional. Single-statement and batch handling differ. | [Marker checks](#marker-checks), [positional IPD](tests/ODBC-ACCEPTANCE.md#positional-ipd-fields--alpha338) |

The local SQLStatistics check used a unique index on
`(lower(code) DESC, id) WHERE deleted=0`. Both rows returned `deleted=0`,
the first returned `lower(code)` and D, the second `id` and A. An ordinary
index on code returned NULL for the filter in both StepAPI modes.

### Direct error comparison

Use fresh connections to the same library. Enable foreign keys, create
an empty parent table and a STRICT child with an integer primary key,
a UNIQUE NOT NULL text field, a positive checked integer and a reference
to the parent. Insert one valid row. Violate one constraint per statement
with SQLExecDirectW and read SQLGetDiagRecW immediately. Compare with
sqlite3_exec, sqlite3_extended_errcode and sqlite3_error_offset on the
independent SQLite connection.

| Failure | SQLite extended code | Direct ODBC SQLSTATE | NativeError |
| --- | ---: | --- | ---: |
| PRIMARY KEY | 1555 | 23000 | 19 |
| UNIQUE | 2067 | 23000 | 19 |
| NOT NULL | 1299 | 23000 | 19 |
| CHECK | 275 | 23000 | 19 |
| FOREIGN KEY | 787 | 23000 | 19 |
| STRICT datatype | 3091 | 23000 | 19 |
| `SELECT 'Ё', FROM t` | 1 | S1000 in mode 2, HY000 in 3 and 380 | 1 |

All 42 observations matched this baseline (7 failures × 3 application
modes × 2 StepAPI settings). SQLite located FROM at zero-based UTF-8
byte 13. The ODBC message named the token without a byte offset. All
constraints returned offset -1 from SQLite. A valid insert on the same
statement succeeded after the errors. This isolates a driver diagnostic
gap independently of the Windows manager's buffer handling.

Compatibility matters. The [deferred array test](tests/test_windows_arrays.py#L149)
requires exactly 19 in record 1. The [direct write test](tests/test_windows_arrays.py#L2394)
checks the primary byte. The [recovery test](tests/test_process_recovery.py#L1755)
accepts selected extended codes. Changing NativeError globally would
break at least the first contract. Preserve those assertions.

### Counter review

- [drvexecute](../sqliteodbc-0.99991/sqlite3odbc.c#L29648) uses int
  for before and nrows. It [accumulates direct changes](../sqliteodbc-0.99991/sqlite3odbc.c#L29747),
  compares total changes for view triggers and adds changes to RETURNING.
  A positioned write also [tests changes](../sqliteodbc-0.99991/sqlite3odbc.c#L19751).
- [STMT](../sqliteodbc-0.99991/sqlite3odbc.h#L393) stores nrows as int,
  paramset_nrows as SQLUINTEGER, changed_rows and diag_row_count as
  SQLLEN. [SQLRowCount](../sqliteodbc-0.99991/sqlite3odbc.c#L27983)
  selects changed_rows or nrows. A wide destination cannot recover a
  count narrowed earlier.
- [Alpha.369](tests/ODBC-ACCEPTANCE.md#affected-rows-on-alpha369) fixed ordinary
  cursor write headers, cached counts and partial RETURNING recovery.
  Existing tests cover small counts. Overflow is a source-level risk.
  The [bundled SQLite header](../third_party/sqlite/sqlite3.h#L2847)
  documents an undefined result beyond the int range. This review did
  not execute billions of changes or an x86 driver.

### Marker checks

With MultiStatements=1 and one bound integer 42, `SELECT ?` and
`SELECT ?1` returned 42. Individual `:arg`, `@arg`, `$arg`, `?2` and
repeated `?1,?1` failed preparation with HY000 (marker count incorrect).
Both `SELECT :arg;SELECT 1` and `SELECT ?1;SELECT 1` returned HYC00.
See the [batch scanner](../sqliteodbc-0.99991/sqlite3odbc.c#L3735),
[question mark counting](../sqliteodbc-0.99991/sqlite3odbc.c#L4086)
and [SQLite count check](../sqliteodbc-0.99991/sqlite3odbc.c#L29127).
A single passing numeric marker is insufficient evidence for general
numbered binding. Keep anonymous markers as the portable contract.

## Data transfer, engine controls and diagnostics

The remaining items from §§3–5 span SQL, driver settings and data transfer.

| Audit item | Current support | Gap |
| --- | --- | --- |
| Incremental BLOB read | StepAPI can stream rows and SQLGetData returns chunks. | No sqlite3_blob_open/read path. A small application buffer gives no guarantee of bounded driver memory for one value. |
| Incremental BLOB write | SQLParamData and [SQLPutData](../sqliteodbc-0.99991/sqlite3odbc.c#L8370) accept chunks. [Deferred lengths](tests/ODBC-ACCEPTANCE.md#deferred-input-lengths) include unknown totals and StrictDataLength. | Input is buffered. No sqlite3_blob_write path. Fixed size, row identity and transaction ownership need a design. |
| CacheSize, MmapSize, TempStore | Local reads of cache_size, mmap_size and temp_store succeeded. | No matching Windows DSN keys. |
| MaxSQLLength, MaxValueLength, MaxVariableNumber | [SQLGetInfo](../sqliteodbc-0.99991/sqlite3odbc.c#L21078) reads statement and row limits. The driver also queries column and string limits. | No DSN policy setting SQLITE_LIMIT_SQL_LENGTH, SQLITE_LIMIT_LENGTH or SQLITE_LIMIT_VARIABLE_NUMBER. A row limit can also constrain values. |
| WalAutoCheckpoint, JournalSizeLimit and manual checkpoint | Local reads of wal_autocheckpoint and journal_size_limit and a PASSIVE checkpoint succeeded. [Recovery tests](tests/ODBC-ACCEPTANCE.md#odbc-reader-exit-during-commit) already exercise WAL. | No corresponding DSN keys or dedicated checkpoint API. JournalMode and SyncPragma are separate settings. |
| Performance diagnostics | [Tracefile](README.md#trace-file-and-diagnostics) is optional and may contain SQL. The [callback](../sqliteodbc-0.99991/sqlite3odbc.c#L6803) uses sqlite3_profile on this build, sqlite3_trace on the fallback. The [reprepare check](../sqliteodbc-0.99991/sqlite3odbc.c#L1732) consumes a statement counter. | No sqlite3_trace_v2 path or aggregate report for time, returned and affected rows, scans, sorts, automatic indexes, VM steps, reprepares, statement memory or cache hits and misses. |

The eight names above are proposals from the audit. See the current
[Windows option lookup](../sqliteodbc-0.99991/sqlite3odbc.c#L30727).
The SQL checks used disposable databases. They establish neither
persistence of new DSN options nor their behavior after a pool reset.

## Optional interfaces and exclusions

Sections 3, 6 and 7 also proposed the following boundaries.

| Proposal | Finding and decision |
| --- | --- |
| Online Backup API (P3) | A local parameterized VACUUM INTO produced a separate file with both expected rows and a passing integrity check. A driver interface for incremental backup, progress and cancellation remains absent. |
| Session, changeset, patchset, update and preupdate hooks (P3) | No public driver interface for capture, conflict handling or notifications. Keep deferred pending synchronization requirements. |
| Serialize and deserialize (P4) | In-memory databases work. Importing and exporting a database image through the driver remains separate work. Test-side SQLite file inspection is outside the driver. |
| Custom VFS and WAL snapshots (P4) | [Database open](../sqliteodbc-0.99991/sqlite3odbc.c#L6656) has conditional upstream NVFS code. The packaged build lacks ENABLE_NVFS and a dedicated custom VFS or snapshot interface. |
| Application-defined functions (P3) | Built-ins, CIS functions and LoadExt exist. No dedicated ODBC API for registering client callbacks. |
| Language-specific sorting (P3), NFC and NFD (P2) | [Case folding](unicode/README.md) preserves distinctions outside its defined mappings. No normalization or language-specific ordering contract. New semantics need separate versioned names and index compatibility tests. |

Keep the original exclusions. No procedure emulation, custom users or
roles, network server, home-grown encryption, unsolicited schema changes,
automatic persistent index creation, performance-driven rewriting of
application SQL or speculative experimental switches. Existing ODBC
escape handling and explicitly selected compatibility options remain
in scope for regression.

## Release and platform coverage (§8)

- The [0.2.0](tests/WINDOWS-EARLY.md#github-release-v020) and
  [0.3.0](tests/WINDOWS-RELEASES.md#github-release-v030) records cover
  upgrade, real clients and regression. The latter passed 25 combined
  stages, 504 client groups and 42 process recovery cases. It also added
  NoTXN safeguards, parameter and timestamp checks, deferred length
  policy and binding diagnostics beyond the original plan.
- Capture CIS 25.1 switching, search and exact BIGINT derivation and
  Altium Designer 22.9.1 DbLib browsing have release evidence. Existing
  row edits in Capture and UI writes in Altium remain unverified.
  Separate ODBC and MSDASQL writes do not establish UI editing.
- The [03.50 history](tests/ODBC-ACCEPTANCE.md#odbc-38-application-probe-on-alpha338)
  and [03.80 upgrade](tests/ODBC-ACCEPTANCE.md#odbc-380-candidate--alpha342) distinguish
  advertised driver versions from application modes 2, 3 and 380.
  Preserve legacy tests. No separate mode 350 or blanket claim of
  conformance to every 3.5 client follows from these results.
- [Current station results](ODBC_API.md#remaining-work) cover inventory,
  explicit descriptor recovery, pooled sessions and .NET scale recovery.
  The [matched truncation failures](tests/DIAGNOSTIC-ACCEPTANCE.md#windows-manager-diagnostic-boundaries-on-030)
  and implicit shared ARD lifetime issue remain open.
- The Windows x86 DBC tools are separate executables. There is no
  accepted x86 CIS driver release. Linux amd64 has native test coverage.
  Linux amd64 packaging, ARM64 and other architectures require their own
  acceptance. The [XP source profile](../docs/BUILDING.md#sqlite-source-profiles)
  and Capture 17.x remain separate investigations.
