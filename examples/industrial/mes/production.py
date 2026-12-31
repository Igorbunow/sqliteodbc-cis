"""Join a single line's completed lots to a historian slice. Vendor MES verification pending."""
from contextlib import closing
import csv
from datetime import datetime
from pathlib import Path

import meter
from archive.rotation import identifier

HERE = Path(__file__).resolve().parent
LOT = ("WorkOrder", "Lot", "Product", "StartUTC", "EndUTC", "Planned", "Good", "Rejected")
TRACE = ("RunID", *meter.COLUMNS, "WorkOrder", "Lot", "Product")


def utc(value):
    if datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").isoformat() + "Z" != value:
        raise ValueError("Use UTC in YYYY-MM-DDTHH:MM:SSZ format")
    return value


def load_lots(source):
    lots = []
    seen = set()
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if tuple(next(reader, ())) != LOT:
            raise ValueError("Use the lots.csv header")
        for order, lot, product, start, end, plan, good, rejected in reader:
            if lot in seen or utc(start) >= utc(end) or (lots and start < lots[-1][4]):
                raise ValueError("Use unique lots with ordered, non-overlapping intervals")
            counts = tuple(map(int, (plan, good, rejected)))
            if counts[0] <= 0 or min(counts) < 0 or max(counts) > 2147483647:
                raise ValueError("Expected a positive plan and nonnegative 32-bit counts")
            lots.append((identifier(order), identifier(lot), identifier(product), start, end, *counts))
            seen.add(lot)
    if not lots:
        raise ValueError("Expected a production schedule")
    return lots


def join(driver, path, lots, readings):
    """Build a fresh, queryable shift database, then reopen read-only through ODBC."""
    path.touch(exist_ok=False)
    with closing(meter.connect(driver, path, writable=True)) as db, db, closing(db.cursor()) as cur:
        cur.execute("""CREATE TABLE ProductionLot(
            WorkOrder VARCHAR(32) NOT NULL, Lot VARCHAR(32) PRIMARY KEY, Product VARCHAR(32) NOT NULL,
            StartUTC VARCHAR(20) NOT NULL, EndUTC VARCHAR(20) NOT NULL,
            Planned INTEGER NOT NULL, Good INTEGER NOT NULL, Rejected INTEGER NOT NULL)""")
        cur.execute("""CREATE TABLE Sample(
            RunID VARCHAR(32) NOT NULL, Seq INTEGER NOT NULL, RecordedUTC VARCHAR(20) NOT NULL,
            Channel VARCHAR(16) NOT NULL, Microvolts INTEGER, Quality VARCHAR(12) NOT NULL,
            PRIMARY KEY(RunID, Seq))""")
        cur.execute("CREATE INDEX SampleUTC ON Sample(RecordedUTC)")
        for lot in lots:
            cur.execute("INSERT INTO ProductionLot VALUES (?,?,?,?,?,?,?,?)", lot)
        for reading in readings:
            cur.execute("INSERT INTO Sample VALUES (?,?,?,?,?,?)", reading)
    with closing(meter.connect(driver, path)) as db, closing(db.cursor()) as cur:
        def query(name):
            cur.execute((HERE / name).read_text(encoding="utf-8"))
            return [tuple(r) for r in cur]
        totals = query("totals.sql")
        trace = query("trace.sql")
    if [row[:8] for row in totals] != lots or [row[:6] for row in trace] != readings:
        raise ValueError("Shift readback was incomplete or ambiguous")
    return totals, trace
