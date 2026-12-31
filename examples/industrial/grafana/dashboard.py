"""Generate offline and Node-RED dashboards. Native Windows and macOS verification pending."""
from datetime import datetime, timedelta, timezone
import json

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
SOURCE = {"type": "grafana-testdata-datasource", "uid": "cis-meter"}


def timestamp(row):
    return (datetime.fromisoformat(row[1]) - EPOCH) // timedelta(milliseconds=1)


def volts(row):
    return None if row[3] is None else row[3] / 1_000_000


def panel(index, title, kind, grid, fields, defaults):
    x, y, w, h = grid
    frame = {"name": title, "fields": [{"name": name, "type": dtype, "values": values}
                                      for name, dtype, values in fields]}
    return {
        "id": index, "type": kind, "title": title, "datasource": SOURCE,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [{"refId": "A", "datasource": SOURCE, "scenarioId": "raw_frame",
                     "rawFrameContent": json.dumps([frame], separators=(",", ":"))}],
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": ({"legend": {"showLegend": False}, "tooltip": {"mode": "single"}}
                    if kind == "timeseries" else {"showHeader": True, "cellHeight": "sm"}),
    }


def use_node_red(dashboard, channels):
    """Replace embedded frames with read-only queries against the local Node-RED batch."""
    source = {"type": "yesoreyeram-infinity-datasource", "uid": "cis-meter-http"}
    dashboard.update(title="DemoMeter · Node-RED history", uid="cis-demo-node-red", refresh="10s",
                     description="Latest local batch. Verification pending on native Windows and macOS.")
    for item in dashboard["panels"]:
        series = item["type"] == "timeseries"
        channel = channels[item["id"] - 1] if series else None
        fields = ([("RecordedUTC", "Time", "timestamp"), ("Volts", channel, "number")] if series else
                  [("Seq", "Seq", "number"), ("RecordedUTC", "Source UTC", "string"),
                   ("Channel", "Channel", "string"), ("Volts", "Volts", "number"),
                   ("Quality", "Quality", "string")])
        select = f'select(.Channel == "{channel}") | ' if series else ""
        convert = ".Volts = (if .Microvolts == null then null else .Microvolts / 1000000 end)"
        sort = " | sort_by(.RecordedUTC, .Seq)" if series else ""
        item["datasource"] = source
        item["targets"] = [{
            "refId": "A", "datasource": source, "type": "json", "source": "url",
            "format": "timeseries" if series else "table", "parser": "jq-backend",
            "url": "http://127.0.0.1:18881/meter/history", "url_options": {"method": "GET"},
            "root_selector": f"[.[] | {select}{convert}]{sort}",
            "columns": [{"selector": key, "text": label, "type": dtype}
                        for key, label, dtype in fields],
        }]


def build(rows, *, node_red=False):
    """Render time in UTC and retain every sequence, including coincident samples."""
    panels = []
    channels = sorted({row[2] for row in rows})
    width = 24 // len(channels)
    for i, channel in enumerate(channels):
        series = sorted((r for r in rows if r[2] == channel), key=timestamp)
        fields = [("Time", "time", [timestamp(r) for r in series]),
                  (channel, "number", [volts(r) for r in series])]
        defaults = {"unit": "volt", "decimals": 6,
                    "color": {"mode": "fixed", "fixedColor": "blue" if channel == "CH1" else "orange"},
                    "custom": {"drawStyle": "line", "lineWidth": 2, "showPoints": "always",
                               "pointSize": 8, "spanNulls": False}}
        panels.append(panel(i + 1, channel + " · Voltage", "timeseries",
                            (i * width, 0, width, 9), fields, defaults))
    columns = [("Seq", "number", [r[0] for r in rows]), ("Source UTC", "string", [r[1] for r in rows]),
               ("Channel", "string", [r[2] for r in rows]), ("Volts", "number", list(map(volts, rows))),
               ("Quality", "string", [r[4] for r in rows])]
    table = panel(3, "Sample history · arrival order", "table", (0, 9, 24, 12), columns, {})
    table["fieldConfig"]["overrides"] = [
        {"matcher": {"id": "byName", "options": "Volts"},
         "properties": [{"id": "decimals", "value": 6}, {"id": "noValue", "value": "No reading"}]}]
    panels.append(table)
    start = min(row[1] for row in rows)
    stop = max(row[1] for row in rows)
    if start != "0001-01-01T00:00:00Z":
        start = (datetime.fromisoformat(start) - timedelta(seconds=1)).isoformat()
    if stop != "9999-12-31T23:59:59Z":
        stop = (datetime.fromisoformat(stop) + timedelta(seconds=1)).isoformat()
    dashboard = {
        "title": "DemoMeter · ODBC history", "uid": "cis-demo-history",
        "description": "Offline snapshot. Verification pending on native Windows and macOS.",
        "schemaVersion": 39, "timezone": "utc", "refresh": "",
        "time": {"from": start, "to": stop}, "panels": panels,
    }
    if node_red:
        use_node_red(dashboard, channels)
    return dashboard


def write_dashboard(rows, path, *, node_red=False):
    dashboard = build(rows, node_red=node_red)
    with path.open("x", encoding="utf-8") as out:
        json.dump(dashboard, out, ensure_ascii=False, indent=2)
        out.write("\n")
