# Industrial data examples

[Catalog](../README.md) · [OPC](opc/README.md) · [SCADA and HMI](scada/README.md) · [Archives](archive/README.md) · [Older Windows](legacy/README.md)

Start with two simulated voltage channels. Collect a short batch, inspect
the latest value and its quality, then reopen a verified copy. All examples
use synthetic data and local files. They perform no device discovery, control
or continuous acquisition. The ODBC driver handles SQL. An optional Python
adapter handles OPC UA.

![Offline panel showing a valid zero on CH1, a missing reading on CH2 and the eight source samples](../../docs/images/industrial/meter.png)

| I want to… | Start here | What has run |
| --- | --- | --- |
| Collect a batch through ODBC | [First run](#first-run), [meter.py](meter.py), [samples.csv](samples.csv) | Debian with both managers, Windows x64 Python in Wine |
| Send the same readings over OPC UA | [Local server and client](opc/README.md) | Debian with both managers |
| Use an existing OPC DA gateway | [Kepware and a local DA client](opc/README.md#classic-opc-da) | Verification pending |
| Inspect quality or try an HMI | [Offline panel, WinCC and InTouch](scada/README.md) | Firefox on Debian. Vendor runtimes pending |
| Page through history, export or verify a snapshot | [Archive recipes](archive/README.md) | Debian, snapshot and readback also in Wine |
| Use a native or legacy compiler | [C89 reader](legacy/README.md) | GCC, Clang and MinGW-w64 with Wine |
| Use LabVIEW or the original exercise | [Four-row fixture](#four-row-fixture) | SQL and Python on Debian. LabVIEW pending |

**Verification pending** on native Windows, including 98/2000/XP, and
macOS. [Recorded results and test commands](../../cis-fork/tests/README.md#industrial-examples)
distinguish actual applications, Wine and compilation.

## First run

Use a trusted driver matching the **client process**, Python 3.11 or
later and a new local working directory for data. Commands start at the
repository root. Use a fresh environment or your existing sample environment.
No DSN is needed for collection. No compiler is needed with a compatible
pyodbc wheel. For Windows 98/2000/XP, do this part on a modern computer and
transfer the [closed test database](legacy/README.md).

### Linux and macOS

Follow [Linux packages and driver selection](../SETUP.md#linux) or
[macOS with Homebrew unixODBC](../SETUP.md#macos). On Debian or Ubuntu
include `python3-venv`. On Fedora use `python3` and `python3-pip`.
Use a UTF-8 locale and a matching Python architecture. Set `driver`
to the **actual absolute** extracted `.so` or `.dylib` path.
Use a fresh output folder name each time.

~~~sh
python3 -m venv examples/.venv
py="$PWD/examples/.venv/bin/python"
"$py" -m pip install pyodbc
driver="/absolute/path/to/your/driver.so"
"$py" examples/industrial/meter.py --driver "$driver" collect meter-run
~~~

For macOS substitute the absolute `.dylib` filename. A pyodbc build
from source needs [development headers](../languages/python/README.md).
For a second run with the **packaged Linux manager**, keep the extracted
files together and start a new process.

~~~sh
"$(dirname "$driver")/cis-odbc" "$py" examples/industrial/meter.py --driver "$driver" collect meter-bundled
~~~

### Current Windows

Install the [regular driver](../SETUP.md#windows) for your Python bitness.
Leave the default registered name `SQLite3 ODBC Driver (CIS fork)`.
In PowerShell or CMD run one line at a time.

~~~bat
py -3 -m venv examples\.venv
examples\.venv\Scripts\python.exe -m pip install pyodbc
examples\.venv\Scripts\python.exe examples\industrial\meter.py collect meter-run
~~~

### Check the batch

Expect `PASS 8 samples, 2 missing` and the output directory. Open
`meter-run/panel.html` in a modern browser. It runs offline. Compare
`readings.csv` with the [input](samples.csv). The new SQLite database
is `meter-run/meter.db`. The application creates a fresh folder, opens
only its new file for writing, binds five parameters per insert, commits
once, closes and reopens through read-only ODBC. A failed insert rolls back
the batch. Failures after commit can leave a complete database without
the exports. Inspect it using [report](archive/README.md) with a fresh
output folder. Existing folders are never reused.

| Channel | Sequence numbers | Valid samples | Latest | Mean of valid values |
| --- | --- | ---: | --- | ---: |
| CH1 | 1, 2, 4, 6 | 3 | 0 V, OK | 1.666667 V |
| CH2 | 3, 5, 7, 8 | 3 | No reading, MISSING | 3.300000 V |

For an independent SQL check, open just the sample database in a SQLite
editor and execute [summary.sql](summary.sql). For a client that requires
a DSN, [register DemoMeter](../SETUP.md#2-choose-one-platform)
with the absolute `meter.db` path, `ReadOnly=1` and `NoCreat=1`. On Unix
use `dsn=DemoMeter` in the private profile. If the name already exists,
use a separate profile or a test account. Keep existing DSNs intact.

### Adapt the input

Copy the CSV and keep its header. Use `collect another-run --input my.csv`
after the same interpreter, script and driver options. Use only local,
trusted sample files and plain paths without connection delimiters.
The example accepts 1–128 rows. This limit keeps the entire batch and
HTML history small. It applies to this example only.

| Field | Contract |
| --- | --- |
| `Seq` | Unique, strictly increasing positive signed 32-bit sequence across both channels. Gaps are allowed |
| `RecordedUTC` | Source time in UTC, exactly `YYYY-MM-DDTHH:MM:SSZ`. Equal times are allowed |
| `Channel` | `CH1` or `CH2` |
| `Microvolts` | Signed 32-bit integer. Divide by 1,000,000 for volts. An empty CSV field becomes SQL NULL |
| `Quality` | `OK` requires a value, including zero. `MISSING` requires an empty value |

The program validates the whole batch before opening the output. Use
a separate schema for other units, status codes or subsecond requirements.
For example, preserve a raw quality code alongside its displayed label.
This bounded, ordered replay does not measure throughput, timing jitter,
delivery guarantees or recovery from power loss.

## Four-row fixture

The original [measurements.sql](measurements.sql) contains the schema
and **only the first four** readings. Use this smaller fixture for
[LabVIEW](../applications/labview/README.md) and [read.py](read.py).
It also works without the collector.

1. Run `python3 examples/create.py measurements` or
   `py -3 examples\create.py measurements`. Without Python load the SQL
   into a new database. Register **DemoMeter** read-only in a separate
   [test profile](../SETUP.md#2-choose-one-platform) for this file.
2. With [pyodbc](../languages/python/README.md) run
   `python3 examples/industrial/read.py` or
   `py -3 examples\industrial\read.py` using the interpreter with pyodbc.
   The reader binds a channel and a sequence. The equivalent query is

~~~sql
SELECT Seq, Microvolts, Quality FROM Reading
WHERE Channel = 'CH1' AND Seq > 0 ORDER BY Seq;
~~~

3. Expect 1 at 2.4998 V, 2 missing and 4 at 2.5002 V. Sequence 3
   belongs to CH2. [summary.sql](summary.sql) returns CH1 with 3 rows,
   2 valid and mean 2.5 V, and CH2 with one valid reading at 3.3 V.
   The additional zero in the eight-row exercise changes the CH1 mean.

## Cleanup

Close the clients. Keep any snapshots still used by readers. Remove
only your disposable outputs, virtual environment if dedicated, and
[test registration](../SETUP.md#3-check-and-clean-up). Never point the
examples at live equipment, production projects or a working archive.
