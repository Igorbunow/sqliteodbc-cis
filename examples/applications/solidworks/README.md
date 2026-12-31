# SOLIDWORKS and SOLIDWORKS Electrical

[Examples](../../README.md) · [Shared plate table](../../PLATES.md) · [VBA source](../../data/PlateLookup.bas)

**Verification pending** on Windows for both routes. Choose the one
that matches your product. Both use [DemoMechanical](../../PLATES.md#set-up-once).

## SOLIDWORKS VBA lookup

This route uses [SOLIDWORKS macros](https://help.solidworks.com/2025/English/SOLIDWORKS/sldworks/c_recording_playing_macros.htm)
with ADO and MSDASQL. No model or Electrical installation is required.

1. Check the [VBA prerequisites](../../PLATES.md#windows-vba-lookup).
   Choose **Tools → Macro → New**, save a new `.swp` in a scratch
   folder and select the new project in the VBA editor.
2. Review [PlateLookup.bas](../../data/PlateLookup.bas). In the new
   project only, remove the empty generated `Sub main` if present.
   Choose **File → Import File** for the module. When pasting source
   instead, replace the generated module contents and omit the first
   `Attribute VB_Name` line.
3. Choose **Debug → Compile** if available. Press **F5** inside `Main`.
   To repeat later save the macro and select **Tools → Macro → Run**.
   Choose `PlateLookup.Main` if prompted.
4. Enter `MP-090` and check 90 × 32 × 6 mm, diameter 8, pitch 64,
   stock 5. [Check the other inputs](../../PLATES.md#windows-vba-lookup)
   and close the scratch project. No drawing properties are changed.

## Electrical ERP connection

Use the [Electrical ERP database settings](https://help.solidworks.com/2025/english/swelec/r_swelec_dialogerpdatabaseconfig.htm)
only in a separate training environment with a disposable configuration
and manufacturer library. These settings can be shared. If an ERP link
is already configured, leave it alone and use the spreadsheet exercise.

1. In **Library → Database connection** enable the connection in the
   training environment. Choose **ODBC Data source**, select `DemoMechanical`
   and set **Write data** to **Read-only**. The separate SQLite option
   skips this driver's ODBC path. Use **Test connection**.
2. For manufacturer parts in **Main Data** select table `MountingPlates`.
   Map **Reference** to `PartNumber` and **Manufacturer** to `Manufacturer`.
   If available, map description and a spare data field to `Description`
   and `StockQty`. Keep write-back disabled.
3. For an end-to-end check use two training manufacturer parts with
   manufacturer `CIS Demo` and references `MP-060` and `MP-090`.
   Look for the matching descriptions and stock 12 and 5 where mapped.
   A successful connection alone checks access. Matching parts and
   visible values check the mapping.
4. Discard the training configuration. Remove the test DSN only after
   closing all clients. If the process reading ERP runs as another
   account, ask the test administrator to verify DSN visibility and file
   access in that context.
