# U7: OrCAD CIS Unicode search A/B experiment

Baseline: 0.2.0-alpha.5, commit `e9114cc`. This procedure does not require a new driver build. It tests application behavior, not only ODBC SQL functions. Keep the read-only preview restrictions enabled; do not change NOCASE or persistent indexes.

## Fixture

Run from an ASCII directory with Python 3 (standard library only):

```
python3 make_orcad_unicode_fixture.py create unicode_cis_u7.db
python3 make_orcad_unicode_fixture.py verify unicode_cis_u7.db
```

On Windows use `py -3-64 -X utf8` instead of `python3`. Creation refuses to overwrite an existing file. The table `Component` contains six synthetic parts and a Cyrillic column. `SchematicPart` and `PCBFootprint` are placeholders; this fixture is for search, not part placement. If CIS needs the real library mapping, use a disposable copy of a working database and document the actual expected rows instead. Do not test against the production database.

Create two distinct 64-bit **User DSNs** in `C:\Windows\System32\odbcad32.exe`: `CIS_U7_OFF` and `CIS_U7_ON`, both pointing to the same fixture. Enable Force OEMCP translation, disable No WCHAR, and leave Load Extensions and Attach As empty in both. Set Unicode search preview OFF and ON respectively. Keep all other options identical; enable Don't Create Database in both. Close and reopen the dialog to verify persistence. Configure and save separate CIS DBC files using table `Component`, mapping PartNumber and Description at minimum and the other fields as required by the application. Do not place a component from the synthetic library mappings.

Record the initial fixture SHA256, close all other writers, and start a fresh OrCAD process for each mode. Test actual CIS Explorer search or filtering, not just Configure Database. Select the same substring/contains operation in each mode, if available. Record any wildcard syntax or UI options used. The table below describes expected *SQL LIKE '%term%'* results; the GUI may generate a different predicate or filter client-side, which is precisely what this experiment investigates.

| Term | OFF | ON |
| --- | --- | --- |
| резистор | U7-R002 | U7-R001, U7-R002, U7-R003 |
| Резистор | U7-R001, U7-R003 | U7-R001, U7-R002, U7-R003 |
| ёж | U7-R002 | U7-R001, U7-R002 |
| еж | none | U7-R003 |
| resistor | U7-R004, U7-R005 | U7-R004, U7-R005 |
| несуществующий | none | none |

Record actual PartNumbers (or error), application version and DSN for each term. Repeat one ON search after switching back to OFF and restarting OrCAD to rule out cached connection behavior. Record whether opening CIS Explorer fails or requires temporary tables. Do not treat a different result as a driver bug before examining the SQL.

## Collect traces

Before starting OrCAD, set separate per-DSN internal trace paths in PowerShell (use a new directory for each run):

```powershell
$dir = Join-Path 'C:\333' ('cis-u7-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $dir -ErrorAction Stop | Out-Null
foreach ($mode in @('OFF','ON')) {
    $key = "HKCU:\SOFTWARE\ODBC\ODBC.INI\CIS_U7_$mode"
    if (-not (Test-Path $key)) { throw "Missing DSN: $key" }
    New-ItemProperty -Path $key -Name TraceFile -PropertyType String `
        -Value (Join-Path $dir "sqlite-$mode.log") -Force | Out-Null
    Get-ItemProperty -Path $key | Format-List Database, OEMCP, ForceOEMCP, UnicodeSearch, NoWCHAR, TraceFile
}
```

In the 64-bit ODBC Administrator, use the Tracing tab to select a fresh log file and start tracing just before starting OrCAD. Stop tracing after closing OrCAD. Use a different file (`odbc-OFF.log`, `odbc-ON.log`) for each mode. Only capture the fixture session. Internal SQLite trace complements Driver Manager trace with SQL text and may contain parameter values. If a trace file is missing, report it; do not assume tracing succeeded.

After closing OrCAD, run fixture `verify` again and compare the SHA256 with the initial value. Disable global ODBC tracing and remove TraceFile from these two temporary DSNs (or delete the DSNs when done). Do not publish local traces or production database content.

Send the two ODBC logs, available internal SQLite logs, actual search results and before/after hash. This establishes whether the application uses LIKE, LOWER/UPPER, equality, client-side filtering or temporary tables. Only then decide what driver change is necessary. No release change or full ODBC regression is needed for this experiment.
