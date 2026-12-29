# SQLite ODBC CIS 0.7.0 audit

**Historical review.** See the [current API reference](ODBC_API.md), [test index](tests/README.md) and [roadmap](ROADMAP.md).

Reviewed on 2026-12-23 against the original 0.2.0-alpha.303 review
(SHA-256 `8047987a7086189d7d507622659814ceb145b3c15fe3711d093351720c1f0b36`)
and the [0.3.0 audit](AUDIT-0.3.0.md). The [0.8 roadmap](../CHANGELOG.md#08-platform-work)
uses Windows x64 as the reference for two additional targets.

## Evidence

The [released package](tests/WINDOWS-RELEASES.md#github-release-v070)
is tag `v0.7.0` at `65e6a23`, bundled SQLite 3.55.0. Changes through
`2cfa0b4` cover documentation and the live table picker test only.
The 38-stage run, independent checks of 435 databases and application
results below refer to that release. The Debian checks below exercise
the same driver sources. No Windows installer or GUI ran during this audit.

## Original priorities

| Original item | Delivered behavior | Boundary to preserve |
| --- | --- | --- |
| Extended errors and syntax offset | [0.4 diagnostics](tests/DIAGNOSTIC-ACCEPTANCE.md#040-alpha1-diagnostic-checks) distinguish six constraints and locate FROM at UTF-8 byte 13 in the multibyte example. | Preserve the primary NativeError. The extended code is in the message. Offsets refer to prepared SQL when available. |
| 64-bit counts | [Affected rows](tests/ODBC-ACCEPTANCE.md#affected-rows-on-040-alpha2) use the SQLite 64-bit APIs and checked SQLLEN accumulation in the bundled driver. | Unknown or unrepresentable totals give −1. Allocation sizes, cursor indexes and 32-bit SQLLEN retain their limits. Older dynamic engines have a fallback. |
| Partial and expression indexes | [SQLStatistics](tests/ODBC-ACCEPTANCE.md#index-metadata-and-generated-updates--alpha351) exposes predicate, expression and direction. | Partial uniqueness cannot identify every row for generated updates. |
| DLL and CLI | The [shared flags](packaging/sqlite-features.rsp) and [inventory test](tests/test_engine_features.py) cover both engines. Windows run `20261223T190830.922882Z` matched 48 options and the function inventory. | CLI-only modules completion, fsdir and generate_series and collations decimal and uint remain distinct. |
| FTS3, FTS4 and FTS5 | Existing [FTS3/4](ODBC_API.md#fts3-and-fts4) indexes and [FTS5](ODBC_API.md#fts5-search) are supported. | Keep the agreed synthetic 3.46.1 fixture. No automatic index creation, migration or change of tokenizer. |
| Virtual and shadow catalogs | Both live pickers listed seven user tables including Parts_data and hid 19 shadow tables plus SQLite internals after ANALYZE. | [ExactShadowTables](ODBC_API.md#virtual-tables-and-exact-shadow-metadata) defaults off. It allows exact metadata requests only. No generated shadow writes. |
| DBSTAT, Percentile, R-Tree, STAT4 | [Space and distribution queries](ODBC_API.md#dbstat-and-percentiles), [spatial indexes](ODBC_API.md#spatial-indexes) and [planner samples](ODBC_API.md#stat4) shipped. | R-Tree requires ordinary connections. Keep preview restrictions. Never run ANALYZE on connect. |
| Performance diagnostics | [QueryMetrics](ODBC_API.md#query-metrics) produces optional per-connection CSV with execution, row, plan, memory and cache counters. | No SQL text or values. Streaming time includes waits. Catalog and pre-step failures are outside that report. TraceFile still uses the older callback path and may contain SQL. |
| SQLite Engine | [Eight settings](README.md#sqlite-engine-settings) cover cache, mapping, temporary storage, three limits, WAL auto-checkpoint and journal size. | Defaults remain unchanged. Manual checkpointing is available through SQL. |
| NFC and NFD | [Versioned Unicode 16 functions](ODBC_API.md#unicode-normalization) are explicit in both engines. | Preserve comparison, index and LIKE behavior. Track the older case conversion boundary at MaxValueLength separately. |
| Incremental BLOB I/O | [Reads](ODBC_API.md#incremental-blob-reads) and [writes](ODBC_API.md#incremental-blob-writes) use SQLite handles for eligible rowid operations. | Off by default. Writes require strict known lengths. Keep buffering for other statements, cancellation cleanup and rollback. |

## Compatibility work still open

- Keep ODBC 2, 3 and 380 application tests separate from reporting 03.80
  on Windows. They do not establish compatibility with every 3.5 client.
- The [manager findings](../CHANGELOG.md#existing-windows-issues) include
  truncated connection errors and implicit shared descriptor release.
  The known ANSI field-length differences remained at 6, 9 and 42.
  Retain explicit detach. Compare pool resets, diagnostics and descriptors
  on a second Windows build when available.
- Capture passed switch, exact BIGINT Derive INSERT and six searches.
  Altium passed browsing. Existing-row Capture edits and Altium UI writes
  remain unverified. Preserve the [application limits](tests/ODBC-ACCEPTANCE.md#follow-up-on-a-second-station-and-application-coverage).
- Keep positional binding. [Optional interfaces](AUDIT-0.3.0.md#optional-interfaces-and-exclusions)
  such as online backup, changesets, callbacks, snapshots and linguistic
  collation still need use cases and separate contracts. CARRAY, DBPAGE
  and Geopoly are outside the shared feature list.

## Platform evidence

Run from the repository root on Debian with the toolchains listed in the
[portability notes](../CHANGELOG.md#portability-checks-during-07), unixODBC
development files, GNU make and the i686 MinGW resource and binary tools.

~~~sh
python3 -B cis-fork/tests/test_portable_driver.py win32 native i386 arm aarch64 riscv64
python3 -B cis-fork/tests/test_port_libraries.py linux-amd64 win32
~~~

The direct test passed on amd64 and under QEMU user mode on i386,
ARM hard float, AArch64 and RISC-V64. SQLLEN measured 4 bytes on i386
and ARM hard float and 8 on the other Linux targets. Each ran BIGINT,
NFC/NFD, STAT4, engine limits, commit, rollback, BLOB cancellation and
retry, and CSV checks. The Windows step only compiled an object.

The [library test](tests/test_port_libraries.py) uses temporary files and
the verified bundled amalgamation. Its private profile avoids modifying
system DSNs. See the [roadmap](../CHANGELOG.md#08-platform-work) for the
remaining package and native acceptance work.

The amd64 ELF driver passed four DSN-less ANSI and wide connections
(explicit lengths and SQL_NTS), plus eight named connections. Both
SQLConnect and SQLDriverConnect read a path containing Cyrillic text
and a space via A and W. The manager returned SQL_DRIVER_VER 0.99991,
SQLite 3.55.0 and the expected profile limit. Each writable case committed
a new row and rolled back a change to a BIGINT. Each read-only case
rejected an UPDATE with 25006. A separate reader verified four commits,
the original value and integrity. These were disposable profiles.

The i686 MinGW test linked the driver, dialog resources, CIS Unicode
and bundled SQLite as a PE i386 DLL. Its export table contained ConfigDSN
and all 80 undecorated [ODBC names](tests/test_odbc_inventory.py).
The export check also passed against the x64 release inventory and
rejected controls with decorated names or a missing export table.
A PE export check cannot establish calling convention compatibility
or runtime behavior. Neither library was installed.

### Linux profile differences

An exploratory run with unixODBC 2.3.12 and an earlier local test library
from the same driver sources compared three named profiles on all four
SQLConnect and SQLDriverConnect A/W routes. All 12 read a BIGINT of
9007199254740993 and MaxSQLLength 12345. The ordinary profile reported
SQL_DATA_SOURCE_READ_ONLY=N and ReadOnly=1 reported Y. UnicodeSearch=1
alone reported N and ordinary LIKE did not fold Cyrillic Ё to ё.
Explicit cis_like_u16_0 matched in all cases. The [Windows preview](README.md#dsn-unicode-search-preview)
is DSN-only and Windows-specific. Do not copy that profile to Linux
expecting equivalent behavior.

An ad hoc Unix build without DRIVER_VER_INFO reported 0.0. Use the
[compatibility value](tests/ODBC-ACCEPTANCE.md#runtime-version-and-managed-clients--alpha350)
from the upstream VERSION file and track the CIS package version separately.

### Case conversion at an explicit length limit

A direct wide Debian test reproduced the [known boundary](ODBC_API.md#unicode-normalization)
with MaxValueLength=128. For each of nfc, nfd, upper, lower and casefold,
substitute the corresponding `cis_*_u16_0` function below and append one,
two or three ASCII letters to the 126-byte prefix. Keep the short alias
to avoid testing the result column name length.

~~~sql
SELECT length(cis_lower_u16_0(hex(zeroblob(63)) || 'AA')) AS n;
~~~

All five returned 127 at 127 bytes. NFC and NFD returned 128 at 128.
The three case functions returned SQLITE_TOOBIG at 128. All 129-byte
expressions failed with the same code. SELECT 1 succeeded after each
error. Evaluate a common result-length rule separately before changing
these versioned functions. This case predates the ports.
