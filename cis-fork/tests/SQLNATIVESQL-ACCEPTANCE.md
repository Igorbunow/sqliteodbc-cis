# SQLNativeSql (alpha.11)

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

## Scope

The previous implementation did not translate ODBC escape syntax, treated
the HDBC as an HSTMT for locking and diagnostics, and did not correctly
implement the full translated-length and output-buffer contract in A/W
entry points. This focused fix uses the real connection handle and its
diagnostic area, translates through the existing execution parser
(`fixupsql`, followed by existing opt-in ILike conversion), and never
prepares or executes a statement. A length-only call returns the full
translated length. A small non-NULL output buffer returns 01004 and the
full available length, with a terminator if there is room. W lengths are
UTF-16 code units, not bytes; a partial surrogate pair is not copied.
Explicit-length inputs are bounded independently of the NUL terminator.
The input is not modified. Errors are reported on HDBC and replaced by
the next ordinary HDBC API call, consistent with alpha.10 diagnostics.

No DSN changes, schema changes, new translation grammar or application
workarounds. Translation inherits existing escape-parser behavior, supported
syntax, single-statement policy and ILike limitations. In particular, this
does not implement a complete ODBC scalar function translator or validate
date/time values or general SQLite syntax without execution. NOSCAN and
SQL_C_DEFAULT were deferred as independent work in alpha.11. NOSCAN is
addressed in alpha.12 (see NOSCAN-ACCEPTANCE.md). The existing execution
path, SQLGetData and data code-page conventions are unchanged.

Reference:
https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlnativesql-function

## Local focused tests

From repository root:

    python3 cis-fork/tests/test_native_sqlnativesql.py
    python3 cis-fork/tests/test_native_sqlnativesql.py --sanitize

Native tests compile the actual parser, conversion helpers, and A/W
SQLNativeSql functions with mock DBC, allocators and connection locks.
They cover supported escape clauses, literal/comment preservation,
ILike, explicit-length input, full/NULL/truncated output, NUL and
guard bytes, HDBC diagnostic states and clearing, and valid UTF-16
supplementary characters. They do not build the complete driver,
execute the SQL against a real database, or run Windows APIs. The
focused extraction assumes 16-bit W for Windows ABI testing.
ASan/UBSan may need ASAN_OPTIONS=detect_leaks=0 in a ptrace-based
environment; that disables leak detection, not the two sanitizers.

## Windows x64 acceptance

Install the exact new alpha.11 package built from this patch. Use its
actual DLL SHA-256 from SHA256SUMS, not the alpha.10 hash. Run from an
ASCII working directory such as C:\333:

    py -3-64 -X utf8 test_windows_sqlnativesql.py --expected-dll-sha256 NEW_SHA256 > acceptance-sqlnativesql.log 2>&1

Expected: 25 PASS, 0 FAIL, comprising four groups per direct DLL W / DM
A / DM W path, under each ODBC version, and independent SQLite verification.
Translates SELECT/date/function/LIKE-escape syntax; checks immutable input,
explicit input lengths, output capacities, 01004 and other DBC diagnostics,
recovery, Cyrillic/UTF-16 where applicable, ILike parity, execution of a
translated read-only query, and no execution of a translated DDL string.
No registered DSN is created/edited; only a disposable database is used.
The native test exercises ANSI UTF-8 and 16-bit W logic; actual Windows
A/W conversion and manager behavior are only assessed in this Windows
test. The prior accepted diagnostic and chunked suites are not requested
for this isolated function change.


## Accepted Windows result

- Version: 0.2.0-alpha.11 (test build from GitHub Actions run 49426589113).
- Commit: a0755da96515803f515b24f21bdd5c73771b9743.
- Installed DLL SHA-256:
  4c8b80ff0eb7e201bd3e2bda9221c66674a43ec831eabd365db6a8aca83b5abc.
- CI and artifact checksum verification: PASS.
- Windows x64: 25 PASS, 0 FAIL, including all direct W and DM A/W
  ODBC 2/3 groups and independent fixture integrity verification.
- Evidence: operator-provided terminal(5).log and acceptance-sqlnativesql(1).log.
- This is API-level acceptance, not a new OrCAD application-level test.
