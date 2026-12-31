-- Count the sample key, not the synthetic NULL row of the left join.
-- Native Windows, macOS and vendor MES verification pending.
SELECT p.WorkOrder, p.Lot, p.Product, p.StartUTC, p.EndUTC,
       p.Planned, p.Good, p.Rejected,
       COUNT(r.Seq) AS Samples, COUNT(r.Microvolts) AS ValidSamples
FROM ProductionLot p LEFT JOIN Sample r
  ON r.RecordedUTC >= p.StartUTC AND r.RecordedUTC < p.EndUTC
GROUP BY p.WorkOrder, p.Lot, p.Product, p.StartUTC, p.EndUTC,
         p.Planned, p.Good, p.Rejected
ORDER BY p.StartUTC
