"""UTC statistics for the ODBC history example. Native Windows and macOS pending."""
from datetime import datetime, timedelta

SUMMARY = ("Channel", "Samples", "Valid", "Missing", "MinV", "MeanV", "MaxV")
HOURLY = ("HourUTC", *SUMMARY)


def channel_summary(trace):
    for channel in ("CH1", "CH2"):
        samples = [row for row in trace if row[3] == channel]
        valid = [row[4] for row in samples if row[4] is not None]
        stats = (min(valid), sum(valid) / len(valid), max(valid)) if valid else (None,) * 3
        yield (channel, len(samples), len(valid), len(samples) - len(valid),
               *["" if v is None else f"{v / 1000000:.6f}" for v in stats])


def hourly(rows, start, end):
    """Include empty UTC hours, without inventing a voltage or a missing observation."""
    groups = {}
    for row in rows:
        groups.setdefault(row[2][:13], []).append(row)
    hour = datetime.fromisoformat(start).replace(minute=0, second=0)
    stop = datetime.fromisoformat(end)
    while hour < stop:
        stamp = hour.replace(tzinfo=None).isoformat() + "Z"
        for values in channel_summary(groups.get(stamp[:13], [])):
            yield (stamp, *values)
        if stop - hour <= timedelta(hours=1):
            break
        hour += timedelta(hours=1)
