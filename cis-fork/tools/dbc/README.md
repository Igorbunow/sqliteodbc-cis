# Capture CIS DBC converter

For the surrounding workflow see the [Capture guide](../../../docs/APPLICATIONS.md#orcad-capture-cis) in the source tree.

This offline tool changes how Capture describes selected BIGINT columns.
It never connects to a database or modifies a DSN. It requires no Python,
ODBC, SQLite or Capture installation.

## Windows

In **Choose Components** the driver is required. The SQLite shell is
selected by default. Select either or both **OrCAD CIS DBC converter**
components if needed. Their EXEs run directly from the installation folder.
For standalone use copy the desired EXE, DBC.md and EXPAT-LICENSE.txt
from one architecture together. The win32 pair targets XP x86. Runtime testing on XP is still pending.
The combined installer supports architecture selection. Windows XP is unverified.

Use **Settings** in the Windows GUI to choose **Automatic**, **English**,
**Русский**, **Deutsch**, **Español**, **日本語**, **简体中文** or **繁體中文**.
Click **Apply language**. Automatic uses the Windows
display language with English fallback. The preference is shared with
the Windows ODBC dialogs for the same user. Switching language preserves
the open document and checked fields.

## Graphical interface

See the [Windows screenshot](../../../docs/WINDOWS-GUI.md#dbc-converter) for a single selected field.

1. Close Capture. Run `cis-dbc-gui.exe` on Windows or `cis-dbc-gui` on Linux.
   On Windows, choose **Open DBC…** and select the source .DBC. A file path may also be passed at startup. **About** works without loading a document.
2. Check the table and column pairs to convert. A single candidate is
   checked automatically. **Select all** and **Clear all** select all
   fields and clear all checks.
3. Click **Save a copy…**, enter an unused .DBC name and wait for the
   verification message. Existing files are never replaced.
4. Keep the original DBC. In a test project select the copy under
   **Options → CIS Configuration**. Verify the DSN and inspect the
   affected parts. To revert, select the original DBC again.

## Command line

Run these examples in the directory containing the CLI and the source
DBC. On Windows use `.\cis-dbc.exe` in place of `./cis-dbc`.

```sh
./cis-dbc "CIS_TYPES.DBC" --list
./cis-dbc "CIS_TYPES.DBC" --field "EdgeTypes" "Integer64" --output "Copy.DBC"
./cis-dbc "CIS_TYPES.DBC" --all --output "All.DBC"
```

The list is tab-separated UTF-8 when redirected. Repeat `--field` for
multiple exact table and database column names. Exit codes are 0 for
success, 1 for a file, XML or selection error and 2 for invalid syntax.
An empty list means the file has tables but no BIGINT candidates.

## File compatibility

The tool reads UTF-8 CFGManager XML (up to 64 MiB, depth 128) including
the tested CIS Version 17.2 layout. No version upgrade is performed.
For each selected DbTableCfg / DbFieldDef it changes DBFieldType from
-5 to 12 (SQL_VARCHAR), sets DBFieldPrecision to 20 and raises
DBFieldLength to at least 20. Other bytes, BOM, comments and line
endings are preserved. Repeated BIGINT pairs, ambiguous properties,
DTD declarations and missing or malformed numeric spans are rejected.
The source is checked again before exclusive output creation. A write
or verification failure can leave an incomplete new file. Discard that
copy and retry with a fresh name.

## Choosing a BIGINT mapping

* For a dedicated DSN, turn on **Compatibility → BIGINT as text** before
  configuring the library. With NoWCHAR on, check that the DBC uses
  VARCHAR(20). The checkbox leaves cached DBC entries untouched.
* To change only selected fields in an existing DBC, use **cis-dbc-gui.exe**
  as described above. Select the saved copy in Capture. The DSN can keep
  its native BIGINT setting for other fields and applications.

The field-specific mapping let Capture CIS 25.1 create a part with 2147483648 and
**BIGINT as text** off. For large identifiers in the parts list and
**Derive New Database Part**, also enable **Compatibility → BIGINT as text**
on a dedicated OrCAD CIS DSN. Reconnect and select the converted DBC.
On alpha.375 and RC1 the combination preserved 9007199254740993 when deriving
a part. With the DBC change alone, the list rounded this value and the
derivation failed with ORCIS-6245.

The checkbox changes metadata for every declared BIGINT on the DSN.
The converter only changes selected DBC fields. Check sorting and
editing on a copy. Existing read-only restrictions remain in effect.

## Building from the repository root on Debian

Linux CLI needs a C11 compiler, make, pkg-config and libexpat1-dev.
Add libgtk-3-dev for the graphical interface. These commands put Linux
binaries in dist/dbc. The first command builds only the console tool.

```sh
make -C cis-fork/tools/dbc cli
make -C cis-fork/tools/dbc
DBC_WIN32=1 bash cis-fork/packaging/build-win64.sh
```

The Windows package includes x64 tools. DBC_WIN32=1 additionally builds
portable x86 tools under win32 with the i686 MinGW-w64 GCC and windres.
Both Windows builds link the bundled Expat statically. The x86 build
targets Win32 5.01, x64 targets 5.02. Verify on the intended OS before
deployment. Keep build directories separate for different targets.
