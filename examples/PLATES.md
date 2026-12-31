# One parts table for CAD and spreadsheets

[Examples](README.md) · [Set up ODBC](SETUP.md) · [Repeat the Linux tests](../cis-fork/tests/README.md#plate-macros-on-linux)

Try one client or compare several against the same two fictional parts.
No production drawing, ERP record or physical equipment is required.
The database contains dimensions and stock counts. Geometry lives in FreeCAD.

| Goal | Client and method | Verification |
| --- | --- | --- |
| Generate two drilled plates | [FreeCAD Python macro](applications/freecad/README.md) using pyodbc | Debian, saved and reopened with both managers |
| Check the source numbers | [LibreOffice Calc Basic](applications/libreoffice/README.md) using SDBC over ODBC | Debian, both managers. Base wizard pending |
| Browse parts from a drawing session | [AutoCAD dbConnect](applications/autocad/README.md) via OLE DB | Windows verification pending |
| Look up a part by number | [Inventor](applications/inventor/README.md) or [SOLIDWORKS](applications/solidworks/README.md) via VBA and ADO | Windows verification pending |
| Match manufacturer parts to stock | [SOLIDWORKS Electrical](applications/solidworks/README.md#electrical-erp-connection) via its ERP connector | Windows verification pending |

## Set up once

1. Start at the repository root. On Linux or macOS run
   `python3 examples/create.py plates`. On Windows use `py -3 examples\create.py plates`.
   Copy the printed path to `plates.db`. To keep the file across restarts,
   append the name of a **new** directory to the command.
   Without Python, open a new file with `sqlite3 plates.db`, enter
   `.read examples/data/plates.sql`, then `.databases` and `.quit`.
   The [schema and two inserts](data/plates.sql) also work in a SQLite editor.
2. [Choose your platform](SETUP.md#2-choose-one-platform). Use the driver
   matching the client process, Standard Unicode and a new read-only DSN
   named `DemoMechanical`. Set `NoCreat=1` and `ReadOnly=1`.
   On Unix use `dsn=DemoMechanical` and the printed path as `database` in
   the [private profile](SETUP.md#private-profile). Start each program
   from that terminal. On Windows create the User DSN for the same account
   and bitness as the target program.
3. For a first check use `isql -v DemoMechanical` on Unix or your ODBC
   query tool on Windows. Paste the [query](applications/autocad/plates.sql)
   as one line without its comment. Check all seven columns below.
   Then run a client from the table above.

## Expected results

| PartNumber | LengthMM | WidthMM | ThicknessMM | HoleDiameterMM | HolePitchMM | StockQty |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MP-060 | 60 | 24 | 4 | 6 | 40 | 12 |
| MP-090 | 90 | 32 | 6 | 8 | 64 | 5 |

`MountingPlates.PartNumber` is the unique key. Both rows have manufacturer
`CIS Demo`. Their descriptions are `Short plate` and `Long plate`.
Dimensions are integer millimetres. Pitch is the centre-to-centre distance
along the length. Stock is a count of parts. These are teaching values.

## Windows VBA lookup

[PlateLookup.bas](data/PlateLookup.bas) is one source module shared by
Inventor and SOLIDWORKS. **Verification pending** in both applications.
Use an edition with VBA and a matching Microsoft OLE DB Provider for ODBC
Drivers (`MSDASQL`). The module uses late-bound ADO. There is no project
reference to add or separate program to compile. It opens

~~~text
Provider=MSDASQL;DSN=DemoMechanical;
~~~

The query binds the part number as a positional `?` using `adVarChar`
for this ASCII key. No model is required. Review the module, import it into
an empty test project using the client instructions, then try these inputs.

| Input | Expected message |
| --- | --- |
| `MP-060` | Size 60 × 24 × 4, diameter 6, pitch 40, stock 12 |
| `MP-090` | Size 90 × 32 × 6, diameter 8, pitch 64, stock 5 |
| `MP-999` | `No matching plate.` |
| Cancel | No query and no changes |

Use **File → Import File** in the VBA editor if available. When pasting
instead, omit the first `Attribute VB_Name` line. Keep one entry point
per project. Respect local macro policy. If creating `ADODB.Connection`
fails, check ADO availability. If the provider cannot be found, check
MSDASQL for the process architecture. For `IM002` test the DSN as the
same user in the matching ODBC administrator.

## Finish

Close the test documents and connections. Remove only the sample connection
files, User DSN or private profile and demo data as described in
[cleanup](SETUP.md#3-check-and-clean-up). Saved FreeCAD geometry and Calc
values are independent snapshots. Run the examples again to read changed data.
