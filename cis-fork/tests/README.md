# Tests and evidence

[Documentation](../../docs/README.md) · [Build guide](../../docs/BUILDING.md) · [Contributing](../../CONTRIBUTING.md)

Choose the smallest test that exercises the affected path. A direct
driver test bypasses the manager. An application test also includes its
binding, UI and caching decisions. Record each route separately.

## Example catalog

[Sources, compiler commands and examples](../../examples/README.md) ·
[Wine walkthrough](../../examples/wine/README.md) · [Managed clients](../../examples/MANAGED.md)

Run `python3 -B cis-fork/tests/test_examples.py` offline for the eight
synthetic databases, overwrite refusal, KiCad fields, plate dimensions,
LabVIEW query and aggregate values. The ODBC test skips without `--library`. For the full
Linux check use a trusted package, Python with pyodbc, C and C++ compilers
and unixODBC headers. Start without a custom library search path. Set
`driver` to the absolute path to the actual driver file.

~~~sh
python3 -B cis-fork/tests/test_examples.py --library "$driver"
"$(dirname "$driver")/cis-odbc" python3 -B cis-fork/tests/test_examples.py --library "$driver"
CC=clang CXX=clang++ python3 -B cis-fork/tests/test_examples.py --library "$driver"
~~~

The test uses a private registry and temporary directories. Check the
remaining languages individually with the commands on their catalog pages.
Do not point tests at an existing catalog. Run
`python3 -B cis-fork/tests/test_documentation.py` to check navigation and
the manual CAD SQL against the files.

### Plate macros on Linux

