"""Replay a small, synthetic batch. Native Windows and macOS verification pending."""
import argparse
import asyncio
from contextlib import closing
import csv
from datetime import datetime
from pathlib import Path

import pyodbc

HERE = Path(__file__).resolve().parent
COLUMNS = ("Seq", "RecordedUTC", "Channel", "Microvolts", "Quality")
FIELDS = ", ".join(COLUMNS)
LIMIT = 128
DRIVER = "SQLite3 ODBC Driver (CIS fork)"


def validate(rows):
    """Keep this exercise small and reject ambiguous values before rendering or writing."""
    if not 1 <= len(rows) <= LIMIT:
        raise ValueError(f"Expected 1 to {LIMIT} samples")
    last = 0
    for seq, stamp, channel, value, quality in rows:
        if type(seq) is not int or not last < seq <= 2147483647:
            raise ValueError("Seq must increase and fit a positive 32-bit integer")
        last = seq
        parsed = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
        if parsed.isoformat() + "Z" != stamp:
            raise ValueError("Use UTC with whole seconds and a trailing Z")
        if channel not in ("CH1", "CH2"):
            raise ValueError("Expected CH1 or CH2")
        if quality == "MISSING" and value is None:
            continue
        if quality != "OK" or type(value) is not int or not -2147483648 <= value <= 2147483647:
            raise ValueError("Expected OK with signed 32-bit microvolts or MISSING with no value")


def load_csv(source):
    rows = []
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if tuple(next(reader, ())) != COLUMNS:
            raise ValueError("Use the samples.csv header")
        for seq, stamp, channel, value, quality in reader:
            if len(rows) >= LIMIT:
                raise ValueError("Batch too large")
            rows.append((int(seq), stamp, channel, int(value) if value else None, quality))
    validate(rows)
    return rows


def connect(driver, path, *, writable=False, timeout_ms=None):
    path = path.resolve(strict=True)
    if not path.is_file() or any(c in driver + str(path) for c in ";{}\r\n"):
        raise ValueError("Use a plain local filename and driver without connection delimiters")
    text = (f"Driver={{{driver}}};Database={path};NoCreat=1;NoTXN=0;"
            f"ReadOnly={0 if writable else 1};")
    if timeout_ms is not None:
        if type(timeout_ms) is not int or not 0 <= timeout_ms <= 2147483647:
            raise ValueError("Expected an integer lock timeout in milliseconds")
        text += f"Timeout={timeout_ms};"
    return pyodbc.connect(text, autocommit=not writable)


def reading_schema():
    """Use the same Reading table for batch and queued acquisition."""
    schema, marker, _ = (HERE / "measurements.sql").read_text(encoding="utf-8").partition(
        "-- Fixture rows")
    if not marker:
        raise ValueError("Missing schema boundary")
    return schema


def write_batch(db, rows):
    """One commit per batch. Only the caller's new file may be opened for writing."""
    with closing(db.cursor()) as cur:
        try:
            cur.execute(reading_schema())
            for row in rows:
                cur.execute(f"INSERT INTO Reading ({FIELDS}) VALUES (?, ?, ?, ?, ?)", row)
            db.commit()
        except Exception:
            db.rollback()
            raise


def read_batch(driver, path):
    with closing(connect(driver, path)) as db, closing(db.cursor()) as cur:
        cur.execute(f"SELECT {FIELDS} FROM Reading ORDER BY Seq LIMIT {LIMIT + 1}")
        rows = [tuple(row) for row in cur]
        validate(rows)
        return rows


def export(rows, folder):
    from scada.panel import render

    with (folder / "readings.csv").open("x", newline="", encoding="utf-8") as out:
        csv.writer(out, lineterminator="\n").writerows([COLUMNS, *rows])
    with (folder / "panel.html").open("x", encoding="utf-8") as out:
        out.write(render(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default=DRIVER, help="registered name or absolute Unix library path")
    commands = parser.add_subparsers(required=True, dest="command")
    collect = commands.add_parser("collect", help="create a new database and read it back")
    collect.add_argument("folder", type=Path, help="new local output folder")
    collect.add_argument("--input", type=Path, default=HERE / "samples.csv")
    source = collect.add_mutually_exclusive_group()
    source.add_argument("--opcua", action="store_true", help="read via the loopback UA server")
    source.add_argument("--modbus", action="store_true", help="read via local Modbus TCP registers")
    collect.add_argument("--mqtt", action="store_true", help="relay samples through the local broker")
    report = commands.add_parser("report", help="read an existing sample database without writing to it")
    report.add_argument("database", type=Path)
    report.add_argument("folder", type=Path, help="new local output folder")
    for command in (collect, report):
        command.add_argument("--node-red", action="store_true", help="publish readback to local MQTT")
        command.add_argument("--grafana", action="store_true", help="export a dashboard with the data")
    args = parser.parse_args()
    folder = args.folder.absolute()
    try:
        if folder.exists():
            parser.error("Choose a new folder. Existing results are never replaced.")
        if args.command == "collect":
            rows = load_csv(args.input)
            if args.opcua:
                from opc.loopback import replay
                rows = asyncio.run(replay(rows))
                print(f"OPC UA loopback verified {len(rows)} samples")
            elif args.modbus:
                from modbus.loopback import replay
                rows = asyncio.run(replay(rows))
                print(f"Modbus TCP verified {len(rows)} samples")
            if args.mqtt:
                from mqtt.bridge import replay
                rows = replay(rows)
                print(f"MQTT verified {len(rows)} samples")
            folder.mkdir()
            path = folder / "meter.db"
            path.touch(exist_ok=False)
            with closing(connect(args.driver, path, writable=True)) as db:
                write_batch(db, rows)
            saved = read_batch(args.driver, path)
            if saved != rows:
                raise ValueError("Readback differs from input")
        else:
            saved = read_batch(args.driver, args.database)
            folder.mkdir()
        export(saved, folder)
        if args.grafana:
            from grafana.dashboard import write_dashboard
            write_dashboard(saved, folder / "dashboard.json")
            if args.node_red:
                write_dashboard(saved, folder / "node-red.json", node_red=True)
        if args.node_red:
            from mqtt.bridge import publish_history
            publish_history(saved)
            print("Published ODBC history to cis/demo/history")
    except ConnectionRefusedError as exc:
        if args.node_red or getattr(args, "mqtt", False):
            parser.error(f"Check the training broker on 127.0.0.1:18884. {exc}")
        parser.error(str(exc))
    except (OSError, ValueError, TypeError, ImportError, RuntimeError, csv.Error, pyodbc.Error) as exc:
        parser.error(str(exc))
    print(f"PASS {len(saved)} samples, {sum(row[3] is None for row in saved)} missing")
    print(folder)


if __name__ == "__main__":
    main()
