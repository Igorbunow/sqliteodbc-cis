-- Native verification pending on Windows and macOS.
SELECT Channel, COUNT(*) AS Samples, COUNT(Microvolts) AS ValidCount,
       AVG(Microvolts) / 1000000.0 AS MeanVolts
FROM Reading GROUP BY Channel ORDER BY Channel;
