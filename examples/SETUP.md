# Set up a sample

[Examples](README.md) · [Windows 98, 2000 and XP](LEGACY.md) · [Windows software in Wine](wine/README.md)

Use a new working folder and a driver matching the **application process**.
Keep test data outside the driver installation. Close the client before replacing
a library. **Verification pending** on native Windows and macOS for these recipes.

## 1. Make the database

Run from the repository root. Choose **one** method. `demo` is the shared
language exercise. For an application substitute the name from the table.

| Name | SQL in execution order | DSN |
| --- | --- | --- |
| `demo` | [demo.sql](data/demo.sql) | `CISDemo` |
| [`plates`](PLATES.md) | [plates.sql](data/plates.sql) | `DemoMechanical` |
| `capture` | [capture.sql](applications/orcad/capture.sql) | `DemoCapture` |
| `capture-full` | [capture.sql](applications/orcad/capture.sql) then [add-model.sql](applications/orcad/add-model.sql) | `DemoCaptureFull` |
| `capture-ru` | [capture-ru.sql](applications/orcad/capture-ru.sql) | `DemoCaptureRU` |
| `altium` | [resistors.sql](applications/altium/resistors.sql) | `DemoAltium` |
| `kicad` | [parts.sql](applications/kicad/parts.sql) | `DemoKiCad` |
| `measurements` | [Four-row LabVIEW fixture](industrial/measurements.sql) | `DemoMeter` |

For the [eight-row industrial batch](industrial/README.md#first-run)
use `meter.py collect` instead of the generator. Register the new `meter.db`
as `DemoMeter` in its own profile. The two exercises have different expected counts.

**With Python 3 and sqlite3** use [create.py](create.py). No ODBC binding
is required yet. On Windows use `py -3 examples\create.py demo`.
On Linux or macOS use `python3 examples/create.py demo`. It prints an
absolute path in a new temporary directory. For longer use supply a new
folder as the last argument, for example `python3 examples/create.py demo my-demo`.
The folder must not exist. Save the printed path. Capture model links need
[one more file](applications/orcad/README.md) before use.

**Without Python** use a SQLite shell or a graphical SQL editor. Create
a **new** UTF-8 database. Run only the SQL files from the chosen row,
in order, and close it. For example, in a new source copy with no `demo.db`,
start `sqlite3 demo.db` from the repository root. At the SQLite prompt enter

~~~text
.bail on
.read examples/data/demo.sql
.databases
.quit
~~~

Expect `1|Café 東京|436166C3A920E69DB1E4BAAC` in list mode. The shell
tests the file. Now connect through ODBC.

## 2. Choose one platform

### Windows

1. Use the [regular installer](../cis-fork/README.md#combined-windows-installer).
   For x86 applications install the x86 driver even on a 64-bit host.
2. On Windows x64 press **Win+R** and run `%SystemRoot%\System32\odbcad32.exe`
   for x64 or `%SystemRoot%\SysWOW64\odbcad32.exe` for x86.
   If the proposed name exists, leave it alone. Pick a new name throughout
   your copy, including client source or configuration.
3. Choose **User DSN → Add → SQLite3 ODBC Driver (CIS fork) → Finish**.
   On [General](../docs/WINDOWS-GUI.md#general) set **Data Source Name** to
   `CISDemo` or the table entry above. Browse to the existing database.
   Select **Do not create database** and **Open read-only**.
4. On **Compatibility** select **Standard Unicode** for the language
   exercises. Accept the preview and leave Unicode search off. For Capture
   or Altium use [their presets](../docs/CAD.md#register-a-user-dsn) instead.
   Recheck the path and both protection boxes, click **Test database**,
   then **OK**. Open the matching client under the same user.

### Linux

Follow the [distribution package list](../cis-fork/packaging/LINUX.md#choose-one-package-command)
and verify the [archive and C library](../cis-fork/packaging/LINUX.md#verify-the-download-and-the-c-library).
For native development add `build-essential unixodbc-dev` on Debian/Ubuntu,
`gcc gcc-c++ unixODBC-devel` on Fedora or `build-base unixodbc-dev` on Alpine.
For Clang install `clang` and the C++ standard library headers too.
Set `driver` below to the **actual absolute .so filename** from the
extracted directory, including any version suffix. Use a UTF-8 locale.

~~~sh
driver=/absolute/path/to/the/extracted-driver.so
~~~

Continue with [Private profile](#private-profile). For the bundled
manager use `/path/to/package/cis-odbc ./read-c` in place of
`./read-c`. Run again without that prefix for the system manager.
The launcher applies to a dynamically linked client in that process only.

### macOS

Use the [experimental archive and prerequisites](../cis-fork/packaging/MACOS.md#install-dependencies).
Install Command Line Tools with `xcode-select --install` if missing. After
Homebrew setup run `brew install unixodbc` and, if needed for the generator,
`brew install python`. Open a Terminal matching the client architecture.
Use the path to the extracted Universal 2 library.

~~~sh
odbc=$(brew --prefix unixodbc)
export PATH="$odbc/bin:$PATH"
driver="/absolute/path/to/sqlite3odbc-cis.dylib"
file "$driver" "$odbc/bin/isql"
~~~

Use the Homebrew unixODBC headers and libraries together. These examples
assume two-byte SQLWCHAR. Confirm which manager your host application
actually loads. iODBC and unixODBC can use different profiles and ABIs.

### Private profile

On **Linux or macOS** in the same fresh terminal, after setting `driver`,
replace `database` with the printed absolute path. Use the correct name
from the table as `dsn`. Use simple paths without INI metacharacters or
line breaks. Keep this terminal open. The files below are private to this
exercise and no system registration is needed.

~~~sh
database="/absolute/path/to/demo.db"
dsn=CISDemo
test -f "$driver" && test -f "$database" || exit 1
profile=$(mktemp -d) || exit 1
export ODBCSYSINI="$profile" ODBCINSTINI=odbcinst.ini ODBCINI="$profile/odbc.ini"
printf '[SQLite3 ODBC Driver (CIS fork)]\nDriver=%s\n' "$driver" > "$profile/odbcinst.ini"
printf '[%s]\nDriver=SQLite3 ODBC Driver (CIS fork)\nDatabase=%s\nNoCreat=1\nReadOnly=1\n' "$dsn" "$database" > "$ODBCINI"
printf 'Private registry: %s\n' "$profile"
~~~

For `demo` only, if installed, try `isql -v CISDemo` and enter the query below.
For other catalogs use their own queries. To keep several examples in one
profile, append distinct DSN sections to its `odbc.ini`. Never reuse an
existing DSN. Launch the program from this terminal. GUI launchers may
miss exported variables. See [persistent user profiles on macOS](../cis-fork/packaging/MACOS.md#connect-your-application)
and [private installation on Linux](../cis-fork/packaging/LINUX.md#private-installation-and-rollback).

## 3. Check and clean up

For `demo` use `DSN=CISDemo;`, no credentials, and run

~~~sql
SELECT id, label, hex(label) FROM sample WHERE id = 1;
~~~

Expect the same values as in step 1. Pick a [reader](README.md#languages).
If the driver manager reports `IM002`, check user, process bitness and profile.
If the table is missing, verify the saved absolute path. For incorrect glyphs,
compare the bytes and a wide reader before adjusting fonts or compatibility.
See [Troubleshooting](../docs/TROUBLESHOOTING.md).

Close clients, remove only the test User DSN on Windows, or close the
temporary terminal and discard only the printed profile directory on Unix.
Delete just the sample database and its disposable folder when finished.
