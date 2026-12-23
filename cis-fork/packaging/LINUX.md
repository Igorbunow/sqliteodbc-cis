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

Use ReadOnly=1 explicitly for browsing. The experimental Windows
UnicodeSearch setting has no effect in this alpha. Use explicit
cis_like_u16_0, cis_nfc_u16_0 and cis_nfd_u16_0 functions.
SQL_DRIVER_VER retains 0.99991 for compatibility. The CIS package
version appears in the driver filename and build-info.txt.
