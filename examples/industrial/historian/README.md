# Historian exercise · a shift across midnight

[Industrial examples](../README.md) · [Rotation and restore](../archive/ROTATION.md) · [MES](../mes/README.md) · [Report](../reports/README.md)

Read the source through the CIS driver, close one SQLite file per UTC
day and acquisition, then query across files. Join those readings to
four production lots and open a printable report. This is a small
software historian for training. It uses no equipment, Windows service,
broker or vendor historian API.

![Offline report for the night shift showing the four lots and the gap](../../../docs/images/industrial/shift.png)

## 1. Run the complete example

Start in the repository root. Follow [First run](../README.md#first-run)
for Python 3.11+, pyodbc and a matching driver. Use a private local
directory. The only inputs are [night.csv](night.csv) and the default
[lots.csv](../mes/lots.csv). The example uses one simulated production
line. The dates deliberately cross a year boundary.

| Name | Contents |
| --- | --- |
| `night-run` | New closed DemoMeter batch with 14 rows, plus CSV and the original offline panel |
| `history-store` | Dedicated archive. The first publication creates this directory |
| `RUN-A` | Stable ID of this acquisition. Keep it unchanged when retrying |
| `night-report` | New report directory. Use another name when rerunning the report |

### Linux and macOS

In the same terminal keep `py` and `driver` from the first run. The
driver variable points to the actual extracted `.so` or `.dylib`.
No DSN is necessary.

~~~sh
meter=examples/industrial/meter.py
history=examples/industrial/historian/history.py
"$py" "$meter" --driver "$driver" collect night-run --input examples/industrial/historian/night.csv
"$py" "$history" --driver "$driver" rotate history-store RUN-A night-run/meter.db
"$py" "$history" --driver "$driver" verify history-store
"$py" "$history" --driver "$driver" report history-store night-report
~~~

For the packaged Linux manager prefix each Python command with
`"$(dirname "$driver")/cis-odbc"`. Use separate fresh directories when
comparing the two managers. On macOS use the [Homebrew unixODBC route](../../SETUP.md#macos).

### Current Windows

Install the regular driver matching your Python bitness. In PowerShell
use the default registered driver and run one line at a time.

~~~powershell
$py = ".\examples\.venv\Scripts\python.exe"
$meter = "examples\industrial\meter.py"
$history = "examples\industrial\historian\history.py"
& $py $meter collect night-run --input examples\industrial\historian\night.csv
& $py $history rotate history-store RUN-A night-run\meter.db
& $py $history verify history-store
& $py $history report history-store night-report
~~~

For CMD replace `& $py $history` with
`examples\.venv\Scripts\python.exe examples\industrial\historian\history.py`
and use the same convention for `meter.py`. For older Windows use the
[closed file route](../archive/ROTATION.md#older-windows).

### Check the result

Expect 14 samples with two missing, `Published RUN-A`, a 64-character
head digest, then `PASS 1 runs, 2 segments, 14 samples` and
`PASS 4 lots, 12 samples`. Save the **Head** value independently when
publishing. [Verification with a saved receipt](../archive/ROTATION.md#verify-and-restore)
can detect a missing last publication.

Open `night-report/index.html` locally in a browser. No server is required.
The shift starts at 22:00 UTC and ends at 06:00 UTC. Sequence 1 precedes
the shift and 14 is exactly at its exclusive end. Both stay in the archive.
The report includes 10 good readings and two missing readings. Production
yield uses separate piece counts. See [how to read the report](../reports/README.md).

## 2. Query across days

Use fixed-width UTC seconds with the trailing `Z`. The start is included,
the end excluded. Parameters are bound in [window.sql](window.sql).
On Linux or macOS run

~~~sh
"$py" "$history" --driver "$driver" query history-store 2024-12-31T23:59:59Z 2025-01-01T00:00:01Z
"$py" "$history" --driver "$driver" query history-store 2024-12-31T22:00:00Z 2025-01-01T06:00:00Z --hourly
~~~

On Windows PowerShell run

~~~powershell
& $py $history query history-store 2024-12-31T23:59:59Z 2025-01-01T00:00:01Z
& $py $history query history-store 2024-12-31T22:00:00Z 2025-01-01T06:00:00Z --hourly
~~~

The first query returns sequences 5, 6 and 7. Both midnight observations
survive. The sort order is source UTC, run ID and sequence. Use the
pair `(RunID, Seq)` for identity. Source timestamps alone are ambiguous.
Raw results go to standard output as CSV.

The second query returns 16 rows, two channels per UTC hour.
The [rollup](series.py) includes partially selected hours and uses only
points inside the requested window. It never interpolates. The hourly
mean is an arithmetic sample mean. Each valid sample has equal weight.

| Hour starting UTC | Channel | Samples | Valid | Missing | Mean voltage |
| --- | --- | ---: | ---: | ---: | --- |
| 23:00 | CH1 | 1 | 0 | 1 | Blank, explicit missing event |
| 00:00 | CH1 | 2 | 2 | 0 | 1.250100 V, includes a true zero |
| 05:00 | CH1 | 0 | 0 | 0 | Blank, no recorded event |

## 3. Archive another acquisition

Use a completed [collector](../collector/README.md) run after `sync`
and zero pending rows, or use another closed DemoMeter batch.
Run `rotate history-store RUN-B meter-queue/meter.db` with the same
command prefix. Choose a unique run ID for a new acquisition even if
its sequence starts at 1. Do not publish an evolving queue as a closed
batch. A second input may contain dates already archived. See the
[storage layout](../archive/ROTATION.md) before copying any files.

**Verification.** Debian with both managers and Windows Python x64
under Wine exercised the workflow. Native Windows, macOS, vendor
historians, OPC HDA and unattended production deployment remain pending.
See [test commands and results](../../../cis-fork/tests/README.md#historian-mes-and-reports).
