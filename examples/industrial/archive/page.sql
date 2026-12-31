-- ODBC parameters are channel, last processed sequence. Verification pending on native Windows and macOS.
SELECT Seq, RecordedUTC, Channel, Microvolts, Quality
FROM Reading
WHERE Channel = ? AND Seq > ?
ORDER BY Seq
LIMIT 2;
