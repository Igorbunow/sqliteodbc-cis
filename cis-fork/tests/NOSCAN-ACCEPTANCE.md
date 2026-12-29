# SQL_ATTR_NOSCAN / SQL_NOSCAN (alpha.12)

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

## Scope and behavior

The former connection getter hard-coded SQL_NOSCAN_ON even though
statement preparation always translated ODBC escape clauses. Statement
attribute and legacy statement-option setters/getters did not implement
NOSCAN. This change:

- Stores NOSCAN per statement, defaults to SQL_NOSCAN_OFF (escape
  translation enabled).
- Accepts only OFF and ON through SQLSetStmtAttr and SQLSetStmtOption.
  Invalid values return SQL_ERROR, with HY024 (ODBC 3) or S1009 (ODBC 2),
  without changing the option.
- With ON, leaves ODBC brace escape syntax as written. Native SQLite
  statements continue to work. SQLPrepare and SQLExecDirect share the
  same parser. Parameter counting, statement classification, quotes,
  identifiers, comments and the existing single-statement policy remain
  enabled in either mode. Existing prepared SQL is not rewritten when
  changing the option; subsequent preparation uses the new setting.
- The deprecated ODBC 2 connection-level NOSCAN option sets a default
  inherited by subsequently allocated statements. This driver deliberately
  does not modify existing statements. Modern ODBC applications should
  use the statement attribute. Connection-option getters reflect the
  stored default rather than an unconditional ON.
- SQLNativeSql explicitly translates escapes independently of NOSCAN.
  The existing opt-in ILike conversion remains independent of NOSCAN.

No changes to DSN/UI, SQLite version, catalog mode, type conversion,
Unicode search, diagnostics representation, or existing escape grammar.
SQL_C_DEFAULT remains separate work.

References:
https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlsetstmtattr-function
https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetstmtattr-function
https://learn.microsoft.com/en-us/sql/odbc/reference/develop-app/statement-attributes
https://learn.microsoft.com/en-us/sql/odbc/reference/appendixes/sqlsetconnectoption-mapping

## Local focused tests

From repository root:

    python3 cis-fork/tests/test_native_noscan.py
    python3 cis-fork/tests/test_native_sqlnativesql.py
    python3 cis-fork/tests/test_native_noscan.py --sanitize
    python3 cis-fork/tests/test_native_sqlnativesql.py --sanitize

The new native harness extracts the actual parser and NOSCAN validation
helpers. It mocks handle state, verifies exact SQL and parameter counts,
classification, validation, input preservation and retention of existing
statement policy with both modes. The previous native SQLNativeSql
test covers the shared parser's explicit translation entry point in
both ANSI and W configurations. In a ptrace-based environment use
ASAN_OPTIONS=detect_leaks=0 for sanitizer runs (leak detection unavailable).
These are not full driver builds or a Windows Driver Manager test.

## Windows x64 acceptance

Install the alpha.12 test package built from the committed patch.
Validate downloaded artifacts using SHA256SUMS, then pass the exact
new installed DLL hash. Run from an ASCII working directory such as
C:\333:

    py -3-64 -X utf8 test_windows_noscan.py --expected-dll-sha256 NEW_SHA256 > acceptance-noscan.log 2>&1

Expected: 29 PASS, 0 FAIL. The standalone script checks direct DLL W
and Driver Manager A/W under ODBC 2 and ODBC 3:

- Statement defaults, modern and legacy get/set, invalid option
  diagnostics, and isolation.
- SQLExecDirect and SQLPrepare/SQLExecute with escape translation
  OFF/ON/OFF (the brace syntax must fail in SQLite with NOSCAN ON).
- Parameter counting with quoted/commented markers and independent
  SQLNativeSql translation.
- Explicit ILike option remains independent.
- Direct W ODBC 2/3 and DM ODBC 2 legacy connection-level defaults /
  inheritance (existing-statement retention asserted direct only).
- Independent fixture byte preservation and SQLite integrity.

The script only uses a disposable database and DSN-less connections,
leaves registered DSNs unchanged, and checks the installed DLL hash.
No full regression requested; the focused existing native SQLNativeSql
test plus the Windows script exercise the affected translation path.
The actual Windows CI build and runtime acceptance remain pending.


## Accepted Windows result

- Version: 0.2.0-alpha.12, GitHub Actions run 49428925100.
- Commit: 841975ac5aff1800bcca611ba65fa99d12734692.
- Installed DLL SHA-256:
  0e196d26effed97f4b6b7861e738b7f188d3d95df75d13d356d1f1ca4254b9a1.
- CI and downloaded artifact checksums: PASS.
- Windows x64: 29 PASS, 0 FAIL, including direct W and DM A/W
  ODBC 2/3 groups and independent fixture verification.
- Native NOSCAN and both native SQLNativeSql configurations: PASS.
- Evidence: operator-provided terminal(6).log and acceptance-noscan.log.
- This is API-level acceptance, not a new OrCAD application-level test.
