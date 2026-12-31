-- Half-open UTC interval. Native Windows and macOS verification pending.
SELECT Seq, RecordedUTC, Channel, Microvolts, Quality
FROM Reading
WHERE RecordedUTC >= '2025-01-01T00:00:01Z'
  AND RecordedUTC <  '2025-01-01T00:00:04Z'
ORDER BY Seq;
