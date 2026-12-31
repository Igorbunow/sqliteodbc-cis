# Read simulated Modbus TCP input registers

[DemoMeter](../README.md) · [Add MQTT](../mqtt/README.md) · [Complete exercise](../README.md#connect-the-stages)

This exercise shows where register decoding ends and ODBC begins.
[loopback.py](loopback.py) turns a validated [CSV batch](../samples.csv)
into a read-only bank, starts a Python server on `127.0.0.1:15020`,
reads it back with a separate client and stops the server. The collector
compares every field before creating the database. No PLC, serial port,
external address or permanent service is involved.

## Run one batch

Complete the [first run](../README.md#first-run) in the repository root.
Keep the same virtual environment and, on Unix, the `py` and `driver`
variables. Only this option needs the
[PyModbus simulator](https://pymodbus.readthedocs.io/en/stable/source/simulator/datamodel.html).

Linux or macOS

~~~sh
"$py" -m pip install "pymodbus>=3.17,<4"
"$py" examples/industrial/meter.py --driver "$driver" collect meter-modbus --modbus
~~~

Current Windows, one line at a time

~~~bat
examples\.venv\Scripts\python.exe -m pip install "pymodbus>=3.17,<4"
examples\.venv\Scripts\python.exe examples\industrial\meter.py collect meter-modbus --modbus
~~~

Expect `Modbus TCP verified 8 samples` followed by `PASS 8 samples, 2 missing`.
Compare `meter-modbus/readings.csv` with the input. If the address is in
use, stop only your own previous simulation or use a fresh isolated test
environment. Keep the listener private. The simulator owns this port only
during the replay.

## Register map

This is a **teaching layout** defined by this repository. The client
uses unit 1, function 04 (read input registers), ten 16-bit words per
request, most significant byte and word first. Offsets start at zero.
The start address for row number `n`, counting from one, is `10 × (n − 1)`.
Use the row position even when sequence numbers skip.

| Word offsets | Meaning | Representation |
| --- | --- | --- |
| 0–1 | Seq | Unsigned 32-bit field, limited to 1 through 2147483647 |
| 2–5 | RecordedUTC | Signed 64-bit seconds since 1970-01-01 00:00:00 UTC |
| 6 | Channel | 1 or 2 |
| 7 | Valid | 1 for OK, 0 for MISSING |
| 8–9 | Microvolts | Signed 32-bit two's complement, zero placeholder when missing |

For row 6 the last three registers at addresses 57–59 are `1, 0, 0`.
For row 8 the registers at 77–79 are `0, 0, 0`. Check validity before
converting microvolts to volts. Row 6 becomes 0 V, row 8 becomes SQL NULL.
The bank is immutable for the run. Poll timing, torn updates and device
specific layouts are outside this exercise.

Use `--modbus` or [`--opcua`](../opc/README.md) for the source. Either
can precede `--mqtt`. Each replay writes one new batch locally.

**Verified** on Debian with both unixODBC managers and Windows Python
x64 in Wine. **Verification pending** on native Windows and macOS.
Use a [closed copy](../legacy/README.md) on Windows 98, 2000 or XP.
