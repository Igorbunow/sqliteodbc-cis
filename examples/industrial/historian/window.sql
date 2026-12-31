-- Bind start UTC inclusive, end UTC exclusive. Native Windows and macOS pending.
SELECT Seq, RecordedUTC, Channel, Microvolts, Quality
FROM Reading
WHERE RecordedUTC >= ? AND RecordedUTC < ?
ORDER BY RecordedUTC, Seq
