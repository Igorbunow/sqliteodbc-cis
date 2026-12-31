# Windows acceptance records

[Test selection](README.md#test-selection) · [Documentation](../../docs/README.md) ·
[Previous releases](WINDOWS-RELEASES.md) · [Early tests](WINDOWS-EARLY.md)

**Recorded runs.** Package names, checksums and commands identify specific
artifacts. For new work use a matching [build and test environment](../../docs/BUILDING.md).
For Capture use the [selective runner](CAPTURE-TESTS.md).

[Alpha.3 numeric writes](#native-alpha3-numeric-writes) · [Alpha.2 diagnostics](#native-alpha2-capabilities) · [Alpha.1 Windows](#native-alpha1-identifiers) · [Wine](#windows-0140-alpha1-staging) · [0.13.0 draft](#windows-0130-draft-acceptance) · [Capture and Altium](#live-cad-on-the-0130-draft) ·
[GitHub RC1](#rc1-github-binaries-on-windows) · [Native RC1](#native-windows-0130-rc1) · [RC1 local qualification](#windows-0130-rc1-local-qualification) · [Alpha.11 release rehearsal](#alpha11-release-rehearsal) · [Alpha.10 x86 and x64](#alpha10-installed-windows-clients) · [Alpha.8 upgrade and metadata](#alpha8-upgrade-and-metadata) · [Alpha.7 catalogs](#alpha7-native-catalog-matrix) · [Alpha.6 diagnostics](#alpha6-native-issue-attachments) · [Alpha.5 independent checks](#alpha5-independent-descriptor-checks) · [Alpha.4 comparison](#alpha4-manager-comparison) · [Alpha.3 results](#native-alpha3-acceptance-completed) · [Upgrade and rollback](#windows-0130-alpha3-package-pair) · [Installed console checks](#windows-0130-alpha21-combined-package) · [Alpha.2 local checks](#windows-0130-alpha2-local-checks) · [Driver identity](#windows-0130-alpha1-driver-identity) · [0.12.0 draft](#windows-0120-draft-acceptance) · [RC3 evidence](#windows-0120-rc3-acceptance) · [98 and 2000](#experimental-windows-98-and-2000-on-rc3) · [XP](#experimental-xp-on-rc3) · [Display languages](#native-windows-ui-results-on-alpha6) ·
[Installed clients](#international-catalogues-on-0120-alpha1) · [Snapshots](#named-dsn-snapshot-rollback)

## Native Alpha.3 numeric writes

**31 December 2026.** Both [installed commands](WINDOWS-TRANSITIONS.md#check-numeric-writes)
passed in an elevated session on Windows build 22622 with x64 Python
3.14.11. Both logs, all 171 kit files, the x64 and x86 installed hashes
and both registry views matched the handoff. No installation or CAD run
was needed. The numeric test itself used x64 only.

- Driver `c2f6e4f1176a0a36295441d3d9e7485bc77392ec`, tests `bf21a6bda6a94c4d76ab489e3604943bc42fa8b9`.
- Transition SHA-256 `5095cc038addb9d30c6d7b60b970d7cb4a2e58864a3270aba1d43e776ecdd3c1`.

Direct W, manager W and unsuffixed ANSI passed with StepAPI off and on.
Across six separate files, all 36 grouped attempts returned 22018 at row
1, parameter 8. All 42 rollbacks left only the original part. Each corrected
commit added exactly one part with integer `2147483648` and one link.
The 156 additional attempts included signed limits, NULL, exact integers
above 2^53, out-of-range and fractional conversions. The read-only SQLite
checks, DECIMAL(9,2) metadata and short-buffer continuations all passed.

Across the 90 deliberate rejections, the native error was -1 with 48
instances of 22018, 24 of 22001 and 18 of 22003. The numeric diagnostic
positions were complete for both capacities, including the ANSI path.
This distinguishes the [Alpha.2 text lengths](#native-alpha2-capabilities)
from the [numeric field failures on other managers](DIAGNOSTIC-ACCEPTANCE.md#alpha3-numeric-writes).

## Native Alpha.2 capabilities

**31 December 2026.** The [installed check](WINDOWS-TRANSITIONS.md#check-capabilities-on-an-installed-candidate)
and both StepAPI modes passed on Windows build 22622, manager
`03.81.22621.0000`, x64 Python 3.14.11 and pyodbc 5.5.0. The elevated
session retained the [Alpha.1 installation](#windows-0140-alpha1-staging).
The x86 and x64 DLL hashes, both registry views and 17 installed files
matched. The capability calls ran in x64 processes only.

- Driver `c2f6e4f1176a0a36295441d3d9e7485bc77392ec`, tests `4c6709edbfac1e126531ff22a055aa00c58c7dbc`.
- Transition SHA-256 `842609043ecb56a06c5b88addf1e80aae32a77b1af1e3b5b0fd6fb7a889ae81a`.
- Four logs matched this pair. Both child reports matched the parent
  and reproduced the same measurements with StepAPI off and on.

| Route | SQLColAttribute name, bytes | SQLGetDiagField message, bytes | SQLGetFunctions 1022 / bitmap |
| --- | --- | --- | --- |
| Direct W | 24 / 24 / 24 | 76 / 76 / 76 | Supported / set |
| Manager W | 24 / 24 / 24 | 76 / 76 / 76 | HY095 / clear |
| Manager ANSI | 24 / 24 / 12 | 76 / 76 / 38 | HY095 / clear |

The three counts are length-only, short buffer and full buffer.
Both ANSI probes retained the W byte count on the first two calls.
The short prefixes and terminators were correct. Full reads returned
the expected text and length. The report flags both cases as
`wide_length`. This reproduces the [identifier control](#native-alpha1-resumption)
and separates it from the diagnostic field result.

All six connections matched the revision and returned zero (unknown)
for table, column and identifier limits. All routes reported support
for ID 1550 individually and in the bitmap. Despite HY095 for 1022
through the manager, SQLCancelHandle canceled the statement on every
route. HY008 was followed by successful reuse of the same handle and
zero inserted rows. Connection cancellation was not tested.
Compare the [Linux and Wine results](DIAGNOSTIC-ACCEPTANCE.md#alpha2-odbc-capabilities)
before applying these observations to another manager.

## Windows 0.14.0 Alpha.1 staging

**31 December 2026.** The unsigned local Windows package came from
signed commit `c2f6e4f1176a0a36295441d3d9e7485bc77392ec` with bundled
SQLite 3.55.0. The published recovery package was checked against its
0.13.0 release receipt. Twelve offline pair tests passed, including
standard and elevated inventory checks on actual layouts and refusal
of missing, altered or extra files before removal.

| Artifact | SHA-256 |
| --- | --- |
| Combined x86/x64 installer | `c82205595ea0982fa19f2eace5d4819c033c5bc3ad26bfc34494b961da8df3bf` |
| x64 driver | `78d09448756927a5401732d109ed299684c9bd8425fd68499ebaa5072e58da0e` |
| x86 driver | `517183f687e574c0c34bf00c126dc94953fc8a12b9d4347a6a6314de6e8f9c81` |

In isolated Wine 11.0 prefixes, [identifier checks](README.md#identifier-length-checks)
passed 48/48 direct W and 48/48 manager W cases **per architecture and
version** on x86 and x64. All three reported limits changed from 255
to zero. Manager ANSI also returned the expected bounds but failed on
both versions. The first short-name case produced incorrect lengths
from SQLDescribeCol and SQLColAttribute, then SQLTables failed with
NULL filters. Keep the [Wine metadata report](https://bugs.winehq.org/show_bug.cgi?id=61162#c1)
separate from the native Windows result.

The silent Wine cycle went from 0.13.0 to Alpha.1, back to 0.13.0 and
then to Alpha.1. All four temporary DSN reads succeeded, the marker
remained unchanged and the DSN was removed. Identity and installed
CLI checks covered both client widths. ARM64 was inspected only.

### Native Alpha.1 identifiers

**31 December 2026.** Windows build 22622, Python 3.14.11, ACP 1251,
LCID 0x0419, elevated session. Both installed driver hashes matched
the table above. The [pair procedure](WINDOWS-TRANSITIONS.md#compare-identifier-lengths)
used transition SHA-256
`668c55e35985fbfc44989c8c3c5855843fe1614d87fcbb748f4d2eb7e04ab736`.
The following results are **per version and architecture** on both
0.13.0 and Alpha.1, x86 and x64.

| Check | Result |
| --- | --- |
| SQLGetInfo types 35, 30 and 10005 | All 54 calls returned two bytes. All values were 255 on 0.13.0 and zero on Alpha.1. |
| Direct W and manager W | 48/48 each, including long names with identical prefixes. |
| Manager ANSI | Strict failure. 144 wrong SQLColAttribute lengths across 30 scenarios, identical across all four runs. |

For ASCII names the manager returned twice the expected count on
length-only and short reads, including 24 for 12. There were 48 reports
for SQL_COLUMN_NAME and 96 for SQL_DESC_NAME. No mismatch was logged
for SQLDescribeCol or a full-capacity read. The four DLLs export
SQLColAttributeW only for this function. Their direct W controls
returned the required byte counts. This points to the ANSI conversion
path. The probe skipped prefix and warning checks after a length
mismatch, so those calls still need a control. Wine failed earlier.
Do not count either strict ANSI run as a pass.

The three installation transitions completed. All four reads of the
temporary DSN succeeded. Its settings and database hash were preserved
and the DSN was removed. Alpha.1 remained installed. Identity, snapshot
and six catalog paths, eight installed international and strict probe
runs, and all three metadata routes passed.

**Cycle status was FAIL.** The later Python international suite stopped
at `Invalid kit entry` before exercising the driver. Its file list
omitted the new `x64/identifiers.exe` and `x86/identifiers.exe` probes.
The first rejection was reproduced offline with the verified kit.
The [separate resumption](#native-alpha1-resumption) below completed
the remaining checks. The original log and failure stand.

### Native Alpha.1 resumption

**31 December 2026.** The same Windows station, elevated session and
installed Alpha.1 binaries were used. The [resume-only kit](WINDOWS-TRANSITIONS.md#resume-with-a-corrected-test-suite)
verified driver commit `c2f6e4f1176a0a36295441d3d9e7485bc77392ec` and
test commit `48457021c5ad8c159d22e704f3aa51c028d1c4a7`. Its plan SHA-256
was `bd848c119e0691d30315f9ad717f03010d2253ca89e4f91728813f1eaa0db3e9`.
All 85 test files passed the international inventory check. The three
commands completed without setup or removal.

| Check | Observed |
| --- | --- |
| `check` | Both installed driver hashes matched. All five components and both registry views were intact. |
| `resume-international` | Direct W, manager W and manager ANSI passed 70 samples and 33 comparison pairs each with StepAPI off and on. The installed x86 and x64 A/W probes and both DBC converters passed. |
| x64 runtime | All 38 stages passed, including 42 recovery scenarios, 1,728 deferred transfers and incremental BLOB reads and writes. The documented ANSI diagnostic-field exceptions remained 6, 9 and 42 in the respective suites. |
| UI and tools | The language setting was restored. Enlarged scale passed. Both CLI widths passed. The memory and both file reports matched the installed revision. Both file tests confirmed exact integers and cleanup. |
| `identifier-control` | Each architecture compared 300 W/ANSI pairs. All 144 short or length-only ANSI reads retained the W byte count. Prefixes, terminators, guard bytes, 01004 on short reads and full reads passed. |

The paired test compares SQLColAttributeW and SQLColAttribute on the
same statement with the same capacity in characters. Its result explains
the [strict failure](#native-alpha1-identifiers) without treating the
ANSI byte count as correct. The Debian system manager reproduced 144/144,
private cis6 returned 0/144 and Wine failed the paired control with
other mismatches. These are separate from SQLGetDiagField results.

Standard-user operation and fallback on an unsupported Windows display
language remain unverified. [Live CAD is scheduled after Alpha.5](../ROADMAP.md#application-checks-after-alpha5).

## Windows 0.13.0 draft acceptance

**31 December 2026.** The [release build](../ROADMAP.md#verified-0130-draft)
and the [station scripts](https://github.com/Igorbunow/sqliteodbc-cis/tree/0338583e70b9f5810d27777117de33b1c3e383ef/cis-fork/tests)
used the same signed source. The combined installer came from the draft.
Recovery used [local RC1](#windows-0130-rc1-local-qualification). The
[package pair](WINDOWS-TRANSITIONS.md#signed-release-inputs) passed all
11 offline replay tests and a separate Wine rehearsal.

| Input | SHA-256 |
| --- | --- |
| Combined installer | `f8211bbbc8e6672211f1a807c86f77de0adf20665e68caa0b0ff32daee1242f5` |
| x64 driver | `60bf537c6f742b98b9eafe82fe7b1c2e94810e10e2ba384b293f0bd7f50c5207` |
| x86 driver | `5423a0d6e2b34b5ead670c7bfbc733e15d0f83264a8de9a8745fb8068c7226d3` |
| Transition manifest | `b88d5eefe3deeab31c6eb691aeb009c3bbf04b165c93071a161edfd02d9b91b1` |

### Native installation and regression

On Windows x64 build 22622 with ACP 1251, the elevated Python 3.14.11
session ran RC1 → 0.13.0 → RC1 → 0.13.0. All four checkpoints matched
17 files, both registry views and the expected uninstaller. One temporary
User DSN returned `9007199254740993` on all four x64 SQLConnectW reads.
Its settings and the database digest stayed constant. Independent readback
confirmed SQLite integer storage and integrity. Cleanup removed the DSN.

- Both x86 and x64 passed ANSI and Unicode, strict conversion, international
  checks, CLI input, DBC conversion and snapshots. Both StepAPI modes passed
  for the installed ODBC clients. All 38 x64 stages passed with 93 unchanged
  inputs, including 42 recovery cases. Diagnostics passed in memory and on disk.
- Independent review covered 143 logs. The known ANSI message-length
  exceptions matched [native RC1](#native-windows-0130-rc1) case by case
  (6 diagnostic, 9 contract and 42 SQLite error cases). The x64 inventories
  matched all 259 CLI and 250 ODBC function entries.
- System ICU passed on both architectures. The DSN and DBC checks restored
  automatic language selection. Six Settings captures showed readable
  English and German controls at 120 system DPI. The DBC dialogs reported
  96 DPI. English Windows selected English. Fallback on an unsupported
  Windows language and a non-elevated session remain untested.

### Live CAD on the 0.13.0 draft

All three [live checks](WINDOWS-TRANSITIONS.md#live-cad-checks) passed
against the installed x64 DLL. The controllers checked the installation
before and after each run. All four temporary User DSNs were removed.
Independent read-only checks of the five returned databases found no
integrity or foreign key errors.

**Capture CIS 25.1, switch and create.** After General → Browse, the same
DBC showed the Zero marker changing from `A-N-003` to `B-N-003`. A kept
its five rows and empty TMPPRTS. The first placement in B encountered
a [grouped number](../../docs/CAD.md#capture-rejects-a-grouped-integer).
The screenshots show `2 147 483 648` in Integer64, SQLSTATE `22018`
and ORCIS-6245, 6250 and 6081. The trace shows parameter 8 bound as
SQL_C_CHAR to SQL_BIGINT with precision 19. It omits the rejected bytes,
so the exact separator cannot be identified from the screenshots.

Four transactions inserted into TMPPRTS and rolled back before any
EdgeTypes insert. The last transaction committed one TMPPRTS row and
one EdgeTypes row together. After entering `2147483648` as digits,
`TMP-1` held that exact SQLite integer, `33k`, `TEST-375` and `Ёж`.
All five original parts remained intact. The release Linux amd64 driver
reproduced `22018` with the same binding and embedded spaces (ASCII,
single-byte 0xA0 and UTF-8 U+00A0). Both StepAPI modes stored only
the ungrouped control as an integer.

**Capture search.** All six read-only Contains checks agreed with the
ODBC controls. Both `резистор` and `Резистор` matched the first three
resistors. `ёж` matched the first two and `еж` only the third.
`resistor` matched the other two resistors. `несуществующий` returned
no rows. The trace included a repeated `Резистор` query. The database
stayed unchanged.

**Capture Derive.** With [matching text metadata](../COMPATIBILITY.md#bigint-presentation)
and `BigIntAsText=1`, the operator recorded `9007199254740993` and
`9223372036854775807` in the list and the first number again in the
prefilled dialog. The returned evidence includes the answers, trace
and database. A separate dialog screenshot was unavailable. The 47k
source and derived copy both stored `9007199254740993` as an integer.
Only the part number and description differed. The new `TMP-1` with
`CIS-EDIT-375` and its link committed together. Separate ODBC UPDATE
commit and rollback passed. Editing an existing row in Capture remains
untested.

**Altium Designer 22.9.1.** Three screenshots confirmed the DbLib
connection, field mappings and both Table Browser views. The 47k row
showed `Резистор Ёж` and the 100n row showed `Конденсатор`, with
`9007199254740993` in both Integer64 and CodeText. Both part numbers
matched the run. The trace showed reads from both tables, no writes
and an unchanged fixture. The automated suite separately checked
ODBC commits and MSDASQL commit and rollback on disposable data.
Altium coverage is limited to browsing.

## RC1 GitHub binaries on Windows

**14/14 passed on 31 December 2026 at 07:48:59 UTC.** The portable
[GitHub test ZIP](../ROADMAP.md#rc1-github-test) and the
[client probes](https://github.com/Igorbunow/sqliteodbc-cis/blob/24c592e85eacd74fe4b8dcf9957577b7439742fc/cis-fork/tests/win32_abi.c)
came from `24c592e`. The station used Windows x64 build 22622 and
64-bit Python 3.14.11 in an elevated session. The installed
[local RC1](#native-windows-0130-rc1) stayed in place.

| Portable DLL | SHA-256 | SQLLEN | CLI | Direct W | Manager W | Manager ANSI |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| x64 | `6056e32e2f7fbbd11cfc6aa5be6ba823ddcf89756d2457c85b1c283723ad8b57` | 8 | 1/1 | 2/2 | 2/2 | 2/2 |
| x86 | `fb74a3cbe9654e6f3097745f7f85def96171c0d9cea19c5c728cf09f5d85e320` | 4 | 1/1 | 2/2 | 2/2 | 2/2 |

Each ODBC route used StepAPI 0 and 1, verified the loaded DLL path,
transactions, ARD, BIGINT, NFC/NFD, cancellation, retry, SQLTables and
SQLColumns. All eight private manager profiles reported removal.
Independent readback on Debian verified all 12 databases, including
integrity, foreign keys, `9007199254740993` and the exact 131071-byte
BLOB. All 108 metrics records matched the expected event sequences.

The same portable checks passed 10/14 in Wine 11.0. With NULL optional
filters, unsuffixed ANSI SQLColumns returned SQL_ERROR on both widths
and both StepAPI settings. A side-by-side repetition of all eight
manager cases in the same prefix with local RC1 and GitHub RC1 produced
identical outcomes. See the [Wine comparison](DIAGNOSTIC-ACCEPTANCE.md#winehq-bug-61162).
The unsigned test installer passed a separate x86/x64 inventory check
in Wine. The signed release installer requires its own native cycle.

## Windows 0.13.0 RC1 local qualification

**31 December 2026.** The [signed candidate](https://github.com/Igorbunow/sqliteodbc-cis/commit/79d22b3af9c5f0a6a815c34ea263e2b0fad7690a)
and its tests came from the same clean checkout. The regular
[Windows builds](../../docs/LOCAL-BUILDS.md#windows-builds) used SQLite
3.55.0 with the two versioned console patches. The local executables
have no Authenticode signature. The hashes identify this specific trial.

| Input | SHA-256 |
| --- | --- |
| Alpha.8 recovery package index at `e9902ed` | `51cef0ae3ca75b58727ff5b7aece3ec518d5a9e2240bd8fe624d911431d4e8ed` |
| RC1 combined package index | `7de901d761cab1594d64d6c37a54120e3109963610ff637a1b19a31f6cd12b9c` |
| RC1 installer | `5ec21297e9afc729f05d93193ad246ed7a1d3913a08e647c0df4557d8d10a20d` |
| RC1 uninstaller from a fresh trial | `04a4e820a7cd95ab18a3eaa9d914d0226c733b260d3a1ef5c040bc0fe52af5c8` |
| RC1 x64 driver | `e78d59756c3678d8def2244da59e7b76753a1c1b623c3da3e304002c3081f517` |
| RC1 x86 driver | `c29c51a999615b78e515980b4fd9c001ffeb511ea5c1611d6cf3d11f46392869` |
| Station launcher | `948b8d5654d627d73d6420955dec8d85362667bf184902cab580c9cea90120dd` |
| Transition manifest | `7266498c012d777d9d214be6b5ee25269ec154279315ed6095300dda4481fa5f` |

**Upgrade and recovery.** All 11 offline replay tests passed with both
real installed inventories and simulated access levels. They include
missing, changed and unexpected files and loss of the recovery package
before removal. The [Wine rehearsal](WINDOWS-TRANSITIONS.md#repeat-the-wine-checks)
used WineHQ 11.0 on Debian amd64, a fresh win64 prefix and silent NSIS
wizards. It installed Alpha.8, upgraded to RC1, rolled back to Alpha.8
and returned to RC1. Each installation matched 17 files and both
registry views. The same temporary read-only User DSN returned
`9007199254740993` on all four x64 SQLConnectW reads. The settings and
database digest remained unchanged and cleanup removed the DSN.
The initial and final identity probes passed on x86 and x64. Both
versions reported `00.13.0000`. Full version and commit distinguished
the installations. The installed RC1 CLIs passed redirected input,
prompt and escaping checks on both architectures.

**Installer and direct probes.** The [mixed-prefix checks](../../docs/LOCAL-BUILDS.md#wine-on-amd64)
passed component changes, both removal orders, invalid configurations,
locked-file rollback, snapshot exchange and the legacy version override.
The separate win32 prefix passed x86 selection, registered ODBC,
CLI, architecture refusals and removal. The x86 ABI client passed both
direct modes. The regular x86 and x64 probes passed UTF-16, NFKC,
BIGINT and polling and reported notification capability 1. Delivery
of a notification was outside the probe.

**Separate x86 and x64 builds.** For both architectures the standalone
and combined driver and CLI differed only in PE timestamps and checksums.
The x64 DBC tools matched byte for byte. The original
[x86 engine check](test_win32_engine.py) stopped at its x64 reference
from 0.7.0. The two original JSON files reproduced both historical hashes.
A fresh x64 install of the same candidate in Wine produced these counts
with [the inventory query](test_engine_features.py).

| Function signatures | Historical x64 | RC1 x64 | RC1 x86 |
| --- | ---: | ---: | ---: |
| CLI | 251 | 259 | 259 |
| ODBC | 240 | 250 | 250 |

Both engines added overloads for case conversion and folding, NFC LIKE,
NFKC, NFKD and the ICU sort key. ODBC also added driver version and
revision. No earlier entry disappeared. Only the two reference digests
in the separate test changed after the candidate build. The same x86
binaries then matched x64 in the CLI and both StepAPI modes, normalizing
only MAX_MMAP_SIZE. The CLI to DLL to CLI round trip passed. Fourteen
negative controls covering the mapping limit, altered inventories
and unexpected functions were rejected. The installed station suite
uses the unchanged candidate scripts. It does not call this standalone
reference check.

**ARM64 under QEMU.** The [standalone driver, CLI and two DBC tools](../../docs/LOCAL-BUILDS.md#wine-arm64-with-qemu)
matched their combined counterparts byte for byte. The driver exported
all 80 expected ODBC entry points. The CLI and Unicode DBC conversion
passed. The extended test with Debian arm64 Wine 10.0 and
`QEMU_CPU=cortex-a72` **failed 2 of 6** in each of two private prefixes.
Run `test_winarm64.py` with the original ABI client and `--manager` to
retain the failure. StepAPI 0 and 1 agreed.

| Client route | Original guest | Guest with libodbc.so.2 and libltdl.so.7 | Same libraries, explicit ANSI filters |
| --- | --- | --- | --- |
| Direct W | 2/2 | 2/2 | 2/2 |
| Manager W | 2/2 | 2/2 | 2/2 |
| Manager ANSI | 0/2 | 0/2 | 2/2 |

The extra libraries removed Wine's loader warning. Both ANSI calls to
SQLTables and SQLColumns still returned SQL_ERROR with NULL optional
arguments. The last column is a separate control. In a disposable copy
of [win32_abi.c](win32_abi.c), only the two ANSI calls changed. Both
used non-NULL empty strings of length zero for catalog and schema.
The table remained `files`. SQLTables used type `TABLE` and SQLColumns
used column pattern `%`, both with SQL_NTS. This returned the expected
table and all three columns with the same DLL. The result is consistent
with the [earlier Wine catalog comparison](DIAGNOSTIC-ACCEPTANCE.md#alpha7-windows-catalog-matrix).
It leaves the original failure open pending a native ARM64 run.

**Experimental packages.** Both used SQLite 3.53.4. The [XP tests](../../docs/LOCAL-BUILDS.md#xp-installer-and-utilities-under-wine)
passed x86 in a win32 prefix and x86 plus x64 in win64, including
installed ODBC, portable DLLs, SQLite, DBC, snapshots, refusal paths,
locked DLL and removal. The [98 and 2000 profiles](../../docs/LOCAL-BUILDS.md#running-the-legacy-check-on-debian)
passed direct W, managed ANSI and W, Unicode, transaction, guards and
removal. Windows 2000 also passed CLI, WAL, BIGINT, DBC and snapshot.
These were Wine checks. Actual old Windows versions and their MDAC
installations remain untested for RC1.

See the [native Windows results](#native-windows-0130-rc1) and the
[Linux and package results](DIAGNOSTIC-ACCEPTANCE.md#linux-0130-rc1-qualification).

## Native Windows 0.13.0 RC1

**Passed on 31 December 2026.** The [station cycle](WINDOWS-TRANSITIONS.md)
started at 07:12:38 UTC on Windows x64 build 22622 with Python 3.14.11,
ACP 1251 and regional LCID 0x0419. It used the [same pair and hashes](#windows-0130-rc1-local-qualification)
as the Wine rehearsal. The installed RC1 binaries and station scripts
were from `79d22b3`. The elevated session continued after the expected
warning. Standard-user access remains untested.

- Alpha.8 → RC1 → Alpha.8 → RC1 completed in one run. Both registry
  views, both driver hashes, the uninstaller and all 17 installed files
  matched at each stop. The final installation was RC1.
- Four x64 SQLConnectW reads used one temporary User DSN. Its settings
  survived all three changes and cleanup removed it. The saved database
  still contained the integer `9007199254740993`. A separate read-only
  integrity check returned `ok`. Its SHA-256 matched the original
  `b3ccdaf35ee2fb30623e3313f5e95ed3c910501412219947658088dc3f3c0f19`.
- Installed ANSI and Unicode clients passed with StepAPI 0 and 1 on x86
  and x64. Identity, legacy version override, strict conversion, metadata,
  snapshots, DBC conversion and both installed CLIs passed. The six
  international routes each passed 70 samples and 33 comparison pairs.
  The x64 runtime completed **38/38 stages** with 93 inputs unchanged.
  Diagnostic checks passed in memory and on disk.
- Native x64 inventories matched the independent RC1 reference exactly,
  including all 259 CLI and 250 ODBC function signatures. This confirms
  the [standalone x86 reference update](https://github.com/Igorbunow/sqliteodbc-cis/commit/9af2a355cb86f8dd22752d75dda8cd7dec6c010e).
- UI automation restored the original language setting. The six Settings
  captures showed readable English and German controls in DSN setup
  and both DBC tools. Windows used 120 DPI. The DSN dialog reported
  120 DPI and the DBC dialogs reported 96 DPI. Automatic selected
  English on an English display. Fallback on an unsupported display
  language remains open.

This run covered the installed drivers and synthetic clients. Live
Capture CIS and Altium were [checked on the draft](#live-cad-on-the-0130-draft).

## Alpha.11 release rehearsal

**Debian and isolated WineHQ 11.0, no new driver build.** The
[release check](WINDOWS-TRANSITIONS.md#signed-release-inputs) matched
all 18 saved assets, both copies of the installer and the signed tag
`v0.12.0` at `a27aafd5543b5695db7fc4ac17b9e5f8d1552469`. It used the
[accepted download](#windows-0120-draft-acceptance) offline. No new
attestation or publication check ran.

| Input | SHA-256 |
| --- | --- |
| Accepted release receipt | `22be02ddda538de6c64b91a238a05089b118ad877018e0c1535547464e2ff42f` |
| Release Windows package index | `af44fb772e1aaa7815b20cb06fcd9e881a6b14c48dbc077682a769118b09d693` |
| Release uninstaller from a fresh trial | `d7259fec548220f6c200ca26a4976482d80874dd3dd93a257ae5aa864ffc2d50` |
| Local Alpha.8 package index at `e9902ed` | `51cef0ae3ca75b58727ff5b7aece3ec518d5a9e2240bd8fe624d911431d4e8ed` |

**Offline replay.** Both the original local Alpha.3 to Alpha.8 pair
and the mixed 0.12.0 to Alpha.8 rehearsal passed 11 tests each. The
mixed replay used the current controller and retained Alpha.8 probes
in temporary storage. It was not a generated candidate handoff.
Both replays compared real installed trees while simulating access
levels, registry, wizards and DSN operations. Losing the recovery
installer after preflight stopped both cycle and rollback before
removal. The three CAD commands dispatched only the expected scripts
and arguments in simulation. An interrupted client failed the run.
On a copy of the Capture fixture the documented B row and TMPPRTS
link passed the data check. Changing Integer32 from 123 to 0 failed it.
The generator also rejected a candidate whose commit differed from
the checkout before it could issue a transition manifest.

**Real silent setup in a private win64 prefix.** Starting from a fresh
0.12.0 installation, the pair controller drove the
[three transitions](WINDOWS-TRANSITIONS.md#repeat-the-wine-checks)
to Alpha.8, back to 0.12.0 and again to Alpha.8. A test adapter invoked
the real NSIS programs silently in place of interactive wizards. Both
registry views and all 17 installed files, including the uninstaller,
matched each time. Four x64 SQLConnectW reads through the same read-only User DSN
returned `9007199254740993`. The settings and database digest stayed
unchanged. Cleanup removed the DSN. The initial and final x86/x64
version probes passed W, A and WA. The previous build reported
`0.99991` and Alpha.8 reported `00.13.0000`.

The [native cycle](WINDOWS-TRANSITIONS.md#on-the-windows-station),
UAC, full candidate regression and [interactive CAD checks](WINDOWS-TRANSITIONS.md#live-cad-checks)
remain separate qualification steps for the next build.

## Alpha.10 installed Windows clients

**Pass on Windows x64 with both client architectures.** Run
`20261231T062101.960777Z` used the [offline kit](README.md#installed-windows-clients)
from `0c5f935a3d003f81ad3ed8f9e4c7e4d6947dc1a1` with `--copy`. The
installed [Alpha.8 package](#alpha8-upgrade-and-metadata) from `e9902ed`
remained in place. Build 22622, ACP 1251, Windows ODBC Manager
03.81.22621.0000, SQLite 3.55.0, embedded Python 3.12.10 and pyodbc 5.5.0.
The elevated session ran all checks. No installer ran.

| Check | x64 | x86 on x64 |
| --- | ---: | ---: |
| Direct W, StepAPI 0 and 1 | 96/96 | 96/96 |
| Manager W | 96/96 | 96/96 |
| Manager ANSI, unsuffixed | 96/96 | 96/96 |
| Manager explicit A | 96/96 | 96/96 |
| Catalog total and child cleanup | 384/384, 48/48 | 384/384, 48/48 |
| Probe cases including primary keys | 7/7 | 7/7 |
| Filtered ZIPs matched JSON and summary verdict | 4/4 | 4/4 |
| Metadata options, direct W and manager W/A | 3/3 | 3/3 |
| Known ANSI length exceptions, basic / retry / SQLite errors | 6 / 9 / 42 | 6 / 9 / 42 |

Review replayed the expected arguments and rows for every child. The
catalog results matched across architectures. Both clients returned
`id` for all four NULL and empty catalog/schema combinations. Both file
modes verified Unicode, exact BIGINT, commit, update, rollback and
cleanup. Wrong revision and invalid input deliberately exited with 1
and 2 respectively. The revision ZIP correctly reports a failed probe.
All three ANSI logs were byte-identical across clients and matched the
per-case [reference](#alpha8-upgrade-and-metadata). These length
discrepancies remain known XFAILs.

Both clients passed the Custom and StrictOEMCP dialog scenarios, checked
Unicode clipboard text against the preview and retained ReadOnly after
saving and reopening the Network preset on a local fixture. All six
random User DSNs had matching removal records. Both registration views
and the 17 installed files passed verification before testing and after
each client. The 28 transferred files matched their original checksums.

- Client manifest SHA-256 `e7209bcabad59b09768f7a87710b0bb303af3cf6f5fb0e7ef74c8599d06ad4bd`
- x64 DLL SHA-256 `6ab527c9ec528d54408fe3f6ea9b1eb8e2f1f84cf8e364409a53ba51f03a8bd4`
- x86 DLL SHA-256 `5a907f1c61fdd17cf33b85cda764b451f166637ae5fdd5e49cca9801676e6ec4`

This covers installed clients on one 64-bit Windows host. A native
32-bit OS, non-elevated access and Windows SMB are outside this run.
The separate Wine 11 control on ACP 1251 passed direct W (96/96 each)
and the dialogs. Each full Wine matrix recorded 204 passes, 84 open
and 96 incomplete calls. See the [Wine catalog comparison](DIAGNOSTIC-ACCEPTANCE.md#alpha7-windows-catalog-matrix).

## Alpha.8 upgrade and metadata

**Pass.** On 2026-12-31 UTC the [verified controller](WINDOWS-TRANSITIONS.md)
completed a single upgrade from the combined Alpha.3 package (`1cdb48d`)
to Alpha.8 (`e9902edc62a8632cd69a8bd357a562cdcec1f367`). The station ran
`upgrade`, with no rollback or reinstall. The [Alpha.3 cycle](#native-alpha3-cycle-and-interrupted-regression)
and [offline Alpha.8 trials](ODBC-ACCEPTANCE.md#alpha8-metadata-options)
cover different transitions.

| Check | Recorded result |
| --- | --- |
| Station | Run `20261231T015050.593052Z`, Windows build 22622, 64-bit Python 3.14.11, pyodbc 5.5.0, ACP 1251, Russian regional format. The elevated session continued after a warning. |
| Package pair | Transition SHA-256 `3a3b5f9827796fa7f3b3e7e4949b7367f288402c49e743745f1e224b193ba7ca`. Both registered DLLs and the uninstaller matched each package. The final inventory contained one product, component mask 31 and 17 files. All 168 files in the transfer inventory still matched after testing. |
| Continuity | The same temporary User DSN passed SQLConnectW before and after setup. The profile was unchanged and was removed after the check. The retained `upgrade.db` matched SHA-256 `b3ccdaf35ee2fb30623e3313f5e95ed3c910501412219947658088dc3f3c0f19`. Independent read-only verification returned `ok` for integrity and exactly one marker, integer `9007199254740993`. |
| [Metadata](README.md#metadata-options) | Run `20261231T015108.073869Z` passed x64 direct W and manager W/A. All three exercised FTS5 visibility, statistics, shadow cursor protection, peer DDL, transaction rollback and attachments. Direct W also checked silent DSN editing, SQLConnect, explicit overrides and replay after profile edits. |
| International | Setup and prompt checks covered all four metadata choices, reset, preview filtering and inherited keys. The x64 run passed 70 samples and 33 comparison pairs in each of six routes (direct W and manager W/A, StepAPI 0/1). Installed x86 and x64 international and strict conversion probes passed both modes. |
| Runtime | All 38 x64 stages, including 42/42 recovery cases, completed. The 93 runtime inputs were unchanged. Driver identity and legacy overrides passed on both architectures. Installed command-line tools passed pipes, multiline SQL and escaping. |
| Diagnostics | All three reports matched the source revision, driver `00.13.0000` and SQLite 3.55.0. Both file modes passed commit, rollback, catalog, Unicode, exact BIGINT and cleanup. |
| UI | English Windows UI at 120 DPI, system ICU 68.2.0.10. All seven languages and Automatic passed in x64 Setup and both DBC tools. The original language was restored. Six Settings captures showed readable English (Automatic) and German text. The DBC bitmaps include unused black margins. The DSN tab strip scrolls horizontally. |

Review of 143 logs found no unexpected failure. The Windows manager's
[known ANSI diagnostic field length exceptions](#native-alpha3-acceptance-completed)
remained at 6, 9 and 42. The 120 blocked operations were expected database
lock tests. Native screenshots cover Settings. The [Metadata and Connection
string images](../../docs/WINDOWS-GUI.md#metadata) and clipboard checks
came from Wine. A non-elevated account, automatic fallback on a real
unsupported display language and operation over a network share remain
outside this result.

### Desktop Excel shutdown on Alpha.8

**Import passed 201/201. Process shutdown failed in both cases.**
The [paired controller](README.md#desktop-excel-shutdown) from `fc9b190`
checked the nine kit entries and the registered x64 DLL from `e9902ed`.
Excel 16.0 build 17932 x64 ran the blank workbook and the import in
separate sessions.

- `20261231T023203.262384Z` stopped after Blank timed out. This case
  opened no database or ODBC connection and created no DSN.
- The next two standalone attempts (`20261231T023812.531419Z` and
  `20261231T023925.026254Z`) detected an existing Excel process and
  stopped before COM activation. PowerShell exited with code 1 within
  0.6 seconds both times. No cells were exported. The operator verified
  the remaining Excel instance against the Blank PID and creation time
  and closed it before the retry.
- `20261231T024654.050141Z` ran `--case QueryTables`. Plain, Fold and Nfc
  each returned an exact header and 67 rows. Independent replay matched
  all keys, descriptions, row order and [both search flags](#desktop-excel-import-on-alpha6).
  All three JSON files were byte-identical to the corresponding Alpha.6
  exports. Each standalone attempt removed its three temporary DSNs
  and preserved the catalog hash. All three databases passed an independent
  integrity check and contained the 67 expected source rows.

| Measurement | Blank | QueryTables |
| --- | ---: | ---: |
| `Workbook.Close` duration | 145 ms | 22 ms |
| `Excel.Quit` duration | 12 ms | 12 ms |
| Final explicit COM release duration | 124 ms | 28 ms |
| Last entry since helper start | 2,141 ms | 2,136 ms |
| Process exits observed within 90 seconds | Neither | Neither |

In both sessions the script reached its final log entry. The controller
waited 12 more seconds after the observation window and stopped only its
own PowerShell helper. The resulting exit code 1 followed that intervention.
The controller did not observe Excel after the timeout. The final retry's
Excel exit time is unknown. The overall QueryTables result remains `FAIL`.

The timeout also occurs without an ODBC query. These logs do not show
which component is waiting or establish a driver fault. Investigate
automation shutdown separately from the verified x64 import. x86 Excel
remains untested.

## Alpha.7 native catalog matrix

Run `20261231T004022.069090Z` used the [catalog comparison](README.md#windows-catalog-comparison)
from `6d56401` on Windows build 22622 with x64 Python 3.14.11.
The installed Alpha.3 driver from `1cdb48d` matched the
[DLL used under Wine](DIAGNOSTIC-ACCEPTANCE.md#wine-primary-key-lookup).
Both x86 and x64 registrations and DLL hashes matched before and after.
Only the x64 client ran. The session was elevated, so standard-user access
remains untested.

| Route | StepAPI 0 | StepAPI 1 |
| --- | --- | --- |
| Direct driver W | 48/48 | 48/48 |
| Manager W | 48/48 | 48/48 |
| Manager ANSI without suffix | 48/48 | 48/48 |
| Manager explicit A | 48/48 | 48/48 |

The [native control for WineHQ #61162](https://bugs.winehq.org/show_bug.cgi?id=61162#c1)
matched the expected arguments and projected rows on all 384
calls. All 48 child groups completed cleanup. The six explicit A exports
returned the expected rows even for the inputs that stopped the
[Wine controls](DIAGNOSTIC-ACCEPTANCE.md#explicit-a-without-null-arguments).
The comparison selected each entry point by name using ctypes.

The separate [seven probe checks](#alpha6-native-issue-attachments)
passed with pyodbc 5.5.0 and manager `03.81.22621.0000`. All four
diagnostic ZIPs passed integrity and content checks, including the
expected revision mismatch. Each primary key control returned only `id`.

## Alpha.6 native issue attachments

On 2026-12-31 UTC the probe from `386bcc4` passed all seven checks on
Windows build 22622 with the installed Alpha.3 drivers from `1cdb48d`.
The x64 process used Python 3.14.11, pyodbc 5.5.0 and driver manager
`03.81.22621.0000`. Both x86 and x64 registrations and DLL hashes matched
before and after the run. No reinstall was needed. The session was
elevated. Standard-user access and x86 execution remain untested here.

The first launcher rejected all seven cases before ODBC because it
compared a resolved module directory with an unresolved working directory.
The repeat launcher checked the resolved paths, file identity, wheel hash
and provider version. All seven processes confirmed that the original
path comparison failed even though the files were identical.

| Check | Observed result |
| --- | --- |
| Memory baseline and memory with `--issue-zip` (two checks) | Identical JSON. Only the second run wrote a ZIP. |
| File `--self-test` with StepAPI off and on (two checks) | Both passed catalog, Unicode, exact BIGINT, update, commit, rollback and cleanup. |
| Wrong `--expect-revision` | Expected exit 1 and a ZIP reporting the mismatch before the file test. |
| Unknown option with a private marker | Expected exit 2 without a ZIP or a connection. |
| [Primary key lookup](DIAGNOSTIC-ACCEPTANCE.md#wine-primary-key-lookup) | All four catalog and schema combinations returned only `id`. This is the native control for [WineHQ #61162](DIAGNOSTIC-ACCEPTANCE.md#winehq-bug-61162). |

All four [issue ZIPs](DIAGNOSTIC-ACCEPTANCE.md#alpha6-issue-attachments)
passed CRC checks. Each contained exactly `report.json`, matching stdout
after newline normalization, and `summary.txt`. Neither member contained
the private marker, a local path, raw SQL or a connection string.

## Alpha.5 independent descriptor checks

[Reproduction, test source and proposed Wine patch](wine-ard/README.md).
The change is confined to Wine's ODBC manager. The SQLiteODBC-CIS driver
remained the Alpha.3 pair from `1cdb48d` and the 18-case comparison
used the [Alpha.4 plan](#alpha4-manager-comparison) without a rebuild.

### Wine allocation

DuckDB ODBC 2.0.1.0 x64 reproduced `SQL_INVALID_HANDLE` for both
`SQLAllocHandle` and `SQLAllocHandleStd` on WineHQ 11.0. The minimal
client allocated no statement. A separate callback test in Wine confirmed
that neither request reached the test driver on the original module.

On Debian 13 amd64 we built the x86 and x64 Windows modules and tests
from Wine [4b6832c](https://github.com/wine-mirror/wine/commit/4b6832c74120862389b8a273a68a00efd1fbc288)
with and without the patch. Two private WineHQ 11.0 runtime trees each
contained the corresponding built-in modules. Tests used separate
win64 prefixes with x86 support. Early attempts using a native override
or prefix-only copies did not select the intended modules and are excluded.

| Check | Original module | Patched module |
| --- | --- | --- |
| Wine regression with its own ODBC test driver, per architecture | 585 checks, six failed assertions across both entry points | 597 checks, 0 failures, 0 skips, 38 existing todos |
| Minimal client, DuckDB and SQLiteODBC-CIS x64 | Both allocators returned −2 for each driver | Both returned 0 with a descriptor, free and disconnect passed |
| [18 isolated cases](README.md#windows-manager-comparison) | 14/18, run `20261230T212406.468374Z` | 18/18, run `20261230T212438.450491Z` |

The original Wine suite without the added test had 579 checks and zero
failures on each architecture. A second comparison on fresh prefixes
without SQLiteODBC-CIS reproduced the same six assertion failures on
both original modules. Both patched modules passed that run with 591
checks, 38 existing todos and zero skips. The suite enumerates installed
drivers, so totals can vary. With the patched module, the x86 minimal
client also passed both calls with SQLiteODBC-CIS. The matrix verified
both SQLiteODBC-CIS DLL hashes before and after each run. On both routes
and architectures the shared size reached 4 on each statement, restored
2 and 3 on release and fetched 17 and 23 after reuse. This includes
release without prior detachment. The Windows manager is a separate case.

### Independent driver limits

On the direct DuckDB x64 path, both 2.0.1.0 and 1.5.6.0 still reported
2 on the first statement after the second set the shared size to 4.
In the 2.0.1.0 trial both direct and patched-manager paths reported 2 and
4. A preliminary attempt to detach after that mismatch raised an access
violation on each route. With implicit release the sizes remained 2 and
4 even though both SELECTs succeeded. This control establishes allocation
behavior only. It cannot determine the cause of the native Windows crash.

The [guarded Windows launcher](wine-ard/README.md#independent-windows-control)
disconnects on a sharing mismatch. Windows Python 3.11 under the patched
Wine runtime completed two allocation cases and kept four sharing cases
open. The original runtime had six open cases. Both runs removed the
temporary user key. The standard-user warning branch was also simulated.

### Native DuckDB comparison

Run `20261230T213718.412723Z` used the [guarded launcher](wine-ard/README.md#independent-windows-control)
from `bdd6d8f` on Windows build 22622 x64. Run `20261230T220337.147034Z`
used the same launcher on Debian 13 amd64 with stock WineHQ Devel 12.0-rc3
in a fresh, isolated prefix without DLL overrides. Both sessions reported
elevated access. The launcher and DuckDB ODBC 2.0.1.0 x64 DLL hashes matched
the verified kit. Each of the six children connected to the in-memory
database on each platform. Both parents confirmed temporary HKCU tree removal.

| Cases | Windows x64 | Stock Wine 12.0-rc3 x64 |
| --- | --- | --- |
| Manager allocation and free, regular and Std | Both passed and cleaned up | Both failed at allocation with `SQL_INVALID_HANDLE` |
| Direct shared ARD, two release strategies | Both observed 2 and 4 | Both observed 2 and 4 |
| Manager shared ARD, two release strategies | Both observed 2 and 4 | Both failed at allocation with `SQL_INVALID_HANDLE` |
| Total | 2 passed, 4 open | 0 passed, 6 open |

Both initial sizes were 2 and 3. Wherever attachment succeeded, the
first size stayed at 2 when the second changed to 4. The guard disconnected
before the planned detach or release. Native Windows therefore matched the
private Wine patch on all six classifications. The standalone client
also confirmed return −2 and a null descriptor for both entry points on
stock Wine 12.0-rc3. Repeating each entry point with the ODBC debug
channel confirmed that the connection handle returned for type 2 was
the same one used for the successful connection and as input for type 4.
Both traces showed successful disconnect and cleanup. These results
isolate the allocation problem in Wine. They cannot explain the [Windows access violation](#native-windows-and-wine-comparison)
after shared descriptor release. Retain explicit detachment for SQLiteODBC-CIS
on the affected Windows manager. Use a control that first demonstrates
sizes 4 and 4 when investigating that separate issue.

### WineHQ bug 61161

[WineHQ #61161](https://bugs.winehq.org/show_bug.cgi?id=61161) records the
DuckDB allocation failure on Wine 11.0 and 12.0-rc3. The
[public attachment 83293](https://bugs.winehq.org/attachment.cgi?id=83293)
matched the original ZIP byte for byte (5,126 bytes, SHA-256
`5a4c842c7283dd4c3b97ff421b110ed0bae2b5be16c3251293281410b3208705`).
It contains four ODBC traces, two console captures and two control log
excerpts. The patch and test clients remain local experiments.

In the two 12.0-rc3 ODBC traces, compare lines 7–9, 36–38 and 40–41.
Each process uses its own connection handle. Within each process that
handle works for connect and disconnect, but explicit descriptor allocation
returns −2. The [stock Wine retest](wine-ard/README.md#recheck-stock-wine)
covers this allocation failure independently of the native Windows release issue.

## Alpha.4 manager comparison

[Procedure and result codes](README.md#windows-manager-comparison).
The first comparison uses the accepted Alpha.3 DLLs from `1cdb48d`.
No driver rebuild, registration change or production DSN was involved.
The test kit has plan SHA-256
`b061de2e9735dc94d5c3575b57c23018527c98054e86cc30c30a22ca9c871449`.

### Wine 10 on Debian

A private win64 prefix with x86 support used Debian Wine 10.0
(`10.0~repack-6`). The result was identical on x64 and x86. The
controller completed all 18 cases with **10 passes and 8 open results**.
Exit 2 preserved those failures. Direct checks used the installed DLL.

| Case | Observed on each architecture |
| --- | --- |
| Direct and manager `info` | Both returned `00.13.0000` in 20 W bytes. The ANSI manager control returned `03.80.0000` in 10 bytes. |
| Manager `W` | The standalone Unicode client passed. |
| Manager `A` and `WA` | Both timed out at `SQLGetInfo(SQL_DRIVER_VER)` after 20 seconds. The W call in `WA` succeeded first. The original clients reproduced this at 12 seconds too. |
| Direct `explicit` and `implicit` | Both restored the original array sizes, executed and fetched through each statement and passed cleanup. |
| Manager `explicit` and `implicit` | Both failed earlier at `SQLAllocHandle(SQL_HANDLE_DESC, dbc, ...)` with `SQL_INVALID_HANDLE`. Neither reached descriptor release. |

The [Wine 10 ANSI fallback](https://github.com/wine-mirror/wine/blob/wine-10.0/dlls/odbc32/proxyodbc.c#L2699-L2764)
calls the [manager W entry point](https://github.com/wine-mirror/wine/blob/wine-10.0/dlls/odbc32/proxyodbc.c#L6333-L6373)
with the driver's connection handle. This is a plausible explanation for
the timeout when the driver only exports the W function. The
[Wine 11 source](https://github.com/wine-mirror/wine/blob/wine-11.0/dlls/odbc32/proxyodbc.c#L3156-L3166)
dispatches to the driver's W function. The [WineHQ reruns](#winehq-on-debian)
completed both ANSI cases on each architecture.

The [ODBC allocation contract](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlallochandle-function?view=sql-server-ver17#allocating-a-descriptor-handle)
associates an explicit descriptor with the connection. The
[Wine 10 manager](https://github.com/wine-mirror/wine/blob/wine-10.0/dlls/odbc32/proxyodbc.c#L589-L606)
checks for a statement handle here. The same check appears in the
[Wine 11 source](https://github.com/wine-mirror/wine/blob/wine-11.0/dlls/odbc32/proxyodbc.c#L621-L634).
This explains the early allocation error. Keep using the standard
connection handle in the test.

### WineHQ on Debian

Both reruns used Debian 13 amd64, independent win64 prefixes with x86
support, the same combined Alpha.3 installer and the [same 18 cases](#alpha4-manager-comparison).
The two driver hashes matched the plan before and after each run.
The Wine managers all reported file version `3.520.6301.0`. For each
WineHQ run we also compared both installed `odbc32.dll` files with the
corresponding x86 and x64 files from the selected Wine distribution.

| WineHQ packages | UTC run | Passed | Open |
| --- | --- | --- | --- |
| Stable 11.0 (`11.0.0.0~trixie-1`) | `20261230T210711.225744Z` | 14/18 | Four descriptor allocations |
| Devel 12.0-rc3 (`12.0~rc3~trixie-1`, unpacked separately) | `20261230T210910.996693Z` | 14/18 | Four descriptor allocations |

On each build the four former timeouts passed. The unsuffixed ANSI
`SQLGetInfo(SQL_DRIVER_VER)` returned `00.13.0000` in 10 bytes on both
x86 and x64, alone and after a 20-byte W result on the same connection.
The tests do not call the separate `SQLGetInfoA` export.

The other 14 cases matched Wine 10 on each build. Direct calls restored
array sizes 2 and 3 and fetched 17 and 23 with both release strategies.
Through the manager, `SQLAllocHandle(SQL_HANDLE_DESC, dbc, ...)` still
returned `SQL_INVALID_HANDLE` (`-2`) before sharing or detaching any ARD.
Both controllers exited with 2. A Wine retest of release needs a manager
that first accepts descriptor allocation on the connection.

### Native Windows and Wine comparison

Native run `20261230T204844.637109Z` used the Alpha.4 clients from
`80556a1` on Windows build 22622 with Python 3.14.11 and both installed
Alpha.3 drivers. The x86 and x64 manager files reported version
`6.2.22621.1`. The session was elevated. The launcher verified the two
DLL hashes before and after the run. The plan and DLL hashes matched
the [Wine run](#wine-10-on-debian).

All 18 children reported a result on each system. Each row applies to both
x86 and x64. The two Windows exceptions occurred in separate test processes.

| Cases per architecture | Windows | Wine 10 | [WineHQ 11.0 and 12.0-rc3](#winehq-on-debian) |
| --- | --- | --- | --- |
| Direct W version, manager W version and ANSI manager control | All three passed | All three passed | All three passed |
| Manager ANSI version alone and after W | Both passed | Both timed out | Both passed |
| Direct ARD with and without prior detachment | Both passed | Both passed | Both passed |
| Manager ARD with prior detachment | Passed | Allocation failed | Allocation failed |
| Manager ARD without prior detachment | Access violation on the first statement after release | Allocation failed | Allocation failed |
| **Total for both architectures** | **16/18** | **10/18** | **14/18 on each build** |

On Windows `SQL_DRIVER_VER` was `00.13.0000` with 10 ANSI bytes and
20 W bytes, including W followed by ANSI on one connection. The ANSI
control requested `SQL_ODBC_VER`, a different value. These tests do
not exercise the separate ANSI diagnostic field length exceptions.

In both failing Windows children the original array sizes were 2 and 3.
Both statements saw 4 while sharing an application row descriptor (ARD).
`SQLFreeHandle` returned success. The last marker was
`STEP restore statement 1`, immediately before
`SQLGetStmtAttrW(SQL_ATTR_ROW_ARRAY_SIZE)`. Both exited with
[access violation `0xC0000005`](https://learn.microsoft.com/en-us/shows/inside/c0000005)
before reporting the first restored size or executing any SQL. With
explicit detachment, and on both direct paths, the sizes returned to
2 and 3, both statements fetched the expected values 17 and 23, and
cleanup passed.

This reproduces the [managed release problem](../COMPATIBILITY.md#windows-shared-ard-lifetime)
on both architectures. The new logs identify the last operation without
a fault stack. They do not identify the faulty component. Keep the
driver's automatic restoration and the client workaround. Compare a
different Windows manager build or an independent driver before
attributing the failure. Wine's allocation failure cannot validate
the Windows release path.

## Windows 0.13.0-alpha.3 package pair

The [pair procedure](WINDOWS-TRANSITIONS.md) was exercised on Debian
with an isolated Wine x64 prefix and x86 support. Both local installers
used bundled SQLite and an unsigned NSIS bootstrap. The candidate came
from clean signed commit `1cdb48d5ed24deb862ca362e77c46eb2ff530140`.
The previous [Alpha.2.1 package](#windows-0130-alpha21-combined-package)
came from `e7758bab1fd85bb08b11d13c0c0640df01fbd7a6`.

| Input | SHA-256 |
| --- | --- |
| Previous package index | `f70edf6b03a5ab88dfc613fc83df20b789c11556b09931e21c1b03ce648cf68b` |
| Candidate package index | `831db2320482fe788dddd5f11de878484644eb7e65828267b753f749d27c6044` |
| Candidate x64 DLL | `985f0498f4a410c9ba4874499dc5092545567ed9aaa189510716124076c61eef` |
| Candidate x86 DLL | `17460a4e1a52fdb892ed60b728e9c2307fe47647fc4cd9562d8fceb656b13cc0` |
| Launcher | `24efe7701ac8afe60b8f4649bfa158132f9f00d4f5fb2bb663dafb4edf2ab2d3` |
| Transition plan | `9ced8b38f16d7f32b91e908efb0d283514d55f8f4eb0c910d28017ca39d1e6e9` |

- The package check covered 15 native binaries and six shared documents.
  Both SQLite shell patches were applied to a build copy. ARM64 had
  static checks only.
- The Wine installer suite passed version checks on both architectures,
  changes to installed components, both removal orders, refusal of an
  interrupted removal, rollback on a locked file and successful removal
  after releasing the file. Snapshot creation, publication and rollback
  passed across x86 and x64.
- A separate Wine trial used real silent setup and removal operations.
  The sequence was Alpha.2.1 → Alpha.3 → Alpha.2.1 → Alpha.3.
  The same x64 User DSN returned `9007199254740993` on all four
  read-only `SQLConnectW` opens with the expected DLL loaded. Its
  registry values, list entry and database SHA-256 stayed unchanged.
  The trial compared all 16 installed payloads with each package,
  captured both generated uninstallers and confirmed their hashes on
  reinstallation. Both candidate CLIs passed terminal input (nine
  single prompts each, including three empty lines), multiline SQL,
  Unicode and redirected output. This trial did not exercise UAC.
- Offline replay passed for the earlier Alpha.2 to Alpha.2.1 pair and
  this pair. For each pair the controller exercised 42 combinations,
  including normal and elevated accounts, missing registration, an
  already installed target, recovery, both real 17-file trees and
  failure injection. A missing or extra file, changed DLL, changed
  uninstaller or incorrect component selection stopped removal. A
  changed DSN or database after removal stopped setup. Registry, wizards
  and connection calls were simulated in replay.

### Native Alpha.3 cycle and interrupted regression

Windows build 22622, x64 Python 3.14.11, ACP 1251 and Russian regional
format. Run `20261230T195129.255456Z` matched the package and transition
digests above. The console was elevated. The controller issued a warning
and continued. This run does not establish standard-user access.

| Installed version | Step | Result from the same temporary User DSN |
| --- | --- | --- |
| Alpha.2.1 | Before removal | Exact x64 driver, read-only, `9007199254740993` |
| Alpha.3 | Upgrade | Same driver path, mode and value |
| Alpha.2.1 | Rollback | Same driver path, mode and value |
| Alpha.3 | Return | Same driver path, mode and value |

The three changes passed the 17-file and component checks, including the
expected uninstallers and both registry views. All four `SQLConnectW`
calls used the same test name. The controller checked the registry
values and DSN list entry during the cycle and confirmed cleanup at the
end. The retained database SHA-256 matched the original
`b3ccdaf35ee2fb30623e3313f5e95ed3c910501412219947658088dc3f3c0f19`.
An independent read-only check returned `ok` from `PRAGMA integrity_check`
and one integer row with the exact marker. This result covers the
temporary DSN and database only. It does not explain the
[earlier interrupted removal](#alpha2-upgrade-preflight).

**The transition passed. The overall command ended with `FAIL cycle`.**
Identity passed for both versions. The installed snapshots, six catalog
paths and all 120 CHAR cases passed across x86 and x64, both StepAPI
settings and both conversion modes. The next international test rejected
the x64 DLL in `20261230T195219.235282Z`. Its logged digest exactly
matched the candidate above. The controller omitted the new pair from
the combined-package lookup. The test consequently searched the root
of the manifest for `sqlite3odbc-cis.dll` instead of using
`x64/sqlite3odbc-cis.dll`. Offline reproduction with the original
kit and the real DLL confirmed the error. The [continuation](#native-alpha3-acceptance-completed)
used the same installed driver.

The corrected test controller passed offline replay with both actual
trial installations. Eight additional cases covered
[`resume-international`](WINDOWS-TRANSITIONS.md#recovery) with a normal
and elevated account. Only the intact candidate reached the remaining
checks. A missing installation, the previous version and a changed DLL
all stopped without a wizard. Separate lookup tests accepted the expected
x64 payload and rejected an x86 registration or a substituted DLL.
The native continuation followed the offline replay.

### Native Alpha.3 acceptance completed

**Pass across two runs.** The [first run](#native-alpha3-cycle-and-interrupted-regression)
established the uninterrupted upgrade, rollback and return. The second
run on 2026-12-30 UTC completed the remaining checks on that installation
without setup or removal. Keep both logs. The second run alone does not
prove the transition.

| Evidence | Result |
| --- | --- |
| Controller | Signed test revision `e88b47be9d16c2bae5a628f63aeec7f84e4e4d2f`, [resume-international](WINDOWS-TRANSITIONS.md#recovery), plan SHA-256 `8ac7e4abdbf604028687781096412d41243f8880b41773df1191d7341792627b` |
| Station | `20261230T202218.563189Z`, Windows 22622, 64-bit Python 3.14.11, elevated, ACP 1251 and Russian regional format |
| Installed package | Same Alpha.3 build `1cdb48d`, both registered DLLs and uninstaller matched, all 17 files and component mask 31 verified |
| International | `20261230T202219.478875Z`, 70 samples and 33 comparison pairs through direct W and manager W/A with StepAPI off and on. Custom settings, StrictOEMCP isolation and eight active code page cases passed. |
| Runtime | x86 and x64 manager A/W with both StepAPI settings. All 38 x64 stages and 42 process recovery cases passed. The 92 runtime inputs were unchanged. |
| Diagnostics and CLI | All three x64 reports matched the installed revision and `00.13.0000`. Both file modes verified metadata, Unicode, exact BIGINT, commit, rollback and cleanup. Both installed CLIs passed pipes, multiline input and escaping. |
| UI | `20261230T202837.518688Z`, English desktop at 120 system DPI. Both architectures passed system ICU comparisons. The original language setting was restored. All six English automatic and German Settings captures showed readable text and complete controls for the x64 DSN dialog and x86/x64 DBC tools. |

Review of 142 logs found no unexpected failures. The three known
Windows ANSI diagnostic length exception counts remained 6, 9 and 42.
Automatic fallback on an unsupported display language, additional DPI
settings and standard-user access remain outside this run. The shared
descriptor tests here used the documented manager workaround. Implicit
release through the manager remains a separate investigation.

## Windows 0.13.0-alpha.2.1 combined package

Local test build from `e7758bab1fd85bb08b11d13c0c0640df01fbd7a6`
with `CIS_BUILD_VERSION=0.13.0-alpha.2.1` and `SQLITE_SOURCE=bundled`.
The [combined installer](../../docs/BUILDING.md#build-the-combined-installer)
was built from a clean tree. The package SHA256SUMS file has SHA-256
`f70edf6b03a5ab88dfc613fc83df20b789c11556b09931e21c1b03ce648cf68b`.
The build recorded both SQLite 3.55.0 Windows patches in order
(`0001-windows-console-color`, `0002-windows-console-input`). The original
SQLite files were unchanged. Compared with the earlier keyboard test
binaries, the x64 and x86 CLIs differed only in PE timestamp and checksum
fields. ARM64 matched byte for byte. Native ARM64 execution remains open.

- Wine passed component changes, locked rollback, both removal orders,
  and an upgrade and rollback from the preceding Alpha.2 package with
  the DSN preserved. Both installed CLIs passed pipe and terminal input.
- On Windows build 22622, run `20261230T150539.334205Z` passed the upgrade
  from Alpha.2, both registry views, 17 installed files, the 38-stage
  x64 runtime suite including 42 recovery cases, the memory probe and
  both file modes, and x64 and x86 CLI pipe, multiline and escaping tests.
  The elevated session produced a warning. Standard-user access was not
  exercised in this run.
- International tests passed for 70 samples and 33 comparison pairs
  in direct W and manager W/A with both StepAPI settings. The UI and
  ICU checks passed on both architectures with an English desktop at
  120 DPI. Fallback on an unsupported display language and a separate
  visual layout inspection were outside this run.
- In the first [keyboard run](README.md#windows-keyboard-input) both
  screenshots showed correct command output but zero empty main inputs.
  Repeat `20261230T151222.516537Z` closed that gap on the **installed**
  copies. CMD x64 showed 23 single prompts including 17 empty inputs.
  CMD x86 showed 25 including 19 empty inputs. Both had three blank
  continuation lines, a single prompt per line, `42`, `Привет|6` and
  `PLAIN_OK` after `.prompt --no-color`. Both screenshots agreed with the
  screen checks and operator confirmations.
- Both CMD alone and CMD with SQLite exited with zero and changed
  console modes from `(503, 3)` to `(487, 7)`. The harness restored and
  verified `(503, 3)` after each invocation.

## Windows 0.13.0-alpha.2 local checks

Source `d07d6a5b7c748123984a03d8efd353439e65fad7`, local unsigned packages.
Reproduce with the [Debian build guide](../../docs/LOCAL-BUILDS.md) and
the [prompt checks](README.md#sqlite-shell-prompts). Each digest below
covers the package's SHA256SUMS file.

| Package | SHA-256 |
| --- | --- |
| x86, x64 and ARM64 | `dc11884a231bf1b9bd848e58c7bb9a84c062204a416d5ea997be35e9b30c8052` |
| XP x86 and x64 | `624ce335759c4ff7f3893a1728bc7e0b8d50ec4366a35c266474c699411f3514` |
| 98 and 2000 x86 | `d7c675475f8fe9265eabf6d17f78f8a8b62517f1f6697cc82c386affd1386742` |

- The combined package passed inspection of 15 programs and six shared
  documents, dialogs, PE imports and exports. All three current targets
  recorded the same [SQLite 3.55.0 patch](../packaging/patches/sqlite/3.55.0/series.json).
  The staged `shell.c` hash was
  `ee58d8a728a908d058eb16d0f2ffdc70e333f310f0ded4477a3fe3d0099a0a98`.
  All three CLIs import GetConsoleMode and SetConsoleMode.
- Under Wine, both current x86 and x64 CLIs produced zero ESC sequences
  on redirected default output. Forced interactive main and continuation
  prompts, `NO_COLOR`, explicit prompts, `.prompt --color` on a pipe,
  SQL result escaping and batch output passed. A compiled Win32 mock
  covered refused changes and cleanup. These checks cannot show what
  a real Windows terminal draws.
- The combined installer under Wine passed changes to the selected
  components, both removal orders, architecture refusals and rollback
  with an open DLL. Both installed clients verified the wide version,
  legacy setting and reconnect. Cross-architecture snapshot publication
  and rollback passed.
- The experimental packages selected an empty series for 3.53.4.
  Wine exercised the 98 and 2000 drivers, temporary registration,
  manager A/W and removal. The 2000 CLI also passed WAL and exact BIGINT
  checks. The 98 package does not have a SQLite shell.
  XP x86 passed in both prefix types. XP x64 passed in the 64-bit
  prefix. The suite covered installed ODBC, portable DLLs, the CLI,
  DBC conversion, snapshots, duplicate setup and locked-file removal.
  Use a UTF-8 host locale for Wine. With `LC_ALL=C` the Cyrillic DBC field
  argument failed on 2000 and XP. The same binaries passed under
  `LC_ALL=C.UTF-8`.

Keep native x86/x64 console rendering, native ARM64, actual old systems
and the laptop upgrade separate from the Wine results. For the next
native comparison run the [ODBC probe](../../docs/TROUBLESHOOTING.md#check-a-connection-without-a-dsn)
and take one screenshot per architecture with `--console --windows-vt`.
Check the original console mode after each child, including the SQL
error case.

### Alpha.2 upgrade preflight

The first laptop attempt stopped before the uninstall wizard. The
administrator warning allowed execution to continue. The controller
omitted the x86 and x64 copies of `cis-snapshot.exe` from its expected
Alpha.1 inventory. No sharing violation was reported.

The corrected controller includes both tools on both sides of the
transition. Offline checks reproduced the original failure with both
access levels. The corrected checks accepted the 17-file layout for
each package and rejected an extra file, a missing executable and a
changed executable before removal. These simulations used the package
files, simulated Windows registry and account data, and recorded
uninstaller hashes.

On Windows build 22622 the corrected controller ran in an administrator
PowerShell session with 64-bit Python 3.14.11. It issued one warning and
verified the actual 17 installed files, both registry views, Alpha.1
identity and the temporary User DSN before starting the removal wizard.
This confirms the startup fix. Standard-user rights cannot be inferred
from this run.

Removal paused on Windows error 32 for the empty `x64` folder. The
operator closed an open SQLite terminal and continued in the same
wizard. After removal the first temporary DSN no longer matched the
expected list entry. The log confirms cleanup but does not distinguish
a missing entry from a changed value or identify its cause. **Preservation
across that removal remains open.** No production DSN was tested.

The retry detected no registered installation, skipped removal and
finished with `PASS Alpha.2 resumed setup and regression`. A new
temporary User DSN and its marker survived setup. Cleanup passed.
Both installed driver hashes matched the local package. ANSI and wide
version checks, legacy override, reconnect, x86/x64 snapshot utilities,
international tests, 38 runtime stages and 42 process recovery cases
passed. Expected ANSI diagnostic field-length failures remain recorded.
The UI test restored the original language and passed system ICU checks.
Fallback with an unsupported Windows display language and visual layout
remain separate checks.

The x64 ODBC probe used pyodbc 5.5.0 with SQLite 3.55.0. The memory and
both temporary file runs matched the build revision. With StepAPI off
and on the file probes passed catalog, Unicode, exact BIGINT, commit,
rollback and cleanup checks.

The x86 and x64 console checks passed on the same Windows host.
Redirected prompts, forced plain output and batch output passed.
For each executable the visible trial started and ended with mode
`0x3`. Children restored `0x3` after the default, plain and intentional
SQL error cases and `0x7` after the inherited VT case. Exit 1 was
expected only for the SQL error. The PowerShell screenshots show
colored prompts in A and C, plain prompts in B and `42|OK` in all
three cases on both architectures. No raw escape codes were visible.
Separate Command Prompt screenshots show the colored transient
database banner and prompt for both x64 and x86. Each terminal
started in its installed architecture folder. Close both windows
before removal, even after exiting SQLite.

An independent replay in a disposable 64-bit Wine prefix used the same
two installers and checked both generated uninstallers by hash. The
temporary DSN, its list entry and marker hash survived silent removal
and setup. SQLConnectW opened the marker on each side. This did not
reproduce the interactive Windows interruption.

The [lock guidance](../../docs/TROUBLESHOOTING.md#find-a-windows-lock)
and automatic process lookup belong to a later wizard. The Alpha.1
uninstaller displayed only the path and Windows error. The separate
installer tests simulated process names, PIDs, missing APIs and lookup
failures. A local rebuild with the same driver payload passed both
removal orders, rollback with a held DLL and final removal after release
in Wine. Live Windows process identification remains to be verified.

### Windows keyboard follow-up

On build 22622 a later manual x86 Command Prompt test showed two main
prompts per line after `.help`, empty Enter and `.version`. The earlier
color checks exercised real output with redirected stdin.

The [keyboard test](README.md#windows-keyboard-input) uses the second
versioned patch from `1eefed34c12d247cf9f963048a399258cae70a0e`.
The verified portable pair has `SHA256SUMS` digest
`97b87976ca6753b7305e4f10d23a88611f5118aa6216b88483248660257adfa0`.
All three current Windows binaries import ReadConsoleW. The original
x86 control in Wine stalled on the first empty Enter. The new x86
and x64 programs each produced nine single prompts in a Wine
pseudoterminal. Multiline SQL, Cyrillic, Japanese, a surrogate pair,
long lines and recovery after a deliberate SQL error passed.
Redirected input, plain output and result escaping passed separately.

On Windows build 22622, the final elevated PowerShell run on 2026-12-30
(14:15:15 UTC) passed visual review for both x64 and x86. The operator
confirmed extra empty Enters between commands. Each prompt was on its
own line. Both version lines matched the CLI bitness, multiline SQL
returned `42`, Cyrillic returned `Привет|6`, and `.prompt --no-color`
left plain prompts and `PLAIN_OK`. Both CLIs exited with code zero
and restored the console modes. Both visual answers were Y.

The final PowerShell log remains `OPEN` for screen inspection. The runner
expected exactly nine main prompts and scanned only 32 rows. Its shell
argument only labeled the run. The CMD-labeled screenshots show PowerShell,
including an x86 session that exited before the SQL checks. The earlier
syntax errors followed incomplete multiline input. The corrected sequence
above passed. The revised runner explicitly launches the requested shell.
Both CLIs passed a Wine `cmd.exe` pseudoterminal check with six empty
main inputs.

On the same Windows station at 14:31:10 UTC, runner `10da928` explicitly
started System32 `cmd.exe /d /q /c` from elevated PowerShell. Both
verified CLIs displayed single prompts, matching version lines, `42`,
`Привет|6` and `PLAIN_OK`. The operator confirmed both screenshots.
x86 passed with nine main prompts, three blank main inputs, one blank
continuation, exit zero and unchanged modes `(487, 7)`.

The combined log is **FAIL**. For x64 the input and output mode pair
changed from `(503, 3)` to `(487, 7)` across CMD and SQLite together.
The mouse input bit cleared and the VT output bit was set. The old
runner returned before checking the exit code or screen. The screenshot
shows two blank main inputs.

**CMD mode control passed on x64.** On 2026-12-30 at 14:43:30 UTC,
runner `6492f69` started `cmd.exe /d /q /c exit 0` and then the same
shell with the verified x64 CLI from elevated Windows PowerShell.
Both runs started at `(503, 3)`, ended at `(487, 7)` and exited with
code zero. After each run the harness restored and verified `(503, 3)`.
CMD alone reproduced the change on this station. SQLite left no
additional change in the measured input or output flags.

The x64 screenshot shows single prompts, `42`, `Привет|6`, plain output
after `.prompt --no-color` and `PLAIN_OK`. The operator answered Y.
The overall keyboard result remains `OPEN` because this run recorded
zero blank main inputs. For a full automated x64 CMD pass, repeat the
[keyboard test](README.md#windows-keyboard-input) with `--arch x64`
and press Enter on three empty lines before `.version`. Native ARM64
remains unverified.

## Windows 0.13.0-alpha.1 driver identity

The local [combined build](../../docs/BUILDING.md#build-the-combined-installer)
used source `4875886546b30072a4059571367cd32eb8d2cb1c`. SHA-256 of the
package SHA256SUMS file
`0373676281297d4157c0464b2d0e713f4e97a721b45c7b7eb9c380ace63ee129`.
All three architectures passed package inspection. The x64 [dialog tour](../../docs/WINDOWS-GUI.md)
shows the actual Wine dialogs on a virtual 96 DPI desktop.

To repeat the interactive check with a new test DSN, start with the
[Capture sample](../../docs/CAD.md#capture-table) on an existing file.
Configure the file as read-only and leave all overrides off. Use a
client that exposes SQLGetInfo and can request a connection prompt.

1. Check that **Advanced → Report version 0.99991** starts off.
   Enable it and save. Reopen the DSN, verify the saved checkmark and
   cancel. Connect by name. Expect `0.99991` from SQL_DRIVER_VER.
2. Disconnect and connect with an explicit `LegacyDriverVer=0`.
   Expect the numeric package version in the [ODBC format](../ODBC_API.md#identify-a-loaded-driver).
   Disconnect and request a prompt using only the DSN. Clear the same
   checkmark, click OK and verify the numeric version again.
3. Reconnect by name alone. Expect the saved legacy value. Check the
   full build and revision against the manifest independently of this
   preference. Remove the temporary DSN after closing the client.

On the x64 DLL a disposable ConfigDSN profile and direct SQLConnectW
and SQLDriverConnectW calls passed these policy transitions. The values
were 0.99991 (14 bytes) and 00.13.0000 (20 bytes) via SQLGetInfoW.
Short buffers reported truncation. The one-time prompt preserved the
saved setting. The language checks passed for all seven catalogs.

The full [Wine installer test](test_wine_installer.py) passed in a private
Wine 10 prefix. Both installed clients checked the loaded DLL, SQLGetInfoW,
the two SQL functions, StepAPI off and on, and reconnecting on the same
handle. The run also covered component changes, the CLI, cross-architecture
snapshot rollback, locked files, refusal paths and complete removal.
ARM64 had static checks only.

**Wine ANSI limitation.** In separate x86 and x64 processes, the manager's
unsuffixed ANSI SQLGetInfo call for SQL_DRIVER_VER timed out after 8 seconds
following a successful W call. This happened on each architecture with
both the stable 0.12.0 DLL and the alpha DLL under Wine 10. The explicit
SQLGetInfoA alias is a stub there. The comparison cannot establish the
cause of the timeout. See the [WineHQ reruns](#winehq-on-debian) for the
results with newer managers and the Alpha.3 driver.

### Native upgrade and version queries

Run `20261230T060834.805031Z` upgraded the accepted 0.12.0 installation
to the local alpha on Windows build 22622, x64 Python 3.14.11, ACP 1251
and LCID 0x0419. Both architectures passed the native manager comparison.
Each client tried W only, ANSI only and W followed by ANSI on the same
connection. The lengths below exclude the terminator.

| Installed package | SQL_DRIVER_VER | ANSI bytes | W bytes |
| --- | --- | --- | --- |
| 0.12.0 | `0.99991` | 7 | 14 |
| 0.13.0-alpha.1 | `00.13.0000` | 10 | 20 |

Both alpha clients passed the legacy override, reconnect and SQL build
checks. The temporary User DSN and marker survived the upgrade. Both
registry views and the installed files matched. All 38 runtime stages
passed and 89 inputs were unchanged. The known manager diagnostic length
exceptions stayed at 6, 9 and 42. The international suite and both ICU
checks passed. The UI test restored the original language. English fallback
on an unsupported display language remains open.

The first two attempts stopped before removal because the station wrapper
rejected an elevated PowerShell window. The revised wrapper logged a
warning and preserved package checks. This run used administrator access
and does not establish standard-user access. Recovery files were verified
without performing a downgrade.

### SQLite shell color investigation

The initial x64 PowerShell session showed literal color codes in the
prompt before entering the [manual CAD SQL](../../docs/CAD.md#create-the-table).
In the supplied SQLite 3.55.0 `shell.c`, the Windows `wmain` branch
that enables virtual terminal processing excludes `__MINGW32__`.
Neither packaged x86 nor x64 shell imports `SetConsoleMode`.

The [pipe test](README.md#sqlite-shell-prompts) passed on Linux amd64
and under Wine 10 with the x86 and x64 Windows executables. Each default
multiline run emitted ten ESC sequences. `NO_COLOR=1` and
`-cmd '.prompt --no-color'` eliminated them. `-escape off` alone kept
the same prompt and passed a raw control byte in the synthetic result.
The x64 shell also produced the expected rows for both demo files under
Wine, including the restart with an empty Capture file.

Native run `20261230T063442.838971Z` on Windows build 22622 confirmed the
same byte tests for both installed executables. The shell inherited no
custom prompt or NO_COLOR variables. A screenshot of the x64 console
confirmed the following results with the same in-memory query each time.

| Check | Output mode | Prompt | Result |
| --- | --- | --- | --- |
| A. Default | 0x3, VT off | Literal escape sequences | `42\|OK` |
| B. `.prompt --no-color` at startup | 0x3, VT off | Plain, readable | `42\|OK` |
| C. Default with VT processing | 0x7, VT on | Green version and cyan database name | `42\|OK` |

The wrapper restored and read back mode 0x3. The difference between
A and C was the VT output flag (0x4). The [interactive test](README.md#sqlite-shell-prompts)
needs no registry, code page, DSN or database change.

### Manual CAD examples on Alpha.1

The [manual recipes](../../docs/CAD.md) were exercised with the installed
x64 driver on Windows build 22622. The initial Capture DSN check found
a missing User DSN and then missing General protections. With both
protections saved, the `065916` Capture and `075111` Altium checks on
2026-12-30 UTC passed. Each connection reported read-only, the candidate
identity, the PartNumber primary key and the two expected rows. The ODBC
Precision filter selected R-010 alone. The full run below also verified the filter in Capture.

| Evidence | Result and boundary |
| --- | --- |
| Capture CIS | Explorer showed both parts and the resistor preview. Property Editor showed R18 with R-047, 47k and RES_0805 and R19 with R-010, 10k and RES_0603. Both descriptions, PartType and Note matched. The screenshots do not establish a save and reopen. |
| Configuration | ORCIS-6245 and ORCIS-6250 accompanied SQLSTATE 25006 and SQLite 8. A write was refused. The earlier database lacked TMPPRTS and automatic temporary numbering was checked in the dialog. The saved DBC had the flag off. No SQL trace identified the statement. |
| Altium Designer 22.9.1 | The saved DbLib enabled Resistors over MSDASQL. The panels showed both key selectors set to PartNumber, five field mappings and both complete rows. A default PartValue was visible without a corresponding saved FieldMap. After reopening, both records, the checked table and both key selectors were visible. |

The first `finish` stopped at `PartType Ignore` before checking Altium.
Its fixed four-transfer expectation rejected a valid six-transfer DBC.
All seven fields were marked browsable. Only document links should be
marked. The independent [document checker](check_cad_examples.py) accepted
the saved transfers with a warning and verified the DbLib separately.
The original `clean` only checked for absent DSNs. It failed because
DemoCapture was still registered. No automatic removal was attempted.

Both database hashes matched their pre-client checks. The revised SQL
adds an empty TMPPRTS with the [fixture schema](ORCAD-CIS-FIXTURE.md).
The separate full example adds PSpiceModel and Datasheet. The Linux
amd64 Alpha.1 driver read copies of both returned databases and the new
nine-column example with read-only DSNs through both the bundled and
system unixODBC managers.

### Full Capture configuration

The follow-up on 2026-12-30 UTC used the same driver and a separate
[full catalog](../../docs/CAD.md#full-capture-example). The revised
`finish` passed both original connections and saved documents at 08:20.
The starter retained its warning about seven browsable fields.

- At 08:26 and 08:51, the native read-only checks returned nine
  SQL_VARCHAR(64) fields, both model strings, both document paths,
  the expected key and filtered row, and zero TMPPRTS rows.
  The database SHA-256 was unchanged before and after Capture.
- The wizard reported TMPPRTS present. Automatic temporary numbering
  was disabled in Administrative Preferences and in the saved DBC.
  The previous write error was not observed. The successful run changed
  both setup conditions and does not isolate the attempted SQL.
- In [Configure Database](../../docs/CAD.md#transfer-links-and-visibility),
  PSpice_Model mapped to PSpiceModel (saved PropertyType 5).
  Only SchematicPart was excluded from transfer. Only Datasheet had
  Browse enabled. Value was the only key. **Description contains Precision**
  returned only R-010 in the UI.
- [After reopening](../../docs/CAD.md#verify-the-result), R20 (Z) had
  R-010, 10k, RES_0603, DEMO_R10K and the complete document path. R21
  (P and link) had R-047, 47k, RES_0805, DEMO_R47K and a clipped path.
  Neither image demonstrates opening the link or simulating a model.
  Both show an empty Implementation and type `<none>`.

The `full` controller stopped **after** the ODBC checks because it
forbade copying Datasheet to the schematic. The corrected document
checker accepts a named transfer or a catalog-only link, requires the
document to be the only browsable field and checks the exact model role.
Offline replay on the returned full DBC passed. At 09:11 UTC the revised
`full` check also passed on the native station with both transfers on.

### Russian column names in Capture CIS

[Walkthrough and screenshots](../../docs/capture/ru-RU.md) · [UTF-8 source](../../examples/applications/orcad/capture-ru.sql)

The separate **DemoCaptureRU** run used Windows build 22622, ANSI CP1251,
Capture CIS and the same installed x64 Alpha.1 driver on 2026-12-30.
Linux amd64 first returned all nine names and both rows through the system
and bundled managers. On Windows, `check-ru` at 09:13 UTC and `ru` at 09:32
both verified the read-only connection, SQLColumns, result metadata, the
primary key **Номер**, both complete rows and an empty TMPPRTS.

| Check | Observation |
| --- | --- |
| Database | The original and returned file matched SHA-256 `93c915bb8aec85a61082ffdce4dadea62e47b127828b31769dbb64aa2f2ff50d`. All nine fields reported SQL_VARCHAR (12), size 64. |
| Wizard and configuration | Pages 3–9 and Part Database displayed the expected Cyrillic names. Both views of the scrollable visibility list were reviewed. |
| Saved DBC | All nine source names matched the SQL file in order. Eight properties transferred, including six Russian names and two English destinations. Символ supplied the symbol only. Номинал was the linking key and Документ the only browsable property. Automatic temporary numbering was off. |
| Search | The ОПИСАНИЕ Contains Точный filter returned only R-010. The grid also showed unused headings. The populated values matched the selected row. |
| Property Editor | R24 showed R-010, 10k, RES_0603 and DEMO_R10K. R25 showed R-047, 47k, RES_0805 and DEMO_R47K. Both showed Проверка ё, Резистор and the document path. The description tooltips matched Точный 10к and Обычный 47к. |

The manual entry table matched all 18 stored values in the published
SQL example. Loading the UTF-8 file with the documented SQLite CLI
commands on Linux amd64 and under Wine with the x86 and x64 shells
returned both expected rows. Integrity, empty TMPPRTS and the Точный
substring check passed in each fresh database.

The screenshots establish the displayed text during this run. A separate
save and reopen of the Russian design, opening the link and running a
simulation were not verified. The final name check reported all four demo
DSNs still registered. It made no changes. Cleanup remains pending.

### Repeat the manager probe on native Windows

Use a Git build with [driver identification](../../docs/PLATFORMS.md#feature-requirements)
and its matching `build-info.txt`. On the [Debian build host](../../docs/LOCAL-BUILDS.md)
compile the two clients from the repository root.

~~~sh
i686-w64-mingw32-gcc -municode -static-libgcc -Wall -Wextra -Werror -o check-x86.exe cis-fork/tests/windows_installed.c -lodbc32
x86_64-w64-mingw32-gcc -municode -static-libgcc -Wall -Wextra -Werror -o check-x64.exe cis-fork/tests/windows_installed.c -lodbc32
~~~

1. Install the matching test build for both architectures on a test PC.
   Copy both clients and the package's build-info.txt into one new folder.
   Open ordinary PowerShell there. Set the actual installation directory
   below. Each process uses an in-memory database and no saved DSN.
2. Run the W probe first. Expect `PASS SQL_DRIVER_VER W` and exit code 0.
   Repeat the last command with `identity-ansi` in place of `identity`.
   Expect `PASS SQL_DRIVER_VER A/W` and exit code 0. Run the two probes
   separately. If one stalls, interrupt that client with Ctrl+C after
   15 seconds and record the mode, OS and architecture as unresolved.
3. Set `$arch` to `'x86'` and repeat the commands below it for the other DLL.

~~~powershell
$root = 'C:\Program Files\SQLiteODBC-CIS'
$arch = 'x64'
$meta = Get-Content .\build-info.txt
$pkg = ($meta -match '^package=') -replace '^package=', ''
$rev = ($meta -match '^commit=') -replace '^commit=', ''
$parts = [version](([string]$pkg).Split('-')[0])
$numeric = '{0:D2}.{1:D2}.{2:D4}' -f $parts.Major, $parts.Minor, $parts.Build
& ".\check-$arch.exe" "$root\$arch\sqlite3odbc-cis.dll" identity $pkg $numeric $rev
~~~

## Windows 0.12.0 draft acceptance

**Automated Windows, Capture CIS and Altium viewing checks passed.**
The [Altium edit diagnostic](#capture-cis-and-altium-results-for-the-draft) stopped before reopening.

The [signed tag](https://github.com/Igorbunow/sqliteodbc-cis/tree/v0.12.0)
points to `a27aafd5543b5695db7fc4ac17b9e5f8d1552469`. The
[release workflow](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52633550859)
produced 18 assets. Two downloads matched the same receipt, including
the GitHub asset IDs and all hashes. The tag, source commit and build
workflow were checked against GitHub attestations. The regular Windows
installer matched its copy inside the ZIP. Its self-signed test certificate
and the RFC 3161 timestamps were verified on the installer and 15 payload
binaries. This does not establish a publicly trusted publisher.

| Item | SHA-256 |
| --- | --- |
| Combined installer | `cb9e4679fbe66306f33b0d6452dc28153598b3b0ddf7603605bf2d02e852857e` |
| Windows package manifest | `af44fb772e1aaa7815b20cb06fcd9e881a6b14c48dbc077682a769118b09d693` |
| Installed x64 driver | `5ba5e93664a9af83145128b1a97fb81d556b67651608acad4a3a261d64265202` |
| Installed x86 driver | `38723eaaf3c71906d6e17fc6831b0068254b7b390561cc45f4e131a2b764a892` |
| Acceptance scripts and fixture manifest | `58168e3350a53b076a78094647a3cc73c3db8495427884db0488a209321c1f85` |
| UI and ICU test manifest | `fe2670db60c3cdb472d11f3d848f7242e3da2601fe98017f9f554d68291a5fb5` |

The signed installer passed in disposable Wine prefixes for x64 and x86.
The x64 run included installation of both architectures, component changes,
snapshot exchange, locked-file rollback and full removal. Both command-line
DBC converters reproduced the expected mapping of `EdgeTypes.Integer64`.
The XP, 98/2000 and macOS archives matched the individual build manifests
and passed static checks. This run did not execute the experimental files
on those operating systems. Keep the [RC3 results and limitations](#windows-0120-rc3-acceptance)
separate from this set of binaries.

### Native Windows results for the draft

The RC3 upgrade passed on Windows build 22622 with x64 Python 3.14.11,
ACP 1251 and thread locale 0x0419. The run IDs below are in UTC.

- `20261229T232946.920694Z` verified the installed x86 and x64 DLLs
  against the signed package, all tools and both registry views. The
  temporary User DSN survived the switch and was removed. Its marker
  was unchanged. All 38 x64 stages, 42 recovery cases and 120 CHAR
  cases across 15 code pages passed. All 88 runtime inputs were
  unchanged. There were zero mismatches in 17,010 foreign key
  deferrability checks. Known Windows manager ANSI diagnostic field
  length exceptions matched RC3 in each group (6, 9 and 42). ODBC
  and MSDASQL commit and rollback checks passed.
- `20261229T233004.976703Z` passed Custom and StrictOEMCP checks.
  Direct W, manager W and manager A with StepAPI 0 and 1 each passed
  70 samples, 33 comparison pairs and 12 canonical caseless pairs.
  All eight temporary DSNs were removed. Read-only verification on
  Debian confirmed all seven database hashes, SQLite integrity, 428
  stored values in binary order and 65 table and column name pairs
  on each of the four W paths.
- `20261229T233926.282792Z` passed 24 language selections across the
  x64 DSN dialog and both DBC editors. All six English and German
  images showed the help text and saved status. Cancel preserved the
  DSN, the test removed it and the original language was restored.
  System ICU 68.2.0.10 passed on x86 and x64. Automatic selected
  English on the English desktop (0x0409). Fallback from an unsupported
  display language remained open on this run.

The recovery package was verified. This run did not roll back to RC3.

### Capture CIS and Altium results for the draft

These sessions used the installed x64 DLL listed above and the
[original acceptance scripts](https://github.com/Igorbunow/sqliteodbc-cis/tree/557dc5990e8bd50c4bbceb7f589c31d7d29ccb13/cis-fork/tests).
The acceptance scope for Altium is viewing both tables. The separate
provider tests cover writes. All five returned databases passed SQLite
integrity and foreign key checks on local copies. The 23 session files
retained their original hashes.

- **Capture CIS 25.1, switch and insert** (`20261229T234456.308016Z`).
  The same temporary DSN opened A and then B, with three opens each.
  The observed markers were `A-N-003` and `B-N-003`. A stayed unchanged.
  B retained all original rows and committed one new 33k part with
  `TEST-375`, `Ёж`, integer `2147483648` and one matching TMPPRTS link.
- **Capture Contains** (same session). A separate read-only database
  retained all original rows. All six traced predicates and observed
  result sets matched the [reference cases](make_orcad_unicode_fixture.py).
  Both spellings of `резистор` returned three rows. The terms `ёж` and
  `еж` returned two and one respectively, `resistor` returned two and
  the missing term returned none.
- **Derive New Database Part** (`20261229T235453.283952Z`).
  With `BigIntAsText=1`, the operator reported `9007199254740993` and
  `9223372036854775807` in the list and the former in the form.
  One transaction inserted the derived 47k part and its link. SQLite
  stored `9007199254740993` as an integer. The separate ODBC update
  controls passed rollback and commit. Capture did not update an
  existing row through its UI. Both Capture sessions recorded DSN cleanup.
- **Altium Designer 22.9.1, viewing passed** (`20261229T235805.219534Z`).
  Four screenshots show the mappings and both tables in Plain.DbLib.
  Table Browser displayed `Резистор Ёж` for 47k, `Конденсатор` for
  100n and `9007199254740993` in both Integer64 and CodeText for 100n.
  The two connections permitted writes. The trace shows unquoted
  SELECTs on Resistors and Capacitors and no writes. Both tables
  matched a freshly generated fixture, including storage classes.

**The original Altium edit diagnostic ended in FAIL.** The operator
confirmed viewing with `Y`. That prompt expected two saved edits.
The unchanged rows triggered the assertion before the external update
or reopen step. Neither an Altium edit nor readback after an external
change was demonstrated in this session. The viewing result above is
based on the trace, database and screenshots. The later
[read-only workflow](README.md#altium-dblib-viewing) has separate
offline tests and was not run against this installation.

### Native test sequence for this draft

These switches select a specific pair of packages in the
[transition controller](transition_windows.py). They require the matching
station kit, including its existing recovery package and private synthetic
CAD templates. For a new installation start with the [installer guide](../README.md#combined-windows-installer)
and [selective Capture tests](CAPTURE-TESTS.md).

1. Close clients. On a Windows x64 test account with Russian regional
   format and ACP 1251, use `--draft12` with the acceptance manifest hash.
   The source is the local RC3 build at `6b6b925`. Keep x64, x86 and all
   tools selected. Check the temporary User DSN across both wizards,
   installed clients, multilingual regression, UI restoration and ICU.
   Retain the logs from both suites. A repeated run on a complete target
   skips the wizards. Use `--rollback-draft12` only for recovery.
2. After the automated tests pass, use the same manifest with each
   `--live12` option. Use a disposable schematic and restore the previous
   DBC before leaving Capture. Each session records its paths, temporary
   DSNs and observations in a new log directory.
3. **capture** checks the switch from A to B through the same DSN, one
   insert into B with `2147483648` and Cyrillic text, then six read-only
   Contains queries. A and the search database must remain unchanged.
4. **derive** checks the displayed values `9007199254740993` and
   `9223372036854775807` with `BigIntAsText=1`. Derive a copy of the
   47k part, change only its description and verify exact integer storage.
5. **altium** in the original kit used the edit diagnostic. The first
   `Y` meant both edits were saved. Keep its results separate from the
   [current viewing check](README.md#altium-dblib-viewing), where the
   single confirmation acknowledges screenshots.


## Windows 0.12.0-rc.3 acceptance

Use the [package comparison](../../docs/PLATFORMS.md#compare-packages)
to choose a profile. SHA-256 values below identify local test builds or
the explicit Actions artifact. Signed Git commits identify sources.
Windows binaries are unsigned. Keep each package with its own manifest.

### Combined Windows RC3

[Source](https://github.com/Igorbunow/sqliteodbc-cis/commit/6b6b92538875e8b511009ca28980f200d5cb869d)
uses bundled SQLite 3.55.0. The [clean build](../../docs/LOCAL-BUILDS.md#windows-builds)
checked 15 binaries, six shared documents, PE imports, both dialogs,
version resources and ODBC exports.

| File | SHA-256 |
| --- | --- |
| SHA256SUMS | ea239e76f15b9db72668b1d8c7bb053f04a37b8f5129117e80c3424ea5b84c59 |
| Setup | a1a6d071fbff8489907c9783031e1d7e7212790507dcd317b4e5881b433167bc |
| x64 DLL | ad49b5ba8705d38ad89688e6c163e9c3afed4ddfad2612598020eb56ca969200 |
| x86 DLL | 25fbfb123b17bce219db324aa9dc58d1861285fd67707b815c22dada3231afc0 |
| ARM64 DLL | 89df2fca1a0d650564e193cad96178dbeb3303c68b0b07463bc3563e84529348 |

Both [Wine installer runs](../../docs/LOCAL-BUILDS.md#wine-on-amd64)
passed on Debian 13. They exercised registered clients, component
changes, architecture refusals, removal and, for the combined setup,
rollback with a locked file and snapshot exchange. The x86 and x64
direct probes passed UTF-16 validation, NFKC, BIGINT and async polling.
They reported notification capability 1, without testing delivery.

The standalone [ARM64 build](../../docs/LOCAL-BUILDS.md#wine-arm64-with-qemu)
matched all four corresponding combined binaries byte for byte. CLI,
DBC conversion and both direct W modes passed in the basic QEMU/Wine run.
The extended manager test **failed** in two prefixes. W probes reached
their completion markers and the data and metrics checks passed. With
StepAPI 0 and 1, manager A returned SQL_ERROR at SQLTables and SQLColumns.
QEMU also reported intermittent guest SIGSEGV messages even around some
completed probes. A control run using the RC2 package and the identical
ABI probe in the second prefix reproduced both ANSI failures and signal
messages. Native Windows ARM64 testing remains open. These results do
not isolate the cause to the driver or to Wine.

### RC3 upgrade and recovery

The [station controller](https://github.com/Igorbunow/sqliteodbc-cis/commit/f6fdfa3ec3b1b1b11dfdb60f62bc0df6e077e11f)
pairs this combined package with the verified [RC2 build](#windows-0120-rc2-acceptance).
Use the [station procedure](../../docs/BUILDING.md#updating-the-windows-acceptance-station)
with `--rc12-3` or `--rollback-rc12-3` and the main manifest digest.
The full suite requires Russian regional format, system ACP 1251,
ANSI file APIs and a complete default x86 and x64 installation including
the tools. Close clients and disable global ODBC tracing first. The
offline tests covered the package and UI identities, refusal, resumption
and both switch directions. The handoff verified 130 transferred files.
See the [native upgrade results](#native-windows-rc3-results) below.

| Manifest | SHA-256 |
| --- | --- |
| Main tests | 750e93188846d4051c883e0d9ed6ffd4878ac29e6ae5ffe88193569c1b7fe364 |
| UI tests | 65194ec579e1385f2ea1c754dced2db111084029ea9face137709a8eb46275b9 |
| Fixtures | 18ae5796ffcd258499afde883d42a011a36813288d595118a323318f7500d120 |

### Native Windows RC3 results

Run `20261229T221840.104892Z` upgraded RC2 to the [combined RC3 build](#combined-windows-rc3)
on Windows build 22622 with Python 3.14.11, ACP 1251, OEM 866,
regional format 0x0419 and ANSI file APIs. Both installed DLLs matched
the hashes above. The controller verified both registry views, all
17 installed files and the uninstaller. The temporary User DSN and its
marker database survived the upgrade. Cleanup passed. Both architectures
passed the DBC converter and snapshot tests, including committed WAL
data, old readers and rollback. All six catalog connection paths passed.

The controller and the nested run `20261229T221926.834188Z` agreed on
all 38 x64 stages. All 84 runtime inputs were unchanged. All 42 recovery
cases passed and 17,010 foreign key deferrability checks had zero
mismatches. The Windows manager ANSI diagnostic field length exceptions
matched [RC2](#native-windows-rc2-results) in each group (6, 9 and 42).
The x64 CLI and six ODBC routes passed 19,965 normalization vectors.
The installed clients passed 120 CHAR cases across 15 code pages.

International run `20261229T221852.432918Z` passed ten Custom cases,
StrictOEMCP prompt and DSN isolation checks, and eight representable
OEMCP values. Direct W, manager W and manager A with StepAPI 0 and 1
each passed 70 samples, 33 comparison pairs and 12 canonical caseless
pairs. All eight temporary DSNs were removed. A separate read-only
check on Debian verified SHA-256 and SQLite integrity for all seven
returned databases. All 428 values matched in binary order. All 65
table and column name pairs matched on each of the four W routes.

UI run `20261229T222917.241818Z` passed system ICU 68.2.0.10 comparisons
for German, Swedish, French and Japanese kana on x86 and x64. The x64
DSN dialog and both DBC editors passed seven language selections and
Automatic. The DSN dialog used 144 DPI and the editors used 96 DPI.
The notes and saved status fit in all six English and German screenshots.
Cancel preserved the DSN and the test restored the original language.
Automatic selected English on an English desktop (0x0409). Fallback
from an unsupported display language remains untested in this run.

The station retained RC3. A deliberate installer downgrade to RC2 and
[live CAD checks](../ROADMAP.md#release-checks) were outside these runs.

### Experimental XP on RC3

The [local XP package](../../docs/LOCAL-BUILDS.md#experimental-windows-xp-build)
from the combined RC3 source uses SQLite 3.53.4. Installer SHA-256
`ac32d27cf8e883ca52dedcfe278692e1c0277b381063d771cab123a4cbb709c7`,
ZIP SHA-256
`ba1b73f10617ea1b5fbc0d242fb6441a5ad88c77b005ceb1bc7416b3ce79267a`.
Both private Wine prefixes passed OS and duplicate checks, locked-file
refusal and removal. All three client combinations passed installed ODBC,
direct DLL, SQLite, snapshot and DBC checks. No new XP Actions build or
native XP run was used here.

To check isolation, the ordinary and XP builders ran again after the
[legacy builder change](https://github.com/Igorbunow/sqliteodbc-cis/commit/3d30592bfa9d21024aefd08ceafb163face63ad7).
Across 15 ordinary and 12 XP PE files, 19 matched byte for byte. The
only differences in the remaining eight files were COFF or export
timestamps and the PE checksum. This comparison covers the program
files, excluding installers, documentation and outer archives.

### Experimental Windows 98 and 2000 on RC3

The [legacy source](https://github.com/Igorbunow/sqliteodbc-cis/commit/3d30592bfa9d21024aefd08ceafb163face63ad7)
uses the same SQLite 3.53.4 files as XP. Reproduce the
[Debian build and Wine tests](../../docs/LOCAL-BUILDS.md#experimental-windows-98-and-2000-build)
or use the [Actions run](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52617672320).
The artifact expires. These hashes are for the inner ready-to-test ZIP.

| Builder | ZIP SHA-256 |
| --- | --- |
| Local Debian 13 | 3cde9408fcd2effaf58be29321dbdc7b53db1f50030b3d529a03fa3d9e3593dd |
| Actions Debian 13 | 87853103d41d8244ce02bb34b656841e7dc3766abe3575ab455f9b2c53dd93c8 |

Both archives passed import, PE version, export, engine and manifest
checks. Five of eight PE files were identical. For both DLLs and
the SQLite CLI the only differing bytes were in the COFF timestamp
and PE checksum. A separate negative test rejected swapped OS targets,
a wide file API in the 98 imports, a changed ODBC export, an unexpected
DLL dependency and a ZIP that no longer matched its manifest.

Windows 98 and Windows 2000 SP4 were tested in separate Debian Wine 10
prefixes. The direct W check and manager
A/W connections verified the adjacent driver path, temporary database,
Greek omega bytes, rollback and reopen. The tests also verified refusal
on a newer OS, duplicate registration, preservation of a modified registry
key and removal. The 2000 profile additionally exercised WAL, BIGINT,
CLI, DBC conversion and snapshot creation, verification and publication.
The local DLLs also passed [the optional x86 polling check](../../docs/LOCAL-BUILDS.md#running-the-legacy-check-on-debian)
under Wine. They reported notification capability 0 and passed the
UTF-16, NFKC and BIGINT probes. These experiments used no physical
instruments. The [offline guest procedure](../packaging/WINDOWS-LEGACY.md)
remains open for actual Windows 98, 98 SE and 2000 SP4, including MDAC,
MSVCRT, file locking, visible dialogs and a representative application.

## Windows 0.12.0-rc.2 acceptance

The [combined build](https://github.com/Igorbunow/sqliteodbc-cis/commit/6021f010266f24d2053d24e6d4b1ba900a3a2f55)
uses bundled SQLite 3.55.0 and the usual driver registration. The separate
[XP trial](#experimental-xp-on-rc2) uses SQLite 3.53.4. Both are unsigned
Windows binaries. The signed source commits identify the inputs.

| Combined package file | SHA-256 |
| --- | --- |
| SHA256SUMS | 6c2f6f3dac748d13462db2210976ac3d69f2ddc85aeabc17ba1ef68a38910a1d |
| Setup | 566a4e23a2f915b3b9fe35f60e843ed7768a5b48c64b0137abea9b575e1441f0 |
| x64 DLL | c44abd784dae709d58c4e87a1a190dc810b0caae99408c875716bc74a66d7215 |
| x86 DLL | ce836b94864e16f519e032f08ff42df829b88a8815546281e4840a2b6615b757 |
| ARM64 DLL | e9e92fe77bc0b816947fde50fe9070a6d915452eb6aa10867049c7960639f47f |

### RC2 local checks

[Rebuild and run the installer tests](../../docs/LOCAL-BUILDS.md#windows-builds).
The combined package passed the static checks for 15 programs and six
shared documents. On Debian 13, the 32-bit and mixed Wine prefixes passed
installation, client connections, refusals, removal and the applicable
component and lock checks. The [direct probe](windows_target.c) reported
polling and notification capability 1 for both x86 and x64. It also
checked UTF-16 validation, NFKC, the engine version and a 64-bit integer
above the exact binary64 integer range. The capability check does not
exercise delivery of a notification.

The [ARM64 test package](../../docs/LOCAL-BUILDS.md#wine-arm64-with-qemu)
had byte-identical copies of the combined ARM64 DLL, CLI and both DBC
programs. With QEMU and Debian Wine 10, SQLite CLI and the DBC conversion
passed. Direct W and manager W passed with StepAPI 0 and 1. With
`--manager`, manager A returned SQL_ERROR from SQLTables and SQLColumns
in both cases. A comparison using the RC1 DLL with the same probe and
guest repeated both failures and both manager W successes. The temporary
profiles were removed. Keep this limitation open for native Windows on Arm.

### RC2 upgrade and recovery

The [station controller](https://github.com/Igorbunow/sqliteodbc-cis/commit/11212aa96f8f72149c847312b972ede19ddaee8d)
checks the specific [RC1 baseline](#windows-0120-rc1-acceptance) and the
combined candidate above. Keep the two complete packages and the two
test directories together. These hashes identify this run only.

| Test kit | SHA-256 of TEST-SHA256SUMS |
| --- | --- |
| cis-6021f01 | d882ec61e9c70ecbdad23acdca186d551d88d9a01db89a33639b63ca0a799ab0 |
| ui-icu-6021f01 | a209d898f76930cb427c8091a8b7df33b7cd6403abaf80116dd332ee977cfecd |

For this pair use the [station procedure](../../docs/BUILDING.md#updating-the-windows-acceptance-station)
with `--rc12-2` and the main test digest. The full suite needs Russian
regional format, non-Unicode system locale ACP 1251, ANSI file APIs,
x64 and x86 and all tools in the default folder. Keep global ODBC
tracing off. A complete candidate reruns tests without removal. After
complete removal the controller can resume setup. Use
`--rollback-rc12-2` and the same digest to restore RC1. Partial or
unknown installations require investigation. Offline tests exercised both
directions, resumption and refusal.

### Native Windows RC2 results

On Windows build 22622 with Python 3.14.11 the first preflight detected
ACP 932 and LCID 0x0411 and stopped before removal. Run
`20261229T204042.632762Z` used ACP 1251, OEM 866, regional format
0x0419 and ANSI file APIs. The display language was English (0x0409).
The upgrade verified both registry views, the DLL hashes above and all
selected tools. A temporary User DSN and marker database survived the
change. Cleanup, snapshots, six catalog paths and both DBC converters
passed. The native run left RC2 installed. Deliberate rollback to RC1
was outside this run.

The controller and the nested `20261229T204158.040455Z` log agree on all
38 x64 stages. All 84 runtime inputs remained unchanged. All 42 recovery
cases passed. The foreign key suite found zero mismatches in 17,010
deferrability checks. Windows manager ANSI diagnostic field length
exceptions were 6, 9 and 42 in their respective groups, unchanged from
RC1. The x64 CLI and six ODBC routes passed 19,965 Unicode normalization
vectors. The two client architectures passed 120 CHAR cases on 15 code
pages.

Run `20261229T204057.510961Z` passed ten Custom cases and the StrictOEMCP
connection prompt and DSN isolation checks. Direct W, manager W and
manager A with both StepAPI settings passed 70 samples, 33 comparison
pairs and 12 canonical caseless pairs each. The OEMCP check passed eight
representable values. On Debian the seven returned test databases matched
their SHA-256 values and passed integrity checks. All 428 values matched
in binary order, as did 65 table and column name pairs on each W route.
All eight temporary international DSNs were removed.

Run `20261229T205258.496576Z` passed system ICU 68.2.0.10 comparisons
for German, Swedish, French and a Japanese kana pair on both architectures.
The DSN dialog and both DBC editors passed the language note and saved
status checks in seven languages and Automatic. Automatic chose English.
The system and DSN dialog reported 144 DPI and the DBC dialogs 96 DPI.
All six Settings captures showed the full English or German note and
saved status. Cancel preserved the DSN and the original language setting
was restored. Fallback for an unsupported display language remained
`OPEN` because English is supported. See the [earlier Korean test](#native-windows-labels-and-icu-on-alpha6).
Live Capture CIS and Altium sessions require separate RC2 evidence.

### Experimental XP on RC2

The [source](https://github.com/Igorbunow/sqliteodbc-cis/commit/3e4111d06917e37366a979530e250ddaa20bd9e5)
was built locally and in [Actions](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/52605709244).
Use the [build guide](../../docs/LOCAL-BUILDS.md#experimental-windows-xp-build)
and [XP VM procedure](../packaging/WINDOWS-XP.md). The artifact expires.
Retain its manifest with its own files.

| Debian build | SHA-256 of portable ZIP | SHA-256 of installer |
| --- | --- | --- |
| Local | cd9bcba5b4dc0ea4c6dab32e8f8d0594eb88b1fdb6f6adbe6cdcdefc68911588 | 11ba468b2e1acd7eed12844de2de38377f810961af187fecd259d5ae07f96a16 |
| Actions | 59a3092c8d29eb410af7694cc574864c376b40b5b0c63accd45a2c8746370dad | 2cfdeeed16bd087eb57a3631da76148d11a22a874d52ab4c719e541ee983f366 |

Both passed the [static checks](test_windows_xp.py). The DLLs and SQLite
CLIs differed only at PE time and checksum fields. The remaining programs
were identical. The [Wine checks](test_wine_xp.py) use disposable XP
x86 and XP x64 prefixes. They cover both portable and installed paths
including a real SQLDriverConnectW call through the Wine manager.
The x86 prefix installed x86 only. The x64 prefix installed both drivers.
Both reported notification capability 0 and completed a polled query.
SQLite CLI, synthetic DBC conversion, snapshot creation, verification,
publication and lookup passed. Setup rejected the wrong OS and duplicate
installation. A held DLL prevented removal until the client closed.
The normal ODBC registration and real databases were outside these tests.
No native XP kernel, graphical DBC session or CAD client was tested.

## Windows 0.12.0-rc.1 acceptance

The [candidate source](https://github.com/Igorbunow/sqliteodbc-cis/commit/4aa59577fefdd9c50e12c5bd6239825ee1facb03)
and [acceptance scripts](https://github.com/Igorbunow/sqliteodbc-cis/commit/32bcbf7343f5d748eee9988f3ee46d94c74e9d91)
have separate signed commits. The local packages use bundled SQLite
3.55.0. The installers have no Authenticode signature. Use the combined
package for an installation that includes both drivers.

| Combined package file | SHA-256 |
| --- | --- |
| SHA256SUMS | a0924d84a9a909fa980081839bd34e2469eaab1aac39504b8cdef83fa2e2530e |
| Setup | 741fced23f4a1ca7b184a63e37f18fe6a177d91f294d59369d6000d7eacfcd56 |
| Installed x64 DLL | 95cd177d2b8086636d4072459e47bb3e7a81de047723f4c75855f1dda819f1c3 |
| Installed x86 DLL | 38c599a0f94e3bc1a621f31255b4062c6c159565910bb2ae813f00fc93db8130 |

### RC1 upgrade and recovery

Keep both this package and the [alpha.6 recovery package](#windows-0120-alpha6-unicode-queries).
Use the matching test kit with the default installation folder, x64 and
x86 drivers, CLI and snapshot tools and both DBC tools. Close clients
and disable global ODBC tracing before starting. The operator accepts the
removal and installation wizards. The full regression requires ACP 1251,
Russian regional format and ANSI file APIs. The display language can vary.

| Test kit | SHA-256 of TEST-SHA256SUMS |
| --- | --- |
| cis-4aa5957 | 717441e3b75115ef39d4767352554dfa22292487d61b9942422abfadb3e879da |
| ui-icu-4aa5957 | 5c363ef1a855493fa674d7c4a1f47a57c1022f3b28e72197e8b7e76859824658 |

Use `transition_windows.py --rc12` followed by the main test kit
digest. A retry on a complete RC1 installation repeats the runtime
checks. After complete removal it can resume setup. A partial or unknown
installation requires investigation. Preserve the logs and existing DSNs.
For deliberate recovery use `--rollback-rc12` with the same digest.
Recovery verifies both installed clients and can run without the
regression locale. It leaves an already complete alpha.6 in place.

The combined and x86-only installer suites passed under Wine, including
component changes, registration, architecture refusals and removal.
All eight tool combinations passed with the separate x64 installer.
Switching from RC1 to alpha.6 and back preserved the temporary User DSN
and marker. Retries recognized the installed version. These rollback
results cover Wine only. Windows ARM64 coverage was limited to static
checks.

### Native Windows RC1 results

The first preflight with ACP 949 and LCID 0x0412 stopped before removal.
Run `20261229T154324.955459Z` on Windows build 22622 with Python 3.14.11,
ACP 1251, OEM 866 and LCID 0x0419 then upgraded alpha.6 to RC1. Both
installed drivers matched the recorded hashes. Both registry views
and the selected tools passed verification. The temporary User DSN and
marker survived the switch. Cleanup, both snapshot clients, six catalog
paths and the x86 and x64 DBC converters passed.

The outer log and `20261229T154432.987732Z` agree on all 38 x64 stages.
All 84 runtime inputs stayed unchanged. All 42 process recovery scenarios
passed. The 17,010 foreign key deferrability checks found no mismatches.
The x86 and x64 CHAR tests passed 120 cases across 15 code pages.
The known Windows manager ANSI diagnostic field length XFAIL counts
were 6, 9 and 42, unchanged from alpha.6. The x64 CLI and each of the
six ODBC routes passed NFC, NFD, NFKC and NFKD on 19,965 vectors.

Run `20261229T154339.695200Z` passed ten Custom cases and checked the
connection prompt and StrictOEMCP isolation. Direct W, manager W and
manager A, each with StepAPI off and on, passed 70 samples, 33 comparison
pairs and 12 canonical caseless pairs. OEMCP passed eight representable
values. Independent SQLite reads checked all seven hashes, integrity,
428 values in binary order and 65 identifier pairs on each W route.
All eight temporary international DSNs were removed.

Run `20261229T155558.496761Z` passed the system ICU 68.2.0.10 comparisons
for German, Swedish, French and one Japanese kana pair on x86 and x64.
Both clients reused the statement. At 150% system scale the x64 DSN
editor and both DBC tools matched all 48 control texts across seven
languages and Automatic. Automatic selected Russian (0x0419). The DSN
dialog reported 144 DPI and both DBC dialogs reported 96 DPI. The nine
Settings images showed the complete note and saved status in Russian,
German and English. Cancel preserved the DSN and the original language
preference was restored.

The unsupported-language fallback remained `OPEN` for this run because
Russian has a translation. The [Korean alpha.6 test](#native-windows-labels-and-icu-on-alpha6)
covers the earlier fallback. Altium DbLib remains a separate check.

The [live CP949 Capture run](ORCAD-UNICODE-ACCEPTANCE.md#native-cp949-searches-on-rc1)
on this x64 RC1 driver passed all eight manual Contains searches. The
temporary DSN was removed. The trace did not account for every close.

The [CP932 repeat](ORCAD-UNICODE-ACCEPTANCE.md#native-cp932-font-trial-on-rc1)
passed three Contains searches, both DSN cleanups and the four-entry
font rollback. Four mappings fixed idle properties. In the separate
[seven-entry repeat](ORCAD-UNICODE-ACCEPTANCE.md#japanese-tooltip-repeat-and-rollback)
both Property Editor tooltips also matched the catalog. Undo removed all
seven additions. After restart both registry views and all 34 measurement
lines matched the baseline.

## Windows 0.12.0-alpha.6 Unicode queries

Source [f93edb0](https://github.com/Igorbunow/sqliteodbc-cis/commit/f93edb0fde0261755397de47f2eb444205b13781)
adds [NFC for LIKE, compatibility normalization, casing and ICU sort keys](../unicode/README.md#search-and-sorting-options).
The local combined installer uses bundled SQLite 3.55.0. It has no
Authenticode signature. The package and PE resource checks passed on
Debian for x86, x64 and ARM64. ARM64 has static coverage only.

| File | SHA-256 |
| --- | --- |
| Package manifest | d4e4a3ad4590f716d71a046f5fe878b470c09b178da0a2d0061aec905d929f4a |
| Setup | feab3d9049f32ef77779e251b4f10757723f6c2a6253b75b4a0a009b23dab629 |
| Installed x64 DLL | c40e4fd624747e4970db09548d867054c78cde6244b2361c0c7ae0db5f4652a3 |
| Installed x86 DLL | a6126a7e6b2a333019e7ba23aacbec94b0f903138d9a8674f7a433b757a0a84a |

### Isolated Wine tests

Both installed drivers and DBC tools matched the package. The eight
CHAR probes passed 120 cases across x86 and x64 with both StepAPI and
strict conversion settings. Both CLIs passed all 19,965 normalization
vectors in all four forms. The x64 direct W driver passed both connection
APIs with StepAPI off and on, conflicting connection strings, Vietnamese
LIKE, blocked writes, bound values and normalization. System ICU was
absent. The explicit sort-key call failed as expected and the driver
accepted another query.

On the virtual display both DBC tools retained the path and field
selection through seven languages and Automatic. The x64 Custom DSN
checks covered availability and persistence of the NFC checkbox, including
the stored setting after disabling Unicode search. The connection prompt
did not expose the policy. The catalog check passed 327 messages.

### Native Windows alpha.6 results

Run `20261229T071313.168689Z` upgraded the combined alpha.5 installation
to alpha.6 on Windows build 22622 with Python 3.14.11, ACP 1251, OEM 866
and LCID 0x0419. Both installed DLLs matched the hashes above. The upgrade
marker survived, both snapshot clients and six catalog paths passed and
the temporary DSN was removed. The two logs agree on all 38 stages.
All 84 runtime inputs stayed unchanged. The eight x86/x64 CHAR probes
passed 120 cases across 15 code pages. Known Windows manager ANSI
diagnostic field length XFAIL counts remain 6, 9 and 42.

Run `20261229T071329.117130Z` passed ten Custom cases and connection
prompt isolation. The operator's Custom screenshots show NFC disabled
when Unicode search is off and checked with its tooltip when enabled.
Automation also verified retention of the inactive setting. Each of
direct W, manager W and manager A with StepAPI off and on passed 70
values, 33 comparison pairs and 12 canonical caseless cases. The active
OEMCP check passed eight representable values. Independent SQLite reads
verified seven file hashes, integrity, 428 values in binary order and
65 table/column pairs on each W route. Removal records matched all eight
temporary international DSNs.

In `normalization-20261229T072250.223427Z` the x64 CLI and all six x64
ODBC routes passed 19,965 Unicode 16 vectors, each with five inputs
in NFC, NFD, NFKC and NFKD. System ICU was available. Its keys placed
ä before z in German and after z in Swedish. Canonically equivalent
French inputs gave equal keys. The Japanese check verified a BLOB key
for 'a' only. The log did not record an ICU version. The [later Windows probes](#native-windows-labels-and-icu-on-alpha6)
cover x86, x64 and one Japanese kana pair. Native ARM64 ICU remains open.

The case checks covered Turkish, Azerbaijani and Lithuanian rules.
Length limits and retry passed. SQLConnect and SQLDriverConnect, both
A and W, respected the DSN when switching between ordinary LIKE,
Unicode search, NFC search and ordinary LIKE again. The preview blocked
writes and rejected incompatible settings and an expression index.
The ordinary connection remained usable. These tests ran outside Capture
and Excel.

### Windows UI state on alpha.6

Use the installed combined build from `f93edb0` with ordinary 64-bit Python.
`test_windows_ui_state.py` checks the manifest and the exact installed x64
driver and both DBC editors before and after the run. Use a test account,
close other setup dialogs and DBC editors, and leave the desktop unlocked.
For the two additional checks, use a Windows display language outside the
seven translations, e.g. Korean (한국어), and a system scale above 100%
(150% in the rehearsal). Record the original settings and restore them
afterwards. Leave the system locale for non-Unicode programs, ACP and
regional format alone. The test reads the real user UI language and DPI.
A supported display language or 96 DPI leaves the respective check `OPEN`.

Put the script, its Python dependencies, the matching `cis_strings.inc`
and the pinned `TEST-SHA256SUMS` in the same directory. Run from there
with the trusted digest. See the [ICU option](#follow-up-on-labels-and-system-icu)
for the additional native clients.

```powershell
py -3-64 -I -B -X utf8 .\test_windows_ui_state.py $manifestSHA256 --screens
```

The test cycles through all seven translations and Automatic in each
window. It checks the title and controls, preserves unsaved Timeout and
StrictOEMCP edits in a disposable User DSN, cancels the dialog and compares
its registry values. Both x64 and x86 DBC editors inherit Automatic and
must keep two selected BIGINT fields and the path to a synthetic file.
Neither file may change. The shared HKCU language is temporarily updated.
Cleanup restores its original value or absence, also recorded in `ui.log`.

Review `logs/<UTC>/ui.log` and the optional Settings images (German and
Automatic). Only test windows are rendered. An unavailable or blank image
leaves visual inspection open. Geometry checks cannot prove glyph coverage
or exclude clipping. A Wine rehearsal with Korean LANGID `0x0412` at 144 DPI
passed all 24 transitions and English fallback. A separate pass restored
a pre-existing German preference. The virtual desktop showed legible
Settings labels and buttons. Wine returned blank PrintWindow images.

### Native Windows UI results on alpha.6

Both runs used the installed combined build from `f93edb0` and the
[original controller](https://github.com/Igorbunow/sqliteodbc-cis/blob/ba2364c0967c39190fc49d1a5366ee5abe063239/cis-fork/tests/test_windows_ui_state.py).
The manifest digest was
`e386defc697b51fe26a63753d0b38cadcf75dde8b10c60cab1a0fa6c8dbe2089`.
The x64 DLL and the x64 and x86 DBC tools matched before and after each run.

| UTC run | Windows display language | System scale | Automatic | Transitions |
| --- | --- | --- | --- | --- |
| `20261229T085453.625953Z` | English (United States), 0x0409 | 120 DPI, 125% | English by selection. Fallback left open. | 24/24 |
| `20261229T090119.071179Z` | Korean (한국어), 0x0412 | 144 DPI, 150% | English fallback in all three windows | 24/24 |

All seven translations and Automatic preserved unsaved Timeout and
StrictOEMCP in the x64 DSN editor. Cancel retained the registry values.
Both DBC editors inherited Automatic and preserved the path and both
BIGINT selections. Neither DBC file changed. Both runs removed the
temporary User DSN and restored the original `auto` preference. These
checks identify the display language. They do not measure the ANSI
code page or the regional format.

The x64 DSN window reported 120 and 144 DPI. Both DBC windows reported
96 DPI at both scales. Their bitmaps contain a 560 × 420 logical window
with unused space around it. The 12 Settings captures showed readable
English and German controls with no overlapping buttons or clipped
captions. Three captures lacked text. The 125% DSN Automatic image
omitted the second help paragraph and the saved status. The 125% x86
DBC German and 150% x64 DBC Automatic images omitted the saved status.
In those two DBC pairs the other architecture showed the status and
all other pixels matched. The original controller checked the stored
preference but did not read these two labels. The images alone cannot
distinguish a capture artifact from an on-screen paint issue.

### Follow-up on labels and system ICU

Keep the current Windows settings. The updated controller reads the
full note and saved status from the visible controls on each transition
and checks them against the matching `sqliteodbc-0.99991/cis_strings.inc`.
It requests a standard PrintWindow rendering for visual comparison.
An `OPEN` display-language or scale line applies only to the current run.

For the optional ICU check build `windows_installed.c` with i686 and
x86_64 MinGW GCC using `-municode -static-libgcc -Wall -Wextra -Werror
-Wl,--no-insert-timestamp` and link with `-lodbc32`. Name the clients
`installed-x86.exe` and `installed-x64.exe`. Include both clients, the
catalog and the Python files in the pinned manifest. Supply the trusted
digest to the controller.

~~~powershell
py -3-64 -I -B -X utf8 .\test_windows_ui_state.py $manifestSHA256 --screens --icu
~~~

Both clients connect through their Windows driver manager to
`:memory:` and verify the loaded driver path. The query compares ä
with z in German and Swedish, checks French canonical equivalence and
expects ア (U+30A2) before い (U+3044) in Japanese, reversing the binary
order of this pair. This is one kana comparison. The probe records
the system ICU version when available. If ICU is missing it requires
the explicit SQL error and marks the comparisons `OPEN`. It then reuses
the statement for NFC and BIGINT in either case.

In isolated Wine with a Korean UI and 144 DPI all 24 note and status
checks passed. A deliberate mismatch in a separate copy of the expected
German status failed on control 1734 and restored the original preference.
Both ODBC clients returned the expected HY000 without ICU, then passed
the reuse query. Wine returned blank PrintWindow images. The same SQL
passed in the CLI and all six ODBC routes on Linux amd64 test.7 with ICU
76.1 (glibc) and 78.3 (musl).

### Native Windows labels and ICU on alpha.6

Run `20261229T091958.041201Z` used the [follow-up controller](https://github.com/Igorbunow/sqliteodbc-cis/commit/87d5c39f0b96fbf07a3dd8b3843f6a10769070a3)
with manifest SHA-256
`5fc6686229e9f2efcd21d8ad9f0da255d6763356423f3355ad936b0da4371a45`.
Both installed drivers and DBC tools matched the expected alpha.6
files before and after the run. No check reported FAIL or OPEN.

| Windows ODBC client | System ICU | German, Swedish, French, Japanese kana | Same statement after ICU |
| --- | --- | --- | --- |
| x86 on Windows x64 | 68.2.0.10 | 4/4 | NFC and BIGINT passed |
| x64 | 68.2.0.10 | 4/4 | NFC and BIGINT passed |

Each client checked the driver path and connected through its driver
manager. The query placed ä before z in German and after z in Swedish.
French keys agreed for the two spellings of é. Japanese keys placed ア
before い. This single pair establishes only that comparison. Keep ICU
keys local to the runtime and compute them at query time.

With a Korean display language (0x0412) and 144 system DPI, all 24
transitions matched both visible control texts against the catalog.
The x64 DSN editor and both DBC tools showed the complete two-paragraph
note and saved message in all six English and German images. Automatic
fell back to English. Unsaved fields, selections and paths survived.
Cancel preserved the DSN, cleanup removed it and the shared language
returned to `auto`.

The follow-up changed the capture method and checked the controls
directly on unchanged binaries. This points to incomplete earlier
captures. The 125% run was not repeated and the original paint timing
cannot be reconstructed. No driver or DBC change was indicated.

### Desktop Excel import on alpha.6

For new runs, follow the [paired workbook and shutdown procedure](README.md#desktop-excel-shutdown).
It derives the expected driver hashes from the selected package and
records both process exits separately. The results below describe the
earlier import-only run with the combined alpha.6 package.

The controller checks the supplied test manifest and the registered DLL.
It creates a fresh synthetic database and three random User DSNs.
The helper opens one blank workbook, refreshes one
[ODBC QueryTable](https://learn.microsoft.com/en-us/office/vba/api/excel.querytables.add)
per mode and reads the underlying cells. It closes the workbook without
saving. The controller checks DSN cleanup and the source database hash.

| Mode | UnicodeSearch | UnicodeSearchNFC | ß LIKE SS | ê plus U+0323 LIKE ệ |
| --- | --- | --- | --- | --- |
| Plain | 0 | 0 | no | no |
| Fold | 1 | 0 | yes | no |
| Nfc | 1 | 1 | yes | yes |

All modes use ReadOnly=1, ForceDSNDatabase=1, CatalogMode=Auto,
NoWCHAR=0, OEMCP=0, ForceOEMCP=0 and StepAPI=0. Each sheet must preserve
all 67 Component keys and descriptions in order, including combining
marks, supplementary characters and trailing spaces. The fixture omits
empty strings and embedded NUL. Keep the timestamped logs and JSON cell
values. The controller accepts a range with or without field names.
It skips only an exact first row of PartNumber, Description, CaseHit
and ToneHit. It then requires 67 data rows and checks every cell.

Run `20261229T074629.301434Z` on Excel 16.0 build 17932 x64 and the
installed x64 alpha.6 DLL refreshed all three QueryTables. Excel returned
68 rows per range with FieldNames enabled. The original controller
counted the header as data and reported three row count failures.
The workbook closed without saving, all three temporary DSNs were
removed and the database hash stayed unchanged.

Independent read-only SQLite verification matched the synthetic catalog
and passed integrity checks. Replaying the saved JSON through the corrected
controller matched all 201 data rows, including the two LIKE results per
row. This verifies the original Excel imports.

Run `20261229T075617.771217Z` used the corrected header check. The three
JSON captures and source database were byte-identical to the first run.
The helper logged the return from Excel.Quit and completed its script in
about two seconds. Python timed out after 240 seconds waiting for the
PowerShell process. The run removed all three DSNs and verified the
unchanged catalog. It failed before comparing the cells. Offline replay
of the second run verified all 201 data rows again. The original logs
cannot establish whether Excel itself exited or why PowerShell stalled.

Run `20261229T080702.273398Z` with controller `7f5c5a5` passed the
native cell checks in Plain, Fold and Nfc. All 67 rows per mode matched
the expected keys, descriptions and both LIKE flags. The controller
verified removal of all three temporary User DSNs and the unchanged
source hash. Independent SQLite integrity and content checks passed.
The database and three JSON files were byte-identical across all three
runs. This completes the x64 Excel import and Unicode search checks
on alpha.6. x86 Excel remains unverified.

The v3 script reported an overall failure during shutdown. After closing
the workbook, Excel.Quit returned and the helper released its COM
objects. The Excel process was still running 15 seconds later. Python
timed out waiting for PowerShell at 60 seconds. The logs do not establish
the cause or when Excel eventually exited. The import results above
are independent of the shutdown failure.

## Windows 0.12.0-alpha.5 shared language catalog

Local source `acfc760` adds German, Spanish, Japanese, Simplified Chinese
and Traditional Chinese to English and Russian in both Win32 tools.
The language belongs to the Windows user. Automatic reads the display
language on opening the dialog or applying the choice. The ANSI code
page, regional format, SQL text and DSN flags are independent of it.
See [the language settings and contributor guide](../README.md#windows-interface-language).

| File | SHA-256 |
| --- | --- |
| Package manifest | f9893ba6bf2497ae9871d101bdbb8f54e2762fbff3b5ba2e265d240412e2c5f7 |
| Setup | fa28e543d7ec7ec934f2d3f5f17e88a4a1586f397441adae0ca590c2c190df94 |
| Installed x64 DLL | 148e6db4a16064525b227b03f10caafc5a014f6660dfb9fdcc704735f4d281c9 |
| Installed x86 DLL | 683c55aa2b01a80bedfd84c3e1cb9b5c485444582a01a722b46aa75c2c9e7921 |

The Debian catalog check covered 325 messages in seven languages, format
arguments, line breaks, file filters, 17 LANGID cases and manual overrides.
The combined build with bundled SQLite passed the package, resource and
export checks for x86, x64 and ARM64. ARM64 has only static coverage.

Under isolated Wine and Xvfb, the installed x86 and x64 drivers and DBC
tools matched the package. All eight installed CHAR probes passed with
StepAPI 0 and 1 and normal and strict conversions across 15 code pages.
Both DBC programs retained the checked fields and source path through
all seven languages and Automatic. The x64 driver picked up each choice
from the DBC program and passed ten Custom cases and two connection
prompts per choice. A separate x64 DSN edit retained the unsaved timeout
and StrictOEMCP setting across all eight choices before Cancel.

### Native Windows alpha.5 results

Run `20261229T055816.053575Z` upgraded the combined installation from
alpha.4 to alpha.5 on Windows build 22622 with Python 3.14.11, ACP 1251,
OEM 866 and LCID 0x0419. Both DLLs matched the hashes above. The temporary
DSN and upgrade marker survived the transition and cleanup passed. Both
snapshot clients, six catalog paths, both installed architectures and
120 CHAR conversions passed. The outer and inner logs agree on 38 stages
in order. All 84 runtime inputs stayed unchanged. The three known ANSI
diagnostic field length XFAIL counts remain 6, 9 and 42.

Run `20261229T055830.273118Z` passed ten Custom cases, connection prompt
isolation and six x64 routes with 70 values and 33 comparison pairs each.
The active OEMCP path passed eight representable values. Independent
read-only checks matched all seven database hashes, SQLite integrity,
428 stored values in binary order and 65 table/column pairs per W route.
All eight temporary international DSNs had matching removal records.
The CLI and six x64 routes passed 19,965 NFC/NFD vectors each. Preview
write rejection, length limits and retry also passed.

The operator confirmed switching in both tools. Thirteen screenshots
show all seven translations across the two tools, English under Automatic,
and translated German and Japanese help. No missing glyphs or obvious
clipping appeared in the pictured controls. These images do not establish
every locale/window combination, enlarged scaling, native preservation
of unsaved edits or fallback from an unsupported Windows display language.
Keep those checks and fluent review separate.

| Evidence | SHA-256 |
| --- | --- |
| transition.log | `253417499da7093ae5bdce2b553bee2a0d61c430b5cb9063f416dc48bf9bb213` |
| international.log | `a9703113830d7f8193358a859e285f721611ef2de27b08ccdd85373ed3fa8054` |

The [combined search audit](../unicode/INTERNATIONAL.md#search-across-writing-systems)
followed this run. The new tests were absent from the pinned Windows kit.

### Repeating the alpha.5 checks

Use the verified alpha.4 package from `0ee7773` for recovery. With the
Russian regional format and ACP 1251, run `transition_windows.py` with
`--alpha125` and the test manifest hash in the candidate handoff. Verify
the temporary DSN survives removal and installation, cleanup, snapshots,
the 70 samples and 33 comparison pairs, Compatibility, installed clients
and full regression. Keep production DSNs and catalogs closed.

After the automated checks, switch languages with checked BIGINT fields
in the supplied synthetic DBC. Reopen the other tool to verify the shared
selection. Change the timeout in a new, unsaved DSN, switch languages
and cancel. Check tabs, F1 help, glyph coverage and layout at the actual
display scale. Restore the initial preference. Record the Windows display
language separately. Automatic fallback on a real unsupported display
language and review by fluent speakers remain open.

## Windows 0.12.0-alpha.4 combined build and CP932 handoff

The local combined package uses clean source 0ee7773 with bundled SQLite
3.55.0. It includes the shared language preference for the DSN editor,
connection prompt and DBC utility. The private alpha.3 and alpha.3.1
diagnostics and process code page experiment are not installed.

| File | SHA-256 |
| --- | --- |
| Package manifest | e89d5c62dece29c68bc567b8ae47049ceee2c7e8f55003518df9214676e75afd |
| Setup | b5a5447cc0258bebc26a3ea5c43a625337ce08d556dcda5faed59f2faafb59b4 |
| Installed x64 DLL | 1398fd6118954302a1dc10074561018e7889405a747c638c5ed7ab390cc07a9a |
| Installed x86 DLL | 54601e8c6f2e6b398d2dd4b1d4d6659d2b71ae12e1e89d4369fffcc1a1ed1865 |

All three payloads passed PE, resource and export checks. An isolated
Wine installation matched both x86 and x64 DLLs and DBC programs. All
eight installed CHAR runs (two architectures, StepAPI 0/1, strict off/on)
exercised CP932 bound, streamed and partial data. The local Wine process
used ACP 1252, with CP932 selected by the probes on their own threads.
The x64 Compatibility test passed ten Custom cases and two prompt
directions for each of ru, en and auto under Xvfb. Both DBC programs
retained selected fields and the source path through English, Russian
and back to English. ARM64 received static checks only.

Use the signed test revision with the package from 0ee7773 and the
verified alpha.2 recovery package from 4774788. Run transition_windows.py
with --alpha124-cp932 and the test manifest SHA-256. The controller checks
ACP before setup and requires the CP932 marker in every conversion probe.
It runs snapshot, international, dialog and ABI tests on the installed
pair. The full combined x64 regression requires ACP 1251 and a Russian
thread locale. Use --alpha124 with the same manifest after returning to
that environment. An installed candidate skips removal and setup.

### Native Windows CP932 results

Run 20261227T190140.256496Z upgraded both architectures from alpha.2
to alpha.4 on Windows build 22622 with Python 3.14.11 and ACP/OEM 932.
The installed hashes matched the table above. The temporary User DSN and
upgrade marker survived removal and setup. Cleanup, both snapshot clients,
six catalog paths, installed A/W ABI tests and all eight CP932 conversion
runs passed, including bound, streamed and partial data.

Run 20261227T190154.059266Z passed all ten Custom cases and the
StrictOEMCP prompt checks. Each of the six DirectW, ManagerW and ManagerA
runs with StepAPI 0/1 passed 70 samples and 26 comparison pairs. The
active legacy CHAR test round-tripped ten representable samples including
Japanese and kana. The [ACP 1251 regression](#native-windows-alpha4-cp1251-results)
ran separately after the UTF-8 checks.
See the [Capture results](ORCAD-UNICODE-ACCEPTANCE.md#installed-alpha4-grid-check-on-acp-932)
for the application-specific display failure.

A read-only recheck of the six saved databases matched their logged
SHA-256 values and all 420 tag/value pairs, including Hindi. Legacy.db
matched the ten representable samples. The Win32 CP65001 conversion
control covered all 70, independently of the active ODBC path.

### Alpha.4 UTF-8 and regression sequence

Run utf8-20261229T043531.010099Z passed on Windows build 22622 with
Python 3.14.11, ACP and OEM 65001, thread LCID 0x042A and UI 0x0409.
The installed alpha.4 hashes matched before and after testing. Each of
eight x64/x86 runs covered both the UTF-8 thread and OEM conversions,
including bound, streamed and partial reads. The 14 legacy thread probes
per run were unavailable under Beta UTF-8. They do not count as passes.

The six x64 routes each passed 70 samples and 26 pairs. With OEMCP=1
all 70 values also survived on the active CHAR path. ManagerA filters
and chunked reads passed. Independent read-only checks matched the logged
SHA-256, SQLite integrity and all 70 tags, text types and UTF-8 values
in each of seven databases including Legacy.db. All nine logged temporary
DSNs had matching removal entries. The ten Custom checks and StrictOEMCP
prompt isolation passed. Capture was outside this run.

To reproduce both runs, keep the original 73-file kit unchanged.
Place [windows_utf8.py](windows_utf8.py) in a sibling directory of
`tests/cis-0ee7773`. Both runs reuse its 70 samples and 26 pairs.

1. On an isolated Windows station close legacy applications, record the
   current settings, enable Beta UTF-8 in intl.cpl under Administrative,
   Change system locale, and restart. Keep the user format unchanged.
2. Run `py -3-64 -I -B -X utf8 windows_utf8.py` from the sibling directory
   in ordinary PowerShell. Leave the automatic test dialogs alone. This
   checks the installed pair without setup. Require all 70 values on the
   OEMCP=1 path, exact UTF-8 filters and chunked CHAR results, and eight
   x86/x64 StepAPI and StrictOEMCP combinations with both UTF-8 probes.
   Two rows containing NUL use hex literals for SQL_NTS. Inspect
   `tests/cis-0ee7773/logs/utf8-*/international.log`. No CAD client is needed.
3. Disable Beta UTF-8, set both regional format and system locale to
   Russian (Russia), restart and verify ACP 1251. Run the original
   `transition_windows.py --alpha124` with the verified manifest digest
   from the kit. Expect runtime only on the existing alpha.4 installation.
   Stop if unexpected setup is proposed. Review the new transition.log
   and international.log. Record the two results separately.

### Native Windows alpha.4 CP1251 results

Run `20261229T051516.224185Z` exercised the installed alpha.4 pair on
Windows build 22622 with Python 3.14.11, ACP 1251, OEM 866 and thread
LCID 0x0419. No upgrade was repeated. Both DLL hashes matched. The
snapshot, six catalog paths, installed x86/x64 clients and 38-stage
combined x64 regression passed. The 84 runtime inputs stayed unchanged.
The known ANSI diagnostic field length XFAIL counts remained 6, 9 and
42, as on [alpha.2](#native-windows-alpha2-acceptance).

All eight combinations of architecture, StepAPI and StrictOEMCP passed
14 thread pages and OEM 866 each, totaling 120 conversion checks without
skips. The international run `20261229T051520.629264Z` passed ten Custom
scenarios, prompt isolation and all six x64 routes with 70 samples and
26 comparison pairs per route. The active OEMCP=1 path tested eight
exactly representable samples, including empty text.

Independent read-only checks confirmed all seven logged database hashes,
SQLite integrity, 428 stored values and 65 table/column pairs in each
of the four W databases. All eight temporary international DSN creation
entries had matching removal records.

| Evidence | SHA-256 |
| --- | --- |
| transition.log | `c721db00b962520e22a461dd4c1610caafde9691123f8a738f7906520f3aa21a` |
| international.log | `96397b1e0a93e02d832beb81c2c8b493ce594afbcb2758fed16026bd2f653721` |

### Native alpha.4 interface language

The operator manually confirmed English, Russian and Automatic in both
the DSN editor and `cis-dbc-gui.exe`. The [language preference](../README.md#windows-interface-language)
was shared and persisted after reopening. The automated checks inspected
the current language in the DSN editor and connection prompt without
changing the preference. The manual report did not distinguish process
architectures, fallback on an unsupported Windows display language or
retention of unsaved edits during a switch.

## Windows UI preview 0.12.0-alpha.4 (local x64)

An x64 test build from 33f447d with the local UI changes used bundled
SQLite and the standard build-win64.sh script. The package built without
warnings. The x64 DLL SHA256 is
10d6fce341761ba0ae5f6bdc87b1c76ea10115d187259e2c2762a8b717ade1af.

Under Wine with Xvfb, a temporary User DSN retained its unsaved checkbox
while the dialog changed language. Cancel discarded the checkbox edit.
The selected language persisted across dialogs and into cis-dbc-gui.exe.
The DBC tool retained two checked fields and the source path when the
language changed. File and Access status text updated immediately.
The [Compatibility checks](test_windows_compatibility.py) passed all ten
Custom cases and both connection prompt directions for each preference
(ru, en, auto). These checks do not establish native Windows results.

For manual verification on Windows, use an isolated user DSN and a
synthetic DBC with two BIGINT fields. Apply English in Settings and
cancel the DSN edit. Expect English in the DBC tool. Select both fields,
switch to Russian, check the selection, then restore the initial preference.
Automatic should use the Windows UI language independently of the system
locale for non-Unicode programs. Verify English fallback on an unsupported
display language. See the [native manual results](#native-alpha4-interface-language)
for the checks completed after this preview.

## Windows 0.12.0-alpha.2 local checks

The local combined build from `4774788` passed resource inspection for
x86, x64 and ARM64. Both dialogs contain StrictOEMCP. Only the DSN editor
contains the ReadOnly override. In a fresh Wine 10.0 prefix the installer
deployed the exact x86 and x64 DLLs. Both passed installed CHAR probes
with StepAPI 0 and 1 and strict mode off and on (120 checks).

The [Compatibility checks](test_windows_compatibility.py) ran with the
packaged x64 DLL in Wine on a private virtual display. Ten attempts to
insert with ReadOnly=1 produced two rows, after deliberate activation
and after reopening the confirmed DSN. The connection string could not
enable the override. Declining confirmation preserved the stored choice.
Saved read-only and Unicode search both prevented writes. Toggling
StrictOEMCP in the connection prompt worked in both directions without
changing the DSN. Separate preset checks covered cancellation, OrCAD CIS,
Standard Unicode, Legacy ANSI and Altium. StrictOEMCP survived each preset.

The native upgrade from alpha.1 uses `transition_windows.py --alpha122`
with the test manifest digest. Allow the temporary Compatibility dialogs
to close automatically. Check international.log for ten Custom passes
and the connection prompt result.

### Native Windows alpha.2 acceptance

Run `20261227T153714.642447Z` passed the alpha.1 to alpha.2 upgrade,
120 installed code-page checks and the 38-stage regression. Known ANSI
diagnostic length XFAIL counts remained 6, 9 and 42. All 119 transferred
files matched the manifest. Run `20261227T153750.969472Z` passed ten
Custom scenarios, prompt isolation and all six international paths.
Independent SQLite reads confirmed 70 samples per path, 65 identifier
pairs per W database and eight exact legacy samples. The seven database
digests matched the log. All eight temporary international DSNs were removed.

| Evidence | SHA-256 |
| --- | --- |
| transition.log | `7cf5f20ab4bf9a97e121909e56f230eda0d6490599289107d5aa08f083933b85` |
| international.log | `bcab1cb9f5e4780b8f8ef875daa5afe544722a2f4b55b3b4332b63ec59718ef8` |

## International catalogues on 0.12.0-alpha.1

Windows build 22622, x64 Python 3.14.11, ACP 1251, OEM 866 and LCID
0x0419. The local combined build came from `308a535` and the controller
from `2cbedf0`. All 115 original kit files matched the transfer manifest.

Run `20261227T150337.823307Z` upgraded both architectures from 0.11.0,
preserved the temporary User DSN and marker, and passed the snapshot,
installed client and 38-stage regression checks. The known Windows ANSI
diagnostic field length XFAIL counts remained 6, 9 and 42 in the three
suites. Both installed C clients passed StepAPI 0 and 1, with strict
conversion off and on, on 14 thread code pages and the OEM page
(120 checks). This covers thread locales on a single system profile.

Run `20261227T150409.331679Z` passed all six international routes with
70 strings and 26 comparison pairs each. The native manager handled
SQLPrimaryKeysW with the NULL schema and SQLConnectA. The separate
OEMCP=1 path preserved all eight representable samples. All seven
temporary User DSNs were removed. Independent SQLite checks on each
returned file confirmed the logged digest, integrity, UTF-8 bytes,
storage class and binary order. Each of the four W databases retained
65 Unicode table and column pairs.

| Evidence | SHA-256 |
| --- | --- |
| transition.log | `8f3d1c5f429496039c6f4e05dc230307b57351e3e1e0cdcc4c0220a6c33a0905` |
| international.log | `4acd95d564040cf4ae72d851a4c1f05dafe4d904abfb29ecee2fb99a1b6b739f` |

## International catalogues on 0.11.0

Run `20261227T054742.076908Z` used [kit fb9847e](test_windows_international.py)
and the installed x64 release from `13382cc` on Windows build 22622,
Python 3.14.11, ACP 1251, OEM 866, LCID 0x0419, ANSI file APIs.
All nine scripts matched Git and the manifest. The 27 package entries
and installed DLL hash matched. All seven temporary User DSNs were
removed, including their list entries.

| ODBC route | Scope | Result |
| --- | --- | --- |
| Direct W and manager W, OEMCP=0 | SQLConnect and SQLDriverConnect for each, StepAPI 0 and 1 respectively | Four passes, each with 52 samples, 26 comparison pairs and 48 Unicode table and column name cases |
| Manager A, OEMCP=0 | ASCII SQL with bound UTF-8 and UTF-16 data, both connection paths | Two passes, each with 52 samples and 26 comparison pairs |
| Manager A, OEMCP=1 | SQLConnect with the exact subset on the active Windows code page | All eight passed, including empty text. The other 44 were outside this test. |

The Debian review used read-only copies. All seven database hashes
matched the log. The packaged SQLite CLI returned clean integrity and
foreign-key checks. All 320 stored rows matched the [corpus](international_data.py)
in text type, UTF-8 hex and decoded value. The four W databases also
retained every expected identifier pair.

Win32 conversion alone reported these exact round trips out of 52.
Each number counts complete samples, including empty text. The counts
depend on the corpus and do not rank languages or certify ODBC profiles.

| Code pages in order | Exact counts in order |
| --- | --- |
| 1250, 1251, 1252, 1253, 1254, 1255, 1256, 1257, 1258 | 8, 8, 8, 4, 9, 4, 4, 7, 8 |
| 874, 932, 936, 949, 950 | 4, 8, 8, 8, 4 |
| 437, 850, 852, 866, 65001 | 6, 7, 8, 5, 52 |

CP1258 preserved the explicitly separated Vietnamese tone marks
(`vi-tones`). The original `vi` sample did not round-trip exactly.
Prefer wide bindings when the source code points must survive.
See the [client guide](../unicode/INTERNATIONAL.md) for remaining scope.

Log SHA-256 `0f4509e38c18d8bafa7c0a34c31c36ca75bf7ddd3c744777bc8a0e81b600aaa7`.

## Named DSN snapshot rollback

Run `20261227T052224.874515Z` used the installed 0.11.0 x64 driver and
cis-snapshot from `13382cc` with [test_snapshot_dsn.py](test_snapshot_dsn.py)
from `fb6cbd4`. The 27 package entries, installed DLL and tool hashes
matched. All 12 test scripts matched the kit manifest and Git.

| Windows ODBC manager, wide calls | Joined value |
| --- | --- |
| Initial reader on a, then fresh login after publishing b before editing the DSN | 22, 22 |
| Original reader and new reader after selecting both b paths | 22, 39 |
| Fresh login after rollback before editing the DSN | 39 |
| Fresh login after restoring both a paths, then retained b and a readers | 22, 39, 22 |

Each check rejected the restricted column and prepared wildcard with
42501 in both catalogs. Updates to explicitly granted columns failed
with 25006 under RO file modes. The join still worked after each group
of refusals. The temporary User DSN key and list entry were removed.

On Debian, independent SHA3-256 checks linked CURRENT (a, previous b)
to both manifests and all four images. The Linux verifier initially
rejected the writable evidence copies. Restoring read-only mode on the
local copies alone allowed `cis-snapshot current` and both `verify`
calls to pass. The packaged 0.11.0 SQLite CLI returned four successful
integrity checks, 11 × 2 = 22 and 13 × 3 = 39. Both hidden markers in
each join matched the selected set. Access rules apply to the DSN.
The underlying images retain the full data.

Log SHA-256 `c4033d8a997bfe8052e3eeaffa30ff8791d8f7d7bc76f5f8d2bcafdd53c6cda1`.

## GitHub release v0.11.0

Release 0.11.0
was promoted from draft 497747752 without rebuilding. GitHub Latest
returned the same release ID and all 14 original names, sizes and
SHA-256 digests. The private Linux glibc amd64 test with bundled
unixODBC passed clean install, upgrade from 0.10.0, failed update,
rollback, removal and reinstall. The first local invocation inherited
the RC1 version and stopped at the manifest check. The successful run
used CIS_BUILD_VERSION=0.11.0.

### Live applications v0.11.0

All five scenarios ran on the installed x64 release driver with kit
`f477402`. The five completed sessions removed eight temporary user
DSNs. An earlier empty folder had no result. The packaged SQLite CLI
checked eight databases for integrity and foreign key violations.

- Capture CIS switched from A to B, created a temporary part in B
  with integer 2147483648 and passed all six Unicode searches.
- Derive with BigIntAsText=1 preserved integer 9007199254740993
  in the new row. The operator recorded exact digits in the list
  and dialog. There was no separate screenshot of the prefilled form.
  Only the two intended creation transactions committed. Existing-row
  editing was outside these tests.
- Altium DbLib and MSDASQL read both component tables. The saved
  library enabled both tables. Screenshots confirmed Cyrillic text
  and the exact BIGINT alongside its text equivalent.
- Both ordinary pickers showed Board, Boxes, Legacy3, Legacy4,
  Parts, Parts_data and Search. All 19 shadow tables were hidden.
  Capture reported the expected absence of TMPPRTS in this list fixture.
- Both applications reported EdgeTypes and Inventory in the flat
  profile. Both row screenshots showed CIS-N-005, JOIN-76CD48-21
  and 9007199254740993. Capture used VARCHAR with NoWCHAR, OEMCP
  and ForceOEMCP enabled together. Altium retained Unicode. Capture
  displayed DecimalValue to two places. Altium and SQLite returned
  1234.125. The Altium Inventory query, operator response and Stock
  row confirmed quantity 7. Both input hashes were unchanged.

The Unicode and Derive traces contained three and nine opens respectively,
compared with two and seven in the previous release check. Each open
used the expected database and access mode. All eight connections
for the two-file scenario were read-only.

### Release build and installation

The [master build](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51848938795)
and [release build](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51850314549)
passed at signed tag v0.11.0, commit `13382cc`. All 14 files in draft
497747752 matched the Actions artifact byte for byte. Verification
with `publ.sh --release --verify v0.11.0 --from DIR` matched the
original download receipt and GitHub attestations. All 16 Windows
signatures used the development test certificate with verified RFC 3161
timestamps. Windows may show an unknown publisher.

The 28 files in kit `cis-13382cc` matched the downloaded ZIP, including
the identical standalone installer. The Windows payload is unchanged.
The controller runs from a separate test directory. Recovery uses
`cis-c23af91`, the [accepted RC1](#windows-0110-rc1-laptop-acceptance).

| Input | SHA-256 |
| --- | --- |
| Installer | `8dd951c21e5dc9fa5c692dbbd2cd0623350fa9c5f90e9c9688900a3567720268` |
| Windows manifest | `d9b30d0307a8d81480ef422255cf6bc49b7b82aa58cb32a0d3ff5c3113a01336` |
| Installed uninstaller | `eb9ae36e8f3bca7a79fb2543ed521a2a96e9fb0181dc0feea961f88af770d61b` |
| x86 driver | `74becedc280ba0080d2617b0cfad0863f9298dcce928828f00a9cf03f8c3a1a6` |
| x64 driver | `bc055af8be89f4f651452d6471ae015728930ddba00c5f2c33d7644a34aff0cc` |
| Test manifest | `3636b19ff9b38a5d3ebffd428eafbfe21427159dd1cda20829fe3819bdaa6d96` |

Local simulations checked cancellation, recovery, partial installs,
changed inputs, both package manifests and all 38 stage dispatches.
The signed installer passed Wine checks for both client architectures,
snapshot publication and rollback, component removal in either order
and cleanup after a file lock. The laptop results follow below.

Run `transition_windows.py --draft11` with the test manifest digest
above in ordinary 64-bit PowerShell. Confirm elevation and both wizards.
Select all five components for removal and installation. Keep the default
folder and leave shortcuts and PATH off. The controller checks a temporary
user DSN, both snapshot tools, six read-only published joins, ordinary
catalogs and rollback, both client architectures and the combined x64
suite. Expect `PASS Windows 0.11.0-rc.1 to 0.11.0 upgrade and regression`
after a complete transition. Keep both logs when resuming. The live checks used separate temporary profiles.

### Draft laptop acceptance and CAD handoff

The operator started the RC1 to 0.11.0 transition on 2026-12-25 at
22:06:59 UTC using controller `28e48e5`. The transition log SHA-256 was
`4276058f63575f571f6879f4f6694b16730cbfb1912d4d561a71b54c33fec2fb`.
All 110 handoff files, the RC1 recovery package and both installed DLL
hashes matched. Both registry views, one product, mask 31, 17 files
and uninstaller passed. The temporary user DSN survived and was removed.

Both snapshot utilities passed WAL, open reader, busy retry, rollback
and changed image checks. Six published joins and six ordinary catalog
and rollback routes passed. Both clients and DBC converters passed.
The two logs agreed on 38 distinct stages in order. All 78 runtime
inputs matched. Review of 135 logs found no unexpected failures.
Known Windows ANSI length XFAIL counts were 6, 9 and 42.

Read-only checks on copies of 452 database paths including eight empty
files and 39 WAL companions all returned ok. Two markers had matching
hashes and retained 9007199254740993. The Linux amd64 draft verified
the Windows cad snapshot. Independent SHA3-256 checks covered CURRENT,
the manifest and both images. The join returned 11 times 2 = 22.

For live CAD acceptance run the Capture switching and Unicode checks,
Derive with BIGINT as text, Altium DbLib, both ordinary pickers and
`test_live_pickers.py --views`. The latter creates fresh sources and a
per-run marker. Capture uses the working alpha.3 VARCHAR and ANSI
settings together. Altium retains its Unicode profile. The Linux amd64
draft passed 12 read-only opens across the two profiles, both connect
functions and three interfaces. Both sources stayed unchanged. Live
Windows results are [recorded above](#live-applications-v0110).

## Windows 0.11.0-rc.1 laptop acceptance

The operator ran `transition_windows.py --rc11` from `c99ed92` on
2026-12-25 at 20:55:20 UTC. All 110 transferred files, the alpha.6
recovery package and the [RC1 kit](#windows-0110-rc1-local-build)
from `c23af91` matched. The installed x86 and x64 DLL digests, both
registry views, uninstaller, single product, component mask 31 and
17 installed files passed. The temporary user DSN survived the
transition and was removed.

| Record | SHA-256 |
| --- | --- |
| Transition log | `51fb2556326338b828e2ca86e7ed44c1ad59417dd504c586ccf3d4959ef9ad04` |
| Combined log | `2495a4cc6cafe7fca35221a6782dfdea2941130c4b4b3505274ff81530fc6025` |

Both installed snapshot utilities passed the WAL, old reader,
rollback, busy retry, invalid input and changed image checks.
Six published read-only joins and six ordinary catalog and rollback
checks passed. Both client architectures and DBC converters passed.
Both logs showed the same 38 distinct x64 stages in order. All 78
runtime inputs still matched. Review of 135 logs found no unexpected
failures. Known Windows ANSI field length XFAIL counts were 6, 9 and 42.

Bundled SQLite 3.55.0 returned `ok` for all 452 copied database paths,
including eight empty files, with 39 WAL companions. Both markers
retained 9007199254740993. The RC1 Linux amd64 tool verified the
Windows set cad. Independent SHA3-256 checks matched CURRENT, the
manifest and both files. The join still returned 11 times 2 = 22.

The release rehearsal used the real RC1 packages with signing off on
a disposable copy. After simulating transfer without execute bits,
the updated workflow step verified all five receipts and restored
the three commands in each Linux package. The test layout produced
14 files. Checksums, archive extraction and Windows package checks
passed. The extracted Linux amd64 utility verified cad. Authenticode,
attestations and live CAD acceptance of the final draft remain open.

## Windows 0.11.0-rc.1 local build

The operator approved the alpha.6 to RC1 transition with both drivers
and all utilities. Kit `cis-c23af91` uses signed source `c23af91`
and bundled SQLite 3.55.0. The local binaries have no Authenticode
signature. Recovery uses the accepted alpha.6 kit `cis-0767402`.

Run `bash cis-fork/packaging/build-windows.sh "$package"` directly in
a clean checkout dedicated to Windows. The first attempt stopped on
a nested make jobserver warning. The next attempt shared a working
tree with Linux tests whose logs triggered the ARM64 clean tree check.
The independent build passed all three PE targets, the 15 native
programs, six shared documents, resources, exports and manifest.

| Input | SHA-256 |
| --- | --- |
| Package manifest | `49e1a1da98dec4b0743528f557dab4f9f41950bcc4857587f0299754e9f4d631` |
| Installer | `8a63d4948b9e914c5f38c6f6d48f04bc170497bb99d07bc810c040147e405c33` |
| Test manifest | `862c25bd6ee6ffdb13c0a88adb205e33b27b2e4fb02004166989e23065430cbe` |
| x64 sqlite3odbc-cis.dll | `10fabf0a1c36fc75bd9818f572d280d6c0725b8d8c463025cb6f5f8ea2159d18` |
| x64 cis-snapshot.exe | `12e829ff4ec6f2f4df72d8dbecdec2d60f49a7e5955b2f2464be57fd8dd1c910` |
| x86 sqlite3odbc-cis.dll | `6ce4522f30f4222e36f21bb93e285adc200078295186b925be3b3a2df299e98a` |
| x86 cis-snapshot.exe | `bcf7eddd8ec08baee506727133bd8e1dbc78f00770a82b166fd264d0c3166c78` |
| arm64 sqlite3odbc-cis.dll | `86e7113e3e98815fba8a1598b85455caef90a1a46e52c91ea8e5f0b79aa79050` |
| arm64 cis-snapshot.exe | `6635b3f9a3065846b242fc05de393834c87377b3e1730ae9c2ec90f35ff1217f` |
| Installed uninstaller | `c3bfa4a7d1f9628c887220dc6067a7d418feda8e3a633f4c1447fdc532379e6e` |

The private Wine prefix passed component changes, both removal orders,
locked file recovery and snapshot checks. ARM64 had static checks
only. Local transition simulations verified both manifests, cancellation,
resume, modified inputs and dispatch of all 38 combined stages.

Use `transition_windows.py --rc11` with the test manifest digest
above. The operator confirms UAC and both wizards. Keep x86, x64,
the CLI with cis-snapshot and both DBC converters. The controller
checks the temporary user DSN, both snapshot binaries, six published
read-only connections, ordinary catalogs and rollback, both installed
client architectures and the combined x64 regression. See the [laptop result](#windows-0110-rc1-laptop-acceptance).

## Windows 0.11.0-alpha.6 laptop acceptance

The operator started the alpha.5 to alpha.6 transition on 2026-12-25
at 19:17:25 UTC. The local build used source `0767402` and the
acceptance scripts at `8058f8b`. All 110 handoff files matched,
including the candidate and the recovery kit. Both installed driver
digests matched the [build record](#windows-0110-alpha6-local-build).
The installer checks confirmed both registry views, one product,
mask 31, 17 files and the expected uninstaller. The temporary user
DSN survived the upgrade and was removed.

| Evidence | SHA-256 |
| --- | --- |
| Transfer manifest | `19ffd055d820a9be93c5f296622376c12e4ee633f9169364ff13035ed4b698ec` |
| Transition log | `b82c165196c15d3eaacd21a3686d655b0b19fb8d8bdcdfe5a5fc9d57af9673be` |
| Combined upgrade log | `2495a4cc6cafe7fca35221a6782dfdea2941130c4b4b3505274ff81530fc6025` |

- Both installed cis-snapshot programs passed committed WAL, old
  reader, rollback, busy and retry tests. Invalid inputs and changed
  images left the published pointer intact.
- The published read-only pair returned 22 and refused UPDATE on
  each file. SQLConnect and SQLDriverConnect passed with direct
  wide, manager wide and manager ANSI calls. All six ordinary
  catalog and rollback checks also passed after restoring the
  source paths. Temporary profiles were removed.
- Both installed client architectures and DBC converters passed.
  Both logs list the same 38 distinct x64 stages in order. All 68
  test inputs and 10 fixtures still matched. Review of 135 logs
  found no unexpected failures. The existing Windows ANSI field
  length XFAIL counts remained 6, 9 and 42.
- The bundled SQLite 3.55.0 CLI ran read-only integrity checks on
  copies of 452 database paths including eight empty files, with
  39 WAL companions. All returned `ok`. The two markers had equal
  hashes and retained 9007199254740993. The published files matched
  the source schemas and sample values. See the [Linux cross-check](DIAGNOSTIC-ACCEPTANCE.md#alpha6-windows-snapshots-on-linux)
  for pointer verification and the four combinations of Files and Access.

The latest live [Capture CIS and Altium results](#windows-0110-alpha3-laptop-acceptance)
are from alpha.3. The alpha.6 regression used automated clients.

## Windows 0.11.0-alpha.6 local build

The local kit `cis-0767402` uses the signed source commit `0767402`,
bundled SQLite 3.55.0 and the previous alpha.5 kit `cis-2a1dba8`.
The installer and binaries are unsigned. Run
`bash cis-fork/packaging/build-windows.sh "$package"` from a clean
checkout, followed by `test_windows_package.py "$package" --commit "$commit"`.
All three PE targets, archive contents and manifest checks passed.
The x86 and x64 DSN resources matched. ARM64 differed only in the
existing class casing and status label group flag.

| Input | SHA-256 |
| --- | --- |
| Package manifest | `271a342b406a665831e32ff8c9014f1458fea7a8bf5fdc00157b654413626d0f` |
| Installer | `c4b8746a0a43fea694e847b2afc453f504c70bc7b8c8bfad5a10b0316975a123` |
| x64 driver | `fdc0fb6a26375ff2060941e341c6a84b7a9077023bb9628f16e0d340cf722710` |
| x86 driver | `f9de27b62d258bfa8c23d3fbc7b622f6e392da64c4546536e464cc7c1c582fae` |
| arm64 driver | `6b71c4f05b2cc905f751157af104e02806eb8e1c54c2ab4635f0e24ac5799fd8` |
| x64 snapshots | `7d7f58ff87f1b0ca3a7c70fe223d40c1c0343b0d36708833b3ed78d635d477f1` |
| x86 snapshots | `a1cc66c601dac2386ca80df66b6daf00d26a8369e99f0a9fb11875b0db572b27` |
| arm64 snapshots | `ae29d95f840c0cc81a564bc5dec0a87177e1a782835a658da26fdb7403eeacf6` |
| Test manifest | `6496431070c588394ad00336909d7dd5369c56b623ba52e3a431ce0cf48f23a7` |
| Installed uninstaller | `e7f8ebba37550a91f2eda6e97d467247c97be40fec9c234d2a97b7d5cbf8589b` |

The combined installer pairs cis-snapshot.exe with the SQLite CLI
selection, including removal. Both tools have distinct shortcut
records. The three snapshot programs use the SQLite and Unicode
objects from their respective CLI builds. The complete installer
contains 15 native programs and six shared documents.

In a disposable Wine prefix the installed x86 and x64 programs
created two versions. The x86 tool switched back, the x64 tool
resolved the earlier version and the CLI saw the single original
row. Removing the CLI removed both programs. The interrupted removal
and locked-file checks also passed. The separate x64 CLI and
direct Unicode ODBC probe passed. The packaged x64 snapshot tool
also created, verified and switched two versions with Cyrillic
directory and file names using a UTF-8 environment. An earlier
fixture run through the previous Windows SQLite CLI under the C
locale could not create the Cyrillic filename. The repeat used
pre-created SQLite inputs. These are emulation results. No native
Windows ARM64 runtime was exercised.

Run `transition_windows.py --alpha116` with the test manifest digest
above. The operator confirms UAC and the two wizards, keeping all
five components. Both installed snapshot tools are checked. A
temporary user profile joins two published files and checks refusal
of UPDATE on each. The script then restores the ordinary test files
and runs catalog rollback, both installed clients and the combined
x64 suite. Local simulations verified both package inventories,
input changes, cancellation, resume and dispatch of all 38 stages.
See the [completed laptop run](#windows-0110-alpha6-laptop-acceptance).

## Windows 0.11.0-alpha.5 laptop acceptance

The alpha.4 to alpha.5 transition began on 2026-12-25 at 18:36:18 UTC.
The transition log SHA-256 was
`a5cb4ca9da6fe4cf528010710064b205d0bbb5c09578e89271f4e7007ccca626`.
All 107 handoff files, the recovery kit and the installed x86 and x64
driver hashes matched. Both registry views, the single product, component
mask 31, 15 files and uninstaller passed. The temporary DSN survived the
upgrade and was removed.

- The operator saved SELECT on id, title and price and UPDATE on price
  for main.Items and then removed that grant. All six routes passed in
  each state, including the retained grants and the denial after removal.
  Six ordinary catalog and rollback checks passed.
- Both installed clients, both DBC converters and all 38 combined stages
  passed. The existing Windows ANSI length XFAIL counts were 6, 9 and 42.
  Review of 135 logs found no unexpected failures.
- The bundled SQLite CLI checked copies of 450 database paths, including
  eight empty files and 39 WAL companions. Every integrity check returned
  ok. Both markers retained 9007199254740993. Items retained its only row
  with price 11, cost 7 and payload ABCD in hex. The private value was
  41, the other BLOB remained ABCD and the join still returned 22.

## Windows 0.11.0-alpha.5 local build

The local kit `cis-2a1dba8` uses the signed source commit `2a1dba8`,
bundled SQLite 3.55.0 and the previous alpha.4 kit `cis-edc1eeb`.
The installer and binaries are unsigned. Run
`bash cis-fork/packaging/build-windows.sh "$package"` from a clean
checkout, followed by `test_windows_package.py "$package" --commit "$commit"`.
All three PE targets, archive contents and manifest checks passed.
The x86 and x64 DSN resources matched. ARM64 differed only in the
existing class casing and status label group flag.

| Input | SHA-256 |
| --- | --- |
| Package manifest | `2449e2f25b52e0c7a9c890007a499bd2fd569c7abd35a8b1da216ec743087ca2` |
| Installer | `15428f23a7ac00ea7e9cdb8194ec2f9f5a1dcc4c04398101e5b2849cc52a5f6a` |
| x64 driver | `885a40b7c17fc6633e26b0f7bd1a58e9c0c234b726ed75ea76150698e146787b` |
| x86 driver | `3a71d2685fa8b4986666862751b14cfa31396aba4f64d237c5c08ebc230a75e6` |
| arm64 driver | `96f36ab6cb804af4a0bf5baf6458a5124f3a7fc16faf480f2e3cd8f25bcba180` |
| Test manifest | `b076a594f10dff5679f7a05d559e0be88eb8b824193c3a40ef2cf12a73502ed0` |
| Installed uninstaller | `7d04e2a8de929f62105c9c2288a133268d2183e19ba99edb867bd01a2afea2b3` |

A Wine x64 ConfigDSN test used the packaged driver and a disposable
profile. It exercised inner cancel, adding a column rule, outer
cancel, switching Access off and back on, and clearing the rule.
SQL reconnects checked the effect of each change. In an earlier
run a four-byte probe for an existing profile entry returned zero
on truncation. This left a removed grant in the profile. The editor
now reads the complete entry and verifies removal. All six scenarios
passed on the final package. The x64 CLI and direct wide probe passed
in Wine, as did recovery after interrupted removal and locked files.
These results cover emulation only.

Run `transition_windows.py --alpha115` with the test manifest digest
above. The first temporary profile prompt adds a rule for main.Items.
Leave Access enabled. Choose SELECT on id, title and price and UPDATE
on price alone. Leave INSERT and DELETE unchecked. Save in both
windows. At the next prompt verify the saved choices and clear only
that rule. The test checks both states over six routes, preservation
of the seven other grants, the original data, ordinary catalog
behavior, both installed clients and the combined x64 regression.
Local simulations checked manifests, transition states and dispatch
of all 38 stages. See the laptop acceptance above for the native result.

## Windows 0.11.0-alpha.4 laptop acceptance

The complete alpha.3 to alpha.4 transition on the x64 laptop
started at 2026-12-25 17:53:30 UTC. Windows build 22622 used
64-bit Python 3.14.11. The transition log SHA-256 was
`7742f34a4474b8f8bf3af6f397106bfd125ce6474d4f6429a0b2daa2e56eca88`.
All 107 transferred files, the recovery package and both installed
DLLs matched. Both registry views, one product, mask 31, all 15
files and the uninstaller matched. The temporary DSN survived the
upgrade and was removed. Both markers retained 9007199254740993.

- The Access dialog retained nine grants after enabling and disabling.
  All six direct and manager routes passed with each state. Six more
  catalog and rollback checks passed with Access off.
- Both architectures, both DBC converters and all 38 combined stages
  passed. The existing Windows ANSI field length XFAIL counts stayed
  at 6, 9 and 42. Review of the 135 logs found no unexpected failures.
- The bundled SQLite CLI checked read-only copies of all 450 database
  paths with 39 WAL files. Every integrity check returned ok. The
  private row remained 41, Queue and Target remained empty, both BLOBs
  retained ABCD and the join still returned 11 times 2.

## Windows 0.11.0-alpha.4 local build

The local kit `cis-edc1eeb` uses the signed source commit `edc1eeb`,
bundled SQLite 3.55.0 and the previous alpha.3 kit `cis-d0b21dc`.
The installer and binaries are unsigned. Run
`bash cis-fork/packaging/build-windows.sh "$package"` from a clean
checkout, followed by `test_windows_package.py "$package" --commit "$commit"`.
All three PE targets, archive contents and manifest checks passed.
The x86 and x64 DSN resources matched. ARM64 differed only in the
existing class casing and status label group flag.

| Input | SHA-256 |
| --- | --- |
| Package manifest | `0989fb1bcbc6f5496f45af7b1f6986dd82dc883c072eeef3d1a2313bc2065697` |
| Installer | `e6a7e839c99e01c43c14786b2bdd5bbc576026db6b2cb83ba4b734893474623c` |
| x64 driver | `f09311dd4da308a97c6f5a23950bdd2a4dad57baff975609a7dea9ce6acd8643` |
| x86 driver | `b2409c7a705e61d78e2e9f034e0f0c3975e90f1c629fae9b241ea6e7fb0605e4` |
| arm64 driver | `08ac39727f0d8578fee67a0dfa95d03877aa699cfcd52ecdb41c944ff3820e54` |
| Test manifest | `c4d36f47247baeda4ae128f369b9737d190883a6d2c0d5b197157ca181881da5` |
| Installed uninstaller | `e9515ec14df14a86227fc0f1ed5c9c3f89fa8c5f740eae61ed77a61570f51092` |

The Wine x64 probe used the same DLL as the final package. It
exercised ConfigDSN, cancel, enable and disable, checked the stored
grants and reconnected through SQLConnectW. It also checked flat
and qualified TEMP view metadata. An early probe expected SQL_SUCCESS
on an unrestricted DELETE matching no rows. Allowing SQL_NO_DATA
for that case corrected the test. Restricted deletes had to fail.
A separate nine-rule check initially wrote inconsistent whitespace
in the second input and its expectation. With the actual fixture
values the stored rules matched exactly before and after both saves.
The CLI and direct wide probe and the isolated installer recovery
test passed in Wine. These checks do not establish native Windows
or ARM64 runtime results.

The `--alpha114` controller verifies both packages and the script
and fixture manifests. In the disposable Access profile it first
prompts to turn **Restrict table access on reconnect** on, then off.
Expect nine grants to survive both saves. The script checks all six
connection routes in each state and then the regular catalog suite,
both installed clients and the 38-stage combined x64 regression.
Local simulations exercised upgrade, already-installed and absent
states, manifest refusals and dispatch. See the laptop results above.

## Windows 0.11.0-alpha.3 laptop acceptance

The full upgrade from corrected alpha.2 completed on the Windows
x64 laptop. All 106 transferred inputs matched. The transition log
SHA-256 was `d24fd387b4f5b0fa9955da948c5d979eec0083592571bce53baabd544b9bca71`.
Both DLLs and all 15 installed files matched with one product and
component mask 31. The upgrade marker survived, the Files editor
saved both views and the temporary profiles were cleaned up.

- Both view modes passed six routes each. The six underlying catalog
  and rollback checks passed separately.
- Both client architectures, both DBC converters and all 38 combined
  stages passed. The known Windows ANSI diagnostic field length
  XFAIL counts remained 6, 9 and 42.
- An independent read-only integrity check on copies of all 450
  database paths with their 39 WAL files returned ok for every path.

**CAD observations, 2026-12-25 16:17 UTC.** Both screenshots show
EdgeTypes and Inventory. The Capture screenshot resolves the extra
underscore in the console response. Altium displayed CIS-N-005,
JOIN-101DBE-21 and 9007199254740993, with quantity 7 in Inventory.
Both source hashes matched and both test DSNs were removed.
Capture listed Resistor but failed with ORCIS-6245. The picker also
reported hidden TMPPRTS. The trace shows three executions of the
filtered projection with no SQLite error. It does not record the
client's fetch status or C bindings.

The DBC declares Description as VARCHAR(255). Replaying the captured
SQL on Linux amd64 with copies of the files reported WLONGVARCHAR
of size 65536 for TEXT and WVARCHAR of size 255 for VARCHAR.
Both fetched successfully in the browser replay.

**Capture repeats on the same installed alpha.3 DLL, 2026-12-25 UTC.**
At 16:55 `--capture-varchar` still produced ORCIS-6245 followed by
ORCIS-6020. At 17:09 `--capture-ansi` succeeded with the same VARCHAR
declaration and NoWCHAR=1, OEMCP=1 and ForceOEMCP=1 together.
Both copies of each database matched the original by SHA-256 and
the DBC files matched after normalizing the temporary DSN name.
This comparison establishes a working profile. It does not identify
which switch was necessary or whether TEXT would work with it.

The screenshot and session log confirm CIS-N-005, JOIN-101DBE-21
and 9007199254740993 with BigIntAsText=1. The screenshot also shows
Ёж. DecimalValue displays 1 234,12 while replay of the captured SELECT
returns 1234.125. Display precision alone does not establish the value
bound by Capture. All four connections reported actual_ro=1, both
integrity checks passed and the temporary DSN was removed. This test
covered reading only. The successful session log SHA-256 is
`8e9198eb45d8b322b6fc198aff6d3ecc6bc7be9b2b177f15437ad94b293f6cac`.

**Original CAD procedure.** Run `test_live_pickers.py --views` on this
installation. Check the actual table lists in Capture CIS and Altium
DbLib, then read the one EdgeTypes row. Both files must stay unchanged.
The description joins a per-run marker from the attachment with
three times the quantity. Integer64 uses the existing BIGINT-as-text
compatibility mode for the CAD clients. The typed BIGINT metadata
checks above run separately. On Linux amd64 all six routes listed
only EdgeTypes and Inventory and returned CIS-N-005, Resistor, the
expected marker and 9007199254740993.

## Windows 0.11.0-alpha.3 local build

The `cis-d0b21dc` kit pairs the corrected alpha.2 installer
(`cis-332ad1e`) with the local x86, x64 and ARM64 build at
`d0b21dc`. Both are unsigned. The first Windows build was rejected
when GNU make reported nested jobserver warnings. A fresh clean
checkout passed `bash cis-fork/packaging/build-windows.sh "$package"`
directly with bundled SQLite 3.55.0. Manifest, architecture,
imports, exports and installer archive checks passed. The new Views
dialog (106) matched byte for byte across all three DLLs. The DSN
dialog (105) matched exactly on x86 and x64. ARM64 retained the same
differences as alpha.2 in class name casing and WS_GROUP on the
non-interactive file status label. No native ARM64 run in this step.

| Input | SHA-256 |
| --- | --- |
| Package manifest | `66180e41139e5ef8b0c50d73529fd7975b7072f297e3789909f9e17ada339340` |
| Installer | `d1f78abd3a48e4a9762145b3dc307c9a143ce7354eb27dfddcebe70222ddfeca` |
| x64 driver | `f342504b76b48a22024770ff40035365e209ee689f4d8a25ca2752e66834035f` |
| x86 driver | `a4aff5fee109b1a5296fbe3724db6caf1ac5f03d1424c7f35a303de9bde8f233` |
| arm64 driver | `118b7d329f7ed095adf958e6f7c8fa8f28b2b2b75d71c3f04f79bdfd6d1fed67` |
| Uninstaller | `f969b7be740cd7666c48fdf94e7e5a6a041767dc121b18aef3fb3335a24828aa` |
| Test manifest | `8d6c29470995968f5b6337a9eeece33c4abe6714b0e49cb066829297f1d56e06` |

The following local tests used disposable Wine prefixes on Debian.

- The x64 express CLI and direct Unicode ODBC probe passed. A separate
  x64 dialog probe checked cancel, add, save, disable, reopen and
  remove, then added Inventory alongside PriceBook. The profile
  reconnected with SQLConnectW in both listing modes. SQLTables,
  SQLColumns, SQLDescribeCol and the IRD agreed on the view identity
  and result types. The test covered no rows, NULL, 22 and 9007199254740993.
- A focused installer test on this package installed both architectures
  and all tools. Silent setup refused to overwrite a staged removal.
  A locked x86 DLL caused removal to roll back. Releasing the lock
  allowed complete removal in the disposable prefix.
- The controller simulations used real manifests and mock Windows
  operations. They checked normal upgrade, absent and already-installed
  states, incorrect manifest and wheel, the view editor dispatch and
  the 38-stage combined suite selection.

**Pending on Windows.** Run `transition_windows.py --alpha113` with
the test manifest digest above from 64-bit Python. Use the normal
folder, both drivers, all tools, no shortcuts or PATH changes. In
the temporary User DSN leave PriceBook unchanged. On Files open
Views, add Inventory with `SELECT qty FROM inv.Stock` and `AUTO`.
Enable **List selected views only**, click **Test all** and save.
Expect main RW and inv and ref RO. The script verifies the saved
profile, six paths in each view mode and six catalog and rollback
checks before client and x64 regression tests. Capture CIS and
Altium require separate checks after laptop acceptance.

## Alpha.2 Windows laptop result

Windows build 22622, Python 3.14.11 x64 and pyodbc 5.5.0 passed
the resumed installation and runtime tests. The corrected script at
`712e738` ran once on the laptop with the `cis-332ad1e` kit. The
remaining folder was present, the old registrations were absent and
only the installation wizard ran. The log does not identify the
remaining files or say whether Retry was needed. The earlier removal
and this setup are separate runs. All 106 transferred inputs still
matched. The transition log SHA-256 is
`a0af6566c7891526b6612d7d261c12a78d4538d16223c676c884e2edb7ecdcb0`.

- Both registry views, installed DLLs, uninstaller and all 15 files
  matched. One product had component mask 31. Three temporary profile
  checks passed and the Files editor's separate User DSN was removed.
- The saved file selection reconnected with main RW and two RO files.
  Direct W, manager W and manager A each passed SQLConnect and
  SQLDriverConnect. All six checked catalogs, rejected the stock write
  with 25006, rolled back the main update and returned 22 from the join.
- Both architectures passed ANSI and wide clients with StepAPI off
  and on, plus both DBC conversions. BIGINT and CIS replay passed.
  The outer and inner logs agreed on all 38 combined x64 stages.
  The Windows manager's ANSI diagnostic field length XFAIL counts
  matched 0.10.0 (6 client, 9 diagnostics and ARD, 42 SQLite errors).
- A separate read-only SQLite 3.55.0 check on copies with their 39 WALs
  returned `ok` for all 450 database paths, including eight empty files.
  The two markers retained 9007199254740993 and equal hashes. The
  main price 11 and stock quantity 2 still produced 22. No live
  Capture CIS or Altium run is claimed here.

## Alpha.2 Windows cleanup and resume

Three laptop attempts with the original alpha.2 kit stopped before
setup. The first passed the installed 0.10.0 checks and the temporary
DSN connection, ran removal and cleaned up the DSN. All three found
neither a product nor a driver registration in either registry view.
The old script rejected the remaining directory without listing it.
The first upgrade marker passed `PRAGMA integrity_check` and retained
9007199254740993. No alpha.2 installation was observed.

Use the `cis-332ad1e` kit with `transition_windows.py --alpha112`.
The test manifest pins the scripts, which in turn pin both packages.
The version stays 0.11.0-alpha.2. The installer was rebuilt locally
with `bash cis-fork/packaging/build-installer.sh 0.11.0-alpha.2` from
`332ad1e`. All 12 programs and DLLs match the verified `4ee35c7`
payload below. The installer remains unsigned.

| Corrected input | SHA-256 |
| --- | --- |
| Package manifest | `fe51d8fc5d2befbe1db583afdc1766bc0b4afa1f356df50ec066e6ffe786eaa1` |
| Installer | `95cf43def0592b840a18ab08721345018fdff96f8ca0a45d2f03593ab18a6b28` |
| Installed uninstaller | `f2a25a5cfa44b2295515e9e49306c8e6d8fcdd352abbb6d23399fb7dfdd748f8` |
| Test manifest | `5f660cbaf3f34cc575079776b94d8c50feb0b8d5a27c1a11777c27bc906bb765` |

The transition opens the uninstaller from outside the installation
directory. After seeing the setup mutex it waits for the wizard to
close. Only the pre-install checkpoint allows a leftover directory.
It checks both registry views and rejects redirected roots. Setup
verifies ownership and asks before cleanup. The script never executes
a leftover uninstaller on a resume. Strict checks still apply after
setup and to independent removal tests.

Local results on Debian with temporary Wine prefixes and test data

- `test_windows_package.py` passed with the original driver and tool
  hashes. The x86 installer still passed the Windows 7 import checks.
- A local GUI harness in Xvfb held a 0.10.0 x86 DLL renamed with the
  `.cis-remove` suffix, with no product entry. Setup asked for approval,
  stayed open on the first Retry and installed both drivers after the
  harness released the lock before the second Retry. The same sequence worked for removal.
  Cancelling before staging preserved the installed files. The harness
  initially tried to reopen removal before closing the cancelled page.
  The rerun waited for exit code 2. With a missing document and a
  staged DLL, the uninstaller offered full cleanup, retried the lock
  and preserved an unrelated `keep.db`.
- The full `test_wine_installer.py` run passed both component removal
  orders, safe reuse of an empty directory, silent refusal on unknown
  and staged files, rollback with a locked DLL and final removal.
  `test_installer_shell.cpp` passed the PATH, menu and 24 mask checks.
- `python3 -B cis-fork/tests/test_transition_windows.py` passed all
  three offline tests. Local simulations reproduced the original refusal,
  allowed resume, retained strict registry and path checks and verified
  the startup timeout no longer cuts off a running wizard. Both real
  package manifests, 67 test entries and 10 fixture entries passed.
  Dispatch checks used simulated Windows clients.

See the [resumed installation](#alpha2-windows-laptop-result) above.

## Windows 0.11.0-alpha.2 local build

`bash cis-fork/packaging/build-windows.sh "$package"` built the
unsigned x86, x64 and ARM64 installer from `4ee35c7` using bundled
SQLite 3.55.0. The combined package passed the archive, imports,
exports and resource checks. All tests below used temporary Wine
prefixes on Debian. The laptop used the corrected installer above.

| Input | SHA-256 |
| --- | --- |
| Package manifest | `29d099b2a67c1726942af2503706e11ec545fa03e4f6aaa648d039a81e365298` |
| Installer | `c5b0ede268677d08e5f56f6e477cd44a949530dfa1e42cc09bfd7027fd48542d` |
| x64 driver | `7e5988d4eb9fb076da8d8ada7d75542a5850f15b7a3c1e1050964e7758807810` |
| x86 driver | `e89d52a3ffbd6bd753ad7dd905c098e35146c77ef63d0833dc66fd9bb7084a76` |
| arm64 driver | `759cb48084706d6803aa13f5493913f2e08bb21ff85719eef94e7a585a258dbc` |
| Uninstaller | `a249c41314ed0d3727049c6c4ed26f2fc1c3f44ab83a205e290dc08ad5a2fbcc` |
| Test manifest | `f8f7c021885413ed47c5777689f498b9dac2c98de196c5d944d59d3847380336` |

The x64 express test passed the CLI, direct Unicode ODBC and metrics
checks. An additional x64 probe opened a named DSN eight times using
SQLConnectW and SQLDriverConnectW and all four RO/RW pairs. It checked
JOIN, write outcomes, catalog support, SQLTablesW patterns and separate
SQLColumnsW results for two identically named tables.

The full Wine installer command reached its external 210-second
timeout after mask 14. The x86-first removal sequence had already
passed through mask 0. A fresh Windows 7 Wine prefix ran the remaining
sequence from the same installer test with no outer time limit.
Masks 10, 30, 14, 0, 31, 31 and 0 passed, including x64-first removal,
rollback with the x86 DLL locked and complete removal after release.
This was a split run. All reported uninstaller hashes agreed.

A separate x64 development DLL exercised ConfigDSN on a virtual
desktop. Selecting two files in Open, Test all, global read-only,
removing entries, Cancel, saving an alias and toggling the profile
off and back on passed. The automation had to wait for the visible
dialog and select files in the list after a text-only attempt timed
out in Wine.

The [transition](transition_windows.py) from 0.10.0 targets both
installed drivers, all tools and a temporary User DSN. The
[Files check](test_windows_multifile.py) asks the operator to select
Reference.db and Stock.db together, verify main RW and both attachments
RO, and save. It then checks the saved list, six ODBC catalog paths,
read-only rejection and rollback. Both client architectures and all
38 x64 stages follow. The local transition simulations cover normal
launch, resuming an installed pair and preflight refusal on changed
inputs. No laptop or live application result is inferred from them.

## Windows 0.11.0-alpha.1 local build

The combined unsigned package from `3f5712d` used bundled SQLite 3.55.0.
An outer parallel make invocation caused nested jobserver warnings and
the Windows warning check stopped the first build. A shared checkout
with transient test output also failed the clean-tree check. Running
`bash cis-fork/packaging/build-windows.sh "$package"` independently in
a clean checkout of the same commit passed. Keep both checks enabled.

| Input | SHA-256 |
| --- | --- |
| SHA256SUMS | `997b77891f97117ed18a2fb15311140068089e88112175c05e5f657c9f1cd195` |
| Installer | `0748ddf9665ef5645c8ef4475840c65f82ed4bf8965a4c0f908d46f96327401d` |
| x64 driver | `b91998d1115df9b5f1858dc2007edb22194cc502c4d89e2b41c748b221b7f2ed` |

Package checks covered the x86 installer, all 12 programs for x86,
x64 and ARM64, shared documents, resource versions, dialogs and ODBC
exports. The x64 Wine express check passed in 34 seconds with the CLI,
direct Unicode client, independent readback and nine metrics records.

A separate x64 test used a disposable Wine prefix, a named profile and
two temporary databases. Direct SQLConnectW and SQLDriverConnectW each
passed all four pairs of RO and RW. Both update results, the source
read-only flag and a join returning 22 matched expectations. The
connection string specified MultiFile=0 and Database=:memory: to check
that the active profile still selected both files.

No installation, native Windows execution, GUI interaction or live
CAD check was performed for this build. The Windows station remains
on 0.10.0. See the [Linux results](DIAGNOSTIC-ACCEPTANCE.md#0110-alpha1-multi-file-profiles-on-linux).

## Windows 0.10.0 draft

[Release run 51766587121](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51766587121)
built draft 497187740 from signed tag v0.10.0 at
`60136800b51f86d186f0c3adafabf39066ff169a`. All 14 downloaded assets matched
the Actions artifact and passed attestation checks. All 13 Windows
signatures used the prior test certificate with verified RFC 3161
timestamps. The certificate is not publicly trusted.

| Input | SHA-256 |
| --- | --- |
| Windows SHA256SUMS | `b172225304eaeeda18c8e6755dcc4a4313111bfc48bb03f3f798a747205ad76f` |
| Installer | `57a14cc0e3725b7e23c741e2c7e9b051e87cb731a784ba57e25f36c50af59a23` |
| x64 driver | `556b803e707e789ec70cf6ba20bec6db7c1d6853898fea39a90a5bf4c9a51ee6` |
| x86 driver | `846b50285e51a2121aceab577585e44e5dd805492a6356db67383786d3dab355` |
| ARM64 driver | `691114df3cf6125cbdecd7fd09843b684e40491e8089b9bbfdd329ccfb67806d` |
| Installed uninstaller | `a23c21938941537c954ca08e740c05d393e342dec33de6adb3948311eaadf169` |
| TEST-SHA256SUMS | `02e6013abdda15ab3f3a7b0573967f63647d03cbe1f6aab1b7ddb64920667b7c` |

The first Wine check reached both installed clients before timing
out during removal. A fresh isolated run completed setup and removal
in 65 seconds with the same uninstaller hash. The separate x64
express check took 25 seconds. The installed results follow below.

1. Keep the [local RC1](#windows-0100-rc1) for recovery. Close ODBC
   clients. Run [transition_windows.py](transition_windows.py) from
   ordinary PowerShell with `--draft10` and the test digest above.
2. Approve UAC for each wizard. Remove both RC1 drivers and all tools.
   Select x86, x64 and the three tools for the draft. Keep the default
   folder. Leave Show all architectures, shortcuts and PATH off.
3. Expect the temporary User DSN and marker to survive. Check eight
   installed client cases, two converters and 38 combined stages.
   Require `PASS Windows 0.10.0-rc.1 to 0.10.0 upgrade and regression`.
   Keep earlier logs on retry. Stop on partial installation.
   Live CAD checks and publication are separate.

### Windows x64 laptop result for the 0.10.0 draft

The [signed controller](https://github.com/Igorbunow/sqliteodbc-cis/blob/ed6869708606cbf16098e6044470c16318a9a1b3/cis-fork/tests/transition_windows.py)
completed both wizards in run `20261225T102158.341240Z` on Windows
22622 with Python 3.14.11 x64. Both DLLs, registry views, all tools,
the single uninstall entry and both uninstaller hashes matched.
The User DSN survived the upgrade. All three temporary profiles
were removed. Both databases retained the integer 9007199254740993.

All eight ANSI and wide client cases passed across both architectures
and StepAPI settings. Independent checks verified BIGINT and BLOB
values, trigger results and 72 metrics records. Both DBC converters
passed. All 38 combined x64 stages ran with 76 unchanged inputs.
Windows ANSI exceptions matched RC1 (6 client, 9 retry and descriptor,
42 SQLite diagnostics). All 801 returned files matched the local copy.
The draft amd64 CLI passed integrity and foreign key checks on copies
of all 447 databases. The original 525 database and sidecar files
retained their hashes.

| Evidence | SHA-256 |
| --- | --- |
| transition.log | `0da98b00f0353321cbebbc37016ad57598bfb2b9d8d3f1a56115ebb21d01f256` |
| Combined upgrade.log | `2495a4cc6cafe7fca35221a6782dfdea2941130c4b4b3505274ff81530fc6025` |

### Live applications v0.10.0

On 2026-12-25 UTC the [live scripts](https://github.com/Igorbunow/sqliteodbc-cis/commit/aec66c8297bc1b6659bc04ca9be6fd11b88a786b)
checked the installed x64 DLL and required tools against the signed
draft package manifest. All six temporary User DSNs were removed.
The four completed sessions returned 33 files. An earlier empty
directory contained no evidence and was excluded.

| Session UTC | Observed result |
| --- | --- |
| 11:52:06 | Capture switched A to B, committed one temporary part with 2147483648 in B and passed six read-only Unicode searches. |
| 12:00:07 | Derive with BigIntAsText preserved 9007199254740993 in the new part. The operator confirmed the list and form digits in the log. No separate form screenshot was provided. |
| 12:05:26 | MSDASQL and Altium read Capacitors and Resistors. The saved DbLib enabled both. Screenshots confirmed Cyrillic text and matching Integer64 and CodeText values. |
| 12:17:42 | Both picker screenshots and logs showed Board, Boxes, Legacy3, Legacy4, Parts, Parts_data and Search. All 19 shadow tables and SQLite statistics tables were hidden. |

The Capture picker reported missing TMPPRTS as expected for the
read-only fixture. The traces recorded 2, 3, 2 and 7 opens for A, B,
Search and Derive respectively. Every open used the expected file
and access mode. Only B and Derive showed inserts into TMPPRTS and
EdgeTypes followed by commit. Existing-row editing in the Capture UI
was outside this check. The draft amd64 CLI verified integrity and
foreign keys on copies of all six databases. Both inserted values were
SQLite integers. The Altium and picker databases matched their fixtures.

### GitHub release v0.10.0

[Stable v0.10.0](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.10.0)
was published as Latest from draft 497187740 without rebuilding.
The signed tag points to `60136800b51f86d186f0c3adafabf39066ff169a`.
All 14 asset IDs, sizes and hashes matched after publication.
The SHA-256 of SHA256SUMS is
`d27329e550076d437c0d5f9b8b48cb9a4b0b9263f0b67d82917e3ed2318302fd`.
All ten Linux packages passed the bundled-manager express checks
in 1 to 22 seconds each. The [full RC1 results](DIAGNOSTIC-ACCEPTANCE.md#local-linux-acceptance-for-0100-rc1)
apply to the unchanged driver code. The Wine x64 CLI and direct
ODBC probe took 25 seconds. Windows ARM64 was checked statically
in this release run. See the earlier native installer checks below.

## Windows 0.10.0-rc.1

The local package was built with bundled SQLite 3.55.0 from
[70afec5](https://github.com/Igorbunow/sqliteodbc-cis/commit/70afec5aab868caa324e846528ceac121b5faaae).
The driver and installer sources are unchanged from alpha.4. The version
and binary digests changed. Use this local package for the laptop and
keep the [local alpha.4 pair](#windows-x64-upgrade-procedure-for-alpha4)
available for recovery. Both packages are unsigned.

| Local RC1 input | SHA-256 |
| --- | --- |
| SHA256SUMS | `d9cf1059300dcb75e7e27ea174cc6eb131a9625b1fd192bf3526a1328e1d3dd7` |
| sqliteodbc-cis-windows-0.10.0-rc.1.exe | `572996b8b12bd8d2b4aa9ea5a5bb9f7c56c0ca2b495edd6b2eb1ecf8f30e84fa` |
| x64 driver | `1b91cbf3d96b01137915d63be4953bbffede361cae7ecafd76eb72cd82fd1e90` |
| x86 driver | `e38ed7ecc0aff714510774e0fbb58c423aff9a1011eee779709f9680abb530f9` |
| ARM64 driver | `87d864fbbff46a2495e7a07d7384c34f049d5d6438adde1bc679ae60da33e5be` |
| Installed uninstaller under Wine | `12234704630e2371fff3a551d1bc48af0acf10566efb3c7f60e32f2e55b9619b` |
| TEST-SHA256SUMS | `16487b7107d606bad51912c030eaacbd90fe55c927ddc999fef23f2e76a0d9bc` |

On 2026-12-25 UTC [test_windows_package.py](test_windows_package.py)
verified the 12 programs, dialogs, exports and PE imports. Two private
[test_wine_installer.py](test_wine_installer.py) runs covered x86 only
and x86 with x64. The CLI, ODBC clients, component changes, architecture
refusals, rollback on a locked file and both removal orders passed.
The uninstaller digest agreed in all 13 observations. Wine checks do
not qualify a native Windows 7 host or Windows on ARM. The separate
[Actions package](DIAGNOSTIC-ACCEPTANCE.md#complete-package-check-for-0100-rc1)
passed static inspection. It has a different version and hashes.

### Windows x64 upgrade procedure for RC1

1. Close ODBC clients. In ordinary x64 PowerShell run
   [transition_windows.py](transition_windows.py) with `--rc10` and the
   TEST-SHA256SUMS digest above. The controller checks both manifests,
   the installed pair, the test inputs and the matching pyodbc wheel.
2. Approve the two wizards separately. Remove both drivers and the
   three tools. Install x64, x86 and all three tools in the default
   folder. Leave **Show all architectures**, shortcuts and PATH off.
3. Verify the temporary User DSN and marker across removal and setup,
   all eight installed client cases, both DBC converters and the 38
   x64 stages selected by `--installed --combined`. Require
   `PASS Windows 0.10.0-alpha.4 to 0.10.0-rc.1 upgrade and regression`.
   Retain every log. A retry with RC1 installed tests the runtime only.
   An empty installation permits resuming setup. Stop on partial state.

The controller passed simulations of full, resumed and rejected runs,
including changed inputs and cancelled wizards.

### Windows x64 laptop result for RC1

The [signed controller](https://github.com/Igorbunow/sqliteodbc-cis/blob/0469577768463b84448197cf28b7fdeda058c7ee/cis-fork/tests/transition_windows.py)
completed both wizards in run `20261225T012536.228441Z` on Windows
build 22622 with x64 Python 3.14.11. The alpha.4 and RC1 checks
matched both DLLs, both registry views, the three tools for each
architecture, the uninstaller and the single product with component
mask 31. The temporary User DSN connected before and after replacement.
All three temporary profiles were removed. Both marker databases
retained the exact integer 9007199254740993.

All eight x86 and x64 installed client cases passed with ANSI and
wide calls and both StepAPI settings. Independent reads confirmed
BIGINT, BLOB and trigger results. The CSV files contained all 72
expected records, including interruption and retry. Both DBC
command-line converters passed.

The 38 x64 stages used 76 unchanged inputs. The stage summary matched
[alpha.4](#windows-x64-laptop-result-for-alpha4) byte for byte.
The RC1 x64 digest appeared in 54 nested logs. None of the 134
nested logs contained an alpha.4 driver digest. Windows ANSI
diagnostic length exceptions matched alpha.4 at six client cases,
nine descriptor and retry cases and 42 SQLite diagnostics.

All 801 returned files matched the local copy. The local RC1 amd64
SQLite 3.55.0 CLI ran `integrity_check` and `foreign_key_check` on
disposable copies of all 447 databases. All passed. All 525 original
database and sidecar files retained their hashes. Live Capture CIS
and Altium sessions remain pending on the eventual draft.

| Evidence | SHA-256 |
| --- | --- |
| transition.log | `b0d9993243c269cb621435ad4eb4a70fb7060de96d8fc3e24579c6bdb691ddc8` |
| Combined upgrade.log | `2495a4cc6cafe7fca35221a6782dfdea2941130c4b4b3505274ff81530fc6025` |

## Combined Windows installer alpha.4

Candidate `fd85de5fa653139b7588ea8da7ceaa5acc45d906` is an unsigned
development build. The [build and first run](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51680157217)
used Debian 13, MinGW GCC for x86/x64 and LLVM-MinGW 20261215 UCRT for
ARM64. The [completed retest](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51681075487)
used the same file on both Windows runners. No rebuild took place.

| Item | SHA-256 |
| --- | --- |
| sqliteodbc-cis-windows-0.10.0-alpha.4.exe from Actions | `1ced58b413dbc28266811edd2a7964051229d4c30a7bca76d23116831f2f5715` |
| SHA256SUMS from Actions | `3ce71624000728986de69df99933fcde485dabda1599e9876374f283d3b5ed3c` |
| Receipt covering SHA256SUMS and the three test clients | `66bd7435b658b9e3abd779f4d6387fdfb4faf8856cd9922fd4b326d91ded4019` |
| Local installer from the same source | `0a154777110ddd5944115a3f578de31aad7becac8bc8c7ad3590c4f6073dbe71` |

Extraction matched all 12 programs and six documents against the
Actions manifest. Eight programs matched the local build byte for byte.
The x86 and x64 CLI and driver differences were confined to PE time
stamps, DLL export timestamps and checksums. The installer is PE32 x86.
The three plug-ins and all x86/x64 payloads passed the subsystem and
known post-Windows 7 import checks. Both SQLite programs retain the
native try-lock. The x64 CLI resolves its precise clock dynamically.

| Hosted Windows OS | Initial selection | Registered client checks |
| --- | --- | --- |
| Windows 11 ARM64, build 26200 | ARM64 | ARM64, x86, then emulated x64, 12 cases |
| Windows Server 2025 x64, build 26100 | x64 | x64 and x86, 8 cases |

The [client test](test_windows_installer.py) checks the interactive
defaults, **Show all architectures**, switching and cancellation before
installing silently. Each client uses the registered DLL via Windows
ODBC, ANSI and wide calls and both StepAPI settings. Assertions cover
the actual DLL path, long values, interruption and retry, metadata,
metrics and independent database readback. Each installed SQLite CLI
returned 42. A locked x86 DLL forced rollback. A temporary read-only
User DSN still returned 9007199254740993 after rollback and after
removal and restoration of the native driver. Both hosts ended without
the test DSN, installation, product inventory or working directory.

The initial ARM64 job tried to overwrite a still-mapped private
uninstaller. The [next attempt](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51680908893)
completed product removal but Windows still held the last temporary
copy. The test now creates distinct copies and retries only deletion
of a private copy for up to 30 seconds on sharing or access errors.
ARM64 needed at most one 200 ms delay. The x64 host needed none.

The [workflow](../../.github/workflows/windows-installer-acceptance.yml)
requires an approved development/0.10.0 push with `[setup-check]` and
a matching path. Set CANDIDATE to a reviewed source revision first.
The artifact contains the installer, three clients and two checksum
files for one day. It contains no databases or profiles. Use only
disposable GitHub-hosted machines for elevated Windows installation.

The explicit `[setup-retest]` mode skips compilation and checks the
pinned transfer receipt for run 51680157217, attempt 1. To use another
artifact, review its run, attempt, source and receipt before updating
all three pinned values. Never reuse an expired transfer.

### Local checks for the combined package

The recorded build used `fd85de5fa653139b7588ea8da7ceaa5acc45d906`.
For a new check set `package` to the output directory of a verified
[combined build](../../docs/BUILDING.md#build-the-combined-installer).
Use the acceptance test revision containing the 32-bit Wine checks.
Set the tool locations for the local installation. The mixed prefix
requires compatible 32-bit and 64-bit Wine loaders and a 64-bit server.
The x86-only run uses a separate 32-bit prefix. Neither test reads or
changes a normal Wine profile.

~~~bash
export PATH="$PATH:$CIS_LLVM_MINGW_BIN"
source_commit=$(sed -n 's/^commit=//p' "$package/build-info.txt")
test -n "$source_commit" || exit 1
python3 -B cis-fork/tests/test_wine_installer.py "$package" --commit "$source_commit" --x86-only \
  --wine "$WINE32" --wineserver "$SERVER32"
python3 -B cis-fork/tests/test_wine_installer.py "$package" --commit "$source_commit" \
  --wine "$WINE32" --wine64 "$WINE64" --wineserver "$SERVER64"
~~~

The actual Actions installer was unpacked and checked against the
pinned SHA256SUMS. Both the transferred and local installers passed
the two Wine runs in separate fresh prefixes. The Vista
version profile was rejected before installation. In the Windows 7
profile a pure x86 prefix accepted native x86 and rejected x64, ARM64
and mixed choices. The mixed prefix passed both removal orders,
per-tool changes, rollback while locked and complete cleanup. The
registered clients and installed CLIs ran successfully. The
[isolated timer check](windows_cli_clock.c) exercised both API lookup
outcomes independently of Wine's exports.

Wine reports a Windows version but provides its own system DLLs.
There was no physical Windows 7 RTM, 32-bit Windows or Windows 10
ARM64 acceptance, and no CAD application run in this cycle.

### Windows x64 upgrade procedure for alpha.4

Use the local installer in the table
above and the unchanged 0.9.0 release from `e7eb90c` for recovery.
The local package includes the full build record. Its manifest and
uninstaller differ from the Actions package. Do not mix the two.

| Local input | SHA-256 |
| --- | --- |
| SHA256SUMS | `f437c37d6a73fd05df1843664fe48a1422c1866a37aede6f803d4c5947ed9fe7` |
| x64 driver | `21eb923d9ee76d903512f1088edff89496c5e2e903dc17d0c1db40f790dac404` |
| x86 driver | `f966ef85dad9b6e31e823d1c681d860535364b75a88ea7c8e8ab36d321a5ea56` |
| Installed uninstaller recorded under Wine | `3eb7f254d8fb86dd6b0a867f3794aca1048986c6a57cc9b06d1f08e8014c6809` |
| TEST-SHA256SUMS including the two clients from the Actions receipt | `9cfc6e2ca7eca06d861f7cf0ffea01cf53b9347bdfa876fe74394a34658b1c4c` |

1. Close all driver clients. Run [transition_windows.py](transition_windows.py)
   with `--alpha4` and the test manifest digest in an ordinary x64
   PowerShell session. The controller checks both packages, the test
   inputs, the Python wheel and the existing installation before removal.
2. Approve the two interactive wizards separately. Remove both drivers
   and all three tools. On **Drivers and tools** keep x86, x64 and
   all three tools checked. Leave **Show all architectures** off.
   Keep the default location and leave shortcuts and PATH unchecked.
3. Check the temporary User DSN and database across the transition,
   eight installed ANSI and wide client cases, both DBC converters
   and `--installed --combined` with all 38 x64 stages. Require the
   final line `PASS Windows 0.9.0 to 0.10.0-alpha.4 upgrade and regression`.
   A retry with a complete target skips both wizards. A verified empty
   installation resumes setup only. Neither proves a full transition.
   Retain the original log. Stop on a partial or unexpected installation.

### Windows x64 laptop result for alpha.4

The [transition controller](https://github.com/Igorbunow/sqliteodbc-cis/blob/92cfee1004ecace0ae3ed9d2798b7ccc32c3de29/cis-fork/tests/transition_windows.py)
completed the full 0.9.0 to 0.10.0-alpha.4 upgrade on Windows build
22622 with x64 Python 3.14.11 at `20261225T002847.501459Z`. The log
shows both wizards in order. Both registry views, one product with
component mask 31, both DLLs and the installed uninstaller matched
the expected packages. The x64 User DSN connected before and after
the transition. All three transition profiles were removed. Both
marker databases held the exact integer 9007199254740993.

Both architectures passed ANSI and wide installed client calls with
StepAPI 0 and 1. Independent reads of the eight databases confirmed
BIGINT, BLOB and trigger results. The eight CSV files contained all
72 expected records including interruption and retry. Both DBC
command-line converters passed.

The installed x64 combined suite passed all 38 stages with 76 unchanged
inputs. The stage order and Windows manager ANSI diagnostic length
exceptions matched the [0.9.0 run](WINDOWS-RELEASES.md#github-release-v090) exactly.
The client checks reported six cases, the descriptor and retry suite
nine, and SQLite diagnostics 42. These counts describe Windows ODBC.
Linux unixODBC is assessed [separately](DIAGNOSTIC-ACCEPTANCE.md#linux-i386-armv7-and-risc-v64-for-0100-alpha4).

The 801 returned files matched the local evidence copy. SQLite 3.55.0
from the released 0.8.0 amd64 package passed integrity and foreign key
checks on disposable copies of all 447 databases. All 525 original
database and sidecar files remained unchanged. Live Capture CIS and
Altium sessions remain part of draft acceptance.

| Evidence | SHA-256 |
| --- | --- |
| transition.log | `1037c5fb286e7802312e2ac75e3cfb8a852f5aa76831e7137f4698d851172d5a` |
| Combined upgrade.log | `2495a4cc6cafe7fca35221a6782dfdea2941130c4b4b3505274ff81530fc6025` |

### Development package check for alpha.4

The [14-file test build](DIAGNOSTIC-ACCEPTANCE.md#complete-package-check-for-0100-alpha4)
used the development branch and unsigned Windows binaries. GitHub
and the independent download check both verified the 12 programs,
six shared documents, dialog resources, ODBC exports and Windows 7
import checks. The installer inside the ZIP matched the standalone
EXE. Both were covered by GitHub build provenance. Installer SHA-256
was `36cdf29c966f7d6d69ea18c23ad7bdc6a03e315a6ba6256a716e08d641ae3766`.

This test build has its own version and hashes. The laptop retained
the [local alpha.4 installation](#windows-x64-laptop-result-for-alpha4).
Windows test signing and live CAD acceptance remain release checks.

## Windows ARM64 alpha.3

The [native run](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51673596675)
on 2026-12-24 used the standalone 0.10.0-alpha.3 ZIP from
`efa093262ffc07cf4d7520e06bf1f0eec5c49c8d`. The
[workflow](../../.github/workflows/windows-arm64-acceptance.yml)
pins the candidate independently of the workflow revision. Its push
trigger requires a change to that file on development/0.10.0 with
`[winarm64-check]` in the head commit message. Update CANDIDATE for
the next approved run. The transfer artifact expires after one day.

The [offline build](../../docs/BUILDING.md#windows-arm64-test-build) used
LLVM-MinGW 20261215 UCRT and bundled SQLite 3.55.0. It checked PE32+
ARM64 machine AA64, imports, all 80 ODBC exports, ConfigDSN, the
SQLite source ID, version strings, dialogs and DBC manifest. The two
builds produced identical DLL and EXE files. The extracted build.log
contains different working paths, so SHA256SUMS and the ZIP hashes
differ. Both packages are unsigned development builds.

| Verified file | SHA-256 |
| --- | --- |
| GitHub ZIP used on Windows | `11b91558a9008740c4e8260adbf44a5f497ebb1487cd3d24ffb0e233ddcef9dc` |
| Local ZIP used under Wine | `fd7360ca03c4359c599b78eb3e84ab1e5b0014443fe578756c76e9816a123ac0` |
| sqlite3odbc-cis.dll | `38f670b09fa67cc3bf135f358242ad56e6e463c89d82586ede5604770fddcadb` |
| sqlite3.exe | `45b13aac76e25b20fde0b37e1cc1ba1f3faebd8b24b5f2c1230fd7421fb62afe` |
| cis-dbc.exe | `daeb43532b75a4b61a13e8e98dc02abb9ca7828fadec8837f1de85a90c9c8037` |
| cis-dbc-gui.exe | `c1790ab5aab3cddf87aaf315512cf44f1bc1d1485a7f69bc1d894b80d735eaf6` |
| Separate ARM64 win32-abi.exe | `ddbcc67051fb8f8a10387f35f6d35b4155f8b119043aabebe2f68ff4eae68b1d` |

The first [Windows run](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51672971705)
used `cc4363f`. Its DBC CLI failed at load time with 0xC000007B.
Do not use those first packages. Specifying PE subsystem 10.0
reproduced an [LLVM-MinGW limitation](https://github.com/mstorsjo/llvm-mingw/issues/511).
Restoring the linker's defaults changed only the two major version
bytes in each DBC executable. The test now checks those programs for
subsystem 6.0. This describes the binary header only.

| Test on both StepAPI values | Windows 11 ARM64 build 26200 | Debian Wine 10.0 ARM64 under QEMU |
| --- | --- | --- |
| Direct Unicode | 2/2 | 2/2 |
| Manager Unicode | 2/2 | 2/2 |
| Manager ANSI | 2/2 | 0/2, SQLTables and SQLColumns returned SQL_ERROR |

The [test](test_winarm64.py) used a fresh database per case and a
volatile test profile for each manager connection. Both environments
confirmed the exact DLL path, 8-byte SQLLEN, transactions, BIGINT,
NFC/NFD, cancellation and retry of a 131071-byte BLOB, independent
database readback, nine metrics rows per case and removal of all four
profiles. Wine's strict exit remains a failure. The native Windows
manager passed both catalog calls. Both environments passed the CLI
query and DBC conversion of a Cyrillic field. The native runner also
opened and closed the DBC main window. Interactive editing, DSN setup,
system installation and real CAD clients remain untested on ARM64.

A separate DBC regression rebuilt the CLI and GUI with the x86 and
x64 MinGW GCC toolchains. Comparing the Makefile at `c917087` and
the candidate at the same package version gave four byte-identical
executables. This comparison covers the build rules only.

The emulated run used QEMU user mode with `QEMU_CPU=cortex-a72` and
a private 64-bit Wine prefix in a network-isolated Debian 13 ARM64
root. The default emulated CPU stalled during wineboot. Include
libc-bin for the C.UTF-8 locale when assembling a minimal root.
Without it the DBC field name did not survive the Unix command line.
The runner mapped the temporary test directory to /work, started
wine64 with /work followed by the executable basename, and passed
the remaining arguments unchanged. No system driver was installed.
