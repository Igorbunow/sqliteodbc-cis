"""Read synthetic measurements. Native verification pending on Windows and macOS."""
from contextlib import closing
import pyodbc

with closing(pyodbc.connect("DSN=DemoMeter;", autocommit=True)) as db, closing(db.cursor()) as cur:
    cur.execute("SELECT Seq, Microvolts, Quality FROM Reading "
                "WHERE Channel = ? AND Seq > ? ORDER BY Seq", "CH1", 0)
    rows = [tuple(row) for row in cur]
    if rows != [(1, 2499800, "OK"), (2, None, "MISSING"), (4, 2500200, "OK")]:
        raise ValueError("Unexpected reading, order or NULL handling")
    for seq, value, quality in rows:
        volts = "missing" if value is None else f"{value / 1_000_000:.4f} V"
        print(seq, volts, quality)
