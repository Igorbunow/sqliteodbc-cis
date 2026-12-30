# SQLite ODBC CIS for Windows

[First connection](../docs/GETTING-STARTED.md) · [Documentation](../docs/README.md) · [Release downloads](https://github.com/Igorbunow/sqliteodbc-cis/releases/latest)

This manual accompanies the Windows SQLite 3 ODBC driver. Use it for
ordinary ODBC connections as well as application-specific profiles.
The [feature requirements](../docs/PLATFORMS.md#feature-requirements)
identify the release line for each option. The installer registers **SQLite3 ODBC Driver (CIS fork)** separately
from Christian Werner's driver. Source and test links refer to the
[project repository](https://github.com/Igorbunow/sqliteodbc-cis).
The installed driver works offline. If you select either DBC converter,
setup also installs its manual as `DBC.md` beside this file.

## Start here

1. [Install the architecture your application uses](#combined-windows-installer).
   Keep a recovery installer and close all users of the driver first.
2. [Create a User DSN](#windows-configuration) for a disposable, existing
   SQLite database. Use Standard Unicode and enable **Open read-only**
   and **Do not create database** for the first query.
3. Connect using `DSN=TEST_CIS_FORK;` with the name you saved. Run
   `SELECT sqlite_version();` and query a known row. **Test database**
   checks the selected file. Verify the connection inside the client too.
4. Set [dialog language](#windows-interface-language) independently from
   [text conversion](#windows-configuration). Prefer wide ODBC bindings
   for multilingual data.

| Task | Section |
| --- | --- |
| Upgrade, add a tool or resolve a busy file | [Combined installer](#combined-windows-installer) |
| Join files or limit operations | [Files and Access](#files-and-access) |
| Change timeouts, BLOB handling or tracing | [Driver controls](#driver-controls) |
| Diagnose metadata or connection failures | [Trace and diagnostics](#trace-file-and-diagnostics) |
| Connect a CAD library | [Altium DbLib](#altium-designer-dblib-on-windows-x64) or [OrCAD Capture CIS](#capture-cis-251-on-windows-x64) |
| Match Unicode or normalize input | [Unicode comparison](#experimental-unicode-comparison) |
| Preserve transaction boundaries and precision | [Data handling](#data-handling) |

## Combined Windows installer

The combined installer contains x86, x64 and ARM64 components. Check
the installer against the checksum for the selected release. Local
development installers can be unsigned. Keep the original installer
and backups of working DSNs and databases outside the install directory.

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

1. Close ODBC clients and CIS tools. An existing standalone x64
   installation must be removed with its own uninstaller before the
   combined package can take ownership. Keep the recovery installer,
   DSNs and databases. Never store user files in the installation folder.
2. Choose the architecture of each application. Fresh Windows x64 setup
   selects x64 and the SQLite CLI by default. Select x86 for 32-bit
   clients or select both. Each optional tool is installed for each
   selected driver. On a 32-bit system only x86 is selectable. Native 32-bit
   Windows support remains unverified.
3. Select an empty, dedicated folder on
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
   `where.exe sqlite3` or `where.exe cis-dbc`. For literal `[1;32m` in the
   SQLite shell, see [plain prompts](../docs/TROUBLESHOOTING.md#sqlite-prompt-shows-color-codes).
6. Reopen setup to add components to the same version. To remove them,
   open **SQLite3 ODBC CIS fork** in Installed apps. Check only what
   you want to remove. Tools apply to every installed architecture.
   Removal switches PATH to the remaining architecture and removes
   shortcuts that still match the installer copy. Use the same account
   to remove a user PATH entry. Removing the last driver removes all
   tools and the shared product entry.

If setup or removal shows **file in use** or **folder in use**, save
your work. Close clients using the driver, including ODBC Administrator.
In SQLite type `.exit`, then close the terminal if it was opened in the
installation folder. Close Explorer windows there too. Check the
[process name and PID](../docs/TROUBLESHOOTING.md#find-a-windows-lock)
and click **Retry** in the same dialog. The wizard never terminates
applications. Silent runs fail on a lock.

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
holds the component inventory. Recovery without it is limited to
recognized file hashes. Never remove unrelated files.

The DSN editor, connection prompt and
Windows DBC converter target 560 by 420 at 96 DPI. Windows scales the
layout with DPI and the driver limits it to the monitor work area.
The DSN checkboxes share two columns. The **About** tab lists
the upstream project and maintainer, repository, releases, issue
tracker and pull requests. Select an address to copy it, or use
the adjacent button to launch the registered browser or mail client.

## Windows configuration

See the [illustrated tour](../docs/WINDOWS-GUI.md) for screenshots and
the [settings matrix](../docs/SETTINGS.md) for defaults, connection
string support and the controls available in each dialog. For a first
CAD connection try the [manual catalog examples](../docs/CAD.md).

The **Compatibility** group includes ForceOEMCP, StrictOEMCP, UnicodeSearch, UnicodeSearchNFC and the Windows CatalogMode selector: Standard (no catalog), Main catalog, or Auto (legacy Excel/MS Query detection). Newly created DSNs default to Standard; missing CatalogMode on old DSNs retains Auto. Explicit CatalogMode in a connection string overrides the stored selection for that connection. The full application compatibility policy and acceptance steps are in the source tree at `cis-fork/COMPATIBILITY.md`.

1. Install the CIS driver for your application architecture. Keep the original Werner driver if you use it.
2. On 64-bit Windows, open `%SystemRoot%\System32\odbcad32.exe` for x64 clients or `%SystemRoot%\SysWOW64\odbcad32.exe` for x86 clients. Create a **new, unique User DSN** using `SQLite3 ODBC Driver (CIS fork)`. For testing choose `TEST_CIS_FORK` and a copy of your database. Do not give a user and system DSN the same name.
3. On **General**, browse to an existing test database. Select **Do not create database** and **Open read-only** for a browsing test. Use **Test database** to check readability.
4. On **Compatibility**, select the preset for the client. Review its preview and choose **Yes**. Use Standard Unicode for Unicode applications or Legacy ANSI for applications using the Windows ANSI code page. Choose OrCAD CIS only on a dedicated DSN after reviewing the write policy. Altium Designer (DbLib) uses native BIGINT.
5. Save with **OK**, reopen the DSN and check the individual values. **Custom** is expected on reopening. Restart the client to establish a new connection. For a Capture test, select a DBC matching that DSN and check actual rows.

Windows clients can request `OEMCP=1;StrictOEMCP=1;` to reject lossy SQL_C_CHAR data conversion with SQLSTATE 22018. Use **Compatibility → Reject lossy conversion (StrictOEMCP)** in Setup or the connection prompt. It defaults to off. Setup saves the DSN choice. The prompt affects only the current connection. Use SQL_C_WCHAR for the full repertoire. On a truncated CHAR read retry with a larger buffer if the next complete character did not fit.

The `ForceOEMCP` flag is a registered DSN policy, not a connection-string option. With the flag set to 1, the driver enables existing OEMCP conversion even when an incoming connection string says OEMCP=0. The effective OEMCP value is used in the returned connection string. With the flag absent or zero, existing upstream precedence is retained. SQLConnect and SQLDriverConnect paths are covered; the regular connection prompt remains unchanged. This does not force CP1251 on non-Russian systems, change Unicode SQL types, or modify SQLite storage. The upstream conversion still uses its original Windows code-page selection logic. Characters outside the chosen ANSI code page may be lost; use WCHAR clients for full Unicode.

Use General for the file, Compatibility for client policies and Settings for the dialog language.
Hover over a setting or focus it and press F1 for help. Use the arrow keys
on the tab strip to change pages. Default sets the lock timeout to 100000 ms.
The Diagnostics page shows the driver bitness and Windows ANSI and OEM code
pages of the configuration process. A client's thread code page may differ.
Description uses the existing `Description` profile key. The
interactive connection prompt applies connection options and leaves the
registered DSN alone.

## Windows interface language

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

## Files and Access

For a named DSN, **Files** attaches existing databases with independent
read-only or read-write modes. Pick an existing main file on General.
Enable multiple files, add references, choose unique aliases and check
each mode. Use **Views** for typed, read-only TEMP views, then **Test all**
before saving. Reconnect after every change. Filtering the catalog to
selected views only affects discovery.

**Access → Edit rules** sets separate SELECT and UPDATE column lists.
INSERT and DELETE apply to the table. Access works independently of
multiple files. Both features default off. An enabled policy with no
grants denies table access. Check one allowed and one forbidden query.
Keep OS file permissions in place. See [examples](../docs/PROFILES.md).

Select **SQLite CLI and cis-snapshot** to publish copies. A snapshot
contains entire databases, including columns hidden by Access. See
[publishing read-only snapshots](tools/snapshot/README.md). The optional
DBC converters operate on copies of Capture configuration files. Their
installed guide is `DBC.md`.

## Driver controls

Use the SQLite Engine, Metrics and Diagnostics pages for per-connection
settings and observations. Test one change at a time on a copy. Avoid
changing journal and synchronization settings to work around a client error.

### Incremental BLOB writes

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

### Incremental BLOB reads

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
No database migration is needed.

### SQLite Engine settings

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

### Query metrics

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

### Trace file and diagnostics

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

For the version used by an actual ODBC client, [query its connection](ODBC_API.md#identify-a-loaded-driver).
The default SQL_DRIVER_VER reports the numeric package release. Use
**Advanced → Report version 0.99991** or `LegacyDriverVer=1` only if the
client checks the older value. The setup window shows its own build.

The DSN configuration dialog displays the actual SQLite runtime version reported by `sqlite3_libversion()`. Click **Test database** before saving to open the filename currently shown in the dialog in read-only mode and read the SQLite schema. A missing or invalid database, inaccessible schema or locked database is reported as a SQLite error. The probe does not save the DSN, create the database, execute writes, or load extensions/attach databases. It accepts ordinary file paths (including environment-variable expansion); SQLite URI filenames and `:memory:` are not supported by this probe. SQLite itself may access or create WAL shared-memory sidecars where permitted. Use a test copy if filesystem immutability is required. This is a basic database-access check, not a full ODBC, DSN persistence, encoding, write-permission or extension test. The probe does not apply the DSN lock timeout; it reports a busy database immediately.

## Data handling

On Windows x64, this build reports signed 64-bit affected row counts
through SQLRowCount and SQL_DIAG_ROW_COUNT. The count is -1 if unknown
or outside the range of SQLLEN. Limiting the rows displayed by RETURNING
does not limit the number of changes counted.

The driver includes SQLite extended result codes and available syntax
locations in diagnostic messages. NativeError keeps its original value.
Offsets count UTF-8 bytes from zero within the failing command. The
message identifies translated SQL and the command number in a batch.

Leave **Advanced → Disable transactions** unchecked (`NoTXN=0`, the default)
for applications that manage commits and rollbacks. `NoTXN=1` requires ODBC autocommit.
A request to turn it off fails. If manual commit was set in advance, the
driver rejects the connection. Clear the checkbox and reconnect to use
manual commit. Explicit SQLite BEGIN, COMMIT and ROLLBACK remain available.

A timestamp structure with more significant
fractional digits than the target TIMESTAMP accepts fails with 22008.
For example, use TIMESTAMP(9) for `.123456789`. If an older client relies
on keeping only `.123` in TIMESTAMP(3), enable **Compatibility → Truncate
timestamps** on its DSN or pass `TruncateTimestamp=1`. An explicit
`TruncateTimestamp=0` selects strict writes on that connection. The switch
does not relax DATE, TIME or character width checks. When a timestamp read
drops significant fields, the driver returns the converted value with 01S07.

SQLBindParameter rejects unsupported SQL
types with HY004. For character parameters, specify ColumnSize in Unicode
characters and supply buffer and transfer lengths in bytes. A zero
ColumnSize keeps the previous unlimited character width. Oversize text
returns 22001. For DATE parameters use YYYY-MM-DD. Invalid date text
returns 22018 and converting a timestamp with a nonzero time to DATE
returns 22008. Correct the input before retrying the statement.

Applications can send long data without a
total length. SQLGetInfo reports `SQL_NEED_LONG_DATA_LEN=N`. The driver
stores the bytes actually sent with SQLPutData, even if a different total
was supplied. If a client depends on errors for incomplete or excess data,
enable **Compatibility → Strict data lengths** on its DSN or specify
`StrictDataLength=1` before connecting. This restores the previous checks
on declared byte counts. Parameter width and encoding checks still apply.

Binding a C date to TIMESTAMP supplies
midnight. A C time supplies the clock on the computer's local date at
execution. To choose the day explicitly, bind a complete C timestamp.
When binding dates or times to text, allow at least 10 or 8 characters
respectively, including when Julian date conversion is enabled.

The driver checks text supplied for TIME
and TIMESTAMP parameters and cursor writes. Invalid values return 22018
(22005 in ODBC 2.x). Loss of significant digits returns 22008 by default.
ISO offsets are converted to UTC. To keep a client's original text,
including custom SQLite formats, enable **Compatibility → Legacy time
text** on its DSN or specify `LegacyTimeText=1`. This also allows invalid
values. Explicit `LegacyTimeText=0` restores checking on that connection.
This option leaves DATE parameters and C structures unchanged.

For System.Data.Odbc DateTime parameters carrying milliseconds, set
`OdbcParameter.Scale = 3` explicitly. Some providers request whole
seconds even when the value includes milliseconds. [Binding diagnostics](COMPATIBILITY.md#parameter-binding-diagnostics)
show the requested scale and buffer sizes. Use synthetic data for tracing.

**Known Windows manager limits.** In the ANSI diagnostic length cases,
the tested manager returned twice the expected byte count. Detach a shared
application row descriptor from every associated statement with
`SQLSetStmtAttr(stmt, SQL_ATTR_APP_ROW_DESC, SQL_NULL_HDESC, 0)` before
freeing it. Implicit release through this manager can cause a fault on
statement reuse. See [diagnostic results](tests/DIAGNOSTIC-ACCEPTANCE.md#rc1-diagnostics).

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

The collation orders folded code points. The
[Unicode query options](unicode/README.md#search-and-sorting-options)
include opt-in NFC for ordinary LIKE in read-only search, NFKC and NFKD,
Turkish, Azerbaijani and Lithuanian casing and linguistic ORDER BY keys
on systems with ICU.

For pattern matching use the explicit function `cis_like_u16_0(pattern, value[, escape])`, e.g. `SELECT cis_like_u16_0('%ёж%', 'Резистор ЁЖ');` (returns 1). The ordinary `LIKE` operator is unchanged by default. `%` matches zero or more original Unicode scalars; `_` matches one. Literal runs use full folding, without splitting a source scalar at a wildcard boundary. See the Unicode README for limits and precise semantics. The explicit functions `cis_casefold_u16_0(text)`, `cis_lower_u16_0(text)` and `cis_upper_u16_0(text)` perform full locale-independent Unicode 16.0 case conversion. They preserve embedded NUL, return NULL for NULL and reject malformed UTF-8. One-argument lowercase includes contextual Greek final sigma and uses language-independent rules. The standard built-ins remain unchanged by default. The bundled SQLite CLI now registers the same collation and explicit functions for every database connection, without loading an external extension. Do not persist custom indexes or schema declarations in a shared production database until all writing clients support the same versioned collation. Explicit query use on test copies is recommended. The Unicode data license is distributed as `UNICODE-LICENSE.txt`. See `cis-fork/unicode/README.md` in the source tree for provenance and test commands.

For descriptions with mixed composed and decomposed text, see
[search across writing systems](unicode/INTERNATIONAL.md#search-across-writing-systems).
The examples cover canonical caseless equality and a Vietnamese Contains
filter. Keep exact part numbers under BINARY comparison.

### Explicit Unicode normalization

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

### DSN Unicode search preview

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

Enable `UnicodeSearchNFC=1` in the same saved DSN
to normalize ordinary LIKE patterns and values. This option defaults
to off. Disabling `UnicodeSearch` keeps the saved NFC choice inactive.
The connection string cannot override either setting. See the
[examples and restrictions](unicode/README.md#normalize-ordinary-like-in-one-dsn).

**For testing only, on an isolated copy of a database.** The driver opens the main database read-only, rejects nonempty LoadExt, AttachAs and JournalMode, and blocks writes, DDL (including temporary tables), ATTACH and mutable PRAGMAs. A conservative scan of stored schema SQL rejects any occurrence of `like`, `lower` or `upper` (including unrelated names/comments). Do not use a database whose schema other processes can change while this mode is active. This is not a general ODBC read-only security feature or an automatic migration of expression indexes. Clients that need temporary tables or writes can fail in preview mode. Test database still checks only database readability, not preview compatibility. The regular read/write path is unchanged; disable the option and reconnect to restore upstream behavior. See `cis-fork/unicode/README.md` for details and focused tests.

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
and verify the result before relying on it. The [external ODBC test](tests/WINDOWS-EARLY.md#dblib-table-names-and-external-edits)
confirmed both changes in SQLite. Independent MSDASQL readback passed on RC1.
Visual confirmation after reopening DbLib remains inconclusive.

## Capture CIS 25.1 on Windows x64

Use a dedicated DSN. For a browsing test check **Open read-only** on the DSN.
For editing, leave **Open read-only** and
**Unicode search (read-only)** off. Under **Compatibility**, select
**OrCAD CIS**, confirm the preview, and save. Reconnect after changes.

The preset enables three switches. They use the saved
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

## Manual registry configuration (including unmodified upstream)

Record the original type and data or absence of each value before editing.
Restore the original values after a test, removing only entries the test created.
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

## Licensing and attribution

The original project is Christian Werner's SQLite ODBC Driver (<http://www.ch-werner.de/sqliteodbc/>). Keep all copyright notices, `license.terms`, upstream version and source history. The package version comes from the build. The upstream source version remains `0.99991`. The name is descriptive, not an official Cadence product. New code and documentation are distributed under the upstream terms; SQLite is public domain. No proprietary Devart or Cadence code is included.

## ODBC API coverage

See the [ODBC compatibility matrix and remaining work](ODBC_API.md).

## Source and test guides

[Build from source](../docs/BUILDING.md) · [Choose a test](tests/README.md) ·
[Changes](../CHANGELOG.md) · [Upstream comparison](../docs/UPSTREAM.md)
