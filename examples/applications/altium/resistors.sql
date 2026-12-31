-- Verification pending for the new generator on native Windows. Manual mapping tested.
CREATE TABLE Resistors (
    PartNumber      VARCHAR(32) NOT NULL PRIMARY KEY,
    PartValue       VARCHAR(32) NOT NULL,
    Description     VARCHAR(80),
    [Library Ref]   VARCHAR(32),
    [Footprint Ref] VARCHAR(32)
);
INSERT INTO Resistors VALUES
    ('R-010', '10k', 'Precision 10k', 'DEMO_R', 'DEMO_0603'),
    ('R-047', '47k', 'Standard 47k', 'DEMO_R', 'DEMO_0805');
SELECT PartNumber, PartValue, Description FROM Resistors ORDER BY PartNumber;
