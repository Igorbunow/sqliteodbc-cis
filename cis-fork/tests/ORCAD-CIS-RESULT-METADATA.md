# U7.9b: numeric result metadata (alpha.7)

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

Baseline: alpha.6, 78665ae. Its Windows catalog acceptance passed 10/10 on
DLL 759265c5986082e3f721f401e9363da86fab048729a72080283bb182664d057d.
Capture accepts negative integer predicates now, but negative fractional input
remains a client-side issue. Capture binds BIGINT as SQL_C_DOUBLE, so the
maximum signed 64-bit integer is rounded; direct SQL_C_SBIGINT is exact.
Do not change SQL text, silently convert SQL types or substitute C types.

Separate decimal column size, binary descriptor precision, transfer length
and display width. SQLDescribeCol and SQL_COLUMN_PRECISION report decimal
size; SQL_DESC_PRECISION and NUM_PREC_RADIX report the precision/radix pair.
Numeric SQL_DESC_LENGTH and SQL_DESC_OCTET_LENGTH are inapplicable (0); use
SQL_COLUMN_LENGTH for legacy default C transfer length. Preserve the existing
BIGINT default CHAR transfer policy (20) until it is addressed separately.
The result metadata fix does not alter getmd(), conversion paths, SQLColumns,
nullable policy, character metadata, or Unicode search. NUMERIC continues to
map to DOUBLE; exact decimal arithmetic is not provided. SQL_DESC_CONCISE_TYPE
is the SQL type, not a C type, for the numeric types covered here.

| Type | Describe/legacy precision | Descriptor precision | Radix | Legacy transfer | Display (signed) |
|---|---:|---:|---:|---:|---:|
| TINYINT | 3 | 3 | 10 | 1 | 4 |
| SMALLINT | 5 | 5 | 10 | 2 | 6 |
| INTEGER | 10 | 10 | 10 | 4 | 11 |
| BIGINT | 19 | 19 | 10 | 20 (legacy CHAR) | 20 |
| DOUBLE | 15 | 53 | 2 | 8 | 24 |

Microsoft references: SQLColAttribute, Column Size, Transfer Octet Length,
Display Size, SQLColumns and Column Size/Decimal Digits/Transfer Octet Length.

After installing alpha.7, use the same immutable fixture and CIS_TYPES DSN:

```cmd
py -3-64 -X utf8 test_windows_cis_types.py --catalog-only --dsn CIS_TYPES --database C:\333\orcad_cis_types.db --expected-dll-sha256 NEW_DLL_SHA256
```

Expected 12 PASS, 0 FAIL: previous 10 groups plus two result metadata groups
covering ANSI/WCHAR before/after execution, ODBC 2/3 legacy attributes and
ODBC 3 descriptor attributes. Recreate the DBC if testing catalog caching.
Repeat a small integer, real, and Cyrillic query and inspect displayed values.
Do not assume this fixes Capture's input validator or BIGINT rounding.
