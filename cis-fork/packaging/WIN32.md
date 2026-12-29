# SQLite ODBC CIS for Windows x86

Local 32-bit test package for a 32-bit process on Windows x64. This is
an unofficial fork of Christian Werner's SQLite ODBC Driver 0.99991.
See license.terms and UNICODE-LICENSE.txt. The bundled SQLite
engine and Unicode 16 tables are shared by the DLL and CLI at build time.

## Standalone package

- The package is unsigned. Verify the archive against its independently
  supplied SHA-256 before use. SHA256SUMS lists the extracted files.
- Extract to a fresh directory outside the installed x64 driver. Both
  architectures use the same filenames. Never replace the x64 DLL with
  the x86 build.
- No installer or DSN registration is provided in this archive. Do not run
  the DLL's legacy installation entry points. Use the separate x86
  acceptance program to load this exact DLL in a temporary directory.
- The CLI starts directly from the extracted folder. From PowerShell run
  the following in-memory version check.

~~~powershell
.\sqlite3.exe -batch -bail -init NUL :memory: "SELECT sqlite_version();"
~~~

Compare the result with the SQLite version in build-info.txt. The built-in limit for memory-mapped files on this build
is 0x7fff0000 bytes. The default mapping size remains zero. Use small,
disposable copies for testing. A 32-bit process has less address space
than a 64-bit client.

The package targets the x86 ABI. It does not establish support for a
native 32-bit Windows installation, Windows XP, or deployment alongside
the installed driver.
Use the combined installer for a registered driver.
