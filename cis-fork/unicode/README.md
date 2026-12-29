# Experimental Unicode comparison, LIKE, case conversion and normalization (16.0.0)

`CIS_NOCASE_U16_0` implements locale-independent full default Unicode case folding using C and F mappings (not simple S or Turkic T mappings), followed by lexicographic code-point comparison. It does not normalize, implement linguistic sorting, or override SQLite built-ins by default. Invalid UTF-8 bytes are consumed individually and ordered after valid scalar values. Embedded NUL is not a terminator. The comparator allocates no memory. The fork registers these functions in the bundled Windows and Linux builds. The upstream defaults remain unchanged.


See [multilingual catalogues](INTERNATIONAL.md) for ODBC bindings,
tested code paths, the Linux ANSI limitations and reproducible checks.

## Search and sorting options in 0.12.0-alpha.6

### Normalize ordinary LIKE in one DSN

For a client that generates its own SQL, set both keys in a named DSN
and reconnect. In Windows ODBC Data Sources choose **Configure** and
open **Compatibility**. Enable **Unicode search (read-only)** and
**NFC for LIKE**. The second checkbox retains its value while disabled.

~~~ini
UnicodeSearch=1
UnicodeSearchNFC=1
~~~

| UnicodeSearch | UnicodeSearchNFC | Ordinary LIKE | Database access |
| --- | --- | --- | --- |
| 0 | 0 or 1 | SQLite built-in | Existing access settings |
| 1 | 0 | Unicode 16 full default folding | Read-only preview |
| 1 | 1 | NFC followed by Unicode 16 full default folding | Read-only preview |

