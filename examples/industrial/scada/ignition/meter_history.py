# Ignition Script Console, Jython 2.7. Vendor runtime verification pending.
# The HTTP response is a snapshot. A successful request does not prove freshness.
import json


def latest(text):
    rows = json.loads(text)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 128:
        raise ValueError("Expected a DemoMeter batch")
    result = {}
    previous = 0
    for row in rows:
        seq = row["Seq"]
        channel = row["Channel"]
        value = row["Microvolts"]
        quality = row["Quality"]
        if channel not in ("CH1", "CH2") or type(seq) is not int or not previous < seq <= 2147483647:
            raise ValueError("Invalid channel or sequence")
        previous = seq
        if quality == "MISSING" and value is None:
            display = "No reading"
        elif quality == "OK" and type(value) is int and -2147483648 <= value <= 2147483647:
            display = "%.6f V" % (value / 1000000.0)
        else:
            raise ValueError("Invalid quality or voltage")
        result[channel] = "%s #%d %s %s %s" % (channel, seq, row["RecordedUTC"], display, quality)
    return [result[name] for name in sorted(result)]


def read_history(client):
    response = client.get("http://127.0.0.1:18881/meter/history", timeout=3000)
    if response.getStatusCode() != 200:
        raise ValueError("History unavailable (HTTP %d)" % response.getStatusCode())
    return latest(response.getText())


# Run once in the Designer. For repeated calls keep a single client in a project library.
if "system" in globals():
    for line in read_history(system.net.httpClient(timeout=3000)):
        print(line)
