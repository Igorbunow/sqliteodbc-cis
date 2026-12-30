# OrCAD Capture CIS on multilingual Windows

[Documentation](../docs/README.md) · [Application guide](../docs/APPLICATIONS.md) · [Test index](tests/README.md)

Start here if the catalog looks correct in a Unicode editor but Capture
shows question marks, empty fields or garbled text. These recipes come
from Capture CIS 25.1 x64 and sqliteodbc-cis 0.12.0-alpha.4 on one Windows
test station, with follow-up checks on 0.12.0-rc.1. They cover one
legacy code page at a time. See the [results by language](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
for search, Z placement, P linking and reopen evidence.

For a visual check of the **field names** themselves, follow the
[localized CAD examples](../docs/CAD.md#capture-language-examples).
The [Russian walkthrough](../docs/capture/ru-RU.md) includes the wizard,
a saved configuration, a query and two property tooltips.

To generate just one catalog, select a single search term or reproduce
a Windows session, use [the test procedure](tests/CAPTURE-TESTS.md).
The [language index](unicode/INTERNATIONAL.md#language-index) covers
the separate 70-row ODBC dataset.

1. [Choose a Windows locale](#choose-a-windows-locale) and check the catalog.
2. [Identify the failing view](#identify-the-failing-view). Stop if text is correct.
3. Only for a disposable test system with a restorable snapshot, compare
   the [four font trials](#font-trials). Choose **one** method,
   [Python](#automated-font-trial) or [Regedit](#manual-font-trial).
4. [Check the result](#check-the-result), undo the trial and verify
   recovery **before** changing languages.

## Choose a Windows locale

Use a copy of the design and a read-only test catalog. Close Capture.
Record the current Windows language, format, system locale, Beta UTF-8
checkbox, DBC, DSN and active Capture.ini. Keep a familiar sign-in keyboard.
Changing the system locale affects all legacy applications. Prefer one
clean virtual machine snapshot per locale.

1. Press **Win+R**, enter `ms-settings:regionlanguage` and press **Enter**.
   Add input support if needed. The Windows display language can usually
   stay English. The first Japanese trial used Japanese display language,
   region Japan and Microsoft IME. The RC1 repeat used English (0409)
   with both locale settings on ja-JP. Sign out and back in after a UI change.
2. Press **Win+R**, enter `intl.cpl`. Under **Formats** choose the row
   below. Under **Administrative > Change system locale** select the same
   locale for non-Unicode programs. For Simplified Chinese look for
   **格式** and **管理**. Leave **Beta: Use Unicode UTF-8 for worldwide
   language support** unchecked for this legacy test. Click **OK**,
   apply and restart Windows. Changing only the keyboard or UI is insufficient.
3. Check the active ANSI code page (ACP) and both locale names using
   [the optional check](#check-windows-without-changing-it). Use the exact
   locale tag in column two. The format matters even when the ACP is right.

| Language | Tag | Windows selection | ACP | First check |
| --- | --- | --- | --- | --- |
| Japanese | ja-JP | 日本語 (日本) | 932 | MS UI Gothic grid first, then idle properties and tooltips |
| Simplified Chinese | zh-CN | 中文(简体，中国) | 936 | Mainland China. Use P and Link Database Part if Z fails |
| Traditional Chinese | zh-TW | 中文(繁體，台灣) | 950 | Taiwan. Widen Description |
| Korean | ko-KR | 한국어(대한민국) | 949 | Match both lists. Re-link damaged values from a clean source |
| English, Western Europe | en-US | English (United States) | 1252 | Compare € and ß |
| Polish, Central Europe | pl-PL | polski (Polska) | 1250 | Widen Description and check Łódź |
| Greek | el-GR | Ελληνικά (Ελλάδα) | 1253 | Compare σ and ς |
| Turkish | tr-TR | Türkçe (Türkiye) | 1254 | Compare I, i, İ and ı |
| Lithuanian, Baltic | lt-LT | lietuvių (Lietuva) | 1257 | Check Į, ņ and õ |
| Russian, Cyrillic | ru-RU | русский (Россия) | 1251 | Check ё, ґ and ў |
| Hebrew | he-IL | עברית (ישראל) | 1255 | Check inactive properties, tooltips and direction |
| Arabic | ar-SA | العربية (المملكة العربية السعودية) | 1256 | Check joined letters, direction and tooltips |
| Thai | th-TH | ไทย (ไทย) | 874 | Check marks above and below letters and tooltips |
| Vietnamese | vi-VN | Tiếng Việt (Việt Nam) | 1258 | Copy the whole vowel including its tone mark |

### Check Windows without changing it

This step works independently of the driver, Capture and the acceptance kit.
Use 64-bit Windows Python 3 with the Python launcher. Copy only
[capture_locale_fonts.py](tests/capture_locale_fonts.py) from a trusted
checkout to a new local folder, for example `C:\CIS-test\tests\fonts`.
Use a private folder protected against changes by other users. In normal
PowerShell open that folder. Replace `ja-JP` with any tag above.

~~~powershell
Set-Location C:\CIS-test\tests\fonts
py -3-64 -I -B .\capture_locale_fonts.py check --locale ja-JP
~~~

Expect `DONE check` and matching ACP, format and system locale. UI language
is informational. On `STOP`, open the printed session.log and compare the
three fields before proceeding. Each run writes a new log under
`logs\` beside `capture_locale_fonts.py`. The check reads Windows
settings and leaves them unchanged. The script never changes the locale,
restarts Windows, edits an INI file or installs a font.

## Identify the failing view

1. Compare known text in a Unicode editor and the original catalog. Use
   the [dedicated DSN setup](README.md#japanese-text-in-cis-explorer)
   for the legacy test. The tested DSN used `NoWCHAR=1`, `OEMCP=1`,
   `ForceOEMCP=1`, `StrictOEMCP=0`, `ReadOnly=1`, `ForceDSNDatabase=1`,
   `UnicodeSearch=0` and `CatalogMode=Standard`. Leave write overrides off.
   Use matching VARCHAR(64) and DBC type 12, length 64 for the test fields.
   Reconnect. These switches cannot choose a code page for Windows.
2. Check **CIS Explorer**, the **Property Editor** cell while editing,
   the same cell after clicking away and its tooltip. Compare with the
   saved value after closing and reopening a copy without refreshing.
   A clipped column may simply need widening. CIS Explorer had no grid
   tooltips on this station.
3. **Literal question marks in the saved data** require a clean source.
   Back up the design, correct the locale and re-link. A font cannot
   reconstruct lost text. For empty fields check DBC types and bindings.
   For [CP936 placement errors](README.md#simplified-chinese-in-capture-cis-cp936)
   use the existing-symbol workaround. Font changes did not form part of it.
4. **Japanese grid only** — close Capture, back up the active INI and
   follow the [private profile procedure](README.md#japanese-text-in-cis-explorer).
   Use `[CIS Spreadsheet]`, `Font=MS UI Gothic`, `Size=14`. Pass the
   directory to `-i`. Verify the loaded path. A separate `[Spreadsheet]`
   change did not reliably fix inactive properties. Launch normally to
   stop using the copy.
5. **Correct stored text but garbled idle cells or tips** — try the
   normal local fonts first. If the fault persists, the following trials
   cover idle cells and tooltips separately. The other ten rows above had no
   registry workaround in our protocol.

## Font trials

**Last resort on a disposable Windows installation only.** Take a restorable
snapshot first. These machine-wide changes affect every user and can alter
Latin text or break other applications. Close Capture. Avoid concurrent
changes. Never mix languages, methods or active tests. The installer and
driver do not apply these values.

One column per experiment. Each row is a string value under the same
key. The comma and zero are part of the **name**. The number in the
**data** is a GDI character set, not the Windows code page. **Keep**
means this exact value already existed. Leave it untouched.
Every other cell requires a **missing**
value before the test. If your baseline differs, stop and keep it intact.

| REG_SZ name | ja-JP (932) | he-IL (1255) | ar-SA (1256) | th-TH (874) |
| --- | --- | --- | --- | --- |
| MS Sans Serif,0 | MS UI Gothic,128 | Arial,177 | Keep MS Sans Serif,178 | Keep MS Sans Serif,222 |
| Arial,0 | MS UI Gothic,128 | Arial,177 | Arial,178 | Tahoma,222 |
| Tahoma,0 | MS UI Gothic,128 | Tahoma,177 | Tahoma,178 | Tahoma,222 |
| MS UI Gothic,0 | MS UI Gothic,128 | Arial,177 | Arial,178 | Tahoma,222 |
| Segoe UI,0 | MS UI Gothic,128 | Segoe UI,177 | Segoe UI,178 | Tahoma,222 |
| MS Shell Dlg,0 | MS UI Gothic,128 | Arial,177 | Arial,178 | Keep MS Sans Serif,222 |
| MS Shell Dlg 2,0 | MS UI Gothic,128 | Tahoma,177 | Tahoma,178 | Tahoma,222 |

The default `tips` profile creates **7, 7, 6 or 5** values respectively.
For Japanese and Hebrew the first four rows fixed idle properties.
The yellow Property Editor tooltips were still garbled. **All seven
together fixed the tooltips too** on the test station. See the
[Japanese repeat and rollback](tests/ORCAD-UNICODE-ACCEPTANCE.md#japanese-tooltip-repeat-and-rollback)
and [Hebrew result](tests/ORCAD-UNICODE-ACCEPTANCE.md#hebrew-tooltip-result-on-the-disposable-station).
We did not isolate the smallest effective subset.

For the original Japanese or Hebrew cell-only trial use just the first
four rows. With Python select `--profile base`. For a manual trial or
.reg pair omit the last three names from both application and rollback.
Always start a new trial from the restored baseline.

The [Windows registry views share this key](https://learn.microsoft.com/en-us/windows/win32/winprog64/shared-registry-keys).
Write it once. The historical Japanese files also named a literal
`WOW6432Node` path. Its effect was never isolated. Do not create it.
Checking both logical views does not verify a separately created literal
path. If you used those old files, review that path separately against
your original inventory or restore the snapshot.

## Automated font trial

Use the same trusted local copy and account as in the [Windows check](#check-windows-without-changing-it).
In **each** new PowerShell window, return to the same folder with
`Set-Location C:\CIS-test\tests\fonts`. Verify the script against the
trusted checkout before running it elevated. Replace `ja-JP` throughout
with exactly one of `ja-JP`, `he-IL`, `ar-SA` or `th-TH`. Use the same
profile throughout. The commands below use `tips`. For a four-value run
append `--profile base` to every phase. Finish any older run with its
original script and arguments. Older Japanese scripts called the four
values `tips` too. The new script accepts such a backup only for `undo`
and `restored` with the original label.

| Step | PowerShell | Command or action | Verify before continuing |
| --- | --- | --- | --- |
| 1 | Normal | `py -3-64 -I -B .\capture_locale_fonts.py before --locale ja-JP` | DONE before. Compare the proposed names and data with the table |
| 2 | Administrator | `py -3-64 -I -B .\capture_locale_fonts.py apply --locale ja-JP` | DONE apply. Close the elevated window and restart Windows |
| 3 | Normal | `py -3-64 -I -B .\capture_locale_fonts.py after --locale ja-JP` | DONE after. Review GDI lines and [check Capture](#check-the-result). Close Capture |
| 4 | Administrator | `py -3-64 -I -B .\capture_locale_fonts.py undo --locale ja-JP` | DONE undo. Close the elevated window and restart again |
| 5 | Normal | `py -3-64 -I -B .\capture_locale_fonts.py restored --locale ja-JP` | DONE restored. Check the archived baseline and log |

**On failure** stop the forward steps. With no successful `before`,
there is no backup to apply. After an attempted `apply`, run cleanup
steps 4 and 5 even if step 3 or Capture fails. Do not retry a write by
deleting recovery files. Retain the local `*-active.json` baseline,
`*-active.writes` journal (renamed to `*-active.undone` after undo) and logs.
The new journal records completed
writes. An interruption between writing and logging may leave an extra
value. If cleanup stops, compare against the baseline using the manual
procedure below. Restore the snapshot if ownership is uncertain.

The tool reads both registry views, writes through the native view and
refuses a conflicting baseline. Undo removes journaled entries only when
the type and data match. Identical concurrent writes are indistinguishable.
After restart, `restored` compares the tested values and GDI measurements
with the baseline, then archives the recovery files as `verified-*`.
This check covers only the measured settings. Keep logs and backups private.

## Manual font trial

1. Press **Win+R**, enter `regedit`, approve UAC and paste the following
   existing key into the address bar. Press **Enter**.

   `HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes`

2. Choose **File > Export > Selected branch**. Store the export privately.
   Record the name, type and data or absence of each target from
   [your column](#font-trials). Verify every **Keep** entry. Stop on any
   conflict. Leave aliases without the `,0` suffix alone.
3. In the right pane choose **Edit > New > String Value** (REG_SZ).
   Enter the full name, for example `Arial,0`. Double-click it, enter
   the exact data for the chosen column, for example `Arial,178` for
   Arabic, and click **OK**. Record each addition. Repeat for the other
   missing targets, ignoring **Keep**.
4. Verify names, type, data and count. Restart Windows, [check Capture](#check-the-result)
   and close it. For a partial change go directly to rollback.
5. **Rollback** in the same key. Delete only the individual values you
   recorded as newly added, originally absent and still matching the exact
   type and data. Preserve any changed or uncertain entry. Never delete
   the key. Importing the original export does not remove new entries.
6. Restart again and compare with the original inventory. Restore the
   snapshot if anything remains unexplained.

### Optional .reg files instead of typing values

Use the same snapshot, export, preflight and recovery checks. A .reg
import cannot check ownership or prevent overwrites. Build a private
pair for one trial only. The following describes the file format for
step 3 and step 5 of the manual procedure.

- In Notepad start both files with `Windows Registry Editor Version 5.00`,
  one blank line, then
  `[HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes]`.
- For the apply file add one line per confirmed missing value from the
  chosen column, for example `"Arial,0"="Arial,178"` for Arabic.
  Omit **Keep**. Do not put comments or table labels in the data.
- In the undo file list only confirmed additions still matching on
  inspection, for example `"Arial,0"=-`. Review again just before import.
  If the apply import was partial, omit everything it did not add.
- Finish with a blank line. Use **Save As > All files**, UTF-16 LE with
  BOM, and separate names such as `ar-apply.reg` and `ar-undo.reg`.
  Inspect the contents before using **File > Import** in Regedit at
  the corresponding step. Verify the result and restart after each import.
  Never import an undo file from a different machine or trial.

## Check the result

Use the same design and catalog as before. Reopen without a refresh.
Check the grid, idle properties, edit mode and Property Editor tooltip.
Compare Japanese 電子, Hebrew נגד, Arabic مقاومة or Thai ตัวต้านทาน
with a Unicode reference. Check the order of digits and units in Hebrew
and Arabic. Read the GDI lines separately. MATCH describes a probe outside
Capture. UNCHANGED OR OTHER means that probe did not select the target
charset. A successful registry readback cannot prove that the UI is fixed.

After the trial finish the rollback for your chosen method. Restore the
original Windows settings, DBC and profile when testing is complete.
Repeat the locale check after switching to a different row.

For a Japanese comparison take a baseline screenshot of the idle grid,
ML-02 and ML-04 properties before applying substitutions. Use the same
account, display language, Capture profile and DPI after the restart.
In the [catalog test](tests/CAPTURE-TESTS.md#3-run-one-interactive-case)
select `--locale ja-JP --query Q2 --query Q4 --query Q6` for 電子
(ML-04), 電 (ML-03 and ML-04) and 電源 (no rows). Use a fresh output
folder and temporary DSN each time. Leave the intentional ML-05 marker
as supplied. Compare the same saved properties without refreshing.
Finish the rollback and compare the original GDI measurements before
changing any Windows locale or scaling settings.

**Japanese tooltip-only repeat.** If ML-02 and ML-04 are already saved
and the previous rollback passed, run the [five font steps](#automated-font-trial)
with `--locale ja-JP --profile tips`. At step 3 reopen that same design.
In Property Editor select Color and hover over the **Description value**
without clicking it. Compare the yellow tooltip and the idle cell against
ML-02 (`Резистор 10k`) and ML-04 (`電子 10k`). Include PartNumber in each
screenshot if possible. Wider Cyrillic spacing is normal on this station.
Record a missing tip separately. No new DSN, query, placement
or database refresh is needed. Finish steps 4 and 5 even if a tip fails.

The original [Japanese](tests/ORCAD-UNICODE-ACCEPTANCE.md#jp01-system-font-substitution-trial),
[Hebrew](tests/ORCAD-UNICODE-ACCEPTANCE.md#hebrew-tooltip-result-on-the-disposable-station),
[Arabic](tests/ORCAD-UNICODE-ACCEPTANCE.md#arabic-cp1256-repeat-and-rollback)
and [Thai](tests/ORCAD-UNICODE-ACCEPTANCE.md#thai-font-result-and-recovery)
trials used manual files or earlier language-specific scripts. The shared
tool uses stricter baseline checks. Its offline tests simulate the registry.
On Windows both Japanese trials passed through `restored`. In the
seven-entry trial all seven GDI checks reported `128 MATCH`. After undo
and restart all seven names were absent again and all 34 measurement
lines matched the baseline.
