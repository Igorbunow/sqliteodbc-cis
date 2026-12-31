# Autodesk Inventor plate lookup

[Examples](../../README.md) · [VBA source](../../data/PlateLookup.bas) · [Inventor VBA overview](https://help.autodesk.com/cloudhelp/2026/ENU/Inventor-API/files/VBA_Overview.htm)

**Verification pending** in Inventor for Windows with VBA.
This exercise uses ADO from a user VBA project. It reads dimensions
and stock without updating a part or assembly.

1. [Create DemoMechanical](../../PLATES.md#set-up-once). Check the
   [VBA prerequisites](../../PLATES.md#windows-vba-lookup) for your
   Inventor process. Close production documents before testing.
2. Press **Alt+F11**. In the VBA editor use **File → New Project** to
   create a separate user project. Select it in Project Explorer.
   Keep the default project and application events unchanged.
3. Review and import [PlateLookup.bas](../../data/PlateLookup.bas)
   with **File → Import File**. Use **Debug → Compile** if available.
   Put the cursor in `Public Sub Main()` and press **F5**. Alternatively
   use **Alt+F8** in Inventor and select `PlateLookup.Main` in the test project.
4. Accept `MP-060`. The dialog should report 60 × 24 × 4 mm and stock 12.
   Repeat with `MP-090`, `MP-999` and Cancel and compare
   [all four cases](../../PLATES.md#windows-vba-lookup).
5. Unload the temporary project. Keep it in a new `.ivb` file only
   if you need to rerun the lookup. Remove the test DSN after the last client.

If the VBA editor is missing, check the
[separate Autodesk VBA installer](https://help.autodesk.com/cloudhelp/2026/ENU/Inventor-API/files/VBA_Overview.htm)
for your edition. Use [Calc](../libreoffice/README.md) for an independent DSN check.
