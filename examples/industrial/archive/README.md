# Read and publish a measurement archive

[Industrial examples](../README.md) · [Snapshot reference](../../../cis-fork/tools/snapshot/README.md) · [Legacy readers](../legacy/README.md)

**Tested on Debian** using both unixODBC managers. Windows x64 through
Wine covered creation, verification and readback. **Verification pending**
on native Windows and macOS. The example is a small, append-ordered
history table and a verified copy. OPC HDA, retention services and
automatic failover are outside this exercise.

For more than one closed acquisition start with the [night shift](../historian/README.md)
and follow [daily rotation and recovery](ROTATION.md). A snapshot captures
a consistent source database. Rotation extracts the five measurement fields
from a completed acquisition and preserves independent daily segments.

## 1. Query the eight readings

[Create meter-run](../README.md#first-run). Inspect `meter-run/meter.db`
through a read-only `DemoMeter` DSN, or use a local SQLite editor for an
independent comparison. The supplied queries assume the eight-row batch.

| Question | Query | Expected result |
| --- | --- | --- |
| What did the last poll produce? | [latest.sql](../scada/latest.sql) | CH1 #6 OK at zero, CH2 #8 MISSING |
| What happened in a three-second interval? | [window.sql](window.sql) | Sequences 2, 3 and 4 |
| How many readings were valid? | [summary.sql](../summary.sql) | Three of four per channel |
| What comes after a processed sequence? | [page.sql](page.sql) | CH1 after 0 gives 1 and 2, after 2 gives 4 and 6 |

The interval includes the start and excludes the end. Fixed-width UTC
strings in this format sort chronologically. Keep `Seq` as the progress
marker. Source timestamps may coincide. Missing channel sequence numbers
can belong to the other channel. A known gap in this exercise has its own
row with `Quality='MISSING'`.

For [pyodbc](../../languages/python/README.md) bind both parameters
in order. Run from the repository root with the read-only DSN configured.

~~~python
from contextlib import closing
from pathlib import Path
import pyodbc

sql = Path("examples/industrial/archive/page.sql").read_text(encoding="utf-8")
with closing(pyodbc.connect("DSN=DemoMeter;", autocommit=True)) as db:
    with closing(db.cursor()) as cur:
        for channel in ("CH1", "CH2"):
            after = 0
            while True:
                page = cur.execute(sql, channel, after).fetchall()
                if not page:
                    break
                for row in page:
                    print(channel, row[0], row[3], row[4])
                after = page[-1][0]
~~~

Expect 1, 2, 4, 6 and then 3, 5, 7, 8. Use a separate checkpoint per
channel and per archive identity. Advance only after processing the
entire page. On restart, handle a repeated sequence without duplicating
an already delivered result. This example starts at zero every time.

## 2. Create a consistent copy

Use a fresh `images` directory on a local disk. The package's
`cis-snapshot` utility copies a whole SQLite database, including
any private tables. Use the synthetic file only. On Linux use the path
below. On Windows select **SQLite CLI and cis-snapshot** in the installer
and substitute the full path to `cis-snapshot.exe` if needed. The macOS
example can read copies created on another host.

~~~sh
snap="$(dirname "$driver")/cis-snapshot"
mkdir images
"$snap" create images batch main=meter-run/meter.db
"$snap" verify images batch
"$snap" publish images batch
"$snap" current images
~~~

In Windows CMD or PowerShell with the utility on PATH use

~~~bat
mkdir images
cis-snapshot.exe create images batch main=meter-run\meter.db
cis-snapshot.exe verify images batch
cis-snapshot.exe publish images batch
cis-snapshot.exe current images
~~~

Expect the current directory to end in `images/set-batch` (backslashes
on Windows). Resolve it once and keep that version for the entire reading
session. The alias `main` becomes `db-main.db`. Read-only clients do not
follow a changed pointer automatically. For another publication choose
a fresh version name. Keep referenced sets. See [publication and rollback](../../../cis-fork/tools/snapshot/README.md).

## 3. Read back and compare

On Linux or macOS with the original terminal variables run

~~~sh
"$py" examples/industrial/meter.py --driver "$driver" report images/set-batch/db-main.db meter-copy
cmp meter-run/readings.csv meter-copy/readings.csv
"$py" examples/industrial/meter.py --driver "$driver" collect meter-replay --input meter-copy/readings.csv
cmp meter-copy/readings.csv meter-replay/readings.csv
~~~

On modern Windows run

~~~bat
examples\.venv\Scripts\python.exe examples\industrial\meter.py report images\set-batch\db-main.db meter-copy
fc.exe /b meter-run\readings.csv meter-copy\readings.csv
examples\.venv\Scripts\python.exe examples\industrial\meter.py collect meter-replay --input meter-copy\readings.csv
fc.exe /b meter-copy\readings.csv meter-replay\readings.csv
~~~

Expect identical CSV files and two missing samples. The report reads
the existing database and writes CSV and HTML into a new folder.
Reimport creates a separate database. Compare the logical rows, since
database page layouts can differ. A CSV carries no schema, constraints
or backup manifest. For an offline legacy guest use the verified
`db-main.db` from a closed sample set. Never copy a live main database
without its pending journal state or delete sidecar files to force a copy.
