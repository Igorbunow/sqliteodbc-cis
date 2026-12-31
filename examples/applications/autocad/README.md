# AutoCAD dbConnect

[Examples](../../README.md) · [Shared plate table](../../PLATES.md) · [SQL file](plates.sql)

**Verification pending** in AutoCAD for Windows. The supplied SELECT
has been checked in SQLite and through LibreOffice ODBC. This recipe
requires an AutoCAD edition with `DBCONNECT` and the Microsoft OLE DB
Provider for ODBC Drivers (`MSDASQL`) matching its bitness.

1. [Create DemoMechanical](../../PLATES.md#set-up-once) and open a new
   drawing. At the command line enter `DBCONNECT`. If unavailable, check
   the product edition. You can check the data separately in [Calc](../libreoffice/README.md).
2. In dbConnect Manager right-click **Data Sources → Configure Data Source**.
   Choose an unused connection name such as `CISPlatesLink`. The new
   data link (`.udl`) refers to the existing DSN. Avoid existing links.
3. Select **Microsoft OLE DB Provider for ODBC Drivers → Next**.
   Choose **Use data source name → DemoMechanical**. Leave credentials
   blank, click **Test Connection**, then **OK**. See Autodesk's
   [data source setup](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-Customization/files/GUID-6CAA2BEE-6CDF-44B7-B921-272B1565031B.htm).
4. Expand the new connection and locate `MountingPlates`. Open the table
   for viewing. Then select the table, choose **New Query**, give it
   a temporary name and use the **SQL Query** tab. Copy the SELECT from
   [plates.sql](plates.sql), omitting its comment, and choose **Execute**.
   See [Autodesk's query editor](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-Core/files/GUID-1BD33D93-17EE-4108-B6E4-18CCAA6D2A2D.htm).
5. Check [seven columns and two ordered rows](../../PLATES.md#expected-results).
   Expect stock 12 for `MP-060` and 5 for `MP-090`. No link templates,
   drawing entities or updates are required. Close the query without
   storing it. Disconnect and remove only the link created for this test.

If the OLE DB provider is missing, check its installation for the
AutoCAD process architecture. For an empty source list check the
User DSN with the same [Windows ODBC administrator](../../SETUP.md#windows).
