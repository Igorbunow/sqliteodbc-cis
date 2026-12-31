-- One latest sample per channel, including a missing value. Vendor runtime verification pending.
SELECT r.Channel, r.Seq, r.RecordedUTC, r.Microvolts, r.Quality
FROM Reading r
WHERE r.Seq = (SELECT MAX(s.Seq) FROM Reading s WHERE s.Channel = r.Channel)
ORDER BY r.Channel;
