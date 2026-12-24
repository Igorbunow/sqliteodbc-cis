# SQLite ODBC CIS for Windows ARM64

This unsigned development package targets native Windows ARM64 processes.
It is an unofficial fork of Christian Werner's SQLite ODBC Driver 0.99991.
The driver and CLI share bundled SQLite 3.55.0 and the CIS Unicode 16
tables. See license.terms, UNICODE-LICENSE.txt and EXPAT-LICENSE.txt.

Verify the ZIP against its independently supplied SHA-256. Unpack it in
a new folder, separate from existing installations. SHA256SUMS covers
the extracted files. Use the x86 or x64 driver for clients of those
architectures, including emulated clients on Windows on Arm.

- Run the CLI directly in PowerShell with
  `.\sqlite3.exe -batch -bail -init NUL :memory: "SELECT sqlite_version();"`.
- The DBC command line and GUI programs are standalone. See DBC.md for
  conversion instructions. Work with copies of your DBC files.
- Use the separate ARM64 test client to load sqlite3odbc-cis.dll.
  The ZIP has no installer. Avoid the legacy installation entry points
  and keep the installed x86/x64 drivers and DSNs unchanged.

[Build and test instructions](https://github.com/Igorbunow/sqliteodbc-cis/blob/development/0.10.0/cis-fork/README.md#windows-arm64-test-build)
include the optional temporary ODBC profile. Test results apply to the
listed configurations only.
