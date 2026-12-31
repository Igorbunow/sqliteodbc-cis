-- LabVIEW Database Connectivity Toolkit verification pending on Windows.
SELECT Seq, RecordedUTC, Microvolts FROM Reading
WHERE Channel = 'CH1' AND Quality = 'OK' ORDER BY Seq;
