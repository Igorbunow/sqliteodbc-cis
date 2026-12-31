# Run a Windows ODBC application in Wine

[Catalog](../README.md) · [Regular Windows setup](../../cis-fork/README.md#combined-windows-installer) · [Native Linux clients](../SETUP.md#linux)

This walkthrough needs **no application source code**. Start with a copy of
your existing software in a **new** prefix, a private directory containing
its own Wine registry and C: drive. The route here is Windows application →
Wine's built-in `odbc32.dll` → Windows CIS driver → local SQLite file.
An application running directly on Linux uses a different manager and DSN.
A working Linux `isql` query alone cannot verify this Windows path.

**Verification pending** for third-party applications, macOS Wine builds
and other prefix layouts. A prefix separates settings. It does not sandbox
an EXE or protect files the current user can access. Use trusted software
and synthetic data, without administrator privileges, production files,
instruments, license changes or replacement system DLLs.

## 1. Prepare a separate prefix

On Linux x86-64 install Wine with Windows x86 and x64 execution support
from your distribution or [WineHQ](https://gitlab.winehq.org/wine/wine/-/wikis/Download).
Check `wine --version`. Use `file /path/to/application.exe` to distinguish
PE32 x86 and PE32+ x86-64. An installer may have a different architecture
from the program. Install both driver architectures if uncertain.
Use a graphical desktop and one fresh Bash terminal at the repository root.

~~~sh
work=$(mktemp -d "$HOME/cis-wine.XXXXXXXX") || exit 1
export WINEPREFIX="$work/prefix"
printf 'Keep this path: %s\n' "$WINEPREFIX"
WINEARCH=win64 wineboot -u
wine cmd /c ver
~~~

Save the printed prefix. In a later terminal set
`export WINEPREFIX="/absolute/path/printed/above"` first. Without it
Wine may select another registry. Never change an existing prefix's
architecture in place. Keep the same Wine installation for all steps.

## 2. Install and verify the Windows driver

Download and [verify](../../docs/BUILDING.md#verify-a-release-download)
the regular combined Windows installer. Use the Linux path to your actual
EXE. The following opens the installer in the test prefix.

~~~sh
wine "/absolute/path/to/the/windows-installer.exe"
~~~

Select x64 and x86, keep the default destination, leave PATH and
shortcuts off and finish. The sample does not require any optional tools.
Check both registrations in a 64-bit prefix.

~~~sh
wine reg query 'HKLM\Software\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)' /v Driver /reg:64
wine reg query 'HKLM\Software\ODBC\ODBCINST.INI\SQLite3 ODBC Driver (CIS fork)' /v Driver /reg:32
~~~

Expect the matching `x64` and `x86` paths to `sqlite3odbc-cis.dll`.
A missing entry is an installation or architecture issue. Do not copy
a Unix .so into the Windows directory or override Wine's driver manager.

## 3. Connect without disturbing another DSN

Create the [demo](../SETUP.md#1-make-the-database) on Linux in the new
prefix. This command prints the Linux filename. Within Wine the file is
`C:\CISDemo\demo.db`. Use a local readable file with a short ASCII path.

~~~sh
python3 examples/create.py demo "$WINEPREFIX/drive_c/CISDemo"
~~~

If the application accepts a full connection string, try

~~~text
Driver={SQLite3 ODBC Driver (CIS fork)};Database=C:\CISDemo\demo.db;ReadOnly=1;NoCreat=1;
~~~

If it needs a DSN, review [demo-dsn.sh](demo-dsn.sh) and run it **once**
in this fresh prefix. It checks the installed name and demo file and
writes only the current Wine user's `CISDemo` values and data-source list
entry. It refuses an existing User DSN. A partial setup should be inspected
in the test prefix. Do not rerun against a production prefix.

~~~sh
sh examples/wine/demo-dsn.sh
~~~

For a measurement log the same helper accepts `meter` to create
`DemoMeter` for `C:\DemoMeter\meter.db`. Follow the [meter commands](../industrial/legacy/README.md#wine-on-linux)
and check the [Wine ADO limitation](../industrial/scada/README.md#windows-script-host-and-wincc).

Expect `Database`, `ReadOnly=1` and `NoCreat=1`. Restart the client after
registration. Choose `CISDemo` or enter `DSN=CISDemo;`. Leave credentials
empty. If your application needs a **specific schema**, create a separate
synthetic file for it, a different DSN and a copy of its own configuration.
For example, the [Capture](../applications/orcad/README.md) and
[Altium](../applications/altium/README.md) catalogs require different tables
and presets. Their native Windows results do not validate those products in Wine.

## 4. Open the application

Run its trusted installer in the **same** prefix if it needs one. For an
installed application replace the example directory and filename below.
Starting from its own folder also helps programs that use relative paths.

~~~sh
(cd "$WINEPREFIX/drive_c/Program Files/Example" && wine ./Example.exe)
~~~

For 32-bit software check `Program Files (x86)` too. Use the program's
ODBC database selector. In a query window run

~~~sql
SELECT id, label, hex(label) FROM sample WHERE id = 1;
~~~

Expect `1`, `Café 東京` and `436166C3A920E69DB1E4BAAC`. If the program
has no query window, browse table `sample` or compare with the [MinGW C](../languages/c/README.md)
client via `wine ./read-c.exe`. For a Unicode control run
`wine ./read-cpp.exe` after the [C++ cross-build](../languages/cpp/README.md).
A successful control isolates basic connectivity from the application's
catalog enumeration, binding, font and startup behavior.

## What to expect

With WineHQ 11 on Debian amd64 in a fresh win64 prefix, the combined
Windows package installed both drivers. The [example check](../../cis-fork/tests/README.md#example-catalog)
read the same User DSN from x86 and x64 C, C++ and Go with the C++ bridge.
Windows x64 Python also read the label and passed the in-memory transaction.
Re-registering the DSN stopped and the original file remained identical.

| Symptom | Next check |
| --- | --- |
| Missing DSN or `IM002` | Compare `WINEPREFIX`, driver views, DSN spelling and client bitness. A launcher may start its own prefix. |
| Wrong path or missing table | Check the Windows path in `wine reg query 'HKCU\Software\ODBC\ODBC.INI\CISDemo'`. Use `winepath -w /absolute/path/to/file.db` to inspect a mapping. |
| Bytes match, display differs | Compare a wide reader, application code page and font. A missing glyph and a literal question mark in storage are different failures. |
| Connect works but table browser fails | [WineHQ #61162 results](../../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#alpha7-windows-catalog-matrix) include failures in ANSI metadata calls. The tested W calls worked. Explicit A exports can terminate the client. |
| `SQL_INVALID_HANDLE` while allocating an explicit descriptor | [WineHQ #61161 results](../../cis-fork/tests/WINDOWS-ACCEPTANCE.md#winehq-bug-61161). A successful connect does not test allocation. |
| Go stops at `SQLSetEnvUIntPtrAttr` | The [Go adapter](../languages/go/README.md) requests pool matching before opening the database. Changing the DSN cannot fix this stage. |

For a disposable reproduction only, capture `WINEDEBUG=+odbc wine ./read-c.exe 2>odbc.log`.
Logs can contain paths, credentials, SQL and values. Inspect locally.
Record Wine version, process bitness and the first failing operation.
With a closed-source EXE, try an available Unicode mode, a separately
tested Wine version in another prefix or a native Windows control.
Do not change the live schema or disable write protections to compensate.

## 5. Finish

Close all applications in the test prefix. Run `wineserver -w` with that
same `WINEPREFIX` and wait for them to exit. Keep the printed test directory
to repeat later, or discard just that new directory after checking its contents.
Close the test shell. Leave other prefixes and host ODBC files alone.
