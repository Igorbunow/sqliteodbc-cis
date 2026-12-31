# Roadmap and release criteria

[Documentation](../docs/README.md) · [Completed milestones](../CHANGELOG.md) · [Acceptance reports](tests/README.md)

## Current scope

**0.14.0 Alpha.4 catalog checks passed on Debian amd64. Native Windows is pending.** Start with the [0.13.0 audit](AUDIT-0.13.0.md),
the [driver comparison](AUDIT-0.13.0.md#comparison-with-current-odbc-drivers)
and the [first reproducible discrepancy](AUDIT-0.13.0.md#identifier-length-reproduction).
The reference is the [published 0.13.0 release](#public-verification-of-0130).
Compare the installed release with the local candidate before replacing it.

[Proposed stages](#plan-for-0140) · [Client investigations](#compatibility-investigations) ·
[Release gates](#0140-release-gates) · [0.13.0 history](#plan-for-0130) ·
[0.12.0 history](#stable-0120-handoff) · [Later candidates](#candidates-for-later-work)

## Plan for 0.14.0

**Goal.** A client can discover what its connection supports, retrieve
unambiguous metadata and tell whether a failed operation changed data.
A maintainer can reproduce the result on a known binary and verify the
same bytes after publication.

These are proposed stages. Each starts with a baseline on the same
fixture and ends with a test record. Identify the source, binary digest,
manager, ABI, API variant, StepAPI mode and actual execution environment.
Record the first unexpected result and a reduced case. Change the
component responsible only when the control isolates it. A test and
a documented limitation can close an investigation outside the driver.

| Order | Priority | Deliverable | Can start after |
| --- | --- | --- | --- |
| [Alpha.1](#alpha1-identifier-lengths) | First | Accurate identifier discovery and safe client example | Published baseline |
| [Alpha.2](#alpha2-driver-and-manager-diagnostics) | High | Capability and behavior comparison in diagnostics | Alpha.1 fixtures |
| [Alpha.3](#alpha3-numeric-input-and-write-outcomes) | High | Exact input conversion and write outcome tests | Baseline, reuse Alpha.2 diagnostics |
| [Alpha.4](#alpha4-catalog-consistency) | High | Catalog equivalence, invalidation and access checks | Alpha.1 names and Alpha.2 routes |
| [Alpha.5](#alpha5-batch-and-stream-lifetime) | Medium | Array, cursor, stream and cancellation regressions | Alpha.2 and Alpha.3 |
| [Alpha.6](#alpha6-public-release-verification) | Required before RC | Repeatable read-only public download verification | Independent of driver changes |

Preserve the file format, positional bindings, existing DSNs, presets,
Unicode and legacy code page behavior, read-only protections and support
for older systems. Keep optional features opt-in. Review any new public
setting against the [settings table](../docs/SETTINGS.md), both GUI
languages, [supported targets](../docs/PLATFORMS.md) and example clients.
Avoid adding options for behavior already covered by the specification.

### Alpha.1 Identifier lengths

**Status.** The [probe](tests/README.md#identifier-length-checks), driver
change and private unixODBC cis6 are implemented. See the
[Linux results](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0140-alpha1-identifiers)
and [native Windows results](tests/WINDOWS-ACCEPTANCE.md#native-alpha1-identifiers).
Both Windows widths confirmed the new bounds and passed the Unicode
checks. Upgrade, rollback and return preserved the temporary DSN and
database. The [resumed run](tests/WINDOWS-ACCEPTANCE.md#native-alpha1-resumption)
passed all 38 runtime stages. The strict ANSI mismatch on both versions
remains visible. The [Alpha.2 probe](#alpha2-driver-and-manager-diagnostics)
isolates the retained wide byte counts from diagnostic fields and Wine failures.

1. Extend the [inventory](tests/test_odbc_inventory.py) or add a focused
   companion. First demonstrate the three 255 reports and successful
   300-character retrieval against the released driver. Include 127,
   255, 256 and 300 characters, common 255-character prefixes, quoted
   identifiers, aliases, Cyrillic, CJK and a supplementary character.
2. Compare SQLGetInfo with SQLDescribeCol, SQLColAttribute, SQLTables,
   SQLColumns and key lookup. Test length-only, one short, exact with
   terminator, then retry. Distinguish bytes, SQLWCHAR units and character
   counts. Exercise direct W, manager A/W, both StepAPI modes and ODBC
   2, 3 and 3.8 where supported. Include the native Windows x86/x64
   manager before accepting a change to the advertised contract.
3. Review the [three definitions](AUDIT-0.13.0.md#identifier-length-reproduction)
   independently in the [information switch](../sqliteodbc-0.99991/sqlite3odbc.c).
   Use the specified unknown value where applicable. Document the
   rationale for the general identifier field. Check clients that
   allocate fixed buffers or interpret zero as an empty name.

**Exit.** Each reported bound has an evidence-backed meaning. Full reads
and retries distinguish both long names, with the right lengths, warnings
and terminators at each boundary. No client selects the wrong column.
Keep ordinary short labels, SQLSTATEs and exact values unchanged.
Use the [column name retry example](ODBC_API.md#read-a-complete-column-name).

### Alpha.2 Driver and manager diagnostics

**Status.** The [optional capability probe](../docs/TROUBLESHOOTING.md#compare-the-manager-and-driver)
has [Debian and Wine results](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha2-odbc-capabilities).
It uses the existing Alpha.1 driver without a binary version change.
[Windows x64](tests/WINDOWS-ACCEPTANCE.md#native-alpha2-capabilities)
passed both StepAPI modes. The manager retained wide byte counts for
short and length-only ANSI reads of both names and diagnostic messages.
All six statement cancellations and reuse checks passed.

- Extend the [local probe](tools/odbc_probe.py) with an optional
  capability report. Preserve existing invocations and JSON fields.
  Record the selected route, function flags and small behavioral tests
  separately. Distinguish supported, unsupported, unavailable and failed.
  Require a deliberate, trusted choice of library for direct calls.
- Compare SQLGetFunctions individually and by bitmap, SQLGetInfo, ANSI
  diagnostic length and statement cancellation. Exercise [ODBC 3.8](tests/test_odbc38_compat.py)
  on disposable data. Capture the current HY095 report for ID 1022 and
  the actual HY008 completion independently. Never infer connection
  cancellation from a statement result.
- Repeat with the stock and private managers, native Windows and Wine
  where available. Keep [known ANSI exceptions](AUDIT-0.13.0.md#what-the-manager-changes)
  specific to the tested stack. Review upstream changes against
  [private manager tests](tools/unixodbc/README.md) before patching.

**Exit.** A user can distinguish failure to connect from an optional
feature mismatch. Each exception names the exact route and case.
Unexpected exceptions fail the check. Existing probes and offline
[issue ZIP tests](tests/test_odbc_probe.py) still pass. The optional
attachment excludes paths, DSNs, SQL, connection strings and secrets.

### Alpha.3 Numeric input and write outcomes

**Status.** The [portable test](tests/README.md#numeric-writes) passed
the storage and rollback checks on [Debian and Wine](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha3-numeric-writes).
[Native Windows x64](tests/WINDOWS-ACCEPTANCE.md#native-alpha3-numeric-writes)
passed all six combinations. Private unixODBC cis7 corrected the numeric
diagnostic positions on Debian amd64. System unixODBC and Wine retain
the documented failures. Repeat the bundled checks on the remaining
Linux targets before release. Defer live CAD until after Alpha.5.

- Turn the [Capture grouped integer](../docs/CAD.md#capture-rejects-a-grouped-integer)
  into a portable regression. Compare `2147483648` with versions grouped
  by spaces, U+00A0 and U+202F. Check signs, empty strings, NULL, range
  boundaries, values beyond exact double precision, fractional input
  and [declared decimal scale](tests/test_decimal_types.py).
- Exercise numeric and text bindings, ANSI and wide, including short
  buffers. Separate input conversion, storage class and display. Check
  native error, SQLSTATE, row and parameter attribution where supported.
  Query the file independently after commit, rollback and failed input.
- Use a temporary CAD fixture for linked records. Keep a copyable
  ungrouped example, a recovery instruction and exact expected values
  in the guide. Never normalize separators silently.

**Exit.** Grouped integer input on the reproduced binding still yields
22018. The valid control stores the exact integer. A failed and rolled
back attempt leaves no extra part or link. A corrected attempt stores
one part and one link. Record out-of-range and truncation separately.

### Alpha.4 Catalog consistency

**Status.** [Paired catalog tests and measurements](tests/ODBC-ACCEPTANCE.md#alpha4-catalog-consistency)
passed on both Debian managers, including read-only SMB scans. Wine 11
passed both Unicode routes. Its ANSI path still fails with a NULL
argument. Run the [full native control](tests/WINDOWS-TRANSITIONS.md#catalog-consistency)
on the installed Alpha.1 driver. No change to the driver or defaults.
Review the private unixODBC corrections together for upstream after 0.14.0.

- Expand [metadata tests](tests/test_metadata_options.py) across
  SchemaRefresh, CatalogObjects and MetadataCache. Compare ordered
  results, types and privileges with Off and Auto on the same fixture.
  Include NULL, empty, wildcard, escaped and exact arguments, long shared
  prefixes, views, FTS shadow tables and a restricted column.
- Use two connections. Test committed and rolled-back DDL, reprepare,
  ATTACH/DETACH, transaction changes and reconnect. Compare with a fresh
  independent connection at the same snapshot. Verify restricted writes
  stay denied even when all catalog objects are visible.
- Repeat the [paired benchmark](tests/README.md#metadata-cache-on-linux-and-smb)
  locally, then on an approved disposable share when available. Record
  call counts, medians, variation and cold versus warm results. Keep
  remote trials separate. Never use multi-host WAL.

**Exit.** Zero unexplained result differences, stale classifications or
permission changes. Record expected differences between explicit modes.
Keep MetadataCache off by default. A performance proposal requires
reproducible benefit on a named workload and measured memory cost.

### Alpha.5 Batch and stream lifetime

- Combine [array tests](tests/test_windows_arrays.py) with a failure in
  the first, middle and last set. Check processed counts, row status,
  diagnostic positions and persisted rows under autocommit and explicit
  transactions. Test result advancement and early close of opt-in batches.
- Compare buffered and stepped reads, deferred parameters and incremental
  [BLOB reads](tests/test_blob_read.py) and [writes](tests/test_blob_write.py).
  Measure time to first row, full drain and peak memory separately.
  Check empty and NULL values, chunk boundaries and data larger than
  the buffer. Compare exact content and byte counts after reopen.
- Add lock contention, timeout, cancellation, statement reuse, disconnect
  and rollback to the highest-risk paths. Bound each isolated process.
  Track [shared descriptor, Excel and platform controls](#compatibility-investigations)
  separately. Compare blank Excel automation with QueryTables and record
  both process exits. Never end a pre-existing session.

**Exit.** No partial committed BLOB, duplicate replay, stale binding or
unexplained persistence. Each status agrees with the independent read.
A canceled statement can be reused or produces its documented sequence
error. Keep explicit ARD detachment until the alternate control passes.

### Application checks after Alpha.5

Schedule [live CAD checks](tests/WINDOWS-TRANSITIONS.md#live-cad-checks)
after Alpha.5. Use the then-current verified candidate for Capture CIS
switching, exact integer input, search and read-only Altium browsing.
Keep the [release gates](#0140-release-gates) for the actual release
artifacts. No live CAD acceptance is claimed for Alpha.1.

### Alpha.6 Public release verification

- Add a separate, read-only command beside the existing [draft checks](../docs/BUILDING.md#preview-publication).
  Reuse [release layout and verification](packaging/release-assets.py).
  Derive the expected set from the release plan and compare the signed
  tag target, release ID, asset IDs, names, sizes, SHA-256, manifests,
  build identity and installer copies against an accepted receipt.
- Test offline first with a saved release and synthetic responses.
  Cover a missing, extra, duplicated, renamed or replaced asset, a
  changed ID with identical bytes, stale metadata, malformed checksum,
  truncated download and interrupted transfer. Separate generated source
  downloads from published assets. Require Latest only on request.
- On an authorized live check, fetch anonymous public bytes in a new
  folder. Limit requests to reads. Never publish, edit, retag, upload,
  change Latest or refresh the trusted receipt on a discrepancy.

**Exit.** A valid historical release passes without being Latest.
Each negative fixture exits nonzero and identifies the mismatch or
incomplete check. Repeat the [public verification](#public-verification-of-0130)
on the same release without any change to its state.

### 0.14.0 release gates

1. **Before RC.** Close or explicitly defer each stage with evidence,
   resolve every unexplained regression, update the settings, examples,
   compatibility notes and changelog. Preserve the status of native,
   emulated, structural and unrun checks separately.
2. **Candidate.** Repeat the [Linux matrix](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-rc1-qualification)
   on ten glibc and musl targets, including CLI startup, manager selection,
   deployment and rollback. Recheck the Windows x86/x64 package, ARM64
   controls, test signatures, console and [installer transition](tests/WINDOWS-TRANSITIONS.md)
   from the previous stable release and back with the same temporary
   DSN and data. Repeat the combined suite (38 x64 stages at baseline)
   and both client widths. Rebuild and requalify after RC code changes.
3. **Package coverage.** Use the agreed layout (18 files at baseline).
   Keep XP, 98/2000 and macOS experimental. Verify both Universal 2
   slices and run the exact ZIP on native hosts where available. Keep
   ARM64 Windows, old Windows guests, Apple Silicon and macOS 14 native
   results open until observed. A non-elevated PowerShell run has the
   lowest priority and waits for an available session. No system changes
   are needed for it.
4. **Draft and stable.** Follow [release checks](#release-checks).
   Match provenance, manifest, receipt and native acceptance to the
   actual candidate. Recheck Capture switching, integer input and search,
   Altium viewing and independent ODBC writes. Data loss, unauthorized
   writes, incorrect identity, failed recovery or unexplained regressions
   block release. Release builds, signing a tag and publishing are
   separate decisions. Verify public bytes after publication.

## Plan for 0.13.0

**0.13.0 was published as stable Latest on 31 December 2026.** All
[18 release files](#verified-0130-draft) matched the accepted download
after the [native Windows cycle](tests/WINDOWS-ACCEPTANCE.md#windows-0130-draft-acceptance)
and [three live CAD checks](tests/WINDOWS-ACCEPTANCE.md#live-cad-on-the-0130-draft).
The [public download checks](#public-verification-of-0130) passed.

RC1 completed the
[GitHub test build](#rc1-github-test). The [local matrix](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-rc1-qualification)
covers ten Linux targets and the 18-file layout. The
[native Windows cycle](tests/WINDOWS-ACCEPTANCE.md#native-windows-0130-rc1)
passed upgrade, rollback and return from Alpha.8, both client widths
and all 38 x64 stages. [ARM64 ANSI catalog calls](tests/WINDOWS-ACCEPTANCE.md#windows-0130-rc1-local-qualification)
with NULL filters still fail under Wine. See the
[release record](#release-sequence-for-0130) and the
[release checks](#release-checks).

### Original scope and results

**Goal.** Help any SQLite ODBC user identify the driver a client actually
loaded, reproduce a problem with disposable data and verify an upgrade or
rollback. The [0.12.0 results](#stable-0120-handoff) are the baseline.
The driver and SQLite shell are unchanged in Alpha.3. The
[native Windows cycle](tests/WINDOWS-ACCEPTANCE.md#native-alpha3-cycle-and-interrupted-regression)
preserved the same temporary User DSN and database through all three
transitions. The [remaining checks](tests/WINDOWS-ACCEPTANCE.md#native-alpha3-acceptance-completed)
passed without reinstalling. Alpha.4 compares shared row descriptor release and
version queries directly and through the Windows driver manager.
Alpha.5 isolates descriptor allocation with DuckDB and Wine's test driver.
Alpha.6 makes [reporting an issue](../CONTRIBUTING.md#report-a-problem)
possible with a short description and an optional local diagnostic ZIP.
Alpha.7 compared six catalog functions before Alpha.8 introduced per-connection
metadata controls. Alpha.9 measured them locally and over SMB. The
[examples](../examples/README.md) now cover programming languages, desktop
applications and industrial data collection, reporting and recovery.

| Milestone | Delivered | Status and follow-up |
| --- | --- | --- |
| Alpha.1, steps 1 and 2 | [Getting started with CAD](../docs/CAD.md), driver identification and the compatibility switch on [Linux](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha1-driver-identity) and [Windows](tests/WINDOWS-ACCEPTANCE.md#native-upgrade-and-version-queries) | The [WineHQ retest](tests/WINDOWS-ACCEPTANCE.md#winehq-on-debian) passed ANSI version queries on x86 and x64. |
| Alpha.2, step 3 and [shell fixes](#alpha2-windows-sqlite-shell) | [Diagnostic probe](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha2-odbc-probe) and versioned SQLite patches. The Alpha.2.1 qualification build passed [ten Linux startup checks](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha21-package-startup) and the [installed Windows console checks](tests/WINDOWS-ACCEPTANCE.md#windows-0130-alpha21-combined-package). | The native upgrade was one-way. Step 4 moved to Alpha.3. |
| Alpha.3, step 4 | [Pair generator, offline replay and Wine tests](tests/WINDOWS-ACCEPTANCE.md#windows-0130-alpha3-package-pair) | All four native reads and the [continuation](tests/WINDOWS-ACCEPTANCE.md#native-alpha3-acceptance-completed) passed in an elevated session. Non-elevated testing is a future opportunity. |
| Alpha.4, manager compatibility | [Windows and Wine comparison](tests/WINDOWS-ACCEPTANCE.md#native-windows-and-wine-comparison) on x86 and x64. Native ANSI version calls passed. Explicit ARD detachment avoided the crash on both architectures. | Compare implicit release on another Windows manager build or with an independent driver. Wine 10, 11.0 and 12.0-rc3 stopped at allocation. |
| Alpha.5, independent ARD control | [Wine regression and independent driver](tests/WINDOWS-ACCEPTANCE.md#alpha5-independent-descriptor-checks). The [local Wine experiment](tests/wine-ard/README.md) passed all 18 SQLiteODBC-CIS checks. [Native DuckDB](tests/WINDOWS-ACCEPTANCE.md#native-duckdb-comparison) confirmed both allocation calls work on Windows. | [WineHQ #61161](tests/WINDOWS-ACCEPTANCE.md#winehq-bug-61161) covers allocation. [Recheck stock Wine](tests/wine-ard/README.md#recheck-stock-wine) after an update. For Windows release, use another manager build or a driver that first shows 4 and 4. |
| Alpha.6, issue reports | [Short templates and optional local ZIP](../docs/TROUBLESHOOTING.md#prepare-an-issue-attachment). [Archive checks](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha6-issue-attachments) on Debian and Wine. [Native Windows x64](tests/WINDOWS-ACCEPTANCE.md#alpha6-native-issue-attachments) passed 7/7. | Elevation was recorded. [WineHQ #61162](tests/DIAGNOSTIC-ACCEPTANCE.md#winehq-bug-61162) covers primary key lookup. Repeat all [four cases](tests/DIAGNOSTIC-ACCEPTANCE.md#wine-primary-key-lookup) after a Wine update. |
| Alpha.7, catalog compatibility | [Repeatable metadata checks](tests/README.md#windows-catalog-comparison) on temporary data. [Wine results](tests/DIAGNOSTIC-ACCEPTANCE.md#alpha7-windows-catalog-matrix) cover six functions in [#61162](https://bugs.winehq.org/show_bug.cgi?id=61162#c1). | [Native Windows x64](tests/WINDOWS-ACCEPTANCE.md#alpha7-native-catalog-matrix) passed 384/384 lookups and 7/7 probe checks. Only the elevated x64 client ran on Alpha.3. Retest both ANSI routes after Wine updates. |
| Alpha.8, metadata policy | [Metadata options](../docs/SETTINGS.md#metadata), [connection preview and network preset](../docs/WINDOWS-GUI.md#connection-string) on shared driver sources. | [Windows upgrade and metadata](tests/WINDOWS-ACCEPTANCE.md#alpha8-upgrade-and-metadata) passed 3/3 x64 routes and all 38 runtime stages. [Repeat the checks](tests/README.md#metadata-options). See the Alpha.9 Linux SMB measurements below. |
| Alpha.9, metadata measurements | [Repeatable local and SMB comparison](tests/README.md#metadata-cache-on-linux-and-smb) using the unchanged Alpha.8 driver. | [Debian SMB results](tests/ODBC-ACCEPTANCE.md#alpha9-local-and-smb-metadata) matched the local reference. Keep Off as the default. Windows clients and concurrent writers need separate evidence. |
| Alpha.10, installed Windows clients | [Native Windows results](tests/WINDOWS-ACCEPTANCE.md#alpha10-installed-windows-clients) on the unchanged Alpha.8 package. | Each client passed 384/384 catalog calls, 7/7 probes and 3/3 metadata routes. Both clients retained ReadOnly after the preset change. The known ANSI deviations matched case by case. |
| Alpha.11, release preparation | [Signed inputs and real installer rehearsal](tests/WINDOWS-ACCEPTANCE.md#alpha11-release-rehearsal) with 18 assets and two package pairs. The [layout test](tests/test_release_assets.py) exercises the 0.13.0 baseline. | Four exact marker reads in Wine. [CAD launches](tests/WINDOWS-TRANSITIONS.md#live-cad-checks) tested in simulation and [on the draft](tests/WINDOWS-ACCEPTANCE.md#live-cad-on-the-0130-draft). |

The [earlier interrupted removal](tests/WINDOWS-ACCEPTANCE.md#alpha2-upgrade-preflight)
left a DSN list mismatch with no confirmed cause. Keep it separate from
the successful uninterrupted cycle. [Excel x64 on Alpha.8](tests/WINDOWS-ACCEPTANCE.md#desktop-excel-shutdown-on-alpha8)
imported 201/201 rows. Shutdown timed out with both a blank workbook
and QueryTables. Keep [client investigations](#compatibility-investigations)
separate from the verified import.
Recheck Wine and native ARM64 when the relevant hosts are available. Keep the
[RC matrix](#platform-and-release-decisions) separate from these checks.

### RC1 GitHub test

[Run 52924078068, attempt 1](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52924078068)
built `0.13.0-rc.1.test.52924078068.1` from
[`24c592e`](https://github.com/Igorbunow/sqliteodbc-cis/commit/24c592e85eacd74fe4b8dcf9957577b7439742fc)
on 31 December 2026. The [test procedure](../docs/BUILDING.md#check-a-full-test-run)
verified all 18 files, including the two manifests, against the
[GitHub attestation](https://github.com/Igorbunow/sqliteodbc-cis/attestations/89286703),
workflow, branch, source and attempt. Offline verification with the saved
bundle and trusted roots also passed. All nine Actions archive hashes
matched. The regular setup matched its copy inside the Windows ZIP.
The four experimental files matched their individual build jobs.

| Test file | SHA-256 |
| --- | --- |
| Actions wrapper | `a16f6cbb4ed9e6c524bcfc712acf429c257c988e3d80ba7f4270cbaf1b8de7c4` |
| SHA256SUMS | `1d3dc4fa369abea329ef72aac7d49593e7bd22a87c45a32dbb1a971cd15d2580` |
| Windows setup | `0c49e9e5271c077328c44440761f2558707ce32983c7b9f55efb05b336ad4d12` |
| Windows ZIP | `8f62dcc1c4a12686ff4766df4987c044cd77469bde5d48e7edf8d9cb59d8e203` |
| XP setup | `331fa8d30e94cbbd5593333a3f56404e4b7b977b564cf90dbc9110389fd5b643` |
| XP ZIP | `28d7d01a4e9c74e7e10e838be67ef969b2ec10481d6d135d8d9210427fca0e98` |
| 98/2000 ZIP | `f6bb0ae37ffaad56da32dbb5b968a3b1a86c3b977c04bbcb267b1cef97136b83` |
| Universal 2 ZIP | `a4783027120dffc30f979311de9a1a165986f73211b371fb53535dfc540cff0f` |

- All ten Linux packages matched their architecture jobs after the expected
  build-mode and manifest update. The routine workflow ran strict regression
  and pyodbc on glibc amd64 and i386. The separate [full local run](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-rc1-qualification)
  covered 150 strict programs and deployment with rollback on all ten targets.
- [Windows x86 and x64](tests/WINDOWS-ACCEPTANCE.md#rc1-github-binaries-on-windows)
  passed 14/14 portable checks. Wine covered XP installation and removal,
  both 98/2000 profiles and the combined x86/x64 setup. Native legacy
  Windows and ARM64 remain open.
- The [Intel job](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52924078068/job/163851645747)
  ran the exact Universal 2 ZIP on macOS 15.8.3 in six seconds. The DSN,
  commit, rollback, BIGINT, UTF-8 and UTF-16 checks passed. Both slices
  target macOS 14.0 and export 86 driver functions. Native Apple Silicon
  and execution on macOS 14 remain open.

### Verified 0.13.0 draft

[Run 52927499249, attempt 1](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52927499249)
built the signed tag `v0.13.0` at
[`0338583`](https://github.com/Igorbunow/sqliteodbc-cis/commit/0338583e70b9f5810d27777117de33b1c3e383ef).
All nine transport digests and the [provenance of all 18 files](https://github.com/Igorbunow/sqliteodbc-cis/attestations/89294049)
matched the workflow and source. The two manifests cover the ten Linux
archives, regular Windows installer and ZIP and four experimental files.
The installer matched its copy in the ZIP.

| Target | Evidence on the accepted files | Limits |
| --- | --- | --- |
| Linux | All ten glibc and musl packages passed startup. amd64, i386 and arm64 ran strict regression and pyodbc. armhf and riscv64 ran ODBC BIGINT and CLI checks. | The [full ten-target deployment and rollback](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-rc1-qualification) used RC1. |
| Windows | The regular installer and 15 payloads passed project test signature and RFC 3161 checks. [Native x86 and x64](tests/WINDOWS-ACCEPTANCE.md#windows-0130-draft-acceptance) passed on Windows x64. | The signing certificate is a test certificate. Native ARM64, Windows 7 and a 32-bit OS remain open. |
| Experimental Windows | XP ZIP and setup, plus the 98/2000 ZIP, passed archive checks and Wine trials. | Native guest testing remains open. |
| Experimental macOS | The [Intel job](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52928844565/job/163866443389) ran the same Universal 2 ZIP on macOS 15.8.3 in five seconds. Both slices target 14.0 and export 86 driver functions. | Native Apple Silicon and macOS 14 remain open. |

After native acceptance, the [verification procedure](../docs/BUILDING.md#preview-publication)
downloaded draft `505081395` again. The tag, source, release ID, asset
IDs, names and hashes matched the saved receipt byte for byte.
Receipt SHA-256 is `644f03572cd2f338dc913625ea522b3e869fa4037809d5ea4d574d96321c2dbc`.

### Public verification of 0.13.0

[Release 0.13.0](../CHANGELOG.md#0130)
went public at 09:47:57 UTC on 31 December 2026. The original release ID
`505081395` and all 18 asset IDs matched the [accepted draft](#verified-0130-draft).
The public API and the Latest redirect both selected the stable release.
Master advanced to [`48db6f6`](https://github.com/Igorbunow/sqliteodbc-cis/commit/48db6f6ffefa9f8394b4efce41f3cc60ff735fe1)
with the acceptance record. Only six Markdown files changed after the
signed source tag at `0338583`. The release used the accepted binaries.

| Check | Result |
| --- | --- |
| Anonymous downloads | 18/18 HTTP 200, 86,081,569 bytes. Every name, size and SHA-256 matched GitHub metadata and the accepted files. |
| SHA256SUMS | All 17 entries passed strict verification, including build-info.txt. The separate receipt covered all 18 files including SHA256SUMS itself. |
| Package inspection | All archive manifests, build identity and both copies of the regular Windows installer matched. |
| GitHub source downloads | The additional ZIP and tar.gz each matched 739 Git entries, including executable bits, the symbolic link and the line endings specified for Windows examples. |

SHA-256 of the published SHA256SUMS file was
`88b9e24c807601852f7288d45909989ceee0e6b4c6207a50b7da6991e911e43d`.
Use the [download verification guide](../docs/BUILDING.md#verify-a-release-download)
for other releases. Recheck Latest only when verifying the current release.

### Release sequence for 0.13.0

1. **RC1, full test build completed.** The [GitHub test](#rc1-github-test)
   passed all 18 artifact checks and the [native portable checks](tests/WINDOWS-ACCEPTANCE.md#rc1-github-binaries-on-windows).
   Retain the installers and the [previous release receipt](tests/WINDOWS-TRANSITIONS.md#signed-release-inputs).
2. **Pre-draft review completed.** The local and GitHub RC1 runs
   cover the [release matrix](tests/README.md#test-selection) together.
   The [x86 reference correction](tests/WINDOWS-ACCEPTANCE.md#windows-0130-rc1-local-qualification)
   changed a test input. Driver, SQLite and installer sources match
   the qualified RC1. The known Wine failures, untested native targets
   and Excel shutdown issue remain documented. A change to candidate
   code requires a new candidate and full qualification.
3. **Stable draft verified.** The [accepted files](#verified-0130-draft)
   passed the [release checks](#release-checks). Keep the accepted
   download and receipt together. The acceptance record follows the
   signed tag as a documentation-only change.
4. **Released.** The signed tag stayed fixed through integration and
   [public verification](#public-verification-of-0130).

**Lowest priority, future opportunity only.** Record the actual Windows
access level and run the same client checks in either session. An elevated
session is valid for release testing. Check non-elevated access when a
suitable session is already available. Do not change UAC, account policies
or other software to create one. No release decision depends on this.

### Start with the reader

The [example catalog](../examples/README.md) extends the first connection
to client languages, CAD, office software and offline measurements.
[Debian and Wine checks](tests/README.md#example-catalog) distinguish
tested paths from native Windows, macOS and vendor-tool verification still
needed. Keep the Wine Go adapter failure separate from a driver connection.

From the project home, a new user should be able to [build a CAD catalog](../docs/CAD.md)
without templates, find a [setting](../docs/SETTINGS.md) by task or tab and
verify the result. Execute the published SQL, compare the settings matrix
with the driver and record the [actual Windows dialogs](../docs/WINDOWS-GUI.md) with synthetic data.
The small tables passed the [ODBC check](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha1-driver-identity).
[Native screenshots and saved files](tests/WINDOWS-ACCEPTANCE.md#manual-cad-examples-on-alpha1)
confirm both clients read the sample rows after reopening their documents.
The [full Capture run](tests/WINDOWS-ACCEPTANCE.md#full-capture-configuration)
preserved both model identifiers with TMPPRTS present and read-only access.
The [Russian walkthrough](../docs/capture/ru-RU.md) verifies nine
Cyrillic source names in the wizard and saved DBC, plus a Contains
search and two property tooltips on CP1251. Record each additional
locale's column names independently of existing value tests.

### Core work in order

1. **Reproduce the baseline before changing the driver.** Reuse the version
   checks in [the ODBC 3.8 probe](tests/test_odbc38_compat.py). Run the
   same fixture directly through the driver and through the manager.
   Record the client and driver architecture, manager version where available,
   driver name, `SQL_DRIVER_VER`, `SQL_DBMS_VER` and `sqlite_version()`.
   Run x86 and x64 clients on Windows and compare system and bundled
   unixODBC in separate Linux processes. Demonstrate why the compatibility
   value `0.99991` alone cannot distinguish two packages. Keep a regression
   case for loading a different build than the one requested.

2. **Identify the build from a live ODBC connection.** The first alpha
   provides [two read-only SQL functions](ODBC_API.md#identify-a-loaded-driver)
   for direct queries. They return the package version and source commit.
   `SQL_DRIVER_VER` reports the numeric package version by default.
   `LegacyDriverVer=1` restores the earlier value. Preserve the ABI,
   schema and comparison rules.
   Distinguish missing build metadata from an older driver without these
   functions. Verify the answers against `build-info.txt` on packaged
   builds, including read-only connections, A/W and both StepAPI modes.
   Confirm that a stored view cannot invoke the functions. Use package
   hashes and attestations for provenance. The [native Windows comparison](tests/WINDOWS-ACCEPTANCE.md#native-upgrade-and-version-queries)
   passed on x86 and x64. The [Wine 10 timeouts](tests/WINDOWS-ACCEPTANCE.md#wine-10-on-debian)
   did not recur on [WineHQ 11.0 or 12.0-rc3](tests/WINDOWS-ACCEPTANCE.md#winehq-on-debian).

3. **Make diagnosis reproducible outside the test lab.** Add a small
   example to [Troubleshooting](../docs/TROUBLESHOOTING.md) and a reusable
   probe based on the existing inventory and client tests. Run the basic
   report on an in-memory database without a registered DSN. Keep it
   usable without administrator privileges. The [non-elevated comparison](#release-sequence-for-0130)
   can wait until an appropriate session is available.
   The [standalone probe](../docs/TROUBLESHOOTING.md#check-a-connection-without-a-dsn)
   implements these checks. Retain the following acceptance criteria.
   Allow only architecture, version, capability and SQLSTATE fields.
   Exclude paths, DSN names, SQL, user data, credentials and raw errors.
   Test redaction on failures too. Offer a separate self-test on a new
   temporary database. Check catalog metadata, multilingual text and the
   exact integer `9007199254740993`. Verify committed and rolled-back
   values with a separate SQLite reader and clean up after failure.
   A probe describes its own process. Use the SQL query inside another
   application to identify that application's connection.

4. **Verify a Windows upgrade and rollback.** The
   [package pair procedure](tests/WINDOWS-TRANSITIONS.md) derives inputs
   from two trial installations. A separate digest pins both installers,
   installed DLLs, uninstallers, selected components, scripts and fixtures.
   Reject missing recovery inputs, wrong architectures and changed files
   before removal. Keep both access levels in offline replay. On Windows,
   require one uninterrupted cycle with unchanged DSN settings, database
   hash and exact marker value, followed by DSN cleanup and regression
   tests. Preserve earlier logs. An interrupted run or a setup retry
   cannot establish continuity.

### Alpha.2 Windows SQLite shell

The [Windows build series](../docs/BUILDING.md#windows-cli-patch-series)
and prompt checks implement the following requirements. The [native keyboard runs](tests/WINDOWS-ACCEPTANCE.md#windows-0130-alpha21-combined-package)
confirmed single prompts and correct command output on x86 and x64.
Keep console rendering separate from redirected output in future runs.

Keep the upstream SQLite archives and checked-in amalgamations pristine.
Ship local changes as ordered patches under
`cis-fork/packaging/patches/sqlite/<source-version>/`. Record target profiles,
the verified input hashes, patch order, reason and upstream status.
Select the series by the **SQLite source version**, independently of the
driver version. Apply it only to a fresh build copy after source verification.
Record the applied patch identifiers and hashes in build evidence.
Fail a required patch on an unknown or mismatched input, a rejected hunk
or a second application. A profile explicitly requiring no patches should
build unchanged. Test rebasing or dropping each patch on a SQLite update.
Do not duplicate or edit vendored source trees.

For the Windows CLI, enable processed output and VT independently of the
MinGW entry point, honor `NO_COLOR` and explicit prompt settings, and fall
back to plain prompts on unsupported or redirected output. Restore changed
flags on exit. Preserve result escaping, batch output, ODBC behavior and
legacy profiles. Verify [the original failure](tests/WINDOWS-ACCEPTANCE.md#sqlite-shell-color-investigation)
and update the [prompt checks](tests/README.md#sqlite-shell-prompts)
for VT off/on, rejected mode changes, redirection, errors and cleanup.
Run x86 and x64 native checks, inspect ARM64 and exercise each older
shell profile separately. Keep the diagnostic probe in step 3 in scope.

### Compatibility investigations

Carry these questions into 0.14.0 when the relevant client is available.
Keep separate results for the driver, the manager and the application.
A reproducible driver regression takes priority over new features.

| Priority | Question | Evidence needed |
| --- | --- | --- |
| High | Can a Windows client safely release a [shared ARD](COMPATIBILITY.md#windows-shared-ard-lifetime)? | Keep explicit detachment as the documented workaround. In an isolated process compare direct calls with an updated manager or an independent driver. Require both original array sizes, statement reuse and cleanup before closing the issue. |
| High | Do the [Windows ARM64 catalog errors](tests/WINDOWS-ACCEPTANCE.md#combined-windows-rc3) occur on native Windows? | Compare `SQLTables` and `SQLColumns` through direct and manager A/W calls in both StepAPI modes. Record native and Wine results separately. |
| Medium | Why did [Excel automation](tests/WINDOWS-ACCEPTANCE.md#desktop-excel-import-on-alpha6) time out after successful imports? | The [blank control and QueryTables](tests/WINDOWS-ACCEPTANCE.md#desktop-excel-shutdown-on-alpha8) both timed out. Compare a PowerShell-only control and an independent COM client. Keep measuring both process exits and never terminate an existing user session. |
| Medium | Which [Windows UI](README.md#windows-interface-language) and [Capture](tests/CAPTURE-TESTS.md) gaps remain? | Test fallback on an unsupported display language, additional DPI settings and the DSN and DBC interfaces with fluent reviewers. For CP936 keep placement by P followed by linking. Retest Z with a new Capture build or a controlled configuration change. |

### Platform and release decisions

- Intel ran the [exact 0.13.0 ZIP](#verified-0130-draft). Prioritize
  Apple Silicon and macOS 14 with the same archive, followed by Windows
  ARM64 and native ARMv7 and RISC-V Linux.
  Collect results on Windows 7, a 32-bit Windows OS and isolated XP,
  98/98 SE and 2000 guests when available. Record architecture, ABI,
  manager, read/write behavior, rollback, upgrade and removal. Keep
  [experimental packages](../docs/PLATFORMS.md#try-an-experimental-package)
  labeled as such pending native results. Unavailable hosts stay listed
  as untested and do not hold up unrelated targets.
- Track the [unixODBC proposals](https://github.com/lurcher/unixODBC/pulls?q=is%3Apr+author%3AIgorbunow).
  Compare accepted fixes against the private manager's encoding, pooling,
  dialog and file DSN tests before removing a patch. Preserve the system
  manager. Upstream review is independent of the release schedule.
- At RC, run the [release checks](#release-checks) on the agreed package set.
  Repeat Linux regressions on glibc and musl, private deployment and
  rollback, and the documented emulated and static checks. Compare Windows
  ANSI diagnostic exceptions by case with the [baseline](tests/WINDOWS-ACCEPTANCE.md#native-windows-results-for-the-draft).
  Exercise the [view-only Altium workflow](tests/README.md#altium-dblib-viewing)
  on the changed DLL. Verify writes separately via ODBC and MSDASQL.
  Block release on unexplained regressions, data loss or failed recovery.
  After a code change to the RC, build a fresh candidate and repeat the
  agreed test matrix across all targets. Record any unavailable native runs.
- The [manual public comparison](#public-verification-of-0130) passed.
  Its automation is proposed for [Alpha.6](#alpha6-public-release-verification).

Defer [additional ports, persistent collations and new parameter binding
interfaces](#candidates-for-later-work) until their prerequisites are met.

## Stable 0.12.0 handoff

| Area | Evidence | Remaining boundary |
| --- | --- | --- |
| Linux | [Draft checks](#verified-draft) and [RC3 deployment](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc3-full-regression) | The draft workflow used QEMU for armhf and riscv64 and a native runner for arm64. |
| Windows | [Native upgrade from RC3](tests/WINDOWS-ACCEPTANCE.md#native-windows-results-for-the-draft) | Native ARM64, Windows 7 and native 32-bit OS qualification remain open. |
| Experimental 98 and 2000 | [One x86 ZIP, two profiles](tests/WINDOWS-ACCEPTANCE.md#experimental-windows-98-and-2000-on-rc3) | Native guest testing, MDAC and actual clients remain open. |
| Experimental XP | [Independent ZIP and setup](tests/WINDOWS-ACCEPTANCE.md#experimental-xp-on-rc3) | Native x86 SP3 and x64 SP2 remain open. The installer is unsigned. |
| Experimental macOS | [Universal 2 checks](tests/README.md#macos-universal-2) | Both slices have static checks. The [RC3 test ZIP](#rc3-full-github-test) passed on Intel. iODBC, Rosetta and notarization remain outside this trial. |
| International applications | [Live CAD results](tests/WINDOWS-ACCEPTANCE.md#capture-cis-and-altium-results-for-the-draft), [development checks](unicode/INTERNATIONAL.md#0120-development-checks) and [Capture matrix](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) | CP936 direct placement and individual font dependencies remain unresolved. |
| Localization | [Language selection](README.md#windows-interface-language) | Review translations with fluent users and check additional DPI settings. |

### Verified draft

The [release workflow](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52633550859)
built the 18 assets from signed tag `v0.12.0` at
`a27aafd5543b5695db7fc4ac17b9e5f8d1552469`. After Windows acceptance,
`publ.sh --release --verify` downloaded the same files, verified their
attestations and matched the original receipt. The SHA-256 of the
outer `SHA256SUMS` is
`05fa6e6483a3ae7167b51690fb4cb5e368147838c0f4e495fedea0705c67edac`.
On 2026-12-30 UTC the [reviewed draft](../docs/BUILDING.md#preview-publication)
was published as stable Latest. All 18 public downloads matched the
accepted asset IDs and SHA-256 hashes. The later changes on `master`
through `0553ba3` cover test scripts and documentation only.

- The [Windows upgrade and CAD results](tests/WINDOWS-ACCEPTANCE.md#windows-0120-draft-acceptance)
  cover both installed clients, Capture switching, search and exact
  BIGINT derivation, and Altium viewing. The Altium edit diagnostic
  stopped before reopening. Automated provider checks covered external
  commit and rollback.
- GitHub ran the strict Linux regression and pyodbc checks for amd64,
  arm64 and i386 on both glibc and musl. For the experimental armhf
  and riscv64 pairs it checked ODBC BIGINT and CLI readback under QEMU.
- On amd64 the downloaded glibc and musl packages also passed
  [private deployment](tests/test_linux_deployment.py) with
  `--manager bundled` and the local RC3 build from `6b6b925` as
  `--previous`. Both runs covered clean installation, failed update,
  upgrade, rollback, refusal checks, removal and reinstallation.
- The experimental Mac, XP and 98/2000 files matched the separate
  workflow outputs. Static checks passed. The native Intel result below
  applies to the RC3 test ZIP. Native testing of the tagged Mac ZIP
  and legacy Windows packages remains open.

### Candidate history

RC1 covered international data paths on Linux and Windows with the documented exceptions.
RC3 includes a new combined installer and separate legacy experiments.
The package set includes the [experimental packages](../docs/PLATFORMS.md#try-an-experimental-package)
for macOS, XP and 98/2000. Each also has a standalone trial workflow.
Keep all artifact hashes and results tied to the actual source revision.

### Evidence reviewed

| Check | Result and scope |
| --- | --- |
| Windows RC3 | [Native upgrade from RC2](tests/WINDOWS-ACCEPTANCE.md#native-windows-rc3-results) passed on x64 with both installed clients, all 38 x64 stages, international and UI checks. [ARM64 ANSI manager errors](tests/WINDOWS-ACCEPTANCE.md#combined-windows-rc3) reproduced in the simulator. |
| Windows 98 and 2000 | [Local and Actions ZIPs](tests/WINDOWS-ACCEPTANCE.md#experimental-windows-98-and-2000-on-rc3), Wine registration, connections, rollback, removal and 2000 utilities. |
| Linux RC3 | [15 strict suites per target](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc3-full-regression), RC2 upgrade and rollback, converter and concurrent writer checks. |
| macOS RC3 local | Universal 2 ZIP from `6b6b925`, SHA-256 `7c805205f68ecfb63479d46e15ef4d14336fd555a31a1f99aaf765c73ff87993`. Minimum 14.0, linkage and 86 exports checked per slice. Native results below apply only to the Actions ZIP. |
| Windows RC2 | [Source and receipts](tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc2-acceptance). [Installed x86 and x64](tests/WINDOWS-ACCEPTANCE.md#native-windows-rc2-results) and all 38 x64 stages passed. The ARM64 Wine ANSI catalog issue reproduces on RC1 and RC2. Live CAD remains open. |
| macOS RC2 | Debian produced a Universal 2 ZIP with SHA-256 `63845093ad03798e5a7d8f725c1a50c79a5d417582b35610f61e138473b95172` from `6021f01`. Both CPUs passed checks for minimum 14.0, linkage and 86 ODBC exports. No native RC2 run. |
| RC1 identity | Rechecked all ten Linux manifests and the combined Windows manifest from `4aa5957`. The setup and x86/x64 driver hashes match the [Windows record](tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance). |
| Linux RC2 | [15 strict suites per target](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc2-full-regression), RC1 upgrade and rollback, converter and concurrent writer tests on all ten targets. |
| Linux RC1 | [15 of 15 suites on each target](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression), deployment and concurrent SAVEFILE tests on glibc and musl. The amd64 package passed the express relocation check again. All ten retained CLIs passed a fresh BIGINT, NFKC and integrity check. |
| Windows RC1 | [38 x64 stages](tests/WINDOWS-ACCEPTANCE.md#native-windows-rc1-results), installed x86/x64 checks and 120 CHAR cases over 15 code pages. The ANSI diagnostic exceptions are recorded. The real upgrade preserved the temporary DSN. The rollback round trip was tested under Wine. |
| Live applications | [14 Capture profiles](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) across development builds. RC1 covered the eight Korean searches, selected Japanese searches and the tooltip rollback. Some earlier Z/P results remain open. For CP936 use P and link an existing symbol. |
| After RC1 | At `dffa6c8` the driver preprocessor output matched RC1 with the Linux amd64 and Windows x86/x64 configurations checked. The local bundled Windows x64 build passed without warnings. Its driver and shell code sections matched RC1 and the packaged manuals matched the build. This does not qualify a newly signed DLL. |

The [standalone Mac trial](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52598822405)
at `be58906` produced a byte-identical Universal 2 ZIP on local Debian
and GitHub Debian. Its SHA-256 was
`bc44d2d1c6390ae893498d4f42d91673a3177de8052c0ffdbc795d3711735ab8`.
Both CLI and driver slices specify minimum 14.0. Each driver exposes
86 ODBC functions. [Native Intel execution](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52598822405/job/162759907761)
passed for that digest on macOS 15.8.3 with unixODBC 2.3.14 in six
seconds. Apple Silicon execution and macOS 14 itself remain unverified.
The offline 15-file packaging test retained this ZIP byte for byte with
synthetic Windows and Linux inputs.

### RC3 full GitHub test

[Run 52630038746](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52630038746)
built `0.12.0-rc.3.test.52630038746.1` from
[`9a35885`](https://github.com/Igorbunow/sqliteodbc-cis/commit/9a3588597f8922ab8aca804edbafda45b24b6434)
with bundled SQLite. The [full test procedure](../docs/BUILDING.md#check-a-full-test-run)
verified all 18 assets against the same GitHub attestation, source branch,
commit, workflow and attempt. The download matched the Actions wrapper
digest. All archive manifests passed. This unsigned Windows test run
created no tag, draft or release.

| Test file | SHA-256 |
| --- | --- |
| Actions wrapper | `64f6b3cff46e5bb320a693f406171b7d22d0eca71f8f85946a5520954036f936` |
| SHA256SUMS | `43ed74ac1c5ec7a63c6ba6710b66856ccd6db7d874c67d3371b9752c059f40e7` |
| Combined setup | `0212a908be887a30238b798b34a5778124193ed7b4f9415e49ca239953c411c7` |
| XP setup | `015536afeb83f234e855a7eedcbce8c14419e5523a3285919465aa19ed96935b` |
| XP ZIP | `b5a84f88888199c1ded4740239acf3ba3c8cec642e0b2c19633bc52d9aaf1619` |
| 98/2000 ZIP | `35e7993439ac0361fd183eca95d6dc75fdbf2ec007281ba4ec1b7eb6b114d251` |
| Universal 2 ZIP | `5dced764833b127e791d80ca6f8511c81173f1376087ce28aafde8888366be8e` |

All four experimental files matched the separate job outputs byte for
byte. The [Intel job](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52630038746/job/162866882095)
ran this exact ZIP on macOS 15.8.3 with unixODBC 2.3.14 in five seconds.
It passed DSN, transaction, BIGINT, UTF-8 and UTF-16 checks. Both CPU
slices passed static checks on Debian for 14.0, dependencies and 86
driver exports. Native macOS 14 and Apple Silicon remain open.

GitHub ran the routine Linux profile with strict regression on glibc
amd64 and i386. All ten downloaded packages also passed the relocated
package test with the bundled manager on Debian or in isolated Alpine
userspaces, using QEMU for ARM and RISC-V. All ten final archives matched
the respective job payloads except for the change from local to test
mode and the corresponding manifest update.

The Windows checks inspected the combined installer, all 15 programs
and six shared documents. The XP installer payload matched its portable
files. In disposable Wine prefixes the XP tests passed with x86 and x64
clients, including installation, locked-file handling and removal. The 98 and 2000 tests
passed registration, ODBC A/W connections, transactions and removal.
The 2000 profile also passed WAL, CLI, BIGINT, DBC and snapshot checks.
The regular setup passed the x86-only installation and removal test.
Both client architectures shared snapshots and rolled back a publication
in the combined Wine installation. Changes to selected components, both
removal orders and architecture refusals passed. Removal with a locked
DLL restored the installation. Removal after closing the file left the
product directory absent. Native Windows acceptance above used a separate
local build.

### Before publishing

This checklist records the scope used for 0.12.0. Use the
[release checks](#release-checks) for the next candidate.

1. Review the candidate and finalize the stable version and notes.
   Preview the [branch and expected asset set](../docs/BUILDING.md#github-actions-builds).
   The stable package set consists of the Windows installer and ZIP,
   ten Linux archives, experimental Mac ZIP, experimental XP installer
   and ZIP, experimental 98/2000 ZIP, build record and checksum manifest.
   All 18 assets require provenance checks.
2. Repeat the complete packaging test on the stable source. For the
   actual draft inspect archive contents, source identities, signing
   status and timestamp. Match the Mac ZIP digest to the Linux
   build and check the status of any independent native test.
   Keep the experimental label and the Homebrew and signing requirements.
3. Pin the draft Windows installer, x86 and x64 DLLs and the test kit to the new
   receipts. Each RC transition mode identifies only its recorded pair
   of installers. Verify upgrade, recovery, installed clients, snapshots,
   localization and DSN preservation on the candidate. Recheck Linux
   binaries, private deployment, regression and rollback for changed inputs.
4. Verify the [live CAD paths](#release-checks) on the draft DLL. Record
   pass, failure or an explicit coverage limit for each. Compare the
   baseline diagnostic exceptions and review any change. Do not infer
   writable DbLib support from browsing or direct placement from linking.
5. Recheck the same draft and hashes after acceptance. Publication stays
   separate from building, tagging and testing.

Keep the [Windows shared descriptor workaround](COMPATIBILITY.md#windows-shared-ard-lifetime)
visible. Detach each statement before freeing a shared ARD. Native Windows
on Arm, native ARMv7 and RISC-V Linux qualification, additional Windows DPI
settings and review by fluent speakers remain follow-up work.

## Candidates for later work

- Consider additional platforms only with a reproducible build and a
  target test environment. Four-byte SQLWCHAR and legacy Windows
  require separate qualification.
- Review persistent locale-sensitive ordering separately from runtime
  ICU sort keys. Define versioning, migration and interoperability first.
- Revisit named parameters, CARRAY and optional ODBC interfaces when a
  client requires them and ownership and lifetime rules are clear. Keep
  positional parameter support. See the [API audit](AUDIT-0.3.0.md#optional-interfaces-and-exclusions).

These are possible directions without a committed delivery date.

## Release checks

1. Freeze the agreed scope. Record the exact commit, bundled source,
   build version and package digests. Run focused regressions first,
   then the [combined Windows suite](tests/README.md#test-selection)
   on one candidate. Verify upgrade, DSN preservation, cleanup, recovery,
   independent file contents and rollback. Keep failures and exceptions visible.
2. Reuse valid results for unchanged bytes. For a changed release DLL,
   verify Capture CIS switching, derivation, BIGINT and Unicode search
   and Altium DbLib browsing on the actual draft. Check external writes
   and rollback separately. Limit claims to the tested workflows.
3. Update compatibility notes and test records. Review remaining risks
   before an RC or release decision. Branch integration, release builds,
   tags and publication remain separate decisions. Publish only the
   verified draft assets without rebuilding.
