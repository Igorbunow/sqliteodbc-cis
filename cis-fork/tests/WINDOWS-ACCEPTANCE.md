# Windows driver acceptance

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
adds [NFC for LIKE, compatibility normalization, casing and ICU sort keys](../unicode/README.md#search-and-sorting-options-in-0120-alpha6).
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

Use [the Excel controller](test_excel_import.py) and
[its PowerShell helper](Test-ExcelImport.ps1) with the installed combined
alpha.6 package and matching x86 or x64 desktop Excel. Close Excel first.
The controller checks the supplied test manifest and the registered DLL
against the hashes above. It creates a fresh synthetic database and three
random User DSNs. The helper opens one blank workbook, refreshes one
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

[Stable 0.11.0](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.11.0)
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

Start from a verified clean build as described in the
[installer instructions](../README.md#combined-windows-installer).
Use the acceptance test revision containing the 32-bit Wine checks.
Set the tool locations for the local installation. The mixed prefix
requires compatible 32-bit and 64-bit Wine loaders and a 64-bit server.
The x86-only run uses a separate 32-bit prefix. Neither test reads or
changes a normal Wine profile.

~~~bash
export PATH="$PATH:$CIS_LLVM_MINGW_BIN"
source_commit=fd85de5fa653139b7588ea8da7ceaa5acc45d906
package=dist/cis-windows-0.10.0-alpha.4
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
exceptions matched the [0.9.0 run](#github-release-v090) exactly.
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

The [offline build](../README.md#windows-arm64-test-build) used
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

## GitHub release v0.9.0

The [release run](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51629512189)
built signed tag v0.9.0 at `e7eb90cc606285454fc05e88aac9a3235a139bf6`.
Draft 496392428 has six attested files, byte-identical to the Actions
artifact. The standalone installer matches the ZIP. The Windows test
signature has a verified RFC 3161 timestamp.

Use [transition_windows.py](transition_windows.py) with `--draft09`
and the test manifest digest below. Keep both RC3 architectures and
all tools installed until the script verifies both packages. Close all
clients. Remove all five components, then install all five in the
default directory with shortcuts, PATH and x86 preference unchecked.
Expect `PASS Windows 0.9.0-rc.3 to 0.9.0 draft upgrade and regression`.
Keep the first log. A retry with an installed draft tests runtime only.

| Verified input | SHA-256 |
| --- | --- |
| Release manifest | `298eb4baa2470855488ed054f996e0e9f781e1d0849f133f56fa2df3d7f4151e` |
| Windows manifest | `4fe51be50f15c92894ac02fea20b9c4823a3413d0875cef7f3223d4cb2c8f15d` |
| Installer | `4b88be9ba2d81c1cc2779c91708a0c3e280d79e32d726a7130bdcb64dfe828cc` |
| Uninstaller | `d2a1efe78fe6cc411a7b6f8e8f3a1f243660495ced946f63577e6fb66e9beea0` |
| Test manifest | `716bd020106c093f7806b7e1516cca4e78cb6f559021788a18963be94b931d04` |

The Wine rehearsal verified both installer wizards, 15 installed files,
both registry views, Python imports and both DBC converters. All 15
simulated controller and transition scenarios passed.

**Native Windows result, 20261224T171438.561694Z.** The complete RC3
to draft transition passed. Both installed DLLs matched the release,
both DBC converters and the x86/x64 clients passed, and the temporary
DSN was preserved and removed. The combined x64 run passed all 38
stages with 76 unchanged inputs and the known ANSI length exceptions.
Integrity and foreign key checks passed on copies of all 447 databases.
All 525 original database and sidecar files remained unchanged.
The transition log SHA-256 is
`b8ccdcdd1db9c3bc46883e190edb1e1d1710d815b9d9b2af5bcc7a8a0a9cc0a7`.

Use the verified x64 package `cis-e7eb90c` for the four live checks.

### Live applications v0.9.0

All four sessions used scripts from `53333e0b99b340ab4f2b9672ca59a209b0f2b94c`.
The installed x64 DLL and CLI matched the release archive.

- Capture CIS 25.1 (`20261224T172701.987060Z`) switched A to B. Each
  database opened three times. Only B received a committed part and
  TMPPRTS link. Integer64 stored 2147483648. All six read-only Unicode
  Contains searches matched the reference results.
- Derive (`20261224T173734.114983Z`) stored 9007199254740993 as an
  integer with BigIntAsText enabled. The operator recorded exact digits
  in the list and dialog. There was no separate dialog screenshot.
- Altium Designer 22.9.1 (`20261224T174013.388885Z`) read both tables
  via MSDASQL and saved both mappings. The capacitor screenshot shows
  9007199254740993 in both columns. The database remained unchanged.
- The picker screenshots (`20261224T174829.284623Z`) show Board, Boxes,
  Legacy3, Legacy4, Parts, Parts_data and Search in both applications.
  All 19 shadow tables and internal SQLite tables stayed hidden.

All six temporary DSNs were removed. All six database copies passed
integrity and foreign key checks. Verification left all 33 original
files unchanged. The six release assets matched the tested download.

## Local 0.9.0-rc.3 acceptance plan

Use [transition_windows.py](transition_windows.py) with `--rc3` and the
SHA-256 of TEST-SHA256SUMS below. The clean bundled build comes from
`58cbac5bf97594551c78031b4bb096bb51529e35`. The package manifest has a detached SSH
signature (namespace `sqliteodbc-cis-windows`). The local Windows
executables have no Authenticode signature.

Close ODBC clients. Keep the complete RC2 installer available. Remove
all five RC2 components and select all five in RC3. Keep the default
Program Files folder, leave shortcuts, PATH and x86 preference off.
Expect `PASS Windows 0.9.0-rc.2 to 0.9.0-rc.3 upgrade and regression`.
A rerun on an installed RC3 tests the runtime only. Preserve the first
log to distinguish a full transition from a resumed setup.

Inspect Compatibility in a new User DSN editor and cancel without
saving. Check both columns, including Legacy time text and Strict data
lengths. Inspect the DBC field list, bottom actions and About tab.
The target is 560 by 420 at 96 DPI, with one spare row on Compatibility.

In isolated Wine, both installed architectures opened and cancelled
ConfigDSN and SQLDriverConnectW at 560 by 420. All 29 editor checkboxes
and 24 prompt checkboxes shared the same two column positions. Local
visual checks covered 100% and 125% scaling. A synthetic DBC round trip
at 125% on a virtual 800 by 600 display preserved selections across a
tab change and changed only the two selected field types and precisions
in the copy. The original stayed byte-identical.

The RC2 removal and RC3 setup rehearsal verified 15 installed files.
Windows Python checked the client imports and both registry views.
The transition and controller simulations passed all 15 cases.

**Native Windows result, 20261224T162619.837707Z.** The full RC2 to RC3
upgrade passed with both installed drivers, both DBC converters, the
unchanged upgrade marker and all 38 combined stages. The six known
ANSI diagnostic field length deviations remained visible. Both DLL
hashes matched the candidate. Independent integrity and foreign key
checks passed on 447 copies. All 525 original database and sidecar
files remained unchanged. The operator accepted the compact layout.

| Local RC3 evidence | SHA-256 |
| --- | --- |
| Package manifest | `f3616d1c9296f0369df9d009bf3f15e97d546f0dffe721c18f151a40bb0573e1` |
| Installer | `cfbabb2635a3732220d7bb5f6d33587e7c3f1fd4e1c68f035e9643f7088cdfd8` |
| Uninstaller | `2cc75e978373e976c05d9df9849557c32764727fb1a76d2bb8201792dfead872` |
| Test manifest | `bd95343c918c6c7f985f7c7db0af32eec4e57ded964ba8e75e292ebb8da864e4` |

## Local 0.9.0-rc.2 acceptance plan

The laptop log for 20261224T144407.260901Z started with no installed
product. It therefore proves RC1 setup and the installed clients only.
Both DLLs, all 15 files, the eight installed client cases and both DBC
converters passed. The combined x64 run stopped before provider testing
when test_altium_plain imported verified_driver from test_altium_dblib.
The latter moved to the live package verifier for the 0.8.0 draft.
Commit 6685c13 imports the flat runtime verifier directly in both Altium
clients and loads them before any upgrade. Keep the first log as failed.

Use [transition_windows.py](transition_windows.py) with `--rc2` and the
SHA-256 of TEST-SHA256SUMS. The complete installed RC1 is the recovery
package. The new unsigned candidate was built from
`b1cf2bd031be720dd979931603f43d8eb3384780`.
Close all clients. Uninstall all five components, then select all five
in RC2. Keep the original Program Files folder for DSN continuity.
Leave all tool shortcut, PATH and x86 preference boxes clear. Expect
`PASS Windows 0.9.0-rc.1 to 0.9.0-rc.2 upgrade and regression`.
A retry on a complete RC2 installation skips both wizards and cannot
by itself prove the upgrade.

**Native Windows result, 20261224T154916.525308Z.** The full RC1 to RC2
transition passed. Both registry views, 15 installed files, eight client
cases, both DBC converters and all 38 x64 stages passed with the six
documented Windows ANSI expected failures. The Altium ODBC and MSDASQL
checks ran successfully. Independent integrity checks passed on copies of
all 447 databases. All 525 original database and sidecar files were
unchanged by verification. The operator requested more compact dialogs
and consistent checkbox columns after reviewing the Compatibility tab.

Local Wine checks used disposable prefixes. An installer rehearsal
used a path with spaces, public desktop and nested Start menu folders,
both PATH scopes and x86 preference. Removing x86 switched to x64
and reduced twelve shortcuts to six. Full removal restored PATH.
A staged .cis-remove file triggered a confirmation. Declining kept
the installation. Accepting removed the verified components. A changed
document blocked setup. An unrelated database marker survived removal.
The offline test checks 24 component masks, long PATH entries, ownership
and invalid menu names. These checks do not exercise native Windows UAC.

The local Wine rehearsal used the following candidate. Both installed
architectures and all 15 installed files matched. Windows Python
loaded both Altium clients. The simulated transition and controller
passed all 15 scenarios, including failed checks and cancellation.

| Local RC2 evidence | SHA-256 |
| --- | --- |
| Package manifest | `d72029808898f7c03c281e9a22128540d7461d7ee40ceb58d71a8e5b1da5d124` |
| Installer | `92cfc57eab957c26f11065bea336b0a3ac6b9636a34c25d7d2a26ba924e9695f` |
| Uninstaller | `431d8b85ae7ff1e7c478541d379571e10f3989e0c675feb2e596e267fef65e2d` |
| Test manifest | `4bb9de7f20b2f441b09124a858d61b3ed81c35c0c44883171332d4f4df7d1b6a` |

## Local 0.9.0-rc.1 acceptance plan

Use [transition_windows.py](transition_windows.py) with `--rc09` and the
SHA-256 of TEST-SHA256SUMS. The previous package is the complete stable
0.8.0 installation, identical to the accepted draft. The candidate is
the unsigned local pair from `229ec6533e662083af3e9709986137cf3f04d3bd`.
Close all ODBC clients first. Both drivers will be unavailable during
replacement. Keep the verified 0.8.0 installer for recovery.

Confirm the uninstall and setup wizards with all five components
selected. Require an unchanged temporary user DSN and marker, both
registry views, eight client cases, both DBC converters and all 38
combined x64 stages including Unicode case limits. A successful first
run ends with `PASS Windows 0.8.0 to 0.9.0-rc.1 upgrade and regression`.
A retry on a complete candidate runs the tests only. Preserve the
first transition.log for evidence of the upgrade.

The local Wine installation supplied the uninstaller digest. The
upgrade and outer controller passed 15 simulated cases. Native Windows
acceptance is pending.

## GitHub release v0.8.0

The [stable release](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.8.0) was published on 2026-12-24 from draft
`495501265` without rebuilding. The [release workflow](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51486953542)
used signed tag v0.8.0 at `f49f79a904db3bc76852b2b1f3209bf2b1d87b75`.
All five public downloads retained their draft asset IDs, sizes and
SHA-256 digests and matched artifact `17728225653` byte for byte.
The installer matched the copy inside the ZIP. Both DLLs have 384
matching exports. All eight Windows payload signatures and the installer
signature verified against the 0.7.0 self-signed test certificate and
RFC 3161 timestamps. The test certificate has no public trust.

| File | SHA-256 |
| --- | --- |
| sqliteodbc-cis-windows-0.8.0.exe | `bd084d6a697fca544d78e20a551e0e15b272a80657d6ac0dcb53272907845e26` |
| sqliteodbc-cis-windows-0.8.0.zip | `2517091a46d67ba30b22ba2c58445871d6b8a3d8947dd14abaf334ef9ea27144` |
| Windows SHA256SUMS inside the ZIP | `e0a1ae28c47b5de06a55bc9026386ffb5840dba9ba68f7fdd256762ece7c5108` |
| x64/sqlite3odbc-cis.dll | `963574199e7abc3b58b7db5f920eabf32826bd9eb00f5db4facf24430136bad2` |
| x86/sqlite3odbc-cis.dll | `2841862298e60eef5c33d0aef364153ea3b76c78e38f3e86620d3b19a454a9b9` |
| Installed uninstall.exe | `02d8997679fe0caf72610e84b57ad7447c62372a98110ee2d1dbb3a5e1049f5d` |

### Transition from the complete RC1 installation

Use [transition_windows.py](transition_windows.py) with `--draft` and the
SHA-256 of TEST-SHA256SUMS. Keep the verified [RC1](#080-rc1-windows-x86-and-x64)
package for recovery. The two packages use their own pinned uninstallers.
Only a verified full RC1 installation can trigger removal. The same
command resumes setup on a verified empty machine or checks a complete
draft installation without running either wizard. Neither resume path
counts as a successful upgrade. Require all eight client cases, both
DBC converters, the full 38-stage x64 run and independent database checks.
Live Capture CIS and Altium checks follow separately.

**Debian rehearsal on 2026-12-24.** The private Wine installer matrix
passed both removal orders, component changes, seven refusal paths and
rollback under a file lock. The uninstaller digest matched 12 times.
Thirty simulated transition and controller cases covered both target
versions. Ten additional changes to the two packages were rejected.

Wine run `20261224T021503.066008Z` completed both interactive wizards
and verified 15 files, both registry views, four named connections and
cleanup of three temporary profiles. A repeat skipped both wizards.
All eight client databases matched the native RC1 files byte for byte.
The two marker files matched the RC1 data with only the SQLite writer
version differing in their headers. Integrity and foreign keys passed.
As in RC1, four wide cases passed and all four ANSI catalog cases failed
in Wine. The separate x64 run passed both converters and stopped at
Wine's unimplemented SQLPrepareA. The 76 inputs stayed intact. Engine
parity passed. Simulated dispatch preserved the 38-stage order and
propagated child failure. The native Windows checks remain mandatory.

### Windows draft results and live checks

Run `20261224T022136.287570Z` on Windows x64 build 22622 used Python
3.14.11 and test revision `b216caf9b84c4c4350d8900c0c269427fde64043`.
The log recorded removal of RC1 and setup of the draft. Both installed
DLLs matched the release archive. Both registry views, one uninstall
entry, all 15 installed files and four named connections passed. Three
temporary transition and client profiles were removed. Both marker
databases matched RC1. The SHA-256 of transition.log was
`81f246c5da09d1fa06790105550f35b91f9babd1179bfad601eb3a272eb5b7cb`.

All eight x86 and x64 clients passed with ANSI and wide calls and both
StepAPI settings. Both converters passed. The installed x64 combined
suite completed all 38 stages in the RC1 order. All 504 groups, 42
recovery cases and 17,010 foreign key timing checks passed. Known ANSI
field-length exceptions remained at 6, 9 and 42. All 76 runtime inputs
matched the handoff. The Wine failures did not reproduce on Windows.

For the 16,777,219-byte BLOB, peak working set growth fell from 65,732
to 872 KiB for reads and from 34,016 to 764 KiB for writes. All three
payloads matched their logged hashes. The Linux draft CLI verified
integrity and foreign keys on copies of all 444 test databases. All ten
transition and client files and 432 of the 434 runtime files matched
RC1 byte for byte. Only generated part numbers and the random read
payload differed.

### Live application results

All four runs on 2026-12-24 used test revision
`ea1a5ed07afb8c28f82b71d65e4bbe60ad1f523b`. The installed x64 driver
and SQLite CLI matched the verified Windows package.

- **Capture CIS 25.1** (`20261224T024508.900256Z`) switched the same
  temporary DSN from database A to B. Only B received the new part
  with Cyrillic text, the integer `2147483648` and its TMPPRTS link.
  The read-only search database passed all six Unicode Contains cases.
- **Derive New Database Part** (`20261224T025616.717760Z`) used
  `--derive-text` with BIGINT as text enabled. The operator confirmed
  `9007199254740993` in the list and form and `9223372036854775807` in
  the list. The trace showed one committed insert. The database retained
  the original rows and stored the new integer exactly with its TMPPRTS
  link. ODBC controls covered rollback and commit. Editing an existing
  row through the Capture UI remains untested.
- **Altium Designer 22.9.1** (`20261224T025924.209753Z`) saved and
  reopened the DbLib through MSDASQL. Both Capacitors and Resistors
  were available. The operator and provider log agreed on the BIGINT
  and CodeText value `9007199254740993`. The trace recorded one ADO
  and four Altium read-only opens. The database stayed unchanged.
- **Table pickers** (`picker-20261224T030609.971795Z`) showed exactly
  Board, Boxes, Legacy3, Legacy4, Parts, Parts_data and Search in both
  applications. Neither list exposed the 19 shadow tables or any
  `sqlite_*` names. Capture opened the fixture once and Altium twice,
  all read-only. Capture's missing TMPPRTS warning was expected for
  this fixture. Recreating Picker.db with the release CLI produced
  identical bytes.

Screenshots confirmed both table lists and the temporary data sources.
The Derive and DbLib display values come from logged operator answers.
No separate screenshots of those values were returned. Database and
trace checks independently confirmed the stored values and operations.
The logs recorded removal of all six temporary DSNs. The Linux release
CLI verified integrity and foreign keys on copies of all six databases.
All 29 evidence files retained their original hashes during review.

## 0.8.0-rc.1 Windows x86 and x64

The local candidate and Linux package share the [same clean build
commit](../ROADMAP.md#3-release-decision) and bundled SQLite 3.55.0.
Both Windows DLLs have 384 matching exports, matching dialogs and RC1
version resources. The package test checked all 19 hashes and extracted
eight programs and six documents from the unsigned installer.

| File | SHA-256 |
| --- | --- |
| sqliteodbc-cis-windows-0.8.0-rc.1.exe | `df58353b581063f5ead1870d68a90a63e71abfa7c5d40099cf6e3e14dfa52b71` |
| SHA256SUMS | `ecb1cea877650320a0f4a15787b747e4bb2ccccd5c982566c8e0281d83f7faa4` |
| x64/sqlite3odbc-cis.dll | `35e03366515c1fa5b493d3429303615daabd9244c426886cf5092fea7067c92e` |
| x86/sqlite3odbc-cis.dll | `7d3fb3ded74ba10e578f94d2ccdfee1bab110cd92b099d6606139420efdbf5b5` |
| Installed uninstall.exe | `3550d168f01405d0b1c4ae1540cc9598f319e511996b996acc6dd140fb1dfd65` |

### Transition from the complete alpha.5 installation

Run [transition_windows.py](transition_windows.py) with `--rc1` and the
test manifest SHA-256. Use the same 64 entries as the [installed x64
regression](#installed-x64-regression-on-the-combined-package) refreshed
from the test commit, plus x64/win32-abi.exe and x86/win32-abi.exe. Both
rebuilt clients matched the alpha.5 recovery clients. The test manifest
digest is `eb62ab508fa290695711169e73eb78512950e283184cd720872d5143441e8006`.

The runner pins the alpha.5 recovery package and RC1. It checks both
registry views, every installed file, a private marker database and
one temporary x64 User DSN. It launches the installed uninstaller for
all five components, verifies removal and starts RC1 with both drivers
and all tools selected. The same DSN must work before and after the
change. Fresh x64 and x86 profiles and eight installed client cases
precede both DBC converters and the x64 `--installed --combined` suite.

A complete RC1 installation skips both wizards. An empty installation
resumes at setup. Neither retry establishes an upgrade by itself.
Unexpected installations stop the run. The exact alpha.5 and RC1
uninstallers differ. Never uninstall a partial installation with a
remover from another package.

**Debian rehearsal.** The private Wine 10.0 installer matrix passed
component changes, both removal orders, seven refusal cases and rollback
under a file lock. The uninstaller digest agreed in 12 checks. Ten
simulated upgrade paths included cancellation, partial installation,
changed inputs, DSN and marker, and both resume states. The child
controller rejected an incomplete run, changed fixture, changed private
input and failed child for both the existing and RC1 packages.

In Wine run `20261224T010554.646888Z`, both interactive wizards selected
all five components. All four named connections and cleanup of all
three temporary profiles passed. The two marker files were identical
and retained the integer 9007199254740993. The eight client databases
matched the earlier native alpha.5 results byte for byte. Each client
produced nine metrics records. The four wide cases passed. The four
ANSI cases failed SQLTables and SQLColumns as in alpha.5 under Wine,
so the transition returned failure.

A separate installed x64 run `20261224T010733.263186Z` passed both DBC
converters and stopped at Wine's unimplemented SQLPrepareA before
the 38 stages. The 76 inputs remained intact. Engine parity passed.
Simulated dispatch reproduced the original stage order and propagated
a child failure.

**Native Windows RC1 accepted.** Run `20261224T011244.455468Z` on
Windows x64 build 22622 with Python 3.14.11 used the pinned tests from
`ccf7e8ada9fad03144a00a7b34d83ed82aa50d1f`. This was the full
transition from alpha.5. Both wizards ran. Both driver registrations,
the shared uninstall entry and all 15 installed files passed verification.
The temporary x64 profile survived removal and setup. All four named
connections passed and all three temporary profiles were removed.

- All eight installed cases passed across x86 and x64, A and W, and
  both StepAPI settings. SQLTables and SQLColumns passed in every
  case. Each client produced nine metrics records and the expected
  independent readback.
- Both DBC converters passed. The installed x64 child selected
  `--combined` and passed the same 38 stages in the original order.
  All 504 client groups, 42 recovery cases and 17,010 foreign key
  checks passed. The existing Windows ANSI field-length exceptions
  remained visible (6, 9 and 42). The Wine failures did not reproduce.
- For a 16,777,219-byte BLOB the peak working set growth dropped from
  65,796 to 876 KiB on reads and from 33,932 to 764 KiB on writes.
  All three stored payloads matched their logged hashes.

On Debian the RC1 CLI verified integrity and foreign keys on read-only
copies of 434 runtime databases and ten additional transition and client
files. Of the 434, 432 matched the alpha.5 run byte for byte including
multiplicities. Only generated part numbers and a random read payload
differed in the other two. Both marker files kept the same integer
9007199254740993. The eight client databases matched the earlier native
alpha.5 client results. Both packages, the handoff and 76 runtime inputs
matched. The SHA-256 of transition.log was
`9e256034e7a6b1852d7bf3e1a9ebffec684ef7e2112236904e1189320ce9a3bc`.

## 0.8.0-alpha.5 combined Windows installer in Wine

The local unsigned package was built on Debian with bundled SQLite
3.55.0 at `99715ab8b7fff9e90aa8f678de0a622d4bdebb8a`. The DLL code
and the stable release workflow did not change. The wizard was tested
on an isolated virtual display under Wine 10.0. See the separate
[native Windows results](#native-windows-results-for-alpha5) below.

| File | SHA-256 |
| --- | --- |
| sqliteodbc-cis-windows-0.8.0-alpha.5.exe | `8e748048df671fb21314981951542a316c4dea0bb95933d911f0f8b250c5af16` |
| SHA256SUMS | `3e65455cd8a44f72a3729fa8c9ee68a22d64e501c7db10b6a23d1587189189a2` |
| x86/sqlite3odbc-cis.dll | `0e4c36ffc7be17e2f8245c0a28323bc2690ecfcf1a25023dabdd8d570080d881` |
| x64/sqlite3odbc-cis.dll | `254b694cf57819a61d896cb0b80ab3ea214f7816115cb8cb47386c9e104f6486` |

The [package check](test_windows_package.py) verified 19 checksums,
eight native programs and six shared documents extracted from the EXE.
The DLLs matched on 384 named exports and two dialogs. Four negative
controls rejected a corrupt document, a replacement with a regenerated
manifest and two x64 programs placed in the x86 directory.

The graphical test confirmed five choices, x64 and SQLite CLI selected
initially, and all five removal options initially clear. Installing both
with all tools and removing only x86 left the x64 files and uninstaller.
In a separate 32-bit Wine prefix the combined selection was refused,
x86 setup, a 32-bit manager connection and complete removal passed.

The [installer test](test_wine_installer.py) creates a disposable Win64
Wine prefix. Supply an absolute path for each matching loader and server.
Run on Debian from the checkout containing the same package inputs.

~~~bash
python3 -B cis-fork/tests/test_wine_installer.py dist/cis-windows-0.8.0-alpha.5 \
  --commit 99715ab8b7fff9e90aa8f678de0a622d4bdebb8a \
  --wine /usr/lib/wine/wine --wine64 /usr/lib/wine/wine64 \
  --wineserver /usr/lib/wine/wineserver64
~~~

- A single uninstall entry tracked component changes and both removal
  orders. The [x86 and x64 clients](windows_installed.c) checked the
  loaded driver path, NFC and exact BIGINT after each change. The User
  DSN sentinel retained its database value.
- All 15 state checks passed. Holding the x86 DLL open forced rollback
  of a full removal. All 15 installed files and both ODBC views remained
  present. Repeating the same command after releasing the lock succeeded.
- Seven refusal cases covered missing and invalid architecture options,
  an invalid mask, an existing standalone entry, a partial registration,
  an unchanged selection and an occupied tool path. The original console
  summary counted six. Its label was corrected after checking all seven
  calls. The test assertions are unchanged.
- A separate rehearsal used the actual standalone v0.7.0 installer.
  Combined setup refused it without changing any of the 11 installed
  files. After removal with the old uninstaller both new drivers installed.
  Full removal and recovery with v0.7.0 restored the original x64 DLL.
  The temporary User DSN value survived the round trip.

These checks use wide manager calls. The transition below compares
both ANSI and wide catalog calls on Wine and Windows.

## Windows x64 transition to both alpha.5 drivers

[transition_windows.py](transition_windows.py) targets the accepted full
v0.7.0 x64 installation and the local alpha.5 package above. Use the
matching handoff directory and the supplied SHA-256 of `TEST-SHA256SUMS`.
The script checks both manifests, both registry views, all installed
files, the generated uninstaller and the previous tool selection (7).
`--check` stops after verification. `--combined` starts the two interactive
wizards when v0.7.0 is present. Only the wizards request elevation.
A complete alpha.5 installation (mask 31) skips the transition. Reruns
keep prior logs. A partial installation requires inspection.

The [client](win32_abi.c) is built for both architectures. For each
compiler use the matching output directory under the test folder.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -Wl,--no-insert-timestamp -s -o x86/win32-abi.exe cis-fork/tests/win32_abi.c -ladvapi32
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -Wl,--no-insert-timestamp -s -o x64/win32-abi.exe cis-fork/tests/win32_abi.c -ladvapi32
~~~

In the test folder, include `transition_windows.py`, `test_win32_abi.py`,
`test_win32_engine.py`, `test_engine_features.py`, `test_windows_trace.py`,
`test_windows_odbc.py` and `test_windows_diagnostics.py` from this revision.
Generate the manifest there with
`sha256sum *.py x64/win32-abi.exe x86/win32-abi.exe >TEST-SHA256SUMS`.
The rehearsal used manifest
`5443530a671b1f589cea09892fb2235c2820947ed118dd5a9db20b6fb67a78f5`.

**Wine 10.0 rehearsal on Debian.** Windows Python 3.11.9 run
`20261223T225335.253044Z` exercised both graphical wizards in a private
prefix and virtual display. The installer preselected both drivers and
all three tools. There was one uninstall entry and two matching ODBC
registrations. A read-only User DSN kept its old absolute Driver value
and returned `9007199254740993` through the new x64 DLL. Fresh x64 and
x86 User DSNs worked too. All three temporary profiles were removed.
A separate retry skipped both wizards. Nine negative checks rejected
an incorrect manifest pin, changes to either installer or the x86
client, an unexpected file and four simulated registration mismatches.

| Registered client | StepAPI 0 and 1 | Result |
| --- | --- | --- |
| x64 and x86 wide | Four cases passed | Both catalog calls succeeded. |
| x64 and x86 ANSI | Four cases failed | SQLTables and SQLColumns returned SQL_ERROR without a diagnostic record. |

All eight cases passed exact DLL path checks, row counts, transactions,
BIGINT, NFC/NFD, interrupted BLOB write, retry, 131071-byte readback
and nine metrics records. The Linux amd64 alpha.3 CLI independently
checked the marker and all eight databases. The eight databases matched
SHA-256 `923577442f94f8033502fee2cb7a61e3b7ccb9d369bf867c7ce5077d5e785a1d`.
Both portable x86 direct cases still passed. Wine reported startup errors
for disabled device components. The combined run remains **failed** on
Wine. The native check below covers the same calls on Windows.

### Native Windows results for alpha.5

Windows x64 build 22622 with Python 3.14.11 passed the transition in
`20261223T230306.651911Z` using the [original transition script](https://github.com/Igorbunow/sqliteodbc-cis/blob/0bba7c8abfada2db12749a6ff011c77e161d98c9/cis-fork/tests/transition_windows.py)
and manifest above. This run included the standalone removal and
combined installation. Debian rechecked all 16 recovery files, 19
candidate files and nine test files after the run.

- The full x64 v0.7.0 installation was replaced with both alpha.5
  drivers, all three tools per architecture, one uninstall entry
  (mask 31) and two correct ODBC registrations. Both DLL hashes
  matched the package before and after the client checks.
- The same read-only User DSN connected before and after the move to
  the x64 subdirectory. The two fresh DSNs also connected through
  their respective managers. All three profiles retained their values
  and were removed. The marker database stayed unchanged.
- All eight combinations of x64/x86, wide/ANSI and StepAPI 0/1 passed.
  The processes loaded the registered DLLs and reported eight-byte and
  four-byte SQLLEN respectively. All 16 SQLTables and SQLColumns calls
  succeeded. The Wine ANSI failure did not reproduce on this laptop.
- Counts of -1, 0 and 1, commit and rollback, descriptor binding, BIGINT,
  NFC/NFD and interrupted BLOB writes with retry passed. Debian checked
  72 records in eight metrics files and compared each 131071-byte BLOB
  byte for byte. The Linux alpha.3 CLI verified the marker and all eight
  databases. The eight file hashes matched the Wine digest above.

System DSNs, selective removal, recovery and native 32-bit Windows
remain outside this run.

### Selective x86 removal and restoration

Use the [updated runner](transition_windows.py) with `--cycle-x86`
and its own test manifest
`4d7a6bc7383257065ea9a2d610431a48e80a3f197ceeb826ccec841b8da05369`.
The verified x64 and x86 clients and both installer packages are unchanged.
The two interactive wizards request elevation. The runner creates
two temporary read-only User DSNs and uses five separate SQLConnectW
processes. Keep the x64 driver and all tools selected for installation.
Only **Remove 32-bit ODBC driver (x86)** should be checked for removal.

| Checkpoint | Components | Installed files | Connections |
| --- | ---: | ---: | --- |
| Before removal | 31 | 15 | x64 and x86 |
| After removing x86 | 23 | 11 | x64, with the x86 directory and registration absent |
| After adding x86 | 31 | 15 | Same x64 and x86 DSNs |

Wine 10.0 run `20261223T230950.990140Z` passed all three checkpoints,
including shared file checksums, the single uninstall entry, unchanged
User DSN values, read-only marker and cleanup. Cancelling removal left
the full installation intact. Cancelling the second wizard left a
verified x64-only installation. Rerunning the command in that state
skipped removal and passed restoration only. Both cancellation tests
returned failure and verified temporary DSN cleanup.

**Verified on Windows x64 build 22622.** Run `20261223T231351.470637Z`
used Python 3.14.11 and the [selective removal runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/8f62267a2eac8cc90ee6182b8451f8f909d340b0/cis-fork/tests/transition_windows.py).
Both wizards completed. The product moved from 31 to 23 and back to
31 with the exact file counts above and one uninstall entry throughout.
The x64 client connected before, during and after the absence of x86.
The x86 client connected before removal and after restoration. All five
connections loaded the registered DLL for their architecture. Both
temporary User DSNs retained all settings and were removed.

Debian verified the packages, nine test files, all three checkpoints
and the marker database with the Linux alpha.3 CLI. Its only row had
the integer `9007199254740993`. The database matched the original
transition marker byte for byte, SHA-256
`b3ccdaf35ee2fb30623e3313f5e95ed3c910501412219947658088dc3f3c0f19`.
This run did not cover System DSNs, wizard cancellation or full removal.

### Windows BLOB memory comparison

The [native client](windows_blob_memory.c) measures peak working set
growth in a fresh process for each operation. Build from the repository
root with the destination directories already present. Keep the previous
two ABI clients and seven Python files from the current test revision.
The two new clients go beside the ABI clients. Generate the manifest
in the test directory with
`sha256sum *.py x64/*.exe x86/*.exe >TEST-SHA256SUMS`.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x86/blob-memory.exe cis-fork/tests/windows_blob_memory.c -lodbc32 -lpsapi
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x64/blob-memory.exe cis-fork/tests/windows_blob_memory.c -lodbc32 -lpsapi
~~~

Run `transition_windows.py --blob-memory` with the supplied manifest
digest and 64-bit Python 3.11 or later. The full alpha.5 install is
checked before and after the run. This mode uses DSN-less connections
without starting a wizard. It requires no elevation.

- Each architecture writes and reads 16 MiB plus three bytes in 64 KiB
  chunks. Use StepAPI=1, CacheSize=-512, MmapSize=0 and StrictDataLength=1.
  Each pair uses its own test database. Only the read opens it read-only.
- Sample PeakWorkingSetSize after connection and statement setup, then
  again after the complete transfer. The difference measures process
  peak growth across the client, Driver Manager and driver. It cannot
  isolate SQLite allocations.
- The [runner](test_win32_abi.py) alternates the order of IncrementalBlob
  off and on across three trials. The median growth must decrease for
  both operations on both architectures. Verify every byte on read and
  independently after write. Retain all 24 samples in `peaks.csv` and
  the last four databases, about 64 MiB total.

**Wine 10.0 on Debian.** Run `20261223T231808.079134Z` used the test
manifest `6ffbe2ba68ce23d841e38308c36a86e53d2d6e1c9871e94442d77e1702dcbc6c`.
All samples passed. The following medians are in KiB.

| Process | Write off | Write on | Read off | Read on |
| --- | ---: | ---: | ---: | ---: |
| x86 | 33132 | 572 | 65144 | 576 |
| x64 | 33996 | 568 | 65276 | 576 |

The Linux CLI and Python checked all four retained databases. The
payload SHA-256 was
`a59273648c2d3ada15a4c05874d0cc5117e2ae412eb02f0c4c16f97098fc32e6`.
A change in the three-byte tail failed independent readback. Simulated
client reports with wrong bitness, wrong mode, decreasing peak or zero
baseline were rejected.

**Windows x64 build 22622.** Run `20261223T232211.886293Z` used
64-bit Python 3.14.11, the same alpha.5 drivers and the [test suite
at caa410c](https://github.com/Igorbunow/sqliteodbc-cis/tree/caa410cd58f13ba181bb3aefc4de581f005b52d7/cis-fork/tests).
All 24 processes passed. Each cell below gives the median increase in
peak working set in KiB, followed by the three-sample range.

| Process | Write off | Write on | Read off | Read on |
| --- | ---: | ---: | ---: | ---: |
| x86 | 33620 (33588–33620) | 968 (960–972) | 65740 (65740–65740) | 812 (808–812) |
| x64 | 34092 (34072–34112) | 980 (980–980) | 65728 (65728–65728) | 820 (816–820) |

On this workload every incremental sample was below 1 MiB of growth.
All four comparisons had disjoint ranges. Debian recalculated the
growth and medians from the CSV and checked them against the log.
The Linux CLI verified integrity, foreign keys, length and tail bytes.
Independent Python reads matched the full BLOB digest above. All four
retained databases were byte-identical with SHA-256
`17ce7a3093891179d99726d2093264aa675203ea96a976a6c9f060912dfe67b1`.
The package and test manifests matched before and after the test.
The default remains IncrementalBlob=0.

### System DSN visibility on Windows x64

Run [transition_windows.py](transition_windows.py) with `--system-dsn`
using 64-bit Python and the supplied test manifest digest. Run the
command in the current PowerShell window, standard or elevated.
The [x64 registry helper](windows_dsn_registry.c) alone requests UAC.
It creates two temporary machine profiles under ODBC.INI, one per
registry view. The user profiles, installed files and driver registrations
stay unchanged. Other users can see the temporary names during the test.
No production DSN names or descriptions are logged.

The [manager clients](windows_installed.c) inherit Python's access.
Before using ODBC, both report whether administrator membership is
active. All six reports must match Python. A mismatch in either initial
check stops the run before registration. A pass with administrator
clients records that context only. Standard-user coverage requires a
pass with standard clients.
Each one checks the ordinary list before, during and after registration.
While both profiles exist, each process also checks SQL_FETCH_FIRST_SYSTEM,
expects its own profile exactly once and excludes the other architecture.
SQLConnectW must load the expected DLL and read the correct value in
read-only mode. The x64 marker is 9007199254740993 and the x86 marker
is 9007199254740995. Registration of both views is checked before and
after the clients. Final checks require both temporary entries to be
absent and the databases and package to be unchanged.

Build the three test binaries on Debian with the existing test suite.
Keep the two architecture directories and generate the manifest in the
test directory with
`sha256sum *.py dsn-registry.exe x64/*.exe x86/*.exe >TEST-SHA256SUMS`.

~~~bash
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -mwindows -o dsn-registry.exe cis-fork/tests/windows_dsn_registry.c -ladvapi32
x86_64-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x64/installed.exe cis-fork/tests/windows_installed.c -lodbc32
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -municode -Wl,--no-insert-timestamp -s -o x86/installed.exe cis-fork/tests/windows_installed.c -lodbc32
~~~

**Wine 10.0 rehearsal.** Run `20261223T233055.894761Z` **failed** on
SQLDataSourcesW with SQL_FETCH_FIRST_SYSTEM (32). Both managers returned
SQL_ERROR without a diagnostic record. The ordinary lists, view isolation,
two connections, marker values and cleanup passed. The same system-only
call failed with no temporary entries. Wine used administrator access.

The elevated helper owns only newly created names. It checks their data
before cleanup and removes a newly created parent only if empty. It
waits for the parent signal for up to 120 seconds. Killing the helper
itself or losing power can still leave temporary registry entries.
The isolated refusal checks preserved an existing x86 key and a separate
list entry and cleaned up x64 after each x86 failure. With no signal
from the parent, the unmodified helper timed out after 120 seconds.
Both temporary keys and list entries were absent afterwards.

**Windows launch preflight.** Run `20261223T233837.989061Z` on build 22622
verified the manifests and installation, then stopped because the Python
process had active administrator rights. The registry helper never started.
No test names or databases were created. The previous generic failure
message incorrectly suggested checking two names. Five more launches of `9cb41ae`
from `20261223T234319.761481Z` to `20261223T234441.522886Z` stopped at
the same check before registration. Moving the check earlier and
suggesting Win+R did not resolve the issue.

The runner now records the access level and accepts either launch
context. Wine run `20261223T235009.956009Z` reached all six client
checks as administrator. Both marker reads and cleanup passed.
Both SQL_FETCH_FIRST_SYSTEM calls returned SQL_ERROR, so the runner
reported failure.

**Verified on Windows x64 build 22622.** Run `20261223T235321.039114Z`
passed with Python 3.14.11 and the [updated runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/e7b3d85f5bcb22aba48b7515bf06b58836928e69/cis-fork/tests/transition_windows.py).
Python and all six native clients reported active administrator
membership. This run leaves standard-user access unverified.

- Both managers initially saw neither temporary name. During registration,
  both SQL_FETCH_FIRST and SQL_FETCH_FIRST_SYSTEM returned exactly one
  matching name for the calling architecture and none for the other.
  The Wine enumeration failure did not reproduce.
- Each SQLConnectW loaded the registered DLL and read its own integer in
  read-only mode. Both registry views retained the expected profiles
  during the checks. After cleanup both entries were absent in the
  registry and both managers' ordinary lists.
- The product retained mask 31, all 15 files and one uninstall entry.
  Debian verified the 14 test files, 19 alpha.5 files and 16 recovery
  files against the manifests recorded before and after the run.
  The Linux alpha.3 CLI confirmed integrity, no foreign key errors and
  one integer per database. Both hashes matched the unchanged markers
  in the log. The x64 file also matched the selective removal fixture.

| Evidence | SHA-256 |
| --- | --- |
| Test manifest | `6b18bee6963dccbc057e727d1e5efb08824797e9d1e007cbc04397ec67c4d871` |
| transition.log | `4731fe83e491d6c205787fe2d02442fd42b225404b27589a2f13de0a9077f554` |
| x64.db | `b3ccdaf35ee2fb30623e3313f5e95ed3c910501412219947658088dc3f3c0f19` |
| x86.db | `ac3433171bba9290e8b7cd4a34b4a04373b760707aa43df3aba5d9fad543261d` |

### System DSNs during selective x86 maintenance

Use `--system-cycle-x86` in [transition_windows.py](transition_windows.py)
with the [System DSN binaries and manifest](#system-dsn-visibility-on-windows-x64).
The rehearsed manifest has SHA-256
`f8bbc9bfa389e32aa50f63a6bfbee885c2e8fada254c90a24a9fd9d29a882ee5`.
Start with the full alpha.5 installation. Close ODBC applications first.
Keep PowerShell open. Allow elevation for the registration helper and
the three wizards if prompted.

1. Cancel Setup on Welcome. Only this launch expects exit code 1.
   A refused UAC prompt fails the test.
2. In Uninstall select only **Remove 32-bit ODBC driver (x86)**.
   Click **Uninstall**, then **Close**. Leave x64 and all tool boxes clear.
3. In Setup retain all five components to restore x86. Click **Install**,
   then **Close**. Both drivers and all their tools should be back.

| Checkpoint | Components | Files | Read-only SQLConnectW |
| --- | ---: | ---: | --- |
| Initial | 31 | 15 | x64 and x86 |
| Cancelled Setup | 31 | 15 | x64 and x86 |
| x64 only | 23 | 11 | x64 |
| Restored | 31 | 15 | x64 and x86 |

At each checkpoint the runner checks both temporary System DSNs in
their original registry views, all six values, the two list entries
and both database hashes. The active clients check their ordinary
source list, access level, loaded DLL and distinct BIGINT markers.
The x86 profile must remain even while its driver is absent.
The separate `--system-dsn` test still requires SQL_FETCH_FIRST_SYSTEM.

In maintenance mode the helper waits up to 15 minutes on a mutex
owned by the runner. Release or abandonment triggers cleanup.
Stopping the helper itself can leave temporary records. The visibility
test retains its 120-second event wait. If the last wizard is cancelled,
the same command on an exact x64-only installation restores x86 without
another removal or new System DSNs. Restoration alone does not count
as a complete cycle.

**Wine 10.0 rehearsal.** Run `20261224T000156.071749Z` passed all four
checkpoints, seven connections and cleanup. Cancellation of removal
(`20261224T000117.251024Z`) and restoration (`20261224T000129.875501Z`)
each failed the cycle as expected and left no test profiles.
Run `20261224T000147.621194Z` restored x86 only. The Linux alpha.3 CLI
verified the two marker databases in each of the three registration
runs. A separate test let the mutex owner exit without signalling.
The helper reported failure and removed both temporary entries.
Existing test keys and list values survived collision checks.
The independent visibility test still reported both Wine system-only
enumeration errors.

**Verified on Windows x64 build 22622.** Run `20261224T000747.189440Z`
passed with Python 3.14.11 and the [maintenance runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/785d62457f0e06801d786d7b80b69ed1307fb3bf/cis-fork/tests/transition_windows.py).
The initial Setup cancellation returned 1. All four checkpoints above
matched, with one product entry throughout. The x64 client connected
four times and x86 three times. The x86 profile retained all six
values while its driver and files were absent. Both views were clean
after registration ended. All 11 client processes reported administrator
access. This result does not establish standard-user access.

Debian verified all 14 test files, 19 alpha.5 files and 16 recovery
files against the six manifest checks. The installed DLL hashes matched
at each applicable checkpoint. The Linux alpha.3 CLI verified integrity,
foreign keys and exactly one integer marker per file. Both files matched
the previous Windows System DSN fixtures byte for byte. The 124 common
log lines matched the Wine rehearsal after normalizing the test folder
and excluding session details, random names and platform-specific file
hashes. The Windows log SHA-256 is
`904d6f7e2f7811257c20d8d0c9013826f6b61704b2343edc673478b236819088`.

### Full Windows recovery through standalone 0.7.0

Run [transition_windows.py](transition_windows.py) with `--full-recovery`
on the verified full alpha.5 installation. Close all clients and tools.
Both drivers become unavailable during removal. Keep both verified
packages available. The ten-file test manifest covers the seven Python
files, both win32-abi.exe clients and x86/installed.exe. Its SHA-256 is
`131bca110ea8ce92f4ee1525a2b492c3537e27bffb96e5ad329c9dafd95c5647`.

1. Select all five removal boxes in the combined uninstaller.
2. Install 0.7.0 x64 with all four components in the default folder.
3. Confirm the standalone uninstaller warning and remove 0.7.0.
4. Reinstall both alpha.5 architectures with all five boxes selected.

The five checkpoints require the exact files, uninstall entries and
driver registrations for each state. The same temporary x64 User DSN
and read-only BIGINT database must survive both empty states. Three
SQLConnectW calls must load the registered x64 DLL and read the same
marker before removal, on 0.7.0 and after restoration. Both alpha.5
checkpoints also require the x86 driver to connect to an in-memory
database and pass BIGINT and normalization checks. No System DSN is
created. A pass requires cleanup of the temporary User DSN.

If interrupted, close all wizards and inspect the log. From verified
absence the command starts at step 4. From a verified full 0.7.0 it
checks the standalone connection and starts at step 3. Both cases
report restoration only. From a full alpha.5 it starts a fresh cycle.
An unexpected installation must stop before another wizard opens.

**Wine 10.0 rehearsal.** Both `20261224T001213.901175Z` and
`20261224T001458.694420Z` passed all five checkpoints and five
connections. The combined installation returned to one uninstall entry,
mask 31 and 15 files. A foreign file stopped the runner before DSN
creation or a wizard. Cancelling combined removal, standalone setup
or final setup failed the cycle and cleaned up the test profile.
Separate starts from absence and from full 0.7.0 restored alpha.5
without claiming a complete cycle. All seven temporary profiles were
removed. The Linux alpha.3 CLI verified all seven identical databases,
including integer `9007199254740993`, integrity and foreign keys.
The final installation preflight passed.

**Verified on Windows x64 build 22622.** Run `20261224T002055.097134Z`
passed with Python 3.14.11 and the [recovery runner](https://github.com/Igorbunow/sqliteodbc-cis/blob/ca8cc27d74d9efa5b390a4aa7c9afd4ea228a10d/cis-fork/tests/transition_windows.py).
All four wizards completed. Both empty states passed directory, driver
and uninstall checks. The standalone x64 DLL matched v0.7.0. The final
alpha.5 installation matched both DLLs, all 15 files, one uninstall
entry and mask 31. All three x64 connections used the same temporary
User DSN. Both x86 in-memory connections passed. The DSN settings and
database stayed unchanged through all five checkpoints and the profile
was removed.

Debian rechecked all 10 test files and 35 package files against the
six manifest checks. The 72 common log lines agreed with the final
Wine run after excluding the OS, Python, log path and database hash
and normalizing the temporary name and test folder. The Linux alpha.3
CLI found one integer `9007199254740993`, intact pages and no foreign
key errors. The database matched the x64 maintenance marker byte for
byte. Windows transition.log SHA-256 was
`35648538232b53002fe63e6ce77c1fca9ee80f654653e958661a8d65ebd40744`.

### Installed x64 regression on the combined package

Use `--combined-x64` in [transition_windows.py](transition_windows.py)
with the test manifest digest. This is a runtime test of the verified
full alpha.5 pair. It requires no setup, removal or elevation request.
The separate `--combined` transition and `--installed` RC subset keep
their original behavior.

The runner checks both package manifests, both installed views and all
15 installed files. It copies pinned scripts and fixtures to a new UTC
log directory. The older x64 checks expect flat paths. Their private
SHA256SUMS lists the original installer name, x64 DLL and CLI with
hashes from the verified package. The installer is only read as data.
The original package stays intact. Inputs, installed files and both
registrations are verified again after the child finishes.

The runner exercises both installed DBC converters. It invokes
[the acceptance suite](install_cis_acceptance.py) with
`--installed --combined` and the private manifest digest. BIGINT and
CIS replay precede the same 38 stages as v0.7.0. The application provider
checks run on synthetic data. Live Capture CIS and Altium remain separate.
A pass requires successful execution, the 38-stage completion line
and the final input and installation checks. Inspect transition.log
and the nested tests directory printed as `Runtime logs`.

**Offline and Wine 10.0 checks.** Simulated child dispatch reproduced
the exact 38 stage names and order from `20261223T190152.960276Z`.
Missing or wrong pins, incompatible arguments, a failed child, a
37-stage completion line and changed inputs failed their controls.
All 18 diagnostic policy tests passed.

With the default Wine locale the Cyrillic BIGINT query could not be
encoded. With the Russian locale run `20261224T002930.333143Z` passed
both DBC converters and fixture checks, then failed before the 38 stages
at the unimplemented Wine SQLPrepareA entry point. The runner reported
failure and confirmed all 76 runtime inputs and the installation still
matched. A separate engine parity test passed. Normalization passed
19,965 vectors through the CLI, direct W and manager W with both StepAPI
values. Wine stopped at its unimplemented SQLDriverConnectA on the ANSI
route. Both ANSI calls remain required.

**Native Windows x64 build 22622.** Run `20261224T003640.275219Z`
used Python 3.14.11 and tests from
`86a242cd97877430e4eacdd21e764f8c56cf7d34` on the installed alpha.5
pair from `99715ab8b7fff9e90aa8f678de0a622d4bdebb8a`. Both DBC
converters passed. The x64 child selected `--combined` and passed
all 38 stages in the same order as v0.7.0. Both registrations, the
single product, 15 installed files and 76 runtime inputs passed the
final checks. No installer ran.

- Client regression passed 504 groups in 13 suites. Process recovery
  passed all 42 cases. Foreign key deferrability matched in all 17,010
  comparisons. Both ANSI calls missing in Wine ran on Windows.
- The existing Windows manager ANSI field-length exceptions remained
  visible in the three suites (6, 9 and 42). All 126 SQLite error
  cases passed under that policy. Normalization passed 19,965 vectors
  through the CLI, direct W and manager W and A with both StepAPI values.
- With a 16,777,219-byte BLOB, peak working set growth fell from 65,804
  to 880 KiB on reads and from 33,944 to 824 KiB on writes. An independent
  read of the three stored payloads matched the logged SHA-256 for both
  modes of each operation.

Debian verified the handoff, the two packages and the private x64
manifest. The Linux alpha.3 CLI returned integrity ok and no foreign
key violations on read-only copies of all 434 runtime databases.
Their hashes were unchanged. In comparison with the v0.7.0 run, 408
matched byte for byte by SHA-256 including multiplicities. Row checks
accounted for the other 26 files. Only generated part numbers, the
date and Julian day in 24 temporal cases, and a random read payload
differed. The earlier upgrade alone created `Before.db`.

| Evidence | SHA-256 |
| --- | --- |
| TEST-SHA256SUMS | `2a1087f6a1ee6e71a55225be45d1c12db6918b8a3916344d0fd82d55cf9d40ba` |
| FIXTURE-SHA256SUMS | `87e2a307aa2293a0ae585aa108a8964d70bbbc9f9ef436d37c74a37fd3a7f44f` |
| transition.log | `4bb605b1721b30e64c21bd0c45f118f44e4acd1d0b329c20a5ebee064e785dc4` |
| Child upgrade.log | `2495a4cc6cafe7fca35221a6782dfdea2941130c4b4b3505274ff81530fc6025` |

## 0.8.0-alpha.4 Windows x86 direct

Run `20261223T214645.642465Z` passed on Windows x64 build 22622 with
the [verified portable x86 package and client](../ROADMAP.md#2-windows-x86)
from `6b4148ec2a8469ab80c03997c35f2d8322d3167b`. All 19 handoff files
matched the originals after the run. The manifest passed before and
after execution. The log identified the expected DLL, CLI and x86 probe.

- Both direct wide runs (`StepAPI=0` and `1`) passed four-byte `SQLLEN`
  guards, exact 64-bit retrieval, row counts and CLI readback. Both DLL
  inventories were identical. All three engine inventories matched their
  v0.7.0 x64 counterparts except for the expected `MAX_MMAP_SIZE` limit.
- Debian independently checked Unicode, JSON, `9007199254740993`, FTS5
  results, integrity and foreign keys with the Linux alpha.3 CLI. The
  32 KiB database matched Wine byte for byte and retained SHA-256
  `4039d611d175facf531d35533d3bd9ca5a68e973cd0a6cb25651aa9e8edbc0f2`.
- No installation, DSN or manager connection was part of this run.
  Managed ANSI and wide calls and side-by-side setup remain separate.

## GitHub release v0.7.0

[Stable Windows x64 release](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.7.0)
published without rebuilding. All 11 published asset hashes matched
the accepted draft. Installer SHA-256
`1d00f87761263d9dda8eda21c2f3edf0f18987effb95665737b1c97d20b95bad`.

Picker run `20261223T200544.949682Z` with test commit `430c72b`
confirmed Board, Boxes, Legacy3, Legacy4, Parts, Parts_data and Search
in both screenshots. All 19 shadow tables and SQLite internal tables
were hidden after ANALYZE. Capture reported the expected absence of
TMPPRTS in this disposable fixture. Traces showed one Capture and two
Altium opens, all read-only. Both temporary DSNs were removed.
The database remained unchanged and passed integrity and foreign key
checks.

### Upgrade and application checks

GitHub Actions run 51411394545, draft 495075504, commit
`65e6a232d7533ceb53cbc8369a0142e6b31f3e62`. All 11 assets matched
the workflow artifact. All 99 handoff files matched after testing.
The installed DLL reported by all three application runs matched
`b2d98ecf0da0826be966b6b492bbc68955ac0719b2e7b38dcb9ad3434ee7c610`.

Upgrade from RC1 in `20261223T190152.960276Z` passed both wizards
and all 38 combined stages. All 504 client groups, 42 recovery cases
and 17,010 foreign key timing checks passed. The known ANSI diagnostic
field-length exceptions remained unchanged. Peak KiB fell from 92,144
to 27,196 for reads and from 60,120 to 27,016 for writes with matching
payload hashes. Debian verified integrity and foreign keys for all 435
automated and five application databases. 433 automated databases matched
RC1 byte for byte. The exceptions were Parts.db and the read peak.db.

- `20261223T193907.464664Z` passed Capture switch, BIGINT and six
  Unicode Contains cases with unchanged fixtures.
- `20261223T194649.704008Z` passed Capture Derive with BigIntAsText=1.
  The operator reported exact list and form digits. No form screenshot
  was returned. The trace and committed copy confirmed INSERT with
  9007199254740993. Existing-row UI UPDATE was outside this check.
- `20261223T195027.440486Z` passed Altium DbLib and MSDASQL with both
  tables read, four screenshots and unchanged database.

## 0.7.0 RC1 combined regression

Windows x64 build 22622 passed all 38 stages on bundled SQLite 3.55.0
in run `20261223T183315.303472Z`. All 90 files matched the handoff
from commit `792536b25ec4bb370a7d5d54529f19d3ba061394`.
Manifest SHA-256 was `de5554c1385918f3ebef907fecdd30000c61cfaed4d32110168e1598d4d28db2`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2537696 | `f0e31049dbd78de9c697af2753270f826f9eeebf0db5ce10d5ecc5655ed44b2e` |
| DLL | 2278912 | `d573fe6567b6ea76f40081f2a8bf7a4366889838f005087f097ab612441535fc` |
| CLI | 2077696 | `ac667c38a5803790c117a9edd87fd30c642b6a1ca6227982d8ec4316febfe239` |

Both wizards exited 0 during the upgrade from alpha.7. All four
components, UsageCount 1, 16 DSN settings, cleanup and replay passed.
The 504 client groups, 42 recovery cases and 17,010 foreign key timing
checks passed. Known manager ANSI field-length exceptions remained at
6, 9 and 42 in the same three suites as alpha.7.

Debian verified integrity and foreign keys for all 435 databases.
433 matched each alpha.7 run byte for byte. Only the random read BLOB
and two generated part numbers differed. The read peak fell from
92,136 to 27,124 KiB and the write peak from 60,128 to 26,956 KiB.
Both write payloads matched the original 16,777,219 bytes.

## 0.7.0-alpha.7 combined regression

Two Windows x64 runs on the [installed alpha.7 package](#070-alpha7-incremental-blob-writes)
completed `--combined`. Each `upgrade.log` identified the requested suite,
listed all 38 stages in order and ended with `PASS CIS upgrade checks and
combined runtime regression`. The earlier two `--blob-write` logs each
cover seven stages. All 92 files in the extended handoff matched.

| UTC run | Stages | Read peak, buffered / streamed (KiB) | Write peak, buffered / streamed (KiB) |
| --- | ---: | ---: | ---: |
| `20261223T175355.546310Z` | 38 | 92,084 / 27,168 | 60,044 / 26,668 |
| `20261223T181644.681534Z` | 38 | 92,088 / 27,148 | 60,212 / 26,740 |

Each run kept the same installed DLL and all 16 DSN settings. Temporary
DSN cleanup and replay passed. Both runs passed 504 groups in 13 client
suites, 42 process recovery cases and 17,010 foreign key timing checks
with zero mismatches. Each exercise covered both engines, the existing
SQLite 3.46.1 full-text fixture, metrics, settings, normalization and
BLOBs. Independent reads verified each random fixture and both written
copies of the 16,777,219-byte payload.

The known Driver Manager ANSI field-length exceptions remained at six
for client diagnostics, nine for diagnostic retries and ARD restoration,
and 42 for SQLite error details. All three diagnostic logs matched
alpha.1 after normalizing SHA-256 strings. The functional pass retains
these conformance exceptions.

On Debian the bundled SQLite 3.55.0 CLI verified integrity and foreign
keys in all 435 databases per run. Cross-run SHA-256 comparison matched
433 files. The only differences were the random read BLOB in `peak.db`
and two generated part numbers in the `Parts.db` dump. Of 417 databases
shared with the alpha.1 combined run, 416 matched exactly and `Parts.db`
had the same two variable fields. Live Capture CIS and Altium acceptance
remains scheduled for the release draft.

## 0.7.0-alpha.7 incremental BLOB writes

Windows x64 build 22622 passed all seven `--blob-write` stages on local
build `18a3e04f6659a17873a94e7308eae065ce29f00e` with bundled SQLite 3.55.0.
All 42 transferred files matched. Package manifest SHA-256 was
`cd8152cce6055974d035e17cf5d8f3ba7d1ed4b6a90a70a3fac498aa8bee167c`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2537695 | `7137d02b2068024ea174554e8ea0b5751af9926ca409b546400eb62ba04443c7` |
| DLL | 2278912 | `633aa7d6ae77c39dc9e38d812ef652dd0fdddda8cf61bf6c15ff29e19134b65e` |
| CLI | 2077696 | `91877ac3e0f1108e7257698cc50f91c4d9844bf6ca75766a1c50f44d8233a4f4` |

- Upgrade `20261223T172437.939555Z` from alpha.6 passed. The real
  uninstaller and installer exited 0. The intentional cancellations
  and hash failures were confined to the upgrade simulation. Component
  mask 7, UsageCount 1, all 16 DSN settings, read-only connections,
  BIGINT, replay and temporary DSN cleanup passed.
- Engine run `20261223T172456.401608Z` matched 48 options. Both inventories
  matched alpha.6. Statistics, metrics, engine settings and normalization
  passed at `172456.885475Z`, `172459.570400Z`, `172501.735466Z` and
  `172502.219032Z`. The CLI and all six ODBC configurations passed
  19,965 Unicode vectors each.
- Read run `20261223T172504.554408Z` repeated the alpha.6 checks. Each
  direct W and manager W/A trace with StepAPI 0 or 1 recorded eight
  opens, seven initial reads and eight closes.
- Write run `20261223T172506.660223Z` used IncrementalBlob and
  StrictDataLength. Each of the six traces showed four savepoint pairs,
  three opens, two initial writes and three closes. The fallback trace
  showed no handle use. ConfigDSN, SQLConnect, replay, the BIGINT key,
  empty BLOB, NULL and missing UPDATE row passed.

Isolated direct W processes used 65,536-byte chunks for 16,777,219 bytes
with CacheSize -512 and MmapSize 0. Working set high-water marks include
the Python process.

| Operation | Buffered start / peak, KiB | Streamed start / peak, KiB | Peak reduction |
| --- | ---: | ---: | ---: |
| Read | 26,224 / 92,020 | 26,116 / 27,112 | 70.5% |
| Write | 26,096 / 60,000 | 26,256 / 27,004 | 55.0% |

Independent Debian reads matched both Windows read hashes
(`a49fee0319ce163f2a66d6677d9839195e8aca6183a48f52fbf402fcf0e2102b`).
Both writes matched the input byte for byte, with SHA-256
`18a38005f8d075ef78597b4e16417c65ec9a823be88f9a7af1a69ea8bda9bb8e`.

The separate peer saw the committed data only. Short and excess input,
concatenated NULL, cancellation, statement drop, duplicate key and busy
errors at the first chunk and release passed. Manual commit preserved
row 42, the cancelled insert left no row 43 and rollback kept X'7879'.
Both trigger records contained X'6162'. The final write fixture matched
the native Debian test database byte for byte.

All 24 databases passed integrity and foreign key checks. Twenty matched
alpha.6 byte for byte. The 12 CSV files contained 63 completions, six
expected errors, three partial results and two interruptions.

A second `--blob-write` run at `20261223T174827.824565Z` passed the same
seven stages with the installed alpha.7 DLL. Both DLL hashes matched and
the wizards stayed closed. All 24 databases passed integrity and foreign
key checks. Twenty-three matched the upgrade run byte for byte. A fresh
random read fixture accounted for the remaining file. Independent reads
matched both reported hashes. Both write payloads matched the input
byte for byte. Peak working sets fell from 91,952 to 27,068 KiB on reads
and from 59,992 to 26,916 KiB on writes.

Both [combined runs](#070-alpha7-combined-regression) followed on the same installation.

## 0.7.0-alpha.6 incremental BLOB reads

Windows x64 build 22622 passed all six `--blob-read` stages on local
build `880358ecd1ca9bfc50a60dbe8ebca3553f065cbd` with bundled SQLite 3.55.0.
All 41 transferred files matched. Package manifest SHA-256 was
`dc914cc2a1bc4bbb5c7f19b2d388bf24e7f081c7570c8132b346ec21170ffbb6`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2532185 | `5a6ca139e58d4eba47569b60cdbfdb6aae6b292df402b9d2a62634bb9500e864` |
| DLL | 2268672 | `43f102a5bc0242239ecb9d7bfe13ac0a2861e002befc056b51a92808dbc273fd` |
| CLI | 2077696 | `94038fe0b122495c5d6ce270838076b7d81c14b0309ddf935b5be7d3ebab643e` |

- Upgrade `20261223T164521.776046Z` from alpha.5 passed. Both wizards
  exited 0. All four components were installed with selection mask 7
  and UsageCount 1. All 16 DSN settings survived. BIGINT, replay and
  temporary DSN cleanup passed.
- Engine run `20261223T164537.262591Z` matched 48 options. Both
  inventories matched alpha.5. Statistics, metrics, engine settings
  and Unicode normalization passed at `164537.775920Z`, `164540.539378Z`,
  `164542.625393Z` and `164543.074763Z`.
- Read run `20261223T164545.533335Z` passed direct W and manager W/A
  with StepAPI 0 and 1. Each trace recorded eight opens, seven initial
  reads and eight closes including replay. ConfigDSN, SQLConnect and
  overrides produced two streamed reads. Disabled and ineligible cases
  showed no handle use. Peer locks, WAL snapshots, expiration and retry
  passed.

The isolated direct W processes read the same 16,777,219 bytes in
65,536-byte chunks with StepAPI 1, ReadOnly 1, CacheSize -512 and
MmapSize 0. Working set high-water marks went from 25,892 to 91,684 KiB
buffered and from 25,800 to 26,688 KiB streamed. The latter peak was
70.9% lower. Independent sqlite3.blobopen verification on Debian matched
both SHA-256 results, `902dd9244b9e969c8ed0e4f89263aca908957b0414e8f520d6adf0fdab2cb50b`.

All 21 databases passed integrity and foreign key checks. The 18 earlier
fixtures matched alpha.5 byte for byte. The new files preserved the
large integer key, NULL, empty BLOB and text storage, and the peer
fixture ended with X'445566'. The 12 metrics files held 74 records
with 63 completions, six expected duplicate errors, three partial results
and two interruptions. Capture CIS and Altium remain draft checks.

## 0.7.0-alpha.5 Unicode normalization

Windows x64 build 22622 passed all five `--normalization` stages on local
build `94549d2fe248588777201252b89efcbd1d69bf5a` with bundled SQLite 3.55.0.
All 40 transferred files matched. Package manifest SHA-256 was
`bd055c1007367648048f02c253a87fc0c559427a49294ce1bcaa9a6c229ebd47`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2528530 | `d25b2c3254ba7ade8248cbd2887068bd32175c16100921a01531077962ba2ded` |
| DLL | 2262528 | `77680f7af38482ddb0bf7fafd013a58af873e97e322073b5db427bf49bbafb11` |
| CLI | 2077696 | `499e38dbb8157fc58ca11e7c6c9f5941b857dd9cc58945d7f8375b43999e2e59` |

- Upgrade `20261223T162351.274085Z` from alpha.4 verified the Unicode
  fixture before installation. Both wizards exited 0. Component selection
  was 7 and UsageCount was 1. All 16 DSN settings survived. Read-only
  access, BIGINT, replay and temporary DSN cleanup passed.
- Engine run `20261223T162407.607898Z` matched 48 options. Each inventory
  added exactly cis_nfc_u16_0 and cis_nfd_u16_0. Statistics, query metrics
  and engine settings passed at `162408.094594Z`, `162410.680076Z` and
  `162412.783417Z` respectively.
- Normalization run `20261223T162413.240051Z` passed 19,965 Unicode 16
  vectors in the CLI and in each of six ODBC configurations. Bound values,
  invalid input, persistent view restrictions, MaxValueLength and retry,
  preview reads and write denial passed. The preview DSN was removed.

On Debian all 18 databases passed integrity and foreign key checks.
The 17 earlier databases matched alpha.4 byte for byte. The new
`normalization.db` matched the native fixture with SHA-256
`058840fb61f2245ee58f00ea5b614c29178a28f43505d72a14a0e5cc8576e752`.
All ten comparisons per vector passed again. Two stored values remained
distinct and produced one NFC value. The 12 CSV files held 74 records
with 63 completions, six expected duplicate errors, three early closes
and two interruptions. Reprepare counts and VM steps matched alpha.4.

## 0.7.0-alpha.4 SQLite Engine settings

Windows x64 build 22622 passed all four `--settings` stages on local
build `b9b41c442cd77c11ea63a61be507370a70725e3a` with bundled SQLite 3.55.0.
All 38 transferred files matched. Package manifest SHA-256 was
`8d3e7c6145737e4b7516c300114f8df9af8b39722bf1e9eb21a968d03c3d0081`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2487825 | `e44e50c2a3ff80af04be5ee76da9f1d255e7161d411b2e425320e112b79d7fac` |
| DLL | 2198528 | `fd885d1e7cb8aec2d190009b1b15319c36ec4ce666b00f47aa3c2b19b5647729` |
| CLI | 2013696 | `97717480ce44706a346bd678b5c68c5afbf0f0be16694d502370f03c26ace709` |

- Upgrade `20261223T160625.684357Z` from alpha.3 passed. Both wizards
  exited 0. The component mask was 7 and UsageCount was 1. All 16 DSN
  settings survived. Read-only access, replay and cleanup passed.
- Engine run `20261223T160639.989978Z` matched all 48 options. The two
  inventories matched their alpha.3 counterparts. Statistics run
  `20261223T160640.450013Z` passed DBSTAT, percentiles and STAT4 in all
  six ODBC configurations.
- Metrics run `20261223T160643.104153Z` produced 74 records in 12 CSV
  files. Independent checks found 63 completions, six expected duplicate
  key errors, three early closes and two interruptions. Reprepare counts
  and VM steps matched across routes.
- Settings run `20261223T160645.228172Z` rejected 20 invalid inputs before
  file creation. Direct W and manager W/A with StepAPI off and on passed
  defaults, 64-bit sizes, limits, read-only access, replay and reset.
  ConfigDSN validation, SQLConnect, overrides, UnicodeSearch and temporary
  DSN cleanup passed. The run did not exercise manual dialog editing.

On Debian all 17 databases passed integrity and foreign key checks.
The 16 common files matched alpha.3 byte for byte. The new `settings.db`
matched the native result, including rows 1 and 2.

## 0.7.0-alpha.3 query metrics

Windows x64 build 22622 passed the three `--metrics` stages on local
build `c554e2800f9ab4669d44017670a95f77bd87021b` with bundled SQLite 3.55.0.
All 37 transferred files matched. Package manifest SHA-256 was
`215ee965dcd43c8e313bc54c39e65c709b8e4352597b77dac146b985cb31bac2`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2484691 | `51e67213b7bff7d8bcab9a641cc14acc2389d7fb9a5028322b75ad2dbe24de2f` |
| DLL | 2191872 | `eed6a63c42add2ae7efbbcc195a844e1b8860894dc0069692ae7854be843d474` |
| CLI | 2013696 | `be6a3faa4b2d9df9f57247397611c048967bb6e30c6f8408b2f9ba9e0614a304` |

- Upgrade `20261223T150749.133131Z` from alpha.2 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261223T150809.474051Z` matched all 48 options. The two
  inventories matched their alpha.2 counterparts. Statistics run
  `20261223T150809.950206Z` passed DBSTAT, percentiles, STAT4 plans,
  rollback and commit in six ODBC configurations.
- Metrics run `20261223T150812.770479Z` passed direct W and manager W/A
  with StepAPI off and on. Default off, temporary and custom folders,
  Cyrillic paths, unavailable destination, reset, reuse, timeout, cancel,
  retry and temporary DSN configuration, overrides and cleanup passed.

On Debian all 16 databases passed integrity and foreign key checks and
matched the corresponding alpha.2 data byte for byte. The 12 CSV files
had 74 records with only the documented status and numeric columns.
There were 63 completions, six intentional duplicate-key errors, three
early closes and two interruptions. The four bound executions on each
route reported one reprepare apiece and matching VM step counts.

## 0.7.0-alpha.2 planner statistics

Windows x64 build 22622 passed both `--statistics` stages on local build
`eb2f5cc97379335fc80589d8e77bcdcf600854cf` with bundled SQLite 3.55.0.
All 36 transferred files matched. Package manifest SHA-256 was
`825f792c0168c43497525f8d19f5f74e7f78166ddc9cae6a0e31dd7c69448626`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2480984 | `17cd5edae5ab317472e84dcb2f25816d1166377b2f0047340077d97d9b043822` |
| DLL | 2185216 | `fa062c419b2c010c07cc73fe1258b7dac4d05eb31d2404e8bd422bbbf46d0ba6` |
| CLI | 2013696 | `38d00b82c9a9f40065d03cd4d3122d4017c5a418ecc692ccb2e5129d482a35b4` |

- Upgrade `20261223T143005.463749Z` from alpha.1 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261223T143021.767577Z` matched all 48 options. Compared
  to alpha.1 both engines added only ENABLE_STAT4. The function and
  module inventories stayed unchanged for each engine.
- Run `statistics-20261223T143022.221722Z` passed DBSTAT, percentiles,
  alternating bound plans, catalog filtering and exact opt-in for both
  planner tables, read-only checks, rollback and commit of ANALYZE
  through direct W and manager W/A with StepAPI off and on.

On Debian the bundled CLI verified integrity and foreign keys in all 14
databases. Ten matched the native run byte for byte and four matched
the preceding Windows regression. All seven analyzed databases contained
48 samples across two indexes. Independent reads of the two distributions
returned 900 rows totaling 125139 and one row totaling 252.

## 0.7.0-alpha.1 combined regression

Windows x64 run `20261223T140452.797768Z` passed all 33 stages on the
installation below. All 86 files matched the handoff. The DLL stayed
unchanged, all 16 DSN settings survived and temporary DSN cleanup passed.

- All 504 groups in 13 client suites and 42 recovery cases passed.
  There were no FK timing mismatches in 17,010 checks.
- SQLStatistics expression, filter and composite-key checks passed in
  ODBC 2 and 3 through the driver and manager. Row counts passed 36
  cursor writes and 24 DML cases.
- Known manager ANSI field-length exceptions were unchanged from 0.6.0
  in client diagnostics (6), retry and ARD tests (9) and SQLite error
  details (42). The latter two logs matched after hash normalization.
  This is a functional pass with those exceptions.
- Engine inventories matched the focused run. DBSTAT, percentiles,
  R-Tree, FTS5 and legacy full-text tests passed. Seven legacy databases
  matched the corresponding files from the focused run byte for byte.

On Debian the bundled 3.55.0 CLI verified integrity and foreign keys for
all 417 databases. Of 410 files shared with 0.6.0 RC1, 409 matched by
SHA-256. The Parts.db dump differed only in two generated part numbers.

## 0.7.0-alpha.1 legacy full-text indexes

Windows x64 build 22622 passed all five `--legacy-fts` stages on local
build `1b4acbfb307f6f9ae8441582665add32e563caf4` with bundled SQLite 3.55.0.
All 39 transferred files matched. Package manifest SHA-256 was
`a02f6028b9abec7f501298f9c08742b69ed85b4f1a24a93cc3da8b1ab17f3ed7`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2461468 | `f772c007973689d8dd35c428f6c16a18f0c623643aa304223b9aa5b8413743e6` |
| DLL | 2169344 | `3889e26f5082ed89ffc6ece9a90c8fd381bd871cc76ebc7973596993fde4847b` |
| CLI | 1997824 | `0c27131c73aceec5529aa31a2c0b846e430ed784fb82273532abbddf61ac5c66` |

- Upgrade `20261223T135713.656155Z` from 0.6.0 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261223T135730.256575Z` matched all 47 compile options.
  Relative to 0.6.0, both engines added only ENABLE_FTS3 and ENABLE_FTS4
  and the associated four modules and six function entries. Virtual
  catalogs passed. FTS5 passed 162 bound searches and 18 rollback and
  commit pairs.
- Run `legacy-fts-20261223T135733.532104Z` used a synthetic SQLite
  3.46.1 database. Direct W and manager W/A with StepAPI off and on
  passed metadata, bound MATCH, peer visibility, rollback, commit and
  edits through both ODBC and the CLI on separate copies. The 0.6.0
  CLI read ordinary data and rejected both legacy modules on an
  unchanged copy. Both UnicodeSearch routes allowed searches and
  denied writes. The temporary preview DSN was removed.

On Debian, the bundled CLI verified integrity and foreign keys in all
25 databases. All 20 files with native counterparts matched byte for
byte. SQLite 3.46.1 independently verified the rows, 13 shadow tables
per database and 144 MATCH results across the eight legacy test files.
The original fixture and the copy for 0.6.0 retained their SHA-256.

## GitHub release v0.6.0

All 11 [published files](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.6.0)
matched the accepted draft by SHA-256. Installer SHA-256 was
`61e2894ca766e624db6d721edf1f477ae3257ba0d305265b6bef9f16480bbc8d`.

[Build 51206934326](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51206934326)
used commit `31e6be390fbb54bfa9a67fff9b06850a8aea9ca8` and bundled SQLite
3.55.0. The installed DLL matched SHA-256
`7dd68e36ba3d385cc83a5ac325493f5c82f2f695af2659e27ed3fbb82ac502cb`.

- Upgrade from RC1 at `20261223T002454.407778Z` passed all 32 stages
  and 504 client groups. The component mask was 7. All 16 DSN settings
  survived. Both diagnostic logs matched RC1 after hash normalization.
- Derive at `20261223T003414.379690Z` preserved 9007199254740993 in
  the list, dialog and inserted row. Both inserts committed together.
  Existing-row UI updates remain untested.
- Capture at `20261223T003849.300971Z` preserved A, switched to B,
  inserted 2147483648 and passed all six Unicode searches.
- Altium at `20261223T004527.025380Z` read both tables and displayed
  9007199254740993 in both fields. MSDASQL passed. All four live
  test DSNs were removed.

Picker run `20261223T005502.238696Z` using supplemental test `81263ef`
showed Board, Boxes, Parts, Parts_data and Search in both applications.
Both screenshots omitted all 11 shadow tables. Capture reported the
expected absence of TMPPRTS in the catalog fixture. Both clients used
read-only connections and both temporary DSNs were removed. Picker.db
matched the Debian fixture byte for byte, with both indexes intact
and an FTS5 hit for R1.

Independent integrity and foreign key checks passed on 415 databases
from the automated and live tests preceding the picker run.
Of 410 automated results, 409 matched RC1 byte for byte. Only generated
component IDs differed in the Parts.db dump.

## 0.6.0-rc.1 combined regression

Windows x64 build 22622 passed all 32 stages in run
`20261223T001053.387375Z` on local build
`3911a2d37b97cdf8387e1af17626fbe3bd03f0cd` with bundled SQLite 3.55.0.
All 82 files matched. The package manifest SHA-256 was
`cd2806e01e8d53e896192017647291361ac26dd121aa1afd03a7468065617fa1`.
Installed DLL SHA-256 was
`b6efb394c021a7c98cd9d9b59479823e9e11d777c1d9b31b0aa38eb50496da39`.

Both upgrade wizards exited 0. Component selection was 7 and UsageCount
was 1. All 16 DSN settings survived. Both read-only connections, replay
and cleanup passed. All 504 client groups passed. Recovery reported zero
FK timing mismatches in 17,010 checks. Both diagnostic logs matched
alpha.2 after hash normalization. FTS5 passed 162 bound searches and
18 rollback and commit pairs. Statistics and R-Tree passed on all six
ODBC configurations.

Independent Debian checks verified integrity and foreign keys in 410
databases. Of these, 409 matched alpha.2 byte for byte. Only generated
component IDs differed in the Parts.db dump.

## 0.6.0-alpha.2 combined regression

Run `20261222T235546.403933Z` passed all 32 stages on the same Windows
installation and package documented below. All 84 files matched.
The DLL hash stayed unchanged and all 16 temporary DSN settings survived.
All 504 client groups passed. Recovery passed with zero FK timing
mismatches in 17,010 checks. Diagnostic retry and SQLite error logs
matched 0.5.0 RC1 after normalizing hashes, including the known ANSI
length differences. FTS5 passed 162 bound queries and 18 rollback and
commit pairs. Statistics and spatial checks passed on all six routes.

The Debian CIS CLI verified integrity and foreign keys in all 410 files.
Of the 402 files shared with 0.5.0 RC1, 401 matched byte for byte. Only
the generated resistor and capacitor IDs differed in the Parts.db dump.
The eight additional files cover statistics and both spatial indexes.

## 0.6.0-alpha.2 spatial queries

Windows x64 build 22622 passed `--rtree` on local build
`5b6e3f3203965eff3627813d200b25951d1e5a9c` with bundled SQLite 3.55.0.
All 37 files matched. Package manifest SHA-256 was
`62179a815d71945a040c30d347a0124c900fb1e1e598f41253c7d1ea8ea6d34c`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2310734 | `816080e283216160ace592050f1df56c59ea1a2ecf4f51449204224644b55313` |
| DLL | 2025984 | `8fa3eb6d7b85b3dd8a79be3a35ae63da94d0e046d2d1951225ae59c205547bcf` |
| CLI | 1853440 | `7a21e2e619fa2491668a02fba59a2de233eeb06439c8e917c2bdbd7ea633f555` |

- Upgrade `20261222T234456.470025Z` from alpha.1 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. All 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261222T234517.656977Z` matched all 45 options. Relative
  to alpha.1 both engines added only ENABLE_RTREE, the rtree and
  rtree_i32 modules and three functions (rtreecheck, rtreedepth and
  rtreenode). DBSTAT and percentiles passed all six ODBC configurations.
- Virtual catalogs passed peer DDL on all three routes, both catalog
  modes and the ExactShadowTables opt-in on a temporary user DSN.
- Run `rtree-20261222T234519.403954Z` passed bound searches, boundary
  rounding, signed coordinates, exact 64-bit IDs, peer reads, rollback,
  commit and CLI reopen on all six configurations. The alpha.1 CLI read
  ordinary data and rejected spatial queries on an unchanged copy.
  UnicodeSearch blocked spatial access, full column discovery and
  integrity_check as expected. Ordinary and FTS5 reads still worked.

Independent Debian checks with the CIS CLI verified integrity and
foreign keys in all 18 databases. System SQLite also verified 17 of
them. The remaining engine.db needs the CIS_NOCASE_U16_0 collation.
All eight spatial files, the engine and statistics fixtures and the
three peer DDL files matched their Debian counterparts byte for byte.

## 0.6.0-alpha.1 statistics

Windows x64 build 22622 passed `--statistics` on local build
`d20ebf4b3323b11de7f11fad9214bcb4a07a9184` with bundled SQLite 3.55.0.
All 34 files matched. Package manifest SHA-256 was
`cf480844579dfedca498daebd2f09016818343c1f30a8726672bc8ae981f564a`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2274007 | `060e7e189ee3a33df9e0e5ccd24205c9213bd4af32e14651544d9dbcd9ad043a` |
| DLL | 1990656 | `4123985b75f4841b1464428e5ddcd3b1a1bce40a202529684e24faf6e0630983` |
| CLI | 1818624 | `ed469eb5bafcf941708d92dc1729f105fb07757cf91234b7d971aabee4c4b66f` |

- Upgrade `20261222T233325.745409Z` from 0.5.0 passed. Both wizards
  exited 0, component selection was 7 and UsageCount was 1. The 16 DSN
  settings survived. Both read-only routes, replay and cleanup passed.
- Engine run `20261222T233340.937314Z` matched all 44 options. Compared
  with 0.5.0, both engines added DBSTAT and the four percentile window
  functions. There were 229 driver and 240 CLI function registrations.
- Run `statistics-20261222T233341.372498Z` passed the CLI and all six
  ODBC configurations. Median metadata was SQL_DOUBLE when buffered
  and SQL_WVARCHAR when streamed. Bound fractions, NULLs, the rolling
  median, error diagnostics and subsequent reuse passed.

Independent Debian reads verified integrity and foreign keys in all six
databases, plus the replay edits. The engine and statistics fixtures
matched the native files byte for byte. The statistics file used five
4096-byte b-tree pages and 13 free pages. The numeric inputs gave
quartiles 1.75, 6 and 10.25.

## GitHub release v0.5.0

[Build 51185684258](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51185684258)
used commit `b3d9120993bd809c9961ff9d77b4ec3d7bb461a5` and bundled SQLite
3.55.0. Installed DLL SHA-256 was
`c5a3a8ca5aa7e7bfa24c3f7334bdd30dc76a0914ebcb34302e6103c4b6d32ee9`.
All 11 [published assets](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.5.0)
matched the tested download by SHA-256. The installer digest was
`d03f960d16d493e4b4603477085da601b597540f1c9dcc04cd1d0207b8590925`.

- Upgrade from RC1 at `20261222T222850.187169Z` passed all 30 stages,
  with component mask 7 and all 16 temporary DSN settings preserved.
  The two diagnostic logs matched RC1 after DLL hash normalization.
  All 402 databases passed independent integrity and FK checks. Only
  Parts.db differed from RC1, with fresh component identifiers.
- Capture at `20261222T224034.604499Z` switched from A to B, preserved A,
  inserted TMP-1 with integer 2147483648 and passed six Unicode searches.
- Derive at `20261222T225112.062472Z` committed TMPPRTS and EdgeTypes
  together. BigIntAsText preserved 9007199254740993 in the list, dialog
  and new row. Existing-row updates were tested through ODBC only.
- Altium at `20261222T225343.609458Z` read both DbLib tables and displayed
  9007199254740993 in both fields. MSDASQL passed. The database was
  unchanged. All four live test DSNs were removed.
- Picker run `20261222T230933.482702Z` with the supplemental test from
  `c524c95` showed Parts, Parts_data and Search in both Capture CIS and
  Altium DbLib. Both screenshots omitted all five Search shadow tables.
  Both clients accessed Picker.db read-only and both DSNs were removed.
  Capture reported the expected absence of TMPPRTS in this catalog-only
  fixture. Independent checks confirmed integrity and an FTS5 hit for R1.

## 0.5.0-rc.1 combined regression

Windows x64 build 22622 passed all 30 stages in run
`20261222T221439.550778Z` on local build
`a650761c4bf120088596aebc73bdc790a3d06843` with bundled SQLite 3.55.0.
All 80 files matched. Package manifest SHA-256 was
`68ac5eac319da4a6bd940a86ed198da0af72a3819a2bf0031925eec484465afd`.
Installed DLL SHA-256 was
`a0d0b621d5e573d97b9b72fdcb18aa60d437cd8d22f07bfda16e1bad09975a27`.

Both upgrade wizards exited 0. Component mask 7, UsageCount 1, all
16 DSN settings, read-only checks, replay and cleanup passed. The 504
client groups passed functional checks. Diagnostic retry and SQLite
error logs matched alpha.4 after normalizing the DLL hash. All 42
recovery cases passed with zero FK timing mismatches in 17,010 checks.
Peer DDL passed on all three routes. FTS5 passed 162 bound searches,
18 rollbacks and 18 commits.

Independent readback verified integrity and foreign keys in 402 copies,
including all 28 committed 4 MiB payloads. Of these files 401 matched
alpha.4 byte for byte. Only the generated component identifiers differed
in the Parts.db SQL dump. Live application checks remain for the draft.

## 0.5.0-alpha.4 combined regression

Windows x64 build 22622, ACP 1251, passed all 30 stages of `--combined`
on local build `e660e226d700bed1a7498daa998854894b2d9ef1` with bundled
SQLite 3.55.0. All 80 transferred files matched. Package manifest SHA-256
was `0f4ea6709142c5a1fc8f438b6c39714cbd739db89f627a16261890e542c7dafc`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2260052 | `2350ce44a9bda6934b7104282407a3ce4e2a6857545db6263c4f05d90a2fc0d9` |
| DLL | 1977856 | `396f77d4b5e2136df7f273c59f5d8c2836954b55b139bca0f6dbb5cc09b3fa4d` |
| CLI | 1806336 | `605f9216e95eb0e3301b5913eb250bb650a48008d3f5005740274baae0f7f8a7` |

- Upgrade `20261222T220121.044606Z` from alpha.3 passed. Both wizards
  exited 0. UsageCount was 1 and the component mask was 7. All 16 DSN
  settings survived. Read-only access, DBC, BIGINT, replay and temporary
  DSN cleanup passed.
- Recovery `20261222T220348.948839Z` passed all 42 cases, including
  `reopen-DELETE-A-pending`. The suite reported 61,985 unique checks in
  60 groups, zero FK DEFERRABILITY mismatches in 17,010 checks and 659
  cancellation checks. SQLPrimaryKeys after peer DDL also passed on
  direct W and manager W/A in `virtual-20261222T220711.166183Z`.
- The 504 client groups, nine binding configurations and ODBC/MSDASQL
  passed their functional checks. The known manager ANSI field-length
  differences remain (six client cases, nine diagnostic retries and
  42 SQLite cases). The two diagnostic logs matched the 0.4 alpha.1
  controls after normalizing the DLL hash.
- Both engine inventories matched 0.5 alpha.3. All 24 catalog cases,
  162 bound searches and both read-only preview routes passed.
  Run `lifecycle-20261222T220712.292923Z` passed 18 rollbacks and
  18 commits, including peer visibility, reopen and index integrity.
- Independent Debian checks on 402 copies verified integrity and
  foreign keys. The engine fixture required the CIS CLI for its custom
  collation. Readback confirmed replay and cursor data, 42 recovered
  schemas and row sets, all 28 committed 4 MiB BLOBs and the original
  eight parts in both indexes after each lifecycle run.

RC1 keeps the alpha.4 driver code. Verify the installed RC1 package with
the same suite. Live Capture CIS and Altium picker checks remain open
for the release draft.

## 0.5.0-alpha.3 combined regression

The separate lifecycle probe at `e527a09` passed all 18 rollbacks and
18 commits on the installed alpha.3. The pinned alpha.1 CLI read the
ordinary rows and reported the missing module for both FTS5 tables.
The copy remained unchanged.

Combined run `20261222T215224.635769Z` completed 17 stages. Process
recovery run `20261222T215444.244679Z` failed in the first DELETE
journal case. During an uncommitted rename, the observer requested the
committed primary key. SQLPrimaryKeys returned HY000 (cannot classify
key table). The same failure reproduced on Debian. Alpha.4 uses
sqlite3_prepare_v2 for the shadow lookup to support automatic reprepare
after a peer schema change. The new two-connection regression also runs
in the virtual catalog suite. Windows verification passed on alpha.4.

## 0.5.0-alpha.3 FTS5 search

Windows x64 build 22622 passed `--fts5` on local build
`747c94efab12b95748a55b8962cb7b51ef3353dc` with bundled SQLite 3.55.0.
All 36 transferred files matched. The package manifest SHA-256 was
`dfa2929f9aefa1a4e5ee95f5f3f84efc73025c88239a9c5289dfeeeddcf7b6cc`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2259989 | `795c6944a6b7dab0f18ce91a31da73d62fbd753b85e807a63b9b41606aafec09` |
| DLL | 1977856 | `c72dfb8bcb2564327191a0da6cc8d2952bf40e8ae649967901432bcbf43c4582` |
| CLI | 1806336 | `cc83ecc2ac9828c314dee556b7f2cdbba193a4dbe07c1fade3f9ed4654b201f7` |

- Upgrade `20261222T214127.899461Z` from alpha.2 passed. Both wizards
  exited 0. UsageCount was 1 and the component mask was 7. All 16 DSN
  settings survived. Read-only SQLConnectW and SQLDriverConnectA, DBC,
  BIGINT, replay and temporary DSN cleanup passed.
- Run `20261222T214143.251856Z` reproduced both alpha.2 inventories
  exactly, including 42 options and 225 driver and 236 CLI function
  registrations. Index integrity and CLI to ODBC to CLI reads passed.
- Run `virtual-20261222T214143.667947Z` passed all 24 catalog cases,
  ConfigDSN on and off, replay, explicit overrides and cleanup.
- Run `fts5-20261222T214144.400297Z` passed 162 bound queries across
  direct W and manager W/A with both StepAPI settings. The read-only
  UnicodeSearch DSN passed SQLConnectW and SQLDriverConnectW, including
  catalog discovery, MATCH, integrity and six denied operations per route.
  The preview DSN was removed. The search file remained unchanged.
- Independent Debian readback checked integrity and foreign keys on all
  seven files, replay edits and indexed results. The eight-part search
  database matched the native fixture byte for byte with SHA-256
  `2f6a11da5c7d8aa57df2dd36842cbcf11aebc7fedc4cde2436b13f741cf957c6`.

## 0.5.0-alpha.2 virtual catalogs

Windows x64 build 22622 passed `--virtual-catalog` on local build
`8f4e2e70110440edd6af42a57657b5fd9b1051a4` with bundled SQLite 3.55.0.
All 35 transferred files matched. The package manifest SHA-256 was
`f6587d8a193bd8797a8ce12d21c47e264d422c1f981dcb3ed9d11281194ba2dc`.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2259808 | `f7808927f79f3f71be332505ebf695c215889d536aa6428d9f871b1a9854a446` |
| DLL | 1977856 | `86673e8c7bc42084a2978a3ecc87692b82c13ac3caa08ac17ed0a5d61d5be622` |
| CLI | 1806336 | `484174edda4c8bf2752c29e0106a4944926dafeec724e4506fdd8ff829940113` |

- Upgrade `20261222T212825.256400Z` from alpha.1 passed. Both wizards
  exited 0. UsageCount was 1 and the component mask was 7. The 16 test
  DSN settings survived. Read-only SQLConnectW and SQLDriverConnectA,
  temporary DSN cleanup, DBC, BIGINT and replay passed.
- Run `20261222T212840.623417Z` matched all 42 SQLite options. Compared
  with alpha.1 both engines added ENABLE_FTS5, fts5 and fts5vocab, and
  the same eight function registrations. The CLI created the FTS index,
  ODBC searched and inserted, then the CLI verified hits and integrity.
- Run `virtual-20261222T212841.214254Z` passed 24 configurations over
  direct W and manager W/A, Standard and Main catalogs, absent, enabled,
  disabled and invalid ExactShadowTables values. The operator enabled and
  cleared the checkbox. Both stored states, SQLConnect, replay, explicit
  overrides and temporary DSN cleanup passed.
- Independent Debian checks verified integrity and foreign keys for all
  six files, the expected replay edits and both indexed hits. The engine
  database matched the native fixture byte for byte.

These runs did not combine UnicodeSearch with FTS5. The subsequent
native preview checks reproduced two denied reads. The alpha.3 suite
adds specific Windows coverage for that combination.

## 0.5.0-alpha.1 engine parity

Windows x64 build 22622 passed the upgrade from 0.4.0 in run
`20261222T210945.344498Z`. Local build `51a88e23e4ee66204f2e33f0dde8439925f433db`
used bundled SQLite 3.55.0. Both wizards exited 0. The component mask
was 7 and UsageCount was 1. All 16 temporary DSN settings survived.
Read-only SQLConnectW and SQLDriverConnectA, temporary DSN cleanup,
BIGINT, DBC and replay passed. All 30 transferred files matched.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Installer | 2035277 | `84e539652af685c8a51799b011b6edddbff385a2ff383387d9462ccf9f5f8917` |
| DLL | 1778176 | `de7b6a1fa6d6e725c3af8fcd4790e22151c7e154e7a322970b1b576c82ba6c08` |
| CLI | 1608704 | `126f5a93d4d2a98e6e7ef5414e40029b76db52a9e0d6080bd554b52db3e12ea1` |

Engine run `20261222T211003.685061Z` matched all 41 options, built-ins
and CIS Unicode functions. Against the [baseline](#040-engine-baseline)
the DLL inventory remained unchanged at 217 functions. The CLI gained
only native soundex and reached 228. Both engines returned A226 and
?000 for Ashcraft and NULL. The ODBC escape returned A261 and SQL NULL.
FTS5 and R-Tree were absent. Independent Debian readback checked all
five database files for integrity and foreign keys. The engine fixture
matched the baseline byte for byte, including JSONB integers and labels.

## 0.4.0 engine baseline

The [released build](#github-release-v040) uses SQLite 3.55.0.
The Windows DLL (1,786,152 bytes) and CLI (1,616,168 bytes) contain
the same source ID and strings for column metadata, math functions,
THREADSAFE=1 and CIS Unicode. The installer is 2,068,904 bytes.
In 0.4.0 only the DLL enables SOUNDEX. The CLI was compiled separately
without that flag.

On Debian x64, the [comparison](test_engine_features.py) exercised native
builds of these sources with the corresponding feature flags. Direct
ODBC and unixODBC both reported 41 options for the driver and 40 for
the CLI. SOUNDEX was the only difference. Adding just SQLITE_SOUNDEX=1
to a local CLI control aligned the options and built-in functions.
The two modes each rejected the opposite configuration.

- SQLite returned A226 for Ashcraft and ?000 for NULL. The ODBC escape
  returned A261 and SQL NULL through the driver's cis_sx translation.
- Shell modules completion, fsdir and generate_series and collations
  decimal and uint were CLI-only. Both clients loaded all four JSON
  table functions. The probe records client-specific functions and
  excludes lazy pragma_* entries from module comparison.
- Both clients used one indexed CIS Unicode table with JSONB payloads.
  The CLI created it, ODBC read it and added a row, then the CLI reopened
  and checked both rows and integrity. FTS5 and R-Tree were unavailable.

Windows x64 build 22622 passed `--baseline` in run
`20261222T210103.169212Z` with probe `0b7c209`. The installed DLL
matched the release below. The installed CLI SHA-256 was
`02cdcaa21f508bdfdb0d97e19159688385fbe28b121c6f33a397e21f2c712f39`.
The Windows reports reproduced the 41 vs 40 compile options, the single
SQLite function difference and the distinct ODBC escape results. Of the
217 driver and 227 CLI function registrations, 167 were common. The
remaining client helpers accounted for 49 driver and 60 CLI entries
besides SQLite soundex. Independent readback on Debian confirmed both
JSONB integers (9007199254740993 and 42), the Unicode labels and integrity.

## GitHub release v0.4.0

The [Windows x64 build](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/51154215617)
used signed tag `v0.4.0` at `ad702efafd74e36361df362860059cbb9ff2b12d`
and bundled SQLite 3.55.0. The installer SHA-256 was
`f5a9b680bb5d1057ee997490e0f8db82ec0dcec4cf18c99dca6e1f234442aa8f`.
The installed DLL in the automated and live runs matched
`2cd7421f3457b5bb89be65a71ef2e0d7dd0aa5d6e48ac359528c172f53b1496b`.

- Upgrade `20261222T195739.880024Z` from RC1 passed on Windows x64
  build 22622, ACP 1251. Both wizards exited 0. All components were
  installed and all 16 temporary DSN settings survived. Cleanup passed.
  All 26 stages passed, including 504 client groups, 42 process recovery
  cases and nine binding configurations. Diagnostic logs matched RC1
  after substituting the DLL digest. The nine retry and 42 SQLite
  manager ANSI length exceptions were unchanged.
- Capture CIS 25.1 derivation `20261222T201814.864388Z` preserved
  9007199254740993 with BigIntAsText and the mapped DBC. Direct ODBC
  update, rollback and commit passed. Editing an existing row through
  Capture remains unverified. Run `20261222T202653.492256Z` switched
  from A to B and inserted 2147483648 and Cyrillic text in B only.
  Both inserts had matching TMPPRTS entries. All six Unicode searches passed.
- Altium Designer 22.9.1 run `20261222T203417.724131Z` passed read-only
  DbLib and MSDASQL checks. The saved library retained both PartNumber
  mappings. Four screenshots showed the connection, mapping, Cyrillic
  labels and the exact value 9007199254740993 in Integer64 and CodeText.

Independent integrity and foreign key checks passed on 394 copied
databases. Readback confirmed the Capture integers and links, the Altium
integer and text values and 28 committed recovery BLOBs. The separate
portable x86 DBC check used RC1 tools. All x64 tools came from the draft.

All 11 [public assets](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.4.0)
matched the tested draft byte for byte after publication.

## 0.4.0-rc.1 upgrade and combined regression

On Windows x64 build 22622 with ACP 1251, run `20261222T194053.896955Z`
upgraded alpha.2 to local RC1 from `341f594648acbee0611c6d427c2f6bd0e4095554`
with bundled SQLite 3.55.0. Package manifest SHA-256 was
`bdf829d48dcf76e5265539ae46c881bb05d5b600cab388023b48e6c27b73ca8b`.
The installed DLL matched
`98a849fa16ae4dc6b03f927f708727ef95afeff0b52f1ed15799084ad79843f6`.

Both wizards exited 0. Full component selection, UsageCount 1, all 16
temporary DSN settings, read-only checks, BIGINT, replay and cleanup
passed. All 26 stages completed, including 504 client groups, nine
binding configurations and ODBC/MSDASQL. Diagnostic logs matched alpha.2
after substituting the DLL digest, including the nine and 42 known ANSI
length differences. All 126 SQLite cases and 76 direct controls matched.

Independent checks on 389 copied databases passed integrity and foreign
key checks. Readback confirmed cursor writes, batch and array results,
replay data and 42 recovery outcomes including 28 committed BLOBs.
See the [release run](#github-release-v040) for live application checks.

## 0.4.0-alpha.2 affected counts

Windows x64 build 22622, ACP 1251 and manager 03.81.22621.0000 passed
the focused `--row-counts` run `20261222T190747.516504Z` from alpha.1.
The local package used commit `0267d69acb55342ac1153ad2ae5bdf79f415b966`
and bundled SQLite 3.55.0. The package manifest SHA-256 was
`fc9fd8f4640491cf0adb41bd19536c6427c661bf48093e38af576566e2277b60`.
The installed DLL matched
`0030bd9b0b2c3537accb7aeb1c2379ef8cb3dc3a9b9034eb3b608542e3d1f2f6`.

Both wizards exited 0. All components were selected, UsageCount was 1
and the 16 temporary DSN settings survived the upgrade. Read-only access,
BIGINT, CIS replay and cleanup passed. A second temporary DSN saved both
CheckCursorValues settings and was removed.

- `limits-20261222T190809.010484Z` passed 24 arrays and six batches on
  direct W and manager W/A with StepAPI off and on. Eight direct failure
  and cancellation cases retained two completed writes, rolled back and
  succeeded on retry. RETURNING exposed two rows for three changes
  with MAX_ROWS set to two. Each batch reported -1, 1 and 0 in order.
  All 432 scans, 24 catalogs and six peer commits passed.
- `values-20261222T190810.770909Z` passed 36 cursor writes, 24 ordinary
  writes and 108 conflict cases under DELETE and WAL. The run also
  verified 96 snapshots and 48 cursor substitutions.
- `20261222T190814.651107Z` matched all 126 SQLite diagnostic records,
  76 direct controls and six read-only checks. Both diagnostic logs
  matched the corresponding alpha.1 logs after substituting the DLL
  digest. Known manager ANSI length exceptions remained at 42 for
  SQLite errors and nine for diagnostic retries. Legacy handles and
  all 80 SQL exports passed.

Independent readback on Debian checked integrity and foreign keys in
all 34 files. The six limits files each retained two direct writes and
four trigger writes. The six cursor files preserved their keys, NULLs
and binary data. The 18 diagnostic files contained only the expected
commits. The upgrade and replay A fixtures were unchanged, B alone
retained its edit and TMP-1, and the BIGINT copy matched its source.

The [host boundary tests](../ODBC_API.md#affected-rows-on-040-alpha2)
supply the large counts. The Windows run used small real writes.
On Debian the matching Unicode test library also passed all 42
test_process_recovery.py cases, including 659 cancellation checks.
Independent reads verified all 42 recovery files and the full 4 MiB
BLOB in each of the 28 committed or mixed cases.

### Combined regression on the installed alpha.2

Run `20261222T192633.297896Z` passed all 26 stages of `--combined`
on the same laptop. The combined manifest SHA-256 was
`e0906187564af47e999af3a9eddd3780ebc06e1444d083edcb4fa832b79fe2b0`.
The package and installed DLL matched the focused run above. The
launcher verified the existing installation without running either
wizard. All 16 temporary DSN settings survived and cleanup passed.

- All 504 groups in 13 client suites passed with the documented ANSI
  exceptions. Cursor limits, writes, cancellation, metadata, legacy
  handles, MSDASQL and nine client binding configurations passed.
- Transaction policy matched 48 successes, 12 refusals and 12 connection
  refusals. The SQLite suite matched 126 diagnostic records and 76
  controls. The diagnostic retry and SQLite logs matched alpha.1 after
  normalizing the DLL hash, including nine and 42 known manager ANSI
  length discrepancies respectively.
- Independent Debian checks on copies of all 389 SQLite files passed
  integrity and foreign key checks. Readback confirmed the count and
  replay fixtures and the transaction outcomes in 42 process recovery
  databases, including 28 byte-for-byte comparisons of committed BLOBs.

This run covers the automated providers. Capture CIS and Altium DbLib
were checked separately on the [release draft](#github-release-v040).

## 0.3.0 transaction baseline

On Windows x64 build 22622, probe `ec404fe` run `20261221T213824.968132Z`
matched the installed GitHub 0.2.0 DLL digest below. The observational
probe completed all 72 transaction checks through direct W and manager
A/W under ODBC 3.0 and 3.8. Forty controls passed. Eight direct calls
reported failure on an idle connection although the active transaction
completed. With NoTXN enabled, 12 inserts survived successful rollback
calls and another 12 were visible before commit. Separate SQLite readers
checked persisted rows. Both managers passed the idle-handle controls.

The same run recorded 66 differences among 84 conversion checks and 18
successful transfers without a declared long data length despite a Y
capability flag. These are [separate follow-ups](../ODBC_API.md#parameter-and-result-conversion).

## 0.3.0-alpha.1 transactions

Windows x64 build 22622 passed the local `c1b497d` upgrade from the GitHub
0.2.0 release in run `20261221T215919.036435Z`. The installed DLL matched
`69190f9041687375047cbc2be8e865ebab708d5897320619e0159214cb3470b8`.
The simulation passed 88 wizard cases. Both real wizards exited with zero,
component mask 7 and all 16 temporary DSN settings survived, and the test
DSN was removed. The two converter builds, BIGINT tests and CIS replay passed.

In run `20261221T215936.529317Z`, independent readers saw no pending
inserts, no rows after 24 rollbacks and one row after each of 24 commits.
All 12 pre-connect conflicts returned HYC00. Twelve post-connect attempts
also returned HYC00 and left autocommit enabled. Direct W and manager
A/W passed SQLConnect with the saved setting off and on. Direct tests
covered pool reset, legacy options, reconnect and a failed commit alongside
an independent successful commit. The lifetime run passed 432 transaction
cases, 36 RETURNING cases, 24 catalog replacements and 12 retries. Both
the inventory and legacy handles suites passed.

## 0.3.0-alpha.2 timestamp acceptance

Windows x64 build 22622 passed the `9455605` upgrade from alpha.1 in
`20261221T221519.662615Z`. The installed DLL matched
`a88ca40d02bbbab712b9e25182d0cb9cc7d774af171c5cd0a7684aec5ad04f56`.
The simulation, both wizards, component mask 7, all 16 temporary DSN
settings and cleanup passed. The CIS replay and BIGINT checks passed.

Runs `20261221T221535.901318Z` and `20261221T221741.826426Z` each passed
12 configurations, saved settings, overrides and replay. Independent
read-only checks of all 24 databases confirmed integrity and exact values.
Strict mode stored only the first batch row and rejected lossy cursor
writes. Truncation mode stored all three rows and the expected cursor
changes. The automated logs do not establish tooltip appearance. The other
suites passed 756 temporal declarations, 72 transaction checks, 432 cursor
transaction cases, 36 RETURNING cases, 24 replacements, 12 retries,
inventory and legacy handles.

For an optional visual check after installation, run from the candidate's
test folder in Windows PowerShell x64.

```powershell
py -3-64 -X utf8 .\test_timestamp_conversions.py --gui
```

1. Wait for the temporary User DSN dialog. In **Compatibility**, confirm
   **Truncate timestamps** is clear. Check the tooltip, enable the option
   and click **OK**. Leave all other options unchanged.
2. On the second opening, verify the check mark, clear it and click **OK**.
   The test verifies both stored values and removes the temporary DSN.
3. Check `logs/<UTC run>/timestamps.log` for
   `PASS TIMESTAMP CONVERSIONS 12 configurations`.

## 0.3.0-alpha.3 parameter acceptance

Windows x64 build 22622 passed the `587f9bc` upgrade from alpha.2 in
`20261221T223514.151201Z`. All 40 handoff files matched. Both wizards
exited with zero. The installed DLL matched
`2f53dc85fcc5023de4b93e521702617dcc5258feef534ff88b0e3e902bf2e82a`.
The simulation, component mask 7, all 16 disposable DSN settings,
read-only checks, cleanup, CIS BIGINT and replay passed.

Run `20261221T223541.389191Z` matched all 84 conversions, 3,216 text inputs,
48 CP1251 cases and 72 transaction controls. Independent read-only checks
confirmed integrity and exact values in seven databases, including the
invalid-date array retry without duplicates. All 18 unknown-length
transfers succeeded despite a Y flag. The 12 timestamp configurations,
756 temporal declarations, 432 cursor transaction cases, 36 RETURNING
cases, 24 catalog replacements, 12 retries and legacy handle tests passed.

## 0.3.0-alpha.4 deferred lengths

Windows x64 build 22622 passed the portable `8619b13` run
`20261221T225105.037626Z` using DLL
`86a8e2b8d39245b2a324ca9d929ec94b31913723d5f5cd870cb701f06232b578`.
All 576 direct transfers passed under ODBC 3.0 and 3.8. The four default
and explicit zero cases reported N and retained 96 rows each. The two
strict cases reported Y and retained 78 rows each. Independent read-only
checks confirmed SQLite integrity in all six files. Row IDs, storage
classes and every text and binary value matched the Linux run byte for
byte, including 112,000-byte text and 70,000-byte binary values.

The installed upgrade from alpha.3 passed in `20261221T225714.853121Z`
with the same DLL and all 41 transferred files verified. Both wizards
exited with zero. Simulation, component mask 7, all 16 temporary DSN
settings, read-only protection, cleanup, CIS BIGINT and replay passed.

Run `20261221T225730.045036Z` passed 1,728 transfers across direct W
and manager A/W with ODBC 3.0 and 3.8. Default and explicit zero
reported N with 96 rows each. Strict mode reported Y with 78 rows each.
The saved policy, replay, override and cleanup passed. Independent
read-only checks confirmed integrity and matched stored values against
Linux in all 37 files (18 length, seven parameter and 12 timestamp).
The contract checks passed 84 conversions, 3,216 text inputs, 48 CP1251
cases and 72 transaction checks. All 18 unknown-length controls reported N.
Temporal metadata, cursor lifetime and legacy handles passed as well.
The automatic run does not check the visual appearance of tooltips.

The installed suite `--lengths` includes
the alpha.3 checks. A standalone rerun on the matching installation
needs the candidate test directory and its verified package.

```powershell
py -3-64 -X utf8 .\test_deferred_lengths.py
```

Expect `PASS DEFERRED LENGTHS 1728 transfers` in `logs/<UTC run>/lengths.log`.
Each default or explicit zero database should contain 96 rows and report
N. Strict mode should retain 78 rows and report Y. The test checks the
saved option on a temporary User DSN, SQLConnect, replay, overrides and
cleanup. The optional `--gui` switch opens that DSN on each change. On
Compatibility, first check **Strict data lengths** and click **OK**.
On the second opening, confirm the check mark, clear it and click **OK**.

The separate `--portable DLL_SHA256` form loads only the pinned packaged
DLL. Expect 576 direct transfers. It skips installation, manager calls
and DSN configuration. Do not count this as full Windows acceptance.

## 0.3.0-alpha.5 structured date and time inputs

The `d9c4d78` upgrade from alpha.4 passed on Windows x64 build 22622 in
`20261221T231422.350861Z`. All 41 files matched. The installed DLL matched
`eadebfc47f6f0435bd7b73591a666a51e51cc637a6371d15d5bc0f7009f2d988`.
Both wizards exited with zero. Simulation, component mask 7, all 16
temporary DSN settings, read-only connections, cleanup, CIS BIGINT and
replay passed.

Run `20261221T231503.372102Z` passed all 12 timestamp configurations,
including Julian storage, scales 0 through 9, array and cursor retries
and saved settings. Both calendar tables retained exactly five rows in
each database. Independent read-only checks confirmed integrity and
matching values against Linux for 12 timestamp, 18 length and seven
parameter files. Other suites passed 1,728 deferred transfers, 84
conversions, 3,216 text inputs, 48 CP1251 cases, 72 transaction controls,
756 temporal declarations, 432 cursor transaction cases, 36 RETURNING
cases, 24 catalog replacements, 12 retries and legacy handles.

The `--lengths` suite includes the
expanded timestamp test. To rerun just that test from the matching
candidate directory after installation, use

```powershell
py -3-64 -X utf8 .\test_timestamp_conversions.py
```

In `logs/<UTC run>/timestamps.log` expect both the DATE and TIME inputs
line and `PASS TIMESTAMP CONVERSIONS 12 configurations`. Each database
must retain five rows in each of calendar and julian. The corrected
array retry skips the completed row and preserves NULL. The cursor retry
stores exactly eight characters after a rejected date. The current date
is evaluated on the Windows computer.

## 0.3.0-alpha.6 TIME and TIMESTAMP text

Windows x64 build 22622 passed the upgrade from alpha.5 to
`5834242` (run `20261221T233103.237697Z`). Both wizards exited 0.
Component mask 7, all 16 disposable DSN settings, read-only protection,
DSN cleanup, BIGINT and Capture replay passed. The installed DLL SHA-256
was `97c0a2d0d40fe00f7f357db2891cee0b9cf2434b9c3ba2ae692aa95a92082bb5`.

Run `20261221T233118.609194Z` passed 16,992 checks in 18 databases
through direct W and manager A/W, including ODBC 2.x, 3 and 3.8,
LegacyTimeText persistence, override, replay and cleanup. The earlier
suites passed, including 1,728 deferred transfers, 84 conversions,
3,216 text inputs, 48 CP1251 checks, 72 transaction cases, 12 timestamp
configurations, 756 temporal declarations, 432 cursor transactions,
36 RETURNING cases, 24 catalog replacements, 12 retries and legacy
handles. All 55 checked database contents matched the native run.
The optional visual check is separate.

To repeat the focused checks, run from the matching test directory.

```powershell
py -3-64 -X utf8 .\test_temporal_text.py
```

Expect `PASS TEMPORAL TEXT 16992 parameter checks, 18 databases` in
`logs/<UTC run>/temporal-text.log`. Check the three ODBC 2.x results,
saved option, SQLConnect, replay, override and temporary DSN cleanup.

To check the GUI separately, run the following command instead.

```powershell
py -3-64 -X utf8 .\test_temporal_text.py --gui
```

1. In the disposable DSN dialog open **Compatibility**. Check that
   **Legacy time text** is clear. Read its tooltip, enable the option
   and click **OK**. Leave all other fields unchanged.
2. At the second prompt confirm the check mark, clear it and click **OK**.
   The script verifies both saved values and removes the disposable DSN.

## 0.3.0-alpha.7 client bindings

Windows x64 passed in two stages on the same installed alpha.7 DLL.

- Upgrade `20261221T234904.997495Z` from alpha.6 to `58f05b1` passed
  simulation, both wizards (exit 0), selection 7, preservation of 16
  temporary DSN settings, read-only checks, cleanup and CIS replay.
  The alpha.6 suites and both existing provider checks passed. Ordered
  query results from 55 databases matched Linux. The launcher then
  reported FAIL because the first direct probe requested a trace via
  the connection string. Windows deliberately ignores this override.
- Retry `20261222T064446.698801Z` used scripts from `a1a630c` and
  registered temporary User DSNs. The installed DLL retained SHA-256
  `7d222f922e5bcc7680c1a16d7bff7cfb4d2c5356c8730654b05e3cf3b044cd54`.
  The direct probe and all nine client cases passed. Separate read-only
  SQLite checks confirmed integrity and the exact committed row in
  all six write cases. No rolled-back row persisted. All three NoTXN
  databases were empty. pyodbc and .NET reported HYC00. ADO refused
  BeginTrans at the provider level. All three could still read.

| Windows client | Timestamp size / scale at bind | Stored fractional seconds |
| --- | --- | --- |
| pyodbc 5.5.0 | 29 / 9 | .123000000 |
| System.Data 4.0.0.0 | 23 / 3 | .123 |
| ADO 10.0 via MSDASQL.1 | 19 / 0 | Whole seconds supplied |

The separate default .NET DateTime probe requested 23 / 0 and returned
22008 with .123 in both StepAPI modes. Explicit scale 3 preserved the value.
To reproduce the retry only, use the corrected test directory with the
alpha.7 manifest still present.

```powershell
py -3-64 -X utf8 .\test_client_bindings.py --package cis-58f05b1
```

For a new build with corrected scripts use the pinned `--clients` command in
the kit's UPGRADE.md. It checks the matching x64 pyodbc wheel before
removing the previous build. Use regular CPython 3.11 through 3.15,
Windows PowerShell 5.1, System.Data.Odbc and ADO with MSDASQL. No pip
installation is needed. To repeat after installation, run these commands
from the matching kit's test directory, in order.

```powershell
py -3-64 -X utf8 .\test_managed_odbc.py --with-pyodbc
py -3-64 -X utf8 .\test_client_bindings.py
```

1. Expect `PASS PROVIDER CHECKS` for the existing client suite.
2. Check `logs/<UTC run>/bindings.log` for direct API coverage and
   `PASS CLIENT BINDINGS 9 configurations`. Each client runs with
   StepAPI off and on, then with NoTXN enabled and StepAPI off.
   All Windows clients use temporary user DSNs to enable tracing.
   Each client has its own log and database with synthetic data.
3. Verify the requested timestamp scale and the committed row with
   Unicode, embedded zero bytes, leap day and time. The second row
   must disappear on rollback. NoTXN must refuse a manual transaction
   and still permit reads. The default .NET scale probe can return
   22008. The explicit scale 3 write must preserve .123. ADO uses
   whole seconds.
4. In case of a failure, keep the entire run directory with the
   `.trace`, `.log` and `.db` files. The controller attempts the
   remaining client cases before reporting the failed configurations.

## 0.3.0-alpha.7 installed runtime regression

Run `20261222T073630.043157Z` used `--installed` from `f9a7de7`.
The registered path and DLL digest matched the alpha.7 installation
from `58f05b1` through completion. The launcher passed all 19 stages,
including 504 functional groups in 13 suites, 42 process recovery
cases, 27 diagnostic retries and 44 shared descriptor cases. The six
client ANSI length exceptions were a subset of the nine known
[manager observations](DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics).

Independent integrity checks passed on copies of all 136 database files
with their available WALs. Replay left A unchanged and added TMP-1 to B.
ODBC and MSDASQL passed commit and rollback checks. SQLite readback
confirmed both updated descriptions and the separate integer and text
representations of 9007199254740993. The provider DSN was removed.

This matrix complements the earlier alpha.7 input, temporal and client
binding runs on the same DLL. Live application checks are separate.

### Live Capture CIS 25.1 on 0.3.0-alpha.7

Both runs used scripts from `e83ad72` and the installed DLL from
`58f05b1`. The DLL digest matched the alpha.7 package and the installed
DBC converter passed its manifest check.

- `20261222T075308.509314Z` switched the same DSN from A to B. A retained
  its five original EdgeTypes rows. B retained its five rows and added
  TMP-1 with integer 2147483648 and Ёж. All six read-only Contains
  searches matched, including the distinct ёж and еж result sets.
- `20261222T081413.864957Z` passed the ODBC UPDATE rollback and commit
  controls. With BigIntAsText enabled and the converted DBC, the operator
  reported exact list values 9007199254740993 and 9223372036854775807
  and exact prefilled digits for the former. The derived TMP-1 stored
  9007199254740993 as an SQLite integer. No screenshots were supplied.
  Existing-row UPDATE through the Capture UI remains unverified.

Both write traces show BEGIN, TMPPRTS and EdgeTypes inserts, then COMMIT.
Independent read-only checks confirmed one matching TMPPRTS link per
insert and integrity of all four databases. Both sessions reported
unchanged source fixtures and removal of all three temporary User DSNs.

### Altium Designer 22.9.1 on 0.3.0-alpha.7

Run `20261222T083403.079030Z` with scripts from `4e8c061` verified the
installed DLL from `58f05b1`. Altium opened the synthetic database four
times and MSDASQL once, all read-only. Both read both tables. The saved
Demo.DbLib retained the temporary DSN and both PartNumber mappings.
Three screenshots show the connection, field mappings and Cyrillic
resistor description. After reopening, the operator reported exact
9007199254740993 in both capacitor fields. No capacitor row screenshot
was available. ADO reported type 20 for Integer64. Independent SQLite
readback confirmed integer and text storage, two NULLs on the reference
row and two rows per table. Integrity, file identity and DSN cleanup passed.

### Installer recovery on alpha.7

Windows x64 run `20261222T085449.842819Z` from `be01045` passed. Both
package manifests and payloads verified at each stage. Removal and
Welcome cancellation (exit 1) left no CIS registration or installed
files. The driver-only alpha.6 restore (mask 0) and full alpha.7
reinstall (mask 7) exited 0. The final registered DLL matched the
original alpha.7 SHA-256
`7d222f922e5bcc7680c1a16d7bff7cfb4d2c5356c8730654b05e3cf3b044cd54`.
SQLConnectW and SQLDriverConnectA enforced read-only access on all
three installed states. The temporary DSN survived all six checks and
was removed. Independent SQLite readback confirmed integrity and the
single UPGRADE / 10k row.

Use the [RC1 recovery file set](#capture-and-recovery-on-rc1) with the
alpha.7 and alpha.6 packages from `58f05b1` and `5834242`. On an approved
isolated Windows x64 station with full alpha.7 installed, close all
clients and run `py -3-64 -X utf8 .\test_cis_recovery.py --alpha7`.
Each prompt starts one wizard. Remove alpha.7, cancel alpha.7 on Welcome,
install only the alpha.6 driver, remove it and restore full alpha.7.
The driver is unavailable machine-wide between installations. Expect
`PASS CIS alpha.7 recovery` after cleanup.

## GitHub release v0.3.0

The [Windows x64 release](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.3.0)
from signed tag `v0.3.0` (commit `2346503`, Actions run `51019481668`)
passed acceptance on 2026-12-22. All 11 public assets matched the tested
draft byte for byte. The installer SHA-256 was
`ac21b30941f732a520af83396be7824726fa6cc025e43a47190ff0fc4a9914cb`.
The installed DLL SHA-256 in all runs was
`43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`.

- Upgrade `20261222T092010.460416Z` from local RC1 passed both wizards
  (exit 0), full component selection 7, 16 temporary DSN settings,
  read-only access checks and cleanup. All 25 combined stages passed,
  including 504 client groups in 13 suites, 42 process recovery cases,
  nine client binding configurations and ODBC/MSDASQL rollback checks.
  The six known ANSI length exceptions were a subset of the expanded nine.
- Capture CIS 25.1 derivation `20261222T092714.004320Z` preserved
  9007199254740993 as an integer with BigIntAsText and the converted DBC.
  Run `20261222T112241.922798Z` preserved A, inserted 2147483648 into B
  and passed all six Unicode searches. Both insert transactions committed
  the matching TMPPRTS link. Existing-row UI edits remain unverified.
- Altium Designer `20261222T113259.330063Z` and MSDASQL read both tables
  read-only. The saved library retained both PartNumber mappings.
  Three screenshots showed the connection, mappings and Cyrillic text.
  Operator input and ADO confirmed 9007199254740993 in both capacitor
  fields. No screenshot of the capacitor row was supplied.

Independent integrity checks passed on copies of all 376 database files
with available WALs. SQLite confirmed the committed rows, NULL controls
and exact integer and text storage. The supplemental portable x86 DBC
tools came from local RC1. The installed x64 tools came from the draft.

### Windows connection pooling on 0.3.0

On 2026-12-22, `Run-Pooling.ps1 -Refusals` used the published DLL
and scripts from `2346503` on the same Windows x64 station. Both logs
matched the release DLL digest above. Each run covered ODBC 3 and 3.8,
SQLConnectW and SQLDriverConnectW, three pooling modes and three sources.

- `20261222T115818.765808Z` recorded 36 fresh opens with CPTimeout
  absent on the installed driver. The initial NO REUSE triggered the
  temporary registration check.
- `20261222T115827.595067Z` used a temporary alias with CPTimeout=60.
  All 12 controls reopened. Eight file cases reused a driver connection
  after a successful reset between checkouts. In all 16 memory and
  AttachAs cases, HYC00 marked the connection unavailable. The manager
  observed SQL_CD_TRUE, closed it and opened a fresh connection before
  the next checkout. Both PowerShell logs confirmed alias removal.

Independent review of all 72 event sequences confirmed that the second
client could work with clean TEMP and attachment state, query_only off,
foreign_keys on and last_insert_rowid() zero. The memory marker was
absent. QueryTimeout was 23 on both checkouts.

The follow-up used scripts from `ebb318d` with the same installed DLL.
Run `20261222T121246.426666Z` reopened all 36 connections. Run
`20261222T121254.232698Z` with the temporary alias reproduced the
12 controls, eight clean reuses and 16 clean reopens after HYC00.
Both logs agreed on alias cleanup. In all 72 cases, the first client
set ConnectionTimeout to 11 and MetadataID to 1. It read back a
17-second statement override, then 23 seconds on a new statement.
The second checkout observed 0, 0 and 23 respectively. This verifies
statement scope and connection attribute isolation on this station.
Repeat on another manager before generalizing these results.

## .NET timestamp retry on 0.3.0

Run `20261222T171110.157168Z` used [scripts](test_client_bindings.py)
from `451e909`, System.Data 4.0.0.0 and the installed x64 release
`2346503` (DLL SHA-256
`43e196fffe3420c0c92c43bc98d1f60a3ef5ea704da2dc7c251e26c2143b4337`).
All four cases passed with `--package cis-2346503 --scale-recovery`.

| Command after 22008 | StepAPI off | StepAPI on |
| --- | --- | --- |
| Same prepared OdbcCommand and parameter | Pass | Pass |
| Newly prepared OdbcCommand | Pass | Pass |

The [client](Test-ClientBindings.ps1) observed 22008 on the first insert
of .123 at scale 0 and verified an empty table inside the transaction.
Each trace showed two successful timestamp binds at size 23, first scale 0
then scale 3. Only the retry reached SQLite in the first transaction.
The client committed it and rolled back a second insert with .456.
Independent SQLite reads of all four files confirmed integrity, fixture
ID 730007 and exactly one row with ID 1 and text
`2024-02-29 12:34:56.123`. The same-command result concerns the managed
object. The trace does not establish native statement handle identity.

## 0.3.0 RC1 Windows x64

Run `20261222T090417.325497Z` upgraded alpha.7 to local RC1 from
`53c0856`. The registered DLL matched SHA-256
`6a5764939502fcce725b9bd19bdceb67a66ae9bb3649109877d3c23442219339`.
All 16 temporary DSN settings survived. Both read-only connection paths,
cleanup and independent SQLite readback of UPGRADE / 10k passed.

All 25 stages of `--combined` passed, including 504 groups in 13 suites,
42 recovery scenarios, 16,992 temporal text checks, nine client binding
configurations and ODBC/MSDASQL readback. The expanded manager diagnostic
suite recorded the nine known ANSI field-length exceptions. Live Capture
and Altium checks on 0.3.0 are scheduled for the GitHub draft binaries.

## GitHub release v0.2.0

On 2026-12-21 the [published Windows x64 package](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.2.0)
from [Actions run 50893043069](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/50893043069)
passed acceptance on the Windows test station. The tested draft was
published without rebuilding. Source and scripts used commit
`4d5f00d0165c39f902d64bd7b64a2a913b407461`.

| Artifact | SHA-256 |
| --- | --- |
| sqliteodbc-cis-win64-0.2.0.exe | `8df19e3023f7f16de94daa8a639c6701eb311ecd68cbdead2950853904dbb4c3` |
| Installed sqlite3odbc-cis.dll | `ec5ca9a4d04f6121c4729a269debbae6124173f79fd75533f7437f496c9202a4` |

- The local build had the same version and was uninstalled first. Run
  `20261221T204759.378295Z` verified the installed DLL and all optional
  components (selection 7). The additional portable x86 DBC tool came
  from the local test kit and is outside the x64 release claim.
- 504 functional groups across 13 suites, 42 process recovery scenarios,
  pyodbc, .NET and ODBC/MSDASQL checks passed. The expanded diagnostic
  run recorded nine [known ANSI length exceptions](DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics),
  including the six seen by the client suite.
- Capture CIS 25.1 run `20261221T205439.436355Z` verified the database
  switch, BIGINT insertion, six Unicode searches and temporary DSN cleanup.
- Run `20261221T210632.144524Z` verified Derive New Database Part with
  BigIntAsText and the text field mapping. The transaction committed
  both inserts and preserved integer 9007199254740993 and Cyrillic text.
  The source fixture hashes were unchanged. Editing an existing row
  in the Capture UI remains unverified.

## Local 0.2.0 Windows x64 upgrade

The upgrade from RC1 passed on 2026-12-21 (run `20261221T193010.846984Z`,
build and scripts `20c8a31`). The registered 0.2.0 DLL matched SHA-256
`53945d8cab5770c011a3963e62e8aca5e9018bd2509f05c7933c71b758702356`.
Both wizards retained selection 7. All 16 settings of the temporary User
DSN survived, both read-only connection routes worked and cleanup passed.

The run covered 80 exports, 504 functional groups in 13 suites, 42 process
recovery cases and independent MSDASQL readback of committed ODBC changes,
native BIGINT, text and rollback. The nine expanded ANSI diagnostic
observations matched RC1, including the six client-suite cases.
The [manager limitations](DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics) still
apply. The automated replay is separate from the two live Capture checks
on the final DLL. Keep the RC1 evidence below scoped to its own binaries.

### Live Capture CIS 25.1 on 0.2.0

Both runs on 2026-12-21 used the matching DLL and scripts from `20c8a31`.

- Run `20261221T193749.900802Z` switched the DSN from A to B despite
  the replayed connection string. A retained its original five EdgeTypes
  rows. B gained one part with integer 2147483648, Cyrillic text and
  one TMPPRTS link. All six read-only Unicode searches matched.
- Run `20261221T195217.542409Z` used the VARCHAR(20) DBC mapping together
  with BigIntAsText. The operator reported 9007199254740993 in both the
  list and form and 9223372036854775807 in the list. No screenshots were
  available in the run folders. Derive New Database Part committed the
  new row and link. SQLite retained 9007199254740993 as INTEGER.

Both write traces showed the two inserts in a single transaction followed
by COMMIT. Independent read-only integrity checks passed on A, B, Search
and Derive. The source fixtures stayed unchanged and all three temporary
User DSNs were removed. The ODBC update, rollback and commit checks passed.
Editing an existing record inside Capture remains unverified.

## Windows x64 candidate checklist

The Windows x64 station on build 22622 used Driver Manager
03.81.22621.0000, ANSI code page 1251 and Capture CIS 25.1.
The local candidate `0.2.0-rc.1.test.cis.81abfa4` used bundled SQLite
3.55.0. These results identify the tested files. A new installer or
DLL needs its own verification.

| Check | Evidence on RC1 | Scope |
|---|---|---|
| Package | [Full installation](#local-rc1-automation) matched the DLL, four required documents, shell and both DBC tools. Both x86 and x64 DBC command-line tools passed. | The Windows ODBC driver is x64 only. |
| Upgrade | The alpha.376 to RC1 upgrade retained all 16 temporary DSN settings and selection 7. SQLConnectW and SQLDriverConnectA retained read-only protection. | The operator confirmed both wizards. |
| Recovery | [Removal, cancellation, restore and clean reinstall](#capture-and-recovery-on-rc1) passed. | The operator restored alpha.376 with just the driver, then reinstalled full RC1. |
| Clients | The [installed run](#full-automated-windows-x64-regression) repeated all 504 client groups and 42 process recovery cases. | Includes direct DLL calls, the Windows manager, pyodbc and System.Data.Odbc. |
| Diagnostics | [Retries and descriptor restoration](DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics) passed with known ANSI field length differences. | Detach shared ARDs explicitly on this manager. |
| Capture | [Database switch, part creation, read-only Unicode searches and derivation](#capture-and-recovery-on-rc1) passed. | The UI created a copy. Existing-row edits were verified separately via ODBC. |
| Altium | An independent MSDASQL client read both external ODBC edits and exact 64-bit data and verified rollback. | [Altium 22.9.1 UI](#altium-designer-and-msdasql) evidence is from alpha.375 and alpha.376. The tested Table Browser offered no component editing. |

The driver candidate targets Windows x64. The x86 artifacts are portable
DBC tools only. Linux and unixODBC checks are additional regressions.
Testing other Windows versions and Capture 17.x is deferred to later
releases. No compatibility claim is made for them. A 17.2 DBC
file test does not establish application compatibility.

### Full automated Windows x64 regression

Use a trusted installed SQLite3 ODBC Driver (CIS fork). Close clients first.
Use Windows ANSI code page 1251 and regular 64-bit CPython 3.11 through 3.15 and Windows PowerShell with
System.Data.Odbc and MSDASQL. Use a writable short ASCII path.

1. Keep the supplied suite together. The example uses `C:\333\tests\full`
   for scripts and `C:\333\acceptance\full` for types.db and wheels.
   To stage another copy, use the same folder name under tests and acceptance.
   Copy the scripts listed in the suite's SHA256SUMS from one revision.
   Use the synthetic types.db checked by test_client_regression.py and
   the matching win_amd64 pyodbc wheel checked by test_pyodbc.py.
2. Run from an ordinary PowerShell window.

~~~powershell
py -3-64 -X utf8 "C:\333\tests\full\install_cis_acceptance.py" --installed
~~~

3. Wait for `PASS CIS installed runtime regression`. Inspect
   `tests\full\logs\<UTC>\upgrade.log` and the child logs under
   `tests\cis-<digest prefix>\logs` inside that run. The suite creates
   disposable User DSNs and test databases. Recovery tests deliberately
   terminate child processes. No GUI interaction is needed.
4. Keep failed logs. Older drivers may lack required behavior. The suite
   uses the same assertions for every build. It records the observed DLL
   SHA-256, gives child checks an isolated snapshot and checks registration
   and bytes again at completion. This does not authenticate the driver.

Use `--rc MANIFEST_SHA256` below for release qualification. Only that mode
also checks package identity, installer components and DBC tools and can
exercise DSN preservation across an upgrade. Neither mode tests live
Capture or Altium UI.

RC1 on Windows x64 passed on 2026-12-21 (run 20261221T174425.861437Z,
81abfa4). The installed DLL matched the build, all 16 DSN settings survived,
42 process recovery cases passed and MSDASQL confirmed both committed
descriptions, exact BIGINT and text values and rollback. The known Windows
ANSI diagnostic length XFAIL remains (six cases in the client suite).

The installed-only run 20261221T180404.823147Z (scripts 173109e) passed on
RC1 with the same DLL digest. All 504 client groups and 42 process recovery
cases completed. Six known ANSI diagnostic length deviations remained.
MSDASQL verified both external edits, native BIGINT, text and rollback.

### Local RC1 automation

The same `--rc` suite also accepts the local 0.2.0 package. No release tag
or publication is part of this check. Stage the matching scripts,
bundled package, synthetic fixtures and pinned pyodbc wheels on the
acceptance station. Close applications using the driver. Keep the
previous verified installer and its manifest for recovery.

~~~powershell
py -3-64 -X utf8 .\install_cis_acceptance.py --rc MANIFEST_SHA256
~~~

Use the SHA-256 of the candidate package's SHA256SUMS in the command.
The runner verifies test inputs before invoking the upgrade. Check the
previous and initial component selections in the log. Confirm both
normal wizards. Verify the four document digests, both DBC architectures,
DSN preservation, access protection and the CIS replay. A matching
installed package skips both wizards.

The run includes the complete cursor-close sequence, the 504 client
groups, .NET, pyodbc, diagnostic retries, shared ARD restoration, JOIN
metadata, type and GUID checks, legacy handles and isolated writer
recovery. The last step uses [test_altium_plain.py](test_altium_plain.py)
with the package name and `--providers-only`. An ODBC writer commits two
descriptions. A fresh MSDASQL connection reads both changes, checks
the native BIGINT type and exact digits, updates one row and rolls back.
The independent SQLite comparison includes control rows, schema, storage
classes and integrity. No Altium UI is involved.

Require **PASS CIS upgrade checks and RC automated regression** and review
the individual logs. The only accepted ANSI length differences are the
[documented manager cases](DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics).
The following two checks ran separately from the automated suite.

### Capture and recovery on RC1

Capture CIS 25.1 passed with scripts 2f7d795. Run 20261221T183046.014939Z
switched A to B, wrote 2147483648 and Cyrillic text to B and passed all six
read-only searches. Run 20261221T184755.265507Z with BigIntAsText=1
reported exact digits in the list and form. Capture committed one TMPPRTS
link and one EdgeTypes part. SQLite stored 9007199254740993 as INTEGER.
Both runs removed disposable DSNs. Existing-row editing in Capture remains
unverified.

Installer recovery passed on 2026-12-21 (run `20261221T190617.980259Z`,
scripts `38c025e`). Removal cleared the registration and installed files.
Cancelling RC1 on the welcome page returned exit code 1 and left both
absent. Restoring alpha.376 with selection 0 and reinstalling RC1 with
selection 7 after a second removal both returned 0. The initial and
final DLL SHA-256 was
`d92c09ffc6226a90b7b5a0752cbbebead312069a654bf4665eba72873070ae99`.
The registration reported ODBC 03.80 and UsageCount 1. All six checkpoints
preserved the test DSN and database bytes. Both read-only connection routes
passed on all three installed states. The temporary DSN was removed.
A separate integrity check returned `ok` and the single row `UPGRADE / 10k`.

To repeat this specific RC1 recovery test on an isolated station, stage test_cis_recovery.py,
Test-CisRecovery.ps1, CisPackage.psm1, install_cis_acceptance.py,
test_windows_odbc.py and test_cis_replay.py together. Keep the pinned
cis-81abfa4 and cis-5a2dca9 packages. Close clients. The driver becomes
unavailable machine-wide between steps. From that folder run

~~~powershell
py -3-64 -X utf8 .\test_cis_recovery.py
~~~

Each Enter starts one wizard. Remove full RC1, cancel RC1 on Welcome,
restore alpha.376 with just the driver, remove it and reinstall full RC1
in the original default directory. Expect PASS CIS RC1 recovery. On error
keep logs and verify registration before any manual recovery. Do not
delete keys or files to force a retry.

### Upgrade preview

Run `Test-CisUpgrade.ps1` with the installed package folder name and
its pinned manifest, the corresponding DOCS.sha256 digest, expected
component mask and proposed target version. The [upgrade guide](../README.md#updating-the-windows-acceptance-station)
describes the parameters. Preview only reads the actual installation.
The subsequent simulation uses temporary files and replaces the wizard
calls in the test. It covers all eight component selections, ordered
alpha, RC and final transitions, refusal of downgrades, invalid flags, cancelled
wizards, changed payloads and explicit recovery with the previous package.
On Debian the simulated transition from the installed RC1 version to
`0.2.0` selected all three optional components. All 78 wizard cases and
ten audit refusals passed. Real Windows installation is checked separately.

The Windows PowerShell 5.1 run on 2026-12-21 at 18:21:15 passed with
tests from `b693203`. The package, installed DLL, four document hashes,
driver registration and component selection 7 matched alpha.375.
The preview proposed selection 7 for 0.2.0-rc.1. All 82 outcome lines
matched the Debian test reference. These covered 60 wizard cases,
10 audit refusals, eight installed component combinations, the live
component selection, the preview, recovery simulation and final result.
Expected exceptions were recorded inside the simulation. No actual
installer or uninstaller ran.

### Altium Designer and MSDASQL

The [Altium DbLib guide](https://www.altium.com/documentation/altium-designer/components-libraries/database-libraries/creating-defining)
describes connection through ADO and the [Microsoft OLE DB provider for
ODBC](https://learn.microsoft.com/en-us/office/client-developer/access/desktop-database-reference/microsoft-ole-db-provider-for-odbc).
The [Altium release history](https://www.altium.com/documentation/altium-designer/public-historical-release-notes)
lists version 22.9.1 build 49. Use that installation for the live test.
The current guide may differ from the older UI.

Ship [test_altium_dblib.py](test_altium_dblib.py), [Test-AltiumAdo.ps1](Test-AltiumAdo.ps1),
test_windows_odbc.py and test_windows_trace.py together. Start only the
Python entry point. The argument identifies the verified driver package.

~~~powershell
py -3-64 -X utf8 .\test_altium_dblib.py cis-88c22a8
~~~

1. The script creates a fresh read-only User DSN for a synthetic database,
   using the Standard Unicode encoding settings. It checks SQLTablesW,
   SQLColumnsW, the engine access report, Unicode data, BIGINT and text.
   A separate PowerShell process reads both tables using ADODB.Connection
   and MSDASQL. A provider error is retained for review even if Altium works.
2. At READY ALTIUM create a standard Database Library. Under Use Connection
   String enter the printed string. Connect, enable Resistors and Capacitors,
   and set Single key lookup to PartNumber for each. Read the 47k row in
   Table Browser. Check its key and Cyrillic description.
3. Save Demo.DbLib to the printed location, close its tab and reopen the file.
   Report whether the DSN and keys persisted. Read the 100n row and record
   its key and both displayed values. Integer64 is a native BIGINT, CodeText
   contains the same digits in VARCHAR(20). Preserve rounding as observed.
4. On error save the dialog under screenshots and enter !. Close Altium
   before acknowledging cleanup. The test compares both driver traces
   and checks file identity and integrity. Keep session.log, ado.log,
   powershell.log and driver-*.log with the synthetic database and library.

This check covers library connectivity and browsing only. The example
symbol and footprint names are placeholders. Do not install the file as
a global library, place parts or change the database.

**Read-only result on alpha.375** (run 20261221T155847.358676Z,
scripts 8eb8d94). Windows ODBC and MSDASQL.1 returned both tables.
ADO reported type 20 and exact digits. Four screenshots confirmed
22.9.1, the field mappings, Cyrillic, and 9007199254740993 in both
Integer64 and CodeText after reopening. Both tables used PartNumber.
The ADO connection and four Altium connections opened the same file
read-only. The file digest was unchanged, integrity_check returned ok,
both tables retained two rows and the temporary DSN was removed.

### Altium preset and edits on alpha.376

Run [test_altium_edit.py](test_altium_edit.py) with the above dependencies
in the installed package's test directory. The acceptance directory for
the same package contains Template.DbLib, the synthetic 22.9.1 file above
with the DSN replaced by CIS_TEST_0000000000000000. Preserve CRLF and the
original layout. The test pins its digest and writes a new Edit.DbLib.

~~~powershell
py -3-64 -X utf8 .\test_altium_edit.py
~~~

1. In the first disposable DSN dialog decline the Altium Designer (DbLib)
   preview, then accept it. Verify Open read-only and Do not create
   database, and save. On reopen verify Custom, clear only Open read-only
   and save. The script checks both saved profiles and ODBC access modes.
2. ADO updates the random resistor in a transaction, reads back the
   change and rolls it back. The script compares all rows before the UI.
3. At READY ALTIUM EDIT open only the generated Edit.DbLib. In Table
   Browser change Description on the 47k resistor to AD-47k and on the
   100n capacitor to AD-100n Ёж. Leave each row, report Y for accepted,
   N for unavailable or E for error. Reopen the file and verify both
   descriptions and the two 16-digit fields. Close Altium before Enter.
4. Review screenshots, the separate provider and editor traces, SQLite
   values, storage classes, schema and integrity. Expect exactly those
   two changes. An ADO update alone cannot confirm Table Browser editing.

**Windows result on alpha.376** (5a2dca9, run 20261221T164800.294830Z).
The real upgrade preserved selection 7 and 16 settings on a disposable
DSN. Both ODBC connections, component hashes and CIS replay passed.
The Altium preset cleared both BIGINT options and the three Capture
overrides. The read-only setting survived until explicitly cleared.
ADO updated a row, read the change and rolled it back. All four Altium
opens logged app_ro=0, unicode_search=0 and actual_ro=0. No SQLite
write statement appeared in its trace. The two descriptions were unchanged
and integrity_check returned ok. The edit acceptance failed as expected
for an inaccessible editor. Do not count the ADO update as a DbLib edit.

The context menu screenshot for the follow-up run 20261221T171631.494785Z
shows Open Symbol, Open Footprint, Edit Supplier Links and Options.
The [documented Edit Component command](https://www.altium.com/documentation/altium-designer/components-libraries/database-libraries/modifying-database-table)
and the add and delete commands are absent. Under Database Library Options,
[Update Values](https://www.altium.com/documentation/altium-designer/components-libraries/database-libraries/creating-defining)
controls synchronization from the database to placed components.
It does not enable editing of database rows.

### DbLib table names and external edits

On the verified alpha.376 installation run [test_altium_plain.py](test_altium_plain.py)
with test_altium_edit.py, test_altium_dblib.py, test_windows_trace.py,
test_windows_odbc.py and the same pinned Template.DbLib in the matching
acceptance folder. No upgrade or manual DSN setup is needed.

~~~powershell
py -3-64 -X utf8 .\test_altium_plain.py cis-5a2dca9
~~~

1. The initial trace shows index lookups with literal square brackets.
   Direct and unixODBC controls returned PartNumber for the bare names
   and no key for bracketed names in SQLPrimaryKeysW and SQLStatisticsW.
   Both SELECT forms worked. The effect on the editor is unknown.
   In a fresh copy the script sets QuoteTableNames=0. Only use this
   experiment with the two simple table names in this fixture.
2. Open Plain.DbLib at READY. View both tables and check the menu on the
   47k resistor. Report missing (N), disabled (D) or blocked (R).
   If available, use Edit Component to change both Description fields as
   above and report Y. Report errors or partial edits as E. Exit Altium.
3. With N, D or R and unchanged data the script makes both changes
   through a separate ODBC transaction. The script skips that write if
   any data changed, an error occurred or the operator reported Y.
4. At REOPEN check both tables again. Confirm exact descriptions and
   16-digit values. Close Altium. Check each stage's trace, the actual
   SELECT syntax and stored rows. EXTERNAL EDIT ONLY confirms external
   changes and readback. Only ALTIUM EDIT VERIFIED confirms writes
   through the editor.

**Alpha.376 result** (run 20261221T172417.676404Z, scripts 8fe63e7).
Both Altium traces show unquoted SELECTs on both tables, writable opens
and no data modifications. The menu screenshot and the first N confirm
the same missing commands. This rules out disabling table name quoting
as a remedy on this setup. The external ODBC transaction committed both
updates. The stored descriptions were AD-47k and AD-100n Ёж. Both
reference rows, NULLs and the integer and text 9007199254740993 were
preserved. SQLite integrity_check returned ok. The DSN was removed.

The test ended with FAIL on the second N. The operator did not see the
numeric fields. The screenshot shows Resistors with five columns.
Integer64 and CodeText exist only on Capacitors, as confirmed by the
database and the reopen trace. The earlier alpha.375 display check
stands. The alpha.376 post-commit display remains unconfirmed. Do not
record the complete diagnostic as a pass or infer a precision defect.

## Connection and encoding suite

Run on a test Windows system with Russian ANSI code page 1251 (as used in the
original OrCAD reproduction), 64-bit Python 3, and the installed CIS fork.
No pyodbc or administrator access is required for the automated tests. Use an
ASCII working directory such as `C:\333` and close OrCAD first. Disable ODBC
Driver Manager tracing before running this suite to avoid oversized logs.

    py -3-64 -X utf8 test_windows_odbc.py --expect-version 3.55.0

Optionally add `--expected-dll-sha256 <hash from build log>` to assert that the
registered DLL is the intended binary. The script also checks the actual
ODBC-reported DLL name and `SELECT sqlite_version()`.

For a focused retest of long-string retrieval on an otherwise unchanged DLL:

    py -3-64 -X utf8 test_windows_odbc.py --chunked-only --expect-version 3.55.0

This checks both CHAR and WCHAR chunks, byte-for-byte content, indicators,
terminators, buffer guards, truncation diagnostics, and final SQL_NO_DATA.
Diagnostic records are collected once per call, including with upstream drivers
that consume a diagnostic when it is read. The focused run does not replace a
full acceptance run on a different binary.

The test-harness regression tests can run on Linux without Windows ODBC:

    python3 -m unittest discover -s cis-fork/tests -p test_chunked_harness.py -v

The suite creates randomly named `CIS_TEST_*` User DSNs and a private temporary
SQLite database, verifies them, and removes the DSNs and database on normal
exit or Python exceptions. No existing DSN, production database, or system
registration is changed. If killed forcibly, remove only the remaining test
DSNs and their matching temporary directories. A failing test group or setup
error produces a nonzero exit status.

## Automated scope

- 40 connection-policy groups: SQLConnect A/W; SQLDriverConnect A/W with
  implicit, explicit-off, explicit-on OEMCP; four OEMCP/ForceOEMCP combinations
  with NoWCHAR=0 plus forced OEMCP with NoWCHAR=1. Verify effective CHAR and
  WCHAR bytes, SQL types, metadata, prepared searches, and replay of returned
  connection strings when the forced policy overrides OEMCP=0.
- Check ANSI SQL input, SQL_NTS parameters, NULL versus empty, non-ANSI Unicode
  in WCHAR buffers, binary values, chunked reads and truncation diagnostics.
- Check signed/unsigned 64-bit conversions (unsigned maximum stored as decimal
  text, not as a SQLite INTEGER), DOUBLE, ANSI/Unicode inserts, commit/rollback,
  and persisted bytes/values using Python's independent SQLite library.
- Report requested and effective ODBC read-only access mode. Upstream Werner
  reports read/write regardless of the requested mode; this is an observation,
  not a read-only guarantee. Do not use that attribute as a write barrier.

This suite targets connection and encoding behavior. Run the separate
[default type tests](DEFAULT-CTYPE-ACCEPTANCE.md) and [Unicode search
checks](ORCAD-UNICODE-ACCEPTANCE.md#live-capture-cis-251-on-alpha375)
for those features. The combined results do not establish full ODBC
or upstream SQLite conformance.

## Manual release gates

1. Confirm the GUI displays the SQLite runtime version; test an existing DB,
   invalid DB, and missing file, including Cancel without changing the saved
   DSN. Set/clear both encoding options, save, reopen and inspect registry
   strings. Confirm actual OrCAD behavior with OEMCP=1, then with ForceOEMCP=1
   and OEMCP=0. Use a disposable copy of a mapped CIS database.
2. In Capture CIS 25.1, create a fresh DBC for the installed fork, save and reopen,
   check column names and actual Cyrillic values including Ё/ё, exact-case
   filtering and searching, placement on a schematic and property transfer.
   Verify an ASCII part too. Test Unicode search on a separate read-only
   DSN. Capture the actual queries and record the product version.
3. Check installed driver registration, CLI version, and uninstallation on a
   test system after removing only its test DSNs. Confirm the database file and
   unrelated drivers/DSNs remain unchanged. Reinstall the tested installer and
   confirm a new DSN can connect. This RC installer does not support in-place
   upgrade. A 64-bit System DSN may also be tested with elevated ODBC admin if
   required; the automated tests use only User DSNs.
4. Keep the binary hashes and sanitized test report with the release records.
   Do not publish raw OrCAD traces or paths from actual component databases.


## Alpha.16 tabbed settings (Windows x64)

Alpha.16 on dffa670 passed Cancel, Description and Timeout. The second
step read Auto instead of Standard. Screenshots show Auto and NORMAL
but do not establish the final selections. Alpha.16.1 reduces both
dialogs to 272 by 168 dialog units and samples dimensions and selection
indexes during step 2. Check at 640 by 480 where available. The stored
Standard and FULL assertions remain mandatory.

Use a temporary User DSN and database with `test_windows_tabs.py` and the
candidate-specific guide. The test reuses the installed DLL hash check and
isolated fixture from the trace test. Check hover help, F1, keyboard tab order,
clipping at the workstation's scale and page changes with pending edits.
Verify Cancel, save from Diagnostics, reopen, and SQLDriverConnectW prompt
Cancel and OK. Compare registry snapshots and database bytes. Test database
remains a read-only schema probe. Record manual observations separately from
the log. For steps 4 and 5, if Windows shows Select Data Source, open
Machine Data Source, select the temporary CIS_TEST_ entry with description
Tabs16 and click OK. Perform Cancel or Main in the driver dialog.

### Alpha.16.1 targeted Windows acceptance passed on 2026-12-15

Local Win64 build `0.2.0-alpha.16.1.test.local.f7461aa` from
`f7461aaa8eddb18bc508aa728fd4134e58457eb7` matched the installed DLL
SHA-256 `c5196569ed5d82eac5688046c327697f91e034fcf9c8152924694a2cb7a29bf6`.
Both package and test manifests verified.

- Cancel preserved the profile. The editor reported 492 by 354 and
  selected Standard and FULL before saving. Both values persisted along
  with Tabs16, timeout 100000 and the extra marker. Reopen and Escape passed.
- SQLDriverConnectW returned 100 on Cancel and 0 with Main. The query
  returned 16042. Both profile comparisons and database integrity passed.
- The operator confirmed the visual checks. Screenshots show the same
  temporary DSN in the Windows picker and the three-tab driver prompt.
  The picker screenshot is 552 by 489 pixels. Actual operation at 640 by
  480 remains unverified.
- Test log SHA-256 `9503116f605121ba6a72a6740e2edd3cc12bc45328bcd8538f962d8e15fccb37`.

## Alpha.15 Tracefile

### Targeted Windows acceptance passed on 2026-12-15

Local Win64 build `0.2.0-alpha.15.test.local.fa523d0` used bundled SQLite
3.55.0 and source `fa523d060176d6adfe96aff5404006e05fca8f90`.
The installer and test logs both recorded installed DLL SHA-256
`a14c5a3da228ec4767333e5d5470bc08a4d6099816be2b82c9889b9b7316d760`,
matching the package manifest.

- Tracing was off by default. SQLConnect and SQLDriverConnect (ANSI
  and wide) passed with a manual DSN trace path, an ignored connection
  string override where applicable, and a reused connection handle.
  Queries succeeded with an inaccessible destination.
- Cancel preserved the DSN profile. Saving the path produced a trace of
  the synthetic query. Clearing the path stopped writes on reconnect.
  The temporary database matched its baseline and the test reported
  `PASS alpha.15`.
- The operator confirmed the visual checks. Message text, the displayed
  path on reopen and the copied summary are supported by that observation.

Evidence from `tests/alpha15-fa523d0/logs/` on the acceptance share:

- `install-20261215-141453-653.log`, SHA-256
  `7205196ec4dd01f6b035c659ccf2fdabbb6fe18ad28983ebcf93a07871630eda`.
- `trace-20261215T111518.100889Z.log`, SHA-256
  `518c9986c1f9b4bec016a4b1bc8481a7aa53e5ce73070bf8c159f22ddd6d81de`.

### Test procedure

Run `py -3-64 test_windows_trace.py` from the candidate test directory
with `test_windows_odbc.py` alongside it and the matching manifest under
`packs/<candidate>/SHA256SUMS`. The script logs to `logs/`, creates a
temporary database and User DSN, and checks SQLConnect and SQLDriverConnect
(A/W), ignored connection-string overrides, manual paths, handle reuse,
and successful queries with an inaccessible trace target.

1. In the first Configure window, check a directory as the trace target.
   Expect an append error. Cancel and verify the original profile.
2. Choose `probe.log` in the script-created `probe` directory. Check for
   append access, copy diagnostics and inspect the three lines for build,
   SQLite version and trace state only. Save with OK.
3. Verify the saved path on reopen, clear it, check for the off message
   and click OK. Require `PASS alpha.15` and an unchanged database.

## Alpha.14 DSN dialog

### Targeted Windows acceptance passed on 2026-12-15

[Win64 run 49512172811, attempt 1](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/49512172811)
built source `a3a4f82b6bb0d238cd70357c7a8afa9a272bb19e`. The installed DLL
matched SHA-256 `bc559918e3ebd562cab1955b2fdc3be7a8e17933d2921a11a40c2c08d1704830`.

- The installer initially returned code 2. The second invocation installed
  the verified DLL. Headless ConfigDSN passed.
- DRIVERCONNECT Cancel returned SQL_NO_DATA and preserved the DSN profile.
  The first Main catalog attempt returned SQL_NO_DATA. The repeat connected
  with CatalogMode=Main and preserved the DSN profile.
- The fixture hashes matched the preparation baseline and missing.db
  was absent. The operator reported that the visual checks matched the
  guide. The logs lack paired snapshots from the same CONFIGDSN Cancel
  or unsaved-path scenario.
- The first legacy run stopped when CatalogMode was absent, before it
  could read Timeout. The focused rerun prepared a profile with
  Timeout=100000 and CatalogMode absent. The operator saw 100000 in
  Configure, changed it to 1200, and saved. The follow-up log records
  `PASS legacy-check`: Timeout=1200, CatalogMode=Auto, the extra registry
  value kept, and Description and OEMCP still absent.
- The rerun log is `legacy-check-20261215T105741.227841Z.log`, SHA-256
  `00e6e7a192fb168e7a044d814bc9e2a6b1da760df2035bb570ea61f4d220fc45`.
  It matches the exact CI DLL above.

This closes the scoped alpha.14 DSN acceptance using the operator's manual
observations and the recorded checks. Application and release acceptance
remain separate.

### Test procedure

Run these checks on Windows x64 with the matching test installer and a
disposable synthetic SQLite database. Use a unique User DSN and verify
the installed DLL and displayed package version against the CI manifest.

1. In the 64-bit ODBC Administrator create a DSN. Confirm the three
   groups are visible and that Catalog mode starts at Standard. Save
   a description, reopen and compare the text and profile value. Repeat
   with Cyrillic text on a Windows CP1251 profile. Check a 255-character
   value and a longer value within the setup buffer. Clear the field,
   save, and verify that it reopens empty.
2. For an existing test DSN, take a registry snapshot. Change Description
   and other values, cancel with Escape, and compare the full snapshot.
   Save an unrelated edit and verify the existing description is kept.
   Repeat with Description absent and verify that it stays absent.
   Test a legacy DSN with CatalogMode absent and ensure Auto is selected.
   Check that manually configured keys outside the dialog survive a save
   under the same DSN name. A missing OEMCP value also stays missing
   until its checkbox is edited.
3. With headless ConfigDSN, add with DESC, configure with Description,
   configure with Description omitted, configure with an explicit empty
   Description, and remove the test DSN. Compare the registry after each
   step. Both input aliases write the same Description profile value.
4. Open the SQLDriverConnect prompt for the test DSN. Change a connection
   option, connect, confirm the returned connection string reflects the
   selection and compare the DSN registry snapshot. Repeat with Cancel.
   The connection prompt has no Description or registered-policy controls.
5. Use Test database with valid, missing and corrupt files. Then probe
   a valid unsaved path and cancel. Check the DSN snapshot and verify
   that the probe did not create the missing database. The SQLite
   runtime and copyable CIS build version should be visible.
6. At 100% and 150% scaling, verify labels, focus order, access keys,
   Browse, the combo boxes, and both dialogs' OK and Cancel buttons.
   Report results for all six groups and include screenshots of layout
   issues if any.

The interactive save only writes Description when edited, explicitly supplied
to setup, or carried to a renamed DSN with a nonempty description. A write
failure keeps the setup dialog open or returns failure to a headless caller.
Installer profile writes can partially succeed.

References for [ConfigDSN](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/configdsn-function),
[SQLWriteDSNToIni](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlwritedsntoini-function)
and [EM_GETMODIFY](https://learn.microsoft.com/en-us/windows/win32/controls/em-getmodify).

## Alpha.17 ReadOnly (Windows x64, passed)

Run test_windows_readonly.py with the matching local installer and test
dependencies. The harness verifies the installed DLL and owns one temporary
User DSN. On General, enable Open read-only and save, clear and cancel,
then clear and save. Leave Do not create database checked throughout.
Verify SQLConnect and SQLDriverConnect A/W, conflicting requests, main
write refusal, TEMP writes, an existing attached file, reconnect, URI
modes, absent files, WAL and unchanged fixture contents. Keep the log
even on failure. A passing run ends with PASS alpha.17.

On 2026-12-15 the installation and readonly logs for da3c18a matched DLL
03a9d11a541128f375abd0a5fce86ffceeea21dc1765d650805e89a36f9e59b0.
PASS alpha.17 including TEMP, SQLITE_READONLY on main and side, 01S02
when requesting write access, URI, missing files, reconnect and WAL.

## Alpha.18 DSN presets (Windows x64, logged checks passed)

On 2026-12-15, the local build 0.2.0-alpha.18.test.local.16ed1d1 from
16ed1d1175408fc51a95311bbf63c7bbe9b2ba16 passed the Windows x64 logged
checks. The installer and both test logs identify the installed DLL as
SHA-256 6d3951a139f51982bf09733029d97cbb12c589e0e6c9d651f6a9f5bf5ae3b42e.

- All six preset test steps passed. The saved DSN values matched OrCAD
  CIS, Legacy ANSI, and Standard Unicode. Manual ForceOEMCP and catalog
  edits persisted, and independent settings kept their expected values.
- The journal-mode steps saved WAL and verified the effective mode on
  connection. Clearing the DSN request left the database in WAL.
- The ReadOnly regression passed on the alpha.18 DLL. The reused harness
  reports PASS alpha.17. It covered SQLConnect A/W, stored access policy,
  main and attached database write refusal, TEMP writes, URI modes,
  reconnect and WAL.
- Custom selection on reopen and after a manual edit, intermediate
  confirmation states, and tooltip text are visual checks. The logs
  record the final saved values. No screenshots accompanied this run.

Evidence in the shared tests/alpha18-16ed1d1/logs directory:

| Log | SHA-256 |
| --- | --- |
| install-20261215-161410-771.log | 02f3e8f43f5a816bcca3d67222c16a3ffdaf0ab59c8753ff5ab670d82ea658c1 |
| presets-20261215T131909.487815Z.log | 994efc5c060214b896f1a9b6127ddc5f44e68a75c2cf29c074ce10a3bd4ddd6c |
| readonly-20261215T132333.245155Z.log | 19ffa214ef31adc718a71fee0a08fd420dcb8f5a31af546dca8e9fa424a167dc |

### Test procedure

Use test_windows_presets.py on a disposable DSN. Check preview rejection,
each preset, manual edits, Custom on reopen, unaffected options, journal
confirmation and effective WAL. Run test_windows_readonly.py again.

## Alpha.18 Unicode search audit (Windows x64, 2026-12-15)

Both suites verified the installed 16ed1d1 DLL against SHA-256
6d3951a139f51982bf09733029d97cbb12c589e0e6c9d651f6a9f5bf5ae3b42e.
Explicit Unicode functions and collation passed 4/4. Preview passed 6/6
including OFF/ON/OFF across SQLConnect and SQLDriverConnect A/W, bound
parameters, metadata, read-only behavior, incompatible AttachAs and
expression index refusal. OrCAD application filtering is a separate test.

Log unicode-20261215T133725.792964Z.log SHA-256
ba4b13d624bb0c45df6a15a703e687082a7c6762c9371ecf51a1461be07cae36.

## Alpha.19 SQLCancel (Windows x64, passed)

Run test_windows_cancel.py alongside test_windows_odbc.py and
test_windows_trace.py using the matching installer and manifest. Expect
an unaffected neighboring query, HY008 on direct and prepared execution,
busy wait and StepAPI fetch, successful reuse and unchanged fixture bytes.
The test creates a disposable User DSN. Collect logs/cancel-*.log.

On 2026-12-15 the local alpha.19 build from
43dd72c3cac3ebdef5de5a31dc798fda6ddebe11 passed the Windows x64 test.
The installed DLL matched SHA-256
3125c05e9fd84a64dfca7a800e68e26eb725211e9e25a76ac1f5e4bbc767e220.
The neighboring statement completed after cancellation of an idle
statement. Direct ANSI, prepared execution, busy wait and StepAPI fetch
returned HY008. Reuse passed and the test reported PASS alpha.19.

The install log install-20261215-191823-400.log has SHA-256
bf496c00a280dd14f6dadc8bd3bec3b804ad3c743a39db2f51a6298a3023c848.
The test log cancel-20261215T161844.258315Z.log has SHA-256
49e91c7d376a3f28ac74e0ff46bbc0ac3d95e1979bb99d8a1c11b03d31bafd94.

## Alpha.20 statement timeout (Windows x64, passed)

Local b6d705dcac904408d849774fdcffb9b3c5016542 passed with installed DLL
99796bef7c6c2b3b62fc1c167a3fd47fec89404a440be994a24d9ccf38fb4c78.
Direct, prepared, blocked and StepAPI calls reported HYT00 in 0.999 to
1.008 seconds. Lock-first and lock-only waits lasted 1.507 and 1.501 s
(HY000, native 5). The alpha.19 cancellation regression on the same DLL
passed all four HY008 paths, neighboring execution and reuse.

Log SHA-256 values

8cd30311f71d1d9fd08ce5e001e1fc8faae2428d49d31092a4f064f2f8130b86  cancel-20261215T163217.527018Z.log
c92e4cc78f188fd98d94eea54794d77caa9ba70b9cc69e28d35a498db64fc375  install-20261215-193106-643.log
bf67ed12863e3b731323093ebfa5da38e23c3e0d37fab95f9a0fd8f0d9830903  timeout-20261215T163154.884015Z.log

## Alpha.21 DSN query timeout (Windows x64, passed)

Local 7f8ecc3bb15f4245da1765a61bea6b43458aba06 passed with installed DLL
9e41b11f0c340b1310108d3d089de521c73833be5552727efb52cb7c43d1903e.
GUI save/cancel persistence, A/W overrides, isolation, interrupted write,
reuse, rollback and StepAPI passed. HYT00 occurred in 0.999 to 1.011 s.
Lock waits lasted 1.514 and 1.503 s (HY000, native 5). The cancellation
regression passed all four HY008 paths and independent execution.
The logs do not assess visual layout or F1 help.

Log SHA-256 values

6922cd192364ba974a0e35e1eb4872c6d3bf43edbbd0f313167945d2a1338db5  cancel-20261215T164501.503763Z.log
2d8c75242c917f16785fe7fa312f1dfb25eadae9df9c30f9a60370c043a8d081  install-20261215-194221-296.log
aa1033990228ab0df38c8130e2816d8fa2bd8d7da5e94c32337a59c990c7fd5c  timeout-20261215T164255.105004Z.log

## Alpha.22 parameter arrays (Windows x64, passed)

Local a91c4221266235fb95a4f59fa301d8e104b1fb33 passed with installed DLL
cf2c62002541b09c54cfada2d2a9ea2e688ee10628394bf9b7e6043773f9a0ae.
Both binding layouts returned statuses [0,7,0], [0,5,7], [7,7,7] and
[7,7,0]. The deliberate duplicate stopped at set 2 (HY000, native 19).
Contents, reuse, rollback, cumulative count mode and all timeout and
cancellation regressions passed.

Log SHA-256 values

28c05e71258970fe81b7579aacb811138833badd9559c3775a049c20d4a8528e  arrays-20261215T165437.998499Z.log
0c751e43a971a9c8242c20495efb898f11a0ebc67cb2c81f3d255bacc0d8e299  cancel-20261215T165512.173147Z.log
1e02c9006fa04f99aa75b0c382b6abd2e029414cb698fac604eea2691c06117f  install-20261215-195419-527.log
9f953fdfb80b3490f1267ee899c97eed2514b5d7c53dbc772b8824ed13de71f4  timeout-20261215T165455.523298Z.log

## Alpha.23 parameter binding offsets (Windows x64, passed)

Local 598038ada86a3db10fc913fff306351a6ed1304a passed with installed DLL
9636674073c177cc5abaee6e9fcf17600fe64ac151a8c22658869bfa596ccc3a.
Column-wise results were 5,NULL and 9,10. Row-wise results were 3,NULL
and 5,6. Both zero and cleared offsets returned 1,2 in both layouts.
The alpha.22 status, reuse and rollback regressions also passed.

Log SHA-256 values

4678766b832865cf485503ae0ef57a53399a1bbfcade1b8fdbd70e4c810979bc  arrays-20261215T170314.883738Z.log
a716460fc1d8d44f989133aad00ffbdae711d9106cc104294df5a349b4647334  install-20261215-200300-095.log

## Alpha.24 deferred parameter arrays (Windows x64, passed)

Local 9c1a5874856d8b9eca6f39da72ecdb2eb2daafb3 passed with installed DLL
f70bc9eda76dc2c00b16200410161ddcbe30933d2cbf6f98b45ab0447c617664.
For each binding layout the driver requested sets 1 and 3, stopped at
the expected duplicate on set 2 (native 19), then requested set 3 in
mixed reuse. Token, exact values, offsets and both rollbacks passed.

Log SHA-256 values

aa8b105b06858da1b5f8904ac2ec5354bee0cb590113c615ae2cd7aa63e446fc  arrays-20261215T171050.831085Z.log
5eb7af526dc999d9cdb68f66524d1fa9fd2770987211cae50941c76593753305  install-20261215-201038-317.log

## Alpha.25 binary SQLPutData (Windows x64, passed)

Local af1cd87f300280b8f9af36c3680d245bb1bf0662 passed with installed DLL
2d8b957916508f5c13817906f2995746772a983e3e5d08bc064dd46dd186bbf5.
Unknown length, empty BLOB, NULL, reuse and known length passed.
Both array layouts passed offsets, deferred requests and rollback.

Log SHA-256 values

11a5723dad7729bbc382d0a02b931608a6b045927a52ca4352ddeeb720794b4e  arrays-20261215T171740.803269Z.log
7c748d639e15e4e20b1c4b7213064a52a3e493aaeed61186d33f2875584d6922  install-20261215-201718-353.log

## Alpha.26 binary length mismatch (Windows x64, passed)

Local a86521b911bab3de3ae5550b6589f36748c800ac passed with installed DLL
9cf7f0535892701b4984a0d41df9fec289da1f72e68941f221d7e2111f2d584b.
The 4, 5, 6 and 5 byte sequence returned 22026, success, 22001 and
success with 0, 1, 1 and 2 rows. Both consecutive binary values,
variable lengths, offsets, deferred arrays and rollbacks passed.

Log SHA-256 values

cd17aca316d0c0570af690b1a3f382e940573a3efcd019a0968272a9eadf5294  arrays-20261215T172606.801198Z.log
6dfcaf4b7e125933fe717a207d46ed529067cd7a245407bdc0b4b907f40f536d  install-20261215-202549-923.log

## Alpha.27 variable text input (Windows x64, passed)

Local 83189aa87f087e7ce5d756d02d8afe1a737e521e passed with installed DLL
3ea442a878452889ad6d1a6c5883abc353fb7fd5e7bb12aca1f1a3a4bb1ac89b.
Both encodings passed split characters, empty, NULL, repeated SQL_NTS
and reuse. Binary lengths, consecutive sets, offsets, deferred arrays
and rollback passed in the same run.

Log SHA-256 values

384ef2bcdbaa9c9ff154d5245f86cc2d7cefd50b41bc18696d5f8a05c818dedf  arrays-20261215T173301.570072Z.log
58fd96f3f72e393217e0074873cad371624fd736d75ab10c391c71dbbc342ffc  install-20261215-203233-883.log

## Alpha.28 declared text length (Windows x64, passed)

Local b019fc963fd02e806bc621aa5257b8a18883beaa passed with installed DLL
624097c454f0b043966eac4aa1058109f94777334a87705b948d6de10b8a88f6.
Both UTF-8 and UTF-16LE returned 22026, success, 22001 and success
with 0, 1, 1 and 2 stored rows. Alpha.27 regressions passed.

Log SHA-256 values

9483be1d96692b6f15a9d9f5de754f0ecaac16fd5363fa089915f047a1de1961  arrays-20261215T174159.517777Z.log
c796197328a0044acf9f83a5f3461dcae00025566e3dea2daf8bf096c32fd54e  install-20261215-204147-475.log

## Alpha.29 embedded NUL input (Windows x64, passed)

Local 2ea08db3177d00a57b393f11b0bdd50ea75a5453 passed with installed DLL
5c3c3c667bf64a4c03af160e90b0aaf7a6cd45a5d5dc2ab6b05ec51c1ffd83c0.
Variable, sized and SQL_NTS cases passed for both encodings, including
the alpha.28 regression suite.

Log SHA-256 values

e328eb6f38b9e8794d98ec8e7e340722f1dd47ad9620faa42f5593282b708c95  arrays-20261215T175629.920033Z.log
3da573935532d118ab1f03fe6db1eb059ddcc6b7dd9c7b791ee417bef7adbe1a  install-20261215-205618-527.log

## Alpha.30 embedded NUL retrieval (Windows x64, passed)

Local 1fca54eedc3865f10e99abdb857366009f9721dc passed with installed DLL
7b4ecdab97c3f3aea5b7da6d348b1c64520599f513d4351f417229ca4e9db5ba.
All eight combinations of StepAPI, OEMCP and CHAR/WCHAR passed 64 rows
each. The alpha.29 regression suite passed on the same DLL.

Log SHA-256 values

b7382be741ee4c67ba19c6929084cc9387440211a20ba90effff9bd8169d8d37  arrays-20261215T180758.633283Z.log
b462657213ce1a983ee5c891df3d57c2b33f721c13d3e0d3af843193a815ceda  install-20261215-210747-880.log

## Alpha.31 directly bound text (Windows x64, passed)

Local fd54f8d0e7c5b22c0b5509a4a89a1abdad633d55 passed with installed DLL
11a942edd9319b44e57c06020bacaf34cd2abaf73b22ce805c140f1be7c9ce46.
All four bound text groups passed five executions each. Eight embedded
read groups passed 64 rows each. Previous parameter regressions passed.

Log SHA-256 values

09653d0dfe693c48d5f996a63280c8c33e1373e947f6cd4c1c75861bb94f587f  arrays-20261215T181317.898790Z.log
7445f8b8c77927852915ae313b0cc1c0b953531bab39a1427e0c75051abf1691  install-20261215-211305-759.log

## Alpha.32 odd WCHAR buffer lengths (Windows x64, passed)

Local 11c96375d9e54e1824a23ca677abdb3ac697b446 passed with installed DLL
201e21bbb44830948253e2047be53638586f292c5157947dba0792aff5f8208b.
Both StepAPI settings passed 64 rows with odd buffer lengths and the
alpha.31 regression suite passed.

Log SHA-256 values

014d2062b4e2e735511a8d044ed32568fdd77efa9c4bb8b958592afc5f70efa0  arrays-20261215T181842.889694Z.log
785f625018fc23b7b2ca2eb50c160e3695f848e5db39d0c4937acef945eeafdf  install-20261215-211831-952.log

## Next acceptance block

Audit rowsets, positioned and bulk operations, transaction handling and
advertised capabilities together. Test supported operations against actual
results and explicit diagnostics for unsupported operations. Include both
row-wise and column-wise bindings, status arrays, offsets, partial rowsets,
rollback, and StepAPI where applicable. Descriptor APIs are currently stubs
in the driver and need separate capability and Driver Manager investigation.

## Alpha.33 rowset and capability checks (Windows x64, passed)

Local 123fccb7ca9f7f3c83c40da3eea777c23dd09368 passed with installed DLL
66ef30f42c361ffe40e233ab03f0ac587716e865fd03d41bf42d1ded30e0fd3d.
SQLSetScrollOptions capability, row-wise and column-wise rowsets, partial
sets, positions and the alpha.32 regressions passed.

Log SHA-256 values

902b200aa9122029ee9e28588d12e6bda2d60bb19cd442ad56673d21bd257a79  install-20261215-213415-490.log
93e77441cc8289415f2b45a01ab48aaf1f338dfc73daf5184ebf629c2af053a2  arrays-20261215T183428.316265Z.log

A later reinstall attempt failed its checksum check before launching the
installer because the copied PowerShell script had an empty expected EXE
hash. The package hashes were unchanged. The verified script and its
checksum file were restored, and the previous copies retained in
logs/pre-repair. Failed log SHA-256
e89384504195e20589bbe6be570d21ecefd6f0ad6b186d864b4d2cbc2a5fb5b8
install-20261215-215223-078.log.

## Alpha.34 positioned and bulk operations (Windows x64, passed)

Run test_windows_arrays.py against the alpha.34 DLL. Check all four bulk
operations, positioned changes, row-wise and column-wise binding, partial
rowsets, error statuses and rollback, Unicode, BLOB, NULL, ReadOnly,
composite keys and WITHOUT ROWID, plus the previous regression suite.

Windows acceptance ran local 52e75f4acc13e2d0ca97b333e0f2531587a15f6e
with installed DLL a2efae029734db1767fa833e35d2251ec9d62e69c6f1fc8848529d3c7a96010f.
Both binding layouts, all four bulk operations, positioned changes,
partial errors and rollback, ReadOnly, composite keys and WITHOUT ROWID
passed along with prior regressions. Expected diagnostic messages
included HY090, HY107, HY111, HYC00 and 25006.

Log SHA-256 values

97df0795905560152063670027b8a51dabdfb4c9daf91a89581e515b99020c8a  arrays-20261215T191702.787660Z.log
cb0814741d0a8195be8037bb16da2b24416bb987863a315ed4acee42ccf065d2  install-20261215-221651-336.log

## Descriptor investigation (Windows x64, completed)

Run test_windows_descriptors.py against the installed alpha.34 DLL.
This is an observational diagnostic, not a descriptor conformance test.
Each potentially failing call runs in its own child process while the
parent retains ownership of the disposable DSN and database. Record all
return codes, diagnostics and abnormal child exits before choosing an
implementation and compatibility strategy.

All six alpha.34 workers exited normally. Five descriptor functions
reported unsupported. Explicit allocation failed without diagnostics.
All four automatic handles returned IM001 on SQL_DESC_COUNT through
the Windows Driver Manager.

17c7d210992e63135777ee7d6012082e92d4cc3e0e5374a0c3fc21132d60858c  descriptors-20261215T192151.984715Z.log

## Alpha.35 descriptor bindings (Windows x64, passed)

Run test_windows_arrays.py for capability flags, all four automatic
handles, result metadata, explicit allocation, copying, binding changes,
invalid length diagnostics, restoration and both lifetime orders.
Require the existing array and bulk regressions on the same DLL.

Local b643722922f1853ef5b01458ec12a6e5d3b36017 passed with installed DLL
d461aacdf26c7497961f79a86620e5d75ce1673467810e98cddc2f2889fa4fa1.
Descriptor metadata, copy, bindings, lifetime and both layouts of the
bulk and parameter regression suite passed including ReadOnly.

ce7fb45ca27de5db13d7c0e65f444a9d01c5bc2fa65a2a214cba2360fea5526d  arrays-20261215T193846.832331Z.log
5b1dc3ae7b2383dd54892d6fa037b3223d6d46ca386b48ca844002dc88ff83c1  install-20261215-223833-672.log

## Alpha.36 legacy arrays and scrolling (Windows x64, passed)

Run test_windows_arrays.py. Check SQLParamOptions execution and processed
count, SQLSetScrollOptions, independent ARD size, full and partial
SQLExtendedFetch including status and bounds, read-only positioned
delete rejection and unchanged contents, then the alpha.35 regressions.

Local 6226c0f38e24d37e806d59e6179b9bb6fab9a3f0 passed with installed DLL
6122deb9672b0dc679b1b8ff0cd1fa14ce80cf8a5b87d4fee8324ad84357cbd4.
Both legacy APIs, descriptor, parameter and bulk regressions passed.

f694cfe60bc4bf25a211b3df893fbfce8e59d9daec1dd33a2ec2ffb4e909bcf6  arrays-20261215T194719.330643Z.log
90b51ba7426300d960acb47a5eafff0a34da0f41fa3bc335f2ab4ad143f9daa8  install-20261215-224643-368.log

## Alpha.37 browse connections and metadata (Windows x64, passed)

Run test_windows_arrays.py. Verify the browse prompt, cancellation,
completion and DSN connection, cursor name round trip and truncation,
origin fields, empty column grants, bookmark record zero and timestamp
subtype. Require the alpha.36 regressions on the same DLL.

Local ba2844b43e9ca6da3703455d211dc763a7b2623b passed with installed DLL
b204dd9310130337855419785a194e16cfa92b028eeadd206c798fa5852c3f2e.

8a0d5ea43ddad1db194097826330e266709621f13831d647a059ebebe399e802  arrays-20261215T195802.809298Z.log
1f5ffc84edebf8ef4fa1df77b0e2739cd917543b4ef597416bf21c971bc11dc1  install-20261215-225750-630.log

## Alpha.38 separate descriptor buffers (Windows x64, passed)

Run test_windows_arrays.py. Require separate ARD and APD pointers, descriptor
copy, both binding layouts with offsets, NULL, empty and nonempty values,
and the alpha.37 regressions on the same DLL.

Local ffa9fa7b14cc61dda2b7ad292234161accd06d8f passed with installed DLL
0dade0f663669e4cae0ecdd5979f3d8fa1d3be16fcd7ebec910712f4539568b6.

9ebc533229576aae7a790249124af00f4b86de5922d9fc1ebd2f4f0c26a8e9ad  arrays-20261215T200643.361548Z.log
f598aaffc0e8ecbc2049623125aa6bc5d1e14ddfde4fcb48ad04a825fefa65f3  install-20261215-230631-835.log

## Alpha.39 shared application descriptors (Windows x64, failed)

Run test_windows_arrays.py with two statements on one connection.
Require shared ARD and APD edits, row array resizing, restoration of
automatic bindings and fetch position, survival of statement release,
HY010 during deferred transfer, and all alpha.38 regressions.

Local 6319902115d3edcafb6ab2766bee4f60dd50e231 installed DLL
171b627c8d97c053cac7703316b2c8cc913adb1277bf45562abd57ee7750f4db.
SQLFetch raised an access violation at test_windows_arrays.py:833 after
freeing the shared ARD. Disconnect and temporary file cleanup also failed.
The failing module was not identified by the Python traceback.

417004ed5ccc9068405a5cc02c20183f274ec94a35a06ccff77a65a3d4978f35  arrays-20261215T201525.774521Z.log
a99e23e7e933db905c5f36d114a80901715d0d297b34ea1cd19a3a235f173092  install-20261215-231512-748.log

## Alpha.40 shared descriptor release and header copy (Windows x64, failed)

Run test_windows_arrays.py. Require implicit release directly via the DLL,
explicit detach via the Driver Manager, application header copy, the
remaining regressions and implicit release via the Driver Manager in an
isolated process. Both statements must fetch their third row into the
original buffers. Preserve arrays and implicit-dm logs even on failure.

Alpha.40 failed on Windows with verified DLL
4f109e8c322026f373a2d5ab53f890285c1ec5d52b99ea77c014702e115ccc0e.
Direct implicit release, explicit DM detach, header copy and the remaining
main suite passed. In the isolated DM process, SQLGetStmtAttr for row
array size on statement zero failed before SQLFetch after implicit free.
The traceback does not identify the faulting module. Run --release-matrix
against the same DLL for both, first-only and second-only detach. This
focused comparison does not replace the default acceptance run.

4ce876ffe95542cdca34799663b1202bb8d41163ca6ff472c507ee861208d5aa  arrays-20261215T202335.670893Z.log
65ec4fdbe127b5d89aeabd89b11fcc236e547986a11fd5f911eca78540459cbc  implicit-dm-20261215T202335.935471Z.log
cb970f34fd4ae80f51ba2d8b7bb4b9ae327e80ce9454d6594c0557ef08248200  install-20261215-232324-400.log

### Alpha.40 focused release matrix (passed, full acceptance still failed)

On the same verified DLL, release-check.py from 4db0ecc reported exit 0
for both, first-only and second-only explicit detach. Both statements
restored their row array size and fetched the expected third row each time.
Implicit release with two associations remains an open Windows issue.

677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T203021.117975Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T203021.290274Z.log
7d4d2cf48584661dd27403f3102dfbc7cf5f9d7a3799059f8ac7ebed78a2bca6  release-matrix-20261215T203020.962103Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T203021.458699Z.log

## Alpha.41 metadata and bookmark bindings (Windows x64, explicit detach passed)

Run test_windows_arrays.py --explicit-detach for IRD and IPD fields,
agreement with SQLColAttribute, 64-bit bookmark binding and copying,
the main regressions and all three explicit release cases. This mode
does not run the unresolved implicit DM release with two associations.
The default invocation retains that test and its failure gate.

Local 15af30251bdcc862f7285e1bbc39d1fce68defb5 passed with installed DLL
78ad68acd03e6895110546ca1cf581d720dc06d9794d79134991a0247e9d99c3.
Both metadata and bookmark tests passed. All three release cases returned
zero. The implicit two-association Driver Manager case was not run.

a2ccc0ec86f149b0705e1dacc9a52f6d9145457f230de7526ec24d9370f746b0  arrays-20261215T203952.723015Z.log
e6b0fa0fcbaca8a52f8d2b4e5430e8b8fd4ec995558f3000fa0c69e3f2708b0a  check-20261215-233952-387.log
3e45d68854febe0e664fd05c23cd448e8b62f458160f36f1bc8e7efb888f9a74  install-20261215-233922-374.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T203953.012273Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T203953.182924Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T203953.354493Z.log

## Alpha.42 mixed application descriptors (Windows x64, passed with explicit detach)

Run test_windows_arrays.py --explicit-detach. Require two successful
mixed ARD/APD copies in opposite attachment orders with row-wise and
column-wise buffers. Verify that a partial final batch inserts exactly
one row and preserves NULL and empty text. Require HY010 on a competing
fetch during deferred input and successful resumption at the first row.
Keep the alpha.41 regression suite and three explicit release cases.

Verified aeaaea783773489ac544140a960234b624b4face, installed DLL
3361262187afc7f34de71438eec23efc12766399410565a12ca80f28735edc99.
Both mixed layouts and deferred guard/resume passed. All three explicit
release cases exited zero. Implicit two-statement release remains open.

1fc67740b336c3b580f2d4d9becaf16f4d08ce4452f4dee490cc0251db0646cb  arrays-20261215T204902.031974Z.log
998446da6a55e5d11592ad546a8877bb6c45bb8bd82f261573f1e4b788d85055  check-20261215-234901-676.log
de957f61958f7fcb5e9781231d992e85294ff5709519c649de50c64c98ab7c85  install-20261215-234847-149.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T204902.321434Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T204902.503229Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T204902.681138Z.log

## Alpha.43 static scrolling (Windows x64, passed with explicit detach)

Run test_windows_arrays.py --explicit-detach. Require PASS static scroll,
including relative moves after SQLSetPos, 01S06, partial rowsets, SQLLEN
extremes and changing the array size. Keep all alpha.42 checks.

Verified 6f910a258b1c142cb5a42132f8f890d45fff0043, installed DLL
7615d7c0865acbc048bbec878fd8ae5a77485b25c37d615809782cd75be49a56.
Static scrolling passed. All three explicit release cases exited zero.
Implicit two-statement release remains open.

6f7c9e8b8d2d8a43e3b036e744d647c9865d257f1bd796d36243e19334bdb64f  arrays-20261215T205608.863692Z.log
4d957453f60cef33e802e1c99882d34a36b5b77780b7ad80815000a053a1b415  check-20261215-235608-509.log
2df341365339217d822db3fb8c6e3167e7c5e9dac30beb56e48913ad72bafb73  install-20261215-235555-851.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T205609.145450Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T205609.320442Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T205609.495546Z.log

## Alpha.44 positioned SQL (Windows x64, passed on retest with explicit detach)

Run test_windows_arrays.py --explicit-detach. Require PASS WHERE CURRENT OF
and PASS quoted identifiers. Check prepared reuse, partial batch, 64-bit
key in column two, invalid position, wrong table and TEMP shadowing.
Keep the alpha.43 suite and all three explicit detach cases.

First Windows run on ada6c67, arrays-20261215T212050.859007Z.log:
both positioned SQL cases and ReadOnly passed. The final byte comparison
failed before the release matrix because the shadow fixture committed
main.shadow44. Reproduced locally. Retest the same DLL with the fixture
rolled back, preserving the final file comparison and release matrix.

Retest 78e92af on ada6c67 passed with installed DLL
862d794fe7b0eaefcfdea61bff6b340de57e478fbfb7b807e3cf382e8a4c8d78.
Both positioned checks and the final byte comparison passed. All three
explicit release cases exited zero. Implicit dual release remains open.

2aaab22a551f17f4c6b2d6a87550d9ff9afec20198c8ce08ff7b8b1eda9ee1b6  arrays-20261215T212524.053108Z.log
da74320d9bdd7763b72fb7e168e19fb18c8ec78b7f1fee121b87085468e7506f  check-20261216-002523-729.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T212524.330392Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T212524.505399Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T212524.682391Z.log

## Alpha.45 composite positioned SQL (Windows x64, passed with explicit detach)

Run test_windows_arrays.py --explicit-detach. Require PASS composite
CURRENT OF on a filtered WITHOUT ROWID table, preservation of adjacent
keys and rejection of incomplete keys and key changes. Keep the final
byte comparison and all three explicit release cases.

Verified b79ebe1638d53db7e6dd60932804c2f19b4d6afe, installed DLL
70c837c30c07f3f80296b869c6813d7d4e6b11db76bffeb7c29f0d432e662133.
Composite keys and final byte comparison passed. All three explicit
release cases exited zero. Implicit dual release remains open.

aa08d3109ab1336f353021b01fb77ffad2394ebc51d9b4955c97a08dc8eba829  arrays-20261215T213851.756571Z.log
9985d0df9d1ad34871c99bed67780f3e5a8c3a8690426d5656c08f21d9109b17  check-20261216-003851-397.log
f49e495b16968ba7b919f0a6c61e1864f2295eb61b736933d101d635cd578370  install-20261216-003836-958.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T213852.051923Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T213852.239645Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T213852.417393Z.log

## Alpha.46 typed static keys (Windows x64, passed with explicit detach)

Run test_windows_arrays.py --explicit-detach. Require PASS typed keys
for adjacent doubles, empty and zero-containing binary keys, preservation
of empty text and two NULL-key rejections. Keep the alpha.45 regression
suite, byte comparison and three explicit release cases.

Verified 230f28cd18500cdeb8bd42f5657c71285b6649b7, installed DLL
c36e4cface953b0be8d4a706a6d36c5daee058e2c0ea4f3cdc790bbcfb1e617a.
Typed keys and final byte comparison passed. All three explicit release
cases exited zero. Implicit dual release remains open.

0f119ce8dbea141c59708dd521856a4c621cc8ec45ffa91f1b602f6fc17375e5  arrays-20261215T214533.125293Z.log
302c73da2351060a514a578e253fe404639202391dbb1be482df556acf2c2a0b  check-20261216-004532-791.log
b2df9216775ce42ba3846a10c0ff050420feaf4c9e6e23e9784bd08bc3912ede  install-20261216-004518-860.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T214533.408539Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T214533.590627Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T214533.770016Z.log

## Alpha.47 multi-column positioned UPDATE (Windows x64, passed with explicit detach)

Run test_windows_arrays.py --explicit-detach. Require PASS multi-column
CURRENT OF and PASS positioned REAL and BLOB literals. Check parameter
count and order, reuse, quoted commas, invalid later assignments and
CHECK failure without partial changes. Keep the alpha.46 regressions,
byte comparison and three explicit release cases.

Verified b82459291cab3230bed9ed6adc01ff1272c1cb6a, installed DLL
a950e3fafdcad44a40b8b1065477ffaa79a448a47fe6f530d1a30315a2162296.
Multi-column updates, typed literals and byte comparison passed.
All three explicit release cases exited zero. Implicit dual release remains open.

c7edf8a00a3b10eac80a151b0cb85a870cf6fae96ec485670ee217805bd605fe  arrays-20261215T215117.631096Z.log
02fb6b6057d690584ba579481e8c26a6d677bc4f2b328d007edd215b469cd4e1  check-20261216-005117-312.log
86adc2f7f7ff9d6249a9c053998a41242a3b3348ebe5f3dc994d82b75c49ddd1  install-20261216-005103-380.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T215117.925101Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T215118.107063Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T215118.286454Z.log

## Alpha.48 cursor state (Windows x64, explicit detach passed)

Source 2da4cea23a5a425e385433dfd36e40f5c55e5814. Installed and tested DLL
fe9f63f214252cc941b40766e316b15b6fda7d012fe31e2ef26fff5c117aa1fa.
Cursor positions, option widths and insensitive snapshots passed for
both StepAPI settings. All three explicit detach cases exited 0.
Implicit shared descriptor release remains open. Log SHA-256 values follow.

0a1b0e4f75343e2b8978ea4d6ac588def193b00840fa6465d4d14515d81fb642  arrays-20261215T215833.790278Z.log
61eeeb5cc769e73787941a3a0913303cc2d1c28078be8cfb25d2623ff41bb201  check-20261216-005833-429.log
4de94d0d5c12594bb63f358778f7529da6a2001bb6853fb1380c09278dc46cb2  install-20261216-005822-518.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T215834.088031Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T215834.274619Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T215834.454869Z.log

## Alpha.49 maximum length (Windows x64, explicit detach passed)

Source 4f4ab0e5fa8edd6ef7cef1d5cff2ac8434807c6b. Installed and tested DLL
ee9f1bcadc3cd17eac0740cd86c642573c5070ded6e297b9c2bac9d4502eb97b.
Maximum length tests passed for StepAPI 0 and 1. All three explicit
detach cases exited 0. Implicit shared descriptor release remains open.
Log SHA-256 values follow.

b1f177909f6a3a19fddb10cd5b1a39c4a380b1fca266383dec871d632aa60ecd  arrays-20261215T222222.514770Z.log
0eed7c59cf94572b81aaf32af21efb5066097ce8edc5b52249e2d189404dcb6f  check-20261216-012222-166.log
e5db2c8db0fe6cca2e7fd63737176a61fb54f6afb2763289b04c97348c35c503  install-20261216-012210-480.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T222222.816556Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T222222.999563Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T222223.194572Z.log

## Alpha.50 connection defaults (Windows x64, explicit detach passed)

Source 4371d70dedde530bf8c91b66cde84ca69b85b5f7. Installed and tested DLL
69593ea9bdae6921ebf67bce511284fcb142360f028ac042152eff5ec7c66e4f.
Connection defaults passed for StepAPI 0 and 1. All three explicit
detach cases exited 0. Implicit shared descriptor release remains open.
Log SHA-256 values follow.

855ebdd2cb4b3c082ca80c071df9e936bf507b9678b5fd4431b983981e52e834  arrays-20261215T222855.640845Z.log
be946eb5b987122bfeca5c400b36e5bf7adf68e83e5f729053045896c3339c9d  check-20261216-012855-301.log
f08a2f605d7b52b3a397ab3dca7f54e3569672aa694e8435f85096256a2b5c0a  install-20261216-012844-209.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T222855.934806Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T222856.117645Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T222856.300164Z.log

## Alpha.51 cursor defaults (Windows x64, explicit detach passed)

Source 634874f2de93f3abc4a9d3e3b2dde609e76e98c4. Installed and tested DLL
e398da2c59121d92828c7eb0e7cf3fb92c390163f85ee5f6915f436fd681e3d5.
Cursor defaults passed for StepAPI 0 and 1. All three explicit detach
cases exited 0. Implicit shared descriptor release remains open.
Log SHA-256 values follow.

6552a577d33185266eaf93675101985116e4066901fb15ac02762938373a15c4  arrays-20261215T223417.468827Z.log
fb2877076d385cfe86383adba217041b54ae4244f8ae33dbca32a289189906ff  check-20261216-013417-155.log
7088cab2a0b0fc70ce86c9c6c5c9b31f33b1b921903e3b699250523dcfac6153  install-20261216-013407-020.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T223417.778641Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T223417.968987Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T223418.155204Z.log

## Alpha.52 extended array defaults (Windows x64, explicit detach passed)

Source 9ec30d02e18de62ab14c1f81ac7c91f416c54ac8. Installed and tested DLL
909635cadd9f25cdde71fb09e62511ef438a5ab4dadef3b296a7564552056ce5.
Extended array defaults passed for StepAPI 0 and 1. All three explicit
detach cases exited 0. Implicit shared descriptor release remains open.
Log SHA-256 values follow.

a7f83071d62220ec9aebaf755ad2a061932ff48c6ac05d697a1e63a0dc8d62df  arrays-20261215T224005.432420Z.log
06f32164a7724b33c563741edc5d1794ac9ecc38a4d0b3ca27cc3986f1866d12  check-20261216-014005-095.log
dc419cec22316f1291e0a8b15582cc6f84f223fee568916140c0c64d9818818e  install-20261216-013954-744.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T224005.742303Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T224005.926409Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T224006.119459Z.log

## Alpha.53 explicit refresh (Windows x64, explicit detach passed)

Source 563a627ef3e6663eacb2c5c7efdfa223f8994cc1. Installed and tested DLL
a0dc052155b6091e9f9e130ea3b25df1e620baf97dd819dfccc87636d340cc26.
Keyed refresh, composite keys and snapshot fallback passed for StepAPI 0
and 1. All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

893978325b8d671e6b4ecbd9bc57c6ac91aca56a8098c7778d11163a9df6f2b2  arrays-20261215T224850.812518Z.log
f9756a00690af04065b1200153ec6229cd5f90d30f575f80d4c75a6e297615c0  check-20261216-014850-455.log
13a4a95a800dfcde7b313c0fc445be1fefc4a35f6ff1d9b259d52961dcf53f79  install-20261216-014837-252.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T224851.132265Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T224851.329185Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T224851.513789Z.log

## Alpha.54 deleted cursor rows (Windows x64, explicit detach passed)

Source f3a2c272d9979f9c945d6eda6494984c69eb723e. Installed and tested DLL
adbeb9852be8a390d5fce8a4a1af40fd0fd4898043d87f2a608000fcfdbd0006.
Deleted slots and reused keys passed for StepAPI 0 and 1. Stale bookmarks
were rejected for both binding layouts. All three explicit detach cases
exited 0. Implicit shared descriptor release remains open. Log SHA-256 values follow.

0ddac0043f9cc6a99f23238cfc7f33dfc8b2befb3abd8addfa61a90d73ce7341  arrays-20261215T225543.386316Z.log
abb71ffd8f838ede0a78fa443c1871daace2f7942e9a4b45a168e8fcddf7a273  check-20261216-015543-033.log
f614142f6e268acfb134cbfe0cbd27b1dee154d9bd28d220268984adc8ebd655  install-20261216-015531-504.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T225543.698931Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T225543.900231Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T225544.087283Z.log

## Alpha.55 scroll and snapshot defaults (Windows x64, explicit detach passed)

Source 838ac6b94a6d8535008308442f02fb1c1a1c2fef. Installed and tested DLL
fed8980fe9e7e9863667be732c1cff194dc6b3d7d2fb96b2d1e1eb97216cc68f.
Scroll and snapshot defaults passed for StepAPI 0 and 1. All three
explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

37dd5cd267a95bda3e758c8ca72b29786685ed7aefd3c6ab2cb50a00b63cca1d  arrays-20261215T230112.757418Z.log
f4a2c2ae21851cd7ee7da21138f8246bb30453886678567b9a1fd5fad920ebe3  check-20261216-020112-426.log
11f26ff1991e25db949346c9eb80be708ae380c260ef89d74cbf12b927f1d153  install-20261216-020102-464.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T230113.069300Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T230113.270976Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T230113.455725Z.log

## Alpha.56 keyset cursors (Windows x64, explicit detach passed)

Source 5697f311c87e0bb5e4a06e5288bb5fbde0c3f292. Installed and tested DLL
ab0e235237a01df574b31916e2458a25e22ef6284e41db44b17087bb5df1ddf8.
Keyset refresh, membership, fallback, bookmarks and close passed with
StepAPI 0 and 1. All three explicit detach cases exited 0. Implicit
shared descriptor release remains open. Log SHA-256 values follow.

a85d349f44ce6b8e2e84223990cf40fc207859a3c166fdffc51fb168343940b8  arrays-20261215T231025.887619Z.log
bbc83cb3f3208e1a321c90618ff5510e7002520f862ca60683d2a1f86b474205  check-20261216-021025-538.log
c2c6ac751b62dfad1e9f6ff9bd24a0ad577235b381ce126351f53c0a6c159fed  install-20261216-021011-835.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T231026.201303Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T231026.387787Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T231026.577719Z.log

## Alpha.57 cursor lifetime (Windows x64, explicit detach passed)

Source 436a50cb3d3ad5f24b66f2124ac80f93954d24ab. Installed and tested DLL
a4f4ed449b8b8954a79c58be0b4a5f1c523fbb49f1cbb3b92886c4ea471cc9b1.
Cursor lifetime, keyset restoration, membership and bookmark tests passed
with StepAPI 0 and 1. All three explicit detach cases exited 0. Implicit
shared descriptor release remains open. Log SHA-256 values follow.

6c124bc299d17c5c25627f4a8e156b891d70cd9103990124dc52a722bc900dff  arrays-20261215T231736.965935Z.log
52073d0745778d6d8c09e95077931225d8b2f52176ba62213396f5b42b156665  check-20261216-021736-605.log
a7881b1e5c0190a224205cabb397f28caca88c30ffe9d01f4ffa4d8797798e22  install-20261216-021724-139.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T231737.294940Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T231737.494959Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T231737.682331Z.log

## Alpha.58 dynamic cursor (Windows x64, explicit detach passed)

Source 9274763eb2fe602506d662cfa0158c8881361f95. Installed and tested DLL
e4e125c1bb09b0ce9e552f4b30b3628822e3392d53fa80e6c6b86d3ae3faf59f.
Dynamic cursors and sensitive fallback passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

4eb08033d881d067c2a18d33d7d8e22d0acf621c828c1c3be082479ac2e9c342  arrays-20261215T232547.250247Z.log
b41194db723e0b212d4b3effe7187f258e656a867e0f279dee7ae2404c288a88  check-20261216-022546-886.log
900437caeca48564f433347a16c6a7b584c1f25127d7adbf3d96fc1059f7bf0e  install-20261216-022533-094.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T232547.621382Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T232547.813305Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T232548.003013Z.log

## Alpha.59 limited results (Windows x64, explicit detach passed)

Source 6996fc2c1ddad41f2f438d5436aca22ba686405b. Installed and tested DLL
e098a0f98a2c536eb7641f53510983119e4ee63bd4d75bd1195db05e2bf8f5b5.
Limited prepared reuse and dynamic results passed for StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

eb5f77fdff47157ead6ebc785a303e43ceb56e73904a93e9e0812b39709a2b78  arrays-20261215T233105.270136Z.log
6e398578854ea13d361a88828e97d07d7a9faf3dc0ceae5e3d82551c9ce79786  check-20261216-023104-931.log
6ff11447a2d3bbf5e519b45b930a30970e7fdf6d395fe9abb90ea7a75e2e9547  install-20261216-023054-073.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T233105.616160Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T233105.804569Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T233105.994101Z.log

## Alpha.60 dynamic parameters and bookmarks (Windows x64, explicit detach passed)

Source 39e811e55b210bf0a64e609d90634be4cafda0e6. Installed and tested DLL
be7e56e061585b3f45989c6ac2590f76ec86e3eb767b0c9cc01441ce378c0e32.
Parameter snapshots and variable bookmark reads passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

5369d91bf00c8259aa2b01897822c6ffab2114d6e5bdfdac812b241036c4c838  arrays-20261215T233730.889326Z.log
972867f39ca72e4348e5526b6e26c74cad9e42725ea97bc67336efd8702651ac  check-20261216-023730-531.log
f8f1d9222c9d20a44f4971e1428757cb800e4354a805d3cd58e71cdc95b002fc  install-20261216-023718-966.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T233731.219481Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T233731.409161Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T233731.601089Z.log

## Alpha.61 dynamic bookmark writes (Windows x64, explicit detach passed)

Source bbebbeaa25a7d7e5ef82b1f4c888c1a098a3e2c2. Installed and tested DLL
48ce4e994712535f971f520faa997493e8c1bedb5a15ce8c2ff6577b5ae91b5b.
Dynamic bookmark writes and membership passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

e84eb6afe064e5f047f48ac2b08935dd934b73a0db4d78cd98ab40c283f61b97  arrays-20261215T234526.771085Z.log
5c5c635997841a3b2a7face79deb774711dbd1ea9b7f183566590f32587ce482  check-20261216-024526-401.log
00cc3265e5c5b30f09955fd5ca97ce5fb7c1fa6818b99d5d96270cf8e6f85729  install-20261216-024514-529.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T234527.111020Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T234527.304415Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T234527.508324Z.log

## Alpha.62 dynamic positioned writes (Windows x64, explicit detach passed)

Source 8fa2bee5a2ae36f0c4a17caf16ae7e24bddf3eff. Installed and tested DLL
57393f55054c670d61b39c5ceef9efded853d9f6fc7e946d5d93efc416446177.
Dynamic positioned writes and refresh passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

facb4d259b0887a171d1b1faa42d45da674a522c8deefb65ed923b3f20cc02c7  arrays-20261215T235152.348612Z.log
da390bc5e17c8b4de0ed1e66ac6e06e748c11080d6b32b8fcd6885ed37022f9a  check-20261216-025151-972.log
b331ba5014d4e47bb222d4d90fef208647f7b32fe40c6de7f828998b36acb849  install-20261216-025142-161.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T235152.695732Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T235152.889406Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T235153.086821Z.log

## Alpha.63 dynamic end and resume (Windows x64, explicit detach passed)

Source 6cb85bbdb96b9ceeb3d7b91a2b6409fdbdf3a1f8. Installed and tested DLL
c918552bc634d14df648fc59e7c0ce10d70bf2c330df92177cdc59edee6cf7ca.
Dynamic end and resume passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

1ab12d0085d45f2f037106e95f7f6c86c3a1d50f709f2b4ee3e58e8db8d480cd  arrays-20261215T235705.300772Z.log
7a314439243e59f708be1d8b8b3d9cd86153c5b6d27ddafe1e76969b705fd4dd  check-20261216-025704-952.log
a39c3f4309d226d9aced97aa535f773e183120022f19b6e8f7761a203d1d78d2  install-20261216-025654-678.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261215T235705.669962Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261215T235705.868996Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261215T235706.070986Z.log

## Alpha.64 bookmark diagnostics (Windows x64, explicit detach passed)

Source 13d9c71fe19027e5e3990a9051987524345e39a8. Installed and tested DLL
6a15a0380423bc37d33baf35f7da97f35fe57980c3cfca986a2322c64cb44641.
Bookmark diagnostics and continuation passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

6043d6f4ebfa8cbd921c99093daa5001fc5a0556a277c5bc95af79482fe0fb89  arrays-20261216T000333.003430Z.log
85624d6bca20d6a6a62d753a1dd1aa44155c6e82bf19b5ced3538625029999f3  check-20261216-030332-636.log
edafe7ff6179a9b85cf6c75bb69928ef91c59f3c9fe841f72f8605f3993f1bbd  install-20261216-030319-553.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T000333.363148Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T000333.574041Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T000333.773637Z.log

## Alpha.65 fixed bookmarks (Windows x64, explicit detach passed)

Source 19c018f67ab49056c11f27959c4fd13341324ca5. Installed and tested DLL
3eb6ef4233ff74d0816b2cccd81681ed626d4a5148486ed80bc57a284b7eab10.
Fixed bookmark width and legacy replay passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

ea564e327ca75af1f426446eddcd4dbd1e721af90c113cfd79682ddbe748dcd2  arrays-20261216T000956.969053Z.log
40a91f94e7ddc361e4aa88017b12644ac26711562b12651bf2e436a6afdea23d  check-20261216-030956-623.log
3e581e42284a6fb25d5d22fc0aee841de27b66a276cfca4d3b6fd4b9cac13557  install-20261216-030945-732.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T000957.360290Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T000957.562686Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T000957.765560Z.log

## Alpha.66 forward bookmarks (Windows x64, explicit detach passed)

Source 3df327871eb269241e5756e0925d85f2b56382a4. Installed and tested DLL
abd0132e1be0d86dd31e38f0bb00a6a10be51540e2e8eafdf85e20c834592e76.
Forward variable bookmark batches passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

4095293ce8224c3bfbb964e3d4d425941de9cc5fe6d685e062af778e6e2b4190  arrays-20261216T001540.469861Z.log
b60f9204aea9042e340112bc0d091f435b1dac0e84ccaa3e1913597c94e66bee  check-20261216-031540-124.log
30014ec54dda660d83cab4a4929789c8052d0dbdd6ee993d7ed95623e1738fdb  install-20261216-031529-448.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T001540.835574Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T001541.037153Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T001541.237775Z.log

## Alpha.67 SQLGetData cursor state (Windows x64, explicit detach passed)

Source b70cf7cab54653545569e3ee0d30de65a09c63b3. Installed and tested DLL
d9c8e078dd020fdd2b872c1599dc4df6169b25b68d0e58d4bf87858ee30d5957.
GetData cursor state and forward batches passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

38d6ade3ef51853cedc70d2d8bd9801dac48349c29f1b3deadf6c610d9d43ccf  arrays-20261216T002122.391317Z.log
320da99f0a7b1d60b644b4a7d38c3254d0240830e79efe4ebe4e2048db230d42  check-20261216-032122-044.log
c3bf01c89cd8b734475cc0b3d2a35b5111283861279a82f51825b24d41386eaa  install-20261216-032110-734.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T002122.760337Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T002122.963182Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T002123.166090Z.log

## Alpha.68 SQLGetData streams (Windows x64, explicit detach passed)

Source 6013203a659ba9699f32eede21e5b06cc043dcf8. Installed and tested DLL
ce496e00d7927bf7873690c014b1304f12e0ce42705f88276cb4e4f58bad0ab4.
Stream restart and exhaustion passed with StepAPI 0 and 1. All three
explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

02e29ffe3b2da25debd48377cdc4373014c37ee3cfab680d25968fd7b69df1b6  arrays-20261216T002946.909104Z.log
0e105360eea90ebc4a6b48bc262781bcbe138b09ceded9950f19899a1b89dece  check-20261216-032946-543.log
94d599cb539b980a69f9100891331be82552867c6da4b0ec9ad7d1caf9667ed0  install-20261216-032936-879.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T002947.283605Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T002947.487962Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T002947.689645Z.log

## Alpha.69 Bound NULL indicators (Windows x64, explicit detach passed)

Source 03af140a53e7f1aabbf2d670a5e3be931669d0c4. Installed and tested DLL
6329866f053478dcbe4677b27c22b5bdc398fe3ae5cc90c2985f588bb2f45217.
Bound NULL indicators and row recovery passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

91817bca9ea26f29b4af40fe6d0bdc7991f6abbf0bd06a17db6767828d4059bb  arrays-20261216T003527.325304Z.log
8a821275bb946cfdfc0282d0cfbafe1ddf0dda6ee94ca49b35751d867a610755  check-20261216-033526-969.log
45bbd96b87357828a3cedd1bcda37a284ea3aa12351001033ad387f6a7d47120  install-20261216-033516-001.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T003527.699358Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T003527.900705Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T003528.105438Z.log

## Alpha.70 Fetch diagnostic locations (Windows x64, explicit detach passed)

Source 5b2c77fb6f1891bf537dbc4c69120a6a4683577b. Installed and tested DLL
be78df6af4b288b8fdd08a305866037de36fe9edecbddbdd0e9268bab5c7eb28.
Diagnostic row and column passed with StepAPI 0 and 1. All three explicit
detach cases exited 0. Implicit shared descriptor release remains open.
Log SHA-256 values follow.

d9bb2b3de52381e5e3b5dd143139bedada2763860e539ce888ce618dbc918eaf  arrays-20261216T004030.806469Z.log
8d9200c956586b6a2cf4109de8190938d50331d959f30ac5f4a2ab5d0e8341b3  check-20261216-034030-440.log
6c8939b99adef24dce57a32b9c3e3932bbe743e276c42255adcedc594528b55b  install-20261216-034021-087.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T004031.168240Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T004031.373799Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T004031.618226Z.log

## Alpha.71 Multiple fetch diagnostics (Windows x64, explicit detach passed)

Source 8e374bb0bdbaa133748378b570da129283949dda. Installed and tested DLL
dea3b83736da3896e73af0eabf811afcdd701b7f8e63667798692085e7307d34.
Multiple fetch diagnostics passed with StepAPI 0 and 1. All three explicit
detach cases exited 0. Implicit shared descriptor release remains open.
Log SHA-256 values follow.

2158656b439665c0659b2172a953c6fa622307e97b723d3b34237f5b70c689ef  arrays-20261216T004714.751044Z.log
c089d55fda138b025aeaf2ad050546f13c32a7e48d9ce4d67b9b1bae42ad9b7a  check-20261216-034714-373.log
c2353dcdebeb530740b6495f146ccfcac8861f37ffb42e46cceee14ba23fb30c  install-20261216-034654-101.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T004715.128830Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T004715.330464Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T004715.552183Z.log

## Alpha.72 Write diagnostic locations (Windows x64, explicit detach passed)

Source ec5ba7bb23689002a8ba7a108b6356d7e67941bb. Installed and tested DLL
8a24b1bea07639117d5eb75ce664b203d34b61b92266cc31e9d03508cdc2f5a0.
Positioned, bulk and parameter set diagnostics passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

38dad4adf798fa4db3803cf5f4c5b1ca44814f14896ac711947dffb710a3589e  arrays-20261216T005452.339979Z.log
dc71ff3349af489812cbd7033e9b07e2811742b67df677c2fe9e349cc9ae2f2e  check-20261216-035451-968.log
84e8fa2ee361ca99b222187f5fdd92cd1e2ebf4fdb1d44b1b53f7512c8e6dcd5  install-20261216-035432-354.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T005452.706949Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T005452.912490Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T005453.119151Z.log

## Alpha.73 Execution SQLSTATE (Windows x64, explicit detach passed)

Source 0c8e3a9a900e167b751dd9f1536d649c42bd4b79. Installed and tested DLL
6f43ffb5069db4f5f71cec42af1f23fd21dd83d263c653b4e7169ecf90e424e1.
Constraint and read-only SQLSTATE passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

974d34d8695ea65ba3abd833961a044a0e43da77dfea938a5a626f0c3d3b1b21  arrays-20261216T010038.464893Z.log
b8f35826c85a0b21ac1e8c045ce04d2a6a50ed7dcfcaba9b9eab1a797f1f8d4b  check-20261216-040038-109.log
bd97d977f37d436fddf5ddb36a53af9ca72df8f6d775385567557408f9d2e3f6  install-20261216-040028-546.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T010038.846404Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T010039.050116Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T010039.256973Z.log

## Alpha.74 Parameter input locations (Windows x64, explicit detach passed)

Source 69278dbcbcdc7718409e59498c3c7e821f9dfe7e. Installed and tested DLL
eeff8d867ab70d29196640a981850c5d55349d085fc92c26afc0930f27f902b3.
Parameter input locations and recovery passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

9420f96f6988dca64493e06ad9fc4a535fc9da932cf5dea6550d75c1343beed5  arrays-20261216T011317.035442Z.log
52d4832b4f658ba38f705bd5cf1e43ceddd0ec5cbf4d12b0dfa74eb191b178d4  check-20261216-041316-659.log
361cc1d9efb5826c258575bf66fca34cf33856ad92f42e027b39328ec461b1c6  install-20261216-041304-497.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T011317.426635Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T011317.639850Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T011317.854777Z.log

## Alpha.75 Deferred parameter sequence (Windows x64, explicit detach passed)

Source 14b69bc0264b42c600aecb1635fdcac60618275a. Installed and tested DLL
faeac235cb047de19f55e077ce95aaad1052917417430496e37e846647ab6cb9.
Deferred token sequence and reuse passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

f59b7f8428f3c04b4fb3ebdcff0b04cfbf19a25b9cf66d4bee61a8d654fcff00  arrays-20261216T012446.657310Z.log
420d3937bfbb41d4d0effd7956bc95a4404cf5653bd306168e700d1916187b91  check-20261216-042446-295.log
fe0f7580c07e037b183e8c89fb5618aa0a7b6e5885e88d2b674b47522ea54d97  install-20261216-042436-012.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T012447.037346Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T012447.245566Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T012447.454523Z.log

## Alpha.76 Fixed input validation (Windows x64, explicit detach passed)

Source 5356d0c910b75c9223c9aba54c2676b4d3fbfca9. Installed and tested DLL
aa6f504f7cf9ed50d9fbd6331dd065d7950eddfcbac4503715a8a29f7a4ac6b9.
Fixed input validation and reuse passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

1e7a4a4062e202fc694a31752c6fb0a55d5ec802bd7d35a90cb658c97a11bde4  arrays-20261216T013448.295199Z.log
97f1e97669118d64766ba12b01ae4274e05a492ebbfc05e6ab63f7a3128286e8  check-20261216-043447-934.log
4cac6d07c69ccfb68e759e68fc5292d644acdc90354f5f3492aa6ca606cb6c13  install-20261216-043438-063.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T013448.674484Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T013448.882768Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T013449.096633Z.log

## Alpha.77 Structured date and time inputs (Windows x64, explicit detach passed)

Source 142f3b33d643bb62c57692611bf1df384badcb76. Installed and tested DLL
c9b35670e1dd702f6d38a53e4b331dc03484e75b4369dae560119c327922fb04.
Date, time and timestamp validation passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

bdb291f91e334042b74addb2d7a8edd3cd0073fe2e322449c030652bc36dfcbe  arrays-20261216T014151.558959Z.log
0f684f0999e9c400df374215e8aeafe83d4a514c5eaab0d7ede93a912e453c8e  check-20261216-044151-207.log
00fc7f9b20594e25503d22bbb7d2959081cb18774b00bba93ab3d56cab706cda  install-20261216-044140-049.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T014151.954599Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T014152.176358Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T014152.388363Z.log

## Alpha.78 Temporal read errors (Windows x64, explicit detach passed)

Source 68df47c78cda5901f4ef0cd2d1f697dc8a23f6f3. Installed and tested DLL
1e79fa24d2af3c44e58083a001e85f5b1d8abb9413c9f534eac09aa4e6a5a66b.
Temporal read errors and recovery passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

734c86c6e8b92afece13d71a57eaf51e0f81429c2a1ccbcab329f716c28d1b26  arrays-20261216T014939.670739Z.log
0646d3720f17fb063dc82afa9e67d0e0fa55584b3b3638024c8f22a627075e4a  check-20261216-044939-272.log
4581771c201f48ffaaa6ed0a453590921e5dfba83c62f884213598af7ced1d0f  install-20261216-044927-334.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T014940.059040Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T014940.275143Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T014940.486881Z.log

## Alpha.79 Preserved bind indicators (Windows x64, explicit detach passed)

Source 071e1c8f46a1f0b1a99c5426c620dcb96ddf5c20. Installed and tested DLL
bcf401cf438e9a775bd13bc36e0045f29e3b0a1d3dd6ed3a95e42338ade2b3ff.
Preserved bind indicators and offsets passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

bcb4b6f15486f9afb118ccf64a20fd69ba1aab1147e891b6c8d2e911c3641c46  arrays-20261216T015612.862461Z.log
738e9b4110c65e995b175d7464f95fd37641efa5602c07e69be6733508cef57d  check-20261216-045612-461.log
674d9cf4ba0169651c7c2db9af31ff71222a49c50aabb43a2e8a06fdea2c37bb  install-20261216-045602-732.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T015613.253936Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T015613.480487Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T015613.690758Z.log

## Alpha.80 Selective writes (Windows x64, explicit detach passed)

Source 9277074d60448b325a5246791a64d5446f5b6530. Installed and tested DLL
f3e9ced9089e5624856efe3dd739ff17016ca568732a4ccbf621e392f7d5be51.
Selective insert and update passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

99187d63b311f1069d8af9a157cb035bb0ad953e9567e887758d3059d34c2c58  arrays-20261216T020551.867312Z.log
ddfb797c7145ea941f1ba69a78e0ce17cf5ec6a785b9a46317dd0784e9f0d13f  check-20261216-050551-487.log
d463bd54007a81f99bbe0195d478b104c28ce1104ad5d45f83b3f256045492a9  install-20261216-050540-789.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T020552.271688Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T020552.491320Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T020552.706660Z.log

## Alpha.81 Fixed writes without indicators (Windows x64, explicit detach passed)

Source e925dfcada16b03f5b2f84bc99f7cc2f2d04e07b. Installed and tested DLL
e00d6bdfd4517f220681d1d27f9ebc273a5e0700be96b85548bdd58a6894c158.
Fixed writes without indicators passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

14eae9996c07433cf39ef57bf9ffdf20b623f7a612999bb4c810a593684ddc08  arrays-20261216T021251.013499Z.log
a53172f0a6ff60505cd918324cbdd076e8d67d3af332442239b7aa161eb4fba5  check-20261216-051250-623.log
9839f44617ffa6220f9e26fff5710572ab3b81309569ffe17ce02f9fb98a7732  install-20261216-051239-477.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T021251.426496Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T021251.640700Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T021251.859479Z.log

## Alpha.82 Deferred column writes (Windows x64, explicit detach passed)

Source 5ec4acd93f0adaf4cd01edc39b006727712e67fa. Installed and tested DLL
bed6bdc885eac1939f847a63ab700f8b7856f7c34c2b87a21411b5c28ebb1c29.
Deferred inserts, updates, cancellation, rollback, retry and split UTF-16
passed with StepAPI 0 and 1. All three explicit detach cases exited 0.
Implicit shared descriptor release remains open. Log SHA-256 values follow.

9b8a8465ae45f88f2981e43ec515ca0f230b5ca1c49c8e5b9772685b4756c8d0  arrays-20261216T023359.251555Z.log
db4a72bbf675502c316ceb2e41085856d5ed23ec83a17cb076429d0e54251cf8  check-20261216-053358-857.log
4032a12e870c69cbfd98605c0562999830a5962d82d6f3e6f140e39411ed5a6b  install-20261216-053349-510.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T023359.661407Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T023359.885333Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T023400.113606Z.log

## Alpha.83 Integer result conversion (Windows x64, explicit detach passed)

Source fb3cd0cf7944e84237a659f8467ff95a1a626cfd. Installed and tested DLL
0b17ae11f16318e92a59b91ba2acef8de291f849ca892805242bb8f8a3d615e2.
Integer limits, fractional warnings and row errors passed with StepAPI
0 and 1. All three explicit detach cases exited 0. Implicit shared
descriptor release remains open. Log SHA-256 values follow.

bfe453c5c2fd48701efb871e5529e85d2e4b83f1acac9058defb6615eda1fc6f  arrays-20261216T024124.593580Z.log
ff6704f4b7705e01fc6caed19016ade7ae4f5cdd4ff22982d5d533f6be4130d0  check-20261216-054124-217.log
13f23af5422ff7f44e933fdf2aecd118842ea3abf3ed8618ba90692454904d1b  install-20261216-054115-188.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T024125.027800Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T024125.248058Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T024125.469574Z.log

## Alpha.84 Floating point results (Windows x64, explicit detach passed)

Source 5eefbaa6c7de7b1943a94d6b9fed719898c76d1e. Installed and tested DLL
f8bd8ec810b28b64c31d55d87349edd0f492eeabad5c40394075574f0226e8a1.
FLOAT and DOUBLE conversions, array stride guards and row errors passed
with StepAPI 0 and 1. All three explicit detach cases exited 0.
Implicit shared descriptor release remains open. Log SHA-256 values follow.

8c96bde24dcafd09df980ead45ace60305c1161859c16f4dea37151de1eb73fc  arrays-20261216T025011.132114Z.log
bb5b5eb65bbea0bcfa5e29acc171f7d7f66d4c192ef703aac35a71a97bf8c9ad  check-20261216-055010-730.log
19710073c5996f8a978b86b3511a03ea12cd046190ac96bc188e097efc835df1  install-20261216-055000-785.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T025011.548094Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T025011.782649Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T025012.007255Z.log

## Alpha.85 BIT results (Windows x64, explicit detach passed)

Source 21a1f3da56ed585d2098e3a9fb541c2c340ee25f. Installed and tested DLL
7a9c8a0a85e1861ca653a4136a6ed7d5d4e1747afe29e6e1a7c63ca6b874dbeb.
BIT conversion, warnings and row errors passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

f89f87d3cdbb48a133355cd24e6fdb7fec2a78bfefed1fa78f03a72bdb3b360b  arrays-20261216T025609.340991Z.log
1181c86e8dce7944a7ce6081ebeb4dc8c3e274cefdecd2dc028d9ed4a4617db6  check-20261216-055608-974.log
f16e4c2515cd632be73f016b5d01b20b9e575e44ea9613d4a0480b39f911bc3a  install-20261216-055556-758.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T025609.768559Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T025609.996626Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T025610.223896Z.log

## Alpha.86 BIT parameters (Windows x64, explicit detach passed)

Source 8adece3bde7ef473763dc4f30b832d4b5d6ae4b1. Installed and tested DLL
e430bd1e6f1c9aa62cbc0b2b3b779d0bdd24747d69d0978313c45d66cbf0e09c.
BIT parameters, deferred retry and NULL passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

743af981511ff374dd46217a0a531ef0780d3dfc6b9d09b032bde53f25c5e6ea  arrays-20261216T030225.337895Z.log
9e7d12611e5ac5aeb4aa859952b7ee52e483be5d3ea0d813f018ae0178cf734d  check-20261216-060224-973.log
22a3c4a5cd74021078d4016a88764320f43625a500457e9091c23f86930c5c89  install-20261216-060215-235.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T030225.760900Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T030225.988287Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T030226.212274Z.log

## Alpha.87 Signed integer parameters (Windows x64, explicit detach passed)

Source 633c7c3b8742b754ab737f6a12fc88a9261dd5e7. Installed and tested DLL
c9fcc909df56ed61cfce6ad5b29ce084912d53ac8749a7eb99aa13d8ef0290ed.
Signed integer parameter limits and storage passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

50cad9c8faf9f9a7b1826c9a45624801e86b711774660563ce85088b4cdf29c3  arrays-20261216T030927.772015Z.log
a0ba858100836b2d9a4f531d6fac7597bf90b4e2d8acbbb3e85f11a7f261ab50  check-20261216-060927-363.log
7910bf82543f9697fff06e31afeadae405af34ac5dd7228b7d47b0b848fd4b55  install-20261216-060918-043.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T030928.203375Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T030928.437059Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T030928.662980Z.log

## Alpha.88 Floating point parameters (Windows x64, explicit detach passed)

Source 15d0c7f0b3b7d395f5875a58a4c4ab124bc4720d. Installed and tested DLL
d2027f5c9b50d28a5043f604905bce4191dc7e42c12f0fe4a2e44e522c4e5b3c.
REAL, FLOAT and DOUBLE parameters passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

5404e0e8d4f3edf222d21b44d09c3f446028d573cc1e5230a7361018b120d989  arrays-20261216T031553.555394Z.log
0ba5a4542c9939db75145edfff6e277d2ab1c8356c0b36de878368a928501851  check-20261216-061553-165.log
b4b5c0bdc69b4398db07dd2d290530329daf1cf56fef6bfc16de4f3e06edd7d0  install-20261216-061542-440.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T031553.979572Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T031554.213302Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T031554.441085Z.log

## Alpha.89 Floating point writes (Windows x64, explicit detach passed)

Source 2e4ba9413e0ea23eaa73a4524f8e64fcc68c1039. Installed and tested DLL
f82984df7855b83663cc43eae6bb02d2faffa60c4a184db813e28d0e723dd99b.
Finite floating bulk and positioned writes passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

777517e22b4927b3a85ba1b899f035449596baf6e2064ae34421f0eb0525273d  arrays-20261216T032246.178312Z.log
505332d32d338a958f39537323ae21997d76178395cde3b01babcef381246147  check-20261216-062245-778.log
111fe8ad91f67f4580564ff6e9ef42e0301f8cd798c9d91024b41c162d1d0576  install-20261216-062236-717.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T032246.617968Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T032246.852636Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T032247.093772Z.log

## Alpha.90 Packed bindings (Windows x64, explicit detach passed)

Source 6e16c04fbb2eea53c9aaa4d3d83b6dd6033de979. Installed and tested DLL
fae63c1b1f7ddd0ba840a695912ebcd93bf3171d997539790d2cf6dc3ff31c49.
Packed parameters, indicators, fetch and update passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

db87efaa1cf131cd5698a4c7052e4280e5d30b3142fe8d756400efa20cd8e8e2  arrays-20261216T090020.728105Z.log
2db245135d0f91ad12927858f858c0746151b0759eb5cd33fa4aef87e14ed931  check-20261216-120020-330.log
e19d0fb90d72486d60859676a0c44a111f6d6664c7515bce3215b03669a54834  install-20261216-120009-304.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T090021.195212Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T090021.433023Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T090021.673181Z.log

## Alpha.91 Packed Unicode (Windows x64, explicit detach passed)

Source bfdfa485b0f47a9dc1b5243f5c08cb43a995de1a. Installed and tested DLL
1b7f881d4afa67a99619d47a6b2d6fb547e8d3f33053cc59e5f6d7b86617efc1.
Packed Unicode and SQLGetData lengths passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

8ba84d8592af386cd5f5d4d3cab8ab0397392187dc242851e4158d0f0a29c782  arrays-20261216T090714.301896Z.log
09f1eb44fa6b2e392af1c2e6e248adb83ec2cfa2873e467f4e6c09f397d621be  check-20261216-120713-877.log
b0924e3f73c32eb94b7f8670119060a4f9b1d9331d2f48bcce52c5767a3aed83  install-20261216-120703-884.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T090714.775886Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T090715.022604Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T090715.256555Z.log

## Alpha.92 Unicode input (Windows x64, explicit detach passed)

Source 86c426f8b9a36aa37fe91bc9ff5e16eb06ff8db9. Installed and tested DLL
f59ed4477e62a24f9ae45145ac6a69fa5588c78629373d38497abebf666b6714.
Unicode input validation and byte-wise retry passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

b0147b0158a99603ab7f5d28e97ea1390b4eeb3816026d1e957b9acb4b927fc3  arrays-20261216T091344.287092Z.log
69a05643c97068e186ee88a637b34e1c9afc0e1a8ed48cc53f1294523e7ee7d8  check-20261216-121343-876.log
229dc4d14f43e6c608e5b154b0ca3736070ed03b688b2b1a0ea8f49950d9ea70  install-20261216-121332-391.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T091344.756378Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T091344.996987Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T091345.240520Z.log

## Alpha.93 Unicode results (Windows x64, explicit detach passed)

Source 00d3c7184f57dc1ed779be5ee5ddb0a5d152a55a. Installed and tested DLL
46cecb7a81e969b3638b593c5369f94b9503f5008f2a9bcf1bb4bb9c3900f71f.
Strict UTF-8 conversion, boundaries and row errors passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

a1fcd81236466d211fbfd05cbeeb8b0b618a8b0f6c75817e4a14ec90af34056f  arrays-20261216T092204.507091Z.log
7e9739c473e7d459df76c251258e540cd02508119fd95361a7769267043a33ce  check-20261216-122204-093.log
67f8e33a8175c9699fcf49ae7d3bd4cefbd0655b567ec60c054ed46b7bbe0177  install-20261216-122153-875.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T092204.960759Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T092205.203124Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T092205.450499Z.log

## Alpha.94 Binary retrieval (Windows x64, explicit detach passed)

Source 82a61fd22da257d0136fb022ff0187aae7e27be7. Installed and tested DLL
98a5344d6522f209c7d6567230b4dd2a25c72a2354598951c7d192c3fa35f454.
Binary text and BLOB distinction, caps and chunks passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

c2674f53dd1f91ea299088d0c5d1b548d89f4b49d864e7a36dbd9f387f5192d7  arrays-20261216T092829.245716Z.log
e212cae9d1a191a623745705e4b91f5024cb69e5d98476140bc3ad5741cb5e58  check-20261216-122828-838.log
94ba4651174f0547a6f990c477dc5033b9b1b599a368b13a7db615ef19b6d7d6  install-20261216-122819-420.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T092829.697721Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T092829.936369Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T092830.195614Z.log

## Alpha.95 Hexadecimal parameters (Windows x64, explicit detach passed)

Source 557a27b42094d5368da98b3c75f18b6bb5755224. Installed and tested DLL
ed86f12ad8a65978015aa909ae0fb19c9ba127bf29ad96440b7c63a3ba5784e5.
Hexadecimal parameters, deferred input and raw bytes passed with StepAPI 0 and 1.
All three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

58ea306973faf5cc4984b59ebfe4e094b38dd09edc578e1eaed2ba5f680559d4  arrays-20261216T093704.273713Z.log
51908514fbe795c9ee0b706adf941ac6bb011277a6af18479a9a9e8ef7700163  check-20261216-123703-854.log
1d733ecf9f036bd1564f98720f5a53e120feae18d49439def7aa5b65ca7127e0  install-20261216-123653-871.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T093704.737914Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T093704.982636Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T093705.233365Z.log

## Alpha.96 Raw binary parameters (Windows x64, explicit detach passed)

Source b5f74356837bec1a4ebfddd53a1b7c7f4fcbfab8. Installed and tested DLL
426b3235d41725d7e3cdbc9ee8b23e14ba98fc44d44233db845316df5b790b91.
203 PASS lines including raw binary limits, indicators and array retry in
both StepAPI modes. Three explicit detach cases exited 0. Implicit shared
descriptor release remains open. Log SHA-256 values follow.

68473b3ccdbec8956099318b6665eddbeff1769bf5b8cd2a359d7c35ee8cde0c  arrays-20261216T094648.472792Z.log
45952cf8e68a51de396a822bdab34df55d80ea485844f18885916d9e79bccfa7  check-20261216-124648-058.log
fc15fe4af52831d6e2e0422ed981f33ca1d1efac8e7870e1b5db7646fd24320b  install-20261216-124636-175.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T094648.949292Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T094649.197749Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T094649.452291Z.log

## Alpha.97 Text parameter lengths (Windows x64, explicit detach passed)

Source 815e95d4a87614cf16a12a593f62f115e83afb47. Installed and tested DLL
37b8d6c9a0f7ea516dc7747ba58f0650cf16ba191c09f0b74f0309e410bd8b63.
205 PASS lines including text length overflow and retry in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

7c3e8c3deb00b88eacd2e20c4882e290784bb7ab4bda1393418c703331c0cd18  arrays-20261216T095239.651622Z.log
7fd4586b201b2cc13fd69cc30170b215a27dd0a80b9409853983ef12c6a22775  check-20261216-125239-258.log
323aab22f4b842381b9b018a96f97cdbf80ecb01c08d3b8df849e855f4b70803  install-20261216-125230-081.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T095240.128712Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T095240.373817Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T095240.620728Z.log

## Alpha.98 Parameter widths (Windows x64, explicit detach passed)

Source ae520b4b27a6151184d48944dc38ef04255e6f37. Installed and tested DLL
5941103f1d6953b74043933eb9175dfc9649273293a4aebd6e3b75171732afc5.
206 PASS lines including 64-bit parameter size and buffer capacity.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

e161a7e3db9640fa453ea8628bcf847ad624ca924b2c73c9ade26e871649b494  arrays-20261216T095922.100348Z.log
d22fd6f4890aa6c222d44e3683c4e1280e6d3f010618198a998b22c0132e6ce0  check-20261216-125921-681.log
9556da045de5587fec78f7489237e6d9a0b59d9fe062981748ac2a7029a81692  install-20261216-125913-978.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T095922.580209Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T095922.825772Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T095923.074025Z.log

## Alpha.99 Column widths (Windows x64, explicit detach passed)

Source a4a5e90eed5b3097bdab0cc52ce258acda9fdd8d. Installed and tested DLL
28c1217515fb5ea34fe543d0617366fe823cefc9f13a99262f6ded84148d9c39.
207 PASS lines including 64-bit column capacity and descriptor rebind.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

b105d5df74c0034f0a17efcc04ba10a59a99e55347ef7ac9fca78eb61a0bbd8e  arrays-20261216T100550.375221Z.log
922b3192458a13aa239e309839931b9af4ff935197a976f1679391fdd42af7bd  check-20261216-130549-960.log
1b7d1550162aa17da943d8b5d14351b7d6d71e92dc335c532aae3e1cef10c9ea  install-20261216-130539-761.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T100550.853610Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T100551.154992Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T100551.400989Z.log

## Alpha.100 Datetime descriptor fields (Windows x64, explicit detach passed)

Source 93579f187b285d11c8b1688283530db06cb00a9b. Installed and tested DLL
b6e1cd61d930b74d6885f998186f053a805f57044bf2dcbc8ca021201d044476.
208 PASS lines including datetime descriptor fields, timestamp fetch and date input.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

994d0de1c706e445c55ac54b765b380524c2e0d486ffc1ed3eb28314edf306ef  arrays-20261216T101206.561968Z.log
58b5ac7ddb4427399be5228622564a6f6676f101013b0287b7c3ce1d1617a7fd  check-20261216-131206-172.log
a8021c98fa2cd3390156be7249d19bd4e8898aafbb0be64ab89a8ad09e6b7fef  install-20261216-131156-779.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T101207.030382Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T101207.277468Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T101207.524876Z.log

## Alpha.101 Parameter metadata (Windows x64, explicit detach passed)

Source 521eaa0c97ee6938ca69c2d1b08e439ec9afadd3. Installed and tested DLL
89265224c7e961db03f6125932626a3cae4010196ae852f2ab36575dfbe8879a.
209 PASS lines including IPD type names, signedness, rebind and truncation.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

0a094376f108fe3833ff7d4cc4d67ad1cd741246c821d97c128e8a321b99d5c6  arrays-20261216T102223.471981Z.log
23278a8faebc05c0fa4acb9febd429d1e9916ca7e3e89df26396adad6cfc820c  check-20261216-132223-043.log
42c4f34b90005ad3fabd7c8faa9405f33d343ccd997553f357a3a45e86cfdf6d  install-20261216-132213-864.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T102223.946964Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T102224.195525Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T102224.449061Z.log

## Alpha.102 Type catalog (Windows x64, explicit detach passed)

Source de105fae7dd236ad55f154d931bbf6e9c15292b5. Installed and tested DLL
14f499c652127122473ca22eb36d7f34117b5a17bf2c57e086d80293eceab709.
210 PASS lines including SQLGetTypeInfo datetime, numeric radix, BLOB
literals and concurrent catalog. Three explicit detach cases exited 0.
Implicit shared descriptor release remains open. Log SHA-256 values follow.

98662f1fba300e9984404a82ba81209e74435a26b9fd1568ede90600a9017cf2  arrays-20261216T102833.048980Z.log
ceaecc7f86994713066a3f8628ff210f2f22acd53d8c31232eac5dc29cc50ef3  check-20261216-132832-649.log
2cdba4b3245a1669d3cf6fbb9749555f99144eff6370940765da90942189eb38  install-20261216-132822-208.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T102833.532275Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T102833.820709Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T102834.073419Z.log

## Alpha.103 Column catalog (Windows x64, explicit detach passed)

Source 8f4c72f66ac8e9e75e60b1907bf67a5cb99a56f2. Installed and tested DLL
c2a4ec1306d5bd0a18c1179cdb2ca672c37d3da909a31ec6642c257a63029c54.
211 PASS lines including SQLColumns temporal subtypes, precision and octet
lengths. Three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

6944f2146faf8b0fae667e5d0e8f9d3df886aa75308e94bf617f13b19a94b934  arrays-20261216T103653.164525Z.log
209f9356932df02138190f9b37375ab4bbfd08feabb474a5189fb2ed40dc08e4  check-20261216-133652-738.log
6febf866a26cdd51aa3ead71a01bed94f3b0ca7db2d97610245b66d0dc3bbdab  install-20261216-133642-534.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T103653.645396Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T103653.898566Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T103654.149782Z.log

## Alpha.104 Column defaults (Windows x64, explicit detach passed)

Source 9d076d1b42df2602979de6475b5846e8265250c3. Installed and tested DLL
2d87fb5152655c3e52e19ef708dc085ad0ab07335b8652d11e36b39ac6234311.
212 PASS lines including SQLColumns defaults and schema round trip.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

1f976f2f0e2fe1330cbba263e093b5ef649bb86b7f975dfcc56147f44dea529c  arrays-20261216T104441.671063Z.log
1a5fa56dbba861f82232a39738ee2baa5e0e8d127c614c1a5a4f872fab6ac59d  check-20261216-134441-249.log
64ddb68cf0000d0d983f66b5179a61f0be7286e0c3253d6b5ff0a652baca20ef  install-20261216-134432-987.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T104442.167294Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T104442.423070Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T104442.685343Z.log

## Alpha.105 Generated columns (Windows x64, explicit detach passed)

Source 1031be6a0a2591ba70b6f369d3c2da77200d1357. Installed and tested DLL
0d1879c2c36c08cb429130009db5dcd04d797e1a7c648920cbb9bac9fd793491.
213 PASS lines including SQLColumns generated columns, filters and ordinals.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

61c08cb38639ab2478d794f5db23c747d5f6e75a5979300a3c3bf69f62e1603e  arrays-20261216T105211.429455Z.log
20c4f62829c6f397369f34c96cdd256c71d6d6a983ad5ea197318199d48ca03d  check-20261216-135211-005.log
8a24e346dfaa93c48d47285421ab4f203681da80ef366e527f8be594a0f64fee  install-20261216-135202-406.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T105211.926731Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T105212.182601Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T105212.442275Z.log

## Alpha.106 Generated column attributes (Windows x64, explicit detach passed)

Source dc2f88b26d4d493b3b63d98524e86e48851fe7ea. Installed and tested DLL
b7702ec5aeb5d51b6532cfaa9c3f039905dbd32c18b310d3f4692d48a737a84f.
214 PASS lines including generated column updatability, aliases and positioned
update. Three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

007f523a997ef9f0c639567aa08aa581a69ec59960c324611e4a1482f7584735  arrays-20261216T110105.022831Z.log
d82dd56d20bd9e82946b7ae2b061bcec3e4432d38f06e66d17bfa1ac9e89e7c5  check-20261216-140104-589.log
c360b363ee50ec26b5322020c20eea88ccf1723dc3615b0f1c2d3d96960c5f0c  install-20261216-140055-907.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T110105.529438Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T110105.787822Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T110106.044353Z.log

## Alpha.107 Result metadata (Windows x64, explicit detach passed)

Source 01b07fdafe1453fab2000da52478e03cf7d1db27. Installed and tested DLL
c067b4e8ce77092024fc08a7c6c1b28e510fb98df800cdc9fc6d164841e06548.
215 PASS lines including result nullability, concise and verbose SQL types.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

eb55a98d7d5a0202dc849f4fb8a21354a9f97f23cfa9b219a36198a98b2cea51  arrays-20261216T112724.180370Z.log
5975621dc1f80dbb2889786909eae34da5d435fe69e377682e5738c7b92b22c6  check-20261216-142723-745.log
78647f633d8ef51317c0b3d181a60fdaa4847e988b58826c88bef5ff0056b57d  install-20261216-142713-460.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T112724.779378Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T112725.044762Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T112725.300158Z.log

## Alpha.108 Column name lengths (Windows x64, explicit detach passed)

Source 81968b72d3ef8b17b3e9185fc3fef1613b29702d. Installed and tested DLL
e10614a16944a7933eb96f06c8474138e1fc50931ee37264b07ef7b932fcb043.
216 PASS lines including SQLDescribeCol length, truncation and retry.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

6c894986cf5a374562c4f150e511009f55f51226b63e03405780f40c977e9b7a  arrays-20261216T113350.054548Z.log
71fb06d8abbdaaeb570e54dd17ee2ca4d10a28a7322382026fc0ff1ba1876dc9  check-20261216-143349-627.log
af668b5b35dda99ae7e4faa0623d0a829981cb0552339087fc9bd3b5ed864ddb  install-20261216-143337-339.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T113350.557173Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T113350.824103Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T113351.082168Z.log

## Alpha.109 Column attribute strings (Windows x64, explicit detach passed)

Source 9222c0e84ef600ef867b0bde611dbbe9b8432952. Installed and tested DLL
ceddb07d220a722e9fa33b3aae346fc362ebcfa58baf6112adc6a58418e8c49b.
217 PASS lines including SQLColAttribute string lengths, truncation and literal
attributes. Three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

633a73d9f963eb8aae405df53ea17bcba71fce24f2274037ab5f4e6f1b8bfdc2  arrays-20261216T133941.369731Z.log
ef8ca4734a4cfd15c3a6f406a565d67866b4f3e3896a67443d9d641e0d84f213  check-20261216-163940-935.log
f932450aa6cf8f6fbd3657e45b5afd6e1f927a3c7a6733049ce92ab609cdeeb3  install-20261216-163927-430.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T133941.867777Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T133942.128856Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T133942.384773Z.log

## Alpha.110 Legacy column attributes (Windows x64, explicit detach passed)

Source c761f4fa4b899e79bfd26ae2d9881553891fc381. Installed and tested DLL
194defa95545796f28719d6420d1818eb33fa6fa2c682ce79f5eb1de24e7defd.
218 PASS lines including SQLColAttributes legacy name and label lengths.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

563e0946296e415635497a04384808cf64ca6b64592ed7f7b100e894ad6d150f  arrays-20261216T134736.156987Z.log
9a58e7a1031fe3e09bd5b860cfa61134cba9897341cf6fbf7331237854f38b71  check-20261216-164735-722.log
bc61aaac15c6a92cd3cb26527c6cf898ca3006166b47e7599cd63cc11faadcfe  install-20261216-164722-031.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T134736.647279Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T134736.914083Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T134737.171462Z.log

## Alpha.111 Result counts and lengths (Windows x64, explicit detach passed)

Source 201589959cb2bac9b142befd033d47d15d0f1849. Installed DLL
c51f7b13942e0ad526b1d3d3517653ed2232c9564ae714d2167c3563e2fea2f7.
219 PASS lines including column count and descriptor octet lengths.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

283009b0dc36e7fca9f4a1db6cda96937d2a83b30525664c43f8c5b12356d468  arrays-20261216T135535.573304Z.log
8db1a818d490619677de4d218e6250f9865e35b00c129095624a802da5276325  check-20261216-165535-153.log
a280954545ec36ba54d11ac851abcec116045060d568c86a413c4134d964c08b  install-20261216-165524-702.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T135536.077152Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T135536.333612Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T135536.601094Z.log

## Alpha.112 Binary display sizes (Windows x64, explicit detach passed)

Source e19722bb701f5cbfaf5523b026085761e52d889b. Installed DLL
46df4e8768ddfd8762bd47c74372b0f62c94ac0f4b77c0793dea60953b8092a3.
220 PASS lines including binary display sizes and byte lengths.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

2c3ff1a1aa74fbd622263a64c84cdd8bfce0324e5d40f90f2ec34b9132a777ac  arrays-20261216T140134.182995Z.log
a447171b5177a60161e6f7e89a8b572dc5e7eb24d1ce0f7a33048ef0f6201408  check-20261216-170133-774.log
fed8e1f6dbb192ad999da61d38dd4be24771e1c542a8221e2500aec59c030cb3  install-20261216-170121-294.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T140134.697552Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T140134.961821Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T140135.222238Z.log

## Alpha.113 Timestamp metadata (Windows x64, explicit detach passed)

Source 18f27cc744482b502991e8ff1ecc4794e42da944. Installed DLL
7385184f97b5d1196b6221ccfff8542594f98bc1f4e00ac21b4d713be9da52b0.
221 PASS lines including timestamp display widths and fractional precision.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

75c5b1ff14e3b9ad92edf622ac5e46a68bcc7490965bb103d82f2bb32e61bbbb  arrays-20261216T140910.392927Z.log
56c9ba59034ed8a50e75aaa663fe1fe854ab5baf7c18a21905e2dc3d5bf9d0f5  check-20261216-170909-973.log
f720a2e8437e7d86e9215481ebea9534db3ef1360b265a14a9e0c0bb61cd41e7  install-20261216-170900-380.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T140910.900126Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T140911.176425Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T140911.443877Z.log

## Alpha.114 Timestamp writes (Windows x64, explicit detach passed)

Source d98ca6b7c22bf68fa72b53328f16e8942d9519c6. Installed DLL
7c256b6b2427b7df6216581c62f9ce507b71680538982e79bfed3e725009c237.
223 PASS lines including timestamp writes in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

318e05de7a2e1687dc3eec931ede027cddff327373a2578638101a49f039ffa1  arrays-20261216T141937.135428Z.log
6ec5df7ddd0e0fa2bc1de0a2f79b98bb588a1983e2285e9ef45fcfefb68d2120  check-20261216-171936-718.log
2681afdfef94bf559d959f03c58fbcc43919ea9498970af4d06c0d50af80dd09  install-20261216-171927-453.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T141937.651903Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T141937.910622Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T141938.193643Z.log

## Alpha.115 Timestamp reads (Windows x64, explicit detach passed)

Source 10a547252f9f451d184cfd1c868f53a2c5e62cba. Installed DLL
dcc3bf0e822876db64ca87e4109cd05d4942773f4e8984cca6c051b9f8b35406.
225 PASS lines including timestamp fractions in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

48b0103b4e11ef7dae392617d3228947b2185c18ef93df675c82bae824f8cec7  arrays-20261216T142757.892306Z.log
ece33dd0a93b61ada0753ecc2ff6a89190e32a13482428a06847c30db74bdd98  check-20261216-172757-467.log
4d5d912710734b34630324325308f537dcb638b16efcd5fb7db6acf53687907d  install-20261216-172747-469.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T142758.410307Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T142758.669628Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T142758.928843Z.log

## Alpha.116 UTC offsets (Windows x64, explicit detach passed)

Source d22e2ce0ec26299c8e4111c545f98edf2dabb2f4. Installed DLL
c75cad7f770bee2b953ba323434c018d8853db4696a09f2cb82bc82c9e2af348.
227 PASS lines including UTC offsets and calendar boundaries in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

f68961b250d8f32c8f07cfa6ba476904d569d722874ff77fab27985fc3782af8  arrays-20261216T143652.351920Z.log
8b6fe0375eea2735c3114a552364d8d4558b5ad8fccaade94eb878d87fdd06a0  check-20261216-173651-930.log
8a99485a2a9642dfeab9954791d9384b46d74e8503ec0c08c3000adaf74f96b5  install-20261216-173640-520.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T143652.878256Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T143653.141442Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T143653.399668Z.log

## Alpha.117 UTC date and time (Windows x64, explicit detach passed)

Source 894182039d240c6e3f82c23fe8dd9da95b3f1602. Installed DLL
b4961b550f9ba3e3220e246211d24934d831c304780990dcc94e6d4fc5899817.
229 PASS lines including UTC date and time projections in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

de05ab843c343d4328e8e1d061d2725a1e5415f4621603b2f3977645d52988f2  arrays-20261216T144238.490161Z.log
1a1436921aec75e37907ed08f2585d5edb24d624881bd56edff6bceaa85f2f6f  check-20261216-174238-083.log
f7ad778275b415b367d4a0b56587ed6ac603e3d7cf32e8973a58463923c6dc62  install-20261216-174228-970.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T144239.008250Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T144239.275917Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T144239.540831Z.log

## Alpha.118 Mixed Julian and calendar values (Windows x64, explicit detach passed)

Source c4f91c4775456f2ba8567084a086cc7551648bc8. Installed DLL
ac91fcc03a0eb5463ecbf4a1d02b8d4941199bcd93ebc75c3248108523b98524.
231 PASS lines including mixed Julian and calendar values in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

b0f391a9370bb578fa5df524de44a0078fdbb3ab4c32c040bc3d7e06d8f7d209  arrays-20261216T144931.764147Z.log
b2a14028560c2d7f7cf20360538c4a48dc91fb7cfdd4aeaef9b1c9311fe0d97b  check-20261216-174931-319.log
2851258419ac74cec337ab478dca17f0975d1e84155e710c4281d0ea72503d16  install-20261216-174920-620.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T144932.289515Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T144932.554395Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T144932.817910Z.log

## Alpha.119 Integer Julian days (Windows x64, explicit detach passed)

Source fa3fc03328e6e35c052af6317b959041e2b89799. Installed DLL
b272149c98d59b8a11708822d3f6004c7d392f5eabffe37c2cd509ff2b26b604.
235 PASS lines including integer noon and compact dates in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

df14cb23cce92dafa3e84cccd567b75e667fb4558af3711e39e51eefc8e72dfd  arrays-20261216T145947.955568Z.log
28a8f59a6d2b93afd3db3e759052dbb0e71923d59862e9c01e9c72f5d49d07c1  check-20261216-175947-519.log
ffcee4213514ef606ed317c0a4087f2985ff15728ecc78afe364150d7d782bb4  install-20261216-175938-650.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T145948.489344Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T145948.762083Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T145949.025714Z.log

## Alpha.120 Compact timestamps (Windows x64, explicit detach passed)

Source faedd7173435f55def8e5242505367803d9d9b0a. Installed DLL
dd06ae4ff08d37875089d510fb8cc56eabbef732403c732880251bd22cc68e8f.
237 PASS lines including compact timestamps in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

87864afa501816469ee0a8c23a732a2df63c7e501beb42d16f447267dc23b6c2  arrays-20261216T150830.829902Z.log
af0d5f9b78a3f4da9a0d265eda0bbc60541c80cd4c1257f1673cad7fd759ec89  check-20261216-180830-408.log
952d0717dadbab19dbc0132ca24a5f08fabdd80755b6fba70a7537b167e0fe82  install-20261216-180820-967.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T150831.356485Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T150831.626110Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T150831.893936Z.log

## Alpha.121 Scalar functions (Windows x64, explicit detach passed)

Source 6ef9628e58daf7bb7e37baf2db8a86e06f57e516. Installed DLL
77e4d92b13cddc51a0167cbdaff0f5e3313f158355eaf6fec2657be62b5924fb.
239 PASS lines including scalar escape nesting and masks in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

2aad1fc43b7f5d0793a9bedce1349421e6d1ed5a67fccaec0fa4f0714ff8b24b  arrays-20261216T151557.683356Z.log
4f56b08ac45785c16114c93be10b077c0829ce41ecef61bda372a1cb8bb19b09  check-20261216-181557-247.log
89a03b31eb49bbe7027cd16f3ecd45b7147b0bb6c2ffbba4b2cbb31f04cd5965  install-20261216-181546-134.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T151558.211435Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T151558.475552Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T151558.744711Z.log

## Alpha.122 String functions (Windows x64, explicit detach passed)

Source 67a69b36a0107a757c1840a16c2e33d03e315917. Installed DLL
34314176265752d8c688335bd3a81df4425f3f30e9f32f2753eb50c1ab51b78c.
241 PASS lines including string slices and lengths in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

5142491b492f3c0d5b97280afd837aa512d7ae5d94ee7085b2a53a515408b4e4  arrays-20261216T152308.573000Z.log
57c64facf4a6cc036364acd03ad392eb9466e218d221b4e391bec488b045748d  check-20261216-182308-135.log
5fcd46e772c7e2660f2e7dfa1240b24f6e7c3a1e0c06c08091894f156eef4d9a  install-20261216-182259-991.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T152309.117012Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T152309.389998Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T152309.658191Z.log

## Alpha.123 String operations (Windows x64, explicit detach passed)

Source 90343654b41a5cf4af1e33e0283b837f78a71a8e. Installed DLL
9639f71fc503ebb52ad8cd533bddd27dc02148a90583441fd5d8cd9ec7809fed.
243 PASS lines including LOCATE, INSERT and CONCAT in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

b08e677261509628b155aabc905e4337b4abd6a04c6bce579ce8c941a2b95a6a  arrays-20261216T152937.898768Z.log
4b158f6292bbc00293bb62494fad23350c07c84673f933a84983c68a3bbccd9a  check-20261216-182937-494.log
efa4a5da01f3ddd0295b758ab5f4ea4ee5684be6d36b327fcb8a609bcc167f29  install-20261216-182928-171.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T152938.432907Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T152938.709056Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T152938.983046Z.log

## Alpha.124 String repetition (Windows x64, explicit detach passed)

Source 76b57f103f6199686e49c4a1c7362eb2a6da3afd. Installed DLL
5720b8fe94681ccb69b1c058ddba910108b87b25aa2b6517558eb22525e983bd.
245 PASS lines including REPEAT, SPACE and size limits in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

3f391b25d8eb764cf3111fb8e394400494bd333ee1134d2ed661530dea476da8  arrays-20261216T153618.070937Z.log
c847271e86f343f5d96f958444f63d70879569446a46fa1dbbc6a31e4c879ceb  check-20261216-183617-634.log
08419814fc69547eac2edce1d65facff583b81cd4bd09b9386f25bc44422bd84  install-20261216-183608-628.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T153618.607119Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T153618.875925Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T153619.148081Z.log

## Alpha.125 Numeric functions (Windows x64, explicit detach passed)

Source b64a9300ed970870f4d2288b04d7ca91798649c6. Installed DLL
123a1b8a7f51be4bd2ae4e578175dafed2b1fe1f5c86e28e67366f53790bf309.
247 PASS lines including math functions and numeric mask in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

f5fcf758581c175bb5dc231ae5c4829bf6fa7694e20cafb755091171ecefcdf1  arrays-20261216T154307.970062Z.log
c4d198a4d799e1fcf4209a9fe3052ac76aefa6d97e72554cdb540c8e786bc568  check-20261216-184307-536.log
66f9fc35f20e9910fd37e7358a37f5139d39a08cf19c20ada23c147238b7637a  install-20261216-184257-535.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T154308.503729Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T154308.796844Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T154309.085801Z.log

## Alpha.126 Additional numeric functions (Windows x64, explicit detach passed)

Source 6de7bb95e2eb716f1a0e95fc2b52440a30f4fb41. Installed DLL
a005528dffdb8becd45de560d260375a7fafedaf790c24ab06f31c66cbfd0df5.
249 PASS lines including MOD, ATAN2 and COT in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

9961c59cef4559f6e72d9854a48660694b50f43b558fa647377dd2853b710ccd  arrays-20261216T154926.123257Z.log
fe0a2c444a60951af5ccfdc51df94c319efc222b1d2e0fc1ef2dd54996150fc1  check-20261216-184925-695.log
ae97385d889ca0c83389af3fbafe7d876d26c54762f17543478a87e33f320b1b  install-20261216-184917-037.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T154926.654441Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T154926.922687Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T154927.199920Z.log

## Alpha.127 Numeric function coverage (Windows x64, explicit detach passed)

Source b5b48914ab57e38bd769debdf7f0c2c58c6683ac. Installed DLL
61f2117a0cb88062f8d01046e3b3ac67921445f01e4f100d4839d03e29fff3b1.
251 PASS lines including ROUND, TRUNCATE, RAND and all 24 numeric flags
in both StepAPI modes. Three explicit detach cases exited 0.
Implicit shared descriptor release remains open. Log SHA-256 values follow.

ee7be8374e9c5d2b4b53b9f086fb6aa3bf67e35995aefb464a6b3bbb60c369c4  arrays-20261216T155553.762017Z.log
af5625e0188180cc3ca1c76263511f532e1079d222811eb0af7de7f6473f2bfa  check-20261216-185553-314.log
1bca5ae56aa303c5368c9a2535990a4348974b42eda3af8bda440e02f6d288d7  install-20261216-185545-315.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T155554.299954Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T155554.572118Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T155554.854089Z.log

## Alpha.128 Calendar and clock functions (Windows x64, explicit detach passed)

Source f81672384d20bd4290515f765cbb38ef3653f05b. Installed DLL
a4f68219ce655d2ab656a765d2eb2864bb7618d835bea965aceb42c1abe68072.
255 PASS lines including calendar and clock functions with and without
JDConv in both StepAPI modes. Three explicit detach cases exited 0.
Implicit shared descriptor release remains open. Log SHA-256 values follow.

cf4bc895bdeb9ba3d2a4debaa5a48ea999b29fb0aba22da98d32e5b6c5195b1a  arrays-20261216T160305.975547Z.log
60666f7c4dd04ca381cca66ebfa1e256c36b809cba0740e17fd9b488a0ede2eb  check-20261216-190305-536.log
d3072d4a7d520947a2caf1a022d385c867a6808e7960b2540d496d8d76eacfcc  install-20261216-190256-411.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T160306.529908Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T160306.800639Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T160307.072489Z.log

## Alpha.129 EXTRACT (Windows x64, explicit detach passed)

Source 83ce31330c2ca8a96147f3f1432f396926c5edd9. Installed DLL
d1b404879f89f1dddca8094856acdddb05f35d941ddfaca87187903334d085f1.
257 PASS lines including EXTRACT and JDConv in both StepAPI modes.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

37912bd0951b41eef6d313b0f6a198444c986648ec956e43257fd4fbc4477aaa  arrays-20261216T161028.741610Z.log
c6e97a336b057ebd79f7d89783ced4f7219c71ba0e32be03b9e6a764a6b0aba3  check-20261216-191028-298.log
08679033b03f98ee5b4c10fc2a026a0224bcda750c7858eceb7a89ab46ffcb9b  install-20261216-191019-775.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T161029.265033Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T161029.538197Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T161029.811463Z.log

## Alpha.130 Local clocks (Windows x64, explicit detach passed)

Source 624ccc45f7e75dbc345f761cb980a577420bf747. Installed DLL
24bc68de12801c05474a46a4fd7d07f0c0cf5d3359d55cb63a28747b5d092ebe.
259 PASS lines including all six local clocks and native UTC in both StepAPI
modes. Three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

e428f594af67647b54eb97fc27d9232b3a12e904cf698dd8f21279b350578099  arrays-20261216T161907.359424Z.log
7c070d613a0dfb62a5865d9839e83bd144335cd64a0c0456d86ab4cb9cba09d1  check-20261216-191906-917.log
b64432f1398e01044681bba0fe2ce2e8608366c75b507ba5e1e2dca6f76584af  install-20261216-191858-259.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T161907.906265Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T161908.183149Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T161908.460204Z.log

## Alpha.131 Timestamp arithmetic (Windows x64, explicit detach passed)

Source a4a2572380350bf6f87538b72cf3e7eace7c2cf3. Installed DLL
5785734d3194d7d3498bcfbeecd110776cce99dfa9e499ba8741106054219665.
261 PASS lines including TIMESTAMPADD and TIMESTAMPDIFF for all nine
intervals and JDConv in both StepAPI modes. Three explicit detach cases
exited 0. Implicit shared descriptor release remains open. Log SHA-256 values follow.

f42ed56ec43d66a0d33c87c0fee8cd57440c0a3bb6ac3aadc4a7e53a67ac69f1  arrays-20261216T162633.007960Z.log
d712164e5054b4c7804c72dc9a8a972fa65c81f7c53eaf88ed4558abc199878c  check-20261216-192632-565.log
93eecd3acf6c23573af0af79244433aedf17c0e18994c9e5afe47a1a623e776d  install-20261216-192622-826.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T162633.545658Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T162633.815273Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T162634.090838Z.log

## Alpha.132 String functions (Windows x64, explicit detach passed)

Source df67b9544e67a1c71a2316b7d47e5e7e3ba3f3d5. Installed DLL
f1652d03c40b11791754866e90299427f7557d28f4de2be6d10be81731f77ff8.
263 PASS lines including all five new scalar functions and 24 string flags
in both StepAPI modes. Three explicit detach cases exited 0. Implicit
shared descriptor release remains open. Log SHA-256 values follow.

d135c0dfdbe49bccdb79175f383551fb85ce3bce98ac26ed40e95d140d85f4d2  arrays-20261216T163419.551327Z.log
91ced313d6f5732f2571cd29060547b32cdfe1fdfee040b345f998667b875ff9  check-20261216-193419-110.log
3b24b6410ca876d2667bec0b678a853262da20217a0ee8220d5eba1096f1793b  install-20261216-193407-984.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T163420.109001Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T163420.381391Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T163420.658368Z.log

## Alpha.133 CONVERT (Windows x64, explicit detach passed)

Source 04d7f38b24615b4bb35930e1b4665c506bd4ffc3. Installed DLL
7ede18834b03b6dacc9d2a86e7f7a88ef1eb9811cd4a82e9f6fd51569fbfe7f1.
265 PASS lines including CONVERT and all 22 source masks in both StepAPI
modes. Three explicit detach cases exited 0. Implicit shared descriptor
release remains open. Log SHA-256 values follow.

a476d0c33d0de109477683c99a721ea0d1b27bb5abfb2f06557847861015cbf7  arrays-20261216T164210.605861Z.log
66bd1d8485de2f994207030bee40954a7228621ca7b80e7a4dab6a20a7ba1905  check-20261216-194210-148.log
972efe2ced5b04523b439d56801198c81dd2e7415a539ba8c26cfdec67d7fa8d  install-20261216-194200-232.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T164211.174397Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T164211.448053Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T164211.730020Z.log

## Alpha.134 System functions and capabilities (Windows x64, explicit detach passed)

Source b36d0e6f56b6ed6dc9033edcfc31a082eb6802c6. Installed DLL
f78175adeaf660f8911eaecc198af76397c664203d23ab312099db13ccfd72a8.
269 PASS lines including system functions, subqueries, ALTER TABLE and
the three forms of SQLGetFunctions in both StepAPI modes. Three explicit
detach cases exited 0. Implicit shared descriptor release remains open.
Log SHA-256 values follow.

5b61ba69306bf9f250362c7929178bd299127aa912af23deaa9dd6589b2ecf6e  arrays-20261216T165059.649110Z.log
e361c9443602e25bb06746427266cd913526f847fa05b8a40ffcc386e98fffa7  check-20261216-195059-198.log
8cdb56376512de077d5d2dbeabffb97ebb1028ca031d867f58f8d032a0fa3590  install-20261216-195048-590.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T165100.216996Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T165100.491427Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T165100.781059Z.log

## Alpha.135 SQLGetInfoW lengths (Windows x64, explicit detach passed)

Source c81e0cab3271eed01c212a49516f1e3d086fd24c. Installed DLL
98dddc01c5664b97d5186ab502620a9ffdf12d681262b2fe7d64824f3c62aa4c.
270 PASS lines including UTF-16 lengths, truncation and diagnostics.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

abd91f25a23f2b9285edbf34f1ea38afb0205725f4f50de8e2d9def394c21dcc  arrays-20261216T170048.977093Z.log
7aa99567462989e9a9b83aa63e343c329a363929716b15769329e18833f06aec  check-20261216-200048-517.log
0740a247db5704ec9ea455f119842ac01635fba5585637caccbce790dc921d58  install-20261216-200039-108.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T170049.547791Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T170049.824684Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T170050.110677Z.log

## Alpha.136 Unicode database paths (Windows x64, explicit detach passed)

Source 21e3b0603e43ae900e43c2da21afa45b4fd39071. Installed DLL
e6b4a1044e39c78b0b3465d86ff17d6740c19cae6b1054fd5dac779c251586e8.
273 PASS lines including Unicode database path and marker via DLL and DM.
Three explicit detach cases exited 0. Implicit shared descriptor release
remains open. Log SHA-256 values follow.

40c8f08babea5f63a138fb1c42b84c012c1e51620c70169cc74aa1604681f948  arrays-20261216T171335.507452Z.log
ce5641b0f47c450b215fe0b57222ca578228966e5f1cf8a67979747dd8a8b2b7  check-20261216-201335-051.log
3ba1580334d039deed31c1557da37b833b5458fd78deaffa1cefd49df80305c5  install-20261216-201324-768.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T171336.181215Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T171336.461255Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T171336.738540Z.log

## Alpha.137 Unicode DSN setup (Windows x64, retest passed)

Source 74dcf7326f6c372deff50daa612e51fad2d7f371. Installed DLL
1e59bba027765aeee50fa36b14630b08efa194c6e1e7c3f1a6e7528d2e18240d.
Both runs read marker 1 and returned success from Configure. Both then
failed the literal registry path comparison before reading marker 2.
The operator confirmed successful Test database checks on both files.
The temporary directory had an 8.3 parent component. The saved spelling
was not logged, so a path alias is a hypothesis. Original log SHA-256:

6795cdd09388bed7bf4160b6599057c2cbc787c2ae592ee52e77a2b3969ec45d  arrays-20261216T172329.751673Z.log
320ae626071ac2ef6775f21e198326cc1ebb6630ee5ef00e6f60b1f2444f3a8c  arrays-20261216T172620.535019Z.log
961127a680f0828c8959432a90f4d575d9e7020fb15f49a08dd57f71e4278aca  check-20261216-202329-306.log
ab90d72d492291dc10aecce9e909b622dda443b0c51a68270b273b61810bc157  check-20261216-202620-136.log
7cedfb9c4ba304801f1559c1bd926157b7bf1d0506833297a23e9017f3929c5a  install-20261216-202313-427.log

Retest with the installed DLL and revised test_windows_arrays.py
--explicit-detach. Compare the exact Unicode leaf and file identity in
the registry and completed connection string. Save file 2, then select
file 1 and cancel. Require an unchanged registry string across Cancel,
markers 1, 2, 2 and the remaining explicit detach regressions.

R2 passed on the same DLL with test revision e1b95d8. The two paths
differed in spelling but resolved to the same file with the exact Unicode
leaf. Markers 1, 2, 2 confirmed save and cancel. All three explicit detach
cases exited successfully (277 PASS lines in the arrays log).

e39a9d7a0c7e3b862a2bf97742a37cc3285343c58123b71efb7cc3f7fed54e1f  arrays-20261216T173727.831608Z.log
e3bffc08af73e8b70667eb414decd66f1037ad62c541449527d40b3c0a0fdc37  check-20261216-203727-410.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T173845.941662Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T173846.224239Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T173846.502416Z.log

## Alpha.138 Unicode SQLBrowseConnectW (Windows x64, passed)

Run --explicit-detach. Check the two-step path and marker through both
the DLL and Driver Manager, direct truncation and embedded NUL, and a
registered temporary DSN pointing to file 2. Set CIS_TEST_DSN_DIALOG=1
only for the separate interactive save/cancel regression instead of the
automated DSN switch. Implicit shared ARD release remains excluded.

Windows x64 passed on 8776b21. Both browse routes and the registered
DSN returned the expected markers. The arrays log has 278 PASS lines.
All three explicit detach subprocesses exited with status zero.

cae1a101fd3bb54d4304abec31abf2984e61b93100a35b4f1dae57c0a40ebc28  arrays-20261216T180226.129319Z.log
c7a42fd36dc4de9d62728c0b3dcd09db3731249514e5cabfb7fe7996fb57e4c6  check-20261216-210225-664.log
bf27eb919389ba5f4c3b14e63e4eb410ca89d0f41533295c88ed77eb3f6ef3f6  install-20261216-210216-231.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T180226.812852Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T180227.106582Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T180227.390035Z.log

## Alpha.139 Wide connection input (Windows x64, passed)

Run --explicit-detach. Direct calls must reject invalid lengths and
embedded NUL with HY090, and unpaired surrogates with 22018. Reuse the
same handle with SQL_NTS and a valid prefix length. Repeat the Unicode
path and DSN checks through the Driver Manager.

Windows x64 passed on 2b36664 with 279 PASS lines, including wide
connection validation and reuse. All three explicit detach cases exited
with code zero. Implicit shared ARD release remains open.

6279474d5b082e7af155633d0faf266c5da7cea8b7c279e0f006e9d6974330e1  arrays-20261216T181227.762933Z.log
1fd694c2dc606511bd4081c065d9fc59100c9960035d90262ff3c0e162668af5  check-20261216-211227-318.log
cf0a764bf4080892d9434dfbca0b1fc96c726bdaa81a33fe097722fc2b2b5046  install-20261216-211202-626.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T181228.451295Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T181228.731341Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T181229.012912Z.log

## Alpha.140 Wide SQL text (Windows x64, passed)

Run --explicit-detach. Verify SQLPrepareW, SQLExecDirectW and SQLNativeSqlW
diagnostics, zero inserts after rejection, then exactly two matching rows
after SQL_NTS and explicit prefix execution under both StepAPI modes.

Windows x64 passed on 0d6fd0f. Both StepAPI modes passed the no-partial-write
and reuse checks. The arrays log contains 281 PASS lines. Three explicit
detach cases exited with code zero. Implicit shared ARD release remains open.

04dda24f9a59d116621c057594cd40be48b4e2c3e1c4e6c048347c4f1355309c  arrays-20261216T182047.674257Z.log
615689d0fd5796bdebfa9fa23ed8f99129a81ca78a64763a3fddc03daffc40b7  check-20261216-212047-226.log
6092b925114b01daf1ad928eaeff7c162a1bbffbc2daf55fca1fbd55739530e5  install-20261216-212036-053.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T182048.376971Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T182048.656537Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T182048.946542Z.log

## Alpha.141 Wide metadata and cursor names (Windows x64, passed)

Run --explicit-detach. Expect 114 direct diagnostic checks across 38 input
positions, then successful SQLTablesW and SQLColumnsW on the same statement
using an explicit UTF-16 prefix and SQL_NTS.

Windows x64 passed on 56572f7. The arrays log contains 282 PASS lines,
including 114 name checks and subsequent metadata reuse. All three
explicit detach cases exited with code zero. Implicit release remains open.

142948a1de7b39e47bb9b2e393b452a984042c5f441d029f49d03c10f4855a2b  arrays-20261216T184359.824364Z.log
00f3f1aa90b66c4cabd48f16e12312b9ceab79ab16e5a86d220abf95ab0fd9a4  check-20261216-214359-360.log
a27f7eae159e47ad32c2b0d7256a4f9ecd4f79b88c784666644b143c923e2cf2  install-20261216-214349-744.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T184400.595542Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T184400.888693Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T184401.172638Z.log

## Alpha.142 SQL_C_GUID result conversion (Windows x64, failed)

Run --explicit-detach. Verify SQLGetData and SQLBindCol through the DLL
and Driver Manager, both StepAPI modes, NULL and native GUID layout.
Direct cases include invalid text, unaligned output and row arrays.

The installed DLL matched the manifest and direct reads passed with
StepAPI 0 and 1. The first Driver Manager SQLGetData(SQL_C_GUID) returned
HYC00. Both SQL_DRIVER_ODBC_VER and DriverODBCVer still reported 03.00.
The remainder of the suite was not reached.

e4fd6d6a202c8cffb01dc91facd4de3619412d76ec020e3756f5daece82cff36  arrays-20261216T190010.633173Z.log
b7c621dce1a569e94bd1bd9c5afd93f447981ee65e6d046fd22e48169c9b2684  check-20261216-220010-169.log
1553909733148d4e7e40fd5f4dbe0fd2a750feac354f5192e023b7d70c0d99dc  install-20261216-215956-808.log

## Alpha.143 GUID through the Windows Driver Manager (Windows x64, passed)

Reinstall to update both DLL and registration. Check DriverODBCVer and
SQL_DRIVER_ODBC_VER via DLL and DM, then rerun the unchanged GUID read
assertions with --explicit-detach. Require all four DM runs and the full
remaining suite. Implicit shared ARD release remains open.

On 3cfe870 the x64 registration, direct driver and Driver Manager all
reported 03.50. Two DLL and four DM GUID reads passed. The arrays log
contains 288 PASS lines. All three explicit detach cases exited with zero.

93835f8590cacb2bc6300da370679109fb5b853f4c26f814055a40d49f93815e  arrays-20261216T191108.891872Z.log
8673d6c2c860ff1a56f8349ab718104c90ca6666836355f5bc07830bb1c3726e  check-20261216-221108-423.log
666d39dd63a51765f94d7f2db04ccc950ca38a3ab9987d0599b557ebca8e48ac  install-20261216-221057-308.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T191109.662957Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T191109.948204Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T191110.242795Z.log

## Alpha.144 GUID input (Windows x64, passed)

Run --explicit-detach. Require two direct and four Driver Manager GUID
parameter array and round-trip passes. Direct tests also cover SQL_C_DEFAULT,
data at execution, invalid conversions and SQLBulkOperations SQL_ADD.
The implicit shared ARD release case remains open.

Windows x64 passed on 8d2bd48. Both direct and all four Driver Manager
parameter arrays and round trips passed. The arrays log contains 294
PASS lines. All three explicit detach cases exited successfully.

04dd455db9f25191099d397e2808089a42bc36a396768267904fd4c5bdb4d4e9  arrays-20261216T192056.712428Z.log
2d4a3d65d33cbfd40ad5df4ba93513d763c247ca00e58424bedaddde586b36e5  check-20261216-222056-247.log
b5944a909e209c4e76a3b1ec40773387b7cd109dea9065edd67bdc351061b7ea  install-20261216-222043-410.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T192057.406601Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T192057.694588Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T192057.986694Z.log

## Alpha.145 Text input for SQL_GUID (Windows x64, passed)

Run --explicit-detach. Expect two DLL and four DM text SQL_GUID passes.
Check explicit lengths, SQL_NTS, NULL, lowercase storage, rejected input
without extra inserts, statement reuse and split SQLPutData. The implicit
shared ARD release case remains open.

Windows x64 passed on 0eb87a5. Both direct and all four Driver Manager
text SQL_GUID conversions passed. The arrays log contains 300 PASS lines.
All three explicit detach cases exited successfully.

2940fa3a12eba96185172b7550aedcd73fba3807ce11c0f2822b7205ccf7d0b2  arrays-20261216T192819.757610Z.log
e9f9df3e3dec4a839b027381123a3bbda447bc1b2a17baa9d466ef1c81770c2a  check-20261216-222819-318.log
597964de66b32aef86bd65fb30fb83f32c56502406175471350e4855c76ec8d1  install-20261216-222809-144.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T192820.528570Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T192820.817833Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T192821.112157Z.log

## Alpha.146 SQLDescribeParam and IPD (Windows x64, passed)

Run --explicit-detach. Compare parameter descriptions to the IPD for
unbound, rebound and reset markers via DLL and Driver Manager. Direct
checks include reprepare, optional outputs, invalid indexes and a
complete data-at-execution sequence. Implicit shared ARD release remains open.

Windows x64 passed on 2818433. Two DLL and four Driver Manager runs
passed parameter rebind, reset and fallback checks. The arrays log
contains 306 PASS lines. All explicit detach cases exited with zero.

a3692ed16cabe8b0e7cc2f36cf7e44debe19c8d24337a786445abada4b79dace  arrays-20261216T193751.614638Z.log
888017491fc5d30a0579bf73a4845ec42bc04ee47d5000897a32ccf1afd536f6  check-20261216-223751-159.log
649951722b4c60e38e3110a17df5e509b7f4ca7e22434fc117163742302fe52c  install-20261216-223739-704.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T193752.334983Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T193752.629726Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T193752.920630Z.log

## Alpha.147 IPD lengths and precision (Windows x64, passed)

Run --explicit-detach. Compare SQLGetDescFieldW and SQLGetDescRecW
with SQLDescribeParam using 13 target declarations via the Driver Manager
and 17 directly. Direct cases also exercise SQLLEN boundaries without
allocating a large buffer. Implicit shared ARD release remains open.

Windows x64 passed on 5d20cb4. Both direct runs passed 17 cases each
and all four Driver Manager runs passed 13 cases each. The arrays log
contains 312 PASS lines. All three explicit detach cases exited with zero.

8f7b2fe7577f7a4b4f6e942ad8f8a57488348bb0506f9d6ecc088dcc69e68675  arrays-20261216T195016.440107Z.log
785e6db299d8d87dcf9d3e7f99586a1491be5060856510f172ec92b2329b4876  check-20261216-225015-980.log
58e509c322f3fe3d8ca0241421fffb2c2491dcac7cc3423b844e676ca86e2f1d  install-20261216-225005-522.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T195017.148665Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T195017.448938Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T195017.746693Z.log

## Alpha.148 Parameter markers in ODBC escapes (Windows x64, passed)

Run --explicit-detach. Expect two DLL and four DM passes for eight SQL
statements each. Prepare and execute both original and SQLNativeSqlW
output with one parameter. Require ABS(-148) = 148 and unchanged source
text. Implicit release of a shared ARD remains open.

Windows x64 passed on 47db583. Both DLL and four Driver Manager runs
passed eight cases each. The arrays log contains 318 PASS lines.
All three explicit detach cases exited with zero.

0f0e9256d48af9d050a06bd299cfad295f372ad087d397ddd5e3f5b06b3d76d0  arrays-20261216T200019.784072Z.log
b3f96dec809e9cfe3d336d292ca77a64865c808730b6ae3a17db6666055b79e8  check-20261216-230019-331.log
9e656d012d87255635526c0e19a61043865bf0e697a9fe012ca33982269be6f1  install-20261216-230008-540.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T200020.525677Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T200020.819334Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T200021.110899Z.log

## Alpha.149 SQL comments and optional ILike translation (Windows x64, passed)

Run --explicit-detach. Check SQLNativeSqlW and execution with ILike off
and on, including comments after a terminator. Direct negative cases
reject additional SQL after a commented SELECT. The implicit shared
ARD release case remains open.

Windows x64 eac73e9 passed with 320 PASS lines, both ILike modes
through DLL and DM and both explicit detach orders. Log SHA-256:

821646639e5db14c4e1c1b1a2ba53d608632e04d54539c783c2ae63744d8c592  arrays-20261216T200750.594809Z.log
f8a25a680ab94a446b6be4eec8c10fc3dd27fac5d4789fca73bf6fd9d2ff553e  check-20261216-230750-130.log
c3bb3c00da275b358f02d2dcc7789670a08b9fc319a1a6af7873b959d7d9240b  install-20261216-230734-578.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T200751.409359Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T200751.703778Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T200751.994869Z.log

## Alpha.150 parameter count and recovery (Windows x64, passed)

Run --explicit-detach. Verify SQLNumParams through DLL and DM before
and after binding reset. Direct checks cover HY010 during deferred input,
failed translation, SQLite syntax error and successful reprepare.
Implicit shared ARD release remains open.

Windows x64 c2e2a1b passed with 326 PASS lines, SQLNumParams through DLL
and DM, all explicit detach cases and matching DLL hash. Log SHA-256:

3db978147883f591ec74b7495757e24b086889be916f6ab6ea08cd95f9ee9b8f  arrays-20261216T202113.124683Z.log
bfd36ca287653ffd0c29a61a093284fd634d2f6df8d1812b3d1d45322688d708  check-20261216-232112-664.log
5ceee913f56e7a6de9a3a95ae2a040b947940869cae08a0de8167f96f8d57ad7  install-20261216-232104-289.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T202113.858344Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T202114.151210Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T202114.446833Z.log

## Alpha.151 missing parameters (Windows x64, passed)

Run --explicit-detach. Direct DLL tests expect 07002 for missing bindings
in SQLExecDirect and SQLExecute, including a gap and SQL_RESET_PARAMS.
Binding the missing integer must allow retry without reprepare.
Implicit shared ARD release remains open.

Windows x64 26a6257 passed with 328 PASS lines, both missing parameter
checks, matching DLL hash and all explicit detach cases. Log SHA-256:

4317d6ac025fc312b99b0aa9e4d2b26565e29771f72fe98c432e4080535ccbdc  arrays-20261216T202601.126968Z.log
08adee47e657e7b5f90b31c29afd28627f94a6956c552896b9b4aa6d102a7fd7  check-20261216-232600-699.log
5213f50eaca7b259e315d33a38fcf7136545c56960a5840928b9e710dc043208  install-20261216-232550-977.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T202601.962993Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T202602.268348Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T202602.569349Z.log

## Alpha.152 SQL input validation (Windows x64, passed)

Run --explicit-detach. Direct DLL checks cover SQLPrepareW and SQLExecDirectW
with zero and invalid negative lengths, null input and reprepare after errors.
Implicit shared ARD release remains open.

Windows x64 a91f708 passed with 330 PASS lines, both SQL input checks,
matching DLL hash and all explicit detach cases. Log SHA-256:

86d5455c36d9692fd0cf18f8268d5c20892ea2cf95b09afc6338a9eee06f9931  arrays-20261216T203148.333024Z.log
2b2e18bb04389c10e93dbd661dac9e0f2572d50b9edb79a78d343f28eb56b7df  check-20261216-233147-889.log
a69308d41e5ffc8f296caa93696a1f155a372983ac28f4e6212347b944ee0fc6  install-20261216-233139-390.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T203149.075378Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T203149.365767Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T203149.664473Z.log

## Alpha.153 result metadata sequence (Windows x64, passed)

Run --explicit-detach. Direct DLL tests cover column counts, descriptions
and both attribute APIs before preparation, after invalid input, during
deferred input and upon recovery. Implicit shared ARD release remains open.

Windows x64 d3d7367 passed with 332 PASS lines, both metadata checks,
matching DLL hash and all explicit detach cases. Log SHA-256:

03fc6e173da9e3a58d88cc0d051d9abf942b5d8022642567d75211229337eb90  arrays-20261216T203736.595782Z.log
5477de5993c1a829a2c2079ad2703e82c538cd4b85bd97d7064293b689d87db2  check-20261216-233736-146.log
afaea73c9647065631e0c65d078ff115a2a9c06e9234c60a1dfe0a2b238c3d92  install-20261216-233726-605.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T203737.337069Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T203737.629032Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T203737.923638Z.log

## Alpha.154 statements without result columns (Windows x64, passed)

Run --explicit-detach. Direct DLL tests check zero counts and 07005
before and after INSERT, then 07009 and successful retrieval from SELECT.
Implicit shared ARD release remains open.

Windows x64 f819de0 passed with 334 PASS lines, both zero-column checks,
matching DLL hash and all explicit detach cases. Log SHA-256:

da96d8a3a6c8fa9c1bde7c899a62f3fa6c0a80ad0de4653424a47f73193e2718  arrays-20261216T204637.194376Z.log
599cd542a717a8d08e281a96b53b3dfee45dd0636b229ef177b5fa1bb986d944  check-20261216-234636-740.log
515432a657f84b8953d9564b4be2f887e82ebd8d445fa38fb649e178e74320b5  install-20261216-234626-791.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T204637.931023Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T204638.233701Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T204638.528703Z.log

## Alpha.155 result calls during deferred parameters (Windows x64, passed)

Run --explicit-detach. Direct DLL tests check seven result functions after
SQLExecute, SQLParamData and SQLPutData. Expect HY010, unchanged outputs
and a successful final fetch. Implicit shared ARD release remains open.

Windows x64 7b8fd6e passed with 336 PASS lines, both deferred result
checks, matching DLL hash and all explicit detach cases. Log SHA-256:

6c0dda4cd90c389029a6b3da85b55f58a07908d6f9e4fb79b959431137478e30  arrays-20261216T205204.452587Z.log
5a89874770ba15a12392adc1ab55732e440ae9faa1f15faa4431d54418906f4d  check-20261216-235204-009.log
6a56724a4ffbd15d92feed9922b86e4a4863e373253f328d443e88e9b09e5365  install-20261216-235152-685.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T205205.194461Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T205205.487594Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T205205.819573Z.log

## Alpha.156 statement changes during deferred input (Windows x64, passed)

Run --explicit-detach. Direct DLL checks exercise 19 calls at three stages,
verify HY010, unmodified outputs, the original token and final value.
Implicit shared ARD release remains open.

Windows x64 1cd31df passed with 336 PASS lines, both 19-call checks,
matching DLL hash and all explicit detach cases. Log SHA-256:

5261b7ff52276816795621f5c2c989ddb062b04f59ff71ad2cb678f80d96634e  arrays-20261216T205825.757780Z.log
03c9655319033efb3158537c61ffdaddb10faf1d27f6fcf6321d211737054675  check-20261216-235825-322.log
3ea98cb1c298253593fba60c4cb7e74ff181c3717628408ab83fd4f8dafe6eab  install-20261216-235815-183.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T205826.515255Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T205826.806201Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T205827.110006Z.log

## Alpha.157 catalog calls during deferred input (Windows x64, passed)

Run --explicit-detach. Direct DLL tests exercise 30 calls at three stages,
including 11 catalog functions. Verify HY010, successful SQLGetTypeInfo
on another statement, original token and final value.
Implicit shared ARD release remains open.

Windows x64 7227f8b passed with 336 PASS lines, both 30-call checks,
matching DLL hash and all explicit detach cases. Log SHA-256:

0bb4fc001fc50bfe6afaee7749b7137747e3fb5d63ce59c53d8ca3c55eaa1b20  arrays-20261216T210915.722813Z.log
3e920c2354061e7421d098d129ec4358e5efb8c4d2e6487dff6aeb2d205dc3a5  check-20261217-000915-268.log
c156d241abbef0bec9b2c220561b7e76907627f8c8ae81f46d45cfe364564bd1  install-20261217-000841-831.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T210916.525767Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T210916.821257Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T210917.130441Z.log

## Alpha.158 statement state and cancellation (Windows x64, passed)

Run --explicit-detach. Direct DLL tests cover 38 calls at three stages,
then verify cancellation, close, unbind, reset and reuse on the same handle.
Implicit shared ARD release remains open.

Windows x64 9f27ba5 passed with 338 PASS lines, both 38-call and cancellation
checks, matching DLL hash and all explicit detach cases. Log SHA-256:

2a287f3b8d11e89305d8fe86d18f8f0137ba23ad18871f9a9336c5d6a941d1fd  arrays-20261216T211730.092253Z.log
f6aebc4ac9a9148e01df14a78f8430b0dec18b94c0d5a101a92e703fa44c8dda  check-20261217-001729-623.log
8f44a9b9e8faecba5e0f5d4ff37f3ba535236a4a5ef909490868cd8377437b53  install-20261217-001718-056.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T211730.827659Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T211731.136835Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T211731.431517Z.log

## Alpha.159 shared descriptor reset (Windows x64, passed)

Run --explicit-detach. Direct DLL tests check peer SQL_RESET_PARAMS and
SQL_UNBIND during deferred parameter transfer, completion and cancellation.
Implicit shared ARD release remains open.

Windows x64 999157f passed with 340 PASS lines, both shared descriptor
checks, matching DLL hash and all explicit detach cases. Log SHA-256:

5caa3a088a248a633dc854140d6728b314a6027418c9f8861c990b173cd2f4d6  arrays-20261216T212424.780410Z.log
6f88bf538e9051f91ea572937424aaca4ce1e2b28bc95a9b9415587b7668d487  check-20261217-002424-312.log
fc37d614c960010b75d5348579afd75298ae2cf150bcff99dd8798b8e1d92b3a  install-20261217-002414-092.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T212425.532460Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T212425.830259Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T212426.133451Z.log

## Alpha.160 direct descriptor writes (Windows x64, passed)

Run --explicit-detach. Verify descriptor diagnostics for 24 APD/IPD
writes across three stages, shared APD header protection and editing
after cancellation. Implicit shared ARD release remains open.

Windows x64 4c56eb4 passed with 342 PASS lines, both APD/IPD checks,
matching DLL hash and all explicit detach cases. Log SHA-256:

f7017143440981e963b4d792bc274f3bf0bc638f0d15124990dc8ff3863bebb8  arrays-20261216T213245.167884Z.log
8897cf314abc9de66c97a108d5b8293a43b20337fa0d75c2d8904c5132504ef3  check-20261217-003244-692.log
33c3b59ef023fdcc550a0111ceea4e40cfb43aa107e9d72ddc8a16cd5f5dcc8e  install-20261217-003235-538.log
677c91535971ae6db24547ed4ba3f16cce377dafc699086c7544a814529a1fc0  release-both-20261216T213245.993385Z.log
4c6fc74cc1cd455eb85ebb37e9e7421459d9090e1e591bafcadac0f02b5c066b  release-first-20261216T213246.291535Z.log
712f5eaf0ccc027014bdb8c2e8bbc58aaa012d1b75b416cf8f25f63c577152df  release-second-20261216T213246.586527Z.log

## Alpha.160 focused shared ARD probe (Windows x64, reproduced)

Keep the installed 4c56eb4 driver. Run the diagnostic copy of
test_windows_arrays.py with --ard-probe in the verified candidate folder.
Three explicit controls and six implicit cases run in individual processes.
Compare the original case with idle statements, preloaded automatic ARDs,
reversed attachment order, reversed read order and a non-null length pointer.
Each child logs descriptor release and restored sizes. Active queries must
also return the original remaining rows. Inspect child logs even if the
parent reports a failure. A failing child alone does not identify a module.

On 4c56eb4 with the 9bf5451 probe all three detach controls passed.
All six implicit cases returned success from SQLFreeHandle and faulted
reading SQL_ATTR_ROW_ARRAY_SIZE on the first attached statement. Reversing
attachment moved the fault to statement 1. Reversing read order restored
statement 1 and row 31 before statement 0 failed. Idle statements failed
too. Disconnect and cleanup errors followed the first access violation.

0a6641a114b0b35eecb2c207f0d97288ae769b97a4468998f5c6f532636001e6  ard-probe-20261216T214431.009217Z.log

### Alpha.160 managed release and driver comparison (Windows x64, reproduced)

Run --ard-check on the same installation. Six managed cases explicitly
restore all successfully attached statements before release. Two isolated
comparisons use SQLGetInfo(SQL_DRIVER_HSTMT) before sharing to read the
driver's own ARD identities and array sizes on those same statements.
Expect distinct automatic descriptors, a common descriptor of size 2,
then the original pair of size 1. Check both via the DM and fetch 30/31.
The final comparison deliberately retains implicit release. Any failing
child fails the overall check. Keep --ard-probe for the original matrix.

ad879cf on 4c56eb4 passed seven cases. In compare-implicit the driver
returned both original ARDs and sizes 1 before the first DM attribute
read faulted. This isolates the failing path without identifying the
faulting module. Parent log SHA-256:
3304223bcdcad6a52f7470a35d3bebdcf83513c9e0e5aeec03fd0df628573db7  ard-check-20261216T215123.354417Z.log

### Standard release tracing (pending)

Run --ard-check on the trace build. Keep standard SQLFreeHandle semantics.
Compare synthetic connection traces for compare-safe and compare-implicit.
Count automatic ARD restorations during release and size reads entering
and leaving the driver after the two direct verification reads.

Both 2028a76 runs (220534Z and 225755Z) passed seven cases. The implicit
case failed after both original driver descriptors were confirmed.
No traces were produced because Windows reads Tracefile from the DSN.
Repeat --ard-check with parent-owned temporary user DSNs. Require a
nonempty trace before release and a restoration event after child exit.

3b57155 on 2028a76 produced both traces at 230636Z. Seven cases passed.
Implicit release restored two ARDs, followed by two completed direct
size reads. The first DM read failed before the next size marker.
The marker follows HSTMT_NO_PENDING_LOCK, so driver entry is not excluded.
Parent SHA-256 12e8f342897970cd65ec61c101da8cd5b8f4083805be05af4191473f5b9481b6.

### Native ARD reproduction (Windows x64, pending)

Build in the tests directory with
`x86_64-w64-mingw32-gcc -Wall -Wextra -Werror -O2 ard_native.c -lodbc32 -o ard_native.exe`.
Place its SHA-256 in native.sha256 alongside the client and test_native_ard.py.
Run the wrapper on trace-2028a76. The control must pass before implicit
release. Both statements must report size one. No direct driver calls,
bindings or SQL. A matching Windows event may identify the faulting module
but cannot rule out earlier incorrect state. Keep this issue open.

dea8165 on trace-2028a76, DM 03.81.22621.0000: explicit detach passed
both size checks and cleanup. Implicit release succeeded, then statement
zero failed its first SQLGetStmtAttrW with c0000005 in ntdll.dll
10.0.22621.580. No queries or bindings are required. The event identifies
the exception site, not which module called it. Native log SHA-256:
500679d877534c511265e392099bf41d90a40e0adb0750d2f48bb1388fadeb89.

### Native ARD module sequence (Windows x64, reproduced)

Build the revised client with
`x86_64-w64-mingw32-gcc -Wall -Wextra -Werror -O2 ard_native.c -lodbc32 -ldbghelp -o ard_stack.exe`.
List its SHA-256 first in stack.sha256. Run test_native_ard.py (distributed
as check_stack.py) alongside the client on the same installation. Compare
the control module sequence with the exception sequence, if present.
Only allowlisted labels are recorded. An incomplete stack is inconclusive.
Do not treat an explicit-only pass as standard release acceptance.

7dff3f5 on trace-2028a76, DM 03.81.22621.0000, 2026-12-16 23:15 UTC.
Explicit release passed both reads and cleanup. With implicit release,
SQLFreeHandle succeeded. The first SQLGetStmtAttrW for ROW_ARRAY_SIZE
on statement 0 raised 0xc0000005. From the client toward the exception,
three ODBC32 frames precede ntdll (10.0.22621.580). No CIS frame appears.
Both control stacks reached the client. This agrees with the earlier
missing size marker. The stack cannot establish which component first
created incorrect state. Keep the native reproducer for comparisons
across Driver Manager builds and independent drivers supporting shared ARDs.

874fd236711901cb5975b31b0b01a76f400dcdb8bbad020145b321d1be5cb9d1  stack-20261216T231500.906994Z.log
