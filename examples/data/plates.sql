-- Fictional parts, dimensions in mm. Native Windows and macOS verification pending.
CREATE TABLE MountingPlates (
    PartNumber VARCHAR(24) NOT NULL PRIMARY KEY,
    Manufacturer VARCHAR(40) NOT NULL,
    Description VARCHAR(64) NOT NULL,
    LengthMM INTEGER NOT NULL,
    WidthMM INTEGER NOT NULL,
    ThicknessMM INTEGER NOT NULL,
    HoleDiameterMM INTEGER NOT NULL,
    HolePitchMM INTEGER NOT NULL,
    StockQty INTEGER NOT NULL CHECK (StockQty >= 0),
    CHECK (ThicknessMM > 0 AND HoleDiameterMM > 0 AND HolePitchMM > HoleDiameterMM),
    CHECK (HolePitchMM + HoleDiameterMM < LengthMM AND HoleDiameterMM < WidthMM)
);
INSERT INTO MountingPlates VALUES
    ('MP-060', 'CIS Demo', 'Short plate', 60, 24, 4, 6, 40, 12),
    ('MP-090', 'CIS Demo', 'Long plate',  90, 32, 6, 8, 64,  5);
SELECT PartNumber, LengthMM, WidthMM, ThicknessMM FROM MountingPlates ORDER BY PartNumber;
