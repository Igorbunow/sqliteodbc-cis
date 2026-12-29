# Reproduce a Capture CIS catalog test

[Test index](README.md) · [Documentation](../../docs/README.md)

Use this procedure for a new run. Choose **one locale and one mode**.
A checkout contains the synthetic data, expected results and test code.
No previous test kit, build hash, template DBC, working DSN or private
design is needed. Keep the checkout intact so the script can import the
other test modules. Run commands from its root with Python 3.11 or later.

| Mode | What it checks | Requirements |
| --- | --- | --- |
| `catalog` (default) | SQLite rows, input bytes and selected Contains results | Python standard library on any supported host |
| `odbc` | Same checks plus read-only metadata, CHAR, WCHAR and selected SQLExecDirectW filters | Windows x64, x64 Python, installed CIS driver **0.12.0-alpha.4 or later** |
| `capture` | Same controls plus your Capture session, DBC and SQL trace | Same Windows setup and Capture CIS. The recorded UI procedure used 25.1 x64 |

For coverage beyond these legacy catalogs see the [Unicode dataset and
language index](../unicode/INTERNATIONAL.md#language-index). The original
[acceptance notes](ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
describe historical runs. The pinned kit is only for historical reproduction.

For native Windows examples see [eight Korean searches](ORCAD-UNICODE-ACCEPTANCE.md#native-cp949-searches-on-rc1)
and [three selected Japanese searches](ORCAD-UNICODE-ACCEPTANCE.md#native-cp932-font-trial-on-rc1).
If only the Japanese Property Editor tooltips need checking and both parts
are saved, use the [font procedure](../CAPTURE-LOCALES.md#check-the-result)
on a disposable system. Skip catalog creation and placement.

## 1. Try one query offline

List the available locale tags, code pages and numbered inputs. Then
generate only Vietnamese Q2. Use a **new output folder** for every run.
On Windows substitute `py -3-64` for `python3`.

~~~sh
python3 -I -B -X utf8 cis-fork/tests/capture_catalog.py --list
python3 -I -B -X utf8 cis-fork/tests/capture_catalog.py --locale vi-VN --query Q2 --out vn-q2
~~~

Expect `DONE catalog`. Open `vn-q2/Q2.txt` in a Unicode editor. Select
all and copy. The term contains U+01A1 followed by U+0309, bytes F5 D2
on CP1258. Only ML-02 matches. Dropping the second character also admits
ML-06. Compare the exact input before diagnosing a search failure.

| Option | Meaning |
| --- | --- |
| `--locale` | One [Windows tag](../CAPTURE-LOCALES.md#choose-a-windows-locale), such as ja-JP, zh-CN, zh-TW or ko-KR |
| No query option | Grid and property checks without the numbered search suite |
| `--query Q1 --query Q2` | Only the named searches. Numbers are local to the selected catalog |
| `--all-queries` | All numbered searches for this locale only |
| `--symbol` | SchematicPart for every row. Default `R`. Alternatives `DISCRETE\R`, `RESISTOR`, `DISCRETE\RESISTOR` reproduce the CP936 symbol comparison |
| `--strict` | Set StrictOEMCP=1 on the temporary DSN. Default 0 |
| `--step-api 1` | Select StepAPI=1. Default 0. Both DSN options require a Windows mode |
| `--out` | New local results directory. Use an ASCII path for Windows runs |

The runner creates `catalog.db` with eight Component rows and seven
VARCHAR(64) fields, plus `session.log`, `Reference.txt` and `Expected.tsv`.
Reference shows markers without the common suffix. Expected includes
the complete stored descriptions with ` 10k`. For searches, `Queries.tsv`
lists the term, expected IDs and input bytes. Each Q file is UTF-8 with
BOM and has no final newline. Copy its contents, never the brackets,
file name or percent signs. For Japanese, ML-05 is an intentional byte
control for ML-03.

## 2. Check an installed driver

1. Use a trusted test installation and an ASCII checkout path. Record its version, Windows build,
   display language and original locale. Close Capture. Set both locales
   using [Windows setup](../CAPTURE-LOCALES.md#choose-a-windows-locale),
   turn off Beta UTF-8 and restart. Start with normal fonts.
2. In non-elevated PowerShell under the same account as Capture, run
   the command below for Korean Q3. Use a fresh path and the matching
   locale for other cases.

~~~powershell
py -3-64 -I -B -X utf8 cis-fork/tests/capture_catalog.py --mode odbc --locale ko-KR --query Q3 --out C:\CIS-test\kr-q3
~~~

3. Expect ML-07, two 8 × 7 binding checks, `Removed` and `DONE odbc`.
   The script reads the registered x64 CIS package version from the DLL
   PrivateBuild resource, records the SHA-256 for this run and checks
   which DLL was loaded. The version floor is the first tested baseline
   for this procedure. Later builds need their own results.
4. The runner creates a random temporary User DSN for the new database.
   It sets OEMCP, ForceOEMCP, NoWCHAR, NoCreat, ReadOnly and ForceDSNDatabase
   to 1. UnicodeSearch, IgnoreConnectionReadOnly and AdvisoryAccessMode
   are 0. CatalogMode is Standard. No font, system locale or installer
   changes are made. Keep global ODBC tracing off.

## 3. Run one interactive case

To repeat the [eight verified Korean searches](ORCAD-UNICODE-ACCEPTANCE.md#native-cp949-searches-on-rc1),
use the command below.
Use `--query Q3` instead of `--all-queries` for just the capacitor.

~~~powershell
py -3-64 -I -B -X utf8 cis-fork/tests/capture_catalog.py --mode capture --locale ko-KR --all-queries --out C:\CIS-test\kr-live
~~~

**Optional shortcut for repeat runs.** Add `--dbc-template C:\CIS-test\prior\catalog.DBC`
to the capture command to reuse a trusted synthetic DBC from a previous
run with the same mapping. The tool checks the table, fields, roles,
transfer flags, key and single `CIS_TEST_*` DSN. It writes a new
`catalog.DBC` with the current temporary name. Never use a production
or untrusted file. At READY remember the original DBC, select the **new
copy** in Options > CIS Configuration and continue at step 4. Skip
placement steps 5 and 6 for search-only runs. Always complete step 7.

1. Wait for **READY**. Keep PowerShell open. Record the printed
   `CIS_TEST_...` DSN and DBC path. Start Capture in a disposable project
   with an active blank schematic page. Record the previous DBC. Use
   **Options > CIS Configuration > New** to create a fresh configuration.
2. Select the printed DSN and **Component** only. Map Part_Number to
   PartNumber and Value to Value. Use the following fields in database
   order. Check the transfer options on the property transfer page
   (step 6 in the tested wizard). On the key page (step 9) check **Value**
   only. This wizard key is independent of SQLite's PartNumber primary key.
   Leave Note out of transfer. Do not configure it as a file link.

| Database column | Table property type | Property name | Transfer | Key |
| --- | --- | --- | --- | --- |
| PartNumber | Part_Number | PartNumber | Yes | No |
| PartType | Part_Type | Part Type | No | No |
| SchematicPart | Schematic_Part | blank | No | No |
| PCBFootprint | PCB_Footprint | PCB Footprint | Yes | No |
| Value | Normal | Value | Yes | Yes |
| Description | Normal | Description | Yes | No |
| Note | Normal | blank | No | No |

3. Save as **catalog.DBC** in the output folder printed by the script.
   Select it and click **OK**. Check that all fields report SQL_VARCHAR
   (12), length 64. The script checks the XML mapping after Capture closes.
4. Click inside the page and press **Z**. In CIS Explorer open
   **Explore > Component > Resistor**. Widen Description. Compare all
   eight rows with Expected.tsv. Save Grid.png. For each selected search
   clear the filter, set **Query > Description > Contains**, paste the
   corresponding Q file and run it. Save Q1.png, Q2.png etc. Include
   input and result rows, including empty results. Compare IDs with
   Queries.tsv. A trace proves the submitted literal only.
5. For a placement test clear the filter. Try **Z** for ML-04. For
   **P**, place an R from DISCRETE.OLB, select the instance and use
   **Link Database Part** for ML-02. Keep graphic replacement unchecked.
   If Z fails, save the Session Log and use a second link, recording the
   failure separately. See the [CP936 example](ORCAD-UNICODE-ACCEPTANCE.md#cn936-linking-an-existing-symbol).
6. Check PartNumber, Value, PCB Footprint and Description in properties.
   Compare idle, editing and tooltip text. Save a screenshot per route.
   Save, close and reopen the design without refreshing. Check both
   instances again. Record skipped actions explicitly.
7. **Restore the previous DBC and close Capture completely**. Press
   Enter in the waiting terminal. Check `Removed`, DBC validation,
   read-only Explore, exact query counts and `DONE capture`. On failure
   retain session.log and catalog.log. On forced termination open the
   x64 ODBC administrator's User DSN tab. Check only the logged random
   name and its database path. Remove it only if both identify this trial.
   Do not reuse the old DBC with another temporary DSN.

## 4. Record a reproducible result

Keep the command, Git revision, platform and version, driver version and
hash, ACP and both locales, Capture version, profile and font changes.
Record pass, fail or untested separately for ODBC, grid, each Q input
and returned IDs, Z, P, saved properties, reopen and cleanup. Include
error codes. A screenshot of an idle cell cannot verify stored bytes.
A completed script does not grade screenshots. Redact local paths, user
names and DSNs before sharing. Keep databases, DBCs, designs and raw
traces outside Git. Use [the contribution guide](../../CONTRIBUTING.md).

To extend the suite, add a locale and ACP to `capture_locale_fonts.LOCALES`,
a profile and fixed search expectations in `capture_field_types.PROFILES`,
the matching `CATALOG_ACP` entry and an explicit marker set. Each catalog
uses eight rows. Keep at least one negative query. Add the locale to the
setup guide and run the [catalog tests](test_capture_catalogs.py).
Record actual application evidence separately. A new locale does not
automatically inherit a font substitution trial.
