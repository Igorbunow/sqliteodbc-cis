# SQLite ODBC CIS

Connect Windows and Linux applications to SQLite 3 through ODBC. An
experimental package also supports testing on macOS. Read an
existing file, update records in a transaction, or combine several databases
behind one data source. The regular Windows and Linux packages include
a matching SQLite shell and tools for publishing read-only copies.
See the [package comparison](docs/PLATFORMS.md#compare-packages)
for the tools available on each experimental platform.

[Download the latest stable release](https://github.com/Igorbunow/sqliteodbc-cis/releases/latest) ·
[First connection](docs/GETTING-STARTED.md) ·
[Ready-to-run examples](examples/README.md) ·
[Documentation](docs/README.md) ·
[Changes](CHANGELOG.md) ·
[Contribute](CONTRIBUTING.md)

**[Source version](cis-fork/VERSION)** · [Release notes](CHANGELOG.md) · [Package verification](docs/BUILDING.md#verify-a-release-download)
For a downloaded build, use its bundled instructions and the source at
the matching release tag. Check `build-info.txt` for the exact revision.
See [which build the client loaded](cis-fork/ODBC_API.md#identify-a-loaded-driver)
and how to keep the earlier `SQL_DRIVER_VER` for older applications.

## What you can do

| Task | Start here |
| --- | --- |
| Run or adapt a small client | [Language catalog](examples/README.md#languages) · [Visual Studio and Mono](examples/MANAGED.md) · [Older Windows](examples/LEGACY.md) |
| Use an existing Windows program on Linux | [Wine installation, test DSN and troubleshooting](examples/wine/README.md) |
| Turn database rows into 3D parts | [FreeCAD model](examples/applications/freecad/README.md) · [Calc, AutoCAD, Inventor and SOLIDWORKS examples](examples/PLATES.md) |
| Place two parts from an ODBC library | [KiCad project, screenshots and BOM](examples/applications/kicad/README.md) |
| Collect, display and archive measurements | [Industrial examples](examples/industrial/README.md) · [OPC UA](examples/industrial/opc/README.md) · [SCADA](examples/industrial/scada/README.md) · [Legacy C89](examples/industrial/legacy/README.md) |
| Trace a production shift across midnight | [Historian](examples/industrial/historian/README.md) · [MES](examples/industrial/mes/README.md) · [Shift report](examples/industrial/reports/README.md) · [Daily rotation and recovery](examples/industrial/archive/ROTATION.md) |
| Queue readings and test SCADA clients | [Autonomous collector](examples/industrial/collector/README.md) · [WinCC, InTouch, Ignition, CODESYS and OpenSCADA](examples/industrial/scada/README.md#choose-an-application) |
| Simulate a meter and plot history | [Modbus TCP](examples/industrial/modbus/README.md) · [MQTT](examples/industrial/mqtt/README.md) · [Node-RED](examples/industrial/node-red/README.md) · [Grafana](examples/industrial/grafana/README.md) |
| Try a database library or an instrument log | [Capture, Altium, LabVIEW and Excel](examples/README.md#applications) |
| Read a database from Python, .NET, a spreadsheet or another ODBC client | [Create a read-only DSN and run a query](docs/GETTING-STARTED.md) |
| Choose a DSN key, connection option or Windows checkbox | [Settings by task and tab](docs/SETTINGS.md) · [Windows screenshots](docs/WINDOWS-GUI.md) |
| Load data in batches, bind Unicode, stream BLOBs or handle errors | [Programming with ODBC](cis-fork/ODBC_API.md) |
| Join reference and working files, publish typed views and limit access by table or column | [Files, views and permissions](docs/PROFILES.md) |
| Search across scripts, normalize text or choose a sorting rule | [Unicode SQL](cis-fork/unicode/README.md) and [client encodings](cis-fork/unicode/INTERNATIONAL.md) |
| Search full text, query spatial indexes or inspect query plans | [SQLite features and examples](docs/SQLITE.md) |
| Serve readers from a consistent published set of files | [Snapshot workflow and limits](cis-fork/tools/snapshot/README.md) |
| Configure OrCAD Capture CIS or Altium Designer DbLib | [Create a two-row catalog by hand](docs/CAD.md) · [Application guide](docs/APPLICATIONS.md) |
| Use localized fields in Capture CIS | [Examples by language](docs/CAD.md#capture-language-examples) · [Russian column names and screenshots](docs/capture/ru-RU.md) · [Capture language matrix](cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix) |

## Choose a package

Match the **application process** to the driver. A 32-bit Windows program
uses the x86 driver even on an x64 desktop. On Linux match the C library too.

| Host | Packages | Installation |
| --- | --- | --- |
| Windows | Combined installer for x86, x64 and ARM64. Choose one 64-bit driver and optionally x86. | [Windows guide](cis-fork/README.md) |
| Windows 98 / 98 SE and 2000 SP4 | Experimental x86 ZIP with separate profiles. Native testing pending. | [Compare](docs/PLATFORMS.md#compare-packages) · [Build](docs/LOCAL-BUILDS.md#experimental-windows-98-and-2000-build) · [Test](cis-fork/packaging/WINDOWS-LEGACY.md) |
| Windows XP | Separate experimental x86 SP3 and x64 SP2 kit with SQLite 3.53.4. Native testing pending. | [Build](docs/LOCAL-BUILDS.md#experimental-windows-xp-build) · [Test](cis-fork/packaging/WINDOWS-XP.md) |
| macOS | Experimental Universal 2 ZIP for Intel and Apple Silicon, targeting macOS 14 or later. | [Install Homebrew unixODBC](cis-fork/packaging/MACOS.md#install-dependencies) · [First query](cis-fork/packaging/MACOS.md#try-a-private-data-source) · [Use an app](cis-fork/packaging/MACOS.md#connect-your-application) |
| Linux | amd64, i386 and arm64 with glibc or musl. Experimental armhf and riscv64 with both libraries. | [Packages by distribution](cis-fork/packaging/LINUX.md#install-linux-runtime-packages) · [First query](cis-fork/packaging/LINUX.md#run-one-odbc-query-without-python) · [Private installation](cis-fork/packaging/LINUX.md#private-installation-and-rollback) |

For the experimental downloads, [choose the archive and report a test](docs/PLATFORMS.md#try-an-experimental-package).
The XP installer is separate from regular Windows setup. One legacy ZIP
contains both 98 and 2000 profiles. One Mac ZIP covers both CPUs.

Read the [platform and client matrix](docs/PLATFORMS.md) for native tests,
emulation and unverified configurations. Windows ARM64 still needs native
qualification. Linux packages include a private driver manager. The system
manager is a separate configuration.

## First query

With the [sample data source](docs/GETTING-STARTED.md) configured, connect
using `DSN=CISDemo;`. Run this through the application to verify the ODBC
path as well as the database.

~~~sql
SELECT sqlite_version() AS engine, label FROM sample WHERE id = 1;
~~~

Expect a version and `Café 東京`. If a value differs, check the
[driver, DSN and client binding](docs/TROUBLESHOOTING.md) before editing data.

To test a driver in isolation, run the [DSN-free ODBC probe](docs/TROUBLESHOOTING.md#check-a-connection-without-a-dsn).
It checks the loaded build and can verify transactions on temporary data.

## Before enabling writes

- Work on a copy first. Keep `NoTXN=0` for commit and rollback. Set
  `NoCreat=1` to catch a missing or mistyped file path.
- Review [DSN overrides](cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies)
  on a dedicated profile. A saved database path can redirect writes.
- Protect the underlying files with OS permissions. A snapshot copies the
  **entire database**, including data hidden by the DSN.
- Use ordinary connections for R-Tree. The optional read-only
  `UnicodeSearch` preview changes comparisons and blocks R-Tree initialization.

## Project and community

This independent fork started with an ANSI metadata problem in OrCAD
Capture CIS. Its general ODBC behavior is shared across clients. The
[comparison with SQLite ODBC 0.99991](docs/UPSTREAM.md) explains what
changed, what remains compatible and how to try both drivers side by side.

[Local builds and emulators](docs/LOCAL-BUILDS.md) ·
[Build from source](docs/BUILDING.md) · [Tests and results](cis-fork/tests/README.md) ·
[Roadmap](cis-fork/ROADMAP.md) · [Driver audit](cis-fork/AUDIT-0.13.0.md) ·
[Report a bug](https://github.com/Igorbunow/sqliteodbc-cis/issues/new?template=bug.md) ·
[Share a working configuration](https://github.com/Igorbunow/sqliteodbc-cis/issues/new?template=compatibility.md)

A short description is enough to [report a problem](CONTRIBUTING.md#report-a-problem).
You can also [prepare a diagnostic ZIP](docs/TROUBLESHOOTING.md#prepare-an-issue-attachment)
locally and review it before sharing.

Based on [Christian Werner's SQLite ODBC Driver](http://www.ch-werner.de/sqliteodbc/).
The original authors retain their copyright. Neither Christian Werner nor
Cadence endorses this fork. See the [license](LICENSE) and
[component notices](docs/README.md#licenses-and-source-material).
