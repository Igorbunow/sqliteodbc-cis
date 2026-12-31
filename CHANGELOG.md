# Changelog

[Project home](README.md) · [Documentation](docs/README.md) · [Upstream comparison](docs/UPSTREAM.md) · [Release assets](https://github.com/Igorbunow/sqliteodbc-cis/releases)

This is the fork's change history. Use [VERSION](cis-fork/VERSION) to
identify the checkout. Stable tags, release candidates and intermediate
test builds have different scopes. For exact test conditions use the
[acceptance index](cis-fork/tests/README.md). For planned work see the
[roadmap](cis-fork/ROADMAP.md).

[Development](#unreleased) · [0.13.0](#0130) · [0.13.0 RC1](#0130-rc1) · [0.12.0](#0120) · [Candidate history](#0120-rc3) · [Stable milestones](#stable-milestones) ·
[Detailed record](#detailed-development-record)

## Unreleased

### 0.14.0 Alpha.4 catalog consistency

- [Compare cached and uncached catalogs](cis-fork/tests/README.md#catalog-consistency)
  across schema changes, restricted columns and attached databases.
  The Windows test can run against the verified installation without an upgrade.
- [Local and SMB measurements](cis-fork/tests/ODBC-ACCEPTANCE.md#alpha4-catalog-consistency)
  now separate the first scan of each connection from repeated scans.
  MetadataCache still defaults to Off.

### 0.14.0 Alpha.3 numeric writes

- The [portable regression](cis-fork/tests/README.md#numeric-writes)
  checks grouped input, rollback and correction, independent SQLite
  storage, numeric boundaries and diagnostic positions without CAD.
- [Private unixODBC cis7](cis-fork/tools/unixodbc/README.md#integer-diagnostic-fields)
  preserves the full integer values of diagnostic row, column and native
  error fields on the ANSI path to a Unicode driver. Linux deployment
  accepts earlier private manager revisions.

### 0.14.0 Alpha.2 diagnostics

- The [optional ODBC capability comparison](docs/TROUBLESHOOTING.md#compare-the-manager-and-driver)
  separates advertised functions from actual cancellation, identifier
  lengths and diagnostic fields. Direct driver calls require explicit
  selection. The Windows test kit can run it on the installed candidate.
  This stage changes the probe and tests only.

### 0.14.0 Alpha.1

- SQLGetInfo reports zero for the unknown table, column and general
  identifier bounds. Clients that used 255 for allocation should follow
  the [length and retry procedure](cis-fork/ODBC_API.md#identifier-lengths).
  The SQLite file format and the version compatibility option are unchanged.
- The private [unixODBC cis6](cis-fork/tools/unixodbc/README.md) manager
  measures ANSI column names and labels in the application encoding,
  including length-only and truncated reads. Use the deployment helper
  from the new package when switching between manager revisions.
- The [identifier test](cis-fork/tests/README.md#identifier-length-checks)
  compares direct and managed calls. A verified Windows pair can run
  it before and after an upgrade without changing a DSN.

## 0.13.0

### Upgrading

- The packaged driver reports `00.13.0000` for `SQL_DRIVER_VER`.
  If a client requires `0.99991`, set `LegacyDriverVer=1` for that
  connection or DSN. Use [the two identification functions](cis-fork/ODBC_API.md#identify-a-loaded-driver)
  to see the full package version and source revision in either mode.
- Existing SQLite files and DSNs need no conversion. Review the
  [platform table](docs/PLATFORMS.md) before selecting a package.
  The regular packages use SQLite 3.55.0. Experimental XP and 98/2000
  builds use SQLite 3.53.4. macOS Universal 2 remains experimental.

### Driver and tools

- [Metadata settings](docs/SETTINGS.md#metadata) control schema refresh,
  discovery of internal objects and caching on each connection.
  Defaults are `SchemaRefresh=Prepare`, `CatalogObjects=Filtered` and
  `MetadataCache=Off`. Catalog visibility does not grant write access.
- The [Windows dialogs](docs/WINDOWS-GUI.md#metadata) include a Metadata
  page, a connection string preview and additional compatibility presets.
  The [Windows SQLite shell](docs/WINDOWS-CONSOLE.md) handles console colors
  and interactive prompts across CMD and PowerShell.
- The [ODBC probe](docs/TROUBLESHOOTING.md#prepare-an-issue-attachment)
  tests a disposable connection and prepares an optional local diagnostic
  archive. Review the report before sharing it.

### Examples and verification

- Start with the [examples catalog](examples/README.md), [manual CAD
  setup](docs/CAD.md) or the [driver settings matrix](docs/SETTINGS.md).
  The guides distinguish tested platforms from examples awaiting validation.
- The [Windows acceptance tools](cis-fork/tests/WINDOWS-TRANSITIONS.md)
  verify the package pair, installation inventory and recovery inputs.
  See [RC1 results](cis-fork/ROADMAP.md#rc1-github-test) for platform
  coverage and the [Windows comparison](cis-fork/tests/WINDOWS-ACCEPTANCE.md#rc1-github-binaries-on-windows)
  for the Wine ANSI catalog limitation.

## 0.13.0-rc.1

This candidate starts qualification of the changes since 0.12.0. It
keeps the Alpha.8 driver behavior. Use the [platform table](docs/PLATFORMS.md)
to select a package. Windows 98/2000, XP and macOS remain experimental.

- Clients now see `00.13.0000` in SQL_DRIVER_VER. For clients requiring
  the previous value, set [LegacyDriverVer](docs/SETTINGS.md) to `1`.
  Use `cis_driver_version()` for the full version including the RC suffix.
- Keep existing DSNs and database files. Review the [metadata controls](docs/SETTINGS.md#metadata)
  before changing catalog visibility, refresh behavior or caching.
- The [Windows console](docs/WINDOWS-CONSOLE.md) handles color and
  interactive prompts. The [ODBC probe](docs/TROUBLESHOOTING.md#prepare-an-issue-attachment)
  can produce a local report for review before sharing.
- Expand the [examples catalog](examples/README.md) with language,
  desktop CAD, industrial collection and archive examples. Each guide
  identifies the environments that still need testing.
- Record [local and SMB metadata measurements](cis-fork/tests/ODBC-ACCEPTANCE.md#alpha9-local-and-smb-metadata)
  and [installed x86/x64 checks](cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha10-installed-windows-clients).
  Metadata caching remains opt-in.
- Check [release inputs and recovery installers](cis-fork/tests/WINDOWS-TRANSITIONS.md#signed-release-inputs)
  for Windows transitions. Use the same verified candidate to launch
  [Capture CIS and read-only Altium checks](cis-fork/tests/WINDOWS-TRANSITIONS.md#live-cad-checks).

## 0.13.0-alpha.8

- Add [per-connection metadata controls](docs/SETTINGS.md#metadata).
  Existing DSNs keep their behavior. Replaying a completed named connection
  picks up later edits to inherited metadata options.
- Add Metadata and Connection string to the [Windows dialogs](docs/WINDOWS-GUI.md#metadata),
  align NFC with Unicode search and add a confirmed Network database preset.
- Exercise peer DDL, cache reuse, rollback, access rules, cursor protection
  and the Windows dialogs on disposable data.

## 0.13.0-alpha.7

- Add a [Windows catalog comparison](cis-fork/tests/README.md#windows-catalog-comparison)
  for six ODBC metadata functions. It distinguishes direct Unicode, manager
  Unicode, unsuffixed ANSI and explicitly suffixed A calls, including an
  omitted catalog or schema. The driver and system managers are unchanged.

## 0.13.0-alpha.6

- Simplify [bug and compatibility reports](CONTRIBUTING.md#report-a-problem).
  The [ODBC probe](docs/TROUBLESHOOTING.md#prepare-an-issue-attachment)
  can save an optional local ZIP containing its filtered JSON and a short
  summary, including on connection failure. Sharing is manual. Existing
  probe commands keep their JSON output. The driver is unchanged.

## 0.13.0-alpha.5

- Add a [standalone descriptor reproducer and proposed Wine fix](cis-fork/tests/wine-ard/README.md),
  a Wine regression test and an independent Windows control using DuckDB.
  The [18-case comparison](cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha5-independent-descriptor-checks)
  passed on the privately patched Wine modules. Shipping drivers and
  system managers are unchanged.

## 0.13.0-alpha.4

- Add an [isolated Windows manager comparison](cis-fork/tests/README.md#windows-manager-comparison)
  for x86 and x64. It checks driver version calls, shared row descriptor
  restoration and statement reuse against an existing installation.
  Timeouts and child failures remain visible in the report. The
  [first results](cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha4-manager-comparison)
  use the accepted Alpha.3 drivers. No driver behavior changed.

## 0.13.0-alpha.3

- Prepare Windows qualification from two clean combined packages and
  their trial installations. A pinned manifest replaces per-build edits
  to the launcher. Verify the scripts, fixtures, selected components and
  both installers before switching versions.
- Check upgrade, rollback and return to the candidate with one disposable
  User DSN and database. Retain separate recovery and runtime-only paths.

- [Check Linux packages](cis-fork/packaging/LINUX.md#diagnose-a-missing-loader)
  against the client and CLI loader before installation. A mismatch
  reports the expected archive for the client architecture and C library.
- Read [Windows keyboard input](docs/WINDOWS-CONSOLE.md#two-prompts-on-one-line)
  directly from the console to avoid a second prompt after Enter with
  MinGW/MSVCRT. The Windows patch applies to the staged current CLI.
- The interactive Windows installer shows application names and PIDs
  for [busy files](docs/TROUBLESHOOTING.md#find-a-windows-lock) when
  Windows supplies them. Folder locks include instructions for finding
  open terminals. Access denial has a separate message.
- Windows upgrade checks recognize snapshot tools in both package manifests.
  An already elevated test session continues with a warning.

## 0.13.0-alpha.2

- The current [Windows shell](docs/WINDOWS-CONSOLE.md) negotiates VT
  for built-in colors and falls back to plain prompts. Windows builds
  verify a [versioned patch series](docs/BUILDING.md#windows-cli-patch-series)
  without changing vendored files or legacy shells.
- Add a [DSN-free diagnostic](docs/TROUBLESHOOTING.md#check-a-connection-without-a-dsn)
  with a filtered JSON report, optional build check and disposable file
  test for catalogs, Unicode, exact integers and transactions.

## 0.13.0-alpha.1

- **Compatibility change.** Packaged drivers now return `00.13.0000` for
  SQL_DRIVER_VER in this series at patch level zero. Clients requiring
  `0.99991` can select `LegacyDriverVer=1` per DSN or connection, including
  the Advanced page in both Windows dialogs. Existing profiles are left intact.
- [Identify the loaded driver](cis-fork/ODBC_API.md#identify-a-loaded-driver)
  with `cis_driver_version()` and `cis_driver_revision()` independently of
  the compatibility setting. The SQLite engine and ODBC interface versions
  keep their own meanings.
- Added [manual Capture and DbLib examples](docs/CAD.md) and a
  [settings matrix](docs/SETTINGS.md) covering configuration methods,
  defaults and use cases.

## 0.12.0

This version expands international text support and adds packages for
more client environments. Existing databases keep their file format
and the existing comparison names keep their semantics.

- **Windows** uses SQLite 3.55.0 in the combined x86, x64 and ARM64
  package. DSN and DBC dialogs share a per-user language setting with
  seven translations and automatic selection. For ANSI data conversion
  with `OEMCP=1`, opt into `StrictOEMCP=1` to report lossy conversion as
  SQLSTATE 22018. The default remains compatible. Use wide bindings
  for mixed scripts.
- **Linux** includes SQLite 3.55.0 and private unixODBC 2.3.12-cis5.
  Updates cover character conversion, pooling, dialog cancellation,
  file DSNs and concurrent SAVEFILE writes. The [deployment helper](cis-fork/packaging/LINUX.md#private-installation-and-rollback)
  keeps installation and rollback in a private prefix.
- **Unicode and applications** gain additional [normalization and search options](cis-fork/unicode/README.md),
  [selective Capture tests](cis-fork/tests/CAPTURE-TESTS.md) and
  [reversible font trials](cis-fork/CAPTURE-LOCALES.md). Review the
  [Capture matrix](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
  for client-specific limits, including CP936 placement.
- **Experimental downloads** include one Universal 2 ZIP for macOS 14+
  on Intel and Apple Silicon, a separate XP ZIP and installer, and an
  x86 ZIP with Windows 98 and 2000 profiles. Older Windows profiles
  embed SQLite 3.53.4. Linux ARMv7 and RV64GC remain experimental.
  See [platform coverage and feedback](docs/PLATFORMS.md#try-an-experimental-package).

Before upgrading, keep a working installer or private Linux prefix,
back up your files and close clients. Review the [Windows upgrade steps](cis-fork/README.md#combined-windows-installer)
and the [shared descriptor lifetime rule](cis-fork/COMPATIBILITY.md#windows-shared-ard-lifetime).
The regular Windows test certificate is self-signed. Verify downloads
against the [release manifest and GitHub attestation](docs/BUILDING.md#verify-a-release-download).

## 0.12.0-rc.3

* Included the experimental XP installer and ZIP and the 98/2000 ZIP
  in the shared checksums and GitHub attestations alongside macOS Universal 2.
  See [package selection and feedback](docs/PLATFORMS.md#try-an-experimental-package).
* Added an experimental [Windows 98 and 2000 x86 ZIP](cis-fork/packaging/WINDOWS-LEGACY.md)
  with two separate profiles from shared sources. Both use SQLite
  3.53.4, have their own ODBC registration and include an offline probe.
* Added a [clean Debian build and Actions workflow](docs/LOCAL-BUILDS.md#experimental-windows-98-and-2000-build),
  static and Wine tests, and a [comparison of package capabilities](docs/PLATFORMS.md#compare-packages).
  The ordinary Windows, XP, Linux and macOS packages keep their own settings.

## 0.12.0-rc.2

**Local release candidate.** The [native Windows upgrade](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-windows-rc2-results)
and [ten Linux targets](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc2-full-regression)
passed with the documented limits. Live CAD checks remain open.
The experimental XP files are separate test artifacts.

- Added an [experimental XP build](docs/LOCAL-BUILDS.md#experimental-windows-xp-build)
  with SQLite 3.53.4, an x86/x64 ZIP, an isolated installer, both DBC
  tools, SQLite CLI, cis-snapshot and a portable driver probe.
- Shared the Windows build steps and UTF-16 conversion. The XP target
  validates surrogate pairs explicitly and reports polling without
  callback notification. Ordinary Windows retains SQLite 3.55.0 and
  notification support.
- Added [RC2 upgrade and rollback checks](cis-fork/tests/WINDOWS-ACCEPTANCE.md#rc2-upgrade-and-recovery)
  and [XP installer tests](docs/LOCAL-BUILDS.md#xp-installer-and-utilities-under-wine).
- Added an [experimental macOS Universal 2 ZIP](cis-fork/packaging/MACOS.md)
  for Intel and Apple Silicon, built on Debian with static verification.
  The ZIP joins the release manifest, checksums and attestation list.
  The native Intel test runs separately. Apple Silicon needs native testing.
- Documented [local builds and emulation](docs/LOCAL-BUILDS.md) and added
  an isolated launcher for the Windows ARM64 Wine probe.
- Corrected the source branch used by the publication helper. The offline
  plan and the live path now use the same version series.
- Reorganized the guides and acceptance evidence, made packaged links
  revision-aware and added checks for navigation and reusable commands.
- Extended the Capture runner and documented the Korean searches and
  Japanese tooltip trial, including rollback.

## 0.12.0-rc.1

**Release candidate.** These notes describe the development line.
A test in this tree does not mean that a release asset has been published.

- **Text transport.** Windows `StrictOEMCP` can reject lossy ANSI data
  conversion with 22018. The compatibility default stays off. Truncation
  checks include multibyte boundaries. Prefer wide data for mixed scripts.
- **Search.** Optional NFC for read-only LIKE, compatibility normalization,
  locale-aware case functions and optional ICU sort keys complement the
  versioned Unicode functions. Existing comparison names retain their
  semantics. Check [Unicode interoperability](cis-fork/unicode/README.md)
  before adding persistent schema dependencies.
- **Windows tools.** DSN and DBC dialogs share a per-user language choice
  with Automatic and English fallback. Custom preserves inactive read-only
  overrides. Review saved settings before enabling their prerequisites.
- **Linux packaging.** The private unixODBC 2.3.12-cis5 line addresses
  statement conversion, character set selection, interactive cancellation,
  connection reuse, file DSNs and serialized SAVEFILE writes. Use the
  deployment helper shipped with the selected package. The system manager
  and installer library remain separate.
- **Readers and acceptance.** Named-DSN snapshot reader tests, international
  datasets, application checks, selective Capture catalog tests and
  reversible font trials extend the verification tools. The Japanese
  `tips` profile now covers seven mappings. Older four-entry journals
  remain recoverable. These font trials require explicit operator action.

[Linux RC results](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression) ·
[Windows RC results](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance) ·
[Capture evidence](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)

## Stable milestones

| Version | Main changes | Upgrade consideration |
| --- | --- | --- |
| 0.11.0 | Multi-file DSNs, per-file modes, typed TEMP views, table and column grants, snapshot publisher | Access is opt-in. A whole-file snapshot includes data hidden by grants. |
| 0.10.0 | Ten Linux architecture/libc targets and combined Windows architecture selection | Match CPU, process bitness and libc. ARMv7 and RV64GC are experimental. |
| 0.9.0 | Unicode byte-limit fixes and Linux ARM64 packaging | Verify client encoding and engine limits. |
| 0.8.0 | Linux amd64 packages, private deployment and Windows x86 alongside x64 | Keep installation prefixes and registrations distinct. |
| 0.7.0 | FTS3/4, STAT4, metrics, engine controls, NFC/NFD and incremental BLOB operations | Streaming and engine settings have explicit eligibility rules. |
| 0.6.0 | DBSTAT, percentile functions and R-Tree | Use ordinary connections for spatial tables. |
| 0.5.0 | Bundled engine parity, virtual-table metadata and FTS5 | Check modules on every client sharing an index. |
| 0.4.0 | SQLite extended diagnostic codes, SQL offsets and wider affected counts | Check SQLSTATE and numeric codes instead of matching entire messages. |
| 0.3.0 | Transaction safeguards, parameter validation, timestamps and deferred input | Keep `NoTXN=0` for manual commit. Review scale and width errors. |
| 0.2.0 | Expanded ODBC API, cursors, batches, descriptors, async paths and client profiles | Upgrade before relying on rollback with transaction overrides. |

The initial fork and its early release candidates grew out of Windows
metadata and code-page handling. The [original ChangeLog](sqliteodbc-0.99991/ChangeLog)
belongs to the upstream driver.

## Detailed development record

The following historical entries preserve the terminology, build numbers,
observations and open questions of their time. Later results can supersede
them. Use the [current guides](docs/README.md) for installation and defaults.

- [Platform, engine and international milestones](#04-diagnostics-and-row-counts)
- [Windows driver milestones](#selected-changes-by-version)
- [Compatibility changes by alpha](#alpha19-synchronous-cancellation)
- [Historical API measurements](cis-fork/tests/ODBC-ACCEPTANCE.md)

<details>
<summary>Engine and API milestones</summary>

## 0.4 Diagnostics and row counts

### 1. Preserve the SQLite failure

**Verified on the current laptop.** The [0.4.0-alpha.1 checks](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#040-alpha1-diagnostic-checks)
passed on the installed Windows x64 driver. Keep the known manager
differences separate and proceed to affected counts.

1. Capture the extended code, message and available offset immediately
   on the failing connection, before cleanup or another SQLite call can
   change them. Keep primary result comparisons for control flow.
   Cover prepare, execution, streaming fetch, deferred input, parameter
   arrays, positioned and bulk writes, connection setup and commit.
2. Preserve the first record's NativeError by default. The [deferred
   array test](cis-fork/tests/test_windows_arrays.py#L149) requires exactly 19.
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

**Verified on the current laptop.** The [alpha.2 focused checks](cis-fork/tests/WINDOWS-RELEASES.md#040-alpha2-affected-counts)
passed. Keep the 0.4 scope at SQLite diagnostics and affected counts.
The [combined regression](cis-fork/tests/WINDOWS-RELEASES.md#combined-regression-on-the-installed-alpha2)
passed on the same installed DLL. The known manager ANSI diagnostic
length differences were unchanged. The [RC1 upgrade and combined suite](cis-fork/tests/WINDOWS-RELEASES.md#040-rc1-upgrade-and-combined-regression)
passed. The [published 0.4.0 package](cis-fork/tests/WINDOWS-RELEASES.md#github-release-v040)
passed the upgrade from RC1, the combined suite and live Capture CIS
and Altium checks. Next, align the DLL and CLI features for 0.5.

**Count contract.** Use the existing unknown value -1 when a direct
count is indeterminate or a nonnegative sum exceeds signed SQLLEN.
Unknown stays unknown through later sets of that result. Never retry
a successful write to recover a count. A new result starts a new count.

1. Start from the [counter review](cis-fork/AUDIT-0.3.0.md#counter-review).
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
[alpha.369 controls](cis-fork/tests/ODBC-ACCEPTANCE.md#affected-rows-on-alpha369).

### Existing Windows issues

Continue on the current laptop. Keep the following checks separate from
the proposed driver fixes.

- The [matched sweep](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#windows-manager-diagnostic-boundaries-on-030)
  still fails on 12 of 12 failed-connection messages at one capacity.
  All 12 statement controls and 24 full retries passed. Keep this
  failure distinct from the known ANSI length differences. Do not
  broaden the exception list.
- Keep [explicit descriptor detach](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#explicit-descriptor-recovery-on-030).
  Implicit shared ARD release can fault on reuse. Retest it only in an
  isolated process. Keep pooling disabled by default.
- When a second Windows build is available, repeat those comparisons,
  pool reset and cancellation with matched inputs and record manager
  and DLL versions. Require evidence in the driver path before changing
  behavior. Follow the [second-station plan](cis-fork/tests/ODBC-ACCEPTANCE.md#follow-up-on-a-second-station-and-application-coverage).
- Retain the manager-owned inventory results, clean pool reuse and
  [.NET timestamp retry](cis-fork/tests/WINDOWS-RELEASES.md#net-timestamp-retry-on-030)
  as controls. No new exports or relaxed timestamp checks follow from them.

## 0.5 Engine features and search

### 3. Align the packaged engines

The [0.4.0 Windows comparison](cis-fork/tests/WINDOWS-RELEASES.md#040-engine-baseline)
confirmed that only the DLL included SQLite soundex. In 0.5.0-alpha.1
the DLL, packaged CLI and native CLI test use a [shared feature file](cis-fork/packaging/sqlite-features.rsp).
Shell initialization and DLL integration flags stay separate. The
SQLite source pin remains 3.55.0. The [alpha.1 upgrade](cis-fork/tests/WINDOWS-RELEASES.md#050-alpha1-engine-parity)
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
   [ExactShadowTables](cis-fork/ODBC_API.md#virtual-tables-and-exact-shadow-metadata)
   allows exact-name inspection for tools. The DSN and connection
   checkbox defaults to off. Patterns remain filtered in either mode.
2. Use table_list where available. Preserve the older SQLite fallback.
   Avoid suffix guessing. A real user table named Parts_data must survive.
   Check SQLTables, SQLColumns, keys, statistics, privileges and cursor
   editability for main, TEMP and attached schemas, name collisions,
   CatalogMode, metadata identifiers, patterns and generated columns.
   Preserve hidden-column handling. Never infer a writable key from a
   shadow object or a partial unique index.
   [Alpha.2 passed on Windows](cis-fork/tests/WINDOWS-RELEASES.md#050-alpha2-virtual-catalogs)
   with FTS5 in both test binaries, including both DSN checkbox states.
3. Alpha.3 adds [bound MATCH checks](cis-fork/ODBC_API.md#fts5-search)
   for SQLDescribeParam, rank, phrases, prefixes, column filters, NEAR,
   trigram, Cyrillic, Ё/ё, mixed alphabets and part numbers. Compare
   unicode61 with explicit CIS Unicode functions. The preview now permits
   the catalog and FTS5 reads required by these checks.
   [Windows alpha.3 passed](cis-fork/tests/WINDOWS-RELEASES.md#050-alpha3-fts5-search)
   both connection routes, read-only restrictions and 162 bound queries.
4. The [index maintenance and portability suite](cis-fork/ODBC_API.md#fts5-index-maintenance-and-portability)
   passed on Debian with 18 rollbacks and 18 commits, peer visibility,
   CLI reopen and integrity checks. The native CLI built with the alpha.1
   flags read ordinary rows on a copy and rejected both FTS5 lookups.
   The [Windows alpha.3 probe](cis-fork/tests/WINDOWS-RELEASES.md#050-alpha3-combined-regression)
   confirmed the same results with the pinned alpha.1 CLI. The combined
   run then exposed stale schema handling during a concurrent rename.
   [Windows alpha.4](cis-fork/tests/WINDOWS-RELEASES.md#050-alpha4-combined-regression)
   passed all 42 recovery cases and all 30 combined stages, including
   index maintenance.

[RC1](cis-fork/tests/WINDOWS-RELEASES.md#050-rc1-combined-regression) retained
the alpha.4 driver code and passed the upgrade and all 30 stages.
The [published 0.5.0 package](cis-fork/tests/WINDOWS-RELEASES.md#github-release-v050)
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
distributions. The [statistics checks](cis-fork/ODBC_API.md#dbstat-and-percentiles)
cover page totals, free space, overflow, aggregate and window results,
NULLs, binding reuse, invalid input and unchanged files. The
[Windows upgrade from 0.5.0](cis-fork/tests/WINDOWS-RELEASES.md#060-alpha1-statistics)
passed on the current laptop with both engine inventories verified.

### 6. Spatial queries in alpha.2

The [spatial suite](cis-fork/ODBC_API.md#spatial-indexes) passed
on Debian and on [Windows x64](cis-fork/tests/WINDOWS-RELEASES.md#060-alpha2-spatial-queries)
after upgrading from alpha.1. All 32 stages of `--combined` passed on the same
installation. [RC1](cis-fork/tests/WINDOWS-RELEASES.md#060-rc1-combined-regression)
passed the same suite after upgrading from alpha.2.
The [published 0.6.0 package](cis-fork/tests/WINDOWS-RELEASES.md#github-release-v060)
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

For the final state see the [0.7.0 audit](cis-fork/AUDIT-0.7.0.md#original-priorities).
The table below records the starting point at alpha.1.

The operator expanded this release before RC on 2026-12-23. The baseline
is `1b4acbf` with bundled SQLite 3.55.0. This inventory checks the P1 and
P2 items in `AUDIT_0.2.0-alpha.303.md` (sections 2–6 and 8) against the current
driver, shared flags, Unicode module and
[Windows results](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha1-combined-regression).
Keep the [0.3.0 assessment](cis-fork/AUDIT-0.3.0.md) as historical evidence.

| Audit item | Verified status at alpha.1 | Remaining work for 0.7 |
| --- | --- | --- |
| Extended SQLite errors | 0.4 captures the extended code in the message, keeping the primary NativeError for compatibility. | Keep the six constraint distinctions, retry checks and documented manager differences. |
| Syntax position | 0.4 reports SQLite's UTF-8 byte offset when available. The multibyte FROM case still reports 13. | Preserve the translated SQL and missing-offset rules. |
| Affected counts | 0.4 uses changes64, total_changes64 and checked SQLLEN accumulation on x64. Buffered row allocation and indices still have their own bounds. | Retain unknown counts, arrays, bulk, diagnostics and cancellation tests. |
| Partial and expression indexes | alpha.351 added FILTER_CONDITION, expression text and direction. Direct and manager ODBC 2/3 still pass. | Keep partial keys out of generated updates. |
| DLL and CLI | 0.5 introduced [shared flags](cis-fork/packaging/sqlite-features.rsp) and [runtime comparison](cis-fork/tests/test_engine_features.py). All 47 options match in alpha.1. | Check both inventories on every feature change. |
| FTS5 | Shipped in 0.5. Search, virtual catalogs and transaction tests passed again. | Retain search and index lifecycle checks. |
| Virtual and shadow metadata | 0.5 hides shadow objects from patterns, with explicit exact-name opt-in. ANALYZE exposes two ordinary SQLite statistics tables outside this policy. | Cover sqlite_stat1 and sqlite_stat4 in alpha.2. |
| DBSTAT and percentiles | Shipped in 0.6. Page accounting, window aggregates, NULL and error cases still pass. | Retain the existing tests. |
| R-Tree | Shipped in 0.6 for ordinary connections, including read-only access. The UnicodeSearch authorizer still restricts it. | Keep both spatial modules and the preview restriction. |
| FTS3 and FTS4 | [Alpha.1](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha1-legacy-full-text-indexes) passed all six ODBC configurations on a synthetic SQLite 3.46.1 database. | Retain this fixture. No additional historical datasets, migration or tokenizer changes. |
| STAT4 | Disabled in alpha.1. DBSTAT reports space usage and cannot replace planner samples. | Alpha.2 below. |
| Performance diagnostics | Optional TraceFile uses profile/trace callbacks and can contain SQL. Statement status is consumed for reprepare detection. | Add independent, opt-in metrics. |
| SQLite Engine | Some settings are accessible through SQL. Current limit calls read values. None of the eight proposed keys has a DSN round trip. | Add all eight controls. |
| NFC and NFD | Unicode 16 case folding, conversion and LIKE exist. Composed and decomposed forms of é and ё still compare unequal. | Add explicit normalization in both engines. |
| Incremental BLOB I/O | SQLGetData and SQLPutData support chunks. Driver code still materializes values and has no sqlite3_blob_* path. | Implement reads and fixed-length writes separately. |

### Alpha.1 completed

Upgrade from 0.6.0 and all 33 regression stages passed on the installed
Windows x64 build. Keep the [compatibility fixture](cis-fork/ODBC_API.md#fts3-and-fts4)
and the existing 3.46.1 checks. The release stays in development until
the following increments pass. Portability checks start now. Additional release targets follow later.

### Alpha.2 planner statistics

Enable STAT4 in both engines. The [comparison and regression](cis-fork/ODBC_API.md#stat4)
cover skewed values, plans, repeated bindings and the cost of ANALYZE.
Verify rollback and commit on disposable copies and visibility through
the other engine. Never analyze user databases on connect or upgrade.
Hide the two planner tables in listings and verify exact opt-in, direct
reads and cursor protection. The [Windows upgrade from alpha.1](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha2-planner-statistics)
passed both stages, all six ODBC configurations and independent checks
on 14 databases.

### Alpha.3 performance diagnostics

Alpha.3 adds [query metrics](cis-fork/ODBC_API.md#query-metrics)
in the GUI, DSN and connection string. Collection defaults to off.
Each connection writes a separate numeric CSV in the temporary folder
or a folder selected by the user. TraceFile stays independent. Debian
passed all six ODBC configurations, including STAT4 reprepare counts.
The [Windows upgrade from alpha.2](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha3-query-metrics)
passed all three stages. Independent checks covered 16 databases and
74 records across 12 CSV files.

### Alpha.4 SQLite Engine settings

Alpha.4 adds the [eight settings](cis-fork/README.md#sqlite-engine-settings)
to a SQLite Engine tab, DSNs and connection strings. Empty fields leave
SQLite defaults in effect. The [ODBC checks](cis-fork/ODBC_API.md#sqlite-engine-settings)
passed on Debian, including validation, effective values, encoded row
limits, selective overrides, replay, read-only, reconnect and pool reset.
JournalMode and SyncPragma retain their existing behavior. The
[Windows upgrade from alpha.3](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha4-sqlite-engine-settings)
passed all four `--settings` stages. Independent checks covered 17
databases and 74 records in 12 CSV files.

### Alpha.5 Unicode normalization

The driver and CLI now share [explicit NFC and NFD](cis-fork/ODBC_API.md#unicode-normalization)
with pinned Unicode 16.0 data. Existing comparisons, indexes, LIKE, case
conversion, FTS tokenization and stored values retain their behavior.
The CLI and six Debian ODBC configurations passed 19,965 conformance
vectors each. Native and emulated Linux probes also passed on both
pointer sizes. Windows x86 coverage remains compile-only for the driver.

The [Windows x64 upgrade from alpha.4](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha5-unicode-normalization)
passed all five `--normalization` stages. Independent checks covered
18 databases and 74 records. Track the existing case conversion boundary
at MaxValueLength separately. Linguistic sorting remains outside this release.

### Alpha.6 incremental BLOB reads

The GUI, DSN and connection string now support `IncrementalBlob`, off by
default. [Read eligibility and evidence](cis-fork/ODBC_API.md#incremental-blob-reads)
cover single-column forward-only rowid lookups, the original buffered
path and lock lifetime. Six Debian ODBC configurations passed. A 16 MiB
plus three byte read reduced the process peak from 93,108 to 34,464 KiB
in one direct W run with matching hashes. The portable tests cover
cancellation inside a read, cleanup and retry on both pointer sizes.

[Windows x64 acceptance](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha6-incremental-blob-reads)
passed all six stages after upgrading from alpha.5. All 21 databases and
41 transferred files passed verification. The read peak fell from
91,684 to 26,688 KiB with matching bytes.

### Alpha.7 incremental BLOB writes

[Fixed-size writes](cis-fork/ODBC_API.md#incremental-blob-writes) use the same
explicit setting plus StrictDataLength. Buffering remains available for
length hints, unknown sizes, indexed or constrained targets, triggers
and ambiguous SQL. Simple rowid INSERT and UPDATE operations stream to
a writable SQLite handle under a savepoint. Never retry a stepped write.

Six Debian configurations passed. The process peak for 16 MiB plus
three bytes fell from 59,984 to 28,708 KiB with matching hashes.
Peer visibility, busy at write and release, short and excess input,
cancellation, statement drop, explicit commit and rollback passed.
The portable probe now covers cancellation during both reads and writes.

[Windows x64 acceptance](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha7-incremental-blob-writes)
passed all seven stages after upgrading from alpha.6 to `18a3e04`.
All 24 databases passed integrity and foreign key checks. For identical
16,777,219-byte transfers, streaming reduced the measured Windows
process peak by 70.5% on reads and 55.0% on writes.

### 0.7.0-rc.1

[Both combined runs](cis-fork/tests/WINDOWS-RELEASES.md#070-alpha7-combined-regression)
passed all 38 stages on the installed alpha.7 build. Each run included
504 client groups and 42 recovery cases. All 435 databases per run passed
integrity and foreign key checks. The existing manager ANSI diagnostic
field-length exceptions were unchanged.

RC1 retains the driver, engine, packaging scripts and tests from
`18a3e04`. The [RC1 upgrade and combined regression](cis-fork/tests/WINDOWS-RELEASES.md#070-rc1-combined-regression)
passed all 38 stages and 435 database checks.

### 0.7.0 stable

The [published Windows x64 package](cis-fork/tests/WINDOWS-RELEASES.md#github-release-v070)
passed the RC1 upgrade, all 38 stages, Capture CIS switch, BIGINT,
Derive, Unicode search and Altium DbLib tests. Both pickers showed
the seven expected tables including FTS3 and FTS4 after ANALYZE.
The SQLite 3.46.1 fixture remains unchanged.

### Portability checks during 0.7

Windows x64 was the 0.7 release target. Repeat the [driver checks](cis-fork/tests/test_portable_driver.py)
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

</details>

<details>
<summary>Platform work and Unicode</summary>

## 0.8 Platform work

**Agreed scope, 2026-12-23.** Add Linux amd64 with unixODBC first,
then a Windows x86 driver alongside Windows x64. Keep the x64 release
supported. The [0.7.0 audit](cis-fork/AUDIT-0.7.0.md) identifies the remaining
compatibility issues. The sequence below proposes acceptance criteria
for each step. An architecture is supported only after its own runtime
and package checks pass.

### Baseline

[Direct ABI and data transfer checks](cis-fork/tests/test_portable_driver.py)
passed on both SQLLEN sizes. The [library checks](cis-fork/tests/test_port_libraries.py)
passed against the 0.7 sources with the verified bundled amalgamation.
Linux amd64 passed 12 unixODBC connections. The x86 DLL linked and
exposed ConfigDSN and all 80 expected ODBC names. This baseline covered
only compilation and exports on Windows x86. Tests use disposable
libraries and private profiles.
See [commands and results](cis-fork/AUDIT-0.7.0.md#platform-evidence).

### 1. Linux amd64

**0.8.0-alpha.1 local package.** The [offline build](docs/BUILDING.md#linux-amd64-test-build)
and [relocation test](cis-fork/tests/test_linux_package.py) passed on Debian 13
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

**0.8.0-alpha.2 Linux behavior.** The [preview tests](cis-fork/tests/test_linux_preview.py)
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

The [regression command](docs/BUILDING.md#linux-amd64-test-build) ran on
Debian 13 with unixODBC 2.3.12 and again with private 2.3.11 libraries.
For each run, 14 of 15 suites passed, including eight pyodbc 5.5.0
configurations, parameter arrays, transaction checks, metrics and BLOB
recovery. Temporary profiles covered FTS3/4/5, normalization, engine
limits and the existing R-Tree restriction in preview. A separate CLI
check of all 68 retained database files per run returned integrity ok,
no foreign key violations and unchanged file hashes.

**Strict diagnostic result on alpha.2.** On both managers the strict [diagnostic
suite](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-amd64-080-alpha2) passed 84
direct and manager W cases. All 42 manager A cases failed the short
field check. The full regression returns a failure. Keep this visible
when deciding supported manager versions and ANSI limitations.
See the subsequent [Linux decision](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision).

**Deployment experiment.** Fresh pyodbc processes used three private
DSNs through a single temporary driver link. The sequence was alpha.1,
alpha.2, rollback to alpha.1 and reactivation of alpha.2. Each process
loaded the selected library. The same UnicodeSearch profile opened
writable on alpha.1 and read-only on alpha.2. The ordinary and ReadOnly
profiles retained their behavior. The database and both profile files
kept their hashes. The client failed to connect before the link existed
and after its removal. No system driver or profile was changed.

**0.8.0-alpha.3 private deployment.** The [packaged helper](cis-fork/packaging/LINUX.md#private-installation-and-rollback)
manages a dedicated prefix with a private unixODBC registry and one
active link for the driver and CLI. User DSNs and databases remain
outside the prefix. No system installation or ancillary services are
required. The [deployment check](docs/BUILDING.md#linux-deployment-check)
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
  15 suites. The [42 ANSI field failures](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-amd64-080-alpha2),
  126 full records and 18 database readbacks matched alpha.2. Independent
  CLI checks on all 68 retained databases per run passed integrity and
  foreign key checks with unchanged hashes.

System-wide Linux installation and any release decision remain separate.

### 2. Windows x86

**0.8.0-alpha.4 direct package.** The [offline build](docs/BUILDING.md#windows-x86-test-build)
pairs the Win32 DLL and CLI without an installer. The [PE check](cis-fork/tests/test_win32_package.py)
covers architecture, resources, system imports and undecorated entry
points. The [direct engine test](cis-fork/tests/test_win32_engine.py) uses the
[32-bit client](cis-fork/tests/win32_direct.c) and the accepted x64 engine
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

**Native Windows direct acceptance.** The [x86 client run](cis-fork/tests/WINDOWS-RELEASES.md#080-alpha4-windows-x86-direct)
passed on Windows x64 build 22622. The resulting database matched Wine
byte for byte. The DLL exports wide text entry points. ANSI applications
reach them through the Driver Manager.

**Extended x86 checks in Wine 10.0.** The [ABI client and runner](docs/BUILDING.md#windows-x86-odbc-checks)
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

**0.8.0-alpha.5 combined installer.** The [local NSIS build](cis-fork/README.md#combined-windows-installer)
uses one entry in Installed apps and one selective removal wizard.
The user can select x86, x64 or both. A second run can add a missing
architecture. Each architecture has its own ODBC view and directory.
Shared documents and the uninstall entry remain until the last driver
is removed. This replaces the earlier plan for separate uninstall entries.

The [Wine acceptance run](cis-fork/tests/WINDOWS-RELEASES.md#080-alpha5-combined-windows-installer-in-wine)
passed both graphical selection pages, 15 installation state checks,
both removal orders, seven refusal cases, rollback with a locked DLL
and a v0.7.0 recovery rehearsal.

The [transition rehearsal](cis-fork/tests/WINDOWS-RELEASES.md#windows-x64-transition-to-both-alpha5-drivers)
verified both packages, the previous tool selection and the original
read-only User DSN across both wizards. All four wide combinations
passed under Wine. The same two ANSI catalog calls failed for both
architectures with either value of StepAPI.

**Verified on the current Windows x64 laptop.** The [alpha.5 transition](cis-fork/tests/WINDOWS-RELEASES.md#native-windows-results-for-alpha5)
from standalone v0.7.0 passed. Both registered drivers and all three
tools per architecture share one uninstall entry. The original test DSN
and two new User DSNs passed. All eight manager cases passed, including
ANSI and wide catalogs, transactions, BLOB cancellation and retry.
The Wine ANSI errors did not reproduce on Windows build 22622.

The [selective removal run](cis-fork/tests/WINDOWS-RELEASES.md#selective-x86-removal-and-restoration)
passed on the same laptop. Removing x86 retained a working x64 driver,
all x64 tools and one uninstall entry. Adding x86 restored the full
package. Five connections succeeded and both User DSNs were preserved
and cleaned up. Neither installer nor driver code changed.

The [Windows BLOB memory comparison](cis-fork/tests/WINDOWS-RELEASES.md#windows-blob-memory-comparison)
passed all 24 measurements on build 22622. With 16 MiB plus three bytes,
incremental I/O reduced median growth of the process peak working set
by about 97% on writes and 99% on reads for both client architectures.
The four retained databases were byte-identical.

The [temporary System DSN run](cis-fork/tests/WINDOWS-RELEASES.md#system-dsn-visibility-on-windows-x64)
passed on build 22622. Both native managers enumerated only their own
test profile in both lists, loaded the right DLL and read distinct
64-bit markers. Cleanup passed. The Wine SQL_FETCH_FIRST_SYSTEM error
did not reproduce. All six clients had administrator access. Access
from a standard-user process remains unverified.

The [System DSN maintenance run](cis-fork/tests/WINDOWS-RELEASES.md#system-dsns-during-selective-x86-maintenance)
passed on the same laptop with administrator access. Both profiles
survived Setup cancellation, selective x86 removal and restoration.
All seven connections passed. The x64 driver remained available
throughout. Both temporary profiles were removed and the two databases
matched the earlier Windows fixtures byte for byte.

The [full recovery run](cis-fork/tests/WINDOWS-RELEASES.md#full-windows-recovery-through-standalone-070)
passed all five checkpoints on Windows x64 build 22622. Both drivers
were removed, standalone v0.7.0 x64 was restored and verified, then
both alpha.5 drivers returned with all tools and one uninstall entry.
One temporary User DSN survived both removals and was cleaned up.
The marker database was unchanged. A 32-bit client on x64 and a Wine
run do not establish support for native 32-bit Windows or XP.

The [installed x64 regression](cis-fork/tests/WINDOWS-RELEASES.md#installed-x64-regression-on-the-combined-package)
passed both DBC converters, all 38 x64 stages and both ANSI calls that
Wine could not execute. All 434 retained databases passed independent
integrity and foreign key checks. The established Windows ANSI length
exceptions remained visible.

### 3. Release decision

**0.8.0-rc.1 approved for local acceptance on 2026-12-24.** Keep the
driver unchanged. The [Linux compatibility decision](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision)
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

**Windows RC1 accepted.** The [native alpha.5 to RC1 upgrade](cis-fork/tests/WINDOWS-RELEASES.md#080-rc1-windows-x86-and-x64)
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
The [native Windows upgrade](cis-fork/tests/WINDOWS-RELEASES.md#windows-draft-results-and-live-checks)
from RC1 passed x86 and x64 clients, 38 stages and 444 database checks.
The [live client checks](cis-fork/tests/WINDOWS-RELEASES.md#live-application-results)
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

Reproduce the [exact-fit failure](cis-fork/AUDIT-0.8.0.md#exact-utf-8-length) on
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
[ARM64 build instructions](docs/BUILDING.md#linux-arm64-test-build) and
[deployment tests](docs/BUILDING.md#linux-deployment-check) from this commit.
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

The [manager conversion test](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#unixodbc-message-conversion)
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

The [portable probe](cis-fork/tests/test_portable_driver.py) was repeated after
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

The [deployment check](docs/BUILDING.md#linux-deployment-check) passed in both
manager modes on amd64 and under AArch64 QEMU. Each run verified nine
client mappings and 17 expected refusals. The bundled run checked four
loads from the active installation. A disposable launcher that left
the search path unchanged passed the old test and failed the new one.
The amd64 comparison used 0.8.0. ARM64 used the separate
`0.9.0-alpha.2.test.1` control from `e6c4acc`. This exercises local
version switching before the first native release.

**Native ARM64, 2026-12-24.** The [native alpha.2 report](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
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
the [native alpha.2 results](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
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
Python import in the Altium provider test. See the [RC2 handoff](cis-fork/tests/WINDOWS-RELEASES.md#local-090-rc2-acceptance-plan).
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
converter behavior and native control heights. The [RC3 handoff](cis-fork/tests/WINDOWS-RELEASES.md#local-090-rc3-acceptance-plan)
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
All six [release files](cis-fork/tests/WINDOWS-RELEASES.md#github-release-v090)
matched Actions and their attestations. Both Linux architectures passed
the strict bundled suite on native runners. The ARM64 release payload
matched the native artifact after accounting for the release mode and
regenerated manifest. The downloaded amd64 package passed both deployment
cycles and all 15 bundled suites. System mode retained the 42 known
diagnostic deviations. All four [live application checks](cis-fork/tests/WINDOWS-RELEASES.md#live-applications-v090)
passed. The verified draft was published as stable v0.9.0 without a rebuild.

A local cross-build alone cannot qualify a release target. Retain i386,
ARM hard float and RISC-V64 as direct regression controls.

</details>

<details>
<summary>Linux targets, files and access</summary>

## 0.10 Linux target matrix

Approved for development on 2026-12-24 from `aadcd1e`. Retain Windows
x86/x64 and the two glibc archive names. Use one [build entry
point](docs/BUILDING.md#linux-i386-and-musl-test-builds) and separate prefixes.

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
[development archives](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#six-linux-packages-for-0100-alpha1)
passed 15/15 suites per target with the bundled manager. The system
manager passed 14/15 on each. The separate diagnostic check confirmed
the same 42 ANSI field deviations. Both ARM64 results used QEMU.
Private installation passed with both managers on all targets.
Debian amd64 and arm64 also passed upgrade and rollback from 0.9.0.

**0.10.0-alpha.2 scope, 2026-12-24.** Add [ARMv7 and RISC-V](docs/BUILDING.md#linux-armv7-and-risc-v-test-builds)
on both libc variants. Build all ten development archives from one
revision. Use Debian armhf and Alpine armv7 for ARMv7-A hard float
and riscv64 with LP64D for RV64GC. Keep the first six targets and
exercise their upgrade from alpha.1 and rollback. Exercise the four
new packages under QEMU including first install and ABI refusals.
Record strict results with both managers and any separate system
diagnostic check. Native ARM and RISC-V qualification stays separate.

**0.10.0-alpha.2 local results, 2026-12-24.** All ten
[development packages](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#ten-linux-packages-for-0100-alpha2)
from `239b75d` passed 15/15 suites with bundled unixODBC.
ARMv7 required the [pyodbc alignment fix](docs/BUILDING.md#armv7-pyodbc-client)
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
[Windows ARM64 package](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-arm64-alpha3)
from `efa0932`. All six cases passed on Windows 11 ARM64, including
both ANSI catalog calls that failed under Wine. The CLI and DBC
conversion passed and the native DBC window opened and closed.
The first build from `cc4363f` failed to start the DBC CLI on Windows.
Both managers passed [Linux upgrade and rollback](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-upgrade-and-rollback-for-0100-alpha3)
from alpha.2 on ARMv7 and RV64GC with both libc variants under QEMU.

**0.10.0-alpha.4.** The [combined Windows installer](cis-fork/README.md#combined-windows-installer)
from `fd85de5` passed [Windows 11 ARM64 and Server 2025 x64](cis-fork/tests/WINDOWS-ACCEPTANCE.md#combined-windows-installer-alpha4)
on the same artifact. The ARM64 host ran 12 registered client cases
across ARM64, x86 and emulated x64. The x64 host ran eight. Both
verified the wizard, failed removal, rollback, DSN preservation and
cleanup. Windows 7 RTM is the x86/x64 target. The installer, CLI
and ODBC checks passed with Wine reporting Windows 7 in pure 32-bit
and mixed prefixes. Native legacy OS qualification remains open.

[Native Linux checks](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-acceptance-for-0100-alpha4)
passed on amd64 and ARM64 with glibc and musl. Each bundled manager
passed 15/15 strictly. Each system manager passed 14/15 strictly and
15/15 with the existing 42-case ANSI allowance. All eight deployment
cycles passed using the alpha.2 rollback control.

The [remaining six Linux packages](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-i386-armv7-and-risc-v64-for-0100-alpha4)
passed 15/15 with bundled unixODBC and 14/15 with the system manager
in strict mode. Separate diagnostic runs confirmed the same 42 ANSI
differences on each. All 12 private upgrade and rollback cycles passed.
i386 ran on an amd64 kernel. ARMv7 and RV64GC used QEMU. Both ARMv7
packages passed with the fixed array client and with ordinary binding
on pyodbc 5.2.0.

The [Windows x64 laptop upgrade](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-x64-laptop-result-for-alpha4)
from 0.9.0 passed on 2026-12-25 UTC. The temporary User DSN survived
the transition. Both DBC converters, all eight installed x86/x64
client cases and 38 x64 stages passed with the same Windows ANSI
exceptions as 0.9.0. Independent checks passed on 447 databases.

**0.10.0 packaging decision, 2026-12-25 UTC.** Keep all ten Linux
packages. Label both libc builds of ARMv7 and RV64GC experimental
until they pass native qualification. For ARMv7 document the
[pyodbc requirement](docs/BUILDING.md#armv7-pyodbc-client). Keep i386
coverage on an amd64 kernel. Keep Windows 7 RTM and Windows 10 ARM64
separate from the verified Windows hosts.

**Packaging verified, 2026-12-25 UTC.** The
[14-file test build](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#complete-package-check-for-0100-alpha4)
from `4145cc6` passed. All 14 provenance checks and 20 Linux relocation
checks passed after download. The Windows test package was unsigned.
The laptop still runs the previously accepted local alpha.4 pair.

**0.10.0-rc.1 decision, 2026-12-25 UTC.** Freeze the driver, engine,
installer and 14-file layout from the verified development build.
Keep all ten Linux packages, including the four experimental builds.
On every target require all 15 suites to pass with the bundled manager.
Keep the strict system result visible. If only `sqlite_errors` fails,
accept only the [documented ANSI diagnostic exception](docs/BUILDING.md#linux-amd64-test-build)
after a separate check confirms exactly 42 affected cases. A fully
conforming system needs no allowance.

Repeat the local builds and the development Actions check. Verify
downloaded assets independently and run the Windows x64 transition
from the accepted local alpha.4 to both RC1 drivers with all tools.
Keep live CAD acceptance for the actual draft. Master, tags and
release operations remain separate decisions.

**RC1 package check, 2026-12-25 UTC.** [Actions and download verification](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#complete-package-check-for-0100-rc1)
passed for all 14 files from `70afec5`. The 20 Linux relocation
checks passed. The [local Windows installer](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0100-rc1)
passed static and Wine checks. The [full laptop upgrade](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-x64-laptop-result-for-rc1)
from alpha.4 passed all eight installed client cases, both DBC
converters and 38 x64 stages. Independent SQLite checks passed
on copies of all 447 databases.

The [ten local Linux packages](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#local-linux-acceptance-for-0100-rc1)
passed all 15 suites with the bundled manager. Each system manager
passed 14/15 strictly. Separate diagnostics confirmed the same 42
accepted differences on each target. All 20 update and rollback
runs passed. ARMv7 and RV64GC remain experimental with both libc
variants. Keep the ARMv7 pyodbc requirement visible.

**0.10.0 release decision, 2026-12-25 UTC.** Reuse the full RC1
qualification for unchanged driver, SQLite and installer code.
Verify all 14 draft assets and their provenance. Use the
[express checks](cis-fork/tests/README.md#test-selection) on each final Linux
package with the bundled manager. Keep the full Windows laptop
upgrade and live CAD checks for the draft before publication.

For subsequent changes run strict regression on glibc amd64 and
i386 and short checks on other Linux packages. Limit each express
check to one minute. Keep full release coverage with the bundled
manager. System manager comparisons require a specific reason.

**Released 2026-12-25 UTC.** The [installed draft and live applications](cis-fork/tests/WINDOWS-ACCEPTANCE.md#live-applications-v0100)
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
| alpha.1 | MF-1, MF-3, MF-4. [Named file profiles](cis-fork/packaging/LINUX.md#multi-file-profiles) | Exercise separate RO and RW modes, file identity, connection-wide limits, commit, rollback, failure cleanup, profile replay and the ordinary single-file path. |
| alpha.2 | MF-2, MF-5. File list and catalog discovery | Compact Files tab in Windows Setup with multi-select, alias, location, requested and actual mode, remove and test actions. Check SQLTables and SQLColumns across catalogs, including namesakes, literal names, patterns where applicable and shadow filtering. Align keys and privileges. |
| alpha.3 | MF-6, MF-7. Selected TEMP views and expression metadata | Use unique, explicit names and qualified sources. Support flat read-only views for clients with no catalog selection. Check declared output types, including empty, NULL and BIGINT results through SQLColumns, SQLDescribeCol and descriptors. Test actual visibility and reading in Capture CIS and Altium. |
| alpha.4 | AC-1, AC-2. One SQLite authorizer and table permissions | Add a separate Access switch. Enforce per-catalog table permissions on reads, INSERT, UPDATE and DELETE. Preserve file and Unicode preview restrictions. Check direct, prepared and recompiled SQL, views, triggers, catalog access, BLOB I/O and cursor writes. |
| alpha.5 | AC-3, AC-4. Column permissions and policy editor | Limit reads and UPDATE by column. INSERT and DELETE remain table decisions. Show effective permissions and their causes. Check metadata consistency, COUNT, expressions, wildcard projection, editing and reconnects. |
| alpha.6 | SYNC-1, SYNC-2. Separate snapshot and publication tool | Use Online Backup, handle busy writers and cancellation, verify each file, publish a versioned read-only set and preserve rollback and existing readers. Document that separate copies can reflect different commit times. |

**Alpha.1 local results.** [All ten Linux packages](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha1-multi-file-profiles-on-linux)
passed the routine profile. The [combined Windows package](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha1-local-build)
passed static checks and Wine x64 tests.

**Alpha.2 local results.** MF-2 and MF-5 passed the
[Linux matrix](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha2-multi-file-catalogs-on-linux)
and [Windows build and Wine checks](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha2-local-build).
The [corrected installer and laptop tests](cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha2-windows-laptop-result)
passed after the original transition stopped on a remaining folder.
The operator completed setup without removing the drivers a second time.

**Alpha.3 implementation.** The [ten Linux packages](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha3-managed-views-on-linux)
passed the routine checks. The [Windows laptop](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha3-laptop-acceptance)
passed both listing modes, the six underlying catalog routes and
all 38 combined stages. MF-6 and MF-7 passed listing and reading
in both CAD clients. Capture required a separate successful repeat
with the historical character settings. See the laptop report for
the exact profiles and display precision limits.

**Alpha.4 implementation.** AC-1 and AC-2 use explicit
[table grants](cis-fork/packaging/LINUX.md#table-grants) in a named
profile. Access defaults to off. With it on, each operation requires a
grant and remains subject to file, connection and UnicodeSearch limits.
Views require their own SELECT grant and access to sources. The switch
and grant list are available on Windows. See the [Linux tests](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha4-table-grants-on-linux)
and [Windows build](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha4-local-build).
The [alpha.4 laptop run](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha4-laptop-acceptance)
passed both Access states, catalog rollback, both architectures and
all 38 combined stages.

**Alpha.5 implementation.** AC-3 and AC-4 add [column grants](cis-fork/packaging/LINUX.md#column-grants)
and a Windows policy editor. Table grants from alpha.4 still work.
SELECT and UPDATE can each specify a list. A restricted SELECT filters
SQLColumns and rejects a wildcard that would read a hidden field.
COUNT(*) requires SELECT. INSERT and DELETE remain table operations.
See the [Linux checks](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha5-column-grants-on-linux)
and [Windows build](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha5-local-build).
The [alpha.5 laptop run](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha5-laptop-acceptance)
passed saving and removing a column grant on all six routes, both
installed clients and all 38 combined stages.

**Alpha.6 implementation.** SYNC-1 and SYNC-2 ship
[cis-snapshot](cis-fork/tools/snapshot/README.md) with SQLite CLI on Windows
and in all ten Linux packages. The tool copies whole databases, including
data hidden by Access. A separate publish command switches CURRENT to
a verified version. Readers resolve one directory per session. A DSN
with fixed paths needs explicit reconfiguration. See the
[Linux checks](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#0110-alpha6-online-snapshots-on-linux)
and [Windows checks](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha6-local-build).
The [alpha.6 laptop transition](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-alpha6-laptop-acceptance)
passed both installed architectures, both snapshot tools and all 38
combined x64 stages.

### 0.11.0 scope review after alpha.6

As of 2026-12-25 all 13 agreed items are implemented. The evidence
above covers six development builds. The [cross-platform check](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#alpha6-windows-snapshots-on-linux)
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
changes the version and README only. The [ten Linux packages](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#0110-rc1-linux-packages)
passed the routine matrix. See the [Windows handoff](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-rc1-local-build).

**Alpha.6 platform coverage.**
The laptop ran x86 and x64 on Windows x64. Windows ARM64 had static
checks only for alpha.6. Linux glibc amd64 and i386 passed strict
regression with bundled unixODBC. Eight other packages passed express
tests. ARMv7 and RISC-V64 remain experimental under QEMU.

**0.11.0 released.** The [RC1 laptop run](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0110-rc1-laptop-acceptance)
and [release acceptance](cis-fork/tests/WINDOWS-ACCEPTANCE.md#github-release-v0110)
passed both installed Windows client architectures and 38 x64 stages.
The five [CAD scenarios](cis-fork/tests/WINDOWS-ACCEPTANCE.md#live-applications-v0110)
included a two-file join in Capture CIS and Altium. The tested draft
became [Stable 0.11.0](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.11.0)
without rebuilding. All 14 published files matched.

</details>

<details>
<summary>Snapshot readers and international coverage</summary>

## 0.12.0 · snapshot readers on a named DSN

The first step qualifies the existing 0.11.0 binaries. Run
[test_snapshot_dsn.py](cis-fork/tests/test_snapshot_dsn.py) with synthetic data
on a local filesystem. Keep both catalogs read-only and allow SELECT
only on the join keys and operands. Grant UPDATE on the operands to
test the stronger file restrictions. A closed column and a wildcard
must fail with 42501, and both updates must fail with 25006.

Publish a (11 × 2), then b (13 × 3), then roll back to a. A fresh
connection must keep using the saved paths until both are explicitly
changed. After reconnecting to a, readers held open on a and b must
still return 22 and 39 respectively. Verify both sets and temporary
DSN cleanup. [Windows x64 acceptance](cis-fork/tests/WINDOWS-ACCEPTANCE.md#named-dsn-snapshot-rollback)
passed all eight checks on the installed 0.11.0 release.

On Debian 13 amd64, run `python3 -B cis-fork/tests/test_snapshot_dsn.py "$package"`
with the extracted glibc package. All eight checks passed with the
0.11.0 private manager and system libodbcinst 2.3.12. Directly rewriting
the private INI initially returned 22 after switching to b due to the
[profile cache](cis-fork/packaging/LINUX.md). The test uses SQLWritePrivateProfileString
in the reader process. External edits can still be cached.

The same eight reader checks passed again on Debian amd64 with the
[glibc test.7 package](cis-fork/unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7)
and its private cis5 manager. The read-only and column restrictions
still returned 25006 and 42501 respectively. Both snapshot sets passed
manifest and image verification after rollback.

The driver does not follow CURRENT automatically. Snapshots contain all
columns. OS identity rules and multi-writer synchronization remain separate
decisions.

## 0.12.0 · international ODBC coverage

The [audit and tests](cis-fork/unicode/INTERNATIONAL.md) started with 52 samples
and 26 comparison pairs on 0.11.0. All ten Linux targets with the
private cis5 manager and [native Windows x64 on ACP 932](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-windows-cp932-results)
passed six routes with 70 samples and 26 pairs. Windows alpha.4 also
includes English and Russian dialogs. The [Capture CIS matrix](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
covers 14 legacy profiles. Direct placement on CP936 remains open.
The [CP65001 driver test](cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha4-utf-8-and-regression-sequence)
passed on installed alpha.4, including both bitnesses and all 70 active
CHAR samples on x64. Capture rendering is a separate check.

The [native CP1251 regression](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha4-cp1251-results)
passed all 38 stages. The operator confirmed [English, Russian and Automatic](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-alpha4-interface-language)
in both Windows tools, including shared preference and persistence.

The [alpha.5 Windows kit](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0120-alpha5-shared-language-catalog)
adds German, Spanish, Japanese and both Chinese scripts to the shared UI
catalog. The [native ACP 1251 upgrade](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha5-results)
passed 38 stages and all six routes with the expanded 33 pairs. The
operator confirmed language switching in both tools. The screenshots
cover seven languages and Automatic at the tested scale.

The [search audit](cis-fork/unicode/INTERNATIONAL.md#search-across-writing-systems)
adds 12 canonical caseless cases and a replay of 109 Capture filters.
[Alpha.6](cis-fork/unicode/INTERNATIONAL.md#unicode-search-checks-for-alpha6)
adds opt-in NFC for Unicode LIKE, NFKC/NFKD functions, locale-specific
case mappings and explicit system ICU sort keys. Default LIKE and
persistent index semantics stay unchanged. The [native Windows upgrade](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha6-results)
passed 38 stages, all four forms and the x64 ICU probes.
[Direct Calc SDBC](cis-fork/unicode/INTERNATIONAL.md#direct-calc-sdbc-on-debian)
passed on Debian amd64 with an explicit UTF-8 connection.
The [desktop Excel import](cis-fork/tests/WINDOWS-ACCEPTANCE.md#desktop-excel-import-on-alpha6)
on x64 preserved 67 rows per mode. All three captures passed after the
controller accounted for the field names returned by Excel.

The [Linux test.7 matrix](cis-fork/unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7)
passed on all ten targets with the private cis5 manager. Each passed
33 comparisons, 12 canonical caseless pairs, the filter replay and
four-form normalization. The ICU checks covered both availability on
glibc and the missing-library error on musl. The same amd64 musl
package also passed with ICU 78.3.

The [native alpha.6 UI runs](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-windows-ui-results-on-alpha6)
passed 48 transitions across the x64 DSN editor and both DBC tools.
Unsaved edits survived at 125% and 150%. Automatic selected English
with a Korean display language. Three of twelve images omitted a status
line and one of those also omitted part of the help text.

### 0.12.0 release candidate readiness

The [native alpha.6 follow-up](cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-windows-labels-and-icu-on-alpha6)
confirmed all 48 label reads and all six images at 150% on Korean
Windows. The x86 and x64 drivers passed all four comparisons with
system ICU 68.2.0.10 and reused the statement. No GUI or driver change
was needed for this check.

**Linux installation fixed in `38ba432`.** At `0058384`, all ten test.7
packages passed driver checks after extraction, but the packaged helper
rejected its own cis5 manager before creating the installation directory.
The [test.8 deployment checks](cis-fork/packaging/LINUX.md#private-deployment-with-cis5)
passed on all ten targets, including upgrade from 0.11.0 and rollback
on both amd64 targets. The strict package regression now runs the shipped
installer. The deployment suite checks refusal of unknown and duplicate
manager declarations.

**Local 0.12.0-rc.1 acceptance.** Signed source `4aa5957` sets the
candidate version. The [full Linux profile](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression)
and private deployment from 0.11.0 passed on all ten targets, including
rollback. The [Windows kit](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance)
uses scripts from `32bcbf7`. The native alpha.6 upgrade, both installed
clients, 38 x64 stages and GUI and ICU checks passed. The reverse
transition was exercised under Wine.

Before publication, apply the [release checks](cis-fork/ROADMAP.md#release-checks) to the
selected draft. Check live Capture CIS and Altium DbLib against the
actual release DLL. The [development results](cis-fork/unicode/INTERNATIONAL.md#0120-development-checks)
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

The [cis3 manager](cis-fork/packaging/LINUX.md#character-sets-pooling-and-file-dsns)
extends the connection checks to legacy client codecs, pool reset and
file DSNs. Keep pooling opt-in. Test both A and W with ODBC 3 and 3.8.

The private cis4 manager adds an explicit client encoding for musl and
other environments without the matching locale, complete ISO-2022
prefixes, interactive DSN selection and serialized file DSN replacement.
Use the [runtime tests](cis-fork/tests/test_unixodbc_runtime.py) for these checks.
Qualify third-party UI plug-ins separately.

The cis5 package also handles confirmed empty DSN selection and tests
SAVEFILE warnings. Its installer library checks run privately. The
system installer library remains in place.

</details>

<details>
<summary>Driver changes by alpha and early ODBC 3.8 results</summary>

## Selected changes by version

Alpha.10 passed 33 Windows diagnostic functional groups and both chunked-read tests, with six separately accepted Windows Driver Manager ANSI field-length XFAILs. Alpha.11 SQLNativeSql passed 25 Windows acceptance groups with zero failures. Alpha.12 NOSCAN passed 29 Windows acceptance groups with zero failures. Alpha.13 fixes SQL_C_DEFAULT representation, binding and transfer lengths. Targeted Windows acceptance passed 67 default C-type and 12 explicit-type CIS catalog groups with zero failures. Alpha.14 groups the DSN options and exposes the optional Description. Targeted Windows acceptance for the alpha.14 DSN dialogs passed. Targeted Windows acceptance for alpha.15 Tracefile and the diagnostics UI passed.

Alpha.16.1 passed targeted Windows testing. Alpha.17 adds Open read-only on General (ReadOnly=1). Targeted Windows tests passed. Alpha.18 adds editable DSN presets and journal mode selection.

Alpha.376 adds the [Altium Designer (DbLib) preset](cis-fork/README.md#altium-designer-dblib-on-windows-x64).

Alpha.375 [distinguishes row counts from open cursors](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-close-on-alpha375).
After a row count SQLCloseCursor returns 24000 and keeps pending commands.
Use SQLFreeStmt(SQL_CLOSE) to discard them or SQLMoreResults to continue.

Alpha.374 [protects open results during catalog calls](cis-fork/tests/ODBC-ACCEPTANCE.md#catalog-state-on-alpha374).
Use a separate statement for metadata while reading a query, or finish
the current result and close its cursor before requesting a catalog.

Alpha.373 [protects open results and pending batch commands](cis-fork/tests/ODBC-ACCEPTANCE.md#statement-replacement-on-alpha373).
Finish or close the current result before changing the SQL. Only SQLPrepare
establishes a statement that SQLExecute can run again.

Alpha.372 keeps [open cursors across transaction boundaries](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-lifetime-on-alpha372).
Close a result before repeating SQLExecute, including after the last
row of INSERT ... RETURNING. A catalog call replaces the previous SQL.

Alpha.371 fixes [explicit reads after a position-only fetch](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-retrieval-on-alpha371).
SQL_RD_OFF keeps ordinary fetch buffers intact. SQLGetData, SQL_REFRESH
and SQL_FETCH_BY_BOOKMARK can then request the data explicitly.

Alpha.370 [limits SELECT and catalog results](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-limits-on-alpha370).
StepAPI releases its reader on the last permitted row and keeps that row
available to SQLGetData. The cursor count is unknown until the stream ends.

Alpha.369 [reports affected rows in the ODBC diagnostic header](cis-fork/tests/ODBC-ACCEPTANCE.md#affected-rows-on-alpha369)
for positioned and bookmark writes, including partially successful batches.
SQLRowCount retains the cached count across a subsequent fetch.

Alpha.368 makes [insensitive cursors read-only](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-attributes-on-alpha368).
Explicit requests for row locking or row versions select value comparison
with warning `01S02`. For clients that omit the concurrency setting,
leave **Check cursor values** enabled to detect conflicting cursor edits.

Alpha.367 adds [optimistic cursor updates and deletes](cis-fork/tests/ODBC-ACCEPTANCE.md#optimistic-cursor-writes-on-alpha367).
Request `SQL_CONCUR_VALUES` or enable **Advanced → Check cursor values**
(`CheckCursorValues=1`) for clients that leave concurrency at its default.
Check for `01001` and reload the row before deciding whether to retry.

Alpha.366 corrects [SQLGetInfo for SQLite keywords, collation and legacy fetch directions](cis-fork/tests/ODBC-ACCEPTANCE.md#sqlgetinfo-audit-on-alpha366).
Applications with concurrent writers should review the
[concurrency settings and limitations](cis-fork/COMPATIBILITY.md#concurrent-positioned-updates).

Alpha.365 [describes fixed numeric expressions in StepAPI streams](cis-fork/tests/ODBC-ACCEPTANCE.md#streaming-numeric-expressions-on-alpha365)
before the first fetch. COUNT and integer casts use signed BIGINT. AVG,
TOTAL and floating-point casts use DOUBLE. Ambiguous expressions retain
the text fallback.

Alpha.364 [widens computed integers in buffered results](cis-fork/tests/ODBC-ACCEPTANCE.md#computed-integer-width-on-alpha364)
when a value falls outside the signed 32-bit range. Explicit SQL_C_LONG
reads still report 22003 for out-of-range values.

Alpha.363 reports [floating-point catalog precision](cis-fork/tests/ODBC-ACCEPTANCE.md#floating-point-catalog-precision-on-alpha363)
in decimal digits for ODBC 2.x applications and in bits for ODBC 3.x.
The driver continues to transfer SQLite REAL values as doubles.

Alpha.362 fixes [datetime codes for ODBC 2.x applications](cis-fork/tests/ODBC-ACCEPTANCE.md#datetime-identifiers-on-alpha362)
after the Windows manager translates a type request. The filtered type
catalog and bound parameter descriptors use the application version.
Windows x64 passed the temporal, numeric and prepared statement reuse suites.

Alpha.361 aligns [date and time metadata](cis-fork/tests/ODBC-ACCEPTANCE.md#temporal-metadata-on-alpha361)
across parameters, results and catalogs. TIME(3) reports a width of 12
characters. Default date, time and timestamp transfers keep their original
C structure sizes.

Alpha.360 corrects [fixed numeric parameter metadata](cis-fork/tests/ODBC-ACCEPTANCE.md#fixed-numeric-parameter-metadata-on-alpha360).
SQLDescribeParam reports decimal digits for floating-point parameters.
Descriptor copies preserve the size and signedness of integer columns.
All 36 combinations and 1,092 reuse executions passed on Linux and Windows x64.

Alpha.359 adds [Decimal SQL types](cis-fork/COMPATIBILITY.md#declared-decimal-types)
on the Compatibility tab. Enable `DecimalTypes=1` for applications expecting
declared DECIMAL and NUMERIC precision and scale. Leave it off for existing
clients that read NUMERIC with a default double buffer, including Capture CIS.
All 108 combinations passed on Windows x64 and Linux. Windows also passed
the disposable DSN dialog and preset checks.

Alpha.358 refreshes [prepared metadata after external schema changes](cis-fork/tests/ODBC-ACCEPTANCE.md#prepared-metadata-after-external-schema-changes-on-alpha358).
Reprepare a statement to obtain current parameter and result types before
execution. An open transaction retains its snapshot. The schema read can
wait for a lock during SQLPrepare. The 84 scenarios with 1,092 executions
passed on Windows x64 and Linux.

Alpha.357 fixes [catalog metadata with LongNames](cis-fork/tests/ODBC-ACCEPTANCE.md#longnames-and-catalog-metadata-on-alpha357).
Primary keys, foreign keys, indexes and columns in an explicitly selected
catalog retain their declared names, including embedded dots. Existing DSNs
can keep their column naming settings. All 3,500 checks passed on Windows
x64 and Linux. The [upgrade from alpha.356](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#scripted-upgrade-to-alpha357)
preserved all 16 settings of the disposable User DSN and all optional components.
All 480 additional type catalog, GUID and schema checks passed on Windows and Linux.

## ODBC 3.8

The Windows x64 driver reports 03.80 and retains ODBC 2.x and 3.0
application modes. The installer leaves CPTimeout unset. With CPTimeout=60
on a temporary registration, Windows Driver Manager 03.81.22621.0000
reused clean file sessions on alpha.345 and [reopened memory and AttachAs
sessions after reset failed](cis-fork/tests/ODBC-ACCEPTANCE.md#failed-pool-resets--alpha345).
All 36 cases passed. Keep pooling disabled on unverified managers.
Leave it disabled on managers that skip reset, including the tested unixODBC.

Alpha.346 adds optional [Windows statement notifications](cis-fork/tests/ODBC-ACCEPTANCE.md#statement-notifications--alpha346).
Applications may request an event and use SQLCompleteAsync. Ordinary
polling remains available. Both methods passed on Windows x64.

Alpha.347 adds [login and connection deadlines](cis-fork/tests/ODBC-ACCEPTANCE.md#connection-deadlines--alpha347)
for SQLite lock waits during connection setup and transaction completion.
Both are application attributes in seconds, disabled by default. The
DSN lock timeout remains in milliseconds. Windows x64 passed both limits,
cancellation and transaction recovery.

Alpha.348 adds opt-in [asynchronous connections](cis-fork/tests/ODBC-ACCEPTANCE.md#asynchronous-connections--alpha348)
on Windows. Applications can poll or request a completion event for
noninteractive opens and transaction completion. Statement asynchrony
remains independent. Alpha.349 [delivers the completed string on
collection](cis-fork/tests/ODBC-ACCEPTANCE.md#asynchronous-connection-output--alpha349).
Windows x64 passed polling and event completion, including connection
retry after timeout and cancellation. A separate [isolation probe](cis-fork/tests/ODBC-ACCEPTANCE.md#asynchronous-isolation-on-alpha349)
passed all 17 cases with two concurrent clients on the same installed DLL.

On alpha.356, [two writers sharing one database](cis-fork/tests/ODBC-ACCEPTANCE.md#two-writers-on-one-database)
passed all 28 Windows x64 cases under DELETE and WAL. After a cancellation
or timeout the other writer completed and a single retry produced the
expected value. The handle, ODBC 3.8 and System.Data.Odbc suites also passed.
All 56 Windows cases with an [external SQLite writer exiting mid-transaction](cis-fork/tests/ODBC-ACCEPTANCE.md#external-writer-exit)
preserved the committed data and index. These checks used local files.
The [ODBC writer exit test](cis-fork/tests/ODBC-ACCEPTANCE.md#odbc-writer-exit) also passed
all 112 Windows cases after explicit commits and commits triggered by
enabling autocommit.
The [process recovery suite](cis-fork/tests/ODBC-ACCEPTANCE.md#process-recovery-and-metadata-on-alpha356)
passed 42 writer exits and 61,985 checks on Windows x64 and Linux.
Independent reads verified the contents and integrity of every closed file.
The [Windows client checks](cis-fork/tests/ODBC-ACCEPTANCE.md#windows-client-regression)
passed 504 functional groups across four runs, including 32 replays
after changing the DSN database and catalog mode and 144 cases of
[CIS switching with a live reader](cis-fork/tests/ODBC-ACCEPTANCE.md#cis-switching-with-a-live-reader).
Six known ANSI diagnostic length deviations remain.
The [statement suite](cis-fork/tests/ODBC-ACCEPTANCE.md#statement-regression-on-alpha356)
passed 387 Windows checks in seven groups, including parameter arrays,
cursor updates, explicit shared descriptor detach, statement cancellation,
timeout precedence and ReadOnly. The Windows manager limitation for
implicit release of a shared ARD still applies.
All 80 [reader exit cases](cis-fork/tests/ODBC-ACCEPTANCE.md#odbc-reader-exit-during-commit)
passed on alpha.356 with Windows x64 build 22622. Independent reads
confirmed the expected rows and BLOBs after commit or rollback and reuse.

Alpha.350 reports [the running SQLite version](cis-fork/tests/ODBC-ACCEPTANCE.md#runtime-version-and-managed-clients--alpha350)
in `SQL_DBMS_VER` using the ODBC format, for example `03.55.0000`.
The default engine remains SQLite 3.55.0. Maintainers can also select
a [pinned source profile](docs/BUILDING.md#sqlite-source-profiles) at build time.
The Windows x64 tests passed with Windows PowerShell 5.1 and both
StepAPI settings.

Alpha.351 adds [index expressions and partial-index predicates](cis-fork/tests/ODBC-ACCEPTANCE.md#index-metadata-and-generated-updates--alpha351)
to SQLStatistics. For generated updates, select **every column of the
primary key**. With System.Data.Odbc, an incomplete projection can
appear unique even when multiple rows have the same value.

Alpha.352 fixes [positioned key comparisons](cis-fork/tests/ODBC-ACCEPTANCE.md#positioned-key-comparisons--alpha352).
On earlier builds, SQLSetPos could update or delete more than one row
when the column comparison matched distinct primary keys. Upgrade
before using positioned writes on tables with differing column and
primary key collations. Application-generated SQL retains its own
comparison rules.

Alpha.343 adds [SQLCancelHandle](cis-fork/tests/ODBC-ACCEPTANCE.md#sqlcancelhandle--alpha343)
for statements and SQLite lock waits during connection setup or commit.
The Windows DLL recognizes both the original and SP1 function IDs.
Applications should check the manager's reported support and use SQLCancel
for statements where SQLCancelHandle is unavailable.

Alpha.344 supports [disconnect after a canceled commit](cis-fork/tests/ODBC-ACCEPTANCE.md#disconnect-after-a-canceled-commit--alpha344).
Cancellation keeps the transaction open. If the manager reports HY117,
disconnect to discard the pending work and reconnect. A successful
disconnect immediately after a canceled explicit commit also rolls back
pending work for direct callers. Resume SQL or explicitly end the transaction
to retain application control where the manager allows it.

### Optional tools

Alpha.355 adds a **Choose Components** page. The x64 driver is required,
the SQLite console defaults to selected, and the independent WinAPI GUI
and CLI for DBC files default to unselected. Both DBC programs can also
run standalone. Use `DBC_WIN32=1` for a portable 32-bit pair targeting
XP. Linux has a GTK 3 GUI and a separate CLI. These converters have
no Python runtime dependency. Driver and SQLite behavior are unchanged.

Alpha.356 keeps the previous component selection when a [scripted
upgrade](docs/BUILDING.md#updating-the-windows-acceptance-station) starts from alpha.355
or later in this series. Review or change it in **Choose Components**.
Fresh installations retain the defaults above. Existing DSNs stay in place.

## Why this fork exists

OrCAD Capture CIS uses SQLColumnsW with SQLBindCol(SQL_C_CHAR) for metadata. With OEMCP=0, upstream returns UTF-8 bytes for this buffer; an ANSI CP1251 client reads mojibake. With OEMCP=1 on the measured system (ACP=1251, OEMCP=866, Russian thread locale, ANSI file APIs), the same upstream path produces the correct CP1251 bytes. The SQLite database remains UTF-8. `NoWCHAR=0` worked for metadata; no SQL type remapping is necessary.

</details>

<details>
<summary>Early configuration and catalog changes</summary>

## Settings design after alpha.16

- Alpha.17 opens the main database read-only when requested by the registered DSN, ReadOnly=1, a pre-connect ODBC access mode or UnicodeSearch. Missing ReadOnly defaults to off. See [Windows DSN policies](cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies) for explicit application compatibility exceptions. The Windows build checks [actual access](https://www.sqlite.org/c3ref/db_readonly.html) and refuses missing or memory-only targets in this mode. It skips JournalMode changes. TEMP stays available. ATTACH follows SQLite rules and this setting does not sandbox extensions or other files. UnicodeSearch keeps its stricter rules.
- [ODBC access mode](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetconnectattr-function) set before connecting persists on the handle. Connected ODBC 2/3 getters report actual main access. A conflicting setter returns 01S02 without reopening. Disconnect clears DSN-specific policy on the next open.
- Alpha.18 provides editable presets in the DSN editor with confirmation.
  Standard Unicode, Legacy ANSI and OrCAD CIS propose OEMCP/ForceOEMCP/NoWCHAR
  of 0/0/0, 1/0/1 and 1/1/1 respectively, with Standard catalog. The last
  combination follows the CIS_TYPES fixture. The original metadata scenario
  also worked with NoWCHAR off. Keep preview and access mode independent.
  Open existing profiles as Custom. Any manual preset-field edit returns to
  Custom without resetting values. All supported DSN options stay editable
  subject to real engine constraints. Preserve paths, trace, transaction and
  other unrelated options. No stored preset key or application detection.
- Alpha.376 adds [Altium Designer (DbLib)](cis-fork/README.md#altium-designer-dblib-on-windows-x64).
  It sets OEMCP/ForceOEMCP/NoWCHAR to 0/0/0, CatalogMode to Standard,
  ForceDSNDatabase/AdvisoryAccessMode/IgnoreConnectionReadOnly to 0/0/0,
  BigInt and BigIntAsText to 0 and NoCreat to 1. Changes to those last
  three fields also return this preset to Custom. ReadOnly, UnicodeSearch
  and DecimalTypes stay as configured. A writable DSN remains writable
  subject to the application request, file permissions and SQLite policy.
- Advanced offers JournalMode (Leave unchanged, DELETE, TRUNCATE, PERSIST,
  MEMORY, WAL, OFF). Confirm new requests before saving the DSN. Only a
  writable connection applies the request. SQLite reports the actual mode.
  A mismatch or unknown mode returns SQL_SUCCESS_WITH_INFO (01S02).
  Clearing the request does not revert persistent WAL. OFF and MEMORY can
  compromise recovery. Synchronous also offers EXTRA. Keep ShortNames and
  LongNames independent because the driver also uses LongNames in metadata.
  Connection-only prompts omit presets and journal changes. ForceOEMCP is
  DSN policy. A connection string can still supply JournalMode.
- Keep [default C types](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/default-c-data-types)
  consistent with reported SQL types. [SQLNativeSql](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlnativesql-function)
  translates without execution. NOSCAN remains an application attribute.
  Add independent compatibility options only for demonstrated client needs.
  Alpha.20 supports statement Query Timeout in seconds (zero disables it),
  including the legacy statement options. Each prepare, execute, direct
  execution or fetch call starts a fresh budget. Application think time
  between fetches is excluded. The maximum is 4294967295 seconds (01S02
  on adjustment). SQLite checks progress every 1000 VM instructions and
  during lock waits. Long callbacks or I/O can delay interruption. An
  observed query deadline reports HYT00 (S1T00 for ODBC 2), cancellation
  reports HY008. Lock Timeout in ms limits each SQLite busy sequence and
  retains the database-locked diagnostic when it wins. After interrupted
  DML the driver checks whether SQLite rolled back the transaction.
  The bundled engine has no supported password codec.

The main Windows driver module at alpha.8 has no Cadence/OrCAD executable-name
conditional. It did have upstream detection of Excel/MS Query, which switched
catalog metadata by executable prefix. The alpha.9 change exposes that behavior
without adding application detection for any other executable. This review
covers the main driver, DSN dialog and documented fork features, not an exhaustive
audit of optional SQLite2 modules or all upstream drivers.

## Catalog mode acceptance

The [Windows client runner](cis-fork/tests/ODBC-ACCEPTANCE.md#catalog-mode-and-saved-connections)
logs the 53 original alpha.9 groups, eight empty-mode cases and 32 replays
on two disposable files. The DSN and completed connection string can select
different modes after a DSN edit. The **Use DSN database only** option
controls the file selection independently of the catalog mode.

Manual GUI checks:
1. Create a unique new test DSN, select a disposable database, and confirm
   Standard is selected. Save and reopen.
2. Select Main catalog, save and reopen. Confirm the registry REG_SZ value
   CatalogMode is Main. Change to Standard, cancel, then reopen: it must
   still be Main.
3. Save each of Standard and Auto and reopen to verify persistence. Check
   the existing ForceOEMCP and UnicodeSearch controls are visible and retain
   their current values. For an existing DSN with absent CatalogMode, the GUI
   must initially display Auto.
4. For the ordinary CIS fixture DSNs, explicitly select Standard (unless
   catalog compatibility is needed), retain their existing encoding and
   preview settings, and run the alpha.8 escape smoke groups with the new
   DLL hash. These remain 4 PASS per profile.
5. In a real Excel or MS Query process, if available, optionally compare Auto
   with Main. That legacy integration requires separate validation; it is not
   covered by the Python harness.

This phase does not correct diagnostic record lifetime, SQLNativeSql/NOSCAN or
SQL_C_DEFAULT. Keep those as separate focused changes.

</details>

<details>
<summary>Parameters and deferred data</summary>

## Alpha.19 synchronous cancellation

SQLCancel requests cancellation on the specified statement. During prepare,
execution and StepAPI fetch, the SQLite progress callback checks the request
every 1000 VM instructions. The busy callback also checks it while waiting
for locks. A canceled operation reports HY008 (S1008 for ODBC 2). The
worker owns diagnostics and SQLite calls. A late request can race with
successful completion. Long individual functions and filesystem operations
can delay observation. Keep handles alive until both calls return.

An idle ODBC 3 cancel preserves the cursor. ODBC 2 retains legacy close
behavior when the connection is available. Cancel during SQL_NEED_DATA
abandons the pending transfer. Start a new execution before providing data.
Query deadlines and lock retry timing are tracked separately.

## Alpha.22 parameter arrays

For parameterized DML the driver skips SQL_PARAM_IGNORE before reading
indicators or requesting data. SQL_ATTR_PARAM_STATUS_PTR receives
SQL_PARAM_SUCCESS for completed sets, SQL_PARAM_ERROR for the first
failed set and SQL_PARAM_UNUSED for skipped or unattempted sets.
Processing stops at the first error. The processed count includes
skipped positions up to and including the failing position.
SQLGetInfo reports SQL_PARC_NO_BATCH for SQL_PARAM_ARRAY_ROW_COUNTS.
SQLRowCount returns one cumulative affected count on successful DML.
Use an explicit transaction and rollback on error for all-or-nothing
writes. Earlier successful sets may already be committed in autocommit.

## Alpha.23 parameter binding offsets

SQL_ATTR_PARAM_BIND_OFFSET_PTR supplies a byte offset applied to the
original input data and length/indicator addresses for each execution.
Changing the pointed-to value requires no rebinding. Column-wise binding
uses the value width and SQLLEN width independently. Row-wise binding
uses the same record stride for both. The offset leaves the operation,
status and processed arrays and SQLParamData tokens unchanged.

## Alpha.24 deferred parameter arrays

On SQL_NEED_DATA, SQL_ATTR_PARAMS_PROCESSED_PTR identifies the current
one-based parameter set, including skipped positions in the numbering.
SQLParamData returns the original parameter token. Use both values to
select the input for SQLPutData. See [ODBC parameter arrays](https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/using-arrays-of-parameters?view=sql-server-ver17).

</details>

<details>
<summary>Bindings, descriptors and cursor operations</summary>

## Alpha.25 binary input

SQL_C_BINARY with SQL_DATA_AT_EXEC accumulates SQLPutData chunks in
memory until SQLParamData advances. The original binding buffer size
does not limit the payload. Empty BLOB and SQL_NULL_DATA remain distinct.
This version reported SQL_NEED_LONG_DATA_LEN=Y. See the
[current policy](cis-fork/COMPATIBILITY.md#deferred-input-length-policy) for 0.3.0-alpha.4 and later.
This change covers binary input only, with no change to text handling.

## Alpha.26 declared binary lengths

SQL_C_BINARY input using SQL_LEN_DATA_AT_EXEC must match the declared
byte count. [SQLPutData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlputdata-function?view=sql-server-ver17)
rejects excess bytes with 22001. [SQLParamData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlparamdata-function?view=sql-server-ver17)
reports 22026 if the transfer ends early. The failed set is not executed.
Start a fresh execution to reuse the statement. A mismatch does not undo
previously executed sets. SQL_DATA_AT_EXEC retains variable-length input.

## Alpha.27 variable text input

SQL_C_CHAR and SQL_C_WCHAR input with SQL_DATA_AT_EXEC accumulates
SQLPutData chunks in memory. SQLParamData finalizes the complete value
using the configured narrow encoding or wide conversion. SQL_NTS applies
to each chunk separately. An incomplete final SQLWCHAR byte count fails
with HY090. Declared-length text and ordinary bindings remain unchanged.

## Alpha.28 declared text length

For SQL_C_CHAR and SQL_C_WCHAR with SQL_LEN_DATA_AT_EXEC, declare
the total source byte count before conversion, excluding terminators.
SQL_NTS applies to each chunk. As for binary input, excess bytes
fail at SQLPutData (22001), and short transfers fail at SQLParamData
(22026). The failed row is skipped. Use SQL_DATA_AT_EXEC for variable
lengths where supported.

## Alpha.29 embedded NUL in deferred text input

Explicit SQLPutData byte counts preserve embedded U+0000 in SQL_C_CHAR
and SQL_C_WCHAR text through conversion and SQLite binding. SQL_NTS
still ends each chunk at its first NUL. Verify storage with hex(payload).
This change covers input only. SQLite string operations and text output
may still stop at an embedded NUL.

## Alpha.30 embedded NUL retrieval

SQLGetData preserves embedded U+0000 when reading SQLite TEXT as
SQL_C_CHAR or SQL_C_WCHAR in buffered and StepAPI results. Use byte
indicators to consume the data. C string functions stop at the first
NUL. SQLite SQL string functions are unchanged.

## Alpha.31 directly bound text

SQLBindParameter preserves embedded and trailing U+0000 with an explicit
source byte count when converting SQL_C_WCHAR or Windows code-page
SQL_C_CHAR to UTF-8. SQL_NTS still stops at the first NUL. A zero
length stores empty text and SQL_NULL_DATA stores SQL NULL.

## Alpha.32 wide result buffers

When retrieving SQL_C_WCHAR text, only whole SQLWCHAR units count
toward capacity, including the terminator. On Windows a five-byte
buffer holds one UTF-16 code unit and a terminator. The spare byte
is untouched. SQLGetData advances by the payload bytes actually copied.

## Alpha.33 function reporting and rowset checks

SQLGetFunctions reports SQLSetScrollOptions as unsupported. The driver
returns an error for that unimplemented function. Static rowset fetches,
partial rowsets and position bounds are covered by Windows acceptance tests
for row-wise and column-wise bindings. Further positioned update, bulk,
descriptor and capability checks remain in the next acceptance block.

## Alpha.34 positioned and bulk operations

Static cursors support SQL_ADD, SQL_UPDATE_BY_BOOKMARK,
SQL_DELETE_BY_BOOKMARK and SQL_FETCH_BY_BOOKMARK. Bookmark fetch reads
the cached result snapshot. See alpha.53 for explicit SQL_REFRESH.
Re-execute the query to observe subsequent database changes. After a
bulk operation, fetch a rowset again before using SQLSetPos.

Positioned changes require direct columns from one base table and all
primary key columns in the result. Bookmark updates and deletes require
a projected SQLite INTEGER PRIMARY KEY alias. For keyless and WITHOUT
ROWID results, bookmarks identify cached result positions and can be
used for reading, not bookmark-based writes. Forward-only StepAPI
cursors do not support these writes.

Row statuses and counts describe individual results. A write failure
stops the batch, preserving earlier successful changes. The caller
controls transaction commit or rollback. ReadOnly rejects writes.
Support requires a build with SQLite column metadata enabled.

## Alpha.35 descriptor subset

SQLGetDescField and SQLGetDescRec expose automatic descriptors and
basic result metadata. Application descriptors support SQLSetDescField,
SQLSetDescRec and SQLCopyDesc for binding records. Buffer pointers are
borrowed. Keep their storage alive through execution and fetch.
SQLFreeHandle restores the automatic application bindings.

Alpha.35 supported one attachment at a time. Copy records
within a connection. Array header settings were statement-local and
were accessible while attached. Alpha.35 initially required a combined length/indicator buffer.
Implementation records are read-only. Parameter metadata derives from
existing bindings, with VARCHAR as the fallback. Extended metadata,
datetime subtypes and bookmark record zero are outside this subset.

## Alpha.36 legacy ODBC calls

SQLParamOptions sets the parameter array size and processed count pointer.
SQLSetScrollOptions accepts SQL_CONCUR_READ_ONLY and SQL_CONCUR_VALUES.
Requests for SQL_CONCUR_LOCK or SQL_CONCUR_ROWVER use the same substitution
as SQLSetStmtAttr starting with alpha.368. SQL_ROWSET_SIZE controls
SQLExtendedFetch separately from SQL_ATTR_ROW_ARRAY_SIZE. Read-only
cursor concurrency restricts positioned and bulk writes on that cursor.
Use Open read-only in the registered DSN to restrict writes to the main database.

## Alpha.37 connection discovery and metadata

SQLBrowseConnect accepts a configured DSN or a driver followed by a
Database attribute. Missing database information returns SQL_NEED_DATA.
SQLDisconnect discards pending input. Use simple semicolon-separated
attributes without embedded semicolons. Connection handling uses the
same noninteractive path and Windows code page as SQLDriverConnect.

SQLSetCursorName checks duplicate names on a connection and supports
up to 255 characters. SQLGetCursorName reports the full length on
truncation. Cursor names do not implement WHERE CURRENT OF.
Before alpha.201 SQLColumnPrivileges returned only the eight-column schema.

Implementation row descriptors expose labels, table and column origins,
catalog, schema, unsigned and auto-increment flags. Read bookmark record
zero when bookmarks are enabled. Bind it through SQLBindCol. ODBC 3
date, time and timestamp records expose SQL_DATETIME and the subtype.

### Alpha.38 application descriptor buffers

SQLSetDescRec, SQLSetDescField and SQLCopyDesc preserve independent
SQL_DESC_INDICATOR_PTR and SQL_DESC_OCTET_LENGTH_PTR for bound data
columns and input parameters. Combined bindings remain supported.
On fetch, NULL sets only the indicator. Other values set it to zero
and report the byte length separately. On input, SQL_NULL_DATA in the
indicator takes precedence over the length, including deferred lengths.

### Alpha.39 shared application descriptors

Statements on one connection may share an explicit ARD or APD in the
same role. Binding changes, unbind/reset, array size, stride, offset and
operation pointers apply to all associations. Keep application buffers
alive and consume fetched data before another statement reuses them.
Result positions, implementation descriptors and execution storage stay
local to each statement. Freeing the descriptor restores automatic
bindings. Finish deferred parameter transfers before editing the APD.

Mixed ARD/APD associations, cross-connection copies and sharing bookmark
record zero are outside this subset. Through alpha.39 SQLCopyDesc copied records only.
Dynamic and keyset cursors remain unsupported.

### Alpha.40 application headers and release

Configure array size, bind type, bind offset and operation pointer on
unattached application descriptors. SQLCopyDesc between application
descriptors on one connection stages these fields with the records.
Pointers still refer to application-owned buffers. Freeing a shared
descriptor stages all automatic bindings before switching any statement.
Pending Windows verification of implicit release, explicitly detach each
statement with SQL_NULL_HDESC before freeing the shared descriptor.

### Alpha.41 metadata and variable bookmark bindings

IRD fields include display size, type names, literal delimiters, search
and update attributes, row version and naming flags. Numeric precision,
radix and length use the result metadata rules. Case sensitivity is
reported by character type and does not inspect custom collations.
Writable status is unknown unless the column is known to be read-only.
IPD fields report input direction, unnamed parameters, numeric radix,
fixed precision scale and character case sensitivity.

With SQL_UB_VARIABLE enabled, use SQLSetDescRec or SQLSetDescField on
record zero of the attached ARD. Use SQL_C_VARBOOKMARK and at least eight
bytes. SQLCopyDesc between ARDs copies the borrowed bookmark pointers.
Record zero is excluded from SQL_DESC_COUNT. Fixed bookmark binding still
uses SQLBindCol. On Windows explicitly detach shared descriptors before
release. Both single-detach orders also passed the alpha.40 focused run.

### Alpha.42 mixed application descriptors

On a single connection an explicit descriptor can be the ARD of a
reader and the APD of a writer. Bind columns and input parameters to
the same application buffers. Descriptor records, array size, stride,
offset and operation pointers are shared. Statement positions, SQL
parameter metadata, processed counts and result status arrays stay
private. For a partial batch set SQL_ATTR_PARAMSET_SIZE to the number
of rows fetched before executing the writer. This also changes the
reader's array size. Restore the desired size before another batch.

Consume the input before reusing the buffers. While SQLParamData is
waiting for input, a competing fetch or positioned operation returns
HY010. Finish the transfer before rebinding or detaching. Explicitly
detach both statements before freeing the descriptor on Windows.
Cross-connection descriptor copies remain unsupported.

### Alpha.43 static cursor navigation

SQLFetchScroll relative offsets count individual rows from the beginning
of the current rowset. SQLSetPos does not move that origin. NEXT advances
past the previous batch and PRIOR uses the new array size. When a backward
move overlaps the beginning, the driver returns the first batch with
SQL_SUCCESS_WITH_INFO and 01S06 where required by ODBC. Offsets retain
SQLLEN width. Positioned SQL using WHERE CURRENT OF is still unsupported.

### Alpha.44 positioned SQL (full metadata builds)

Use SQLSetCursorName on a static, writable statement before SELECT.
Fetch a rowset and optionally use SQLSetPos(SQL_POSITION). Execute on
another statement on the same connection, for example:

    SELECT v,id FROM parts ORDER BY id
    UPDATE parts SET v=? WHERE CURRENT OF PartRows
    DELETE FROM parts WHERE CURRENT OF PartRows

Each execution resolves the name and position again. The source must
select * or direct columns including a single INTEGER PRIMARY KEY from
one unqualified main or TEMP table. Optional ORDER BY accepts one column.
UPDATE accepts one projected non-key column and a parameter, integer,
quoted text or NULL. Double-quoted identifiers are supported. Filters,
joins, aliases, expressions, multiple assignments, attached schemas and
FOR UPDATE are outside this subset. Unrecognized syntax goes to SQLite.
Unknown cursors report 34000, missing positions 24000, read-only cursors
HY092 and unsupported targets HYC00.

The static result is a snapshot. Requery after changes. Matching uses
the saved key only. Do not reuse deleted keys or replace the table while
the cursor is open. Use a transaction when concurrent changes matter.

### Alpha.45 composite keys and filtered static cursors

WHERE CURRENT OF now accepts a complete primary key in any projection
order, including WITHOUT ROWID tables. Every component must have SQLite
storage class INTEGER or TEXT. NULL, REAL, BLOB, missing components and
updates to key columns are rejected with HYC00. The driver binds each
key separately after application parameters, preserving embedded NULs
and using binary text comparison. Static keyed results retain one extra
byte per allocated result cell to distinguish SQLite storage classes.

The source SELECT can filter by comparisons between a column and a
parameter, quoted string, integer or NULL, joined by AND. ORDER BY can
list several columns with optional ASC/DESC. For example:

    SELECT v,rev,part FROM stock WHERE rev=2 AND v>=3 ORDER BY part,rev DESC
    UPDATE stock SET v=? WHERE CURRENT OF PartRows

The single-table, single-assignment and snapshot restrictions of
alpha.44 still apply. Filters select the snapshot. Writes match the
saved key and do not re-evaluate the original filter.

### Alpha.46 exact REAL and BLOB key matching

WHERE CURRENT OF and SQLSetPos now bind the original static row key
using its SQLite storage class. REAL keys retain the original double
alongside the display string. BLOB keys are decoded from the internal
hex representation, preserving zero bytes and distinguishing an empty
BLOB from empty TEXT. This applies to key matching, including composite
keys on WITHOUT ROWID tables. It does not change the format returned
by SQLGetData or the integer bookmark requirements of SQLBulkOperations.

Both paths reject a NULL key component with HYC00. SQLite can store
several rows with the same NULL-containing primary key on ordinary
rowid tables, so such a key cannot reliably identify one row.

### Alpha.47 multi-column positioned UPDATE

A positioned UPDATE can assign several distinct projected non-key
columns in one SQLite statement. For example:

    UPDATE parts SET qty=?, price=1.25e2, note=NULL WHERE CURRENT OF PartRows

SQLNumParams counts only application markers, in SET order. The driver
checks the entire list before writing. Duplicate columns, missing
projections and key assignments return HYC00. SQLite applies its usual
constraint and conflict handling to the resulting UPDATE.

Assignments and simple source filters accept a marker, NULL, quoted
text, signed decimal numbers with optional fraction or exponent, and
SQLite hexadecimal BLOB literals including X''. Expressions, joins and
aliases remain outside this subset. Snapshot and key restrictions from
the previous versions still apply.

### Alpha.48 cursor state and legacy option widths

SQL_ATTR_ROW_NUMBER reports zero without a current row, the first row
of a fetched batch, or the selected static row after SQLSetPos. The
legacy SQL_ROW_NUMBER option uses the same position. SQLGetStmtOption
uses SQLULEN for SQL_ROWSET_SIZE, SQL_MAX_ROWS and SQL_MAX_LENGTH.
SQLSetStmtOption retains the complete SQL_MAX_ROWS value on Win64.

Request SQL_ATTR_CURSOR_SENSITIVITY = SQL_INSENSITIVE before execution
for a materialized snapshot even on StepAPI connections. Since alpha.368,
this selects a static read-only cursor. Memory use scales with result size.
SQL_UNSPECIFIED clears the fixed snapshot requirement while retaining
the concurrency mode. Request SQL_CONCUR_VALUES to resume cursor writes.
SQL_SENSITIVE requests a dynamic cursor subject to query eligibility.

Keep using explicit detach for a descriptor shared by two statements
through the Windows Driver Manager.

### Cursor limits and counts since alpha.370

Set SQL_ATTR_MAX_ROWS before execution. Zero returns all rows. A nonzero
limit also bounds catalog results, including SQLColumns and SQLGetTypeInfo.
Applications that page through metadata must clear the limit or use a
separate statement for the full catalog. Filtering and sorting precede
the catalog limit. SQLite still performs all writes with RETURNING.

SQL_DIAG_CURSOR_ROW_COUNT is -1 during a forward-only StepAPI scan.
At the bound, the driver releases the SQLite reader without an extra
fetch. SQLGetData can still read the last single row. Without a bound,
the total becomes known when SQLite reports the end. Finish or close
partially read results promptly. An explicit transaction or another
reader can still keep locks. See the [cursor tests](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-limits-on-alpha370).

## Alpha.49 statement length limits

SQL_ATTR_MAX_LENGTH and legacy SQL_MAX_LENGTH share a per-statement
SQLULEN. Set it before fetching. Zero (default) disables the cap.
For text retrieval the driver limits UTF-8 source bytes to a complete
character boundary before conversion. SQL_C_BINARY retrieval of BLOBs
limits decoded bytes. Lengths describe the resulting C payload.
A smaller client buffer can still produce 01004 and SQLGetData chunks.
The cap does not reduce snapshot memory, alter keys or constrain numeric
conversions. It is not a general limit on all type conversions.

## Alpha.50 connection defaults for new statements

The driver accepts SQL_MAX_ROWS, SQL_MAX_LENGTH and SQL_RETRIEVE_DATA
on its legacy connection option and corresponding attribute entry points.
Defaults are unlimited rows, unlimited length and SQL_RD_ON. New statements
copy the current settings at allocation. Existing handles keep their own
values. Limits use SQLULEN. An invalid retrieval mode leaves the default
unchanged. Driver Managers can intercept these calls. For portable ODBC 3
applications set the attributes directly on each statement.

## Alpha.51 cursor defaults

After connecting, the driver also accepts SQL_QUERY_TIMEOUT (seconds),
SQL_CURSOR_TYPE, SQL_CONCURRENCY and SQL_USE_BOOKMARKS as defaults for
subsequent statement allocations. Timeout reads reflect the configured
query timeout. The driver clamps oversized timeouts to UINT32_MAX.
Ineligible dynamic and keyset requests select a static cursor with 01S02.
See [concurrency defaults](cis-fork/COMPATIBILITY.md#concurrent-positioned-updates). Cursor read-only mode
restricts positioned changes and does not make the database read-only.
Legacy statement option calls now support SQL_USE_BOOKMARKS too.
Driver Managers may handle these options independently.

## Alpha.52 extended fetch and binding defaults

New statements inherit SQL_ROWSET_SIZE (default 1), SQL_BIND_TYPE and
SQL_ATTR_PARAM_BIND_TYPE (default column-wise) from the driver connection.
SQLExtendedFetch uses the inherited rowset size independently of the ODBC 3
SQL_ATTR_ROW_ARRAY_SIZE. Changing a connection default leaves allocated
statements unchanged. The driver accepts both strides as SQLULEN values
through its legacy statement options. Driver Managers may intercept these
options. Use statement attributes for portable ODBC 3 code.

## Alpha.53 explicit SQL_REFRESH

SQLSetPos with SQL_REFRESH reloads the selected row or current batch
by its complete projected primary key. It updates the cached values used
by SQLGetData and bound output without rerunning the original query.
Order and membership remain fixed. Changes are visible subject to the
current SQLite transaction. Each selected row incurs one indexed lookup
using a statement prepared once per refresh call.

Eligible static cursors use the simple direct SELECT subset described
for CURRENT OF on main or temp tables. Read-only cursors are eligible.
SQL_INSENSITIVE, complex queries, missing or NULL key components and
ambiguous table resolution retain the cached values. SQL_FETCH_BY_BOOKMARK
continues to read the cache. No new DSN option is required.

A missing key marks the current slot SQL_ROW_DELETED. Its previous buffer
contents are not valid data. Inspect row status before reading. New rows
are excluded. A reused primary key identifies the replacement row.
Reexecute the query to rebuild membership or reevaluate filters and order.

## Alpha.54 deleted static rows

Once SQL_REFRESH observes a missing key, or a positioned or bookmark
delete succeeds on a cached row, that slot retains SQL_ROW_DELETED
across scrolling in the same keyed static result. Fetch leaves its bound
data untouched. SQLGetData and targeted refresh, update or delete on that
slot report HY109. Whole-rowset operations skip deleted slots. A stale
bookmark cannot update or delete a replacement in this result.

Reexecute to see replacements or rows restored by rollback. A delete
and reinsertion between observations remain indistinguishable from an
update when the key is identical. Independent cursors have separate caches.

## Alpha.55 scroll and snapshot defaults

After connecting, driver-level SQL_ATTR_CURSOR_SCROLLABLE selects static
or forward-only cursors for future statements. SQL_ATTR_CURSOR_SENSITIVITY
accepts SQL_INSENSITIVE for a fixed snapshot or SQL_UNSPECIFIED for normal
behavior. SQL_SENSITIVE requests a dynamic cursor.
Existing statements retain their settings. These connection defaults are
driver extensions. Driver Managers may intercept them. For portable use,
set both attributes on each statement before execution.

Legacy statement options now validate cursor type, concurrency and data
retrieval at full pointer width. Invalid cursor modes report HY024 in
ODBC 3 without changing the selected mode.

## Alpha.56 opt-in keyset cursors

Request SQL_CURSOR_KEYSET_DRIVEN before execution. The full keyset
(SQL_ATTR_KEYSET_SIZE = 0) fixes order and membership at execution.
Each fetch reloads live rows by primary key, including relative zero and
bookmark fetches. Deletions retain slots. Inserts require reexecution.
Visibility follows the current SQLite transaction. A reused key cannot
be distinguished from an update until a deletion is observed.

The driver keeps the full materialized result plus typed keys and performs
one lookup per live row using a prepared statement per batch. Eligible
queries follow the alpha.53 simple SELECT rules with complete non-NULL
keys. Complex queries, missing keys and SQL_INSENSITIVE requests fall
back to static with 01S02 at execution. Read SQL_ATTR_CURSOR_TYPE after
the warning. A changed source during fetch can fail with HY000.
Dynamic cursors, SQL_SENSITIVE and partial keysets remain unsupported.

Changing cursor mode on an open result reports 24000. SQLMoreResults
discards the current result before returning SQL_NO_DATA.

## Alpha.57 cursor lifetime

After a keyset request falls back to static at execution (01S02),
closing the result restores the requested keyset type for reuse.
SQLCloseCursor returns 24000 without an open cursor. Empty and exhausted
results remain open until closed. SQLFreeStmt(SQL_CLOSE) can be repeated.

## Alpha.58 opt-in dynamic cursors

Request SQL_CURSOR_DYNAMIC or SQL_SENSITIVE before execution, on the
statement or as a connection default. Both select a scrollable dynamic
cursor. SQLSetScrollOptions also accepts SQL_SCROLL_DYNAMIC.

Use a single unqualified table, direct columns including its INTEGER
PRIMARY KEY rowid alias, and ORDER BY that key ASC or DESC. Simple
literal comparisons joined by AND are supported. Parameters, bookmarks,
a nonzero maximum row count or unsupported query shapes select a static
cursor with 01S02 until result release. Sensitivity then reads as
SQL_UNSPECIFIED. Existing default cursors are unchanged.

Each fetch materializes the query again within SQLite transaction
visibility. Allow memory for two result sets and a full scan per fetch.
Prefer row arrays for small interactive results. NEXT continues strictly
past the last key delivered, even after deletion or end of data.
Inserts behind the continuation key require scrolling back. A changed key
acts as a deletion and insertion. A missing source returns HY000.

## Alpha.59 limited results

SQL_ATTR_MAX_ROWS no longer forces dynamic cursors to static. Each
fetch sees the first N rows in current key order using the limit saved
at execution. Deleting a row can bring a later key into that range.
Zero selects unrestricted results. Re-executing a prepared query after
reaching its limit starts at the beginning, including for static cursors.

## Alpha.60 dynamic parameters and bookmarks

Simple dynamic WHERE comparisons accept positional markers for one input
set. The result owns converted values until close. Changing input buffers
or resetting parameter bindings cannot alter the active filter. Re-execution
reads the current bindings. Budget additional memory for text and BLOB data.

SQL_UB_VARIABLE uses the projected 64-bit integer key. SQL_FETCH_BOOKMARK
and SQLBulkOperations(SQL_FETCH_BY_BOOKMARK) refresh the filtered result
before locating keys. Offsets follow current key order. A missing key gives
SQL_NO_DATA on scroll and a row error on bulk fetch. Fixed bookmarks and
multiple parameter sets retain static fallback with 01S02.

## Alpha.61 dynamic bookmark writes

Dynamic SQLBulkOperations updates and deletes refresh the filtered result
once per batch. Each key must belong to that result including the row limit.
A missing key stops writes with HY109. Earlier successful slots count toward
the processed total and remain subject to the caller's transaction.
Membership is checked at batch start, without isolation from concurrent
changes between the read and writes. SQL_ADD returns inserted keys even
when the next fetch excludes them. SQLGetInfo reports all four bulk flags.

## Alpha.62 dynamic positioned writes

SQLSetPos refresh, update and delete and WHERE CURRENT OF check original
keys against the current dynamic filter and row limit. A removed member
keeps its slot until refetch. Refresh reports SQL_ROW_DELETED and single
row writes return HY109. Whole-rowset writes skip removed slots. A new
fetch rebuilds membership. Both key orders are supported.

Each check materializes one additional result. As for bookmark writes,
the check does not lock out other connections between reading and writing.

## Alpha.63 dynamic end and resume

Scrolling past the end by absolute, relative or bookmark offset records
the last visible key in query order. NEXT can then see later insertions
past that key. RELATIVE 0 at the end preserves this boundary even after
the key is deleted. With no prior key, NEXT can read the first rows
inserted into an empty result. Scroll back to see earlier insertions.

## Alpha.64 bookmark diagnostics

This supersedes the alpha.60 missing-key behavior. SQLFetchScroll returns
HY111 for a null bookmark pointer or a bookmark absent from the result.
A valid bookmark with an offset outside the result still gives SQL_NO_DATA.
A failed dynamic lookup preserves the continuation key for NEXT.
Disabled bookmarks, invalid orientations and non-NEXT requests on a
forward-only cursor return HY106 in ODBC 3. Legacy fixed bookmarks in
SQLExtendedFetch still use the offset argument.

## Alpha.65 fixed bookmarks

Use SQLULEN for fixed bookmark values and arrays (8 bytes on Windows
x64), including SQL_ATTR_FETCH_BOOKMARK_PTR and SQL_GET_BOOKMARK.
Update any callers using four-byte buffers on x64 before upgrading.
SQLBindCol, SQLGetData, ARD record zero and the legacy statement option
use zero-based positions. SQLExtendedFetch accepts the saved position
as its bookmark argument on scrollable cursors. Forward-only cursors
number successive rows across fetches but still require NEXT.
Variable bookmarks continue to use eight opaque bytes.

## Alpha.66 forward bookmarks

SQLGetData on column zero returns the first bookmark of a successful
forward-only batch, including a partial final batch. The driver retains
the variable key independently of the application buffer. Without a
projected rowid alias, ordinal bookmarks advance across StepAPI fetches.
After SQL_NO_DATA the current bookmark is unavailable (24000).

## Alpha.67 SQLGetData cursor state

For ordinary columns on forward-only cursors, use SQLBindCol for
multirow fetches or request one row per fetch for SQLGetData.
The driver returns HY109 for a forward batch requested with size above
one, even for a partial batch or after resizing. Bookmark column zero
remains available. Scrollable cursors support SQLSetPos and SQLGetData.
An unpositioned result returns 24000 and negative buffer lengths return
HY090 in ODBC 3. An actual NULL still reports SQL_NULL_DATA.

### Position-only fetches since alpha.371

Set SQL_ATTR_RETRIEVE_DATA to SQL_RD_OFF to advance with SQLFetch,
SQLFetchScroll or SQLExtendedFetch and receive bookmarks, row counts
and status. Ordinary bound values and length or indicator fields stay
untouched. SQLite still evaluates the query and the driver retains its
normal cursor data. This option controls delivery to application buffers.

Use SQLGetData for an explicit column read. For a scrollable rowset use
SQLSetPos with SQL_POSITION to select a row first. SQL_REFRESH fills the
selected bindings and SQL_FETCH_BY_BOOKMARK fills the requested slots,
including when SQL_RD_OFF is still set. Earlier versions could report
success without copying data in these calls. Applications that need only
the position should use SQL_POSITION. Set SQL_RD_ON to resume automatic
delivery at the next fetch.

Scrollable catalog results support positioning, refresh from the cached
catalog and reading by ordinal bookmarks. Rerun the catalog function for
new schema information. Catalog writes remain unavailable.
See the [test matrix](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-retrieval-on-alpha371).

### Cursor lifetime since alpha.372

Changing from autocommit to manual transactions keeps a StepAPI reader
open, even before its first fetch. Commit, rollback and enabling
autocommit preserve the cursor position and partially read column.
SQL_BOOKMARK_PERSISTENCE reports SQL_BP_SCROLL and, when transactions
are enabled, SQL_BP_TRANSACTION. Use a scrollable cursor to reposition.
Obtain fresh bookmarks on each execution. An identical key can produce
the same bytes again, including after a row has been replaced.

These guarantees concern the open result. They do not freeze a live
cursor's data or prevent another writer from changing a row. Avoid
[changing the scanned table on the same connection](https://sqlite.org/isolation.html)
while stepping through it. A schema rollback can interrupt a pending
[SQLite read](https://sqlite.org/lang_transaction.html).

An empty result and SQL_NO_DATA from SQLFetch both leave a cursor open.
Call SQLFreeStmt(SQL_CLOSE) or SQLCloseCursor before SQLExecute, including
for writes with RETURNING. An attempt to repeat SQLExecute while the
cursor is open returns 24000. SQLFreeStmt(SQL_CLOSE) also works when
already closed. SQLCloseCursor in that state returns 24000.
After a failed input conversion, correct the parameter and retry directly.
Prepare the SQL again after using the same handle for a catalog result.
See the [cursor lifetime tests](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-lifetime-on-alpha372).

### Statement replacement since alpha.373

SQLPrepare and SQLExecDirect return 24000 while a cursor is open. This
includes catalogs, empty results and a fetch that returned SQL_NO_DATA.
SQLExecute on an explicitly prepared statement follows the same rule.
A row count with more commands or active parameter sets pending also
blocks these calls. A final row count permits reuse. A PRAGMA assignment
that returns no columns completes without opening a cursor.

Use SQLMoreResults to continue a batch. Use SQLFreeStmt(SQL_CLOSE) to
discard the remaining results and commands. A rejected replacement
leaves the driver's result and parameter bindings in place. Some managers
can change their own statement state after forwarding the error. For
portable recovery close the result and prepare the intended SQL again.

SQLExecDirect does not establish a reusable preparation. A subsequent
SQLExecute returns HY010 in ODBC 3 or S1010 in ODBC 2. Applications that
previously used this sequence to repeat a write should prepare it once
with SQLPrepare and then call SQLExecute for each intended execution.
See the [acceptance matrix](cis-fork/tests/ODBC-ACCEPTANCE.md#statement-replacement-on-alpha373).

### Catalog state since alpha.374

All eleven catalog functions check the statement before replacing its
SQL. Calling one on an open query or catalog returns 24000, including
before the first fetch and after SQL_NO_DATA. This also covers empty
procedure catalogs. A result with further commands or active parameter
sets pending has the same protection. An outstanding request for input
data retains the usual sequence error and the original parameter token.

Use another statement handle to inspect metadata while reading rows.
To reuse the current handle, call SQLMoreResults to process remaining
commands or SQLFreeStmt(SQL_CLOSE) to discard them. A final update
count permits a catalog call immediately.

The driver preserves the original result when it rejects the operation
for invalid cursor state. Once a catalog operation is allowed to start
in the driver, it replaces the previous preparation even if conversion
of a filter later fails. Prepare the intended SQL again before calling
SQLExecute. See the [catalog tests](cis-fork/tests/ODBC-ACCEPTANCE.md#catalog-state-on-alpha374).

### Cursor close since alpha.375

| Current result | SQLCloseCursor | SQLFreeStmt(SQL_CLOSE) | SQLMoreResults |
| --- | --- | --- | --- |
| Open cursor, even empty or exhausted | Close and discard the rest | Close and discard the rest | Discard unread rows and advance |
| Row count, including zero or unknown | 24000, leave the result in place | Discard the count and the rest | Advance |
| Allocated, prepared or already closed | 24000 | Success | SQL_NO_DATA |
| Waiting for parameter or column data | HY010 | HY010 | HY010 |

With MultiStatements enabled, **advancing can execute another write**.
Alpha.374 incorrectly accepted SQLCloseCursor at a batch row count
and dropped the rest of the batch. Applications that relied on this
must use SQLFreeStmt(SQL_CLOSE) to stop. Neither close operation rolls
back completed writes. Explicit preparations and bindings survive close.

During an update with deferred column data, finish the transfer or
call SQLCancel before closing. After a SQLite error while fetching a
StepAPI result, the cursor still needs to be closed or advanced. The
failed run has no more commands to execute. SQLMoreResults returns
SQL_NO_DATA. Repeating SQLExecute starts a prepared batch from the
beginning. See the [close tests](cis-fork/tests/ODBC-ACCEPTANCE.md#cursor-close-on-alpha375).

## Alpha.68 SQLGetData streams

Consecutive reads of a completed column return SQL_NO_DATA until another
column is read successfully or the cursor is repositioned. A zero-byte
probe with a valid buffer reports the remaining nonempty text or binary
length and 01004 without advancing. Variable bookmarks support partial
reads. A NULL value requires an indicator (22002).

## Alpha.69 Bound NULL indicators

When a bound column returns NULL without an indicator, the driver
reports 22002 and leaves that field untouched. Fetch marks the affected
row SQL_ROW_ERROR and continues the batch. Mixed batches return
SQL_SUCCESS_WITH_INFO. If every fetched row lacks a required indicator,
fetch returns SQL_ERROR. Bind an SQLLEN indicator to accept NULL.

## Alpha.70 Fetch diagnostic locations

SQLGetDiagField exposes SQL_DIAG_ROW_NUMBER (SQLLEN) and
SQL_DIAG_COLUMN_NUMBER (SQLINTEGER) for the retained statement record.
Bound fetch conversion diagnostics use one-based rowset and column
positions, with column zero for bookmark binding errors. Unassociated
records return -1 for both fields. The driver still retains one record.
Use the row status array to identify all affected rows.

## Alpha.71 Multiple fetch diagnostics

Bound fetches now retain successive located diagnostics in encounter
order. SQL_DIAG_NUMBER counts the retained records. SQLGetDiagRec and
SQLGetDiagField support repeated indexed reads independently of the
sequential SQLError cursor. The next ordinary statement call clears
the records. History is limited by the signed record index (32767)
and available memory. On allocation failure intermediate records may
be lost. Consult row statuses for the complete set of affected rows.

## Alpha.72 Write diagnostic locations

SQLSetPos and SQLBulkOperations report the one-based failing rowset slot.
Invalid bookmarks identify column zero. Input binding errors identify
the projected column. Parameter array execution errors report the
one-based failing set. When SQLite cannot identify a single input,
the driver reports SQL_COLUMN_NUMBER_UNKNOWN (-2). Writes still stop
on the first failure. Bookmark reads can report multiple invalid slots.

## Alpha.73 Execution SQLSTATE

Statement execution reports 23000 for SQLITE_CONSTRAINT and 25006
for SQLITE_READONLY, matching positioned and bulk writes. Applications
that previously matched HY000 for these failures should use the specific
states. The native result code and SQLite message remain available.

## Alpha.74 Parameter input locations

Parameter setup and deferred text or binary transfer failures report the
one-based set and parameter through SQL_DIAG_ROW_NUMBER and
SQL_DIAG_COLUMN_NUMBER. Ignored sets retain their original positions.
A single set has row number 1. SQLite constraints with ambiguous inputs
still report SQL_COLUMN_NUMBER_UNKNOWN for parameter arrays.

## Alpha.75 Deferred parameter sequence

SQLPutData accepts input only for the token returned by SQLParamData.
Supply at least one chunk per token, even for an empty value. Premature
calls and attempts to skip a token return HY010. A second fixed-size
value returns HY019. Combining NULL with another chunk in either order
returns HY020, including a zero-byte chunk. Restart execution after
HY019 or HY020. See [SQLPutData](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlputdata-function?view=sql-server-ver17).

## Alpha.76 Fixed input validation

SQLPutData reads fixed-size values using the resolved C type width.
A valid pointer with a zero length still supplies the whole value.
For fixed inputs, a missing value pointer returns HY009 unless the
indicator is SQL_NULL_DATA. Invalid negative lengths return HY090.
After a rejected value restart execution to request a new token.

## Alpha.77 Structured date and time inputs

DATE_STRUCT, TIME_STRUCT and TIMESTAMP_STRUCT inputs are validated
before text or Julian conversion. Alpha.77 reported invalid fields as
22008 with the input location. For the current target-specific states see
[structured calendar inputs](cis-fork/COMPATIBILITY.md#structured-calendar-inputs).
Accepted years are 0000 through 9999 with Gregorian
leap years. Time fields range from 00:00:00 through 23:59:59 and
timestamp fractions from 0 through 999999999 nanoseconds. Existing
text output precision is unchanged. SQL NULL skips field checks.
Character input and existing database values are unaffected.

## Alpha.78 Temporal read errors

Failed date, time and timestamp conversions now report 22018 instead
of SQL_NULL_DATA. A failed read leaves the destination and indicator
unchanged. SQLGetData can retry the same field as text. Bound fetches
mark the affected rows SQL_ROW_ERROR and continue the batch. Real SQL
NULL still returns SQL_NULL_DATA. MM/DD/YYYY checks the day against
the actual month length. Alpha.78 still initialized the first indicator on binding.

## Alpha.79 Preserved bind indicators

SQLBindCol leaves application buffers untouched when binding columns
and bookmarks. Preset SQL_NTS, SQL_NULL_DATA and explicit lengths
survive binding for SQLBulkOperations. Initialize input indicators
before writing. Fetch writes output at the active row binding offset.

## Alpha.80 Selective writes

SQLSetPos and SQLBulkOperations omit unbound and SQL_COLUMN_IGNORE
columns per row. UPDATE preserves omitted values and rejects an empty
assignment list with 21S02. INSERT uses SQLite defaults, including
DEFAULT VALUES when every column is omitted. SQL_NULL_DATA explicitly
writes NULL. The complete key must still be projected for updates.
The first failed write stops the batch as before.

## Alpha.81 Fixed writes without indicators

SQLSetPos and SQLBulkOperations accept bound non-NULL fixed-size C
values without length pointers. SQL_NULL_DATA and SQL_COLUMN_IGNORE
still require an indicator. Unsupported deferred column markers return
HYC00 before writing that row. Invalid negative fixed indicators return
HY090. Deferred statement parameters via SQLBindParameter are unchanged.

## Alpha.82 Deferred column writes

SQLSetPos and SQLBulkOperations accept SQL_DATA_AT_EXEC and
SQL_LEN_DATA_AT_EXEC on bound insert and update values. On SQL_NEED_DATA
call SQLParamData for the field address (including the bind offset and
row stride), send SQLPutData chunks, then call SQLParamData again until
completion. Keep bindings and row buffers stable throughout the operation.
Send fixed C values once. Text and binary values may span chunks. Use a
single SQL_NULL_DATA for NULL. The [connection policy](cis-fork/COMPATIBILITY.md#deferred-input-length-policy)
controls validation of declared variable lengths.

The driver buffers deferred values for one row and applies complete rows
in order. SQLCancel discards the pending write. Earlier rows remain applied
under autocommit or can be rolled back by the application in a manual
transaction. Use a manual transaction for all-or-nothing batches.

## Alpha.83 Integer result conversion

SQLGetData and bound fetches now parse decimal values for signed and
unsigned 8, 16, 32 and 64 bit integer targets. Leading zeros do not
select octal. Decimal points and exponents are supported. Invalid text
returns 22018 and overflow returns 22003 without replacing the output
with NULL. A nonzero fractional part is truncated toward zero with
01S07. Mixed rowsets carry individual row statuses. SQL_C_BIT and
floating point targets retain their previous conversion rules.

## Alpha.84 Floating point results

Column-wise SQL_C_FLOAT bindings now advance by sizeof(float). Applications
must use contiguous float elements for this binding. SQL_C_DOUBLE continues
to use double elements.

SQLGetData and bound fetches validate the complete decimal literal, including
the optional exponent. Malformed text returns 22018. Overflow and nonzero
values that underflow to zero return 22003. Conversion errors preserve
the output value and length. SQL NULL still reports SQL_NULL_DATA.

## Alpha.85 BIT results

SQLGetData and bound fetches now check the full decimal value for SQL_C_BIT.
Zero and one convert exactly. Other positive values below two truncate toward
zero with 01S07. Negative values and values at or above two return 22003.
Text such as 'true' and 'yes' returns 22018. Applications using those strings
can request text or explicitly map them to 0 and 1 in the query. SQLite TRUE
and FALSE literals already yield integers. DSN flags and input bindings are
unchanged.

## Alpha.86 BIT parameters

For parameters explicitly declared SQL_BIT, numeric and character inputs
must represent exactly zero or one. The driver passes these as SQLite
integers before column affinity applies. NULL remains NULL. Other positive
values below two fail with 22001, negative values and values at or above
two with 22003, and malformed text with 22018. This includes deferred
input and parameter arrays. This check does not infer a parameter type
from the SQLite schema or change positional column writes.

## Alpha.87 Signed integer parameters

Explicit SQL_TINYINT, SQL_SMALLINT, SQL_INTEGER and SQL_BIGINT targets
use signed 8, 16, 32 and 64 bit ranges. Bind SQL_BIGINT for keys outside
the signed 32 bit range. Numeric inputs truncate toward zero and return
22003 on whole digit overflow. Character inputs must represent an exact
integer in range. Loss of digits returns 22001 and malformed input returns
22018. Accepted values reach SQLite as integers before column affinity.
This applies to parameter arrays and deferred inputs. It does not change
the meaning of INTEGER in SQLite table declarations.

## Alpha.88 Floating point parameters

Explicit SQL_REAL parameters use single precision. SQL_FLOAT and SQL_DOUBLE
use double precision. Numeric and character inputs reach SQLite as floating
point values before column affinity. Malformed numeric text returns 22018.
Nonfinite numeric inputs, overflow and nonzero values that round to zero
return 22003. NULL remains NULL. The checks include arrays and deferred
input. SQLite REAL column declarations are unchanged.

## Alpha.89 Floating point writes

SQL_C_FLOAT and SQL_C_DOUBLE inputs now reject NaN and infinities with
22003 for bound columns and parameters regardless of the target SQL type.
The same check applies to deferred data. SQL_NULL_DATA bypasses the value
check. Packed input buffers may have unaligned floating point values.
Bulk writes preserve earlier completed rows and stop on the first error.

## Alpha.90 Packed bindings

The driver copies fixed-size numeric and temporal inputs to aligned storage
before conversion. Parameter array lengths and bound fetch indicators can
reside at odd offsets in packed records. Deferred column tokens still point
to the original application fields. Keep buffers alive through completion.

## Alpha.91 Packed Unicode

SQL_C_WCHAR parameters and bound columns may start at odd byte offsets
in packed records. SQLGetData also supports unaligned result lengths,
including partial bookmark reads. Use explicit byte lengths for embedded
NULs. SQL_NTS still ends at the first zero code unit.

## Alpha.92 Unicode input

Bound SQL_C_WCHAR text parameters and column writes reject unpaired UTF-16
surrogates with 22018. An incomplete code unit returns HY090. With explicit
lengths validation includes data after embedded NULs. SQLPutData chunks with
explicit lengths can split code units and surrogate pairs. The driver checks
the assembled value before writing the row.

## Alpha.93 Unicode results

SQL_C_WCHAR result conversion rejects malformed UTF-8 with 22018.
SQLGetData preserves the output buffer and length on conversion error.
An application can retry as SQL_C_BINARY to inspect the original bytes.
Bound fetches mark failed rows and continue the batch. Embedded NULs
remain part of the value. ANSI conversion is unchanged.

## Alpha.94 Binary retrieval

SQL_C_BINARY preserves SQLite TEXT bytes even when the text looks like
a BLOB literal. The text X'4142' returns seven bytes and the corresponding
SQLite BLOB returns two. SQL_ATTR_MAX_LENGTH counts raw bytes for binary
retrieval even inside a UTF-8 sequence. Character retrieval continues to
respect UTF-8 boundaries.

## Alpha.95 Hexadecimal parameters

SQL_C_CHAR and SQL_C_WCHAR inputs to SQL_BINARY, SQL_VARBINARY and
SQL_LONGVARBINARY parameters are hexadecimal digits. Each pair produces
one byte. A trailing single digit is ignored. Invalid digits return 22018
and exceeding a positive declared binary size returns 22001.
Use SQL_C_BINARY for raw bytes. Empty input produces a zero-length BLOB.
SQL_NULL_DATA still produces NULL. Resuming a deferred parameter preserves
explicit byte lengths of previously converted strings in the same set.

[ODBC character input conversions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-character?view=sql-server-ver17)

## Alpha.96 Raw binary parameters

SQL_C_BINARY input exceeding a positive SQL_BINARY, SQL_VARBINARY or
SQL_LONGVARBINARY parameter size returns 22001. Deferred input checks the
running byte total independently of the binding token size. A zero column
size leaves the target limit unspecified. Direct input without an indicator
or with SQL_NTS ends at the first zero byte, bounded by a positive buffer
length. Supply an explicit byte count to preserve embedded zero bytes.
A zero byte count stores an empty BLOB. SQL_NULL_DATA stores NULL.

## Alpha.97 Text parameter lengths

Direct SQL_C_CHAR and SQL_C_WCHAR inputs keep the binding capacity across
executions. Oversized byte counts that cannot fit the conversion buffers
return 22001 before copying. Retry with a valid length on the same binding.

## Alpha.98 Parameter widths

SQLBindParameter retains SQLULEN ColumnSize and SQLLEN BufferLength through
binding and descriptor reads. Column-wise arrays use the full binding stride.
The SQLite value length and conversion limits still apply to actual data.

</details>

<details>
<summary>Metadata</summary>

## Alpha.99 Column widths

Variable-length SQLBindCol buffers and descriptor octet lengths retain
SQLLEN capacity. Column-wise fetch and positioned writes use the full
stride. Individual SQLite values remain subject to conversion size limits.

## Alpha.100 Datetime descriptor fields

Application descriptors accept SQL_DESC_CONCISE_TYPE for DATE, TIME and
TIMESTAMP or SQL_DESC_TYPE set to SQL_DATETIME followed by the corresponding
SQL_DESC_DATETIME_INTERVAL_CODE. Bind the data pointer last. Missing or
invalid datetime subtypes return HY021 on binding or subtype assignment.
Interval types remain outside this change.

## Alpha.101 Parameter metadata

SQLBindParameter exposes the bound parameter in the IPD before preparation.
SQL_DESC_TYPE_NAME and SQL_DESC_LOCAL_TYPE_NAME return the same canonical
name, or an empty string for unknown types. SQL_DESC_UNSIGNED is false for
signed numeric types and true for nonnumeric types and BIT.

## Alpha.102 Type catalog

SQLGetTypeInfo reports SQL_DATETIME and the date, time or timestamp
subcode in ODBC 3. Non-temporal subcodes are NULL. Alpha.102 reported
10 decimal digits for INTEGER, 24 binary digits for FLOAT and 53 for
DOUBLE. [Alpha.360](cis-fork/tests/ODBC-ACCEPTANCE.md#fixed-numeric-parameter-metadata-on-alpha360)
reports 53 for both FLOAT and DOUBLE to match their binary64 binding.
From [alpha.363](cis-fork/tests/ODBC-ACCEPTANCE.md#floating-point-catalog-precision-on-alpha363),
ODBC 2.x catalogs report 15 decimal digits for these types. ODBC 3.x
catalogs retain 53 bits. SQLColumns reports radix 10 and 2 respectively.
SQLDescribeCol and SQLDescribeParam report 15 decimal digits in both cases.
Binary literal delimiters produce SQLite X'...' syntax.
Each open catalog owns its type codes across calls on other statements.

## Alpha.103 Column catalog

SQLColumns reports temporal subtypes consistently with SQLGetTypeInfo.
CHAR_OCTET_LENGTH now reports bytes for text and binary columns and NULL
otherwise. Unused scale and radix fields are NULL. CHAR_OCTET_LENGTH and
ORDINAL_POSITION use SQL_INTEGER. BUFFER_LENGTH retains the default C
transfer size.

## Alpha.104 Column defaults

SQLColumns returns a NULL indicator for absent defaults, the unquoted
word NULL for DEFAULT NULL, and quoted SQL for string defaults. SQLite
expressions regain parentheses for use in column definitions. COLUMN_DEF
now advertises 65536 characters. Treat schema text as untrusted input
when importing definitions from another database.

## Alpha.105 Generated columns

On SQLite 3.31 and later SQLColumns includes VIRTUAL and STORED generated
columns in declaration order, retaining original ordinals under name filters.
Hidden virtual-table fields remain excluded. Earlier engines use table_info.
This change concerns discovery only. Generated columns cannot be assigned
directly in INSERT or UPDATE.

## Alpha.106 Generated column attributes

With SQLite origin metadata, SQL_DESC_BASE_COLUMN_NAME reports the source
name behind an alias. SQL_DESC_UPDATABLE reports SQL_ATTR_READONLY for
generated columns. The driver checks table_xinfo on demand once per source
table per result. An unavailable lookup leaves writability unknown.
For positioned updates leave generated columns unbound or use SQL_COLUMN_IGNORE.
Explicit assignments still fail.

## Alpha.107 Result metadata

SQLDescribeCol, SQLColAttribute and the implementation row descriptor
use the same nullable code derived from SQLite column declarations.
Outer joins can still introduce NULL values. SQL_DESC_CONCISE_TYPE uses
SQL types including binary and character variants. SQL_DESC_TYPE reports
SQL_DATETIME for ODBC 3 date, time and timestamp results.

## Alpha.108 Column name lengths

SQLDescribeCol returns the full name length even when a short output
buffer triggers SQL_SUCCESS_WITH_INFO and 01004. SQLDescribeColW measures
UTF-16 units on Windows, excluding the terminator. A truncated prefix
will not end with an isolated high surrogate. A NULL output pointer can
be used to measure the name before allocating a buffer.

## Alpha.109 Column attribute strings

SQLColAttribute reports the full byte length of text attributes. A NULL
output pointer measures the string. Short buffers return 01004. On Windows
SQLColAttributeW takes an even byte capacity and keeps surrogate pairs intact.
Local type names and literal delimiters use the same rules as the IRD.
The legacy SQLColAttributes entry point is unchanged.

## Alpha.110 Legacy column attributes

SQLColAttributes now shares the string conversion and truncation rules
of SQLColAttribute. SQLColAttributesW reports full byte lengths on Windows
and keeps UTF-16 surrogate pairs intact. ODBC 2 owner and qualifier names
remain empty. Numeric and bookmark attributes retain their legacy handling.

## Alpha.111 Result counts and lengths

SQL_DESC_COUNT ignores the column number. Wide text result descriptors
report SQL_DESC_LENGTH in characters and SQL_DESC_OCTET_LENGTH in bytes,
excluding the terminator. SQLGetDescRec returns the same byte count.

## Alpha.112 Binary display sizes

SQLColAttribute, SQLColAttributes and the IRD report two hexadecimal
characters per binary byte for display. Octet lengths remain in bytes.

## Alpha.113 Timestamp metadata

TIMESTAMP and DATETIME default to three fractional digits and a column
width of 23. Precision zero gives width 19. Precision p from 1 to 9 gives
width 20 + p. Other declared precisions fall back to three digits.
This changes the former fixed width of 32 in SQLColumns and result metadata.
It does not impose rounding on stored SQLite values.

From [alpha.361](cis-fork/tests/ODBC-ACCEPTANCE.md#temporal-metadata-on-alpha361), TIME(p) also
reports its full width. SQLite permits declarations such as TIME(-1).
Out-of-range precision uses zero fractional digits for TIME and three
for TIMESTAMP or DATETIME. A two-argument declaration keeps its second
argument as the precision. SQL_TIME_STRUCT has whole seconds only.
Use SQL_C_CHAR or SQL_C_WCHAR to retrieve the stored fractional time text.

</details>

<details>
<summary>Time, scalar functions and statement state</summary>

## Alpha.114 Timestamp writes

Before 0.3.0-alpha.2, for timestamp structures written as SQLite text to timestamp targets, parameter
bindings use DecimalDigits and positioned or bulk writes use column precision.
Precision 0 omits the decimal point. Precisions 1 through 9 preserve leading
zeros and truncate excess fractional digits. Julian day mode and writes to
non-timestamp targets retain their previous formatting. Existing rows are unchanged.

## Alpha.115 Timestamp reads

SQLGetData and SQLBindCol preserve fractions from character columns when
converting to TIMESTAMP_STRUCT. Compact and separated input use the first
nine fractional digits, padding shorter fractions on the right with zeros.
Existing precision handling for declared timestamp columns is unchanged.

## Alpha.116 UTC offsets

When converting a separated date and time to TIMESTAMP_STRUCT, signed
offsets in HH, HHMM or HH:MM form adjust the result to UTC even without
fractional seconds. The driver checks the local date and time before
adjustment. Invalid offsets such as +01:60 return 22018. The original
text remains available for a character retry.

## Alpha.117 UTC date and time

For a separated date followed by hh:mm:ss and a signed offset, DATE and
TIME bindings now return the respective UTC parts of TIMESTAMP. This can
change the calendar day. Invalid offsets return 22018 and allow a text retry.
Standalone dates and times retain their existing conversion paths.

## Alpha.118 Mixed Julian and calendar values

With JDConv enabled, DATE, TIME and TIMESTAMP require a complete numeric
value containing a decimal point for Julian conversion. Fractional seconds
in calendar text no longer trigger conversion of its numeric prefix.
Julian values outside years 0001 through 9999 after millisecond rounding
return 22018. JDConv remains opt-in.

## Alpha.119 Integer Julian days and compact calendar dates

JDConv also accepts seven-digit integer Julian days within the supported
range. SQLite numeric affinity can store noon this way. Six-digit hhmmss
and eight-digit YYYYMMDD remain calendar input. DATE now recognizes
compact YYYYMMDD with JDConv on or off and validates leap days.

## Alpha.120 Compact timestamps

DATE, TIME and TIMESTAMP read a full YYYYMMDDhhmmss or YYYYMMDDThhmmss
value before extracting fields. Fractions may follow seconds directly or
after a decimal point. Signed offsets adjust the date and clock to UTC.
Invalid calendar fields, invalid offsets and trailing junk return 22018
even when only the date or time is requested. Character reads retain the source.

## Alpha.121 Scalar functions

SQLNativeSql and statement scanning translate ODBC FN calls UCASE and LCASE
to upper and lower, SUBSTRING to substr, and CHAR_LENGTH and CHARACTER_LENGTH
to length. SQLite built-in case conversion covers ASCII. Length counts
characters including trailing spaces up to the first embedded NUL.
Native calls outside escapes and SQL_ATTR_NOSCAN remain unchanged.
SQLGetInfo reports these calls plus LTRIM, RTRIM, REPLACE, ABS and IFNULL.

## Alpha.122 ODBC string functions

LEFT and RIGHT count UTF-8 code points. Negative counts raise an error.
ODBC LENGTH ignores trailing spaces while native SQLite length is unchanged.
OCTET_LENGTH and BIT_LENGTH measure UTF-8 text or raw BLOB bytes.
NULL arguments propagate. SQLGetInfo reports all five functions.
SQLNativeSql emits connection-local helper names for these escapes.
Execute the translated SQL on a connection opened by this driver.

## Alpha.123 String operations

ODBC LOCATE accepts two arguments or a third starting position. It matches
exact text and returns a one-based code point position or zero for no match.
INSERT counts code points and appends if the start exceeds the string length.
Both require a positive start. Negative deletion lengths are errors.
CONCAT preserves embedded zero bytes. All three propagate NULL and use
connection-local functions when translated by SQLNativeSql.

## Alpha.124 String repetition

REPEAT and SPACE propagate NULL and return empty text for zero repetitions.
Negative counts and results exceeding the SQLite connection length limit
are errors. REPEAT preserves embedded zero bytes. INSERT and CONCAT now
also check the connection limit before allocating their output.
SQLNativeSql translations use functions registered by this driver.

## Alpha.125 Numeric functions

The bundled Windows driver and CLI enable SQLite math functions.
The ODBC escape {fn LOG(x)} maps to ln(x). Native log(x) and ODBC LOG10
use base 10. SQLite domain errors such as SQRT(-1) return NULL.
SQL_NUMERIC_FUNCTIONS reports ABS plus ACOS, ASIN, ATAN, CEILING, COS,
EXP, FLOOR, LOG, SIGN, SIN, SQRT, TAN, PI, DEGREES, LOG10, POWER and RADIANS
when linked SQLite reports ENABLE_MATH_FUNCTIONS. Dynamic loading and
builds without that capability report only ABS.

## Alpha.126 Additional numeric functions

ODBC MOD uses signed 64-bit integer remainder. ATAN2 takes x then y and
returns radians. COT takes radians. MOD by zero, COT(0), NULL inputs and
nonnumeric arguments return NULL. Native SQLite function calls are unchanged.
These three functions use connection-local helpers and are advertised even
without ENABLE_MATH_FUNCTIONS, bringing the bundled numeric mask to 0x3dffff.

## Alpha.127 Numeric function coverage

ODBC ROUND rounds ties away from zero. TRUNCATE drops digits toward zero.
Both accept negative decimal places and preserve 64-bit integer inputs
when the result fits. Larger rounded integers use REAL. Native round is unchanged.
RAND() uses SQLite randomness. RAND(seed) repeats the same value for the
same integer without changing connection state. Results are in [0, 1).
The bundled driver reports all 24 SQL_NUMERIC_FUNCTIONS flags (0xffffff).

## Alpha.128 Calendar and clock functions

YEAR, MONTH, QUARTER, DAYOFMONTH, DAYOFYEAR, DAYOFWEEK, WEEK, DAYNAME,
MONTHNAME, HOUR, MINUTE and SECOND use the driver's temporal conversions,
including UTC offsets and opt-in JDConv. WEEK follows ISO week numbering.
DAYOFWEEK starts at 1 on Sunday. Day and month names use full English names.
NULL and failed conversions yield NULL. SQLNativeSql supports nested ODBC
date, time and timestamp literals. SQL_TIMEDATE_FUNCTIONS reports 0x19dfc.

### Alpha.129 ODBC EXTRACT

For date/time expressions, {fn EXTRACT(field FROM expression)} supports
YEAR, MONTH, DAY, HOUR, MINUTE and SECOND. Calendar projection and JDConv
follow the corresponding scalar functions. EXTRACT SECOND returns a SQLite
REAL including up to nine fractional digits for text timestamps and times.
SECOND remains integer. SQL_TIMEDATE_FUNCTIONS now reports 0x119dfc.
SQLite has no native interval type. Interval sources are outside this subset.

### Alpha.130 Local clocks

ODBC escapes NOW(), CURDATE(), CURTIME(), CURRENT_DATE(), CURRENT_TIME()
and CURRENT_TIMESTAMP() read local wall time at evaluation. Native SQLite
CURRENT_DATE, CURRENT_TIME and CURRENT_TIMESTAMP retain UTC. Separate calls
can straddle a clock tick. CURRENT_TIME and CURRENT_TIMESTAMP accept an
optional integer precision from 0 (default) through 9. Fractions truncate
or pad with zeros beyond host resolution (milliseconds on Windows,
microseconds on POSIX). NULL precision yields NULL. SQL_TIMEDATE_FUNCTIONS
reports 0x1f9fff.

### Alpha.131 Timestamp arithmetic

ODBC TIMESTAMPADD and TIMESTAMPDIFF accept all nine SQL_TSI_ keywords.
FRAC_SECOND means nanoseconds. SECOND through WEEK use fixed durations
with 86400 seconds per day. MONTH, QUARTER and YEAR shift calendar months
and clamp to the last day of the destination month. Differences count
whole intervals from the earlier timestamp, then apply the direction sign.
January 31 to February 28 in 1900 is one month at equal clock times.
Explicit offsets normalize to UTC before arithmetic. Addition returns
timestamp text with nine fractional digits when nonzero. NULL propagates.
Counts must be integers. Out-of-range additions (years 0001 to 9999)
and differences exceeding signed 64-bit nanoseconds report an error.
SQL_TIMEDATE_FUNCTIONS reports 0x1fffff. SQL_TIMEDATE_ADD_INTERVALS and
SQL_TIMEDATE_DIFF_INTERVALS each report 0x1ff.

### Alpha.132 ODBC character codes, position and phonetics

SQL_STRING_FUNCTIONS reports 0xffffff (24 flags). In ODBC escapes:

- ASCII returns the first Unicode scalar, including zero. Empty text or
  an invalid first UTF-8 sequence returns NULL.
- CHAR accepts integer codes 0 through 255 as U+0000 through U+00FF.
  Other codes return NULL. Native SQLite char() retains its full range.
- POSITION(needle IN text) uses LOCATE semantics. Positions count Unicode
  characters from one. A missing needle returns zero.
- SOUNDEX uses American Soundex on ASCII letters A-Z without transliteration.
  Input with no such letters yields ?000. DIFFERENCE counts matching positions
  in two four-character codes from 0 through 4. Identical fallback codes
  also score 4, so this comparison is unsuitable for Cyrillic-only names.

NULL arguments propagate. Existing code-page conversion at the ODBC boundary
is unchanged.

### Alpha.133 ODBC CONVERT

{fn CONVERT(expression, SQL_type)} supports 22 target keywords and accepts
SQL_TYPE_DATE, SQL_TYPE_TIME and SQL_TYPE_TIMESTAMP as aliases. SQLGetInfo
reports SQL_FN_CVT_CONVERT. SQLite CAST outside an escape is unchanged.
The source masks describe these portable conversions:

- CHAR, VARCHAR, LONGVARCHAR and their wide equivalents can target all
  22 types. Character results preserve UTF-8 and embedded zero bytes.
- BINARY, VARBINARY and LONGVARBINARY preserve bytes. Converting text to
  binary returns its UTF-8 bytes. Binary sources advertise binary targets only.
- BIT, TINYINT, SMALLINT, INTEGER, BIGINT, REAL, FLOAT, DOUBLE, NUMERIC and
  DECIMAL support numeric and character targets. Integer widths are signed
  and fractions truncate toward zero. BIT accepts only zero and one.
  REAL narrows to single precision. NUMERIC and DECIMAL use SQLite integer
  or double storage, without guaranteed arbitrary decimal precision.
- DATE and TIME support their own type, TIMESTAMP and character targets.
  TIMESTAMP supports all three temporal and all character targets. The
  existing timestamp parser supplies the local date for a time-only input,
  normalizes explicit offsets to UTC and honors JDConv.

NULL propagates. Invalid numeric text and out-of-range integers raise a
SQLite function error. GUID, SQL interval targets and size/scale modifiers
are not implemented.

### Alpha.134 System functions and reported capabilities

All three SQL_SYSTEM_FUNCTIONS flags are set. ODBC DATABASE() returns
the connection database name from SQL_DATABASE_NAME, which can include
the full file path. On bundled SQLite this function is direct-only.
Catalog compatibility settings remain independent. USER() matches the
empty SQL_USER_NAME because SQLite has no DBMS user login. IFNULL retains
SQLite semantics.

SQL_SUBQUERIES now reports comparison, EXISTS, IN and correlated queries.
Quantified ANY/ALL comparisons are excluded. SQL_ALTER_TABLE reports ADD
COLUMN and, from SQLite 3.35, DROP COLUMN for the normal bundled build.
SQLite schema dependencies can still prevent individual changes.
SQLDataSources and SQLDrivers belong to the Driver Manager. Their direct
DLL exports remain for binary compatibility and report unsupported in
all three forms of SQLGetFunctions.

Remaining work at alpha.134 included SQLGetInfoW string length and truncation behavior,
implicit shared ARD release via the Windows Driver Manager, GUID and interval
conversion targets, and decimal precision beyond SQLite numeric storage.
Async execution is not advertised.

### Alpha.135 SQLGetInfo string lengths

SQLGetInfo and SQLGetInfoW report the full encoded byte length without
the terminator, including for a NULL output pointer. A short non-NULL
buffer returns SQL_SUCCESS_WITH_INFO and 01004. Output is terminated when
space permits and never ends inside a UTF-8 character or UTF-16 pair.
Negative string capacities and misaligned wide byte counts return HY090.
The three numeric name limits for procedures, schemas and catalogs now
return their SQLSMALLINT size. Numeric capacities remain ignored.

Windows connection metadata is stored as UTF-8 after the existing profile
and connection-string code page conversion. This does not remove the
Windows code page restriction on input paths.

### Alpha.136 Windows Unicode database paths

SQLDriverConnectW with SQL_DRIVER_NOPROMPT now preserves an explicit
Database value as UTF-8 through parsing, SQLite open and connection
metadata. The completed string contains the original path. Lengths for
this call are UTF-16 units, excluding the terminator. A short output
buffer yields 01004. The existing database attribute holds up to 1039
UTF-8 bytes. Longer explicit values fail instead of opening a prefix.
Environment references in the path use ExpandEnvironmentStringsW.

Other options retain Windows multibyte conversion and existing DSN
policies. Stored DSN paths, interactive dialogs, SQLBrowseConnectW and
ANSI calls are outside this change. Use a plain Database value without
a semicolon. This change does not extend Windows path length limits.

### Alpha.137 Windows DSN paths and setup dialogs

The Database value in a Windows ODBC profile is now read and written
through the Unicode installer API. Setup verifies the stored value after
writing it. SQLConnect and SQLDriverConnect use that path as UTF-8 for
SQLite. The database edit control, file picker and read-only connection
test use UTF-16. Explicit Unicode paths are also retained for interactive
SQLDriverConnectW calls. Other profile attributes and the DSN name still
use legacy Windows encoding. SQLBrowseConnectW explicit path input and
ANSI connection strings retain their code page limitations.

Paths must fit the existing 1039-byte UTF-8 setup field. Windows filesystem
limits still apply. The database setting in the setup dialog is independent
of the application data conversion profile.

### Alpha.138 Windows SQLBrowseConnectW

The Windows Driver Manager build keeps the pending wide browse request
in UTF-8 and completes it through the SQLDriverConnectW path. Database
paths in explicit answers and registered DSNs can contain characters
outside the ANSI code page. DSN keys still use the system code page.
Output lengths count UTF-16 units. Explicit input spanning a NUL is
rejected with HY090 and clears the pending request.

### Alpha.139 Wide connection input

SQLDriverConnectW and SQLBrowseConnectW check the input string before
conversion. SQLConnectW checks the DSN and password when supplied.
Explicit lengths spanning a NUL return HY090. Malformed Unicode returns
22018. SQL_NTS still ends at the first NUL. Length-delimited bound
values retain embedded NULs.

### Alpha.140 Wide SQL statements

SQLPrepareW, SQLExecDirectW and SQLNativeSqlW validate SQL text before
conversion. Explicit lengths spanning NUL or exceeding the conversion
limit yield HY090, invalid Unicode yields 22018 and null input yields
HY009 (ODBC 3). SQL_NTS ends at the first NUL. Explicit lengths count
SQLWCHAR units. This check does not apply to bound parameter values.

### Alpha.141 Wide metadata and cursor names

Wide catalog functions and SQLSetCursorNameW reject lengths spanning a
NUL or unsupported negative lengths with HY090 (ODBC 3). Malformed Unicode
returns 22018. Absent catalog filters remain optional. Explicit lengths
count SQLWCHAR units. SQL_NTS ends at the first NUL. Procedure metadata
still returns empty result sets for valid input.

### Alpha.142 Explicit SQL_C_GUID result conversion

When the ODBC headers provide SQL_C_GUID, SQLGetData and SQLBindCol
accept 36 ASCII characters in 8-4-4-4-12 hexadecimal form, in either
case. The first three SQLGUID fields are native integers. The final
eight bytes keep display order. NULL uses SQL_NULL_DATA. Invalid text,
including braces, padding or embedded NUL, yields 22018.
This driver extension does not change SQL_C_DEFAULT or SQL type metadata.
It does not define a binary BLOB layout or GUID input parameters.

### Alpha.143 Driver version for GUID results

The alpha.143 Windows x64 installer registered DriverODBCVer 03.50. The driver
reported SQL_DRIVER_ODBC_VER 03.50 when built with SQL_C_GUID, retaining
03.00 with older headers. The Windows Driver Manager can reject SQL_C_GUID
with HYC00 for versions below 03.50. This change leaves SQL_ODBC_VER,
application environment settings and the alpha.142 conversion scope intact.
See [SQLGetData diagnostics](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdata-function?view=sql-server-ver17).
The [alpha.342 candidate](cis-fork/tests/ODBC-ACCEPTANCE.md#odbc-380-candidate--alpha342)
raises both Windows version reports to 03.80 and tests SQL_C_GUID again.

### Alpha.144 GUID input

SQL_C_GUID parameters targeting SQL_GUID or character SQL types use
lowercase 8-4-4-4-12 text in SQLite. SQL_C_DEFAULT for a parameter
explicitly declared SQL_GUID uses the native SQLGUID structure.
A nonzero character ColumnSize below 36 returns 22001. Unsupported
targets including binary return 07006. Parameter arrays and SQLPutData
use the fixed C width. A bound SQL_C_GUID column also writes canonical
text through positioned or bulk operations. SQLite column discovery
and the default result type for ordinary text remain unchanged.
See [ODBC GUID parameter conversion](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-guid?view=sql-server-ver17).

### Alpha.145 Character parameters targeting SQL_GUID

When SQL_GUID is explicitly requested, SQL_C_CHAR and SQL_C_WCHAR accept
the same 36-character hexadecimal form as GUID reads. The driver validates
the complete value after conversion and stores lowercase text. SQL_NTS
ends at the first NUL. Invalid GUID text, including explicitly counted
NULs, returns 22018. Binary and numeric sources return 07006. SQL NULL
remains NULL. Ordinary text targets retain their existing behavior.

### Alpha.146 Parameter descriptions

SQLDescribeParam reads the implementation parameter descriptor (IPD).
For bound markers this reflects the SQL type, size and scale supplied by
the application. SQLite does not infer a declaration for arbitrary markers.
Unbound markers retain the historical long text fallback (65536 characters
in the bundled build). SQL_RESET_PARAMS restores that fallback. Nullability
is SQL_NULLABLE_UNKNOWN, consistent with the IPD. The current statement
limits valid indexes even when bindings survive a shorter reprepare.
ODBC 3 reports 07009 for an invalid marker and HY010 before preparation
or during data at execution.
See [SQLDescribeParam](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldescribeparam-function?view=sql-server-ver17).

### Alpha.147 Bound parameter descriptor lengths and precision

The IPD reports SQL_DESC_OCTET_LENGTH for character and binary targets
without a terminator. Wide targets use sizeof(SQLWCHAR) bytes per unit.
An octet count beyond signed SQLLEN returns SQL_NO_TOTAL. SQL_DESC_LENGTH
retains the full declared size. The APD still describes the C buffer.
SQL_TYPE_TIME and SQL_TYPE_TIMESTAMP use DecimalDigits as precision.
SQL_DECIMAL and SQL_NUMERIC retain precision and scale separately.
SQLDescribeParam returns fractional digits for both temporal types.
See [SQLBindParameter](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindparameter-function?view=sql-server-ver17)
and [descriptor fields](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetdescfield-function?view=sql-server-ver17).

### Alpha.148 Marker counting inside ODBC escapes

The escape translator skips SQLite comments, literals and delimited
identifiers when looking for braces and positional parameter markers.
It handles doubled quotes and backticks, bracketed identifiers and
nested function escapes. A question mark in a comment or quoted name
does not contribute to SQLNumParams. SQL_NTS input remains unchanged
during nested escape translation.

### Alpha.149 SQL comments and ILike

The optional ILike rewrite skips line and block comments, literals and
delimited identifiers. It retains the existing whitespace rule and no
longer stalls at a line comment. SQLNativeSql and statement execution
accept comments after a terminating semicolon. A second SELECT after
a comment remains rejected. The existing DDL policy is unchanged.

### Alpha.150 parameter counts

SQLNumParams follows SQLDescribeParam sequence checks. Before preparation,
after rejected SQL and while waiting for data it returns HY010 (S1010 for
ODBC 2) without writing the count. Reprepare discards previous SQL and
result metadata but retains parameter bindings. SQL_RESET_PARAMS clears
bindings while keeping the prepared marker count.

### Alpha.151 missing parameter bindings

SQLExecute and SQLExecDirect report 07002 when a required parameter
is unbound. Existing bindings survive the error, so the application can
supply the missing value and retry SQLExecute.

### Alpha.152 SQL input validation

SQLPrepare and SQLExecDirect validate the input before conversion. A null
pointer returns HY009, and a nonpositive length other than SQL_NTS returns
HY090 (S1009 and S1090 for ODBC 2). Direct calls discard prior SQL on error.

### Alpha.153 result metadata sequence

SQLNumResultCols, SQLDescribeCol, SQLColAttribute and SQLColAttributes
return HY010 (S1010 for ODBC 2) before preparation and while waiting for
data. Catalog result sets remain available without prepared SQL. A valid
prepared statement with no result columns still reports a count of zero.

### Alpha.154 statements without result columns

SQLDescribeCol, SQLColAttribute and SQLColAttributes report 07005 for
individual columns when the statement has no result set. Count requests
still succeed with zero. An invalid index in a result set returns 07009
in ODBC 3.

### Alpha.155 deferred parameters and result calls

During a pending SQL_NEED_DATA parameter request, SQLFetch, SQLFetchScroll,
SQLExtendedFetch, SQLGetData, SQLRowCount, SQLMoreResults and SQLCloseCursor
return HY010 (S1010 for ODBC 2) without disturbing the transfer.

### Alpha.156 statement changes during deferred input

While SQL_NEED_DATA is pending, attempts to replace or execute the SQL,
change parameter or column bindings, set statement options or attributes,
set parameter array options, or call SQLSetPos or SQLBulkOperations return
HY010 (S1010 for ODBC 2). The original parameter transfer can continue.

### Alpha.157 catalog calls during deferred input

Catalog calls on a statement waiting for parameter data return HY010
(S1010 for ODBC 2) and preserve the transfer. Another statement on the
same connection can still retrieve catalog information.

### Alpha.158 deferred parameter cancellation

Statement attribute and option reads, cursor name access, SQLSetScrollOptions
and SQLFreeStmt with SQL_CLOSE, SQL_UNBIND or SQL_RESET_PARAMS return HY010
during deferred parameter input. SQLCancel marks the operation for cleanup
under the connection lock. Bindings can then be reset and the statement reused.
SQL_DROP keeps its existing cleanup behavior. See the [alpha.375 change
for deferred column data](#cursor-close-since-alpha375).

### Alpha.159 shared descriptor reset

SQLFreeStmt reports HY010 on the calling statement when SQL_RESET_PARAMS
or SQL_UNBIND would change a shared descriptor busy with another statement's
transfer. A rejected unbind preserves the bookmark binding. After SQLCancel
the peer can reset the descriptor without an extra call on the owner.

### Alpha.160 direct descriptor writes

During deferred parameter input, SQLSetDescField, SQLSetDescRec and
SQLCopyDesc reject writes to busy descriptors with HY010 on the target.
This covers direct changes to parameter array size, stride, offsets,
operation and status arrays and the processed count pointer. The APD can
be edited again after cancellation.

### Diagnostic length units

For a message, [SQLGetDiagRec](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagrec-function?view=sql-server-ver17)
reports characters. Allow one additional character for the terminator.
[SQLGetDiagField](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17)
reports bytes for SQL_DIAG_MESSAGE_TEXT, including on the W path.
Allow the width of one terminator in addition to that count.

On the tested Windows manager, a length-only or truncated ANSI field
request for an ASCII message can report the wide byte count, twice
the complete ANSI byte count. Prefer SQLGetDiagRec for message text.
When retrying a field read, check that the capacity fits SQLSMALLINT,
then use the actual length after a successful full read. Do not divide
the probe result by two. Other managers may already return the correct
size. See the [measured lengths](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#alpha375-manager-diagnostics-and-shared-ards).

</details>

<details>
<summary>Conversion, metadata and cancellation</summary>

### Alpha.161 GUID conversion escape

With SQL_C_GUID support, {fn CONVERT(expression, SQL_GUID)} accepts
36-character hexadecimal text in 8-4-4-4-12 form and returns lowercase
SQLite TEXT using the same parser as SQL_C_GUID reads. NULL stays NULL.
Malformed text, numeric input and BLOBs are rejected. This does not change
SQLite column types. SQLGetInfo includes SQL_CVT_GUID for character
sources and reports character and GUID targets for SQL_CONVERT_GUID.

Windows x64 acceptance 20261217T010701Z (bded395) passed both A and W
conversion masks, native translation, bound input, results, six invalid
inputs per interface and subsequent recovery. Installed DLL hash matched.

### Alpha.162 GUID literals and discovery

ODBC 3 SQLGetTypeInfo lists guid (-11) with display size 36 and single
quote delimiters. With escape scanning enabled, {guid '...'} validates
the complete 8-4-4-4-12 form and emits a quoted lowercase text literal,
including within scalar escapes. SQLNativeSql uses the same translation.
This is a logical ODBC type backed by SQLite text. Ordinary column
discovery and SQLite storage rules remain unchanged.
See [GUID escape sequences](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/guid-escape-sequences?view=sql-server-ver15).

Windows x64 acceptance 20261217T011427Z (e103aef) passed ANSI and wide
GUID conversion, parameter and recovery checks, filtered and full type
discovery, literal translation, nested input and NOSCAN. DLL hash matched.

### Alpha.163 Type catalog consistency

SQLGetTypeInfo now reports SQLite blob as SQL_BINARY with the existing
255-byte default column size and X'...' literal delimiters. This default
does not limit SQLite storage. Filtered results include the same aliases
as SQL_ALL_TYPES, including text/longvarchar, wtext/longwvarchar and
double/numeric. Explicit legacy and modern datetime requests remain
available. No declared-column mapping or storage behavior changes.

Windows x64 acceptance 20261217T012202Z (ceb88fc) passed both A and W.
Each catalog had 23 rows and 20 distinct types. All filtered rows matched,
including blob (-2). Binary literal and GUID regression checks passed.

### Alpha.164 Type attributes

SQLGetTypeInfo CASE_SENSITIVE follows character descriptors and default
SQLite binary comparisons. An explicit COLLATE NOCASE still overrides
comparison behavior. AUTO_UNIQUE_VALUE is false for ordinary numeric
types and NULL where inapplicable. Rowid generation is column-specific.
This changes catalog reporting only. See [SQLGetTypeInfo](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgettypeinfo-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T012810Z (3b0d55e) passed the catalog
and both flags on all 23 rows for A and W. GUID and BLOB regression
checks passed. Installed DLL hash matched.

### Alpha.165 Result descriptor signedness

SQLGetDescField on the implementation row descriptor now uses the
SQLColAttribute numeric signedness calculation. SQLite REAL, FLOAT,
DOUBLE and NUMERIC declarations mapped to SQL_DOUBLE report SQL_FALSE
for SQL_DESC_UNSIGNED. Explicit unsigned integer declarations retain
their flag. This does not change storage or default C value conversion.

Windows x64 acceptance 20261217T013510Z (7279c80) passed both ANSI and
wide result sign checks, including negative default double reads. Both
catalogs returned 23 rows and 20 types. The installed DLL hash matched.

### Alpha.166 Expression origins

With SQLite column metadata enabled, SQLColAttribute and SQLGetDescField
return an empty SQL_DESC_BASE_COLUMN_NAME for expressions and literals.
An alias remains available through SQL_DESC_LABEL. A renamed source
column retains its original column and table names. This applies even
when an expression alias matches an actual column in the same table.
See [SQLColAttribute](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcolattribute-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T014120Z (77d2aa0) passed both A and W
origin checks for renamed columns, expressions and literals. Installed
DLL hash matched. Catalog, sign, BLOB and GUID regressions passed.

### Alpha.167 Dotted result names

On builds with SQLite table-name metadata, result names come directly
from SQLite. SQLDescribeCol, SQLColAttribute and the IRD retain dots in
quoted identifiers and aliases, including expressions. The separate
origin and table fields still identify actual source columns. Legacy
builds without table-name metadata retain qualified-name splitting.

Windows x64 acceptance 20261217T014800Z (fc96a6c) passed all eight
ANSI/wide runs in default, ShortNames, LongNames and StepAPI modes.
Dotted identifiers, aliases and expression origins matched in each run.
Catalog, numeric signedness, BLOB and GUID regressions passed. Installed
DLL SHA-256 matched the package manifest.

Windows x64 acceptance 20261217T015130Z (fc96a6c, tests 567bf64) passed
48 join, empty result, view, self-join and aggregate checks. The DLL hash
matched. This test verified values and origins, not result nullability.

### Alpha.168 Result nullability

For explicit LEFT, RIGHT or FULL joins and UNION in the statement,
SQLDescribeCol, SQLColAttribute and the IRD report SQL_NULLABLE_UNKNOWN
instead of inheriting SQL_NO_NULLS. Existing SQL_NULLABLE fields remain
nullable. This conservative statement-wide rule includes preserved sides
and nested queries. It does not expand stored view definitions. Ordinary
inner joins and SQLColumns schema declarations are unchanged.
See [SQLDescribeCol](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldescribecol-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T015741Z (cb8a7a0) passed 112 checks
across ANSI and wide calls in default, ShortNames, LongNames and StepAPI
modes. The installed DLL hash matched. All three result metadata paths
agreed on inner and outer joins, empty results and UNION ALL.

Windows x64 acceptance 20261217T020015Z (cb8a7a0, tests 775a8d9)
passed 168 checks on the same DLL. Ordinary nullable text and composite
keys returned NULL. STRICT and WITHOUT ROWID keys reported SQL_NO_NULLS.
Derived tables and CTEs retained the outer join uncertainty.

Windows x64 acceptance 20261217T020223Z (cb8a7a0, tests 844b5b9)
passed 248 checks including 80 SQLColumns checks. Filtered generated
columns retained their ordinals. The installed DLL hash matched.

### Alpha.169 Primary key catalog

SQLPrimaryKeys reports declared primary key columns in SQLite key order
(KEY_SEQ starts at one), including WITHOUT ROWID tables. Tables with
only UNIQUE constraints now return an empty key result. Applications
that relied on inferred keys should declare a PRIMARY KEY or inspect
unique indexes with SQLStatistics.
See [SQLPrimaryKeys](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlprimarykeys-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T020754Z (1394374) passed 288 checks,
including all 40 primary key cases. The installed DLL hash matched.

### Alpha.170 Foreign key catalog

For REFERENCES parent without a column list, SQLForeignKeys now resolves
PKCOLUMN_NAME using the parent primary key order for both imported and
exported keys. An explicit target, including a UNIQUE column, is kept.
An unavailable parent or missing key ordinal still yields a null name.
This change does not alter SQLite foreign key enforcement.

Windows x64 acceptance 20261217T021301Z (3bfa028) passed 360 checks,
including 72 foreign key checks. The installed DLL hash matched.

### Alpha.171 Index metadata

SQLStatistics orders unique indexes first, then sorts by index name and
numeric key position. SQLite index_xinfo supplies per-column direction
and distinguishes key fields from auxiliary row locators. Expression
keys retain a null column name. An existing primary index suppresses
the synthetic integer rowid entry. On SQLite versions before 3.9.0
the index_info fallback leaves unavailable direction values null.
See [SQLStatistics](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlstatistics-function?view=sql-server-ver17)
and [SQLite index_xinfo](https://sqlite.org/pragma.html#pragma_index_xinfo).

Windows x64 acceptance 20261217T021939Z (cf8e930) passed 408 checks,
including 48 SQLStatistics checks. The installed DLL hash matched.

### Alpha.172 Best row identifiers

With SQLite 3.37 or later, SQLSpecialColumns(SQL_BEST_ROWID) selects
one complete identifier in temp or main. It prefers a rowid alias or
non-null primary key, then a shortest non-null unique key. Partial and
expression indexes are excluded. Both nullability modes reject keys
that could identify multiple rows containing NULL. An unshadowed rowid
alias is a BIGINT pseudo-column. Views, missing tables and tables without
a usable identifier yield an empty result. Virtual and attached tables
are outside this lookup. Older SQLite builds retain the legacy path.
See [SQLSpecialColumns](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlspecialcolumns-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T022722Z (3704277) passed 568 checks,
including 160 best identifier checks. The installed DLL hash matched.
This run checked metadata only. The follow-up test builds explicit SQL
predicates from the returned fields and checks UPDATE and DELETE against
synthetic rows with overlapping keys, NULLs and 64-bit rowids.

Windows x64 acceptance 20261217T022947Z (3704277, tests 5c1135d)
passed 632 checks including 64 explicit single-row UPDATE/DELETE scenarios.
Both composite predicates and 64-bit rowid aliases preserved neighboring
rows. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T023215Z (3704277, tests a4e97e3)
passed 760 checks. The 128 single-connection rollback cases confirmed
UPDATE counts 1/0/1 and DELETE counts 1/0 with the original marker in
the predicate. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T023433Z (3704277, tests c2a370e)
passed 1080 checks including 320 two-connection cases. Readers saw
committed values only. Stale marker predicates affected zero rows and
refreshing the marker allowed one update. The installed DLL hash matched.

Windows x64 acceptance 20261217T023702Z (3704277, tests 2484b05)
passed 1112 checks. All 32 blocked writes reported HY000/SQLITE_BUSY.
Retry affected one row after rollback and zero after a competing commit
with a stale marker. The installed DLL hash matched the manifest.

### Alpha.173 Recovering from a blocked commit

SQLSetConnectAttr and SQLSetConnectOption enable autocommit only after
the pending transaction commits successfully. If a reader blocks that
commit in rollback journal mode, the writer remains in manual mode.
After releasing the reader the application can retry enabling autocommit
or roll back through SQLEndTran without repeating its original write.

Windows x64 acceptance 20261217T024304Z (4b8c43c) passed 1144 checks.
All 32 blocked commits and 32 blocked writes reported HY000/SQLITE_BUSY.
Failed autocommit transitions preserved manual mode for retry or rollback.
The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T024546Z (4b8c43c, tests 94e9d3b)
passed 1176 checks including 32 deferred foreign key cases. All expected
rejections reported SQLite code 19. The installed DLL hash matched.

### Alpha.174 SQLite-initiated transaction rollback

When SQLite ends a transaction itself, the driver clears its active
transaction flag and retains the application's manual commit mode.
After INSERT OR ROLLBACK the next write starts a fresh transaction.
INSERT OR ABORT preserves earlier changes in the current transaction.
The two-connection checks cover visibility before commit, explicit
rollback after a new write and immediate rollback after the conflict.

Windows x64 acceptance 20261217T025159Z (353b3c2) passed 1224 checks.
All 48 conflict cases reported SQLSTATE 23000 and SQLite code 19.
After engine rollback, the next write stayed private until commit.
The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T025535Z (353b3c2, tests e861b5c)
passed 1336 checks including 64 nested savepoint cases and 48 trigger
conflicts. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T025836Z (353b3c2, tests 070428b)
passed 2672 checks, 1336 each in DELETE and WAL. All 32 stale WAL
snapshot writes reported HY000/SQLITE_BUSY and recovered after a fresh
transaction. The installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T030337Z (353b3c2, tests 6dcd39b)
passed 2736 checks in DELETE and WAL, including 16 independent SQLite
reads, integrity checks and ODBC reopens. The installed DLL hash matched.
The separate process recovery test uses disposable databases and FULL
synchronization. It checks abrupt application exit, not power failure.

Windows x64 acceptance 20261217T030718Z (353b3c2, tests 4fdc000)
passed all eight writer exit cases in DELETE and WAL. Independent
inspection of the eight recovered databases confirmed integrity,
committed 4 MiB BLOBs, rollback of pending changes and subsequent
writes. The installed DLL hash matched the manifest.

Windows x64 acceptance 20261217T031450Z (353b3c2, tests fc1ba75)
passed all 20 writer exit cases. Four active WAL readers retained
their initial snapshots. Independent checks confirmed integrity and
expected rows in all 20 databases. The DLL hash matched the manifest.

Windows x64 acceptance 20261217T031649Z (353b3c2, tests a5e8d8d)
passed all 30 writer exit cases. Independent inspection verified the
expected rows and integrity of all databases. Each of the ten mixed
cases retained the full committed 4 MiB BLOB after a second transaction
was interrupted. The installed DLL hash matched the manifest.

Windows x64 acceptance 20261217T031844Z (353b3c2, tests 87aea36)
passed 30 schema recovery cases. Independent checks confirmed integrity,
expected columns, indexes and row contents. The ten mixed cases retained
stage and SavedStage without draft changes. The DLL hash matched.

Windows x64 acceptance 20261217T032104Z (353b3c2, tests 0396cf6)
passed 30 recovery cases, 48 catalog comparisons and 12 prepared
aggregate reuses. The DLL hash matched the manifest.

### Alpha.175 Prepared result metadata after schema changes

The driver reads the actual result width after SQLite steps the statement.
With bundled SQLite, automatic recompilation refreshes metadata even for
same-width renames and empty results. Buffered execution exposes the new
shape at execute time. Streaming StepAPI can still expose the old shape
until the first fetch. Legacy dynamic SQLite builds without the reprepare
counter detect width changes only. Applications must adapt their own
column bindings when the projection changes.

StepAPI marks a stepped SQLite statement for reset on cursor close.
Closing after the first row releases its read lock without requiring a
second fetch. The recovery suite exercises this with an external writer.

Windows x64 acceptance 20261217T033040Z (1c60a82) passed 42 recovery
cases, including 12 streaming cursors. All 24 prepared SELECT * reuses,
30 empty projection checks and 72 catalog comparisons passed. The
installed DLL hash matched the package manifest.

Windows x64 acceptance 20261217T033318Z (1c60a82, tests a7ba58c)
passed 42 recovery cases including 12 streaming runs. All 168 stable
binding checks passed. The installed DLL hash matched the manifest.

Windows x64 acceptance 20261217T033657Z (1c60a82, tests 2cfa006)
passed all 42 recovery cases and 336 binding checks. Removing the bound
column left its buffer and indicator untouched. Reusing its ordinal
restored delivery until SQL_UNBIND. SQLGetData then read the new BLOB.

Windows x64 acceptance 20261217T033853Z (1c60a82, tests 2e6760a)
passed 42 recovery cases and 504 binding checks. Binary truncation
reported the full length and 01004. Exact, short and empty BLOBs
returned success and the buffer guards stayed intact.

Windows x64 acceptance 20261217T034317Z (1c60a82, tests 2f3a020)
passed 42 recovery cases and 630 binding checks. Only the truncated
row reported SQL_ROW_SUCCESS_WITH_INFO. The partial rowset returned
two rows and the next fetch returned SQL_NO_DATA with zero rows.

Windows x64 acceptance 20261217T034810Z (1c60a82, tests add1da3)
passed 42 recovery cases and 756 binding checks. Row-wise fetches
followed changed byte offsets for BIGINT keys, BLOBs and indicators.
Inactive rows and guard bytes remained unchanged.

Windows x64 acceptance 20261217T035038Z (1c60a82, tests 9fd5a0b)
passed 42 recovery cases and 1008 binding checks. Prepared BIGINT
filters survived schema changes. SQL_RESET_PARAMS allowed a new input
buffer while preserving the bound result column.

Windows x64 acceptance 20261217T035250Z (1c60a82, tests 6a40192)
passed 42 recovery cases and 1260 checks. Prepared INSERT returned
23000 for a duplicate key and succeeded on retry. Savepoint rollback
restored both the original data and schema.

Windows x64 session 20261217T035733Z (1c60a82) passed 42 recovery
cases but logged no Range verified records. UPDATE and DELETE coverage
remains unconfirmed. The combined test records its script hash and
requires 336 distinct cases each with and without audit triggers.

Windows x64 acceptance 20261217T040155Z (1c60a82, tests 80049c6)
confirmed the previously missing 336 range checks and all 336 trigger
checks across 42 recovery cases. Both hashes matched. SQLRowCount
excluded audit inserts and returned zero for missing keys.

Windows x64 acceptance 20261217T040415Z (1c60a82, tests 39a2a2e)
passed 42 recovery cases and 1008 range, audit and guard checks.
ABORT preserved earlier work and IGNORE skipped only the guarded key.
Prepared UPDATE and DELETE succeeded after removing the guard.

Windows x64 acceptance 20261217T040630Z (1c60a82, tests a5bb0c9)
passed 42 recovery cases and 1344 range and trigger checks. FAIL
retained the first change and its audit entry. ROLLBACK removed the
earlier marker as well. Both prepared statements remained reusable.

Windows x64 acceptance 20261217T041015Z (1c60a82, tests 3d3a0fd)
passed 42 recovery cases and 1680 checks in five groups. Manual mode
survived all four trigger actions. After SQLite rolled back, the next
insert could be committed or rolled back independently via SQLEndTran.

Windows x64 acceptance 20261217T041238Z (1c60a82, tests 7bfc3d8)
passed 42 recovery cases and 2016 checks in six groups. Enabling
autocommit immediately after each trigger action or after retry
preserved committed rows across the next manual rollback.

Windows x64 acceptance 20261217T041626Z (1c60a82, tests 69ae17b)
passed 42 recovery cases and 2688 checks in eight groups. A second
ODBC connection saw committed changes but no uncommitted or rolled
back rows in DELETE and WAL modes.

Windows x64 acceptance 20261217T041857Z (1c60a82, tests 1b704a9)
passed 42 recovery cases and 3024 checks. All 336 competing writes
reported HY000 with native code 5. Prepared retries succeeded after
commit or rollback and both connections saw the expected rows.

Windows x64 acceptance 20261217T042211Z (1c60a82, tests 2f1a87c)
passed 42 recovery cases and 3192 checks. Active DELETE readers
blocked 72 initial commits while all 96 WAL commits succeeded.
Readers kept their snapshots until the read transaction ended.

Windows x64 acceptance 20261217T042535Z (1c60a82, tests 30fd090)
passed 42 recovery cases and 3360 checks. All 168 blocked upgrades
reported HY000 with native code 5. After rollback, UPDATE and UPSERT
used the latest committed value and both connections agreed.

Windows x64 acceptance 20261217T042908Z (1c60a82, tests 4b3867f)
passed 42 recovery cases and 3696 checks. All 336 deferred cascade
commit failures reported HY000 with native code 19. Repair, rollback
and recovery at both savepoints preserved the expected rows.

Windows x64 acceptance 20261217T043246Z (1c60a82, tests bb91a32)
passed 42 recovery cases and 4032 checks. RESTRICT failed at execution,
deferred NO ACTION at commit. SET NULL and SET DEFAULT were visible
to the peer only after commit.

Known alpha.175 metadata defect: SQLForeignKeys column 14 always
reports SQL_NOT_DEFERRABLE (7). Local ODBC tests on three keys per
table found 252 mismatches in 378 rows across parent, child and combined
filters. UPDATE_RULE and DELETE_RULE matched. The new regression test
fails after collecting all rows if the declared timing differs.

Windows x64 session 20261217T043735Z (1c60a82, tests 1866ebb) confirmed
252 timing mismatches out of 378 rows on alpha.175.

### Alpha.176 Foreign key timing

SQLForeignKeys now reports declared timing for both parent and child
lookups, including every component of a composite key. The driver reads
stored CREATE TABLE text once per child and matches REFERENCES clauses
to the bundled SQLite foreign_key_list groups in reverse declaration
order. Quoted tokens, comments and nested expressions are skipped.
If DDL is unavailable or group counts disagree, the legacy value 7
is retained. This is declaration metadata, not a change to enforcement.
The expanded regression checks 882 rows, including mixed declarations,
explicit NOT DEFERRABLE and DEFERRABLE without an initial mode.

Windows x64 acceptance 20261217T044556Z (d066430) confirmed zero
timing mismatches in 882 rows and passed 42 recovery cases. Installer,
installed DLL and script hashes matched.

### Alpha.177 Foreign key metadata across connections

A child lookup on a second connection could return no keys after
another connection created or renamed a table until a schema read.
SQLForeignKeys now uses the table-valued foreign_key_list in a SELECT
on SQLite 3.16 and newer. Older runtimes retain the bare PRAGMA path.
The regression checks both connections before and after committing
and rolling back table and composite key column renames.

Windows x64 acceptance 20261217T045347Z (84ae6e0) passed all 42
recovery cases and 7938 unique foreign key metadata checks. Both
connections reported the expected names and timing before and after
rename commit and rollback. Installed DLL and script hashes matched.

Windows x64 acceptance 20261217T085426Z (84ae6e0, tests 9a307a0)
passed 42 recovery cases and 12474 unique metadata checks, including
4536 checks across same-name child replacement. Both connections
reported the original keys after rollback and new rules after commit.

Windows x64 acceptance 20261217T090630Z (84ae6e0, tests e18900e)
passed 42 recovery cases and 17010 unique metadata checks. Implicit
references followed the reordered composite primary key while explicit
references retained their declared column order on both connections.

Windows x64 acceptance 20261217T091109Z (84ae6e0, tests be922c5)
passed 42 recovery cases, 17010 metadata checks and 840 repeated-key
result sets containing 4032 rows. Both parent filters preserved the
expected constraints in either declaration order.

Windows x64 acceptance 20261217T091549Z (84ae6e0, tests 95962da)
passed 42 recovery scenarios, 17010 metadata rows, 840 repeated-key
sets, 672 cycle lookups and 168 cycle data checks.

### Alpha.178 Declared foreign key names

SQLForeignKeys now reports FK_NAME for explicitly named column and
table constraints through parent, child and combined filters. All
parts of a composite key share the same decoded name. Anonymous keys
and unavailable declarations retain NULL. PK_NAME remains unchanged.
The same declaration scan provides DEFERRABILITY and FK_NAME.

Windows x64 acceptance 20261217T092443Z (29730f9) passed 42 recovery
scenarios, 17010 metadata rows with FK_NAME checks, 840 repeated-key
sets, 672 cycle lookups and 168 cycle data checks. Hashes matched.

### Alpha.179 Declared primary key names

SQLPrimaryKeys and SQLForeignKeys now expose explicitly declared primary
key constraint names in PK_NAME. For explicit references the driver
checks the full parent key column set, allowing reordered columns.
A separate UNIQUE target, an unnamed primary key or missing declaration
returns NULL. SQLPrimaryKeys uses table-valued table_info on SQLite
3.16 and newer to refresh metadata across connections.

Windows x64 acceptance 20261217T093407Z (0e7ba9d) passed 42 recovery
scenarios, 17010 metadata rows and 756 primary key checks. Both APIs
reported declared primary key names and left separate UNIQUE targets
unnamed. Installer, installed DLL and test hashes matched.

Windows x64 acceptance 20261217T094104Z (0e7ba9d, tests 6eec575)
passed 1176 primary key DDL checks, 17010 foreign key metadata rows
and 42 recovery cases. Both connections reported consistent names
after renames, table replacement, commit and rollback.

Windows x64 acceptance 20261217T094535Z (0e7ba9d, tests d3dc6e1)
passed 42 recovery scenarios, 17010 metadata rows and 672 key text
checks. ANSI CP1251 and Unicode each passed 168 bound and 168
SQLGetData checks including byte lengths and terminators.

Windows x64 acceptance 20261217T095018Z (0e7ba9d, tests 48e1628) passed
42 recovery scenarios, 17010 metadata rows and 756 long key checks.

### Alpha.180 — key name column sizes

SQLPrimaryKeys and SQLForeignKeys retain their default PK_NAME and FK_NAME
widths as minima. Longer names expand the statement's metadata using the
maximum UTF-8 byte count as a conservative bound. SQLDescribeCol and
SQLColAttribute(SQL_DESC_LENGTH) are checked before fetching each long name.

Windows x64 acceptance 20261217T100015Z (2c7085c) passed 42 recovery
scenarios, 17010 metadata rows and 756 width checks.

### Alpha.181 — long table and column names in key metadata

SQLPrimaryKeys and SQLForeignKeys now copy complete table arguments and
expand table and column name widths as needed. The regression covers
551-character Cyrillic identifiers with a shared prefix, both bound and
unbound reads, and child-only, parent-only and paired filters.

Windows x64 acceptance 20261217T100945Z (6258ab7) passed 42 recovery
scenarios, 17010 metadata rows and 672 identifier checks.

### Alpha.182 — SQLStatistics identifiers

SQLStatistics keeps the complete table argument and expands the reported
table, index and column widths for long identifiers. On SQLite 3.16 or
newer it uses SELECT for table_info and index_list to check schema changes.
The test checks a descending unique index with SQL_INDEX_ALL and
SQL_INDEX_UNIQUE on two connections using bound columns and SQLGetData.

Windows x64 acceptance 20261217T101934Z (805ca7f) passed 42 recovery
scenarios, 17010 metadata rows and 672 index checks.

### Alpha.183 — long catalog arguments and result widths

SQLTables, SQLColumns and SQLSpecialColumns now use complete table names
and expand result widths for long identifiers. SQLColumns also preserves
the entire column filter. Tests cover short and 551-character Cyrillic
names, exact column filters and best-row identifiers on both connections.

Windows x64 acceptance 20261217T102925Z (42c878c) passed 42 recovery
scenarios, 17010 metadata rows and 1344 catalog name checks.

### Alpha.184 — SQLTablePrivileges identifiers

SQLTablePrivileges now retains the full table pattern and expands the
reported TABLE_NAME width when needed. Exact and wildcard lookups share
one query. The five synthetic privileges remain compatibility metadata
and do not establish whether a connection can write to a file.

Windows x64 acceptance 20261217T103748Z (72748b9) passed 42 recovery
scenarios, 17010 metadata rows and 672 table privilege checks.

### Alpha.185 — escaped catalog patterns

SQLTables, SQLColumns and SQLTablePrivileges preserve escaped literals
alongside wildcards. SQLColumns matches one UTF-8 character per underscore
in column filters. Tests distinguish similar names containing underscores,
percent signs, backslashes and Cyrillic letters on two connections.

Windows x64 acceptance 20261217T104738Z (bf2ec12) passed 42 recovery
scenarios, 17010 metadata rows and 1008 catalog pattern checks.

### Alpha.186 — SQL_ATTR_METADATA_ID

The default remains SQL_FALSE. New statements inherit the connection
setting and can override it independently. SQL_TRUE treats table and
column arguments as identifiers, preserving literal percent, underscore
and backslash characters. Use empty schema strings and supply the column
identifier for SQLColumns. SQLite name comparison rules still apply.
The test covers SQLTables, SQLColumns and SQLTablePrivileges with quoted
and unquoted names, statement overrides and connection defaults.

Windows x64 acceptance 20261217T105724Z (ce8bb41) passed 42 recovery
scenarios, 17010 metadata rows and 2016 literal identifier checks.

### Alpha.187 — table spelling in key and index metadata

With SQL_ATTR_METADATA_ID enabled, SQLPrimaryKeys, SQLStatistics and
paired SQLForeignKeys lookups return the spelling stored in temp or main
even when the filter or REFERENCES uses different ASCII case. Nonempty
results require one additional schema query. Default pattern mode is
unchanged. Tests also check the best-row column through SQLSpecialColumns.

Windows x64 acceptance 20261217T110546Z (e1640f2) passed 42 recovery
scenarios, 17010 metadata rows and 672 table spelling checks.

### Alpha.188 — column spelling for paired SQLForeignKeys calls

With SQL_ATTR_METADATA_ID enabled and both tables resolved in main or
temp, SQLite 3.16+ uses one additional schema query to recover declared
column spellings. Tests check both sides of composite references to
PRIMARY KEY and UNIQUE constraints and the order indicated by KEY_SEQ.
Default pattern mode is unchanged.

Windows x64 acceptance 20261217T111411Z (bbbd9fc) passed 42 recovery
scenarios, 17010 metadata rows and 672 column spelling checks.

### Alpha.189 — foreign keys in main and temp

SQLForeignKeys resolves the child table first when supplied. Otherwise
the visible parent determines which schema to enumerate. Parent columns
and constraint names come from the same schema. A missing TEMP parent
does not inherit an implicit key from main. Tests cover shadowing on one
of two connections. Attached databases are outside this test scope.

Windows x64 acceptance 20261217T115859Z (b862fb5) passed 42 recovery
scenarios, 17010 metadata rows and 1008 main/temp checks.

### Alpha.190 — SQLForeignKeys with attached databases

On SQLite 3.37+ unqualified table lookups use temp, main and then
attached databases in attachment order. The selected schema supplies
constraint names, implicit parent columns and exported keys. Tests
cover two in-memory attachments, shadowing by main, DETACH and a peer
connection. Explicit catalog selection is outside this change.

Windows x64 acceptance 20261217T123722Z (5a49442) passed 42 recovery
scenarios, 17010 metadata rows and 1008 attached foreign key checks.

### Alpha.191 — explicit SQLForeignKeys catalogs

With Windows main catalog reporting enabled, a nonempty PK or FK catalog
selects the SQLite database alias for both tables. The returned catalog
fields use its actual spelling. Conflicting or unknown aliases yield no
rows. Empty filters retain unqualified lookup. Windows Standard mode
continues to ignore catalogs. Native non-Windows builds accept explicit
aliases directly. Explicit lookup requires SQLite 3.16 or later.

Windows x64 acceptance 20261217T124703Z (bd07c47) passed 42 recovery
scenarios, 17010 metadata rows and 1008 explicit FK catalog checks.

### Alpha.192 — explicit key and index catalogs

SQLPrimaryKeys, SQLStatistics and SQLSpecialColumns honor explicit
catalogs when Windows main catalog reporting is enabled. Standard mode
still ignores catalog arguments. Empty names preserve legacy lookup.
Unknown and detached catalogs return no rows. Explicit lookup requires
SQLite 3.16+ for keys and indexes and 3.37+ for best-row identifiers.
Tests use two attached databases with identical table and index names.

Windows x64 acceptance 20261217T125538Z (4f16e03) passed 42 recovery
scenarios, 17010 metadata rows and 2016 explicit key catalog checks.

### Alpha.193 — explicit table, column and privilege catalogs

SQLTables, SQLColumns and SQLTablePrivileges honor an explicit database
alias when Windows main catalog reporting is enabled. Unknown and detached
aliases return no rows. SQLColumns reads column details from the same
schema as the table listing. Windows Standard mode ignores the catalog
argument. The legacy percent request does not enumerate all attachments.

Windows x64 acceptance 20261217T130709Z (76f0004) passed 42 recovery
scenarios, 17010 metadata rows and 2016 catalog listing checks.

### Alpha.194 — SQLTables catalog enumeration

In pattern mode, a percent catalog and empty schema and table strings
list connected database names in order with NULL in columns 2 through 5.
On Windows this applies when main catalog reporting is active. Standard
mode retains its previous behavior. The list reflects ATTACH and DETACH
on the calling connection. Tests cover bound columns and SQLGetData,
explicit lengths and SQL_NTS for both ANSI and Unicode calls.

Windows x64 acceptance 20261217T131727Z (5b0f185) passed 42 recovery
scenarios, 17010 metadata rows and 504 catalog enumeration checks.

### Alpha.195 — SQLTables schemas and table types

SQL_ALL_SCHEMAS with empty catalog and table strings returns no rows.
SQL_ALL_TABLE_TYPES with three empty name strings returns TABLE and VIEW
with SQL NULL in all other columns. Type lists accept whitespace and
single quotes around individual names. Matching uses complete names
without the previous 255-byte cutoff. Unknown types do not select rows.

Windows x64 acceptance 20261217T133318Z (ea4668b) passed 42 recovery
scenarios, 17010 metadata rows and 672 schema and type checks.

### Alpha.196 — SQLTables filters and ordering

Ordinary table listings retain name and type filters when the catalog
or schema argument is a percent sign. Rows sort by type, catalog, schema
and table name. A percent catalog still searches main for ordinary
listings. Use an explicit attached alias to list its objects. The special
catalog enumeration request with empty schema and table is unchanged.

Windows x64 acceptance 20261217T135121Z (1df801b) passed 42 recovery
scenarios, 17010 metadata rows and 672 table order and filter checks.

### Alpha.197 — column order and table privilege filters

SQLColumns lists matching tables and views by name, preserving declaration
order and original column ordinals within each object. SQLTablePrivileges
retains table filters with a percent catalog. Ordinary percent listings
still target main. Reported privileges remain synthetic.

Windows x64 acceptance 20261217T140019Z (a8b6b6a) passed 42 recovery
scenarios, 17010 metadata rows and 672 metadata order checks.

### Alpha.198 — read-only table privileges

SQLTablePrivileges reports only SELECT when sqlite3_db_readonly reports
the selected database as read-only. Writable databases including TEMP
retain the previous synthetic list. Builds without this SQLite API only
check main. This describes database open mode, not per-user grants,
view updatability or PRAGMA query_only. Enforcement is unchanged.

Windows x64 acceptance 20261217T141706Z (1e57dee) passed 42 recovery
scenarios, 17010 metadata rows and 672 access privilege checks.

### Alpha.199 — live query_only status in SQLTablePrivileges

SQLTablePrivileges checks PRAGMA query_only on each call for databases
that would otherwise report write privileges. ON reports SELECT alone
for main, TEMP and attached files. OFF restores the previous synthetic
rights subject to each database's open mode. This does not change access
enforcement or infer whether individual views support writes.

Windows x64 acceptance 20261217T142518Z (0fc5aaf) passed 42 recovery
scenarios, 17010 metadata rows and 1344 query_only checks.

### Alpha.200 — view privileges

SQLTablePrivileges reports SELECT for views and tests INSERT, UPDATE and
DELETE by preparing SQLite statements without executing them. UPDATE
covers all columns so a column-specific INSTEAD OF trigger can qualify.
These are synthetic capabilities. Preparation cannot guarantee that a
particular row or column will be accepted at execution time. Read-only
and query_only restrictions take precedence. Views omit REFERENCES.

Windows x64 acceptance 20261217T143628Z (b297710) passed 42 recovery
scenarios, 17010 metadata rows and 672 view privilege checks.

### Alpha.201 — SQLColumnPrivileges

ANSI and Unicode calls report synthetic column capabilities consistent
with SQLTablePrivileges. SQLite has no per-user column grants. The table
name is literal and the column accepts patterns in search mode. Results
sort by column and privilege. DELETE is a table operation. Generated
columns omit INSERT and UPDATE. Views omit REFERENCES and SQLite checks
UPDATE preparation for the requested column. Read-only and query_only
restrict the list to SELECT. SQLite before 3.16 retains the empty result.

Windows x64 acceptance 20261217T144712Z (f2631bb) passed 42 recovery
scenarios, 17010 metadata rows and 2016 column privilege checks.

### Alpha.202 — read-only result column attributes

SQLColAttribute and the implementation row descriptor report
SQL_ATTR_READONLY for columns from read-only attached databases and
when PRAGMA query_only is active, including TEMP. They share the
database mode lookup with privilege metadata. Turning query_only off
preserves any database, cursor and generated column restrictions.
Other ordinary columns retain SQL_ATTR_READWRITE_UNKNOWN.

Windows x64 acceptance 20261217T151027Z (cd190f4) passed 42 recovery
scenarios, 17010 metadata rows and 1512 result attribute checks.

### Alpha.203 — source read-only status

SQLGetInfo(SQL_DATA_SOURCE_READ_ONLY) reports Y when main is open
read-only or PRAGMA query_only is enabled on the connection. Turning
query_only off restores the main database status. SQL_ATTR_ACCESS_MODE
continues to describe the open mode. Neither call changes enforcement.

Windows x64 acceptance 20261217T152629Z (142a969) passed 42 recovery
scenarios, 17010 metadata rows and 756 source mode checks.

### Alpha.204 — SQLGetInfo join, sorting and grouping capabilities

SQLGetInfo reports expressions in ORDER BY and SQL_GB_NO_RELATION.
SQL_OJ_CAPABILITIES includes nested joins, reversed operands, inner join
combinations and all comparison operators. RIGHT and FULL require SQLite
3.39 or later. Tests use ODBC outer join escapes with the bundled SQLite.

Windows x64 acceptance 20261217T153733Z (225549f) passed 42 recovery
scenarios, 17010 metadata rows and 756 join and sorting checks.

### Alpha.205 — SQLGetInfo feature masks

SQL_AGGREGATE_FUNCTIONS, SQL_SQL92_PREDICATES, SQL_SQL92_VALUE_EXPRESSIONS
and SQL_SQL92_RELATIONAL_JOIN_OPERATORS now report supported operations.
RIGHT and FULL use the same SQLite 3.39 version gate as SQL_OJ_CAPABILITIES.
Tests compare 24 query results and four SQLUINTEGER masks per scenario.

Windows x64 acceptance 20261217T155442Z (4d71e92) passed 42 recovery
scenarios, 17010 metadata rows and 1176 SQL feature checks.

### Alpha.206 — creation, insertion and referential actions

SQL_CREATE_TABLE now includes column collation, named and table
constraints and foreign key timing. SQL_INSERT_STATEMENT reports literal
and searched insertion. SQL_SQL92_FOREIGN_KEY_DELETE_RULE and
SQL_SQL92_FOREIGN_KEY_UPDATE_RULE report CASCADE, NO ACTION, SET DEFAULT
and SET NULL. These capabilities do not change PRAGMA foreign_keys.

Windows x64 acceptance 20261217T160443Z (3cb2710) passed 42 recovery
scenarios, 17010 metadata rows and 420 DDL checks.

### Alpha.207 — SQLite limits and NULL ordering

SQLGetInfo reads column counts, row size and SQL length from sqlite3_limit
without changing the connection. The SQL byte limit gives the maximum
ASCII character count. Multibyte UTF-8 text can reach it sooner.
SQL_MAX_ROW_SIZE is a four-byte SQLUINTEGER and includes long values.
SQL_MAX_TABLES_IN_SELECT reports the 64-table join limit. SQL_NC_LOW
describes default NULL placement in both sort directions.

Windows x64 acceptance 20261217T161547Z (f146908) passed 42 recovery
scenarios, 17010 metadata rows and 714 limit and ordering checks.

### Alpha.208 — identifier case

SQL_IDENTIFIER_CASE and SQL_QUOTED_IDENTIFIER_CASE report SQL_IC_MIXED.
SQLite preserves identifier spelling and matches ASCII letters without
regard to case. ODBC has no separate value for this ASCII-only rule.
Non-ASCII letters such as Ё and ё can still identify distinct objects.
This changes reporting only, leaving SQL and catalog matching unchanged.

Windows x64 acceptance 20261217T163151Z (377a13e) passed 42 recovery
scenarios, 17010 metadata rows and 588 identifier case checks.

### Alpha.209 — SQL-92 expression capabilities

SQLGetInfo reports native datetime and string functions, OCTET_LENGTH
from SQLite 3.43 and row values from 3.15 including NULL and subqueries.
SQL-92 masks exclude syntax available only via ODBC scalar escapes.
The existing escape translations are unchanged.

Windows x64 acceptance 20261217T164435Z (eb8c751) passed 42 recovery
scenarios, 17010 metadata rows and 840 SQL expression checks.

### Alpha.210 — SQLGetInfo unsupported DDL capability masks

SQLGetInfo now returns a four-byte zero mask for ALTER DOMAIN,
CREATE and DROP of assertions, character sets, collations, domains,
schemas and translations, and SQL-92 GRANT and REVOKE. SQLite does
not implement these SQL statements. Table, view and index capability
masks and the handling of unknown information types are unchanged.

Windows x64 acceptance 20261217T170648Z (d43fbfc) passed 42 recovery
scenarios, 17010 metadata rows and 1092 DDL capability checks.

### Alpha.211 — datetime, interval and information schema capabilities

SQLGetInfo returns four-byte zero masks for SQL_DATETIME_LITERALS,
SQL_CONVERT_INTERVAL_DAY_TIME, SQL_CONVERT_INTERVAL_YEAR_MONTH and
SQL_INFO_SCHEMA_VIEWS. SQL-92 datetime syntax is distinct from the
supported ODBC date, time and timestamp escapes.

Windows x64 acceptance 20261217T172014Z (a854aa2) passed 42 recovery
scenarios, 17010 metadata rows and 546 datetime and schema checks.

### Alpha.212 — cumulative SELECT results for parameter arrays

SQL_PARAM_ARRAY_SELECTS reports SQL_PAS_NO_BATCH. Parameterized SELECT
returns one materialized result in parameter set order, preserving
duplicates. Empty and ignored sets contribute no rows. SQL_ATTR_MAX_ROWS
limits the combined result. Memory use scales with the combined rows.
An execution error discards the partial SELECT result. Applications
can correct the input and execute the prepared statement again.
DML row counts and transaction management are unchanged.

Windows x64 acceptance 20261217T173313Z (eaa04e2) passed 42 recovery
scenarios, 17010 metadata rows and 378 SELECT array checks.

### Alpha.213 — cancelled deferred SELECT arrays

Cancelling a parameter request discards the partial SELECT result from
earlier sets when the driver next acquires the statement lock. A fetch
cannot expose those rows. The prepared statement and bindings remain
available for execution with corrected inputs. Cancellation does not
roll back DML or change application transaction control.

Windows x64 acceptance 20261217T174321Z (1d4deb3) passed 42 recovery
scenarios, 17010 metadata rows and 387 deferred SELECT checks.

### Alpha.214 — standalone VALUES queries

Standalone VALUES now uses the SELECT result path. SQLNumResultCols
reports the prepared width. Parameter arrays preserve rows across sets,
and cancellation discards partial results before a retry. Leading comments
and comments between VALUES and the opening parenthesis are allowed.
INSERT INTO ... VALUES keeps its DML behavior.

Windows x64 acceptance 20261217T175232Z (e6ec38e) passed 42 recovery
scenarios, 17010 metadata rows and 516 VALUES checks.

### Alpha.215 — affected rows for DML with common table expressions

For statements starting with WITH, the driver uses the prepared SQLite
column count to distinguish DML without output columns from queries.
SQLRowCount reports affected rows including cumulative parameter array
counts. A DELETE matching no rows returns SQL_NO_DATA in ODBC 3.
Statements with output columns retain their existing result path.

Windows x64 acceptance 20261217T180209Z (b52a8ce) passed 42 recovery
scenarios, 17010 metadata rows and 903 common table expression checks.

### Alpha.216 — DML with RETURNING

With bundled SQLite, INSERT, UPDATE, DELETE and REPLACE with RETURNING
expose result columns at preparation. Execution materializes the result
before fetching, including with StepAPI. SQLRowCount reports changes
across parameter sets. SQL_ATTR_MAX_ROWS limits only the returned rows.
Closing without fetching leaves the writes subject to normal transaction
control. Dynamic and keyset cursors fall back to a static result so
cursor movement cannot replay a write.

Windows x64 acceptance 20261217T181203Z (627c581) passed 42 recovery
scenarios, 17010 metadata rows and 1376 RETURNING checks.

### Alpha.217 — partial RETURNING array diagnostics

On a parameter set error the driver discards incomplete RETURNING rows
and keeps SQL_DIAG_ROW_COUNT for changes made by completed sets. This
count is independent of SQL_ATTR_MAX_ROWS and is reset on reexecution.
SQL_DIAG_ROW_NUMBER identifies the failing set including skipped positions.
The count does not imply commit. Transaction control stays with the caller.

Windows x64 acceptance 20261217T182101Z (cbb05c1) passed 42 recovery
scenarios, 17010 metadata rows and 520 partial RETURNING checks.

### Alpha.218 — cancellation of deferred RETURNING parameter arrays

Cancelling a pending transfer discards incomplete output while preserving
the count of completed writes in the driver. A cancelled or failed array
leaves no open cursor. The direct driver tests check the affected count
separately from the cursor row count because a manager may restrict calls
after cancellation. Completed writes remain subject to application
transaction control. Roll back before retrying the entire array if needed.

Windows x64 acceptance 20261217T183125Z (6a5ee75) passed 42 recovery
scenarios, 17010 metadata rows and 659 cancellation checks. See the
[alpha.219 API audit](cis-fork/ODBC_API.md) for the unchanged alpha.218 DLL.

### Alpha.219 — inventory of the alpha.218 binary

Windows x64 run 20261217T190236Z (c6d823c) confirmed 79 exports,
74 advertised IDs out of 78 and 173 successful SQLGetInfoW calls out
of 179. The six unsupported requests matched the local inventory.

### Alpha.220 — environment matching and legacy handles

The direct driver now stores SQL_ATTR_CP_MATCH per environment, defaults
to SQL_CP_STRICT_MATCH and rejects unknown modes without changing the
previous value. Actual connection reuse remains a Driver Manager decision.
The legacy test covers allocation, environment attributes and transaction
scope on two independent in-memory databases under ODBC 2 and 3.

Windows x64 run 20261217T191254Z (7776981) passed direct and managed
ODBC 2 and 3 legacy handle tests and both direct matching-mode tests.

### Alpha.221 — numeric information types

SQL_ACTIVE_ENVIRONMENTS returns a two-byte zero for no fixed limit.
SQL_MAX_ASYNC_CONCURRENT_STATEMENTS, SQL_ASYNC_DBC_FUNCTIONS,
SQL_DRIVER_AWARE_POOLING_SUPPORTED and SQL_ASYNC_NOTIFICATION return
four-byte zeros. SQL_ASYNC_MODE was SQL_AM_NONE before alpha.234. These responses
do not enable new capabilities or change the advertised ODBC version.
SQL_XOPEN_CLI_YEAR describes the Driver Manager. The driver leaves it
unsupported on direct calls. See the [Microsoft SQLGetInfo reference](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetinfo-function?view=sql-server-ver17).

Windows x64 acceptance 20261217T192006Z (3d68f4a) passed 79 export checks,
78 function IDs and six numeric capability checks. SQL_XOPEN_CLI_YEAR
returned HYC00 both directly and through this Windows Driver Manager.
The local unixODBC manager returned 1994.

### Alpha.222 — attribute validation

The driver rejects invalid autocommit and asynchronous mode values
with HY024 (S1009 for ODBC 2), including legacy option setters. The
transaction mode stays unchanged. Before alpha.234, requesting async ON produced
01S02 with effective OFF. Selecting OFF succeeds without adjustment.
Failed environment attribute calls expose HY024 for invalid values
and HY092 for unknown identifiers via SQLGetDiagRec and SQLGetDiagField.
A successful attribute call clears the previous diagnostic.

</details>

<details>
<summary>Batch execution, asynchronous calls and conversion</summary>

## Alpha.227 Direct SQL batches

MultiStatements defaults to 0. Enable Multiple SQL statements on Advanced
or specify MultiStatements=1 in the DSN or connection string. An explicit
connection value overrides the DSN. Use trusted SQL only. Parameterize
application input in individual statements.

Previously a DDL or transaction keyword could allow trailing commands to
run immediately, without separate results. Such scripts are now rejected
before execution by default. Migrate by submitting one command at a time
or by enabling batches and consuming every result. With bundled SQLite,
semicolons in trigger bodies, strings and comments do not split commands.

SQLExecDirect executes the first command. Each SQLMoreResults discards
unread rows and executes the next command. Check SQLNumResultCols and
SQLRowCount per result, including zero-row changes. SQL_NO_DATA marks the
end. A successful cursor close, SQLFreeStmt(SQL_CLOSE) or an execution
error discards pending commands. Since alpha.373 a replacement attempt with
pending results returns 24000. Auto-commit can leave earlier changes in
place. Use a manual transaction and roll back on error for atomic updates.

Multi-command SQLPrepare and parameterized batches are rejected. Single
statements retain their existing parameter handling. No procedure results
or parameter-array batches are advertised.

## Alpha.228 Prepared batches

With MultiStatements=1, SQLPrepare accepts a batch without parameters.
The driver copies the text and prepares the first command. SQLExecute
starts at command one on each run. SQLMoreResults prepares and executes
each following command on demand. Later errors can therefore occur after
earlier writes. Closing or exhausting the results discards pending work
and preserves the batch for reuse. Finish or close an open cursor before
restarting. After the last result or an explicit close, preparing a new
command invalidates the old batch even if SQL validation fails.
Parameterized batches remain unsupported in alpha.228.

## Alpha.229 Parameterized batches

MultiStatements=1 accepts anonymous question marks across direct and prepared
commands. SQLNumParams and SQLDescribeParam use global numbering starting at
one. Bind all inputs before execution. The driver converts and copies one
complete parameter set at launch, before any command executes. Later changes
to input buffers apply on the next SQLExecute. Memory scales with the total
input size, including text and BLOB values. Missing bindings fail with 07002.
Arrays, ignored parameter sets, data at execution, numbered and named markers
are unsupported in batches. Individual statements retain their previous APIs.
Later SQL errors still require an application rollback for atomic writes.

## Alpha.230 Deferred inputs in SQL batches

Direct and prepared batches now accept SQL_DATA_AT_EXEC and
SQL_LEN_DATA_AT_EXEC for a single parameter set. Bind all markers before
execution. SQLParamData returns the original tokens in global marker order.
Send each value with SQLPutData. Ordinary inputs are copied at launch.
The final SQLParamData finishes conversion and executes command one.
Use SQLMoreResults for later commands. Cancellation or a transfer error
before completion discards pending work. Retry with SQLExecute for a
prepared batch. Memory use includes buffered chunks and converted inputs.
Parameter arrays and named or numbered batch markers remain unsupported.

## Alpha.231 Arrays in explicit SQL batches

With MultiStatements=1, direct and prepared parameterized batches accept
row-wise and column-wise arrays. The driver copies all active inputs at
launch, including the operation mask. Memory scales with the number of
sets times the marker count plus copied values. SQL_PARAM_IGNORE skips
the entire set. An entirely ignored array returns SQL_NO_DATA.

Each set runs the full sequence before SQLMoreResults advances to the
next set. Drain all results to complete the array. A set is successful
when its final command executes. An error stops execution and leaves
later sets unused. SQL_ATTR_PARAMS_PROCESSED_PTR includes the failing
set. Earlier writes remain subject to the application's transaction.
Explicitly close the statement after an error before reusing it.

Deferred input in a multi-set batch returns HYC00 before execution.
Single statements retain their existing combined-result behavior and
SQLGetInfo array flags. Single-set batches retain deferred input support.

## Alpha.232 Deferred inputs in explicit batch arrays

MultiStatements=1 now accepts SQL_DATA_AT_EXEC and SQL_LEN_DATA_AT_EXEC
in multiple parameter sets. Bind and execute as for a single set. Send
data in the order requested by SQLParamData. The returned token identifies
the parameter and SQL_ATTR_PARAMS_PROCESSED_PTR identifies the one-based
set. Ignored sets and immediate values do not request tokens.

Immediate data and indicators are copied at launch. Deferred inputs are
collected across all active sets before the first command executes. Memory
usage includes the converted values of the entire array. Cancellation or
a transfer failure before completion leaves the batch unexecuted. After
the final SQLParamData succeeds, drain results with SQLMoreResults.

### Streaming errors in batches (alpha.233)

With MultiStatements and StepAPI enabled, a SQLite execution error during
fetch discards the remaining statements and parameter sets. SQLMoreResults
returns SQL_NO_DATA. The current array element reports SQL_PARAM_ERROR,
even if the last SELECT initially opened successfully. Earlier writes
remain subject to the application's transaction. After closing or
advancing the failed cursor, SQLExecute can restart the prepared batch
from the beginning, including any earlier writes.

### Alpha.234 — asynchronous statement execution

SQL_ASYNC_MODE reports SQL_AM_STATEMENT and SQL_MAX_ASYNC_CONCURRENT_STATEMENTS
reports 1. SQL_ATTR_ASYNC_ENABLE defaults to OFF. Set it on a statement
to enable polling, or on the connection as the default for new statements.
The legacy setters use the same modes. There is no persistent DSN change.

With polling enabled, SQLExecute and SQLExecDirect start a worker. On
SQL_STILL_EXECUTING repeat the same function with the same arguments
until it returns a final code. Keep bindings, indicators and output buffers
alive and unchanged throughout. SQL_NEED_DATA resumes the usual synchronous
SQLParamData sequence. In alpha.234, preparation, fetch and SQLMoreResults remained synchronous.

Only one operation may be outstanding per connection. Use separate connections
for parallel work. After SQLCancel continue polling, even before freeing the
statement or disconnecting. A cancellation observed by SQLite returns HY008.
A completed write can still return success. The final poll releases the worker.
Concurrent foreground calls on Unix still require Driver Manager or application
serialization. Unix builds require pthread support and thread-safe SQLite.

### Alpha.235 — preparation and result polling

SQLPrepare now uses statement polling when SQL_ATTR_ASYNC_ENABLE is ON.
Windows also polls SQLFetch, SQLFetchScroll and SQLMoreResults. Keep bound
row buffers and status pointers valid until the final poll. A different
function cannot collect the pending result. SQLMoreResults can execute
a write, so always poll the original call to completion after SQLCancel.
An interrupted batch discards later commands. Synchronous mode stays the
default. Each outstanding call uses a worker thread, including cached fetches.

On Debian with unixODBC 2.3.12 the manager returned HY010 when polling
SQLMoreResults and after an asynchronous fetch ended with SQL_NO_DATA.
Non-Windows builds therefore complete these three result operations inline
by default. For direct testing build a second copy with -DCIS_ASYNC_RESULTS=1
and pass its path as the second library argument to test_legacy_handles.py.

### Alpha.236 — cancellation and concurrent diagnostics

While execution is outstanding, SQLCancel can still cancel a deferred
parameter request before the final poll reports SQL_NEED_DATA. The poll
then reports SQL_ERROR with HY008. Retry by executing the statement again.
After a completed write, late cancellation preserves the successful result.

The SQLite busy callback checks cancellation and the statement deadline
both before and after sleeping. SQL_ATTR_QUERY_TIMEOUT is in seconds and
the connection Timeout setting is in milliseconds. A shorter statement
deadline can interrupt a longer lock wait with HYT00.

Calls rejected during polling report HY010 separately on each handle.
Polling the original statement retrieves its worker result without clearing
the diagnostic on another statement or connection handle.

### Alpha.237 — Unicode catalog polling

With SQL_ATTR_ASYNC_ENABLE on, the Unicode catalog entry points use the
same statement worker as SQLExecute. Filters are converted and copied
before launch. Repeat the original function until its final return code,
then fetch rows as usual. Calls on the same connection remain serialized.
SQLProcedures and SQLProcedureColumns return empty result sets for SQLite.
The separate ANSI-only build retains synchronous catalog calls.

SQLTables now reports SQLite failures instead of returning an empty
catalog. Cancellation and statement timeouts discard incomplete metadata.
After HY008 or HYT00 the statement can be reused once the lock is released.

### Alpha.238 — parameter arrays and parameter direction

Batch cleanup releases text and BLOB copies across the frozen array size,
including partial snapshots and ignored slots. Peak memory still depends
on the total size of the active parameter sets.

SQLBindParameter rejects output-only and streamed output directions with
HYC00 and invalid directions with HY105 in ODBC 3. A rejected replacement
leaves the old binding intact. SQL_PARAM_INPUT_OUTPUT remains an input
alias for legacy SQLSetParam mappings. SQLite does not supply procedure
output values. Use SQL_PARAM_INPUT for ordinary markers and fetch a result
set for values produced by SQLite. See the [Microsoft parameter direction
reference](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindparameter-function).

### Statement diagnostic headers (alpha.239)

SQLGetDiagField and SQLGetDiagFieldW expose SQL_DIAG_DYNAMIC_FUNCTION and
SQL_DIAG_DYNAMIC_FUNCTION_CODE for the current execution, including failed
commands and individual SQLMoreResults steps. The driver stores the code
without retaining SQL text for diagnostics. VALUES maps to SELECT CURSOR,
REPLACE to INSERT. Unrecognized commands such as PRAGMA return an empty
name and SQL_DIAG_UNKNOWN_STATEMENT. Reading diagnostics preserves the header.
The Driver Manager supplies SQL_DIAG_RETURNCODE as described in
[SQLGetDiagField](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17).

### Exact numeric result conversion (alpha.240)

SQLGetData with SQL_C_NUMERIC reads a 19-byte SQL_NUMERIC_STRUCT with
precision 38 and scale 0. SQLBindCol resets these defaults. To override
them, set SQL_DESC_PRECISION (1 through 38) and SQL_DESC_SCALE (-128
through 127) on the application row descriptor after binding. Use
SQL_ARD_TYPE with SQLGetData to request the descriptor settings.

Conversion accepts decimal text with an optional signed exponent. It
truncates toward zero (01S07 for discarded nonzero digits), reports 22003
on magnitude overflow and 22018 for malformed text. The conversion cannot
restore digits already lost to SQLite REAL storage. Use TEXT for exact
decimal strings beyond SQLite integer precision. SQL_C_DEFAULT is unchanged.
This release covers reading results only, including bound arrays.

### Exact numeric writes (alpha.241)

SQLBindParameter accepts SQL_C_NUMERIC input. The 19-byte value contains
a sign (1 positive, 0 negative) and a 16-byte little-endian magnitude.
Set SQL_DESC_PRECISION and SQL_DESC_SCALE on the APD after binding
(defaults 38 and 0). These fields define the input representation even
for SQLPutData. The two corresponding bytes of the structure do not
override them. Positioned writes use the ARD instead.

SQL_NUMERIC and SQL_DECIMAL targets use ColumnSize and DecimalDigits
for output precision and scale. Conversion truncates fractional digits
toward zero and reports 22003 for overflow. For example, magnitude 12345
at APD scale 3 becomes 12.34 at SQL scale 2. A character target retains
12.345 and reports 22001 if the output exceeds its declared length.
An invalid sign reports 22018. Zero is emitted without a minus sign.

The driver binds these decimal strings as SQLite text. Use TEXT affinity
for exact storage. SQLite may convert a numeric-looking string in a NUMERIC
or DECIMAL column to INTEGER or REAL, losing trailing zeros or precision.
See [ODBC numeric descriptors](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/overriding-default-precision-and-scale-for-numeric-data-types?view=sql-server-ver17)
and [numeric conversions](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-numeric?view=sql-server-ver17).

### Exact numeric input for integer targets (alpha.242)

For SQL_C_NUMERIC input to SQL_TINYINT, SQL_SMALLINT, SQL_INTEGER and
SQL_BIGINT, the driver truncates fractional digits toward zero before
checking the signed target range. It returns SQL_SUCCESS on fractional
truncation and SQL_ERROR with 22003 on whole-digit overflow. For example,
127.9 fits a signed tiny integer as 127, while 128 fails. Character
parameter conversion is unchanged. See the
[ODBC numeric conversion table](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-numeric?view=sql-server-ver17).

### Integer input to decimal and character parameters (alpha.243)

SQLBindParameter now converts signed and unsigned integer input to decimal
text for SQL_NUMERIC and SQL_DECIMAL, applying the target precision and
scale before SQLite affinity. Character targets receive decimal text and
enforce a nonzero ColumnSize, including the minus sign (22001 if too short).
This changes the SQLite storage class of these parameters to TEXT in
expressions without affinity.

The entire SQL_C_UBIGINT range fits NUMERIC(20,0) and VARCHAR(20).
A signed BIGINT target still rejects values above 9223372036854775807
with 22003. Approximate targets can round large integers. For exact
storage use a TEXT column, as SQLite NUMERIC affinity can convert text
to REAL. Positioned writes are unchanged.

### Character input to exact decimal parameters (alpha.244)

SQL_C_CHAR and SQL_C_WCHAR parameters targeting SQL_DECIMAL or SQL_NUMERIC
must represent a complete decimal literal, optionally signed and with an
exponent. The driver applies the requested scale and precision (38 when
ColumnSize is zero) without a floating-point intermediate. It binds
normalized decimal text. SQLite column affinity still applies.

Malformed literals return 22018. Loss of whole or nonzero fractional digits
returns 22001. Redundant trailing zeros are allowed. For example, DECIMAL(5,2)
accepts 1.2300 as 1.23 and rejects 1.231. Applications storing arbitrary
strings should bind a character SQL target. See the
[ODBC character conversion table](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/c-to-sql-character?view=sql-server-ver17).

### Floating-point input to exact decimal parameters (alpha.245)

Advanced > Use exact binary value controls ExactBinaryDecimal. The
connection string overrides the DSN. The option affects SQL_C_FLOAT and
SQL_C_DOUBLE inputs targeting SQL_DECIMAL or SQL_NUMERIC only.

* 0 (default) chooses the shortest decimal that converts back to the
  original C value at its original precision, using nearest-even ties.
* 1 expands the exact binary value before truncating toward zero.

For DOUBLE 1.15 and DECIMAL(5,2) these return 1.15 and 1.14 respectively.
Both enforce target precision (22003 on whole-digit overflow) and emit
decimal text at the requested scale. SQLite column affinity still applies.
For example, use TEXT to retain exact digits and trailing zeros. These
parameters previously reached SQLite as REAL without scale enforcement.

### Windows attribute names (alpha.246)

Windows setup and connection parsing now match the full option name,
case-insensitively. Alpha.245 silently skipped ExactBinaryDecimal in a
connection string because its name exceeded 15 characters. Setup also
skipped AdvisoryAccessMode and ForceDSNDatabase in ConfigDSN attribute
lists. Stored DSN policy still controls access and database selection.

### Floating-point input to character targets (alpha.247)

SQL_C_FLOAT and SQL_C_DOUBLE parameters targeting CHAR, VARCHAR,
LONGVARCHAR or their wide counterparts now bind SQLite TEXT. Expressions
without column affinity previously received REAL. The driver chooses
decimal digits that round-trip to the original C precision and uses a
period regardless of locale. It uses exponent notation for extreme
values or narrow fields. Negative zero becomes 0. If no supported
representation fits a nonzero ColumnSize the driver reports 22001.
ExactBinaryDecimal remains specific to DECIMAL and NUMERIC. SQLite
column affinity can still convert the text on storage.

### Single-precision rounding and native REAL reads (alpha.248)

Text converted to SQL_C_FLOAT or bound to SQL_REAL now rounds directly
to binary32. This avoids rounding twice near a midpoint. Native SQLite
REAL results retain their binary64 payload for SQL_C_FLOAT and SQL_C_DOUBLE
in both materialized and stepped rows. Character reads retain the existing
display text. Keeping this payload costs eight bytes per REAL value that
was not already an exact key, plus a byte per allocated cell when the
storage class array was not already needed.

### Native REAL to exact results (alpha.249)

SQLGetData and bound fetches use the saved SQLite binary64 value for
integer, BIT and SQL_C_NUMERIC conversion. Integer conversion truncates
toward zero and checks the destination range. Whole REAL values retain
their exact integer digits in either mode, including values above 2^53.
This cannot restore precision lost before SQLite stored the value.

ExactBinaryDecimal now also applies to fractional REAL results requested
as SQL_C_NUMERIC. At scale 2, REAL 1.15 returns 1.15 by default and 1.14
with 01S07 in exact mode. Nonfinite REAL values return 22003 for numeric
targets. Character results retain SQLite display formatting.

### Whole floating-point parameters (alpha.250)

When binding SQL_C_FLOAT or SQL_C_DOUBLE to DECIMAL or NUMERIC, both
ExactBinaryDecimal modes preserve every digit of an integral input before
applying the requested scale and precision. This cannot recover digits lost
before binding. Fractional inputs retain the selected conversion mode.
Character targets are unchanged.

### Large whole floating-point parameters as text (alpha.251)

For CHAR, VARCHAR, LONGVARCHAR and their wide variants, whole FLOAT and
DOUBLE inputs beyond the consecutive integer range use their exact integer
digits through 38 digits when the field fits. This can change the spelling
of existing values such as FLOAT 2147483520 (formerly 2147483500).
Narrower fields retain round-trip formatting and return 22001 if it cannot
fit. SQLite column affinity may still convert the bound text on storage.

### BIGINT parameters bound to SQL_REAL (alpha.252)

Signed and unsigned 64-bit integers now round directly to binary32 for
SQL_REAL. An intermediate binary64 conversion could move a value onto
a midpoint and select the wrong neighbor. SQL_FLOAT and SQL_DOUBLE keep
their binary64 conversion.

### UTF-16 result boundaries (alpha.253)

SQL_C_WCHAR text returned by SQLBindCol and SQLGetData no longer ends
with half a surrogate pair. SQLGetData advances only by the payload bytes
copied. A buffer too small for the next pair and terminator returns an
empty terminated chunk with 01004 and leaves the position unchanged.
Use at least six bytes for UTF-16 chunks to ensure progress. Indicators
report the remaining bytes before the call, excluding the terminator.

### UTF-8 result boundaries (alpha.254)

SQL_C_CHAR text in UTF-8 mode (OEMCP=0) retains complete UTF-8 characters
when truncated by SQLBindCol or SQLGetData. If the next character cannot
fit with its terminator, SQLGetData returns an empty terminated chunk
with 01004 and leaves the offset unchanged. Use at least five bytes to
ensure progress. Invalid byte sequences retain bytewise behavior.
Windows code-page conversion and SQL_C_BINARY reads are unchanged.

### Reusing a statement after a batch constraint error (alpha.254)

After SQLMoreResults returns 23000 for a duplicate key following a partial
read, call SQLFreeStmt(hstmt, SQL_CLOSE) before SQLExecDirectW or SQLPrepareW.
Both the Microsoft Windows x64 Driver Manager and unixODBC returned 24000
on immediate reuse in this scenario. Both accepted reuse after SQL_CLOSE.
Direct calls to the driver succeeded either way. This was observed with
MultiStatements enabled and StepAPI both off and on.

</details>

<details>
<summary>Linux deployment history</summary>

## Private deployment history for cis5

Use the helper from a verified package built with the fix in `38ba432`
for all operations on a prefix containing cis5. Keep each package and
its checksum file intact. The earlier helper only recognized cis1 through
cis4. It reported `Unexpected manager` before creating the prefix on
glibc amd64 test.5 and test.6 and on every test.7 target.

Local builds with `CIS_BUILD_VERSION=0.12.0-test.8` from clean source
`38ba432` used SQLite 3.55.0 and unixODBC 2.3.12-cis5. The following
checks used temporary private directories and synthetic data.

| Check | Targets | Result |
| --- | --- | --- |
| Install, status, ODBC W query, CLI integrity checks and removal | amd64, i386, arm64, armhf and riscv64 with both glibc and musl | 10/10 passed. Database and DSN hashes stayed unchanged. |
| Install 0.11.0, upgrade to test.8, activate 0.11.0, reactivate test.8 | amd64 with both glibc and musl | Both passed. A new client loaded the selected manager and driver at each step. |
| Strict package regression with the shipped helper and pyodbc | glibc amd64 and i386 | Both passed. |
| Unknown or duplicate manager, damaged package, locking and reinstall | glibc amd64 | Rejected installs preserved the previous version or left the new prefix absent. |

Each ODBC probe checked the exact BIGINT and UTF-8 bytes after NFC.
The x86 tests ran on an amd64 host. ARM and RISC-V used QEMU user
mode. Repeat release checks on the selected candidate packages.

</details>

<details>
<summary>Archived build and acceptance notes</summary>

The [Linux full regression](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression)
and [Windows upgrade](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance)
used local 0.12.0-rc.1 packages from `4aa5957`. The Windows transition
scripts are pinned separately at `32bcbf7`.

Check the version in `build-info.txt` alongside the source commit and
hashes. The [combined Windows alpha.6](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0120-alpha6-unicode-queries)
was built locally from `f93edb0` with `CIS_BUILD_VERSION=0.12.0-alpha.6`.
The [ten Linux test.7 packages](cis-fork/unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7)
used `8258f96` with `CIS_BUILD_VERSION=0.12.0-test.7`. At those commits
`cis-fork/VERSION` still contained `0.12.0-alpha.5`. A build using the
default name alone cannot identify either tested package.

For 0.11.0 the release profile is
`full`. The 0.10.0 exception reused the full
[RC1 results](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#local-linux-acceptance-for-0100-rc1)
for unchanged code and exercised the final Linux packages with
`express`. Keep the installed Windows draft acceptance.

For 0.10.0-alpha.3 use the [verified ZIP from efa0932](cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-arm64-alpha3).
The initial cc4363f package has a DBC startup failure on Windows.

For alpha.4 see [combined setup acceptance](cis-fork/tests/WINDOWS-ACCEPTANCE.md#combined-windows-installer-alpha4)
for the checksums, hosted Windows tests, Wine commands and untested systems.

The earlier [Windows acceptance workflow](cis-fork/tests/WINDOWS-RELEASES.md#transition-from-the-complete-rc1-installation)
checks the RC1 and release installations, preserves a temporary
User DSN across both wizards and exercises the registered x86 and x64
drivers. Use the command and test manifest supplied with the handoff.

### Updating the Windows acceptance station

For each future x64 candidate, ship `tests/Install-CIS.ps1` and
`tests/CisPackage.psm1` together under `tests/<candidate>/`. Put the verified
package under `packs/<candidate>/`. Provide the exact 64-bit PowerShell
command in the candidate instructions with `-ManifestHash` set to the SHA-256
of the known local `SHA256SUMS`. Use `-Package` for a different package folder.
The installer script needs no Python or extra installation switch.

1. Close Capture and other ODBC clients. The script checks the package,
   the x64 driver and its Windows uninstall registration. A matching build
   only gets its DLL checked. An absent driver goes straight to setup.
2. For an older alpha or RC in the same release series, complete the registered
   CIS uninstall wizard. The script waits for the DLL, uninstaller and
   registrations to disappear before starting setup. Leave DSNs and data
   in place for the upgrade. Windows may request elevation for each wizard.
3. Review the initial choices in setup. The script reads the three optional
   component flags before removing alpha.355 or later. It passes their sum
   as `/CISCOMPONENTS=N` to setup (SQLite shell 1, DBC GUI 2, DBC CLI 4).
   Zero means driver only. The driver is always required. The choices
   apply to this run only. Upgrades from older packages use the defaults.
4. The script verifies the installed version, registration and DLL hash.
   If setup is cancelled after removal, rerun the command and select
   components again to restore access. There is no automatic rollback.

The script orders alpha builds, release candidates and the final version within one
major.minor.patch series. A bare release such as `0.2.0` follows all RC builds
of that version. An exact version match requires the expected DLL digest.
Sequence and patch numbers compare numerically.
A different test label at the same rank does not qualify as an upgrade.
An ambiguous registration, downgrade, unrecognized version or failed
removal stops automatic replacement. Keep the previous verified installer,
its manifest hash and the component selection available. If setup fails
after a complete removal, restore the previous package as a fresh install
and reselect those components. Check the installed DLL and reconnect the
test DSN. A partial registration requires inspection before retrying.
The standalone NSIS installer still refuses an existing registration.

The acceptance runner also supports an explicitly pinned upgrade from a
stable release to a later series. Put `--previous cis-REV:OLD_SHA256`
before the suite and the new manifest hash, for example
`install_cis_acceptance.py --previous cis-REV:OLD_SHA256 --transactions NEW_SHA256`.
REV identifies the recovery package directory under `packs`. Both hashes
cover the corresponding SHA256SUMS files. The runner simulates upgrade
decisions, checks both packages and compares the installed version and DLL
with the recovery kit before removal. Keep that kit for manual recovery.
The same command verifies an already installed target without another removal.
`Install-CIS.ps1 -VerifyOnly` skips both wizards. For DBC acceptance,
`Test-DBC.ps1 -Install` uses the same upgrade checks after the portable
tests. Without the switch that test never changes the installation.
To check a particular installation, use `-ExpectedComponents` with the
selection from the last setup and `-DocumentsHash` with the matching
[document manifest](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#installed-files-and-precision-follow-up).
Without reference hashes the four required documents are checked for
presence only.
`Test-CisUpgrade.ps1` exercises the upgrade decisions with simulated
registrations and process results. With `-Candidate`, `-ManifestHash`,
`-DocumentsHash`, `-ExpectedComponents` and `-TargetVersion` it first
checks the actual installed package and previews the initial component
selection. The target is a version string only. This check starts no wizard
and needs no target binary. Each script writes a new log under
`tests/<candidate>/logs/`.

For a full station test, run [install_cis_acceptance.py](cis-fork/tests/install_cis_acceptance.py)
with `--combined` and the manifest hash. The hash alone selects only installation and replay.
It calls the DBC installer test with installation enabled, verifies a
disposable User DSN across the upgrade and runs the Capture replay probe.
It requires the x86 and x64 DBC tools, test helpers and synthetic fixtures
listed in the [acceptance record](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#scripted-upgrade-to-alpha356).

See [test selection](cis-fork/tests/README.md#test-selection) for routine and release coverage.
The 0.10.0 builds used express checks. Debian i386 and the four
experimental cross-builds verified BIGINT via isql and CLI readback.
The other five targets used the relocated package test. The extracted
amd64 archive was checked again after assembly.

Pull requests and pushes to `master` and `release/**` produce test
artifacts. Their filenames, driver dialogs, Windows DisplayVersion
and Linux library name include the run ID and attempt. The optional
download test compares all four upstream SQLite files with the bundled
copies. Builds use the verified bundled engine.

A release requires manual dispatch on a matching signed version tag.
Use `./publ.sh --release --draft` only after reviewing the source commit.
The workflow signs all three Windows payloads with the test certificate,
rebuilds the installer from them and signs it. Check the timestamp
status in `build-info.txt`. Windows may report an unknown publisher.
A missing test signature stops release packaging. Pull requests receive
no signing material.

| File | Contents |
| --- | --- |
| `sqliteodbc-cis-windows-<version>.exe` | One [installer](cis-fork/README.md#combined-windows-installer) for x86, x64 and ARM64. |
| `sqliteodbc-cis-windows-<version>.zip` | The identical installer, three driver DLLs, three sets of SQLite CLI, cis-snapshot and DBC tools, licenses, documentation, build logs and internal checksums. |
| `sqliteodbc-cis-linux-<cpu>-<version>.tar.gz` | Five glibc archives. Each has the driver, CLI, cis-snapshot, deployment helper, profile, patched unixODBC manager, launcher, manager sources, licenses and checksums. |
| `sqliteodbc-cis-linux-<cpu>-musl-<version>.tar.gz` | Five musl archives for the same CPUs. Use the [target table](cis-fork/packaging/LINUX.md). |
| `build-info.txt` | Commit, run, engine version and Windows signing status. |
| `SHA256SUMS` | SHA-256 of the other 13 files. |

All Linux builds must pass with the bundled manager without
exceptions. Only the system manager has a documented ANSI diagnostic
limitation. GitHub attestations cover all 14 files. `./publ.sh --release --download
v0.11.0` verifies the draft against the tag, commit and workflow. Keep the
download and its adjacent `.publ` receipt intact. Use `--verify v0.11.0
--from DIR` to compare the tested copy with a fresh download. Extract
archives outside that directory. Check the actual Windows installation,
Capture CIS and Altium and verify Linux deployment before publishing.
See `./publ.sh --help` for the separate publication step.

## Acceptance tests

Use the [Windows acceptance guide](cis-fork/tests/WINDOWS-ACCEPTANCE.md#github-release-v0110)
with the matching test kit. The upgrade check from 0.11.0 RC1 uses
[`transition_windows.py`](cis-fork/tests/transition_windows.py) with `--draft11` and
the SHA-256 of the test manifest. It verifies both packages, runs both
wizards when required and exercises x86 and x64 clients. The x64 tests
run the combined regression against the installed driver.

Use [`--installed`](cis-fork/tests/WINDOWS-EARLY.md#full-automated-windows-x64-regression)
for the older matrix on a trusted installed DLL. Live Capture, Altium
browsing and installer recovery require separate runs.

### Historical encoding and type probes

For alpha.13, see the focused default C-type harness and Windows acceptance steps in `cis-fork/tests/DEFAULT-CTYPE-ACCEPTANCE.md`. Alpha.12 NOSCAN acceptance is recorded in `cis-fork/tests/NOSCAN-ACCEPTANCE.md`. Alpha.11 SQLNativeSql acceptance is recorded in `cis-fork/tests/SQLNATIVESQL-ACCEPTANCE.md`; alpha.10 diagnostic results are recorded in `cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md`.

For the warning-clean build, run `py -X utf8 odbc_raw_probe.py --dsn TEST_CIS_FORK --bigint-only --expect-sqlite-version 3.55.0` after installation. The version assertion runs `SELECT sqlite_version()` through ODBC, independently of the bundled CLI; also run `sqlite3.exe -version` from the installed directory. This checks signed 64-bit min/max, unsigned 64-bit max, both fetch APIs and the ANSI driver-name metadata in one disposable database connection. It does not exercise bulk updates or SQL_C_DEFAULT.

On Windows x64, install side by side and use an ASCII-named test DSN. With 64-bit Python, run in a directory with an ASCII path. The probe uses a disposable database and explicitly tests OEMCP=0/1, NoWCHAR=0/1, A/W interfaces, SQLGetData/SQLBindCol; it asserts CHAR/WCHAR bytes and logs DEFAULT for observation.

0. In the DSN dialog verify `SQLite runtime: 3.55.0` and that `CIS build version` matches the installer version (including any test suffix). Test a valid existing database, a missing filename (verify no database is created), and a non-SQLite file. Change the filename without saving, test it, then cancel and verify the registered DSN is unchanged.
1. In GUI enable OEMCP, disable Force OEMCP. Reopen dialog and inspect registry values (REG_SZ). Run `py -X utf8 odbc_raw_probe.py --dsn TEST_CIS_FORK --expect-force 0 --expect-sqlite-version 3.55.0` from a directory containing the test script. For explicit OEMCP=0 CHAR must remain UTF-8; explicit OEMCP=1 CHAR must be CP1251 on the measured locale; WCHAR stays UTF-16LE.
2. Set Force OEMCP=1 and optionally OEMCP=0. Reopen dialog, inspect registry, run the same test with `--expect-force 1 --expect-sqlite-version 3.55.0`. Explicit OEMCP=0 and 1 must both return CP1251 for CHAR. WCHAR and SQL type selection must remain unchanged. Disable Force again and rerun step 1.
3. Test the Capture CIS 25.1 integration on a copy: Cyrillic names, values, save/reopen DBC, exact Cyrillic search and filtering, transfer of properties to a schematic. Do not use a production database for the first test. Check standard Werner still works alongside the fork. Check uninstallation removes only the fork registration and files.
4. For SQLConnect(A/W), confirm the same registered DSN policy using a client that uses SQLConnect rather than SQLDriverConnect. The release acceptance suite now covers this path; see `cis-fork/tests/WINDOWS-ACCEPTANCE.md` in the repository.

Known limitations: the upstream GUI persistence root cause was not established; the patch adds checked writes but cannot guarantee that a stale DBC is refreshed. SQL_C_DEFAULT now follows the reported SQL type and fixed-width transfers; applications that depended on the former BIGINT-as-text or WCHAR-as-CHAR behavior must use an explicit C type. Unsigned SQLite INTEGER writes above INT64_MAX are rejected rather than wrapped. Other existing conversion limitations are not comprehensively audited in this step. For Unicode matching, see [explicit comparison functions](cis-fork/README.md#experimental-unicode-comparison) and the read-only search preview. Never publish logs containing real paths, database records or connection strings.

</details>
