# Inspect a measurement log without instruments

[Catalog](../README.md) · [Prepare a DSN](../SETUP.md) · [LabVIEW](../applications/labview/README.md)

Use a local synthetic file only. [measurements.sql](measurements.sql)
models two channels. UTC timestamps use ISO text. A monotonically
increasing sequence orders all channels. Integer microvolts preserve the
stored unit. A missing reading has SQL NULL and a separate quality flag.

1. Run `python3 examples/create.py measurements` or
   `py -3 examples\create.py measurements`. Alternatively load the SQL
   file into a new database with a SQLite shell. Register **DemoMeter**
   read-only using the printed path. On 98 adapt the [DSN-free C route](../LEGACY.md)
   to a separate local copy and the query below.
2. Use [Python with pyodbc](../languages/python/README.md) and run
   `python3 examples/industrial/read.py` or `py -3 examples\industrial\read.py`
   in the prepared environment. [read.py](read.py) binds channel and
   sequence. For a query tool the equivalent is

~~~sql
SELECT Seq, Microvolts, Quality FROM Reading
WHERE Channel = 'CH1' AND Seq > 0 ORDER BY Seq;
~~~

3. Expect sequence 1 at 2.4998 V, 2 missing and 4 at 2.5002 V.
   Sequence 3 belongs to CH2. Keep the last processed sequence per channel
   when paging. Run [summary.sql](summary.sql) in the query tool.
   CH1 has 3 rows, 2 valid and a mean of 2.5 V. CH2 has one valid
   reading at 3.3 V. `AVG` ignores NULL. Filling the gap with zero would
   corrupt the mean.
4. For a controlled write example use the [in-memory transaction](../languages/python/transaction.py).
   For consistent published copies see [snapshot instructions](../../cis-fork/tools/snapshot/README.md).
   These examples have no acquisition loop or timing guarantees.

**Verification pending** on Windows, macOS and in LabVIEW. This exercise
requires no physical device or real measurement data.
