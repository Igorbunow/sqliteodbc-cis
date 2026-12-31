-- KiCad native verification pending on Windows and macOS.
CREATE TABLE Parts (
    PartNumber VARCHAR(32) NOT NULL PRIMARY KEY,
    Label VARCHAR(32) NOT NULL,
    SymbolRef VARCHAR(64) NOT NULL,
    PackageRef VARCHAR(96) NOT NULL,
    Description VARCHAR(96)
);
INSERT INTO Parts VALUES
    ('R-010', '10k', 'Device:R', 'Resistor_SMD:R_0603_1608Metric', 'Demo 10k resistor'),
    ('R-047', '47k', 'Device:R', 'Resistor_SMD:R_0805_2012Metric', 'Demo 47k resistor');
SELECT PartNumber, Label FROM Parts ORDER BY PartNumber;
