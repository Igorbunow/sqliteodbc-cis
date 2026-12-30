# Experimental SQLite ODBC for macOS

Connect an application that uses **unixODBC** to a local SQLite file.
Start with a disposable database. The first test needs no Python, server,
system SQLite installation or system-wide driver registration.

[Choose a package](#choose-a-package) · [Install dependencies](#install-dependencies) ·
[Check the ZIP](#verify-and-extract-the-zip) · [First query](#try-a-private-data-source) ·
[Connect your application](#connect-your-application) · [Troubleshooting](#troubleshooting) ·
[Remove or upgrade](#remove-or-upgrade)

## Choose a package

From the [project releases](https://github.com/Igorbunow/sqliteodbc-cis/releases)
choose the **macos-universal2-experimental** ZIP and `SHA256SUMS`
from the same release. Use the same ZIP on Intel and Apple Silicon.
It includes `sqlite3odbc-cis.dylib` (the driver loaded by your client),
`sqlite3` (a standalone shell), build information, licenses and checksums.
Each binary contains two CPU slices. The optional local `macos-x86_64`
build contains only the Intel slice.

Open **Applications → Utilities → Terminal**. Run each command block in
the same window. Stop if a check fails. First identify your system.

~~~sh
sw_vers -productVersion
uname -m
sysctl -in sysctl.proc_translated
~~~

The binaries target **macOS 14 or later**. A translated process reports
`1` on the last line. A native session can show `0` or no value.
In **Apple menu → About This Mac** look for Chip or Processor. In
Finder select the application and press **Command-I** to check its Kind.
Use a native Terminal and native application for the first test.

| Client process | Expected `uname -m` in matching Terminal | Required unixODBC prefix |
| --- | --- | --- |
| Apple Silicon, native | `arm64` | `/opt/homebrew/opt/unixodbc` |
| Intel Mac, native | `x86_64` | `/usr/local/opt/unixodbc` |

The program, manager and driver slice must agree. A Universal application
can still run under [Rosetta](https://support.apple.com/en-us/102527).
On Apple Silicon an Intel-only client would need an Intel manager and the
Intel slice in the same process. The ARM Homebrew installation cannot
supply that manager. Prefer the native client. Rosetta is unqualified.

**Compatibility boundary.** This kit targets Homebrew unixODBC with
two-byte `SQLWCHAR`. Ask which manager your application uses. An iODBC
client, a four-byte `SQLWCHAR` build, or a client with a private manager
needs separate qualification. The ZIP excludes the Linux private manager,
Windows GUI, DBC tools, snapshot publisher and optional ICU adapter.

## Install dependencies

| Item | When you need it |
| --- | --- |
| Homebrew and its `unixodbc` formula | Required for this ODBC path. The formula supplies the manager, `libodbcinst.2.dylib`, `isql` and `odbcinst`. |
| Apple Command Line Tools for Xcode | Needed for `lipo` and `otool` below and when Homebrew must build from source. Full Xcode is unnecessary for this walkthrough. |
| Bundled `./sqlite3` | Creates the sample. No `brew install sqlite` step is needed. |

1. Check `xcode-select -p`. If no developer tools are selected, run
   `xcode-select --install`, finish the Apple dialog, then check
   `xcrun --find lipo` and `xcrun --find otool`.
2. Run `command -v brew` and `brew --prefix` if it is installed.
   If missing, use the [official Homebrew installer](https://brew.sh/)
   for your architecture. On that page copy the command under **Install
   Homebrew** into Terminal, review it, then press Return. Follow the
   prompts and complete the printed **Next steps** for your shell. Initial provisioning may require an
   administrator. On managed Macs use the administrator's approved route.
   Check [installation requirements](https://docs.brew.sh/Installation)
   and [support tiers](https://docs.brew.sh/Support-Tiers) before starting,
   especially on Intel or macOS 14. Homebrew may have limited support
   or no prebuilt package even when the driver targets your OS.
3. If Terminal cannot find an existing installation, run **one** line for
   the current window. Use the installer instructions for future windows.

~~~sh
# Native Apple Silicon
eval "$(/opt/homebrew/bin/brew shellenv)"
~~~

~~~sh
# Native Intel
eval "$(/usr/local/bin/brew shellenv)"
~~~

4. Install [unixODBC](https://formulae.brew.sh/formula/unixodbc) as
   your regular user and inspect the result.

~~~sh
brew install unixodbc
brew list --versions unixodbc
brew --prefix unixodbc
"$(brew --prefix unixodbc)/bin/odbcinst" -j
file "$(brew --prefix unixodbc)/bin/isql"
ls -l "$(brew --prefix unixodbc)/lib/libodbcinst.2.dylib"
~~~

Check the prefix against the table. Save the `odbcinst -j` paths for
your own application. An installation in a custom prefix may contain
the right library but the driver expects the path in the table.

## Verify and extract the ZIP

Put **one** ZIP and the release `SHA256SUMS` together in a new folder
named `CISDownload` in Downloads. Keep the ZIP if the browser also
expanded it. Move any auto-extracted folder elsewhere before unpacking. From a fresh folder run

~~~sh
(
  set -eu
  cd "$HOME/Downloads/CISDownload"
  set -- sqliteodbc-cis-macos-universal2-experimental-*.zip
  test "$#" -eq 1 && test -f "$1" || exit 1
  awk -v f="$1" '$2 == f {print}' SHA256SUMS | shasum -a 256 -c -
  unzip -q "$1"
)
~~~

Expect `OK` for the ZIP. Stop on any error. The outer manifest covers
all release downloads. The filter selects only your ZIP. If you already
verified and extracted the archive, start inside the extracted folder
and skip the next `cd`. You can also type `cd `, drag that folder from
Finder into Terminal and press Return.

~~~sh
cd "$HOME/Downloads/CISDownload"/sqliteodbc-cis-macos-universal2-experimental-*/
(
  set -eu
  shasum -a 256 -c SHA256SUMS
  cat build-info.txt
  for binary in ./sqlite3 ./sqlite3odbc-cis.dylib; do
    lipo -archs "$binary"
    codesign --verify --strict --all-architectures "$binary"
  done
  otool -arch "$(uname -m)" -L ./sqlite3odbc-cis.dylib
)
~~~

For Universal 2 expect `target=macos-universal2`, both `x86_64` and
`arm64` for each file and the matching unixODBC library path. The inner
manifest covers the extracted files. The binaries have **ad hoc**
signatures without Developer ID or Apple notarization. Successful
checksums and signature checks do not grant permission to run. If macOS
blocks a file, stop and follow [Apple guidance](https://support.apple.com/en-us/102445)
and your organization's policy. Keep system security protections enabled.

## Try a private data source

A data source name (DSN) identifies the driver and file to open. This
test creates a private registry and an existing sample database under a
fresh temporary directory. It never edits your normal profiles. Run it
**inside the verified package folder**.

~~~sh
(
  set -eu
  client="$(brew --prefix unixodbc)/bin/isql"
  test -x "$client"
  test -f "$PWD/sqlite3odbc-cis.dylib"
  work=$(mktemp -d)
  printf 'Test directory: %s\n' "$work"
  export HOME="$work" ODBCSYSINI="$work" ODBCINSTINI=odbcinst.ini ODBCINI="$work/odbc.ini"
  printf '[CISMacDriver]\nDriver=%s\n' "$PWD/sqlite3odbc-cis.dylib" > "$work/odbcinst.ini"
  printf '[CISMacDemo]\nDriver=CISMacDriver\nDatabase=%s\nNoCreat=1\nReadOnly=1\n' \
    "$work/demo.db" > "$ODBCINI"
  ./sqlite3 -batch -bail -init /dev/null "$work/demo.db" \
    "CREATE TABLE sample(label VARCHAR(12)); INSERT INTO sample VALUES ('CIS'); SELECT count(*) FROM sample;"
  printf 'SELECT label FROM sample;\n' | "$client" -b -v CISMacDemo
)
~~~

First expect `1` from the bundled shell. Then expect **one row containing
`CIS`** from `isql`. The second result confirms an ODBC connection and
a read from the same file. The test DSN is read-only and `NoCreat=1`
prevents a new database appearing at a misspelled path. The parentheses
limit the environment changes to this test. Close the client before
deleting only the printed temporary directory. Leave it in place if you
want to use `demo.db` in the next step.

## Connect your application

### Keep a private profile for a command-line client

Move the whole verified package to a stable, user-owned directory first.
Open Terminal in that folder. In the example below change the database
line to the absolute path of an existing **copy** of your SQLite file.
For a rehearsal use the printed test directory followed by `/demo.db`.
Use ordinary paths without newlines or INI delimiters.

~~~sh
(
  set -eu
  database="$HOME/Documents/catalog.db"
  test -f "$database" || { echo "Check the database path"; exit 1; }
  test -f "$PWD/sqlite3odbc-cis.dylib" || { echo "Open the package folder"; exit 1; }
  profile="$HOME/Library/Application Support/CIS-ODBC"
  umask 077
  mkdir "$profile"
  printf '[MyCatalog]\nDriver=%s\nDatabase=%s\nNoCreat=1\nReadOnly=1\n' \
    "$PWD/sqlite3odbc-cis.dylib" "$database" > "$profile/odbc.ini"
  printf 'Private profile: %s\n' "$profile/odbc.ini"
)
~~~

This creates a new directory once. If it already exists, `mkdir` stops
the block before writing. Inspect the existing profile rather than
overwriting it. To connect now or from a new Terminal window run

~~~sh
(
  export ODBCINI="$HOME/Library/Application Support/CIS-ODBC/odbc.ini"
  printf '%s\n' 'SELECT sqlite_version();' "SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name;" |
    "$(brew --prefix unixodbc)/bin/isql" -b -v MyCatalog
)
~~~

Expect the SQLite version and your table names. For an interactive
session use `"$(brew --prefix unixodbc)/bin/isql" -v MyCatalog` inside
the same parentheses after the export. Enter one SQL statement per line
and type `quit` to leave. To start another unixODBC client, replace the
query pipeline with its executable and connect using `DSN=MyCatalog;`.
The private file contains the full driver path, so no driver registry
entry is required.

### Use a desktop application

A Finder launch generally does not inherit a Terminal's temporary
variables. First check the application's documented ODBC manager and CPU.
If it uses this Homebrew unixODBC configuration, open a fresh Terminal
and run `"$(brew --prefix unixodbc)/bin/odbcinst" -j`. Use the reported
**USER DATA SOURCES** path. Back up that file if it exists. Add a
uniquely named section in a plain text editor, leaving existing
sections intact. Replace both paths with real absolute paths. INI
entries do not expand `$HOME` or `~`.

~~~ini
[MyCatalog]
Driver=/Users/yourname/Drivers/CIS/sqlite3odbc-cis.dylib
Database=/Users/yourname/Documents/catalog.db
NoCreat=1
ReadOnly=1
~~~

Test the ordinary user DSN in that new Terminal with
`"$(brew --prefix unixodbc)/bin/isql" -v MyCatalog`. Reopen the app,
choose its ODBC connection, select `MyCatalog` or enter `DSN=MyCatalog;`,
leave username and password empty for this sample, and run
`SELECT sqlite_version();`. A successful Terminal test cannot establish
which profile a sandboxed app reads. If it uses another manager or
isolated configuration, follow that application's instructions.

Keep `ReadOnly=1` for browsing. Only for an intended writable **copy**,
close the client, back up the file, check write access to its directory,
change the entry to `ReadOnly=0` and reconnect. Keep `NoCreat=1` to
catch mistakes in the file name.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `brew: command not found` | Verify Homebrew is installed for this CPU and run the corresponding `shellenv` line. |
| `Bad CPU type` or wrong architecture | Compare Terminal, the application, `file` on `isql` and `lipo -archs` on the driver. Look for Rosetta. |
| Missing `libodbcinst.2.dylib` or cannot open driver | Compare `otool -L` for the selected slice with the Homebrew path and the absolute `Driver` entry. Confirm the file exists and macOS permits loading it. |
| `IM002` or DSN missing | Check spelling, `odbcinst -j`, `ODBCINI` and the manager used by this process. The temporary test profile expires when the block exits. |
| Database cannot open | Verify `Database` is absolute and points to an existing, readable file. Check the app's file access permissions. |
| Shell works but ODBC fails | Retest the private DSN with the exact Homebrew `isql` above. Check which of the two outputs was missing. |

## Remove or upgrade

Close clients first. For an upgrade, verify and test the new folder
separately. Update only the `Driver` line after it passes. Keep the old
folder to switch back. For removal, delete just the DSN section you
added or the dedicated private profile created for this test. Remove
the package folder when no clients use it. Keep databases, backups,
other DSNs and shared Homebrew packages.

## Report a result

The deployment target is a build setting. GitHub builds Universal 2 on
Linux and tests Intel separately when available. Check the test record
for the exact ZIP digest. Apple Silicon, macOS 14 itself, Rosetta and
specific applications require individual runtime evidence.

In a [project issue](https://github.com/Igorbunow/sqliteodbc-cis/issues)
include the ZIP SHA-256, `sw_vers`, `uname -m`, package commit from
`build-info.txt`, unixODBC version, client architecture, API, text
binding, SQLSTATE and which test failed. Use the synthetic example.
Remove private paths, credentials, real data and full traces.
