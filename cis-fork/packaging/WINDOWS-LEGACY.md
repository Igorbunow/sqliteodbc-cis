# Experimental SQLite ODBC for Windows 98 and Windows 2000

Use an isolated, offline test VM with a recoverable snapshot. Both OS
families are obsolete. Keep this trial away from live instruments, real
measurements, shared databases and networks. Use trusted input only.
The binaries are unsigned. A PE audit or a Wine test cannot establish
that a particular installation of Windows, MDAC or a vendor client works.

## Pick one folder

| Folder | Guest and client | Included |
| --- | --- | --- |
| `win98` | Windows 98 or 98 SE (4.10), x86 | DSN-less ODBC DLL and cischeck |
| `win2000` | Windows 2000 SP4 (5.0), x86 | ODBC DLL with DSN dialogs, cischeck, SQLite CLI, cis-dbc, cis-dbc-gui and cis-snapshot |

Both use SQLite 3.53.4 with the built-in Unicode functions. No system
ICU integration or async callback notifications. Use a 32-bit client,
an i686-class CPU, long filenames and a working MSVCRT. For registration
and application tests you also need an existing Unicode-capable ODBC 3.x
manager (including SQLDriverConnectW) and its installed driver list.
The 2000 driver also uses ODBCCP32 and common controls. This package
never installs MDAC, replaces system DLLs or upgrades Windows.

## Prepare and check before registration

1. On the build host verify `sha256sum -c SHA256SUMS` next to the ZIP.
   For Actions downloads first extract the outer artifact. Extract the
   inner ZIP into an empty folder and repeat the check inside its top
   directory. Keep build-info.txt with your report.
2. On the guest, copy the **contents of just one profile** into a new,
   private `C:\CIS` on a local fixed disk. Use an administrator-controlled
   directory on Windows 2000. Keep the original filenames, including
   `sqlite3odbc-cis.dll`. Do not move the files while registered.
3. Open the guest command prompt. Use the following commands one at a
   time. Check the exit code after each step. Stop at the first failure.

~~~bat
C:
cd \CIS
cischeck direct
~~~

Expect `PASS`, the driver name, `direct W` and `commit rollback reopen`.
The program loads the adjacent DLL, creates a private temporary database
in the working directory, inserts Greek omega, rolls back a second row,
reopens and checks SQLite version, the OMIT_WAL flag, row count and
UTF-8 bytes. Expect `3.53.4:1:1:CEA9` on 98 and `3.53.4:0:1:CEA9` on
2000. A successful run deletes its test database and leaves the registry
alone. On failure keep the reported temporary file and console text.

## Register, use and remove

Close ODBC applications. On 2000 use an administrator account for install
and removal. Save a snapshot first. Run in the same directory.

~~~bat
cischeck install
cischeck manager
~~~

Installation repeats the direct test. It refuses the wrong OS, duplicate
driver name, missing driver list or an existing registration. The manager
test uses ANSI and wide connections through the system ODBC manager.
Expect `PASS install` and `PASS` with `manager A/W`. The direct test alone
does not check MDAC or the application's ODBC calls.

For an application test create a new `C:\DATA` and choose the matching
SQLDriverConnect string below. Start with a new disposable file.

~~~text
Driver={SQLite3 ODBC Driver (CIS 98)};Database=C:\DATA\TEST.DB;
Driver={SQLite3 ODBC Driver (CIS 2000)};Database=C:\DATA\TEST.DB;
~~~

On 98 use SQL_DRIVER_NOPROMPT, short absolute ASCII filenames and ASCII
connection attributes. Do not use DSNs, URIs, network drives, environment
variables, AttachAs, LoadExt, query metrics, access profiles or multi-file
catalogs. The 9x VFS uses ANSI filenames, rollback journals and in-memory
temporary storage. WAL, memory mapping and extension loading are compiled
out. Use one process and one local database at a time. Keep data small.
To transfer a WAL database use a consistent offline copy converted to
DELETE journal mode on a supported host, close it and verify integrity
before transfer. Never discard a live -wal or -shm file. Close an idle
ODBC 2 cursor explicitly with SQLFreeStmt(SQL_CLOSE).

On 2000 the DSN setup and Unicode file APIs are available. Test optional
DSNs with a new name and remove them separately. To check the CLI, run
`sqlite3.exe :memory: "SELECT sqlite_version();"`. The DBC guide is in
DBC.md at the archive root. Test the GUI and dialogs manually.

After testing close clients and run from the original location.

~~~bat
cischeck remove
~~~

Expect `PASS remove`. Under
`HKEY_LOCAL_MACHINE\Software\ODBC\ODBCINST.INI` the tool manages only
the named driver subkey (Driver, plus Setup on 2000) and its Installed
value under ODBC Drivers. It checks the stored path and values before
removal. Changed entries are refused. No DSNs, databases or files are
removed by this command. Verify both entries are gone before deleting
the test folder. If anything differs, keep the evidence and restore the
VM snapshot. Do not edit or replace the machine's ODBC components.

Record OS and service pack, CPU, MDAC and MSVCRT versions, client bitness,
the exact build and checksums, command output, any missing DLL or entry
point, and a reproduction with synthetic data. Check real application
read, write, rollback, restart and cleanup on a disposable clone before
considering any further evaluation.
