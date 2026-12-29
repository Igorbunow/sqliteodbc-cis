# Multilingual SQLite catalogues

[Documentation](../../docs/README.md) · [SQL functions](README.md) ·
[Language coverage](#language-index) · [Generate sample data](#reproduction) ·
[Application tests](#application-checks) · [Results](#0120-development-checks)

For a new run use the scripts from the current checkout and the
[package selection procedure](../tests/README.md#test-selection).
The recorded builds and their checksums identify previous measurements.

For OrCAD Capture CIS start with [Windows locales and fonts](../CAPTURE-LOCALES.md).

## Choosing a client path

Prefer the ODBC W functions for SQL, connection strings, identifiers and
diagnostics. Bind text as SQL_C_WCHAR with explicit byte lengths. Use
SQL_WVARCHAR or SQL_WLONGVARCHAR for the parameter type. The A/W suffix
selects the encoding of an API's string arguments. A C binding selects
the representation of a parameter or result independently. A caller can
use SQLColumnsW and still ask for SQL_C_CHAR.

| Client or task | Start here | Watch for |
| --- | --- | --- |
| Windows Unicode | Standard Unicode preset, OEMCP=0, ForceOEMCP=0, NoWCHAR=0 | A Unicode database path can be stored under an ASCII User DSN. Other setup fields can still depend on the active code page. |
| Windows legacy application | Test a dedicated DSN with OEMCP=1 and compare known bytes | The setting does not select a numeric code page. A substituted character can be written successfully. Keep ForceOEMCP off unless required by a tested application. |
| Linux | Match the driver, manager and application ABI. Prefer W calls. Use a UTF-8 locale for UTF-8 clients. | The [ANSI probe](#linux-ansi-findings) checks the actual manager. Bind data separately from SQL text. |
| Part numbers | Preserve original text and use BINARY for exact keys | Greek mu and the micro sign can compare equal under full folding. Latin A, Greek alpha and Cyrillic A remain distinct. |
| User search | Use explicit versioned functions on both operands | Locale-sensitive sorting, accent stripping, width conversion and grapheme segmentation are separate requirements. |

Use synthetic data before enabling writes in a new client. Check the
stored bytes independently with SQLite, for example
`SELECT tag, typeof(value), hex(value) FROM parts ORDER BY tag`.
A font, bidirectional layout or a grid ending at the first NUL can
misrepresent a correct value. A matching screenshot alone cannot prove
a round trip. Treat DSNs, paths, SQL and trace files as private.

## Language index

The [current source data](../tests/international_data.py) has **70 rows**.
The table lists 53 language samples covering 50 distinct base language
tags. It counts Serbian in two scripts, Chinese in two writing systems
and Greek in two forms. The other 17 rows are special controls.
A result applies to the supplied strings. It says nothing about complete
language support, UI translations or linguistic collation.

| Group | Sample ID and language |
| --- | --- |
| English and Western Europe | `en` English, `de` German, `fr` French, `es` Spanish, `pt` Portuguese, `sv` Swedish |
| Central and southeastern Europe | `pl` Polish, `cs` Czech, `hu` Hungarian, `ro` Romanian, `sr-Cyrl` Serbian (Cyrillic), `sr-Latn` Serbian (Latin), `bg` Bulgarian, `el` Greek, `el-polytonic` Greek (polytonic) |
| Eastern Europe and northern Asia | `ru` Russian, `uk` Ukrainian, `be` Belarusian, `kk` Kazakh, `ky` Kyrgyz, `tg` Tajik, `mn` Mongolian, `uz` Uzbek |
| Caucasus and Turkic samples | `hy` Armenian, `ka` Georgian, `az` Azerbaijani, `tr` Turkish |
| Baltic | `lv` Latvian, `lt` Lithuanian |
| Right-to-left scripts | `he` Hebrew, `ar` Arabic, `fa` Persian, `ur` Urdu |
| South Asia and Tibetan | `hi` Hindi, `bn` Bengali, `ta` Tamil, `ne` Nepali, `ml` Malayalam, `si` Sinhala, `bo` Tibetan |
| Southeast Asia | `th` Thai, `vi` Vietnamese, `km` Khmer, `my` Burmese, `lo` Lao |
| East Asia | `zh-Hans` Chinese (Simplified), `zh-Hant` Chinese (Traditional), `ja` Japanese, `ko` Korean |
| Africa and North America | `am` Amharic, `yo` Yoruba, `iu` Inuktitut, `chr` Cherokee |

The other IDs are `vi-tones`, `kana`, `jamo`, `marks`, `bidi`, `joiners`,
`supplementary`, `part-number`, `spaces`, `quotes`, `nul`, `emoji-zwj`,
`ivs`, `nonstarter`, `dbcs`, `nul-edges` and `empty`. These exercise tone
marks, script variants, direction, invisible characters, multibyte
boundaries, exact identifiers, punctuation, empty text and embedded NUL.
Use [the demo command](#reproduction) to inspect them by tag in parts.

| Evidence level | What was checked |
| --- | --- |
| ODBC data | All 70 rows on [six Linux paths](#reproduction) and the six x64 Windows routes on [ACP 932](../tests/WINDOWS-ACCEPTANCE.md#native-windows-cp932-results) and [ACP 65001](../tests/WINDOWS-ACCEPTANCE.md#alpha4-utf-8-and-regression-sequence). These historical runs used 26 comparison pairs. The 33 pairs and 12 canonical caseless checks passed on [ten Linux targets](#linux-unicode-matrix-for-test7) and [native Windows x64 alpha.6](../tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha6-results). |
| Active legacy conversion | The Windows OEMCP=1 checks retained ten rows on ACP 932 and all 70 on ACP 65001. The independent 19-code-page Win32 conversion sweep does not test Capture |
| Capture CIS | [14 Windows profiles](../CAPTURE-LOCALES.md#choose-a-windows-locale) with their own eight-row catalogs. Reproduce [one selected query](../tests/CAPTURE-TESTS.md). A Windows locale may contain examples from several languages |
| Other clients | See [application checks](#application-checks) for client-specific subsets and limitations. KiCad, Calc and Capture have different fixtures or selection criteria |

In Capture the Western sample includes German, French, Spanish and
Nordic examples. Central Europe includes Polish, Czech, Hungarian,
Slovak and South Slavic examples. The Baltic fixture includes Lithuanian,
Latvian and Estonian. The Cyrillic fixture includes Russian, Ukrainian,
Belarusian, Serbian and Bulgarian. Japanese and Simplified Chinese also
use a Russian control. These are examples within a profile. They do not
establish separate Windows locale runs for every language above.

## Hindi and other scripts in a mixed catalogue

Use the Standard Unicode preset with W calls and SQL_C_WCHAR. No
per-language DSN is needed on that path. For instance, check INT-hi
(`इलेक्ट्रॉनिक घटक`), INT-bn, INT-ta, INT-kk, INT-hy and INT-ka in
the same [demo](#reproduction). Check the bytes before investigating
fonts or shaping. The same text can look different in two controls.

On Windows x64 alpha.4, [ACP 932](../tests/WINDOWS-ACCEPTANCE.md#native-windows-cp932-results),
all six saved databases for DirectW, ManagerW and ManagerA with StepAPI
0 and 1 matched all 70 UTF-8 values byte for byte. ManagerA used ASCII
SQL and bound data with OEMCP off. In the independent Win32 conversion
check, only 65001 among the 19 tested pages preserved the complete
Hindi, Bengali, Tamil, Kazakh, Armenian, Georgian and Persian samples.
In particular the Persian sample did not round-trip on CP1256. These
are results for the exact strings in [the dataset](../tests/international_data.py).

The [Capture CIS tests](../tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
use a different path. A locale or font cannot restore characters lost
during conversion. Even when [alpha.3 delivered UTF-8](../tests/ORCAD-UNICODE-ACCEPTANCE.md#driver-buffer-trace-on-windows-x64-local-0120-alpha3)
the Capture grid misread the bytes. Hindi browsing, search and placement
in Capture remain unverified. Keep Beta UTF-8 confined to a test machine.

## Driver audit

**Historical comparison.** For a new run start with [reproduction](#reproduction).

The original audit used source `13382cc` before the Windows changes below. The default
settings, file format and index rules remain unchanged.

- [sqlite3odbc.c](../../sqliteodbc-0.99991/sqlite3odbc.c) checks wide
  statement input in `prepare_wide`. `result_wide_text` validates a sized
  UTF-8 span. `utf8_chunk_bytes` protects unconverted UTF-8 boundaries.
  The Windows legacy conversion uses a different path. Do not infer DBCS
  chunk safety from UTF-8 tests.
- In these builds SQLWCHAR uses two bytes. SQL text lengths in W calls
  count UTF-16 units. Parameter indicators, column capacities and
  SQLGetData lengths count bytes. An explicit length preserves U+0000
  inside bound data. SQL_NTS ends there. A supplementary scalar takes
  two UTF-16 units. A displayed symbol can contain several scalars.
- On modern Windows, `wmb_to_utf_sized` and `utf_to_wmb_sized` select
  CP_THREAD_ACP with ANSI file APIs and CP_OEMCP otherwise. Log the
  thread locale and file API mode alongside ACP and OEM. Verify both
  conversion directions. See Microsoft's [input](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-multibytetowidechar)
  and [output](https://learn.microsoft.com/en-us/windows/win32/api/stringapiset/nf-stringapiset-widechartomultibyte)
  functions. CP1251 cannot cover the complete Kazakh alphabet.
- [cis_unicode.c](cis_unicode.c) implements pinned Unicode 16 C/F
  folding, explicit case conversion, all four normalization forms and scalar-based LIKE.
  [Rules and limits](README.md) include expansion boundaries, embedded
  NUL, invalid data, work limits and the separate read-only preview.
  FTS tokenizers, built-in NOCASE and the default LIKE operator keep
  their own semantics. Use [system ICU keys](README.md#search-and-sorting-options)
  for query-time ordering. A persistent linguistic collation would require
  a new name, pinned rules and a migration plan shared by every index writer.

Try these direct queries in the packaged SQLite CLI. The columns should
return 1, 0, 1, 0 and 1 respectively.

~~~sql
SELECT cis_like_u16_0('STRASSE','Straße'),
       'İ' = 'i' COLLATE CIS_NOCASE_U16_0,
       cis_nfc_u16_0('한') = cis_nfc_u16_0(char(0x1112,0x1161,0x11ab)),
       'カタカナ' = 'ｶﾀｶﾅ' COLLATE CIS_NOCASE_U16_0,
       'µ' = 'μ' COLLATE CIS_NOCASE_U16_0;
~~~

## Search across writing systems

Choose the comparison rule for each field. A part number
is an identifier. A description can have multiple equivalent spellings.

| Need | SQL or client choice | Boundary |
| --- | --- | --- |
| Exact text key | `part = ? COLLATE BINARY` | Keep original case, punctuation and combining marks. Preserve the original value for placement and export. |
| Ignore case | `name = ? COLLATE CIS_NOCASE_U16_0` | Default full folding merges `Straße` with `STRASSE` and `µ` with `μ`. It keeps Latin, Greek and Cyrillic A distinct. |
| Same spelling, different encoding of accents | Apply `cis_nfc_u16_0` on each operand | Works for decomposed accents and Hangul Jamo. Case and accents still matter. |
| Ignore case and canonical spelling differences | Use the equality query below | The comparison preserves accents, joiners and variation selectors. |
| Pattern supplied by the client | `cis_like_u16_0(?, Description, '!')` | Quote literal `!`, `%` and `_` as `!!`, `!%` and `!_` before adding wildcards. Binding the parameter alone does not quote a LIKE pattern. |
| NFC Contains | `cis_like_nfc_u16_0(?, Description, '!')` | The matcher parses escapes before normalizing literals. |
| Width and compatibility variants | `cis_nfkc_u16_0(name) = cis_nfkc_u16_0(?) COLLATE BINARY` | Can merge different product codes. Use on selected fields only. |
| Turkish or Azerbaijani caseless text | `cis_casefold_u16_0(cis_nfc_u16_0(name), 'tr')` on both operands | Choose `az` for Azerbaijani. For Lithuanian lower or upper use `lt`. |
| Dictionary order | `ORDER BY cis_sortkey_icu(name, 'sv-SE'), id` | Requires system ICU. Recompute keys per query. |
| Application always issues `LIKE` | Test the named DSN with `UnicodeSearch=1` on an isolated read-only copy | Add `UnicodeSearchNFC=1` for canonical spelling differences. Changes LIKE, LOWER and UPPER only. Ordinary equality, BINARY, NOCASE and FTS tokenization retain their own rules. |

For canonical caseless **equality**, apply [Unicode 16, chapter 3, D145](https://www.unicode.org/versions/Unicode16.0.0/core-spec/chapter-3/)
to both operands. Decompose before folding so Greek U+0345 can move past
other combining marks before it becomes a spacing iota. Decompose again
after folding and compare the keys in binary order.

~~~sql
SELECT PartNumber FROM Component
WHERE cis_nfd_u16_0(cis_casefold_u16_0(cis_nfd_u16_0(Description)))
    = cis_nfd_u16_0(cis_casefold_u16_0(cis_nfd_u16_0(?))) COLLATE BINARY;
~~~

For **Contains** on the Vietnamese catalog, bind the complete pattern
`%ĐIỆN%`. Normalize the pattern and the stored description to NFC, then
let the matcher handle case. This example targets the CP1258 spelling.
It does not implement general linguistic search.

~~~sql
SELECT PartNumber FROM Component
WHERE cis_like_u16_0(cis_nfc_u16_0(?), cis_nfc_u16_0(Description))
ORDER BY PartNumber;
~~~

The CP1258 fixture stores U+00EA followed by U+0323 in two descriptions.
The raw folded pattern with precomposed U+1EC6 misses both. The query
above returns ML-02 and ML-03. Omitting the dot in the complete word
`điên` returns neither. Searching only for the base `ê` in the original
text can hit both rows, so record the actual filter bytes. For the
second marker, the NFC query with `%TRỞ%` returns ML-02. The same
query with `%trơ%` misses it because the hook above is absent. The raw
base `ơ` finds both ML-02 and ML-06, which has a grave accent in Đường.
This reproduces [the two Q2 results](../tests/ORCAD-UNICODE-ACCEPTANCE.md#vietnamese-cp1258-baseline).

Starting in 0.12.0-alpha.6, a named read-only DSN can use
[automatic NFC](README.md#normalize-ordinary-like-in-one-dsn) for
`Description LIKE ?`. With both flags on, the bound pattern `%ĐIỆN%`
returns ML-02 and ML-03 and `%TRỞ%` returns ML-02. The base-only filters
`%ê%` and `%ơ%` now return no rows in this catalog. Check which SQL
the client actually sends.

For clients that cannot use the preview, agree on one representation at catalog import
and search input where the application allows it. Keep display text unchanged and
use a separate search column on a copy if necessary. Check legacy
round trips before writing. A precomposed result can be unrepresentable
on the original code page.

`_` consumes one scalar in the supplied value. NFC can change the number
of scalars. A literal cannot consume half the expansion of ß or İ.
`I` folds to `i`, `İ` folds to `i` plus U+0307, and dotless `ı` is
distinct. Full-width and half-width kana remain distinct. Locale-specific
Turkish casing, NFKC/NFKD and dictionary ordering require
[explicit functions](README.md#search-and-sorting-options).
Neither LIKE mode strips accents or counts grapheme clusters. Do not silently apply
those transformations to part numbers. A new collation would need its
own versioned name and a plan for all readers and writers of indexes.

The explicit functions are direct-only. Persistent views, generated columns and
expression indexes cannot use them. Expect a scan for the Contains example. A database shared with other SQLite clients must
not depend on an unavailable collation. See [limits and direct-only
rules](README.md#explicit-pattern-matching).

### Capture filter replay

The bundled Linux package regression runs this check. To repeat it
separately, use a verified native Linux package from the checkout.

~~~sh
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_capture_search.py --linux "$package"
~~~

The [replay](../tests/test_capture_search.py) binds 109 Contains patterns
from 14 [synthetic profiles](../tests/capture_field_types.py) as UTF-8
or UTF-16. It compares ordinary LIKE and both explicit matchers with
UnicodeSearch off, on and on with NFC. It verifies the mode and checks the
database hashes. It exercises driver behavior on decoded text. Capture input,
Windows code pages and rendering require separate application tests.

Only six filters gain rows under full folding. `Strasse` finds `Straße`.
Greek `σ` and `ς` find both forms, `Ω` also matches `ω`, and `Ταση`
matches the end of `Αντίσταση`. The accented `Τάση` stays distinct. Turkish `Ç`
also finds `Direnç`. The original I/i queries still exclude `İletken`.
These results apply to the eight-row catalogs.

Use separate DSNs for the three modes. In a Debian 13 control with
libodbcinst 2.3.12 and the bundled cis5 manager, immediate reconnects
after an external edit to the same DSN retained the old value. The new
setting was first observed after about 21 seconds of polling. Restart
the client after editing a profile or verify the effective mode on a
fresh connection. The interval is not a portable guarantee. See
[Linux profile caching](../packaging/LINUX.md).

## Reproduction

Use Python 3.11 or later from the checkout root. The demo command
creates one new file with 70 synthetic rows in parts. Component contains
67 visible descriptions for read-only CAD trials (exclude empty text and both NUL cases). It refuses an existing
path. The test runner uses its own temporary databases and profiles.

~~~sh
python3 -B cis-fork/tests/test_international.py --demo international.db
python3 -B -m unittest discover -s cis-fork/tests -p test_unicode_collation.py
~~~

On Debian amd64 follow [test selection](../tests/README.md#test-selection)
to set `package` and `CIS_BUILD_VERSION` from the extracted glibc build.
Check `locale -a` and run the Russian locale case only if available. The tests load its library directly by absolute path.

~~~sh
(cd "$package" && sha256sum --check --quiet SHA256SUMS)
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_international.py --linux "$package"
LC_ALL=ru_RU.utf8 python3 -B cis-fork/tests/test_international.py --linux "$package"
LC_ALL=C PYTHONCOERCECLOCALE=0 PYTHONUTF8=1 python3 -B cis-fork/tests/test_international.py --linux "$package"
~~~

The [corpus](../tests/international_data.py) includes Cyrillic, Latin,
Armenian, Georgian, Greek, Hebrew, Arabic, Persian, Urdu, Indic scripts,
Thai, Khmer, Ethiopic, Chinese, Japanese, Korean and mixed engineering
units. It exercises combining sequences, joiners, direction isolates,
variation selectors, wildcard escaping, invisible spaces, NUL and empty
text. Coverage is limited to the listed cases.

| Tested on Debian 13 glibc amd64 | Historical result on the baseline build |
| --- | --- |
| Direct W, manager W, manager A with ASCII SQL | All six routes passed in each of C.UTF-8, ru_RU.utf8 and C. SQLConnect used StepAPI=0 and SQLDriverConnect used StepAPI=1. |
| Each route | 52 inserts, changes and restores, exact UTF-8 and UTF-16 bytes, SQLBindCol, guarded chunks, 01004, EOF, binary order and independent SQLite integrity and readback. |
| Each W route | Unicode SQL literals, paths and 48 identifier cases through SQLTables, SQLColumns and SQLGetDiagRec. The A completed string in this suite uses an ASCII filename. |
| Search and boundaries | 26 comparison pairs, folded order with binary tie break, SQLPutData one byte at a time, NULL versus empty, malformed input and binary retry after 22018. |
| Native Unicode module | All 31 tests passed, including generated table checks, UCD conformance and preview restrictions. This uses a separate local test extension. |

## Linux ANSI findings

Use a new process for each manager. The first command must pass on
the bundled cis2 through cis5 managers. The second is a comparison with the system
manager using the system loader search path outside the package wrapper.
A mismatch exits nonzero. Both probes fail on the baseline build.

~~~sh
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_international.py --linux "$package" --ansi-probe
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_international.py --linux "$package" --ansi-probe --system-manager
~~~

Both the initial bundled manager (cis1) and Debian unixODBC 2.3.12
reproduced the same five mismatches in C.UTF-8. In C, two more literals failed (Ё and 日本).

- SQLExecDirectA returned success but changed literals containing 𠀀,
  🔌 or a mixed joiner sequence. For 🔌 the expected UTF-8 was
  `F09F948C` and the query returned `C3B0C29FC294C28C`. The pinned
  manager source in unixODBC-source.tar.gz, DriverManager/SQLExecDirect.c
  and __info.c, shows conversion before the wide driver entry point.
  The observed bytes match the byte-wise fallback in ansi_to_unicode_copy.
  An isolated IconvEncoding setting did not clear this failure here.
- SQLDriverConnectA returned a completed string with the wrong path
  for a name containing 🔌. For a BMP-only name the path survived but
  the reported length was nine below the encoded byte count. Do not
  replay a damaged string. Use SQLDriverConnectW or connect by an ASCII
  DSN name with a stored Unicode database path.

The cis2 manager prefers native-endian UTF-16 over UCS-2 and keeps
the application encoding selected by the locale. For UTF-8 clients
it checks SQLExecDirectA, SQLPrepareA and SQLDriverConnectA input before
calling a Unicode driver. Ordinary completed connection strings are
converted once before computing byte lengths and scalar-safe prefixes.
The probe includes invalid input, reuse, length-only output, zero
capacity and splits inside two-, three- and four-byte characters.
It runs during bundled Linux package checks. Continue to use W calls
for portable applications.

### Legacy clients and pooled or file connections

The [cis5 contract](../packaging/LINUX.md#character-sets-pooling-and-file-dsns)
defaults to the client locale for A input and uses UTF-8 on disk. The separate
connection test owns a disposable profile and database directory. Use a
new process to isolate pooling and profile caches. Run the second command
on glibc with localedef and the locale definitions installed. It creates
private locales with no system installation.

~~~sh
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_unixodbc_connections.py --linux "$package"
python3 -B cis-fork/tests/test_unixodbc_connections.py --linux "$package" --legacy
~~~

The legacy set covers CP1251, KOI8-R, KOI8-U, ISO-8859-1, CP1252,
EUC-JP, EUC-KR, BIG5 and GB18030. PYTHONUTF8 keeps the test fixture
paths in UTF-8 while the narrow API explicitly uses the locale codec.
The tests check both SQLConnect and SQLDriverConnect, ODBC 3 and 3.8,
driver reset evidence, transaction refusal, real file changes and
unrepresentable completed output. Refer to the
[SQLDriverConnect specification](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqldriverconnect-function)
for file keyword precedence and diagnostics. The bundled manager also
bypasses pooling on FILEDSN to avoid stale file contents.

The runtime suite checks explicit `CIS_ODBC_CHARSET` names against the
target iconv implementation. It includes ISO-2022-JP, ISO-2022-KR and
ISO-2022-CN, byte counts across shift boundaries, invalid input and
the W path after a rejected A request. Use the second command on a
native Linux host with g++, unixODBC headers, pkg-config, Qt5Widgets,
Qt5Test and the offscreen platform plug-in. It builds a temporary
test plug-in, opens actual dialogs and selects entries with Qt Test.
It also runs four processes against one file DSN.

~~~sh
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$package" --profiles
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$package" --dialogs --writers
~~~

### Minimal glibc environments

The [Linux package checks](../tests/DIAGNOSTIC-ACCEPTANCE.md#0120-bundled-unixodbc-cis2)
require UTF-8 and UTF-16LE conversion in both directions. A minimal
cross-toolchain runtime can supply UCS-2LE while omitting the UTF-16
gconv module. A UTF-8 locale alone then cannot preserve supplementary
characters. With the target runtime and its own `iconv` tool, this
command should print the original character.

~~~sh
printf '𠀀' | iconv -f UTF-8 -t UTF-16LE | iconv -f UTF-16LE -t UTF-8
~~~

On Debian, include the target architecture's libc6 gconv files in the
runtime. For QEMU with an extracted sysroot, point `GCONV_PATH` in the
guest process at its `usr/lib/<target-triplet>/gconv` directory. Run
the ODBC probe above to verify the actual manager and driver.

## Windows and remaining checks

The [x64 launcher](../tests/test_windows_international.py) expects a
verified kit with TEST-SHA256SUMS and a matching combined package
in the acceptance share layout. Keep the previous
installer for recovery. The launcher checks the installed DLL, records each
temporary User DSN and saves synthetic databases and a timestamped log.
Compare [native Windows results](../tests/WINDOWS-ACCEPTANCE.md) separately
from isolated conversion probes.

| Probe | Coverage |
| --- | --- |
| Win32 conversion only | CP1250–1258, 874, 932, 936, 949, 950, 437, 850, 852, 866, 65001. Report unavailable pages and exact round trips separately. |
| Actual ODBC | Direct and manager W, manager A with ASCII statements and UTF-8 CHAR data at OEMCP=0. A separate OEMCP=1 DSN checks only values that round-trip on the active conversion path. |

The [native alpha.4 CP932 check](../tests/WINDOWS-ACCEPTANCE.md#native-windows-cp932-results)
covers a DBCS system. With [Beta UTF-8 on alpha.4](../tests/WINDOWS-ACCEPTANCE.md#alpha4-utf-8-and-regression-sequence),
the x64 manager preserved all 70 samples with OEMCP=1, including Hindi.
UTF-8 SQLExecDirectA filters and chunked reads passed. The native x86
and x64 probes passed with both StepAPI settings and strict mode off and
on. Recheck each legacy system profile with Beta UTF-8 disabled.
The [experimental macOS smoke test](../tests/README.md#macos-universal-2) checks
one UTF-16 round trip. [Intel macOS 15.8.3](../ROADMAP.md#evidence-reviewed)
returned 東京🚀 through both SQL_C_CHAR and SQL_C_WCHAR. Apple Silicon
execution, the full language matrix on macOS and four-byte
SQLWCHAR configurations remain unverified. Client
rendering, [dialog language](../README.md#windows-interface-language) and live editing require separate checks.

## Windows CHAR data in 0.12.0-alpha.1

The old driver could return the first byte of a Japanese character in
SQLGetData and SQLBindCol. Windows conversion now measures the complete
result, reserves the terminator, and copies only a whole prefix on the
tested DBCS pages. A truncated read reports 01004 and the number of bytes
remaining before this read. Allow enough room for one character plus its
terminator. A smaller buffer may make no progress.

`StrictOEMCP=1` applies when OEMCP is effective, including ForceOEMCP.
Specify it in the Windows connection string, ConfigDSN attributes or as a
DSN string. An explicit value overrides the profile. The default is zero.
The alpha.2 Compatibility tab provides **Reject lossy conversion
(StrictOEMCP)**. Setup saves it in the DSN. The connection prompt changes
only this connection. Presets leave this independent choice unchanged.
SQLConnect reads the profile. The completed
SQLDriverConnect string preserves an enabled setting.

The opt-in path converts and reverses the entire sized text span before
accepting it, with one additional conversion and temporary result. It
rejects substitutions, best-fit mappings and alternate byte sequences
that fail exact round trip with 22018. It covers SQL_C_CHAR text parameters,
deferred input at completion, positioned text writes and text results.
A failed SQLGetData conversion leaves the buffer and offset available for
a SQL_C_WCHAR retry. Keep the thread code page and file API mode stable.
Binary data, W buffers, SQL syntax, the manager's ANSI translations and
profile names are outside this option. Previously lost data cannot be
recovered by enabling it.

The Windows probe in win32_abi.c exercises both StepAPI modes, bound
and deferred input, NUL, every cut inside short strings, indicator widths,
continuations and refused writes. Thread locales only count when the
numeric Win32 control agrees. A process-local OEM check uses the actual
OEM page. This does not establish native system coverage for every ACP.

## Japanese catalogues in Capture CIS

For Capture CIS 25.1, follow the [Windows, DSN and spreadsheet font
steps](../README.md#japanese-text-in-cis-explorer). In a native x64 test
on 0.12.0-alpha.4 the wizard and Property Editor could show Japanese
while the CIS grid still displayed ƒJƒi for カナ. Loading the test profile
with MS UI Gothic at size 14 restored all eight descriptions, including
five Japanese examples, without changing database bytes. Twelve live
[Contains searches](../tests/ORCAD-UNICODE-ACCEPTANCE.md#native-contains-results-on-alpha4)
across two runs matched SQLite. Both Резистор and зис found ML-02 even
though the grid showed large gaps between the Russian letters.
The [two-part schematic and its exports](../tests/ORCAD-UNICODE-ACCEPTANCE.md#saved-design-and-exports-on-alpha4)
retained both CP932 descriptions despite garbled Property Editor cells.
In the [RC1 font trials](../tests/ORCAD-UNICODE-ACCEPTANCE.md#native-cp932-font-trial-on-rc1)
four substitutions restored the inactive cells. Seven also restored both
yellow tooltips. Both rollbacks passed on the test station.
This result covers the tested characters on the Japanese code page.

## Application checks

Run these in separate processes from the checkout root with a verified
Linux package. The bundled regression includes the international suite
and pyodbc. The optional Mono test needs mcs and System.Data. Calc needs
python3-uno and a matching LibreOffice installation. Set SOFFICE to the
absolute soffice.bin path if necessary. The runner uses a new profile,
a private UNO pipe and disposable data. No existing document is opened.

~~~sh
python3 -B cis-fork/tests/test_international_clients.py --linux "$package" --client pyodbc
python3 -B cis-fork/tests/test_international_clients.py --linux "$package" --client mono
python3 -B cis-fork/tests/test_international_clients.py --linux "$package" --client calc-pyodbc
python3 -B cis-fork/tests/test_international_clients.py --linux "$package" --client calc
~~~

On Debian amd64 pyodbc 5.2.0 may insert an extra NUL after 2046 ASCII
characters when the next scalar is supplementary and the result exceeds
its first 4096-byte buffer. SQLite retains the correct bytes. The driver
defers the surrogate pair and the client assumes a full chunk. Do not
strip NULs, which may be real data. For this driver's UTF-8 text, use the
connection-scoped output converters in test_international_clients.py
or select a BLOB and decode the UTF-8 bytes for a UTF-8 database.
The converter requests binary data and handles SQL NULL separately.
Use it only for this driver's text columns. The regression checks eleven
boundary cases against independent SQLite reads. The client library is unchanged.

~~~python
def text_utf8(data):
    return None if data is None else data.decode('utf-8')

for kind in (pyodbc.SQL_VARCHAR, pyodbc.SQL_WVARCHAR,
             pyodbc.SQL_LONGVARCHAR, pyodbc.SQL_WLONGVARCHAR):
    db.add_output_converter(kind, text_utf8)
~~~

For desktop Excel use the [three-mode import test](../tests/WINDOWS-ACCEPTANCE.md#desktop-excel-import-on-alpha6)
with a fresh Component table and the driver matching Excel's bitness.

For a [KiCad database library](https://docs.kicad.org/10.0/en/eeschema/eeschema.html#database-library-configuration-files)
map PartNumber to the key, Symbol to the library identifier and
KiCadFootprint to the footprint. Use the standard Device and Resistor_SMD
libraries and make Description visible in the chooser. For Capture CIS use PartNumber, PartType, SchematicPart,
PCBFootprint, Value and Description with your own valid symbol library.
The synthetic symbols and footprints are examples. Check INT-kk, INT-ja,
INT-ar and INT-supplementary against the corresponding parts values.
Record application build, architecture, effective DSN options and the
actual SQL path. A successful Python or Mono check cannot qualify a CAD client.

## Unicode search audit after alpha.5

The Windows acceptance kit predates the new combined checks. The
[Windows run](../tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha5-results)
used 70 samples and 33 pairs on six routes. The CLI and six ODBC routes
also passed the full 19,965-vector NFC/NFD test.

The follow-up used the driver sources at `bb07a09`, bundled SQLite
3.55.0 and a disposable Debian amd64 test library with the cis5 manager.
All six routes passed the 70 values, 33 pairs, 12 additional canonical
caseless cases and [Capture filter replay](#capture-filter-replay) in
C.UTF-8, ru_RU.utf8 and C. The A route used ASCII SQL and bound UTF-8
text. With a C locale and no override, the separate UTF-8 SQL literal
probe failed on Ё. SQLExecDirectA and SQLPrepareA returned 22018 and
accepted ASCII on retry. Setting `CIS_ODBC_CHARSET=UTF-8` for the UTF-8
client passed the probe. Keep the override consistent with the client.

The 31 native module tests passed, including all five columns of each
normalization vector checked against canonical caseless keys derived from
the pinned NFD columns and full folding mappings. The native CLI passed
persistent index, UNIQUE, reopen and integrity checks. The installed x64
alpha.5 DLL in Wine passed the extended direct W checks and filter replay
for both StepAPI settings. These are software tests. The 109 filters
include expected results from fixture definitions even where Capture
itself was only partially tested.

Both SQL examples above passed direct W parameter tests with positive
and negative Vietnamese controls. The full strict Linux amd64 package
regression on the verified test.6 archive from `3f1a71c` also passed
the extended suite and replay, including all 126 SQLite diagnostic
cases with zero ANSI field length exceptions. This was an existing
package with the same Unicode module. The later
[test.7 run](#linux-unicode-matrix-for-test7) covered the expanded
Unicode suite across all ten targets.

Reruns passed with pyodbc 5.2.0 (70 values and 81 with the converter),
Mono System.Data.Odbc (70) and Calc via pyodbc (68). The first direct
SDBC test failed while loading the private libraries. The
[alpha.6 client check](#direct-calc-sdbc-on-debian) resolved that gap.

## Unicode search checks for alpha.6

On Debian amd64, source `f93edb0` with bundled SQLite 3.55.0 and
the cis5 manager passed the six driver routes in C.UTF-8, ru_RU.utf8
and C. The separate C-locale ANSI literal check used
`CIS_ODBC_CHARSET=UTF-8`. All 109 original Contains filters passed in
all three modes, with the additional Vietnamese controls above. This
replayed decoded parameters outside Capture. Actual Capture rendering
and input still depend on the host and the client.

The 36 native module tests passed. CLI and ODBC checks passed all 19,965
Unicode 16 normalization vectors, including all five input columns in all
four forms. The tests checked German and Swedish ordering, French canonical
equivalence and Japanese BLOB keys with ICU 76.1. A separate module built
with `CIS_NO_ICU` reported the expected SQL error and retained normalization,
search and casing. The checks also covered named DSN precedence, blocked
writes, SQL limits, unchanged binary and NOCASE comparisons, persistent
index reuse and integrity after reopen. The [native Windows run](../tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha6-results)
passed all four forms and the same ICU probes on x64. ICU keys are
specific to the host and version. Keep them out of persistent indexes.

## Linux Unicode matrix for test.7

All ten local packages used clean source `8258f96`, bundled SQLite 3.55.0
and unixODBC 2.3.12-cis5. The driver and Unicode sources match Windows
alpha.6 (`f93edb0`). x86 ran on an amd64 host. ARM and RISC-V used
QEMU user mode. The Unicode tests used extracted packages.
The test.7 helper rejected cis5 during private installation. The
[separate test.8 deployment run](../packaging/LINUX.md#private-deployment-with-cis5)
verified the fix on all ten targets.

| Target | Debian glibc with ICU 76.1 | Alpine musl without ICU | Additional check |
| --- | --- | --- | --- |
| amd64 | Strict regression and Unicode passed | Express and Unicode passed | Same musl package with ICU 78.3 passed |
| i386 | Strict regression and Unicode passed | Express and Unicode passed | Both x86 glibc runs passed pyodbc 5.2.0 and 126 diagnostic cases with zero ANSI exceptions |
| arm64 | Express and Unicode passed on retry | Express and Unicode passed | isql BIGINT and CLI readback on both |
| armhf | Express and Unicode passed | Express and Unicode passed | isql BIGINT and CLI readback on both |
| riscv64 | Express and Unicode passed on retry | Express and Unicode passed | isql BIGINT and CLI readback on both |

Each target passed the separate ANSI SQL and path probe. All six routes
(direct W, manager W and manager A, each with StepAPI off and on) passed
70 samples, 33 comparisons and 12 canonical caseless pairs. The replay
covered 109 decoded Capture filters across 14 code pages in ordinary,
preview and NFC modes, plus Vietnamese controls. This tests SQL outside
Capture. It cannot certify rendering, input or schematic placement.

The CLI and all six routes passed all 19,965 Unicode 16 vectors, five
input columns and NFC, NFD, NFKC and NFKD. With ICU, the tests compare
ä with z in German and Swedish, check canonical equivalence in French
and require a BLOB for a Japanese key. A [separate follow-up](../tests/WINDOWS-ACCEPTANCE.md#follow-up-on-labels-and-system-icu)
tested one Japanese kana pair on amd64 with both ICU versions.
Without ICU the sort key returned the expected error and subsequent
queries still worked. The extra amd64 musl run used ICU 78.3 with full
locale data and unchanged driver and CLI hashes.

Two glibc express checks reached the 58-second limit under emulation.
Separate runs of the same packages passed in 37 seconds on arm64 and
55 seconds on riscv64 with the same limit. The longer corpus, replay
and normalization checks have separate runs on the eight express targets.

To run the same checks on a new build, set `package` to its absolute
directory. Use a clean checkout matching the build. Run inside the matching target environment
with its Python, C.UTF-8 and the required runtime libraries. The routine
profile includes all three Unicode suites on glibc amd64 and i386.
Those two targets also need pyodbc and the legacy test fixture, which
can be supplied with `--fixture` or generated by the regression.

~~~sh
set -e
commit=$(sed -n 's/^commit=//p' "$package/build-info.txt")
target=$(sed -n 's/^target=linux-//p' "$package/build-info.txt")
CIS_BUILD_VERSION=$(sed -n 's/^package=//p' "$package/build-info.txt")
test -n "$target" && test -n "$CIS_BUILD_VERSION"
test -n "$commit"
export LC_ALL=C.UTF-8 CIS_BUILD_VERSION
(cd "$package" && sha256sum --check --quiet SHA256SUMS)
bash cis-fork/packaging/ci-linux.sh --check routine "$target" "$package" "$commit"
case "$target" in
    amd64|i386) ;;
    *)
        python3 -B cis-fork/tests/test_international.py --linux "$package"
        python3 -B cis-fork/tests/test_capture_search.py --linux "$package"
        LD_LIBRARY_PATH="$package${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
            python3 -B cis-fork/tests/test_normalization.py \
            --library "$package/sqlite3odbc-cis-$CIS_BUILD_VERSION.so" \
            --cli "$package/sqlite3"
        ;;
esac
~~~

## Direct Calc SDBC on Debian

LibreOffice Calc 26.8.3.1 on Debian amd64 passed the 68 non-NUL samples
with driver source `f93edb0`, bundled SQLite and the cis5 manager. The
runner checks the libraries loaded in the office process. On this host
both libraries under the home directory failed executable mapping with
EACCES. The successful runs used verified copies in a fresh temporary
subdirectory of /usr/lib, an ordinary user, a private profile and
LC_ALL=C.UTF-8. All temporary copies were removed. Use a package path
that the office process can load. Leave system libraries and policy intact.

Two settings govern different parts of this path.

* For bound values pass the UNO property `CharSet=UTF-8` to
  `getConnectionWithInfo` on the SDBC ODBC connection. Use a prepared
  statement and `setString`. With the default connection, reads passed
  but a one-row update of `電子部品 Ω Ґґ 🔌` delivered 11 bytes to the
  driver as `SQL_C_CHAR`, already reduced to `???? ? ?? ?`. With the
  property it delivered the correct 25 UTF-8 bytes. The test compares
  `hex(value)` through SDBC and verifies the entire database independently
  after closing the connection. No manager override was needed here.
* For an application that sends UTF-8 SQL text through ANSI calls,
  the [bundled manager](../packaging/LINUX.md#character-sets-pooling-and-file-dsns)
  also needs to interpret that text as UTF-8. In the separate Calc
  diagnostic the same text in a SQL literal raised
  `Invalid text for application encoding` with just the SDBC property.
  Setting `CIS_ODBC_CHARSET=UTF-8` **only for the new test process**
  as well preserved the literal and the bound parameter. The explicit
  byte binding with a TEXT cast, shorter text, ASCII control and text
  with a suffix also matched the independent SQLite reads. Keep the
  override local to a client known to send UTF-8.

The regular `--client calc` command above tests the prepared statement.
The literal check used a separate synthetic update and compared both
readbacks with `E99BBBE5AD90E983A8E5938120CEA920D290D29120F09F948C`.
A successful row count alone missed the original substitution.

## 0.12.0 development checks

| Build and environment | Observations |
| --- | --- |
| [Windows x64 alpha.6](../tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha6-results), source `f93edb0` | All six routes passed the 70 values, 33 pairs and 12 canonical caseless checks. The CLI and driver passed four-form normalization. System ICU was available. |
| [Windows dialogs on alpha.6](../tests/WINDOWS-ACCEPTANCE.md#native-windows-ui-results-on-alpha6) | English at 125% and Korean at 150% passed 24 transitions each. Automatic fell back to English for Korean. The [follow-up](../tests/WINDOWS-ACCEPTANCE.md#native-windows-labels-and-icu-on-alpha6) verified the labels and images at 150% and four ICU comparisons on x86 and x64 with system ICU 68.2.0.10. |
| [Linux 0.12.0-test.7](#linux-unicode-matrix-for-test7), source `8258f96`, bundled unixODBC cis5 | Ten packages passed six routes with 70 samples, 33 comparison pairs and 12 canonical caseless pairs per route. All passed the 109-filter replay and four-form normalization suite. |
| Linux 0.12.0-test.6, driver source `3f1a71c`, bundled unixODBC cis5 | amd64, i386, arm64, armhf and riscv64 passed with glibc and musl. ARM and RISC-V ran under user-mode emulation. All ten passed six paths with 70 samples and 26 comparison pairs each. |
| Linux glibc amd64 and i386 | Package regressions passed, including 126 diagnostic cases. The W checks now include SQLNativeSqlW, statement descriptors, column attributes, SQLFetchScroll, primary and foreign keys and index names. |
| Debian amd64 clients | pyodbc 5.2.0 and Mono System.Data.Odbc passed 70 samples. The pyodbc converter passed 81 including long reads. Calc via pyodbc passed 68 values without embedded NUL. Direct [Calc SDBC](#direct-calc-sdbc-on-debian) passed 68 with explicit UTF-8 and verified private libraries. |
| [Excel 16.0 x64, Windows alpha.6](../tests/WINDOWS-ACCEPTANCE.md#desktop-excel-import-on-alpha6) | All three QueryTables preserved 67 keys and descriptions and returned the expected LIKE flags. Native cell checks and independent SQLite verification passed. The automation timed out during shutdown. |
| KiCad 10.0.9 on Debian amd64 | The database symbol chooser loaded the demo with the bundled manager and driver. INT-ja and INT-kk showed the descriptions and resistor footprint. The saved schematic preserved INT-supplementary exactly even where preview glyphs were missing. |
| Windows 0.12.0-alpha.1, `308a535`, Wine 10.0 | x86 and x64 passed the C probes directly, through the manager and after installation. Each path exercised StepAPI 0 and 1 with legacy and strict conversion on CP1250–1258, 874, 932, 936, 949, 950 and OEM 437. ARM64 package inspection only. |
| [Windows 0.12.0-alpha.4 on ACP 1251](../tests/WINDOWS-ACCEPTANCE.md#native-windows-alpha4-cp1251-results) | Native x64 passed 38 stages and six catalogue routes with 70 samples and 26 pairs each. The x86/x64 probes passed 120 conversion checks. The operator verified shared language switching in the two Windows tools. |

The expanded suite passed all six routes on Debian amd64 with glibc,
C.UTF-8 and the same test.6 package. Its 33 pairs add Devanagari and
Bengali nukta forms, distinct join controls in a Devanagari cluster,
Persian and Arabic yeh and three Vietnamese controls from the CP1258
investigation. The 31 native Unicode tests passed. Keep historical results tied to each kit and run.

The separate x64 Python test passed both direct W paths in Wine. The
[Wine 10.0 ODBC proxy](https://github.com/wine-mirror/wine/blob/wine-10.0/dlls/odbc32/proxyodbc.c#L6908-L6917)
forwards the schema length as the table length in SQLPrimaryKeysW.
With a NULL schema and length zero this produced HY000. An isolated
control with an empty SQL_NTS schema passed both manager W paths, then
hit an unimplemented SQLConnectA in Wine. Keep the original arguments
and A entry points in native Windows acceptance. [Native Windows alpha.1 acceptance](../tests/WINDOWS-ACCEPTANCE.md#international-catalogues-on-0120-alpha1)
passed the original six paths on build 22622, including SQLPrimaryKeysW and SQLConnectA.
