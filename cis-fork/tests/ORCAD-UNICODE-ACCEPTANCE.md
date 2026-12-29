# OrCAD CIS Unicode search comparison

[Test index](README.md) · [Documentation](../../docs/README.md)

**First visit?** [Run one catalog or query](CAPTURE-TESTS.md) from a clean checkout.
Follow the [Windows language and font guide](../CAPTURE-LOCALES.md)
and [compatibility matrix](#capture-cis-compatibility-matrix). The later
sections preserve the chronological test record, including failed trials.

For the 0.12.0-alpha.4 [Japanese grid result](#japanese-grid-confirmed-on-alpha4)
and [configuration steps](../README.md#japanese-text-in-cis-explorer),
see the Windows x64 checks below.

For the earlier [RC1 Capture results](WINDOWS-EARLY.md#capture-and-recovery-on-rc1)
and [configuration guide](../README.md#capture-cis-251-on-windows-x64),
use the linked sections. The following entries document previous tests.

## Capture 25.1 x64 locale checklist for alpha.4

Run on a disposable Windows machine. Back up settings, close Capture,
use Win+R and `ms-settings:regionlanguage` for language preferences.
In `intl.cpl` set **both** Formats and Administrative > Change system
locale to the row below. Leave Beta UTF-8 off and restart. System locale
affects all legacy applications. Record the previous values to restore.
The Windows UI can usually stay English. Check the native ACP, user
and system LCIDs in session.log even if Get-Culture disagrees.

### Capture CIS compatibility matrix

These 14 Windows code pages were tested with Capture CIS 25.1 x64 and
sqliteodbc-cis 0.12.0-alpha.4 (0ee7773) on a disposable station.
The [CP949 follow-up on RC1](#native-cp949-searches-on-rc1) completes
trace coverage for **109 of 109 planned Contains inputs** across both
builds. Each row uses a separate read-only catalog with NoWCHAR=1,
OEMCP=1, ForceOEMCP=1 and UnicodeSearch=0. Results cover the fixture characters and Contains
filters only. They do not establish mixed-script support or safe writes.

**Z** places a database part directly. **P** places an existing library
symbol (DISCRETE R), followed by **Link Database Part**. **Yes** includes
operator confirmation. **Open** means the evidence does not establish
that route separately. Saved description bytes alone cannot identify the
gesture or prove correct rendering after reopening. ML numbers identify
fixture rows. Follow the links for the run details.

| ACP / runner | Windows format and system locale | Display and fonts | Contains search | Z | P | Saved properties and limits |
| --- | --- | --- | --- | --- | --- | --- |
| [932](#jp01-repeat-after-windows-restart) E / Placement | ja-JP 日本語 (日本) | Japanese UI on alpha.4, English on RC1. [MS UI Gothic grid](../README.md#japanese-text-in-cis-explorer) | [Q2, Q4 and Q6 passed on RC1](#native-cp932-font-trial-on-rc1) | Yes | Open | [JP01](#jp01-system-font-substitution-trial) readable after restart. Profile alone was unreliable. Four mappings fixed idle cells, [seven also fixed both tooltips](#japanese-tooltip-repeat-and-rollback) |
| [936](#cp936-repeat-with-matching-regional-format-and-system-locale) CN936 | zh-CN 中文(简体，中国) | Default | 6 filters passed | Failed | Yes | ORCIS-6184 persisted. [Link existing R](#cn936-linking-an-existing-symbol). Live ML-04 and ML-02 only in repeat |
| [950](#native-cp950-display-searches-and-property-transfer) CP950 | zh-TW 中文(繁體，台灣) | Default, widen Description | 8 passed including Big5 A5 5C B2 76 | Yes | Yes | Saved ML-05 via Z and ML-07 via P. Check footprint separately |
| [949](#native-cp949-question-marks-and-thread-locale-control) CP949 | ko-KR 한국어(대한민국) | Default, match both locales | [8/8 in Capture on RC1](#native-cp949-searches-on-rc1) | Yes | Yes | KR01 new values intact. Back up and relink old question marks. No reopen image |
| [1252](#western-europe-cp1252-and-central-europe-cp1250) CP1252 | en-US English (United States) | Default | é found two, Strasse none | Yes | Yes | EU01 saved € and ß. No separate reopen image |
| 1250 CP1250 | pl-PL polski (Polska) | Default, widen Description | č found two, Lodz none | Open | Open | EU-02 saved Łódź and Đakovo. Reopen image shows ML-04 only |
| 1253 CP1253 | el-GR Ελληνικά (Ελλάδα) | Default | σ found three, ς two | Open | Open | EU-03 saved four descriptions. Reopen image shows ML-05 only |
| 1254 CP1254 | tr-TR Türkçe (Türkiye) | Default | I and i matched alike. İ and ı differed | Open | Open | EU-04 saved four descriptions. Images precede final save |
| 1257 CP1257 | lt-LT lietuvių (Lietuva) | Default | 8 passed across Baltic rows | Yes | Yes | EU-05 reopened both routes with intact text |
| 1251 CP1251 | ru-RU русский (Россия) | Default | ё found two, Разъем missed Разъём | Yes | Yes | EU-06 reopened ML-04 via Z and ML-02 via P |
| [1255](#hebrew-tooltip-result-on-the-disposable-station) CP1255 | he-IL עברית (ישראל) | [177 trial](#reproducing-the-cp1255-font-test), seven mappings for tips | 8 passed, distinguish ם and מ | Open | Open | IL-01 saved four. ML-02 reopened. Check bidirectional text. No CIS grid tips observed |
| [1256](#arabic-cp1256-repeat-and-rollback) CP1256 | ar-SA العربية (المملكة العربية السعودية) | 178 trial, preserve existing mapping | 8 passed on repeat. Search recovered before font changes | Yes | Open | AR-01 reopened ML-06 and ML-08. Check visual order of 10k |
| [874](#thai-font-result-and-recovery) CP874 | th-TH ไทย (ไทย) | Tahoma 222 trial, preserve two mappings | ต้าน found ML-02, ตาน none | Open | Open | TH-01 repeat showed four descriptions. Idle cells and tips readable after trial |
| [1258](#vietnamese-cp1258-baseline) CP1258 | vi-VN Tiếng Việt (Việt Nam) | Default | 8 across runs. Verify Q1 EA F2 and Q2 F5 D2 in trace | Open | Open | VN-01 saved four. ML-08 reopened. Missing Q1 tone mark gives the same rows |

See the [European run records](#western-europe-cp1252-and-central-europe-cp1250)
for EU01 through EU-06. For Japanese use E for search and Placement for
property transfer. Start with local fonts. Charset numbers describe
machine-wide test substitutions. Use an isolated snapshot, preserve
existing mappings and [verify rollback](#switching-test-locales) before
switching locales. A readable edit control can hide a broken idle cell.

### Recheck of the archived alpha.4 results

The [portable procedure](CAPTURE-TESTS.md) is for new tests. The figures
below describe the original Windows station. They were recovered from
the 58 types session logs and their retained synthetic files. Nine attempts
stopped before a controlled case. The other 49 sessions produced 51 cases
because one tested A, B and C. All 51 database and DBC file hashes matched
their respective session logs. All 49 available SQL traces recorded
read-only opens with UnicodeSearch off. Two cases lacked a trace.

| Group | Controlled cases | Logs with cleanup and DONE | SQL traces | Distinct planned Contains terms in actual SELECTs |
| --- | --- | --- | --- | --- |
| A, B, C metadata experiments | 3 | 3 | 3 | Outside the legacy suite |
| Japanese D, E, Placement | 11 | 11 | 11 | 7/7 across E and D |
| Simplified Chinese | 9 | 9 | 9 | 6/6 |
| Traditional Chinese | 1 | 1 | 1 | 8/8 |
| Korean | 4 | 3 | 4 | 0/8, external controls only |
| Western, Central, Greek | 3 | 3 | 3 | 24/24 |
| Turkish | 2 | 2 | 1 | 8/8 |
| Baltic, Cyrillic | 2 | 0 | 2 | 16/16 |
| Hebrew | 9 | 7 | 8 | 8/8 |
| Arabic | 3 | 3 | 3 | 8/8 |
| Thai | 2 | 2 | 2 | 8/8 |
| Vietnamese | 2 | 2 | 2 | 8/8 across both runs |

Count one term per profile and query ID, regardless of retries. For the
48 legacy cases, compare the eight ordered rows with the generator.
Three CP936 variants differed only in SchematicPart, as intended. Match
literal Description LIKE filters in executed SELECT lines, excluding
prepare comments. Read-only replay of the matching synthetic queries
produced the expected IDs for **101 of 109** profile/query combinations.
The other eight lacked Korean UI trace evidence on alpha.4. Extra probes, including
Japanese substring controls, are documented in the detailed run notes.
Never execute arbitrary SQL from a submitted log.

Five session logs stop at the interactive prompt. The final DSN check is
unconfirmed for the Korean 162530, Baltic 220511, Cyrillic 223949 and
Hebrew 234154 runs on 2026-12-28 UTC and Hebrew 001447 on 2026-12-29 UTC.
This is missing cleanup evidence, not proof of a remaining registration.
Forty-two DBCs enabled Description transfer. The other nine were display
controls. A matching file hash or trace cannot confirm UI rendering,
placement or reopening. Use the matrix and individual observations for
those judgments.

The independent [Windows driver runs](WINDOWS-ACCEPTANCE.md#native-windows-cp932-results)
are separate. Re-reading their 14 retained databases on ACP 932 and
65001 matched all logged hashes, SQLite integrity and 920 tag/value
records (420 + 10 and 420 + 70). No private station files are required
to run the new generator.

### Native CP949 searches on RC1

Run `20261229-194146` used Capture CIS 25.1 x64, Windows build 22622,
Python 3.14.11, ACP 949, ko-KR format and system locale and English UI
(0409). The installed x64 DLL matched the [RC1 package](WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance).
The [runner at 1927551](https://github.com/Igorbunow/sqliteodbc-cis/commit/19275514ce78c646d989132a9769687a5cf9c068)
used the [Korean search procedure](CAPTURE-TESTS.md#3-run-one-interactive-case)
with all queries, default R, StepAPI=0, StrictOEMCP=0 and UnicodeSearch=0.
The optional template was the CP949 transfer DBC from the successful
alpha.4 run at 170827 UTC on December 28. Only the temporary DSN changed.
For a first run use the wizard in the procedure instead.

The ODBC control verified all seven VARCHAR(64) columns, 56 values in
CP949 and 56 in UTF-16LE, then the eight SQLExecDirectW queries. The
actual Capture trace contained one executed Description LIKE per planned
term plus an extra Resistor search (ML-01). The eight screenshots, exact
literals and independent read-only SQLite replay agreed on these IDs.

| Query | Input | CP949 hex | Visible and replayed PartNumber |
| --- | --- | --- | --- |
| Q1 | 전지 | C0 FC C1 F6 | ML-03 |
| Q2 | 전자 | C0 FC C0 DA | ML-04 |
| Q3 | 콘덴서 | C4 DC B5 A7 BC AD | ML-07 |
| Q4 | 전 | C0 FC | ML-03, ML-04, ML-06 |
| Q5 | 전원 | C0 FC BF F8 | No rows |
| Q6 | 힣 | C6 52 | ML-02 |
| Q7 | R | 52 | ML-01 only |
| Q8 | 커넥터 | C4 BF B3 D8 C5 CD | ML-08 |

The trailing byte 52 of 힣 did not produce a false R match. The grid
showed all eight descriptions. The Property Editor showed 한글힣 10k
in both the cell and tooltip and 전자 10k for ML-04. These images do
not identify the placement gestures or establish persistence after
reopening. The earlier KR01 observations still apply.

The database passed integrity and row checks. Database and DBC hashes
were unchanged. The runner verified removal of the temporary User DSN
and finished with `DONE capture`. The trace showed ten read-only opens
and nine close markers. The driver writes the marker before calling
sqlite3_close. This trace alone cannot establish whether all connections
closed successfully. Keep connection lifetime separate from search
acceptance. The RC1 result adds the eight missing UI terms to the 101
from alpha.4. It does not imply that every locale ran again on RC1.

### Native CP932 font trial on RC1

Capture CIS 25.1 x64 ran with the [RC1 driver](WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance),
Python 3.14.11 x64, ACP 932, both locales `ja-JP` and English Windows UI
(0409). The [tools at 1ff68e3](https://github.com/Igorbunow/sqliteodbc-cis/commit/1ff68e3032f12305e0b3b87262db5b72b005043f)
used four Japanese substitutions even with the default `tips` label.
Use `--profile base` now to reproduce this result.

Both [catalog runs](CAPTURE-TESTS.md#3-run-one-interactive-case) passed
56 bound fields each in CP932 and UTF-16. Both databases matched the
reference rows and passed integrity checks. Both DBC hashes stayed
unchanged and the runner removed both temporary User DSNs. The baseline
trace had five read-only opens and no searches. The second had seven
read-only opens and one executed Description LIKE per term. The SQLite
and SQLExecDirectW controls, Capture trace and screenshots agreed.

| Contains | Expected and observed rows |
| --- | --- |
| Q2 電子 | ML-04 |
| Q4 電 | ML-03 and ML-04 |
| Q6 電源 | None |

Before substitution the inactive Description cells and yellow tips were
garbled. After restarting with the four mappings, ML-02 (`Резистор 10k`,
wide spacing) and ML-04 (`電子 10k`) were readable in the cells. **Both
tooltips were still garbled.** The four GDI probes selected charset 128.
Requests for Segoe UI, MS Shell Dlg and MS Shell Dlg 2 with charset 0
still returned 0. These external probes cannot identify the font used
by Capture. Undo removed all four additions. After the second restart
both registry views matched the baseline and all 34 measurement lines
matched the original log. The recovery files were archived.

#### Japanese tooltip repeat and rollback

The [script at f7de88a](https://github.com/Igorbunow/sqliteodbc-cis/commit/f7de88a1fa4774b0fecd18ce1704a4d858ad840d)
passed the [five Windows steps](../CAPTURE-LOCALES.md#automated-font-trial)
with `--locale ja-JP --profile tips`. The baseline matched the previous
trial. Both locale settings remained `ja-JP`, ACP 932 and UI 0409.
This repeat checked saved Description values in Property Editor only.
It required no new catalog, connection, query or placement.

All seven names were initially absent in both registry views. The script
created seven `REG_SZ` mappings to `MS UI Gothic,128`. After restart all
seven GDI probes selected charset 128 for requests with charset 0. This
included Segoe UI, MS Shell Dlg and MS Shell Dlg 2. Each probe measured
the same width for CP932 and Unicode for both samples.

Both screenshots showed the expected text in the idle cell **and** its
yellow tooltip. The Japanese image showed `電子 10k` as expected for ML-04.
Its crop omitted PartNumber. The other image showed R5, ML-02 and
`Резистор 10k` with wide Cyrillic spacing. This confirms the combined
profile on this station. The minimum set of substitutions remains unknown.

Undo removed exactly the seven journaled values in reverse order. After
the second restart all seven were absent again in both views. All 34 lines
of the measurement log matched the saved baseline. The tool archived the
baseline and write journal and left no active trial. The rollback check
covers the tested registry names and GDI measurements.

### Historical alpha.4 station procedure

**Archive boundary.** The remaining procedures, kit names and checksums
describe past runs. To check a different driver build, use the
[selective runner](CAPTURE-TESTS.md) and its minimum driver requirement.
The old station layout is unnecessary for a new test.

The original station used `py -3-64 -I -B -X utf8` in PowerShell with
`capture_field_types.py` in a sibling folder
of `tests/cis-0ee7773` and selected the profile with `--only`. The [current
runner](CAPTURE-TESTS.md) generates its own catalog and expected results.

Use normal PowerShell. Leave the runner at READY. Remember the previous
DBC. Select the newly generated DBC in Options > CIS Configuration, click
OK and press Z on an active blank page. Compare the grid to Reference.txt.
Use Description > Contains with Terms.txt one term at a time. Include
both input and results in screenshots. On placement profiles follow the
runner prompts. Check idle, editing and tooltip text in Property Editor.
Save the disposable design, close and reopen without refreshing. Restore
the previous DBC, exit Capture and press Enter in the runner. Check Removed
and DONE. A PASS from the automated client alone does not verify the GUI.
Keep private designs, profiles and trace files outside Git.

## Original alpha.18 procedure

The first alpha.18 run on Capture 25.1 passed 12 direct queries, then
failed in configuration (ORCIS-6233 on PartNumber). The old fixture
lacked Value and exposed VARCHAR(64). The trace only showed metadata.
The corrected fixture uses TEXT, a separate Value and pre-created TMPPRTS.
The corrected mapping passed the six searches recorded below.

The original test used `run_orcad.py`, `make_orcad_unicode_fixture.py`
and `test_windows_odbc.py` together with the installed alpha.18 DLL
from `16ed1d1` and x64 Python on Windows.

Keep the process open. It owns two disposable read-only User DSNs with
OEMCP, ForceOEMCP and NoWCHAR enabled. It checks six queries per DSN
and enables per-DSN tracing for synthetic data only. Follow the printed
OFF, ON, OFF order. Start a fresh Capture process each time.

1. Create a new DBC per DSN using Component only. Map Part_Number to
   PartNumber and Value to Value at step 3. Assign SchematicPart to
   Schematic_Part, PartType to Part_Type and PCBFootprint to PCB_Footprint.
2. Transfer PartNumber, Value, Description and PCBFootprint at step 6.
   Select only Value as keyed at step 9. Save to the printed DBC path.
3. Filter Description by each prompted substring and enter the observed
   part numbers, 0 for no matches or ! followed by an error to stop.
   Reuse the first DBC for the final OFF check. Restore the original
   configuration before closing Capture. Press Enter when prompted.
4. Inspect logs/<session>/session.log, OFF.log and ON.log. Compare actual
   results to the six reference cases and inspect SQL before attributing
   any differences to driver behavior. Keep local traces out of Git.

## Capture CIS 25.1, alpha.18 16ed1d1, 2026-12-15

Session 20261215T141539.414858Z completed with unchanged fixture SHA-256
6ae77ccf4ba760fce8be0d2d914239c7e3b562b54b60738034411e472303925d.
Both DBCs mapped Value to Value and differed only in DSN and timestamps.
Explore showed five Resistor rows and one Capacitor in separate branches.
Check each branch separately. Query with Property Description and Compare
Contains issued a standalone Description LIKE predicate over Component
without a PartType restriction.

All six ON observations matched the reference. Both cases of the Russian
resistor term returned R001/R002/R003, ёж returned R001/R002, еж returned
R003, resistor returned R004/R005 and the absent term returned no rows.
Returning to OFF restored R002 alone for резистор. The first OFF pass
matched both resistor case variants in Cyrillic. Exclude its remaining
four answers: equality and Contains were both used for ёж and the final
three predicates are absent from the trace. Direct ODBC checks passed
six cases per mode. This session covers search only.

## Capture 25.1 path and write diagnosis (historical)

Use the 920ea23 diagnostic build and diagnose_cis.py alongside the fixture
generator, ODBC and trace helpers, and the verified prior synthetic OFF.DBC
as template.DBC. The template stays on the acceptance station. No working
configuration is copied. Run with py -3-64 -X utf8 diagnose_cis.py.

Compare a fresh connection after setup changes A to B against replay of
the completed A connection string. Inspect both Capture traces for database
source, actual file, pre-connect access request, stored and effective
read-only state, writes and SQLite errors. Keep the same DBC and DSN.
Check edits and creation only on the disposable databases. Collection
is not a pass. No access or database selection policy is changed.

### Capture CIS 25.1 connection replay (920ea23, 20261216T235153Z)

The saved DSN changed from A to B and independent ODBC updates succeeded
on both. Capture initially requested read-only access to A. After restart
all 14 Capture opens supplied a database path and ReadOnly=1, opened A
and reported read-only. Three had no application read-only request.
Both edit and add produced ORCIS-6190. Neither fixture changed.
Retest with a fresh DSN, the OrCAD CIS preset and Unicode search disabled.
Expect B after replay and verify edits and additions on disk, including
temporary part numbers. Explicit ReadOnly=1 must still prevent writes.

### Capture CIS 25.1 preset (8979bda, 20261217T002542Z)

Verified installed DLL hash and both profile switches. All 19 Capture B
opens used B with actual_ro=0, including 15 with app_ro=1. Explicit and
stored ReadOnly and UnicodeSearch controls remained read-only.
A retained six original components and no temporary links. B retained all
six originals plus TMP-1 through TMP-4 and four corresponding TMPPRTS
rows. TMP-4 contained TEST-900 and 33k. Capture supplied only four fields
for TMP-2, consistent with its three NULLs. Both integrity checks passed.
No Capture UPDATE was issued. The old edited counter counted a new 12k
part. Use --update-only for separate ODBC rollback and commit evidence.

### ODBC UPDATE on replay (8979bda, 20261217T005452Z)

The installed DLL matched the manifest. Both new connections requested
read-only access and replayed A, but opened B writable under the preset.
ROLLBACK restored B-R001 from 11k to 10k. COMMIT persisted 12k. All
other values matched the fixtures and both integrity checks passed.
This covers ODBC UPDATE separately from Capture's temporary part creation.

### DSN policies (8979bda, 20261217T005800Z)

Windows x64 passed 36/36 with the expected installed DLL. Both ANSI and
wide paths selected the expected database, including the Cyrillic filename.
Of 32 write attempts, 12 succeeded and 20 returned 25006. The trace shows
32 rollbacks. Both empty path checks returned 08001 and both missing files
with NoCreat=1 returned HY000 / SQLite 14. No fallback or file creation.
Both integrity checks returned ok and both original row sets were intact.

### Paired writes during live DSN switch (8979bda, 20261217T010132Z)

Windows x64 passed rollback, commit, edit and delete. The original open
connection continued to read A. All four replays opened B. A duplicate
Component key produced 23000 / SQLite 19 and the transaction rolled back.
The next three transactions committed. Full table comparisons included
Cyrillic, an apostrophe and Greek omega. Both final integrity checks were
ok, with six original components and zero TMPPRTS rows per file.

### Capture CIS explicit ReadOnly replay on alpha.352

On 2026-12-20 three traced SQLDriverConnect opens used the forced DSN
database, stored ReadOnly off, explicit ReadOnly on, Unicode search off
and actual read-only access. Two opens requested SQL_MODE_READ_ONLY.
The last open had no such request. The manager returned Y for
SQL_DATA_SOURCE_READ_ONLY and SQL_MODE_READ_ONLY for SQL_ATTR_ACCESS_MODE
before disconnect. No component write reached SQLite. SQLNumResultCols
before prepare returned S1010. Disconnect with the transaction still
open returned 25000. Neither diagnostic caused the open mode.

The manager masked the connection string. The driver identifies the
explicit option, but cannot tell whether it was saved by Capture or
set intentionally. The trace does not show the saved AdvisoryAccessMode
value. On alpha.352 the independent access-policy test confirmed that
a saved AdvisoryAccessMode=1 with an explicit ReadOnly=1 blocks writes
both with and without an access hint.

### Capture CIS connection replay on alpha.353

Run [test_cis_replay.py](test_cis_replay.py) with `--gui` on Windows x64.
A temporary User DSN first returns a completed string for A with ReadOnly=1.
After a switch to B the original two policies keep the replay read-only.
The third switch allows the same replay to write to B. The test covers
ANSI and wide calls, pre- and post-connect hints, noninteractive ConfigDSN,
both missing prerequisites, attempted connection-string overrides,
a DSN-less control, protected DSNs, Unicode search and rollback.
The GUI step selects OrCAD CIS and checks all three persisted switches.
The final wide SQL_DRIVER_COMPLETE call has no access hint. Independent
SQLite reads must find the edit and new row in B only. Both databases
must pass integrity_check. This script does not launch Capture.

Windows x64 passed on 2026-12-20 with edb77f7. The installed DLL matched
the manifest. The replay test passed with the preset. Independent reads
confirmed A retained 10k and B contained 22k and TMP-1 with 33k. Both
integrity checks passed.

### Capture CIS 25.1, ORCIS-6245 and BIGINT on alpha.354

The separate Capture trace on the types fixture showed SQL_BIGINT for
Integer64 and a four-byte SQL_C_LONG binding. The first SQLExtendedFetch
of the full EdgeTypes selection returned 22003 and Capture rolled back
before INSERT. The selected zero row did not limit that query. Three
rows exceed the 32-bit range. The same connection also reported
SQL_DATA_SOURCE_READ_ONLY=Y. Check write access independently.

Run [test_cis_bigint.py](test_cis_bigint.py) with the verified synthetic
types database and matching DBC in the transfer root. Only the disposable
copy and a temporary User DSN participate in writes. Enable BIGINT as
text on Compatibility when prompted. Expect the 32-bit negative control
to return 22003. Wait for READY before opening the generated EdgeText.DBC
in Capture. Add a temporary resistor with Value 33k, Description TEST-6245
and Integer64 2147483648. Restore the previous DBC and close Capture
before pressing Enter. Check the part, SQLite integer storage, TMPPRTS,
all five original rows and both source hashes. Native driver tests passed
for narrow and wide metadata.

Windows x64 passed on 2026-12-20 with 33ff17d. The installed DLL
matched the build. The four 22003 diagnostics belonged to intentional
SQL_C_LONG checks by the Python process. The Capture selection described
column 8 as SQL_VARCHAR(20), bound SQL_C_CHAR with a 256-byte buffer
and fetched the first row successfully. The INSERT also bound parameter
8 as SQL_C_CHAR and SQL_VARCHAR(20). Both INSERTs succeeded, the component
row count was one and SQLTransact committed. SQLite confirmed TMP-1,
33k, TEST-6245, 2147483648 stored as integer and its TMPPRTS link. All
five initial rows, source hashes and integrity checks passed.

Capture still issued seven SQLNumResultCols calls before preparation
with S1010. Its access hint produced 01S02 on five calls. Neither
prevented the commit. The temporary DSN had Unicode search disabled
and reported writable. The original test DSN had Unicode search enabled,
which independently forces read-only access. A successful text-mode
test changed both the reported column type and the cached DBC type.
It does not establish that the driver option is necessary.

### Isolate the DBC mapping on installed alpha.354

Run the same script with `--compare-dbc cis-33ff17d`. It creates a
fresh writable copy and a temporary User DSN with BigInt and BigIntAsText
both off. The driver must report SQL_BIGINT with precision 19. The control
checks SQL_C_CHAR, SQL_C_DEFAULT and SQL_C_SBIGINT, then expects 22003
for an explicit SQL_C_LONG. Leave the driver and DSN unchanged.

1. Open EdgeA.DBC in a fresh Capture session. Only the template DSN
   name changes. Create the same test part as above. Restore the previous
   DBC and exit Capture. Press Enter for success or type the error number.
2. Only after 6245 with unchanged rows and no temporary link, repeat
   using EdgeB.DBC. Only the cached Integer64 type and precision change
   relative to A. Use the same DSN, database and input values.
3. Verify the stored integer and temporary link on success. After two
   failures, COLLECTED means evidence only. Compare the manager trace
   for the actual SQLDescribeCol, SQLBindCol and fetch diagnostics.
   The driver trace alone cannot establish the requested C type.

On 2026-12-20 Capture CIS 25.1 completed this comparison on Windows x64
with driver 33ff17d and test 35b16a6. The installed DLL matched the
manifest. SQLColumns reported SQL_BIGINT with precision 19. The ODBC
control read all five rows using SQL_C_CHAR, SQL_C_DEFAULT and
SQL_C_SBIGINT. Explicit SQL_C_LONG returned 22003 as expected.

Both runs used the same writable database and User DSN. BigInt,
BigIntAsText and UnicodeSearch were off. Only DBFieldType and
DBFieldPrecision differed between the two DBC files for Integer64.
DBFieldLength stayed at 20.

| DBC | Type and precision | Result |
| --- | --- | --- |
| A | SQL_BIGINT (-5), 19 | ORCIS-6245, rollback, five original parts and no temporary link |
| B | SQL_VARCHAR (12), 20 | Both INSERTs committed, TMP-1 and its TMPPRTS link persisted |

SQLite confirmed 33k, TEST-6245 and Integer64 = 2147483648 with storage
class integer. All five original rows matched, integrity_check passed
and the original fixture and DBC hashes were unchanged. The continuous
driver log places a final rollback before B's first connection, even
though it falls at the start of the saved B excerpt.

The initial run had no Driver Manager trace. The 22003 in the Python
control log belongs to its deliberate SQL_C_LONG check.

### Capture CIS 25.1 bindings in two traced repeats

Both repeats used the same alpha.354 DLL and comparison script with
BigIntAsText off. For the unfiltered EdgeTypes query, SQLDescribeCol
returned SQL_BIGINT (-5), precision 19, scale 0 for column 8 in both
DBC configurations. The Driver Manager trace showed the following
calls from Capture, separate from the Python control.

| DBC | SQLBindCol target for Integer64 | First SQLExtendedFetch | Transaction |
| --- | --- | --- | --- |
| A | SQL_C_LONG, 4 bytes | SQL_ERROR, 22003, three attempts | Three rollbacks before INSERT |
| B | SQL_C_CHAR, 256 bytes | SQL_SUCCESS, two attempts | Two commits |

For both B inserts, Capture bound parameter 8 with SQL_C_CHAR as the
C type and SQL_BIGINT as the SQL type. Each database contained one
new TMP-1 with Integer64 stored as the integer 2147483648, one matching
TMPPRTS link and all five unchanged original rows. Both integrity
checks passed. The first script stopped on its console response after
the commit, so its FAIL is retained. Direct database checks confirmed
that write independently. The second script completed with PASS.

The differing C bindings explain this occurrence of ORCIS-6245. The
[SQLBindCol target](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlbindcol-function?view=sql-server-ver17)
is selected by the application. Loss of whole digits during
[numeric conversion](https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/sql-to-c-numeric?view=sql-server-ver17)
requires 22003. Keep the field-specific DBC mapping for this client.
The comparison did not isolate the two DBC attributes individually,
test the DSN option alone with A, or establish full-range Capture writes.

### Reproduce the DBC mapping and verify signed BIGINT I/O

The historical e1ecc99 handoff used the Python prototype alongside
[test_cis_bigint.py](test_cis_bigint.py) and its helpers. That folder used alpha.354.

The recorded package directory was `cis-33ff17d`. Set `$kit` to the verified
package directory name for the installed DLL on the acceptance station.

```powershell
py -3-64 -X utf8 .\test_cis_bigint.py --verify-only "$kit"
```

This mode checks the DLL against the existing package, verifies that the
generated DBC matches the B mapping with the original DSN name, and uses
DSN-less connections to a private database copy. It needs no Capture or
registry changes. Expect two deliberate SQL_C_LONG overflows (22003),
14 exact results, a successful rollback and PASS CIS BIGINT in
`logs/<UTC>/bigint.log`. Run `py -3-64 -X utf8 .\test_dbc_bigint.py` for
the separate offline DBC checks.

The local direct ODBC test passed both SQL_C_SBIGINT and SQL_C_CHAR
input to SQL_BIGINT, with SQL_C_SBIGINT output. The seven cases per
binding include both signed 64-bit limits, -2147483649, zero, 2147483648,
9007199254740993 and NULL. The test checks the indicator and SQLite
storage class for every result. The generated DBC matched the verified
copy byte for byte. These round trips exercise the ODBC client in the
test script. The traced Capture writes above cover 2147483648.

Windows x64 run 20261220T141331.342546Z passed on alpha.354. The DLL
and script hashes matched. Both intentional 22003 cases, all 14 round
trips and rollback passed. Independent checks found five original rows,
zero TMPPRTS links, integrity_check ok and the exact verified B mapping.

### Native DBC programs in alpha.355

The [native CLI](../tools/dbc/README.md) replaces the prototype. Current
test_cis_bigint.py expects cis-dbc.exe in the candidate package or an
explicit `--converter PATH`. The Windows helper runs the new CLI tests and
checks the mapping against the verified B hash before the ODBC checks.
The converter is independent of the optional DSN-wide BIGINT flag.

GTK 3 and the 32-bit WinAPI program under Wine in XP mode saved byte-exact
copies at 640x480. In an isolated Wine test using dummy files and a
private registry key, all eight combinations of optional NSIS sections
installed and uninstalled the expected files, retaining user files.
The fixture declares CIS Version 17.2. These results do not establish
execution on real Windows XP or in Capture 17.x.

Windows x64 run 20261220T154408.784491Z passed on alpha.355 (40507e9).
Two previous runs checked for an installed driver after manual removal of
alpha.354 and stopped because installation had not been requested. The
successful run matched the DLL hash and the default component selection
(driver and SQLite shell). Both portable CLI builds passed six tests each.
The x64 CLI produced the verified B mapping. Both expected SQL_C_LONG
overflows, 14 exact BIGINT results including NULL, rollback and integrity
checks passed. The source database and DBC hashes were unchanged. Neither
installed DBC component nor the Windows GUI was exercised in this run.

### Windows x64 follow-up on alpha.355

On 2026-12-20 Windows PowerShell 5.1.22621.436 ran the scripts from
7cbb037 against package 40507e9. All eight handoff files matched the
commit. At 18:59:25 [Install-CIS.ps1](Install-CIS.ps1) with `-VerifyOnly`
confirmed the installed CIS x64 version, ODBC 03.80 and DLL SHA-256
`2823e34d0cfd1366e8e0d6be674de7cb558d8067e130d95d1e0cc0c0a26a057d`.
The package passed its manifest checks. Neither wizard ran.

At 18:59:38 [Test-CisUpgrade.ps1](Test-CisUpgrade.ps1) passed all 26 cases.
The 20 recorded exceptions correspond to expected refusals. The simulation
checked wizard order, cancellation, delayed cleanup, a locked DLL, stale
registration, version checks and changed files. A real upgrade through
both wizards remains to be tested with the next package.

The operator confirmed the Windows GUI worked. Its output at 19:05:31,
`CIS_TYPES_Integer64.DBC`, matched the verified B mapping byte for byte
(7,962 bytes, SHA-256
`a01f93c801f9e4574725b37f6f63d5670b8bbf785222dd486ab3cb1bb76028cb`).
It also matched the CLI, GTK and Wine outputs. Only `EdgeTypes.Integer64`
changed in the copy. DBFieldType changed from -5 to 12 and DBFieldPrecision
from 19 to 20. DBFieldLength was already 20. The original DBC and database
retained their recorded hashes.

### Scripted upgrade to alpha.356

On the acceptance station, put the two architecture builds of the DBC
tools in the package, with the x86 files under `win32/`. Keep the original
`CIS_TYPES.DBC` and `orcad_cis_types.db` fixtures in the transfer root.
Ship [install_cis_acceptance.py](install_cis_acceptance.py), Test-DBC.ps1,
CisPackage.psm1, test_dbc_bigint.py, test_cis_bigint.py, test_cis_replay.py
and test_windows_odbc.py together in the candidate test directory.

After closing clients, run the Python helper with 64-bit Python and the
SHA-256 of the package manifest as its only argument. The helper records
the old DLL hash, creates a disposable User DSN and snapshots its values
before starting Test-DBC.ps1 with installation enabled. No application
ODBC connection is held during removal. To exercise component changes
on the alpha.355 default installation, confirm the SQLite shell alone is
preselected among optional items, then select both DBC tools as well.

Check the new hash and component log. The same DSN must retain its
settings, return read-only status and read the original test row through
SQLConnectW and SQLDriverConnectA. A separate disposable DSN runs the
alpha.353 replay checks without Capture. Expect `PASS CIS installation
and replay` in `logs/<UTC>/upgrade.log`. An absent registration or a rerun
on the same DLL does not demonstrate an upgrade.

Local checks covered 34 PowerShell cases. An isolated Wine run with
dummy payloads and a private registry key covered all eight component
selections, the default and four invalid inputs. It checked installed and
removed files and retention of user files.

Windows x64 passed on 2026-12-20 at 16:28:48 UTC with scripts f0dd110.
The first run stopped before removal when Windows PowerShell evaluated
the candidate path too early. On retry, both wizards exited with code 0.
The DLL changed from 40507e9 to 734905e. Setup received selection 1
and installed the shell and both DBC tools. All 16 temporary DSN values
survived. Both connection routes reported read-only. The two CLI suites
passed six cases each, the B mapping matched, and all 14 BIGINT results
and rollback passed. Independent SQLite checks found UPGRADE at 10k,
A at 10k, B at 22k and TMP-1 at 33k in B only. The EdgeTypes copy had
five rows and zero TMPPRTS links. All four integrity checks returned ok.

### Scripted upgrade to alpha.357

The Windows x64 run at 20261220T191720Z used 349c04c and the
alpha.356 procedure above with `--joins`. The previous DLL matched
734905e. Both wizards exited with code 0. Component selection 7
carried over the SQLite shell and both DBC tools. The installed
DLL matched the local alpha.357 package. The temporary User DSN
retained all 16 settings, both connection routes reported read-only,
and cleanup succeeded.

Both portable DBC suites passed six tests each. The verified B mapping,
14 exact BIGINT results, both expected 22003 overflow diagnostics and
rollback passed. The original database and DBC checksums were unchanged.
The EdgeTypes copy matched the original database byte for byte.
Independent reads found UPGRADE at 10k, A at 10k and only B at 22k
and TMP-1 at 33k in the second replay file. Integrity checks passed on
all six closed files, including both databases used by the
[3,500 join and catalog checks](ODBC-ACCEPTANCE.md#longnames-and-catalog-metadata-on-alpha357).
The replay used ODBC calls without launching Capture.

### Live Capture CIS 25.1 on alpha.375

The Windows x64 upgrade to 88c22a8 passed on 2026-12-21, including
the native DBC converter, BIGINT rollback and [cursor close tests](ODBC-ACCEPTANCE.md#cursor-close-on-alpha375).
Live Capture acceptance passed on the same build. Keep the installed x64 driver and
CLI. Use [test_capture_live.py](test_capture_live.py) with test_cis_bigint.py,
test_windows_odbc.py, test_windows_trace.py and make_orcad_unicode_fixture.py
in a new test directory. In its matching acceptance directory supply the
verified synthetic CIS_TYPES.DBC, orcad_cis_types.db and the alpha.18
Component mapping as template.DBC. The script checks their hashes.

From the new test directory run the following command in Windows
PowerShell as the same user who runs Capture. Use a disposable project.
Record the original configuration file before selecting a test DBC.

The recorded package directory was `cis-88c22a8`. Set `$kit` to the verified
package directory name for the installed DLL on the acceptance station.

```powershell
py -3-64 -X utf8 .\test_capture_live.py "$kit"
```

1. At READY A open Switch.DBC in Capture. In EdgeTypes / Resistor enter
   the PartNumber of the Zero row in PowerShell. Expect A-N-003. Leave
   this DBC selected, exit Capture completely and press Enter. In the
   temporary DSN dialog use General / Browse to select B.db and save.
2. The script checks that a connection requesting A with ReadOnly=1
   reads B writable under the three explicit compatibility policies.
   Native SQL_BIGINT and SQL_C_SBIGINT remain in use for the controls.
   Only the copied DBC maps Integer64 to text. At READY B reopen the
   same configuration. Verify B-N-003 before starting New Database Part.
   Create one temporary resistor with symbol R, footprint RES_0603,
   Value 33k, Description TEST-375, Integer32 123, Integer64 2147483648,
   RealValue and DecimalValue 1, and Текст64 set to Ёж. Restore the
   original DBC and exit Capture before pressing Enter.
3. At READY U select Search.DBC on the second, read-only User DSN.
   For each prompted term query Description with Contains. Enter the
   observed part numbers separated by commas or 0 for an empty result.
   Restore the original DBC, exit Capture and press Enter.

Expect `PASS CAPTURE LIVE switch, BIGINT, Unicode and cleanup`. The
timestamped log directory contains the session log, three driver traces
and the disposable databases. The script checks actual file selection,
access mode, the two INSERTs and commit, the matching TMPPRTS link, all
original rows, integer storage, six LIKE predicates and source hashes.
At an error enter the ORCIS number or ! and follow the cleanup prompt.
Keep the logs and generated fixtures out of Git.

#### Verified run on 2026-12-21

Capture CIS 25.1 passed with the x64 driver from `88c22a8` and scripts
from `8fe022d`. Both working DBC files matched the expected copies.
The original fixtures were unchanged. All three database integrity
checks passed and the script removed both temporary User DSNs.

* With the same User DSN and Switch.DBC, the operator read A-N-003
  before Browse and B-N-003 after saving and restarting Capture. Only
  B gained TMP-1 and one matching TMPPRTS link. Every original row
  matched, including both signed 64-bit limits. TMP-1 stored 33k,
  TEST-375, Ёж and the integer 2147483648. Capture created a new part.
  Editing an existing one remains untested.
* The scripted reconnect explicitly requested A and ReadOnly=1 and got
  writable B. The six live post-connect read-only requests on writable
  connections produced 01S02. These calls do not prove that Capture sent
  the same connection string as the script.
* The separate Unicode DSN opened read-only five times. All six
  Description Contains predicates matched the operator's results.
  Both резистор and Резистор returned rows 001–003, ёж returned 001
  and 002, еж returned 003, resistor returned 004 and 005, and
  несуществующий returned no rows. The search database was unchanged.

The Windows manager trace contained 1,061 Capture calls and 492 test
calls. The two 22003 failures came from deliberate SQL_C_LONG controls
in the test. All 13 Capture S1010 diagnostics followed SQLAllocStmt
with SQLNumResultCols before preparation. Capture continued in each
case. Four one-byte SQLGetData requests produced 01004 and immediate
successful reads of the complete Capacitor or Resistor value.

With BigIntAsText off and only Integer64 mapped to VARCHAR(20) in the
DBC, Capture selected three different paths for that field.

| Operation | C binding | Observation |
| --- | --- | --- |
| Filtered Resistor list | SQL_C_DOUBLE | Bound before SQLExecute, five rows via SQLFetch in both databases |
| Unfiltered query during creation | SQL_C_CHAR | 256-byte buffer, successful SQLExtendedFetch |
| INSERT parameter 8 | SQL_C_CHAR to SQL_BIGINT | Row count 1, successful SQLTransact commit |

The trace shows buffer types. It does not establish exactly what Capture
displayed for the largest values. A local replay using the native driver
confirmed that binary64 represents 9007199254740993 as 9007199254740992
and 9223372036854775807 as 9223372036854775808. Both SQL_C_CHAR and
SQL_C_SBIGINT returned all seven boundary values exactly. Do not rely
on the numeric list display for exact identifiers above 2^53.

#### Installed files and precision follow-up

Use [Test-DBC.ps1](Test-DBC.ps1) without `-Install` on the same x64
station. Pass the package directory name as `-Candidate`, the SHA-256
of its SHA256SUMS as `-ManifestHash`, and `-ExpectedComponents 7` for
the shell and both DBC tools. For `-DocumentsHash`, pin the SHA-256 of
`acceptance/<test directory>/DOCS.sha256` containing the four mandatory
document hashes from the original build. An uninstaller path and file
existence check does not run or verify the contents of the uninstaller.

Expect both portable converter suites, registration and document hashes,
the installed component selection, seven precision comparisons, exact
BIGINT transfers and rollback. The test uses a disposable database copy
without creating a DSN. Keep the PowerShell transcript, both converter
logs and the timestamped BIGINT directory under `logs`.

Windows x64 run `20261221T013827.882854Z` passed using tests from
`0402a1f` and the installed alpha.375 from `88c22a8`. No wizard ran.
ODBC 03.80, usage count 1, the uninstall path, driver digest, all four
document digests and component selection 7 matched. Each portable
converter passed six tests. The installed converter reproduced the
verified DBC mapping byte for byte.

All 14 parameter transfers and seven precision comparisons passed.
The INTEGER and text targets preserved both signs of 2^53 + 1.
The double target rounded them to ±2^53 and rounded INT64_MAX to 2^63.
The latter also occurred when requesting a double with BigIntAsText
enabled. Changing the reported SQL type cannot make that C buffer exact.
Both expected 22003 refusals came from SQL_C_LONG. After rollback the
database matched the original file byte for byte. An independent
integrity check found the five original rows and no temporary links.

### Capture display and existing-row check on alpha.375

Use [test_capture_precision.py](test_capture_precision.py) with the same
installed x64 DLL and DBC CLI. Supply the verified synthetic
`orcad_cis_types.db` and `CIS_TYPES.DBC` in the matching acceptance
directory. Include the live Capture test and its dependencies. Use a
disposable schematic. Record the original CIS configuration path first.

The recorded package directory was `cis-88c22a8`. Set `$kit` to the verified
package directory name for the installed DLL on the acceptance station.

~~~powershell
py -3-64 -X utf8 .\test_capture_precision.py "$kit"
~~~

The script creates a private file and temporary User DSN. A parameterized
ODBC UPDATE changes Description on an existing 47k resistor. The test
checks row count and reads the key and integer before rollback. A second
transaction commits the same change. After each disconnect an independent
SQLite read checks integrity, all tables and the integer storage class.
These controls finish before enabling the Capture trace.

1. At READY MAIN select Edit.DBC in Capture. Confirm the 47k PartNumber
   from EdgeTypes / Resistor and enter the displayed Integer64 values for
   47k and Maximum. Use ? for an unreadable value. The underlying integers
   are 9007199254740993 and 9223372036854775807.
2. Choose E only if a command edits the original database row. Choose D
   for an existing-part derivation with a new temporary number. The
   [CIS 17.2 guide](https://www.scribd.com/document/484488900/OrCAD-CIS-17-2-User-Guide-cisug)
   describes Derive New Database Part in the Explorer Edit menu. Command
   availability in 25.1 requires confirmation. If neither action is
   available, use N, capture the menu and leave the database unchanged.
3. For E or D record the prefilled Integer64. Change only Description
   to CIS-EDIT-375 and save once. Do not retype or correct the integer.
   Restore the original DBC and exit Capture before the cleanup prompt
   is acknowledged. A derived part requires its own TMPPRTS link, an
   INSERT and unchanged originals. An edit requires UPDATE and exactly
   one changed description. Neither a copy nor browsing counts as an edit.
4. For imprecise or hidden digits, READY TEXT requests one comparison
   with Text.DBC and a separate read-only User DSN with BigIntAsText on.
   Report the two list values and restore the original configuration.
   Both DSNs use the field-specific DBC mapping. The comparison checks
   actual browser output, independently of the exact ODBC text control.

The session log, Capture-only driver traces, DBC files and databases stay
under the timestamped logs directory. COLLECTED requires review of the
observed values and action. FAIL indicates an error or a data mismatch.

#### Observed derivation failure on alpha.375

Windows run `20261221T142532.914073Z` with tests from `cc41c7f` failed.
The independent parameterized UPDATE controls passed, including rollback
and commit. Capture 25.1 offered Edit → Derive New Database Part. The
displayed integers in the list differed from the stored values.

| Row | Stored SQLite integer | Capture list | New Database Part |
| --- | ---: | ---: | ---: |
| 47k | 9007199254740993 | 9007199254740992 | 9007199254740992 |
| Maximum | 9223372036854775807 | 9223372036854775808 | Unobserved |

The grouped digits agree with the previous binary64 replay. Place Part
reported ORCIS-6245. The operator stopped the script before the read-only
comparison. All 14 traced opens used the expected file with actual_ro=0.
The driver traced BEGIN, one TMPPRTS insert and ROLLBACK. There was no
SQLite prepare or execution of the EdgeTypes insert. Integrity, all five
parts and every other table matched the committed ODBC control. No
temporary link remained. An in-place edit in Capture is still untested.

A local replay used the previous working INSERT binding for parameter 8
with SQL_C_CHAR input. As SQL_BIGINT, plain digits stored the exact
supplied integer. Both space and nonbreaking-space grouping produced
22018 before SQLite preparation. As SQL_VARCHAR, grouped digits reached
SQLite as text. Neither target restored the lost unit from plain rounded
digits. This is a possible explanation for the failure. The driver trace
alone does not establish the failed binding, input bytes or SQLSTATE.
Do not silently remove separators or guess missing digits in the driver.

#### Derive with matching text metadata

The [DSN and DBC alternatives](../README.md#bigint-options-for-capture)
act at different layers. For this exact-integer derivation keep both
layers configured as text. An existing DBC can retain a previously
discovered type after a DSN option changes.

Use the same verified package, fixtures and scripts as above with a new
temporary writable User DSN. The only changed DSN option is BigIntAsText.
The mapped DBC and the driver now both report VARCHAR(20) for Integer64.
This comparison affects all declared BIGINT columns in the temporary DSN.

The recorded package directory was `cis-88c22a8`. Set `$kit` to the verified
package directory name for the installed DLL on the acceptance station.

~~~powershell
py -3-64 -X utf8 .\test_capture_precision.py "$kit" --derive-text
~~~

1. Wait for READY DERIVE and open the printed Derive.DBC. Check the
   temporary DSN, enter the 47k PartNumber and report the two list values.
2. Select 47k, use Edit → Derive New Database Part and report the
   prefilled integer. Keep the automatic TMP number. Change Description
   alone to CIS-EDIT-375 and click Place Part once on a disposable sheet.
3. Press Enter on success. On error enter the ORCIS number, save the
   message and the relevant Session Log excerpt under screenshots and
   cancel the form. Restore the original DBC and close Capture before
   confirming cleanup. No second Capture launch is required.
4. Verify the displayed digits, one committed pair of inserts, one new
   part with the original integer and storage class, its matching link
   and unchanged original rows. A reported error still fails the run,
   even if all tables were restored. Review session.log, capture-DERIVE.log
   and Derive.db in the timestamped directory.

Windows x64 run `20261221T145022.467194Z` passed with the installed
alpha.375 from `88c22a8` and scripts from `9f992d6`. The DBC converter
output matched the earlier mapping. SQLColumns reported VARCHAR(20).
The operator entered 9007199254740993 and 9223372036854775807 from
the list and 9007199254740993 from the prefilled derivation form.
There were no screenshots in this run. Display evidence is based on
the recorded responses.

All 11 Capture opens used the test file in writable mode. The trace
shows a single BEGIN, an INSERT into TMPPRTS, an INSERT into EdgeTypes
and a COMMIT. Parameter 8 contained the quoted digits '9007199254740993'.
This driver trace does not identify the application's C binding.

An independent read of all six tables found six parts, one matching
TMP-1 link and no changes to original rows after the ODBC controls.
The copy retained 47k, Ёж and the exact SQLite integer 9007199254740993.
Only PartNumber and Description differed from the source. Integrity and
foreign key checks passed. The script reported temporary DSN cleanup.

The two runs isolate the DSN option with the same field mapping. They
establish a working configuration for this derivation. They do not
establish the SQLSTATE behind the earlier ORCIS-6245, an in-place
Capture edit, a write of INT64_MAX or behavior with an unmapped DBC.

### Capture CIS 25.1 multilingual browsing on 0.12.0-alpha.2

Runs `20261227T160313.078533Z` and `20261227T163631.854196Z` used
the installed x64 DLL from `4774788` on an ACP 1251 system. All four
read-only databases matched SHA-256
`f0c82bc77bda3276d4e6bb38f2e04b23609f9a5fcf33525067d22a6fd01fd75a`.
SQLConnectW controls read all eight descriptions exactly in each profile.

| Profile | OEMCP and ForceOEMCP | NoWCHAR | Explore |
| --- | --- | --- | --- |
| Legacy | 1 | 1 | English and Russian intact, substitutions elsewhere |
| Unicode | 0 | 0 | Eight rows with empty bound fields, including ASCII |
| WideTypes | 1 | 0 | Same empty fields |
| Utf8Char | 0 | 1 | ASCII intact, other text consistent with UTF-8 interpreted as CP1251 |

Legacy and Utf8Char both found ML-01 and ML-02. Utf8Char SQL contained
the exact English and Russian Contains literals despite the broken
Russian display. For Қазақ the trace showed LIKE '_аза_' without
surrounding percent signs. This five-character pattern cannot match
the full description with its ' 10k' suffix. No Japanese LIKE reached
the SQLite trace. No crash was established. WideTypes searches were
skipped. Capture's C binding types and the exact point of conversion
require a separate ODBC call trace. Avoid inferring client-wide Unicode
support or a specific failing API from SQLite traces alone.

### Driver buffer trace on Windows x64, local 0.12.0-alpha.3

The private diagnostic DLL built from 33f447d with a local trace patch
(SHA256 of DLL 0dc30f54b7db170b0677323996e13526e166c5ac84cef2dbdca5019002b1603f)
ran in disposable read-only profiles. The fixture hashes matched the
alpha.2 rows above. The capture-side trace records the calls that reached
the driver after any Windows driver manager conversions.

In alpha3-20261227T172306.829037Z, Capture reported ACP 1251. For the
seven-column Resistor grid query only, both profiles fetched eight rows
and then SQL_NO_DATA. The column types and transfers differed.

| NoWCHAR | Reported types | Data requests at driver | Grid |
| --- | --- | --- | --- |
| 0 | 7 SQL_WLONGVARCHAR | No SQLBindCol, no SQLGetData, no cell transfers | All data fields blank, including part numbers |
| 1 | 7 SQL_LONGVARCHAR | 7 SQL_C_CHAR bindings of 255 bytes, 56 cell transfers | English and Russian intact. For ML-03 the buffer contained ?аза? 10k. |

A separate DISTINCT PartType query used SQLGetData in Wide. Do not
count that query against the seven-column grid. The independent W
controls read all eight descriptions exactly in both profiles.

In utf8-20261227T174157.903506Z Windows, Python and Capture reported
ACP 65001. Windows UI language stayed 0x0419. The Narrow profile kept
OEMCP and ForceOEMCP enabled. All 56 transferred values matched the
SQLite text encoded as UTF-8. The grid screenshot still showed mojibake
in non-ASCII descriptions and the Cyrillic header. For example, ML-07
began with bytes CE A9 for Ω and displayed Î©. This isolates a display
problem after buffer delivery. It does not identify the exact decoder.
No description search reached the SQL trace in this run. Neither
changing ACP nor reporting wide types established multilingual browsing.

### Japanese system locale on the same alpha.3 DLL

In locale-20261227T175459.641580Z the Windows UI stayed Russian
(0x0419). Windows, Python and Capture reported ACP 932. The DBC and
test database now used Note in place of the Cyrillic column name to
isolate values from identifier conversion. Both processes used the same
temporary read-only DSN. The Python SQL_C_CHAR control received 93 64
8E 71 for 電子. The corresponding Capture grid buffer started with 3F 3F.
The Capture bytes for Резистор matched CP1251, and that text was garbled
on screen. The Japanese byte assertion failed as intended. No search
result is established.

The legacy Windows conversion uses CP_THREAD_ACP when the file APIs
are in ANSI mode on current Windows. GetACP alone does not identify
that page. A new test needs to record it at the conversion site before
attributing the difference to the thread or changing the default.

### Thread and process conversion on Japanese Windows, private alpha.3.1

In acp-ab-20261227T180407.471730Z both read-only catalogues matched
SHA256 2688c5fbbc321978b7518eb9e8013bed1637883ec62296e21548044890e3fbf9.
The same Capture thread (4356) reported LCID 1049, thread ANSI 1251,
process ANSI 932 and OEM 932, with ANSI file APIs enabled. Only the
diagnostic conversion policy differed. In each grid query all seven
SQL_C_CHAR bindings used 255 bytes and all 56 transfers succeeded.

| Conversion | ML-02, first word | ML-04, first word | Grid |
| --- | --- | --- | --- |
| Thread (existing default) | CP1251 Резистор | 3F 3F | Garbled Russian and two question marks |
| System (experimental) | CP932 Резистор | 93 64 8E 71 | Both garbled, including the correctly encoded 電子 |

Substitution occurred before delivery with Thread. System restored the
Japanese bytes but did not restore Japanese display. Both screenshots
are consistent with interpreting the returned bytes as Western text.
The exact decoder remains unverified. Neither grid establishes search or
write behaviour. Keep the driver default while testing an independent
UTF-8 byte pattern with ASCII identifiers on ACP 932. Both DSNs were
removed after the run.

### Installed alpha.4 grid check on ACP 932

After the CP932 upgrade checks, use transition_windows.py --capture-grid
with the same test manifest hash. The [grid test](capture_grid_encoding.py)
generates a new read-only fixture with ASCII identifiers. It checks the
installed x64 driver and uses OEMCP=0, ForceOEMCP=0, StrictOEMCP=0,
NoWCHAR=1 and UnicodeSearch=0. The A/W control queries compare bound
SQL_C_CHAR and SQL_C_WCHAR results against UTF-8 and UTF-16LE.

Capture should show eight rows under Explore, Component, Resistor.
Compare ML-05 (À Î Ó Ü) and ML-04 (電子) with Reference.txt in Notepad.
The four columns show intended text and three hypothetical decodings.
The driver SQL trace confirms database choice, read-only mode and the
Explore query. It cannot prove how Capture bound or displayed each cell.
Retain a screenshot even when no non-ASCII text is legible. Check the
two optional Description Contains queries separately from rendering.

Local Wine checks used the installed DLL directly with SQLConnectW and
SQLExecDirectW. Both bound representations matched all eight rows. A
synthetic seven-column query passed the trace checks. The Wine manager
aborted on its unimplemented SQLGetInfoA and a separate attempt with
unsuffixed ANSI entry points timed out.

#### Native Windows results

Run 20261227T190251.905826Z used the installed x64 DLL from 0ee7773.
The control process reported ACP and OEM 932, LCID 0x0411. All eight
descriptions passed the A/W queries with both bindings. The returned
database passed integrity_check and retained its initial SHA-256
25cf822cff11be0622299cb0d4275b180a9c918af575457592440cc87c4ef152.
All three traced connections opened it read-only. The User DSN was removed.

Grid.png shows all eight rows. ASCII survived. Café appeared as CafÃ©,
Ω as Î© and the beginning of ML-05 as Ã€ ÃŽ. These patterns agree with
the CP1252 reference for the UTF-8 bytes, including 80 and 8E. Neither
Japanese description rendered correctly. The ordinary SQL trace records
the Explore query but cannot identify the bound bytes in this process
or the exact decoder. No LIKE query reached the trace. Independent SQLite
LIKE controls found 電子 at ML-04 and コンデンサ at ML-07. Capture input,
search and writes remain unverified in this run.

#### Wide metadata follow-up

The earlier alpha.3 Wide.DBC still declared all seven fields as
SQL_LONGVARCHAR (-1). SQLDescribeColW reported SQL_WLONGVARCHAR (-10)
for each. Capture fetched eight rows without binding or reading the grid
cells. The mismatch is a possible confounder for that blank grid. It
does not explain the mojibake in the alpha.4 narrow profile.

An isolated direct test of the alpha.4 x64 DLL under Wine confirmed the
following metadata for all seven fields. All eight descriptions were
exact with either SQL_C_CHAR (UTF-8) or SQL_C_WCHAR (UTF-16LE), with
OEMCP and ForceOEMCP disabled.

| Declaration | NoWCHAR | SQL type | Column size |
| --- | --- | --- | --- |
| TEXT | 1 | SQL_LONGVARCHAR (-1) | 65536 |
| TEXT | 0 | SQL_WLONGVARCHAR (-10) | 65536 |
| VARCHAR(64) | 0 | SQL_WVARCHAR (-9) | 64 |
| VARCHAR(64) | 1 | SQL_VARCHAR (12) | 64 |

#### Matched field types on the installed alpha.4 driver

Keep ACP 932, the current Capture language and the original signed
cis-0ee7773 kit. The [three-profile runner](capture_field_types.py)
uses the test clients from 7746482 and checks the package from 0ee7773.
Put the runner in a sibling tests/capture-types-0ee7773 directory.
Capture was closed and global tracing was off.

> Archived x64 trial in `capture-types-0ee7773` with `capture_field_types.py`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

| Case | DBC | Declaration | NoWCHAR | DBC and ODBC type | Size |
| --- | --- | --- | --- | --- | --- |
| A | WLong.DBC | TEXT | 0 | SQL_WLONGVARCHAR (-10) | 65536 |
| B | W64.DBC | VARCHAR(64) | 0 | SQL_WVARCHAR (-9) | 64 |
| C | Char64.DBC | VARCHAR(64) | 1 | SQL_VARCHAR (12) | 64 |

For each case the runner compares seven field names, type codes and
column sizes across the DBC, SQLColumnsW and SQLDescribeColW. It checks
all 56 values through each C binding before enabling per-DSN tracing.
The source rows, ASCII identifiers, read-only policy and OEMCP=0 stay
constant. B and C use identical database content and declarations.

At each READY open a fresh Capture process and select the printed DBC
in Options > CIS Configuration. Check Explore > Component > Resistor
and Description Contains using Terms.txt. The expected results in order
are ML-01, ML-04 and ML-07. Save grid, input, query or rejection images
next to the DBC. Restore the previous DBC and exit Capture before
pressing Enter. Use --only B to repeat one case or --check for automated
controls only. Logs go under tests/cis-0ee7773/logs/types-*/ in a new
session folder. A control pass alone does not establish Capture support.

The separate menu and intentionally triggered ORCIS-6073 dialog showed
legible Japanese text. In Property Editor one button and several tabs
showed question marks alongside legible Japanese controls. This also
affects UI labels outside the result grid. It does not identify the
conversion that produced the grid text.

Under Wine (ACP 1252), the direct x64 DLL and manager both passed
the three metadata and binding checks using wide ODBC entry points.
A test client replayed the Explore and three LIKE queries for each
case. Separate control-only and simulated rejection runs checked
temporary DSN cleanup. Capture on Windows ACP 932 remains to be tested.

#### Native matched-type results and Japanese byte probe

In types-20261227T192215.637311Z the installed x64 alpha.4 DLL matched
the package. Python reported ACP and OEM 932, thread LCID 0x0411 and
Windows UI 0x0419. The Capture thread locale was not recorded in this
run. All three DBCs matched SQLColumnsW and SQLDescribeColW. The
independent client read 56 exact values per binding per profile (336
total). All three temporary DSNs were removed. Each Capture trace
showed two read-only opens and the Resistor grid query. None showed
a Description search. Direct SQLite integrity checks passed and LIKE
found ML-01, ML-04 and ML-07 in each database.

| Case | CIS Explorer screenshot |
| --- | --- |
| A and B | Eight Component rows with all seven fields blank, even PartNumber |
| C | ASCII intact, Café displayed as CafÃ© and Ω as Î©, Japanese garbled |

B and C used byte-identical databases. Matching wide metadata and
shortening the fields did not restore the grid. C used UTF-8 output
(OEMCP=0). The screenshot fits Western decoding of those bytes.
The SQL logs do not identify the decoder or show Capture bindings.

Case D is opt-in. Keep the installed DLL, Japanese system locale and
existing A/B/C runner. This trial used the updated sibling
copy with Capture closed.

> Archived x64 trial in `capture-jp-0ee7773` with `capture_field_types.py --only D`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

D retains the SQL_VARCHAR(64) mapping, NoWCHAR=1 and read-only policy
of C. It sets OEMCP=1 and ForceOEMCP=1 with StrictOEMCP=0. The fixture
uses CP932-representable text. The Python control checks exact CP932
and UTF-16LE. At READY D open Japan64.DBC, widen Description and save
Grid.png next to the DBC. If possible, copy the three descriptions
ML-03 through ML-05 from the grid to UTF-8 Copy.txt. Restore the
original DBC and close Capture before continuing.

The first word in ML-03 is 電池. ML-05 contains a synthetic marker
(“d’r) whose CP1251 and CP1252 encoding equals the CP932 encoding of
電池. It is only a diagnostic. Do not transform catalogue data.

| CHAR output | ML-03 prefix | ML-05 prefix |
| --- | --- | --- |
| CP932 | 93 64 92 72 | 81 67 64 81 66 72 |
| CP1251 | 3F 3F | 93 64 92 72 |

The x64 alpha.4 DLL produced both pairs under Wine with thread LCIDs
0x0411 and 0x0419, directly and through the manager. A simulated client
checked Explore, control-only and DBC rejection paths. A native D grid
remains unverified. If only ML-05 shows 電池, test explicit CP932 output
before proposing a driver option. If neither shows it, compare any copied
text with the screenshot and check the client rendering path.

#### Native D with Japanese system locale and Russian Windows UI

In types-20261227T193622.107825Z the alpha.4 x64 DLL matched the kit.
The control process reported ACP/OEM 932, thread LCID 0x0411 and user
UI language 0x0419. It verified seven SQL_VARCHAR(64) fields and all
56 values in each of CP932 and UTF-16LE. The DBC and database hashes
matched, SQLite integrity_check returned ok and the temporary DSN was
removed. Capture used this DSN for Explore. Both opens were read-only.

| Row | Stored first word | Grid prefix |
| --- | --- | --- |
| ML-01 | Resistor | Resistor |
| ML-02 | Резистор | Ðåçèñòîð |
| ML-03 | 電池 | ?? |
| ML-04 | 電子 | ?? |
| ML-05 | “d’r | “d’r |
| ML-06 | 日本 | ?? |
| ML-07 | コンデンサ | ????? |
| ML-08 | カナ | ?? |

All eight prefixes fit CP1251 output with substitution followed by
Western decoding. In particular, ML-05 did not display 電池. This is
an inference from the screenshot and the earlier alpha.3.1 trace.
The D SQL log contains no bound bytes, thread locale or Description
search. No plain-text copy was available to isolate painting.

Two additional screenshots show the Database Configuration Wizard
with question marks in explanatory text alongside a readable Japanese
data source label, English controls and Russian navigation buttons.
These are UI resources independent of the synthetic column values.

Repeat D with the same user and Japanese Windows display language
(0x0411). Keep CP932, UTF-8 beta off, the original Capture preferences
and the same driver. Record any change to regional format, the exact
Capture build, and compare the wizard and grid separately. Microsoft
[recommends matching the UI and system locale](https://learn.microsoft.com/en-us/powershell/module/international/set-winsystemlocale?view=windowsserver2025-ps).

#### Native D after switching the Windows display language to Japanese

In types-20261227T210052.785403Z the user UI language changed from
0x0419 to 0x0411. Python ACP/OEM 932 and thread LCID 0x0411 stayed
the same. Both D runs used the same x64 DLL and byte-identical SQLite
files. The DBCs differed only by the temporary DSN name. Both bindings
passed all 56 values, including CP932 round trips. SQLite integrity
passed, all four Capture opens were read-only, and the runner removed
the DSN. No Description search, plain-text copy or write was recorded.

The wizard text is legible in int2.png and int3.png. In int1.png the
upper Property Editor buttons show Japanese, while several lower tabs
and the grid in Grid.png show the same kind of corruption. The table
below models the visible prefixes by encoding the expected text as
CP932 and decoding the bytes as CP1252, omitting undefined bytes.

| Source | Expected | CP932 hex | Western interpretation |
| --- | --- | --- | --- |
| ML-03 | 電池 | 93 64 92 72 | “d’r |
| ML-04 | 電子 | 93 64 8E 71 | “dŽq |
| ML-05 | “d’r | 81 67 64 81 66 72 | gdfr |
| ML-06 | 日本 | 93 FA 96 7B | “ú–{ |
| ML-08 | カナ | 83 4A 83 69 | ƒJƒi |
| Probable Parts tab | パーツ | 83 70 81 5B 83 63 | ƒp[ƒc |
| Probable Pins tab | ピン | 83 73 83 93 | ƒsƒ“ |

The tab captions are independent of ODBC. The new pattern supports a
Capture display issue. It does not identify the exact decoder, font or
current Capture thread code page. The D trace only records SQL. Keep
the driver defaults. The exact hotfix and regional format are unknown.

The next test uses an isolated copy of the active Capture.ini with
[CIS Spreadsheet], Font=MS UI Gothic and Size=14. Verify the selected
copy in Session Log before opening the test project, then repeat D.
The historical 17.2 setting and -i option still need confirmation on
25.1. If the copy or a visible formatting change cannot be confirmed,
the experiment is inconclusive.

#### Readable Property Editor tabs and an unsuccessful profile selection

Both types-20261227T211435.175122Z and types-20261227T212041.407634Z
used the same alpha.4 x64 DLL, ACP/OEM 932 and user UI language 0x0411.
The D databases were byte-identical to the preceding Japanese UI run.
Only the temporary DSN names differed in the DBCs. The controls verified
all 56 values per binding in CP932 and UTF-16LE in each run. The two
traces recorded four and six read-only opens, respectively. Both DSNs
were removed. Neither trace showed a Description search.

In the first run, interf1.png confirms the tab labels パーツ, ピン and
タイトルブロック. Grid1.png identifies the first DSN and still shows
Western-looking text including “d’r for 電池, “dŽq for 電子 and ƒJƒi for
カナ. The second run has no grid screenshot. The settings screenshot
shows Japanese display language, input, format and location for the
current user and welcome screen. Which change restored the tabs was
not isolated. No further change to Windows defaults is needed for D.

The prior instructions incorrectly passed the full INI file name to
-i. ORCAP-5041 shows Capture appended another file name, producing
Capture.ini\Capture.INI. The dialog mentions a Windows directory
fallback. No test profile selection or font change was established.
On this installation pass the directory containing the copy to -i.
Before opening a project, check Session Log or use GetIniPath in
View > Command Window. Only after confirming the isolated directory
repeat the grid check. The 25.1 font setting remains unverified.

### Japanese grid confirmed on alpha.4

The [user configuration](../README.md#japanese-text-in-cis-explorer)
records the working Windows, DSN and Capture settings. In
types-20261227T213834.232330Z the installed x64 driver from 0ee7773
matched the kit. Python reported ACP/OEM 932 and both LCID and Windows
UI 0x0411. A previous settings screenshot also showed Japanese defaults
on the welcome screen. New-account defaults were mixed. There is no
evidence that copying settings across accounts is required.

The database was byte-identical to the two earlier Japanese UI controls
at 210052 and 211435 UTC. Only the temporary DSN name changed in the
DBC. SQLite integrity passed. Seven fields matched SQLColumnsW and
SQLDescribeColW. The independent client read all 56 values in CP932
and all 56 in UTF-16LE. The SQL trace showed three read-only opens and
closes, an Explore query and no LIKE. The runner removed its test DSN.

After correcting the -i directory argument, the operator reported a
larger font and the screenshot matched the session DSN. The profile
specified MS UI Gothic at size 14. Neither the INI contents nor an
independent font measurement was collected. All eight Description
values showed the expected words followed by a space and 10k.

| ID | ML-01 | ML-02 | ML-03 | ML-04 | ML-05 | ML-06 | ML-07 | ML-08 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Word | Resistor | Резистор | 電池 | 電子 | “d’r | 日本 | コンデンサ | カナ |

The punctuation marker is intentional. The RES_0603 library warning
in the schematic is separate from grid text. This run establishes
browsing only. Size 10, input, search and persistence need separate checks.

#### Case E for Japanese search and property transfer

Use the same isolated profile with only Size changed to 10. Keep the
original test profile available at 14 for comparison. Use a disposable
project with an R symbol. Start Capture with the test directory and
verify its location. The test used a separate x64 PowerShell window.

> Archived x64 trial in `capture-jp-search-0ee7773` with `capture_field_types.py --only E`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

E reuses the D data, types and read-only policy. The template marks
Description with Ignore=1. E changes just this field to Ignore=0 in
the generated DBC in addition to the new DSN name. Verify Transfer to
Design in Capture. At READY E select Search64.DBC. Save Grid.png and
apply each line of Terms.txt separately to Description using Contains.

| Case | Input | Expected IDs |
| --- | --- | --- |
| Q1 | Resistor | ML-01 |
| Q2 | 電子 | ML-04 |
| Q3 | コンデンサ | ML-07 |
| Q4 | 電 | ML-03, ML-04 |
| Q5 | デン | ML-07 |
| Q6 | 電源 | None |
| Q7 | Резистор | ML-02 |

Save Q1.png through Q7.png showing input and results. If the symbol
is available, place ML-04 in the disposable schematic only. Check its
Description for 電子 10k before and after saving and reopening the test
project. Capture the two property views. Do not save over the DBC.
Restore the previous DBC and exit Capture before ending the runner.

The independent SQLExecDirectW controls run before per-DSN tracing.
Literal pattern counts are diagnostic only. A placeholder, a different
predicate or a client-side filter needs separate review. The screenshots
and SQL trace belong under tests/cis-0ee7773/logs/types-*/E-Search64.
Under Wine, the alpha.4 x64 DLL and manager passed A through E on
a Japanese test thread. A simulated client reproduced the seven LIKE
patterns. Control-only and simulated rejection runs checked cleanup.

#### Native Contains results on alpha.4

In types-20261227T215540.787198Z the installed x64 driver matched
0ee7773. The client reported ACP/OEM 932 and LCID/UI 0x0411. Both
56-value bindings and all seven independent SQLExecDirectW controls
passed. The E database matched D byte for byte and passed integrity
checks. The temporary DSN was removed. All nine opens were read-only
and the trace eventually showed nine closes.

The following are the actual **Description > Contains** tests, in trace
order. Each screenshot matched a bound-parameter SQLite replay of the
logged LIKE pattern. The operator used a different order from Terms.txt.

| Screenshot | Text in LIKE between percent signs | Visible PartNumber |
| --- | --- | --- |
| 01 | Resistor | ML-01 |
| 02 | Резистор | ML-02 |
| 03 | 電池 | ML-03 |
| 04 | 電子 | ML-04 |
| 05 | 電 | ML-03 and ML-04 |
| 06 | 日本 | ML-06 |
| 07 | コンデンサ | ML-07 |
| 08 | カナ | ML-08 |
| 09 | 瑩 | No rows |

Five of the seven planned literals appeared. The extra no-match query
was valid. Capture did not submit デン or 電源. Neither placement nor
reopening was demonstrated. The unnumbered Grid.png is byte-identical
to D. Use 01 through 09 for the compact view. The exact configured size
cannot be read from those screenshots.

In 02 the eight Russian letters appeared about 16 pixels apart in both
the input and the result. All eight have [ambiguous East Asian width](https://unicode.org/reports/tr11/).
The database value was exactly `Резистор 10k`, with one space before 10k.
The SQL pattern was exactly `%Резистор%`. A replay with a space between
each letter returned no rows. The apparent gaps are visual. The evidence
does not isolate the font metrics from the way the grid positions text.

#### Follow-up queries and font comparison

The F plan used the E mapping with three follow-up terms. Two attempts
to select F stopped during argument parsing. Both session logs listed
only A through E. The search kit accepts A through E. The follow-up
kit accepts A through F. Both files passed their own manifests and
the old logs do not identify which file ran. The F profile passed a
simulated client under Wine. The native evidence below comes from D.

In types-20261227T222553.403963Z the operator used D with all three
planned terms. The installed alpha.4 DLL matched, ACP and OEM were
932, and LCID and Windows UI were 0x0411. The DBC and database hashes
matched the initial values. The database was byte-identical to E.
Both binding controls passed. All seven traced opens were read-only,
all seven closed, and the temporary DSN was removed.

| Screenshot | Description Contains | Screen and SQLite replay |
| --- | --- | --- |
| 01 | デン | ML-07 |
| 02 | 電源 | No rows |
| 03 | зис | ML-02 |

All twelve native searches across E and D agreed with SQLite, including
both no-match cases. The three False lines in the old D report checked
for Resistor, 電子 and コンデンサ. Those checks did not cover the submitted
substrings. The updated runner records its own path and profile list
before parsing arguments and reports actual Description LIKE literals
for unplanned D searches.

Grid.png and Grid1.png show the same temporary DSN. The reported
Meiryo UI trial in Grid.png garbled both Japanese and Russian. In
Grid1.png all eight rows are readable again with the working profile.
The screenshots do not establish the effective font face or size.
Keep MS UI Gothic. In 03 both the query and the result look widely
spaced, but the literal was exactly `%зис%` and matched `Резистор 10k`.
Do not add spaces to the data.

#### Transfer to the schematic on alpha.4

D leaves Description ignored. Use the placement kit with the E mapping
(`Ignore=0` for Description) and no manual search steps. Keep the working
compact Japanese profile and global ODBC tracing off.

> Archived x64 trial in `capture-jp-place-0ee7773` with `capture_field_types.py --only Placement`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

At READY Placement use the new Transfer64.DBC. In a disposable project,
check Transfer to Design for Description without saving the DBC. Place
one ML-04 and one ML-02. Compare the Property Editor values with
Expected.txt before and after saving, closing and reopening the project.

| PartNumber | Expected Description |
| --- | --- |
| ML-04 | 電子 10k |
| ML-02 | Резистор 10k |

Keep the runner open until both checks are complete. Save Placed.png
and Reopened.png or the blocking dialog in Error.png next to Transfer64.DBC
in tests/cis-0ee7773/logs/types-*/Placement-Transfer64. Restore the
previous DBC and close Capture before ending the runner.

Under Wine, the x64 alpha.4 DLL passed the controls directly and via
the manager on a Japanese test thread. A simulated client verified
the E mapping, both expected values and read-only access. Control-only
and simulated rejection runs verified temporary DSN cleanup. Native
placement and persistence in a saved design still require Capture.

#### Native Placement results and Property Editor on alpha.4

In types-20261227T224515.782717Z the installed driver matched 0ee7773.
ACP and OEM were 932 and LCID and Windows UI were 0x0411. The DBC
mapped PartNumber and Description with Ignore=0. Both controls verified
all 56 values per binding. The database matched D and E, passed the
integrity check and retained both original descriptions. The DBC was
unchanged. All six traced connections were read-only and closed. The
temporary DSN was removed.

Placed.png shows the CIS grid. In p11.png and p12.png the grid and
Visibility show the expected words for ML-02 and ML-04. The narrow
Visibility cell clips the end of ML-02. In p1.png and p2.png the
Property Editor buttons and tabs are readable but the Description cells
look like the same bytes interpreted using Windows-1252.

| Description | CP932 bytes before the suffix | Western reading before the suffix |
| --- | --- | --- |
| 電子 10k | 93 64 8E 71 | “dŽq |
| Резистор 10k | 84 51 84 75 84 78 84 79 84 83 84 84 84 80 84 82 | „Q„u„x„y„ƒ„„„€„‚ |

This matches the earlier garbling in the CIS grid. It does not establish
which font or decoder the Property Editor used. Visibility previews the
database. No reopened design or exported values were captured in this
run. The SQL trace cannot establish what the schematic stored.

#### Check the saved properties independently

Reopen the saved disposable design without a database update. Select
each Description cell and compare the edit line above the grid with the
cell. Leave the values and the working MS UI Gothic profile unchanged.
The [Capture user guide](https://www.i-t.com/wp-content/uploads/2019/05/cap_ug.pdf#page=219)
describes **Tools > Export Properties** from the project manager.
In the Japanese 25.1 screenshot t1.png, **ツール(T) > 属性をエクスポート(E)**
is disabled just below Live BOM with the drawing active. Select the
schematic folder or page in the project tree before opening Tools.
Export parts on the test page to a fresh local EXP file. Use instance
properties first. Keep the design, export and INI off the share.

> Archived x64 trial in `capture-jp-export-0ee7773` with `capture_property_export.py`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

Enter the local EXP path. The [checker](capture_property_export.py)
reads only that file and logs categories for ML-04 and ML-02 under
tests/cis-0ee7773/logs/properties-*/session.log. MATCH requires one row
per ID and both exact descriptions in the same representation. For an
unmarked file, matching CP932 bytes demonstrates recoverability in that
export. The same bytes can still display incorrectly in a Western font
or decoder. A Unicode export containing the Western readings warrants
investigating the property transfer and export conversion paths. REVIEW
also covers missing mappings, duplicate IDs and unsupported formats.
Do not import the file or rewrite catalogue data based on this test.

#### Zero-byte export from a mixed test design

The native Export Properties dialog in conf2.png used Export entire
design or Library, Part Properties and Export Instance Properties.
Capture reported "Encountered an improper argument." in err1.png. The
resulting EXP was zero bytes. No Description could be checked. The first
checker log also reported an input path problem. That message alone
does not establish which path was entered or what Capture wrote.

The drawing and Property Editor showed pending changes. The earlier
saved design did not contain the new test IDs. Its string table still
contained the [edge fixture](make_orcad_cis_edge_fixture.py) marker
CIS-E-005 and a value with embedded double quotes. Several of those old
CP1251 values fail strict CP932 decoding. The [Capture guide, page
219](https://www.i-t.com/wp-content/uploads/2019/05/cap_ug.pdf#page=219)
warns against embedded double quotes during property export and import.
These are possible confounders. The screenshots do not identify the
cause of this export error.

Preserve any pending work in a disposable copy. If the two placed parts
are available, copy them to a blank page in a fresh test design without
editing their properties. Otherwise repeat Placement in the fresh
design only. Save and reopen the copy, confirm both PartNumber values,
then export only that page with **Export selection**, **Part Properties**
and **Export Instance Properties** to a new file. Do not use the old page
with all the other test parts. If the export fails, keep the Capture
Session Log message. Skip the EXP checker until a nonempty file exists.

> Archived x64 trial in `capture-jp-properties-0ee7773` with `capture_property_export.py`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

This revision reports zero bytes separately from a missing file, an
unexpected extension and missing property columns. Both a valid CP932
export and an empty file were checked with Windows Python under Wine.

#### Saved design and exports on alpha.4

In types-20261227T232131.024399Z the installed x64 DLL matched 0ee7773.
ACP/OEM were 932 and LCID/UI were 0x0411. The Placement controls checked
all 56 values in both CP932 and UTF-16LE. The database passed the SQLite
integrity check. Its hash and the DBC hash matched the initial values.
The trace showed twelve read-only opens and twelve closes. The temporary
DSN was removed.

The clean JP01 design contained just the two test resistors. Compared
with the SQLite Description values, the following strings each appeared
once in the saved DSN Library stream, with the exact CP932 bytes shown.
The part instance export and the schematic BOM independently associated
each description with the expected PartNumber and reference.

| Reference | PartNumber | Description | CP932 bytes including suffix |
| --- | --- | --- | --- |
| R1 | ML-02 | Резистор 10k | 84 51 84 75 84 78 84 79 84 83 84 84 84 80 84 82 20 31 30 6B |
| R2 | ML-04 | 電子 10k | 93 64 8E 71 20 31 30 6B |

The earlier JP01.png shows garbled text in CIS Explorer. The later
1.png shows readable descriptions for the same temporary DSN. In
2.png and 3.png the Property Editor still showed the Western readings
of the two CP932 values. Both shots preceded the saved DSN timestamp.
4.png shows R1 on the left and R2 on the right, both marked 10k.
The sheet does not show Description. Both ORCAP-2434 warnings refer to
the synthetic RES_0603 footprint. This set of images did not establish
how the Property Editor cells rendered after reopening.
The data files establish preservation of the tested bytes. They do not
identify the font, conversion routine or cause of the earlier failed
export from a different design.

JP01.EXP (649 bytes) uses tab-separated PARTINST records with a colon
and a location after the keyword. The first checker accepted only PART
records and reported both rows missing. The corrected checker accepted
both records under Debian and Windows Python on Wine. The native
Windows check in properties-20261227T234302.748548Z also found one
row per part and reported `EXACT CP932 bytes` for each. An independent
replay on the same EXP reproduced all four lines of the Windows log.
The checker reads the export only. It does not inspect the clipboard
or the Property Editor display.

The separate jp01_output/bom.sch.csv (213 bytes) was parsed as comma-separated
CP932 text and checked against the same SQLite rows. Neither file
needed editing. For later EXP checks use the updated script.

> Archived x64 trial in `capture-jp-instance-0ee7773` with `capture_property_export.py`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

Run the [offline regression](test_capture_property_export.py) from the
repository root with `python3 -B cis-fork/tests/test_capture_property_export.py`.

#### Property Editor focus and Windows fonts

In the later screenshots under tests/capture-jp-instance-0ee7773, the
same Description displays differently depending on which cell has focus.

| Image | Selection | Description cell | Edit line |
| --- | --- | --- | --- |
| 1.png | Outside Description | Western reading of the ML-02 bytes | Blank |
| 2.png | Description | Резистор 10k | Резистор 10k |
| 3.png | Color | “dŽq 10k | Default |
| 4.png | Description | 電子 10k | 電子 10k |

The operator reported that leaving the cell restored the garbling.
The Japanese tabs were legible across all four images. Earlier, changes
to the Windows language settings had restored the tabs while the CIS
Explorer grid still needed its own font setting. The system change that
affected the tabs was not isolated. A change in rendering with focus
does not establish which font or conversion routine Capture uses.

The font probe read settings without changing Windows or Capture.

> Archived x64 trial in `capture-jp-fonts-0ee7773` with `capture_font_settings.py`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

The [read-only check](capture_font_settings.py) looks for font entries
in the known private test INI and an optional installation INI. It
records line numbers and masks unrecognized INI labels and values.
It reads the Windows caption, menu, status and message fonts via
[SPI_GETNONCLIENTMETRICS](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-nonclientmetricsw).
In its own memory device context, it compares the requested and selected
faces and [character sets](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-gettextcharset).
Width triples refer to CP932 bytes passed to the A function, the
expected Unicode text and the Western reading passed to the W function.
Equal widths alone cannot identify a renderer. The check does not
inspect Capture windows or determine the font of a particular cell.

The log is tests/cis-0ee7773/logs/fonts-*/session.log. Under Windows
Python in Wine, the check completed for 22 samples and preserved a
synthetic profile byte for byte. A missing test profile produced CHECK.
Wine font substitutions are specific to that environment.

#### Native Windows font selection on JP01

The probe in fonts-20261227T235627.336118Z completed with ACP 932 and
UI language 0x0411. The four Windows UI samples (caption, menu, status
and message) selected Yu Gothic UI with SHIFTJIS_CHARSET. All four
measured 71 and 45 for the CP932 forms of R1 and R2, matching the
Unicode controls. These samples do not measure the tabs in Capture.

In the six fixed-height tests, requesting DEFAULT_CHARSET (1) selected
SHIFTJIS_CHARSET (128) for each face. Explicit requests for 128 or
ANSI_CHARSET (0) kept the requested character set. The table gives
[measured widths](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-gettextextentpoint32a)
in logical units as R1 / R2 for a requested GDI height of -14.

| Requested face | CP932 bytes with 128 | Same bytes with 0 |
| --- | --- | --- |
| MS Shell Dlg | 136 / 52 | 120 / 53 |
| MS Shell Dlg 2 | 87 / 55 | 134 / 57 |
| Segoe UI | 84 / 55 | 123 / 56 |
| Tahoma | 87 / 55 | 134 / 57 |
| MS UI Gothic | 136 / 52 | 120 / 53 |
| Meiryo UI | 94 / 59 | 143 / 64 |

For each face, both widths with 128 matched the intended Unicode text.
Both widths with 0 matched the Windows-1252 interpretation instead.
Even MS UI Gothic showed this difference. A Western character set or
an earlier conversion in the inactive grid could explain the screenshots.
The measurements neither identify the font used by Capture nor prove
that it calls a particular GDI function.

The private INI explicitly set MS UI Gothic and size 10 in
`[CIS Spreadsheet]`. The probe found `[Property Spreadsheet Size]`
and `[Spreadsheet]` but reported no font keys under either heading.
The optional installation INI was absent at the tested path. The
section names alone do not establish support for a Property Editor font
override. Keep the working profile and Windows locale unchanged.

#### JP01 after adding a Spreadsheet font entry

The new screenshot (tests/capture-jp-fonts-0ee7773/1.png) still shows
`“dŽq 10k` in the inactive Description cell. The Japanese tabs remain
readable. The new image covers only the Japanese value without focus.
There is no second focus comparison for this run.

In fonts-20261228T000400.102352Z the probe found `Font=MS UI Gothic`
in both `[CIS Spreadsheet]` and `[Spreadsheet]` in the CIS-JP-Font
profile. Only the former shows `Size=10`. All 22 independent GDI
samples matched the previous log. The probe reads CIS-JP-Font even
when the operator starts Capture with a separate JP01-GridTest copy.
The active INI was not recorded. Check `GetIniPath` in the same
Capture session before attributing a result to a particular profile.
This run does not establish whether the grid honors that key.

The new JP01_1.EXP (628 bytes) differs from JP01.EXP (649 bytes)
only in the design path. All 583 bytes following the DESIGN line
match. The offline [checker](capture_property_export.py) found one
row for each part. An independent comparison with Transfer64.db
confirmed the references and exact CP932 descriptions for R1 (ML-02)
and R2 (ML-04). Reading the bytes `93 64 8E 71` for 電子 as Windows-1252
reproduces the visible `“dŽq`. Both exports preserve the values.
The screenshot alone cannot distinguish an earlier conversion from
a character set choice while drawing the inactive cell.

#### JP01 profile path follow-up

In 2.png, GetIniPath reported a numbered Capture_*.INI in CIS-JP-Font.
The matching file in the supplied snapshot was empty. The sibling
Capture.ini (751 bytes) contained both MS UI Gothic entries reported
by the probe. Its [Property Spreadsheet Size] section contained only
window coordinates and dimensions. The [Spreadsheet] section also
contained PrefPropPath. The supplied spinfo.ini listed recent files.

This confirms the directory and a filename mismatch. It does not tell
us whether Capture read the base file at startup or which settings it
used for the inactive cell. Do not edit the numbered file. In a fresh
isolated copy, use a visible change to the CIS Explorer size as a
control before testing a different face in [Spreadsheet] alone.

#### JP01 live window font comparison

Run [capture_window_font.py](capture_window_font.py) with Windows x64
Python in a normal console. At the two prompts return to Capture.exe,
select Color then Description respectively and hover inside Description
for 12 seconds each time. Keep the existing profile unchanged. Inspect
tests/cis-0ee7773/logs/live-font-*/session.log for pointer and focus
classes, parent windows and logical font hints. No cell text is read.
A missing or inaccessible handle is inconclusive. Custom painting can
ignore the window font. The two registry aliases are context only.

A synthetic Edit under Wine returned no handle initially and MS Shell Dlg
with charset 0 after setting a stock font. Pointer and focus matched
with the synthetic process allowed by the test harness. The production
filter rejected that process.

The native live-font-20261228T002510.427887Z run completed both samples.
In each, pointer and focus identified the same AfxFrameOrView140 window
within GxMdiFrame. Neither that window nor its four ancestors returned
a font handle. The probe could not verify the selection or identify the
font used to paint a cell. The system aliases MS Shell Dlg and MS Shell
Dlg 2 mapped to MS UI Gothic and Tahoma respectively. Neither mapping
establishes use by the grid.

Earlier screenshots 3.png and 4.png under tests/capture-jp-fonts-0ee7773
show readable hover tips (電子 10k and Резистор 10k) alongside garbled
inactive cells. Hovering is a read-only workaround for both examples.
These screenshots predate sampling and do not show the selection at
either measurement. The remaining issue is specific to inactive cell
display in these examples. Its exact mechanism remains unknown.

#### JP01 icon title and isolated profile controls

The [Objective Grid character set notes](https://help.perforce.com/stingray/current/stingray_doc/Content/Stingray_Studio_HTML_User_Guide/ogugTOC/Character_Sets.htm)
describe a Japanese ANSI-DBCS workaround using the icon title font and
its character set. The GxMdiFrame name alone does not identify the
library or establish that Capture uses this font. The updated probe in
tests/capture-jp-icon-0ee7773 reads SPI_GETICONTITLELOGFONT and repeats
the measurement with copies requesting 0 and 128. Check the selected
face for substitution. The earlier 22 samples remain. Wine completed
25 samples with an unchanged synthetic profile and reported CHECK for
a missing profile. Native results are pending.

For a separate visual test use fresh private profiles with MS UI Gothic
at size 14 under [CIS Spreadsheet] as a visible control against size 10.
Vary only Font under [Spreadsheet] between MS UI Gothic and Courier New.
Compare ASCII text in inactive cells at the same scale. No visible
change leaves the effect of this key unconfirmed.

#### JP01 Property Editor font result

In fonts-20261228T003135.385459Z all 25 measurements completed on
ACP 932, UI 0x0411. The icon title selected Yu Gothic UI/128 with
widths 71 and 45. Forcing 0 gave 109 and 47. No Windows font change
was needed for the following comparison.

Both fresh profiles set MS UI Gothic and Size=14 in [CIS Spreadsheet].
Only Font under [Spreadsheet] differed. The returned screenshots under
tests/capture-jp-icon-0ee7773 show the inactive Description cells.

| Profile | Spreadsheet font | R1 | R2 |
| --- | --- | --- | --- |
| A | MS UI Gothic | A.png readable, wide Cyrillic spacing | A1.png readable |
| B | Courier New | B1.png garbled | B2.png garbled, correct tooltip |

The ASCII headers also changed. This supports a separate font setting
for Property Editor. The earlier populated profile had Size=10 and
additional settings. Its failure remains unexplained. Size was fixed
in A and B, so this comparison cannot establish a size requirement.

**Reopen result.** C1.png and C2.png show garbled inactive cells in
a fresh size 10 profile. C2.png still shows a readable Japanese tip.
The operator also reported that A failed on reopening and D stopped
responding consistently to size changes. The first A/B comparison
does not establish a repeatable fix. Size was under [CIS Spreadsheet].
The 25 independent GDI samples in fonts-20261228T005400.548806Z matched
the preceding run exactly. Both INI probes read CIS-JP-Font only.

Use capture_font_settings.py --reopen in tests/capture-jp-reopen-0ee7773
to compare local JP01-Face-A through D before launch, with the editor
visible and after exit. The test requires the existing A profile.
It compares bytes in memory and logs filtered spreadsheet settings and
file status under tests/cis-0ee7773/logs/reopen-*. Verify the active
path separately with GetIniPath. Unchanged bytes cannot prove a read.

In reopen-20261228T010313.288962Z, A's Capture.ini grew from 81 to
751 bytes before the editor sample and stayed byte-identical through
the final sample. Both MS UI Gothic entries and CIS size 14 persisted.
GetIniPath in A-reopen.png identified the matching numbered INI in A.
It was empty at both later samples. This confirms the directory but
does not identify which settings Capture consumed. B and C were
unchanged, and the local D directory was absent at the checked path.

The screenshot shows R1 with Designator selected, garbled Description
and a readable Резистор 10k tooltip. R2 was not pictured in this run.
Rechecking both earlier JP01 exports against Transfer64.db confirmed
exact CP932 descriptions for both parts. The observed failure concerns
inactive display in this Capture environment. No driver change is
indicated by these examples. The evidence does not distinguish a
Capture defect from an interaction with local Windows settings.

#### JP01 system font substitution trial

On Capture CIS 25.1 x64 and alpha.4 (0ee7773), the operator reported
a reboot and normal startup without a private profile override. The
operator had checked that the affected values were absent. The two
supplied registry files were inspected as text only. The test used
both 64-bit and 32-bit views of the following machine key.

```text
HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes
```

| REG_SZ name | Test data |
| --- | --- |
| MS Sans Serif,0 | MS UI Gothic,128 |
| Arial,0 | MS UI Gothic,128 |
| Tahoma,0 | MS UI Gothic,128 |
| MS UI Gothic,0 | MS UI Gothic,128 |

The request includes the character set. Even the last mapping changes
ANSI (0) to SHIFTJIS (128). This could affect interpretation of legacy
text without changing database bytes. Capture's actual drawing call,
the effective subset of entries and the need for the 32-bit view are
unknown. A separate sample INI contained CharSet=128 in both sections.
There is no evidence that Capture consumed it. This trial does not
establish a requirement for Japanese installations in general.

[Microsoft's font substitution guidance](https://learn.microsoft.com/en-us/globalization/fonts-layout/fonts)
treats this as a last resort. Restrict experiments to a disposable
Windows installation with a restorable snapshot. Changes affect other
applications and users and may change Latin text metrics or rendering.
Record the previous type, value and absence of each entry in each view.
For new trials follow the [shared-key instructions](../CAPTURE-LOCALES.md#font-trials).
The original files also named a literal WOW6432Node path. The operator's
undo file deletes all eight entries. It restores the
starting state only if all were absent and no later changes intervened.
Restore previous values where applicable, reboot and verify both views
before testing other locales. The driver and installer do not apply
these substitutions. Do not transplant these mappings to another locale.

In types-20261228T015629.381792Z, ACP/OEM 932 and UI 0411, the installed
DLL matched. All eight rows and seven fields passed the ODBC check.
The trace showed seven read-only connections and seven closes, no LIKE
queries. The database digest was unchanged and the test DSN was removed.
Screenshots 1 through 5 in tests/capture-jp-reopen-0ee7773 show the same
DSN in CIS Explorer and readable inactive ML-04 and ML-02 descriptions
in both Property Editor orientations. Cyrillic spacing remains wide.
ML-05 is an intentionally misleading literal, not a failed ML-03.

For replication, use the read-only --jp-check mode of capture_font_settings.py
in tests/capture-jp-accept-0ee7773. It checks x64 Python, ACP and eight
registry values and logs 31 GDI comparisons under tests/cis-0ee7773/logs/
jp-check-*. MATCH covers configuration only. Compare selected charset
and widths against both controls. Repeat Placement after a full restart
without -i. Require a fresh DSN, both inactive descriptions before and
after reopening, unchanged database and successful DSN cleanup. Record
a separate result for rendering. A repeat with the same settings tests
reproducibility and cannot isolate which mapping mattered.

#### JP01 repeat after Windows restart

In jp-check-20261228T021238.522397Z all eight values matched. GDI
selected charset 128 for charset 0 requests for all four names. Each
measured 136/136/120 for R1 and 52/52/53 for R2 (CP932, Unicode,
Western reading). Before substitution, the MS UI Gothic request for
0 selected 0 and matched the Western control. The observed change is
consistent with the proposed mechanism. A GDI measurement does not
reveal the exact call inside Capture.

In types-20261228T021714.731412Z the x64 alpha.4 driver hash matched.
The eight rows and seven fields passed both CP932 and UTF-16 bindings.
Three read-only connections closed, the database digest matched and
the runner removed the temporary DSN. Screenshots were returned under
tests/capture-jp-accept-0ee7773. Images 1 and 2 show the existing
Резистор 10k and 電子 10k before the new DSN. Placed.png shows that
DSN in CIS Explorer. Image 3 shows new R3 / ML-07 / コンデンサ 10k in
an inactive cell with pending changes. Persistence of R3 was not
tested. This repeat covered reopening old parts and placing a new one,
not a new search run or a repeat of the complete two-part save cycle.
Accept these CP932 display and transfer cases on the tested machine.
Rollback, other installations and other locales require separate checks.

#### Switching test locales

1. Prefer a separate clean VM snapshot per locale. Record OS, display
   language, non-Unicode system locale, active code page, original
   font settings, application version, driver hash and launch method.
   Start with local defaults. Do not assume that all native installations
   share the same fonts or that language determines the active code page.
2. Use a synthetic read-only catalog. Check narrow and wide bindings,
   exact search results, inactive cells, tooltips and saved properties.
   Compare distinguishing text against a Unicode reference. If bytes
   are correct but the inactive grid fails, check font selection and
   character set before considering a substitution.
3. Test any substitution on an isolated snapshot. Change one mapping
   at a time, repeat after restarting, and compare against the restored
   baseline. Log collateral display changes. Never use the JP values as
   a generic fix. A code page number is not a GDI character set.
4. On the JP01 laptop only, --jp-check checks the eight expected values
   before rollback. After restoring the original absent values and
   restarting, --jp-cleared checks absence in both views. It writes
   only the test log. ABSENT is insufficient for a machine that had
   pre-existing entries. Compare against the original inventory there.
   Verify effective rendering separately. Keep system changes outside
   the installer and the test runner.

#### Simplified Chinese baseline

Run capture_field_types.py --only CN936 from tests/capture-cn-936-0ee7773.
This requires ACP 936. The runner uses the same alpha.4 kit with the
China64 profile and a temporary read-only DSN. Reference.txt contains
strict CP936 round trips. Terms.txt includes a four-row positive
control and an absent term. Check both inactive descriptions from
Expected.txt before and after reopening. Keep the stock font baseline.

Under Wine, with process ACP 1252 and test thread LCID 0x0804, direct
and manager simulations exercised trial() with eight rows, seven fields,
six search literals, DBC mapping and cleanup. They did not run Capture
or validate the native ACP 936 startup gate. Japanese E, F and Placement
simulations also passed. See the partial native results below.

#### Native CN936 display and search

JP rollback check jp-check-20261228T024817.360866Z found all eight
values absent. At that sample ACP was still 932 and requests for
Tahoma,0 and MS UI Gothic,0 still selected charset 128. Registry
absence alone does not establish effective font selection after a
restart. Two early attempts stopped at ACP 932 despite UI 0804.
An invalid CP936 selector was rejected. Use --only CN936.

In types-20261228T030304.327605Z the installed x64 DLL matched alpha.4.
ACP/OEM were 936, thread LCID 0804 and user UI 0419. Both bindings
(CP936 and UTF-16) passed all eight rows and seven fields. Grid.png
shows the temporary DSN and all eight descriptions. SQLColumnsW and
SQLDescribeColW matched the DBC. Independent checks of Q1 through Q6,
the SQLExecDirectW controls and the Capture trace agreed.

| Contains | Visible part numbers | Exact LIKE count |
| --- | --- | --- |
| 电池 | ML-03 | 1 |
| 电子 | ML-04 | 2 |
| 电容器 | ML-07 | 1 |
| 电 | ML-03, ML-04, ML-06, ML-07 | 1 |
| 电源 | none | 1 |
| Резистор | ML-02 | 1 |

Nine read-only opens and nine closes were recorded. Database and DBC
digests matched and the temporary DSN was removed. DONE covers cleanup.
Placement failed with ORCIS-6184. The dialog directs the user to the
Capture Session Log. No secondary diagnostic was supplied. After the
searches the trace returned to Resistor enumeration. The DBC matches
the working JP01 mapping except for the DSN name. Both fixtures use
symbol R and footprint RES_0603. JP01.EXP identifies DISCRETE.OLB.

Repeat placement only, invoking CIS Explorer from an active schematic
page. In a [Cadence discussion](https://community.cadence.com/cadence_technology_forums/pcb-design/f/allegro-x-capture-cis/57608/bring-cis-components-to-orcad-capture-error-orcap-2396)
ORCAP-2396 accompanied ORCIS-6184. That secondary code has not been
observed here. Check ML-01 as an ASCII control, then ML-04 and ML-02.
Record the Capture Session Log before closing if any placement fails.
Property transfer and reopening remain unverified on CP936.

#### CN936 placement retry with Capture Session Log

In types-20261228T032121.532876Z all ODBC controls passed. Five
read-only opens and closes, no LIKE filters during manual placement,
unchanged DB and DBC hashes and DSN removal were confirmed. The two
screenshots err.png and place error_new.png are in the previous
CN936-China64 folder. The latter shows an active schematic in SSF_PER1.
The empty err.log adds no evidence. No specific ML number is visible.

The session shows ORCIS-6206 (part management configuration undefined),
then ORCAP-2399 (missing graphic suffix for R) and ORCIS-6184. There is
no ORCAP-2396. Check the current DBC first. It is unknown whether
ORCIS-6206 preceded the selection of the temporary DBC. Use Z as usual.
Single-select the row and inspect Part and Graphic before placing it.
The [Cadence discussion of graphic selection](https://community.cadence.com/cadence_technology_forums/pcb-design/f/allegro-x-capture-cis/66321/using-alternate-schematic-symbols/1409303)
describes Normal and Convert. Test Normal first. Both JP01.EXP records
identify DISCRETE.OLB, R and R.Normal. Both catalogs store R alone.
Do not append a suffix in SQLite. Verify the symbol preview, radio
selection and Session Log after selecting the part. The root cause
of missing graphic selection remains open.

#### CN936 selected part and graphic

The DSN shown in select.png and select1.png matches the native run
types-20261228T033231.230654Z although the images were saved with the
first CN936 run. Both ML-01 (ASCII) and ML-04 (Chinese) show R, the
resistor preview, Normal selected and Convert disabled. Visibility
contains the expected properties. The same highlighted Session Log
lines appear in both images. They cannot identify which selection
triggered ORCAP-2399. The ODBC control passed. Placement remains open.

Compare a plain R via P with ML-01 via Z in the same test design.
Record only newly appended diagnostics. If P succeeds but Z fails,
repeat with the same ACP and profile after temporarily clearing
[Use Local Language](https://community.cadence.com/cadence_technology_forums/pcb-design/f/allegro-x-capture-cis/65971/language-preference-in-capture)
in Capture preferences and restarting Capture. Restore the preference
afterward. This tests a possible interaction between a localized
editor and the graphic selection. No localization defect is established.

#### CN936 linking an existing symbol

**Scope.** Accept CP936 catalog reads, the six Contains cases above
and transfer to an existing symbol on this station. Direct placement
through Z remains open. Saving and reopening the linked Chinese design,
writing to SQLite and other code pages are outside this result.

**Reproduction.** Use Capture 25.1 x64 in Chinese, SQLiteODBC CIS
0.12.0-alpha.4 (0ee7773), ACP/OEM 936, UTF-8 beta off and global ODBC
tracing off. The link run reported thread LCID and Windows UI 0x0804.
The earlier search run had UI 0x0419. No JP font overrides are required
by this procedure. No switch to English was used.

1. Save work and close unrelated designs. Create a disposable local
   project and open a blank page. Record the previous valid DBC.
   The trial used the verified alpha.4 kit in normal PowerShell.

   > Archived x64 trial in `capture-cn-936-0ee7773` with `capture_field_types.py --only CN936`.
   > For a new language check use the [selective procedure](CAPTURE-TESTS.md).

2. Wait for PASS control and READY CN936. Leave PowerShell waiting.
   In Options > CIS Configuration select the new China64.DBC and
   confirm the new temporary DSN. Use only this run's CN936-China64
   directory under tests/cis-0ee7773/logs/types-*. The runner uses
   VARCHAR(64), NoWCHAR=1, OEMCP=1, ForceOEMCP=1, StrictOEMCP=0,
   ReadOnly=1, ForceDSNDatabase=1 and UnicodeSearch=0. Use Terms.txt
   only if repeating the six search controls.
3. Press P on the page. Select RESISTOR in DISCRETE.OLB under
   tools/capture/library. Place one symbol, then press Esc. Repeat
   with a second new symbol for the other language. Do not relink a
   production component.
4. Select one symbol body. Right-click and choose Link Database Part
   (关联数据库 Component). ORCIS-6462 warns that proceeding clears
   Capture undo/redo history. Continue only in the saved test session.
   In CIS Explorer select the current Component > Resistor row ML-04,
   verify Visibility and complete the link. In Update Symbol leave
   replacement of the schematic graphic and property positions
   **unchecked** so the original symbol stays in place. Confirm with
   确定. Repeat for ML-02 on the other symbol.
5. In Edit Properties inspect the inactive Description, Graphic,
   PartNumber, Value and PCB Footprint. Compare with Expected.txt.
   Save pictures next to the new DBC. If checking persistence, save
   and reopen the disposable project before cleanup and record that
   separately. Restore the previous DBC and exit Capture. Press Enter
   in the waiting console and verify Removed and DONE.

**Evidence.** Run types-20261228T034356.118455Z passed SQLColumnsW,
SQLDescribeColW and all 8 by 7 values in CP936 and UTF-16. The user
reported that both direct placement gestures failed. Images 1 and 2
show the link command and undo warning. Image 3 shows RESISTOR on the
sheet versus R in SQLite, with ML-04 selected. Image 4 shows the
unchecked graphic replacement option. Image 5 shows 电子 10k and
RESISTOR.Normal for R2. Image 6 shows the following for R3.

| Property | Observed value |
| --- | --- |
| PartNumber | ML-02 |
| Description | Резистор 10k |
| Value | 10k |
| PCB Footprint | RES_0603 |
| Graphic and Source Part | RESISTOR.Normal |
| Source Library | DISCRETE.OLB |

The four database properties in the first four rows have Ignore=0.
PartType, SchematicPart and Note have Ignore=1. Reading seven columns
does not imply seven copied properties. The database and DBC digests
matched, all 13 read-only connections closed and the DSN was removed.
There were no manual LIKE queries in this repeat.

Linking reused the placed graphic. Direct placement still reported
ORCAP-2399 for R followed by ORCIS-6184. This comparison changed both
the action and the symbol name. It cannot identify the root cause or
establish a localization defect. If investigating later, hold project,
locale, library and DBC mapping fixed and compare otherwise identical
synthetic rows with SchematicPart R and RESISTOR using Z. Check the
library and the newly appended messages for each attempt. Do not edit
the production catalog or add a .Normal suffix based on this result.

#### CP936 repeat with matching regional format and system locale

On alpha.4 x64 (2026-12-28), both Get-Culture and Get-WinSystemLocale
reported zh-CN. In intl.cpl select 中文(简体，中国) in both 格式 and
管理 > 当前系统区域设置. Beta UTF-8 was off. ACP and OEM were 936.
Both 8 x 7 fetches and all six search controls passed. Capture issued
each expected LIKE pattern once. The temporary DSN was removed.

Z on ML-04 still produced ORCIS-6184. Matching the regional format was
insufficient. The dialog did not identify the underlying failure.
P and Link Database Part showed R1 / ML-04 / 电子 10k and
R2 / ML-02 / Резистор 10k, both with R.Normal. The CH1.DSN on disk
predated this run, so these observations cover the live properties only.

The four follow-up ML-04 catalogs used R, DISCRETE\R, RESISTOR and
DISCRETE\RESISTOR. All passed both ODBC fetches and cleaned up the DSN.
None restored Z. The fourth preview shows DISCRETE\RESISTOR with Normal
selected. The session still names R in ORCAP-2399 before ORCIS-6184.
The separate missing file ML (ORCIS-6129) matches the Note value with
Browse=1. Avoid clicking Note. R.NORMAL was rejected by the test CLI
before connection and was never tested in Capture.

#### Traditional Chinese CP950 test procedure

Target Capture CIS 25.1 x64 with alpha.4 (0ee7773), the verified
cis-0ee7773 client kit and the normal Windows font configuration.
Use [Windows CP950](https://learn.microsoft.com/en-us/windows/win32/intl/code-page-identifiers)
for Traditional Chinese (Taiwan). Record the previous non-Unicode
system locale. In intl.cpl choose Administrative > Change system
locale > Chinese (Traditional, Taiwan), leave the UTF-8 beta option
off and restart. A display language change alone does not set the ACP.
Keep the current Windows display language for the initial comparison.
Do not import the Japanese substitutions or override Capture.ini.

1. Save work and close unrelated designs. Use a new disposable local
   project and record the previous valid DBC. Disable global ODBC
   tracing. The trial used normal PowerShell.

   > Archived x64 trial in `capture-tw-950-0ee7773` with `capture_field_types.py --only CP950`.
   > For a new language check use the [selective procedure](CAPTURE-TESTS.md).

2. Require ACP 950, PASS control and READY CP950. Keep the console
   waiting. The script creates a temporary read-only user DSN with
   the CN936 mapping, checks all 56 values as CP950 and UTF-16 and
   runs the eight SQLExecDirectW controls before enabling driver
   tracing for Capture. Select the new Taiwan64.DBC in CIS Configuration.
   Keep the screenshots with this run's Taiwan64.log and Taiwan64.db in
   tests/cis-0ee7773/logs/types-*/CP950-Taiwan64.
3. From the schematic press Z for browsing. Compare Grid.png with
   Reference.txt and check the new DSN name. Paste each line of Terms.txt
   separately in Description > Contains. Clear the previous filter.
   Capture input and results in Q1.png through Q8.png.

| Query | Literal | Required rows |
| --- | --- | --- |
| Q1 | 電池 | ML-03 |
| Q2 | 電子 | ML-04 |
| Q3 | 電容器 | ML-07 |
| Q4 | 電 | ML-03, ML-04, ML-06, ML-07 |
| Q5 | 電源 | none |
| Q6 | 功率 | ML-02 |
| Q7 | 繁體 | ML-05 |
| Q8 | 連接器 | ML-08 |

4. Clear the filter and use the [existing symbol procedure](#cn936-linking-an-existing-symbol)
   with two new RESISTOR symbols from DISCRETE.OLB via P. Linking
   clears the undo history. Leave graphic replacement unchecked.
   Verify ML-04 / 電子 10k and ML-02 / 功率 10k against Expected.txt.
   The CP950 bytes of 功率 are A5 5C B2 76. The 5C is a trail byte.
   Check the actual properties and inactive cells before and after
   saving and reopening without refresh. Record Placed.png and
   Reopened.png. If rendering differs, capture the active cell and
   tooltip too. Direct Z placement is outside this test.
5. Restore the prior DBC, exit Capture and press Enter in the console.
   Check Removed and DONE even if an earlier step failed. Review the
   trace, DB and DBC digests and pictures separately. Capture the
   relevant Session Log lines on failure. Keep the test locale until
   review, then restore the previous locale and restart if appropriate.

Offline verification compared all eight SQLite result sets. Under
Wine with system ACP 1252 and test thread LCID 0404, the direct DLL and
driver manager simulations passed 8 x 7 bindings and all eight queries.
Control-only and no-trace cases were distinguished. The unmodified
command rejected ACP 1252 before DSN creation. Simulated CN936, E, F
and Placement regressions passed. Native results follow below.

#### Native CP950 display, searches and property transfer

The first attempt stopped with ACP 936 despite UI 0404. In
types-20261228T142136.007993Z, ACP and OEM were 950 and both thread
LCID and Windows UI were 0404. Capture showed English controls. The
alpha.4 x64 driver hash matched. Both CP950 and UTF-16 bindings passed
for all eight rows and seven fields. Grid.png and Q1 through Q8 match
the expected rows above and independent SQLite checks. All eight LIKE
literals reached the driver exactly, with Q8 repeated once. In Q6 the
A5 5C B2 76 marker returned ML-02. The displayed ML-05 suffix is clipped
in the narrow results column. The full value is visible in properties.

The operator reported successful placement via Z and linking via P.
The screenshots document different rows from the suggested pair.

| Evidence | Route | Reference | PartNumber | Inactive Description | Graphic |
| --- | --- | --- | --- | --- | --- |
| p1.png, p2.png | Z | R3 | ML-05 | 繁體測試 10k | R.Normal |
| p3.png, p4.png | P then Link Database Part | R4 | ML-07 | 電容器 10k | R.Normal |

Both property views show Value 10k and PCB Footprint RES_0603. The link
dialog shows R from Design Cache, matching source packages and graphic
replacement unchecked. A missing PCB Footprint message for R4 is visible
during linking. The subsequent property view contains RES_0603. No
post-link DRC rerun is established. This run does not isolate the cause
of the earlier CP936 placement failure.

All 15 read-only connections closed. The database and DBC retained
their recorded hashes and the temporary DSN was removed. The captured
tabs show pending edits. The available JP01.DSN predates the run and
contains neither ML-05 nor ML-07. No reopened view or new export was
provided. Verify R3 and R4 in the saved test design without refreshing
from CIS before accepting persistence. ML-02 and ML-04 were tested for
search and binding only in this run.

#### CP950 saved design follow-up

After the operator saved the design, JP01.DSN measured 13,312 bytes
(SHA256 7ebfb64c5625dce16d1d8a43ef9c0446f3053d0e38851adad89b407a3bacc603).
A read-only check of the compound file found R3 and R4 in the PAGE1
stream. In Library, each part number was followed by a length and
the exact CP950 description derived from Taiwan64.db, once each.

| Reference in property view | Part number | Description | Stored bytes |
| --- | --- | --- | --- |
| R3 | ML-05 | 繁體測試 10k | C1 63 C5 E9 B4 FA B8 D5 20 31 30 6B |
| R4 | ML-07 | 電容器 10k | B9 71 AE 65 BE B9 20 31 30 6B |

This confirms persistence of both descriptions. The reference mapping
comes from p2.png and p4.png. Rendering after restarting Capture was
not observed. The design still contains earlier CP932 strings. Preserve
it as evidence and use a separate project for the next code page.

#### Korean CP949 test procedure

Use Windows Korean (Korea) as the non-Unicode system locale, UTF-8
beta off, and restart. Keep the current display language, ordinary
fonts, Capture 25.1 x64, installed alpha.4 driver 0ee7773 and verified
client kit. No Japanese font overrides. Use a new local project with
a blank sheet. Save work before linking because linking clears undo
history. Record the previous DBC and keep global ODBC tracing off.

> Archived x64 trial in `capture-kr-949-0ee7773` with `capture_field_types.py --only CP949`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

1. Require ACP 949, PASS control and READY CP949. Keep the console open.
   In Options > CIS Configuration choose the new Korea64.DBC. Verify
   the temporary DSN and Description mapping. Use the generated files in
   tests/cis-0ee7773/logs/types-*/CP949-Korea64 for this run only.
2. Open CIS Explorer with Z, compare Grid.png to Reference.txt and
   paste Terms.txt lines into Description > Contains one at a time.
   Clear the previous filter and capture Q1.png through Q8.png.

| Query | Literal | Required rows |
| --- | --- | --- |
| Q1 | 전지 | ML-03 |
| Q2 | 전자 | ML-04 |
| Q3 | 콘덴서 | ML-07 |
| Q4 | 전 | ML-03, ML-04, ML-06 |
| Q5 | 전원 | none |
| Q6 | 힣 | ML-02 |
| Q7 | R | ML-01 |
| Q8 | 커넥터 | ML-08 |

The synthetic marker 한글힣 ends with C6 52 in CP949. A search for
ASCII R (52) must not match ML-02. The independent SQLExecDirectW
controls test Unicode literals. Inspect Capture input, driver trace
and returned rows separately for actual UI behavior.

3. Clear filters. Try direct placement with Z for ML-04. If blocked,
   save the Session Log, then use the existing symbol path for both
   parts. Place a new RESISTOR from DISCRETE.OLB via P for ML-02.
   Right-click the symbol, choose Link Database Part, verify the row
   and leave graphic replacement unchecked. Record the actual route.
4. Inspect ML-04 / 전자 10k and ML-02 / 한글힣 10k in inactive cells,
   plus Value and PCB Footprint. Compare with Expected.txt. Save the
   new design, close and reopen without refresh, and capture both states.
   Restore the prior DBC, exit Capture and press Enter. Require Removed
   and DONE. Assess rendering and persistence independently of cleanup.

SQLite controls passed. Wine with process ACP 1252 and test thread
LCID 0412 passed CP949 and UTF-16 bindings for 8 x 7 fields, all eight
queries and cleanup through the direct DLL and manager simulations.
Control-only and missing-trace cases were distinguished. The normal
command rejected ACP 1252 before creating a DSN. CP932 E, F and
Placement, CN936 and CP950 simulations passed. Native CP949 is pending.

#### Native CP949 question marks and thread locale control

In types-20261228T152811.497439Z the installed x64 alpha.4 DLL matched.
Python reported ACP/OEM 949, thread LCID 0412 and Windows UI 0412.
All 56 fields passed both CP949 and UTF-16 binding checks. Eight
SQLExecDirectW controls passed, including the distinct 힣 and R results.
The Capture trace shows 12 read-only connections and 12 closes with no
LIKE statements. The UI search suite remains unverified. Both hashes
matched and the temporary DSN was removed.

Grid.png shows question marks in all seven Korean descriptions. The
operator reported failure via Z. Image 2 shows ORCIS-6129 (file not
found) on the link screen. It does not identify the file or establish
the cause of the direct placement failure. Image 4 shows R1 linked to
ML-05, RESISTOR.Normal, RES_0603 and 10k, with ??? 10k in Description.

| ML-05 | Bytes including suffix |
| --- | --- |
| SQLite 테스트 10k encoded as CP949, also verified by control fetch | C5 D7 BD BA C6 AE 20 31 30 6B |
| KR01.DSN Library stream, Description after linking | 3F 3F 3F 20 31 30 6B |

Changing the font cannot restore the missing characters in that file.
Preserve KR01 as evidence. Re-link from the original SQLite fixture in
a fresh design after the grid is correct. No font substitution or edit
of the source data is indicated.

The Windows settings screenshot shows Korean UI and input, Traditional
Chinese (Taiwan) regional format and Japan location. The driver uses
CP_THREAD_ACP for narrow Windows conversion with ANSI file APIs.
Neither GetACP in Python nor the SQL trace measures the bound bytes
in Capture. The [Windows conversion documentation](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)
distinguishes the thread ANSI code page. In an alpha.4 Wine simulation
(process ACP 1252), LCID 0412 delivered all Korean values. Changing the
fetching thread to 0404 reproduced the exact question-mark pattern for
all seven rows through both the DLL and driver manager. StrictOEMCP=1
reported SQLSTATE 22018 on the first lossy fetch. This establishes a
possible mechanism, not the actual thread locale in Capture.

Repeat only the grid with the following command. The switch changes
only the temporary CP949 DSN. It logs user and system locale IDs.
Capture may mask a driver error. Record the actual error or grid.

> Archived x64 trial in `capture-kr-check-0ee7773` with `capture_field_types.py --only CP949 --strict-kr`.
> For a new language check use the [selective procedure](CAPTURE-TESTS.md).

Compare the current state with Korean (Korea) as the current user's
regional format under intl.cpl > Formats. Close Capture between tests.
Keep system locale, UI, location, profile and fonts fixed. Do not copy
settings to other accounts. Restore the prior valid DBC and exit Capture
before ending each test. Compare the same grid in normal mode after a
successful strict run.

Native alpha.4 x64 strict results (2026-12-28)

Both runs used identical SQLite files, ACP/OEM 949, system LCID 0x0412
and StrictOEMCP=1. Both passed the external CHAR/WCHAR controls and all
eight SQLExecDirectW searches. These searches did not exercise Capture's UI.

- A, user LCID 0x0404 (Taiwan). Capture showed ORCIS-6245 and ORCIS-6020
  and displayed only the ASCII row ML-01. The SQLite trace includes the
  component SELECT. No native SQLSTATE was captured.
- B, user LCID 0x0412 (Korea). Capture displayed all eight rows. The
  operator reported successful placement via Z and linking via P.
  The saved KR01.DSN Library stream contains the expected CP949 descriptions
  for ML-04, ML-07 and ML-08. The previous ML-05 still contains literal
  question marks. Re-link damaged properties from the original database
  after correcting the format and backing up the design.

For this configuration use Win+R, intl.cpl, Formats, Korean (Korea),
then sign out and back in. No additional font substitution was needed.
The user format affected the outcome. Capture's thread LCID and the exact
conversion site remain unmeasured.

With both locale IDs still 0x0412 and StrictOEMCP=0, the normal run
passed 8 x 7 bound values in both encodings and all eight external searches.
Capture displayed the grid and the operator reported placement via Z.
The saved KR01.DSN additionally contains ML-02 with the exact CP949
description including the final syllable (C6 52). The three earlier
Korean descriptions survived. The temporary DSN was removed and the run
reached DONE. A separate post-reopen screenshot was not identified.

#### Western Europe CP1252 and Central Europe CP1250

On alpha.4 x64, en-US, ACP 1252, OEM 437, StrictOEMCP=0, run
types-20261228T191630.873871Z passed 56 fields each in CP1252 and
UTF-16. All eight Capture screenshots matched the search controls,
including two matches for é and none for Strasse. The trace recorded
each expected LIKE once and nine read-only opens. The DSN was removed.
The operator reported Z and P placement. Both property views and the
saved EU01.DSN Library stream retained ML-04 Précision € 10k and ML-02
Straße 10k (80 for €, DF for ß). No separate post-reopen image identified.

For CP1250 choose Polish (Poland), polski (Polska), for both user format
and system locale. Run capture_field_types.py --only CP1250 with ACP 1250.
Match the grid to Reference.txt. Query Description Contains using Terms.txt.
Expect two hits for č and none for Lodz. Use Z for ML-04, link an existing
resistor via P for ML-02 and compare Expected.txt after saving and reopening.

CP1250 run types-20261228T195121.862186Z used pl-PL, ACP 1250, OEM 852
and English UI. Both 56-field controls passed. The eight UI screenshots
matched the search controls. Twelve LIKE statements included three extra
Lódz inputs and two Lodz queries. The DSN was removed. EU-02.DSN retained
Łódź 10k, Napięcie € 10k and Đakovo 10k in CP1250. Only ML-04 was visible
in the separate reopen screenshot. The grid clipped long descriptions.

For CP1253 select Greek (Greece), Ελληνικά (Ελλάδα), in both lists.
Use --only CP1253. Widen Description. With UnicodeSearch=0, distinguish
σ from ς and check that Ταση does not match Τάση. Capture both ML-04
and ML-02 after reopening the disposable project.

CP1253 run types-20261228T202339.272866Z used el-GR, ACP 1253, OEM 737
and English UI. Both 56-field fetches and all eight searches passed.
The trace contained each planned LIKE once. Capture showed three rows
for σ and two for ς. EU-03.DSN retained Αντίσταση, Τάση €, Ασφάλεια and
Διακόπτης with the 10k suffix. The post-reopen image showed ML-05 alone.
The screenshots do not establish which gesture placed each instance.

For CP1254 use Turkish (Türkiye), Türkçe (Türkiye), tr-TR. With
UnicodeSearch=0, expect ASCII I and i to match the same rows. Query İ
and ı separately. Use Terms.txt to preserve the exact input characters.

CP1254 run types-20261228T213050.274867Z used tr-TR, ACP 1254 and OEM
857. Both 56-field controls and all eight queries passed. Capture issued
11 LIKE statements including repeats of I and i. Both returned ML-01,
ML-02 and ML-03. İ returned ML-04 and ı returned ML-02, ML-05 and ML-08.
The DSN was removed. EU-04.DSN retained Işık, İletken €, Bağ and Çıkış
with the 10k suffix. The four property images preceded the final save.
They do not independently verify reopening or distinguish Z from P.

For CP1257 select Lithuanian (Lithuania), lietuvių (Lietuva), lt-LT.
Run --only CP1257. Check the Lithuanian, Latvian and Estonian rows.
Use Z for ML-04 and P plus Link Database Part for ML-02. Capture both
after reopening without refreshing from the database.

CP1257 run types-20261228T220511.389309Z used lt-LT, ACP 1257, OEM 775
and English UI. Both 56-field fetches and all eight searches passed.
Capture issued three extra LIKE queries for e, n and o. The two labeled
reopen images showed Įtampa ir srovė € 10k via Z and Varža 10k via P.
EU-05.DSN retained both plus Maiņstrāva 10k and Võimsus 10k.

For CP1251 select Russian (Russia), русский (Россия), ru-RU. Run
--only CP1251. With UnicodeSearch=0 verify that ё finds ML-02 and ML-03
and Разъем does not match Разъём. Reopen ML-04 (Z) and ML-02 (P).

CP1251 run types-20261228T223949.657579Z used ru-RU, ACP 1251, OEM 866
and English UI. Both 56-field fetches and all eight queries passed.
Each expected LIKE occurred once. The EU-06.DSN Library stream contained
the exact CP1251 descriptions for ML-02, ML-04, ML-05 and ML-06. Reopen
images showed ML-04 via Z and ML-02 via P with intact text.

For CP1255 use Hebrew (Israel), עברית (ישראל), he-IL. Run --only CP1255.
Distinguish final mem and regular mem. Compare mixed-direction ML-04
with Expected.txt in Notepad and check the saved bytes separately.
Capture both properties after reopening without refreshing the catalog.

#### Hebrew CP1255 on Capture 25.1 x64, alpha.4

With Hebrew user and system locales, the grid showed Western glyphs
even with Tahoma 14 and CharSet=177 in the isolated CIS Spreadsheet
profile. Editing displayed Hebrew. In types-20261229T005748.573639Z
both Hebrew query literals reached SQLite unchanged despite the grid.

On the disposable station, the v2 test first verified all four names
were absent in both registry views. FontSubstitutes is shared across
[WOW64 views](https://learn.microsoft.com/en-us/windows/win32/winprog64/shared-registry-keys).
The test wrote four REG_SZ values once under HKLM, then restarted Windows.
MS Sans Serif,0, Arial,0 and MS UI Gothic,0 mapped to Arial,177.
Tahoma,0 mapped to Tahoma,177. This affects other applications and
users. Do not overwrite existing values or ship these as driver defaults.

In he-after-20261229T011706.041118Z all four charset 0 requests selected
177. Tahoma ML-04 ANSI width changed from 110 to 114, matching Unicode.
Segoe UI and both MS Shell Dlg controls still selected 0 for explicit
charset 0 requests. The tooltip font was not measured.

Run types-20261229T011721.192224Z passed both 56-field reads and all
eight searches. Each expected LIKE appeared once. The temporary DSN
was removed. Hebrew glyphs appeared in the grid and inactive properties.
IL-01.DSN retained exact CP1255 descriptions for ML-02, ML-04, ML-06
and ML-08. The ML-02 reopen screenshot shows Hebrew in the cell but
Western glyphs in its tooltip. Mixed-direction display can separate 10
from k visually. Verify logical order separately from rendering.
Only ML-02 has a dedicated reopen image. Individual placement routes
are not established by these screenshots.

After undo and restart, he-restored-20261229T013905.320167Z/session.log
matched he-before-20261229T011015.189118Z/session.log byte for byte.
This verifies the tested registry values and GDI measurements only.

### Reproducing the CP1255 font test

This is a temporary diagnostic for a disposable Windows x64 machine.
It affects every user and can break Western text in other applications.
Save work and close Capture. Keep the locale, fonts, DPI and isolated
Capture profile B fixed. The first four substitutions worked together
on this laptop. The last three are experimental. The actual tooltip
font is unknown. A group result cannot identify the responsible family.

#### Manual procedure and emergency recovery

1. Open the native Registry Editor using Win+R and `regedit`. Approve
   UAC. Select the existing key below and use File > Export > Selected
   branch. Keep the export private and local. Record the initial absence
   of every proposed value. Stop if any target exists. Do not overwrite
   existing values. Do not change the unsuffixed system aliases.

   `HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes`

2. Use Edit > New > String Value (REG_SZ). Type each name exactly,
   including the comma and zero. Double-click, enter the data and click
   OK. Use the base rows alone to reproduce the original experiment.
   Use all seven for the tooltip experiment. This key is
   [shared between Windows registry views](https://learn.microsoft.com/en-us/windows/win32/winprog64/shared-registry-keys).
   Edit once. Do not create a separate WOW6432Node path.

| Group | Value name | REG_SZ data |
| --- | --- | --- |
| Base | MS Sans Serif,0 | Arial,177 |
| Base | Arial,0 | Arial,177 |
| Base | Tahoma,0 | Tahoma,177 |
| Base | MS UI Gothic,0 | Arial,177 |
| Tips | Segoe UI,0 | Segoe UI,177 |
| Tips | MS Shell Dlg,0 | Arial,177 |
| Tips | MS Shell Dlg 2,0 | Tahoma,177 |

3. Read back the entries, restart Windows and inspect the same saved
   ML-02 and ML-04 cells and their tooltips. Compare against the base
   screenshots. Do not save the project.
4. For manual rollback, open the same key. Delete **only** the values
   created in this run that were absent before and still match the exact
   type and data in the table. For a partial scripted run consult
   `he-active.json`, `he-active.writes` and the apply log. The historical
   journal records attempted names. The unified tool records completed
   writes. Preserve any unexpected change.
   Never delete the key or import the whole branch to undo additions.
   Importing a .reg export alone does not remove newly added values.
5. Restart again. Confirm all added names are absent in both views.
   With a scripted baseline use `restored` to compare GDI as well.
   Avoid concurrent registry changes. Identical external writes cannot
   be distinguished from test values.

#### Automated test phases

For new runs use the [unified procedure](../CAPTURE-LOCALES.md#automated-font-trial).
The original commands below still work with **both** `capture_hebrew_fonts.py`
and `capture_locale_fonts.py` in the same folder. The first file now
launches the second with Hebrew selected by default.

The original station used a sibling of `cis-0ee7773` under `tests`.
For the wrapper, invoke from the script directory. Use the same profile throughout. Add `--profile base`
to **each** command for the four-value control. The default is `tips`.
Use a dedicated, trusted local copy. Verify its hash before elevation.
Keep the active files on the same machine. Use one runner at a time.

~~~powershell
py -3-64 -I -B .\capture_hebrew_fonts.py before
py -3-64 -I -B .\capture_hebrew_fonts.py apply
~~~

Run only apply and undo elevated. Require exit code zero at each step.
Restart Windows between apply and after. Inspect GDI outcomes in
`tests/cis-0ee7773/logs/he-reg-*/session.log`. A successful registry
check does not imply that Capture draws the tooltip with that font.

~~~powershell
py -3-64 -I -B .\capture_hebrew_fonts.py after
~~~

After a successful apply or interrupted write, always schedule cleanup,
even if the UI test fails. Each write is checked. On exceptions apply
attempts to remove completed writes. Undo can be repeated before restored.

~~~powershell
py -3-64 -I -B .\capture_hebrew_fonts.py undo
~~~

Restart Windows again before comparing the registry and GDI baseline.

~~~powershell
py -3-64 -I -B .\capture_hebrew_fonts.py restored
~~~

Successful verification archives the baseline and write journal. A
mismatch retains recovery files for review. The script does not change
the locale, reboot Windows or edit any Capture profile.

#### Hebrew tooltip result on the disposable station

With all seven values, tip02.png and tip04.png showed Hebrew instead
of Western substitutions in both the idle cells and the Property Editor
tooltips. The mixed-direction display of 10k still needs visual care.
No tooltip was available in the CIS grid on this installation. Capture
a grid screenshot only. Run types-20261229T015843.110797Z passed both
ODBC controls, recorded five read-only opens and removed the DSN.
There were no manual searches in this tooltip-only repeat.

Apply verified all seven values. No separate after-phase GDI log was
available for this run. The three extra values were tested together.
Undo removed all seven. After reboot, he-reg-20261229T020549.520137Z
matched the seven absent values and all 34 GDI baseline lines from
he-reg-20261229T015318.143093Z. This verifies the tested settings only.

#### Arabic CP1256 baseline

Start without substitutions. Select Arabic (Saudi Arabia), العربية (المملكة العربية السعودية),
ar-SA, for user format and system locale. Use --only CP1256. Compare
the connected Arabic letters and the order of R12, 25 V and 10k with
Notepad. Test ة and ه separately. Check the Property Editor tooltip,
idle cell and edit mode before and after reopening AR-01.

Arabic baseline types-20261229T021332.004697Z (ACP 1256, OEM 720, user
and system ar-SA, English UI) passed 56 values in each encoding and eight
external searches. All eight expected LIKE patterns appeared among 15
Capture statements. Replaying the SELECTs against the unchanged read-only
fixture gave the expected IDs, including ML-04 for R12. This does not
measure what Capture fetched. The operator reported no visible results
and Q1 to Q3 show no result rows. Keep interactive search open.
AR-01.DSN contains exact CP1256 bytes for ML-02 and ML-04 placed via Z.
The inactive view matches those bytes decoded as CP1252. Editing showed
Arabic. P and post-reopen display remain unverified. Compare full-window
PartNumber and Description searches before and after the charset 178 test.

#### Arabic CP1256 repeat and rollback

Search already worked before font changes in types-20261229T023428.515135Z
for ML-04, R12 and مكثف. The earlier UI failure remains unexplained.

The station already had MS Sans Serif,0 mapped to MS Sans Serif,178.
Preserve that value throughout. On this disposable station the v2 trial
added six previously absent REG_SZ values in the shared FontSubstitutes
key above. Arial,0, MS UI Gothic,0 and MS Shell Dlg,0 mapped to Arial,178.
Tahoma,0 and MS Shell Dlg 2,0 mapped to Tahoma,178. Segoe UI,0 mapped to
Segoe UI,178. After restart all six charset 0 probes selected 178.
This was a group test with system-wide side effects. To revert, remove
only those six exact test mappings if still unchanged, then restart.
Never use the Hebrew rollback on this Arabic baseline.

In types-20261229T024855.825232Z, all eight manual LIKE filters appeared
once with the expected UI results. Arabic was legible in the grid,
properties and tooltips. Mixed-direction text may visually separate 10
and k. AR-01.DSN contained the expected CP1256 descriptions for ML-02,
ML-04, ML-06 and ML-08. Reopen screenshots show ML-06 and ML-08.
The temporary DSN was removed. After rollback, ar-reg-20261229T030420.849041Z
matched all seven original values and 34 GDI lines from
ar-reg-20261229T024559.647382Z.

#### Thai CP874 baseline

Select Thai (Thailand), ไทย (ไทย), th-TH for both locale settings.
Use --only CP874 without font overrides. Compare marks above and below
the line against Reference.txt. Test ต้าน and ตาน separately. Verify
ML-04 (Z) and ML-02 (P plus Link Database Part) after reopening TH-01.

CP874 baseline types-20261229T031246.571790Z on alpha.4 used ACP and OEM
874, th-TH and English UI. The two 56-field controls and all eight searches
passed. The trace recorded nine LIKE queries including R12 twice. The
temporary DSN was removed. TH-01.DSN retained exact CP874 descriptions for
ML-02, ML-04, ML-06 and ML-08. The ML-02 and ML-04 edit views showed Thai.
Inactive cells and tooltips showed CP1252 interpretations of CP874 bytes.
A separate post-reopen UI check remains open.

The isolated Thai font experiment targets Tahoma,222 only for missing
charset-zero entries from the seven-name Hebrew list. Preserve all existing
entries and compare the original registry and GDI snapshot after rollback.
The following repeat tested five additions. The [current tool](../CAPTURE-LOCALES.md#font-trials)
requires the same two pre-existing values and leaves them in place.

#### Thai font result and recovery

On this station MS Sans Serif,0 and MS Shell Dlg,0 already mapped to
MS Sans Serif,222. Both were preserved. The temporary Tahoma,222 entries
for Arial,0, Tahoma,0, MS UI Gothic,0, Segoe UI,0 and MS Shell Dlg 2,0
all selected charset 222 after restart. In types-20261229T033030.621221Z
the grid, idle properties and tooltips displayed Thai. The TH-01 repeat
showed ML-02, ML-04, ML-06 and ML-08. ต้าน matched ML-02 and ตาน returned
no rows. The temporary DSN was removed. After undo and restart the seven
original values and all 34 diagnostic lines matched between
th-reg-20261229T032712.420555Z and th-reg-20261229T034049.222761Z.
The test changes fonts system-wide. Never remove pre-existing values.

#### Vietnamese CP1258 baseline

Select Vietnamese (Vietnam), Tiếng Việt (Việt Nam), vi-VN, in both
lists. Run --only CP1258 without font substitutions. Terms.txt uses
CP1258-compatible vowels plus separate tone marks. Paste each term exactly.
With UnicodeSearch=0, composed NFC equivalents may look identical but
produce different LIKE results. The runner counts both spellings in
the trace. Inspect the bytes and the actual grid separately. Reopen
VN-01 and compare the idle, tooltip and edit views for ML-04 and ML-02.

CP1258 run types-20261229T035028.773448Z used vi-VN, ACP and OEM 1258
and English UI. Both 56-field controls and all eight direct queries passed.
Capture submitted 13 LIKE statements. Q2 first used U+01A1 alone twice
(ML-02 and ML-06). The retry added U+0309 and returned ML-02 only.
Q1 used U+00EA alone three times. This matched ML-02 and ML-03 just like
U+00EA U+0323, so the visible rows cannot verify the complete input.
Neither missing mark was replaced by a precomposed NFC character in SQL.
The trace cannot establish where the marks were lost. Q3 through Q8 each
matched the exact expected literal. VN-01.DSN contains the exact CP1258
descriptions for ML-02, ML-04, ML-06 and ML-08. The reopen screenshot
shows ML-08. No font workaround was used. The temporary DSN was removed.

For the focused repeat use the same CP1258 command. In the new DBC
folder open Q1-full.txt, Q1-base.txt, Q2-full.txt and Q2-base.txt in
Notepad one at a time. Select all and copy. These files have no trailing
newline. Clear the filter before each paste. Expect ML-02 and ML-03
for both Q1 forms, ML-02 for Q2-full and ML-02 plus ML-06 for Q2-base.
Confirm all four literals from the trace. Skip placement for this repeat.

The repeat at 20261229T040808Z used the original runner. Capture sent
Q1-base (EA), Q2-full (F5 D2), then Q1-full (EA F2, U+00EA U+0323).
Read-only replay returned ML-02 and ML-03 for both Q1 forms and ML-02
for Q2-full. The final screenshot matches. Only the trace distinguishes
the two Q1 inputs. All eight original literals reached SQL across the
two runs. The temporary DSN was removed. The four-file comparison above
remains optional. The cause of the earlier missing mark is unknown.
