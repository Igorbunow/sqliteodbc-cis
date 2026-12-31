-- Verification pending for the new generator on native Windows. Manual mapping tested.
CREATE TABLE TMPPRTS (
    TMPPRTNO VARCHAR(64), RELPRTNO VARCHAR(64),
    USERNAME VARCHAR(64), CREATETIME VARCHAR(64)
);
CREATE TABLE Component (
    PartNumber    VARCHAR(64) NOT NULL PRIMARY KEY,
    PartType      VARCHAR(64),
    SchematicPart VARCHAR(64),
    PCBFootprint  VARCHAR(64),
    Value         VARCHAR(64) NOT NULL,
    Description   VARCHAR(64),
    Note          VARCHAR(64)
);
INSERT INTO Component VALUES
    ('R-010', 'Resistor', 'R', 'RES_0603', '10k', 'Precision 10k', 'Demo'),
    ('R-047', 'Resistor', 'R', 'RES_0805', '47k', 'Standard 47k', 'Demo');
SELECT PartNumber, Value, Description FROM Component ORDER BY PartNumber;
