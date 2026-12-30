# Build a small CAD catalog by hand

[Documentation](README.md) · [Windows setup](../cis-fork/README.md#windows-configuration) · [Application guide](APPLICATIONS.md)

Start with **one** client. Each recipe uses a new SQLite file, one
component table, two rows and a read-only User DSN. First check browsing.
Capture uses an additional empty service table. Placement also needs a
real schematic symbol. Altium browsing needs no component library.
No test scripts, previous DBC, template DbLib or production database
are required.

| Client | Database | DSN | Client file |
| --- | --- | --- | --- |
| [OrCAD Capture CIS](#capture-cis) | `capture.db` | `DemoCapture` | `DemoCapture.DBC` |
| [Capture with PSpice and a document link](#full-capture-example) | `capture-full.db` | `DemoCaptureFull` | `DemoCaptureFull.DBC` |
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

For the full Capture example use `.\capture-full.db` instead.
For Altium use `.\altium.db` instead. The prompt may include the
filename and end in `->`. If [color codes appear](TROUBLESHOOTING.md#sqlite-prompt-shows-color-codes),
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
Keep their order and declared lengths. Create `TMPPRTS` while you still
have a writable file. Its [four fields](../cis-fork/tests/ORCAD-CIS-FIXTURE.md)
match a Capture trace. Leave it empty. This avoids asking a read-only
connection to create a missing service table.

~~~sql
CREATE TABLE TMPPRTS (
    TMPPRTNO VARCHAR(64), RELPRTNO VARCHAR(64),
    USERNAME VARCHAR(64), CREATETIME VARCHAR(64)
);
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

### Full Capture example

Use **a fresh `capture-full.db`** in the same way as `capture.db`. Run
the preceding Capture SQL in that empty file first, then run this extension
once **in the same file** before creating its DSN. Never apply it to an
existing starter or a production catalog. It adds the remaining model
selector on wizard page 5 and one real file link for page 7.

Create a local text file, for example `C:\CISDemo\demo.txt`, with the
words `CIS demo datasheet`. Use your own absolute path below. Keep it
within 64 characters and double any single quote in it. Use a file
you control. The model identifiers are test strings. No PSpice models,
footprints or simulation libraries are installed by this example.

~~~sql
ALTER TABLE Component ADD COLUMN PSpiceModel VARCHAR(64);
ALTER TABLE Component ADD COLUMN Datasheet VARCHAR(64);
UPDATE Component SET PSpiceModel = 'DEMO_R10K' WHERE PartNumber = 'R-010';
UPDATE Component SET PSpiceModel = 'DEMO_R47K' WHERE PartNumber = 'R-047';
UPDATE Component SET Datasheet = 'C:\CISDemo\demo.txt';
SELECT PartNumber, PSpiceModel, Datasheet FROM Component ORDER BY PartNumber;
~~~

Expect `R-010` with `DEMO_R10K` and `R-047` with `DEMO_R47K`, both with
your path. Use **DemoCaptureFull** and **DemoCaptureFull.DBC** throughout
the [wizard](#capture-cis). The standard example keeps its original names.
For actual model use, choose identifiers from your installed libraries
and verify the part in PSpice separately. See the
[OrCAD CIS guide on property roles](https://www.rose-hulman.edu/class/ee/hoover/Orcad%20Lite%209.2%20Schematic%20Drawing%20and%20Simulation/Orcad%20Lite%209.2%20Freeware%20Installation%20Disk/document/cisug.pdf#page=53).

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

The basic Capture and Altium queries should return these rows in this order.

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
3. On **Compatibility** choose **OrCAD CIS** for either Capture example or
   **Altium Designer (DbLib)** for DemoAltium. Read the preview and
   confirm with **Yes**. Leave Unicode search off. Return to General
   and verify **both** checkboxes and the path before clicking **OK**.
   The Capture preset can ignore a client's request for read-only access.
   Keep the [saved DSN read-only](../cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies).
4. Reopen the new DSN to verify the path and switches. The preset
   reopens as **Custom**. Click **Cancel** and restart the client.

## Capture CIS

These are original Windows screenshots of the **seven-column starter**.
The full example adds two columns. Its model mapping still needs native
confirmation. The steps refer to the page numbers in Database Configuration.
Some versions repeat pages for each selected table.

### Select the table and roles

Open a disposable project with a blank schematic. Record the current CIS
configuration for rollback. Choose **Options → CIS Configuration → New**.

1. Select **DemoCapture** or **DemoCaptureFull** for the corresponding file.
2. Select **Component** only. Leave **TMPPRTS** unchecked. It is a service
   table. If the wizard reports that it does not exist, see
   [the read-only check](#capture-reports-a-read-only-database) before continuing.
3. Map **Part_Number → PartNumber** and **Value → Value**.

![Capture step 3 with PartNumber and Value selected](images/cad/capture-number-value.png)

4. Map **Part_Type → PartType** and **Schematic_Part → SchematicPart**.

![Capture step 4 with PartType and SchematicPart selected](images/cad/capture-type-symbol.png)

5. Enable **PCB_Footprint → PCBFootprint**. For the starter leave
   **PSpice_Model** unchecked as shown. For **DemoCaptureFull** also enable
   **PSpice_Model → PSpiceModel**. Keep the dedicated role even if the
   transfer page supplies a different design property name.

![Capture step 5 for the starter with only PCB_Footprint selected](images/cad/capture-footprint.png)

### Transfer, links and visibility

6. On **Transfer to Design** use the following mappings. Keep the space
   in **PCB Footprint**. The two optional transfers let you check that
   extra properties reach the schematic. Leaving both off reproduces
   the four-property minimum. In the full example turn both on.

| Database field | Property type | Transfer to design | OrCAD property name |
| --- | --- | --- | --- |
| PartNumber | Part_Number | Yes | PartNumber |
| PartType | Part_Type | Yes, optional in starter | PartType |
| SchematicPart | Schematic_Part | No | Leave blank |
| PCBFootprint | PCB_Footprint | Yes | PCB Footprint |
| Value | Normal | Yes | Value |
| Description | Normal | Yes | Description |
| Note | Normal | Yes, optional in starter | Note |
| PSpiceModel (full only) | PSpice_Model | Enable if offered | Keep the name supplied by Capture |
| Datasheet (full only) | Normal | No | Leave blank |

![Capture step 6 with six starter properties transferred and SchematicPart off](images/cad/capture-transfer.png)

7. **Browsable Properties** assigns links to external files. Leave
   **every box clear** for the starter. For the full example select
   **Datasheet only**. Do not mark part numbers, descriptions, model names
   or ordinary text as file links. You can still see them in CIS Explorer.
8. **Visibility** controls text drawn beside a symbol. For a compact
   schematic show **Value** only. The example below also shows the
   footprint and description. A dash is a separate state in this UI.
   Check transferred values in Property Editor even when hidden.

![Capture step 8 showing the visibility choices for transferred properties](images/cad/capture-visibility.png)

9. Mark **Value** alone on **Keyed properties**. This is the link search
   key for this exercise. SQLite uses **PartNumber** as its primary key.
   In a real catalog many parts can have the same value.

![Capture step 9 with Value as the only link search key](images/cad/capture-key.png)

Click **Finish**. Save the DBC under the name for this example. Verify
**Part Database** and clear **Assign Temporary Part Numbers Automatically**
in **Administrative Preferences** for this read-only exercise. Leave
reference associations and relational tables empty. Select the new DBC,
click **OK**, reopen the configuration and verify the active source.
Expect SQL_VARCHAR (12), length 64 for each component column. Rebuild a
stale DBC after schema changes.

### Capture reports a read-only database

![Earlier wizard run showing TMPPRTS does not exist on step 2](images/cad/capture-missing-tmpprts.png)

This earlier run omitted the service table. If **ORCIS-6245** or
**ORCIS-6250** appears, check **Session Log**. SQLSTATE `25006` and SQLite
code `8` confirm a refused write. A saved DBC can still exist. Check
`.tables` in the intended file. Verify that `TMPPRTS` exists, only
`Component` is enabled in the DBC and automatic temporary numbering is off.
The log alone does not identify the attempted SQL. Keep the DSN read-only.
For an old starter without the service table, recreate the example in a
new folder using the current SQL. Leave existing catalogs untouched.

### Verify the result

1. Focus the schematic and press **Z**. Open **CIS Explorer → Explore →
   Component → Resistor**. Check both part numbers. In **Query**, set
   **Description → Contains → Precision** and run. Only **R-010** should
   remain. Clear the query and check both rows again.
2. In the full example compare both **PSpiceModel** values and the
   **Datasheet** path. Test the link only with your own local text file.
   Record the actual property or implementation field used by Capture.
   The placeholder names cannot verify PSpice library resolution or simulation.
3. Optional placement needs **R** in **DISCRETE.OLB**. Use **Z** for
   **R-010**. For **R-047** press **P**, place **R**, select it and
   choose **Link Database Part** with graphic replacement off. Save and
   reopen the disposable design. Compare Property Editor with this table.

| PartNumber | Value | PCB Footprint | Description | PartType and Note if transferred |
| --- | --- | --- | --- | --- |
| R-010 | 10k | RES_0603 | Precision 10k | Resistor, Demo |
| R-047 | 47k | RES_0805 | Standard 47k | Resistor, Demo |

![Property Editor with R-010, 10k, RES_0603 and the two extra properties](images/cad/capture-properties.png)

This screenshot shows a placed part before a verified reopen. Check
persistence separately. The footprint names are illustrative. Report
browsing, filtering, direct placement, linking and model transfer separately.
See [known locale behavior](APPLICATIONS.md#orcad-capture-cis) and the
[single-catalog test](../cis-fork/tests/CAPTURE-TESTS.md) for non-ASCII data.

## Altium Designer

1. Create a new **Database Library** document (DbLib) from the library
   choices in **File → New**. Save it as **DemoAltium.DbLib** in the
   test folder. A DbLink document serves a different purpose.
2. Select **Use Connection String**, enter
   `Provider=MSDASQL;DSN=DemoAltium;` and click **Connect**.

![Altium showing the connected MSDASQL data source and key selectors](images/cad/altium-connection.png)

3. Enable **Resistors** in the table list and select it. Choose
   **Field Settings → Single key lookup**. Set both **Database field**
   and **Part parameter** to **PartNumber**. Save the DbLib.
4. In **Field Mappings**, check the two ordinary properties **PartNumber**
   and **PartValue** and the special destinations **[Description]**,
   **[Library Ref]** and **[Footprint Ref]**. The default PartValue mapping
   can appear in the UI without a separate saved FieldMap entry.

![Single key lookup and the five field mappings](images/cad/altium-fields.png)

5. Open **Table Browser**. Check **R-010**, **R-047**, both PartValue
   values and both descriptions. Close and reopen the document, reconnect
   if necessary and compare the same rows. A missing model preview is
   expected with placeholder libraries. No editing or placement is needed.

![Altium Table Browser with both demo resistors and all five columns](images/cad/altium-browser.png)

If the table list is empty check the DSN architecture, file path, provider
and table checkbox. Use the [DbLib viewing test](../cis-fork/tests/README.md#altium-dblib-viewing)
for Unicode and exact 64-bit examples. Test writes in a separate client.

## Inspect a saved mapping

Optional. From the repository root, use Python 3 and the matching command
with your own saved path. The [offline checker](../cis-fork/tests/check_cad_examples.py)
reads only the supplied client document. Pass `--dsn Name` if you used a
different DSN. It cannot verify live connections, search results or what
a client displays after reopening. Keep the screenshots for these checks.

~~~powershell
py -3 -I -B cis-fork\tests\check_cad_examples.py capture C:\CISDemo\DemoCapture.DBC
py -3 -I -B cis-fork\tests\check_cad_examples.py full C:\CISDemo\DemoCaptureFull.DBC
py -3 -I -B cis-fork\tests\check_cad_examples.py altium C:\CISDemo\DemoAltium.DbLib
~~~

## Clean up

Restore the previous Capture configuration before closing the test design.
Close the clients. Remove only the demo User DSNs with the same ODBC
administrator. Keep or discard the disposable folder independently. If
reporting an issue, include the step, architecture, driver and client
versions and expected versus observed rows. Omit private paths and traces.
