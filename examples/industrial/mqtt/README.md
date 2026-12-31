# Relay readings and publish history with MQTT

[DemoMeter](../README.md) · [Node-RED](../node-red/README.md) · [Complete exercise](../README.md#connect-the-stages)

Use an isolated, single-user test computer. The supplied
[broker configuration](mosquitto.conf) listens only on `127.0.0.1:18884`.
It permits anonymous local clients, disables persistence and limits each
packet to 65,536 bytes. Other local processes could read or replace the
training messages. Use synthetic data only. Keep this broker separate
from existing services and industrial networks.

## Start the broker

1. Complete [First run](../README.md#first-run). Obtain the
   [Eclipse Mosquitto 2 broker](https://mosquitto.org/download/).
   On Debian, Ubuntu or Fedora the broker package is `mosquitto`. On
   macOS the Homebrew formula is `mosquitto`. On Windows use the
   publisher's Windows build. Package managers may enable a service.
   Prefer a disposable environment or extracted binaries with their
   dependencies. The exercise runs a separate foreground process.
2. Open a terminal in the repository root. Use the actual path to
   `mosquitto` if it is outside PATH. Under Windows, for example, use
   `& "C:\Program Files\mosquitto\mosquitto.exe"` in PowerShell or the
   quoted path without `&` in CMD. Keep the following arguments.

~~~sh
mosquitto -v -c examples/industrial/mqtt/mosquitto.conf
~~~

3. Check the listener port in the log. If it fails, resolve the conflict
   in your disposable environment before sending any data. Leave the
   process running. See the [listener options](https://mosquitto.org/man/mosquitto-conf-5.html)
   for the broker settings.

## Test the relay

In a second terminal use the Python environment from the first run.
The [Paho client](https://eclipse.dev/paho/clients/python/docs/) is
required for either MQTT option. The two options can run independently.

Linux or macOS

~~~sh
"$py" -m pip install "paho-mqtt>=2,<3"
"$py" examples/industrial/meter.py --driver "$driver" collect meter-mqtt --mqtt
~~~

Current Windows

~~~bat
examples\.venv\Scripts\python.exe -m pip install "paho-mqtt>=2,<3"
examples\.venv\Scripts\python.exe examples\industrial\meter.py collect meter-mqtt --mqtt
~~~

Expect `MQTT verified 8 samples` and `PASS 8 samples, 2 missing`.
The read-only comparison is the same as for the file-only run.

| Option | When | Payload and destination |
| --- | --- | --- |
| `collect … --mqtt` | Before opening the database | One JSON object per row on `cis/demo/samples/<random run id>` |
| `collect … --node-red` or `report … --node-red` | After ODBC readback and file export | One JSON array with the whole result on `cis/demo/history` |

[bridge.py](bridge.py) uses a subscriber and a publisher for the relay.
It waits for a QoS 1 subscription before sending, checks acknowledgements
and compares each received object with its expected row. It skips identical
repeats within a bounded retry loop and rejects conflicting values or
unexpected order. Each wait has a timeout. This is a finite exercise,
without durable queues or a guarantee across restarts.

History uses a separate topic and a single publisher. Both paths send
with QoS 1 and retention off. A broker acknowledgement confirms receipt
at the broker. Start [Node-RED](../node-red/README.md) **before** publishing
history and verify the HTTP response separately. A late subscriber needs
another publication. Reuse `report` to send a saved batch without writing
it again. To finish, stop dependent programs, then use Ctrl+C in the
broker terminal.

**Verified** with Mosquitto on Debian and the collector on Debian and in
Wine. **Verification pending** for native Windows and macOS. Keep
[legacy machines](../legacy/README.md) offline.
