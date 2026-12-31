-- Synthetic DC input. LabVIEW and native Windows/macOS verification pending.
CREATE TABLE Reading (
    Seq INTEGER NOT NULL PRIMARY KEY,
    RecordedUTC VARCHAR(20) NOT NULL,
    Channel VARCHAR(16) NOT NULL,
    Microvolts INTEGER,
    Quality VARCHAR(12) NOT NULL,
    CHECK ((Quality = 'OK' AND Microvolts IS NOT NULL) OR
           (Quality = 'MISSING' AND Microvolts IS NULL))
);
-- Fixture rows
INSERT INTO Reading VALUES
    (1, '2025-01-01T00:00:00Z', 'CH1', 2499800, 'OK'),
    (2, '2025-01-01T00:00:01Z', 'CH1', NULL, 'MISSING'),
    (3, '2025-01-01T00:00:02Z', 'CH2', 3300000, 'OK'),
    (4, '2025-01-01T00:00:03Z', 'CH1', 2500200, 'OK');
SELECT Seq, Channel, Microvolts, Quality FROM Reading ORDER BY Seq;
