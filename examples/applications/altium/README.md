# Altium Designer DbLib

[Catalog](../../README.md) · [Connection and field screenshots](../../../docs/CAD.md#altium-designer)

1. From the repository root run `py -3 examples\create.py altium`
   or load [resistors.sql](resistors.sql) into a new database.
2. Use the printed path for a read-only [DemoAltium User DSN](../../../docs/CAD.md#register-a-user-dsn).
   Select **Altium Designer (DbLib)** and the matching driver architecture.
3. Create a **Database Library** in Altium, choose **Use Connection String**
   and connect with `Provider=MSDASQL;DSN=DemoAltium;`. Enable `Resistors`.
   Select **Single key lookup** and `PartNumber` for both key fields.
   Use the [mapping screenshots](../../../docs/CAD.md#altium-designer).
4. Save as `DemoAltium.DbLib`. Reopen and verify `R-010 / 10k` and
   `R-047 / 47k` in Table Browser. The library names are placeholders.
   No edits or placement are needed. [Inspect the saved mapping](../../../docs/CAD.md#inspect-a-saved-mapping).

The previous manual walkthrough used the same data. **Verification pending**
for the newly generated database in Altium.
