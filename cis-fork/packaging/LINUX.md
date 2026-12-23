# SQLite ODBC CIS for Linux amd64

Local alpha for Debian 13 amd64 with unixODBC 2.3.12. This is an
unofficial fork of Christian Werner's SQLite ODBC driver 0.99991.
See license.terms and UNICODE-LICENSE.txt. The driver and the sqlite3
command use the same bundled SQLite engine and CIS Unicode functions.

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

## Experimental Unicode search

For ordinary browsing, keep ReadOnly=1. Explicit cis_like_u16_0,
cis_nfc_u16_0 and cis_nfd_u16_0 work without the preview.

Starting with 0.8.0-alpha.2, add the following line inside a **named**
.odbc.ini section such as [CISExample] to test the preview on an
isolated copy of a database. Check for this setting in existing profiles
before upgrading from alpha.1, which ignored it.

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

## Diagnostic messages

On Debian 13 with unixODBC 2.3.12, prefer SQLGetDiagRec for ANSI clients.
A truncated SQLGetDiagFieldA message can lack its final NUL. A length-only
call can report the wide byte count. Full retries and the wide interface
returned the expected text in local tests.
