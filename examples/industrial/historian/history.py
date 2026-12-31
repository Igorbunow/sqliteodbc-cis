"""DemoMeter historian, UTC rotation and shift reports. Native Windows and macOS pending."""
import argparse
from contextlib import closing
import csv
from pathlib import Path
import sys

import pyodbc

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
sys.path.insert(0, str(SOURCE))
import meter
from archive import rotation
from historian import series
from mes import production
from reports import shift


def window(driver, catalog, start, end):
    """Bind both UTC endpoints. Resolve equal timestamps by run and sequence."""
    if production.utc(start) >= production.utc(end):
        raise ValueError("Start must be earlier than end")
    sql = (HERE / "window.sql").read_text(encoding="utf-8")
    rows = []
    for entry in catalog.values():
        for day in entry.days:
            if day < start[:10] or day > end[:10]:
                continue
            path = entry.directory / (day + ".db")
            with closing(meter.connect(driver, path)) as db, closing(db.cursor()) as cur:
                rows.extend((entry.run, *row) for row in cur.execute(sql, start, end))
    return sorted(rows, key=lambda row: (row[2], row[0], row[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default=meter.DRIVER, help="registered driver or absolute Unix path")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("rotate", "verify", "query", "report", "restore"):
        cmd = commands.add_parser(name)
        cmd.add_argument("store", type=Path)
        cmd.add_argument("--expect", required=name == "restore", help="independent SHA-256 receipt")
        if name == "rotate":
            cmd.add_argument("run", help="stable case-sensitive acquisition ID")
            cmd.add_argument("database", type=Path)
        if name == "query":
            cmd.add_argument("start")
            cmd.add_argument("end")
            cmd.add_argument("--hourly", action="store_true", help="show both channels per UTC hour")
        if name in ("report", "restore"):
            cmd.add_argument("destination", type=Path)
        if name == "report":
            cmd.add_argument("--lots", type=Path, default=SOURCE / "mes/lots.csv")
    args = parser.parse_args()
    # Release database handles before publishing a directory on Windows.
    pyodbc.pooling = False
    driver, store = args.driver, args.store
    try:
        if args.command == "rotate":
            added, seal = rotation.rotate(driver, store, args.run, args.database, args.expect)
            print("Published" if added else "Unchanged", args.run)
            print("Head", seal)
        elif args.command == "restore":
            rotation.restore(driver, store, args.destination, args.expect)
            print("Verified restored archive", args.destination)
        else:
            catalog = rotation.verify(driver, store, args.expect)
            seal = rotation.head(catalog)
            if args.command == "verify":
                entries = catalog.values()
                print(f"PASS {len(catalog)} runs, {sum(len(e.days) for e in entries)} segments, "
                      f"{sum(e.count for e in entries)} samples")
                print("Head", seal)
            elif args.command == "query":
                rows = window(driver, catalog, args.start, args.end)
                writer = csv.writer(sys.stdout, lineterminator="\n")
                if args.hourly:
                    writer.writerow(series.HOURLY)
                    writer.writerows(series.hourly(rows, args.start, args.end))
                else:
                    writer.writerow(("RunID", *meter.COLUMNS))
                    writer.writerows(rows)
            else:
                if args.destination.resolve().is_relative_to(store.resolve()):
                    raise ValueError("Use a separate report directory outside the archive")
                lots = production.load_lots(args.lots)
                readings = window(driver, catalog, lots[0][3], lots[-1][4])
                with rotation.publish(args.destination) as stage:
                    totals, trace = production.join(driver, stage / "shift.db", lots, readings)
                    shift.export(stage, totals, trace, seal)
                print(f"PASS {len(lots)} lots, {len(trace)} samples", args.destination)
    except (OSError, ValueError, TypeError, csv.Error, pyodbc.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
