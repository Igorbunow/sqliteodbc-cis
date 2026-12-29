# U7.9a: numeric SQLColumns metadata

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

Alpha.5 passed all 21 Windows type/edge groups on DLL SHA256
`3d0b38146bf57ac92709db1ebf1d514e7ce1becd9c65558a4d3876f648641b5a`.
The direct ODBC2/3 catalog checks confirmed nullable columns are advertised
correctly, despite Capture's saved DBC marking them as nonnullable.
The Capture trace contained 47 successful prepares and executes, seven known
S1010 errors before preparing statements, and no negative numeric literals.
Some BIGINT predicates used fractional thresholds consistent with a client-side
relative comparison tolerance. Do not rewrite SQL or infer the user's input.

Alpha.6 changes only the numeric SQLColumns catalog precision, transfer length,
scale and radix for TINYINT, SMALLINT, INTEGER, BIGINT and DOUBLE. NUMERIC is
still mapped to DOUBLE by Werner; this is not exact decimal arithmetic.
Keep the legacy BIGINT length because SQL_C_DEFAULT is still mapped to CHAR.
Character metadata, SQLDescribeCol, SQLColAttribute, diagnostics, Unicode
algorithms, and connection policies are not changed. SQL_LIKE_ESCAPE_CLAUSE
remains N: native SQLite ESCAPE works but the upstream ODBC brace escape
translator needs separate work before advertising the ODBC escape feature.

Run with a fresh alpha.6 test build, existing CIS_TYPES DSN, and unchanged fixture.
Use the new DLL checksum from SHA256SUMS, not the alpha.5 checksum.

```cmd
py -3-64 -X utf8 test_windows_cis_types.py --catalog-only --dsn CIS_TYPES --database C:\333\orcad_cis_types.db --expected-dll-sha256 NEW_DLL_SHA256
```

Expected 10 PASS, 0 FAIL (six catalog type/nullable groups, two numeric catalog
 detail groups, signed SQL predicates and typed numeric values). The default
21-group run remains available. No registry or database changes are made.

After passing, create a fresh DBC for EdgeTypes (do not reuse cached metadata),
keep all DSN options unchanged, repeat negative input, Integer64 comparisons
with 2147483647 and 2147483648, and decimal comparison with 12.125. Save actual
inputs and observed results with trace. The change does not claim to fix the
client's tolerance or UI validation. If Capture regresses, retain alpha.5 for
production use until the compatibility implications are understood.
