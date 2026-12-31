# VBA with late-bound ADO

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Excel QueryTables](../../applications/excel/README.md)

**Verification pending** in Windows Office. This example uses Windows COM,
ADO and MSDASQL. Match the driver to Office, including 32-bit Office on a
64-bit desktop. Review the [module](ReadDemo.bas) before importing it.

1. Open a disposable workbook or other VBA-capable Office document.
   Use **Alt+F11 → File → Import File** and choose `ReadDemo.bas`.
   Importing preserves the module name. When copying by hand omit the
   initial Attribute line.
2. In the editor choose **Debug → Compile**. Place the caret in
   `ReadDemo` and press **F5** if permitted by local macro policy.
   No permanent change to macro security is required.
3. Expect `PASS Unicode label`. The command appends an integer parameter
   in SQL order and compares Unicode with `vbBinaryCompare`. A failed
   comparison can indicate an ANSI conversion in the provider.
4. Close the disposable document without saving. This module displays
   a message only. For a worksheet import use [Excel](../../applications/excel/README.md).
