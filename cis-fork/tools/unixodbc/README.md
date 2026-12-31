# Private unixODBC manager

The cis7 build uses the verified Debian 2.3.12 source with the diagnostic,
UTF-8, connections, runtime, identifier and integer diagnostic patches
applied in order. The third patch folds
SQLDriverConnectA and W into a single implementation. The large deleted
blocks are the separate upstream W path and earlier string handling.
The connections and runtime patches normalize upstream whitespace.
Apply each with `patch --batch -l --fuzz=0 -p1` after the first two patches.

The [identifier patch](unixODBC-2.3.12-identifiers.patch) measures
SQLDescribeCol and name attributes of SQLColAttribute and SQLColAttributes
after conversion from the matching Unicode entry point. It requests the
complete name once within the signed W buffer limit, even for an ANSI
length-only request. It reuses the connection converter for exact
prefixes and final shifts. A W length that cannot fit is rejected.
An unrepresentable name returns 22018. The application receives the
total encoded byte length on truncation. Numeric attributes and direct
W calls keep their existing paths. Run the [identifier checks](../../tests/README.md#identifier-length-checks)
with this private library and keep the system manager installed.

- The entry wrapper owns temporary strings. Completed output is fetched
  once, before application truncation. The UTF-8 result belongs to the
  pool entry only after registration. An active DBC borrows its iconv
  descriptors until return. A failed reset cannot publish a dirty lease.
- Named DSN lookup uses UTF-8. Pool keys distinguish application codeset,
  A and W. Oversized login fields bypass fixed-size pool storage.
- File operations always use a fresh connection. Only successful complete
  driver results can replace a file. Keep the [Linux guide](../../packaging/LINUX.md#character-sets-pooling-and-file-dsns)
  with the package for the storage and diagnostic contracts.

The runtime patch also fixes updates to non-first keys in SQLWriteFileDSN
and its wide wrapper. The private build checks both installer entry points.
Linux packages still ship only the manager and use the system installer
library for direct installer calls. SAVEFILE uses the manager's own writer.

The [runtime tests](../../tests/test_unixodbc_runtime.py) exercise the
client encoding override, stateful converters, competing SAVEFILE writers
and an offscreen Qt chooser. Qt is a test dependency only. Run the
[documented commands](../../unicode/INTERNATIONAL.md#legacy-clients-and-pooled-or-file-connections)
with a disposable profile.

See the [connection tests](../../tests/test_unixodbc_connections.py) and
[international probe](../../unicode/INTERNATIONAL.md#linux-ansi-findings).
The original 0.9 experiment used only the diagnostic patch.

## Integer diagnostic fields

The [cis7 patch](unixODBC-2.3.12-diag-integers.patch) keeps three standard
record fields out of the ANSI text converter for Unicode drivers.
SQL_DIAG_ROW_NUMBER is SQLLEN. SQL_DIAG_COLUMN_NUMBER and SQL_DIAG_NATIVE
are SQLINTEGER. The manager passes the caller's storage directly to
SQLGetDiagFieldW, including when the caller supplies its byte size.
String fields, driver-defined fields, header records and direct driver
calls retain their previous behavior.

Run the [numeric write comparison](../../tests/README.md#numeric-writes)
with both managers. A strict failure on the system route is recorded
separately from private acceptance. In the standalone comparison below,
[check_fields.py](check_fields.py) also verifies both ANSI exports and W
against [both.c](both.c) with zero, native and larger capacities, missing
records and nonzero guard bytes. Expect 54 integer checks. See the
[observed results](../../tests/DIAGNOSTIC-ACCEPTANCE.md#alpha3-numeric-writes).

## Original diagnostic experiment

This local experiment targets the Debian 13 unixODBC 2.3.12-2+deb13u1
source package and the CIS diagnostic tests. It provides
an experimental manager patch and a minimal Unicode driver that emits
a constant diagnostic without loading SQLite. The Linux package builds its own manager from this patch.
Use this for comparison in a temporary directory only. Keep the
distribution's driver manager in place.

See the [Linux guide](../../packaging/LINUX.md#choosing-a-driver-manager) for the standalone C probe, older systems and private rollback.

## Reproduce on Debian 13 amd64

Use an unprivileged shell with a C compiler, make, autoconf, automake,
libtool, libltdl development files, unixODBC headers, patch, coreutils,
tar, xz, gzip, Python 3 and the CIS tests. The two source archives
named in sources.sha256 should come from a verified Debian source
index for unixodbc 2.3.12-2+deb13u1. The scripts do no downloading.
Use a disposable checkout and a matching extracted amd64 CIS package.
Run the comparison with scripts from the same tree as the driver. The test writes logs
and disposable databases under the checkout's cis-fork/tests/logs.

Run these commands from `cis-fork/tools/unixodbc` in the source checkout.
The smaller source archive in a binary package omits the comparison suite.

~~~bash
sha256sum --check SHA256SUMS
archives=/absolute/path/to/source-archives
checkout=/absolute/path/to/test-checkout
package=/absolute/path/to/extracted-package
(cd "$package" && sha256sum -c SHA256SUMS)
CIS_BUILD_VERSION=$(sed -n 's/^package=//p' "$package/build-info.txt")
export CIS_BUILD_VERSION
driver="$package/sqlite3odbc-cis-$CIS_BUILD_VERSION.so"
test -f "$driver"
bash build-private.sh "$archives" >build.log 2>&1 && tail -1 build.log
~~~

After a successful build, use the printed work directory.

~~~bash
work=$(sed -n 's/^work=//p' build.log)
bash compare.sh "$work" "$driver" "$checkout"
~~~

Builds stay in a fresh private directory under /tmp. Neither script
runs make install. The comparison selects the manager only for child
processes, with an isolated user profile. It saves both strict logs,
records and control traces under "$work/results". The first strict
run must fail in the six ANSI groups. The explicit compatibility run
must recognize the paired failure 42 times. The patched strict run
must succeed without exceptions and with all 126 records identical.

## Interpretation

The two ANSI entry points, SQLGetDiagField and SQLGetDiagFieldA, both
reach the driver's W export even when the driver has all three names.
The control driver records the same calls for a genuine W length
query and an ANSI length query. The same holds for a W capacity of
eight bytes and an ANSI capacity of three.

| Driver message UNIT TEST | Unchanged manager | Patched manager |
| --- | --- | --- |
| ANSI length only | 18 | 9 |
| ANSI capacity 3 | UNI, no NUL | UN followed by NUL |
| W length only | 18 | 18 |
| W capacity 8 | UNI and wide NUL | UNI and wide NUL |

The patch changes only the ANSI path for driver-supplied
SQL_DIAG_MESSAGE_TEXT in DriverManager/SQLGetDiagField.c. It uses
the manager's conversion routine on the complete W text, reports
the converted byte count and reserves space for NUL. The normal
short-buffer result remains SQL_SUCCESS_WITH_INFO. The driver
and its public API stay unchanged.

## Evidence and limits

The unmodified 2.3.11, 2.3.12 and 2.3.14 amd64 managers exhibited
the same field behavior on the constant control. Only the Debian
2.3.12 source was patched. The amd64 regression with that private
manager passed 15 suites including eight pyodbc configurations.
AArch64 under QEMU passed 126 strict cases with the same source
change. ARM64 native acceptance remains pending. The scripts here
reproduce the focused comparison on amd64.

The additional reads include UTF-8, short buffers, optional length
pointers, an exact retry and a 639-byte message. The prototype uses
a byte prefix on truncation, which may end inside a UTF-8 character.
Always retry with the full size plus NUL before decoding. The patch
assumes repeatable fields and lengths that fit SQLSMALLINT. It can
return SQL_ERROR on an invalid or unrepresentable length or allocation
failure. Other drivers, encodings, fields and manager builds need
independent review before wider use.

For existing installations, use SQLGetDiagRec or SQLGetDiagRecA for
the tested ASCII messages and SQLGetDiagRecW for Unicode.

See the [ODBC field contract](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17)
and the [unixODBC ANSI dispatch](https://github.com/lurcher/unixODBC/blob/master/DriverManager/SQLGetDiagField.c#L540-L575).
