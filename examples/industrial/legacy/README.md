# Read an archive with a C89 client

[Industrial examples](../README.md) · [Source](meter.c) · [ODBC header](../../languages/native.h) · [Old Windows setup](../../LEGACY.md)

**Tested** with GCC and Clang on Debian and with MinGW-w64 x86/x64
clients in Wine. **Verification pending** on actual Windows 98/98 SE,
2000 SP4, XP SP3 x86, XP Professional x64 SP2, current Windows,
macOS, Visual C++ and Borland compilers. A successful Wine run cannot
verify an older kernel, MDAC, SDK or C runtime.

This standalone viewer prints ASCII, including raw signed microvolts.
It uses ODBC 3 handles, `SQL_DRIVER_NOPROMPT`, `SQLBindCol` and an
indicator for each column. On SQL NULL it never displays a previous
number left in the buffer. No OPC stack, Python, browser, ADO or
SQLite library is linked into this client.

## Prepare on a modern host

1. [Generate the eight readings](../README.md#first-run). Prefer the
   [verified snapshot](../archive/README.md#2-create-a-consistent-copy)
   for transfer. For this small closed example you can also use
   `meter-run/meter.db` after checking `PRAGMA journal_mode;` returns
   `delete` and `PRAGMA integrity_check;` returns `ok`. Close all handles.
2. For an old system use an offline disposable guest with no connected
   equipment or production software running. Follow the
   [profile and registration checks](../../LEGACY.md#1-prepare-a-disposable-machine)
   for that guest. Substitute the **meter** file and path below for the
   general language sample. Leave the guest's MDAC and system DLLs intact.
3. Keep the source tree's relative paths. If copying only the required
   files to an 8.3 filesystem, put `meter.c` and `native.h` together in a
   new local directory and change just the include to `#include "native.h"`
   in the copied source.

## Select an input and build

| Client | Compile definition | Connection |
| --- | --- | --- |
| 98 / 98 SE x86 | `CIS_WIN98` | CIS 98 driver, `C:\DATA\METER.DB` |
| 2000 SP4 x86 | `CIS_WIN2000` | CIS 2000 driver, `C:\DATA\METER.DB` |
| XP x86 / x64 | `CIS_XP` | CIS XP experimental driver of the same bitness, `C:\DATA\METER.DB` |
| Current Windows, Linux or macOS | None | Read-only `DemoMeter` DSN pointing to the selected file |

For the first three rows copy the verified test file to the unused
local path `C:\DATA\METER.DB`. For the last row
[set up the DSN](../../SETUP.md#2-choose-one-platform) in the client
environment. The [shared header](../../languages/native.h) selects the
matching driver. All routes append `ReadOnly=1;NoCreat=1;`. On Windows 98
use the DSN-free route only, short ASCII paths, one process and a
local DELETE-journal database. Review the
[98 and 2000 limits](../../../cis-fork/packaging/WINDOWS-LEGACY.md)
or [XP package](../../../cis-fork/packaging/WINDOWS-XP.md) first.

### Windows

Change directory to `examples\industrial\legacy` (or the short copy).
Use one command below with the **matching** definition, architecture,
SDK and runtime. Only use a compiler that targets your intended guest.
For an ordinary DSN build omit the definition.

~~~bat
cl /TC /W4 /DCIS_WIN98 meter.c odbc32.lib
bcc32 -tWC -DCIS_WIN2000 meter.c
gcc -std=c89 -Wall -DCIS_XP meter.c -lodbc32 -o meter.exe
~~~

For Visual C++ 6 use a Win32 console project and ODBC 3 headers. In
classic C++Builder choose the Console Wizard, disable VCL and precompiled
headers, and keep only the supplied `main`. Add the definition in the
project options. For unresolved ODBC symbols see the
[OMF import library steps](../../LEGACY.md#3-build-with-the-original-toolchain).
On a current Visual Studio developer prompt use `cl /TC meter.c odbc32.lib`.
Run `meter.exe` and check `echo %ERRORLEVEL%` in CMD on NT-based guests or
`.\meter.exe` and `$LASTEXITCODE` in PowerShell. In Windows 98 COMMAND.COM
use `if errorlevel 1 echo FAILED` immediately after `meter.exe`.

### Linux and macOS

Install the [ODBC headers](../../SETUP.md#linux) or use
[Homebrew unixODBC](../../SETUP.md#macos). From the repository root
on Linux choose GCC or Clang. Run with the same private DSN variables.

~~~sh
gcc -std=c89 -Wall examples/industrial/legacy/meter.c -lodbc -o meter
./meter
"$(dirname "$driver")/cis-odbc" ./meter
~~~

On macOS use

~~~sh
odbc=$(brew --prefix unixodbc)
clang -std=c89 -I"$odbc/include" examples/industrial/legacy/meter.c -L"$odbc/lib" -lodbc -o meter
./meter
~~~

### Wine on Linux

Use the [fresh prefix and regular Windows driver](../../wine/README.md#1-prepare-a-separate-prefix)
including both x86 and x64. From the repository root after closing the batch
copy the database to the private C: drive. Use a new folder. Install
MinGW-w64 for cross-compilation (Debian package `mingw-w64`).

~~~sh
test -n "$WINEPREFIX" && test -d "$WINEPREFIX/drive_c" || exit 1
mkdir "$WINEPREFIX/drive_c/DemoMeter" || exit 1
cp meter-run/meter.db "$WINEPREFIX/drive_c/DemoMeter/meter.db"
sh examples/wine/demo-dsn.sh meter
i686-w64-mingw32-gcc -std=c89 examples/industrial/legacy/meter.c -lodbc32 -o meter32.exe
x86_64-w64-mingw32-gcc -std=c89 examples/industrial/legacy/meter.c -lodbc32 -o meter64.exe
wine ./meter32.exe
wine ./meter64.exe
~~~

The helper refuses a duplicate DSN. Do not use the historical driver
definitions with this regular installer. For historical DLL evidence see
[the isolated runs](../../../cis-fork/tests/README.md#industrial-examples).

## Verify and finish

Expect all eight sequences and a zero exit code. These lines distinguish a
missing reading from a real zero.

~~~text
2 2025-01-01T00:00:01Z CH1 MISSING
6 2025-01-01T00:00:05Z CH1 0 uV OK
8 2025-01-01T00:00:07Z CH2 MISSING
PASS 8 samples, 2 missing
~~~

The four-row fixture yields `PASS 4 samples, 1 missing` instead.
On failure record the failing operation, SQLSTATE, application bitness
and MDAC version. A missing entry point before the first query often
indicates the compiler runtime or SDK target. Close readers and follow
[guest cleanup](../../LEGACY.md#4-check-and-undo).
