# Experimental Unicode comparison, LIKE, case conversion and normalization (16.0.0)

`CIS_NOCASE_U16_0` implements locale-independent full default Unicode case folding using C and F mappings (not simple S or Turkic T mappings), followed by lexicographic code-point comparison. It does not normalize, implement linguistic sorting, or override SQLite built-ins by default. Invalid UTF-8 bytes are consumed individually and ordered after valid scalar values. Embedded NUL is not a terminator. The comparator allocates no memory. The fork registers these functions in the bundled Windows and Linux builds. The upstream defaults remain unchanged.


See [multilingual catalogues](INTERNATIONAL.md) for ODBC bindings,
tested code paths, the Linux ANSI limitations and reproducible checks.

## Canonical normalization

`cis_nfd_u16_0(text)` decomposes and canonically orders text.
`cis_nfc_u16_0(text)` also recomposes eligible pairs. Both follow
[Unicode Standard Annex #15 for Unicode 16.0](https://www.unicode.org/reports/tr15/tr15-56.html).
For example, `SELECT hex(cis_nfc_u16_0(char(1077,776)))` yields `D191`.
Apply the same form to both operands for canonical equality. These
functions preserve compatibility distinctions, case and accents.
See the [ODBC contract](../ODBC_API.md#unicode-normalization-in-070-alpha5)
for error, size and direct-query rules.

The generator checks UnicodeData.txt and CompositionExclusions.txt before
emitting 934 nonzero combining classes, 2,081 recursive decompositions
and 961 composition pairs. It omits singletons, excluded pairs and
non-starter decompositions from composition. The runtime handles Hangul
algorithmically, uses a stable counting sort for disordered combining
runs and checks blocking during composition. Tables are independent of
the host Python Unicode version.

The two new inputs CompositionExclusions.txt and NormalizationTest.txt
come from the [Unicode 16.0.0 UCD archive](https://www.unicode.org/Public/zipped/16.0.0/UCD.zip)
with SHA-256 `c86dd81f2b14a43b0cc064aa5f89aa7241386801e35c59c7984e579832634eb2`.
The four case mapping inputs and CaseFolding.txt also matched that
archive byte for byte. See `UNICODE-LICENSE.txt`.

Run these checks from the repository root.

```sh
python3 cis-fork/unicode/generate-normalization.py --check
python3 -m unittest discover -s cis-fork/tests -p test_unicode_collation.py -v
```

The native extension test checks 199,650 results from 19,965 pinned
vectors, NFC and NFD identity for the remaining 1,094,979 scalar values,
and long disordered combining runs. The packaged engines use the same
vectors in [test_normalization.py](../tests/test_normalization.py).

## Explicit pattern matching

`cis_like_u16_0(pattern, value[, escape])` returns 1 or 0, or NULL if any argument is NULL. Pattern argument comes first, matching SQLite's function-style `like()` convention. SQL values are converted to UTF-8 text (including BLOB bytes); matching is length-aware, preserves embedded NUL, and consumes malformed UTF-8 one byte at a time as in the collation. `%` consumes zero or more original scalars; `_` consumes exactly one. Literal runs compare full case-folded sequences, but wildcard boundaries must coincide with original scalar boundaries. Thus `STRASSE` matches `Straße`, `_` matches `ß`, `__` and `s%` do not match `ß`. The optional escape is exactly one valid Unicode scalar; it quotes the next scalar literally. A dangling escape does not match. There is no implicit escape. No normalization, accent removal, or Turkic folding is performed.

```sql
SELECT cis_like_u16_0('%ёж%', 'Резистор ЁЖ'); -- 1
SELECT cis_like_u16_0('a!%b', 'A%B', '!');    -- 1
SELECT cis_like_u16_0('STRASSE', 'Straße');    -- 1
SELECT 'ЁЖ' LIKE 'ёж';                       -- 0 (unchanged)
```

The function is deterministic and direct-only (not allowed inside schema expressions such as views, triggers or expression indexes). It does not replace `LIKE` by default and does not use SQLite's native LIKE index optimization. Matching uses bounded iterative backtracking, allocating only for the pattern, not the input text. It honors the connection's `SQLITE_LIMIT_LIKE_PATTERN_LENGTH` in UTF-8 bytes and returns an explicit SQL error if the pattern is too long or a match exceeds 10,000,000 iterations. This is an engineering work limit, not a time guarantee. Do not silently convert limit failures to false. The implementation shares the pinned folding table and decoder with the collation.

## Explicit case conversion

```sql
SELECT cis_lower_u16_0('РЕЗИСТОР ЁЖ'); -- резистор ёж
SELECT cis_upper_u16_0('Straße');      -- STRASSE
SELECT cis_casefold_u16_0('Straße');   -- strasse
SELECT cis_lower_u16_0('ΟΣ');          -- ος
SELECT cis_casefold_u16_0('ΟΣ');       -- οσ
```

All three functions are deterministic and direct-only, return NULL for NULL, convert other SQL values to text, preserve embedded NUL and reject malformed UTF-8 with an SQL error. Starting in 0.9.0-alpha.1, case conversion and normalization share the UTF-8 output buffer logic. The SQLite length limit includes all payload bytes after expansion and excludes the trailing zero. An exact fit succeeds. An oversized result raises SQLITE_TOOBIG. Lower/upper implement default full Unicode case mappings (UnicodeData plus unconditional SpecialCasing); lowercase also implements Final_Sigma on the original input, using the Cased and Case_Ignorable properties. Turkish, Azeri and Lithuanian locale tailoring is intentionally excluded. Case folding uses the existing C/F mappings; it is not synonymous with lowercasing. No normalization or accent removal is performed. Standard LOWER/UPPER, LIKE and collations are unchanged by default. Do not use these direct-only functions in generated columns, schema expressions or expression indexes.

The mapping generator validates SHA256 of the four byte-exact files in `ucd-16.0.0/` and derives case properties from the general categories, Other_Uppercase/Other_Lowercase and Word_Break rules. The original local source was TeX Live's Unicode 16.0 data. Upstream reference: https://www.unicode.org/Public/16.0.0/ucd/ and https://www.unicode.org/versions/Unicode16.0.0/core-spec/chapter-3/ . See `UNICODE-LICENSE.txt`. Original copyright notices are retained. `python3 cis-fork/unicode/generate-case-mapping.py --check` verifies the generated header; no network access or host Unicode version is required for generation.

The pinned `CaseFolding-16.0.0.txt` is copied from the locally available TeX Live Unicode data distribution. Upstream reference: https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt . SHA-256 of the vendored copy: `6f1f9c588eb4a5c718d9e8f93b782685e5c7fec872cf05e8e6878053599e09bb`. The upstream file's copyright notice is retained; see `UNICODE-LICENSE.txt` (Unicode License V3). The generated header is derived from it, not from the host Python Unicode tables. `python3 cis-fork/unicode/generate-casefold.py --check` checks the tracked generated table.

Native comparison, LIKE and case conversion tests (from repo root; requires C compiler and Python SQLite with extension support):

```sh
python3 -m unittest discover -s cis-fork/tests -p test_unicode_collation.py -v
```

The native test uses the local Python SQLite runtime to exercise a temporary loadable test module. It does not test the MinGW driver or the installer. The bundled CLI registers the same Unicode module using the upstream `SQLITE_SHELL_INIT_PROC` hook and `sqlite3_auto_extension()`; it does not require `.load`. The upstream amalgamation files remain unmodified. Keep use to explicit queries on disposable database copies; shared schema/index usage requires equivalent registration in all writing clients. Never change the folding table for an existing versioned collation name.

For Windows x64, copy `test_windows_unicode.py` and `test_windows_odbc.py` into an ASCII test directory and run:

```cmd
py -3-64 -X utf8 test_windows_unicode.py --expected-dll-sha256 <SHA256_FROM_NEW_BUILD> > acceptance-unicode.log 2>&1
```

The test uses disposable databases and unique User DSNs, checks the SQLite runtime version and the installed DLL hash, and exercises ANSI/WCHAR literals and bound parameters for comparison, pattern matching and case conversion through the ODBC Driver Manager (ACP1251). It does not establish that OrCAD uses this collation; trace actual search queries before designing integration. The Windows test is intentionally separate from the original RC2 acceptance matrix.

## CLI integration and interoperability

The native CI test builds the actual verified SQLite amalgamation and shell with the same initialization hook as Windows. Run from the repository root on Debian:

```sh
python3 cis-fork/tests/test_unicode_cli.py --build-native
```

For installed Windows binaries (copy `test_unicode_cli.py` and `test_windows_odbc.py` to an ASCII test directory):

```cmd
py -3-64 -X utf8 test_unicode_cli.py --cli "C:\Program Files\SQLiteODBC-CIS\sqlite3.exe" --expected-cli-sha256 <CLI_SHA256> --expected-dll-sha256 <DLL_SHA256>
```

Both hashes must come from the same verified artifact. The test uses disposable databases, verifies named functions and unchanged built-ins, reopens databases, checks UNIQUE and integrity, and optionally queries and updates a CLI-created index through the installed ODBC DLL. The native test does not substitute for Windows execution. Other SQLite tools still need the exact versioned collation before writing indexed data.

## Read-only DSN search preview (alpha.5)

The bundled Windows driver and the Linux driver from 0.8.0-alpha.2 support `UnicodeSearch` (0 by default). It is read from the named DSN at connection time for SQLConnect and SQLDriverConnect, not from an incoming connection string. CLI registration remains unchanged. In preview mode ordinary `LIKE` (two and three arguments), `lower` and `upper` use the same implementation as the explicit Unicode 16.0 functions. The aliases are direct-only and deliberately not registered as deterministic; `NOCASE` and `BINARY` retain their original semantics. No normalization or locale tailoring is added. SQLite's built-in LIKE index optimization is not available with the overridden operator.

This is a **read-only research mode for isolated database copies**, not production-ready Unicode search. The driver opens the database with `SQLITE_OPEN_READONLY`, rejects LoadExt/AttachAs/JournalMode, and installs an authorizer allowing reads, transactions, functions (excluding extension loading and blob import/export), and a short list of read-oriented catalog PRAGMAs. All other SQL authorization requests are denied, including creation of temporary tables, DDL, ATTACH and mutable PRAGMAs. Do not rely on this as a general security sandbox. At connection time a conservative scan of main.sqlite_master.sql (ASCII case-insensitive substrings) rejects any occurrence of `like`, `lower` or `upper`; this intentionally includes false positives. It is not a complete SQL parser or a schema migration mechanism. Do not allow other clients to change the schema during preview. Existing databases with dependent schema objects must not be opened in this mode. The driver reports read-only access while preview is active; normal upstream access-mode behavior is unchanged. Test Connection is still a simple database readability check, not a check of this mode.

Starting in 0.5.0-alpha.3, the preview allows the read-only
`table_list` catalog query (including a table name) and the argument-free
`data_version` read FTS5 uses to check its index cache. The preview
keeps its schema checks and write restrictions. Existing FTS5 indexes
can be queried with MATCH. Preview aliases do not change tokenization.

Native tests including preview checks

```sh
python3 -m unittest discover -s cis-fork/tests -p test_unicode_collation.py -v
```

Linux amd64 with the bundled driver and private profiles

~~~bash
python3 -B cis-fork/tests/test_linux_preview.py --library /path/to/driver.so
~~~

Windows x64 (copy `test_windows_unicode_preview.py` and `test_windows_odbc.py` to an ASCII directory):

```cmd
py -3-64 -X utf8 test_windows_unicode_preview.py --expected-dll-sha256 <DLL_SHA256>
```

The Windows test creates temporary DSNs and fixtures, tests OFF/ON/OFF isolation and DSN precedence, metadata, literal/parameter matching, read-only checks, refusal of incompatible settings/schema, and restoration of ordinary behavior. GUI configuration and real CIS Explorer SQL are separate manual tests. If OrCAD requires writable temporary tables, capture that trace rather than relaxing the guard blindly.
