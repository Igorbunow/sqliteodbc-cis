# Check an HMI display against the archive

[Industrial examples](../README.md) · [Latest query](latest.sql) · [VBScript](ReadMeter.vbs) · [Archive queries](../archive/README.md)

**Tested** with the offline HTML panel on Debian. **Verification pending**
in native Windows Script Host, WinCC, InTouch and other vendor runtimes.
The Wine ADO limitation below is reproducible. These exercises display
synthetic readings only. No output tags, PLC connection, control logic
or production SCADA project is required.

## Start with the reference display

[Create the eight-row batch](../README.md#first-run). Open
`meter-run/panel.html`. The file is a fixed view created from an ODBC
readback. It contains no scripts or remote resources. Rerun `report`
in a new directory to refresh it from an existing sample database.
To plot the history, use the [Grafana dashboards](../grafana/README.md)
for a saved view or [Node-RED](../node-red/README.md) for a refreshing view.

![CH1 has a valid zero. CH2 is missing despite an earlier valid voltage](../../../docs/images/industrial/meter.png)

Each card shows the highest sequence for that channel, its source time
and the quality of up to eight recent samples in arrival order. The table
contains the full batch. Use the [last-value query](latest.sql) as a
reference in any ODBC query tool. Register `DemoMeter` for the eight-row
`meter.db` with [read-only settings](../../SETUP.md#2-choose-one-platform).

| Channel | Seq | UTC | Integer µV | Display |
| --- | ---: | --- | ---: | --- |
| CH1 | 6 | 00:00:05 | 0 | 0.000000 V, OK |
| CH2 | 8 | 00:00:07 | NULL | No reading, MISSING |

Filtering for `OK` before choosing the latest row would show CH2's
previous 3.299500 V. A dashboard should distinguish a last known value,
a missing value and a database error. The two timestamps above belong
to the simulated source. The time of the ODBC query is a different event.

## Windows Script Host and WinCC

Use a disposable Windows training PC or VM. Match the bitness of
the host, ODBC driver and Microsoft OLE DB Provider for ODBC Drivers
(`MSDASQL`). The [script](ReadMeter.vbs) uses late-bound ADO. If your
system has no VBScript engine, use the [C reader](../legacy/README.md).
Keep local script policy intact.

1. Open CMD at the repository root. If WSH is available, try
   `cscript.exe //nologo examples\industrial\scada\ReadMeter.vbs`.
   On x64 Windows use `%SystemRoot%\SysWOW64\cscript.exe` for the x86
   test and `%SystemRoot%\System32\cscript.exe` from x64 CMD for x64.
2. Require both lines below. Check the output even if the exit code is zero.

~~~text
CH1 #6 2025-01-01T00:00:05Z 0 uV OK
CH2 #8 2025-01-01T00:00:07Z No reading MISSING
~~~

3. In **WinCC Runtime Professional** on a PC with VBS and ADO support,
   use a blank training project. Copy only `Function ReadMeter()`
   through `End Function` into a VB function named `ReadMeter`.
   If the editor supplies its own function declaration, copy the body.
   Keep the WSH wrapper and `Option Explicit` line out of the function.
4. In a test button's VBS click action use
   `HMIRuntime.Trace ReadMeter() & vbCrLf`. Press the button once in
   the simulated runtime. Check the script diagnostics or ApDiag as
   described in [Siemens Trace documentation](https://docs.tia.siemens.cloud/r/en-us/v21/vbs-object-model-panels-comfort-panels-rt-advanced-rt-professional/methods-panels-comfort-panels-rt-advanced-rt-professional/methods-s-z-panels-comfort-panels-rt-advanced-rt-professional/trace-panels-comfort-panels-rt-advanced-rt-professional).
   Compare timestamps, units and quality. Avoid cyclic database calls
   on the UI thread. This VBS example targets a PC runtime. Check a
   different scripting interface separately for Unified or a panel.
5. Close the runtime and discard the training project. A service account
   may have a different DSN or directory permissions. Check its access
   in the test environment before changing any application code.

**Wine limitation.** With Wine 11, `Provider=MSDASQL;Data Source=DemoMeter;`
opened in both architectures. The provider could describe the columns,
but the recordset failed on the first `EOF` check with error 445.
`DSN=DemoMeter` in place of `Data Source=DemoMeter` failed at open.
Compare the [native ODBC viewer in Wine](../legacy/README.md#wine-on-linux)
before investigating the data. See [test evidence](../../../cis-fork/tests/README.md#industrial-examples).

## AVEVA InTouch SQL Access

Use a blank local application with SQL Access Manager and a matching
ODBC data source. [InTouch's retrieval guide](https://docs.aveva.com/bundle/intouch-hmi-2023r2sp2/page/315138.html)
documents that SQL NULL can become zero in an analog tag. Always
transfer the quality column too.

1. Create a bind list named `MeterDemo`. Bind `Seq` and `Microvolts` to
   **memory integer** tags. Bind `RecordedUTC`, `Channel` and `Quality`
   to **memory message** tags. Use these exact column names. Add a
   memory integer for the connection ID and one for the result code.
2. Use the local version's SQL function wizard to create a one-shot
   button action. Call `SQLConnect` with the test DSN. Use `SQLSelect`
   with table `Reading`, bind list `MeterDemo`, filter `Seq = 6` and
   order `Seq`. Supply the condition without the `WHERE` keyword.
3. Check the return code after each call, require `SQLNumRows` to
   indicate one row and fetch it with `SQLFirst`. Show the value in
   volts only for `Quality = "OK"`. On a failed read display an error
   and disregard previous memory tag values.
4. Release the results with `SQLEnd` and close the connection with
   `SQLDisconnect`, including on failure when the resource exists.
   Repeat with `Seq = 8`. Both numeric tags may read zero. Only #6
   should display zero volts. #8 should display a missing reading.
   Remove the scratch application and the dedicated DSN after testing.

For another HMI with an ODBC query component, start with [latest.sql](latest.sql).
Use a single read-only refresh, check each returned field and compare
the two rows above. For LabVIEW follow the [smaller fixture and VI steps](../../applications/labview/README.md).
