# MES exercise · trace a measurement to a production lot

[Run the example](../historian/README.md) · [Schedule](lots.csv) · [Trace SQL](trace.sql) · [Lot totals](totals.sql) · [Report](../reports/README.md)

The MES side supplies the work order, lot, product, UTC interval and
piece counts. The historian supplies the observations. [production.py](production.py)
writes those records into separate tables in a new `shift.db`, then
reopens it read-only through ODBC. This training adapter exchanges CSV
and SQL. A vendor MES, production order service and real line are outside
this test.

## Map the production records

Use the header in [lots.csv](lots.csv) unchanged. Copy the file before
editing and save as UTF-8 CSV. Each row represents one completed or
scheduled lot on **one line**. Use an independent schedule for each line.

| Columns | Rule |
| --- | --- |
| `WorkOrder`, `Lot`, `Product` | Start with an ASCII letter. Up to 32 letters, digits, underscores or hyphens. A work order can span lots. Each lot must be unique |
| `StartUTC`, `EndUTC` | Whole seconds in `YYYY-MM-DDTHH:MM:SSZ`. Sort by start. Start must precede end. Intervals may touch or leave gaps, but cannot overlap |
| `Planned` | Positive integer up to 2147483647 |
| `Good`, `Rejected` | Nonnegative signed 32-bit counts of units, not voltages or sample counts |

The first start and last end define the shift. Use the supplied schedule
first. For a second report with a modified schedule run one of the following
commands after [initial setup](../historian/README.md#1-run-the-complete-example).

~~~sh
"$py" "$history" --driver "$driver" report history-store revised-report --lots my-lots.csv
~~~

~~~powershell
& $py $history report history-store revised-report --lots my-lots.csv
~~~

## Follow the join

Both [trace.sql](trace.sql) and [totals.sql](totals.sql) can run
independently against `night-report/shift.db`. Use the [SQLite CLI](../../SETUP.md)
or any read-only query tool. For example, open the closed report database
and run these SQL statements.

~~~sql
SELECT WorkOrder, SUM(Good) AS GoodUnits, SUM(Rejected) AS Rejects
FROM ProductionLot GROUP BY WorkOrder ORDER BY WorkOrder;

SELECT s.RunID, s.Seq, s.RecordedUTC, s.Quality, p.Lot
FROM Sample s LEFT JOIN ProductionLot p
  ON s.RecordedUTC >= p.StartUTC AND s.RecordedUTC < p.EndUTC
WHERE s.Quality='MISSING' OR p.Lot IS NULL
ORDER BY s.RecordedUTC, s.RunID, s.Seq;
~~~

Expect WO-4821 to have 206 good units and 9 rejects. The second query
returns sequences 4 and 9 with missing measurements and sequence 10 with
no assigned lot. The half-open intervals put both midnight samples in
L-102. Keeping samples on the left preserves the observation at 02:10
between orders. Keeping lots on the left in the totals query preserves
L-104 even though it has no samples. Count `r.Seq` to exclude the NULL
placeholder introduced by that join.

A missing observation says nothing about whether a manufactured unit
passed inspection. Production counts and measurement quality stay
separate throughout. Traceability is by source time on a simulated line.
It does not establish the identity of a particular physical unit.

**Verified** with local ODBC and independent SQLite reads. Native Windows,
macOS, vendor MES imports, work order writes and physical line integration
remain unverified. The sample never updates a production system.
