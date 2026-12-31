-- Verification pending for the new generator on native Windows. Manual mapping tested.
ALTER TABLE Component ADD COLUMN PSpiceModel VARCHAR(64);
ALTER TABLE Component ADD COLUMN Datasheet VARCHAR(64);
UPDATE Component SET PSpiceModel = 'DEMO_R10K' WHERE PartNumber = 'R-010';
UPDATE Component SET PSpiceModel = 'DEMO_R47K' WHERE PartNumber = 'R-047';
UPDATE Component SET Datasheet = 'C:\CISDemo\demo.txt';
SELECT PartNumber, PSpiceModel, Datasheet FROM Component ORDER BY PartNumber;
