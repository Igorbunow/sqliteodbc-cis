# SQLite ODBC CIS for Linux amd64 and arm64

Check the target in build-info.txt before running the package. Use
linux-amd64 on Debian 13 x86-64 and linux-arm64 on Debian 13 AArch64.
The arm64 package is experimental pending native acceptance. Use a
64-bit client and unixODBC for the same architecture. This is an
unofficial fork of Christian Werner's SQLite ODBC driver 0.99991.
See license.terms and UNICODE-LICENSE.txt. The driver and the sqlite3
command use the same bundled SQLite engine and CIS Unicode functions.

For clients sending UTF-8 through unixODBC ANSI calls, use a UTF-8
locale such as `C.UTF-8`. With `LC_ALL=C` on Debian 13, unixODBC
2.3.12 converted Cyrillic SQL literals incorrectly before SQLite
evaluated them. Wide calls preserved the text in both locales.

## Check and try the package

1. Keep the directory together. From that directory run
   `sha256sum -c SHA256SUMS`. This detects changes relative to the
   accompanying list. Obtain the package from a trusted source.
2. Check the CLI with
   `./sqlite3 -batch -init /dev/null :memory: 'SELECT sqlite_version();'`.
   The driver needs libodbcinst.so.2 and clients use libodbc.so.2.
   Both binaries use glibc and libm. See build-info.txt for versions.
3. For a private test, use an empty temporary directory as HOME and
   ODBCSYSINI in a new shell. Set ODBCINI to the absolute path of
   .odbc.ini inside that directory. Copy odbc.ini.example there as
   .odbc.ini. Replace the two /absolute/path prefixes with the
   actual driver and test database directories. Use a disposable,
   existing database. Connect with DSN=CISExample from a 64-bit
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

Launch the 64-bit client in a subshell with a private unixODBC registry.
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

Reconnect to read the setting. SQLConnect and SQLDriverConnect use the
profile value. Connection strings cannot enable or disable it. The
default is 0. DSN-less connections and the CLI keep ordinary behavior.
The preview changes LIKE, LOWER and UPPER for direct queries. NOCASE,
BINARY and Unicode normalization stay unchanged.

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
checksums, patch and comparison script. Extract the archive and run
`bash sources/build-private.sh sources` for a local comparison build.

## Diagnostic messages with a stock manager

On Debian 13 with unixODBC 2.3.11, 2.3.12 or 2.3.14, use
SQLGetDiagRec for ANSI messages. A length-only SQLGetDiagField or
SQLGetDiagFieldA call can return a wide byte count. A truncated
message can lack its final NUL. The wide interface and full retries
returned the expected text in the tested cases.
