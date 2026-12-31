# A tour of the Windows dialogs

[Documentation](README.md) · [Settings matrix](SETTINGS.md) · [CAD examples](CAD.md)

Open the [ODBC administrator matching your application](GETTING-STARTED.md#windows).
Select **User DSN → Add → SQLite3 ODBC Driver (CIS fork) → Finish**.
To inspect a saved data source, select it and click **Configure**.
For field help, focus a control and press **F1**. Choose **OK** to save
or **Cancel** to discard DSN changes. Reconnect the client after saving.

For the native application screenshots, see the [Capture CIS wizard](CAD.md#capture-cis)
and [Altium DbLib panels](CAD.md#altium-designer).

These are actual dialogs from the x64 build under Wine at 96 DPI,
using a disposable profile. The version, paths and code pages in the
images describe that example. Use your own values. Tab layout and fonts
may differ on Windows. Some earlier screenshots predate the Metadata
and Connection string tabs. Use the arrows at the right of the tab strip
to reach tabs outside the visible area. The connection prompt omits persistent settings.

[General](#general) · [Compatibility](#compatibility) · [Metadata](#metadata) · [Connection string](#connection-string) · [Advanced](#advanced) ·
[SQLite Engine](#sqlite-engine) · [Metrics](#metrics) · [Diagnostics](#diagnostics) ·
[Files](#files) · [Access](#access) · [Settings](#settings) · [About](#about) · [DBC converter](#dbc-converter)

## General

Select an existing file. Enable **Do not create database** to catch a
mistyped path and **Open read-only** for browsing. **Test database** checks
this file without saving. Test the DSN again in the actual application.
The query timeout uses seconds and the lock timeout uses milliseconds.

![General with the DemoCapture file and both protective checkboxes selected](images/windows/general.png)

## Compatibility

Choose a preset, read its preview and confirm with **Yes**. Verify the
switches and return to General before saving. The picture shows the
example network profile after reopening it. The editor displays **Custom**
because a preset changes individual settings. **NFC for LIKE** becomes
available when you select Unicode search.

![Compatibility showing Custom, NFC next to Unicode search and the read-only policies](images/windows/compatibility.png)

| Preset | Windows CHAR conversion | Force conversion | ANSI metadata | Capture overrides | Additional changes |
| --- | --- | --- | --- | --- | --- |
| Standard Unicode | Off | Off | Off | Off | Use for wide clients or UTF-8 CHAR. |
| Legacy ANSI | On | Off | On | Off | Use for clients expecting the Windows code page. |
| OrCAD CIS | On | On | On | On | Turns off DecimalTypes. Check the saved read-only setting. |
| Altium Designer (DbLib) | Off | Off | Off | Off | Enables NoCreat and clears BigInt and BigIntAsText. |
| Network database | Keep | Keep | Keep | Keep | NoCreat on, MetadataCache Auto, other Metadata defaults. |

The first four presets select Standard catalog mode. The network preset
keeps catalog mode, journaling, locking and read-only policies unchanged.
It is never selected automatically by path or application. Verify that
the server and clients support reliable file locking before using a share.
Compare timings for your actual catalog before keeping the cache enabled.

Custom lets you set each option individually. **Legacy ANSI** controls text and metadata.
The version switch on Advanced is independent. See the
[policy matrix](SETTINGS.md#compatibility) before using the three Capture
overrides. A client asking for read-only access can still write when
those overrides are active and the profile permits writes.

## Metadata

On either dialog use the tab strip arrows to reach **Metadata**. Choose
**Auto**, **Prepare**, **Filtered**, **Off** and leave exact shadow access
unchecked for normal use. **Restore metadata defaults** resets only these
five controls. The values match the [connection keywords](SETTINGS.md#metadata)
in every interface language. To inspect internal table names for one
connection, change **Catalog objects** to **All** in the prompt.

The example below shows **Auto** for the cache because the network preset
was applied. The default for a new profile is **Off**.

![Metadata controls after applying the network preset](images/windows/metadata.png)

[See the same dialog in Russian](images/windows/metadata-ru.png)

## Connection string

Enter a DSN name on General or, for a direct prompt, supply a plain
database path. Open **Connection string** to refresh the preview. Use
**Copy connection string** for a Unicode copy. Save the DSN before using
a new name. Cancel leaves the profile untouched.

The preview is a selected snapshot. It shows the name instead of a named
profile's path. It includes the current metadata choices, NoCreat,
FKSupport, NoWCHAR, OEMCP, StrictOEMCP, LegacyDriverVer and a checked
read-only request. Saving and later reusing these explicit options overrides
subsequent edits to those options in the profile. Use just `DSN=Components;`
to inherit future changes. A DSN-less preview includes the local database
path. The preview never copies the original input string, password,
extension list, diagnostics, access rules or SQL. URI paths and ambiguous
input disable copying. Review the name or path before sharing.

![Connection preview for the read-only Components test profile](images/windows/connection-string.png)

[See the preview in Russian](images/windows/connection-string-ru.png)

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

![Connection prompt showing Report version 0.99991 enabled in an earlier build](images/windows/prompt.png)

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
