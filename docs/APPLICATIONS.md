# Application guide

[Documentation](README.md) · [Client matrix](PLATFORMS.md) · [Troubleshooting](TROUBLESHOOTING.md)

[Application examples](../examples/README.md#applications) include
[KiCad](../examples/applications/kicad/README.md), [Excel](../examples/applications/excel/README.md)
and [LabVIEW](../examples/applications/labview/README.md). See
[Wine](../examples/wine/README.md) for existing Windows executables or
[the language catalog](../examples/README.md#languages) to build a client.

**First CAD connection?** [Create a small catalog by hand](CAD.md) and
verify two known rows before connecting a design library.

Create a dedicated DSN for each application's policies. Start with
[one read-only query](GETTING-STARTED.md). Verify the returned values in
the application as well as through an independent SQLite connection.

## Python and managed clients

- **pyodbc** uses the process architecture. Use parameter markers for
  values and bind text as Unicode. See the [Python example](GETTING-STARTED.md#3-verify-from-the-client).
  For ARMv7 check [array binding](BUILDING.md#armv7-pyodbc-client) before
  enabling `fast_executemany`.
- **System.Data.Odbc** binds positional parameters in order. For
  timestamps with milliseconds, set `OdbcParameter.Scale = 3` explicitly.
  Include all primary key columns when generating updates. Test affected
  counts and rollback on a copy.
- **Mono and LibreOffice** have separate provider and binding paths.
  Record the actual provider, locale and process architecture. Use the
  [application checks](../cis-fork/unicode/INTERNATIONAL.md#application-checks)
  to compare the same sample through multiple clients.

## Instrument logs, OPC and SCADA

Use the [eight-sample meter](../examples/industrial/README.md) to connect
a simulated [OPC UA source](../examples/industrial/opc/README.md) or
[Modbus TCP register bank](../examples/industrial/modbus/README.md) to
a new SQLite file via ODBC. Compare the [offline HMI panel](../examples/industrial/scada/README.md)
with the [archive query and verified copy](../examples/industrial/archive/README.md).
Open the saved [Grafana dashboard](../examples/industrial/grafana/README.md)
or relay readings through [MQTT](../examples/industrial/mqtt/README.md)
and serve the history with [Node-RED](../examples/industrial/node-red/README.md).
For a simulated outage try the [autonomous collector](../examples/industrial/collector/README.md)
and verify the receipts before opening the archive.
[WinCC](../examples/industrial/scada/wincc/README.md) and
[InTouch](../examples/industrial/scada/intouch/README.md) use Windows ODBC.
[Ignition](../examples/industrial/scada/ignition/README.md) consumes
an HTTP snapshot. [CODESYS](../examples/industrial/scada/codesys/README.md)
and [OpenSCADA](../examples/industrial/scada/openscada/README.md)
read the same values as Modbus input registers.
For a Windows 98, 2000 or XP guest transfer a closed fixture to a local disk
and use the [C89 reader](../examples/industrial/legacy/README.md).
The [LabVIEW recipe](../examples/applications/labview/README.md) uses the
four-row fixture. Vendor runtimes and native legacy systems need separate
verification. The sample never contacts an instrument.

### History, MES and production reports

Start with the [simulated night shift](../examples/industrial/historian/README.md).
The historian queries across UTC days. The [MES example](../examples/industrial/mes/README.md)
matches source timestamps to work orders and lots. Compare the
[HTML and CSV report](../examples/industrial/reports/README.md) with the
underlying SQL tables. Then [restore the archive](../examples/industrial/archive/ROTATION.md)
into another directory and compare results. These workflows use local files
and a single simulated production line. Vendor runtimes remain unverified.

## Mechanical parts and stock

Use the [two-plate catalog](../examples/PLATES.md) to compare two independent
ODBC clients on Debian. [FreeCAD](../examples/applications/freecad/README.md)
builds geometry via Python. [Calc](../examples/applications/libreoffice/README.md)
reads dimensions and stock via LibreOffice SDBC. Both read the same DSN.

Windows recipes awaiting verification cover
[AutoCAD dbConnect](../examples/applications/autocad/README.md),
[Inventor VBA](../examples/applications/inventor/README.md),
[SOLIDWORKS VBA and Electrical ERP](../examples/applications/solidworks/README.md).
Check which host features are installed before preparing the DSN.

## KiCad database libraries

[Use the project library](../examples/applications/kicad/README.md)
to place two resistors and compare the saved bill of materials. The
[Debian run](../cis-fork/tests/README.md#recorded-runs) covered native KiCad
with system and packaged unixODBC. Windows and macOS verification is pending.

## Altium Designer DbLib

Select **Altium Designer (DbLib)** in the Windows DSN editor. It keeps
native BIGINT metadata and uses Standard catalog mode. Verify the
database path, read-only setting and provider before opening Table
Browser. The [22.9.1 test](../cis-fork/README.md#altium-designer-dblib-on-windows-x64)
covers browsing through MSDASQL. Use a separate client to edit rows.

## OrCAD Capture CIS

1. Start with a disposable design, a copy of the database and a unique
   DSN. A DBC stores field metadata. After changing types, check both
   the DSN and the DBC used by Capture.
2. For browsing, set **Open read-only** on the DSN itself. Before using
   the **OrCAD CIS** preset, review the [three compatibility switches](../cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies).
   They can redirect a connection and permit writes despite a read-only
   request from the client.
3. Match the [Windows format, system locale and ANSI code page](../cis-fork/CAPTURE-LOCALES.md).
   Check the grid, a Contains filter, placement, saved properties and
   tooltips separately. A readable cell does not establish correct storage.
4. For identifiers beyond exact floating-point precision, follow the
   [BIGINT procedure](../cis-fork/README.md#bigint-options-for-capture).
   The [DBC converter](../cis-fork/tools/dbc/README.md) writes a separate
   description file. Protect the original.
5. Use the [catalog runner](../cis-fork/tests/CAPTURE-TESTS.md) for one
   locale or one query. Compare the [14 code pages](../cis-fork/tests/ORCAD-UNICODE-ACCEPTANCE.md#capture-cis-compatibility-matrix)
   before treating a placement or rendering issue as an ODBC failure.

For Simplified Chinese, the tested workaround for a failed Z placement
is P followed by **Link Database Part**. For Japanese, start with the
[grid font](../cis-fork/README.md#japanese-text-in-cis-explorer). System
font substitutions affect all applications and belong on a recoverable
test machine only.
