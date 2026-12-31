-- Single line, no overlapping lots. Native Windows, macOS and vendor MES pending.
SELECT r.RunID, r.Seq, r.RecordedUTC, r.Channel, r.Microvolts, r.Quality,
       p.WorkOrder, p.Lot, p.Product
FROM Sample r LEFT JOIN ProductionLot p
  ON r.RecordedUTC >= p.StartUTC AND r.RecordedUTC < p.EndUTC
ORDER BY r.RecordedUTC, r.RunID, r.Seq
