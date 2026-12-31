# Ignition Designer and a local history endpoint

[SCADA examples](../README.md) · [Console script](meter_history.py)

Ignition uses [JDBC database connections](https://docs.inductiveautomation.com/docs/8.3/getting-started/modules-overview/core-modules/jdbc-drivers).
In this exercise Python reads SQLite through the CIS ODBC driver.
Ignition consumes the resulting JSON with
[system.net.httpClient](https://docs.inductiveautomation.com/docs/8.1/appendix/scripting-functions/system-net/system-net-httpClient).
No JDBC driver installation or Gateway database connection is needed.

**Verification pending** in the actual Designer and Gateway. The same
conversion function ran under Jython 2.7 and CPython against a real local
HTTP response. The vendor HTTP wrapper still needs a Designer check.

## One-shot console check

1. Prepare the [eight sample rows](../README.md#start-with-the-reference-display)
   and [start the HTTP snapshot](../README.md#serve-a-local-snapshot)
   on the same test machine as the Designer. Alternatively use the
   [Node-RED flow](../../node-red/README.md) after publishing the batch.
   Run only one of these servers at a time. Verify that the browser
   shows eight rows at `http://127.0.0.1:18881/meter/history`.
2. Open a disposable project in Designer. In **Tools → Script Console**
   paste the entire [script](meter_history.py) and execute once.
   It creates an HTTP client, checks status 200 and processes the batch.
   If the console exposes `system` outside its globals dictionary, call
   the function explicitly in the same console.

~~~python
for line in read_history(system.net.httpClient(timeout=3000)):
    print(line)
~~~

3. Expect these results. The timestamps are source UTC, and CH2 must
   reflect the missing sample even though its preceding value was valid.

~~~text
CH1 #6 2025-01-01T00:00:05Z 0.000000 V OK
CH2 #8 2025-01-01T00:00:07Z No reading MISSING
~~~

4. Stop the local server and repeat. A connection error or the flow's
   HTTP 503 must prevent a fresh reading. Restart or republish before
   retrying. If you see earlier console output, distinguish it by the
   most recent execution. Close the console when done.

Use a single reusable client for repeated calls. The example makes one
blocking request and belongs in the test console. Do not schedule it on
a UI event loop. In Gateway scope, `127.0.0.1` means the Gateway host.
Keep the server local and run the test on one host. A successful fetch
returns a snapshot of historical data, with no freshness guarantee.
