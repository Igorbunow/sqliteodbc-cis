"""Static training panel. Native Windows, macOS and vendor HMI verification pending."""
from html import escape

STYLE = """
*{box-sizing:border-box}
body{background:#edf2f5;color:#102b3b;margin:0;font:16px/1.4 system-ui,sans-serif}
main{max-width:1040px;margin:auto;padding:28px}
header,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
h1{font-size:29px;line-height:1.25;margin:4px 0} h2{font-size:18px;margin:0}
small{color:#4e6672;font-size:14px} b{font-size:13px;letter-spacing:1.2px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:18px;margin:18px 0}
article,section{background:white;border:1px solid #d3dee2;border-radius:12px;padding:18px 22px}
strong{display:block;font:600 29px/1.6 ui-monospace,monospace}
.ok,.missing{border-radius:5px;padding:3px 9px;font-size:13px;font-weight:700}
.ok{color:#046051;background:#d9f4ed}.missing{color:#8b3f00;background:#ffedce}
ol{list-style:none;display:flex;padding:0;gap:6px;margin:15px 0 5px}
li{flex:1;text-align:center;min-width:0}
section{overflow:auto}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums}
td,th{padding:8px 12px;border-bottom:1px solid #e4eaed;text-align:left}
th{font-size:14px;color:#4e6672}td:nth-child(4),th:nth-child(4){text-align:right}
tr:last-child td{border:0}footer{margin-top:14px;color:#4e6672;font-size:14px}
"""


def volts(value):
    return "No reading" if value is None else f"{value / 1_000_000:.6f} V"


def badge(quality):
    return f'<span class="{quality.lower()}">{quality}</span>'


def card(channel, samples):
    seq, stamp, _, value, quality = samples[-1]
    recent = samples[-8:]
    strip = "".join(f'<li class="{q.lower()}" title="Sequence {n}, {q}">'
                    f'{"✓" if q == "OK" else "×"}</li>' for n, _, _, _, q in recent)
    valid = sum(item[3] is not None for item in samples)
    return f"""<article>
<div class="row"><h2>{channel}</h2>{badge(quality)}</div>
<strong>{volts(value)}</strong><small>#{seq} · {escape(stamp)}</small>
<ol aria-label="Recent quality in sequence order">{strip}</ol>
<small>{valid} of {len(samples)} valid · Last {len(recent)} shown</small>
</article>"""


def render(rows):
    """Use only validated meter rows. A missing latest sample has no displayed voltage."""
    cards = "".join(card(channel, [r for r in rows if r[2] == channel])
                    for channel in sorted({r[2] for r in rows}))
    history = "".join(
        f"<tr><td>{seq}</td><td>{escape(stamp)}</td><td>{channel}</td>"
        f"<td>{volts(value)}</td><td>{badge(quality)}</td></tr>"
        for seq, stamp, channel, value, quality in rows)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Meter archive</title><style>{STYLE}</style></head><body><main>
<header><div><b>DEMO METER / TRAINING</b><h1>Voltage archive</h1></div>
<small>Offline snapshot · {len(rows)} samples · UTC</small></header>
<div class="cards">{cards}</div><section><h2>Sample history</h2>
<table><thead><tr><th>Seq</th><th>Source time</th><th>Channel</th><th>Voltage</th><th>Quality</th>
</tr></thead><tbody>{history}</tbody></table></section>
<footer>✓ Valid reading &nbsp; × Missing reading &nbsp; · &nbsp; Cards show the last sequence per channel.</footer>
</main></body></html>
"""
