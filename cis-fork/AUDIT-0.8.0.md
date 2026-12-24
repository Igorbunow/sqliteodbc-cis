# SQLite ODBC CIS 0.8.0 audit

Reviewed on 2026-12-24. The [published release](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.8.0)
uses signed tag `v0.8.0` at `f49f79a` with bundled SQLite 3.55.0.
Through `657bf07` the changes after the tag affect tests, documentation
and publication tooling. The engine sources and packaging inputs match
the tag. The original 0.2.0-alpha.303 review matches the digest in the
[0.7.0 review](AUDIT-0.7.0.md). The [0.9 plan](ROADMAP.md#09-unicode-and-linux-arm64)
keeps the corrections and platform work separate.

## Original priorities

| Area | Status at 0.8.0 | Remaining boundary |
| --- | --- | --- |
| Extended errors and syntax position | Six distinct constraints and the UTF-8 byte offset passed direct and wide diagnostics. | The primary code stays in NativeError. Keep the [manager A exception](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision) explicit. |
| Affected rows | SQLite uses 64-bit counts with checked conversion to SQLLEN. | A four-byte SQLLEN cannot carry every total. Retain the unknown count −1. |
| Partial and expression indexes | [Index metadata](ODBC_API.md#index-metadata-and-generated-updates--alpha351) includes filters and expressions. | Partial uniqueness cannot identify all rows for generated updates. |
| Shared engines and search | FTS3/4/5, DBSTAT, Percentile, R-Tree and STAT4 are enabled in the [shared settings](packaging/sqlite-features.rsp). | Preserve the 3.46.1 fixture. R-Tree needs an ordinary connection. No automatic migration or ANALYZE. |
| Virtual and shadow metadata | Both application pickers showed seven tables and hid all 19 shadow tables. | Exact shadow metadata still requires explicit opt-in. |
| Performance and engine settings | Optional QueryMetrics CSV and eight engine controls shipped. | Preserve defaults and separate TraceFile from metrics. |
| Incremental BLOB I/O | Eligible rowid reads and known-length writes use SQLite handles. | Opt-in with buffered fallback. Keep cancellation, rollback and retry. |
| Unicode | Explicit NFC/NFD and named read-only UnicodeSearch profiles work on Linux and Windows. | Case conversion can reject an exact fit. See below. |
| ODBC versions | Windows x64 reports 03.80. The diagnostic groups cover modes 2, 3 and 380. | Check individual client contracts. The version number alone cannot establish every 3.5 client workflow. |

## Release evidence and new checks

The [Windows report](tests/WINDOWS-ACCEPTANCE.md#github-release-v080)
records native x86 and x64 processes on 64-bit Windows, one installer,
eight client cases, two converters, 38 x64 stages and 444 database
checks. Capture CIS 25.1 and Altium Designer 22.9.1 used x64.
[Live results](tests/WINDOWS-ACCEPTANCE.md#live-application-results)
include the limits of the display evidence. Existing-row Capture edits,
Altium UI writes, a second Windows manager, native 32-bit Windows and
XP remain separate. Keep the [descriptor and diagnostic precautions](ROADMAP.md#existing-windows-issues).

The release ran 15 Linux amd64 suites per manager on unixODBC 2.3.11,
2.3.12 and 2.3.14 in compatibility mode. For this review, the downloaded
amd64 archive matched SHA-256
`fd3478a9af83df186da56dcec051af0684e468c67006bab81321b37991d33cda`.
A fresh relocation on Debian 13 amd64 with unixODBC 2.3.12 and C.UTF-8
passed ELF checks, 86 exports, 48 matching engine options, the function
comparison, ANSI and wide DSNs, commit, rollback, read-only and preview
checks. The [0.7 Linux profile gap](AUDIT-0.7.0.md#linux-profile-differences)
is closed. CLI-only modules and collations retain their documented scope.

A fresh strict diagnostic run failed in six manager A groups with seven
fields each. All 84 direct W and manager W cases passed. The explicit
compatibility run covered all 126 cases with exactly 42 paired exceptions.
All 36 databases passed integrity and foreign key checks. Reproduce at
`657bf07` with the verified archive extracted into a private directory.
The strict command is expected to return nonzero on this manager.

~~~bash
export LC_ALL=C.UTF-8
pkg=/path/to/sqliteodbc-cis-linux-amd64-0.8.0
driver="$pkg/sqlite3odbc-cis-0.8.0.so"
python3 -B cis-fork/tests/test_linux_package.py "$pkg" --commit "$(git rev-parse 'v0.8.0^{commit}')"
python3 -B cis-fork/tests/test_sqlite_errors.py --library "$driver" --unixodbc
python3 -B cis-fork/tests/test_sqlite_errors.py --library "$driver" --unixodbc --allow-unixodbc-ansi-field
python3 -B cis-fork/tests/test_portable_driver.py win32 native i386 arm aarch64 riscv64
~~~

## Exact UTF-8 length

On the released Linux driver set MaxValueLength=128. In its CLI use
`.limit length 128`. Use an ASCII prefix and a short result alias.
Change the function and suffix to test each boundary.

~~~sql
SELECT octet_length(cis_lower_u16_0(hex(zeroblob(63)) || 'AA')) AS n;
SELECT octet_length(cis_lower_u16_0(hex(zeroblob(62)) || 'a' || char(304))) AS n;
SELECT 1;
~~~

The second expression expands U+0130 to U+0069 U+0307, giving 128 bytes
from 127. The CLI, direct W and unixODBC W/A with each StepAPI setting
agreed. Each of seven routes ran 45 cases, combining five functions,
ASCII, expansion or embedded NUL, and 127, 128 or 129 output bytes.
At 128, upper, lower and casefold each rejected all three shapes.
Both normalization functions accepted all three. At 127 all passed.
At 129 all failed, with expansion cases isolating oversized output.
Retry succeeded. In an additional CLI sweep over limits 120 through 136
the three case functions failed for equal-size ASCII at 120, 128 and
136. Neither normalizer failed at any of these limits.

The case functions use sqlite3_str_new with the database limit.
SQLite's sqlite3StrAccumEnlarge includes a terminating byte when it
grows the buffer. Allocator rounding can mask the mismatch. The NFC/NFD
writer checks payload bytes and reserves the terminator separately.
Use the same rule without changing the Unicode data, comparison logic,
LIKE, persistent keys or the connection limit.

## Portability and packaging

The fresh [direct probe](tests/test_portable_driver.py) passed on native
Linux amd64 and in QEMU user mode on i386 and ARM hard float (SQLLEN 4)
and AArch64 and RISC-V64 (SQLLEN 8). It exercised BIGINT, Unicode,
STAT4, limits, transactions, BLOB cancellation and retry and CSV counts.
The win32 probe compiled an object. Windows runtime evidence above
comes from the separate release checks.

The direct probe links the driver into its executable. It bypasses the
target driver manager. AArch64 shares the amd64 SQLLEN width and has a
working cross compiler and emulator here. The local cross sysroot lacks
the ARM64 unixODBC libraries. Test the real target library with its own
manager, profile reader and CLI. Keep separate private installation
prefixes per architecture. The current version-only directory name
cannot distinguish two architectures at the same version.

The [builder](packaging/build-linux-amd64.sh), [package checks](tests/test_linux_package.py)
and [deployment helper](packaging/deploy-linux.py) assume amd64.
[Asset verification](packaging/release-assets.py), [Actions](../.github/workflows/build-win64.yml)
and [publ.sh](../publ.sh) describe the five-file release. Preserve those
checks for 0.8.0. A future ARM64 release needs its own archive, provenance
and verification, after native acceptance.
