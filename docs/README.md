# Documentation

[Project home](../README.md) · [Latest release](https://github.com/Igorbunow/sqliteodbc-cis/releases/latest) · [Source version](../cis-fork/VERSION) · [Changelog](../CHANGELOG.md)

Choose a task below. For a first installation, complete the sample query
before changing compatibility settings or selecting a production file.

## Run an example

[Browse all examples](../examples/README.md) or [set up one shared database](../examples/SETUP.md).
Choose [native and managed languages](../examples/README.md#languages),
[Visual Studio and Mono](../examples/MANAGED.md), [legacy Windows](../examples/LEGACY.md)
or [run an existing EXE in Wine](../examples/wine/README.md).
For design tools and measurements see the [application files](../examples/README.md#applications).
[Industrial examples](../examples/industrial/README.md) cover synthetic acquisition,
OPC UA, SCADA displays, old Windows readers and archive verification.
Follow the [Modbus TCP and MQTT exercise](../examples/industrial/README.md#connect-the-stages)
through [Node-RED](../examples/industrial/node-red/README.md) to
[Grafana history](../examples/industrial/grafana/README.md).
For a night shift follow the [historian exercise](../examples/industrial/historian/README.md),
[lot traceability](../examples/industrial/mes/README.md), [offline report](../examples/industrial/reports/README.md)
and [archive restoration](../examples/industrial/archive/ROTATION.md).
For unattended input try the [disk queue](../examples/industrial/collector/README.md).
Choose a [SCADA example](../examples/industrial/scada/README.md#choose-an-application)
by runtime and connection method.
[One mechanical catalog](../examples/PLATES.md) feeds a FreeCAD model, a
LibreOffice spreadsheet and Windows CAD lookups.

## Install and operate

| Guide | What you will find |
| --- | --- |
| [First connection](GETTING-STARTED.md) | A disposable SQLite file, a named data source, a Python reader and expected output |
| [Platforms and clients](PLATFORMS.md) | Windows architecture choices, Linux libc variants, tested clients and limits |
| [Experimental downloads](PLATFORMS.md#try-an-experimental-package) | File names, first tests on XP, 98/2000, Mac and Linux, and feedback |
| [Windows](../cis-fork/README.md) | Installer components, DSN editor, presets, languages, diagnostics and recovery |
| [Windows console colors](WINDOWS-CONSOLE.md) | SQLite prompts in PowerShell and cmd.exe, temporary VT mode, per-user defaults, rollback and a Win32 example |
| [Linux](../cis-fork/packaging/LINUX.md) | [Runtime packages by distribution](../cis-fork/packaging/LINUX.md#install-linux-runtime-packages), client architecture, private prefix, manager selection and rollback |
| [Experimental macOS](../cis-fork/packaging/MACOS.md) | [Homebrew setup](../cis-fork/packaging/MACOS.md#install-dependencies), ZIP verification, first query and [desktop applications](../cis-fork/packaging/MACOS.md#connect-your-application) |
| [Manual CAD examples](CAD.md) | Create two rows by hand, follow the Capture DBC and Altium DbLib screenshots, add a PSpice field and check saved mappings |
| [Capture examples by language](CAD.md#capture-language-examples) | [Russian column names](capture/ru-RU.md), manual table entry, field mapping, search and property tooltips |
| [Windows screenshots](WINDOWS-GUI.md) | Tour every DSN tab and the DBC converter with a disposable profile |
| [Driver settings](SETTINGS.md) | Compare DSN keys, connection strings, editor tabs, prompts, defaults and use cases |
| [Connection settings](../cis-fork/COMPATIBILITY.md) | Defaults, overrides, parameter conversion and client-specific policies |
| [Files, views and permissions](PROFILES.md) | Join multiple files, expose selected objects, grant operations and test restrictions |
| [Snapshots](../cis-fork/tools/snapshot/README.md) | Publish a verified set of whole database files for readers |
| [Troubleshooting](TROUBLESHOOTING.md) | Diagnose installation, text, metadata, locking and access problems |

## Develop an application

- [ODBC programming reference](../cis-fork/ODBC_API.md) covers transactions,
  arrays, cursor updates, multiple results, descriptors, diagnostics and async calls.
- [SQLite features](SQLITE.md) covers the packaged engine, FTS, R-Tree,
  statistics, BLOB access and inspection queries.
- [Unicode SQL](../cis-fork/unicode/README.md) covers versioned functions,
  normalization, LIKE, casing, sort keys and indexing constraints.
- [Multilingual data](../cis-fork/unicode/INTERNATIONAL.md) covers ANSI
  and wide calls, the [language index](../cis-fork/unicode/INTERNATIONAL.md#language-index)
  and a reproducible sample database.
- [Application guide](APPLICATIONS.md) covers Python, .NET, LibreOffice,
  Altium and Capture. For Capture see [Windows locales and fonts](../cis-fork/CAPTURE-LOCALES.md),
  [DBC conversion](../cis-fork/tools/dbc/README.md) and
  [a single catalog test](../cis-fork/tests/CAPTURE-TESTS.md).

## Work on the project

| Page | Purpose |
| --- | --- |
| [Upstream comparison](UPSTREAM.md) | Baseline source, behavior changes, compatibility and migration |
| [Local builds](LOCAL-BUILDS.md) | Clean host setup, target selection, QEMU, Wine and offline verification |
| [Windows 98 and 2000](LOCAL-BUILDS.md#experimental-windows-98-and-2000-build) | [Package differences](PLATFORMS.md#compare-packages), one ZIP, two profiles and [guest checks](../cis-fork/packaging/WINDOWS-LEGACY.md) |
| [XP experiment](LOCAL-BUILDS.md#experimental-windows-xp-build) | Separate SQLite profile, ZIP, installer, Wine and [native XP procedure](../cis-fork/packaging/WINDOWS-XP.md) |
| [Build guide](BUILDING.md) | Debian prerequisites, cross-compilers, packaging and [verification of a full Actions run](BUILDING.md#check-a-full-test-run) |
| [Test directory](../cis-fork/tests/README.md) | Choose a regression, read acceptance reports or reproduce a finding |
| [Contributing](../CONTRIBUTING.md) | Report a result, propose a patch or review translations |
| [Roadmap](../cis-fork/ROADMAP.md) | Proposed 0.14.0 stages, acceptance criteria and release history |
| [0.13.0 audit](../cis-fork/AUDIT-0.13.0.md) | Client-visible limits, comparison with five drivers and repeatable Linux checks |
| [Changelog](../CHANGELOG.md) | Release summaries, migration notes and the detailed development record |

## Licenses and source material

- [Project license](../LICENSE), [original driver notes](../sqliteodbc-0.99991/README)
  and [upstream history](../sqliteodbc-0.99991/ChangeLog).
- [SQLite sources](../third_party/sqlite/README.md),
  [Expat sources](../third_party/expat/README.md) and
  [Unicode data license](../cis-fork/unicode/UNICODE-LICENSE.txt).
- [Private unixODBC sources and comparison](../cis-fork/tools/unixodbc/README.md).
  Linux packages carry the manager source archive and license.
- [Standalone x86](../cis-fork/packaging/WIN32.md) and
  [standalone ARM64](../cis-fork/packaging/WINARM64.md) instructions
  apply to development archives. Use the Windows guide for the combined installer.
