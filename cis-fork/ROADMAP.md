# SQLite ODBC CIS roadmap

**Updated 2026-12-29.** [0.11.0](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.11.0)
is the stable release for Windows x86, x64 and ARM64 and the
[Linux target matrix](#010-linux-target-matrix). Both libc variants
of ARMv7 and RV64GC remain experimental.
The [platform work](#08-platform-work) includes a combined Windows
installer and a private installation and rollback helper for unixODBC.
See the [current audit](AUDIT-0.8.0.md), the [0.9 plan](#09-unicode-and-linux-arm64) and the [0.3.0 review](AUDIT-0.3.0.md).
Earlier milestone descriptions below record their original scope and results.

| Order | Deliverable | Why now |
| --- | --- | --- |
| 1 · 0.4 | Distinguishable SQLite errors and useful syntax locations | The driver returned native code 19 for six distinct constraint failures. |
| 2 · 0.4 | Reliable affected counts through the ODBC interface | Internal 32-bit arithmetic limited the x64 path. |
| 3 · 0.5 | Consistent SQLite features in the DLL and CLI | The 0.4.0 CLI lacked native SOUNDEX. |
| 4 · 0.5 | FTS5 with predictable catalogs | Search is the highest-priority engine addition. Library pickers must remain usable. |
| 5 · 0.6 | DBSTAT and percentile functions | Measure library space and summarize numeric samples. |
| 6 · 0.6 | R-Tree for ordinary connections | Query rectangular extents and classify existing spatial indexes consistently. |
| 7 · 0.7 | FTS3/4, STAT4 and planner metadata | Support existing indexes and test skewed workloads without changing user data on connect. |
| 8 · 0.7 | Performance metrics and eight SQLite Engine controls | Diagnose expensive operations and expose explicit per-connection settings. |
| 9 · 0.7 | NFC/NFD and opt-in incremental BLOB reads and writes | Support canonical equivalence and bounded transfers without changing client defaults. |
| 10 · 0.8 | Linux amd64 and Windows x86 | Extend verified deployment beyond x64 while preserving existing Windows clients. |
| 11 · 0.9 | Exact Unicode output lengths | Case functions reject valid values on the configured byte boundary. |
| 12 · 0.9 | Linux ARM64 with unixODBC | Qualify another 64-bit Linux target with target-specific packaging and native tests. |
| 13 · 0.10 | Linux i386 with glibc | Exercise the complete 32-bit ODBC path. |
| 14 · 0.10 | Linux amd64, i386 and arm64 with musl | Match the target libc throughout the client stack. |
| 15 · 0.10 | Linux ARMv7 hard float and RV64GC | Package the two remaining direct-test targets with both glibc and musl. |
| 16 · 0.11 | [Multi-file libraries, access control and snapshots](#011-multi-file-libraries-and-access-control) | Keep reference catalogs read-only while editing working data. |
| 17 · 0.12 | [International ODBC coverage](#0120--international-odbc-coverage) | Qualify Unicode data separately from legacy client rendering. |
| 18 · Later | Additional architectures and optional interfaces | Select by workload and available test platforms. |

Keep the driver general-purpose. Preserve ordinary SQL, ANSI and Unicode
clients, existing DSNs, transaction semantics and side-by-side installation.
No client detection or automatic edits to user databases. The primary
trade-off is to ship error and count fixes independently of new modules
that can introduce persistent database objects.

## 0.4 Diagnostics and row counts

### 1. Preserve the SQLite failure

**Verified on the current laptop.** The [0.4.0-alpha.1 checks](tests/DIAGNOSTIC-ACCEPTANCE.md#040-alpha1-diagnostic-checks)
passed on the installed Windows x64 driver. Keep the known manager
differences separate and proceed to affected counts.

1. Capture the extended code, message and available offset immediately
   on the failing connection, before cleanup or another SQLite call can
   change them. Keep primary result comparisons for control flow.
   Cover prepare, execution, streaming fetch, deferred input, parameter
   arrays, positioned and bulk writes, connection setup and commit.
2. Preserve the first record's NativeError by default. The [deferred
   array test](tests/test_windows_arrays.py#L149) requires exactly 19.
   Add the extended number to the message when its primary
   byte matches the failure. Agree separately on an opt-in if clients
   need the numeric field itself. Preserve SQLSTATE, row and parameter
   attribution, record order, timeout and cancellation translation.
   Never attach stale SQLite detail to a driver-generated error.
3. Report a zero-based UTF-8 byte offset only when SQLite supplies one.
   Identify the statement and whether the offset refers to translated
   SQL. Never present a byte index as a UTF-16 character position or
   overload SQL_DIAG_COLUMN_NUMBER. Keep SQL text and bound values out
   of any new diagnostic fields.
4. Check primary key, unique, foreign key, not-null, check and STRICT
   failures, malformed SQL after multibyte text, batches and ODBC
   escapes. Add a real read-only case and reproducible contention.
   Keep unavailable IOERR and BUSY variants explicitly unverified.

**Done when** the six constraints have distinct extended codes, FROM
has offset 13 and constraints have no stale offset. Full and truncated
SQLGetDiagRec and SQLGetDiagField reads must agree on the underlying
record. Verify retry on the same handle, rollback, final rows, no duplicate
writes and no stale diagnostics. Track manager deviations separately.

### 2. Carry affected counts without narrowing

**Verified on the current laptop.** The [alpha.2 focused checks](tests/WINDOWS-ACCEPTANCE.md#040-alpha2-affected-counts)
passed. Keep the 0.4 scope at SQLite diagnostics and affected counts.
The [combined regression](tests/WINDOWS-ACCEPTANCE.md#combined-regression-on-the-installed-alpha2)
passed on the same installed DLL. The known manager ANSI diagnostic
length differences were unchanged. The [RC1 upgrade and combined suite](tests/WINDOWS-ACCEPTANCE.md#040-rc1-upgrade-and-combined-regression)
passed. The [published 0.4.0 package](tests/WINDOWS-ACCEPTANCE.md#github-release-v040)
passed the upgrade from RC1, the combined suite and live Capture CIS
and Altium checks. Next, align the DLL and CLI features for 0.5.

**Count contract.** Use the existing unknown value -1 when a direct
count is indeterminate or a nonnegative sum exceeds signed SQLLEN.
Unknown stays unknown through later sets of that result. Never retry
a successful write to recover a count. A new result starts a new count.

1. Start from the [counter review](AUDIT-0.3.0.md#counter-review).
   Separate the count of affected rows from buffered row allocation,
   cursor size and row indexes. Use sqlite3_changes64 and
   sqlite3_total_changes64 where available. Keep a deliberate fallback
   for builds with older or dynamically loaded APIs.
2. Check every accumulation and conversion through parameter arrays,
   deferred resume, batches, RETURNING, SQLSetPos, SQLBulkOperations,
   SQLRowCount, SQL_DIAG_ROW_COUNT and SQL_DIAG_CURSOR_ROW_COUNT.
   Keep direct changes separate from trigger effects. Preserve unknown
   counts such as -1 for an indeterminate view write.
3. Use deterministic boundary tests around INT_MAX, UINT32_MAX and
   each target SQLLEN maximum, including cumulative additions crossing
   those limits. Specify the out-of-range result before implementation.
   Test narrow destinations on the host and reserve actual x86 claims
   for an x86 build and run.

**Done when** x64 returns exact representable totals and no path wraps
or converts an unknown count to a positive value. Check the diagnostic
header immediately, the cached result after fetch, partial success,
cancellation, rollback and retry. Pair synthetic boundary checks with
small real DML and independent reads. Preserve the
[alpha.369 controls](ODBC_API.md#affected-rows-on-alpha369).

### Existing Windows issues

Continue on the current laptop. Keep the following checks separate from
the proposed driver fixes.

- The [matched sweep](tests/DIAGNOSTIC-ACCEPTANCE.md#windows-manager-diagnostic-boundaries-on-030)
  still fails on 12 of 12 failed-connection messages at one capacity.
  All 12 statement controls and 24 full retries passed. Keep this
  failure distinct from the known ANSI length differences. Do not
  broaden the exception list.
- Keep [explicit descriptor detach](tests/DIAGNOSTIC-ACCEPTANCE.md#explicit-descriptor-recovery-on-030).
  Implicit shared ARD release can fault on reuse. Retest it only in an
  isolated process. Keep pooling disabled by default.
- When a second Windows build is available, repeat those comparisons,
  pool reset and cancellation with matched inputs and record manager
  and DLL versions. Require evidence in the driver path before changing
  behavior. Follow the [second-station plan](ODBC_API.md#follow-up-on-a-second-station-and-application-coverage).
- Retain the manager-owned inventory results, clean pool reuse and
  [.NET timestamp retry](tests/WINDOWS-ACCEPTANCE.md#net-timestamp-retry-on-030)
  as controls. No new exports or relaxed timestamp checks follow from them.

## 0.5 Engine features and search

### 3. Align the packaged engines

The [0.4.0 Windows comparison](tests/WINDOWS-ACCEPTANCE.md#040-engine-baseline)
confirmed that only the DLL included SQLite soundex. In 0.5.0-alpha.1
the DLL, packaged CLI and native CLI test use a [shared feature file](packaging/sqlite-features.rsp).
Shell initialization and DLL integration flags stay separate. The
SQLite source pin remains 3.55.0. The [alpha.1 upgrade](tests/WINDOWS-ACCEPTANCE.md#050-alpha1-engine-parity)
passed `--engines` on the installed Windows pair. All 41 options matched.
Keep the ODBC `{fn SOUNDEX(...)}` translation independent of SQLite.

**Done when** the packaged DLL through ODBC and the packaged CLI both
report the expected version, compile options, modules and functions.
Compare the shared subset of `PRAGMA compile_options`,
`pragma_module_list` and `pragma_function_list`. Document shell-only and
driver-only entries. Execute positive and negative SQL controls, including
SOUNDEX, math, JSONB, Unicode and each selected module. Test the same
synthetic database from both binaries. Record hashes and package size.

### 4. Introduce FTS5 with catalog rules

1. Start with a disposable component library and a plain-table control.
   Define discovery behavior before enabling the module in a release.
   Alpha.2 lists user virtual tables as TABLE and omits shadow objects.
   [ExactShadowTables](ODBC_API.md#virtual-tables-and-exact-shadow-metadata-in-050-alpha2)
   allows exact-name inspection for tools. The DSN and connection
   checkbox defaults to off. Patterns remain filtered in either mode.
2. Use table_list where available. Preserve the older SQLite fallback.
   Avoid suffix guessing. A real user table named Parts_data must survive.
   Check SQLTables, SQLColumns, keys, statistics, privileges and cursor
   editability for main, TEMP and attached schemas, name collisions,
   CatalogMode, metadata identifiers, patterns and generated columns.
   Preserve hidden-column handling. Never infer a writable key from a
   shadow object or a partial unique index.
   [Alpha.2 passed on Windows](tests/WINDOWS-ACCEPTANCE.md#050-alpha2-virtual-catalogs)
   with FTS5 in both test binaries, including both DSN checkbox states.
3. Alpha.3 adds [bound MATCH checks](ODBC_API.md#fts5-search-in-050-alpha3)
   for SQLDescribeParam, rank, phrases, prefixes, column filters, NEAR,
   trigram, Cyrillic, Ё/ё, mixed alphabets and part numbers. Compare
   unicode61 with explicit CIS Unicode functions. The preview now permits
   the catalog and FTS5 reads required by these checks.
   [Windows alpha.3 passed](tests/WINDOWS-ACCEPTANCE.md#050-alpha3-fts5-search)
   both connection routes, read-only restrictions and 162 bound queries.
4. The [index maintenance and portability suite](ODBC_API.md#fts5-index-maintenance-and-portability)
   passed on Debian with 18 rollbacks and 18 commits, peer visibility,
   CLI reopen and integrity checks. The native CLI built with the alpha.1
   flags read ordinary rows on a copy and rejected both FTS5 lookups.
   The [Windows alpha.3 probe](tests/WINDOWS-ACCEPTANCE.md#050-alpha3-combined-regression)
   confirmed the same results with the pinned alpha.1 CLI. The combined
   run then exposed stale schema handling during a concurrent rename.
   [Windows alpha.4](tests/WINDOWS-ACCEPTANCE.md#050-alpha4-combined-regression)
   passed all 42 recovery cases and all 30 combined stages, including
   index maintenance.

[RC1](tests/WINDOWS-ACCEPTANCE.md#050-rc1-combined-regression) retained
the alpha.4 driver code and passed the upgrade and all 30 stages.
The [published 0.5.0 package](tests/WINDOWS-ACCEPTANCE.md#github-release-v050)
passed the same suite and live Capture CIS and Altium DbLib checks.
Both pickers showed the ordinary tables and the FTS5 virtual table
while hiding all five shadow tables.

**Done when** the fixture returns the expected hits and ranking, the
catalog tests pass and real library pickers show the intended objects.
Keep ordinary LIKE and existing application SQL unchanged. FTS5 benefits
queries using a suitable index and search expression. Users own creation
and maintenance of their search schema.

## 0.6 Statistics and spatial indexes

Keep bundled SQLite 3.55.0 and one shared DLL and CLI feature set.
Preserve current ODBC type mappings, ordinary SQL, DSN defaults and
UnicodeSearch restrictions. Do not create objects in user databases.

### 5. Statistics in alpha.1

Use DBSTAT for read-only space reports and Percentile for measurement
distributions. The [statistics checks](ODBC_API.md#dbstat-and-percentiles-in-060-alpha1)
cover page totals, free space, overflow, aggregate and window results,
NULLs, binding reuse, invalid input and unchanged files. The
[Windows upgrade from 0.5.0](tests/WINDOWS-ACCEPTANCE.md#060-alpha1-statistics)
passed on the current laptop with both engine inventories verified.

### 6. Spatial queries in alpha.2

The [spatial suite](ODBC_API.md#spatial-indexes-in-060-alpha2) passed
on Debian and on [Windows x64](tests/WINDOWS-ACCEPTANCE.md#060-alpha2-spatial-queries)
after upgrading from alpha.1. All 32 stages of `--combined` passed on the same
installation. [RC1](tests/WINDOWS-ACCEPTANCE.md#060-rc1-combined-regression)
passed the same suite after upgrading from alpha.2.
The [published 0.6.0 package](tests/WINDOWS-ACCEPTANCE.md#github-release-v060)
passed the upgrade from RC1, all 32 stages and live application checks.

- Enable rtree and rtree_i32 in both engines. Check overlap, containment,
  boundary rounding, signed coordinates, auxiliary columns and 64-bit
  IDs. Use explicit SQL_C_SBIGINT for large IDs or BigInt=1. SQLite
  declares the ID as INT, so a 32-bit default read can return 22003.
- Test ordinary read/write and read-only connections. Check transactions,
  peer visibility, CLI reopen and rtreecheck. Verify that user tables
  with names such as Parts_node survive pattern discovery. Filter the
  three shadow tables per index and retain ExactShadowTables opt-in.
  Check FTS5 alongside R-Tree and test a copy with an older client.
- In a Debian trial the 0.5.0 configuration listed R-Tree shadow objects
  as ordinary tables. It could read unrelated data but lacked the module
  to query the index. Avoid maintaining spatial files with such clients.
- Exclude R-Tree from the experimental UnicodeSearch preview. SQLite
  prepares internal writes when opening an R-Tree, even for SELECT.
  The preview denied them in the trial. Check this limitation and its
  effect on metadata and integrity checks before release. Keep the
  authorizer intact. Geopoly, DBPAGE and STAT4 stayed disabled in 0.6.

Capture CIS and Altium DbLib listed the two ordinary tables and three
virtual tables while hiding all 11 FTS5 and R-Tree shadow tables.

## 0.7 Windows x64 audit follow-up

For the final state see the [0.7.0 audit](AUDIT-0.7.0.md#original-priorities).
The table below records the starting point at alpha.1.

The operator expanded this release before RC on 2026-12-23. The baseline
is `1b4acbf` with bundled SQLite 3.55.0. This inventory checks the P1 and
P2 items in `AUDIT_0.2.0-alpha.303.md` (sections 2–6 and 8) against the current
driver, shared flags, Unicode module and
[Windows results](tests/WINDOWS-ACCEPTANCE.md#070-alpha1-combined-regression).
Keep the [0.3.0 assessment](AUDIT-0.3.0.md) as historical evidence.

| Audit item | Verified status at alpha.1 | Remaining work for 0.7 |
| --- | --- | --- |
| Extended SQLite errors | 0.4 captures the extended code in the message, keeping the primary NativeError for compatibility. | Keep the six constraint distinctions, retry checks and documented manager differences. |
| Syntax position | 0.4 reports SQLite's UTF-8 byte offset when available. The multibyte FROM case still reports 13. | Preserve the translated SQL and missing-offset rules. |
| Affected counts | 0.4 uses changes64, total_changes64 and checked SQLLEN accumulation on x64. Buffered row allocation and indices still have their own bounds. | Retain unknown counts, arrays, bulk, diagnostics and cancellation tests. |
| Partial and expression indexes | alpha.351 added FILTER_CONDITION, expression text and direction. Direct and manager ODBC 2/3 still pass. | Keep partial keys out of generated updates. |
| DLL and CLI | 0.5 introduced [shared flags](packaging/sqlite-features.rsp) and [runtime comparison](tests/test_engine_features.py). All 47 options match in alpha.1. | Check both inventories on every feature change. |
| FTS5 | Shipped in 0.5. Search, virtual catalogs and transaction tests passed again. | Retain search and index lifecycle checks. |
| Virtual and shadow metadata | 0.5 hides shadow objects from patterns, with explicit exact-name opt-in. ANALYZE exposes two ordinary SQLite statistics tables outside this policy. | Cover sqlite_stat1 and sqlite_stat4 in alpha.2. |
| DBSTAT and percentiles | Shipped in 0.6. Page accounting, window aggregates, NULL and error cases still pass. | Retain the existing tests. |
| R-Tree | Shipped in 0.6 for ordinary connections, including read-only access. The UnicodeSearch authorizer still restricts it. | Keep both spatial modules and the preview restriction. |
| FTS3 and FTS4 | [Alpha.1](tests/WINDOWS-ACCEPTANCE.md#070-alpha1-legacy-full-text-indexes) passed all six ODBC configurations on a synthetic SQLite 3.46.1 database. | Retain this fixture. No additional historical datasets, migration or tokenizer changes. |
| STAT4 | Disabled in alpha.1. DBSTAT reports space usage and cannot replace planner samples. | Alpha.2 below. |
| Performance diagnostics | Optional TraceFile uses profile/trace callbacks and can contain SQL. Statement status is consumed for reprepare detection. | Add independent, opt-in metrics. |
| SQLite Engine | Some settings are accessible through SQL. Current limit calls read values. None of the eight proposed keys has a DSN round trip. | Add all eight controls. |
| NFC and NFD | Unicode 16 case folding, conversion and LIKE exist. Composed and decomposed forms of é and ё still compare unequal. | Add explicit normalization in both engines. |
| Incremental BLOB I/O | SQLGetData and SQLPutData support chunks. Driver code still materializes values and has no sqlite3_blob_* path. | Implement reads and fixed-length writes separately. |

### Alpha.1 completed

Upgrade from 0.6.0 and all 33 regression stages passed on the installed
Windows x64 build. Keep the [compatibility fixture](ODBC_API.md#fts3-and-fts4-in-070-alpha1)
and the existing 3.46.1 checks. The release stays in development until
the following increments pass. Portability checks start now. Additional release targets follow later.

### Alpha.2 planner statistics

Enable STAT4 in both engines. The [comparison and regression](ODBC_API.md#stat4-in-070-alpha2)
cover skewed values, plans, repeated bindings and the cost of ANALYZE.
Verify rollback and commit on disposable copies and visibility through
the other engine. Never analyze user databases on connect or upgrade.
Hide the two planner tables in listings and verify exact opt-in, direct
reads and cursor protection. The [Windows upgrade from alpha.1](tests/WINDOWS-ACCEPTANCE.md#070-alpha2-planner-statistics)
passed both stages, all six ODBC configurations and independent checks
on 14 databases.

### Alpha.3 performance diagnostics

Alpha.3 adds [query metrics](ODBC_API.md#query-metrics-in-070-alpha3)
in the GUI, DSN and connection string. Collection defaults to off.
Each connection writes a separate numeric CSV in the temporary folder
or a folder selected by the user. TraceFile stays independent. Debian
passed all six ODBC configurations, including STAT4 reprepare counts.
The [Windows upgrade from alpha.2](tests/WINDOWS-ACCEPTANCE.md#070-alpha3-query-metrics)
passed all three stages. Independent checks covered 16 databases and
74 records across 12 CSV files.

### Alpha.4 SQLite Engine settings

Alpha.4 adds the [eight settings](README.md#sqlite-engine-settings-in-070-alpha4)
to a SQLite Engine tab, DSNs and connection strings. Empty fields leave
SQLite defaults in effect. The [ODBC checks](ODBC_API.md#sqlite-engine-settings-in-070-alpha4)
passed on Debian, including validation, effective values, encoded row
limits, selective overrides, replay, read-only, reconnect and pool reset.
JournalMode and SyncPragma retain their existing behavior. The
[Windows upgrade from alpha.3](tests/WINDOWS-ACCEPTANCE.md#070-alpha4-sqlite-engine-settings)
passed all four `--settings` stages. Independent checks covered 17
databases and 74 records in 12 CSV files.

### Alpha.5 Unicode normalization

The driver and CLI now share [explicit NFC and NFD](ODBC_API.md#unicode-normalization-in-070-alpha5)
with pinned Unicode 16.0 data. Existing comparisons, indexes, LIKE, case
conversion, FTS tokenization and stored values retain their behavior.
The CLI and six Debian ODBC configurations passed 19,965 conformance
vectors each. Native and emulated Linux probes also passed on both
pointer sizes. Windows x86 coverage remains compile-only for the driver.

The [Windows x64 upgrade from alpha.4](tests/WINDOWS-ACCEPTANCE.md#070-alpha5-unicode-normalization)
passed all five `--normalization` stages. Independent checks covered
18 databases and 74 records. Track the existing case conversion boundary
at MaxValueLength separately. Linguistic sorting remains outside this release.

### Alpha.6 incremental BLOB reads

The GUI, DSN and connection string now support `IncrementalBlob`, off by
default. [Read eligibility and evidence](ODBC_API.md#incremental-blob-reads-in-070-alpha6)
cover single-column forward-only rowid lookups, the original buffered
path and lock lifetime. Six Debian ODBC configurations passed. A 16 MiB
plus three byte read reduced the process peak from 93,108 to 34,464 KiB
in one direct W run with matching hashes. The portable tests cover
cancellation inside a read, cleanup and retry on both pointer sizes.

[Windows x64 acceptance](tests/WINDOWS-ACCEPTANCE.md#070-alpha6-incremental-blob-reads)
passed all six stages after upgrading from alpha.5. All 21 databases and
41 transferred files passed verification. The read peak fell from
91,684 to 26,688 KiB with matching bytes.

### Alpha.7 incremental BLOB writes

[Fixed-size writes](ODBC_API.md#incremental-blob-writes) use the same
explicit setting plus StrictDataLength. Buffering remains available for
length hints, unknown sizes, indexed or constrained targets, triggers
and ambiguous SQL. Simple rowid INSERT and UPDATE operations stream to
a writable SQLite handle under a savepoint. Never retry a stepped write.

Six Debian configurations passed. The process peak for 16 MiB plus
three bytes fell from 59,984 to 28,708 KiB with matching hashes.
Peer visibility, busy at write and release, short and excess input,
cancellation, statement drop, explicit commit and rollback passed.
The portable probe now covers cancellation during both reads and writes.

[Windows x64 acceptance](tests/WINDOWS-ACCEPTANCE.md#070-alpha7-incremental-blob-writes)
passed all seven stages after upgrading from alpha.6 to `18a3e04`.
All 24 databases passed integrity and foreign key checks. For identical
16,777,219-byte transfers, streaming reduced the measured Windows
process peak by 70.5% on reads and 55.0% on writes.

### 0.7.0-rc.1

[Both combined runs](tests/WINDOWS-ACCEPTANCE.md#070-alpha7-combined-regression)
passed all 38 stages on the installed alpha.7 build. Each run included
504 client groups and 42 recovery cases. All 435 databases per run passed
integrity and foreign key checks. The existing manager ANSI diagnostic
field-length exceptions were unchanged.

RC1 retains the driver, engine, packaging scripts and tests from
`18a3e04`. The [RC1 upgrade and combined regression](tests/WINDOWS-ACCEPTANCE.md#070-rc1-combined-regression)
passed all 38 stages and 435 database checks.

### 0.7.0 stable

The [published Windows x64 package](tests/WINDOWS-ACCEPTANCE.md#github-release-v070)
passed the RC1 upgrade, all 38 stages, Capture CIS switch, BIGINT,
Derive, Unicode search and Altium DbLib tests. Both pickers showed
the seven expected tables including FTS3 and FTS4 after ANALYZE.
The SQLite 3.46.1 fixture remains unchanged.

### Portability checks during 0.7

Windows x64 was the 0.7 release target. Repeat the [driver checks](tests/test_portable_driver.py)
when changing architecture-sensitive code. See the [library checks](#08-platform-work)
for the subsequent x86 and amd64 work.
Use SQLLEN for counts at the ODBC boundary and explicit widths for SQLite
values. Check conversions and allocation bounds on both pointer sizes.
Isolate filesystem, timing and UI dependencies.

```sh
python3 -B cis-fork/tests/test_portable_driver.py win32 native i386 arm aarch64 riscv64
```

Alpha.3 passed on Debian with the bundled SQLite sources. The probe
checks BIGINT 9007199254740993, Unicode folding, STAT4, row counts,
commit, rollback and the resulting CSV. Alpha.4 also sets all eight
engine fields and checks both SQLGetInfo limits and an 8 GiB journal
limit across pointer sizes. The probe links the driver directly
using unixODBC headers with the target long size.

| Target | Evidence | Remaining coverage |
| --- | --- | --- |
| Windows x86 | MinGW compiled the driver object with warnings as errors. | DLL, installer, 32-bit manager and application tests. |
| Linux amd64 | Direct probe with 8-byte SQLLEN. The separate metrics tests passed through unixODBC. | Packaged driver, DSN and deployment tests. |
| Linux i386, ARM hard float | QEMU user mode passed with 4-byte SQLLEN. | Target managers, packages and native tests. |
| Linux AArch64, RISC-V64 | QEMU user mode passed with 8-byte SQLLEN. | Target managers, packages and native tests. |

The command needs the requested toolchains. Use i686 MinGW for Windows,
GCC and unixODBC headers for native Linux, Clang with the 32-bit C
runtime and compiler-rt for i386, and matching GNU cross compilers
with their target sysroots for ARM and RISC-V. QEMU user mode runs
the four foreign Linux executables. Add further targets when a toolchain
and repeatable checks are available.

## 0.8 Platform work

**Agreed scope, 2026-12-23.** Add Linux amd64 with unixODBC first,
then a Windows x86 driver alongside Windows x64. Keep the x64 release
supported. The [0.7.0 audit](AUDIT-0.7.0.md) identifies the remaining
compatibility issues. The sequence below proposes acceptance criteria
for each step. An architecture is supported only after its own runtime
and package checks pass.

### Baseline

[Direct ABI and data transfer checks](tests/test_portable_driver.py)
passed on both SQLLEN sizes. The [library checks](tests/test_port_libraries.py)
passed against the 0.7 sources with the verified bundled amalgamation.
Linux amd64 passed 12 unixODBC connections. The x86 DLL linked and
exposed ConfigDSN and all 80 expected ODBC names. This baseline covered
only compilation and exports on Windows x86. Tests use disposable
libraries and private profiles.
See [commands and results](AUDIT-0.7.0.md#platform-evidence).

### 1. Linux amd64

**0.8.0-alpha.1 local package.** The [offline build](README.md#linux-amd64-test-build)
and [relocation test](tests/test_linux_package.py) passed on Debian 13
amd64 with unixODBC 2.3.12. A clean output directory contains the versioned
shared object, CLI, licenses, private DSN example, usage notes, checksums
and build metadata. No installation or system DSN changes were made.

- Both binaries used the same SQLite 3.55.0 and Unicode objects.
  All 48 compile options, SQLite built-ins and versioned Unicode
  functions matched. The test exercised direct wide calls and checked
  FTS5, JSONB, BIGINT and integrity after exchanging data with the CLI.
- The driver exposed 86 ODBC symbols. Its only dynamic dependencies
  were libodbcinst.so.2, libc.so.6 and libm.so.6. The CLI used libc
  and libm. Neither needed the system SQLite library.
- Four DSN-less connections, eight private profile connections and
  the relocated example DSN passed. The example read the CLI database
  through unixODBC and rejected DELETE with 25006. Separate checks
  verified committed rows, rolled-back BIGINT changes and integrity.
- The build refused an existing destination. The verifier rejected
  altered CLI bytes, an invalid engine version record and a modified
  source tree when an exact clean commit was requested.

**0.8.0-alpha.2 Linux behavior.** The [preview tests](tests/test_linux_preview.py)
now cover direct W and unixODBC A/W, both connection APIs and StepAPI
off and on. On alpha.1 all six connection routes ignored UnicodeSearch=1.
On alpha.2 the named profile enables Unicode LIKE, LOWER and UPPER and
forces read-only access. Connection strings cannot override the choice.
Ordinary and DSN-less connections keep the default comparisons.
The tests check UTF-8 paths, bound patterns, catalog metadata, rejected
options and schemas, reset and reuse, and unchanged database hashes.

**Local package verification, 2026-12-24.** Built from clean commit
`0198314ac1129626030dfa84f8f9b7166705aa0b` with bundled SQLite 3.55.0.
The extracted archive matched the build directory. The package verifier
checked 86 ODBC exports and parity across 48 SQLite compile options.

| Linux amd64 artifact | SHA-256 |
| --- | --- |
| sqliteodbc-cis-linux-amd64-0.8.0-alpha.2.tar.gz | `dd9a11acb40ad22df4681b7ae5352d07765c283cb2cd7c94a07d8dae86431d15` |
| sqlite3odbc-cis-0.8.0-alpha.2.so | `4fa8a6c483414aa9d7b4921c40bd6044e1a042062bcdd3f0cab7078466987a94` |

The [regression command](README.md#linux-amd64-test-build) ran on
Debian 13 with unixODBC 2.3.12 and again with private 2.3.11 libraries.
For each run, 14 of 15 suites passed, including eight pyodbc 5.5.0
configurations, parameter arrays, transaction checks, metrics and BLOB
recovery. Temporary profiles covered FTS3/4/5, normalization, engine
limits and the existing R-Tree restriction in preview. A separate CLI
check of all 68 retained database files per run returned integrity ok,
no foreign key violations and unchanged file hashes.

**Strict diagnostic result on alpha.2.** On both managers the strict [diagnostic
suite](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-amd64-080-alpha2) passed 84
direct and manager W cases. All 42 manager A cases failed the short
field check. The full regression returns a failure. Keep this visible
when deciding supported manager versions and ANSI limitations.
See the subsequent [Linux decision](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision).

**Deployment experiment.** Fresh pyodbc processes used three private
DSNs through a single temporary driver link. The sequence was alpha.1,
alpha.2, rollback to alpha.1 and reactivation of alpha.2. Each process
loaded the selected library. The same UnicodeSearch profile opened
writable on alpha.1 and read-only on alpha.2. The ordinary and ReadOnly
profiles retained their behavior. The database and both profile files
kept their hashes. The client failed to connect before the link existed
and after its removal. No system driver or profile was changed.

**0.8.0-alpha.3 private deployment.** The [packaged helper](packaging/LINUX.md#private-installation-and-rollback)
manages a dedicated prefix with a private unixODBC registry and one
active link for the driver and CLI. User DSNs and databases remain
outside the prefix. No system installation or ancillary services are
required. The [deployment check](README.md#linux-deployment-check)
uses real pyodbc clients to test upgrades from alpha.2, rollback,
reinstallation and recovery from damaged packages. Keep the strict
ANSI diagnostic result separate from deployment acceptance.

**Deployment results, 2026-12-24.** Built from clean commit
`324fb664fc2d21ad9751cdab8ddfba398a93a80e` with bundled SQLite 3.55.0.
The extracted package matched the build directory. Its CLI was identical
to alpha.2. The driver kept all 86 exports and the same ELF text section
with a new versioned SONAME.

| Linux amd64 artifact | SHA-256 |
| --- | --- |
| sqliteodbc-cis-linux-amd64-0.8.0-alpha.3.tar.gz | `1e1cc884b7ef85a45a4d249748c7f524ff75f91d24a676bd4f07bdd06ff30225` |
| sqlite3odbc-cis-0.8.0-alpha.3.so | `5d957cb4392cdf736289acc00db23247e433a538fbf5b7e070600dc2488a0238` |

On Debian 13 amd64, the deployment check passed with unixODBC 2.3.12
and separately with private 2.3.11 libraries. Both used the verified
alpha.2 package above. Each run exercised the following cases.

- Seven fresh pyodbc 5.5.0 processes each checked three named profiles,
  the actual loaded driver, metadata, bound Unicode search, exact BIGINT,
  read-only restrictions and rollback. The paired CLI read the same
  database. The DSN and database stayed byte-identical. Connections
  failed before installation and after removal as expected.
- All 13 refusal checks passed. A corrupt update left alpha.2 usable.
  With the active alpha.3 CLI deliberately damaged, selecting alpha.2
  still worked. Modified files, a changed registry, replaced links and
  a concurrent deployment lock prevented removal. Restoring the
  originals allowed clean removal and reinstallation.
- The separate regression command still returned failure in one of
  15 suites. The [42 ANSI field failures](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-amd64-080-alpha2),
  126 full records and 18 database readbacks matched alpha.2. Independent
  CLI checks on all 68 retained databases per run passed integrity and
  foreign key checks with unchanged hashes.

System-wide Linux installation and any release decision remain separate.

### 2. Windows x86

**0.8.0-alpha.4 direct package.** The [offline build](README.md#windows-x86-test-build)
pairs the Win32 DLL and CLI without an installer. The [PE check](tests/test_win32_package.py)
covers architecture, resources, system imports and undecorated entry
points. The [direct engine test](tests/test_win32_engine.py) uses the
[32-bit client](tests/win32_direct.c) and the accepted x64 engine
inventories. The existing 32-bit DBC converters do not exercise this DLL.

**Debian cross-build and Wine checks.** The unsigned local package
from `6b4148ec2a8469ab80c03997c35f2d8322d3167b` uses i686 MinGW GCC 14
and bundled SQLite 3.55.0. The following hashes identify the tested files.

| Windows x86 artifact | SHA-256 |
| --- | --- |
| sqliteodbc-cis-win32-0.8.0-alpha.4.zip | `656957dcfc6ebb78bba310b96177af9a3bbb26b45068bbb0d5aeb4da0e10c3e8` |
| SHA256SUMS | `0af5f76e53b36ea5f6b2d9d0a3fa4cab0f60f1276fa9c339913cb848654e7451` |
| sqlite3odbc-cis.dll | `b188f6460df1781b9464224d825fbeb745eaf74ea28e060d7b6c1000749b1b82` |
| sqlite3.exe | `74f5aec0f314d270e70cc5015735e8553d6fa55974cbcaf498911a85d7409ab2` |
| win32-direct.exe (separate test client) | `1ed7b6fe069446e52708034d093559e09286d356f8e6bebf272e013db46f7614` |

- Both extracted PE32 binaries import only system libraries. The DLL's
  384 export names and both dialog resources matched the accepted x64
  v0.7.0 package. The version resources matched alpha.4.
- In a private 32-bit Wine prefix, the CLI and both DLL runs (`StepAPI=0`
  and `1`) matched their respective x64 v0.7.0 inventories. The CLI
  reported 251 function entries, 20 modules and six collations. The DLL
  reported 240, 17 and four. Only `MAX_MMAP_SIZE` differed among the
  48 compile options (`0x7fff0000` on x86, `0x1000000000` on x64).
  Wine logged startup errors for disabled desktop and device components.
- Both direct runs passed four-byte `SQLLEN` guard checks, row counts
  and exact `BIGINT` retrieval of `9007199254740993`. The x86 CLI read
  back both writes. The Linux amd64 alpha.3 CLI independently read the
  database in read-only mode and verified Unicode values, JSON, FTS5,
  integrity and foreign keys. The database hash stayed unchanged.

**Native Windows direct acceptance.** The [x86 client run](tests/WINDOWS-ACCEPTANCE.md#080-alpha4-windows-x86-direct)
passed on Windows x64 build 22622. The resulting database matched Wine
byte for byte. The DLL exports wide text entry points. ANSI applications
reach them through the Driver Manager.

**Extended x86 checks in Wine 10.0.** The [ABI client and runner](README.md#windows-x86-odbc-checks)
used the unchanged DLL above. Direct run `20261223T215937.134203Z`
passed. Run `20261223T215946.944029Z` with `--manager` failed two of
six cases. The same result occurred in the preceding run.

- Direct wide and managed wide passed with both values of `StepAPI`.
  All six cases passed counts of -1, 0 and 1, commit and rollback, bound
  BIGINT and application row descriptor checks, NFC/NFD, cancelled
  data-at-execution writes, retry and 131071-byte BLOB readback.
  All six databases were byte-identical and passed an independent Linux
  CLI check. Each metrics CSV had nine records including the interruption.
  The test confirmed cleanup of all four private profiles.
- Both ANSI cases failed `SQLTables` and `SQLColumns` with `SQL_ERROR`
  and no diagnostic record. Wine also failed with explicit type and
  column filters. See the alpha.5 comparison below for the native
  x86 Driver Manager result on Windows x64.
- The host row-count harness passed 54 additions per width under UBSan.
  A separate i686 MinGW program compiled `add_changes` from the driver
  with Win32 ODBC headers. All 45 distinct boundary pairs passed in
  Wine. Overflow values were synthetic. The packaged DLL exercised
  unknown counts via an INSTEAD OF trigger.

**0.8.0-alpha.5 combined installer.** The [local NSIS build](README.md#combined-windows-installer)
uses one entry in Installed apps and one selective removal wizard.
The user can select x86, x64 or both. A second run can add a missing
architecture. Each architecture has its own ODBC view and directory.
Shared documents and the uninstall entry remain until the last driver
is removed. This replaces the earlier plan for separate uninstall entries.

The [Wine acceptance run](tests/WINDOWS-ACCEPTANCE.md#080-alpha5-combined-windows-installer-in-wine)
passed both graphical selection pages, 15 installation state checks,
both removal orders, seven refusal cases, rollback with a locked DLL
and a v0.7.0 recovery rehearsal.

The [transition rehearsal](tests/WINDOWS-ACCEPTANCE.md#windows-x64-transition-to-both-alpha5-drivers)
verified both packages, the previous tool selection and the original
read-only User DSN across both wizards. All four wide combinations
passed under Wine. The same two ANSI catalog calls failed for both
architectures with either value of StepAPI.

**Verified on the current Windows x64 laptop.** The [alpha.5 transition](tests/WINDOWS-ACCEPTANCE.md#native-windows-results-for-alpha5)
from standalone v0.7.0 passed. Both registered drivers and all three
tools per architecture share one uninstall entry. The original test DSN
and two new User DSNs passed. All eight manager cases passed, including
ANSI and wide catalogs, transactions, BLOB cancellation and retry.
The Wine ANSI errors did not reproduce on Windows build 22622.

The [selective removal run](tests/WINDOWS-ACCEPTANCE.md#selective-x86-removal-and-restoration)
passed on the same laptop. Removing x86 retained a working x64 driver,
all x64 tools and one uninstall entry. Adding x86 restored the full
package. Five connections succeeded and both User DSNs were preserved
and cleaned up. Neither installer nor driver code changed.

The [Windows BLOB memory comparison](tests/WINDOWS-ACCEPTANCE.md#windows-blob-memory-comparison)
passed all 24 measurements on build 22622. With 16 MiB plus three bytes,
incremental I/O reduced median growth of the process peak working set
by about 97% on writes and 99% on reads for both client architectures.
The four retained databases were byte-identical.

The [temporary System DSN run](tests/WINDOWS-ACCEPTANCE.md#system-dsn-visibility-on-windows-x64)
passed on build 22622. Both native managers enumerated only their own
test profile in both lists, loaded the right DLL and read distinct
64-bit markers. Cleanup passed. The Wine SQL_FETCH_FIRST_SYSTEM error
did not reproduce. All six clients had administrator access. Access
from a standard-user process remains unverified.

The [System DSN maintenance run](tests/WINDOWS-ACCEPTANCE.md#system-dsns-during-selective-x86-maintenance)
passed on the same laptop with administrator access. Both profiles
survived Setup cancellation, selective x86 removal and restoration.
All seven connections passed. The x64 driver remained available
throughout. Both temporary profiles were removed and the two databases
matched the earlier Windows fixtures byte for byte.

The [full recovery run](tests/WINDOWS-ACCEPTANCE.md#full-windows-recovery-through-standalone-070)
passed all five checkpoints on Windows x64 build 22622. Both drivers
were removed, standalone v0.7.0 x64 was restored and verified, then
both alpha.5 drivers returned with all tools and one uninstall entry.
One temporary User DSN survived both removals and was cleaned up.
The marker database was unchanged. A 32-bit client on x64 and a Wine
run do not establish support for native 32-bit Windows or XP.

The [installed x64 regression](tests/WINDOWS-ACCEPTANCE.md#installed-x64-regression-on-the-combined-package)
passed both DBC converters, all 38 x64 stages and both ANSI calls that
Wine could not execute. All 434 retained databases passed independent
integrity and foreign key checks. The established Windows ANSI length
exceptions remained visible.

### 3. Release decision

**0.8.0-rc.1 approved for local acceptance on 2026-12-24.** Keep the
driver unchanged. The [Linux compatibility decision](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision)
preserves strict failures. On the Linux alpha.3 package each of the
three tested managers passed all 15 suites with 42 explicit ANSI field
exceptions. The strict runs passed 14 of 15 suites.

**Local RC1 builds.** Both packages used clean commit
`1b3e3b2963a2b748d252e1d2861b432f2ce64e8e` with bundled SQLite 3.55.0.
The tested Linux directory and the separately unpacked archive matched.

| Artifact | SHA-256 |
| --- | --- |
| sqliteodbc-cis-linux-amd64-0.8.0-rc.1.tar.gz | `98a5ca787320ca5102c46ffaeae08c36a052d27f2576791afab42be2a471c2c7` |
| Linux SHA256SUMS | `e751d70598043cca73e7485e7a3741f79097d8fc09560ff2c9f48eeb6155286e` |
| Windows SHA256SUMS | `ecb1cea877650320a0f4a15787b747e4bb2ccccd5c982566c8e0281d83f7faa4` |

**Linux amd64 RC1 accepted with the documented limitation.** Debian 13
with unixODBC 2.3.11, 2.3.12 and 2.3.14 reproduced the alpha.3 results.
On each manager the strict regression failed only sqlite_errors.
The explicit mode passed all 15 suites and logged 42 ANSI exceptions.
All six runs matched the earlier 126 records and 18 readbacks per run.
The RC1 CLI verified integrity, foreign keys and unchanged hashes on
408 retained files in total. On each manager private upgrade from
alpha.3, rollback, removal, reinstall, seven pyodbc clients and 13
refusal checks passed. No system driver or profile was installed.

**Windows RC1 accepted.** The [native alpha.5 to RC1 upgrade](tests/WINDOWS-ACCEPTANCE.md#080-rc1-windows-x86-and-x64)
passed both wizards, DSN preservation, all eight x86 and x64 clients
and 38 x64 stages. All 444 test databases passed independent checks.
The ANSI failures observed in Wine did not reproduce on Windows.

**[0.8.0 released on 2026-12-24](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.8.0).** The signed tag points to
`f49f79a`. Driver code is unchanged from RC1. The release includes
the combined Windows installer, Windows ZIP, Linux amd64 archive,
build record and SHA256SUMS. GitHub attestations cover all five files.
All five downloads matched the [workflow artifact](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51486953542).
Linux passed 15 suites per manager on unixODBC 2.3.11, 2.3.12 and 2.3.14
in the agreed compatibility mode. Each strict run retained the same 42
ANSI field failures. All 408 databases passed independent checks.
The [native Windows upgrade](tests/WINDOWS-ACCEPTANCE.md#windows-draft-results-and-live-checks)
from RC1 passed x86 and x64 clients, 38 stages and 444 database checks.
The [live client checks](tests/WINDOWS-ACCEPTANCE.md#live-application-results)
passed in Capture CIS 25.1 and Altium Designer 22.9.1. Both clients
listed the seven expected tables. All six test databases passed
integrity and foreign key checks.

After separate approval, `publ.sh` published the accepted draft as
Stable and Latest without rebuilding. The script now supplies the
verified tag explicitly on publication. All five public downloads
retained their asset IDs and matched the accepted bytes.

Record per-platform evidence, versions, provenance,
upgrade results and limitations. Require distinct asset names and verified
checksums. Review automation and signing separately before changing the
release workflow. Retain i386, ARM hard float, AArch64 and RISC-V64
direct checks as portability controls. Packaging and native acceptance
on those Linux targets are separate future work.

## 0.9 Unicode and Linux ARM64

**Agreed 2026-12-24.** Start from `657bf07` on `development/0.9.0`.
Preserve Windows x86/x64, Linux amd64, bundled SQLite, DSNs and public
ODBC behavior. Keep local builds separate from installation and release.

### 1. Unicode output limits

Reproduce the [exact-fit failure](AUDIT-0.8.0.md#exact-utf-8-length) on
the released driver and CLI. Share the bounded UTF-8 writer used by
normalization. Check the byte limit before appending a scalar and keep
the terminating byte separate. Preserve NULL, empty strings, embedded
NUL, invalid input handling, expansions and contextual final sigma.
Keep mappings, comparisons, built-ins and index ordering unchanged.
Run below, at and above the limit, retry after errors, the Unicode
vectors and CLI, direct W and manager W/A with both StepAPI settings.

**0.9.0-alpha.1, 2026-12-24.** The new CLI test failed on the released
0.8.0 upper mapping of U+0390 at 128 bytes. With the shared writer,
all 31 native Unicode tests passed. The Debian amd64 CLI and the six
direct and manager configurations agreed on 45 cases each. Every
127-byte and 128-byte result fit, with 15 expected errors per route
at 129. All 19,965 normalization vectors passed. A separate CLI sweep
of limits 120 through 136 accepted all five functions at every limit.

### 2. Linux ARM64

1. Build a separate Debian arm64 driver and CLI with the same SQLite
   and Unicode settings. Check ELF class, byte order, machine, SONAME,
   dependencies, exports, checksums and package identity for both
   Linux targets. Keep the existing amd64 build command.
2. Run the target unixODBC manager and profile reader, private DSNs,
   ANSI and wide connect paths, BIGINT, read-only, UnicodeSearch,
   commit, rollback and readback. Record QEMU separately. Reject mixed
   packages and cross-architecture activation without changing the
   active private installation.
3. Require native ARM64 execution before announcing support. Run the
   package suite, pyodbc, strict diagnostics, private install, upgrade,
   rollback and removal. Record manager versions and any differences
   before deciding on compatibility exceptions. Verify results on
   existing platforms and verify that no working DSNs or databases change.

**Linux packages from `e6c4acc`, 2026-12-24.** Use the
[ARM64 build instructions](README.md#linux-arm64-test-build) and
[deployment tests](README.md#linux-deployment-check) from this commit.
Both packages have clean source records, SQLite 3.55.0 and the same
versioned driver name. Their directories and ELF machine types differ.

| Local build | SHA-256 of SHA256SUMS | Execution |
| --- | --- | --- |
| Windows x86/x64 alpha.1 from `97782a4` | `3bad38ab8acc83c0924258266efae248749562aa0a9b746f3f7584eaab0b80b7` | Local combined installer, unsigned |
| Linux amd64 alpha.2 | `fe4bb5e2c11661fb6dceb369693b2bb68fb33538acdb1bff0ef228071d33c9df` | Debian 13 amd64 |
| Linux arm64 alpha.2 | `497360f5dd015f4b99a75e39e54bcd3f0bc5283985d011cbe98568134898fbb0` | Debian AArch64 userspace under QEMU |

The local Windows installer contained eight programs and six shared
documents. The DLLs matched on 384 exports, version and dialog checks.
With a private Wine prefix, both CLIs and both direct W drivers
passed 128-byte upper, lower and casefold checks. The DLL runs used a
temporary adaptation of win32_direct.c with architecture-sized SQLLEN,
an in-memory database, MaxValueLength=128 and StepAPI off and on.
No new native Windows installation is covered by these results.

For ARM64, cross GCC 14.2.0 used Debian target headers and libraries
from an extracted unixODBC 2.3.12-2+deb13u1 package set. QEMU user
mode 10.0.13 ran the ARM64 driver, CLI, Python 3.13.5 and pyodbc 5.2.0
with the target loader, libodbc and libodbcinst. Use C.UTF-8, the
matching AArch64 library directory, QEMU_LD_PREFIX=/usr/aarch64-linux-gnu
and target subprocess support for the regression. The package
test first checks the target and inspects both ELF headers. The first regression
attempt used a partial checkout missing sqlite-source.json.
The complete test tree passed with the same packaged bytes.

On ARM64, the strict diagnostic test failed in all six manager A
groups. It passed the 84 direct and manager W cases. In a separate
measurement, the explicit compatibility test verified exactly 42
paired field deviations with all 126 cases covered. This observation
under emulation leaves the native ARM64 compatibility decision open.
Keep the strict run as the default.

The [manager conversion test](tests/DIAGNOSTIC-ACCEPTANCE.md#unixodbc-message-conversion)
isolated all 42 failures to unixODBC. A private correction to the
2.3.12 manager passed all 126 strict cases on amd64 and under AArch64
QEMU with the same alpha.2 drivers. Close the driver investigation.
Keep the existing amd64 decision for the affected managers and repeat
the strict test on native ARM64. Include the patched manager for clients launched with cis-odbc.
Keep the host manager intact and test the packaged manager in strict mode.

On both Linux architectures, relocation, 86 exports, CLI and driver parity,
DSN-less connections, SQLConnect and SQLDriverConnect A/W, UnicodeSearch
restrictions and all 15 suites passed in compatibility mode. They
included the new case boundaries, 19,965 normalization vectors, eight
pyodbc configurations and incremental BLOB reads and writes. The amd64
0.8.0 CLI independently checked integrity and foreign keys on copies
of 68 amd64 and 86 ARM64 databases. The latter count includes the 18
additional strict diagnostic files.

Private installation, failed update, upgrade, rollback, removal and
reinstall passed with seven pyodbc client runs and 16 refusal cases
per architecture. These included wrong target metadata, driver machine
and CLI machine with recomputed checksums. The amd64 test upgraded
from 0.8.0. ARM64 has no earlier release. It used alpha.2 and a second
local build from the same commit with CIS_BUILD_VERSION set to
`0.9.0-alpha.2.test.1`. This checks switching and recovery within one
source revision. Native ARM64 qualification was still pending at this stage.

The [portable probe](tests/test_portable_driver.py) was repeated after
the fix on Linux amd64 and under QEMU for i386, ARM hard float, AArch64
and RISC-V64. All five direct runs and their CSV checks passed. The
Windows x86 object also compiled. These checks use no system DSNs.

**Packaged unixODBC follow-up, 2026-12-24.** The Linux alpha.2
packages built from `3adb375946011c2383c6ccee99535982343543b4` include
the corrected manager and launcher. Use these manifest digests to
distinguish them from the earlier alpha.2 packages above.

| Linux target | SHA-256 of SHA256SUMS | Bundled strict suites |
| --- | --- | --- |
| amd64 | `ca83c442fb3297cabfe66fd86fe821d948d2563f4129657d2178ecfbf7742308` | 15 of 15 on Debian 13 |
| arm64 | `14a207d969002ebd7e4edd953064f40b2af514b0d036fefd8b352c990d35c779` | 15 of 15 under QEMU |

Both bundled runs passed all 126 diagnostic cases without exceptions,
eight pyodbc configurations and 19,965 normalization vectors. The
0.8.0 amd64 CLI checked copies of all 68 ARM64 regression databases
for integrity and foreign keys. The strict system comparison on amd64
still reported 42 ANSI field failures on Debian unixODBC 2.3.12.
Track [unixODBC PR 253](https://github.com/lurcher/unixODBC/pull/253)
separately. Keep testing the actual system library after distribution
updates.

The [deployment check](README.md#linux-deployment-check) passed in both
manager modes on amd64 and under AArch64 QEMU. Each run verified nine
client mappings and 17 expected refusals. The bundled run checked four
loads from the active installation. A disposable launcher that left
the search path unchanged passed the old test and failed the new one.
The amd64 comparison used 0.8.0. ARM64 used the separate
`0.9.0-alpha.2.test.1` control from `e6c4acc`. This exercises local
version switching before the first native release.

**Native ARM64, 2026-12-24.** The [native alpha.2 report](tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
records 15 of 15 strict suites with the packaged manager. The system
manager failed one suite in strict mode. A separate comparison matched
the exact 42 ANSI deviations. The operator accepted this system-only
limitation. The archived strict result stays red. Both deployment
runs passed and 204 database copies passed integrity and foreign key
checks. The archive verifier now recognizes the
original 0.8.0 layout and requires all four manager files on 0.9.0.
The five saved 0.8.0 release assets and nine offline layout tests passed.

### 3. Release decision

**0.9.0-rc.1 approved on 2026-12-24.** Prepare a local combined
Windows x86/x64 package and Linux amd64 and arm64 packages with bundled
SQLite. Keep the tested driver sources unchanged. Distinguish the
native ARM64 alpha.2 result from any cross-built RC checks. Native
Windows installation and remote release builds require separate steps.

**Local RC1 checks, 2026-12-24.** All packages used bundled SQLite
3.55.0 from a clean checkout of
`229ec6533e662083af3e9709986137cf3f04d3bd`. Only documentation and
the version changed since the native ARM64 alpha.2 run.

| Target | SHA-256 of the package's SHA256SUMS | Local verification |
| --- | --- | --- |
| Linux amd64 | `6171474813b63ec2526bcb258354020d87fc96f23628f48be13fecb12d32a3f3` | Debian 13 amd64 |
| Linux arm64 | `c5def90543303023b2dbcac3e128ca6b6582dde7e91f3dc01a60ffb93d2fc00d` | Debian AArch64 userspace under QEMU |
| Windows x86/x64 | `053a77002554f1531c64904babdd4ffd15f40a8b1ed6ad2033d88d6e2c9b19e9` | Unsigned combined installer and ZIP, Wine smoke tests |

Both extracted Linux archives passed all 15 suites with
`--manager bundled --regression`, including 126 diagnostic cases with
zero exceptions, eight pyodbc configurations and 19,965 normalization
vectors. With `--manager system` on amd64, only sqlite_errors failed
(14 of 15 suites). The separate run with `--allow-unixodbc-ansi-field`
passed all 15 suites with 42 expected deviations.

The focused system diagnostic runs on both architectures matched
the [native alpha.2 results](tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
for all 126 records and 18 readbacks. Strict mode reported the same
42 failures across six ANSI groups. The explicit comparison accepted
only those 42 cases. The ARM64 RC system check covered diagnostics
only. The released 0.8.0 amd64 CLI verified integrity and foreign keys
on copies of 240 amd64 and 104 ARM64 databases across the local runs.

The Windows installer and extracted ZIP passed the combined package
check. The same private Wine probe as alpha.1 verified both CLIs and
both DLLs at MaxValueLength=128 with StepAPI off and on for direct W
calls. Native Windows installation and native ARM64 execution of RC1
remain separate acceptance steps.

**Windows RC2, 2026-12-24.** The first RC1 combined run stopped at a
Python import in the Altium provider test. See the [RC2 handoff](tests/WINDOWS-ACCEPTANCE.md#local-090-rc2-acceptance-plan).
The local Windows pair from `b1cf2bd031be720dd979931603f43d8eb3384780`
adds verified cleanup, folder choice, optional tool shortcuts and
user/machine PATH with an architecture preference. The DSN and DBC
dialogs target 800 by 600 at 96 DPI, with resource-sized buttons and
edits. Both expose project and support links in About. A synthetic DBC
round trip on a virtual 800 by 600 display preserved the original and
changed only the selected BIGINT fields.

The Debian amd64 port check passed for all four A/W connection routes.
The native RC1 to RC2 transition passed all 38 x64 stages and the
installed x86/x64 checks. All 447 database copies passed integrity checks.

**Windows RC3, 2026-12-24.** Reduce both dialog dimensions by 30 percent
to 560 by 420 at 96 DPI. Align DSN checkboxes in two columns and leave
one spare row on Compatibility. Preserve the installer, DSN semantics,
converter behavior and native control heights. The [RC3 handoff](tests/WINDOWS-ACCEPTANCE.md#local-090-rc3-acceptance-plan)
records the local build and the Wine rehearsal. The laptop passed the RC2 to
RC3 transition and all 38 combined stages. Keep Linux RC1 evidence separate.

**Linux RC3, 2026-12-24.** Debian amd64 at `241652a` and
[native Debian ARM64 at 8b473c9](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51626496035)
passed 15/15 bundled suites, including 126 diagnostic cases without
exceptions. Both system runs passed 14/15 strictly. The ARM64 job stays
red. Each strict log recorded exactly 42 missing ANSI field terminators.
The explicit comparison passed 15/15 with 42 expected deviations on
each host. Both managers passed deployment and rollback. Integrity and
foreign keys passed on 204 copies per architecture. The native evidence
ZIP SHA-256 is `cc7f13adc0fe3116a19a557dc141066a6328c980d1cbb8af34d210792f0e5d5b`.
The separate cross-build ran SQLite 3.55.0 under QEMU.

**0.9.0 release, 2026-12-24.** The master check and tagged run passed.
All six [release files](tests/WINDOWS-ACCEPTANCE.md#github-release-v090)
matched Actions and their attestations. Both Linux architectures passed
the strict bundled suite on native runners. The ARM64 release payload
matched the native artifact after accounting for the release mode and
regenerated manifest. The downloaded amd64 package passed both deployment
cycles and all 15 bundled suites. System mode retained the 42 known
diagnostic deviations. All four [live application checks](tests/WINDOWS-ACCEPTANCE.md#live-applications-v090)
passed. The verified draft was published as stable v0.9.0 without a rebuild.

A local cross-build alone cannot qualify a release target. Retain i386,
ARM hard float and RISC-V64 as direct regression controls.

## 0.10 Linux target matrix

Approved for development on 2026-12-24 from `aadcd1e`. Retain Windows
x86/x64 and the two glibc archive names. Use one [build entry
point](README.md#linux-i386-and-musl-test-builds) and separate prefixes.

1. Build Debian i386. Verify the 32-bit client, manager, driver and CLI,
   SQLLEN around INT32_MAX, indicator buffers, BIGINT, settings, BLOB
   streaming and rollback. Repeat amd64 and arm64 checks.
2. Build the same three targets with musl. Append -musl to the CPU
   name before the version. Verify architecture, ELF class and libc of
   all three binaries and reject mixed installations before activation.
3. Add ARMv7-A hard float and RV64GC with glibc and musl. Verify
   the floating-point ABI of each executable and shared library.
4. For each target run the complete relocated suite, private upgrade,
   rollback and removal with both managers. Require strict bundled
   diagnostics. Report system results independently. Keep emulation
   distinct from native qualification.
5. Verify the ten Linux archives, combined Windows package and release
   metadata together. Native runners, a release candidate and release
   operations are separate decisions. No host installation is required
   for the Linux checks.

**0.10.0-alpha.1 local results, 2026-12-24.** All six
[development archives](tests/DIAGNOSTIC-ACCEPTANCE.md#six-linux-packages-for-0100-alpha1)
passed 15/15 suites per target with the bundled manager. The system
manager passed 14/15 on each. The separate diagnostic check confirmed
the same 42 ANSI field deviations. Both ARM64 results used QEMU.
Private installation passed with both managers on all targets.
Debian amd64 and arm64 also passed upgrade and rollback from 0.9.0.

**0.10.0-alpha.2 scope, 2026-12-24.** Add [ARMv7 and RISC-V](README.md#linux-armv7-and-risc-v-test-builds)
on both libc variants. Build all ten development archives from one
revision. Use Debian armhf and Alpine armv7 for ARMv7-A hard float
and riscv64 with LP64D for RV64GC. Keep the first six targets and
exercise their upgrade from alpha.1 and rollback. Exercise the four
new packages under QEMU including first install and ABI refusals.
Record strict results with both managers and any separate system
diagnostic check. Native ARM and RISC-V qualification stays separate.

**0.10.0-alpha.2 local results, 2026-12-24.** All ten
[development packages](tests/DIAGNOSTIC-ACCEPTANCE.md#ten-linux-packages-for-0100-alpha2)
from `239b75d` passed 15/15 suites with bundled unixODBC.
ARMv7 required the [pyodbc alignment fix](README.md#armv7-pyodbc-client)
for fast_executemany. With pyodbc 5.2.0 ordinary binding passed on both
ARMv7 variants. Strict system runs passed 14/15 on each target, with
exactly the 42 known ANSI deviations. Both managers passed private
deployment on every target, including upgrade and rollback on the
six targets carried forward from alpha.1.

**0.10.0-alpha.3 scope.** Check private upgrade and rollback from
alpha.2 on ARMv7 and RV64GC with both libc variants and managers.
Build a separate Windows ARM64 ZIP with the driver, CLI and DBC
tools. Keep the x86/x64 installer unchanged. Verify PE and exports,
test in QEMU with Wine, and exercise the Windows 11 ARM64 driver
manager on a disposable runner. Keep native and emulated results
separate. Review installer integration after the smoke tests.

**0.10.0-alpha.3 results, 2026-12-24 UTC.** Use the corrected
[Windows ARM64 package](tests/WINDOWS-ACCEPTANCE.md#windows-arm64-alpha3)
from `efa0932`. All six cases passed on Windows 11 ARM64, including
both ANSI catalog calls that failed under Wine. The CLI and DBC
conversion passed and the native DBC window opened and closed.
The first build from `cc4363f` failed to start the DBC CLI on Windows.
Both managers passed [Linux upgrade and rollback](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-upgrade-and-rollback-for-0100-alpha3)
from alpha.2 on ARMv7 and RV64GC with both libc variants under QEMU.

**0.10.0-alpha.4.** The [combined Windows installer](README.md#combined-windows-installer)
from `fd85de5` passed [Windows 11 ARM64 and Server 2025 x64](tests/WINDOWS-ACCEPTANCE.md#combined-windows-installer-alpha4)
on the same artifact. The ARM64 host ran 12 registered client cases
across ARM64, x86 and emulated x64. The x64 host ran eight. Both
verified the wizard, failed removal, rollback, DSN preservation and
cleanup. Windows 7 RTM is the x86/x64 target. The installer, CLI
and ODBC checks passed with Wine reporting Windows 7 in pure 32-bit
and mixed prefixes. Native legacy OS qualification remains open.

[Native Linux checks](tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-acceptance-for-0100-alpha4)
passed on amd64 and ARM64 with glibc and musl. Each bundled manager
passed 15/15 strictly. Each system manager passed 14/15 strictly and
15/15 with the existing 42-case ANSI allowance. All eight deployment
cycles passed using the alpha.2 rollback control.

The [remaining six Linux packages](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-i386-armv7-and-risc-v64-for-0100-alpha4)
passed 15/15 with bundled unixODBC and 14/15 with the system manager
in strict mode. Separate diagnostic runs confirmed the same 42 ANSI
differences on each. All 12 private upgrade and rollback cycles passed.
i386 ran on an amd64 kernel. ARMv7 and RV64GC used QEMU. Both ARMv7
packages passed with the fixed array client and with ordinary binding
on pyodbc 5.2.0.

The [Windows x64 laptop upgrade](tests/WINDOWS-ACCEPTANCE.md#windows-x64-laptop-result-for-alpha4)
from 0.9.0 passed on 2026-12-25 UTC. The temporary User DSN survived
the transition. Both DBC converters, all eight installed x86/x64
client cases and 38 x64 stages passed with the same Windows ANSI
exceptions as 0.9.0. Independent checks passed on 447 databases.

**0.10.0 packaging decision, 2026-12-25 UTC.** Keep all ten Linux
packages. Label both libc builds of ARMv7 and RV64GC experimental
until they pass native qualification. For ARMv7 document the
[pyodbc requirement](README.md#armv7-pyodbc-client). Keep i386
coverage on an amd64 kernel. Keep Windows 7 RTM and Windows 10 ARM64
separate from the verified Windows hosts.

**Packaging verified, 2026-12-25 UTC.** The
[14-file test build](tests/DIAGNOSTIC-ACCEPTANCE.md#complete-package-check-for-0100-alpha4)
from `4145cc6` passed. All 14 provenance checks and 20 Linux relocation
checks passed after download. The Windows test package was unsigned.
The laptop still runs the previously accepted local alpha.4 pair.

**0.10.0-rc.1 decision, 2026-12-25 UTC.** Freeze the driver, engine,
installer and 14-file layout from the verified development build.
Keep all ten Linux packages, including the four experimental builds.
On every target require all 15 suites to pass with the bundled manager.
Keep the strict system result visible. If only `sqlite_errors` fails,
accept only the [documented ANSI diagnostic exception](README.md#linux-amd64-test-build)
after a separate check confirms exactly 42 affected cases. A fully
conforming system needs no allowance.

Repeat the local builds and the development Actions check. Verify
downloaded assets independently and run the Windows x64 transition
from the accepted local alpha.4 to both RC1 drivers with all tools.
Keep live CAD acceptance for the actual draft. Master, tags and
release operations remain separate decisions.

**RC1 package check, 2026-12-25 UTC.** [Actions and download verification](tests/DIAGNOSTIC-ACCEPTANCE.md#complete-package-check-for-0100-rc1)
passed for all 14 files from `70afec5`. The 20 Linux relocation
checks passed. The [local Windows installer](tests/WINDOWS-ACCEPTANCE.md#windows-0100-rc1)
passed static and Wine checks. The [full laptop upgrade](tests/WINDOWS-ACCEPTANCE.md#windows-x64-laptop-result-for-rc1)
from alpha.4 passed all eight installed client cases, both DBC
converters and 38 x64 stages. Independent SQLite checks passed
on copies of all 447 databases.

The [ten local Linux packages](tests/DIAGNOSTIC-ACCEPTANCE.md#local-linux-acceptance-for-0100-rc1)
passed all 15 suites with the bundled manager. Each system manager
passed 14/15 strictly. Separate diagnostics confirmed the same 42
accepted differences on each target. All 20 update and rollback
runs passed. ARMv7 and RV64GC remain experimental with both libc
variants. Keep the ARMv7 pyodbc requirement visible.

**0.10.0 release decision, 2026-12-25 UTC.** Reuse the full RC1
qualification for unchanged driver, SQLite and installer code.
Verify all 14 draft assets and their provenance. Use the
[express checks](README.md#test-selection) on each final Linux
package with the bundled manager. Keep the full Windows laptop
upgrade and live CAD checks for the draft before publication.

For subsequent changes run strict regression on glibc amd64 and
i386 and short checks on other Linux packages. Limit each express
check to one minute. Keep full release coverage with the bundled
manager. System manager comparisons require a specific reason.

**Released 2026-12-25 UTC.** The [installed draft and live applications](tests/WINDOWS-ACCEPTANCE.md#live-applications-v0100)
passed acceptance. All 14 assets matched after publication as Stable
and Latest. Native ARMv7 and RV64GC qualification remains open.

## 0.11 Multi-file libraries and access control

**Agreed scope.** Keep MultiFile and access control independent. Both
default off. Saving a disabled feature retains its definitions for the
next connection. Test all four combinations, including each feature on
a single DSN without the other one. A restriction at any applicable
level wins. Never silently discard an invalid active profile.

The 0.10.0 Linux amd64 baseline with bundled unixODBC could join files
after manual ATTACH. With a read-only main and writable attachment the
driver reported a read-only source even after committing a write to the
attachment. Unqualified listings returned main only. SQLite accepted
a second name for the same file through a hard link. A view expression
casting 9007199254740993 to BIGINT reported INT through SQLColumns,
WVARCHAR for an empty SELECT and BIGINT with rows. Declared generated
BIGINT columns already retained their type.

| Step | Scope | Acceptance |
| --- | --- | --- |
| alpha.1 | MF-1, MF-3, MF-4. [Named file profiles](packaging/LINUX.md#multi-file-profiles-in-0110-alpha1) | Exercise separate RO and RW modes, file identity, connection-wide limits, commit, rollback, failure cleanup, profile replay and the ordinary single-file path. |
| alpha.2 | MF-2, MF-5. File list and catalog discovery | Compact Files tab in Windows Setup with multi-select, alias, location, requested and actual mode, remove and test actions. Check SQLTables and SQLColumns across catalogs, including namesakes, literal names, patterns where applicable and shadow filtering. Align keys and privileges. |
| alpha.3 | MF-6, MF-7. Selected TEMP views and expression metadata | Use unique, explicit names and qualified sources. Support flat read-only views for clients with no catalog selection. Check declared output types, including empty, NULL and BIGINT results through SQLColumns, SQLDescribeCol and descriptors. Test actual visibility and reading in Capture CIS and Altium. |
| alpha.4 | AC-1, AC-2. One SQLite authorizer and table permissions | Add a separate Access switch. Enforce per-catalog table permissions on reads, INSERT, UPDATE and DELETE. Preserve file and Unicode preview restrictions. Check direct, prepared and recompiled SQL, views, triggers, catalog access, BLOB I/O and cursor writes. |
| alpha.5 | AC-3, AC-4. Column permissions and policy editor | Limit reads and UPDATE by column. INSERT and DELETE remain table decisions. Show effective permissions and their causes. Check metadata consistency, COUNT, expressions, wildcard projection, editing and reconnects. |
| alpha.6 | SYNC-1, SYNC-2. Separate snapshot and publication tool | Use Online Backup, handle busy writers and cancellation, verify each file, publish a versioned read-only set and preserve rollback and existing readers. Document that separate copies can reflect different commit times. |

**Alpha.1 local results.** [All ten Linux packages](tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha1-multi-file-profiles-on-linux)
passed the routine profile. The [combined Windows package](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha1-local-build)
passed static checks and Wine x64 tests.

**Alpha.2 local results.** MF-2 and MF-5 passed the
[Linux matrix](tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha2-multi-file-catalogs-on-linux)
and [Windows build and Wine checks](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha2-local-build).
The [corrected installer and laptop tests](tests/WINDOWS-ACCEPTANCE.md#alpha2-windows-laptop-result)
passed after the original transition stopped on a remaining folder.
The operator completed setup without removing the drivers a second time.

**Alpha.3 implementation.** The [ten Linux packages](tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha3-managed-views-on-linux)
passed the routine checks. The [Windows laptop](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha3-laptop-acceptance)
passed both listing modes, the six underlying catalog routes and
all 38 combined stages. MF-6 and MF-7 passed listing and reading
in both CAD clients. Capture required a separate successful repeat
with the historical character settings. See the laptop report for
the exact profiles and display precision limits.

**Alpha.4 implementation.** AC-1 and AC-2 use explicit
[table grants](packaging/LINUX.md#table-grants-in-0110-alpha4) in a named
profile. Access defaults to off. With it on, each operation requires a
grant and remains subject to file, connection and UnicodeSearch limits.
Views require their own SELECT grant and access to sources. The switch
and grant list are available on Windows. See the [Linux tests](tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha4-table-grants-on-linux)
and [Windows build](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha4-local-build).
The [alpha.4 laptop run](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha4-laptop-acceptance)
passed both Access states, catalog rollback, both architectures and
all 38 combined stages.

**Alpha.5 implementation.** AC-3 and AC-4 add [column grants](packaging/LINUX.md#column-grants-in-0110-alpha5)
and a Windows policy editor. Table grants from alpha.4 still work.
SELECT and UPDATE can each specify a list. A restricted SELECT filters
SQLColumns and rejects a wildcard that would read a hidden field.
COUNT(*) requires SELECT. INSERT and DELETE remain table operations.
See the [Linux checks](tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha5-column-grants-on-linux)
and [Windows build](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha5-local-build).
The [alpha.5 laptop run](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha5-laptop-acceptance)
passed saving and removing a column grant on all six routes, both
installed clients and all 38 combined stages.

**Alpha.6 implementation.** SYNC-1 and SYNC-2 ship
[cis-snapshot](tools/snapshot/README.md) with SQLite CLI on Windows
and in all ten Linux packages. The tool copies whole databases, including
data hidden by Access. A separate publish command switches CURRENT to
a verified version. Readers resolve one directory per session. A DSN
with fixed paths needs explicit reconfiguration. See the
[Linux checks](tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha6-online-snapshots-on-linux)
and [Windows checks](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha6-local-build).
The [alpha.6 laptop transition](tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha6-laptop-acceptance)
passed both installed architectures, both snapshot tools and all 38
combined x64 stages.

### 0.11.0 scope review after alpha.6

As of 2026-12-25 all 13 agreed items are implemented. The evidence
above covers six development builds. The [cross-platform check](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha6-windows-snapshots-on-linux)
used the Windows snapshot set on Linux amd64. It passed all 24 opens
across four combinations of MultiFile and Access and six ODBC routes.
Both switches default off. Inactive definitions persist in the named
DSN. Reconnect after a change. An active restriction always wins.

| Item | Delivered behavior | Acceptance evidence |
| --- | --- | --- |
| MF-1 | Connect main and up to ten named files automatically. | Single-file fallback, reconnect and cross-file joins. |
| MF-2 | Windows Files editor with multi-select, alias, path, mode, remove and Test all. | Saved a main RW file and two RO attachments on the laptop and reopened the profile. |
| MF-3 | Check each SQLite open mode. Reject an unexpected RW downgrade. | All four RO/RW pairs, global ReadOnly, unavailable RW, commit and rollback. |
| MF-4 | Require existing, distinct files before exposing the connection. | Missing paths, duplicate identities including links, cleanup and reuse after errors. |
| MF-5 | Report SQLTables and SQLColumns by catalog, including temp. | Namesakes, literal catalog names, patterns in SQLTables, keys, privileges and shadow filtering. |
| MF-6 | Recreate validated read-only TEMP views at connect. Optional ViewsOnly presents a flat table list. | Qualified JOIN and both list modes. Live reads in both CAD clients on alpha.3. |
| MF-7 | Declare types for computed view columns and direct projections of a single managed view. | SQLColumns, SQLDescribeCol and IRD agree on empty, NULL and exact BIGINT 9007199254740993. |
| AC-1 | Combine connection limits and grants in one SQLite authorizer. | Direct, prepared and recompiled SQL, UnicodeSearch, BLOB and cursor operations. |
| AC-2 | Require explicit grants by catalog and table when enabled. Views need source access too. | Same-name tables, denied views and trigger writes, plus rollback. |
| AC-3 | Limit SELECT and UPDATE separately by column. INSERT and DELETE apply to the table. | Filtered metadata, expressions, wildcard refusal, COUNT(*) with SELECT and rolled-back updates. |
| AC-4 | Separate Windows Access switch and editor for rules, effective rights and restrictions. | Retained grants after disabling, edited and removed a column grant, then reconnected. |
| SYNC-1 | Use Online Backup in cis-snapshot, paired with SQLite CLI on Windows and in all ten Linux archives. | Committed WAL, busy retry, cancellation, incomplete inputs and integrity checks. |
| SYNC-2 | Publish verified versions by explicitly switching CURRENT on a local filesystem. | Old readers, new readers, rollback and unchanged pointer after rejecting a damaged image. |

**Boundaries.** ViewsOnly changes discovery. Direct SQL still needs
the appropriate file modes and grants. Further expressions or joins
written by a client use normal SQLite type inference. A snapshot set
can contain different commit times. Resolve CURRENT once per session
and update fixed DSN paths explicitly. Publication has no network
filesystem or power-loss guarantee.

The [SQLite authorizer](https://www.sqlite.org/c3ref/set_authorizer.html)
applies within a connection. Users with file access can open another
connection outside this DSN. Protect files and policy configuration
with OS permissions. A [backup](https://www.sqlite.org/backup.html)
includes the entire source, including data hidden from an ODBC client.
Keep snapshots separate from any filtered export.

AC-5 needs an OS identity and group membership contract. SYNC-3 needs
ownership, key coverage and conflict rules for every writer. Defer both
to separate decisions. Retain the 0.10 target matrix and routine test
selection.

**RC1.** The operator approved 0.11.0-rc.1. Signed commit `c23af91`
changes the version and README only. The [ten Linux packages](tests/DIAGNOSTIC-ACCEPTANCE.md#0110-rc1-linux-packages)
passed the routine matrix. See the [Windows handoff](tests/WINDOWS-ACCEPTANCE.md#windows-0110-rc1-local-build).

**Alpha.6 platform coverage.**
The laptop ran x86 and x64 on Windows x64. Windows ARM64 had static
checks only for alpha.6. Linux glibc amd64 and i386 passed strict
regression with bundled unixODBC. Eight other packages passed express
tests. ARMv7 and RISC-V64 remain experimental under QEMU.

**0.11.0 released.** The [RC1 laptop run](tests/WINDOWS-ACCEPTANCE.md#windows-0110-rc1-laptop-acceptance)
and [release acceptance](tests/WINDOWS-ACCEPTANCE.md#github-release-v0110)
passed both installed Windows client architectures and 38 x64 stages.
The five [CAD scenarios](tests/WINDOWS-ACCEPTANCE.md#live-applications-v0110)
included a two-file join in Capture CIS and Altium. The tested draft
became [Stable 0.11.0](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.11.0)
without rebuilding. All 14 published files matched.

## 0.12.0 · snapshot readers on a named DSN

The first step qualifies the existing 0.11.0 binaries. Run
[test_snapshot_dsn.py](tests/test_snapshot_dsn.py) with synthetic data
on a local filesystem. Keep both catalogs read-only and allow SELECT
only on the join keys and operands. Grant UPDATE on the operands to
test the stronger file restrictions. A closed column and a wildcard
must fail with 42501, and both updates must fail with 25006.

Publish a (11 × 2), then b (13 × 3), then roll back to a. A fresh
connection must keep using the saved paths until both are explicitly
changed. After reconnecting to a, readers held open on a and b must
still return 22 and 39 respectively. Verify both sets and temporary
DSN cleanup. [Windows x64 acceptance](tests/WINDOWS-ACCEPTANCE.md#named-dsn-snapshot-rollback)
passed all eight checks on the installed 0.11.0 release.

On Debian 13 amd64, run `python3 -B cis-fork/tests/test_snapshot_dsn.py "$package"`
with the extracted glibc package. All eight checks passed with the
0.11.0 private manager and system libodbcinst 2.3.12. Directly rewriting
the private INI initially returned 22 after switching to b due to the
[profile cache](packaging/LINUX.md). The test uses SQLWritePrivateProfileString
in the reader process. External edits can still be cached.

The same eight reader checks passed again on Debian amd64 with the
[glibc test.7 package](unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7)
and its private cis5 manager. The read-only and column restrictions
still returned 25006 and 42501 respectively. Both snapshot sets passed
manifest and image verification after rollback.

The driver does not follow CURRENT automatically. Snapshots contain all
columns. OS identity rules and multi-writer synchronization remain separate
decisions.

## 0.12.0 · international ODBC coverage

The [audit and tests](unicode/INTERNATIONAL.md) started with 52 samples
and 26 comparison pairs on 0.11.0. All ten Linux targets with the
private cis5 manager and [native Windows x64 on ACP 932](tests/WINDOWS-ACCEPTANCE.md#native-windows-cp932-results)
passed six routes with 70 samples and 26 pairs. Windows alpha.4 also
includes English and Russian dialogs. The [Capture CIS matrix](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
covers 14 legacy profiles. Direct placement on CP936 remains open.
The [CP65001 driver test](tests/WINDOWS-ACCEPTANCE.md#alpha4-utf-8-and-regression-sequence)
passed on installed alpha.4, including both bitnesses and all 70 active
CHAR samples on x64. Capture rendering is a separate check.

The [native CP1251 regression](tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha4-cp1251-results)
passed all 38 stages. The operator confirmed [English, Russian and Automatic](tests/WINDOWS-ACCEPTANCE.md#native-alpha4-interface-language)
in both Windows tools, including shared preference and persistence.

The [alpha.5 Windows kit](tests/WINDOWS-ACCEPTANCE.md#windows-0120-alpha5-shared-language-catalog)
adds German, Spanish, Japanese and both Chinese scripts to the shared UI
catalog. The [native ACP 1251 upgrade](tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha5-results)
passed 38 stages and all six routes with the expanded 33 pairs. The
operator confirmed language switching in both tools. The screenshots
cover seven languages and Automatic at the tested scale.

The [search audit](unicode/INTERNATIONAL.md#search-across-writing-systems)
adds 12 canonical caseless cases and a replay of 109 Capture filters.
[Alpha.6](unicode/INTERNATIONAL.md#unicode-search-checks-for-alpha6)
adds opt-in NFC for Unicode LIKE, NFKC/NFKD functions, locale-specific
case mappings and explicit system ICU sort keys. Default LIKE and
persistent index semantics stay unchanged. The [native Windows upgrade](tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha6-results)
passed 38 stages, all four forms and the x64 ICU probes.
[Direct Calc SDBC](unicode/INTERNATIONAL.md#direct-calc-sdbc-on-debian)
passed on Debian amd64 with an explicit UTF-8 connection.
The [desktop Excel import](tests/WINDOWS-ACCEPTANCE.md#desktop-excel-import-on-alpha6)
on x64 preserved 67 rows per mode. All three captures passed after the
controller accounted for the field names returned by Excel.

The [Linux test.7 matrix](unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7)
passed on all ten targets with the private cis5 manager. Each passed
33 comparisons, 12 canonical caseless pairs, the filter replay and
four-form normalization. The ICU checks covered both availability on
glibc and the missing-library error on musl. The same amd64 musl
package also passed with ICU 78.3.

The [native alpha.6 UI runs](tests/WINDOWS-ACCEPTANCE.md#native-windows-ui-results-on-alpha6)
passed 48 transitions across the x64 DSN editor and both DBC tools.
Unsaved edits survived at 125% and 150%. Automatic selected English
with a Korean display language. Three of twelve images omitted a status
line and one of those also omitted part of the help text.

### 0.12.0 release candidate readiness

The [native alpha.6 follow-up](tests/WINDOWS-ACCEPTANCE.md#native-windows-labels-and-icu-on-alpha6)
confirmed all 48 label reads and all six images at 150% on Korean
Windows. The x86 and x64 drivers passed all four comparisons with
system ICU 68.2.0.10 and reused the statement. No GUI or driver change
was needed for this check.

**Linux installation fixed in `38ba432`.** At `0058384`, all ten test.7
packages passed driver checks after extraction, but the packaged helper
rejected its own cis5 manager before creating the installation directory.
The [test.8 deployment checks](packaging/LINUX.md#private-deployment-with-cis5)
passed on all ten targets, including upgrade from 0.11.0 and rollback
on both amd64 targets. The strict package regression now runs the shipped
installer. The deployment suite checks refusal of unknown and duplicate
manager declarations.

**Local 0.12.0-rc.1 acceptance.** Signed source `4aa5957` sets the
candidate version. The [full Linux profile](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression)
and private deployment from 0.11.0 passed on all ten targets, including
rollback. The [Windows kit](tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance)
uses scripts from `32bcbf7`. The native alpha.6 upgrade, both installed
clients, 38 x64 stages and GUI and ICU checks passed. The reverse
transition was exercised under Wine.

Before publication, apply the [release checks](#release-checks) to the
selected draft. Check live Capture CIS and Altium DbLib against the
actual release DLL. The [development results](unicode/INTERNATIONAL.md#0120-development-checks)
describe the earlier application tests and their limits.

Keep fluent translation review, native Windows ARM64, macOS,
four-byte SQLWCHAR and untested locale ordering outside the verified
scope. Keep Capture placement and rendering specific to each tested
profile. The CP936 workaround uses P to link an existing symbol.

### Bundled manager history

The Linux cis2 manager addresses UTF-8 statement conversion, invalid
input and completed connection byte counts in the private package.
The strict ANSI probe now runs in the bundled package checks.
Keep the distribution manager as an independent comparison. Preserve
SQL defaults and versioned collation names.

The [cis3 manager](packaging/LINUX.md#character-sets-pooling-and-file-dsns)
extends the connection checks to legacy client codecs, pool reset and
file DSNs. Keep pooling opt-in. Test both A and W with ODBC 3 and 3.8.

The private cis4 manager adds an explicit client encoding for musl and
other environments without the matching locale, complete ISO-2022
prefixes, interactive DSN selection and serialized file DSN replacement.
Use the [runtime tests](tests/test_unixodbc_runtime.py) for these checks.
Qualify third-party UI plug-ins separately.

The cis5 package also handles confirmed empty DSN selection and tests
SAVEFILE warnings. Its installer library checks run privately. The
system installer library remains in place.

## Later work

Consider a separate XP/Vista compatibility build with the pinned SQLite
3.53.4 profile. SQLite 3.54.0 dropped XP. Qualify the threading API,
runtime, installer and clients on each legacy OS before distribution.

Choose subsequent increments independently. Each requires a use case
and an observable acceptance check. The [audit](AUDIT-0.8.0.md) records
the current capabilities and original priorities.

| Candidate | Entry condition and completion check |
| --- | --- |
| Linguistic ordering | Agree on locale-specific ordering, versioning and a cross-client index migration strategy separately from NFC/NFD. |
| Named parameters and optional APIs | Keep positional binding. Revisit only with a client contract. The [optional interfaces](AUDIT-0.3.0.md#optional-interfaces-and-exclusions) and CARRAY need ownership and lifetime rules. Leave DBPAGE disabled. |
| Ports | Select additional Linux and Windows targets individually. For each, verify ABI, packaging, native driver manager, DSNs, connect, read, write, rollback and upgrade on the target. Keep XP and Capture 17.x separate. |

## Release checks

1. Freeze the agreed scope. Record the exact commit, bundled source,
   build version and package digests. Run focused regressions first,
   then the [combined Windows suite](tests/WINDOWS-ACCEPTANCE.md#github-release-v080)
   on one candidate. Verify upgrade, DSN preservation, cleanup, recovery,
   independent file contents and rollback. Keep failures and exceptions visible.
2. Reuse valid results for unchanged bytes. For a changed release DLL,
   verify Capture CIS switching, derivation, BIGINT and Unicode search
   and Altium DbLib browsing on the actual draft. Check external writes
   and rollback separately. Limit claims to the tested workflows.
3. Update compatibility notes and test records. Review remaining risks
   before an RC or release decision. Master integration, release builds,
   tags and publication remain separate decisions. Publish only the
   verified draft assets without rebuilding.
