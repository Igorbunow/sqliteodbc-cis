"""Offline HTML and CSV for synthetic production records. Native Windows/macOS pending."""
import csv
from datetime import datetime
from html import escape
from pathlib import Path

from historian import series
from mes.production import LOT, TRACE

HERE = Path(__file__).resolve().parent


def percentage(good, rejected):
    return f"{100 * good / (good + rejected):.2f}" if good + rejected else ""


def text(value):
    return escape(str(value)) if value not in ("", None) else "—"


def table(title, headings, records):
    head = "".join(f'<th scope="col">{text(h)}</th>' for h in headings)
    body = "".join("<tr>" + "".join(f"<td>{text(v)}</td>" for v in record) + "</tr>"
                   for record in records)
    return (f"<section><h2>{title}</h2><div class=scroll><table><thead><tr>{head}</tr></thead>"
            f"<tbody>{body}</tbody></table></div></section>")


def timeline(lots):
    """Draw proportional UTC intervals. Do not assign idle time to a neighboring lot."""
    def seconds(a, b):
        return int((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())

    previous = lots[0][3]
    parts = []
    for _, lot, _, start, end, _, _, _, count, valid, _ in lots:
        if start > previous:
            parts.append(("Gap", "gap", previous, start))
        state = "empty" if not count else ("partial" if valid < count else "complete")
        parts.append((lot, state, start, end))
        previous = end
    spans = []
    for label, state, start, end in parts:
        spans.append(f'<span class="{state}" style="flex:{seconds(start, end)}" '
                     f'title="{text(label)} {start} to {end}">{text(label)}</span>')
    return '<div class="line">' + "".join(spans) + "</div>"


def render(lots, trace, channels, seal):
    plan = sum(row[5] for row in lots)
    good = sum(row[6] for row in lots)
    rejected = sum(row[7] for row in lots)
    missing = sum(r[4] is None for r in trace)
    outside = sum(r[7] is None for r in trace)
    rate = percentage(good, rejected)
    cards = [("Good units", good, f"{plan} planned"),
             ("Rejected", rejected, f"{good + rejected} produced"),
             ("Yield", rate + "%" if rate else "—", "Good / produced"),
             ("Valid samples", f"{len(trace) - missing} / {len(trace)}", f"{missing} missing")]
    metrics = "".join(f"<article>{title}<strong>{value}</strong><small>{detail}</small></article>"
                      for title, value, detail in cards)
    lot_rows = []
    for order, lot, product, start, end, target, ok, bad, count, valid, pct in lots:
        coverage = f"{valid} / {count}" if count else "No samples"
        lot_rows.append((lot, order, product, start[11:19], end[11:19], target, ok, bad,
                         pct + "%" if pct else "", coverage))
    jobs = table("Production by lot",
                 ("Lot", "Order", "Product", "Start", "End", "Plan", "Good", "Reject", "Yield", "Valid"),
                 lot_rows)
    signals = table("Voltage by channel",
                    ("Channel", "Samples", "Valid", "Missing", "Min V", "Mean V", "Max V"), channels)
    gaps = [(run, seq, stamp, channel, quality, lot or "Unassigned")
            for run, seq, stamp, channel, _, quality, _, lot, _ in trace
            if quality == "MISSING" or lot is None]
    review = table("Readings to review", ("Run", "Seq", "Source UTC", "Channel", "Quality", "Lot"),
                   gaps) if gaps else ""
    style = (HERE / "shift.css").read_text(encoding="utf-8")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>DemoMeter | Shift report</title><style>{style}</style></head><body><main>
<header><div><b>DEMOMETER / LINE 01</b><h1>Shift report</h1></div>
<div><b>SYNTHETIC DATA</b><p>{lots[0][3]} to {lots[-1][4]}</p></div></header>
<div class="cards">{metrics}</div>
<section><h2>Lot schedule · UTC</h2>{timeline(lots)}
<div class="key"><span>All recorded values present</span><span>Missing values</span>
<span>No samples</span><span>Between lots</span></div></section>
{jobs}{signals}
<aside>Channel totals include <b>{outside}</b> unassigned {'reading' if outside == 1 else 'readings'}.
Means use valid samples only. The shift end is exclusive.</aside>
{review}<footer>Archive SHA-256 · {seal}</footer></main></body></html>"""


def export(folder, totals, trace, seal):
    lots = [(*row, percentage(row[6], row[7])) for row in totals]
    channels = list(series.channel_summary(trace))

    def write(name, header, rows):
        with (folder / name).open("x", newline="", encoding="utf-8") as stream:
            csv.writer(stream, lineterminator="\n").writerows([header, *rows])

    write("lots.csv", (*LOT, "Samples", "ValidSamples", "YieldPercent"), lots)
    write("trace.csv", TRACE, trace)
    write("channels.csv", series.SUMMARY, channels)
    write("hourly.csv", series.HOURLY, series.hourly(trace, lots[0][3], lots[-1][4]))
    (folder / "index.html").write_text(render(lots, trace, channels, seal), encoding="utf-8")
