-- Verification pending in AutoCAD for Windows. Select only the query in dbConnect.
SELECT PartNumber, LengthMM, WidthMM, ThicknessMM, HoleDiameterMM, HolePitchMM, StockQty
FROM MountingPlates
ORDER BY PartNumber;
