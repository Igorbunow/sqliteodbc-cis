# Linux packages and ODBC diagnostic evidence

[Current test procedure](README.md#test-selection) · [Alpha.3 writes](#alpha3-numeric-writes) · [Alpha.2 capabilities](#alpha2-odbc-capabilities) · [Alpha.1 identifiers](#linux-0140-alpha1-identifiers) · [Linux startup](#linux-0130-alpha21-package-startup) · [Linux full matrix](#linux-0130-rc1-qualification) ·
[Bundled manager](#0120-bundled-unixodbc-cis4) · [Windows boundaries](#windows-manager-diagnostic-boundaries-on-030)

**Recorded runs.** The commands and hashes below identify their original
inputs. Use the [build guide](../../docs/BUILDING.md) for a new run.

## Alpha.3 numeric writes

**31 December 2026.** The [numeric test](README.md#numeric-writes) used
the [Alpha.1 binaries](#linux-0140-alpha1-identifiers) without reinstalling
or changing the driver. On Debian 13 amd64 and Wine 11.0 x64 the storage
checks passed on direct W, manager W and manager ANSI with StepAPI off
and on. Each combination rejected six grouped inputs with 22018,
rolled back seven times and committed one corrected pair. All 26
independent attempts and the short-buffer and fractional reads passed.

| Binding or operation | Observation on these builds |
| --- | --- |
| Empty CHAR or WCHAR to BIGINT | 22018. A NULL indicator stored SQL NULL. |
| Text outside the target integer range or `12.75` to BIGINT | 22001. No row persisted. |
| Out-of-range numeric binding | 22003. No row persisted. |
| DOUBLE `-3.75` to BIGINT | Stored integer `-3`. Text `12.00` stored integer `12`. |
| `DECIMAL(9,2)` containing `-123.25` | SQLite real, declared scale 2, integer read `-123` with 01S07. |
| Short CHAR and WCHAR reads | 01004, correct byte counts and complete continuation. |

**Diagnostic positions.** Each mode produced 15 rejected inputs, all
with native error -1. The test requests SQL_DIAG_ROW_NUMBER (SQLLEN) and
SQL_DIAG_COLUMN_NUMBER (SQLINTEGER) with BufferLength zero and the actual
width. Both have complete storage and guards. For integer fields
[SQLGetDiagField](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function)
ignores BufferLength. The paired W read checks the same statement.

| Manager | ANSI with zero | ANSI with actual width | Overall |
| --- | --- | --- | --- |
| Debian unixODBC 2.3.12 | Correct | Two bytes only | FAIL, 60 mismatches |
| Private cis6 | Correct | Two bytes only | FAIL, 60 mismatches |
| Private cis7 | Correct | Correct | PASS |
| [Windows 22622 x64](WINDOWS-ACCEPTANCE.md#native-alpha3-numeric-writes) | Correct | Correct | PASS |
| Wine 11.0 | Unchanged buffer | Two bytes only | FAIL, 120 mismatches |

All W reads returned row 1 and parameter 8 for grouped input or 1 for
the other failures. An ANSI result of `08 00 A5 A5` instead of
`08 00 00 00` for parameter 8 shows why a zero-initialized buffer hides
the problem. An earlier Wine run stopped at the unimplemented explicit
`SQLExecDirectA` entry point. The matrix uses `SQLExecDirect` for ANSI
on every platform.

**Separate Wine control.** Fresh win64 prefixes on Debian 13 with
unmodified WineHQ 11.0 and 12.0-rc3 reproduced the short write with
the public 0.13.0 x64 DLL (`60bf537c6f74`). A single `SELECT ?` with
invalid text bound as BIGINT sufficed. After 22018, the unsuffixed
`SQLGetDiagField` reported success but changed only two bytes of each
prefilled row and column buffer when passed the actual width. Including
the parameter-eight case, each version failed four of four ANSI reads
and passed all twelve W controls. The native control above uses a
different driver revision. This is distinct from the NULL catalog
argument issue in [WineHQ #61162](#winehq-bug-61162).

**Private manager correction.** With test revision `bf21a6b`, only the
Debian amd64 manager changed between the cis6 failure and cis7 pass.
The [integer field patch](../tools/unixodbc/README.md#integer-diagnostic-fields)
also fixed SQL_DIAG_NATIVE on the control driver. All six combinations
passed in both the packaging and standalone private manager builds.
The latter comparison reproduced the unmodified manager's message
failure and passed all 54 integer controls on the patched manager.

A disposable integration fixture used unchanged Alpha.1 binaries with
the new manager, source archive and deployment helper. The full
relocated amd64 regression passed, including 126 diagnostic cases with
zero exceptions, pyodbc, pooling and file DSNs. Private install, upgrade
and rollback passed. The strict identifier controls passed 48 direct W,
48 manager W and 30 ANSI cases. Both Alpha.2 capability reports were
byte-identical to cis6. This was a local integration check. A clean
release build and the other Linux targets still require qualification.

## Alpha.2 ODBC capabilities

**31 December 2026.** The [new probe](../../docs/TROUBLESHOOTING.md#compare-the-manager-and-driver)
used the unchanged [Alpha.1 binaries](#linux-0140-alpha1-identifiers)
from `c2f6e4f1176a0a36295441d3d9e7485bc77392ec`. StepAPI off and on gave
the same observations on Debian 13 amd64 with pyodbc 5.5.0. These are
separate memory connections. All routes reported unknown table, column
and identifier bounds and verified their revision.

| Route | Function 1022 / bitmap | Name lengths, NULL / short / full | Diagnostic message field | Statement cancellation |
| --- | --- | --- | --- | --- |
| Direct W | Supported / supported | 24 / 24 / 24 | 76 bytes with correct short prefix | HY008, reused |
| Manager W, system and private | HY095 / supported | 24 / 24 / 24 | Same W result | HY008, reused |
| Manager ANSI, system 2.3.12 | HY095 / supported | 24 / 24 / 12 | Expected 38, NULL returned 76. Short read returned 38 without a terminator. | HY008, reused |
| Manager ANSI, private cis6 | HY095 / supported | 12 / 12 / 12 | 38 bytes with correct prefix and terminator | HY008, reused |

Both [ODBC 3.8 regression](test_odbc38_compat.py) runs passed direct,
manager 3.0 and manager 3.8. The optional report does not claim DBC
cancellation. The four existing file-test invocations retained the same
JSON. Eight additional comparisons with and without the local archive
agreed, with manager-only and explicit direct routes. The eight positive
and two negative ZIPs contained only the generated summary and matching
JSON. The negative cases used a missing driver and a mismatched revision.

**Wine 11.0, Windows x64 Python 3.14.** Both modes connected to the
verified package. Direct W confirmed HY008 and reuse. The Wine manager
advertised 1022 and 1550 but lacked the SQLCancelHandle export. Its
version lookup returned HYC00. The ANSI name length-only check and
short diagnostic field check failed. Both reports correctly returned
exit 1 while preserving `connected=true` and the independent direct
result. These observations do not describe native Windows. The
[native Windows run](WINDOWS-ACCEPTANCE.md#native-alpha2-capabilities)
confirmed cancellation through its manager in both modes.

## Linux 0.14.0 Alpha.1 identifiers

**31 December 2026.** The [identifier probe](README.md#identifier-length-checks)
compared the published 0.13.0 driver with clean local builds from
`c2f6e4f1176a0a36295441d3d9e7485bc77392ec` and bundled SQLite 3.55.0.
The old driver allowed distinct names with a common 255-character
prefix, but returned 255 for all three bounds. The new expectation
failed against that driver before the fix. With Alpha.1 each value
was zero in a two-byte field. Through pyodbc and cis6, a table and its
column with 65,536 ASCII characters each retained their full lengths
in `sqlite_schema` and `pragma_table_info`. This exceeds SQLUSMALLINT.
The [per-call buffer limits](../ODBC_API.md#identifier-lengths) still apply.

| amd64 route | Direct W | Manager W | Manager ANSI |
| --- | --- | --- | --- |
| Debian 13, 0.13.0 with cis5 | 48/48 | 48/48 | 144 incorrect attribute lengths |
| Debian 13, either driver with system unixODBC 2.3.12 | 48/48 | 48/48 | Same 144 incorrect lengths |
| Debian 13, Alpha.1 with cis6 | 48/48 | 48/48 | 30/30 strict |
| Alpine musl, Alpha.1 with cis6 | 48/48 | 48/48 | 30/30 strict |

A case can contain several measurements. For example, a 12-byte ASCII
name yielded 24 for a length-only or short SQLColAttribute call. Only
the explicit exception run accepted these measurements in 30 cases.
Keeping the released driver and switching just the private manager to
cis6 passed those 30 cases strictly. The system installation was unchanged.

- On Debian the full packaged regression ran with both managers. The
  separate ANSI diagnostic-field suite passed all 126 checks with cis6.
  The system run retained 42 known exceptions there. Private deployment
  covered clean installation, failed and successful upgrades, rollback,
  refusal, removal and reinstall.
- The private runtime tests covered 13 encodings on glibc and four
  concurrent SAVEFILE writers with 16 writes each on both C libraries.
  On musl the available converters included ISO-2022-JP. EUC-KR, BIG5,
  GB18030, ISO-2022-KR and ISO-2022-CN returned HYC00 with W still
  available. The Alpine run covered checksums, identifiers, profiles
  and writers only.
- On Debian all eight example tests passed with each manager. Calc read
  the header and all 14 values on both versions with both managers.
  Source sheets and databases remained unchanged.
- With pyodbc 5.5.0 and both StepAPI modes, descriptions, row values,
  table enumeration and columns matched on both versions. Try tables named
  `T🚀` and `T` followed by 140 copies of `𠜎` and one `🚀`. With system
  unixODBC, `cursor.tables(table=name)` and `cursor.primaryKeys(name)`
  returned no rows for these names on both versions. Private cis5 and
  cis6 returned the expected table and key. The C Unicode controls passed.
  This difference remains specific to the observed client and manager path.

Debian amd64 SHA-256 for the driver was
`1677aa1557800486c37d807b6a2804ab2c80c3c828a7781be77eef50cb3cfa5f`
and for the private manager
`86a0dcee6ffa40088340ccfab53a08f5dbdeb1e1e58b2e614724f6581dc8d5b2`.

## Linux 0.13.0 RC1 qualification

**31 December 2026.** All ten local packages came from the clean
[signed source](https://github.com/Igorbunow/sqliteodbc-cis/commit/79d22b3af9c5f0a6a815c34ea263e2b0fad7690a).
They use bundled SQLite 3.55.0 and unixODBC 2.3.12-cis5. Each deployment
used the matching architecture and libc from the accepted 0.12.0 download
as its predecessor. For a new run follow the
[guest procedure](../../docs/LOCAL-BUILDS.md#full-linux-regression-in-a-guest)
and the [test matrix](README.md#test-selection).

| Environment | Targets | Strict suites | Deployments | Encoding and writer runs | Metadata routes |
| --- | --- | ---: | ---: | ---: | ---: |
| Debian glibc, native execution on amd64 | amd64, i386 | 30/30 | 2/2 | 2/2 | 12/12 |
| Alpine musl, native execution on amd64 | amd64, i386 | 30/30 | 2/2 | 2/2 | 12/12 |
| Debian glibc under QEMU | armhf, arm64, riscv64 | 45/45 | 3/3 | 3/3 | 18/18 |
| Alpine musl under QEMU | armhf, arm64, riscv64 | 45/45 | 3/3 | 3/3 | 18/18 |
| Total | 10 | 150/150 | 10/10 | 10/10 | 60/60 |

The strict run used `ci-linux.sh --check full` with the legacy FTS
fixture. It started the packaged CLI without arguments, consumed UTF-8
stdin, checked the relocated driver and snapshots, ran the 109 Capture
filters on synthetic data and completed all 15 regression programs
including pyodbc. There was no ANSI diagnostic exception. The Capture
filters exercise ODBC without a running CAD application.

- `test_linux_deployment.py --manager bundled --previous` covered a clean
  install, interrupted update, upgrade, rollback, rejected bad inputs,
  removal and reinstall in disposable directories.
- `test_unixodbc_runtime.py --profiles --writers` checked conversions,
  rejection of unavailable encodings with a working W path and SAVEFILE
  with four processes making 16 writes each.
- `test_metadata_options.py` ran separately with both manager selections.
  Each invocation covered direct W, managed W and managed ANSI. The direct
  route is a repeated control. System-manager coverage here is limited to
  this selection of tests.
- On Debian amd64, both manager selections also passed `test_examples.py`,
  `test_industrial.py`, `test_collector.py` and `test_historian.py --year`.
  These include a restart after commit, conflicting records, a simulated
  leap year with 366 segments and exact restore.

**Guest setup.** The first glibc runs under QEMU stopped at the loader
check. A QEMU prefix alone did not make the package interpreter path
visible to the test. The retry exposed each guest's actual loader at
the expected path inside a private filesystem. It used the original
packages and left the host loader paths unchanged.

**Cross-platform audit.** The local review passed 137 documentation, packaging,
transition and diagnostic checks and 76 CAD and Unicode checks. The
18-file local layout passed extraction, manifest and payload comparisons.
The standalone Windows setup matched the copy inside the combined ZIP.
The local SHA256SUMS digest was
`8d3a5630f0cca0fabd9ede16e4a5311f10bbc484e28ad6ed12be48f160c7de04`.
These files use local build metadata without a workflow ID or attestation.

The experimental macOS Universal 2 ZIP had SHA-256
`a54e2155935cd214d1db102ceabfaf199a33581383976fa3a41ebecfaf3e7527`.
On Debian, the cross-builder verified x86_64 and arm64 slices of the
driver and CLI, minimum 14.0, dependencies and 86 driver exports per
architecture. Neither slice ran on macOS.
See also [Windows and ARM64](WINDOWS-ACCEPTANCE.md#windows-0130-rc1-local-qualification)
and the [native macOS procedure](README.md#macos-universal-2).

## Alpha.7 Windows catalog matrix

The [catalog comparison](README.md#windows-catalog-comparison) used Windows
Python 3.14.11 x64 on Debian 13 amd64 with fresh win64 prefixes for WineHQ
11.0 and 12.0-rc3. Each prefix used its packaged `odbc32.dll`, verified
byte for byte, with no DLL overrides. We repeated the matrix on each manager
with the installed Alpha.3 build from the [primary key comparison](#wine-primary-key-lookup)
and the public 0.12.0 x64 DLL. The four combinations produced the same results.
The [native Windows x64 run](WINDOWS-ACCEPTANCE.md#alpha7-native-catalog-matrix)
passed all 384 lookups with the same Alpha.3 DLL, including both ANSI
routes. The public release was tested only on Wine in this comparison.

Each cell below counts matching Wine lookups for **one** StepAPI mode.
Modes 0 and 1 agreed. A match requires the expected rows and cleanup.

| Function | Direct W | Manager W | Manager ANSI without suffix | Data checked |
| --- | --- | --- | --- | --- |
| SQLPrimaryKeys | 4/4 | 4/4 | 1/4 | Primary key column |
| SQLForeignKeys | 20/20 | 20/20 | 1/20 | Both table and column pairs, including one-sided requests |
| SQLStatistics | 4/4 | 4/4 | 1/4 | Index and indexed column |
| SQLSpecialColumns | 4/4 | 4/4 | 1/4 | Best row identifier |
| SQLTables | 8/8 | 8/8 | 1/8 | Table name and type, with and without a type filter |
| SQLColumns | 8/8 | 8/8 | 1/8 | One named column or all three columns |

Across both modes the two W routes passed 192/192. The unsuffixed ANSI
route passed 12/96. Every call with at least one NULL string pointer
returned `SQL_ERROR`, followed by `SQL_NO_DATA` for diagnostic record 1.
All controls with non-NULL pointers passed. The Alpha.3 trace repeats
with `WINEDEBUG=+odbc` confirmed 42 errors in StepAPI 0 with SQL_NTS and
84 across both modes when the lengths of NULL arguments were set to 0.
These observations extend the [WineHQ #61162 comparison](#winehq-bug-61162)
to five other functions. [Comment 1](https://bugs.winehq.org/show_bug.cgi?id=61162#c1)
records these six comparisons. [Attachment 83295](https://bugs.winehq.org/attachment.cgi?id=83295)
matched the original ZIP of client results and trace excerpts (12,759 bytes,
SHA-256 `954eebc8a60533afb7f85b289ee565fb6b1feedca7cb8903769648e396535030`).

The explicit A exports are a separate case. Wine reported each function
as unimplemented and terminated its child process at the first call
(`0xC0000409`). This left 12 groups containing 96 planned lookups
incomplete. The final count per DLL and Wine version was 204 matches,
84 returned errors and 96 unverified lookups. No change to the driver
or application metadata arguments was made.

### Explicit A without NULL arguments

To separate the explicit A failure from [WineHQ #61162](#winehq-bug-61162),
repeat the non-NULL control from each function with StepAPI 0. Keep all
string pointers non-NULL, including the terminated empty catalog and schema
buffers. Pass SQL_NTS for all string lengths. Use one process per function
and fresh in-memory connections for manager W, unsuffixed ANSI and explicit
A in that order. Select the exact export name for each call.

On both Wine versions with both driver DLLs, all 24 processes returned
the expected rows and completed cleanup on the first two routes. Each
then stopped with an unimplemented-function message on the named A export
and exception `0xC0000409`. The inspected [Wine export list](https://gitlab.winehq.org/wine/wine/-/blob/4b6832c74120862389b8a273a68a00efd1fbc288/dlls/odbc32/odbc32.spec#L142-156)
marks all six A exports as stubs. The native matrix includes these inputs.
Track process termination separately from an ODBC error return.

## Alpha.6 issue attachments

The [issue ZIP](../../docs/TROUBLESHOOTING.md#prepare-an-issue-attachment)
uses only the probe's filtered fields and fixed summary labels. On Debian
13 amd64 the [offline tests](test_odbc_probe.py) covered missing providers,
invalid arguments, private values, unknown fields, repeated runs in a
nonempty folder, denied writes and cleanup after a failed ZIP write.

For each manager, compare the previous probe with the current one, then
add `--issue-zip`. Repeat with `--self-test` in both StepAPI modes. Use
a nonexistent driver name and a mismatched `--expect-revision` as negative
controls. Check exit codes separately from ZIP creation.

| Host and driver | Manager | Memory | File, StepAPI 0 and 1 | Missing driver |
| --- | --- | --- | --- | --- |
| Debian, Linux amd64 from `e7758ba` | System unixODBC | Pass | Both passed | 01000 |
| Same | Bundled unixODBC 2.3.12-cis5 | Pass | Both passed | 01000 |
| Debian, Windows x64 from `1cdb48d` | WineHQ 11.0 | Pass | Both stopped at SQLPrimaryKeys | HY000 |
| Same | WineHQ 12.0-rc3 | Pass | Both stopped at SQLPrimaryKeys | HY000 |

Python 3.13.5 on Linux and Windows Python 3.11.9 under Wine used
pyodbc 5.5.0. Both driver packages passed checksum verification for
the tested files. The first Wine setup omitted the wheel's runtime
DLL, so even the previous probe reported no provider. Replaying with
both the DLL and the extension from that wheel produced the results
above. All Wine tests used isolated win64 prefixes.
The [native Windows x64 run](WINDOWS-ACCEPTANCE.md#alpha6-native-issue-attachments)
verified four ZIPs and both StepAPI modes with the installed Alpha.3 DLL.
Its negative controls covered a revision mismatch and an unknown option.
The missing-driver column applies only to the four routes above.

The memory output matched the previous JSON on all four routes. Each
requested ZIP contained only `report.json` matching stdout after newline
normalization and `summary.txt`. The test directory contained a private
sentinel log. No sentinel, driver path, name or raw error appeared in
either member. Connection and revision failures retained exit 1 and
produced ZIPs. Rejected options returned 2 without writing a ZIP.
Simulated archive failures returned 3 and preserved the probe result.

### Wine primary key lookup

Both the previous and current file probes reached `SQLColumns` and then
failed at `cursor.primaryKeys(table="Probe")`. The summary identified
`SQLPrimaryKeys`, pyodbc reported `HY000` and temporary file cleanup passed.
This happens without an explicit descriptor request and is separate from
[WineHQ #61161](WINDOWS-ACCEPTANCE.md#winehq-bug-61161).

To isolate the failure, use pyodbc with `Database=:memory:`, `NoWCHAR=0`,
`CatalogMode=Standard` and `StepAPI=0`. Create
`Probe(id INTEGER PRIMARY KEY, label VARCHAR(80), code BIGINT)`.
Use a new cursor per call and pass `table="Probe"` each time. Omit a
keyword for NULL or pass an empty string for the corresponding control.

For the four-case comparison, disable pyodbc pooling before connecting,
use autocommit and close the table creation cursor before the first lookup.
Read all `column_name` values and close each cursor on the same connection.

| catalog | schema | Both Linux managers | Native Windows x64 | Wine 11.0 and 12.0-rc3 |
| --- | --- | --- | --- | --- |
| NULL | NULL | id | id | HY000 |
| NULL | Empty | id | id | HY000 |
| Empty | NULL | id | id | HY000 |
| Empty | Empty | id | id | id |

The [native run](WINDOWS-ACCEPTANCE.md#alpha6-native-issue-attachments)
and both Wine repeats used the same four-case script, Windows Python
3.14.11 x64, pyodbc 5.5.0 wheel and Alpha.3 DLL (SHA-256
`985f0498f4a410c9ba4874499dc5092545567ed9aaa189510716124076c61eef`).
The public 0.12.0 x64 DLL gave the same results on both Wine versions.
Only Alpha.3 was tested on native Windows for this comparison.

The Wine ODBC traces show ANSI `SQLPrimaryKeys` returning `SQL_ERROR`
whenever either optional name was NULL. `SQLGetDiagRecW` returned
`SQL_NO_DATA` for record 1. The table shows the `HY000` reported by
pyodbc. Both Windows DLLs export only `SQLPrimaryKeysW` for this API.
The native comparison recorded client results without a manager trace.
At the inspected Wine revision the [ANSI conversion path](https://github.com/wine-mirror/wine/blob/4b6832c74120862389b8a273a68a00efd1fbc288/dlls/odbc32/proxyodbc.c#L5617-L5631)
stops when the [conversion helper](https://github.com/wine-mirror/wine/blob/4b6832c74120862389b8a273a68a00efd1fbc288/dlls/odbc32/proxyodbc.c#L1127-L1142)
returns NULL for an omitted name. See the [ODBC metadata identifier rules](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlprimarykeys-function).

In a separate control, changing only the call to
`cursor.primaryKeys(table="Probe", catalog="", schema="")` allowed both
Wine versions to complete catalog, Unicode, exact BIGINT, commit,
rollback and cleanup checks in both StepAPI modes. Empty strings can
change metadata selection. Keep the original call and its failure visible.

### WineHQ bug 61162

[WineHQ #61162](https://bugs.winehq.org/show_bug.cgi?id=61162) tracks the
ANSI primary key lookup with an omitted catalog or schema. The
[public attachment 83294](https://bugs.winehq.org/attachment.cgi?id=83294)
matched the original ZIP (12,335 bytes, SHA-256
`217a7eb86292c50d21b91f60df286353ba926680ceca655d0e46ef9391dd64ab`).
It contains four console captures, four Wine ODBC traces and a native
Windows log excerpt. In `wine-12.0-rc3-sqlite-0.12.0-odbc.txt`, compare
lines 167, 180 and 193 with the successful call at line 206.

After a Wine update, repeat the [four cases](#wine-primary-key-lookup)
in a fresh win64 prefix with the built-in manager and no DLL overrides.
Use the public x64 driver for reproduction. Capture a second run with
`WINEDEBUG=+odbc`. All four calls must return the single column name
`id`. Then rerun the unmodified file probe in both StepAPI modes and
check cleanup. A successful connection alone does not test this path.

## Linux 0.13.0-alpha.2.1 package startup

On 2026-12-30 the published 0.12.0 packages and a clean local rebuild
from `e7758bab1fd85bb08b11d13c0c0640df01fbd7a6` passed the same
noninteractive startup and ODBC checks. The rebuild used
`CIS_BUILD_VERSION=0.13.0-alpha.2.1`, bundled SQLite 3.55.0 and
unixODBC 2.3.12-cis5. Use the [build guide](../../docs/LOCAL-BUILDS.md)
and [test profiles](README.md#test-selection) for new builds.

| Target | glibc | musl | Execution |
| --- | --- | --- | --- |
| i386 | Pass | Pass | 32-bit processes on an x86-64 kernel |
| amd64 | Pass | Pass | Native x86-64 |
| arm64 | Pass | Pass | QEMU user mode |
| armhf | Pass | Pass | QEMU user mode |
| riscv64 | Pass | Pass | QEMU user mode |

Each run checked the package manifest, started `./sqlite3` without
arguments using piped SQL and `.quit`, checked multiline arithmetic,
UTF-8 length and the SQLite version, and started `cis-snapshot --version`.
An isolated ODBC client used the packaged manager to write and retrieve
`9007199254740993`. The CLI reopened the database read-only, returned
the same integer and passed integrity and foreign key checks. These
checks used matching Debian and Alpine libraries. Emulation does not
establish native hardware support.

A separate automated pseudo-terminal run verified the SQLite 3.55.0
banner on every target in both sets. It submitted an empty line,
`.mode list`, `.headers off`, `SELECT 40` and `+2;` on separate lines,
then `.print CLI_OK` and `.quit`. Every session printed 42 and CLI_OK
and exited with zero. No keyboard input was needed.

**Failure reproduced.** On Debian without `/lib/ld-musl-i386.so.1`,
Bash returned 127 for the existing i386-musl CLI. The same executable
returned 42 under Alpine x86 and with the matching musl loader.
Debian i386 and amd64 glibc packages ran directly on the test host.
No host loader changes or reductions in SQLite features were needed.

The new [standalone helper](../packaging/LINUX.md#diagnose-a-missing-loader)
was checked separately against both sets of pristine packages. It
identified all ten targets, verified packages in matching userspaces
and refused i386-musl on Debian before creating a prefix. The expected
archive changed with the client ABI. Tests also rejected a missing
interpreter and an unterminated path.

The rebuild also passed the following checks.

- Both Debian x86 targets passed private upgrade, rollback and removal,
  all 15 strict regression suites and 126 diagnostic cases with zero
  expected failures. SHA-256 of SHA256SUMS was
  `7f38f31ebabdff45dfc7be55dc42c20fedfaf8684881cbf3597d66fb0ba8176b`
  on i386 and
  `a510aa17e7b7a288f93dcbb2347eb737c521b31207b6e882a3b5b61f1ac4d7ec`
  on amd64.
- The Debian amd64 system manager passed the explicit ANSI field
  compatibility profile with 42 known field length discrepancies.
- Both Alpine x86 targets passed the relocated package test. The
  cross-build shell smoke test also passed for all three emulated
  musl targets. These are local runs.

## Linux 0.13.0-alpha.2 ODBC probe

Local Debian amd64 glibc build from `d07d6a5b7c748123984a03d8efd353439e65fad7`.
SHA-256 of the package SHA256SUMS file
`4f42bd44b5e917fec30702a458eafb689ee4a41da718561e6262e73f76e34cf7`.
Both [package regressions](../../docs/BUILDING.md#linux-amd64-test-build)
passed with the pinned legacy fixture and pyodbc 5.5.0 on Python 3.13.5.
The private manager passed the strict 126-case SQLite diagnostic check.
With Debian's system unixODBC, `--allow-unixodbc-ansi-field` accounted
for 42 known ANSI field-length differences. The Linux prompt retained
its upstream behavior. The bundled deployment suite passed installation,
a failed update, upgrade from Alpha.1, rollback, refusal cases, removal
and reinstallation in a temporary directory.

Run the [standalone probe](../../docs/TROUBLESHOOTING.md#check-a-connection-without-a-dsn)
in a fresh process per manager and compare `--expect-revision` with the
build record. Check the following cases separately.

| Case | Local result |
| --- | --- |
| Registered driver, memory only | Both managers identified the expected revision, package, SQLite 3.55.0 and SQL_DRIVER_VER `00.13.0000`. |
| `--self-test`, repeated with `--step-api` | Catalog and primary key metadata, multilingual text, exact BIGINT, independent commit and rollback reads, and cleanup passed. |
| Absolute driver path | Both opened an ASCII path, including spaces. The private manager also loaded a path containing Cyrillic. |
| Cyrillic directory, direct path versus ASCII driver registration for the same file | System unixODBC returned `01000` for the direct path. The registered name worked. Both routes worked with the private manager. |
| Missing driver, wrong revision (Alpha.1), connection attributes pasted as driver | Both managers reported the missing driver without its name. The wrong revision stopped before the file test. The parser rejected the attributes. No path, SQL or secret appeared in any JSON report. |

The manager version string was identical for the two runs. It does not
identify a private patch level. The probe establishes what its own
process loaded. It cannot identify the library inside a CAD client.

## Linux 0.13.0-alpha.1 driver identity

Debian amd64 glibc, local build from `4875886546b30072a4059571367cd32eb8d2cb1c`.
SHA-256 of the package SHA256SUMS file
`1f18684c1d0cd1b0781c993445dd4bd09c3d8ef1c4b67136b0c92f463c9583ee`.
The [Linux package check](test_linux_package.py) passed with both
`--manager bundled` and `--manager system`. Use a fresh process per
manager. The library provides W connection functions. Use the manager
for ANSI connection calls. The probe checks both SQLGetInfo entry points
directly, including byte counts, truncation and the terminator.

- A named DSN with LegacyDriverVer enabled reported 0.99991.
  An explicit zero restored 00.13.0000. Replaying an inherited setting
  did not pin it in the output string. Read-only connections and both
  StepAPI modes returned the full package version and source revision.
  Both functions failed when queried through stored views as intended.
- The strict regression with the bundled manager passed including pyodbc,
  the 126 diagnostic cases with zero ANSI length exceptions and 109
  Capture filter cases. [Private deployment](test_linux_deployment.py)
  with the stable 0.12.0 package as `--previous` passed installation,
  failed update recovery, upgrade, rollback, refusal checks and removal.
- The two [manual CAD tables](../../docs/CAD.md) passed with pyodbc on
  the old and new packages. Checks covered the primary key, ordered rows,
  the Precision filter, read-only mode and unchanged database hashes.
  Both reported SQLite 3.55.0. This is an ODBC check without the CAD clients.

Use the [current procedure](README.md#test-selection) with the current
build record. The initial test attempted an unavailable direct ANSI
connection export. The corrected probe uses direct W and manager A/W.

## Diagnostic lifetime and retrieval (alpha.10)

Alpha.9 acceptance: 53/53 Windows catalog-mode groups, independent SQLite
integrity/data check, CI build 49414101345. Alpha.10 fixes the general ODBC
diagnostic retrieval and lifetime paths; no application profile or settings
are required. No changes to database schema, SQL translation, Unicode search
settings, or numeric metadata.

## Findings and changes

The previous driver used a single message slot on each HDBC/HSTMT. Both
SQLGetDiagRec and SQLGetDiagField(SQL_DIAG_MESSAGE_TEXT) erased the message as
a side effect of copying. The W diagnostic functions first copied UTF-8 to the
caller's output buffer and then converted that possibly truncated data using
inconsistent length units. In some cases they reported success even when the
message was truncated. The legacy SQLError consumed the same underlying
message slot.

The new implementation keeps the existing one-slot storage and moves
the SQLError enumeration cursor to its own per-handle state. SQLGetDiagRec
and SQLGetDiagField read without destroying the saved record. A new ordinary
ODBC operation clears status information on its own handle, including when
the operation succeeds. A statement operation does not clear its parent
connection's or siblings' diagnostic records. Existing synchronization is
preserved; diagnostic readers take the non-clearing lock. The existing
SQLGetFunctions entry now also clears its DBC's previous status.

- Diagnostic records start at 1. Record 0 is a header, not a status record.
- SQL_DIAG_NUMBER returns 0 or 1, including 0 on an empty area.
- Diagnostic buffer truncation returns SQL_SUCCESS_WITH_INFO with the full
  available length and a terminator if there is room. Length-only queries do
  not consume the record. No new diagnostic is generated by retrieval.
- SQLGetDiagRecW and SQLErrorW use UTF-16 code units for lengths. String
  fields of SQLGetDiagFieldW use bytes. Conversion precedes truncation.
  UTF-16 copying does not leave a half surrogate. Numeric diagnostic fields
  use their native numeric types. The Windows conversion uses the system
  UTF-8 conversion API on the stored message, not the configured data
  code-page option.
- Legacy SQLError retains the historical [SQLite] message prefix and
  sequential single-record behavior. Its successive calls do not clear the
  stored record that the modern APIs read. A negative diagnostic buffer
  length is rejected rather than treated as permission for an unbounded copy.

References:
- https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagrec-function
- https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function
- https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/implementing-sqlgetdiagrec-and-sqlgetdiagfield

## Scope and follow-up

This is a focused diagnostic lifetime and buffer fix, not full implementation
of every ODBC 3 diagnostic record field. It does not expand the one-record
slot into a multi-record list, change SQLSTATE classification/mappings, or
implement new ENV/DESC diagnostic storage. Header row-count/dynamic-function
semantics remain inherited; SQL_DIAG_RETURNCODE is a Driver Manager concern.
The asynchronous, cross-thread SQLCancel interrupt path is unchanged; it
cannot clear another thread's active diagnostic area without coordination.
The upstream unixODBC capability advertisement is unchanged. A future
native Linux full-driver/Driver Manager check is required before release.

## Local focused harness (Debian)

From the repository root:

    python3 cis-fork/tests/test_native_diagnostics.py

Optional ASan/UBSan run:

    python3 cis-fork/tests/test_native_diagnostics.py --sanitize

The harness extracts the actual diagnostic routines and clearing macros from
the source, then tests A and 16-bit W logic with local types and test handles.
This is not a full driver build and does not exercise Windows API conversion,
the Windows Driver Manager, or database connections.

## Windows acceptance

Install the exact alpha.10 build from CI. Use a 64-bit Python interpreter and
an ASCII working directory, for example C:\333. The standalone script needs
no third-party Python modules. It uses a temporary SQLite file; no real DSN
is created, edited or deleted. Do not point the optional named DSN at a
production database.

    py -3-64 -X utf8 test_windows_diagnostics.py --expected-dll-sha256 NEW_SHA256 > acceptance-diagnostics.log 2>&1

Expected: 25 PASS, 0 FAIL (four groups for each of two versions and three
paths, plus file integrity). The three paths are direct DLL W and Driver
Manager A/W, in both ODBC 2 and 3 environments.

The direct DLL test is important: the Driver Manager may cache diagnostics
or map A/W and legacy functions internally. The direct test makes sure the
driver itself retains the record. It verifies DBC error recovery, record and
field repeatability, length-only and truncated reads, invalid arguments,
legacy cursor, isolation between DBC and STMTs, clearing after ordinary API
calls, and data truncation warnings. The Driver Manager tests cover the
normal application path. The fixture's content hash and integrity are checked
using independent Python SQLite.

Optional extension for an already configured, disposable read-only CIS DSN
(ForceOEMCP/UnicodeSearch settings retained):

    py -3-64 -X utf8 test_windows_diagnostics.py --expected-dll-sha256 NEW_SHA256 --cis-dsn CIS_TYPES > acceptance-diagnostics-cis.log 2>&1

Expected: 33 PASS, 0 FAIL (includes the 25 groups above and 8 named-DSN
groups). The named DSN is not changed; the tests run only SELECT queries and
negative diagnostic probes. Do not use a production DSN.

As a focused affected-path regression, run the previously accepted chunked
data test, since it consumes truncation diagnostics repeatedly:

    py -3-64 -X utf8 test_windows_odbc.py --chunked-only --expected-dll-sha256 NEW_SHA256 > acceptance-diagnostics-chunked.log 2>&1

Expected: 2 PASS, 0 FAIL. The prior alpha.8/9 fixtures and DSN configurations
are unchanged. No full acceptance rerun is requested at this step.

## Alpha.10 Windows ANSI length-only follow-up (0027, historical)

Observed on the Windows x64 DLL with SHA-256
`21924a296afe8413d7048b52a095fa7ea7ff456b3a1a3b43bc7e6ba5f0476af0`:
25 groups passed (including the named DSN and independent integrity), two
ANSI Driver Manager setup groups stopped at the same length-only
SQLGetDiagFieldA(SQL_DIAG_MESSAGE_TEXT, NULL, 0) assertion. Both chunked-read
groups passed. The original log does not include the returned length or
return code. The exact cause is therefore not established.

The DLL's direct W diagnostics passed. Microsoft specifies byte lengths for
SQLGetDiagFieldW and conversion from ANSI calls to W calls for Unicode
drivers (see the SQLGetDiagField reference above and
https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/function-mapping-in-the-driver-manager).
Do not change the W byte-length contract to make the A test pass.

The follow-up changes only the acceptance test, not the DLL or its version.
It logs the actual A return tuple and, for a successful A length-only query
with an incorrect length and an ASCII message, verifies both W full and W
NULL/0 results on the very same handle. The complete A record, complete A
field, truncated A field and one-byte A field must still return correct
contents/lengths, and subsequent isolation, repeatability and clearing
checks must pass. All direct DLL and W checks remain strict. A failed W
comparison, an A error return, or a non-NULL buffer defect remains a failure
even in compatibility mode.

Re-run with the already installed DLL; no rebuild, registry change or
installer is needed:

    py -3-64 -X utf8 test_windows_diagnostics.py --expected-dll-sha256 21924a296afe8413d7048b52a095fa7ea7ff456b3a1a3b43bc7e6ba5f0476af0 --cis-dsn CIS_TYPES > acceptance-diagnostics-recheck.log 2>&1

Use the actual disposable DSN name, or omit --cis-dsn for the 25-group run.
Strict mode exits with a failure status if there is any length-only
deviation, even if all 33 functional groups pass. It reports these
deviations separately so the remaining groups can execute. The original 0027
`--allow-dm-ansi-null-length` flag is replaced by the narrower-value,
two-buffer policy below (0028). It is no longer a current command.

Local test of the acceptance policy (mock APIs, no Windows execution):

    python3 cis-fork/tests/test_diagnostics_acceptance_policy.py

## Alpha.10 Windows ANSI field length (0028, historical)

The follow-up trace and Python acceptance log establish the exact observable
discrepancy on the same installed DLL:

| Call | Return | ANSI expected length | Actual |
| --- | --- | --- | --- |
| SQLGetDiagRecA, full message | SUCCESS | 47 | 47 |
| SQLGetDiagFieldA, full message | SUCCESS | 47 | 47 |
| SQLGetDiagFieldA, NULL / 0 | SUCCESS_WITH_INFO | 47 | 94 |
| SQLGetDiagFieldA, 3-byte buffer | SUCCESS_WITH_INFO | 47 | 94 (text "In") |
| SQLGetDiagFieldW, full message | SUCCESS | 94 (UTF-16 bytes) | 94 |
| SQLGetDiagFieldW, NULL / 0 | SUCCESS_WITH_INFO via DM | 94 | 94 |
| SQLGetDiagFieldW, 6-byte buffer | SUCCESS_WITH_INFO | 94 | 94 |

The message is the intentional negative connection probe, "Invalid CatalogMode:
use Auto, Standard or Main", not an invalid stored DSN. The trace contains
Python calls, not a capture from the actual OrCAD process. Both ODBC 2 and 3
produce the same signature. W returns its correct byte length; the ANSI
result retains that W byte length on SQL_SUCCESS_WITH_INFO. The data and
return status are correct in the observed A short-buffer call.

This is strong evidence of incomplete length conversion on the Windows
Driver Manager ANSI-to-Unicode path. It is not evidence of a faulty W driver
length. Do not change SQLGetDiagFieldW, add an application-dependent length
hack, or change DSN flags to mask it. The runtime DLL and VERSION are unchanged.

The 0028 test permits only the observed 2x-length signature, only for a
nonempty ASCII message, only for the DM A message-text field with NULL/0 or
truncation, and originally only when the discrepant call returned
SQL_SUCCESS_WITH_INFO. The NULL/0 return-code restriction was corrected in
0029 below after observing the STMT path.
It still checks complete ANSI message and length, exact ANSI short-buffer
prefix, the NUL terminator and guard bytes, the W full/NULL/short values on
the same handle, SQLSTATE, native code, repeated retrieval, and ordinary
operation clearing. All other discrepancies fail. The full ANSI field and
record paths remain strict. There is no special handling of arbitrary or
non-ASCII lengths. An isolated matching deviation is recorded as XFAIL;
without explicit opt-in, the conformance exit status is nonzero.

The previous acceptance logs already cover direct W, DM W, both named
DSN groups, and both chunked-read paths. Re-run only the eight missing DM
ANSI functional groups (plus independent disposable-fixture integrity):

    py -3-64 -X utf8 test_windows_diagnostics.py --dm-ansi-only --allow-dm-ansi-field-length --expected-dll-sha256 21924a296afe8413d7048b52a095fa7ea7ff456b3a1a3b43bc7e6ba5f0476af0 > acceptance-diagnostics-ansi.log 2>&1

Expected: 9 PASS, 0 FAIL and a separate XFAIL count if the observed DM behavior
persists. The count depends on which of the three diagnostic scenarios in each
ODBC version exhibit the deviation (up to six). The exit status is successful
only when all functional groups pass; the result is an explicitly accepted
compatibility limitation, not full ODBC conformance. Omit the compatibility
flag for strict standards testing. No DSN or DLL replacement is needed.

## Alpha.10: statement-handle NULL length query (0029)

The first focused ANSI run with 0028 reached both connection groups and
both legacy SQLError groups: 5 PASS, 4 FAIL including the independent
SQLite integrity check, and 2 confirmed DBC XFAILs. The four HSTMT
functional group failures were triggered before the remaining checks by a
too-restrictive test predicate, not by a newly observed data/handle defect.

The new acceptance log and ODBC trace show the following same pattern in
both ODBC 2 and ODBC 3 (all strings ASCII):

| Diagnostic | ANSI bytes | A NULL/0 (rc, bytes) | A short buffer (rc, text, bytes) |
| --- | --- | --- | --- |
| Invalid CatalogMode (HDBC) | 47 | (INFO, 94) | (INFO, In, 94) |
| Missing table (HSTMT) | 32 | (SUCCESS, 64) | (INFO, no, 64) |
| Data right truncated (HSTMT) | 20 | (SUCCESS, 40) | (INFO, da, 40) |

The trace shows W full/NULL/short lengths of 94, 64, and 40, respectively;
the W NULL/0 return code also differs between DBC (INFO) and STMT
(SUCCESS). A NULL destination is a length-only query: both success
return codes are already accepted by the strict length check. 0029
applies that same rule to the specific 2x length exception, while
requiring SQL_SUCCESS_WITH_INFO for a non-NULL truncated buffer exactly
as before. Exact ASCII prefix, full message and record lengths, same-handle
W comparisons, guards, terminators, native code, SQLSTATE, repeatability,
and clearing requirements are unchanged. Error returns, arbitrary lengths,
and incorrect output are never excepted. The driver DLL is unchanged.

The offline policy tests replay all six captured length combinations (three
diagnostics in each of two ODBC versions) through the full check_record flow
with mock APIs; other successful API results in these mocks are synthetic.
The actual Windows acceptance remains required to validate the remaining
isolation/clearing checks after the corrected classifier.

Use the same focused command as above with the 0029 revision of the script.
Expected is 9 functional PASS, 0 FAIL and 6 separately reported XFAILs if the
same three discrepancies recur in both ODBC versions. Without
--allow-dm-ansi-field-length the conformance exit remains nonzero.

## Alpha.10 final acceptance

Accepted for continued development after patch 0029. Exact Windows DLL SHA-256:
`21924a296afe8413d7048b52a095fa7ea7ff456b3a1a3b43bc7e6ba5f0476af0`.
The original run passed 25 groups (direct W, DM W, named DSN W, SQLite
integrity). The focused ANSI follow-up passed all eight previously blocked
functional groups plus independent SQLite integrity, with six verified 2x
length XFAIL observations. Thus 33 distinct functional groups passed; the
duplicate integrity check is counted once. The chunked CHAR/WCHAR tests
also passed (2/2) on this DLL. The final trace shows the expected partial
CHAR data (abc), SQLSTATE 01004, remaining data (defghij), and subsequent
diagnostic clearing in both ODBC versions. No genuine FAIL remained in
the final targeted group set. The Windows DM A message-field length
compatibility exception is not a clean standards pass. These are Python
runtime tests, not a new actual OrCAD-process acceptance. The DLL was
not changed by 0027--0029; the repository test/docs patches record the
measured behavior. A future release still requires its own exact-artifact
acceptance.

## Alpha.375 manager diagnostics and shared ARDs

The Windows x64 client regression on the installed `88c22a8` DLL
(`20261221T003844.200659Z`) passed 33 diagnostic groups. ODBC 2 and
3 each reproduced three ANSI field length differences. The six cases
come from three messages tested twice. All the lengths below exclude
the terminating NUL.

| Diagnostic | Full ANSI bytes | ANSI NULL/0 and short bytes | Full W bytes |
|---|---:|---:|---:|
| Invalid CatalogMode on the connection | 47 | 94 | 94 |
| Missing table on the statement | 32 | 64 | 64 |
| Data truncation on the statement | 20 | 40 | 40 |

The driver DLL exports SQLGetDiagFieldW. Returning half the byte count
from this entry point would break wide callers. The ANSI discrepancy
was observed through the Windows manager. The complete ANSI field and
SQLGetDiagRec returned the expected lengths. For client guidance see
[diagnostic length units](../../CHANGELOG.md#diagnostic-length-units).

[test_diagnostics_ard.py](test_diagnostics_ard.py) checks the same ASCII
messages on the direct W path and manager A and W paths in ODBC 2, 3
and 3.8. It checks repeated length probes, a buffer with exactly enough
room for the actual message and terminator, a retry with the probed
size, and SQLGetDiagRec with the correct character count. It also
compares A and W records on the same handle. The 27 message cases retain
the existing terminator, guard, SQLSTATE, native code and clearing checks.

The alpha.375 run used a fresh script directory.

The recorded package directory was `cis-88c22a8`. Set `$kit` to the verified
package directory name for the installed DLL on the acceptance station.

~~~powershell
py -3-64 -X utf8 .\test_diagnostics_ard.py --package "$kit" --allow-dm-ansi-field-length
~~~

The compatibility switch allows only the verified ANSI 2x signature
and reports the count separately. The extra ODBC 3.8 route can add
three observations to the original six. Omit the switch for strict
testing. A changed record, incorrect retry, damaged buffer or ARD
failure fails either mode. Results go to `logs/contracts-<UTC>.log`.
No DSNs, installation changes or application databases are required.

The [shared ARD checks](../COMPATIBILITY.md#windows-shared-ard-lifetime)
run in ODBC 3 and 3.8. For each version the direct driver runs six
cases with explicit detachment, six with implicit restoration and
two early exits. The Windows manager runs only the six explicitly
detached cases and both early exits. The preload and early-exit cases
compare the original automatic descriptor handles after cleanup.
Statements are reused with their original bindings or new bindings
after an early exit.

Linux direct checks passed 18 message cases on the Unicode and ANSI
builds and 28 ARD cases on the Unicode build. Linux uses an invalid
QueryTimeout because the CatalogMode check is Windows-only. The
native C diagnostics harness passed ANSI and Unicode with ASan and
UBSan.

### Windows x64 results on alpha.375

Run `contracts-20261221T130916.769615Z` on Windows build 22622 used the
installed DLL from `88c22a8`, tests from `0ba1c60` and manager
03.81.22621.0000. All 27 retries returned the expected message, state,
native code and complete length. ODBC 3.8 reproduced the same three
ANSI field length differences as 2 and 3. The nine XFAIL observations
match the three rows above across three versions. This remains a
functional pass with a documented conformance exception.

All 36 sharing cases and eight early exits passed. Both statements
returned to row array size one in every sharing case. All 60 subsequent
bound values were 30 or 31 as expected. Six preload cases restored the
original descriptor handle pairs. Each early exit restored the original
handles and accepted new bindings. The direct library exercised implicit
restoration. All 16 manager cases used explicit detachment, so the
[implicit release limitation](../COMPATIBILITY.md#windows-shared-ard-lifetime)
remains open.

### RC1 diagnostics

Run `contracts-20261221T174538.387518Z` on build 22622 used the
RC1 DLL from `81abfa4`. The 27 retries, 36 sharing cases and eight
early exits passed. The expanded test recorded nine expected ANSI
SQL_DIAG_MESSAGE_TEXT length discrepancies across ODBC 2, 3 and 3.8.
The 504-group client suite uses only the first two application versions
and reports six of the same observations. Do not add these counts.
The [shared ARD restriction](../COMPATIBILITY.md#windows-shared-ard-lifetime)
still applies. This result covers explicit detachment on this manager.

## Windows manager diagnostic boundaries on 0.3.0

Run `20261222T122137.251346Z` used scripts from `af75df8` on build
22622 with installed DLL SHA-256
`43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`.
All nine direct W sweeps and all four ARD groups passed. All six manager
groups (A/W, ODBC 2, 3 and 3.8) failed on the first message. With space
for 47 characters including the terminator, SQLGetDiagField returned
SQL_SUCCESS with only 46 of 47 CatalogMode characters and reported 94
bytes in both modes. SQLGetDiagRec indicated truncation correctly.
The two statement messages were not reached through the manager.

Use `--manager-boundaries-only` to collect subsequent capacities and
messages. False success on truncation still fails the group, independently
of the known ANSI length exception. Check the full retries separately.

Run `20261222T122639.745293Z` with `d282936` on the same build and DLL
completed 18 manager sweeps (630 capacities). The only six false successes
were the same CatalogMode cases at 47 characters including the terminator.
Both statement messages (32 and 20 characters) reported truncation correctly.
All 18 full retries passed. The nine ANSI length deviations were separate.
This run cannot distinguish message length from handle type. Use
`--matched-errors` to compare CatalogMode and QueryTimeout with missing-table
messages of 47 and 30 characters respectively on the same manager.

Run `20261222T122920.072213Z` with `7421e5f` on the same build and DLL
matched two pairs of ASCII messages across manager A/W and ODBC 2, 3 and
3.8. All 24 sweeps completed (972 capacities). For both failed connections
(QueryTimeout and CatalogMode), SQLGetDiagField returned SQL_SUCCESS with
the last character missing at exactly N character slots for N characters
of text, including no spare slot for the terminator (12/12). All 12
missing-table statement controls of the same lengths reported truncation
correctly. SQLGetDiagRec and all 24 full retries passed. The 12 ANSI
length observations are separate from the status errors.

Length alone does not explain the difference. These observations concern
failed connections versus statement errors on this manager. They do not
establish the behavior of all DBC diagnostics or other Windows versions.
Use SQLGetDiagRec or reserve space for the terminator when retrying a
field read. Keep the false-success cases as failures in the sweep.

## Explicit descriptor recovery on 0.3.0

Run `20261222T123552.009161Z` used [the recovery test](test_diagnostics_ard.py)
from `28f25eb` with `--package cis-2346503 --descriptor-recovery-only`.
Windows build 22622, manager 03.81.22621.0000, installed DLL SHA-256
`43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`.
The five scripts matched the commit. The log matched all 53 expected lines.

| Path | ODBC 3.0 | ODBC 3.8 |
| --- | --- | --- |
| Direct W | 4/4 | 4/4 |
| Manager W | 4/4 | 4/4 |

Each group exercised a shared APD with a peer APD or ARD. Eight missing-table
errors returned HY000 and native code 1. Eight deferred integer inputs reached
SQL_NEED_DATA, returned the expected token and were canceled with SQLCancel.
In all 16 cases both statements explicitly detached before descriptor release,
recovered their original descriptor identities and returned distinct integers
41 and 42 with four-byte lengths after rebinding. Cleanup completed.

This covers cancellation before SQLPutData and reuse after rebinding.
[Implicit shared release](../COMPATIBILITY.md#windows-shared-ard-lifetime)
remains outside this test.

## SQLite error baseline for 0.4.0

[test_sqlite_errors.py](test_sqlite_errors.py) reproduces the
[seven 0.3.0 observations](../AUDIT-0.3.0.md#direct-error-comparison).
Use `--baseline` with the unchanged 0.3.0 driver. Without that flag the
test requires a new message suffix. The six constraint cases expect
` [SQLite extended code N]` with N equal to 1555, 2067, 1299, 275, 787
and 3091 respectively. The syntax case expects ` [SQL byte offset 13]`
for the FROM token in `SELECT 'Ё', FROM t`. Both modes check the original
message, SQLSTATE, native code and record count. The direct checks also
require unassociated row and column numbers to remain -1.

Each configuration uses a fresh file under `logs/<UTC>` with FKSupport
enabled. The test checks the returned StepAPI setting and the UTF-8 bytes
of Ё seen by SQLite. After each failure it checks record and field
retrieval, retries a valid insert on the same statement, checks that
the diagnostic is gone, reads the row and rolls back. An independent
reader verifies both committed rows, foreign keys and integrity after
disconnect. A buffer failure still fails the group after data checks.

On Windows x64 use `--package` with the installed package directory name.
Direct W and manager A/W each run 42 cases across application modes 2,
3 and 380 with StepAPI off and on. The optional
`--allow-dm-ansi-field-length` uses the existing same-handle W comparison
for the known ANSI short and NULL field lengths. The count is reported
separately. Missing terminators or incorrect truncation status still fail.

On Debian amd64 use `--library` with the absolute path to a Unicode test
library. Add `--unixodbc` to include the local manager. The 0.3.0 source
baseline with bundled SQLite 3.55.0 passed 42 direct cases. All 42 failed
the new message expectations as intended. The additional baseline run
passed the 42 direct and 42 manager W cases. All 42 manager A checks
failed on a missing terminator in a three-byte SQLGetDiagFieldA message
buffer with unixODBC 03.52.0002.0003. For a duplicate key the short
buffer held `UNI` and the corresponding W buffer held `UN` followed by
a terminator. Both reported SQL_SUCCESS_WITH_INFO. Full retries and
independent database checks passed in all 18 configurations. Keep this
failure separate from the Windows ANSI length observations.

### Installed 0.3.0 on Windows x64

Run `20261222T181953.857473Z` used the scripts from `279dd16` on build
22622, ACP 1251, manager 03.81.22621.0000. The registered DLL matched
the v0.3.0 package from `2346503` before and after the run, SHA-256
`43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`.

All 126 records matched the old messages. The six constraints returned
23000 and native 19. Syntax returned native 1 without an offset.
The 42 manager A short and NULL field lengths matched the known W byte
length signature on the same handle. These remain explicit XFAILs.
Every full retry and rollback passed. A second reader on Debian verified
integrity, foreign keys, an empty parent table and only the two committed
rows with ids 1 and 3 in all 18 returned files. This statement test
does not resolve the separate failed-connection truncation issue.

### 0.4.0-alpha.1 diagnostic checks

On Debian amd64 the bundled 3.55.0 Unicode test library passed the
42 direct cases with the new suffixes. The six direct configurations
also cover deferred SQL compilation, an ODBC escape, the third statement
of a batch, a driver marker error, failed deferred FK commit and rollback,
a stale WAL snapshot (native 5, extended 517), a read-only reopen, array
row 2, data at execution, positioned writes and integer overflow at
execute or fetch. The four ODBC 3 and 3.8 configurations additionally
check updates by variable bookmark. ODBC 2 substitutes fixed bookmarks.

With `--unixodbc` the 42 W manager cases passed. All 126 full messages
matched and all 18 independent file checks passed. The 42 A terminator
checks still failed as on 0.3.0. The diagnostic policy suite, sanitized
native diagnostic harness, descriptor retries, cursor values, legacy
handles, parameter contracts and six client binding configurations passed.

Windows x64 build 22622, ACP 1251, manager 03.81.22621.0000 passed
the `--sqlite-errors` upgrade from 0.3.0 in run
`20261222T184255.250821Z`. The installed DLL from `d5e7887` matched
SHA-256 `ec54b4057816b2fe80665fea994763c916e4fb541b9631aa4761890300075d29`.
Both wizards exited 0. All components were installed, the 16 temporary
DSN settings survived and the temporary registration was removed.

The diagnostic run `20261222T184311.711708Z` matched all 126 expected
records, 76 extra direct controls and six read-only reopens. The six
constraint codes were distinct with native 19. FROM followed Ё at
byte 13 in the syntax case. All 42 known manager A length differences
matched the corresponding W lengths. The separate diagnostic retry and
ARD checks retained nine such differences. Legacy handles and 80 SQL
exports passed. The manager ARD tests detached explicitly.

An independent read verified integrity and foreign keys in all 22 files.
The 18 error databases contained only ids 1 and 3 with the original
values, no parent rows and no deferred child rows. The upgrade fixture
and replay A were unchanged. Only B contained the edit and TMP-1.
The BIGINT database matched the original byte for byte. The combined
suite includes the new cases. Other IOERR and BUSY variants and the
previous failed-connection truncation issue remain outside this run.

## Linux amd64 0.8.0-alpha.2

On Debian 13 amd64, libodbc2 2.3.12-2+deb13u1 reported SQL_DM_VER
03.52.0002.0003. Run the strict check with the bundled driver.

~~~bash
python3 -B cis-fork/tests/test_sqlite_errors.py --library /path/to/driver.so --unixodbc
~~~

The alpha.1 control and alpha.2 both passed all 42 direct W and 42
manager W cases. All 42 manager A cases failed the short ANSI message
field check across ODBC 2, 3 and 3.8 with both StepAPI settings. The
126 full records, full retries, rollbacks and all 18 independent
database checks agreed. The test still returns a failure and records
the A and W results on the same statement when the ANSI check fails.

For a duplicate key, SQLGetDiagRecA reported 63 message bytes. The
following SQLGetDiagField results were observed on the same handle.

| Interface and buffer | Return | Content | Reported bytes |
| --- | --- | --- | --- |
| A, NULL/0 | SQL_SUCCESS | No output | 126 |
| A, 3 bytes | SQL_SUCCESS_WITH_INFO | UNI without NUL | 63 |
| W, NULL/0 | SQL_SUCCESS | No output | 126 |
| W, 6 bytes | SQL_SUCCESS_WITH_INFO | UN followed by NUL | 126 |

In a separate instrumented test build, the manager requested 8 bytes
from SQLGetDiagFieldW for the 3-byte ANSI call. The driver returned
three UTF-16 letters and a NUL in those 8 bytes. The manager returned
only the three letters to the client. Adding an unsuffixed diagnostic
field export in that experiment did not change the result. The package
keeps the original exports and the standard W length contract.

Prefer SQLGetDiagRec for ANSI messages on this manager. The NULL/0
field length and the missing terminator are distinct from the Windows
ANSI field-length observations. No Windows exception applies here.

### Second manager on the same host

The [verified alpha.2 archive](../../CHANGELOG.md#1-linux-amd64) also ran
with the Debian amd64 libodbc2 and libodbcinst2 packages at version
2.3.11-2+deb12u1. Both were extracted privately. The Python process
loaded both libraries from that directory via LD_LIBRARY_PATH.
This tests the older manager on Debian 13 and says nothing about
running the package on an older glibc.

Both managers returned the same SQL_DM_VER. Comparing the logs by
package version confirmed identical full records, 42 missing short
field terminators, 42 ANSI length-only results in wide bytes, and
18 matching database readbacks per run. Each full regression retained
the diagnostic failure and completed the other 14 suites.

### Linux ANSI field compatibility decision

On 2026-12-24 the operator accepted the paired message field limitation
for Linux amd64. The default regression remains strict. The separate
acceptance command for the same library is

~~~bash
python3 -B cis-fork/tests/test_sqlite_errors.py --library /path/to/driver.so --unixodbc --allow-unixodbc-ansi-field
~~~

The exception applies only to ASCII statement messages through the
Linux manager A route in the seven SQLite cases, across ODBC 2, 3
and 3.8 and both StepAPI values. For a record of N bytes, both of
the following observations are required on the same statement.

- A NULL/0 message field succeeds with length 2N.
- A three-byte message field returns SQL_SUCCESS_WITH_INFO and N,
  contains exactly the first three bytes without NUL and leaves the
  following guard bytes intact.

SQLGetDiagRecA must still supply the correct SQLSTATE, native code,
length, truncated strings at capacities 1, 3 and 5 and an exact retry.
The full W record and the W fields at NULL/0, six bytes and exact fit
must match on the same handle. The full ANSI field, retry, diagnostic
lifetime, rollback, stored rows and all direct and W checks stay strict.
Every exception is logged. A mixture of conforming and deviating cases
fails the run. A fully conforming manager needs zero exceptions.
The Windows length policy remains separate.

**Evidence on Debian 13 amd64.** The verified Linux alpha.3 package
from `324fb664fc2d21ad9751cdab8ddfba398a93a80e` ran with libodbc2
and libodbcinst2 at 2.3.11-2+deb12u1, 2.3.12-2+deb13u1 and 2.3.14-2.
The first and third pairs were extracted privately. All three reported
SQL_DM_VER 03.52.0002.0003. The process library paths and package
versions distinguished the managers.

A separate disposable Unicode driver returned a fixed nine-character
message, `UNIT TEST`, without linking SQLite. Through each manager,
both SQLGetDiagField and SQLGetDiagFieldA returned 18 for NULL/0 and
the three bytes `UNI` with length 9 for a three-byte buffer. The driver
received an eight-byte W request. SQLGetDiagRec with capacity three
returned `UN` followed by NUL. With the CIS driver, separate checks
of the explicit A and unsuffixed functions reproduced both field
deviations and correct record retries in all 42 cases per manager.

| Package regression on each manager | Passed suites | ANSI message fields | Exit |
| --- | --- | --- | --- |
| Default | 14 of 15 | 42 failures in sqlite_errors | 1 |
| Explicit compatibility | 15 of 15 | 42 reported XFAILs | 0 |

All six runs matched on 126 records and 18 independent readbacks and
passed eight pyodbc configurations each. For each run the packaged
CLI checked all 68 retained database files read-only. Integrity and
foreign keys passed and file hashes stayed unchanged. All 24 offline
diagnostic policy tests passed on Debian. There was no driver change.

### unixODBC message conversion

The [unixODBC patch and comparison scripts](../tools/unixodbc/README.md)
are available for private builds. Run clients through the packaged cis-odbc launcher
to use the corrected manager. Direct client starts retain the host default.

The 42 failures are a driver manager limitation in the tested builds.
They cover seven errors, three ODBC versions and two StepAPI values.
The [ODBC field contract](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17)
requires the complete byte count excluding the terminator. A short
character buffer must still have room for the terminator.

On each of the three amd64 managers above, a SQLite-free control
driver exported SQLGetDiagField, SQLGetDiagFieldA and SQLGetDiagFieldW.
Only the W export was called. For the same statement and `UNIT TEST`
message, the control logged these pairs of requests.

| Client field request | Driver receives | Required client result |
| --- | --- | --- |
| ANSI, NULL/0 | W, NULL/0 | 9 bytes |
| W, NULL/0 | W, NULL/0 | 18 bytes |
| ANSI, 3 bytes | W, 8 bytes | `UN` and NUL |
| W, 8 bytes | W, 8 bytes | `UNI` and a wide NUL |

In the [unixODBC conversion path](https://github.com/lurcher/unixODBC/blob/master/DriverManager/SQLGetDiagField.c#L540-L575),
a length query skips conversion and returns the wide byte count.
For a three-byte destination the manager requests four wide characters
and copies three converted bytes, leaving no space for NUL. The driver
sees the same inputs as a real W client. A Linux conditional in the
driver would change correct W results. Adding ANSI exports cannot
select the route either.

**Controlled comparison with 0.9.0-alpha.2.** Each architecture used
the same packaged driver from `e6c4accf1e5eb4992e289e60e151f9b1c5cf3343`
throughout the comparison. The private unixODBC build used Debian
2.3.12-2+deb13u1 sources. The only change was in the manager's ANSI
retrieval of driver-supplied SQL_DIAG_MESSAGE_TEXT. It reads the
complete W message, converts it to the application encoding, counts
the converted bytes and reserves one byte for NUL in a positive-size
output buffer. To compare managers, select each library pair through
a process-local LD_LIBRARY_PATH and run the strict test.

~~~bash
LD_LIBRARY_PATH="$manager" python3 -B cis-fork/tests/test_sqlite_errors.py --library "$driver" --unixodbc
~~~

| Linux environment | Stock strict | Private correction, strict |
| --- | --- | --- |
| Debian 13 amd64 | 84 passed, 42 failed | 126 passed, 0 exceptions |
| Debian 13 arm64 under QEMU | 84 passed, 42 failed | 126 passed, 0 exceptions |

The unmodified source rebuild on amd64 reproduced the stock result.
All 126 underlying records matched across architectures and runs.
Both corrected builds passed additional checks of the two ANSI entry
points with ASCII, Cyrillic, Chinese and a 639-byte message. The amd64
strict package regression passed all 15 suites, including eight pyodbc
configurations. The comparison preceded integration into the Linux packages.

For the affected managers use SQLGetDiagRec or SQLGetDiagRecA for
the tested ASCII messages and retry with room for NUL. Prefer
SQLGetDiagRecW for Unicode text. Recheck new manager builds in strict
mode first. The explicit amd64 exception above stays limited to the
observed pair of deviations.

### Native Linux ARM64, 0.9.0-alpha.2

On 2026-12-24 [Actions run 51601569320, attempt 1](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51601569320)
built commit [9314317](https://github.com/Igorbunow/sqliteodbc-cis/commit/9314317d4107244bb53ca16cfb6b6b5790c48b9d)
on a GitHub-hosted ARM64 runner with Debian 13.8 in a container.
The runner reported ARM64, the kernel and Python reported aarch64,
dpkg reported arm64 and GCC targeted aarch64-linux-gnu. The native
build used bundled SQLite 3.55.0. The client used Python 3.13.5 and
pyodbc 5.2.0. See the [procedure](../../docs/BUILDING.md#native-arm64-acceptance-on-github).

**The Actions run failed.** The strict system step returned 1. Only
sqlite_errors failed in that run. The separate comparison reproduced
the same 42 paired results on the same driver. It did not replace the
strict result. The operator accepted this exact limitation for the
system manager on ARM64, following the amd64 policy above.

| Manager and mode | Suites | Strict diagnostics | Explicit exceptions |
| --- | --- | --- | --- |
| Packaged unixODBC 2.3.12-cis1, strict | 15/15 | 126/126 | 0 |
| Debian libodbc2 2.3.12-2+deb13u1, strict | 14/15 | 84/126 | 0 |
| Same Debian manager, explicit comparison | 15/15 | 84 strict cases and 42 checked deviations | 42 |

The raw three-byte ANSI fields and NULL lengths matched the comparison
in all 42 cases. All 126 record lines and 18 database readbacks matched
in all three modes and the earlier ARM64 QEMU run.
All three passes checked 19,965 normalization vectors and eight pyodbc
configurations. The control CLI verified integrity and foreign keys
on 204 database copies. This includes repeated tests of the same cases.

Each manager completed nine client launches and 17 expected refusals
with private DSNs. With the bundled choice, four clients loaded the
installed candidate manager, three loaded the installed control manager
and two used the candidate package before installation or after removal.
All nine system clients loaded the distribution library. The control
was 0.9.0-alpha.2.test.1 built from the same source. This exercises
upgrade, rollback and removal before a first stable arm64 release.

| Verified item | SHA-256 |
| --- | --- |
| Candidate SHA256SUMS | `3b212b6d5d03e382d4af0083c2c9460b5c8100e993c96808a9f1c9033f6102fd` |
| Control SHA256SUMS | `0e1ff89740c35f3ee5faf5880bd4bfc0ee732a7410870a14029c3ba2f57d0928` |
| Candidate driver | `b24927d1625f10a3957e4cad2a506ee34d7c01b200d05b0e214e472947f78cb0` |
| Candidate libodbc.so.2 | `a9fddf1e9e5a7bf1ed7ba6df506b63d8539f72791b3beec1910d72acd968a54b` |
| System libodbc.so.2 | `d66012604a7e303354e2d8a34875d259415f522088c07673f9a83845028b252f` |
| [Evidence ZIP](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51601569320/artifacts/17774626686) | `efc1bd497e94a1d62a281405ee1ef3ac85e5ae36c20aea874edb9a11878c0dc6` |

The artifact is retained for 14 days. These results concern the
native alpha.2 build. Verify later candidates against their own
manifests. Use `--manager bundled` for strict acceptance. Always run
`--manager system` strictly first. Only a separate system run may use
`--allow-unixodbc-ansi-field`. It must report either the complete known
signature or zero exceptions. Reject new or partial deviations.

### Six Linux packages for 0.10.0-alpha.1

Local checks on 2026-12-24 used bundled SQLite 3.55.0, pyodbc 5.2.0,
and the pinned SQLite 3.46.1 FTS fixture. Debian 13 used Python 3.13.5
and system unixODBC 2.3.12-2+deb13u1. The isolated Alpine roots used
Python 3.14.11, musl 1.2.6-r7 and system unixODBC 2.3.14-r1. All
six packages carry a private unixODBC 2.3.12-cis1. The x86 clients ran
on the same amd64 kernel with four-byte or eight-byte pointers.
Both AArch64 clients ran under QEMU user mode.

All packages except arm64-musl came from `c0194cb`. The initial arm64-musl
link failed because libtool passed GCC specs twice. Its replacement
from `cc2a3b6` supplies the specs once through a temporary compiler
wrapper. These are development archives with distinct source revisions.
A release requires a fresh set from one revision.

| Target | Archive SHA-256 |
| --- | --- |
| i386 | `7e9c6728feffd5df8a691c87d8f858eb9ca46493159bcfb4654460e56fa6f2f0` |
| amd64 | `a75a209e381d4a115aaf57bf7269dc716dedfcd35a7371f1db44d111580621f2` |
| arm64 | `49849a8fed3d1b298a7c655ccce98c6752872dd35d414d9cd576ca93e93f6277` |
| amd64-musl | `454e0e03b28d123157319b19ee7f8822366a1697f0997c2985e47f6a6956e31d` |
| i386-musl | `1147952ab4fb993a613fc43fe7ab47f2c3d78a55e4e07c3ee56c351d339c5173` |
| arm64-musl | `d15cfb84aaae0d05b9d2378d110e234f77019379f26fc399c8cb3dc997eb766b` |

For each extracted archive, `test_linux_package.py --regression` verified
the clean source revision, manifest, mapped manager, 86 ODBC exports,
driver and CLI on the target. Both manager selections ran all 15 suites.
The bundled mode passed 15/15 on each target, including all 126
diagnostic cases without exceptions. The strict system result on each
was 14/15. Only sqlite_errors failed. The separate
`test_sqlite_errors.py --unixodbc --allow-unixodbc-ansi-field` run
reproduced exactly 42 paired exceptions per target. Keep the strict
result visible. Check the actual library after distribution updates.

The i386 baseline exposed four test failures. SQL_ATTR_MAX_ROWS had
been supplied a value outside SQLULEN. A shared profile requested a
4 GiB mapping, over the driver's 32-bit ceiling. The corrected tests
use UINT32_MAX for that cursor attribute and check both 2147418112
bytes and the first rejected mapping size. The independent native
count harness checked the SQLLEN destination with adjacent guards
on both Debian and Alpine x86 clients at both widths.
BIGINT, 64-bit journal size limits, BLOB memory checks and all eight
pyodbc configurations remain in the suite.

Deployment checks used both managers, each in a private prefix.
Debian amd64 and arm64 upgraded from the verified 0.9.0 release and
rolled back. The other four targets used `--first` for first install,
refusals, removal and reinstallation. Upgrade and rollback for those
targets require a second build. All 12 cycles included 23 refusal
checks each. A separate comparison ran every archive through each
target's deployment helper. It accepted the six matching pairs and
refused all 30 others. Substituting a driver, CLI or manager for the
other libc on the same CPU and refreshing the manifest produced 18
additional refusals. No system installation or host DSN was used.

### Ten Linux packages for 0.10.0-alpha.2

The local development archives came from clean commit
`239b75da7903cf15819667b86e6282f65f0b7cb6` on 2026-12-24.
All ten used bundled SQLite 3.55.0, private unixODBC 2.3.12-cis1
and the same SQLite 3.46.1 FTS fixture for regression. Each
[build target](../packaging/LINUX.md) has its own CLI, driver and
manager. AMD64 and i386 processes ran on the amd64 host. Both libc
variants of ARMv7-A hard float, AArch64 and RV64GC LP64D ran under
QEMU user mode. Native acceptance for these six packages is pending.

| Target | Archive SHA-256 |
| --- | --- |
| amd64 | `681abe51188c87226b1cf13d0afa8e0fbd61345cce9f254b2984e95f5d7fb4b5` |
| amd64-musl | `ea55309ff41caa763b0bc5a7e8ce8b925efde77946aaf889694b590155ab0d03` |
| arm64 | `52df7816d20c1ae62b446fdd1f9592eea73b28a19602e3383528c182822bf811` |
| arm64-musl | `fbff5e7ca6e826fe05dab72c4bceb3a67544178b2065c45655579e9a88eec56f` |
| armhf | `44b493d660962976d1431bc43c8284f33418997f915bf72ad7c4e56d1fe890f2` |
| armhf-musl | `2b3135f604e8f72c25425b54771f9f5ce6f6e8b8a8f3934dd1dfdbd71151fd82` |
| i386 | `d0c4c1bf226c85beb1df5c968bc051921e20db6219ffa3d270b4beb6c8290b63` |
| i386-musl | `ebf254f2e126b30bf645347a3b9a290985f38e8b209556a5392dce038abea833` |
| riscv64 | `e9ec43658935904cbc7695faccb8bf46daf8c03331f39b95e09e7f24316ba054` |
| riscv64-musl | `c0c9cfbac7dc89a76a8be9de968f88376fffb9400d29acea48f2813a56fcb167` |

Each `test_linux_package.py --regression` run verified the manifest,
mapped manager, 86 exports and relocated driver and CLI. Both manager
selections ran all 15 suites. The results below use pyodbc 5.2.0
except on ARMv7, where the full run required the client fix below.

| Manager | Per target | Total | Diagnostic result per target |
| --- | --- | --- | --- |
| Bundled, strict | 15/15 | 150/150 | 126 cases passed with zero exceptions |
| System, strict | 14/15 | 140/150 | Only sqlite_errors failed, with 42 ANSI field deviations |

Debian 13 used Python 3.13.5 and system unixODBC 2.3.12-2+deb13u1.
Alpine used Python 3.14.11 and system unixODBC 2.3.14-r1. A separate
`test_sqlite_errors.py --unixodbc --allow-unixodbc-ansi-field` run
on each target matched exactly 42 known exceptions. Keep the strict
results visible and repeat the checks when the system library changes.

#### ARMv7 client alignment

With pyodbc 5.2.0 both ARMv7 bundled runs initially passed 14/15.
The client died with SIGBUS when binding mixed parameter arrays with
fast_executemany. The glibc core showed an unaligned STRD in the
client's ExecuteMulti. On each libc, using the same bundled manager,
pyodbc parent `478636223e0cfca76a0ecb8ff6fcc7e5e0a960bf` reproduced
the signal. Its [alignment fix](https://github.com/mkleehammer/pyodbc/commit/3c3d53793bbe29837b20a8008fab0b3488dcc27c)
passed all eight configurations. The client reports 5.5.0. Select it
by source revision as described in the [client instructions](../../docs/BUILDING.md#armv7-pyodbc-client).
The driver archives contain no pyodbc extension.

With the original client and `cursor.fast_executemany = False`, all
four combinations of StepAPI and DecimalTypes passed on each libc
with each manager (16/16). This checks ordinary binding only.

A separate run with the updated Linux test logger recorded the SHA-256
of the imported extension before the first database operation. Each
package passed eight configurations with each manager (160/160).
Both manager selections loaded the same client for each target.

| Fixed ARMv7 test client | Extension SHA-256 |
| --- | --- |
| armhf | `cc92df6ecb24d1d891bd9b83d74df88fa94dd86b524a785dba17055f0d0e3107` |
| armhf-musl | `ccacc7a267d44ed899113abb606f96a33e76e3481924b1579df8239efd4d1540` |

#### Package compatibility

Each target checked all ten archives. The ten matching packages passed
and the other 90 combinations were refused. On each target, switching
just the driver, CLI or manager to the other libc on the same CPU and
refreshing the manifest produced three further refusals (30 total).

All 20 `test_linux_deployment.py` cycles ran with private prefixes
and temporary DSNs, once per target with each manager. The six
existing targets used `--previous` with their alpha.1 package. All
12 cycles verified the previous version after a failed update, the
new version after activation and the previous version after rollback.
The four new targets used `--first` for eight cycles. All 20 exercised
removal and reinstallation. They verified 484 expected refusals
(12 × 23 and 8 × 26). Upgrade and rollback on ARMv7 and RISC-V
require a second distinct build for each libc.

### Linux upgrade and rollback for 0.10.0-alpha.3

On 2026-12-24 UTC the four new targets from alpha.2 received a second
independent build from `efa093262ffc07cf4d7520e06bf1f0eec5c49c8d`.
Each build used the same target root and ABI as the [alpha.2 runs](#ten-linux-packages-for-0100-alpha2).
All four CLIs matched their predecessors byte for byte. The .text
sections of each driver and bundled manager also matched. The driver
SONAME includes the new package version.

| Target | Archive SHA-256 |
| --- | --- |
| armhf | `3e2b72ba52402589f276712acfafe5262cb3200414e56d0bef3781f771a80077` |
| armhf-musl | `c6e60e7a88439af90deaa2deede5a946c27485d063f73dd03db4a7464f312349` |
| riscv64 | `6e98c59b0d85ce3926ae678f52b3bbedd435c89bb9fc1cd96388d336805da5a9` |
| riscv64-musl | `f1efb218a1fa30bfe606b8ca3181820367c75d16315becfc419712748bafb30d` |

After extraction, run `test_linux_deployment.py` on the target with
`--commit` set to the revision above, `--previous` pointing to the
corresponding extracted alpha.2 and each of `--manager bundled` and
`--manager system`. The eight QEMU user-mode runs each checked a
private installation and registered the following sequence of loaded
drivers. The original alpha.2 remained active after a rejected update.
The client then loaded alpha.3, rolled back to alpha.2, returned to
alpha.3, and checked removal and reinstallation. All 208 refusal
checks passed (26 per run). ARMv7 used the corrected pyodbc client
and RV64GC used 5.2.0. No host installation or system DSN was changed.

This focused follow-up closes the four pending upgrade cases.
The full manager regression and the other six Linux targets retain
their alpha.2 results. Native ARM and RISC-V checks remain separate.

### Native Linux acceptance for 0.10.0-alpha.4

The [native jobs](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51681253852)
built the same [candidate](https://github.com/Igorbunow/sqliteodbc-cis/commit/fd85de5fa653139b7588ea8da7ceaa5acc45d906)
as Windows. Each disposable host ran Debian 13 and Alpine 3.25 in
separate containers without QEMU. Both versions were built from clean
checkouts, with alpha.2 (`239b75d`) as the update and rollback control.
Each Alpine job consumed the pinned SQLite 3.46.1 fixture produced on
Debian and built pyodbc 5.2.0 from the checksum-verified source.

| Native target | Bundled strict | System strict | System with explicit ANSI allowance | Upgrade and rollback |
| --- | --- | --- | --- | --- |
| amd64 glibc | 15/15 | 14/15 | 15/15 | both |
| amd64 musl | 15/15 | 14/15 | 15/15 | both |
| arm64 glibc | 15/15 | 14/15 | 15/15 | both |
| arm64 musl | 15/15 | 14/15 | 15/15 | both |

The private manager passed all 126 diagnostic cases on every target.
The system managers (Debian 2.3.12-2+deb13u1 and Alpine 2.3.14-r1)
failed only the strict `sqlite_errors` suite. Each separate
`--allow-unixodbc-ansi-field` run measured exactly 42 known differences.
The job emits a warning and retains the strict result. It accepts no
other failed suite or partial count. A system that passes strictly
does not need the allowance. The private manager never uses it.

Each of eight deployment runs covered a clean install, a failed
update, upgrade, rollback, refusal checks, removal and reinstallation.
These results cover four of the ten Linux builds. They add no native
qualification for i386, ARMv7 or RV64GC.

The [workflow](../../.github/workflows/linux-platform-acceptance.yml)
runs on an approved push touching that file on development/0.10.0
with `[linux-check]` in the head message. Review both commit pins and
expected package versions before changing them. All test data stays
on the disposable runners. See the [local commands](../../docs/BUILDING.md#linux-amd64-test-build)
for selecting a manager outside Actions.

### Linux i386 ARMv7 and RISC-V64 for 0.10.0-alpha.4

On 2026-12-24 and 25 UTC the remaining six local packages from
`fd85de5fa653139b7588ea8da7ceaa5acc45d906` ran against both managers.
All contain bundled SQLite 3.55.0. The i386 tests used 32-bit processes
on an amd64 kernel. ARMv7-A hard float and RV64GC LP64D used QEMU
user mode. Native ARMv7 and RISC-V hardware and a 32-bit x86 kernel
remain untested. For the other four packages see the
[native runs](#native-linux-acceptance-for-0100-alpha4).

| Target | Bundled strict | System strict | Local archive SHA-256 |
| --- | --- | --- | --- |
| i386 | 15/15 | 14/15 | `80fd04de7962a573fbf53da60a7080bfb7ec12073a7f881aabc6ea9433d1484c` |
| i386-musl | 15/15 | 14/15 | `f1255d1ae8f363c5ce363a2f46225adaeab8b3bff8b35efeaac618f10b224dcd` |
| armhf | 15/15 | 14/15 | `36fca0ab0ece7eb32eee43a2ce2fbebd7893373256797ab9e6cf9e2f42c0f66c` |
| armhf-musl | 15/15 | 14/15 | `00c4f9eaf170862e267d0019889aae7af72342718e2e0ec0fb48a11ac9ad4010` |
| riscv64 | 15/15 | 14/15 | `3227cfeab8cb75fd7669be90e5873862c438ea5b0036ef3b56b8a9b5b3fa7457` |
| riscv64-musl | 15/15 | 14/15 | `2eb570d3bf6ae98df6a03c311afc597f4e45488ab7ae1a44c0e724ad58851c8a` |

For each extracted package run [test_linux_package.py](test_linux_package.py)
with `--commit` set to the full revision above, `--regression`,
`--fixture` pointing to the SQLite 3.46.1 FTS database and
`--manager bundled` or `--manager system`. Both runs checked the loaded
manager, 86 exports, FTS3/4 fixture integrity, 19,965 NFC/NFD vectors
in each of six modes, incremental BLOB reads and writes and all eight
pyodbc configurations. Independent SQLite reads and integrity checks
passed for all 96 client configurations.

Each bundled run passed all 126 diagnostics without exceptions. Each
strict system run failed only `sqlite_errors`. Only that suite was
repeated with `test_sqlite_errors.py --library <driver> --unixodbc
--allow-unixodbc-ansi-field`. The detailed logs showed the same 42
ANSI SQLGetDiagField deviations on all six targets across ODBC 2, 3
and 3.8 and both StepAPI settings. The strict failures remain visible.

ARMv7 used the [fixed pyodbc revision](../../docs/BUILDING.md#armv7-pyodbc-client)
`3c3d53793bbe29837b20a8008fab0b3488dcc27c` for array binding. With
pyodbc 5.2.0 and `fast_executemany=False` all 16 additional ARMv7
cases passed across both libc and manager choices. The other targets
used 5.2.0 for the entire suite.

All 12 private [deployment runs](test_linux_deployment.py) used the
matching [alpha.2 package](#ten-linux-packages-for-0100-alpha2) as
`--previous` with the same commit and manager options as regression.
Clients verified that a failed update kept alpha.2 active, loaded
alpha.4 after upgrade, returned to alpha.2 after rollback and loaded
alpha.4 again. Removal and reinstallation passed. All 300 refusal
checks passed, 23 per i386 run and 26 per ARMv7 or RV64GC run.

Separately, the package verifier in each of the six environments
accepted its own package and rejected the other five. Replacing just
the driver, CLI or private manager with the opposite libc build of
the same architecture was rejected in all 18 cases even after the
checksums were updated. No system installation or DSN was changed.

### Complete package check for 0.10.0-alpha.4

On 2026-12-25 UTC the [development workflow](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51696941041)
built `0.10.0-alpha.4.test.51696941041.1` from
`4145cc6995837d02e84cd7bfed00800f4fdd56cb` with bundled SQLite 3.55.0.
This was a test dispatch. The draft job was skipped. Artifacts had a
one-day retention period.

| Linux builds | GitHub checks before packing |
| --- | --- |
| amd64 and arm64, glibc and musl | Native strict bundled regression on all four builds |
| i386 with musl | Strict bundled regression in 32-bit Alpine on an amd64 host |
| i386 with glibc | Debian multilib, target isql and CLI |
| Experimental ARMv7 and RV64GC, both libc variants | Cross-built, target isql and CLI under QEMU user mode |

Each strict run passed all 15 suites with zero diagnostic allowances.
The five isql checks used the packaged manager, wrote and retrieved
9007199254740993 and verified the value and database integrity with
the target CLI. Packaging verified both manifests against the receipt
from each CPU job. The extracted amd64 glibc archive passed the strict
bundled suite again. The [Windows payload](WINDOWS-ACCEPTANCE.md#development-package-check-for-alpha4)
passed the static package checks.

After download, each of the 14 files passed GitHub CLI attestation
verification against the packaging workflow, source branch and exact
commit with `--deny-self-hosted-runners`. Each verified statement
listed the same 14 names and digests for attempt 1. The downloaded
artifact digest, outer manifest, inner manifests, SQLite source hashes,
30 Linux ELF identities and the packaged unixODBC sources and patch
matched. The versioned asset list is independent of the download.

| Item | SHA-256 |
| --- | --- |
| Actions artifact 17813472113 | `c1bb4c19fe34d57c9c72fd033cf22e4a8d1904a5f2dd1ac27fa64ad792c2e050` |
| SHA256SUMS | `1ca9cfcda5a114bbaa12174d9e112577ad0a60e502c4aae47ffafb8beb9dfed6` |

The archived test used source `4145cc6995837d02e84cd7bfed00800f4fdd56cb`
and build `0.10.0-alpha.4.test.51696941041.1`. For a new test run use the
verified run receipt to set `CIS_BUILD_VERSION`, `commit` and `run_id`.
Set `assets` to the directory containing the downloaded files and
`new_directory` to a new extraction path outside it. Use the matching checkout.

~~~bash
tool=cis-fork/packaging/release-assets.py
python3 -B "$tool" list --version "$CIS_BUILD_VERSION"
python3 -B "$tool" verify "$assets" --version "$CIS_BUILD_VERSION" --commit "$commit" \
  --mode test --run "$run_id" --extract "$new_directory"
~~~

For each extracted Linux archive, run `test_linux_package.py` with
`--commit` and each of `--manager bundled` and `--manager system` in
the matching userspace. All 20 local relocation checks passed. These
checked 86 exports, mapped manager, named DSNs, BIGINT, Unicode,
read-only access, commit and rollback. The local host ran amd64 and
i386 processes and used QEMU for the other CPUs. The full strict
results and the separate system diagnostic exceptions for the earlier
[local trials](#linux-i386-armv7-and-risc-v64-for-0100-alpha4) remain
recorded separately.

### Complete package check for 0.10.0-rc.1

On 2026-12-25 UTC [Actions run 51699129970](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51699129970)
built `0.10.0-rc.1.test.51699129970.1` from
`70afec5aab868caa324e846528ceac121b5faaae`. The test dispatch used
bundled SQLite 3.55.0 and one-day retention. The draft job was skipped.

Native amd64 and arm64 jobs passed strict bundled regression with
both glibc and musl. The i386 musl job passed strict regression in
32-bit userspace on amd64. The i386 glibc job and the four experimental
ARMv7 and RV64GC jobs checked ODBC BIGINT and CLI readback, using QEMU
for ARMv7 and RV64GC. The combined job verified the unsigned Windows
package and all 14 assets.

| Download | SHA-256 |
| --- | --- |
| Actions artifact 17815131318 | `dd2d6212662d63fd09503ac3cf3ba080e61099ec7b1c57aed662f1145aaf65ef` |
| SHA256SUMS | `14954f1cce0b5505f6dd41f5d6008c12198139d28ba08f7b5f064e86acc650a6` |
| Test installer | `6015f16cd53f8ac40df533367184bb0bc93b0987bdae4c2e506a36f355bd6836` |

After download, [release-assets.py](../packaging/release-assets.py)
`verify` passed with the version and commit above and
`--mode test --run 51699129970`. The exact names, all manifests, the
installer in the ZIP, the 30 ELF identities, bundled sources and
patch matched. Each of 14 GitHub CLI attestation checks required
the packaging workflow, development/0.10.0, the exact source digest
and GitHub-hosted runners. All statements identified this run and
the same 14 files and SHA-256 digests.

All 20 [relocation checks](test_linux_package.py) passed with each
archive under both managers. These covered 86 exports, manager
selection, DSNs, BIGINT, Unicode, read-only access and transactions.
Local tests used an amd64 kernel and QEMU for arm64, ARMv7 and RV64GC.
See the [local Windows package](WINDOWS-ACCEPTANCE.md#windows-0100-rc1)
for the separate laptop inputs.

### Local Linux acceptance for 0.10.0-rc.1

On 2026-12-25 UTC all ten local packages used bundled SQLite 3.55.0
from `70afec5aab868caa324e846528ceac121b5faaae`. Each archive and its
manifest matched the extracted files, including the CPU, ELF class,
float ABI where applicable and libc of the driver, CLI and private
manager. These are local artifacts. The [Actions build](#complete-package-check-for-0100-rc1)
has its own version and digests.

| Target | Bundled strict | System strict | Local archive SHA-256 |
| --- | --- | --- | --- |
| amd64 | 15/15 | 14/15 | `3701ef119c503d1c65e22647b6fd20a9ac0477ebd4ca5e0a179eee9a06e5cbcd` |
| amd64-musl | 15/15 | 14/15 | `e851f79478b415a58bbb9d6fe928c9f476e7d6763741da92b90cc8ff63b34beb` |
| i386 | 15/15 | 14/15 | `3efc432c55210a104a6ca160755a4874c461842725b3eab91a289a1f14031641` |
| i386-musl | 15/15 | 14/15 | `5abe689f66ba3116b470d825c36c4fc84c6ce84b450ee4f2d7538aac52a08ef4` |
| arm64 | 15/15 | 14/15 | `837bd631254435a87bcddf8264fcd5848673a39e1d26b0b60b2bd2e98c037e2d` |
| arm64-musl | 15/15 | 14/15 | `034dcac47823f91deeb9da1d2efe52b803ce38ef0a4e02d1f85e6d783ad3f4dc` |
| armhf | 15/15 | 14/15 | `509d2946e036155a9555510caeb61d6c151a4d157622c4898942f3c5d1a5e168` |
| armhf-musl | 15/15 | 14/15 | `fe5a0524c4f934bc5d18cb54371df90e4288a5b5ef1472ffa698f2f1b820e25e` |
| riscv64 | 15/15 | 14/15 | `44b083c21c427f12d3e263e85f0a0a6c469ea8a9bf47e19fa8cd404819e49365` |
| riscv64-musl | 15/15 | 14/15 | `351435f3e222a3783b7c43f9c2928ea0f2e714096b792a06b069aa50323e624d` |

The amd64 host ran native amd64 and 32-bit i386 processes. Local
arm64, ARMv7-A hard float and RV64GC LP64D runs used QEMU user mode.
The two ARMv7 and two RV64GC packages remain experimental pending
native qualification. A native i386 kernel remains untested.

The candidate was `70afec5aab868caa324e846528ceac121b5faaae` and its
baseline was `fd85de5fa653139b7588ea8da7ceaa5acc45d906`. Use the
[package environment](README.md#test-selection) for a new run. Set
`previous` to an earlier compatible package for the same architecture and
libc, and `fixture` to the SQLite 3.46.1 FTS fixture. For this manager
comparison run separately with `manager=bundled` and `manager=system`
using matching Python and [client](../../docs/BUILDING.md#armv7-pyodbc-client).

~~~bash
python3 -B cis-fork/tests/test_linux_package.py "$package" --commit "$commit" \
  --regression --fixture "$fixture" --manager "$manager"
python3 -B cis-fork/tests/test_linux_deployment.py "$package" --commit "$commit" \
  --manager "$manager" --previous "$previous"
~~~

Every bundled run passed all 126 diagnostic cases without exceptions.
Each strict system run failed only `sqlite_errors`. For those failures
only, repeat that suite against the system manager and retain the
strict failure. The other 14 suites are not rerun by this command.

~~~bash
python3 -B cis-fork/tests/test_sqlite_errors.py \
  --library "$package/sqlite3odbc-cis-${version}.so" \
  --unixodbc --allow-unixodbc-ansi-field
~~~

Each repeat checked 126 cases. The same 42 ANSI SQLGetDiagField
differences appeared on every target. All 290 detailed logs across
the strict and diagnostic runs were checked. All 20 strict runs
verified 86 exports, the loaded manager, the unchanged FTS fixture,
19,965 normalization vectors per mode in six modes, incremental BLOB
reads and writes, and eight pyodbc configurations. Independent SQLite
reads and integrity checks passed for the 160 client configurations.

ARMv7 used the [pyodbc alignment fix](../../docs/BUILDING.md#armv7-pyodbc-client)
for array binding. With pyodbc 5.2.0 and `fast_executemany=False`
all 16 additional ARMv7 configurations passed with independent reads.

All 20 private deployment runs verified installation, a failed
update with alpha.4 still active, the RC1 upgrade, rollback to alpha.4,
removal and reinstallation. All 484 expected rejections passed.
Separately, each target accepted its own package and rejected the
other nine. All 30 attempts to mix the two libc builds by exchanging
the driver, CLI or manager were rejected even with updated checksums.
No system driver manager was replaced.

## 0.11.0-alpha.1 multi-file profiles on Linux

Local packages from `3f5712d` used bundled SQLite 3.55.0 and the private
unixODBC 2.3.12-cis1 manager. All ten archives matched their package
directories, source revision and checksums. The i386 configure probe
could not execute under the restricted build environment. Running the
same build under the host's 32-bit compatibility support succeeded.
No driver or manager was installed.

| Linux target | glibc | musl |
| --- | --- | --- |
| amd64 | 15/15 strict, 34 s | Express, 3 s |
| i386 | 15/15 strict, 36 s | Express, 2 s |
| arm64 | Express, 45 s | Express, 20 s |
| armhf | Express, 32 s | Express, 18 s |
| riscv64 | Express, 36 s | Express, 18 s |

Times cover checks on already built packages. ARM and RISC-V used QEMU.
ARMv7 and RV64GC remain experimental. The glibc x86 runs covered
pyodbc, the pinned 3.46.1 fixture and 126 diagnostics each with zero
ANSI exceptions. The system manager was outside the test plan.

The [multi-file checks](test_linux_multifile.py) run through
[test_linux_package.py](test_linux_package.py). Each target passed
SQLConnect and SQLDriverConnect through the direct Unicode driver
and both manager interfaces. Checks covered all four combinations
of main and attached RO/RW, a global read-only DSN, qualified joins,
rollback, a committed update with a read-only main, fixed attachment
lists, query_only, replay and file integrity.

Both full runs additionally covered pre-connect and connection-string
restrictions, three files, all ten attachment slots, rejected reset,
disabled mode and reuse after errors. Each of the six paths rejected
19 invalid profiles including hard links, symlinks, unavailable RW
access, duplicate names, invalid files and a failure on the last
attachment. The missing file stayed absent. Separate amd64 checks
instrumented the driver with address and undefined behavior sanitizers.
The Python host run excluded leak detection.

~~~bash
python3 -B cis-fork/tests/test_linux_package.py "$package" \
  --commit "$commit" --manager bundled --regression --fixture "$legacy"
timeout -k 2s 58s python3 -B cis-fork/tests/test_linux_package.py \
  "$package" --commit "$commit" --manager bundled
~~~

Use the first command on glibc amd64 and i386 and the second on the
other eight targets with their matching Python interpreter.

## 0.11.0-alpha.2 multi-file catalogs on Linux

All ten local packages from `4ee35c7` passed with bundled SQLite 3.55.0
and the private unixODBC 2.3.12-cis1 manager. Archive contents, source
revision and package checksums matched. Run `test_linux_package.py`
with `--manager bundled` and the package commit. The two full runs
also used `--regression --fixture` with the unchanged 3.46.1 database.
Both passed pyodbc and all 126 diagnostics with zero ANSI exceptions.
The system manager was outside this run.

| Linux target | glibc | musl |
| --- | --- | --- |
| amd64 | 15/15 strict, 26 s | Express, 3 s |
| i386 | 15/15 strict, 39 s | Express, 2 s |
| arm64 | Express, 43 s | Express, 20 s |
| armhf | Express, 32 s | Express, 22 s |
| riscv64 | Express, 37 s | Express, 18 s |

The express limit was 58 seconds per built package. ARM and RISC-V
used QEMU. ARMv7 and RV64GC remain experimental. The shared
[catalog checks](test_virtual_catalog.py) covered SQLConnect and
SQLDriverConnect with direct Unicode, manager Unicode and manager
ANSI calls. The short checks resolve three Parts tables and five
columns by catalog. The full runs add a TEMP view, ordering, row
limits, schema and catalog filters, quoted identifiers, generated
columns, shadow collisions, primary keys, indexes and privileges.

The original alpha.1 failed the new SQL_CATALOG_NAME assertion.
A development build on amd64 passed the multi-file test with
ASan and UBSan on the driver (leak detection disabled). A separate
package check covered ODBC 2 and 3, escaped underscores, a 62-byte
alias, repeated key names, cross-catalog foreign key filters and
mixed RO/RW privileges in all three interfaces.

## 0.11.0-alpha.3 managed views on Linux

All ten local archives were built from the signed commit `d0b21dc`
using bundled SQLite 3.55.0 and the private unixODBC 2.3.12-cis1
manager. The tar entries matched the verified package files. Use
`test_linux_package.py "$package" --manager bundled --commit "$commit"`
on each relocated package. Add `--regression --fixture "$legacy"` on
glibc amd64 and i386 with the existing SQLite 3.46.1 fixture. Both
passed all 15 suites and pyodbc, including 126 diagnostic cases per
architecture with zero exceptions. No system driver manager run.

| Linux target | glibc | musl |
| --- | --- | --- |
| amd64 | 15/15 strict, 35 s | Express, 3 s |
| i386 | 15/15 strict, 34 s | Express, 3 s |
| arm64 | Express, 31 s | Express, 22 s |
| armhf | Express, 26 s | Express, 20 s |
| riscv64 | Express, 30 s | Express, 19 s |

The express budget was 60 seconds per package. ARM and RISC-V ran
in QEMU. ARMv7 and RV64GC remain experimental. The express test
covers a flat view on direct SQLConnectW. The full tests exercise
direct Unicode, manager Unicode and manager ANSI with SQLConnect
and SQLDriverConnect, regular and flat listings, StepAPI, aliasing,
prepared projections and write refusals. Each route rejected 34 bad
file or view profiles. The same multi-file suite passed on a development
amd64 driver with ASan and UBSan, leak detection off.

On alpha.2, an expression cast to BIGINT could describe as INT or
WVARCHAR depending on the API and data. The [shared checks](test_virtual_catalog.py)
now require BIGINT in SQLColumns, SQLDescribeCol and the implementation
row descriptor for configured columns, including empty results, NULL
and 9007199254740993. A separate amd64 probe exercised ten views
over main and ten attachments with ReadOnly=1, spaces in names and
Cyrillic output. Both listing modes passed on each of the six routes.
All eleven source file digests matched after attempted writes.

**External DSN edits.** On Debian 13 with libodbcinst2
2.3.12-2+deb13u1 an immediate reconnect in one process still used
the previous ViewsOnly value after an external file edit. A separate
SQLGetPrivateProfileString call observed the new value after 21 seconds.
The 20-second process cache in odbcinst/SQLGetPrivateProfileString.c
is independent of the bundled libodbc. A repeat allowing the cache
to expire passed all twelve mode and route combinations. Restart the
client or allow the cache to expire before reconnecting after an edit.

## 0.11.0-alpha.4 table grants on Linux

The ten local archives at `edc1eeb` use bundled SQLite 3.55.0 and
unixODBC 2.3.12-cis1. Each tar entry matched the verified package
contents and modes. Use `test_linux_package.py "$package" --manager bundled --commit "$commit"`
and add `--regression --fixture "$legacy"` on glibc amd64 and i386.
Both strict runs passed all 15 suites including pyodbc and 126 error
cases each with zero exceptions. The remaining targets used the
60-second express profile. ARM and RISC-V ran under QEMU. System
libodbc was outside this run.

| Linux target | glibc | musl |
| --- | --- | --- |
| amd64 | 15/15 strict, 41 s | Express, 2 s |
| i386 | 15/15 strict, 37 s | Express, 2 s |
| arm64 | Express, 35 s | Express, 20 s |
| armhf | Express, 25 s | Express, 19 s |
| riscv64 | Express, 29 s | Express, 19 s |

The short Access check reads a permitted cross-file view and rejects
a namesake in another catalog, a view without a grant, a trigger write,
a prepared DELETE and an UPDATE on a read-only attachment. Full runs
cover both connect functions with direct wide and manager ANSI and
wide calls. They also check flat listings, filtered privileges and
keys, BLOB transfers, cursor deletes, rollback, malformed profiles,
UnicodeSearch, reconnect and a prepared view query after replacing
its source with an ungranted table on a second SQLite connection.

A separate six-route test on each x86 package with glibc exercised
64 Cyrillic table names, DSN ReadOnly with a writable grant and a
trigger copying NEW.id. SQLite requested SELECT on the original
table as well as INSERT on both targets. With those grants the
trigger succeeded, and withholding the log grant failed the insert.
All test data was disposable. The amd64 driver also passed the
multi-file suite under ASan and UBSan with leak detection disabled
in the Python host. On Debian, allow the profile cache described
above to expire or restart the client after external edits.

## 0.11.0-alpha.5 column grants on Linux

The ten local archives at `2a1dba8` use bundled SQLite 3.55.0 and
unixODBC 2.3.12-cis1. Each tar entry matched the verified package
contents and modes. Use `test_linux_package.py "$package" --manager bundled --commit "$commit"`
and add `--regression --fixture "$legacy"` on glibc amd64 and i386.
Both strict runs passed all 15 suites including pyodbc and 126 error
cases each with zero exceptions. The remaining targets used the
60-second express profile. ARM and RISC-V ran under QEMU. System
libodbc was outside this run.

| Linux target | glibc | musl |
| --- | --- | --- |
| amd64 | 15/15 strict, 42 s | Express, 3 s |
| i386 | 15/15 strict, 42 s | Express, 4 s |
| arm64 | Express, 30 s | Express, 23 s |
| armhf | Express, 32 s | Express, 24 s |
| riscv64 | Express, 31 s | Express, 21 s |

The short Access test covers table grants and restricted Items
columns. It checks COUNT(*), a permitted projection, a rejected
wildcard, a filter on cost, an unauthorized title change and a
price change in a transaction that rolls back. Full runs use both
connect functions through direct wide and manager ANSI and wide
calls. They check explicit lists, quoted names, partial view grants,
expressions, keys, column privileges, updatability, BLOB transfers,
malformed profiles, reconnects and retained table grants.

A separate glibc amd64 check used the same three DSN formats with
the alpha.4 and alpha.5 packages on all six routes. With one new
field added to Items, both drivers read that field under the
original table grant. Alpha.4 rejected both AccessControl=2 profiles
with 08001. Alpha.5 allowed the field with an explicit star and
denied it with an id,title list. The restricted profile still
allowed COUNT(*).

An initial build stopped with SIGTERM before packaging. The repeat
used eight parallel Linux targets. The amd64 driver and Unicode
code also passed the multi-file test under ASan and UBSan with
leak detection disabled in the Python host.

## 0.11.0-alpha.6 online snapshots on Linux

The ten local archives at `0767402` use bundled SQLite 3.55.0 and
unixODBC 2.3.12-cis1. Each tar entry matched the verified package
contents and modes. Use `test_linux_package.py "$package" --manager bundled --commit "$commit"`
and add `--regression --fixture "$legacy"` on glibc amd64 and i386.
Both strict runs passed all 15 suites including pyodbc and 126 error
cases each with zero exceptions. The remaining targets used the
60-second express profile. ARM and RISC-V ran under QEMU. System
libodbc was outside this run.

| Linux target | glibc | musl |
| --- | --- | --- |
| amd64 | 15/15 strict, 41 s | Express, 3 s |
| i386 | 15/15 strict, 45 s | Express, 3 s |
| arm64 | Express, 38 s | Express, 28 s |
| armhf | Express, 32 s | Express, 28 s |
| riscv64 | Express, 41 s | Express, 28 s |

All ten runs used the packaged cis-snapshot to copy two databases
with a write in progress. Each included the committed WAL record
9007199254740993 and excluded the uncommitted update. A second set
reflected the commit. The test checked independent SHA3-256 hashes,
DELETE journal mode, a join, open readers and pointer rollback.
The two full runs also checked busy timeout and retry, cancellation,
invalid and duplicate inputs, incomplete copies, stale sidecars,
changed content and refusal to overwrite a pending pointer.

On glibc amd64 a separate run used 8192-byte pages and a 6 MiB BLOB.
A concurrent writer committed 980 transactions. Four copies contained
47, 260, 443 and 625 rows. Each tally matched the row count. Two readers
checked 839 pointer reads against the referenced manifest hashes.
A competing publication failed while the lock was held. An eleven-file
set passed creation and verification.

The planned laptop profile was also exercised with the packaged amd64
driver, utility and bundled manager. A temporary INI stood in for the
Windows registry. Both files denied UPDATE on six routes and the
join returned 22. When restoring the original catalogs in an earlier
probe with the alpha.5 driver, a two-second pause left the process
reading its cached profile. Allowing 22 seconds passed on both builds.
Restart the client or allow for the unixODBC profile cache after editing
a DSN. The published files themselves do not refresh a DSN.

A private deployment with test_linux_deployment.py --manager bundled
--previous set to alpha.5 passed upgrade, failed update, rollback,
removal and reinstall. A separate build of the tool code passed the
full snapshot test under ASan, UBSan and leak detection. LeakSanitizer
could not run under sandbox tracing, so this test ran outside that
sandbox with temporary data.

### Alpha.6 Windows snapshots on Linux

On 2026-12-25 the glibc amd64 tools from `0767402` read a copy of the
[Windows laptop set](WINDOWS-ACCEPTANCE.md#windows-0110-alpha6-laptop-acceptance).
Both `cis-snapshot verify ROOT cad` and `cis-snapshot current ROOT`
passed. Independent SHA3-256 checks matched CURRENT to MANIFEST
(`a268fc40c4fa08c269bc6b65768107942bdffa4697af90403d0b5fc36a6749c3`)
and the manifest to both files. The images used DELETE journaling.
Parts.price 11 and Stock.qty 2 joined to 22.

A one-off check resolved CURRENT once and wrote four named profiles
to a temporary INI before opening any connections. Each used
ReadOnly=1 and the same db-main.db, with db-inv.db configured as inv.
The profiles retained the two [test views](test_virtual_catalog.py)
and ViewsOnly=1 even with MultiFile off. For restricted profiles use
AccessControl=2 with the SELECT lists below and grant UPDATE on
Parts.price and, when attached, Stock.qty.

| MultiFile | AccessControl | Expected result on each route |
| --- | --- | --- |
| 0 | 0 | Main only. Read price and id. |
| 0 | 2 | Allow price only. SQLColumns lists price and reading id fails with 42501. |
| 1 | 0 | List PriceBook and Inventory. Inventory returns 2. |
| 1 | 2 | Allow Parts.id and price, Stock.id and qty, and all of PriceBook. Only PriceBook appears. Reading Inventory fails with 42501. |

All 24 connections passed with SQLConnect and SQLDriverConnect across
direct Unicode and bundled manager Unicode and ANSI. Each connected
file rejected a zero-row UPDATE with 25006. Both multi-file profiles
passed the managed view checks for empty results, NULL, exact BIGINT
9007199254740993 and matching column, result and descriptor types.
The file list and hashes were unchanged afterwards.

The separate [full multi-file regression](test_linux_multifile.py)
ran again on disposable writable fixtures using the same package
and bundled manager. All six routes passed table and column grants,
four file access pairs, namesakes and 34 invalid profiles per route.
All ten local Linux archive hashes still matched the alpha.6 record.

## 0.11.0-rc.1 Linux packages

All ten archives from signed commit `c23af91` passed content and
mode comparisons against the local package directories. Each used
bundled SQLite 3.55.0 and unixODBC 2.3.12-cis1. Run
`test_linux_package.py "$package" --commit "$commit" --manager bundled`
and add `--regression --fixture "$legacy"` for the two full runs.
The system manager was outside the agreed matrix.

| Target | glibc | musl |
| --- | --- | --- |
| amd64 | Strict 15/15, 80 s | Express, 7 s |
| i386 | Strict 15/15, 55 s | Express, 7 s |
| arm64 | Express, 46 s on retry | Express, 53 s |
| armhf | Express, 54 s | Express, 55 s |
| riscv64 | Express, 56 s | Express, 37 s |

Both full runs passed pyodbc, six grant routes and 126 diagnostics
with zero ANSI exceptions. ARM and RISC-V ran under QEMU. The initial
glibc arm64 run stopped at the 60-second limit under parallel load.
The same package passed separately with the same timeout. The build
host sandbox blocked 32-bit execution and Alpine namespace setup.
Rebuilding glibc i386 and both x86 musl targets outside that sandbox
succeeded. ARMv7 and RISC-V64 remain experimental.

On glibc amd64, RC1 verified the Windows alpha.6 `cad` snapshot and
repeated the [24 opens](#alpha6-windows-snapshots-on-linux) on the
same set. All passed and every file retained its original hash.

## 0.12.0 bundled unixODBC cis2

Local Linux test packages `0.12.0-test.1` used signed commit `ee78aa2`,
bundled SQLite 3.55.0 and unixODBC 2.3.12-cis2. The manager is private
to the client process. No system libraries were replaced.

### Reproducing the failure

On Debian 13 amd64 in C.UTF-8, the 0.11.0 package failed the
[ANSI probe](../unicode/INTERNATIONAL.md#linux-ansi-findings) on three
SQL literals and two completed connection strings. A UTF-16 trial with
the same driver restored the literals and paths. It still reported
320 and 323 for outputs of 329 and 334 UTF-8 bytes. With cis2 both
lengths matched exactly. A fresh process using the distribution manager
and the same 0.12.0 driver reproduced all five original failures.

### Package checks

Run from the source checkout with a target Python and `LC_ALL=C.UTF-8`.
Set `package` to the extracted directory and `commit` to the full source
revision. For the two strict runs append `--regression --fixture "$legacy"`
with the legacy FTS fixture.

~~~sh
python3 -B cis-fork/tests/test_linux_package.py "$package" --commit "$commit" --manager bundled
~~~

| Target | glibc | musl |
| --- | --- | --- |
| amd64 | Strict 15/15 | Express |
| i386 | Strict 15/15 | Express |
| arm64 | Express | Express |
| armhf | Express | Express |
| riscv64 | Express | Express |

ARM and RISC-V ran under QEMU. The first glibc arm64 run stopped on
𠀀. In the minimal cross sysroot, iconv_open returned EINVAL for both
UTF-16LE directions and accepted UCS-2LE. Adding the target Debian
libc6 gconv directory to GCONV_PATH cleared the failure with the same
manager SHA-256. The glibc armhf and riscv64 runs used their respective
target modules. See the [runtime check](../unicode/INTERNATIONAL.md#minimal-glibc-environments).
The x86 runs used native execution, including 32-bit support outside
the build sandbox. Alpine tests used isolated root filesystems.

For all ten packages, the manifests, source revision, SQLite version
and manager revision matched. The source archives contained the verified
Debian inputs, both patches and the matching private build files.

Every bundled run includes the UTF-8 probe with invalid input (22018),
statement reuse, explicit byte lengths, length-only output and truncation
(01004) inside two-, three- and four-byte characters. Both strict runs
passed pyodbc and 126 diagnostic cases with zero ANSI exceptions.

### Additional glibc amd64 checks

- `test_international.py --linux "$package"` passed six routes with
  52 samples and 26 comparison pairs per route. The separate
  `--ansi-probe` passed in C.UTF-8 and ru_RU.utf8.
- A local DSN-less check opened a mixed-script path with SQL_NTS and
  explicit input length. All 51 NUL-free SQLExecDirectA literals matched
  byte for byte. The main suite tests embedded NUL through bound data.
- `test_linux_deployment.py "$package" --manager bundled --commit "$commit" --previous "$previous"`
  passed private installation, simulated failures, upgrade from 0.11.0
  (cis1), rollback, removal and reinstallation.

These checks cover ordinary connections in UTF-8 locales. Pool hits,
FILEDSN, SAVEFILE and legacy codesets remain outside the correction.

## 0.12.0 bundled unixODBC cis3

Local Linux packages `0.12.0-test.3` use signed source `edb1964` and
bundled SQLite 3.55.0. No system manager or driver registration changed.
The [connection tests](test_unixodbc_connections.py) use disposable
profiles, synthetic databases and a separate process with pooling enabled.

### What the controls showed

With cis2 on glibc amd64, SQLDriverConnectW failed to load a FILEDSN
and reported success without writing SAVEFILE. A W pool hit returned
the nine-unit input instead of the 303-unit completed string. The
previous client's TEMP table was still present. On the first A lease
even ASCII SQL failed. In EUC-JP a 296-byte completed string was
reported as 294. A CP1251 client also failed to find a Cyrillic DSN.

A separate access-mode test caught an additional issue in the
intermediate `60c3b99` build. A client that requested read-only access
could receive an idle read/write connection. In `edb1964` a handle with
explicit pre-connect attributes goes through ordinary driver setup.
The regression checks both SQLConnect and SQLDriverConnect, switching
between read-only, read/write and default access.

### Reproduction

Use the test scripts from the source commit with an interpreter of
the target ABI. Set `package` to the unpacked package and `commit` to
the full source revision. For strict checks add
`--regression --fixture "$legacy"` with a legacy FTS database.

~~~sh
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_linux_package.py "$package" --manager bundled --commit "$commit"
~~~

Each run checks A and W on ODBC 3 and 3.8. For a reusable file database
the driver trace must show one DBC open, two successful resets and
a live connection check. Reset opens a fresh SQLite session. TEMP
objects and attached databases must not cross clients. The memory
database refuses reset and requires a new DBC. An open transaction
must return 25000 and remain available for rollback.

The file tests read back a saved DSN even when the output buffer only
holds a terminator. They check length-only calls, multibyte prefixes,
file changes, explicit overrides, a named DSN reference, omitted password
and control fields, missing inputs, failed saves and failed connections.
See the [runtime contracts](../packaging/LINUX.md#character-sets-pooling-and-file-dsns).

### Linux acceptance results

| Architecture | glibc | musl |
| --- | --- | --- |
| amd64 | Strict 15/15 | Express |
| i386 | Strict 15/15 | Express |
| arm64 | Express | Express |
| armhf | Express | Express |
| riscv64 | Express | Express |

All ten packages passed UTF-8 and the four connection combinations.
Both strict runs passed pyodbc and all 126 diagnostic cases with zero
ANSI exceptions. The x86 programs ran natively. ARM and RISC-V programs
ran under QEMU, with target libc6 gconv modules for glibc. The musl
checks used isolated Alpine roots. All express runs passed within 58 s.
Package manifests, build revisions, manager hashes and the contents
of the source archives were verified for all ten targets.

Additional glibc amd64 runs used the following commands with
`LC_ALL=C.UTF-8` and the matching pyodbc client for deployment checks.

~~~sh
python3 -B cis-fork/tests/test_unixodbc_connections.py --linux "$package" --legacy
python3 -B cis-fork/tests/test_international.py --linux "$package"
python3 -B cis-fork/tests/test_international.py --linux "$package" --ansi-probe
python3 -B cis-fork/tests/test_linux_deployment.py "$package" --manager bundled --commit "$commit" --previous "$previous"
~~~

The nine legacy locales passed 36 combinations. The international suite
passed 52 samples and 26 comparison pairs on each of six routes. The
separate ANSI probe passed. Upgrade and rollback passed with each of
0.11.0 (cis1) and 0.12.0-test.1 (cis2). Rebuilding the manager from the
packaged source archive passed both the diagnostic comparison and all
four UTF-8 connection combinations.

The evidence covers noninteractive calls with the CIS driver. It does
not qualify interactive prompts, concurrent writers to a file DSN,
stateful client encodings or legacy locales on musl.

## 0.12.0 bundled unixODBC cis4

The Linux packages use signed source `3897405`, local version
`0.12.0-test.4` and bundled SQLite 3.55.0. The changes are local to
the bundled manager. The database format, collations, SQL_C_CHAR
binding rules and system manager are unchanged.

### Controls and reproduction

On glibc amd64 the cis3 chooser control opened the configured DEFAULT
database after Cancel on both A and W. It accepted a plain DSN but failed
on a terminated DSN or FILEDSN selection. Six successive saves also grew
a file by adding blank lines outside [ODBC]. In the Alpine amd64 probe
setlocale accepted ru_RU.CP1251 and ja_JP.EUC-JP, but nl_langinfo reported
UTF-8 for both. The [Linux guide](../packaging/LINUX.md#character-sets-pooling-and-file-dsns)
explains the opt-in client setting and the shared-directory lock.

Use the matching interpreter and target libraries. Set `package` to the
unpacked directory and `commit` to the full source revision. Run the
[profile tests](test_unixodbc_runtime.py) separately from the timed
package tests. Add `--regression --fixture "$legacy"` to the package
test on glibc x86. See the [test prerequisites](../unicode/INTERNATIONAL.md#legacy-clients-and-pooled-or-file-connections)
for Qt and localedef.

~~~sh
export LC_ALL=C.UTF-8
python3 -B cis-fork/tests/test_linux_package.py "$package" --manager bundled --commit "$commit"
python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$package" --profiles
python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$package" --writers
python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$package" --dialogs
~~~

The Qt control uses the [test plug-in](unixodbc_prompt_qt.cpp) through
ODBCINSTWND with the offscreen platform. Qt Test selects a Unicode entry
and clicks OK or Cancel. The fixture contains a usable DEFAULT database.
The same handle must work after cancellation. The test covers all three
interactive modes, missing and invalid choices, explicit lengths, caller
attributes, FILEDSN and refusal to overwrite an existing SAVEFILE.

Four processes start together and each performs 16 saves to the same
file. The reader accepts only complete expected files including the BOM,
CRLF and other sections. A separate lock holder forces a bounded warning.
The test also checks symlinks, the combined output size limit, cleanup and
continued use of the connection after an unsuccessful save.

The profile suite verifies the actual database reached by SQLConnectA,
the completed SQLDriverConnectA path, SQLExecDirectA and SQLPrepareA.
For ISO-2022 it checks short buffer capacities through the shift sequences,
malformed input, a statement ending in shifted mode and the next ASCII
statement. Unrepresentable names return 01004 and SQL_NO_TOTAL. The test
requires HYC00 on an unavailable conversion and verifies W remains usable.

### Linux acceptance results

| Architecture | glibc | Alpine musl | Concurrent saves | Qt offscreen |
| --- | --- | --- | --- | --- |
| amd64 | Strict 15/15 | Express | Both | glibc |
| i386 | Strict 15/15 | Express | Both | Untested |
| arm64 | Express | Express | Untested | Untested |
| armhf | Express | Express | Untested | Untested |
| riscv64 | Express | Express | Untested | Untested |

The x86 programs ran natively. ARM and RISC-V ran under QEMU with
target gconv modules for glibc. The musl checks used isolated Alpine
roots. All ten packages passed UTF-8, A and W connections on ODBC 3
and 3.8 and the separate profile suite. All express checks completed
within 58 seconds. Both strict runs passed pyodbc and 126 diagnostic
cases with zero ANSI exceptions. Package checksums, build metadata,
four patch hashes and source archive contents matched on each target.

Each glibc target passed 13 explicit encodings. Each musl target passed
eight, including ISO-2022-JP. BIG5, EUC-KR, GB18030, ISO-2022-KR and
ISO-2022-CN lacked at least one conversion direction on these Alpine
roots. All five returned HYC00 on A and allowed W. An unknown name
produced the same result on all ten targets. These findings describe
the tested libc builds and installed modules.

The four native packages passed 256 concurrent saves in total. The lock
timeout returned 01S08 without losing the connection or replacing the
old file. The glibc amd64 chooser opened 14 dialogs across A and W.
Cancel returned SQL_NO_DATA with no DEFAULT connection. The tests do
not qualify third-party plug-ins, desktop integration, network filesystems
or writers that ignore the directory lock.

On glibc amd64, all nine legacy locales passed 36 A/W and ODBC version
combinations. The international suite passed 52 samples and 26 comparison
pairs on six routes. The ANSI probe passed. Installation, failed update,
upgrade and rollback passed for 0.11.0, 0.12.0-test.1 and 0.12.0-test.3.
Use the additional glibc commands from the cis3 section with the matching
package and revision.

An independent amd64 glibc rebuild from unixODBC-source.tar.gz reproduced
42 known ANSI diagnostic exceptions with the stock manager. After the
four patches all 126 cases passed. The rebuilt manager also passed the
four UTF-8 connection combinations, explicit profiles and writers test.

### Named musl locales

Run the [additional locale test](test_unixodbc_musl.py) from the
acceptance commit with the matching Alpine package.

~~~sh
python3 -B cis-fork/tests/test_unixodbc_musl.py --linux "$package"
~~~

Each of the five musl packages passed seven independent process starts.
LC_ALL named a CP1251, KOI8-R, KOI8-U, CP1252, ISO-8859-1, EUC-JP or
ISO-2022-JP locale and CIS_ODBC_CHARSET named its client encoding.
The reported codeset remained UTF-8. The test checked narrow SQL,
completed byte counts, actual pool reuse on ODBC 3.8, SAVEFILE and
FILEDSN in each process. This verifies explicit client conversion and
does not require native legacy locale support in musl.

## Linux 0.12.0-rc.3 full regression

[Signed RC3 source](https://github.com/Igorbunow/sqliteodbc-cis/commit/6b6b92538875e8b511009ca28980f200d5cb869d)
used SQLite 3.55.0 and bundled unixODBC 2.3.12-cis5. Each of ten
packages passed 15 strict suites, including eight pyodbc configurations,
126 diagnostic cases and all 19,965 Unicode normalization vectors.
Each private deployment exercised clean installation, failed update,
upgrade from the [matching RC2 package](#linux-0120-rc2-full-regression),
rollback, removal and reinstallation. The following SHA-256 values
identify each local package's SHA256SUMS file.

| CPU | Debian glibc | Alpine musl |
| --- | --- | --- |
| amd64 | `f11be61e2b9b92c299fefdb502e0b188f6ffc39f8aa99e6af6db9e26c1e0910f` | `fbdbf67fa41d8e05d6b32ed0dcd43d60dc779a459a8839a39837eebb6868d853` |
| i386 | `e4e753dc07174f1490081e2e5e12e13bad90f9eea944323d88978c9ab9406172` | `eabc836d6c4af553870b9707caf3b1225f4adea7d033d9b77b88684dfaaf38a0` |
| arm64 | `6270d959c372ee753c149d8100b80ec2f2120636589ff90c5b65a47de242accb` | `7ad8420ba8abb1564af1e03dacf070209dcccbb72b6ec90bb1ab0f4972e4d5e9` |
| armhf | `8db170a6d791b934febdac2ae9397e94bb17718344265a2ad73dcd7d75a48d45` | `e63db4521d48fcff89a2b2ad5ce4fa66eec4ebedbd6279e84c2d491f5469703a` |
| riscv64 | `84dfd73245606e4023d65a950339e4d64841cbe3efced00176aa0f328e26bdba` | `b57c15b2584060b33416ae180075333d84247f6fb17243d3031cfe0ee66f85c8` |

Debian 13 amd64 ran amd64 and i386 processes locally. ARM and RISC-V
used QEMU user mode. Python was 3.13.5 on glibc and 3.14.11 on musl.
Debian i386, arm64 and riscv64 used pyodbc 5.2.0 and the remaining
targets used pyodbc 5.5.0. The [full procedure](../../docs/LOCAL-BUILDS.md#full-linux-regression-in-a-guest)
requires the target Python and pyodbc, including the documented ARMv7
alignment fix. Additional profile and writer checks exercised A/W
SAVEFILE, timeout, symlink and size limits and four processes writing
16 times each. Unsupported conversions were explicit. In the tested
musl environments EUC-KR, BIG5, GB18030, ISO-2022-KR and ISO-2022-CN
returned HYC00 for the ANSI profile. Do not infer converter coverage
on other installations from these runs.

## Linux 0.12.0-rc.2 full regression

[Signed RC2 source](https://github.com/Igorbunow/sqliteodbc-cis/commit/6021f010266f24d2053d24e6d4b1ba900a3a2f55)
with SQLite 3.55.0 and private unixODBC 2.3.12-cis5. All ten local
packages passed the 15 strict suites, private deployment, upgrade from
the corresponding [RC1 package](#linux-0120-rc1-full-regression), rollback,
removal and reinstall. Each SHA-256 below identifies the package's own
SHA256SUMS file. These receipts apply only to these local builds.

| CPU | Debian glibc | Alpine musl |
| --- | --- | --- |
| amd64 | `82ab146519be0bc8c74a9753886b3a86be8d3c7b4670a077e1522b60419a8b94` | `1d6e78365439e16cb624612daa8f68439c4ed8803526677d9d6e7834addb255a` |
| i386 | `3f6958e8607deabc9eea4ec1662b2b4aaf118863a83ee67c77892bae4a945fd3` | `52b9b7ef606a6916cf87b0657a26faa3e59c347c63757382b294270fc2d4c6a2` |
| arm64 | `02c7113870e763f2a8e7a4d4b8e0d990b5a0b562ac866f9251b6bbddba251916` | `47ba40c5216fb6d6eae5d4da477818ed27dedb054f9edd1edbc2efbd6a44290c` |
| armhf | `4b3a2c9feef875a9f31329fe40aa12481a035839f4567670d29462513abe9251` | `7a1d11bd707944ba51c91011a39c0eede5f531362c6e99220df26420d3da71bc` |
| riscv64 | `844ebe398c4b0caf75bb82dcd4f416407894457ac46c939aeeb4ae34e4eb69e0` | `f31e5fddee349147664d2993501fc9c18b4e589e7c58197b9b5e9e410199d48a` |

The amd64 host ran amd64 and i386 processes locally. QEMU user mode ran
the ARM and RISC-V checks. Python was 3.13.5 on glibc and 3.14.11 on musl.
Debian i386, arm64 and riscv64 used pyodbc 5.2.0. The other targets used
5.5.0, including the [ARMv7 client fix](../../docs/BUILDING.md#armv7-pyodbc-client).
Each log reported 126 SQLite diagnostic cases with no ANSI exceptions,
eight pyodbc configurations, six Unicode routes with 70 samples and 33
comparison pairs, and all four normalization forms on 19,965 vectors.

Use the [clean host and guest instructions](../../docs/LOCAL-BUILDS.md)
and the four [regression commands](#linux-0120-rc1-full-regression).
Set the candidate to the desired package and use the verified preceding
package for the same architecture and libc. The legacy FTS fixture hash
was unchanged. All ten managers passed the profile checks and concurrent
SAVEFILE test with four processes writing 16 times each. The tested musl
converters rejected EUC-KR, BIG5, GB18030, ISO-2022-KR and ISO-2022-CN
with HYC00 in the ANSI profile test. Wide calls remained usable. These
are results for the tested converters. Test a deployment's actual libc.

## Linux 0.12.0-rc.1 full regression

The [signed candidate source](https://github.com/Igorbunow/sqliteodbc-cis/commit/4aa59577fefdd9c50e12c5bd6239825ee1facb03)
sets `cis-fork/VERSION` to `0.12.0-rc.1`. Each local package used
bundled SQLite 3.55.0 and unixODBC 2.3.12-cis5. The baselines were
the matching 0.11.0 packages from `13382cc`. All tests used temporary
private directories, synthetic databases and the packaged manager.

| Targets | Strict regression on each target | Private install, update and rollback | SAVEFILE writers |
| --- | --- | --- | --- |
| glibc amd64, i386, arm64, armhf, riscv64 | 15/15 | 5/5 | 5/5 |
| musl amd64, i386, arm64, armhf, riscv64 | 15/15 | 5/5 | 5/5 |

Debian and Alpine x86 processes ran on an amd64 host. ARM and RISC-V
used QEMU user mode. The ARMv7 tests used the [aligned pyodbc client](../../docs/BUILDING.md#armv7-pyodbc-client)
at `3c3d53793bbe29837b20a8008fab0b3488dcc27c` on both platforms.
The same client ran on the other musl targets. Other glibc clients
used Debian pyodbc 5.2.0. ARMv7 and RV64GC remain experimental.

Use the [package environment](README.md#test-selection) for each target.
Set `previous` to the baseline for that architecture and libc and
`legacy` to the SQLite 3.46.1 fixture with SHA-256
`a5d0d476e4d10acc90496b5a1c80ab0a249c8f12a70196d4a575677f4fded23c`.
Use matching Python and libraries in the candidate source tree with a
writable `cis-fork/tests/logs` directory. The last two checks require
a tree with the private manager runtime tests and a compatible manager.

~~~sh
bash cis-fork/packaging/ci-linux.sh --check full "$target" "$package" "$commit" --fixture "$legacy"
python3 -B cis-fork/tests/test_linux_deployment.py "$package" --manager bundled --commit "$commit" --previous "$previous"
python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$package" --profiles
python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$package" --writers
~~~

Each package passed 126 diagnostic cases with zero ANSI exceptions,
eight pyodbc configurations, the six Unicode routes with 70 samples,
33 comparison pairs and 12 canonical caseless pairs, 109 Capture filter
replays and the four normalization forms on 19,965 Unicode 16 vectors.
The glibc runs exercised system ICU. The musl runs checked the expected
error without ICU. The same amd64 musl package passed with ICU 78.3
in a separate environment.

The packaged helper installed its own driver after relocation. The
deployment runs rejected an unknown or duplicate manager and checked
failed updates, activation of both versions, removal and reinstall.
External database and DSN hashes stayed unchanged. Four processes
each attempted 16 saves to the same file using A and W calls.

All five musl targets passed the [named locale checks](#named-musl-locales).
For EUC-KR, BIG5, GB18030, ISO-2022-KR and ISO-2022-CN, these musl
converters returned HYC00 for the narrow profile. Wide calls remained
available. On glibc amd64, `test_unixodbc_connections.py --legacy`
covered nine encodings with A and W on ODBC 3 and 3.8.
The Qt offscreen dialog tests passed in both modes on glibc amd64.

The first emulated musl runs failed while opening their log files under
a read-only mount. All three full runs were repeated with a writable
log directory and the same read-only packages.