Both keys default to 0. A connection string cannot change either policy.
All [preview restrictions](#read-only-dsn-search-preview-alpha5) still
apply. Use a simple isolated catalog without schema dependencies on LIKE,
LOWER or UPPER. Use separate DSNs if the profile reader caches settings.
Check the active mode on a new connection.

~~~sql
SELECT char(223) LIKE 'SS', char(101,769) LIKE char(233);
-- SQLite returns 0|0, preview returns 1|0, preview with NFC returns 1|1.
~~~

For a query you control, the driver and bundled CLI expose
`cis_like_nfc_u16_0(pattern, value[, escape])` without either switch.
The matcher parses wildcards and ESCAPE on the original pattern, then
normalizes each decoded literal run and the entire value to NFC.
A wildcard separates runs. An escaped literal stays in its run. The
underscore matches one NFC scalar, so a decomposed e plus acute can match
one underscore. Percent can match an empty string. Trailing unmatched
escape returns 0. The escape must be one valid Unicode scalar.

The normalized matcher rejects malformed UTF-8 and preserves embedded
NUL. It checks the original and decoded normalized pattern byte lengths
against SQLite's LIKE pattern limit. The normalized value is buffered
per call and must fit the SQLite length limit. The existing work limit
applies. Expect a scan on a Contains filter. NFC preserves accents and
width distinctions. It cannot restore characters lost by an ANSI client.

### Compatibility normalization

`cis_nfkd_u16_0(text)` recursively applies compatibility and canonical
decompositions, then orders combining marks. `cis_nfkc_u16_0(text)`
also recomposes eligible canonical pairs. Both use the same NULL, UTF-8,
length and direct-query rules as [NFC and NFD](#canonical-normalization).
They add 3,848 mappings to the canonical table, including 16 canonical
entries whose nested decomposition changes. No ICU installation is needed.

~~~sql
SELECT cis_nfkc_u16_0('ＡＢＣ ｶﾞ ﬃ'), hex(cis_nfkd_u16_0('ｶﾞ'));
-- ABC ガ ffi | E382ABE38299
~~~

Compatibility normalization can merge identifiers. Keep the original
values, especially part numbers. Apply this transformation explicitly to
both inputs when the business rules permit it. It can turn full-width
punctuation into SQL pattern characters. For literal Contains, normalize
the input before escaping percent, underscore and the escape character.

### Language-specific case conversion

The second argument of `cis_lower_u16_0`, `cis_upper_u16_0` and
`cis_casefold_u16_0` selects rules for the current expression. Omit the
argument or use `und` for the original language-independent behavior.
The optional argument accepts an ASCII language code with optional
four-letter script and two-letter region separated by hyphens. Case is
ignored in the tag. Only the language selects the casing rules. Unknown
languages or malformed tags raise an error. A NULL argument yields NULL.

| Language | Rules |
| --- | --- |
| `tr`, `az` | Turkish and Azerbaijani dotted and dotless I. Lowercase observes Before_Dot and After_I. Case folding uses the two Turkic T mappings without context. |
| `lt` | Lithuanian More_Above and After_Soft_Dotted, including accented I. Case folding keeps the default mappings. |

~~~sql
SELECT cis_lower_u16_0('Iİ','tr-TR'), cis_upper_u16_0('iı','az'),
       hex(cis_lower_u16_0('Í','lt'));
-- ıi | İI | 69CC87CC81
~~~

These [Unicode 16 casing contexts](https://www.unicode.org/versions/Unicode16.0.0/core-spec/chapter-3/)
use the original string. For Turkic folding of decomposed capital I with
a dot, compose both inputs to NFC first. The one-argument functions,
ordinary LIKE, preview LOWER and UPPER and existing indexes never inherit
a language from Windows, ICU or the GUI.

### Linguistic sorting with system ICU

Use `cis_sortkey_icu(text, language)` in a direct query. The result is a
BLOB produced by the [ICU collator](https://unicode-org.github.io/icu/userguide/collation/api)
with normalization enabled and the locale's default strength. Include a
unique tie breaker. Use the same language for every row.

~~~sql
SELECT PartNumber, Description FROM Component
ORDER BY cis_sortkey_icu(Description, 'sv-SE'), PartNumber COLLATE BINARY;
-- Swedish places ä after z. For German use de-DE to place ä before z.
~~~

Pass a two- or three-letter language, optionally followed by a four-letter
script and a two-letter region, such as `zh-Hant-TW`. Only ASCII letters
and hyphens are accepted. Support depends on the installed ICU data. ICU
can fall back within the language, for example from a region to its
parent. A different resolved language or an unknown language resolving
to root raises an error. Some supported languages share root ordering.
No custom rules or locale options are accepted.

Windows loads [system ICU](https://learn.microsoft.com/en-us/windows/win32/intl/international-components-for-unicode--icu-)
from System32. Linux loads libicui18n through the system loader, supporting
unversioned symbols and versioned ICU 60 through 99. A missing library
or required entry point produces an explicit SQL error when sorting.
Other Unicode operations keep working. The function returns NULL for
NULL, rejects malformed UTF-8 and observes the SQLite output byte limit.

Keys depend on the host library and data version. Recompute them for each
query. Do not store them, exchange them across machines or rely on them
for uniqueness. The function is direct-only and deliberately registered
without SQLITE_DETERMINISTIC. No persistent collation is added. An
application must issue this ORDER BY expression to use linguistic order.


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

The native extension test checks 399,300 normalization results from 19,965 pinned
vectors, identity in all four forms for the remaining 1,094,979 scalar values,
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

All three functions are deterministic and direct-only, return NULL for NULL, convert other SQL values to text, preserve embedded NUL and reject malformed UTF-8 with an SQL error. Starting in 0.9.0-alpha.1, case conversion and normalization share the UTF-8 output buffer logic. The SQLite length limit includes all payload bytes after expansion and excludes the trailing zero. An exact fit succeeds. An oversized result raises SQLITE_TOOBIG. Lower/upper implement default full Unicode case mappings (UnicodeData plus unconditional SpecialCasing); lowercase also implements Final_Sigma on the original input, using the Cased and Case_Ignorable properties. Use the [two-argument forms](#language-specific-case-conversion) for Turkish, Azerbaijani and Lithuanian. Case folding uses the existing C/F mappings; it is not synonymous with lowercasing. No normalization or accent removal is performed. Standard LOWER/UPPER, LIKE and collations are unchanged by default. Do not use these direct-only functions in generated columns, schema expressions or expression indexes.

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

The bundled Windows driver and the Linux driver from 0.8.0-alpha.2 support `UnicodeSearch` (0 by default). It is read from the named DSN at connection time for SQLConnect and SQLDriverConnect, not from an incoming connection string. CLI registration remains unchanged. In preview mode ordinary `LIKE` (two and three arguments), `lower` and `upper` use the same implementation as the explicit Unicode 16.0 functions. The aliases are direct-only and deliberately not registered as deterministic; `NOCASE` and `BINARY` retain their original semantics. Preview uses default casing. Starting in 0.12.0-alpha.6, [UnicodeSearchNFC](#normalize-ordinary-like-in-one-dsn) can also normalize LIKE. SQLite's built-in LIKE index optimization is not available with the overridden operator.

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

The Windows test creates temporary DSNs and fixtures, tests OFF, ON, ON with NFC and OFF isolation and DSN precedence, metadata, literal/parameter matching, read-only checks, refusal of incompatible settings/schema, and restoration of ordinary behavior. GUI configuration and real CIS Explorer SQL are separate manual tests. If OrCAD requires writable temporary tables, capture that trace rather than relaxing the guard blindly.
