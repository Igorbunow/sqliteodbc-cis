# Keep an older Windows client

[Catalog](README.md) · [Native C](languages/c/README.md) · [C++](languages/cpp/README.md) · [Managed runtimes](MANAGED.md)

**Verification pending on actual Windows 98, 98 SE, 2000 and XP, including
the historical compilers.** The preprocessor branches were built with
MinGW-w64 on Debian. Modern runtime libraries may need newer Windows APIs.
Build a client with its own period-compatible SDK and runtime for the guest.

**Reading instrument archives?** The [C89 meter reader](industrial/legacy/README.md)
uses `C:\DATA\METER.DB` with the legacy profiles. It has its own build
commands and expected output. The steps below use the language sample.

## 1. Prepare a disposable machine

1. Take an offline VM snapshot. Do not attach instruments, production files
   or network drives. Keep the existing MDAC, ODBC manager and redistributables.
2. On a supported host [create demo.db](SETUP.md#1-make-the-database).
   Close it. Copy just that fresh database in DELETE journal mode to
   `C:\DATA\TEST.DB` in the guest. Use a new local directory and short ASCII
   names. Never copy a live WAL database this way.
3. Select **one** profile and run its direct and installed checks first.
   Installation changes the guest's driver registry. Work in a clone.

| Guest | Driver and setup | Define for the C and C++ examples |
| --- | --- | --- |
| 98 / 98 SE x86 | [win98, cischeck direct, install and manager](../cis-fork/packaging/WINDOWS-LEGACY.md). No setup dialog, DSN, WAL or network path. | `CIS_WIN98` |
| 2000 SP4 x86 | [win2000 and cischeck](../cis-fork/packaging/WINDOWS-LEGACY.md). Setup dialogs available. | `CIS_WIN2000` |
| XP SP3 x86 or XP Professional x64 SP2 | [XP installer](../cis-fork/packaging/WINDOWS-XP.md#installed-driver). Match client bitness. The portable test alone does not register the driver. | `CIS_XP` |

## 2. Choose a connection

The define selects exactly one line in [native.h](languages/native.h).
Use `SQLDriverConnect` with `SQL_DRIVER_NOPROMPT`. The full strings for
adapting an existing program, in table order, are

~~~text
Driver={SQLite3 ODBC Driver (CIS 98)};Database=C:\DATA\TEST.DB;ReadOnly=1;NoCreat=1;
Driver={SQLite3 ODBC Driver (CIS 2000)};Database=C:\DATA\TEST.DB;ReadOnly=1;NoCreat=1;
Driver={SQLite3 ODBC Driver (CIS XP experimental)};Database=C:\DATA\TEST.DB;ReadOnly=1;NoCreat=1;
~~~

If your client only accepts a DSN, use the 2000 or XP setup and create
`CISDemo` pointing to the saved file with ReadOnly and NoCreat enabled.
Use **no define** for this DSN. For ADO with an existing MSDASQL provider
prefix the selected DSN-free string with `Provider=MSDASQL;` in a test copy.
An ADO, SQLDB or BDE client may require features missing from the 98 profile.
Test native C first. No BDE alias is needed for direct ODBC.

## 3. Build with the original toolchain

Copy the native sample tree to a short path if long names or spaces cause
problems. Keep the relative headers. In a developer command prompt change
to `examples\languages\c`. Substitute the desired define in each command.

**Visual C++ 6 or another matching Win32 SDK** with ODBC 3 headers and import
library. Select a console target, x86 and a runtime available in the guest.
For the C++98 version use `/GX` on older MSVC or `/EHsc` on newer MSVC.

~~~bat
cl /TC /DCIS_WIN98 read.c odbc32.lib
read.exe
cd ..\cpp
cl /GX /DCIS_WIN98 read.cpp odbc32.lib
read.exe
~~~

**Borland C++ 5.x or classic C++Builder Win32** with compatible ODBC 3
headers. Start a **Console Wizard** project with console application enabled,
VCL and precompiled headers off. Use the supplied existing `main` as the
only entry point. Enable exceptions for C++. Add the single define under
project compiler options. Use the matching Win32 import library if needed.
A typical classic `bcc32` command line from the C folder is

~~~bat
bcc32 -tWC -DCIS_WIN2000 read.c
read.exe
cd ..\cpp
bcc32 -tWC -DCIS_WIN2000 read.cpp
read.exe
~~~

If ODBC symbols are unresolved, use the vendor's OMF library or make a
local import library from that guest's actual **32-bit** manager with
[IMPLIB](https://docwiki.embarcadero.com/RADStudio/Florence/en/IMPLIB.EXE%2C_the_Import_Library_Tool_for_Win32).
For example, in a new build folder on 32-bit Windows 2000 use
`implib cisodbc.lib %SystemRoot%\System32\odbc32.dll`. Add the resulting
library to the project or append its path to the compiler command. On 98
locate the installed DLL in the Windows system directory. On 64-bit Windows
a 32-bit manager normally lives in SysWOW64. Do not mix MSVC COFF,
classic Borland OMF or Win64 libraries. If your SDK lacks ODBC 3 declarations,
stop and locate its matching headers and import library.

**Delphi and Visual Studio families.** For an existing ADO project start
with [Delphi](languages/pascal/README.md), [VB6](languages/vb6/README.md),
[VBA](languages/vba/README.md) or [VBScript](languages/vbscript/README.md).
Also see [Visual FoxPro](languages/foxpro/README.md),
[.NET Framework](MANAGED.md#classic-net-framework) and
[old JDBC clients](languages/java/README.md#existing-jdk-7-bridge).
Keep the installed runtime if it supports the API. A modern .NET SDK,
modern Go toolchain or current JDK is not a prerequisite for the native samples.

## 4. Check and undo

Expect `PASS 436166C3A920E69DB1E4BAAC` from C and `PASS 7 UTF-16 code units`
from C++. An entry-point or runtime DLL error occurs before an ODBC query.
Record OS/service pack, MDAC, compiler, CPU, driver, SQLSTATE and first
failing step. Close clients. Remove only the test DSN if created. Run
`cischeck remove` from the original 98/2000 folder or use the XP uninstaller
as documented. Verify the original files are intact or restore the snapshot.
