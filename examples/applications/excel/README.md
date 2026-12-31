# Excel QueryTables

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [VBA without a worksheet](../../languages/vba/README.md)

**Verification pending** for this macro in Excel for Windows. Match the
DSN to Excel's bitness. Review [ImportDemo.bas](ImportDemo.bas) first.
Use only a permitted test workbook. Do not lower macro security.

1. Open a blank workbook. Press **Alt+F11**, choose **File → Import File**
   and select `ImportDemo.bas`. Compile the project in **Debug**.
2. Run `ImportDemo` with **F5**. It creates a second, unsaved workbook and
   uses [QueryTables.Add](https://learn.microsoft.com/en-us/office/vba/api/excel.querytables.add)
   with `ODBC;DSN=CISDemo;`. The synchronous refresh waits for data.
3. Verify the headers in row 1 and `1` and `Café 東京` in A2 and B2.
   Close the disposable workbooks without saving.

The [separate automation check](../../../cis-fork/tests/WINDOWS-ACCEPTANCE.md#desktop-excel-shutdown-on-alpha8)
verified imported values and recorded a shutdown timeout. This macro does
not call Quit or stop any process. Excel for Mac requires its own manager
and connector qualification.
