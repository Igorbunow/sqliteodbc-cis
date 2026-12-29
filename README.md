# SQLite ODBC CIS compatibility fork

**Unofficial fork of Christian Werner's SQLite ODBC Driver, based on 0.99991.**
Original project: <http://www.ch-werner.de/sqliteodbc/>.
Original authors retain their copyright. The upstream license is reproduced verbatim in `LICENSE` at the repository root and `license.terms` in binary distributions. This project is independent of Christian Werner and Cadence; neither endorses it.

## [Stable release 0.11.0](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.11.0)

Use [named file profiles](cis-fork/packaging/LINUX.md#multi-file-profiles-in-0110-alpha1)
to join SQLite libraries, set read-only or read-write access per file
and expose typed views to CAD clients. The separate Access switch
controls table and column grants. Both features default off.
The [snapshot utility](cis-fork/tools/snapshot/README.md) copies whole
databases, including data hidden by Access. Protect the copies with OS
permissions.

| Download | Use |
| --- | --- |
| [Windows installer (x86, x64 and ARM64)](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-windows-0.11.0.exe) | Match the driver to the application. On Windows 11 ARM64 choose ARM64 or x64, with optional x86. |
| [Windows ZIP](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-windows-0.11.0.zip) | The same installer, all three DLLs, SQLite CLI, cis-snapshot, DBC tools, documentation and build logs. |
| Linux amd64 · [glibc](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-amd64-0.11.0.tar.gz) · [musl](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-amd64-musl-0.11.0.tar.gz) | x86-64. |
| Linux i386 · [glibc](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-i386-0.11.0.tar.gz) · [musl](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-i386-musl-0.11.0.tar.gz) | 32-bit x86. |
| Linux arm64 · [glibc](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-arm64-0.11.0.tar.gz) · [musl](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-arm64-musl-0.11.0.tar.gz) | ARM64. |
| Linux armhf · [glibc](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-armhf-0.11.0.tar.gz) · [musl](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-armhf-musl-0.11.0.tar.gz) | Experimental ARMv7 hard float. |
| Linux riscv64 · [glibc](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-riscv64-0.11.0.tar.gz) · [musl](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-riscv64-musl-0.11.0.tar.gz) | Experimental RV64GC LP64D. |
| [SHA-256 checksums](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/SHA256SUMS) · [Build information](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/build-info.txt) | Verify downloads and identify the source revision. |

**Multilingual data.** Prefer wide ODBC calls and bind text as SQL_C_WCHAR.
The [0.12.0 development checks](cis-fork/unicode/INTERNATIONAL.md#0120-development-checks)
cover local test builds. Linux test.7 includes unixODBC 2.3.12-cis5 for UTF-16 calls,
[legacy client encodings, DSN selection, pooling and file DSNs](cis-fork/packaging/LINUX.md#character-sets-pooling-and-file-dsns).
Older managers can corrupt supplementary characters in ANSI SQL even
in a UTF-8 locale. The [international guide](cis-fork/unicode/INTERNATIONAL.md)
includes [a demo database generator](cis-fork/unicode/INTERNATIONAL.md#reproduction)
and tested client settings. For the Windows development build see
[interface languages and Automatic](cis-fork/README.md#windows-interface-language).
For Capture CIS 25.1, start with the [Windows language and font guide](cis-fork/CAPTURE-LOCALES.md).
It covers 14 code pages, the [Japanese grid setup](cis-fork/README.md#japanese-text-in-cis-explorer)
and reversible font trials for Japanese, Hebrew, Arabic and Thai on a test machine.
[Run one Capture catalog test](cis-fork/tests/CAPTURE-TESTS.md) or review
[which languages were tested at each level](cis-fork/unicode/INTERNATIONAL.md#language-index).
[Share a compatibility result](CONTRIBUTING.md) for a working or failing client.

**Windows.** Close ODBC clients and uninstall the previous CIS version
before upgrading. One [combined installer](cis-fork/README.md#combined-windows-installer)
manages all three architectures. The Windows programs use a self-signed
test certificate with verified RFC 3161 timestamps. Windows may report
an unknown publisher. The x86 checks used 32-bit clients on 64-bit Windows.

**Linux.** Start with the [private installation guide](cis-fork/packaging/LINUX.md).
Use a UTF-8 locale for UTF-8 text through ANSI calls. Choose the libc of the client process.
Use `cis-odbc` for the bundled manager. ARMv7 and RV64GC were tested
under QEMU. On ARMv7 see the [pyodbc requirement](cis-fork/README.md#armv7-pyodbc-client).
The system manager retains the
[documented ANSI diagnostic exception](cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision).

The driver and CLI bundle SQLite 3.55.0 with FTS3, FTS4, FTS5, STAT4,
DBSTAT, percentile functions and R-Tree. For spatial databases use an
ordinary connection, including ReadOnly=1 for browsing. Experimental
UnicodeSearch blocks R-Tree initialization.

The [released Windows package](cis-fork/tests/WINDOWS-ACCEPTANCE.md#github-release-v0110)
passed the upgrade from RC1, eight x86/x64 client cases, all 38 x64 stages,
Capture CIS 25.1 and Altium Designer 22.9.1 DbLib browsing. See the
[configuration guide](cis-fork/README.md#start-here),
[ODBC coverage and limitations](cis-fork/ODBC_API.md#remaining-work)
and [development roadmap](cis-fork/ROADMAP.md).

**Applications that need rollback should leave NoTXN disabled (default).**
On 0.2.0 with NoTXN enabled, the driver can report a successful rollback
after committing an insert. Starting with [0.3.0-alpha.1](cis-fork/ODBC_API.md#transactions-first),
the driver rejects requests for manual commit when NoTXN is enabled.

On 0.11.0 [Capture CIS 25.1](cis-fork/tests/WINDOWS-ACCEPTANCE.md#live-applications-v0110)
passed a database switch, creation of a temporary part with a BIGINT and
Cyrillic text, and six read-only Unicode searches. Review the
[dedicated DSN settings](cis-fork/README.md#capture-cis-251-on-windows-x64)
before enabling write compatibility. For a BIGINT compatibility issue,
choose [DSN-wide text metadata or a field-specific DBC copy](cis-fork/README.md#bigint-options-for-capture).
To preserve large BIGINT identifiers
in the parts list and **Derive New Database Part**, use the
[tested combination](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#derive-with-matching-text-metadata)
of a VARCHAR(20) field in the DBC and **BIGINT as text** on the dedicated DSN.

The [Altium Designer DbLib preset](cis-fork/README.md#altium-designer-dblib-on-windows-x64)
uses native BIGINT. With Altium Designer 22.9.1 and MSDASQL the tested
Table Browser allowed browsing but offered no component editing commands.
Use a separate database client for changes.

## Why this fork exists

OrCAD Capture CIS uses SQLColumnsW with SQLBindCol(SQL_C_CHAR) for metadata. With OEMCP=0, upstream returns UTF-8 bytes for this buffer; an ANSI CP1251 client reads mojibake. With OEMCP=1 on the measured system (ACP=1251, OEMCP=866, Russian thread locale, ANSI file APIs), the same upstream path produces the correct CP1251 bytes. The SQLite database remains UTF-8. `NoWCHAR=0` worked for metadata; no SQL type remapping is necessary.

## Experimental Unicode comparison

The Windows x64 CIS build registers `CIS_NOCASE_U16_0` on each ODBC database connection. It uses Unicode 16.0.0 default full case folding, independent of the Windows locale. The original `BINARY`, `NOCASE`, `LIKE`, `LOWER` and `UPPER` are not replaced by default. Example:

```sql
SELECT 'Резистор' = 'резистор' COLLATE CIS_NOCASE_U16_0;
-- 1
SELECT 'ЁЖ' = 'ёж' COLLATE CIS_NOCASE_U16_0;
-- 1
```

The collation orders folded code points. Starting in 0.12.0-alpha.6,
[Unicode query options](cis-fork/unicode/README.md#search-and-sorting-options-in-0120-alpha6)
include opt-in NFC for ordinary LIKE in read-only search, NFKC and NFKD,
Turkish, Azerbaijani and Lithuanian casing and linguistic ORDER BY keys
on systems with ICU.

For pattern matching use the explicit function `cis_like_u16_0(pattern, value[, escape])`, e.g. `SELECT cis_like_u16_0('%ёж%', 'Резистор ЁЖ');` (returns 1). The ordinary `LIKE` operator is unchanged by default. `%` matches zero or more original Unicode scalars; `_` matches one. Literal runs use full folding, without splitting a source scalar at a wildcard boundary. See the Unicode README for limits and precise semantics. The explicit functions `cis_casefold_u16_0(text)`, `cis_lower_u16_0(text)` and `cis_upper_u16_0(text)` perform full locale-independent Unicode 16.0 case conversion. They preserve embedded NUL, return NULL for NULL and reject malformed UTF-8. One-argument lowercase includes contextual Greek final sigma and uses language-independent rules. The standard built-ins remain unchanged by default. The bundled SQLite CLI now registers the same collation and explicit functions for every database connection, without loading an external extension. Do not persist custom indexes or schema declarations in a shared production database until all writing clients support the same versioned collation. Explicit query use on test copies is recommended. The Unicode data license is distributed as `UNICODE-LICENSE.txt`. See `cis-fork/unicode/README.md` in the source tree for provenance and test commands.

### DSN Unicode search preview (alpha.5)

Enable **Compatibility → Unicode search (read-only)** in the Windows DSN dialog (`UnicodeSearch=1` in the DSN registry key). It is off by default and applies only to named DSNs. The DSN value is read again at each connection; a connection-string `UnicodeSearch` value does not override it. Reconnect after changing this option. This mode substitutes Unicode LIKE, LOWER and UPPER for direct SQL queries, without overriding NOCASE or BINARY. Explicit versioned functions remain available in both modes; CLI behavior is unchanged.

**For testing only, on an isolated copy of a database.** The driver opens the main database read-only, rejects nonempty LoadExt, AttachAs and JournalMode, and blocks writes, DDL (including temporary tables), ATTACH and mutable PRAGMAs. A conservative scan of stored schema SQL rejects any occurrence of `like`, `lower` or `upper` (including unrelated names/comments). Do not use a database whose schema other processes can change while this mode is active. This is not a general ODBC read-only security feature or an automatic migration of expression indexes. Clients that need temporary tables or writes can fail in preview mode. Test database still checks only database readability, not preview compatibility. The regular read/write path is unchanged; disable the option and reconnect to restore upstream behavior. See `cis-fork/unicode/README.md` for details and focused tests.

## Windows configuration

The **Compatibility** group includes ForceOEMCP, UnicodeSearch and the Windows CatalogMode selector: Standard (no catalog), Main catalog, or Auto (legacy Excel/MS Query detection). Newly created DSNs default to Standard; missing CatalogMode on old DSNs retains Auto. Explicit CatalogMode in a connection string overrides the stored selection for that connection. The full application compatibility policy and acceptance steps are in the source tree at `cis-fork/COMPATIBILITY.md`.

1. Install the CIS driver for your application architecture. Keep the original Werner driver if you use it.
2. On 64-bit Windows, open `%SystemRoot%\System32\odbcad32.exe` for x64 clients or `%SystemRoot%\SysWOW64\odbcad32.exe` for x86 clients. Create a **new, unique User DSN** using `SQLite3 ODBC Driver (CIS fork)`. For testing choose `TEST_CIS_FORK` and a copy of your database. Do not give a user and system DSN the same name.
3. On **General**, browse to an existing test database. Select **Do not create database** and **Open read-only** for a browsing test. Use **Test database** to check readability.
4. On **Compatibility**, select the preset for the client. Review its preview and choose **Yes**. Use Standard Unicode for Unicode applications or Legacy ANSI for applications using the Windows ANSI code page. Choose OrCAD CIS only on a dedicated DSN after reviewing the write policy. Altium Designer (DbLib) uses native BIGINT.
5. Save with **OK**, reopen the DSN and check the individual values. **Custom** is expected on reopening. Restart the client to establish a new connection. For a Capture test, select a DBC matching that DSN and check actual rows.

The `ForceOEMCP` flag is a registered DSN policy, not a connection-string option. With the flag set to 1, the driver enables existing OEMCP conversion even when an incoming connection string says OEMCP=0. The effective OEMCP value is used in the returned connection string. With the flag absent or zero, existing upstream precedence is retained. SQLConnect and SQLDriverConnect paths are covered; the regular connection prompt remains unchanged. This does not force CP1251 on non-Russian systems, change Unicode SQL types, or modify SQLite storage. The upstream conversion still uses its original Windows code-page selection logic. Characters outside the chosen ANSI code page may be lost; use WCHAR clients for full Unicode.

Alpha.16 adds General, Compatibility, Advanced and Diagnostics tabs.
Hover over a setting or focus it and press F1 for help. Use the arrow keys
on the tab strip to change pages. Default sets the lock timeout to 100000 ms.
The Diagnostics page shows the driver bitness and Windows ANSI and OEM code
pages of the configuration process. A client's thread code page may differ.
Description uses the existing `Description` profile key. The
interactive connection prompt applies connection options and leaves the
registered DSN alone. See [alpha.14 acceptance](https://github.com/Igorbunow/sqliteodbc-cis/blob/experimental/unicode-search/cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha14-dsn-dialog).

### Alpha.15 trace file and diagnostics

In **Configure → Diagnostics**, choose a dedicated local log file or enter
its path. **Check** opens it for append and can create an empty file even
if you later cancel. **OK** saves the path for future connections. Clear
the field and save to disable tracing. Reconnect after changing settings.
An absent or empty path disables tracing by default.

Windows SQLConnect and SQLDriverConnect use the registered DSN Tracefile
setting, including manually configured paths. Connection strings cannot
override it. An inaccessible file leaves the connection usable without
tracing. Trace logs may include SQL, paths and private data. Keep them local
and delete them when finished. **Copy diagnostics** copies only the build,
SQLite version and pending trace setting. It does not test file access.

### Test database and runtime version

The DSN configuration dialog displays the actual SQLite runtime version reported by `sqlite3_libversion()`. Click **Test database** before saving to open the filename currently shown in the dialog in read-only mode and read the SQLite schema. A missing or invalid database, inaccessible schema or locked database is reported as a SQLite error. The probe does not save the DSN, create the database, execute writes, or load extensions/attach databases. It accepts ordinary file paths (including environment-variable expansion); SQLite URI filenames and `:memory:` are not supported by this probe. SQLite itself may access or create WAL shared-memory sidecars where permitted. Use a test copy if filesystem immutability is required. This is a basic database-access check, not a full ODBC, DSN persistence, encoding, write-permission or extension test. The probe does not apply the DSN lock timeout; it reports a busy database immediately.

## Manual registry configuration (including unmodified upstream)

Close all applications using the DSN. For a **User DSN**, run the following in PowerShell under the account that uses it. Replace `TEST_CIS_FORK` with the exact DSN name (for upstream, use the actual existing DSN):

```powershell
$key = 'HKCU:\SOFTWARE\ODBC\ODBC.INI\TEST_CIS_FORK'
if (-not (Test-Path $key)) { throw 'DSN not found' }
New-ItemProperty -Path $key -Name OEMCP -Value '1' -PropertyType String -Force | Out-Null
Get-ItemProperty -Path $key | Format-List Driver,Database,OEMCP,NoWCHAR
```

Only for the fork, optionally add:

```powershell
New-ItemProperty -Path $key -Name ForceOEMCP -Value '1' -PropertyType String -Force | Out-Null
Get-ItemPropertyValue -Path $key -Name ForceOEMCP
```

For a 64-bit System DSN use the corresponding HKLM path in a 64-bit elevated PowerShell. `ForceOEMCP` is not recognized by upstream. To restore upstream precedence in the fork, set `ForceOEMCP` to `0` (or remove that value). Do not set the Windows console code page or change SQLite storage. Existing DBC files may retain stale connection attributes: create a fresh DBC when testing.

## Build on Debian 13

See [combined Windows builds](cis-fork/README.md#combined-windows-installer)
and [Linux amd64 builds](cis-fork/README.md#linux-amd64-test-build) for
the two release layouts.

### Windows x64 cross-build

The root layout retains the upstream `sqliteodbc-0.99991/` directory. The `cis-fork/` directory contains our build and test files. From the root:

```bash
sudo apt install build-essential mingw-w64 nsis python3
bash build-win64.sh
```

Output: `dist/cis-win64-<version>/` (version in `cis-fork/VERSION`), with the Unicode driver DLL (`sqlite3odbc-cis.dll`), SQLite CLI with statically registered CIS Unicode support, NSIS installer/uninstaller, license, upstream and fork documentation, build log, PE information and checksums. This is a complete **standalone core x64 driver installer**, not an identical rebuild of all optional upstream extension modules, SQLite2, legacy non-WCHAR binaries or x86 installers. Those are deliberately out of the first CIS release candidate. Original scripts remain in the upstream directory for future work. The installer uses separate registration and installation paths, does not call upstream installation utilities and preserves existing databases and DSNs. Close clients and preserve DSNs during a [scripted upgrade](cis-fork/README.md#updating-the-windows-acceptance-station). For permanent removal, retire unused DSNs referencing the fork in each relevant user/system scope. Never use the upstream rundll32 installer entry points with this package.

The root `build-win64.sh` delegates to the tracked packaging script. An optional output directory can be supplied (it must be empty), e.g. `bash build-win64.sh dist/cis-win64-local-clean`. Use `JOBS=4` or `MINGW_PREFIX` to override build settings. No warnings are globally suppressed; a warning in the build log makes the script return nonzero. The MinGW driver uses matching 64-bit stdio formats. Build inputs are pinned; bit-for-bit identical binaries are not yet established. Installer is unsigned.

### SQLite source selection

By default, `./build-win64.sh` builds offline from the four unmodified, tracked SQLite amalgamation files in `third_party/sqlite/` (SQLite 3.55.0). It verifies every file against `cis-fork/packaging/sqlite-source.json` before compilation, checks the header version and uses the same source for DLL and CLI. A missing or modified file is an error, not a reason to download. The system SQLite development package is not used by this cross-build.

To explicitly test the official archive instead (install `curl` first if needed):

```bash
SQLITE_SOURCE=download ./build-win64.sh dist/rc2-download-test
```

This mode verifies the pinned archive SHA3-256, sqlite3.c SHA3-256 and all four file SHA256 hashes. It uses `SQLITE_CACHE_DIR` or `${XDG_CACHE_HOME:-$HOME/.cache}/sqliteodbc`, and caches only a fully verified download. A corrupt cache is rejected; remove only the named corrupt archive and retry. It does not modify tracked sources. Both modes use the same version pin and compilation flags.

For maintainers: `python3 cis-fork/packaging/prepare-sqlite.py import` imports the pinned archive from cache (or downloads it explicitly if missing). `--archive /path/to/verified.zip` imports an existing local archive without network access. For an update, use a separate branch, review upstream release notes and checksums, update the manifest with all four hashes and official archive/source hashes, then test the download mode. Import with `--replace` only after review, update version references in documentation/tests as appropriate, and commit the manifest and four source files together. No auto-update or fallback occurs. See [SQLite release notes](https://www.sqlite.org/releaselog/3_55_0.html) and [official downloads](https://www.sqlite.org/download.html). SQLite 3.54.0 and later no longer support Windows versions before Vista.

The default `SQLITE_PROFILE=current` follows the latest reviewed pin.
The optional `windows-xp` source profile pins SQLite 3.53.4 in a separate
directory. It does not provide an XP-compatible Windows installer.
See [source profiles, build commands and OS limits](cis-fork/README.md#sqlite-source-profiles).

## GitHub Actions builds

The [packaging workflow](.github/workflows/build-win64.yml) builds Windows
x86, x64 and ARM64 and five Linux glibc/musl pairs. See the
[test policy](cis-fork/README.md#test-selection) for coverage.
Pull requests and pushes to `master` and `release/**` produce test
artifacts. Their filenames, driver dialogs, Windows DisplayVersion
and Linux library name include the run ID and attempt. The optional
download test compares all four upstream SQLite files with the bundled
copies. Builds use the verified bundled engine.

A release requires manual dispatch on a matching signed version tag.
Use `./publ.sh --release --draft` only after reviewing the source commit.
The workflow signs all three Windows payloads with the test certificate,
rebuilds the installer from them and signs it. Check the timestamp
status in `build-info.txt`. Windows may report an unknown publisher.
A missing test signature stops release packaging. Pull requests receive
no signing material.

| File | Contents |
| --- | --- |
| `sqliteodbc-cis-windows-<version>.exe` | One [installer](cis-fork/README.md#combined-windows-installer) for x86, x64 and ARM64. |
| `sqliteodbc-cis-windows-<version>.zip` | The identical installer, three driver DLLs, three sets of SQLite CLI, cis-snapshot and DBC tools, licenses, documentation, build logs and internal checksums. |
| `sqliteodbc-cis-linux-<cpu>-<version>.tar.gz` | Five glibc archives. Each has the driver, CLI, cis-snapshot, deployment helper, profile, patched unixODBC manager, launcher, manager sources, licenses and checksums. |
| `sqliteodbc-cis-linux-<cpu>-musl-<version>.tar.gz` | Five musl archives for the same CPUs. Use the [target table](cis-fork/packaging/LINUX.md). |
| `build-info.txt` | Commit, run, engine version and Windows signing status. |
| `SHA256SUMS` | SHA-256 of the other 13 files. |

All Linux builds must pass with the bundled manager without
exceptions. Only the system manager has a documented ANSI diagnostic
limitation. GitHub attestations cover all 14 files. `./publ.sh --release --download
v0.11.0` verifies the draft against the tag, commit and workflow. Keep the
download and its adjacent `.publ` receipt intact. Use `--verify v0.11.0
--from DIR` to compare the tested copy with a fresh download. Extract
archives outside that directory. Check the actual Windows installation,
Capture CIS and Altium and verify Linux deployment before publishing.
See `./publ.sh --help` for the separate publication step.

## Acceptance tests

Use the [Windows acceptance guide](cis-fork/tests/WINDOWS-ACCEPTANCE.md#github-release-v0110)
with the matching test kit. The upgrade check from 0.11.0 RC1 uses
[`transition_windows.py`](cis-fork/tests/transition_windows.py) with `--draft11` and
the SHA-256 of the test manifest. It verifies both packages, runs both
wizards when required and exercises x86 and x64 clients. The x64 tests
run the combined regression against the installed driver.

Use [`--installed`](cis-fork/tests/WINDOWS-ACCEPTANCE.md#full-automated-windows-x64-regression)
for the older matrix on a trusted installed DLL. Live Capture, Altium
browsing and installer recovery require separate runs.

### Historical encoding and type probes

For alpha.13, see the focused default C-type harness and Windows acceptance steps in `cis-fork/tests/DEFAULT-CTYPE-ACCEPTANCE.md`. Alpha.12 NOSCAN acceptance is recorded in `cis-fork/tests/NOSCAN-ACCEPTANCE.md`. Alpha.11 SQLNativeSql acceptance is recorded in `cis-fork/tests/SQLNATIVESQL-ACCEPTANCE.md`; alpha.10 diagnostic results are recorded in `cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md`.

For the warning-clean build, run `py -X utf8 odbc_raw_probe.py --dsn TEST_CIS_FORK --bigint-only --expect-sqlite-version 3.55.0` after installation. The version assertion runs `SELECT sqlite_version()` through ODBC, independently of the bundled CLI; also run `sqlite3.exe -version` from the installed directory. This checks signed 64-bit min/max, unsigned 64-bit max, both fetch APIs and the ANSI driver-name metadata in one disposable database connection. It does not exercise bulk updates or SQL_C_DEFAULT.

On Windows x64, install side by side and use an ASCII-named test DSN. With 64-bit Python, run in a directory with an ASCII path. The probe uses a disposable database and explicitly tests OEMCP=0/1, NoWCHAR=0/1, A/W interfaces, SQLGetData/SQLBindCol; it asserts CHAR/WCHAR bytes and logs DEFAULT for observation.

0. In the DSN dialog verify `SQLite runtime: 3.55.0` and that `CIS build version` matches the installer version (including any test suffix). Test a valid existing database, a missing filename (verify no database is created), and a non-SQLite file. Change the filename without saving, test it, then cancel and verify the registered DSN is unchanged.
1. In GUI enable OEMCP, disable Force OEMCP. Reopen dialog and inspect registry values (REG_SZ). Run `py -X utf8 odbc_raw_probe.py --dsn TEST_CIS_FORK --expect-force 0 --expect-sqlite-version 3.55.0` from a directory containing the test script. For explicit OEMCP=0 CHAR must remain UTF-8; explicit OEMCP=1 CHAR must be CP1251 on the measured locale; WCHAR stays UTF-16LE.
2. Set Force OEMCP=1 and optionally OEMCP=0. Reopen dialog, inspect registry, run the same test with `--expect-force 1 --expect-sqlite-version 3.55.0`. Explicit OEMCP=0 and 1 must both return CP1251 for CHAR. WCHAR and SQL type selection must remain unchanged. Disable Force again and rerun step 1.
3. Test the Capture CIS 25.1 integration on a copy: Cyrillic names, values, save/reopen DBC, exact Cyrillic search and filtering, transfer of properties to a schematic. Do not use a production database for the first test. Check standard Werner still works alongside the fork. Check uninstallation removes only the fork registration and files.
4. For SQLConnect(A/W), confirm the same registered DSN policy using a client that uses SQLConnect rather than SQLDriverConnect. The release acceptance suite now covers this path; see `cis-fork/tests/WINDOWS-ACCEPTANCE.md` in the repository.

Known limitations: the upstream GUI persistence root cause was not established; the patch adds checked writes but cannot guarantee that a stale DBC is refreshed. SQL_C_DEFAULT now follows the reported SQL type and fixed-width transfers; applications that depended on the former BIGINT-as-text or WCHAR-as-CHAR behavior must use an explicit C type. Unsigned SQLite INTEGER writes above INT64_MAX are rejected rather than wrapped. Other existing conversion limitations are not comprehensively audited in this step. For Unicode matching, see [explicit comparison functions](#experimental-unicode-comparison) and the read-only search preview. Never publish logs containing real paths, database records or connection strings.

## Licensing and attribution

The original project is Christian Werner's SQLite ODBC Driver (<http://www.ch-werner.de/sqliteodbc/>). Keep all copyright notices, `license.terms`, upstream version and source history. Fork-specific version: see `cis-fork/VERSION`; upstream driver version remains `0.99991` for compatibility. The name is descriptive, not an official Cadence product. New code and documentation are distributed under the upstream terms; SQLite is public domain. No proprietary Devart or Cadence code is included.
