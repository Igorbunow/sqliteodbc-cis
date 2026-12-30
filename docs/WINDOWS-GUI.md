# A tour of the Windows dialogs

[Documentation](README.md) · [Settings matrix](SETTINGS.md) · [CAD examples](CAD.md)

Open the [ODBC administrator matching your application](GETTING-STARTED.md#windows).
Select **User DSN → Add → SQLite3 ODBC Driver (CIS fork) → Finish**.
To inspect a saved data source, select it and click **Configure**.
For field help, focus a control and press **F1**. Choose **OK** to save
or **Cancel** to discard DSN changes. Reconnect the client after saving.

For the native application screenshots, see the [Capture CIS wizard](CAD.md#capture-cis)
and [Altium DbLib panels](CAD.md#altium-designer).

These are actual English dialogs from the x64 build under Wine at 96 DPI,
using a disposable profile. The version, paths and code pages in the
images describe that example. Use your own values. Tab layout and fonts
may differ on Windows. The connection prompt omits persistent settings.

[General](#general) · [Compatibility](#compatibility) · [Advanced](#advanced) ·
[SQLite Engine](#sqlite-engine) · [Metrics](#metrics) · [Diagnostics](#diagnostics) ·
[Files](#files) · [Access](#access) · [Settings](#settings) · [About](#about) · [DBC converter](#dbc-converter)

## General

Select an existing file. Enable **Do not create database** to catch a
mistyped path and **Open read-only** for browsing. **Test database** checks
this file without saving. Test the DSN again in the actual application.
The query timeout uses seconds and the lock timeout uses milliseconds.

![General with the DemoCapture file and both protective checkboxes selected](images/windows/general.png)

## Compatibility

The picture shows a new profile **before** applying a preset. Choose the
client, read the preview and confirm with **Yes**. Verify the switches and
return to General before saving. Reopening shows **Custom**.

![Compatibility showing the preset list, text settings and read-only policies](images/windows/compatibility.png)

| Preset | Windows CHAR conversion | Force conversion | ANSI metadata | Capture overrides | Additional changes |
| --- | --- | --- | --- | --- | --- |
| Standard Unicode | Off | Off | Off | Off | Use for wide clients or UTF-8 CHAR. |
| Legacy ANSI | On | Off | On | Off | Use for clients expecting the Windows code page. |
| OrCAD CIS | On | On | On | On | Turns off DecimalTypes. Check the saved read-only setting. |
| Altium Designer (DbLib) | Off | Off | Off | Off | Enables NoCreat and clears BigInt and BigIntAsText. |

These presets select Standard catalog mode. Custom lets you set each
option individually. **Legacy ANSI** controls text and metadata.
The version switch on Advanced is independent. See the
[policy matrix](SETTINGS.md#compatibility) before using the three Capture
overrides. A client asking for read-only access can still write when
those overrides are active and the profile permits writes.

## Advanced

Start with the defaults. For an older application that checks the
upstream version exactly, select **Report version 0.99991** on its own
DSN. Use the [identity query](../cis-fork/ODBC_API.md#identify-a-loaded-driver)
to verify the actual build. Leave transactions available for rollback.

![Advanced with the optional version switch beside Synchronous mode](images/windows/advanced.png)

### One connection only

Some applications request this shorter prompt. The screenshot shows
a DSN that has the legacy version enabled. Clear it and click **OK**
to use the numeric package version for this connection. Opening the same
DSN later still uses its saved value. If your client caches a completed
connection string, clear the cached override first.

![Connection prompt showing Report version 0.99991 enabled and the seven available tabs](images/windows/prompt.png)

## SQLite Engine

Blank fields use SQLite defaults. Zero has a specific meaning for several
fields. Check [units and ranges](../cis-fork/README.md#sqlite-engine-settings)
before entering a value. Change one limit and test the affected statement.

![SQLite Engine showing blank limits and optional incremental BLOB access](images/windows/engine.png)

## Metrics

For timing and counters, enable collection, select an existing output
directory or leave it blank for the temporary directory, then reconnect.
Check the CSV after disconnecting. Disable collection after the test.

![Metrics with an optional CSV output folder](images/windows/metrics.png)

## Diagnostics

Check build, platform and SQLite runtime here. **Copy diagnostics** copies
a short summary. A file path enables a separate SQL trace on reconnect.
Only trace synthetic data. Clear the path, save and reconnect to stop.

![Diagnostics with tracing disabled and version information visible](images/windows/diagnostics.png)

## Files

The initial **RW** request in this disabled list is inactive. For
[multiple files](PROFILES.md#add-a-reference-database), enable the feature,
select each row, set its alias and requested mode, and run **Test all**.
Check **Actual**. Use **Views** to define selected queries.

![Files with the main file listed and multiple files switched off](images/windows/files.png)

## Access

Use **Edit rules** to grant operations. Enabling restrictions with an
empty list denies table data. Try an [allowed and a denied query](PROFILES.md#restrict-a-separate-single-file-profile)
after reconnecting. Keep file permissions in place.

![Access with table restrictions disabled and no grants](images/windows/access.png)

## Settings

Choose a language and click **Apply language**. Automatic follows the
Windows display language with English fallback. This per-user setting
also applies to the DBC converter and survives Cancel. It leaves SQL
encoding and regional settings unchanged.

![Settings with automatic interface language selection](images/windows/settings.png)

## About

Check which product and architecture you are configuring. The original
project and this fork have separate links. When reporting an issue, use
a [minimal example](TROUBLESHOOTING.md#collect-a-diagnostic) and redact
private details.

![About showing the build architecture and links to the two projects](images/windows/about.png)

## DBC converter

Open **cis-dbc-gui** only when a Capture DBC needs a [BIGINT mapping](../cis-fork/tools/dbc/README.md#choosing-a-bigint-mapping).
This separate synthetic example contains an Integer64 field. The
[starter table](CAD.md#capture-table) contains only VARCHAR fields and
needs no conversion. Open the source DBC, review the checked fields and
choose **Save a copy** with a new name. Select the copy in a disposable
design. Keep the original for rollback.

![DBC fields with the Integer64 column selected in a separate sample](images/windows/dbc.png)
