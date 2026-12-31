# LibreOffice Calc and Base

[Examples](../../README.md) · [Prepare the database](../../PLATES.md) · [Calc Basic source](ReadPlates.bas)

**Tested on Debian amd64** with the Calc macro via UNO and both unixODBC
managers. **Verification pending** for the manual Base wizard, Windows
and macOS. The Calc macro uses LibreOffice Basic and the SDBC ODBC
bridge. It can run without FreeCAD, pyodbc or Microsoft Office.

## Get ready

1. Install Calc and the LibreOffice database drivers. On Debian the
   packages are `libreoffice-calc`, `libreoffice-base-core` and
   `libreoffice-base-drivers`. Add `libreoffice-base` for the wizard.
   On other systems select Calc and Base in a build with ODBC support.
   Check the manager and architecture with [platform setup](../../SETUP.md#2-choose-one-platform).
2. [Create the plates table and DemoMechanical DSN](../../PLATES.md#set-up-once).
   Use a new user profile for this exercise. A running Quickstarter or
   office process may keep the environment of an earlier session.
3. On Linux use the private DSN terminal. For a separate test profile and
   the system manager run the following. Close this instance before trying
   the second command with the packaged manager and a fresh profile.

~~~sh
office_profile=$(mktemp -d)
echo "$office_profile"
libreoffice "-env:UserInstallation=file://$office_profile" --calc
office_profile=$(mktemp -d)
echo "$office_profile"
"$(dirname "$driver")/cis-odbc" libreoffice "-env:UserInstallation=file://$office_profile" --calc
~~~

Keep the test profile paths if you plan to remove them after closing Calc.
On Windows open a blank Calc document in the account with the User DSN.
On macOS start the LibreOffice executable from the setup terminal if
using a private unixODBC profile. Confirm the build loads that manager.

## Read into a new sheet

1. Open **Tools → Macros → Organize Macros → Basic**. In the blank
   document select **Standard**, create a module named `PlateImport`
   and replace its generated contents with [ReadPlates.bas](ReadPlates.bas).
   Review the source. Keep your existing macro security settings.
2. Put the cursor in `ReadPlates` and press **F5** in the Basic editor.
   The macro connects to `sdbc:odbc:DemoMechanical`, reads two rows,
   closes the database and opens a **new** Calc document.
3. Compare `A1:G3` with the [reference table](../../PLATES.md#expected-results).
   Row 1 contains the names. Rows 2 and 3 start with `MP-060` and
   `MP-090`. Columns B through G contain numbers. Enter `=SUM(G2:G3)`
   in G4 of the new sheet to check the combined stock of **17**.
   The original sheet should still be blank. Close both without saving
   or save the results to a new `.ods` file.

For an automated run see [Linux macro checks](../../../cis-fork/tests/README.md#plate-macros-on-linux).
The macro uses `CharSet=UTF-8`. See [Calc conversion tests](../../../cis-fork/unicode/INTERNATIONAL.md#direct-calc-sdbc-on-debian)
before extending it with multilingual parameters.

## Browse with Base without a macro

Choose **File → New → Database → Connect to an existing database → ODBC**.
[Select the data source](https://help.libreoffice.org/latest/en-US/text/sdatabase/dabawiz01.html?DbPAR=BASE)
`DemoMechanical`. Leave credentials empty, test the connection, skip
registration and save a **new** `.odb` connection document. Open
**Tables → MountingPlates** and compare both rows and the manufacturer.
The `.odb` keeps the connection information. Keep `plates.db` in its original
location as long as the connection is needed.

## If isql works but LibreOffice cannot load the driver

Check the absolute path, architecture, dependencies and permissions
of the running office process. A message such as `Can't open lib ... file
not found` can occur even when the file exists. In the Debian test a
driver in a temporary data directory failed to load. A read-only copy
under `/usr/lib` inside the isolated test environment worked. Use a
location approved for shared libraries by your distribution or administrator.
Leave system libraries and security policies intact. If using a sandboxed
desktop package, check access to both the driver and the database.
