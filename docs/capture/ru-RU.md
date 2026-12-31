# OrCAD Capture CIS with Russian column names

[Documentation](../README.md) · [CAD examples by language](../CAD.md#capture-language-examples) · [Windows locale checks](../../cis-fork/CAPTURE-LOCALES.md) · [Test record](../../cis-fork/tests/WINDOWS-ACCEPTANCE.md#russian-column-names-in-capture-cis)

Build a two-row SQLite catalog and follow the Russian text from the
column names in the wizard to the design properties and tooltips. The
Capture controls in the screenshots are in English. You can start here
without the English sample, an existing DBC or any test scripts.

[Create the database](#create-the-database) · [Register the DSN](#register-the-dsn) · [Map the fields](#map-the-fields) · [Check the DBC](#check-the-dbc) · [Search](#search-the-catalog) · [Inspect the parts](#inspect-the-parts)

## Before you start

- Install the [Windows driver](../PLATFORMS.md) matching Capture's
  architecture. The screenshots use the OrCAD CIS preset and Windows
  ANSI code page **1251**. To match that environment, [check Windows
  without changing it](../../cis-fork/CAPTURE-LOCALES.md#check-windows-without-changing-it)
  for `ru-RU`, **русский (Россия)**. Changing `chcp` only affects the console.
- Use a new writable folder such as `C:\CISDemo`. Create a plain text
  file called `demo.txt` containing `CIS demo datasheet`. The screenshots
  show the test station's folder. Substitute your own absolute path.
- Keep the three names separate. `capture-ru.db` holds the data.
  **DemoCaptureRU** is the ODBC User DSN pointing to that file.
  `DemoCaptureRU.DBC` stores Capture's mapping. If a name is in use,
  choose a fresh name and use it consistently.

## Create the database

Choose **one** method. Both create the same tables. Keep the nine
component columns in the order shown. All text in the SQL file is UTF-8.

### Load the SQL file

1. Open [capture-ru.sql](../../examples/applications/orcad/capture-ru.sql) and save the raw
   file in your new folder. If you chose another folder, replace both
   occurrences of `C:\CISDemo\demo.txt` in the SQL. Keep the path within
   64 characters. Double any single quote in a SQL string.
2. Open PowerShell in that folder. Check that `capture-ru.db` does not
   already exist. Start the bundled CLI, adjusting the executable path
   if necessary. For older shells without `.prompt --no-color`, omit the
   [prompt option](../WINDOWS-CONSOLE.md#start-with-a-plain-prompt).

~~~powershell
& 'C:\Program Files\SQLiteODBC-CIS\x64\sqlite3.exe' -noinit -bail -list -noheader -cmd '.prompt --no-color' .\capture-ru.db
~~~

3. At the SQLite prompt enter `.databases` and check the main file path.
   Enter `.tables` and confirm the list is empty. Then enter these lines.
   You can also open a new file in a graphical SQLite editor and run the
   downloaded SQL as a script there.

~~~text
.read capture-ru.sql
.tables
.quit
~~~

Expect **Component** and **TMPPRTS**. The last query in the script prints
these two rows before the table list.

~~~text
R-010|10k|Точный 10к|Проверка ё
R-047|47k|Обычный 47к|Проверка ё
~~~

### Enter the tables and rows by hand

In a SQLite table editor, create `capture-ru.db` and a table named
**Component**. Give every column the declared type **VARCHAR(64)**.
Set **Номер** as the primary key. Set **Номер** and **Номинал** to
**NOT NULL**. Enter two records using the values below. Each row of this
reference table describes one column in the editor.

| Column | First record | Second record |
| --- | --- | --- |
| Номер | R-010 | R-047 |
| Тип | Резистор | Резистор |
| Символ | R | R |
| Корпус | RES_0603 | RES_0805 |
| Номинал | 10k | 47k |
| Описание | Точный 10к | Обычный 47к |
| Примечание | Проверка ё | Проверка ё |
| Модель | DEMO_R10K | DEMO_R47K |
| Документ | C:\CISDemo\demo.txt | C:\CISDemo\demo.txt |

Copy the text exactly. **Номинал** ends in Latin `k`, while **Описание**
ends in Cyrillic `к`. The last letter of **Проверка ё** has two dots.

Create the second table **TMPPRTS** with four nullable **VARCHAR(64)**
columns in order, `TMPPRTNO`, `RELPRTNO`, `USERNAME` and `CREATETIME`.
Leave it empty. Capture recognizes it as a service table. Creating it
now avoids a [write request during read-only setup](../CAD.md#capture-reports-a-read-only-database).
Commit the edits and close the database.

## Register the DSN

1. Press **Win+R**. For 64-bit Capture run `%SystemRoot%\System32\odbcad32.exe`.
   For 32-bit Capture on 64-bit Windows use `%SystemRoot%\SysWOW64\odbcad32.exe`.
   Choose **User DSN → Add → SQLite3 ODBC Driver (CIS fork) → Finish**.
2. On **General** enter **DemoCaptureRU** and browse to the existing
   `capture-ru.db`. On **Compatibility** select **OrCAD CIS** and confirm
   the preview. Leave **Unicode search** off for this example.
3. Return to **General**, select **Do not create database** and
   **Open read-only**. Click **Test database**, then **OK** to save.
   Reopen with **Configure** and check the path and both protections.
   **Custom** on reopen is expected. See the [DSN screenshots](../CAD.md#capture-cis)
   for the same controls in the English example.

## Map the fields

Open a disposable project with a schematic page. Record the previous
configuration for rollback. Choose **Options → CIS Configuration → New**.
On pages 1 and 2 select **DemoCaptureRU**, then **Component** only.
Check that the wizard reports **TMPPRTS exists**.

### Pages 3 to 5. Choose the component roles

**Page 3.** Select **Номер** for **Part_Number** and **Номинал** for
**Value**. Here `R-010` is the catalog identifier and `10k` is its value.

![Page 3 with Номер and Номинал](../images/cad/ru-RU/03-number-value.png)

**Page 4.** Select **Тип** for **Part_Type** and **Символ** for
**Schematic_Part**. The first supplies the group name **Резистор**.
The second supplies the symbol name **R**.

![Page 4 with Тип and Символ](../images/cad/ru-RU/04-type-symbol.png)

**Page 5.** Enable both selectors. Choose **Корпус** for **PCB_Footprint**
and **Модель** for **PSpice_Model**.

![Page 5 with Корпус and Модель](../images/cad/ru-RU/05-footprint-model.png)

### Pages 6 and 7. Transfer properties and mark the document link

**Page 6.** Transfer all fields except **Символ**. Match the **OrCAD
Property Name** column below. Six names stay in Russian. Two properties
use Capture's conventional names, **PCB Footprint** and **Value**.

| Table property name | Property type in the DBC | OrCAD property name |
| --- | --- | --- |
| Номер | Part_Number | Номер |
| Тип | Part_Type | Тип |
| Символ | Schematic_Part | Leave blank |
| Корпус | PCB_Footprint | PCB Footprint |
| Номинал | Normal | Value |
| Описание | Normal | Описание |
| Примечание | Normal | Примечание |
| Модель | PSpice_Model | Модель |
| Документ | Normal | Документ |

![Page 6 with eight transfers and the two English property names](../images/cad/ru-RU/06-transfer.png)

**Page 7.** Select **Документ** alone. Page 6 copies the path into
the design. **Browsable Properties** marks that value as a link.
The other text fields remain readable without these checkmarks.

![Only Документ is browsable](../images/cad/ru-RU/07-document.png)

### Pages 8 and 9. Check visibility and the search key

**Page 8.** Scroll through the eight transferred properties. The two
views overlap at **Номинал**, **Описание** and **Примечание**. Leave
unavailable controls alone. Visibility controls schematic labels. Check
the transferred data in Property Editor even if a label is hidden.

![Top of the visibility list from Номер through Примечание](../images/cad/ru-RU/08-visibility-top.png)

![Bottom of the same list showing Модель and Документ](../images/cad/ru-RU/08-visibility-bottom.png)

**Page 9.** Select **Номинал** alone for the linking search. The SQLite
primary key remains **Номер**. Click **Finish** and save `DemoCaptureRU.DBC`.

![Page 9 with Номинал as the only keyed property](../images/cad/ru-RU/09-key.png)

## Check the DBC

In **Configure Database → Administrative Preferences** clear
**Assign Temporary Part Numbers Automatically**. In **Part Database**,
check the nine names, their lengths, **Value** on the **Номинал** row,
the **Key** check on that row and **Browsable** on **Документ** only.
Click **OK**, reopen the configuration and compare with the image.

![DemoCaptureRU with TMPPRTS present and all nine Cyrillic source names](../images/cad/ru-RU/configuration.png)

Optional. With Python 3, run this from the repository root against your
saved file. If the DSN name differs, add `--dsn` followed by the name.

~~~powershell
py -3 -I -B cis-fork\tests\check_cad_examples.py ru C:\CISDemo\DemoCaptureRU.DBC
~~~

Expect `PASS all nine Cyrillic database column names in the saved DBC`
and the final mapping check. This reads the DBC offline. Inspect Capture
itself for rendering and tooltip behavior.

## Search the catalog

Focus the schematic page, press **Z** and open **CIS Explorer → Query**.
Choose **Описание** (shown as **ОПИСАНИЕ** in the query), **Contains**
and **Точный**. Run the query. Only **R-010** should remain. Check
**Точный 10к** and **Проверка ё** in the result.

![Description search for Точный returns just R-010 in CIS Explorer](../images/cad/ru-RU/query.png)

The screenshot includes extra empty headings. Compare the populated
cells and the **Visibility** panel with the nine fields in **Part Database**.
Clear the query to restore both records. Use the same case for this test.

## Inspect the parts

This optional check needs an accessible **R** symbol, for example in
**DISCRETE.OLB**. Use **Z** to place **R-010**. For **R-047** place an
**R** with **P**, select it and choose **Link Database Part** with
graphic replacement off. Open **Property Editor** and hover over each
description. Your schematic references may differ.

**R-010** appears as R24. Look for **Точный 10к** in the cell and
tooltip, `RES_0603`, `10k` and `DEMO_R10K`.

![R24 with Russian design properties, Проверка ё and the Точный 10к tooltip](../images/cad/ru-RU/properties-r010.png)

**R-047** appears as R25. Look for **Обычный 47к** in both places,
`RES_0805`, `47k` and `DEMO_R47K`.

![R25 with Russian properties, Проверка ё and the Обычный 47к tooltip](../images/cad/ru-RU/properties-r047.png)

Both parts should show **Документ** with your own path. The model names
are placeholders. Test opening a trusted document, running a simulation
and persistence after reopening as separate checks.

## Finish or troubleshoot

Restore the previous CIS configuration and close the test project.
Remove only the **DemoCaptureRU** User DSN you created, after confirming
its file path. Keep the files if you plan to repeat the check.

If the SQL rows are correct but a wizard label, cell or tooltip is
garbled, record which view failed. Compare the [Windows locale and font
checks](../../cis-fork/CAPTURE-LOCALES.md#identify-the-failing-view)
before changing the database or any global setting.
