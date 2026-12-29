# SQLite ODBC CIS compatibility fork

**Unofficial fork of Christian Werner's SQLite ODBC Driver, based on 0.99991.**
Original project: <http://www.ch-werner.de/sqliteodbc/>.
Original authors retain their copyright. The upstream license is reproduced verbatim in `LICENSE` at the repository root and `license.terms` in binary distributions. This project is independent of Christian Werner and Cadence; neither endorses it.

## Start here

**0.12.0-rc.1 release candidate.** See the [multilingual client guide](unicode/INTERNATIONAL.md)
for Unicode input, locale-specific comparisons and normalization.
The Windows DSN editor and DBC tool share the language preference.
Strict OEM conversion and NFC for LIKE are opt-in. For Linux private
installs and rollback, use the [cis5-aware helper](packaging/LINUX.md#private-deployment-with-cis5)
from this package. Test upgrades on copies and keep the previous installer.

**0.11.0.** Use Files in Windows DSN setup to attach existing databases
with individual RO or RW modes and define typed, read-only TEMP views.
Access applies independent table and column grants. Both switches
default off. See the [named DSN options](packaging/LINUX.md#multi-file-profiles-in-0110-alpha1).

The combined Windows installer pairs
`cis-snapshot` with SQLite CLI. All ten Linux packages include the
same tool. See [publishing read-only snapshots](tools/snapshot/README.md)
before using it. A snapshot includes all data, even columns hidden
by an Access policy.

**Column grants since alpha.5.** Open **Access → Edit rules...** in Windows
DSN setup to choose [table and column grants](packaging/LINUX.md#column-grants-in-0110-alpha5).
SELECT and UPDATE have separate column lists. INSERT and DELETE apply
to the whole table. Reconnect after saving. Access defaults to off.
When enabled, only granted operations are allowed. An empty policy
denies all table data. Keep OS permissions in place. Access works with
one file or several. The [Files and Views guide](packaging/LINUX.md#selected-temp-views-in-0110-alpha3)
covers the independent flat listing option for CAD clients.

**[Stable 0.11.0](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.11.0)** bundles SQLite 3.55.0 for Windows x86, x64 and ARM64, plus five Linux architectures with glibc and musl. See the [acceptance results](tests/WINDOWS-ACCEPTANCE.md#github-release-v0110).

- [Windows installer](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-windows-0.11.0.exe) or [ZIP](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-windows-0.11.0.zip).
  Match the architecture to your client. On Windows 11 ARM64 choose ARM64 or emulated x64.
  Add x86 independently. Close ODBC clients and remove the previous CIS
  version with its own uninstaller first. The [combined installer](#combined-windows-installer)
  registers `SQLite3 ODBC Driver (CIS fork)` in the selected ODBC views.
  Windows may report an unknown publisher for the self-signed test certificate.
- [All ten Linux downloads](https://github.com/Igorbunow/sqliteodbc-cis/releases/tag/v0.11.0) include glibc and musl. ARMv7 and RV64GC are experimental.
  For 64-bit glibc use the [Linux amd64 archive](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-amd64-0.11.0.tar.gz) or
  [Linux arm64 archive](https://github.com/Igorbunow/sqliteodbc-cis/releases/download/v0.11.0/sqliteodbc-cis-linux-arm64-0.11.0.tar.gz) for unixODBC. See the [private installation and
  rollback guide](packaging/LINUX.md) and [ANSI diagnostics limitation](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision).
  Keep databases and user DSNs outside the installation. Use a UTF-8 locale
  for UTF-8 through ANSI calls. Named DSNs with `UnicodeSearch=1` enable
  experimental read-only search.

### Engine features

The driver and CLI can open existing FTS3 and FTS4 tables alongside
FTS5. No migration or DSN changes are required. Use the original
table's MATCH syntax and tokenizer. For example, the default FTS3
`simple` tokenizer folds ASCII case only. An FTS4 table created with
`unicode61` also matches Cyrillic case variants. UnicodeSearch does
not change how either index matches terms.

This build uses the standard FTS3/4 query syntax. Applications requiring
the optional enhanced parenthesis syntax or custom tokenizers need
separate compatibility checks. Use FTS5 for new search examples.
Older builds without FTS3/4 may list internal tables and fail to enumerate
columns in a mixed database. Avoid editing those internal tables.

Both bundled engines support STAT4. On databases with a skewed
distribution of indexed values, the planner can use samples from
`sqlite_stat4` to choose different indexes for different bindings.
The driver does not run `ANALYZE` on connect. A full `ANALYZE` writes
statistics, can store samples of indexed values and takes additional
time and space. Review the cost and plans on a copy before changing a
production database. Existing statistics may already influence plans.
The ODBC catalog hides both `sqlite_stat1` and `sqlite_stat4` from lists.
For exact metadata requests use the same `ExactShadowTables=1` setting
as for FTS and R-Tree internals. Direct SQL access is unchanged.

Both engines support `rtree` and `rtree_i32`. For example, to find
rectangles touching a query box, bind its right, left, top and bottom
coordinates in this order (with Y increasing upwards).

```sql
SELECT id FROM Boxes
WHERE xmin <= ? AND xmax >= ? AND ymin <= ? AND ymax >= ?;
```

Use ordinary connections, including `ReadOnly=1` for browsing. Leave
**Unicode search (read-only)** off for spatial databases. That preview
blocks R-Tree initialization, which can also affect column discovery
and integrity checks. Existing explicit CIS Unicode functions remain
available on ordinary connections.

SQLite stores `rtree` bounds as single-precision values rounded outwards.
Use `rtree_i32` for exact signed 32-bit coordinates. Both accept signed
64-bit IDs. Bind large IDs as SQL_C_SBIGINT or enable `BigInt=1` for
connection-wide integer promotion. Older clients without these modules
may expose internal tables. Never edit those tables directly. Installing
the driver does not create spatial indexes.

The driver and CLI include DBSTAT and the SQLite percentile functions.
For a space report, run this query on a library you can read.

```sql
SELECT name, pageno AS pages, pgsize AS bytes
FROM dbstat WHERE aggregate = 1 ORDER BY bytes DESC;
```

The report covers table and index b-trees, including overflow pages.
Free pages are excluded. No report table or index is created. A stored
object named `dbstat` can take precedence over the built-in module.

For a numeric measurement column, use `SELECT median(v),
percentile_cont(v, 0.95) FROM Samples`. The equivalent percentage is
`percentile(v, 95)`. For the lower observed value use
`percentile_disc(v, 0.95)`. NULL inputs are skipped. These functions
use floating point and allocate memory for the values in each group.
Keep identifiers and exact 64-bit integers out of percentile calculations.
Older SQLite builds may lack these functions and DBSTAT. Check every
client before referencing them in shared views or application queries.

The packaged CLI now includes SQLite `soundex()`, as the driver already
did. Native SQL returns `A226` for `soundex('Ashcraft')` and `?000` for
`soundex(NULL)`. The ODBC escape `{fn SOUNDEX('Ashcraft')}` still returns
`A261` and propagates SQL NULL for a NULL argument.

The driver refreshes shadow table classification after another connection
changes the schema. A stale schema could cause SQLPrimaryKeys to fail
with HY000 during a concurrent rename.

Both packaged binaries include FTS5. Use a disposable database for evaluation.
The driver does not create search indexes or rewrite existing searches.
Clients built without FTS5 cannot use the virtual tables.
The driver restores catalog reads and enables FTS5 queries in the read-only
UnicodeSearch preview. Bind a search expression as text in
`SELECT rowid FROM Words WHERE Words MATCH ? ORDER BY rank`.
The expression follows the FTS5 query syntax. The index tokenizer
determines matching even when the preview changes LIKE.

ODBC lists user virtual tables as TABLE and hides tables that SQLite
classifies as shadow. For administrative inspection, enable **Advanced →
Allow shadow metadata by exact name** in the DSN editor or connection
prompt, or pass `ExactShadowTables=1`. The default is off. Use
`ExactShadowTables=0` to override a saved setting for one connection.
In a table pattern use `Search\_data` for the literal name `Search_data`.
Wildcards never list shadow tables. Direct SQL access is unchanged.
The option does not enable cursor writes to shadow tables.

On Windows x64, this build reports signed 64-bit affected row counts
through SQLRowCount and SQL_DIAG_ROW_COUNT. The count is -1 if unknown
or outside the range of SQLLEN. Limiting the rows displayed by RETURNING
does not limit the number of changes counted.

Version 0.4.0 adds SQLite extended result codes and available syntax
locations to diagnostic messages. NativeError keeps its original value.
Offsets count UTF-8 bytes from zero within the failing command. The
message identifies translated SQL and the command number in a batch.

For a 64-bit application on Windows, install the x64 driver and follow
[Windows configuration](#windows-configuration). Keep the previous
installer and close clients before changing versions. In a standalone
setup, remove the previous CIS fork with its own uninstaller first.
Leave unrelated drivers and application databases in place.

Leave **Advanced → Disable transactions** unchecked (`NoTXN=0`, the default)
for applications that manage commits and rollbacks. On 0.2.0, enabling this
option could commit a change even when the application later saw a successful
rollback. Starting with 0.3.0-alpha.1, `NoTXN=1` requires ODBC autocommit.
A request to turn it off fails. If manual commit was set in advance, the
driver rejects the connection. Clear the checkbox and reconnect to use
manual commit. Explicit SQLite BEGIN, COMMIT and ROLLBACK remain available.

Starting with 0.3.0-alpha.2, a timestamp structure with more significant
fractional digits than the target TIMESTAMP accepts fails with 22008.
For example, use TIMESTAMP(9) for `.123456789`. If an older client relies
on keeping only `.123` in TIMESTAMP(3), enable **Compatibility → Truncate
timestamps** on its DSN or pass `TruncateTimestamp=1`. An explicit
`TruncateTimestamp=0` selects strict writes on that connection. The switch
does not relax DATE, TIME or character width checks. When a timestamp read
drops significant fields, the driver returns the converted value with 01S07.

Starting with 0.3.0-alpha.3, SQLBindParameter rejects unsupported SQL
types with HY004. For character parameters, specify ColumnSize in Unicode
characters and supply buffer and transfer lengths in bytes. A zero
ColumnSize keeps the previous unlimited character width. Oversize text
returns 22001. For DATE parameters use YYYY-MM-DD. Invalid date text
returns 22018 and converting a timestamp with a nonzero time to DATE
returns 22008. Correct the input before retrying the statement.

Starting with 0.3.0-alpha.4, applications can send long data without a
total length. SQLGetInfo reports `SQL_NEED_LONG_DATA_LEN=N`. The driver
stores the bytes actually sent with SQLPutData, even if a different total
was supplied. If a client depends on errors for incomplete or excess data,
enable **Compatibility → Strict data lengths** on its DSN or specify
`StrictDataLength=1` before connecting. This restores the previous checks
on declared byte counts. Parameter width and encoding checks still apply.

Starting with 0.3.0-alpha.5, binding a C date to TIMESTAMP supplies
midnight. A C time supplies the clock on the computer's local date at
execution. To choose the day explicitly, bind a complete C timestamp.
When binding dates or times to text, allow at least 10 or 8 characters
respectively, including when Julian date conversion is enabled.

Starting with 0.3.0-alpha.6, the driver checks text supplied for TIME
and TIMESTAMP parameters and cursor writes. Invalid values return 22018
(22005 in ODBC 2.x). Loss of significant digits returns 22008 by default.
ISO offsets are converted to UTC. To keep a client's original text,
including custom SQLite formats, enable **Compatibility → Legacy time
text** on its DSN or specify `LegacyTimeText=1`. This also allows invalid
values. Explicit `LegacyTimeText=0` restores checking on that connection.
This option leaves DATE parameters and C structures unchanged.

For System.Data.Odbc DateTime parameters carrying milliseconds, set
`OdbcParameter.Scale = 3` explicitly. Some providers request whole
seconds even when the value includes milliseconds. Starting with
0.3.0-alpha.7, [binding diagnostics](COMPATIBILITY.md#parameter-binding-diagnostics)
show the requested scale and buffer sizes. Use synthetic data for tracing.

- [Capture CIS 25.1](#capture-cis-251-on-windows-x64) needs a dedicated
  DSN for its write overrides. Review [BIGINT mapping](#bigint-options-for-capture)
  before deriving a part. When installed, the converter guide is `DBC.md`
  in the installation directory.
- [Altium Designer 22.9.1](#altium-designer-dblib-on-windows-x64) supports
  the tested DbLib browsing workflow. Edit records with a separate client.
- For other clients, start with **Standard Unicode**. Use **Custom** to
  adjust individual options. **Open read-only** protects the main database.
  TEMP remains available and attached files follow SQLite access rules.

The [Windows x64 acceptance record](tests/WINDOWS-ACCEPTANCE.md#github-release-v040)
covers the published 0.4.0 installer with SQLite 3.55.0. The **Diagnostics**
tab shows the installed build and SQLite runtime. Detailed test records
and source links refer to the repository. They are outside the installer.

**Known Windows manager limits.** In the ANSI diagnostic length cases,
the tested manager returned twice the expected byte count. Detach a shared
application row descriptor from every associated statement with
`SQLSetStmtAttr(stmt, SQL_ATTR_APP_ROW_DESC, SQL_NULL_HDESC, 0)` before
freeing it. Implicit release through this manager can cause a fault on
statement reuse. See [diagnostic results](tests/DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics).

## Selected changes by version

Alpha.10 passed 33 Windows diagnostic functional groups and both chunked-read tests, with six separately accepted Windows Driver Manager ANSI field-length XFAILs. Alpha.11 SQLNativeSql passed 25 Windows acceptance groups with zero failures. Alpha.12 NOSCAN passed 29 Windows acceptance groups with zero failures. Alpha.13 fixes SQL_C_DEFAULT representation, binding and transfer lengths. Targeted Windows acceptance passed 67 default C-type and 12 explicit-type CIS catalog groups with zero failures. Alpha.14 groups the DSN options and exposes the optional Description. Targeted Windows acceptance for the alpha.14 DSN dialogs passed. Targeted Windows acceptance for alpha.15 Tracefile and the diagnostics UI passed.

Alpha.16.1 passed targeted Windows testing. Alpha.17 adds Open read-only on General (ReadOnly=1). Targeted Windows tests passed. Alpha.18 adds editable DSN presets and journal mode selection.

Alpha.376 adds the [Altium Designer (DbLib) preset](#altium-designer-dblib-on-windows-x64).

Alpha.375 [distinguishes row counts from open cursors](ODBC_API.md#cursor-close-on-alpha375).
After a row count SQLCloseCursor returns 24000 and keeps pending commands.
Use SQLFreeStmt(SQL_CLOSE) to discard them or SQLMoreResults to continue.

Alpha.374 [protects open results during catalog calls](ODBC_API.md#catalog-state-on-alpha374).
Use a separate statement for metadata while reading a query, or finish
the current result and close its cursor before requesting a catalog.

Alpha.373 [protects open results and pending batch commands](ODBC_API.md#statement-replacement-on-alpha373).
Finish or close the current result before changing the SQL. Only SQLPrepare
establishes a statement that SQLExecute can run again.

Alpha.372 keeps [open cursors across transaction boundaries](ODBC_API.md#cursor-lifetime-on-alpha372).
Close a result before repeating SQLExecute, including after the last
row of INSERT ... RETURNING. A catalog call replaces the previous SQL.

Alpha.371 fixes [explicit reads after a position-only fetch](ODBC_API.md#cursor-retrieval-on-alpha371).
SQL_RD_OFF keeps ordinary fetch buffers intact. SQLGetData, SQL_REFRESH
and SQL_FETCH_BY_BOOKMARK can then request the data explicitly.

Alpha.370 [limits SELECT and catalog results](ODBC_API.md#cursor-limits-on-alpha370).
StepAPI releases its reader on the last permitted row and keeps that row
available to SQLGetData. The cursor count is unknown until the stream ends.

Alpha.369 [reports affected rows in the ODBC diagnostic header](ODBC_API.md#affected-rows-on-alpha369)
for positioned and bookmark writes, including partially successful batches.
SQLRowCount retains the cached count across a subsequent fetch.

Alpha.368 makes [insensitive cursors read-only](ODBC_API.md#cursor-attributes-on-alpha368).
Explicit requests for row locking or row versions select value comparison
with warning `01S02`. For clients that omit the concurrency setting,
leave **Check cursor values** enabled to detect conflicting cursor edits.

Alpha.367 adds [optimistic cursor updates and deletes](ODBC_API.md#optimistic-cursor-writes-on-alpha367).
Request `SQL_CONCUR_VALUES` or enable **Advanced → Check cursor values**
(`CheckCursorValues=1`) for clients that leave concurrency at its default.
Check for `01001` and reload the row before deciding whether to retry.

Alpha.366 corrects [SQLGetInfo for SQLite keywords, collation and legacy fetch directions](ODBC_API.md#sqlgetinfo-audit-on-alpha366).
Applications with concurrent writers should review the
[concurrency settings and limitations](COMPATIBILITY.md#concurrent-positioned-updates).

Alpha.365 [describes fixed numeric expressions in StepAPI streams](ODBC_API.md#streaming-numeric-expressions-on-alpha365)
before the first fetch. COUNT and integer casts use signed BIGINT. AVG,
TOTAL and floating-point casts use DOUBLE. Ambiguous expressions retain
the text fallback.

Alpha.364 [widens computed integers in buffered results](ODBC_API.md#computed-integer-width-on-alpha364)
when a value falls outside the signed 32-bit range. Explicit SQL_C_LONG
reads still report 22003 for out-of-range values.

Alpha.363 reports [floating-point catalog precision](ODBC_API.md#floating-point-catalog-precision-on-alpha363)
in decimal digits for ODBC 2.x applications and in bits for ODBC 3.x.
The driver continues to transfer SQLite REAL values as doubles.

Alpha.362 fixes [datetime codes for ODBC 2.x applications](ODBC_API.md#datetime-identifiers-on-alpha362)
after the Windows manager translates a type request. The filtered type
catalog and bound parameter descriptors use the application version.
Windows x64 passed the temporal, numeric and prepared statement reuse suites.

Alpha.361 aligns [date and time metadata](ODBC_API.md#temporal-metadata-on-alpha361)
across parameters, results and catalogs. TIME(3) reports a width of 12
characters. Default date, time and timestamp transfers keep their original
C structure sizes.

Alpha.360 corrects [fixed numeric parameter metadata](ODBC_API.md#fixed-numeric-parameter-metadata-on-alpha360).
SQLDescribeParam reports decimal digits for floating-point parameters.
Descriptor copies preserve the size and signedness of integer columns.
All 36 combinations and 1,092 reuse executions passed on Linux and Windows x64.

Alpha.359 adds [Decimal SQL types](COMPATIBILITY.md#declared-decimal-types)
on the Compatibility tab. Enable `DecimalTypes=1` for applications expecting
declared DECIMAL and NUMERIC precision and scale. Leave it off for existing
clients that read NUMERIC with a default double buffer, including Capture CIS.
All 108 combinations passed on Windows x64 and Linux. Windows also passed
the disposable DSN dialog and preset checks.

Alpha.358 refreshes [prepared metadata after external schema changes](ODBC_API.md#prepared-metadata-after-external-schema-changes-on-alpha358).
Reprepare a statement to obtain current parameter and result types before
execution. An open transaction retains its snapshot. The schema read can
wait for a lock during SQLPrepare. The 84 scenarios with 1,092 executions
passed on Windows x64 and Linux.

Alpha.357 fixes [catalog metadata with LongNames](ODBC_API.md#longnames-and-catalog-metadata-on-alpha357).
Primary keys, foreign keys, indexes and columns in an explicitly selected
catalog retain their declared names, including embedded dots. Existing DSNs
can keep their column naming settings. All 3,500 checks passed on Windows
x64 and Linux. The [upgrade from alpha.356](tests/ORCAD-UNICODE-ACCEPTANCE.md#scripted-upgrade-to-alpha357)
preserved all 16 settings of the disposable User DSN and all optional components.
All 480 additional type catalog, GUID and schema checks passed on Windows and Linux.

## ODBC 3.8

The Windows x64 driver reports 03.80 and retains ODBC 2.x and 3.0
application modes. The installer leaves CPTimeout unset. With CPTimeout=60
on a temporary registration, Windows Driver Manager 03.81.22621.0000
reused clean file sessions on alpha.345 and [reopened memory and AttachAs
sessions after reset failed](ODBC_API.md#failed-pool-resets--alpha345).
All 36 cases passed. Keep pooling disabled on unverified managers.
Leave it disabled on managers that skip reset, including the tested unixODBC.

Alpha.346 adds optional [Windows statement notifications](ODBC_API.md#statement-notifications--alpha346).
Applications may request an event and use SQLCompleteAsync. Ordinary
polling remains available. Both methods passed on Windows x64.

Alpha.347 adds [login and connection deadlines](ODBC_API.md#connection-deadlines--alpha347)
for SQLite lock waits during connection setup and transaction completion.
Both are application attributes in seconds, disabled by default. The
DSN lock timeout remains in milliseconds. Windows x64 passed both limits,
cancellation and transaction recovery.

Alpha.348 adds opt-in [asynchronous connections](ODBC_API.md#asynchronous-connections--alpha348)
on Windows. Applications can poll or request a completion event for
noninteractive opens and transaction completion. Statement asynchrony
remains independent. Alpha.349 [delivers the completed string on
collection](ODBC_API.md#asynchronous-connection-output--alpha349).
Windows x64 passed polling and event completion, including connection
retry after timeout and cancellation. A separate [isolation probe](ODBC_API.md#asynchronous-isolation-on-alpha349)
passed all 17 cases with two concurrent clients on the same installed DLL.

On alpha.356, [two writers sharing one database](ODBC_API.md#two-writers-on-one-database)
passed all 28 Windows x64 cases under DELETE and WAL. After a cancellation
or timeout the other writer completed and a single retry produced the
expected value. The handle, ODBC 3.8 and System.Data.Odbc suites also passed.
All 56 Windows cases with an [external SQLite writer exiting mid-transaction](ODBC_API.md#external-writer-exit)
preserved the committed data and index. These checks used local files.
The [ODBC writer exit test](ODBC_API.md#odbc-writer-exit) also passed
all 112 Windows cases after explicit commits and commits triggered by
enabling autocommit.
The [process recovery suite](ODBC_API.md#process-recovery-and-metadata-on-alpha356)
passed 42 writer exits and 61,985 checks on Windows x64 and Linux.
Independent reads verified the contents and integrity of every closed file.
The [Windows client checks](ODBC_API.md#windows-client-regression)
passed 504 functional groups across four runs, including 32 replays
after changing the DSN database and catalog mode and 144 cases of
[CIS switching with a live reader](ODBC_API.md#cis-switching-with-a-live-reader).
Six known ANSI diagnostic length deviations remain.
The [statement suite](ODBC_API.md#statement-regression-on-alpha356)
passed 387 Windows checks in seven groups, including parameter arrays,
cursor updates, explicit shared descriptor detach, statement cancellation,
timeout precedence and ReadOnly. The Windows manager limitation for
implicit release of a shared ARD still applies.
All 80 [reader exit cases](ODBC_API.md#odbc-reader-exit-during-commit)
passed on alpha.356 with Windows x64 build 22622. Independent reads
confirmed the expected rows and BLOBs after commit or rollback and reuse.

Alpha.350 reports [the running SQLite version](ODBC_API.md#runtime-version-and-managed-clients--alpha350)
in `SQL_DBMS_VER` using the ODBC format, for example `03.55.0000`.
The default engine remains SQLite 3.55.0. Maintainers can also select
a [pinned source profile](#sqlite-source-profiles) at build time.
The Windows x64 tests passed with Windows PowerShell 5.1 and both
StepAPI settings.

Alpha.351 adds [index expressions and partial-index predicates](ODBC_API.md#index-metadata-and-generated-updates--alpha351)
to SQLStatistics. For generated updates, select **every column of the
primary key**. With System.Data.Odbc, an incomplete projection can
appear unique even when multiple rows have the same value.

Alpha.352 fixes [positioned key comparisons](ODBC_API.md#positioned-key-comparisons--alpha352).
On earlier builds, SQLSetPos could update or delete more than one row
when the column comparison matched distinct primary keys. Upgrade
before using positioned writes on tables with differing column and
primary key collations. Application-generated SQL retains its own
comparison rules.

Alpha.343 adds [SQLCancelHandle](ODBC_API.md#sqlcancelhandle--alpha343)
for statements and SQLite lock waits during connection setup or commit.
The Windows DLL recognizes both the original and SP1 function IDs.
Applications should check the manager's reported support and use SQLCancel
for statements where SQLCancelHandle is unavailable.

Alpha.344 supports [disconnect after a canceled commit](ODBC_API.md#disconnect-after-a-canceled-commit--alpha344).
Cancellation keeps the transaction open. If the manager reports HY117,
disconnect to discard the pending work and reconnect. A successful
disconnect immediately after a canceled explicit commit also rolls back
pending work for direct callers. Resume SQL or explicitly end the transaction
to retain application control where the manager allows it.

## Altium Designer DbLib on Windows x64

1. Create a separate User DSN with the x64 CIS driver. On General select
   an existing SQLite database and enable **Open read-only** for browsing.
2. Under **Compatibility → Configuration preset** choose **Altium Designer
   (DbLib)**. Review the preview and choose **Yes**. This uses Unicode,
   Standard catalog and native BIGINT, clears the three Capture overrides
   and enables **Do not create database**. Leave Unicode search off for
   normal DbLib use. The preset preserves both read-only controls.
3. Save with **OK**. The saved values reopen as **Custom**. In the DbLib
   editor select **Use Connection String** and enter
   `Provider=MSDASQL;DSN=YourAltiumDSN;` with the new DSN name. Connect,
   enable each table and match its unique key in both Single key fields.
4. Verify the data in **Table Browser**. Altium 22.9.1 displayed Cyrillic
   and the native BIGINT 9007199254740993 exactly with these settings on
   alpha.375. The Altium preset passed its DSN checks on alpha.376.

**Editing limitation on 22.9.1 with MSDASQL.** The tested Table Browser
did not offer Edit Component, Add New Component or Delete Component.
Enabling writes on the DSN and disabling table name quoting did not make
these commands appear. Update Values synchronizes a placed component
from the database. Use a separate writable client to edit a test copy
and verify the result before relying on it. The [external ODBC test](tests/WINDOWS-ACCEPTANCE.md#dblib-table-names-and-external-edits)
confirmed both changes in SQLite. Independent MSDASQL readback passed on RC1.
Visual confirmation after reopening DbLib remains inconclusive.

## Capture CIS 25.1 on Windows x64

Use a dedicated DSN. For editing, leave **Open read-only** and
**Unicode search (read-only)** off. Under **Compatibility**, select
**OrCAD CIS**, confirm the preview, and save. Reconnect after changes.

As of alpha.353 the preset enables three switches. They use the saved
database, treat SQL_MODE_READ_ONLY as a hint and ignore ReadOnly=1
in an incoming connection string. **Any application using that DSN
can then write even when it explicitly requests ReadOnly=1.**
Use **Open read-only** in the DSN to protect the main database.

Upgrading leaves existing DSNs unchanged. For an existing CIS DSN with
both older switches enabled, check **Ignore ReadOnly=1 in connection string**
to handle a replayed string without changing text or catalog options.
Clear it to restore the earlier behavior. Alternatively, use a fresh
DSN name with a matching DBC. See [connection policies](COMPATIBILITY.md#windows-dsn-connection-policies)
and [acceptance evidence](tests/ORCAD-UNICODE-ACCEPTANCE.md).

Start with the [Windows language and font guide](CAPTURE-LOCALES.md)
for step-by-step checks, temporary font substitutions and rollback.
See the [Capture CIS compatibility matrix](tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
for Windows locale settings, fonts, searches and placement results across 14 code pages.

### Japanese text in CIS Explorer

On Windows 11 x64, Capture CIS 25.1 displayed all eight test descriptions
with SQLiteODBC CIS 0.12.0-alpha.4. They included 電池, 電子, 日本, コンデンサ,
カナ and Резистор. The last change that restored the grid was loading
a Capture profile with a Japanese spreadsheet font. The same database
had displayed garbled text even after the menus and tabs were readable.

**Start with a test project and a dedicated read-only DSN.** Record your
original language settings, DBC and INI location. On a Japanese Windows
installation, check the profile and DSN before changing Windows settings.

1. **Check Windows.** Press **Win+R**, type `ms-settings:regionlanguage`
   and press **Enter** to open **Settings > Time & language > Language
   & region** directly. The test account used Japanese as the Windows
   display language, Japanese (Japan) as the regional format, Japan as
   the region and Microsoft IME for Japanese input. Keep a familiar
   keyboard layout for sign-in. Sign out and back in after changing the
   display language.

   For the separate legacy setting, press **Win+R**, type `intl.cpl`
   and press **Enter**. Under **Administrative > Change system locale**,
   the test used Japanese (Japan) for non-Unicode programs (CP932) with
   the UTF-8 beta option off. Changing the system locale affects other
   legacy applications and requires a restart. We did not establish that
   every setting is necessary. Leave other accounts unchanged.
2. **Check the mapping.** The test used ASCII identifiers, `VARCHAR(64)`
   columns reported as `SQL_VARCHAR`, and a matching DBC (type 12, length
   64). Its registered DSN used `NoWCHAR=1`, `OEMCP=1`, `ForceOEMCP=1`,
   `StrictOEMCP=0`, `ReadOnly=1`, `ForceDSNDatabase=1`, `UnicodeSearch=0`
   and `CatalogMode=Standard`. Leave write overrides off. Reconnect after
   changing the DSN. ForceOEMCP enforces conversion using the active
   Windows code page. It cannot select CP932. Keep SQLite text unchanged.
3. **Set the grid font.** In Capture check Session Log or enter
   `GetIniPath` in **View > Command Window**. Close Capture. Back up the
   active `Capture.ini` and copy it into a new private folder, for example
   `%LOCALAPPDATA%\CIS-JP-Font`. In this copy update the existing section
   or add it once. Preserve other keys and the file encoding.

   ```ini
   [CIS Spreadsheet]
   Font=MS UI Gothic
   Size=14
   ```

   Size 14 was verified. For a compact grid try `Size=10` and recheck
   the descriptions. Keep MS UI Gothic. In our comparison, switching
   to Meiryo UI brought back garbled Japanese and Cyrillic text.
4. **Load the copy.** Close other Capture instances. In **Win+R** use the
   following command, adjusting the executable path for your installation.
   Pass the **directory** to `-i`. Capture appends `Capture.INI` itself.

   ```text
   "C:\Cadence\SPB_25.1\tools\bin\Capture.exe" -i "%LOCALAPPDATA%\CIS-JP-Font"
   ```

   Verify the folder using `GetIniPath` before opening a project.
   If ORCAP-5041 shows `Capture.ini\Capture.INI`, remove the file name
   from the argument. Do not edit the fallback file in the Windows folder.
5. **Verify and restore.** Select the test DBC in **Options > CIS
   Configuration**. In **CIS Explorer > Explore**, compare Description
   with known values. Check the grid itself, including kana and kanji.
   Restore the prior DBC before removing the temporary DSN. Close Capture
   and start it normally to return to the original profile.

| Symptom | What to check |
| --- | --- |
| Question marks in wizard text or data | Check the display language and active legacy code page. A font cannot recover text already substituted with question marks. |
| Menus read correctly but カナ looks like ƒJƒi in the grid | Verify the selected INI and the spreadsheet font. Check whether the grid size changed. |
| Even ASCII part numbers are blank | Check the DBC against the ODBC types. Both wide profiles showed empty fields in this test. |

**Checking search and spacing.** In CIS Explorer select **Query**,
set **Property** to Description and **Compare** to Contains, then enter
the text alone in **Value**. Clear the previous condition each time.
With UnicodeSearch off, the native grid returned the expected rows for
[twelve literal searches](tests/ORCAD-UNICODE-ACCEPTANCE.md#native-contains-results-on-alpha4)
including 電, コンデンサ and Резистор. The grid displayed Cyrillic letters
far apart. Both Резистор and the substring зис reached SQLite without
internal spaces and found the same row. Keep the stored spelling intact.

**Property Editor font experiment (inconsistent after restart).** In the private profile
from step 3 keep the CIS settings at size 14 and update or add the
following separate section once, with Capture closed.

```ini
[Spreadsheet]
Font=MS UI Gothic
```

Restart as in step 4. In Edit Properties select a different column
and check Description without editing it. In our [fresh profile test](tests/ORCAD-UNICODE-ACCEPTANCE.md#jp01-property-editor-font-result)
both 電子 10k and Резистор 10k were readable, with wide Cyrillic spacing.
Courier New produced garbled text. On reopening the original test
profile, MS UI Gothic also failed. A fresh size 10 profile failed too.
The INI setting alone was unreliable. Keep the original profile intact.

Hover over the value or select the cell without typing to check the text.
In the [two-part design](tests/ORCAD-UNICODE-ACCEPTANCE.md#saved-design-and-exports-on-alpha4)
the saved design, instance export and schematic BOM preserved both
CP932 descriptions. Avoid retyping a value based on the inactive cell alone.

**System-wide font substitutions (experimental).** On one Japanese
Windows test machine, both Capture grids displayed the two descriptions
after a reboot with four charset-specific substitutions in both registry
views. See the [test conditions and rollback limits](tests/ORCAD-UNICODE-ACCEPTANCE.md#jp01-system-font-substitution-trial).
This changes how other applications can display text. Leave working
systems alone. No registry change is required to run the ODBC driver.
After a second Windows startup, both previously saved descriptions and
a newly placed コンデンサ 10k were readable in inactive cells. This result
covers one CP932 installation. It does not establish the minimum set
of substitutions. Test the normal local fonts first. For multi-locale
testing, restore and verify the original settings before changing
languages. See the [repeatable test procedure](tests/ORCAD-UNICODE-ACCEPTANCE.md#switching-test-locales).

**Readable cells but garbled yellow tooltips.** The four substitutions
left both Property Editor tooltips garbled on RC1. In the
[seven-entry test](tests/ORCAD-UNICODE-ACCEPTANCE.md#japanese-tooltip-repeat-and-rollback)
both `電子 10k` and `Резистор 10k` displayed correctly in the cells and
tooltips. The [font guide](CAPTURE-LOCALES.md#font-trials) gives the
exact values and rollback steps for a disposable test system. Use the
default `tips` profile for this check. The four-entry `base` profile covers
idle cells only.

These results cover the tested CP932 inputs. Case folding, unrestricted
Unicode and database writes require separate checks. With StrictOEMCP
off, conversion can silently substitute characters. Verify round trips
before permitting writes.

### Simplified Chinese in Capture CIS (CP936)

On Capture 25.1 x64, all eight test rows displayed correctly and all
six Contains queries returned the expected results. Direct placement
through Z failed with ORCAP-2399 for R even with Normal selected.
The following workaround transferred Chinese and Cyrillic descriptions
in the Chinese interface.

Save work first. Capture warns that linking clears undo/redo history.
In a disposable project press P, place **RESISTOR** from **DISCRETE.OLB**
and press Esc. Right-click the new symbol and choose **Link Database
Part** (关联数据库 Component). Select the database row. In Update Symbol
leave graphic replacement unchecked. Verify the part number, value,
footprint and description in Edit Properties. The graphic remains
RESISTOR.Normal. Check symbol and pin compatibility before using an
existing graphic for another part.

See [CP936 reproduction and limits](tests/ORCAD-UNICODE-ACCEPTANCE.md#cn936-linking-an-existing-symbol)
for the test kit, exact settings and screenshot results.

### Traditional Chinese in Capture CIS (CP950)

On Windows with ACP 950 and Capture 25.1 x64, the catalog and all eight
Contains searches passed, including 功率 (Big5 A5 5C B2 76). Direct
placement with Z displayed 繁體測試 10k. Linking a placed R symbol with
Link Database Part displayed 電容器 10k. Both used R.Normal. The
[CP950 test record](tests/ORCAD-UNICODE-ACCEPTANCE.md#native-cp950-display-searches-and-property-transfer)
also confirms both descriptions byte for byte in the saved design.
Use a separate design for each legacy code page. Preserving the original
bytes does not guarantee correct display under another system locale.

### BIGINT options for Capture

Choose the scope of the mapping first. Neither method changes the SQLite schema.

* **Dedicated DSN** — enable **Compatibility → BIGINT as text** before
  creating or refreshing a DBC. This presents all declared BIGINT fields
  as text. With NoWCHAR enabled the SQL type is VARCHAR(20). Check the
  resulting DBC field type. The DSN cannot rewrite an existing cached DBC.
* **Selected fields in an existing DBC** — run **cis-dbc-gui.exe**, select
  the affected table and field pairs and save a new file. Keep the original
  DBC. Open the copy under **Options → CIS Configuration**. Start with the
  DSN checkbox off to leave the driver's metadata unchanged.

These are two ways to configure text mapping. They are not interchangeable
for every Capture operation. With a stale BIGINT mapping in the DBC,
the checkbox alone was not isolated in a successful test.

For large BIGINT identifiers in the list and **Derive New Database Part**,
use the [tested configuration](tests/ORCAD-UNICODE-ACCEPTANCE.md#derive-with-matching-text-metadata).

1. Close Capture. Use the [native DBC utility](tools/dbc/README.md) to map
   the affected BIGINT fields to VARCHAR(20) in a new DBC file. Keep ordinary
   INTEGER columns unchanged.
2. In the dedicated DSN select **Compatibility → BIGINT as text**. Leave
   **Always report BIGINT** off and save with **OK**. The OrCAD CIS preset preserves
   this separate checkbox. It defaults to off and affects all declared
   BIGINT columns on this DSN. Client-side sorting can change.
3. Reopen Capture, select the converted DBC in **Options → CIS Configuration**
   and check both the list and a derived part on a test database.

On alpha.375 and RC1 this preserved 9007199254740993 in the list, form and
stored integer. The list also showed 9223372036854775807 exactly.
The DBC mapping alone was sufficient to create a part with 2147483648,
but the list rounded larger integers and the derivation failed with
ORCIS-6245. See [BIGINT presentation](COMPATIBILITY.md#bigint-presentation)
and [GUI and command-line use](COMPATIBILITY.md#capture-dbc-utility).

### Windows interface language

Open **Settings** in the DSN editor, the connection prompt or
`cis-dbc-gui.exe`. Choose **Automatic** or select **English**, **Русский**,
**Deutsch**, **Español**, **日本語**, **简体中文** or **繁體中文**.
**Apply language** updates the current dialog and saves the preference
for the current Windows user, even if you subsequently cancel a DSN edit.
Other open windows pick up the change when reopened. The shared value is
`HKCU\Software\SQLiteODBC-CIS\UI\Language` (REG_SZ, `auto`, `en`, `ru`,
`de`, `es`, `ja`, `zh-Hans` or `zh-Hant`). Automatic follows the Windows
display language. Chinese uses Simplified for mainland China and Singapore,
Traditional for Taiwan, Hong Kong and Macao. Other unsupported display
languages fall back to English. No DSN change or restart is required. SQL keywords, option names,
driver diagnostics and system messages can retain their original language.

Changing this preference does not change the ANSI code page, connection
settings or the text display in client programs such as Capture CIS.
On [Windows alpha.6](tests/WINDOWS-ACCEPTANCE.md#native-windows-ui-results-on-alpha6)
Automatic selected English with a Korean (한국어) display language at
150% scale. Korean text in a database is independent of the seven
translations available for these dialogs.

#### Adding another Windows UI language

1. Append the language ID before `CIS_LANG_COUNT` and add a stable tag
   and native display name to `cisLanguages` in
   [cis_dialog.h](../sqliteodbc-0.99991/cis_dialog.h). Keep the existing
   order. Add the Windows display language mapping in `cisEffectiveLanguage`.
   Check sublanguages when regions use different scripts.
2. Append one UTF-8 source string to each row in
   [cis_strings.inc](../sqliteodbc-0.99991/cis_strings.inc). The two
   programs embed the same UTF-16 messages. There are no translation files
   to install. Preserve format arguments, line breaks, file globs, embedded
   NULs, SQL and option names. Keep tab and button labels short.
3. Extend the independent expected values in
   [the dialog checks](tests/test_windows_compatibility.py) and add LANGID
   examples to [the catalog test](tests/test_ui_languages.py). Run
   `python3 -B cis-fork/tests/test_ui_languages.py` from the repository
   root on Debian with a C compiler. Test the installed dialogs on Windows
   at normal and enlarged display scaling, including F1 help, confirmation
   prompts and unsaved edits. Ask a fluent reviewer to check the wording.

### Optional tools

Alpha.355 adds a **Choose Components** page. The x64 driver is required,
the SQLite console defaults to selected, and the independent WinAPI GUI
and CLI for DBC files default to unselected. Both DBC programs can also
run standalone. Use `DBC_WIN32=1` for a portable 32-bit pair targeting
XP. Linux has a GTK 3 GUI and a separate CLI. These converters have
no Python runtime dependency. Driver and SQLite behavior are unchanged.

Alpha.356 keeps the previous component selection when a [scripted
upgrade](#updating-the-windows-acceptance-station) starts from alpha.355
or later in this series. Review or change it in **Choose Components**.
Fresh installations retain the defaults above. Existing DSNs stay in place.

## Why this fork exists

OrCAD Capture CIS uses SQLColumnsW with SQLBindCol(SQL_C_CHAR) for metadata. With OEMCP=0, upstream returns UTF-8 bytes for this buffer; an ANSI CP1251 client reads mojibake. With OEMCP=1 on the measured system (ACP=1251, OEMCP=866, Russian thread locale, ANSI file APIs), the same upstream path produces the correct CP1251 bytes. The SQLite database remains UTF-8. `NoWCHAR=0` worked for metadata; no SQL type remapping is necessary.

## Experimental Unicode comparison

The bundled Windows and Linux CIS drivers register `CIS_NOCASE_U16_0`
on each ODBC database connection. It uses Unicode 16.0.0 default full
case folding, independent of the system locale. The default settings
preserve SQLite's `BINARY`, `NOCASE`, `LIKE`, `LOWER` and `UPPER`.

```sql
SELECT 'Резистор' = 'резистор' COLLATE CIS_NOCASE_U16_0;
-- 1
SELECT 'ЁЖ' = 'ёж' COLLATE CIS_NOCASE_U16_0;
-- 1
```

The collation orders folded code points. Starting in 0.12.0-alpha.6,
[Unicode query options](unicode/README.md#search-and-sorting-options-in-0120-alpha6)
include opt-in NFC for ordinary LIKE in read-only search, NFKC and NFKD,
Turkish, Azerbaijani and Lithuanian casing and linguistic ORDER BY keys
on systems with ICU.

For pattern matching use the explicit function `cis_like_u16_0(pattern, value[, escape])`, e.g. `SELECT cis_like_u16_0('%ёж%', 'Резистор ЁЖ');` (returns 1). The ordinary `LIKE` operator is unchanged by default. `%` matches zero or more original Unicode scalars; `_` matches one. Literal runs use full folding, without splitting a source scalar at a wildcard boundary. See the Unicode README for limits and precise semantics. The explicit functions `cis_casefold_u16_0(text)`, `cis_lower_u16_0(text)` and `cis_upper_u16_0(text)` perform full locale-independent Unicode 16.0 case conversion. They preserve embedded NUL, return NULL for NULL and reject malformed UTF-8. One-argument lowercase includes contextual Greek final sigma and uses language-independent rules. The standard built-ins remain unchanged by default. The bundled SQLite CLI now registers the same collation and explicit functions for every database connection, without loading an external extension. Do not persist custom indexes or schema declarations in a shared production database until all writing clients support the same versioned collation. Explicit query use on test copies is recommended. The Unicode data license is distributed as `UNICODE-LICENSE.txt`. See `cis-fork/unicode/README.md` in the source tree for provenance and test commands.

For descriptions with mixed composed and decomposed text, see
[search across writing systems](unicode/INTERNATIONAL.md#search-across-writing-systems).
The examples cover canonical caseless equality and a Vietnamese Contains
filter. Keep exact part numbers under BINARY comparison.

### Explicit Unicode normalization in 0.7.0-alpha.5

Use `cis_nfc_u16_0(text)` for canonical composition and
`cis_nfd_u16_0(text)` for canonical decomposition. Both functions use
Unicode 16.0.0 in the ODBC driver and bundled CLI. For example, this
query compares precomposed ё with е followed by a combining diaeresis.

```sql
SELECT cis_nfc_u16_0(char(1105)) = cis_nfc_u16_0(char(1077, 776));
```

The result is 1. Normalize both sides explicitly where needed. The
functions preserve case, accents and embedded NUL, propagate NULL and
reject malformed UTF-8. They perform no compatibility folding. Output
is subject to the SQLite value length limit.

Existing data, indexes, collations, case conversion, LIKE, UnicodeSearch
and full-text tokenization keep their previous behavior. No DSN change
or migration is required. Use the functions in direct queries only.
Applying a function to a column can prevent an ordinary index lookup.

### DSN Unicode search preview (alpha.5)

Enable **Compatibility → Unicode search (read-only)** in the Windows DSN
dialog or set `UnicodeSearch=1` in a named Linux .odbc.ini section
([Linux instructions](packaging/LINUX.md#experimental-unicode-search)).
The default is off. The driver asks the profile provider on each new connection.
An incoming connection string cannot override it. Reconnect after edits.
On Linux, the system installer library can cache an externally edited
profile. Restart the client or use separate DSNs for comparisons.
This mode substitutes Unicode LIKE, LOWER and UPPER for direct SQL queries
and preserves NOCASE and BINARY. Explicit versioned functions remain
available in both modes. CLI behavior is unchanged.

In 0.12.0-alpha.6, enable `UnicodeSearchNFC=1` in the same saved DSN
to normalize ordinary LIKE patterns and values. This option defaults
to off. Disabling `UnicodeSearch` keeps the saved NFC choice inactive.
The connection string cannot override either setting. See the
[examples and restrictions](unicode/README.md#normalize-ordinary-like-in-one-dsn).

**For testing only, on an isolated copy of a database.** The driver opens the main database read-only, rejects nonempty LoadExt, AttachAs and JournalMode, and blocks writes, DDL (including temporary tables), ATTACH and mutable PRAGMAs. A conservative scan of stored schema SQL rejects any occurrence of `like`, `lower` or `upper` (including unrelated names/comments). Do not use a database whose schema other processes can change while this mode is active. This is not a general ODBC read-only security feature or an automatic migration of expression indexes. Clients that need temporary tables or writes can fail in preview mode. Test database still checks only database readability, not preview compatibility. The regular read/write path is unchanged; disable the option and reconnect to restore upstream behavior. See `cis-fork/unicode/README.md` for details and focused tests.

## Windows configuration

The **Compatibility** group includes ForceOEMCP, StrictOEMCP, UnicodeSearch, UnicodeSearchNFC and the Windows CatalogMode selector: Standard (no catalog), Main catalog, or Auto (legacy Excel/MS Query detection). Newly created DSNs default to Standard; missing CatalogMode on old DSNs retains Auto. Explicit CatalogMode in a connection string overrides the stored selection for that connection. The full application compatibility policy and acceptance steps are in the source tree at `cis-fork/COMPATIBILITY.md`.

1. Install the CIS driver for your application architecture. Keep the original Werner driver if you use it.
2. On 64-bit Windows, open `%SystemRoot%\System32\odbcad32.exe` for x64 clients or `%SystemRoot%\SysWOW64\odbcad32.exe` for x86 clients. Create a **new, unique User DSN** using `SQLite3 ODBC Driver (CIS fork)`. For testing choose `TEST_CIS_FORK` and a copy of your database. Do not give a user and system DSN the same name.
3. On **General**, browse to an existing test database. Select **Do not create database** and **Open read-only** for a browsing test. Use **Test database** to check readability.
4. On **Compatibility**, select the preset for the client. Review its preview and choose **Yes**. Use Standard Unicode for Unicode applications or Legacy ANSI for applications using the Windows ANSI code page. Choose OrCAD CIS only on a dedicated DSN after reviewing the write policy. Altium Designer (DbLib) uses native BIGINT.
5. Save with **OK**, reopen the DSN and check the individual values. **Custom** is expected on reopening. Restart the client to establish a new connection. For a Capture test, select a DBC matching that DSN and check actual rows.

Starting in 0.12.0-alpha.1, Windows clients can request `OEMCP=1;StrictOEMCP=1;` to reject lossy SQL_C_CHAR data conversion with SQLSTATE 22018. In 0.12.0-alpha.2 use **Compatibility → Reject lossy conversion (StrictOEMCP)** in Setup or the connection prompt. It defaults to off. Setup saves the DSN choice. The prompt affects only the current connection. Use SQL_C_WCHAR for the full repertoire. On a truncated CHAR read retry with a larger buffer if the next complete character did not fit.

The `ForceOEMCP` flag is a registered DSN policy, not a connection-string option. With the flag set to 1, the driver enables existing OEMCP conversion even when an incoming connection string says OEMCP=0. The effective OEMCP value is used in the returned connection string. With the flag absent or zero, existing upstream precedence is retained. SQLConnect and SQLDriverConnect paths are covered; the regular connection prompt remains unchanged. This does not force CP1251 on non-Russian systems, change Unicode SQL types, or modify SQLite storage. The upstream conversion still uses its original Windows code-page selection logic. Characters outside the chosen ANSI code page may be lost; use WCHAR clients for full Unicode.

The DSN editor has General, Compatibility, Advanced, SQLite Engine, Metrics and Diagnostics tabs.
Hover over a setting or focus it and press F1 for help. Use the arrow keys
on the tab strip to change pages. Default sets the lock timeout to 100000 ms.
The Diagnostics page shows the driver bitness and Windows ANSI and OEM code
pages of the configuration process. A client's thread code page may differ.
Description uses the existing `Description` profile key. The
interactive connection prompt applies connection options and leaves the
registered DSN alone. See [alpha.14 acceptance](https://github.com/Igorbunow/sqliteodbc-cis/blob/experimental/unicode-search/cis-fork/tests/WINDOWS-ACCEPTANCE.md#alpha14-dsn-dialog).

### Incremental BLOB writes in 0.7.0-alpha.7

Enable **Incremental BLOB I/O** on SQLite Engine and **Strict data lengths**
on Compatibility (`IncrementalBlob=1;StrictDataLength=1;`). Both default
to off. Send one binary parameter with `SQL_LEN_DATA_AT_EXEC(bytes)`
and `SQLPutData`. The driver can write directly to a declared BLOB in
a simple rowid table, for example `UPDATE files SET payload=? WHERE id=1`
or `INSERT INTO files(id,payload) VALUES(1,?)`. The key can also be a
bound integer. Unknown lengths, ordinary length hints, indexes, triggers,
CHECK constraints and more complex SQL keep the buffered path.

The first chunk can take a write lock and report SQL errors. Finish
promptly with `SQLParamData` before using this connection for other
work. On cancellation close or reuse the statement promptly to release
the lock. In manual commit mode the application still ends the transaction.
See [write rules and limits](ODBC_API.md#incremental-blob-writes).

### Incremental BLOB reads in 0.7.0-alpha.6

Enable **Incremental BLOB I/O** on the SQLite Engine tab or set
`IncrementalBlob=1` in a DSN or connection string. The default is off.
Use a forward-only cursor (for example, `StepAPI=1`) and fetch one row
at a time. Select a single declared BLOB from an ordinary main table
by rowid or its INTEGER PRIMARY KEY alias. Bind the key as an integer
or use a decimal integer literal.

```sql
SELECT payload FROM files WHERE rowid = ?;
```

Use SQLGetData with SQL_C_BINARY until SQL_SUCCESS. A zero-size probe
reports the remaining byte count without consuming data. On 01004 the
indicator includes the bytes delivered in this call. A complete binary
transfer releases the reader. Close a partial result promptly. A reader
can delay writers in rollback journal mode or hold a WAL snapshot.
Updating the row on the same connection can invalidate an open handle.
After a read error, discard the partial value and reopen the cursor.

Expressions, joins, views, WITHOUT ROWID tables, scrollable cursors,
UnicodeSearch and other ineligible queries keep the buffered path.
Non-binary conversion can still allocate the entire hexadecimal value.
Alpha.6 kept all writes buffered. No database migration is needed.

### SQLite Engine settings in 0.7.0-alpha.4

The **SQLite Engine** tab in the Windows DSN editor and connection prompt
controls a single SQLite connection. Leave fields blank for SQLite defaults.
The same names work in a connection string. Explicit values override the
DSN. An explicit empty value clears an inherited setting for that connection.
Reconnect after editing a saved DSN.

| Option | Accepted values and units |
| --- | --- |
| `CacheSize` | −2147483647 to 2147483647. Positive values set a target in main database pages. Negative values specify KiB. Zero sets a zero target. Actual memory usage can differ. |
| `MmapSize` | Maximum mapped bytes for the main file. Zero disables mapping. The bundled x64 limit is 68719476736. A positive value requires a file that supports mapping. |
| `TempStore` | Default, File or Memory, also 0, 1 or 2 respectively. Memory can increase memory use for large sorts. |
| `MaxSQLLength` | 1 to 1000000000 bytes of SQLite SQL text after translation. |
| `MaxValueLength` | 30 to 1000000000 bytes. Limits strings, BLOBs and the encoded row, including overhead. |
| `MaxVariableNumber` | 0 to 32766. Highest SQLite parameter number. Zero prevents parameter binding. |
| `WalAutoCheckpoint` | 0 to 2147483647 WAL pages. Zero disables automatic checkpoints and can let the WAL grow. This setting does not enable WAL. |
| `JournalSizeLimit` | −1 for unlimited or 0 to 9223372036854775807 bytes. Controls journal retention after reset, including WAL reuse. Zero requests truncation. |

Use at most 19 characters for a decimal integer, including any minus
sign. Omit separators, suffixes and plus signs.
For example, `CacheSize=-8192;TempStore=Memory;MaxVariableNumber=2000;`
requests an 8 MiB cache target, memory for temporary storage and up to
2000 parameters. Check memory use with several connections. Small limits
can prevent metadata queries and other driver operations. These options
leave JournalMode and SyncPragma unchanged. Read-only connections retain
their access restrictions.

### Query metrics in 0.7.0-alpha.3

On the **Metrics** tab in the Windows DSN editor or connection prompt,
select **Collect query metrics**. Leave **Output folder** empty to use
the user's temporary directory, or enter an existing writable directory
with an absolute drive path. Save and reconnect. Collection defaults to
off. The equivalent connection options are `QueryMetrics=1` and
`QueryMetricsDir=C:\Logs`. An explicit `QueryMetrics=0` overrides a
saved setting. An empty `QueryMetricsDir=` selects the default folder.

Each connection creates a new `cis-metrics-*.csv`. The driver never
appends to an existing file. Reports contain timing, row counts,
SQLite statement counters and cache activity. SQL, bound values, paths
and names are excluded. Keep TraceFile off to avoid recording SQL in
a separate trace. Use a private folder, limit collection to a test
session and remove reports when finished. Reports are flushed on every
record and remain after disconnect. They can grow during long sessions.

An unavailable folder disables collection for the connection with a
warning. No alternate folder is used. Later write failures stop logging
without retrying the SQL. Check the CSV after testing. For StepAPI the
elapsed interval includes time the application spends between fetches.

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

### Test selection

The [Linux full regression](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0120-rc1-full-regression)
and [Windows upgrade](tests/WINDOWS-ACCEPTANCE.md#windows-0120-rc1-acceptance)
used local 0.12.0-rc.1 packages from `4aa5957`. The Windows transition
scripts are pinned separately at `32bcbf7`.

Check the version in `build-info.txt` alongside the source commit and
hashes. The [combined Windows alpha.6](tests/WINDOWS-ACCEPTANCE.md#windows-0120-alpha6-unicode-queries)
was built locally from `f93edb0` with `CIS_BUILD_VERSION=0.12.0-alpha.6`.
The [ten Linux test.7 packages](unicode/INTERNATIONAL.md#linux-unicode-matrix-for-test7)
used `8258f96` with `CIS_BUILD_VERSION=0.12.0-test.7`. At those commits
`cis-fork/VERSION` still contained `0.12.0-alpha.5`. A build using the
default name alone cannot identify either tested package.

Use the bundled manager for both development and release acceptance.
Reserve `--manager system` for a specific investigation such as a new
distribution manager, a reported incompatibility or a changed patch.
Keep the strict result and the exact diagnostic comparison separate.

| Check | Routine changes | Release qualification |
| --- | --- | --- |
| Linux amd64 and i386 glibc | 15 strict suites | Full regression and deployment |
| Other Linux targets, including all musl | Express | Full regression and deployment |
| Windows laptop | Installed x86/x64 clients and 38 x64 stages | Same, then live CAD on the draft |
| Separate Windows x64 build | Build, PE checks and short Wine probe | Include the full installer tests |

For a local Linux build run this in matching userspace, with `target`
such as `i386` or `arm64-musl`, `out` the extracted package and
`commit` its source revision. For regression on a system without
SQLite 3.46.1 append `--fixture` and the pinned database path.

~~~bash
bash cis-fork/packaging/ci-linux.sh --check routine "$target" "$out" "$commit"
~~~

Choose `express` instead of `routine` for the relocated package test
only. It checks manager selection, ABI, exports, connections, Unicode,
BIGINT, read-only access and transactions. Choose `full` for the 15
suites on any target. Run deployment separately as described below.
The packaging workflow uses isql and CLI readback on cross-built
targets without target Python. Complete release coverage there in
matching userspace. The experimental platforms still require native
qualification before their status can change.

For a local Windows package use the existing Wine test with
`--express-x64`. It creates a temporary prefix and checks the x64
CLI and direct Unicode ODBC client, database contents and metrics.
Supply the paths to the Wine loaders and server for the same build.

~~~bash
timeout -k 2s 58s python3 -B cis-fork/tests/test_wine_installer.py "$out" \
  --commit "$commit" --express-x64 --wine "$wine" --wine64 "$wine64" --wineserver "$server"
~~~

The express budget per built target is 60 seconds including two
seconds for termination. A timeout fails the check. Builds and
downloads are timed separately. For 0.11.0 the release profile is
`full`. The 0.10.0 exception reused the full
[RC1 results](tests/DIAGNOSTIC-ACCEPTANCE.md#local-linux-acceptance-for-0100-rc1)
for unchanged code and exercised the final Linux packages with
`express`. Keep the installed Windows draft acceptance.

### Linux amd64 test build

Use a Git checkout, Bash, GCC, GNU binutils, Python 3, dpkg and
unixodbc-dev. Install autoconf, automake, libtool, libltdl-dev, patch,
xz-utils and curl for the private manager. The build fetches two
SHA-256 pinned source archives from Debian. For offline builds set
CIS_UNIXODBC_SOURCES to the absolute directory containing both files
listed in tools/unixodbc/sources.sha256. The package tests send UTF-8 through unixODBC ANSI calls.
Run them in a UTF-8 locale (for example, `export LC_ALL=C.UTF-8` in the
test shell). From the repository root, choose a new output directory.

~~~bash
out=dist/cis-linux-amd64-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-linux-amd64.sh "$out"
python3 -B cis-fork/tests/test_linux_package.py "$out" --commit "$(git rev-parse HEAD)"
~~~

The build verifies the bundled SQLite files and Unicode tables offline.
The versioned shared object and the CLI link the same engine and Unicode
objects. The driver exposes only ODBC symbols. The package contains
SHA256SUMS, build-info.txt, a read-only profile example, licenses and
[usage notes](packaging/LINUX.md). Existing output directories are refused.
The optional --commit check expects clean build inputs from that revision.
Omit it when trying uncommitted changes. The package test relocates a
copy and uses temporary private profiles and databases. It checks ELF
dependencies, direct wide calls, unixODBC A/W and CLI interoperability.
It also checks the [UnicodeSearch preview](#dsn-unicode-search-preview-alpha5)
and ordinary connections on the same handles. No files are installed.

For the full regression use Python with a matching pyodbc build.
See the [ARMv7 client requirement](#armv7-pyodbc-client) before testing
fast_executemany on that target.
The existing suites write evidence under cis-fork/tests/logs and expect
simple ASCII paths. Python linked with SQLite 3.46.1 can generate the
pinned FTS fixture. Otherwise append `--fixture /path/to/legacy.db`
with that same fixture. The runner completes all 15 suites and returns
a failure if any suite fails.

~~~bash
python3 -B cis-fork/tests/test_linux_package.py --manager bundled "$out" --commit "$(git rev-parse HEAD)" --regression
~~~

The strict regression with the packaged manager requires zero exceptions.
Only for manager investigations, run the strict comparison separately.

~~~bash
python3 -B cis-fork/tests/test_linux_package.py "$out" --regression --manager system
~~~

Both test_linux_package.py and test_linux_deployment.py default to
`--manager bundled`. Each logs the loaded library path and SHA-256.
Choose `--manager system` for the distribution's libodbc.so.2. The strict
system regression reports 42 ANSI message field failures on the
tested unixODBC 2.3.11, 2.3.12 and 2.3.14 libraries. The
[manager conversion test](tests/DIAGNOSTIC-ACCEPTANCE.md#unixodbc-message-conversion)
isolates the problem to the ANSI handling of SQL_DIAG_MESSAGE_TEXT.
Use SQLGetDiagRec or SQLGetDiagRecA for the tested ASCII messages.
Prefer SQLGetDiagRecW for Unicode text. For the separate
[compatibility check](tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision),
run the same suites with explicit reporting of the known paired result.

~~~bash
python3 -B cis-fork/tests/test_linux_package.py "$out" --commit "$(git rev-parse HEAD)" --regression --manager system --allow-unixodbc-ansi-field
~~~

### Linux i386 and musl test builds

The 0.10 development builds use the same bundled SQLite, Unicode tables
and private patched manager on all ten [Linux targets](packaging/LINUX.md).
Use the target's Python, pyodbc, libodbcinst and libltdl for runtime
checks. Use an independent prefix per architecture and libc.
A 32-bit process can run on an amd64 kernel with 32-bit support.

On Debian i386 use the [amd64 prerequisites](#linux-amd64-test-build)
and select i386. On Debian amd64 with multilib GCC and 32-bit glibc
development files, extract i386 unixodbc-dev, libodbcinst2, libodbc2,
libltdl-dev and libltdl7 into one directory. Set CIS_I386_ROOT to
that directory and optionally CIS_I386_CC to the multilib GCC executable
for the build only. Use a simple absolute path without spaces.

On Alpine use native build-base, bash, binutils, coreutils, git,
python3, linux-headers, autoconf, automake, libtool, unixodbc-dev,
patch, tar, gzip, xz, grep, sed, gawk and findutils. Provide curl or
the same pinned offline sources. Select amd64-musl on x86_64,
i386-musl on x86, arm64-musl on aarch64, armhf-musl on armv7 or
riscv64-musl on riscv64.

~~~bash
export LC_ALL=C.UTF-8
target=i386
out=dist/cis-linux-$target-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-linux.sh "$target" "$out"
python3 -B cis-fork/tests/test_linux_package.py "$out" --commit "$(git rev-parse HEAD)" --regression --manager bundled --fixture /path/to/legacy.db
~~~

For a new target without a prior build, check private deployment in a
temporary directory. This covers rejected installs, the active driver,
CLI readback, DSNs, removal and reinstallation. For later builds replace
`--first` with `--previous /path/to/earlier-package` to exercise upgrades
and rollback as well.

~~~bash
python3 -B cis-fork/tests/test_linux_deployment.py "$out" --commit "$(git rev-parse HEAD)" --manager bundled --first
~~~

Supply the pinned SQLite 3.46.1 test database on systems with a
different SQLite. The 32-bit tests use the maximum unsigned SQLULEN
for SQL_ATTR_MAX_ROWS and check the MmapSize ceiling of 2147418112 bytes.
JournalSizeLimit and BIGINT values still exercise 64-bit storage.

For an emulated arm64-musl build on Debian amd64 use the AArch64 GCC
cross compiler, musl-dev, binutils and qemu-aarch64. Set
CIS_ARM64_MUSL_ROOT to a private extracted Alpine aarch64 root with
musl, musl-dev, libtool and unixodbc-dev and their dependencies.
Use a simple absolute path without spaces. This mode adapts Debian's
musl-gcc specs in a temporary directory. It runs the CLI under QEMU
and records the target dependencies. Native acceptance remains separate.

### Linux ARMv7 and RISC-V test builds

Starting in 0.10.0-alpha.2, select armhf or riscv64 on native Debian,
or append -musl on Alpine. The targets are ARMv7-A hard float with
VFPv3-D16 and RV64GC with LP64D. Use the same prerequisites as for
the corresponding [i386 and musl builds](#linux-i386-and-musl-test-builds).
For example, the following commands cross-compile on Debian amd64.
Use one extracted target root per architecture and libc.

~~~bash
export LC_ALL=C.UTF-8
CIS_LINUX_ROOT=/path/to/debian-armhf bash cis-fork/packaging/build-linux.sh armhf
CIS_LINUX_ROOT=/path/to/alpine-armv7 bash cis-fork/packaging/build-linux.sh armhf-musl
CIS_LINUX_ROOT=/path/to/debian-riscv64 bash cis-fork/packaging/build-linux.sh riscv64
CIS_LINUX_ROOT=/path/to/alpine-riscv64 bash cis-fork/packaging/build-linux.sh riscv64-musl
~~~

The Debian cross toolchains are arm-linux-gnueabihf and riscv64-linux-gnu.
Install their matching compiler, binutils, cross libc development files
and QEMU user mode on the build host. For glibc extract the target
unixodbc-dev, libodbc2, libodbcinst2, libltdl-dev and libltdl7.
For musl also provide Debian amd64 musl-dev for its GCC specs and use
an Alpine target root as described above. The build records ABI flags,
checks all three binaries and exercises the CLI. Use a matching
interpreter and pyodbc for the full runtime tests. Always report
QEMU and native results separately. Use --first only when an earlier
build for that target is unavailable.

### ARMv7 pyodbc client

On both Debian armhf and Alpine armv7 the alpha.2 mixed-type array test
terminated in pyodbc 5.2.0 during fast_executemany. Use ordinary
executemany with `cursor.fast_executemany = False` for an affected
client. To test the complete suite including fast_executemany, select
a client with the upstream [alignment fix](https://github.com/mkleehammer/pyodbc/commit/3c3d53793bbe29837b20a8008fab0b3488dcc27c).
Changing libodbc does not replace pyodbc. No Python extension is
included in the driver package.

Use the exact revision for reproducibility. The test build reports
5.5.0, and the [5.5.0 tag](https://github.com/mkleehammer/pyodbc/blob/5.5.0/src/params.cpp)
still uses the previous layout. The following is a native build
example for a fresh private directory on the target. It requires
Git, C++, setuptools, Python development files and unixODBC headers.
The local alpha.2 runs used cross-compiled clients under QEMU.

~~~bash
client=$(mktemp -d) || exit 1
revision=3c3d53793bbe29837b20a8008fab0b3488dcc27c
git init -q "$client/src"
git -C "$client/src" fetch --no-tags --depth=1 https://github.com/mkleehammer/pyodbc.git "$revision" || exit 1
git -C "$client/src" switch --detach "$revision"
test "$(git -C "$client/src" rev-parse HEAD)" = "$revision" || exit 1
(cd "$client/src" && python3 setup.py build_ext --build-lib "$client/lib") || exit 1
export PYTHONPATH="$client/lib"
python3 -c 'import pyodbc, pathlib, os; p=pathlib.Path(pyodbc.__file__).resolve(); print(p); assert p.parent == pathlib.Path(os.environ["PYTHONPATH"]).resolve()'
~~~

Run the [package and deployment tests](#linux-i386-and-musl-test-builds)
in the same shell. Keep the exact source revision and extension SHA-256
with the logs. Select the client before starting Python. The test suite
continues to exercise both scalar and fast parameter binding.

### Linux arm64 test build

The [native alpha.2 results](tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
qualify ARM64 for RC testing with the packaged manager. The system
manager retains the same narrow exception as amd64. Use a clean Debian 13
checkout with the same prerequisites as the amd64 build. On native
arm64, use the following commands. The test interpreter, unixODBC,
driver and CLI must all target arm64. Use separate private prefixes.

~~~bash
export LC_ALL=C.UTF-8
out=dist/cis-linux-arm64-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-linux.sh arm64 "$out"
python3 -B cis-fork/tests/test_linux_package.py --manager bundled "$out" --commit "$(git rev-parse HEAD)" --regression
~~~

On Debian amd64, use the Debian AArch64 cross compiler, target libc
under /usr/aarch64-linux-gnu, binutils and QEMU user mode. Prepare a
private directory containing the extracted Debian arm64 unixodbc-dev,
libodbc2, libodbcinst2, libltdl-dev and libltdl7 packages from a verified package
index. Set CIS_ARM64_ROOT to that directory for the build only.

~~~bash
out=dist/cis-linux-arm64-$(cat cis-fork/VERSION)
CIS_ARM64_ROOT=/path/to/extracted bash cis-fork/packaging/build-linux.sh arm64 "$out"
qemu-aarch64 -L /usr/aarch64-linux-gnu "$out/sqlite3" -batch -init /dev/null :memory: 'SELECT sqlite_version()'
~~~

The cross-build records the compiler, cross libc, target headers and
library hashes in build-info.txt. It embeds no path to that directory.
Test the resulting package using ARM64 Python and unixODBC. An emulated
run also needs the target libraries in the guest search path and support
for running target subprocesses. Record emulated results separately.
An amd64 Python process cannot load the ARM64 driver.

### Native ARM64 acceptance on GitHub

The separate [ARM64 workflow](../.github/workflows/linux-arm64-acceptance.yml)
uses GitHub's [ubuntu-24.04-arm runner](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and a Debian 13 container. A push to `development/0.9.0` must change that
workflow file and the head commit message must contain `[arm64-check]`.
Documentation-only commits do not run the job. To repeat the exact
revision, use Re-run jobs on the original Actions run. This test uses
read-only repository permissions and creates no release, tag or system DSN.

1. Check the runner, kernel, Debian userspace and native compiler for
   ARM64. Record the commit, versions, build details and manifest hashes.
   Cross compilation and QEMU are outside this check.
2. Build the candidate using the version in cis-fork/VERSION and bundled
   SQLite. Reuse the verified unixODBC sources for a second native build
   with the suffix `.test.1`. This control exercises switching on the
   same revision before the first stable ARM64 release.
3. Run the full [Linux package tests](#linux-arm64-test-build) in strict
   mode with each manager. Exercise the private [deployment check](#linux-deployment-check)
   with both choices. Require the installed manager path and matching
   hashes across activation and rollback when using the bundled manager.
4. After a system regression failure, run a separate comparison with
   `--allow-unixodbc-ansi-field`. The original strict step stays failed.
   Review both logs and the individual diagnostics before deciding on
   any exception. The bundled run always requires zero exceptions.
   The [first native run](tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
   records the accepted system limitation and the strict failure.
5. Check integrity and foreign keys on disposable copies of retained
   databases using the control CLI. It registers the CIS collation
   used by the normalization index. Download `arm64-acceptance-RUN-ATTEMPT`
   from the run within 14 days for the evidence. The artifact includes
   build and test logs, manifests and diagnostics. It excludes packages
   and test databases.

### Linux deployment check

Use a different verified build of the same architecture as the previous version.
Run from the build checkout with pyodbc available. This test runs the
packaged [deployment helper](packaging/deploy-linux.py) in a temporary
private directory. It starts fresh clients, checks the loaded library,
tests the paired CLI and compares database and DSN hashes through
upgrade, rollback, removal and reinstall. Each client checks the
manager path in /proc/self/maps. With `--manager bundled`, active
versions that ship a manager use `current/cis-odbc` and the installed
library must match the package hash. Older versions and probes without
a driver use the manager selected from the candidate. With
`--manager system` every probe uses the system manager. Failure tests
modify only disposable copies and include a manager for the wrong CPU.

~~~bash
python3 -B cis-fork/tests/test_linux_deployment.py "$out" --commit "$(git rev-parse HEAD)" --previous /path/to/extracted/previous
~~~

Use the build commit in the test commands if the checkout has moved.

### Windows ARM64 test build

For 0.10.0-alpha.3 use the [verified ZIP from efa0932](tests/WINDOWS-ACCEPTANCE.md#windows-arm64-alpha3).
The initial cc4363f package has a DBC startup failure on Windows.

The [standalone ARM64 test package](packaging/WINARM64.md) remains
available for tests without registration. The [combined installer](#combined-windows-installer)
includes ARM64 from 0.10.0-alpha.4. Use the client
process architecture to select the driver. This build shares the
driver, SQLite flags, Unicode tables and DBC sources with the other
Windows targets. It uses the UCRT toolchain from [LLVM-MinGW](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261215).

Use a clean checkout on Debian amd64 with Bash, GNU make, Python 3,
icoutils, zip, xz-utils and Git. Download and verify the compiler in
a new directory. The build itself uses only local files.

~~~bash
set -euo pipefail
tools=$(mktemp -d)
name=llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64
curl -fsSL "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/$name.tar.xz" -o "$tools/$name.tar.xz"
echo "7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  $tools/$name.tar.xz" | sha256sum -c -
tar -C "$tools" -xf "$tools/$name.tar.xz"
export PATH="$tools/$name/bin:$PATH"
out="$PWD/dist/cis-winarm64-$(cat cis-fork/VERSION)"
bash cis-fork/packaging/build-winarm64.sh "$out"
(cd "$out" && sha256sum -c SHA256SUMS)
~~~

The script checks ARM64 PE headers, DLL exports and imports, dialogs,
version strings and the SQLite source ID. The ZIP contains the DLL,
SQLite CLI, DBC command line and GUI programs, documentation, licenses
and checksums. The separate ARM64 client retains the shared test name
`win32-abi.exe`. Its PE machine is checked before execution.

On Windows 11 ARM64 use Python 3 and the same source revision. Verify
the ZIP and client against the build's SHA256SUMS before extracting
to a fresh directory. Run the following from the checkout, with
`$out` set to the transferred output directory and `$revision` set
to the full build commit. Use the verified probe SHA-256 for `$hash`.

~~~powershell
python -B cis-fork/tests/test_winarm64.py "$out/package" --commit $revision --probe "$out/win32-abi.exe" --probe-sha256 $hash --manager
~~~

The default probe mode loads the DLL directly. Adding `--manager`
also tests ANSI and wide connections through the system manager
using a volatile HKCU profile and a process-local registry mapping.
Each case checks cleanup, the loaded path, SQLLEN, BIGINT, rollback,
Unicode, interrupted BLOB transfer, catalogs, metrics and independent
database readback. No driver installation is required.

For emulation supply `--wine /absolute/path/to/launcher` on Linux.
Use a separate ARM64 Wine prefix, a UTF-8 locale and QEMU user mode
with `QEMU_CPU=cortex-a72`. The launcher receives an absolute host
executable path followed by its arguments. Expose the temporary
working directory inside Wine and run the file by basename there.
Wine and native Windows manager results are recorded separately.

### Windows x86 test build

On Debian 13 use the i686 MinGW GCC and binutils, icoutils, Bash,
GNU make and Python 3. Build in a fresh directory from a clean checkout.
The script uses the bundled SQLite source and the same engine object
for the DLL and CLI. It checks the PE machine, imports, ODBC exports,
dialogs, version and source ID before copying the package.

~~~bash
out=dist/cis-win32-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-win32.sh "$out"
python3 -B cis-fork/tests/test_win32_package.py "$out" --commit "$(git rev-parse HEAD)"
~~~

To compare **all** named exports and both dialog resources, append
`--x64 /path/to/v0.7.0` with the accepted x64 DLL and CLI. The verifier
checks both reference hashes. Keep the [test package](packaging/WIN32.md)
separate from the installed x64 driver.

The direct test uses a separate x86 client. Build it outside the package.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -s -o dist/win32-direct.exe cis-fork/tests/win32_direct.c
sha256sum "$out/SHA256SUMS" dist/win32-direct.exe
~~~

Run `test_win32_engine.py` with the package path, the manifest digest,
the probe path and the probe digest. On Debian set WINEARCH=win32 and
a private WINEPREFIX, then run from the build checkout.

~~~bash
python3 -B cis-fork/tests/test_win32_engine.py --package "$out" \
  --manifest "$(sha256sum "$out/SHA256SUMS" | cut -d' ' -f1)" \
  --probe dist/win32-direct.exe --probe-sha256 "$(sha256sum dist/win32-direct.exe | cut -d' ' -f1)" \
  --wine /usr/lib/wine/wine
~~~

On Windows omit `--wine`. Python starts separate x86 programs and can
itself be 64-bit. The test logs engine inventories under the scripts'
logs directory. It uses a temporary database and loads the driver
directly. Windows Driver Manager and installer acceptance remain separate.

### Windows x86 ODBC checks

Keep the same verified x86 package for this test. The [client](tests/win32_abi.c)
loads that DLL directly by default. The [runner](tests/test_win32_abi.py)
checks its full path and hashes, starts a new 32-bit process for each
case, and saves the synthetic databases, metrics and log under
`tests/logs/<UTC run>`. From the same build checkout and isolated Wine
environment used above, run the following commands.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -s \
  -o dist/win32-abi.exe cis-fork/tests/win32_abi.c -ladvapi32
python3 -B cis-fork/tests/test_win32_abi.py --package "$out" \
  --manifest "$(sha256sum "$out/SHA256SUMS" | cut -d' ' -f1)" \
  --probe dist/win32-abi.exe --probe-sha256 "$(sha256sum dist/win32-abi.exe | cut -d' ' -f1)" \
  --wine /usr/lib/wine/wine
~~~

On Windows omit `--wine` and use the independently supplied SHA-256
values for both the probe and the package manifest. The direct test
uses the DLL's wide entry points and makes no registry changes.

The optional `--manager` flag adds wide and ANSI cases through 32-bit
`odbc32.dll`. Each managed process creates a new volatile
`HKCU\Software\CIS_Test_<pid>_<tick>` subtree with the path to the test
DLL. It temporarily uses that subtree as its own view of HKLM. It restores
the mapping, deletes the temporary subtree and verifies removal on return,
including after an ODBC failure. An abnormal exit can leave the volatile
subtree until restart. No system driver installation, DSN or elevation
is involved. ANSI calls use the unsuffixed ODBC text functions.
[Wine results](ROADMAP.md#2-windows-x86) and native Windows results
are tracked separately.

### Combined Windows installer

The 0.11.0 installer contains x86, x64 and
ARM64. Use a clean checkout on Debian with the two MinGW GCC toolchains,
the i686 C++ compiler (g++-mingw-w64-i686-win32), NSIS, wrestool, zip and 7z.
Prepare the [LLVM-MinGW compiler](#windows-arm64-test-build) for ARM64.
Keep the GCC toolchains first on PATH. Set CIS_LLVM_MINGW_BIN only for
the ARM64 stage. The local build uses bundled SQLite. It checks
the matching driver versions, exports, dialogs, machine types and every
embedded program and document against the staged files.

~~~bash
CIS_LLVM_MINGW_BIN=/path/to/llvm-mingw/bin bash cis-fork/packaging/build-windows.sh
~~~

| Windows host | Fresh 64-bit choice | Alternative | Independent option |
| --- | --- | --- | --- |
| Windows 11 ARM64 | ARM64 | x64 for emulated applications | x86 |
| Windows 10 ARM64 | ARM64 | None | x86 |
| Windows x64 (7 RTM or later) | x64 | None | x86 |
| Windows x86 (7 RTM or later) | None | None | x86 only, unverified |

The installer and its plug-ins are x86. A native OS query selects the
registry view even under emulation. If IsWow64Process2 is unavailable,
setup uses GetNativeSystemInfo. **Show all architectures** exposes the
complete list on the Drivers and tools page. Unavailable or conflicting
choices are disabled. Showing them does not override the OS, the
existing installation or the one-driver-per-registry-view rule.

Windows 7 RTM (6.1, no service pack required by the version check)
is the x86/x64 target. This is a build and import check. Qualification
on real Windows 7 remains open. The stock engine uses
[TryAcquireSRWLockExclusive](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-tryacquiresrwlockexclusive)
for the nonblocking [mutex try](https://sqlite.org/c3ref/mutex_alloc.html).
The x64 shell resolves the precise clock at runtime. Windows 7 uses
GetSystemTimeAsFileTime with coarser timer resolution. The driver is
unaffected. The build checks the installer, plug-ins, drivers and tools
for known newer imports and validates the PE subsystem versions.

On Windows on Arm, [x64 and ARM64 share the 64-bit registry](https://learn.microsoft.com/en-us/windows/arm/apps-on-arm-x86-emulation).
The driver name is the same, so select one 64-bit version for your
applications. Select x64 for emulated x64 CAD clients. Switching an
installed 64-bit driver requires removing it first. You can leave x86
installed. Check DSN settings after switching architectures, especially
when a profile specifies an absolute driver path.

The unsigned local installer is `sqliteodbc-cis-windows-<version>.exe`
in `dist/cis-windows-<version>`. Check the manifest against a trusted
digest before use. For the signed release packages see [Start here](#start-here).

1. Close ODBC clients and CIS tools. An existing standalone x64
   installation must be removed with its own uninstaller before the
   combined package can take ownership. Keep the recovery installer,
   DSNs and databases. Never store user files in the installation folder.
2. Choose the architecture of each application. Fresh Windows x64 setup
   selects x64 and the SQLite CLI by default. Select x86 for 32-bit
   clients or select both. Each optional tool is installed for each
   selected driver. On a 32-bit system only x86 is selectable. Native 32-bit
   Windows support remains unverified.
3. Starting with **0.9.0-rc.2**, select an empty, dedicated folder on
   a fixed local drive. The default is `SQLiteODBC-CIS` under native
   Program Files. The selected architecture subfolders have separate DLLs and
   tools. To move an installation, uninstall and reinstall. Avoid
   redirects, network locations, Windows itself and paths over 185
   characters. The ODBC name remains `SQLite3 ODBC Driver (CIS fork)`.
4. If any tool is selected, choose shortcuts on the public desktop
   and/or under the common Start menu. Enter a relative menu folder
   such as `Development\SQLite ODBC CIS`. Shortcuts include the
   architecture. Leave the checkboxes clear to skip integration.
5. PATH is optional for the user running setup and for all users
   independently. If UAC requests different credentials, the user
   setting belongs to the elevated account. Use a location protected
   against writes by other users for machine PATH. With both drivers,
   the 64-bit build is preferred unless **Prefer x86** is checked. Only one tool
   directory is appended per selected scope. Earlier commands with the
   same name keep precedence. Open a new terminal and check
   `where.exe sqlite3` or `where.exe cis-dbc`.
6. Reopen setup to add components to the same version. To remove them,
   open **SQLite3 ODBC CIS fork** in Installed apps. Check only what
   you want to remove. Tools apply to every installed architecture.
   Removal switches PATH to the remaining architecture and removes
   shortcuts that still match the installer copy. Use the same account
   to remove a user PATH entry. Removing the last driver removes all
   tools and the shared product entry.

During interactive setup or removal, **file in use** shows the path
and Windows error. Save your work and close clients using the driver,
including the ODBC administrator and tools. For a busy folder, close
Explorer windows and move terminal sessions out of it. Click **Retry**
in the same dialog. Repeat if another process still holds the path.
The wizard never terminates applications. Silent runs fail on a lock.

If a previous removal stopped midway, use the interactive installer
and select the former folder. The new uninstaller also offers cleanup
when its inventory survives an interrupted removal. Check the path.
**No** declines cleanup. **Yes** removes all verified components and
matching registrations, including any remaining architecture. Keep a
recovery installer. Cancelling after deletion starts may leave a partial
installation and cannot restore removed components.

Setup can reuse an empty folder. It never recursively deletes a tree.
Preserve changed or unknown files and investigate any conflicting
registration. Move unrelated data to a safe location before reusing
the folder or choose a different empty directory. Keep databases
elsewhere. The 32-bit HKLM key `SOFTWARE\SQLiteODBC-CIS\Setup`
holds the inventory since 0.9.0-rc.2. Without an inventory, recovery
recognizes specific file hashes from 0.8.0, 0.9.0-rc.1 and the signed
x86/x64 release of 0.10.0.

Starting with **0.9.0-rc.3**, the DSN editor, connection prompt and
Windows DBC converter target 560 by 420 at 96 DPI. Windows scales the
layout with DPI and the driver limits it to the monitor work area.
The DSN checkboxes share two columns. The **About** tab lists
the upstream project and maintainer, repository, releases, issue
tracker and pull requests. Select an address to copy it, or use
the adjacent button to launch the registered browser or mail client.

For automated isolated tests, pass `/CISARCH=native`, `x86`, `x64`,
`arm64`, `x64+x86`, `arm64+x86` or `both` as the architecture choice.
For example, `/CISARCH=both` combines x86 with the installed 64-bit
choice or the native default on a fresh 64-bit host.
The optional `/CISCOMPONENTS=N`
retains the mask for SQLite CLI (1), DBC GUI (2) and DBC CLI (4).
For a fresh installation pass `/CISDIR="C:\CIS Tools"` to select a folder.
Silent removal requires `/CISREMOVE=all` or the sum of installed bits
to remove, including x86 (8), x64 (16) and ARM64 (128). The standalone x64 upgrade
scripts do not manage this package.

For alpha.4 see [combined setup acceptance](tests/WINDOWS-ACCEPTANCE.md#combined-windows-installer-alpha4)
for the checksums, hosted Windows tests, Wine commands and untested systems.

The earlier [Windows acceptance workflow](tests/WINDOWS-ACCEPTANCE.md#transition-from-the-complete-rc1-installation)
checks the RC1 and release installations, preserves a temporary
User DSN across both wizards and exercises the registered x86 and x64
drivers. Use the command and test manifest supplied with the handoff.

### Windows x64 cross-build

The root layout retains the upstream `sqliteodbc-0.99991/` directory. The `cis-fork/` directory contains our build and test files. From the root:

```bash
sudo apt install build-essential mingw-w64 nsis python3
bash build-win64.sh
```

Output: `dist/cis-win64-<version>/` (version in `cis-fork/VERSION`), with the Unicode driver DLL (`sqlite3odbc-cis.dll`), SQLite CLI with statically registered CIS Unicode support, NSIS installer/uninstaller, license, upstream and fork documentation, build log, PE information and checksums. This is a complete **standalone core x64 driver installer**, not an identical rebuild of all optional upstream extension modules, SQLite2, legacy non-WCHAR binaries or x86 installers. Those are deliberately out of the first CIS release candidate. Original scripts remain in the upstream directory for future work. The installer uses separate registration and installation paths, does not call upstream installation utilities and preserves existing databases and DSNs. Close ODBC clients before changing the installation. For permanent removal, also retire DSNs referencing the fork in each relevant user/system scope. Never use the upstream rundll32 installer entry points with this package.

The root `build-win64.sh` delegates to the tracked packaging script. An optional output directory can be supplied (it must be empty), e.g. `bash build-win64.sh dist/cis-win64-local-clean`. Use `JOBS=4` or `MINGW_PREFIX` to override build settings. No warnings are globally suppressed; a warning in the build log makes the script return nonzero. The MinGW driver uses matching 64-bit stdio formats. Build inputs are pinned; bit-for-bit identical binaries are not yet established. Installer is unsigned.

### Updating the Windows acceptance station

For each future x64 candidate, ship `tests/Install-CIS.ps1` and
`tests/CisPackage.psm1` together under `tests/<candidate>/`. Put the verified
package under `packs/<candidate>/`. Provide the exact 64-bit PowerShell
command in the candidate instructions with `-ManifestHash` set to the SHA-256
of the known local `SHA256SUMS`. Use `-Package` for a different package folder.
The installer script needs no Python or extra installation switch.

1. Close Capture and other ODBC clients. The script checks the package,
   the x64 driver and its Windows uninstall registration. A matching build
   only gets its DLL checked. An absent driver goes straight to setup.
2. For an older alpha or RC in the same release series, complete the registered
   CIS uninstall wizard. The script waits for the DLL, uninstaller and
   registrations to disappear before starting setup. Leave DSNs and data
   in place for the upgrade. Windows may request elevation for each wizard.
3. Review the initial choices in setup. The script reads the three optional
   component flags before removing alpha.355 or later. It passes their sum
   as `/CISCOMPONENTS=N` to setup (SQLite shell 1, DBC GUI 2, DBC CLI 4).
   Zero means driver only. The driver is always required. The choices
   apply to this run only. Upgrades from older packages use the defaults.
4. The script verifies the installed version, registration and DLL hash.
   If setup is cancelled after removal, rerun the command and select
   components again to restore access. There is no automatic rollback.

The script orders alpha builds, release candidates and the final version within one
major.minor.patch series. A bare release such as `0.2.0` follows all RC builds
of that version. An exact version match requires the expected DLL digest.
Sequence and patch numbers compare numerically.
A different test label at the same rank does not qualify as an upgrade.
An ambiguous registration, downgrade, unrecognized version or failed
removal stops automatic replacement. Keep the previous verified installer,
its manifest hash and the component selection available. If setup fails
after a complete removal, restore the previous package as a fresh install
and reselect those components. Check the installed DLL and reconnect the
test DSN. A partial registration requires inspection before retrying.
The standalone NSIS installer still refuses an existing registration.

The acceptance runner also supports an explicitly pinned upgrade from a
stable release to a later series. Put `--previous cis-REV:OLD_SHA256`
before the suite and the new manifest hash, for example
`install_cis_acceptance.py --previous cis-REV:OLD_SHA256 --transactions NEW_SHA256`.
REV identifies the recovery package directory under `packs`. Both hashes
cover the corresponding SHA256SUMS files. The runner simulates upgrade
decisions, checks both packages and compares the installed version and DLL
with the recovery kit before removal. Keep that kit for manual recovery.
The same command verifies an already installed target without another removal.
`Install-CIS.ps1 -VerifyOnly` skips both wizards. For DBC acceptance,
`Test-DBC.ps1 -Install` uses the same upgrade checks after the portable
tests. Without the switch that test never changes the installation.
To check a particular installation, use `-ExpectedComponents` with the
selection from the last setup and `-DocumentsHash` with the matching
[document manifest](tests/ORCAD-UNICODE-ACCEPTANCE.md#installed-files-and-precision-follow-up).
Without reference hashes the four required documents are checked for
presence only.
`Test-CisUpgrade.ps1` exercises the upgrade decisions with simulated
registrations and process results. With `-Candidate`, `-ManifestHash`,
`-DocumentsHash`, `-ExpectedComponents` and `-TargetVersion` it first
checks the actual installed package and previews the initial component
selection. The target is a version string only. This check starts no wizard
and needs no target binary. Each script writes a new log under
`tests/<candidate>/logs/`.

For a full station test, run [install_cis_acceptance.py](tests/install_cis_acceptance.py)
with `--combined` and the manifest hash. The hash alone selects only installation and replay.
It calls the DBC installer test with installation enabled, verifies a
disposable User DSN across the upgrade and runs the Capture replay probe.
It requires the x86 and x64 DBC tools, test helpers and synthetic fixtures
listed in the [acceptance record](tests/ORCAD-UNICODE-ACCEPTANCE.md#scripted-upgrade-to-alpha356).

### SQLite source selection

By default, `./build-win64.sh` builds offline from the four unmodified, tracked SQLite amalgamation files in `third_party/sqlite/` (SQLite 3.55.0). It verifies every file against `cis-fork/packaging/sqlite-source.json` before compilation, checks the header version and uses the same source for DLL and CLI. A missing or modified file is an error, not a reason to download. The system SQLite development package is not used by this cross-build.

To explicitly test the official archive instead (install `curl` first if needed):

```bash
SQLITE_SOURCE=download ./build-win64.sh dist/rc2-download-test
```

This mode verifies the pinned archive SHA3-256, sqlite3.c SHA3-256 and all four file SHA256 hashes. It uses `SQLITE_CACHE_DIR` or `${XDG_CACHE_HOME:-$HOME/.cache}/sqliteodbc`, and caches only a fully verified download. A corrupt cache is rejected; remove only the named corrupt archive and retry. It does not modify tracked sources. Both modes use the same version pin and compilation flags.

For maintainers: `python3 cis-fork/packaging/prepare-sqlite.py import` imports the pinned archive from cache (or downloads it explicitly if missing). `--archive /path/to/verified.zip` imports an existing local archive without network access. For an update, use a separate branch, review upstream release notes and checksums, update the manifest with all four hashes and official archive/source hashes, then test the download mode. Import with `--replace` only after review, update version references in documentation/tests as appropriate, and commit the manifest and four source files together. No auto-update or fallback occurs. See [SQLite release notes](https://www.sqlite.org/releaselog/3_55_0.html) and [official downloads](https://www.sqlite.org/download.html). SQLite 3.54.0 and later no longer support Windows versions before Vista.

### SQLite source profiles

`SQLITE_PROFILE` selects the engine at build time. `SQLITE_SOURCE`
selects how to obtain it. Both the ODBC DLL and the CLI use the same
verified files. A DSN cannot replace the engine linked into a DLL.

| Profile | SQLite | Manifest in cis-fork/packaging | Offline directory |
|---|---|---|---|
| `current` (default) | 3.55.0 | `sqlite-source.json` | `third_party/sqlite` |
| `windows-xp` | 3.53.4 | `sqlite-source-windows-xp.json` | `third_party/sqlite-windows-xp` |

Keep `current` on the latest reviewed and tested release. The optional
profile pins [3.53.4](https://sqlite.org/releaselog/3_53_4.html), the last
release before [SQLite raised its minimum to Vista](https://www.sqlite.org/releaselog/3_54_0.html).
Only the default sources ship in this tree. To prepare a local copy
of the second profile from an official archive, build offline and test
the native CLI, run these commands from the repository root in order.

```bash
python3 cis-fork/packaging/prepare-sqlite.py import --profile windows-xp --archive /path/to/sqlite-amalgamation-3530400.zip
SQLITE_PROFILE=windows-xp SQLITE_SOURCE=bundled bash cis-fork/packaging/build-win64.sh
SQLITE_PROFILE=windows-xp SQLITE_SOURCE=bundled python3 cis-fork/tests/test_unicode_cli.py --build-native
```

The alternate package version ends in `-sqlite-3.53.4`. The normal
package keeps its existing name. Check the profile, version and manifest
hash in `build.log`. Unknown names, missing offline sources and mismatches
stop the build. To add a future OS limit, add a reviewed
`sqlite-source-<name>.json` with the same schema. Use lowercase letters,
digits and single hyphens, starting with a letter. The matching offline
directory is `third_party/sqlite-<name>`. Test both profiles independently
and keep the default pin and vendor files separate.

**OS compatibility remains a separate port.** A trial Win64 build
with 3.53.4 produced the DLL, CLI and installer. Do not install it on XP.
The DLL still imports [Vista thread-pool functions](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-trysubmitthreadpoolcallback)
for completion notifications. A legacy target needs a compatible worker
or polling with matching capability reporting. The earlier x64 CLI imported
[GetSystemTimePreciseAsFileTime](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getsystemtimepreciseasfiletime).
Compiling the 3.53.4 shell object with `_WIN32_WINNT=0x0502` selected
the VFS clock instead. A release for an older OS still requires a target
architecture, toolchain and runtime checks, a PE import review, and
installer, CLI and ODBC tests on that OS. The combined installer requires Windows 7 or later.

## GitHub Actions builds

The [packaging workflow](../.github/workflows/build-win64.yml) builds
Windows x86, x64 and ARM64 on Debian 13. Linux has one [build job](packaging/ci-linux.sh)
per CPU. The five jobs stage separate glibc and musl packages and
report a digest of both manifests. Packaging checks all five digests
before restoring executable permissions and extracting the final archives.
The [asset list](packaging/release-assets.py) is shared by packaging,
attestation, draft creation and `publ.sh`. Inspect it offline with
`python3 -B cis-fork/packaging/release-assets.py list --version 0.11.0`.

See [test selection](#test-selection) for routine and release coverage.
The 0.10.0 builds used express checks. Debian i386 and the four
experimental cross-builds verified BIGINT via isql and CLI readback.
The other five targets used the relocated package test. The extracted
amd64 archive was checked again after assembly.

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
| `sqliteodbc-cis-windows-<version>.exe` | One [installer](#combined-windows-installer) for x86, x64 and ARM64. |
| `sqliteodbc-cis-windows-<version>.zip` | The identical installer, three driver DLLs, three sets of SQLite CLI, cis-snapshot and DBC tools, licenses, documentation, build logs and internal checksums. |
| `sqliteodbc-cis-linux-<cpu>-<version>.tar.gz` | Five glibc archives. Each has the driver, CLI, cis-snapshot, deployment helper, profile, patched unixODBC manager, launcher, manager sources, licenses and checksums. |
| `sqliteodbc-cis-linux-<cpu>-musl-<version>.tar.gz` | Five musl archives for the same CPUs. Use the [target table](packaging/LINUX.md). |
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

Use the [Windows acceptance guide](tests/WINDOWS-ACCEPTANCE.md#github-release-v0110)
with the matching test kit. The upgrade check from 0.11.0 RC1 uses
[`transition_windows.py`](tests/transition_windows.py) with `--draft11` and
the SHA-256 of the test manifest. It verifies both packages, runs both
wizards when required and exercises x86 and x64 clients. The x64 tests
run the combined regression against the installed driver.

Use [`--installed`](tests/WINDOWS-ACCEPTANCE.md#full-automated-windows-x64-regression)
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

## ODBC API coverage

See the [ODBC compatibility matrix and remaining work](ODBC_API.md).
