# Collect a batch while the archive is unavailable

[DemoMeter](../README.md) · [Source format](../README.md#adapt-the-input) · [Tests](../../../cis-fork/tests/README.md#collector-and-scada)

[worker.py](worker.py) runs in a terminal. It accepts complete synthetic
CSV files, keeps a durable queue on local disk and delivers to SQLite through
ODBC. Leave `watch` running for unattended import or use `add` and `sync`
separately to see each step. The original [one-shot collector](../meter.py)
remains useful when only a single file is needed.

**Scope.** One private local directory, one worker, one stream and at most
128 distinct measurements per run. No hardware, service installation,
network share or scheduled task is needed. This example addresses a missing
or locked **destination** and a process restart. A source must still provide
complete samples. It cannot recover a measurement that never reached the
input or guarantee survival of a disk failure.

## 1. Create an empty run

Complete [First run](../README.md#first-run) at the repository root for
the driver, Python 3.11+ and pyodbc. Keep the same `py` and `driver` on
Linux or macOS. Choose a fresh local folder, different from `meter-run`.
Do not point the worker at an existing database. No DSN is needed.

Linux or macOS

~~~sh
worker=examples/industrial/collector/worker.py
"$py" "$worker" --driver "$driver" init meter-queue
"$py" "$worker" --driver "$driver" status meter-queue
~~~

Current Windows PowerShell

~~~powershell
$py = ".\examples\.venv\Scripts\python.exe"
$worker = "examples\industrial\collector\worker.py"
& $py $worker init meter-queue
& $py $worker status meter-queue
~~~

Expect `Total 0, pending 0`. The following files belong together.

| Path | Owner and purpose |
| --- | --- |
| `inbox/` | The producer deposits complete, uniquely named `.csv` files here |
| `queue.db` | Python sqlite3 stores all accepted samples and delivery receipts. Keep this local |
| `meter.db` | The driver creates and updates the public `Reading` table through ODBC |

Each database has its own role marker and the same run identifier.
An ordinary `meter-run/meter.db` from the one-shot example lacks that marker.
If initialization fails, resolve the reported error and choose a fresh
folder. Keep any previous run intact.

## 2. Watch for files

In the same terminal start one foreground worker. Use the command for
your platform.

~~~sh
"$py" "$worker" --driver "$driver" watch meter-queue
~~~

~~~powershell
& $py $worker watch meter-queue
~~~

In a **second terminal** at the repository root stage a file in the
same folder, then rename it once closed. Only final names ending in
`.csv` are eligible. Keep each file immutable and use each name once.
Do not overwrite earlier inputs.

~~~sh
cp examples/industrial/samples.csv meter-queue/inbox/01.part
mv meter-queue/inbox/01.part meter-queue/inbox/01.csv
~~~

~~~powershell
Copy-Item examples\industrial\samples.csv meter-queue\inbox\01.part
Rename-Item meter-queue\inbox\01.part 01.csv
~~~

Expect `Queued 8 from 01.csv` and `Inserted 8, replayed 0`. Stop the
worker with Ctrl+C. This stops polling and keeps the run. Restarting
`watch` reads the existing files again. Unchanged rows produce `Queued 0`.
Stop it again before moving files or running the manual exercises.

## 3. Verify and display

Use `sync` to compare the **whole** archive with the queue, including
rows already acknowledged. `status` alone reads local receipts.

~~~sh
"$py" "$worker" --driver "$driver" sync meter-queue
"$py" examples/industrial/meter.py --driver "$driver" report meter-queue/meter.db meter-summary --grafana
~~~

~~~powershell
& $py $worker sync meter-queue
& $py examples\industrial\meter.py report meter-queue\meter.db meter-summary --grafana
~~~

Expect `Total 8, pending 0` and `PASS 8 samples, 2 missing`. Open
`meter-summary/panel.html` or the [saved dashboard](../grafana/README.md).
For the five [SCADA exercises](../scada/README.md) substitute the closed
`meter-queue/meter.db` for `meter-run/meter.db`. Use only the public
archive for display. Never bind the queue as an HMI data source.

For a longer history [rotate a completed run](../archive/ROTATION.md#ingest-a-closed-run).
Use a distinct run ID for each completed acquisition. After publication
start a fresh collector directory before accepting more rows.

## 4. Reproduce an outage

Use a **new** run. Keep all handles closed during the two renames.
Only move the empty training archive created below. The archive is
deliberately absent when the first delivery is attempted.

Linux or macOS, first terminal

~~~sh
"$py" "$worker" --driver "$driver" init meter-retry
mv meter-retry/meter.db meter-retry/offline.db
"$py" "$worker" add meter-retry
"$py" "$worker" --driver "$driver" watch meter-retry
~~~

Current Windows PowerShell, first terminal

~~~powershell
& $py $worker init meter-retry
Rename-Item meter-retry\meter.db offline.db
& $py $worker add meter-retry
& $py $worker watch meter-retry
~~~

Expect eight pending rows and a retry notice. In the second terminal
restore the **same file** with the appropriate command.

~~~sh
mv meter-retry/offline.db meter-retry/meter.db
~~~

~~~powershell
Rename-Item meter-retry\offline.db meter.db
~~~

After the next retry expect `Inserted 8, replayed 0`. Stop the worker.
Run `status meter-retry`. Repeat `add meter-retry` and `sync meter-retry`
with the same interpreter and driver options. Expect zero new rows.
`add` queues the bundled CSV by default. Use `--input other.csv` for
another batch, optionally `--modbus` to pass it through the
[local simulator](../modbus/README.md) before queuing. Stop any other
simulator on port 15020 first. Simulation failure leaves that input
unqueued. Rerun `add` when the simulator is available.

## Delivery and recovery rules

1. The queue validates the [five fields](../README.md#adapt-the-input)
   and commits one input file at a time. `Seq` is unique across **both**
   channels within this run. Repeating all fields is harmless. Changing
   any field under the same number aborts the input transaction.
   Source times may coincide. The highest sequence wins for each channel.
2. Delivery holds a local queue transaction during a short ODBC attempt.
   It checks the destination identity, compares existing rows, inserts
   only unseen sequences and reads the result back in the same transaction.
   It commits the archive **before** marking rows delivered. A process
   exit in between leaves pending rows. The next pass recognizes identical
   committed rows and records their receipts without inserting them again.
   Two databases have separate commits. This is replay with duplicate
   detection, without a distributed transaction.
3. `watch` polls every second while healthy. If the archive is missing
   or reports a busy or locked database, it waits 1, 2, 4 and then at most
   8 seconds between attempts. The driver lock wait is 250 ms. New complete
   files can enter the queue on subsequent passes during the outage.
   The worker never creates a replacement archive on retry.
4. An unknown file, lost acknowledged row, conflicting value, invalid CSV,
   unexpected driver error or capacity violation calls for inspection.
   Preserve the queue, archive and inputs. Check the first reported file
   or sequence. Restore the matching files, move any rejected input aside
   and run `sync` before resuming. Avoid edits to queued data and receipts.
   Stop a lock holder only after its owner has saved and closed their work.
5. A run retains all receipts, with a maximum of 128 source files per
   watcher session and 128 unique rows overall. Before starting a new
   stream or resetting sequence numbers, stop the worker, verify zero
   pending, keep the run and initialize a different directory.

**Verification.** Tested on Debian with both unixODBC managers and Windows
Python x64 in Wine. Native Windows, macOS, storage power loss, real
instruments and production service deployment remain unverified.
For Windows 98/2000/XP put the collector on a modern computer, transfer
a [consistent copy](../archive/README.md#2-create-a-consistent-copy)
of the public archive and use the [C89 reader](../legacy/README.md).
