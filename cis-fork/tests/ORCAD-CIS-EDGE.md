# CIS text boundary acceptance (U7.7)

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

The original fixture remains unchanged. Generate a separate file with `python3 cis-fork/tests/make_orcad_cis_edge_fixture.py create /tmp/orcad_cis_edge.db`. The baseline tables and TMPPRTS are preserved, with a new EdgeText table containing seven rows. No driver rebuild is required.

Create a separate DSN and DBC for EdgeText only. Use the previously accepted OEMCP=1, ForceOEMCP=1, NoWCHAR=1, UnicodeSearch=1 settings, and pre-existing database file. Use the same known working symbol mapping (or adjust it in a disposable database copy). Map PartNumber/PartType/SchematicPart/PCBFootprint as before. Transfer Value, Description, Text16, Text64, Текст255 and OptionalText to the design. Avoid assigning temporary part numbers. Keep the original DBC intact.

| ID suffix | Check |
|---|---|
| 001 | All four optional fields SQL NULL |
| 002 | All four optional fields empty strings (not SQL NULL) |
| 003 | Text lengths 15, 63, 254; first character Ё, last Ж |
| 004 | Text lengths 16, 64, 255; first character Ё, last Ж |
| 005 | Apostrophe, quotes, percent, underscore, semicolon and backslash |
| 006 | Leading/trailing spaces and single space |
| 007 | Distinguishes Е from Ё and literal wildcard control |

Check all seven rows in CIS Explorer. In Query, use exact equality on OptionalText for О'Брайен (005); use an IS NULL comparison if available (001); empty string comparison should select 002 at SQL level. The UI might intentionally treat NULL and empty as equivalent; record the generated SQL instead of assuming driver failure. For Text64 exact equality 50%_тест should select only 005. If using Contains, percent and underscore may be wildcards; record the actual behavior. Place 003, 004, 005 and 006 and export both BOM formats with the four optional fields. Check the actual exported file rather than only column widths in the GUI. Report any truncation or normalization separately. Verify the database after testing; this verification expects the original rows and an empty TMPPRTS. Do not run against the production database.

## S1010 disposition

Capture calls SQLNumResultCols immediately after SQLAllocStmt, in ODBC statement state S1. Microsoft documents HY010 (ODBC 2 S1010) for this call sequence at the Driver Manager layer. Do not mask it or alter driver state to fabricate a result set. Expected diagnostic for the isolated invalid call is not an acceptance failure; every other SQL_ERROR must be investigated. Correct client sequence: allocate, prepare, inspect column count, execute, fetch. See https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlnumresultcols-function and https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/statement-transitions.
