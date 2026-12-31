# Serve the latest ODBC batch with Node-RED

[DemoMeter](../README.md) · [Broker setup](../mqtt/README.md) · [Grafana](../grafana/README.md)

The [flow](flows.json) uses core nodes. MQTT In receives the batch on
`cis/demo/history` and a function validates it in memory. HTTP In
serves that batch at `GET /meter/history`. Python handles ODBC, so
Node-RED needs no driver, SQLite node, database path or credentials.

## Run a separate local profile

Use the same isolated test host for the broker, Node-RED and Grafana.
Start [Mosquitto](../mqtt/README.md#start-the-broker) and install Paho
as described there. Obtain Node.js 22 with npm or a compatible newer
runtime for [Node-RED 4](https://nodered.org/docs/getting-started/local.html).
The installation step needs access to npm or an approved local mirror.
The exercise itself works with only loopback available.

In another terminal at the repository root create a new temporary
directory, install the runtime there and copy both profile files.
Leave this terminal running. On Linux and macOS use

~~~sh
lab=$(mktemp -d)
echo "$lab"
npm install --prefix "$lab" --no-audit --no-fund --ignore-scripts node-red@4
mkdir "$lab/profile"
cp examples/industrial/node-red/flows.json examples/industrial/node-red/settings.js "$lab/profile/"
node "$lab/node_modules/node-red/red.js" --userDir "$lab/profile" --settings "$lab/profile/settings.js"
~~~

On current Windows use PowerShell

~~~powershell
$lab = Join-Path $env:TEMP ("meter-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path "$lab\profile" -Force
npm.cmd install --prefix "$lab" --no-audit --no-fund --ignore-scripts node-red@4
Copy-Item examples\industrial\node-red\flows.json,examples\industrial\node-red\settings.js "$lab\profile"
node "$lab\node_modules\node-red\red.js" --userDir "$lab\profile" --settings "$lab\profile\settings.js"
~~~

Check that the log names the copied [settings file](settings.js) and
the copied `flows.json`. Wait for the MQTT connection and broker
subscription to `cis/demo/history`. This profile binds to `127.0.0.1:18881`
and disables the editor and admin API. An empty root page is expected.
See [Node-RED settings](https://nodered.org/docs/user-guide/runtime/settings-file).

For a visual inspection instead, use a **separate disposable local editor**
with no conflicting routes or running demo profile. Choose **Menu → Import →
select a file to import**, select `flows.json` and inspect both branches.
Review the broker, HTTP port, host and route before deploying. Importing
the flow alone leaves the editor's existing runtime settings in effect.
This alternative editor workflow still needs verification.

## Publish and verify

1. Before publishing, open [the history endpoint](http://127.0.0.1:18881/meter/history).
   Expect HTTP 503 with `Waiting for a valid DemoMeter history`.
2. In the collector terminal use the result of [First run](../README.md#first-run).
   Run the relevant command below or the [combined exercise](../README.md#connect-the-stages).
3. Refresh the endpoint. Expect HTTP 200 and eight records. Record 6
   has `"Microvolts":0` and record 8 has `"Microvolts":null`. The
   response contains the original UTC stamps and sequence numbers.

Linux or macOS

~~~sh
"$py" examples/industrial/meter.py --driver "$driver" report meter-run/meter.db meter-publish --node-red --grafana
curl -i http://127.0.0.1:18881/meter/history
~~~

Current Windows PowerShell

~~~powershell
examples\.venv\Scripts\python.exe examples\industrial\meter.py report meter-run\meter.db meter-publish --node-red --grafana
$rows = Invoke-RestMethod http://127.0.0.1:18881/meter/history
$rows.Count
$rows | Format-Table
~~~

The function checks [all five fields](../README.md#adapt-the-input).
An invalid publication clears the cache and returns the endpoint to
503. The next valid batch replaces the entire result. A restart loses
the batch. A broker disconnect can leave an older snapshot visible
indefinitely. Always check the source timestamps and values. For a 503
after publication, check the subscription, then rerun `report` with a
new destination. The archive stays on the collector.

Use `meter-publish/node-red.json` with the
[refreshing dashboard](../grafana/README.md#refresh-from-node-red).
Stop Node-RED with Ctrl+C before discarding the printed temporary folder.

**Verified** on Debian with both driver managers. **Verification pending**
on native Windows and macOS. Use the [file transfer](../legacy/README.md)
route for older Windows.
