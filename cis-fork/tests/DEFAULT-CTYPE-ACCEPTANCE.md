# SQL_C_DEFAULT (alpha.13)

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

## Targeted acceptance passed (2026-12-15)

[Win64 run 49433460771](https://github.com/Igorbunow/sqliteodbc-cis/actions/runs/49433460771)
succeeded on attempt 1 for `experimental/unicode-search` at
`c7704222cd8f0c67a167614b65c1a4315a2987e8`. The downloaded artifact
`sqliteodbc-cis-win64-0.2.0-alpha.13.test.49433460771.1-49433460771-1`
passed all four SHA256SUMS checks. The build record confirms test mode,
bundled SQLite 3.55.0, the commit and the run. The DLL and the operator's
DSN screenshot both show `0.2.0-alpha.13.test.49433460771.1`.

| File | Verified SHA-256 |
| --- | --- |
| sqlite3odbc-cis.dll | `2eb3d9f01acb5903d0b450d502d584a4c1058bd38c56da50018779e5733ead02` |
| sqliteodbc-cis-win64-0.2.0-alpha.13.test.49433460771.1.exe | `c29489b7a60961ae4ccfc4de1c949c8a07eb9a1d7ee9424300376a7f5ddda5af` |

The operator's Windows x64 log matches the DLL hash and records 67 PASS,
0 FAIL (22 direct W, 44 Driver Manager A/W, one independent integrity
check). Both native configurations passed with and without sanitizers.
LeakSanitizer failed under sandbox tracing. The full sanitizer run passed
outside the sandbox with leak detection enabled.

The Windows x64 explicit-type catalog regression completed with **12 PASS,
0 FAIL** on the same DLL. The five ODBC 2 and seven ODBC 3 groups verified
catalog types and nullability, an 8-byte BIGINT transfer length, ANSI/WCHAR
result metadata, signed predicates, and typed numeric values and NULL
indicators. The harness reached its final summary after verifying that the
synthetic fixture bytes were unchanged. The shared copies of the scripts
and fixture match the expected hashes.

Operator evidence is in `tests/acceptance-cis-types-alpha13.log` on the
acceptance share. Its SHA-256 is
`8f69436066867762c8f7f881ae99ec6b7c1f2cd7b30d694eae4cdca74129a761`.

Application and release acceptance remain separate.

## Scope

Default C-type binding is an ODBC convenience, not a request for textual
conversion. The type follows the SQL type and known signedness. In particular:

| SQL type | Default C representation |
| --- | --- |
| BIGINT | SQL_C_SBIGINT / SQL_C_UBIGINT, 8 bytes |
| INTEGER | signed or unsigned 32-bit, 4 bytes |
| SMALLINT / TINYINT | signed or unsigned 16-bit / 8-bit |
| REAL | SQL_C_FLOAT |
| FLOAT / DOUBLE | SQL_C_DOUBLE |
| CHAR / VARCHAR / LONGVARCHAR | SQL_C_CHAR |
| WCHAR / WVARCHAR / WLONGVARCHAR | SQL_C_WCHAR (where the driver exposes wide types) |
| BINARY / VARBINARY / LONGVARBINARY | SQL_C_BINARY |
| DATE / TIME / TIMESTAMP | existing corresponding C structures |
| BIT | SQL_C_BIT |
| NUMERIC / DECIMAL supplied as parameter SQL type | SQL_C_CHAR |

The existing SQLite declaration-to-SQL-type mapping is unchanged
(e.g. declared REAL and NUMERIC still report SQL_DOUBLE). NoWCHAR
continues to select ANSI result metadata. OEMCP still independently
controls ANSI data encoding. Explicit parameter SQL_WVARCHAR can use
the wide default C representation even with NoWCHAR enabled.

The prior default BIGINT-as-CHAR and two conflicting Windows-only
default-WCHAR-to-CHAR branches are removed. Applications requiring text
for BIGINT or wide columns should use explicit SQL_C_CHAR. Applications
using a correctly sized fixed C buffer may pass BufferLength=0 for a
fixed-width transfer. Applications must size buffers for the actual ODBC
SQL type; SQL_C_DEFAULT is not safe for arbitrary unknown schemas.

SQLBindCol stores DEFAULT until fetch/refresh/positional access, so
binding before prepare and continued binding across results use current
metadata and the correct fixed-width row-array stride. SQLBindParameter
resolves DEFAULT using the explicitly supplied parameter SQL type at
bind time and uses the same fixed stride as explicit C types. Unknown
parameter signedness uses signed integer types. SQLPutData and
SQLParamData consequently use the same resolved representation.
Signed tinyint and unsigned 32-bit integer input/output conversions
needed for that representation are corrected. SQLite INTEGER storage
is signed 64-bit: explicit unsigned 64-bit input above INT64_MAX is
rejected with 22003, including positional updates, instead of wrapping.

SQLColumns BUFFER_LENGTH and legacy SQL_COLUMN_LENGTH describe default
C transfer bytes (BIGINT 8, wide text twice character size on Win64,
dates/time use structure sizes). Column size/precision/display size
are distinct, not changed by the BIGINT transfer fix. The existing
numeric SQL_DESC_LENGTH/OCTET_LENGTH policy is unchanged. The existing
CIS type test expectations for BIGINT transfer length were updated.

No changes to DSN/UI, Unicode search, SQLite version or stored schema.
This is not a full audit of date/time, BLOB chunking, descriptor,
dynamic SQLite typing, explicit overflow, positional/bulk DML or
all existing application compatibility workarounds.

References:
https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/default-c-data-types
https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/converting-data-from-sql-to-c-data-types
https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/unicode-data
https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcolumns-function

## Local targeted checks

    python3 cis-fork/tests/test_native_default_ctype.py
    python3 cis-fork/tests/test_native_default_ctype.py --sanitize

The extraction harness compiles the actual type/width helpers,
SQLBindCol and SQLBindParameter internal functions with mock ODBC
handle structures/allocation. It checks both ANSI and Windows-style
wide configurations, type mappings, fixed/variable strides, metadata
width, invalid/missing metadata handling and early result binding.
It does not build the complete driver or execute SQLite/Windows APIs.
ASAN_OPTIONS=detect_leaks=0 disables only leak detection if ptrace
interferes with LSan; ASan and UBSan stay active.

## Windows x64 acceptance

Install the committed alpha.13 test package and verify SHA256SUMS.
Use the exact new installed DLL SHA-256 and an ASCII path:

    py -3-64 -X utf8 test_windows_default_ctype.py --expected-dll-sha256 NEW_SHA256 > acceptance-default-ctype.log 2>&1

Expected: 67 PASS, 0 FAIL. Direct DLL W and DM A/W, ODBC 2/3,
NoWCHAR=0/1. Five groups per combination: SQLGetData numeric/text/BLOB/
NULL, default SQLBindCol before prepare and text, numeric and character
SQLBindParameter, deferred BIGINT parameter, and SQLColumns length.
Direct W and ODBC 3 test Unicode SQL parameter types and the explicit
unsigned overflow diagnostic. ODBC 3 adds one fixed-width row and
parameter-array group per combination (six groups). One independent
SQLite check verifies the fixture bytes and values are unchanged.
Array inserts are into a connection-local TEMP table.

The test is DSN-less, OEMCP=0 and StepAPI=0; no existing database
or registered DSN is changed. Keep the existing explicit-type
CIS test as a targeted integration regression with the revised BIGINT
transfer expectation. A real OrCAD check with the established NoWCHAR
profile remains advisable after API acceptance. Other OEMCP settings,
step mode and positional/bulk updates are not exercised by this script.
