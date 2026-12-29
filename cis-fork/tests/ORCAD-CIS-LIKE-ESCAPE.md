# U7.9c: ODBC LIKE escape syntax

[Test index](README.md) · [Documentation](../../docs/README.md)

**Historical test record.** Build identifiers and commands below belong to that run. See the [current test procedure](README.md#test-selection) before using another build.

The existing SQL translator now recognizes `{escape '!'}` and emits
` ESCAPE '!'`. The SQL literal is preserved, including doubled apostrophes.
SQLite (or the opt-in Unicode LIKE implementation) validates the character
and evaluates the predicate. SQLGetInfo(SQL_LIKE_ESCAPE_CLAUSE) reports Y.
No changes are made to numerical conversions, collation, or SQLite sources.
The translator leaves quoted literals, delimited identifiers and comments
untouched by this rewrite. Malformed recognized escape clauses fail rather
than being silently stripped. Existing unrelated escape handling is unchanged.

Scope: SQLPrepare and SQLExecDirect. The inherited SQLNativeSql and NOSCAN
attribute behavior are separate follow-up items, not addressed by this patch.

Windows: use the unchanged types fixture and the existing CIS_TYPES DSN with
ForceOEMCP, NoWCHAR, UnicodeSearch enabled. Close Capture and install alpha.8.
Copy test_windows_cis_types.py and test_windows_odbc.py to the test directory.

```
py -3-64 -X utf8 test_windows_cis_types.py --escape-only --dsn CIS_TYPES --database C:\333\orcad_cis_types.db --expected-dll-sha256 HASH
```

Expect four PASS groups (ODBC 2/3, A/W), zero FAIL. This exercises SQLGetInfo,
prepared and direct execution, parameter markers, quoted/comment text, invalid
escape syntax, native ESCAPE and Unicode matching. No database writes.

## Known Capture limitations observed with alpha.7

Capture 25.1 reports ORCIS-6177 for negative real input using either decimal
separator before SQL reaches the driver. It also transforms the requested
`Integer64 > 2147483647` to `Integer64 > 2147483861.748365`, excluding
CIS-N-005. The trace orcad_test8.log records the transformed SQL at lines
26244 and 26714. The exact original predicate through ODBC returns both
CIS-N-002 and CIS-N-005 (acceptance-cis-result-metadata.log, signed predicates).
Mark the Capture numeric comparison as FAIL, not the driver execution.
Capture also requests DOUBLE for BIGINT, losing exactness at the signed
64-bit maximum; fractional display rounds to two decimal places. Do not
rewrite numerical literals or change SQL types to conceal these limitations.

## Interoperability requirement

The driver remains a general-purpose SQLite ODBC driver, not a CIS-only SQL
adapter. CIS options are opt-in. Do not rewrite numeric predicates, alter
standard SQLite file format, or silently replace BINARY/NOCASE. Named Unicode
collations require registration in every client using dependent schema objects;
for stock SQLite interoperability, keep portable schemas free of such dependencies.

Repeat the focused test with a separate CIS_TYPES_STANDARD DSN pointing to the
same pristine disposable fixture. Turn OEMCP, ForceOEMCP, NoWCHAR and UnicodeSearch
OFF; turn Don't Create Database ON. Leave extension loading and ATTACH empty.

```
py -3-64 -X utf8 test_windows_cis_types.py --escape-only --standard-mode --dsn CIS_TYPES_STANDARD --database C:\333\orcad_cis_types.db --expected-dll-sha256 HASH
```

Expect four additional PASS groups. The standard profile preserves ASCII-only
built-in LIKE and NOCASE, binary comparison and standard LOWER. The A path uses
ASCII SQL in this profile; the W path also exercises non-ASCII literals. This
is a focused compatibility check, not certification of every ODBC application.