Use the [mechanical catalog](../../examples/PLATES.md) for manual steps.
For automation, start at the repository root on Linux with Python 3.
No existing DSN or CAD file is needed. Set `driver` as above. Install
the [Calc components](../../examples/applications/libreoffice/README.md#get-ready)
and `python3-uno` for `--calc`. Use the distribution Python with UNO.
For `--appimage` set `fc` to the FreeCAD AppImage or its extracted
`AppRun`, and `binding` to the [matching pyodbc directory](../../examples/applications/freecad/README.md#match-the-python-binding).
Omit `--binding` if the embedded Python already has pyodbc.
Choose one client or combine them as below.

~~~sh
python3 -B cis-fork/tests/test_plate_clients.py --library "$driver" --calc
python3 -B cis-fork/tests/test_plate_clients.py --library "$driver" --appimage "$fc" --binding "$binding"
"$(dirname "$driver")/cis-odbc" python3 -B cis-fork/tests/test_plate_clients.py --library "$driver" --calc --appimage "$fc" --binding "$binding"
~~~

The runner creates a temporary home, profiles, DSN, database and test
documents. It runs the example source, checks the mapped driver and prints
the actual manager path for each client. Check the printed path against the
intended manager. Expect a PASS for each selected client and an unchanged
database. A confined office process needs permission to load the driver
and manager from their location. See [Calc troubleshooting](../../examples/applications/libreoffice/README.md#if-isql-works-but-libreoffice-cannot-load-the-driver).

### Industrial examples

From the repository root choose a [private Python environment](../../examples/industrial/README.md#first-run)
with pyodbc. Set `py` to its interpreter and `driver` to the absolute Linux
driver path. Install a C compiler and unixODBC headers. For `--opcua`
[install asyncua](../../examples/industrial/opc/README.md#local-opc-ua-test)
and reserve `127.0.0.1:48490` on a private test machine. Omit that flag
for a file-only run. Omit `--snapshot` if the utility is unavailable.

~~~sh
pkg=$(dirname "$driver")
"$py" -B cis-fork/tests/test_industrial.py --library "$driver" --opcua --snapshot "$pkg/cis-snapshot"
CC=clang "$pkg/cis-odbc" "$py" -B cis-fork/tests/test_industrial.py --library "$driver" --opcua --snapshot "$pkg/cis-snapshot"
~~~

Expect `PASS industrial examples`. Check the printed manager path for
each run. The test compares ODBC with independent SQLite and CSV reads.
It checks missing and zero values, the latest row, interval endpoints,
paging, malformed inputs, duplicate-key rollback, read-only rejection,
the C89 reader and refusal to replace existing output. The optional runs
check OPC UA replay and verified snapshot readback. The test creates
temporary files only. [Manual display check](../../examples/industrial/scada/README.md)
and [Wine commands](../../examples/industrial/legacy/README.md#wine-on-linux)
are separate.

For the optional protocol checks, install [PyModbus](../../examples/industrial/modbus/README.md)
and [Paho](../../examples/industrial/mqtt/README.md). Start the dedicated
[broker and Node-RED flow](../../examples/industrial/README.md#connect-the-stages).
Use an isolated test host. **The Node-RED test replaces the entire demo
history**, publishes deliberately invalid data and then restores the
eight-row fixture. With the same variables as above run

~~~sh
"$py" -B cis-fork/tests/test_industrial.py --library "$driver" --modbus --mqtt --node-red --opcua --snapshot "$pkg/cis-snapshot"
CC=clang "$pkg/cis-odbc" "$py" -B cis-fork/tests/test_industrial.py --library "$driver" --modbus --mqtt --node-red --opcua --snapshot "$pkg/cis-snapshot"
~~~

Each protocol flag is optional. The suite runs OPC UA and Modbus as
separate sources. `--mqtt` needs only the broker. `--node-red` needs both
the broker and flow even without `--mqtt`. The suite checks the generated
dashboard files against the shipped examples. Browser rendering is a
[separate check](../../examples/industrial/grafana/README.md#refresh-from-node-red).

**Recorded results.** On Debian 13 amd64 with the Alpha.8 driver
(`e9902ed`), Python 3.13, pyodbc 5.5.0 and asyncua 3.0.1 the local
client and server exchanged eight samples including two BadNoData
events. A separate batch started with a missing value and preserved
equal timestamps and both signed 32-bit limits. Both system unixODBC
2.3.12 and packaged 2.3.12-cis5 passed. The failed second insert left
no partial table. The read-only update returned SQLSTATE `25006`. Firefox ESR rendered
the [reference panel](../../docs/images/industrial/meter.png) offline.

In fresh isolated Wine 11 win64 prefixes, MinGW-w64 x86 and x64 readers
produced identical output for the regular Alpha.8 package. The helper
registered both sample names and refused a repeat. Windows Python x64
also collected the CSV batch and reopened the original and a verified
Windows snapshot. The exports matched the input. Separately, the
experimental 98 and 2000 x86 and XP x86/x64 DLLs from Alpha.2 (`d07d6a5`)
were loaded by name in temporary Wine registry views. All four
DSN-free readers matched the regular output. This tested DLL and query
behavior only. Native guests, their registration utilities, classic
compilers, macOS and vendor applications remain unverified.

**Meter history.** On the same Debian host both managers passed the
Modbus TCP and MQTT replay with PyModbus 3.17.0, Paho 2.2.0 and Mosquitto
2.0.21. A busy simulator port and a missing broker each stopped collection
before database creation. Node-RED 4.1.20 on Node.js 22 returned eight rows,
rejected a contradictory quality flag and a subsecond timestamp, and
recovered after each valid republication. A separate run with system
unixODBC sent the full 128 rows on CH2 alone. All had the same timestamp
and −2147483648 microvolts, with sequence numbers 2147483520 through
2147483647. HTTP returned all 128 in order and both dashboard files
contained just the CH2 plot and table.

Grafana 13.4.1 in Firefox ESR displayed the saved TestData frames and
[HTTP history](../../docs/images/industrial/grafana-history.png) through
Infinity 4.1.9. A second publication changed row 6 and the CH1 point
from 0 to 1.25 V in the open dashboard. These tests used isolated
loopback with no external network or devices.

In Wine 11, Windows Python x64 also ran the Modbus simulator, relayed
eight readings through the Debian broker, wrote and reopened the batch,
exported both dashboard files and published the history. Windows x86
and x64 C89 readers matched. The dashboard JSON matched Debian. Node-RED
and Grafana were tested on Linux only. Native Windows, macOS, manual
flow import in the editor and real equipment remain unverified.

**Wine ADO failure.** The regular driver through MSDASQL opened with
`Data Source=DemoMeter` in both script hosts. ADO reported five fields.
The first recordset EOF check reached `msdasql_rowset_GetNextRows` in
the trace and failed with 445. Client/server cursors and both forward-only
and static recordsets did not yield a row. The [VBScript](../../examples/industrial/scada/ReadMeter.vbs)
reports the failure with exit 1. Native ODBC and Python read the same
dataset. Do not count the ADO route as passing.

### Collector and SCADA

Start with the [collector setup](../../examples/industrial/collector/README.md).
From the repository root use a fresh local test environment. The default
suite creates temporary sample databases, starts its own workers, forces
a **test child** to exit between commits and terminates only the background
workers it created. It never opens a user DSN or existing archive.
Omit `--loopback` for file-only tests. For loopback install
[PyModbus](../../examples/industrial/modbus/README.md#run-one-batch)
and reserve `127.0.0.1` ports 15020 and 18881. Stop any previous demo
server or Node-RED flow before starting.

~~~sh
"$py" -B cis-fork/tests/test_collector.py --driver "$driver" --loopback
"$(dirname "$driver")/cis-odbc" "$py" -B cis-fork/tests/test_collector.py --driver "$driver" --loopback
~~~

On Windows use the registered driver and matching Python architecture.

~~~bat
examples\.venv\Scripts\python.exe -B cis-fork\tests\test_collector.py --loopback
~~~

Expect `PASS collector`. Verify that the crash leaves eight archive rows
and eight pending receipts, then zero new inserts and eight reconciled
receipts. Other cases include duplicate input, conflicting rows, lost
acknowledged data, swapped database roles, an unrelated archive, an absent
destination, a writer lock during two file arrivals, and atomic rejection
of an input crossing the 128-row limit. Loopback adds the Modbus input
simulator, a complete HTTP response, the Ignition conversion and a check
of all 20 OpenSCADA register offsets against the two-channel snapshot.

**Recorded runs.** Debian 13 amd64, system unixODBC 2.3.12 and packaged
2.3.12-cis5, and Windows Python x64 in a temporary Wine 11 prefix passed
with the Alpha.8 driver (`e9902ed`), pyodbc 5.5.0 and PyModbus 3.17.0.
Windows Python used an isolated portable setup. The Windows installer
and the sample executables ran only inside the test prefix.

**Application checks.** These isolate conversion and protocol behavior.
All five application runtimes, native Windows and macOS still need tests.
Record the edition, runtime bitness, connection path, source sequences,
quality and output. Keep the known Wine ADO failure separate.

| Application | Checked here | Still needed |
| --- | --- | --- |
| [WinCC](../../examples/industrial/scada/wincc/README.md) | Both Wine script hosts ran `CheckMeter` with a stub returning the expected trace, an error and an unexpected row | Real ADO fetch and button in RT Professional |
| [InTouch](../../examples/industrial/scada/intouch/README.md) | The archive and reference SQL distinguish rows 6 and 8 | QuickScript, bind list, cleanup and display |
| [Ignition](../../examples/industrial/scada/ignition/README.md) | CPython and standalone Jython 2.7.4 converted the HTTP response | Designer HTTP wrapper and script console |
| [CODESYS](../../examples/industrial/scada/codesys/README.md) | matiec compiled the block and example program. GCC with UBSan passed the decoder vectors | Editor, runtime, mapping and communication status |
| [OpenSCADA](../../examples/industrial/scada/openscada/README.md) | A PyModbus client read the register bank. The map matched both quality words | Import into DAQ.ModBus and display |

To repeat the Jython conversion, [serve the HTTP snapshot](../../examples/industrial/scada/README.md#serve-a-local-snapshot)
on the same host. Use Java 17, a trusted standalone Jython jar and a
new temp file. Compare with the two expected Designer lines.

~~~sh
jar=/absolute/path/to/jython-standalone.jar
work=$(mktemp -d)
curl -fsS http://127.0.0.1:18881/meter/history -o "$work/history.json"
java -Dpython.cachedir="$work/cache" -jar "$jar" -c "execfile('examples/industrial/scada/ignition/meter_history.py'); import sys; print(latest(open(sys.argv[1]).read()))" "$work/history.json"
~~~

For the optional Structured Text check, use a separate trusted checkout
of [Beremiz matiec](https://github.com/beremiz/matiec) with the generated
C API used by [the test harness](check_meter_st.c). The tested revision
was `dd35fae5004b`. Install CMake, GCC, G++, Bison and Flex. The generated
files belong in a scratch directory. No PLC runtime is needed.

~~~sh
root="$PWD"
compiler=/absolute/path/to/matiec
work=$(mktemp -d)
cmake -S "$compiler" -B "$work/build" -DBUILD_TESTING=OFF
cmake --build "$work/build" --target iec2c
cd "$work"
"$work/build/bin/iec2c" -I "$compiler/lib" "$root/examples/industrial/scada/codesys/FB_DemoMeter.st"
gcc -I . -I "$compiler/lib/C" -fsanitize=undefined -fno-sanitize-recover=all "$root/cis-fork/tests/check_meter_st.c" -lm -o check
./check
cd "$root"
~~~

Expect `PASS DemoMeter ST vectors`. Cases cover zero, signed extrema,
−1 microvolt, missing data after a good value, an unknown quality,
a mismatched channel and a failed read.

### Historian, MES and reports

Complete the [historian setup](../../examples/industrial/historian/README.md)
and run the following from the repository root. No broker or simulator
is needed. Only temporary local files are created. The tests explicitly
damage disposable copies. Omit `--year` for a shorter check.

~~~sh
"$py" -B cis-fork/tests/test_historian.py --driver "$driver" --year
"$(dirname "$driver")/cis-odbc" "$py" -B cis-fork/tests/test_historian.py --driver "$driver" --year
~~~

For current Windows with the matching registered driver use

~~~bat
examples\.venv\Scripts\python.exe -B cis-fork\tests\test_historian.py --year
~~~

Expect `PASS historian`. The year case uses three closed acquisitions
of 122 readings each, with independent sequence numbers and one sample
per UTC day of 2024. It queries February 29 and compares all restored
file digests. This tests calendar rotation and recovery, not elapsed
retention time or disk durability.

The Debian 13 amd64 runs passed through system unixODBC 2.3.12 and
packaged 2.3.12-cis5. Windows Python x64 under Wine 11 passed the same
suite with the regular driver. Both environments used pyodbc 5.5.0 and
the local Alpha.8 package (`e9902ed`). Verified cases include

- An exact retry, conflicting run ID, immutable previous segments, a new
  run reusing sequence numbers, missing data and two records at midnight.
- Four production lots, two missing readings, one observation between
  lots, an empty lot, a real zero, 16 hourly rows and 97.30% output yield.
- Rejection of overlapping lots, duplicate lots, invalid IDs, negative
  counts, overwritten destinations and report output inside the archive.
- A changed value that still passed SQLite integrity checks, a missing
  file, stray WAL sidecar, changed manifest, broken previous digest and
  a stale head. Restore and reporting both rejected the damaged data.

Firefox ESR on Debian rendered the [reference report](../../docs/images/industrial/shift.png).
LibreOffice Calc 26.8.3.1 converted temporary copies of the four CSV
files to XLSX with UTF-8 and a comma delimiter. An independent check
compared worksheet cells with the source fields, treating numeric values
as decimals and empty cells as blanks. All 12 trace, 4 lot, 2 channel
and 16 hourly rows matched. To repeat on Linux after creating `night-report`,
use a separate user profile and a new output directory.

~~~sh
work=$(mktemp -d)
mkdir "$work/xlsx"
libreoffice "-env:UserInstallation=file://$work/profile" --headless --infilter="Text - txt - csv (StarCalc):44,34,76,1,,1033,false,false" --convert-to xlsx --outdir "$work/xlsx" night-report/*.csv
~~~

For a restricted office profile use permitted local copies of the CSV
files. Check the timestamp strings, zero, blank voltage cells and yields
against the [reconciliation table](../../examples/industrial/reports/README.md#reconcile-the-example).
Native Windows, macOS, older guests, Excel, print layouts, storage faults,
vendor MES and historian integration remain unverified.

### Recorded runs

Debian 13 amd64, SQLite 3.55.0 from the Alpha.8 package built at `e9902ed`.
Both system unixODBC 2.3.12 and packaged 2.3.12-cis5 were exercised.
The original seven fixtures passed offline checks. The two-manager runs read
the expected data with GCC 14 and Clang 19 C/C++, Python 3.13 with
pyodbc 5.2, Free Pascal 3.2.2, PowerShell 7.4, Rust 1.85, Go 1.27
(both routes), OpenJDK 17 and 21 JNI, and C#, VB.NET and F# under
.NET 10 and Mono 6.12. The Mono VB and F# programs used SDK compilers
and Mono 4.8 reference assemblies. Python also verified a transaction
in memory and a missing measurement. The classic Java source compiled
with `javac --release 7` only.

WineHQ 11.0 in fresh win64 prefixes on Debian used the combined installer
with `/S /CISARCH=both /CISCOMPONENTS=7`. Installed x86 and x64 driver
hashes matched the package. The shared test User DSN refused duplicate
registration. MinGW-w64 C and C++ and Go with cgo read the expected data
on both architectures. Windows Python 3.14 x64 with pyodbc 5.5 also passed
the reader and transaction. The file matched its original bytes.

The eighth fixture passed the plate query and integrity checks. With both
managers the FreeCAD 26.3.0 AppImage contents used Python 3.13 and pyodbc
5.2.0. FreeCADCmd reopened the temporary FCStd and verified one valid
solid for each label, dimensions, diameters, pitches and volumes. We also
ran the GUI under Xvfb and [exported the reopened view](../../docs/images/cad/freecad-plates.png).
LibreOffice Calc 26.8.3.1 ran the Basic macro through UNO. The new sheet
matched all seven headings and 14 values. The source sheet stayed blank.
The AutoCAD SELECT returned the same data through SDBC. The database
bytes were unchanged. Both clients loaded the requested driver and their
respective managers. The Calc run used a read-only library directory
under `/usr/lib` inside an isolated filesystem. No system installation changed.
The Base wizard, Windows CAD hosts and macOS recipes await native testing.

The [KiCad example](../../examples/applications/kicad/README.md) ran in the
native 10.0.9 schematic editor under Xvfb with temporary user settings.
KiCad used both managers in separate runs with the project-local
`sym-lib-table` configuration. The ODBC trace showed DemoKiCad
and a five-column SELECT on Parts. Both lookups displayed Device:R and
the expected footprints. We placed both resistors, saved the schematic
and independently exported the BOM with `kicad-cli`. The two CSV files
matched the [reference](../../examples/applications/kicad/expected.csv)
byte for byte. The database hash was unchanged. The global table route
was checked with the system manager too.

**Separate failure.** Windows Go `database/sql` with the adapter in
[go.mod](../../examples/languages/go/go.mod) stopped before connect on
both architectures. Wine ignored `SQL_ATTR_CONNECTION_POOLING` and
reported unhandled attribute 202 for `SQL_ATTR_CP_MATCH`. The call returned
SQL_ERROR and `SQLGetDiagRecW` returned SQL_NO_DATA. The [interop example](../../examples/languages/go/README.md)
does not request these attributes. No changes to Wine or the driver.

**Verification pending** on actual Windows and macOS, old guests, Microsoft
and Borland compilers, the legacy Java bridge and remaining vendor applications.
The 98, 2000 and XP native client branches were cross-compiled for x86.
Do not infer runtime compatibility from those builds.

## Start without an installed driver

Run from the repository root with Python 3. The Capture unit tests use
synthetic catalogs and a simulated registry. They do not launch Capture
or change Windows settings.

~~~sh
python3 -B -m unittest discover -s cis-fork/tests -p 'test_documentation.py'
python3 -B -m unittest discover -s cis-fork/tests -p 'test_driver_version.py'
python3 -B -m unittest discover -s cis-fork/tests -p 'test_capture*.py'
~~~

## Find a test or result

| Scope | Procedure or record |
| --- | --- |
| Build identification | [Linux results](DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha1-driver-identity) and [Windows procedure](WINDOWS-ACCEPTANCE.md#windows-0130-alpha1-driver-identity) |
| Independent ODBC driver and Wine regression | [Reproduce allocation, compare modules and check DuckDB](wine-ard/README.md) and [review the results](WINDOWS-ACCEPTANCE.md#alpha5-independent-descriptor-checks) |
| [Desktop Excel shutdown](#desktop-excel-shutdown) | Separate workbook and COM cleanup from process exit and check the imported Unicode cells. |
| [Local and SMB metadata](#metadata-cache-on-linux-and-smb) | Measure repeated catalog scans on disposable databases with the cache off and on. |
| [Metadata settings](#metadata-options) | Check catalog visibility, cache reuse, schema refresh and DSN replay on temporary data. |
| Windows catalog metadata | [Compare six functions](#windows-catalog-comparison) and [review Wine results](DIAGNOSTIC-ACCEPTANCE.md#alpha7-windows-catalog-matrix) |
| Windows manager vs direct DLL | [Run isolated comparisons](#windows-manager-comparison) and [review the results](WINDOWS-ACCEPTANCE.md#alpha4-manager-comparison) |
| Windows upgrade and rollback | [Prepare a local pair](WINDOWS-TRANSITIONS.md), [verify release assets](WINDOWS-TRANSITIONS.md#signed-release-inputs), [offline replay](WINDOWS-TRANSITIONS.md#offline-tests) and [transition results](WINDOWS-ACCEPTANCE.md#alpha11-release-rehearsal) |
| Installed CAD clients | [Launch Capture, Derive and Altium](WINDOWS-TRANSITIONS.md#live-cad-checks) on a verified candidate |
| Full GitHub test | [Download and verify the 18 files](../../docs/BUILDING.md#check-a-full-test-run) and [RC3 results](../ROADMAP.md#rc3-full-github-test) |
| Current packages | [Windows](WINDOWS-ACCEPTANCE.md), [Linux startup](DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha21-package-startup), [Linux full regression](DIAGNOSTIC-ACCEPTANCE.md#linux-0130-rc1-qualification) |
| Experimental 98 and 2000 | [Build and Wine](../../docs/LOCAL-BUILDS.md#experimental-windows-98-and-2000-build), [offline guest procedure](../packaging/WINDOWS-LEGACY.md), [recorded checks](WINDOWS-ACCEPTANCE.md#experimental-windows-98-and-2000-on-rc3) |
| Experimental XP | [Local build and Wine](../../docs/LOCAL-BUILDS.md#experimental-windows-xp-build), [VM procedure](../packaging/WINDOWS-XP.md), [recorded checks](WINDOWS-ACCEPTANCE.md#experimental-xp-on-rc3) |
| Experimental macOS | [Native Universal 2 tests](#macos-universal-2) and [manual DSN check](../packaging/MACOS.md) |
| Windows history | [Earlier releases](WINDOWS-RELEASES.md) and [initial driver qualification](WINDOWS-EARLY.md) |
| API and driver managers | [ODBC audits](ODBC-ACCEPTANCE.md), [diagnostics](DIAGNOSTIC-ACCEPTANCE.md), [default C types](DEFAULT-CTYPE-ACCEPTANCE.md), [SQLNativeSql](SQLNATIVESQL-ACCEPTANCE.md), [NOSCAN](NOSCAN-ACCEPTANCE.md) |
| International clients | [Generate a database](../unicode/INTERNATIONAL.md#reproduction), [provider tests](../unicode/INTERNATIONAL.md#application-checks), [language coverage](../unicode/INTERNATIONAL.md#language-index) |
| Saved CAD examples | [Check a DBC or DbLib offline](../../docs/CAD.md#inspect-a-saved-mapping) and [native results](WINDOWS-ACCEPTANCE.md#manual-cad-examples-on-alpha1) |
| Capture CIS | [Run one test](CAPTURE-TESTS.md), [matrix and evidence](ORCAD-UNICODE-ACCEPTANCE.md), [locale and font recovery](../CAPTURE-LOCALES.md) |
| Altium Designer | [DbLib viewing](#altium-dblib-viewing), [Capture and Altium results](WINDOWS-ACCEPTANCE.md#live-cad-on-the-0130-draft) |
| Capture fixtures | [Base](ORCAD-CIS-FIXTURE.md), [catalog](ORCAD-CIS-CATALOG.md), [edge cases](ORCAD-CIS-EDGE.md), [types](ORCAD-CIS-TYPES.md), [LIKE escapes](ORCAD-CIS-LIKE-ESCAPE.md), [result metadata](ORCAD-CIS-RESULT-METADATA.md) |
| 0.13.0 baseline | [Identifier lengths, driver discovery and Linux checks](../AUDIT-0.13.0.md) |
| Historical design reviews | [0.3 audit](../AUDIT-0.3.0.md), [0.7 audit](../AUDIT-0.7.0.md), [0.8 audit](../AUDIT-0.8.0.md) |

Historical reports record failures, retries and machine-specific commands.
Use the matching revision for a replay. Use a private directory, synthetic
data and a reversible setup for any installation or registry experiment.

## ODBC probe

Run [the DSN-free check](../../docs/TROUBLESHOOTING.md#check-a-connection-without-a-dsn)
with the same Python architecture as the driver. Run `python3 -I -B cis-fork/tests/test_odbc_probe.py`
for offline input, redaction, cleanup and archive tests without an installed driver.
For a live [issue attachment](../../docs/TROUBLESHOOTING.md#prepare-an-issue-attachment),
compare runs with and without `--issue-zip`. Check the JSON, the exit code
and both ZIP members. Repeat with a nonexistent driver name and a mismatched
revision. [Acceptance results](DIAGNOSTIC-ACCEPTANCE.md#alpha6-issue-attachments)
distinguish a failed probe from an archive failure.
See the [Linux probe results](DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha2-odbc-probe)
and [Windows package checks](WINDOWS-ACCEPTANCE.md#windows-0130-alpha2-local-checks).

### Capability regression

Use the [capability commands](../../docs/TROUBLESHOOTING.md#compare-the-manager-and-driver)
with each manager and a verified driver. Save the three routes separately
from the general `connected` result. Compare both StepAPI settings and
include one run without `--direct-library`. For the independent ODBC 3.8
suite run the following on Linux with the absolute path in `driver`.

~~~bash
python3 -B cis-fork/tests/test_odbc38_compat.py "$driver"
"$(dirname "$driver")/cis-odbc" python3 -B cis-fork/tests/test_odbc38_compat.py "$driver"
~~~

Check [observed results](DIAGNOSTIC-ACCEPTANCE.md#alpha2-odbc-capabilities)
and use the [native Windows procedure](WINDOWS-TRANSITIONS.md#check-capabilities-on-an-installed-candidate)
for the installed combined candidate.

## Numeric writes

The [Python test](test_numeric_writes.py) replays a [Capture input
failure](../../docs/CAD.md#capture-rejects-a-grouped-integer) using
synthetic tables. It requires Python 3 with sqlite3 and ctypes, a trusted
driver and an ODBC manager. No CAD, production DSN or existing database is
used. Testing both managers requires a Linux package with `cis-odbc`.
Use ASCII paths without semicolons or braces. From the repository root,
set `driver` to the absolute path of the unpacked driver and run each
command separately with a clean library search path.

~~~sh
python3 -B cis-fork/tests/test_numeric_writes.py --library "$driver"
"$(dirname "$driver")/cis-odbc" python3 -B cis-fork/tests/test_numeric_writes.py --library "$driver"
~~~

On Windows use the [verified x64 kit](WINDOWS-TRANSITIONS.md#check-numeric-writes)
or the registered x64 DLL in a trusted checkout.

~~~powershell
py -3-64 -B cis-fork\tests\test_numeric_writes.py --library "$env:ProgramFiles\SQLiteODBC-CIS\x64\sqlite3odbc-cis.dll"
~~~

Each run uses direct W, manager W and unsuffixed manager ANSI, each
with StepAPI off and on. CHAR parameters carry UTF-8 with `OEMCP=0`.
WCHAR parameters carry UTF-16. These bindings are independent of which
entry point prepared the SQL. Each combination gets a new private file.

1. Insert a pending link and submit the number as parameter 8 with
   SQL_BIGINT precision 19. Test U+0020, U+00A0 and U+202F separately
   through each text binding. Expect 22018 with row 1 and parameter 8.
2. Roll back each failure and one successful control. Retry `2147483648`
   and commit. A separate read-only SQLite connection checks the original
   row, exactly one new part and one link, storage classes, foreign keys
   and database integrity. It also checks invisibility before commit.
3. Check 26 independent attempts including signed boundaries, empty text,
   NULL, numeric overflow, fractional input, DECIMAL(9,2) and exact storage
   of `9007199254740993`. Commit each isolated attempt in the disposable
   file to expose partial writes. Never use this pattern on live data.
4. Verify short CHAR and WCHAR reads, continuation, terminators and guard
   bytes. Check the declared decimal scale separately from the stored
   value and fractional warning on integer retrieval.

Expect `PASS numeric writes 6 routes and modes`. A `PASS storage` line
covers that combination's data only. `LOCATION mismatch` records missing
or incomplete diagnostic fields and keeps the overall exit nonzero even
when every data check passes. For the bundled Linux manager use cis7 or
later to include the integer field fix. Compare [recorded results](DIAGNOSTIC-ACCEPTANCE.md#alpha3-numeric-writes)
before attributing an error to SQLite.

## Identifier length checks

From 0.14.0-alpha.1 use the [native probe](identifier_lengths.c) on a
temporary in-memory database. It tests ODBC 2, 3 and 3.8, StepAPI off
and on, direct Unicode and manager Unicode and ANSI. The short and long
controls cover SQLGetInfo, SQLDescribeCol, SQLColAttribute, SQLTables,
SQLColumns, SQLPrimaryKeys, actual values and result widths. The names
use quotes around identifiers containing spaces. The Unicode routes
also include Cyrillic, CJK and a supplementary character. Empty primary
key qualifiers with SQL_NTS keep the [Wine NULL-argument issue](DIAGNOSTIC-ACCEPTANCE.md#winehq-bug-61162)
separate.

Use GCC or Clang and unixODBC headers on Linux. Set `driver` to the
absolute path of a trusted packaged driver beside `cis-odbc`. Start
at the source root with a clean library search path. Run each route
as a separate process.

~~~bash
work=$(mktemp -d)
cc -std=c11 -O2 -Wall -Wextra -Werror cis-fork/tests/identifier_lengths.c -ldl -o "$work/names"
for route in directW managerW managerA; do
    "$(dirname "$driver")/cis-odbc" "$work/names" "$driver" "$route" current || break
done
python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$(dirname "$driver")" --profiles
~~~

Expect 48, 48 and 30 successful cases respectively. The three limits
must be zero and the returned length for each limit must be two bytes.
For a previous driver known to report 255, use `baseline` in place of
`current` with the same probe. The profile test needs the private cis6
manager or later. It verifies exact encoded lengths and terminators,
complete prefixes, shift sequences and an unrepresentable name.

For a system manager run the native probe without `cis-odbc`. Always
keep the strict result. On Debian unixODBC 2.3.12, a length-only or
short ANSI attribute read can return twice the byte count for ASCII.
For that case alone, rerun the same `managerA` command with
`--allow-unixodbc-ansi-length` appended. Inspect the reported exception
count. Keep cis6 and later strict. Do not apply this option to Windows or to
another kind of error.

For Windows use the [installed pair check](WINDOWS-TRANSITIONS.md#compare-identifier-lengths).
See also the [read example](../ODBC_API.md#identifier-lengths).

## Metadata options

See the [Linux and Wine results](ODBC-ACCEPTANCE.md#alpha8-metadata-options),
[native Windows results](WINDOWS-ACCEPTANCE.md#alpha8-upgrade-and-metadata)
and the [installed Windows repeat command](WINDOWS-TRANSITIONS.md#repeat-the-metadata-test).


Use a build with the [metadata settings](../../docs/SETTINGS.md#metadata)
(0.13.0-alpha.8 or later). Run from the checkout root. On Linux set
`DRIVER` to the absolute path of the unpacked driver. Run once with
the system manager, then in a separate process with the bundled manager.

~~~sh
python3 -B cis-fork/tests/test_metadata_options.py --library "$DRIVER"
LD_LIBRARY_PATH="$(dirname "$DRIVER")" python3 -B cis-fork/tests/test_metadata_options.py --library "$DRIVER"
~~~

On Windows install the matching combined package first. Close other setup
dialogs. In a 64-bit PowerShell with 64-bit Python run the following command
and let both dialogs close automatically.

~~~powershell
py -3-64 -B cis-fork/tests/test_metadata_options.py --library "$env:ProgramFiles\SQLiteODBC-CIS\x64\sqlite3odbc-cis.dll" --dialogs
~~~

Expect `PASS metadata` for direct W and manager W/A. `--direct-only`
isolates the driver when investigating a manager. The test uses temporary
FTS5 tables and a disposable profile. It checks DSN inheritance and replay,
privileges, cursor restrictions, peer schema changes, rollback and attachments.
Linux also counts internal queries in a temporary synthetic trace. Three
listings separated by one application statement require three classifications
with Off and two with Auto. Windows checks the saved options and both
previews without touching the clipboard. The verified Windows pair includes
`metadata` for a repeat after installation. The standard international
checks visit the dialogs.

## Catalog consistency

Use [test_metadata_consistency.py](test_metadata_consistency.py) to check
whether two applications would see the same metadata and permissions after
another connection changes the database. For timing only, use the separate
[read-only comparison](#metadata-cache-on-linux-and-smb).

Use the standard Python 3 library with SQLite, a trusted driver supporting
the [metadata options](../../docs/SETTINGS.md#metadata), long names and
FTS5 (0.14.0-alpha.1 or later), and a matching ODBC manager. No pyodbc
or existing database is required. Use a local ASCII temporary directory.
On Linux set `DRIVER` to the absolute path of the unpacked driver and
`MANAGER` to the bundled `cis-odbc` wrapper. Run from the checkout root.

~~~sh
env -u LD_LIBRARY_PATH python3 -B cis-fork/tests/test_metadata_consistency.py --library "$DRIVER"
"$MANAGER" python3 -B cis-fork/tests/test_metadata_consistency.py --library "$DRIVER"
~~~

For Windows use [the station procedure](WINDOWS-TRANSITIONS.md#catalog-consistency)
or x64 Python and the actual registered x64 DLL. From the checkout root
set `$driver` to its full path in PowerShell.

~~~powershell
py -3-64 -B -X utf8 .\cis-fork\tests\test_metadata_consistency.py --library $driver
~~~

Each case uses a new local database and a disposable DSN for column
grants. Linux uses a private INI. Windows prints each temporary User DSN
and checks that the key and listing disappear. Existing DSNs are left
alone. If the process is interrupted, compare the printed names with the
removal lines before cleaning up any test profile.

1. For direct W, manager W and unsuffixed manager ANSI, cross Prepare and
   Legacy with Filtered and All. Compare Off and Auto twice per checkpoint
   against a newly opened Off connection. Compare all fields in row order
   for tables, columns, table and column privileges, and primary keys.
   Include NULL, empty, wildcard, escaped and exact names, a view, two
   names sharing 255 characters and all five FTS5 shadow tables.
2. Roll back and then commit a peer column addition. Reprepare the same
   query on the same handles. Prepare must see the fourth column before
   execution. Legacy can refresh at execution. Both must return four
   columns and the expected row. Replace a virtual table with an ordinary
   namesake of its shadow, then reverse the change. Repeat reads across
   transaction boundaries, ATTACH, DETACH and reconnect.
3. Check positioned writes against internal tables and verify that the
   restricted DSN exposes only `id` and `price`. Reading or changing `cost`
   must fail with 42501 even in All. Roll back an allowed price update
   and verify the original row independently with SQLite in read-only mode.

Expect `PASS metadata consistency 12 paired scenarios`. If Wine stops
at ANSI SQLTables with a NULL string pointer, retain that failure and
run a separate control with `--ansi-nonnull`. It supplies a type filter
and omits NULL qualifiers on the ANSI route only. Never substitute that
control for the full run. See the [recorded results](ODBC-ACCEPTANCE.md#alpha4-catalog-consistency).

## Metadata cache on Linux and SMB

Use [test_metadata_cache.py](test_metadata_cache.py) to compare repeated
catalog browsing with `MetadataCache=Off` and `Auto`. The only database
input is a new synthetic fixture. Start with the local test.

1. Use Linux, Python 3 with SQLite 3.37 or later and FTS5, `findmnt`
   (util-linux), unixODBC and a packaged driver with the
   [metadata controls](../../docs/SETTINGS.md#metadata) and tracing
   (0.13.0-alpha.8 or later). Run from the checkout root. Set `DRIVER`
   to the absolute path of the unpacked driver library and `LOCAL` to
   an existing writable directory on a local disk.
2. Check the reference and trace counts without network access.

   ~~~sh
   python3 -B cis-fork/tests/test_metadata_cache.py --library "$DRIVER" --local-root "$LOCAL"
   ~~~

3. For a network comparison set `SMB` to an existing writable **directory**
   on a Linux CIFS or SMB3 mount reserved for testing. Do not point it at
   a database. The script checks the mount type, creates a unique directory,
   copies the closed fixture there, then removes its own copy and directory.
   The traces stay local. No mount, credentials or DSN are configured.
   Run both commands with `--groups 8` and again with `--groups 40`.

   ~~~sh
   env -u LD_LIBRARY_PATH python3 -B cis-fork/tests/test_metadata_cache.py --library "$DRIVER" --local-root "$LOCAL" --smb-root "$SMB" --groups 8 --rounds 8 --repeats 7
   LD_LIBRARY_PATH="$(dirname "$DRIVER")" python3 -B cis-fork/tests/test_metadata_cache.py --library "$DRIVER" --local-root "$LOCAL" --smb-root "$SMB" --groups 8 --rounds 8 --repeats 7
   ~~~

Each group adds one ordinary table, one FTS5 table and five internal
tables. Expect two visible tables and three visible columns per group.
The driver opens the files with `ReadOnly=1` and `NoCreat=1`. Filtered
visibility and Prepare refresh stay fixed. All fields and row order
must match the local Off results. The script also checks the file hashes.

One scan pair fetches all rows from `SQLTablesW` and `SQLColumnsW`.
A separate traced run checks three pairs with `SELECT 1` before the last
pair. Expect six internal `table_list` classifications with Off and two
with Auto. These counts do not measure SMB requests.

Timed rounds alternate which mode goes first. Each mode opens a fresh
connection. Measure its first pair separately, then take the median of
the remaining pairs in that round. The script reports the median, minimum
and maximum across rounds for each series and the timed call count.
The OS and server caches may already be warm. Times include statement
setup, fetching and Python conversion. Compare the median of per-round
medians along with the number of rounds won. A slower Auto run can still
pass correctness. Expect `PASS metadata cache local and SMB` for the
network run. See the [measurements and limits](ODBC-ACCEPTANCE.md#alpha4-catalog-consistency)
before changing a DSN.

## Desktop Excel shutdown

Use this comparison if the data arrives but automation appears to hang.
It needs desktop Excel (x86 or x64) on x64 Windows, Windows PowerShell
with local script execution permitted, 64-bit Python with the standard
library and the matching driver in the default combined installation.
Use a package supporting both Unicode search options. No Office add-in,
existing workbook, permanent DSN or reinstall is needed.

1. From a trusted checkout, set `PACKAGE` to the combined Windows build
   directory containing `SHA256SUMS`, `build-info.txt` and both payloads.
   Set `PACKAGE_PIN` to the trusted SHA-256 of that manifest and `NEW_KIT`
   to a new output directory. Run from the repository root on the build host.

   ```sh
   python3 -I -B cis-fork/tests/test_excel_import.py --prepare "$PACKAGE" "$PACKAGE_PIN" "$NEW_KIT"
   ```

   [The controller](test_excel_import.py) verifies the package and records
   the version, commit and both DLL hashes. Copy the complete kit to a new
   writable local folder. Keep the two printed hashes separately.
2. Save work and close Excel. Do not open another workbook during the test.
   In PowerShell, set `$Kit` to the copied directory, `$Controller` to the
   printed controller SHA-256 and `$Pin` to the test manifest SHA-256.

   ```powershell
   $Script = Join-Path $Kit 'test_excel_import.py'
   if ((Get-FileHash -LiteralPath $Script -Algorithm SHA256).Hash -ne $Controller) {
       throw 'Unexpected Excel controller. Check the transfer.'
   }
   py -3-64 -I -B -X utf8 $Script $Pin
   ```

3. Wait for `PASS Excel Both`. The controller checks the kit and the
   installed DLL for the Excel architecture. [The helper](Test-ExcelImport.ps1)
   starts a fresh Excel instance in a separate PowerShell process per case.
   It checks the window PID, executable and creation time before opening
   its workbook. It closes only that unsaved workbook. If another workbook
   appears, the helper leaves Excel running.
   - `Blank` opens and closes one empty workbook without a DSN or query.
     A failure stops the sequence before import.
   - `QueryTables` reads the same synthetic catalog in three modes using
     temporary User DSNs. Check the [expected flags and cell values](WINDOWS-ACCEPTANCE.md#desktop-excel-import-on-alpha6).
     The controller checks DSN removal, database integrity by file hash and
     each available JSON range even when shutdown times out.
4. Keep `logs\<UTC>\excel.log` and the per-case directories. In each
   `import.log` compare UTC and elapsed milliseconds around `Workbook.Close`,
   `Excel.Quit` and release of the COM objects. Check `powershell.log` for
   startup or script errors. The parent observes the two process handles
   independently. A positive `Excel exit minus PowerShell exit` means Excel
   exited later. A negative value means PowerShell exited later. An exit
   order alone cannot identify a driver fault.

The parent records a warning after 15 seconds and observes each case for
up to 90 seconds from startup. It allows a stalled PowerShell helper
12 more seconds before stopping only that helper. It never force-closes
Excel. Missing process exits or incomplete cleanup fail the case even if
all rows match. Save any work and close Excel before a retry. To isolate a
case, append `--case Blank` or `--case QueryTables` to the Python command.
Each run gets a new log directory. Avoid changing add-ins or Office settings
between cases.

Run `python3 -I -B cis-fork/tests/test_excel_shutdown.py` to check the
controller without Office. The process handle test runs on Windows only.

## Installed Windows clients

[Recorded x86 and x64 results](WINDOWS-ACCEPTANCE.md#alpha10-installed-windows-clients)

Use [windows_clients.py](windows_clients.py) on a Windows x64 test PC
with a verified combined local installation (metadata controls from
0.13.0-alpha.8 or later), both registered clients and the original
package under `packs/cis-<driver-commit-prefix>`. No installation wizard
is involved. Use the usual session. Elevation is logged and accepted.
The host needs x64 Python with the Windows launcher. The two private
Python clients run from separate temporary folders without pip or PATH
changes. Expect temporary databases and random User DSNs. Use the same
ACP as the reference (1251 for the Cyrillic ANSI error cases).

### Prepare a client kit on Debian

Use the [previously verified pair](WINDOWS-TRANSITIONS.md) whose candidate
is on the PC. Set `transition` to its transition.json and `pin` to the
trusted digest from that run. Set `reference` to the nested runtime logs
directory containing clients-*/diagnostics.log, contracts-*.log and
the sqlite-errors.log subdirectory. Use the reviewed Windows x64 reference
for this driver. Only per-case hashes of the ANSI comparisons enter the
manifest. A changed baseline needs independent review.

In `deps` place both Windows embeddable ZIPs (32-bit and 64-bit) from
[CPython 3.12.10](https://www.python.org/downloads/release/python-31210/)
and the standard cp312 win32 and win_amd64 wheels from
[pyodbc 5.5.0](https://pypi.org/project/pyodbc/5.5.0/#files).
The [generator](prepare_windows_clients.py) lists exact names and SHA-256
digests. These pins describe the private test clients. They do not
restrict applications using the driver. From the committed source tree,
select a new output folder in `out` and run

~~~sh
python3 -B cis-fork/tests/prepare_windows_clients.py --transition "$transition" --pin "$pin" \
  --logs "$reference" --deps "$deps" --out "$out"
~~~

Copy the whole output to a new folder under `tests` next to the existing
`packs` directory. Verify all transferred bytes before executing any
script. Preserve the printed manifest digest separately from the kit.

### Run the checks

Close ODBC setup windows, leave the desktop unlocked and start PowerShell
in the copied folder. Enter the trusted digest when prompted.

~~~powershell
$pin = (Read-Host 'Verified clients.json SHA-256').Trim()
py -3-64 -I -B -X utf8 .\windows_clients.py $pin
~~~

Append `--copy` to verify the Unicode clipboard. This replaces its contents
with a synthetic preview. Save anything needed first. The default runs
the remaining dialog checks without using the clipboard. Do not click the
automated dialogs. Use `--arch x86` or `--arch x64` for a repeat.

Read `logs/<UTC>/run.log` and the two architecture folders. Require
7/7 probes, [384/384 catalog calls](#windows-catalog-comparison), three
metadata routes, both dialogs and unchanged installation and registration.
Two negative probes deliberately reject bad input and a different revision.
The three ANSI sweeps compare every known length discrepancy against the
reference. Matching deviations remain XFAIL. A change, including a fix,
needs review. A single-client repeat covers only the selected architecture.
Keep logs local. See [troubleshooting](../../docs/TROUBLESHOOTING.md)
before sharing a filtered ZIP.

## Windows catalog comparison

Run [windows_metadata.py](windows_metadata.py) from the repository root
with Windows Python matching the installed DLL. It uses the standard
library, reads the driver registration and creates only in-memory data.
No DSN, elevation, administrator password or external server is needed.
Both normal and elevated PowerShell sessions are accepted.

1. Find the DLL for your process architecture in the verified Windows
   package. Copy its 64-character SHA-256 from the corresponding
   `SHA256SUMS` entry. Use a package with `CatalogMode=Standard` and the
   documented Unicode exports. Both the release and development builds
   in the [test record](DIAGNOSTIC-ACCEPTANCE.md#alpha7-windows-catalog-matrix)
   support this procedure.
2. In PowerShell, from the checkout, run the following for an x64 install.
   Replace the path if you installed elsewhere. The prompt asks for the
   expected digest from step 1.

~~~powershell
$dll = Join-Path $env:ProgramFiles 'SQLiteODBC-CIS\x64\sqlite3odbc-cis.dll'
$sha = (Read-Host 'Verified x64 DLL SHA-256').Trim()
py -3-64 -I -B -X utf8 cis-fork\tests\windows_metadata.py --dll $dll --sha256 $sha
~~~

3. Check the final `METADATA` line. Exit 0 requires all selected rows
   and cleanup to match. Exit 2 indicates an open or incomplete group,
   or an invalid option. A setup failure may stop before the matrix.
   Keep the first error, route, StepAPI mode, function and `CALL` arguments.
   Check local logs for machine details before sharing them.

The full run has 384 lookups. Each function gets a fresh process for
each route and StepAPI mode, a new in-memory database and a fresh
statement for every call. The script verifies the loaded DLL path.
Columns and tables use narrow ASCII identifiers to isolate argument
handling from the client code page. The connection, DDL and diagnostics
use W calls on every route. Only the catalog entry point varies.

| Selector | Catalog entry point |
| --- | --- |
| `--route direct-W` | Call the driver's W export directly. The DLL exposes only W for these functions. |
| `--route manager-W` | Request W through the Windows manager. |
| `--route manager-ANSI` | Request the unsuffixed function, as in the pyodbc primary-key trace. |
| `--route manager-A` | Request the explicitly suffixed A export. Some Wine builds stop at an unimplemented entry point. |

To retest [WineHQ #61162](https://bugs.winehq.org/show_bug.cgi?id=61162),
append `--function SQLPrimaryKeys --route manager-ANSI --step 0` to
the command above. Expect four single-row results containing only `id`.
Run the same command with `--null-length 0` to change the length on NULL
pointers alone. The default is SQL_NTS. An empty string always uses
a non-NULL terminated buffer. Keep these inputs distinct.

`OPEN` includes a failed call or a row mismatch. For a failed call,
`diag=100` means SQLGetDiagRecW returned no record. `INCOMPLETE`
counts the whole group if the client stops, times out after 30 seconds
or omits an expected result or cleanup. Remaining groups still run.
Use Windows Python inside a disposable prefix for Wine tests. Keep
Wine's built-in manager and record its version separately.

For offline checks on Debian, run
`python3 -B cis-fork/tests/test_windows_metadata.py`.

## SQLite shell prompts

Run [test_cli_prompt.py](test_cli_prompt.py) against a packaged CLI that
lists `--no-color` in `.help prompt`. It needs no DSN. On Windows, use
the path for each installed architecture.

~~~powershell
py -3-64 -I -B cis-fork\tests\test_cli_prompt.py 'C:\Program Files\SQLiteODBC-CIS\x64\sqlite3.exe'
~~~

~~~sh
python3 -I -B cis-fork/tests/test_cli_prompt.py "$package/sqlite3"
~~~

On a configured Wine host, pass the Windows executable path and
`--wine /path/to/loader`. The test isolates prompt variables, uses
`:memory:` and captures the bytes of forced interactive and batch sessions.
It checks startup and in-session color changes, a multiline query, and
control characters in synthetic values. Raw output stays inside a pipe.
To check rendering in a native Windows console, add `--console` to the
PowerShell invocation from the repository root. This mode loads the
[Win32 helper](../../docs/examples/with_vt.py) from the checkout.
Leave stdout attached to the terminal. This option
shows the same synthetic query in three modes.

1. A uses the inherited console and default shell prompt.
2. B keeps the console mode and disables color in SQLite.
3. C requests processed output and VT for the last child. The wrapper
   restores and checks the original output mode in a finally block.
   A host without console mode support reports OPEN.

For the current Windows CLI since 0.13.0-alpha.2 add `--windows-vt`.
This requires plain redirected output even for `-interactive` and
`.prompt --color`, and verifies the redirected startup banner and custom prompts.
With `--console` it starts A and B with VT off, checks mode restoration
after each child, includes a deliberately invalid query with exit 1,
and starts C with VT on if supported. Expect readable text throughout,
colors in A and C on capable hosts and `42|OK` for successful queries.
The final mode must match the original. The portable
[test_sqlite_sources.py](test_sqlite_sources.py) uses a C compiler and
GNU `patch` to test refused operations without a Windows session.

For the original comparison omit `--windows-vt`. Expect `42|OK` in each case. With VT initially disabled, A may show raw
codes while B and C should be readable. If VT was already on, A and C
can look alike. Keep the three prompts and restoration line in the
screenshot. See the [recorded comparison](WINDOWS-ACCEPTANCE.md#sqlite-shell-color-investigation)
and [workaround](../../docs/TROUBLESHOOTING.md#sqlite-prompt-shows-color-codes).

## Windows manager comparison

Available from the Alpha.4 tests for 0.13.0. Use an isolated Windows x64
test machine with both installed drivers, or a private 64-bit Wine prefix
with x86 support. The driver can predate these tests. The package must
use the [combined local layout](../../docs/BUILDING.md#build-the-combined-installer)
and the numeric `SQL_DRIVER_VER` default introduced in 0.13.0-alpha.1.

The test uses private in-memory connections. No DSN registration, setup,
UAC, CAD program or real catalog is needed. An **implicit** release case
can fault in the Windows manager. Each case runs in a separate child
process with a 20-second limit. An application error event is possible.
Run only on a test machine, save work first and leave the parent console
open. Keep [explicit detachment](../COMPATIBILITY.md#windows-shared-ard-lifetime)
in applications on affected systems.

### Prepare the comparison

On Debian, install the [x86 and x64 cross-compilers](../../docs/LOCAL-BUILDS.md#windows-builds).
Use Python 3 from a clean test checkout. Set `PACKAGE` to the complete
combined package that matches the installed DLLs. Set `PACKAGE_PIN` to
the trusted SHA-256 of that build's `SHA256SUMS`. Set `KIT` to a new
directory outside the repository. The first command runs offline tests.

~~~sh
python3 -B cis-fork/tests/test_windows_manager.py
python3 -I -B cis-fork/tests/windows_manager.py prepare "$PACKAGE" "$PACKAGE_PIN" "$KIT"
~~~

Keep **Launcher SHA256** and **Plan SHA256** separately from the kit.
Set `PIN` to the latter. Verify the copied kit. Do not copy a driver into
the test directory or change a hash to accept another installation.

~~~sh
python3 -I -B "$KIT/windows_manager.py" verify "$PIN"
~~~

For [Wine on amd64](../../docs/LOCAL-BUILDS.md#wine-on-amd64), use the
same isolated prefix where both matching drivers are already installed
in the default directory. Keep `WINEARCH=win64` and set `WINEPREFIX`
to its absolute path. Each Wine build needs its own prefix. Debian's
separate loader paths are in the Wine guide.

With WineHQ Stable on Debian amd64 and both architecture packages
installed, the same launcher runs both clients. In the shell for that
private prefix, select the matching server and launcher together.
For a separately unpacked WineHQ Devel build, set `WINE_BIN` to the
absolute path of its `opt/wine-devel/bin` directory instead.

~~~sh
WINE_BIN=/opt/wine-stable/bin
export WINESERVER="$WINE_BIN/wineserver"
WINE32="$WINE_BIN/wine"
WINE64="$WINE_BIN/wine"
"$WINE64" --version
~~~

Let Wine finish initializing the prefix and installing the combined
package before timing ODBC calls. Keep the same kit and pin across
runs. Record the Wine build separately because different releases can
report the same manager file version.

~~~sh
python3 -I -B -X utf8 "$KIT/windows_manager.py" run "$PIN" --wine "$WINE32" --wine64 "$WINE64"
~~~

### Run on native Windows

Copy the kit to a new folder and keep the original packages available.
In PowerShell set `$Launcher` to the full path of `windows_manager.py`
in this kit and `$Pin` to **Plan SHA256**. Compare the first result
with **Launcher SHA256** before executing Python. Normal and already
elevated sessions are accepted.

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath $Launcher
py -3-64 -I -B -X utf8 $Launcher run $Pin
~~~

### Interpret the 18 results

Each architecture has nine cases. The parent checks both DLL hashes
before and after the run and both registry views on native Windows.
The clients check the path of the DLL loaded into their process.

| Route | Cases per architecture | What to check |
| --- | --- | --- |
| Direct DLL | `info` | Unicode driver version and byte count. This DLL exports `SQLGetInfoW` only. |
| Manager | `info` | Same W query followed by the ANSI `SQL_ODBC_VER` control. |
| Manager | `W`, `A`, `WA` | Driver version through W alone, ANSI alone and W followed by ANSI on the same connection. ANSI uses the unsuffixed `SQLGetInfo`. |
| Direct DLL and manager | `explicit`, `implicit` on each route | Two statements start with array sizes 2 and 3. Both must see size 4 through a shared application row descriptor. Only the explicit case detaches both first. After release require sizes 2 and 3, reads of 17 and 23 through the same statements, then successful cleanup. |

Read the timestamped file under `logs` beside the launcher. Exit 0
requires all 18 cases to pass. Exit 1 means the controller stopped,
for example on an installation mismatch. Exit 2 after `Completed 18`
means one or more cases remain open. Keep the complete log with its
last operation, return code and any timeout for each child. An early
allocation failure gives no evidence about release. Compare the
[recorded results](WINDOWS-ACCEPTANCE.md#alpha4-manager-comparison)
by manager, architecture and operation before changing driver behavior.

## Windows keyboard input

Use the [keyboard runner](test_cli_keyboard.py) alongside the [pipe
tests](#sqlite-shell-prompts). It leaves the keyboard and output attached
to the child. Use a normal or elevated desktop session, at least 80
columns and 30 lines, and a verified [Windows package](../../docs/BUILDING.md#build-the-combined-installer)
with x64 and x86 CLIs and `0002-windows-console-input.patch` or its
successor. No installation is needed. Use the SHA-256 of `SHA256SUMS`
from your trusted build record. In the following examples substitute
your package path and that digest. Run both commands from the source
root in an interactive console without pipes or redirection. The runner
starts the selected system shell (`cmd.exe` with AutoRun disabled or
`powershell.exe` without profiles) in the same window and logs its
command. The window title may still show the outer shell. Each run uses
a verified temporary copy of the selected CLI and an in-memory database.

~~~bat
py -3-64 -I -B -X utf8 cis-fork\tests\test_cli_keyboard.py cmd DIGEST --package "C:\test\windows" --logs "C:\test\logs"
~~~

~~~powershell
py -3-64 -I -B -X utf8 cis-fork\tests\test_cli_keyboard.py powershell DIGEST --package 'C:\test\windows' --logs 'C:\test\logs'
~~~

Each invocation starts x64 followed by x86. At the first SQLite prompt
press Enter on **three empty lines**, then type each line below. Press
Enter once after each line. After `SELECT 40`, type `+2;` at the
continuation prompt. Only the Cyrillic SQL line may be pasted separately.

~~~text
.version
SELECT 40
+2;
SELECT 'Привет', length('Привет');
.prompt --no-color
.print PLAIN_OK
.quit
~~~

With exactly three empty inputs expect nine main prompts and one
continuation. Confirm the expected bitness in `.version`, then `42`,
`Привет|6` and `PLAIN_OK` in order. The last prompts should be plain.
Extra empty Enters are counted separately. Check that each Enter gives
one new prompt on its own line. Two prompts on one row fail the test.
Save a screenshot before answering Y for correct output, N for a
problem or R to repeat that architecture. Use `--arch x86` or `--arch x64`
to repeat one case later.

The runner first launches the selected shell with `exit 0` alone.
It compares its final input and output modes with the same shell
running SQLite. Both runs start with the original modes. The runner
restores and checks those modes after each run, even on cancellation.
Compare `Shell only` and `Shell + SQLite` in the log. A difference
between their exit modes fails the test even if the text looks correct.
A matching change in both runs is reproducible without SQLite. Only the
current console is affected. Leave its settings alone during this check.

The runner inspects the recent test rows in memory and logs a summary
without saving screen contents. If the marker scrolled away or screen
reading is unavailable, `OPEN` requires visual review. A screenshot is
still needed for colors.

## Altium DbLib viewing

The interactive [DbLib check](test_altium_plain.py) uses a disposable
read-only User DSN and a fresh Parts.db. It requires a matching acceptance
kit with a verified Windows package and the sanitized Template.DbLib in
its fixture manifest. The [original draft run](WINDOWS-ACCEPTANCE.md#capture-cis-and-altium-results-for-the-draft)
used an earlier prompt. Keep that kit intact. For a new run use the
script and manifest from the same updated kit.

1. Close Altium. In x64 PowerShell set `$Launcher` and `$Pin` as in
   [the station procedure](WINDOWS-TRANSITIONS.md#on-the-windows-station).
   Use a kit containing the [live actions](WINDOWS-TRANSITIONS.md#live-cad-checks).

   ~~~powershell
   py -3-64 -I -B -X utf8 $Launcher altium $Pin
   ~~~

   Wait for `READY`. Open the printed Plain.DbLib with **File > Open**.
   Use the temporary DSN shown in this run.
2. Select **Resistors > Table Browser**. Capture the 47k row with its
   part number and Description. Then select **Capacitors > Table Browser**
   and capture the 100n row with Description, Integer64 and CodeText.
   Widen both numeric columns to show all digits. Save both images in
   the printed screenshots folder.
3. Close Plain.DbLib and exit Altium. Type `Y` and press Enter once to
   confirm the screenshots, or type `!` to stop. The script checks the
   trace for read-only connections, both unquoted table reads and no
   writes. It compares the schema, rows and storage classes with the
   initial state and removes the temporary DSN.
4. Review the images separately. Match the two identifiers to the
   current run and check `Резистор Ёж`, `Конденсатор` and the exact
   value `9007199254740993` in both capacitor columns. Record any display
   issue even if the automated checks pass.

The automated `--providers-only` path uses a different disposable database
for ODBC commit and MSDASQL readback and rollback. It has no manual steps.

## macOS Universal 2

Use the same ZIP and its external `SHA256SUMS` in a directory named
`universal` on each Mac. Verify the source and the external checksums
against the trusted build first. Run from the matching repository root
with the [build prerequisites](../../docs/BUILDING.md#experimental-macos-build).
For a CI test version set `CIS_BUILD_VERSION` to the package version
shown in its verified build record. Local builds default to `cis-fork/VERSION`.

For a full release or test download the outer manifest covers all
assets. To check only the Universal 2 ZIP on another Mac, copy that
ZIP and the matching, verified line of the outer manifest to a fresh
directory. Set `assets` to the directory with the verified downloads
and run these commands from the repository root.

~~~bash
set -e
mkdir universal
zipname=$(awk '$2 ~ /^sqliteodbc-cis-macos-universal2-experimental-.*[.]zip$/ {print $2}' "$assets/SHA256SUMS")
test -n "$zipname" && test -f "$assets/$zipname" || exit 1
cp "$assets/$zipname" universal/
awk -v file="$zipname" '$2 == file' "$assets/SHA256SUMS" > universal/SHA256SUMS
~~~

From the matching checkout, run

~~~bash
bash cis-fork/tests/test_macos.sh universal "$(uname -m)"
~~~

The Debian builder checks both slices without executing them. GitHub
schedules the Intel test separately. On Apple Silicon run the same command
locally. Record the outer SHA-256, OS, CPU and final PASS line. A queued,
skipped or cancelled job leaves native coverage open.

The [RC3 native result](../ROADMAP.md#rc3-full-github-test) records
the digest, OS, CPU, manager and elapsed time for the combined test.
The native job has one minute for inspection and execution after building
and transferring the ZIP. It rejects translation, checks both deployment
targets and dependency paths, verifies signatures and checksums, and
runs a [native ODBC client](macos_odbc.c) against a private DSN. Expect
BIGINT 9007199254740993, UTF-8 and UTF-16 東京🚀, an isql query, a committed insert, a rolled-back
delete, NFKC and an independent CLI read with integrity check `ok`.
For an isolated check of the release layout and branch selection run
`python3 -B cis-fork/tests/test_release_assets.py` and
`python3 -B cis-fork/tests/test_publication_source.py` on Debian.

## Test selection

For parameter conversion, rollback and independent file checks, start
with [numeric writes](#numeric-writes). For stale table lists, changed
columns or unexpected grants, use [catalog consistency](#catalog-consistency).

Use scripts from the same source tree as the build. For the driver and
manager requirements see the [feature table](../../docs/PLATFORMS.md#feature-requirements). Check the manifest
before loading any binary. For a local Linux build set the following in
a fresh Bash shell from the repository root, substituting its absolute
directory. Stop if verification fails. Use a matching checkout to
reproduce the build, or a separate test checkout for exploratory runs.

~~~bash
set -e
out=/absolute/path/to/extracted-package
package=$out
(cd "$out" && sha256sum --check --quiet SHA256SUMS)
commit=$(sed -n 's/^commit=//p' "$out/build-info.txt")
version=$(sed -n 's/^package=//p' "$out/build-info.txt")
target=$(sed -n 's/^target=linux-//p' "$out/build-info.txt")
test -n "$commit" && test -n "$target" && test -n "$version" || exit 1
printf 'Package revision %s, test checkout %s\n' "$commit" "$(git rev-parse HEAD)"
export CIS_BUILD_VERSION="$version" LC_ALL=C.UTF-8
~~~

Use the bundled manager for both development and release acceptance.
Reserve `--manager system` for a specific investigation such as a new
distribution manager, a reported incompatibility or a changed patch.
Keep the strict result and the exact diagnostic comparison separate.

| Check | Routine changes | Release qualification |
| --- | --- | --- |
| Linux amd64 and i386 glibc | 15 strict suites | Full regression and deployment |
| Other Linux targets, including all musl | Express | Full regression and deployment |
| Windows laptop | Installed x86/x64 clients and 38 x64 stages | Same, then live CAD on the draft |
| Separate Windows x64 build | Build, PE checks and short Wine probe | Include the full installer tests |

For a local Linux build run this in matching userspace, with `target`
such as `i386` or `arm64-musl`, `out` the extracted package and
`commit` its source revision. For regression on a system without
SQLite 3.46.1 append `--fixture` and the pinned database path.

~~~bash
bash cis-fork/packaging/ci-linux.sh --check routine "$target" "$out" "$commit"
~~~

Both the relocated package and the cross-build smoke test start
`./sqlite3` without arguments with a temporary HOME. Piped SQL must
return `42|6` for arithmetic and the character count of `Привет`, then
`.quit` ends the session. No terminal input is required. The deployment
test also checks the [loader diagnostic](../packaging/LINUX.md#diagnose-a-missing-loader)
and refuses a missing or malformed interpreter before installation.

Choose `express` instead of `routine` for the relocated package test
only. It checks manager selection, ABI, exports, connections, Unicode,
BIGINT, read-only access and transactions. Choose `full` for the 15
suites on any target. Run the [deployment check](../../docs/BUILDING.md#linux-deployment-check) separately.
The packaging workflow uses isql and CLI readback on cross-built
targets without target Python. Complete release coverage there in
matching userspace. The experimental platforms still require native
qualification before their status can change.

For the standalone Windows x64 test set `out` to the Windows package
and `commit` to its verified source revision. Use the Wine test with
`--express-x64`. It creates a temporary prefix and checks the x64
CLI and direct Unicode ODBC client, database contents and metrics.
Supply the paths to the Wine loaders and server for the same build.

~~~bash
timeout -k 2s 58s python3 -B cis-fork/tests/test_wine_installer.py "$out" \
  --commit "$commit" --express-x64 --wine "$wine" --wine64 "$wine64" --wineserver "$server"
~~~

The express budget per built target is 60 seconds including two
seconds for termination. A timeout fails the check. Builds and
downloads are timed separately. Use the full profile for release checks.
