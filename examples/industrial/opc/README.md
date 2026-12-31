# OPC UA replay and classic OPC DA

[Industrial examples](../README.md) · [Python adapter](loopback.py) · [Display the readings](../scada/README.md)

**Tested on Debian** with both unixODBC managers. **Verification pending**
for native Windows, macOS, OPC DA, Kepware and third-party servers.
No service, physical meter, PLC or remote endpoint is used.

## Local OPC UA test

Complete the [first run](../README.md#first-run). The optional
[asyncua library](https://github.com/FreeOpcUa/opcua-asyncio) supplies
both ends of the protocol. Install it only in the example environment.
In the same terminal on Linux or macOS run

~~~sh
"$py" -m pip install "asyncua>=3,<4"
"$py" examples/industrial/meter.py --driver "$driver" collect meter-ua --opcua
~~~

On current Windows run

~~~bat
examples\.venv\Scripts\python.exe -m pip install "asyncua>=3,<4"
examples\.venv\Scripts\python.exe examples\industrial\meter.py collect meter-ua --opcua
fc.exe /b meter-run\readings.csv meter-ua\readings.csv
~~~

On Unix compare the files with
`cmp meter-run/readings.csv meter-ua/readings.csv`. Expect `OPC UA loopback
verified 8 samples`, then the normal success message and identical files.
The server exists only during the replay. The URL is fixed at
`opc.tcp://127.0.0.1:48490/cis-meter/`. The exercise uses anonymous,
unencrypted access on a private test machine. Keep it local, do not forward
the port, and use the CSV route on a shared host. If the port is busy,
wait for the other test to end or run without `--opcua`.

### What crosses the connection

1. The server creates two signed Int32 variables, `CH1` and `CH2`, in
   `urn:cis:example:meter`. It assigns one simulated update at a time.
2. A separate client session resolves the namespace and reads a DataValue
   over TCP. Channel selection and sequence order come from the fixture.
   The measurement, status and source time come from the UA response.
   The client requests the complete response even when the status is bad.
3. [SourceTimestamp](https://reference.opcfoundation.org/specs/OPC-10000-4/7.11.3)
   must agree with the original UTC instant. An exact Good code maps to
   `OK`, including zero. BadNoData maps to SQL NULL and `MISSING`.
   Other statuses, including Uncertain, stop this exercise.
   See the [DataValue definition](https://reference.opcfoundation.org/specs/OPC-10000-4/7.11).
4. The server and client close. Only after the received batch matches the
   input does [meter.py](../meter.py) open a new file through ODBC.

This is a synchronized read after each simulated change. Subscriptions,
event queues, reconnection, security policies for real networks and
historical services require separate validation. The table holds a reduced
quality label. Retain raw status, source identity, timestamp precision and
sequence provenance when designing a real archive.

## Classic OPC DA

[OPC Classic](https://opcfoundation.org/about/opc-technologies/opc-classic/)
uses Windows COM/DCOM. DA transfers process values, timestamps and quality.
HDA is a separate history interface. The SQLite driver exposes an ODBC table.
An OPC client needs a gateway that can read the table, or a separate collector
that already speaks the required OPC protocol.

### Read the demo through a local gateway

Use an offline VM with a compatible installed gateway and local DA test
client. The following recipe targets the **Kepware ODBC Client** driver.
Use a blank training project with no device channels. Verify support in
the installed edition and its OS requirements. No DCOM changes are needed
for the database exercise.

1. [Create the eight-row file](../README.md#first-run). Close the writer.
   On the test PC register `DemoMeter` for the gateway process architecture
   with `ReadOnly=1` and `NoCreat=1`. For a service, the operator's User
   DSN may be invisible. Use an administrator-provisioned test System DSN
   and grant the service account read access only to the training file.
   See [Kepware DSN setup](https://www.ptc.com/~/media/kepware-store/en/manuals/odbc-client-manual#page=9).
2. Create an **ODBC Client** channel and select that DSN. Add a device
   using the [Query access method](https://support.ptc.com/help/kepware/drivers/en/kepware/drivers/ODBCCLIENT/data-source-access-methods.html).
   For one result row start with this query. Leave any write or update
   statements empty.

~~~sql
SELECT Seq, RecordedUTC, Microvolts, Quality FROM Reading
WHERE Channel = 'CH1' AND Seq = 6
~~~

3. Validate the query, expose the result columns as read-only test tags
   where supported, and inspect them with a local test client. Expect
   `6`, `2025-01-01T00:00:05Z`, `0` and `OK`. For the missing sample
   repeat with `Channel = 'CH2' AND Seq = 8`. Expect `MISSING`. If the
   gateway converts NULL to zero, display the quality field separately.
   For a fixed-table exercise choose [Fixed Table](https://support.ptc.com/help/kepware/drivers/en/kepware/drivers/ODBCCLIENT/tables.html)
   at device creation and select `Reading`.
4. Compare the explicit `RecordedUTC` and `Quality` columns with the
   client's own tag timestamps and communication status. A successful
   database poll can still return an old or missing measurement.
   Close the client and discard the test project and dedicated DSN.

For an existing **DA logger** going the other way, begin with two local
simulator tags and its offline CSV export. Map the source units and time
zone explicitly. Preserve the original DA quality word separately. Adapt
a copy to the [input contract](../README.md#adapt-the-input) only after
deciding how each quality maps. Do not treat every nonzero status as good.
Use `--input` on a modern host and compare the timestamps and counts.
On [98/2000/XP](../legacy/README.md) start with file transfer and C89.
