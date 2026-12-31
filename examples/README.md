# SQLite ODBC examples

[Project](../README.md) · [Set up a sample](SETUP.md) · [Old Windows](LEGACY.md) · [Wine](wine/README.md) · [Visual Studio and Mono](MANAGED.md) · [Verification](#what-has-run)

**First visit?** Download the source archive for your driver or clone the repository.
Keep the `examples` tree together. You can use a prebuilt driver. The compiler
steps below build small client programs only. Start commands at the repository root
unless a page changes directory. Check [feature requirements](../docs/PLATFORMS.md#feature-requirements)
when adapting a sample to an older driver.

1. **Already have an application?** Pick its row under [Applications](#applications).
   For an existing Windows EXE on Linux, start with [Wine](wine/README.md).
2. **Writing a program?** [Create one read-only CISDemo](SETUP.md) and pick one
   row below. No compiler is needed for [Python](languages/python/README.md)
   or [PowerShell](languages/powershell/README.md).
3. **Keeping old code running?** Choose the [guest, driver and toolchain](LEGACY.md)
   before moving any files. Windows 98 uses a connection string without a DSN.

## Languages

All readers check the same label for id 1. Unicode examples compare `Café 東京`.
Byte examples ask SQLite for `hex(label)` and expect `436166C3A920E69DB1E4BAAC`.
The latter checks stored UTF-8 through an ASCII result, independent of the editor
and terminal. Use a Unicode reader to test conversion across the ODBC boundary.

| Source and instructions | How the client works | Where to try it |
| --- | --- | --- |
| [C](languages/c/README.md) | ODBC 3 handles, parameter, diagnostics, bytes | GCC, Clang, MSVC, MinGW, classic Borland |
| [C++](languages/cpp/README.md) | C++98 resource ownership and UTF-16 | Same hosts, including C++Builder |
| [Python](languages/python/README.md) | pyodbc reader and a separate commit/rollback in memory | Windows, Linux, macOS |
| [C#](languages/csharp/README.md) | OdbcDataReader | [Modern .NET, .NET Framework and Mono](MANAGED.md) |
| [VB.NET](languages/vbnet/README.md) | Typed parameter and ExecuteScalar | [Visual Basic and Mono](MANAGED.md) |
| [F#](languages/fsharp/README.md) | Scoped disposal and result matching | [F# and Mono](MANAGED.md) |
| [C++/CLI](languages/cpp-cli/README.md) | Managed console client | Windows MSVC with .NET Framework |
| [Pascal](languages/pascal/README.md) | SQLDB or dbGo/ADO, bytes | Free Pascal and Lazarus across platforms, Delphi on Windows |
| [VB6](languages/vb6/README.md) | Standalone ADO project, bytes | Windows x86 |
| [VBA](languages/vba/README.md) | Importable ADO module with a parameter | Windows Office |
| [VBScript](languages/vbscript/README.md) | Windows Script Host and ADO, bytes | Existing Windows environments with VBScript |
| [Visual FoxPro](languages/foxpro/README.md) | SQL pass-through and a local cursor, bytes | Windows x86 |
| [Rust](languages/rust/README.md) | odbc-api wide text | Windows, Linux, macOS |
| [Go](languages/go/README.md) | database/sql and an ODBC adapter | Windows, Linux, macOS |
| [Java](languages/java/README.md) | JNI with a shared C++ reader, separate JDK 7 bridge | Windows, Linux, macOS where the matching manager is available |
| [PowerShell](languages/powershell/README.md) | System.Data.Odbc | Windows PowerShell or PowerShell with the provider |

## Applications

For mechanical design start with [one shared parts table](PLATES.md).
Compare the model with the spreadsheet, or look up a part in a Windows CAD tool.

| Task | Start here | Files and DSNs |
| --- | --- | --- |
| Build two solids from database dimensions | [FreeCAD](applications/freecad/README.md) | Python macro and model view for `DemoMechanical` |
| Check dimensions and stock in a spreadsheet | [LibreOffice](applications/libreoffice/README.md) | Calc Basic macro, optional Base wizard for `DemoMechanical` |
| Browse plate dimensions in a drawing session | [AutoCAD](applications/autocad/README.md) | dbConnect query for `DemoMechanical` |
| Look up a plate by part number | [Inventor](applications/inventor/README.md) | VBA and ADO for `DemoMechanical` |
| Check stock in CAD or map an ERP catalog | [SOLIDWORKS and Electrical](applications/solidworks/README.md) | Shared VBA module or ODBC mapping for `DemoMechanical` |
| Place resistors from a database | [KiCad](applications/kicad/README.md) | SQL and `.kicad_dbl` for `DemoKiCad` |
| Configure Capture CIS | [OrCAD](applications/orcad/README.md) | Base, model/document and Cyrillic SQL. `DemoCapture`, `DemoCaptureFull` or `DemoCaptureRU` |
| Browse a DbLib | [Altium](applications/altium/README.md) | Two-row SQL for `DemoAltium` |
| Read a synthetic instrument log | [LabVIEW](applications/labview/README.md) | Query and VI wiring for `DemoMeter` |
| Import a row into a new workbook | [Excel](applications/excel/README.md) | QueryTables module for `CISDemo` |

## Industrial data

[Start with a simulated meter](industrial/README.md). The batch records
source time, channel, microvolts and quality. No hardware is required.

| Task | Guide | What you can use |
| --- | --- | --- |
| Collect a batch and read it back | [ODBC acquisition](industrial/README.md#first-run) | Python and a small CSV |
| Try a local OPC UA client and server | [OPC UA and classic OPC DA](industrial/opc/README.md) | Python replay, Kepware walkthrough |
| Decode a register bank | [Modbus TCP](industrial/modbus/README.md) | Local PyModbus simulator and reader |
| Exchange samples or publish a batch | [MQTT](industrial/mqtt/README.md) | Mosquitto and Paho |
| Serve a validated history | [Node-RED](industrial/node-red/README.md) | Importable flow, local profile and HTTP check |
| Plot voltage over time | [Grafana](industrial/grafana/README.md) | Saved dashboard or [refresh from the full chain](industrial/README.md#connect-the-stages) |
| Keep samples during an outage | [Autonomous collector](industrial/collector/README.md) | Local queue, retries and restart checks |
| Display the latest readings | [SCADA and HMI](industrial/scada/README.md) | Offline reference panel and loopback services |
| Use Windows ODBC in an HMI | [WinCC](industrial/scada/wincc/README.md) · [InTouch](industrial/scada/intouch/README.md) | VBScript checker and SQL Access action |
| Read JSON in a Designer console | [Ignition](industrial/scada/ignition/README.md) | Jython and a local HTTP snapshot |
| Decode the latest input registers | [CODESYS](industrial/scada/codesys/README.md) · [OpenSCADA](industrial/scada/openscada/README.md) | Structured Text and DAQ.ModBus configuration |
| Reopen a consistent archive | [History and snapshots](industrial/archive/README.md) | UTC windows, paging, CSV and `cis-snapshot` |
| Query a night shift | [Historian](industrial/historian/README.md) | Daily SQLite segments, time windows and hourly statistics |
| Link measurements to work orders | [MES](industrial/mes/README.md) | Lot schedule and trace SQL for one simulated line |
| Reconcile production and data quality | [Shift report](industrial/reports/README.md) | Offline HTML, CSV and queryable SQLite tables |
| Verify and restore a year of history | [Daily rotation](industrial/archive/ROTATION.md) | SHA-256 receipts, integrity checks and a synthetic leap year |
| Inspect an archive with an old toolchain | [C89 on legacy Windows and Wine](industrial/legacy/README.md) | ODBC 3 console reader for `DemoMeter` |

Use the [settings table](../docs/SETTINGS.md) for other clients. For Windows
console utilities see the [standalone C and Python VT examples](../docs/WINDOWS-CONSOLE.md).
For streaming and bulk operations see the [ODBC API guide](../cis-fork/ODBC_API.md).

## What has run

Verification describes the **supplied examples**, not every combination in the tables.
**Verification pending** marks targets that still need a real run. Please
[share a result](../CONTRIBUTING.md) with the OS, process architecture, manager,
compiler, driver version and expected versus actual result. Use synthetic data.

| Environment | Evidence |
| --- | --- |
| Debian 13 amd64 | GCC and Clang C/C++, Python, .NET and Mono C#/VB/F#, FPC, PowerShell, Rust, Go, Java JNI and measurement reads with both unixODBC managers. [Repeat the checks](../cis-fork/tests/README.md#example-catalog). |
| [KiCad on Debian](applications/kicad/README.md) | Both resistor lookups, placement and saved BOM with system and bundled unixODBC. [Screenshots and expected CSV](applications/kicad/README.md#place-and-verify). |
| [FreeCAD and LibreOffice on Debian](PLATES.md) | Both managers. Saved and reopened geometry, Calc header and 14 values. [Repeat the checks](../cis-fork/tests/README.md#plate-macros-on-linux). |
| [Industrial checks](../cis-fork/tests/README.md#industrial-examples) | Linux OPC UA, Modbus, MQTT, Node-RED, Grafana, rollback, HTML and archived readback. Windows DLLs under Wine. ADO fetch failed in Wine. |
| Wine on Debian | [Tested Windows client paths and limits](wine/README.md#what-to-expect) |
| Windows desktop, Windows 98/2000/XP, macOS | **Verification pending** for new programs, GUI integrations, native compilers and toolchains. Cross-compilation or Wine alone cannot qualify a guest. |
| Existing CAD workflows | [Capture and Altium](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#manual-cad-examples-on-alpha1), [full mapping](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#full-capture-configuration) and [Russian fields](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#russian-column-names-in-capture-cis) used the same SQL. New generator and application combinations still need native checks. |

To add another language or application, follow the [contribution checklist](../CONTRIBUTING.md#add-an-example).
