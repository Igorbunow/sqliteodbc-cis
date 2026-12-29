# CIS integration fixture (ORCIS-6233 and ANSI/Unicode)

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

Use this fixture instead of a production parts database or the earlier search-only U7 fixture. It is a candidate for application acceptance, not a claim that OrCAD has already accepted it. No driver build is needed.

## Generate and verify

```sh
python3 cis-fork/tests/make_orcad_cis_fixture.py create /tmp/orcad_cis_fixture.db
python3 cis-fork/tests/make_orcad_cis_fixture.py verify /tmp/orcad_cis_fixture.db
```

The generator refuses to overwrite an existing file. `Component` and `Component_RU` each contain six synthetic records with equivalent values, distinct part numbers (CIS-A- and CIS-R-), and eight bounded VARCHAR columns. Only the two optional field names differ (Note/Quantity versus Примечание/Количество). `TMPPRTS` is pre-created using the four VARCHAR(64) fields observed in Capture's SQL trace. The fixture has no expressions, triggers, views, Unicode-dependent indexes or application-specific SQL functions. All fixture strings are representable in CP1251. R/C and footprint names are example mappings; use installed libraries to test placement. The verify command checks unchanged component rows and schema, and reports the number of TMPPRTS rows; Capture may legitimately change this service table in ordinary mode.

## First accept the DBC, then test search

Create a 64-bit test DSN pointing to a disposable copy. Use the fork, `OEMCP=1`, `ForceOEMCP=1`, `NoWCHAR=1`, `UnicodeSearch=0`, and Don't Create Database. Leave Attach As and Load Extensions empty. Reopen the DSN configuration and check the settings. No WCHAR affects advertised SQL types; it is independent of ANSI byte conversion. This configuration is a hypothesis to test, not a known fix for ORCIS-6233.

In a new CIS DBC select only `Component`, not `TMPPRTS` or `Component_RU`. Map PartNumber -> Part_Number, PartType -> Part_Type, SchematicPart -> Schematic_Part, PCBFootprint -> PCB Footprint (or the corresponding property), Value -> Value, and remaining fields as normal properties. Record the actual Table Property Type for the required fields. Save the DBC, close, reopen, and test CIS Explorer. Then create another DBC using only `Component_RU`. If saving fails, record the complete error and field name. Compare with NoWCHAR=0 using a fresh DBC with all other options unchanged. Do not change several settings at once.

If needed compare the original Werner using the same fixture and `OEMCP=1, NoWCHAR=1` (no ForceOEMCP or UnicodeSearch). Do not replace the installed production DSN. Once baseline DBC acceptance is established, use the U7 substring cases, with suffixes 001/002/003, 004 capacitor, 005/006 English resistors. Use a separate copy/DSN with UnicodeSearch=1 only after ordinary-mode acceptance. Preview is read-only and may be incompatible with application writes even though TMPPRTS already exists.

## Metadata probe

On Windows, run against each existing test DSN (replace the example DSN name as needed):

```cmd
py -3-64 -X utf8 probe_orcad_cis_metadata.py --dsn CIS_FIXTURE > metadata.log 2>&1
```

The probe uses ODBC 2-style allocation, SQLDriverConnectW without a dialog, SQLColumnsW, SQLDescribeColA and SQLBindCol matching Capture's catalog bindings. It reports the actual row DATA_TYPE, TYPE_NAME, length, precision, name bytes and decoded representations. It does not modify DSN settings or execute SQL writes. The driver itself may open the file in ordinary mode; use a disposable fixture. The probe is diagnostic, not a pass/fail acceptance test. Do not use a production database.
