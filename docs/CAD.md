# Build a small CAD catalog by hand

[Documentation](README.md) · [Windows setup](../cis-fork/README.md#windows-configuration) · [Application guide](APPLICATIONS.md)

Start with **one** client. Each recipe uses one new SQLite file, one table,
two rows and a read-only User DSN. The first check is browsing. Capture
placement also needs a real schematic symbol. Altium browsing needs no
component library. No test scripts, previous DBC, template DbLib or
production database are required.

| Client | Database | DSN | Client file |
| --- | --- | --- | --- |
| [OrCAD Capture CIS](#capture-cis) | `capture.db` | `DemoCapture` | `DemoCapture.DBC` |
| [Altium Designer](#altium-designer) | `altium.db` | `DemoAltium` | `DemoAltium.DbLib` |

Use a current [Windows package](PLATFORMS.md#feature-requirements) matching
the application's architecture. The menu names below follow Capture CIS
25.1 and Altium Designer 22.9.1. In a **new empty folder** you can write
to, open PowerShell. Locate the packaged `sqlite3.exe` or use a local
SQLite shell. If a name below already exists, use a fresh folder and
unique names throughout. Do not overwrite a DSN or design.

## Create the table

Start the shell for **one** database. Replace the executable path with
your own and keep the quotes. The example assumes your working directory
is the empty folder. The command selects plain prompts and pipe-separated
rows. For an older shell whose `.help prompt` lacks `--no-color`, omit
`-cmd '.prompt --no-color'`.

~~~powershell
& 'C:\path\to\sqlite3.exe' -noinit -bail -list -noheader -cmd '.prompt --no-color' .\capture.db
~~~

For Altium use `.\altium.db` instead. The prompt may include the filename
and end in `->`. If [color codes appear](TROUBLESHOOTING.md#sqlite-prompt-shows-color-codes),
enter `.prompt --no-color` on a line by itself. Check `.databases` for
the intended path and `.tables` for an empty table list. If the demo
table already exists, verify the rows before continuing. Run each SQL
block only once, without copying the prompt.

A graphical SQLite editor works too. Create the
empty database, execute the SQL as a script and commit the changes.
The examples deliberately use ASCII so that code pages do not affect
this first check.

### Capture table

The seven fields follow the [tested Capture mapping](../cis-fork/tests/CAPTURE-TESTS.md#3-run-one-interactive-case).
Keep their order and declared lengths for this exercise.

~~~sql
CREATE TABLE Component (
    PartNumber    VARCHAR(64) NOT NULL PRIMARY KEY,
    PartType      VARCHAR(64),
    SchematicPart VARCHAR(64),
    PCBFootprint  VARCHAR(64),
    Value         VARCHAR(64) NOT NULL,
    Description   VARCHAR(64),
    Note          VARCHAR(64)
);
INSERT INTO Component VALUES
    ('R-010', 'Resistor', 'R', 'RES_0603', '10k', 'Precision 10k', 'Demo'),
    ('R-047', 'Resistor', 'R', 'RES_0805', '47k', 'Standard 47k', 'Demo');
SELECT PartNumber, Value, Description FROM Component ORDER BY PartNumber;
~~~

### Altium table

This is a shortened [DbLib fixture](../cis-fork/tests/test_altium_dblib.py).
The bracketed columns contain spaces. The library references are placeholders
for this Table Browser exercise.

~~~sql
CREATE TABLE Resistors (
    PartNumber      VARCHAR(32) NOT NULL PRIMARY KEY,
    PartValue       VARCHAR(32) NOT NULL,
    Description     VARCHAR(80),
    [Library Ref]   VARCHAR(32),
    [Footprint Ref] VARCHAR(32)
);
INSERT INTO Resistors VALUES
    ('R-010', '10k', 'Precision 10k', 'DEMO_R', 'DEMO_0603'),
    ('R-047', '47k', 'Standard 47k', 'DEMO_R', 'DEMO_0805');
SELECT PartNumber, PartValue, Description FROM Resistors ORDER BY PartNumber;
~~~

### Check the file

Both queries should return these rows in this order.

~~~text
R-010|10k|Precision 10k
R-047|47k|Standard 47k
~~~

Run `.databases` in the shell and note the absolute **main** path. Run
`.quit` on its own line. In a graphical editor check the saved path and
close the database. If a table already exists, stop and check the file.
The script is intended to run once.

## Register a User DSN

See [screenshots of General and Compatibility](WINDOWS-GUI.md#general) for the controls below.

1. Press **Win+R** on 64-bit Windows. Run `%SystemRoot%\System32\odbcad32.exe`
   for a 64-bit client or `%SystemRoot%\SysWOW64\odbcad32.exe` for a
   32-bit client. Select **User DSN → Add → SQLite3 ODBC Driver (CIS fork) → Finish**.
2. On **General** enter the DSN name in the first table and browse to
   the corresponding **existing** file. Check **Do not create database**
   and **Open read-only**. Click **Test database**. This tests file
   access. The client steps below test the actual ODBC connection.
3. On **Compatibility** choose **OrCAD CIS** for DemoCapture or
   **Altium Designer (DbLib)** for DemoAltium. Read the preview and
   confirm with **Yes**. Leave Unicode search off. Return to General
   and verify **both** checkboxes and the path before clicking **OK**.
   The Capture preset can ignore a client's request for read-only access.
   Keep the [saved DSN read-only](../cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies).
4. Reopen the new DSN to verify the path and switches. The preset
   reopens as **Custom**. Click **Cancel** and restart the client.

## Capture CIS

1. Open a temporary project with a blank schematic page. Record the
   active configuration so you can restore it. Choose **Options → CIS
   Configuration → New**, select **DemoCapture** and **Component** only.
2. Map Part_Number to **PartNumber** and Value to **Value**. Use the
   following wizard settings. A dash means leave the property name blank.
   Check the four transfer boxes on the transfer page and **Value** alone
   on the key page. SQLite still uses PartNumber as the primary key.

| Field | Type | Property name | Transfer | Wizard key |
| --- | --- | --- | --- | --- |
| PartNumber | Part_Number | PartNumber | Yes | No |
| PartType | Part_Type | Part Type | No | No |
| SchematicPart | Schematic_Part | — | No | No |
| PCBFootprint | PCB_Footprint | PCB Footprint | Yes | No |
| Value | Normal | Value | Yes | Yes |
| Description | Normal | Description | Yes | No |
| Note | Normal | — | No | No |

3. Leave Note out of file links. Save **DemoCapture.DBC** in the test
   folder, select it and click **OK**. If inspecting the DBC, expect
   SQL_VARCHAR (12), length 64 for all seven fields. Recreate the DBC
   if its DSN or field definitions are stale.
4. Click the schematic page and press **Z**. Open **CIS Explorer →
   Explore → Component → Resistor**. Check both part numbers. In
   **Query** set **Description → Contains → Precision**. Run the
   query. Only **R-010** should remain. Clear it to see both rows again.
5. Optional placement requires the **R** symbol in **DISCRETE.OLB**
   accessible to Capture. The footprint names are illustrative. Try Z
   with **R-010**. Alternatively press **P**, place **R**, select the
   instance and choose **Link Database Part** for **R-047** with graphic
   replacement off. Save and reopen the test design. Check PartNumber,
   Value, PCB Footprint and Description against the selected row.
   Report placement separately from successful browsing and filtering.

For a failed Z placement check the library and [known locale behavior](APPLICATIONS.md#orcad-capture-cis).
For non-ASCII data continue with the [single-catalog test](../cis-fork/tests/CAPTURE-TESTS.md).

## Altium Designer

1. Create a new **Database Library** document (DbLib) from the library
   choices in **File → New**. Save it as **DemoAltium.DbLib** in the
   test folder. A DbLink document serves a different purpose.
2. Select **Use Connection String**, enter
   `Provider=MSDASQL;DSN=DemoAltium;` and click **Connect**.
3. Enable **Resistors** in the table list and select it. Choose
   **Field Settings → Single key lookup**. Set both **Database field**
   and **Part parameter** to **PartNumber**. Save the DbLib.
4. Open **Table Browser**. Check **R-010**, **R-047**, both PartValue
   values and both descriptions. Close and reopen the document, reconnect
   if necessary and compare the same rows. A missing model preview is
   expected with placeholder libraries. No editing or placement is needed.

If the table list is empty check the DSN architecture, file path, provider
and table checkbox. Use the [DbLib viewing test](../cis-fork/tests/README.md#altium-dblib-viewing)
for Unicode and exact 64-bit examples. Test writes in a separate client.

## Clean up

Restore the previous Capture configuration before closing the test design.
Close the clients. Remove only the demo User DSNs with the same ODBC
administrator. Keep or discard the disposable folder independently. If
reporting an issue, include the step, architecture, driver and client
versions and expected versus observed rows. Omit private paths and traces.
