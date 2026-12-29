# SQLite ODBC CIS for Linux

**0.12.0-rc.1 release candidate.** Use the included `deploy-linux.py`
for [private installation and rollback](#private-installation-and-rollback).
It recognizes the bundled unixODBC 2.3.12-cis5 manager. Keep the previous
package and test with copies of your data before upgrading.

Check target and libc in build-info.txt. Select the **client process**
architecture and C library, including when running an i386 application
on an amd64 kernel. The CLI, driver, Python used for deployment,
libodbcinst and both choices of libodbc must agree. Keep a separate
private prefix per target. A musl package requires a musl process.

| Application | Debian with glibc | Alpine with musl |
| --- | --- | --- |
| 64-bit x86 | linux-amd64 | linux-amd64-musl |
| 32-bit x86 | linux-i386 | linux-i386-musl |
| 64-bit ARM | linux-arm64 | linux-arm64-musl |
| 32-bit ARMv7-A hard float | linux-armhf | linux-armhf-musl |
| 64-bit RISC-V RV64GC, LP64D | linux-riscv64 | linux-riscv64-musl |

The armhf and riscv64 builds are **experimental in 0.10.0** for
both glibc and musl. Tests for these targets use QEMU user mode. Verify the
package on native hardware with copies of your data before deployment.
The i386 checks use 32-bit processes on a 64-bit x86 kernel.

For armhf use a little-endian ARMv7-A client with VFPv3-D16 and the
hard-float calling convention (Debian armhf or Alpine armv7). ARMv6
and soft float are outside this build. For riscv64 use little-endian
RV64GC and the LP64D calling convention. The deployment helper checks
the ELF floating-point ABI of Python and the three binaries. Check
the CPU instruction set separately before use.

**ARMv7 pyodbc users.** Leave `cursor.fast_executemany = False`
on clients without the [upstream alignment fix](https://github.com/mkleehammer/pyodbc/commit/3c3d53793bbe29837b20a8008fab0b3488dcc27c).
Mixed-type array binding terminated both tested ARMv7 processes with
pyodbc 5.2.0. The fixed client passed the same test. The driver package
does not install or update pyodbc.

Stable 0.10.0 includes all ten packages in the table above. This is an
unofficial fork of Christian Werner's SQLite ODBC driver 0.99991.
See license.terms and UNICODE-LICENSE.txt. The driver and the sqlite3
command use the same bundled SQLite engine and CIS Unicode functions.

For clients sending UTF-8 through unixODBC ANSI calls, use a UTF-8
locale such as `C.UTF-8`. With `LC_ALL=C` on Debian 13, unixODBC
2.3.12 converted Cyrillic SQL literals incorrectly before SQLite
evaluated them. Wide calls preserved the text in both locales.

For UTF-8 clients, use the packaged `cis-odbc` launcher and verify
`manager=unixODBC-2.3.12-cis5` in build-info.txt. The earlier cis1
and Debian 13 system managers could corrupt supplementary characters
in ANSI SQL and completed connection strings even in C.UTF-8.

### Character sets, pooling and file DSNs

Set LC_CTYPE in the application before opening connections. The cis5
manager reads A input in the active locale and W input as UTF-16.
Use UTF-8 for Linux filenames, INI files and the [ODBC] section of a
file DSN, even for a legacy client. Only select a legacy locale if the
client actually sends those bytes. Keep the matching iconv modules
available. The driver's SQL_C_CHAR data binding rules are unchanged.

If a client's bytes differ from the locale codeset, set
`CIS_ODBC_CHARSET` for that process before it starts. Leave it unset
for ordinary locale handling. Keep both settings fixed while using ODBC.
For example, start a CP1251 client with `CIS_ODBC_CHARSET=CP1251 ./client`.
This works on musl even when the locale name suggests a legacy encoding
and the reported codeset is UTF-8. It does not install a locale.

| Explicit name | Tested with glibc | Tested with Alpine musl |
| --- | --- | --- |
| UTF-8, CP1251, CP1252, KOI8-R, KOI8-U, ISO-8859-1, EUC-JP, ISO-2022-JP | Yes | Yes |
| BIG5, EUC-KR, GB18030, ISO-2022-KR, ISO-2022-CN | Yes | HYC00 |

The setting applies to the manager's narrow interface. Use one encoding
per process. The names above are case insensitive. Unknown names and
missing conversion directions return HYC00 for SQLConnectA,
SQLDriverConnectA, SQLPrepareA and SQLExecDirectA. W remains available.
ISO-2022 statements start in the initial state. Short completed strings
include the shift back to ASCII in the byte budget.

Invalid statement input fails with 22018. Completed connection lengths
exclude the terminator and count A bytes or W code units. Short buffers
return a complete prefix and 01004. If a completed name cannot be
represented in the client encoding, the connection remains open with
01004, SQL_NO_TOTAL and an empty output. Use W to obtain the full text.

Pooling stays opt-in. Configure Pooling=Yes under [ODBC] in odbcinst.ini
and a positive CPTimeout under the registered driver. A handle with explicit
pre-connect attributes such as SQL_ATTR_ACCESS_MODE uses a fresh connection
so the driver can apply the requested settings. A pooled checkout
retains the complete result independently of the previous caller's buffer.
A successful driver reset replaces the SQLite session. Release statements
and descriptors and finish transactions before disconnecting. An explicit
open transaction returns 25000 on a refused reset. Other reset refusals
use normal disconnect and a new connection next time. Restart the client
after changing a named DSN or its registered driver.

Use trusted DSNs. The following noninteractive examples assume a registered
driver named Cis and writable temporary paths. The first call creates or
replaces the [ODBC] section after a successful connection. The second reads
the file again, even with pooling enabled.

~~~ini
SAVEFILE=/tmp/example.dsn;DRIVER=Cis;Database=/tmp/電子.db;
FILEDSN=/tmp/example.dsn;StepAPI=1;
~~~

Relative names use FileDSNPath. An omitted .dsn suffix is appended.
Application attributes override file values. Files may reference a single
named DSN instead of a DRIVER. FILEDSN and SAVEFILE bypass the pool.
A save uses the complete driver result and omits PWD, PASSWORD, DSN,
FILEDSN and SAVEFILE. Save failures after connect return 01S08. Check
warnings before relying on a file. Keep files private. Use regular files
up to 98301 bytes, attributes shorter than 1000 bytes and no nested file
directives. Replacement uses a private temporary file in the same directory.
Use a trusted, readable local directory with flock support and avoid
symbolic links. A read-only or multiply linked destination is preserved
and returns 01S08 after a successful connection. Cooperating cis5 writers lock the directory while reading
the old sections and publishing the replacement. This serializes other DSNs
in the same directory too. For noninteractive saves the last successful
replacement wins. Lock contention after about 1.5 seconds gives 01S08 and
leaves the connection open. The file gets the new private permissions and
owner. Coordinate other writers separately. Network filesystems and crash
durability are outside this guarantee.

### Interactive DSN selection

For SQL_DRIVER_PROMPT, SQL_DRIVER_COMPLETE and SQL_DRIVER_COMPLETE_REQUIRED
with no DSN, DRIVER or FILEDSN, the manager calls the unixODBC UI plug-in
using the corresponding A or W entry. Supply an ODBCINSTWND and a compatible
plug-in. The package does not ship a GUI. The plug-in must use the client
encoding for A and UTF-16 for W. It may return a plain name, `DSN=name;`
or `FILEDSN=path;`. The manager preserves other caller attributes.
Interactive requests bypass the pool.

An accepted empty name selects DEFAULT and keeps caller attributes.
Cancellation or an unavailable chooser returns SQL_NO_DATA
without opening DEFAULT. The plug-in's false return cannot distinguish
cancellation from an unavailable dialog. Multiple selections return IM012.
With a selector already present, the driver handles completion. The
chooser has no overwrite confirmation callback. An interactive SAVEFILE
can publish a new file using a hard link. An existing file or lack of
link support gives 01S08. Use SQL_DRIVER_NOPROMPT with an explicit trusted
path when replacement is intended.

## Multi-file profiles in 0.11.0-alpha.1

This opt-in feature belongs to a named DSN. For example, a working
library can join a read-only reference file and a writable stock file.
Replace the driver and database paths with your absolute paths.

~~~ini
[Library]
Driver=/absolute/path/sqlite3odbc-cis-0.11.0-alpha.3.so
MultiFile=1
Database=/data/library.db
MainMode=RW
FileCount=2
File1Alias=ref
File1Path=/data/reference.db
File1Mode=RO
File2Alias=stock
File2Path=/data/stock.db
File2Mode=RW
~~~

Use qualified SQL such as `SELECT * FROM stock.Parts`. The driver
attaches existing files. It creates no permanent objects and runs no migrations.

**Windows Setup, starting with alpha.2.** Choose the primary file on
General. In Files select **Use multiple files** and **Add files...**.
Use Ctrl or Shift to select multiple databases. Each new attachment
starts in RO with a unique alias such as db1. Select a row to change
its alias, file or requested access. The main alias is fixed and its
path is shared with General. Remove drops a definition only. Test all
opens the pending list and shows actual SQLite modes. Test database in
the footer still checks the General file alone. OK rechecks the active
list and saves it. Cancel discards unsaved edits. Turning off the switch
keeps the list even when its files are offline. If saving is interrupted,
`MultiFile=pending` blocks new connections. Verify the entire profile
and restore the intended switch value before reconnecting.

**Catalogs, starting with alpha.2.** On managed connections the driver
exposes main and each attachment as catalogs even with the Standard
preset. SQLite temp also appears when present. Request all catalog
names with SQLTables using `%` and empty schema and table names.
For object listings, pass a null catalog to search across files.
An empty catalog matches none. ODBC 3
[SQLTables](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqltables-function?view=sql-server-ver17)
accepts catalog patterns in pattern mode.
[SQLColumns](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlcolumns-function?view=sql-server-ver17)
takes a literal catalog. Use the returned catalog with the table name
for keys, indexes and privileges. Identical names in other files can
have different columns and access. Shadow visibility remains per file.

### Selected TEMP views in 0.11.0-alpha.3

For a client that cannot choose a catalog, add a view to the multi-file
DSN above. This example requires Parts(id, price) in main and Stock(id,
qty) in the file with alias stock. Store each option on one line.

~~~ini
ViewCount=1
View1Name=PriceBook
View1SQL=SELECT p.id AS PartID, CAST(p.price*s.qty AS BIGINT) AS Total FROM main.Parts p JOIN stock.Stock s USING(id)
View1Types=AUTO,BIGINT
ViewsOnly=1
~~~

On Windows use **Files → Views... → Add**. Enter the name, SELECT
and output types. Use the aliases on Files. Click **OK** in the
editor, optionally select **List selected views only**, and click
**Test all** on Files. This checks file modes and prepares the
definitions without fetching data. **OK** on the DSN dialog saves
the profile. **Cancel** discards pending changes. Removing an entry
changes only the list. Disabling MultiFile retains the definitions.

- Define 0 to 10 views with consecutive numbers. Use distinct names
  without dots, leading or trailing spaces, or the SQLite prefix
  `sqlite_`. They cannot shadow existing tables or views in any file.
  Each connection creates its own read-only TEMP views. Reconnect
  after editing the DSN. On Debian 13, unixODBC 2.3.12's
  `libodbcinst.so.2` can cache profile entries in the client process
  for about 20 seconds. After an external edit to `.odbc.ini`, restart
  the client or wait for the cache to expire and reconnect. Avoid
  changing the profile during a connection attempt. This also applies
  with the packaged driver manager. Missing sources or invalid definitions
  prevent connection. Keep SQL free of secrets. The profile stores it
  as text and SQL tracing can record it.
- Use one SELECT with explicitly qualified sources, including joins.
  Do not use parameters, nested SELECTs, compound queries or CTEs.
  Use unique column names. Prefer explicit projections to a star if the
  schema can change. The portable limits in UTF-8 bytes are 126 for
  a view name, 1022 for SQL and 510 for the type list. The driver
  checks up to 512 tokens and 11 sources per definition.
- Give one comma-separated output type per column in SELECT order.
  `AUTO` inherits a declared source type. Omit the list to use AUTO
  throughout. Computed outputs need explicit types. Supported names
  are BIGINT, INTEGER, SMALLINT, DOUBLE, REAL, TEXT, VARCHAR, BLOB,
  DATE, TIME, TIMESTAMP, BIT, NUMERIC and DECIMAL. Choose expressions
  that return compatible values. A declaration describes the result to
  ODBC. Use SQL CAST to convert data. SQLColumns and direct projections
  of a single managed view use the declared metadata even with empty or
  NULL results. Further client expressions and joins retain normal
  SQLite inference.
- `ViewsOnly=0` (default) keeps the regular catalogs and lists views
  under temp. `ViewsOnly=1` requires at least one view. It lists only
  the configured views as TABLE without a catalog and limits column
  and privilege listings accordingly. Use `SELECT * FROM PriceBook`.
  **This is a presentation option.** Direct SQL still has the original
  access to main and each attachment. Continue to set RO where needed.

**General file rules**

- `MultiFile` defaults to 0. Set it back to 0 to ignore the additional
  entries. Reconnect after editing the DSN. Connection strings cannot
  turn this mode on or off, replace the main path or change the list.
- Use 1 through 10 additional files, numbered from 1 without gaps.
  Give every file including main a mode. Use distinct ASCII aliases
  with letters, digits and underscores, starting with a letter or
  underscore. Avoid the reserved names main and temp. Paths are literal
  absolute filenames. URI parameters, relative paths, environment
  expansion and in-memory databases are outside this profile.
- RO permits reading only. RW requires SQLite to open the file for
  writing. Stored or requested ReadOnly and a pre-connect ODBC read-only
  mode limit **all** files to RO, including in compatibility presets.
  A per-file RO main can coexist with writable attachments. The ODBC
  source reports read-only when all files are RO or query_only is on.
  The [open mode](https://www.sqlite.org/c3ref/db_readonly.html) cannot
  predict later locks, free space or journal permissions.
- Missing, empty, invalid or duplicate files, repeated aliases and
  unexpected fallback from RW to RO fail the entire connection with
  SQLSTATE 08001. Check the main or FileN entry in the diagnostic.
  File identity checks compare device and inode on Linux or volume
  and file index on Windows at open time. Avoid moving or replacing
  databases while clients are connected.
- The active list is fixed. Client ATTACH and DETACH are denied.
  Use a separate DSN for legacy AttachAs, LoadExt or the experimental
  UnicodeSearch mode. A pool reset requiring physical reuse is refused.
  Ordinary single-file DSNs keep their existing behavior.
- In [WAL mode](https://sqlite.org/wal.html), crash recovery guarantees
  apply to each file separately. Avoid relying on a single crash-safe
  commit across multiple WAL files. File permissions remain essential.

### Table grants in 0.11.0-alpha.4

Access is optional, independent of MultiFile and off by default. The
driver reads it from the named DSN on each new connection. With Access
enabled the profile must name an existing database by absolute path.
Connection string overrides cannot switch the policy off or redirect
the database. Close the old connection before testing a changed DSN.
For a single database, add these keys to its profile.

```ini
AccessControl=1
AccessCount=2
Access1Catalog=main
Access1Table=Parts
Access1Allow=SELECT,UPDATE
Access2Catalog=main
Access2Table=Suppliers
Access2Allow=SELECT
```

Number the grants consecutively from 1 to 64. A missing or zero count
grants no table access. Each row names one ordinary table or view
exactly once. Use main, a Files alias or temp for a configured TEMP
view. Names follow SQLite identifier matching. List one or more of
SELECT, INSERT, UPDATE and DELETE separated by commas. A view accepts
only SELECT and requires SELECT on all underlying sources as well.
A missing object, duplicate rule or invalid operation fails the
connection. Adjust the rules when removing attachments. To suspend
the policy set AccessControl=0. Windows DSN setup also provides a
checkbox and a grant list on Access. Disabling preserves the rules.

* File modes, global ReadOnly and the UnicodeSearch preview still
  restrict every applicable operation. UPDATE expressions and WHERE
  clauses that read data also need SELECT. SQLite checks the operations
  issued by triggers. A denied operation fails the statement.
* A writable grant without DELETE installs a temporary delete guard
  and enables recursive triggers for this connection to protect against
  implicit deletes on REPLACE conflicts. Check existing triggers before
  enabling this on a writable library. Use ordinary INSERT or UPDATE
  for partial grants. Incremental BLOB writes can use the buffered
  fallback on tables with triggers.
* Catalog listings filter table and column rows by readable objects.
  Privilege rows reflect individual grants and read-only limits.
  Schema definitions, file names and schema pragmas can remain visible.
  A view with missing source grants cannot return data.
* DDL, manual attachment changes, extension loading, virtual and shadow
  table grants and connection pooling are unavailable. Ambiguous
  catalog-free reads such as COUNT(*) on namesakes can be refused.
  SQLite can also report a named CTE or a trigger SELECT as a view
  source without a catalog. These queries may require rewriting.
* This policy controls operations through this DSN. A user able to
  edit the profile or open a file directly can use a different policy.
  Keep operating-system permissions on the files and DSN in place.

### Column grants in 0.11.0-alpha.5

Use **Access → Edit rules...** in Windows DSN setup. Choose a catalog
and table, check SELECT or UPDATE, clear **All columns** for that
operation and click the allowed names. Each click toggles one name.
You can switch tables during editing. **Clear rule** removes the
current grant. **Clear all...** asks before clearing the whole list.
Press **OK** in the editor and in setup to save. Cancel either dialog
to discard its pending edits. The editor reads the schema using
read-only handles. Viewing the list does not enable the policy.
Reconnect after saving. On Linux restart the client after external
profile edits to avoid a cached profile.

The following profile allows a price change for a known item while
withholding cost and payload. The database must already contain Items.

```ini
AccessControl=2
AccessCount=1
Access1Catalog=main
Access1Table=Items
Access1Allow=SELECT,UPDATE
Access1SelectColumns=id,title,price
Access1UpdateColumns=price
```

* Use AccessControl=2 for restricted columns. The alpha.4 driver rejects
  this value. In version 2 every SELECT and UPDATE grant needs its own
  list. A single star means all columns, including future columns.
  An explicit list excludes new columns. The old AccessControl=1
  profiles without lists retain their table-wide grants. AccessControl=0
  disables the policy. A driver predating Access can ignore the whole
  policy. Keep the appropriate OS permissions on profiles and files.
* Each list may use up to 1022 UTF-8 bytes. Brackets quote one name.
  Use `[Unit,code],[Part]]ID]` for two names containing a comma and a
  closing bracket respectively. Unknown, duplicate or malformed entries
  and generated UPDATE columns fail the connection. SELECT on a
  generated column grants its computed value.
* SELECT covers projections, filters, joins, sorting, expressions and
  trigger reads including NEW and OLD. An unauthorized column rejects
  the statement, including SELECT *. SQLColumns lists readable fields
  with their original ordinals. SQLColumnPrivileges reports individual
  grants. Key metadata can be withheld to avoid returning a partial key.
  Schema definitions and schema pragmas may still reveal field names.
* COUNT(*) and constant projections need table SELECT but no column
  grant beyond that. COUNT(column) checks the column. SQLite can omit
  the catalog for a count. An ambiguous name across catalogs still
  fails closed. Row identifiers follow the names SQLite reports.
* Views also need all source reads checked by SQLite, which can include
  unprojected source fields. Define a narrower view when necessary.
  File modes, global ReadOnly and UnicodeSearch take precedence.
  INSERT and DELETE apply to whole rows. Do not grant INSERT if a
  client must never provide values for some fields. Partial UPDATE
  rights do not constrain values supplied by INSERT.

## Snapshot utility

All architectures include cis-snapshot alongside sqlite3 starting with
0.11.0-alpha.6. See [publishing read-only snapshots](../tools/snapshot/README.md).
Only publish whole databases to readers allowed to access all data.

## Check and try the package

1. Keep the directory together. From that directory run
   `sha256sum -c SHA256SUMS`. This detects changes relative to the
   accompanying list. Obtain the package from a trusted source.
2. Check the CLI with
   `./sqlite3 -batch -init /dev/null :memory: 'SELECT sqlite_version();'`.
   The driver needs libodbcinst.so.2 and clients use libodbc.so.2.
   The packaged manager also needs libltdl.so.7. Check build-info.txt
   for the exact dependencies and libc. Use a dynamically linked Python
   with ELF section headers for the optional deployment helper.
3. For a private test, use an empty temporary directory as HOME and
   ODBCSYSINI in a new shell. Set ODBCINI to the absolute path of
   .odbc.ini inside that directory. Copy odbc.ini.example there as
   .odbc.ini. Replace the two /absolute/path prefixes with the
   actual driver and test database directories. Use a disposable,
   existing database. Connect with DSN=CISExample from a matching
   unixODBC application in the same shell. Expect read-only access.
   Update the paths if you move either file.
4. Close the client and the temporary shell when done. No system
   profile, driver installation or change to the system sqlite3
   command is required. This directory is independent of Windows DSNs.

SQL_DRIVER_VER retains 0.99991 for compatibility. The CIS package
version appears in the driver filename and build-info.txt.

## Private installation and rollback

Starting with 0.8.0-alpha.3 the package includes `deploy-linux.py`. It
uses Python 3 and the standard library. Use a local filesystem with
symbolic links and directory locking. Run as your normal account.
Keep a trusted extracted package outside the installation so its helper
remains available even if the installation is damaged.

Choose a new directory under an existing private parent. The prefix
is dedicated to one driver architecture. Its path is stored in a private
`odbcinst.ini` and must stay fixed. Keep DSNs, database files, logs and
backups outside it. Close all clients before changing versions.
The example starts in the trusted extracted package and uses a fresh
working directory. Keep the printed path for future commands.

~~~bash
package=$PWD
work=$(mktemp -d)
echo "$work"
prefix="$work/cis"
python3 "$package/deploy-linux.py" --prefix "$prefix" install "$package"
python3 "$package/deploy-linux.py" --prefix "$prefix" status
"$prefix/current/sqlite3" -batch -init /dev/null :memory: 'SELECT sqlite_version();'
~~~

Create `$work/.odbc.ini` in that new directory. Use an absolute path to
an existing test database. The helper never edits this file.

~~~ini
[CISBrowse]
Driver=SQLite3 ODBC Driver (CIS fork)
Database=/absolute/path/example.db
NoCreat=1
ReadOnly=1
~~~

Launch the matching client in a subshell with a private unixODBC registry.
The system driver list is hidden in this subshell. The following example
requires pyodbc. It reads the engine version through the named DSN.

~~~bash
(
    export HOME="$work" ODBCSYSINI="$prefix" ODBCINI="$work/.odbc.ini"
    export ODBCINSTINI=odbcinst.ini
    python3 -c 'import pyodbc; c=pyodbc.connect("DSN=CISBrowse;"); print(c.execute("SELECT sqlite_version()").fetchval()); c.close()'
)
~~~

### Change versions

From the same shell, replace the example path with another trusted,
extracted package of the same architecture. Use the current helper.
It verifies the target field and both ELF machine types before activation.
Repeating an identical install is safe. Use versions reported by
`status` for rollback and return. The examples below use two amd64
releases. Neither of those earlier releases shipped for arm64.

~~~bash
python3 "$package/deploy-linux.py" --prefix "$prefix" install /path/to/another/package
python3 "$package/deploy-linux.py" --prefix "$prefix" status
python3 "$package/deploy-linux.py" --prefix "$prefix" activate 0.8.0-alpha.3
python3 "$package/deploy-linux.py" --prefix "$prefix" activate 0.8.0
~~~

The helper checks the source and staged files against SHA256SUMS and
retains a digest of that manifest. It refuses a different package with
the same version. A single `current` link switches both `driver.so` and
`sqlite3`. Clients already running may retain the old library.
`activate` checks the selected version, so a damaged active binary does
not prevent rollback to an intact version. Alpha.1 **ignores**
UnicodeSearch. Always set ReadOnly=1 explicitly if writes must be blocked
across rollbacks. The helper never migrates SQLite data.

### Remove the private installation

Close clients first. This removes **all installed versions** and the
private driver registry under the selected prefix.

~~~bash
python3 "$package/deploy-linux.py" --prefix "$prefix" remove
~~~

The helper checks each version and the registry before removing files.
If an unexpected file, changed registry or damaged package is found,
preserve user files and restore the original package contents before
retrying. The link switch is atomic. Removal consists of separate file
operations and can be interrupted. An external DSN stays on disk and
will fail to connect until the driver is installed again.

### Private deployment with cis5

Use the helper from a verified package built with the fix in `38ba432`
for all operations on a prefix containing cis5. Keep each package and
its checksum file intact. The earlier helper only recognized cis1 through
cis4. It reported `Unexpected manager` before creating the prefix on
glibc amd64 test.5 and test.6 and on every test.7 target.

Local builds with `CIS_BUILD_VERSION=0.12.0-test.8` from clean source
`38ba432` used SQLite 3.55.0 and unixODBC 2.3.12-cis5. The following
checks used temporary private directories and synthetic data.

| Check | Targets | Result |
| --- | --- | --- |
| Install, status, ODBC W query, CLI integrity checks and removal | amd64, i386, arm64, armhf and riscv64 with both glibc and musl | 10/10 passed. Database and DSN hashes stayed unchanged. |
| Install 0.11.0, upgrade to test.8, activate 0.11.0, reactivate test.8 | amd64 with both glibc and musl | Both passed. A new client loaded the selected manager and driver at each step. |
| Strict package regression with the shipped helper and pyodbc | glibc amd64 and i386 | Both passed. |
| Unknown or duplicate manager, damaged package, locking and reinstall | glibc amd64 | Rejected installs preserved the previous version or left the new prefix absent. |

Each ODBC probe checked the exact BIGINT and UTF-8 bytes after NFC.
The x86 tests ran on an amd64 host. ARM and RISC-V used QEMU user
mode. Repeat release checks on the selected candidate packages.

## Experimental Unicode search

For ordinary browsing, keep ReadOnly=1. Explicit cis_like_u16_0,
cis_nfc_u16_0 and cis_nfd_u16_0 work without the preview.

Starting with 0.8.0-alpha.2, add the following line inside a **named**
.odbc.ini section such as [CISExample] to test the preview on an
isolated copy of a database. Check for this setting in existing profiles
before upgrading from 0.8.0-alpha.1, which ignored it.

~~~ini
UnicodeSearch=1
~~~

SQLConnect and SQLDriverConnect read the profile value. After an external
edit, libodbcinst can return the cached value on immediate reconnects.
Restart the client or use two DSNs. On a fresh connection check
`SELECT char(223) LIKE 'SS'`. Expect 1 with preview and 0 by default.
See [the Capture filter replay](../unicode/INTERNATIONAL.md#capture-filter-replay).

Connection strings cannot enable or disable the preview. The default is 0.
DSN-less connections and the CLI keep ordinary behavior.
The preview changes LIKE, LOWER and UPPER for direct queries. NOCASE,
BINARY and stored text stay unchanged. From 0.12.0-alpha.6, add
`UnicodeSearchNFC=1` in the same named profile for NFC before LIKE.
Check `SELECT char(101,769) LIKE char(233)` on a fresh connection.
Expect 1 only with both keys enabled. Compatibility normalization and
language-specific casing are explicit SQL calls. Linguistic sort keys
need a compatible system libicui18n. See [Unicode query options](../unicode/README.md#search-and-sorting-options-in-0120-alpha6).

- The database opens read-only even with ReadOnly=0. Writes, DDL,
  temporary tables, ATTACH and mutable PRAGMAs are rejected.
- Leave LoadExt, AttachAs and JournalMode empty. Any occurrence of
  like, lower or upper in stored schema SQL, even in names or comments,
  prevents connection. Keep other clients from changing the schema.
- Leave the preview off for R-Tree databases. SQLite prepares internal
  writes for these indexes, which can block even SELECT, SQLColumns
  and integrity checks. Use ordinary ReadOnly=1 instead.

Remove the line or set it to 0 and reconnect to restore ordinary search.

## Launch with the patched driver manager

Run `./cis-odbc /path/to/client [arguments]` from this package or use
`"$prefix/current/cis-odbc" /path/to/client` after private installation.
Start a new client process. The launcher puts this package first on
LD_LIBRARY_PATH for the client and its children. Use a trusted directory.
Applications that load a fixed absolute library path or ignore the loader
environment can still use their own manager. Driver registration alone
does not switch a running application.

The included libodbc.so.2 is a modified unixODBC 2.3.12 build. It fixes
ANSI SQL_DIAG_MESSAGE_TEXT lengths and termination for Unicode drivers.
Keep the system libodbcinst.so.2 and libltdl.so.7 installed. See
unixODBC-LICENSE.txt and unixODBC-source.tar.gz for the source archives,
checksums, four patches and private build script. Extract the archive and run
`bash sources/build-private.sh sources` for a local comparison build.

## Choosing a driver manager

The application loads libodbc.so.2 before the CIS driver. Changing the
DSN, reinstalling the driver or updating the SQLite CLI cannot change
the manager inside an existing process. Use a new process for each test.

| Need | How to run | Expected behavior |
| --- | --- | --- |
| Corrected manager | `./cis-odbc /path/to/client` | Package libodbc.so.2 with the ANSI fix |
| Distribution manager | Start the client normally in a clean shell | Depends on the distribution build |
| Older runtime | Build and test a private manager on the target OS | No system library replacement |

### What is affected

With a Unicode driver, the ANSI entry points SQLGetDiagField and
SQLGetDiagFieldA can mishandle SQL_DIAG_MESSAGE_TEXT. In a control
returning the nine ASCII characters `UNIT TEST`, a NULL output and
zero capacity reported 18 bytes instead of 9. A three-byte output
returned SQL_SUCCESS_WITH_INFO and length 9 but contained `UNI`
without NUL. The expected bytes are `55 4e 00`. SQLGetDiagFieldW
correctly reports 18 bytes for this example. The driver cannot tell
which ANSI requests the manager translated to identical W requests.

We reproduced both symptoms on Debian amd64 with 2.3.11-2+deb12u1,
2.3.12-2+deb13u1 and 2.3.14-2, and with 2.3.12-2+deb13u1 on
native Debian arm64 and under AArch64 QEMU. Distribution backports may change the outcome. Test
the actual binary. SQL_DM_VER alone did not distinguish these builds.
The 42 cases are seven SQLite errors across ODBC 2, 3 and 3.8 and
two StepAPI settings. All underlying records agreed. The failure
concerns diagnostic text retrieval, including truncation and sizing.

### Keep the stock library

Prefer SQLGetDiagRecW for Unicode. For the tested ASCII messages use
SQLGetDiagRec or SQLGetDiagRecA with SQLSTATE and the native code.
On truncation retry the same record with reported length plus one
character for NUL, within the API capacity range. Do this before
another operation replaces the diagnostics. Never treat a truncated
ANSI field as a terminated string. Do not divide its length by two.
Converted byte counts depend on the encoding. The private fix also
copies a byte prefix on truncation, which may split a UTF-8 character.
Retrieve the complete text before decoding it. See the
[ODBC field contract](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlgetdiagfield-function?view=sql-server-ver17).

### Check the installed manager without SQLite

Start in the extracted package directory. Use an ordinary account,
a C compiler, unixODBC development headers and a UTF-8 locale.
This probe uses a disposable driver with a fixed error and no DSN.

~~~bash
package=$PWD
sha256sum -c SHA256SUMS
dpkg-query -W libodbc2 libodbcinst2
work=$(mktemp -d)
cd "$work"
tar xf "$package/unixODBC-source.tar.gz"
cc -shared -fPIC -Wl,-Bsymbolic -o both.so sources/both.c
cc -Wall sources/client.c -lodbc -o client
env -u LD_LIBRARY_PATH -u LD_PRELOAD ./client "DRIVER={$PWD/both.so};"
~~~

An affected manager prints `length=18 short_length=9 bytes=55 4e 49`
and exits 1. Exit 2 indicates a setup error. Compare with the packaged
manager in the same directory.

~~~bash
"$package/cis-odbc" ./client "DRIVER={$PWD/both.so};"
~~~

Expect exit 0, `length=9 short_length=9 bytes=55 4e 00`, an unchanged
guard byte and W_length=18. For an already running client on Linux,
inspect `grep 'libodbc\.so' /proc/PID/maps` using the actual PID.

### Apply the fix privately on an older system

All four patches target the Debian 2.3.12-2+deb13u1 source with iconv
and two-byte SQLWCHAR. The private package supports the Linux targets
listed above. A binary built on Debian 13 may need a newer glibc than an older host
provides. Rebuild in a matching development environment. Check the
driver's own dependencies separately. Older distributions and 32-bit
Linux builds have no release qualification from these tests.

Use the extracted sources above. The build needs Bash, a C toolchain,
make, autoconf, automake, libtool, libltdl development files, patch,
tar, gzip, xz and sha256sum. It uses the bundled archives offline,
verifies both hashes, applies Debian's patches, builds the baseline,
applies unixODBC-2.3.12-ansi-message.patch, unixODBC-2.3.12-utf8.patch,
unixODBC-2.3.12-connections.patch and unixODBC-2.3.12-runtime.patch
with zero fuzz, then rebuilds
DriverManager. It creates a private directory under /tmp. No make
install, root access, global loader setting or registry edit is needed.

~~~bash
(cd sources && sha256sum -c sources.sha256)
bash sources/build-private.sh sources >build.log 2>&1 && tail -1 build.log
~~~

Continue only after a successful build ending in a work directory.
Copy only the fixed manager to a new private directory. Keep the
distribution's libodbcinst.so.2. Test before starting an application.

~~~bash
build=$(sed -n 's/^work=//p' build.log)
test -n "$build" && test -f "$build/patched/libodbc.so.2"
private=$(mktemp -d "$HOME/cis-unixodbc.XXXXXXXX")
install -m 755 "$build/patched/libodbc.so.2" "$private/libodbc.so.2"
LD_LIBRARY_PATH="$private" ./client "DRIVER={$PWD/both.so};"
~~~

After exit 0 start a single client with
`LD_LIBRARY_PATH="$private" /path/to/client`. To roll back, close
that process and restart normally. Keep the temporary build until
the comparison is complete. Do not copy files over /usr/lib.

If maintaining another distribution revision, first use
`patch --dry-run --fuzz=0 -p1 < /absolute/path/to/unixODBC-2.3.12-ansi-message.patch`
in a clean, unpacked source tree after its distribution patches.
Apply each reviewed patch before checking the next one. Follow with
unixODBC-2.3.12-utf8.patch, unixODBC-2.3.12-connections.patch and
unixODBC-2.3.12-runtime.patch. Use patch -l for the last two patches to match normalized whitespace.
Review any offsets. Stop on rejected hunks or a pre-existing fix.
Apply the same command without `--dry-run` only after review, rebuild
with that distribution's options and repeat the control and full
tests. A clean patch application alone does not establish compatibility.
