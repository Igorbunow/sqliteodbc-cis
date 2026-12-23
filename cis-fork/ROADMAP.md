# SQLite ODBC CIS roadmap

**Agreed plan based on the [0.3.0 audit](AUDIT-0.3.0.md), 2026-12-22.**
The supported release target is Windows x64 with bundled SQLite. The
development branch is `development/0.7.0`. The milestones below do not
change the shipped version or set release dates.

| Order | Deliverable | Why now |
| --- | --- | --- |
| 1 · 0.4 | Distinguishable SQLite errors and useful syntax locations | The driver returned native code 19 for six distinct constraint failures. |
| 2 · 0.4 | Reliable affected counts through the ODBC interface | Internal 32-bit arithmetic limited the x64 path. |
| 3 · 0.5 | Consistent SQLite features in the DLL and CLI | The 0.4.0 CLI lacked native SOUNDEX. |
| 4 · 0.5 | FTS5 with predictable catalogs | Search is the highest-priority engine addition. Library pickers must remain usable. |
| 5 · 0.6 | DBSTAT and percentile functions | Measure library space and summarize numeric samples. |
| 6 · 0.6 | R-Tree for ordinary connections | Query rectangular extents and classify existing spatial indexes consistently. |
| 7 · 0.7 | FTS3 and FTS4 compatibility | A mixed SQLite 3.46.1 fixture exposes eight internal tables and fails column discovery with the 0.6 build flags. |
| 8 · Later | Independent engine options, observability, large data and ports | Select by workload and available test platforms. |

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
  authorizer intact. Leave Geopoly, DBPAGE and STAT4 disabled.

Capture CIS and Altium DbLib listed the two ordinary tables and three
virtual tables while hiding all 11 FTS5 and R-Tree shadow tables.

## 0.7 Legacy full-text indexes

Support existing FTS3 and FTS4 data in both bundled engines. Keep the
SQLite version, DSN defaults, ODBC types, explicit shadow table opt-in
and UnicodeSearch restrictions. Leave user schemas and search terms
unchanged. Keep STAT4 and additional tokenizer switches out of this change.

1. **Verified on Windows x64.** The [alpha.1 upgrade and compatibility
   checks](tests/WINDOWS-ACCEPTANCE.md#070-alpha1-legacy-full-text-indexes)
   passed from 0.6.0. The [SQLite 3.46.1 fixture](ODBC_API.md#fts3-and-fts4-in-070-alpha1)
   passed metadata, bound MATCH and transaction checks on all six
   ODBC configurations. The original database stayed unchanged.
2. Run the 33-stage combined regression on the installed candidate.
   Review results before the RC decision. Test Capture CIS and Altium
   table lists with both legacy modules on the actual release draft.

## Later work

Choose subsequent increments independently. Each requires a use case
and an observable acceptance check. The [audit](AUDIT-0.3.0.md) records
the current capabilities and original priorities.

| Candidate | Entry condition and completion check |
| --- | --- |
| STAT4 | Compare ANALYZE, query plans and timings on representative skewed libraries before changing planner defaults. |
| Performance counters | A reproducible slow operation justifies collection. Use opt-in aggregate counters without SQL, paths or parameter values. Measure overhead and preserve reprepare detection. |
| Engine options | Add only requested controls from the [eight proposals](AUDIT-0.3.0.md#data-transfer-engine-controls-and-diagnostics). Check units, bounds, default preservation, persistence, connection overrides, readback and reset before reuse. |
| Incremental BLOB I/O | Demonstrate a memory limit first. Measure peak memory and verify byte equality for eligible rowid reads. Treat fixed-size writes separately, with atomic rollback, cancellation and a safe buffered fallback for unsuitable queries and WITHOUT ROWID. |
| NFC/NFD and linguistic ordering | Require real comparison examples, separately versioned behavior and a cross-client index compatibility plan. |
| Named parameters and optional APIs | Keep positional binding. Revisit only with a client contract. The [optional interfaces](AUDIT-0.3.0.md#optional-interfaces-and-exclusions) and CARRAY need ownership and lifetime rules. Leave DBPAGE disabled. |
| Ports | Windows x86 follows count and ABI checks. Linux amd64 distribution and ARM64 need their own manager and installer tests. Require connect, read, write and rollback per target. Keep XP, Capture 17.x and other architectures separate. |

## Release checks

1. Freeze the agreed scope. Record the exact commit, bundled source,
   build version and package digests. Run focused regressions first,
   then the [combined Windows suite](tests/WINDOWS-ACCEPTANCE.md#github-release-v030)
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
