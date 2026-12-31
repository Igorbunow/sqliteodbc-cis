# Plot DemoMeter history in Grafana

[DemoMeter](../README.md) · [Node-RED](../node-red/README.md) · [Test record](../../../cis-fork/tests/README.md#industrial-examples)

Start with the saved example. It already contains the eight rows read
back through ODBC. To test refresh, use the second dashboard with a
local Node-RED flow. Both show source time in UTC and a table in arrival
order. Neither opens the SQLite file from Grafana.

![Grafana showing two voltage series, a gap on CH1, a valid zero and eight rows supplied by Node-RED](../../../docs/images/industrial/grafana-history.png)

| File | Data source | Other running programs |
| --- | --- | --- |
| [dashboard.json](dashboard.json) | Embedded frames via [TestData](https://grafana.com/docs/grafana/latest/datasources/testdata/) | None beyond Grafana and a browser |
| [node-red.json](node-red.json) | Infinity fetching the latest ODBC batch over HTTP every 10 seconds | Mosquitto and Node-RED for updates |

## Open the saved example

1. Use a single-user test environment. Extract a trusted
   [Grafana OSS distribution](https://grafana.com/grafana/download)
   for the local OS and architecture. Use the directory containing
   `bin/grafana` (or `bin\grafana.exe`), `public` and `conf/defaults.ini`.
   An extracted Linux package may have this under `usr/share/grafana`.
   No service installation, system configuration, extra data server or
   plugin download is needed for this dashboard.
2. From the repository root run [run.py](run.py) with Python 3.11+
   and the real Grafana home. The launcher itself uses only the standard
   library. On Linux or macOS use

~~~sh
gf="/absolute/path/to/grafana"
python3 examples/industrial/grafana/run.py --home "$gf" examples/industrial/grafana/dashboard.json
~~~

On current Windows use PowerShell

~~~powershell
$gf = "C:\Lab\grafana"
py -3 examples\industrial\grafana\run.py --home "$gf" examples\industrial\grafana\dashboard.json
~~~

3. Wait for Grafana to start, then open the URL printed by the launcher.
   Expect two voltage plots and eight rows. CH1 has a gap at 00:00:01
   and a point at 0 V at 00:00:05. The last CH2 reading says **No reading**.
   The table preserves both quality codes. The selected range covers
   **1 January 2025 in UTC**. A relative range such as the last hour
   can hide these historical points.
4. Stop the foreground program with Ctrl+C before switching dashboards.
   The launcher creates a fresh temporary profile, provisions only the
   chosen source and dashboard, and discards the profile on normal exit.
   It ignores inherited `GF_` settings and enables anonymous Viewer
   access on `127.0.0.1:13000`. Other local users could view sample data.
   Keep this instance private. Use only trusted dashboards and plugins.

### Export another batch

From the [first run](../README.md#first-run) use `report` to reopen a
closed sample database through read-only ODBC. Linux or macOS

~~~sh
"$py" examples/industrial/meter.py --driver "$driver" report meter-run/meter.db meter-view --grafana
python3 examples/industrial/grafana/run.py --home "$gf" meter-view/dashboard.json
~~~

Current Windows PowerShell

~~~powershell
examples\.venv\Scripts\python.exe examples\industrial\meter.py report meter-run\meter.db meter-view --grafana
py -3 examples\industrial\grafana\run.py --home "$gf" meter-view\dashboard.json
~~~

You can also add `--grafana` to `collect`. The [exporter](dashboard.py)
embeds actual measurements, including nulls, in the dashboard file.
Treat it like the underlying CSV. Re-export to see database changes.
For a browser-only view without Grafana use `panel.html`.

## Refresh from Node-RED

1. Follow the [combined exercise](../README.md#connect-the-stages)
   through the HTTP check. Confirm the endpoint returns eight objects.
2. Obtain the signed [Infinity plugin](https://grafana.com/grafana/plugins/yesoreyeram-infinity-datasource/)
   for the **Grafana server's** OS and architecture. Unpack it separately,
   preserving executable permissions. Choose the directory containing
   `plugin.json` and `MANIFEST.txt`. The launcher copies it into the
   temporary profile. Keep Grafana's signature verification enabled.
3. Use the same `gf` variable as above. On Linux or macOS run

~~~sh
plugin="/absolute/path/to/yesoreyeram-infinity-datasource"
python3 examples/industrial/grafana/run.py --home "$gf" --infinity "$plugin" meter-chain/node-red.json
~~~

On current Windows PowerShell run

~~~powershell
$plugin = "C:\Lab\yesoreyeram-infinity-datasource"
py -3 examples\industrial\grafana\run.py --home "$gf" --infinity "$plugin" meter-chain\node-red.json
~~~

4. Open the printed URL. With the panel open, make a copy of
   [samples.csv](../samples.csv) named `changed.csv` at the repository
   root. In row 6 change `CH1,0,OK` to `CH1,1250000,OK`. Keep the dates
   and header. Publish again to a **new** output folder.

~~~sh
"$py" examples/industrial/meter.py --driver "$driver" collect meter-next --input changed.csv --node-red
~~~

~~~bat
examples\.venv\Scripts\python.exe examples\industrial\meter.py collect meter-next --input changed.csv --node-red
~~~

5. At the next refresh, row 6 and the last CH1 point should show 1.25 V.
   The first database and its offline dashboard still contain zero.
   The time picker and channels come from the exported batch. For different
   dates or channels regenerate both JSON files with `--node-red --grafana`
   and reopen the new dashboard. Each panel queries independently. During a
   publication, allow a further refresh for all panels to agree.

## How the panels connect

[Offline provisioning](testdata.yaml) assigns UID `cis-meter` to the
built-in TestData source. [HTTP provisioning](infinity.yaml) assigns
`cis-meter-http` to Infinity and allows the local Node-RED origin.
The [backend queries](https://grafana.com/docs/plugins/yesoreyeram-infinity-datasource/latest/query/)
read `http://127.0.0.1:18881/meter/history` from the server process.
Keep everything on the same host and network namespace. The queries
convert integer microvolts to volts, preserve nulls and order each
channel by source time and sequence. Use the table to distinguish
coincident points. For an empty chart check the UTC range first.
For an HTTP error check Node-RED before restarting Grafana.

**Verified** on Debian in Firefox for both dashboards, including a
second publication. **Verification pending** on native Windows and
macOS. For Windows 98/2000/XP transfer a [closed sample copy](../legacy/README.md)
and run the exporter and dashboard on a modern host.
