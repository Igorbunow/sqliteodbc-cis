"""Durable, bounded DemoMeter collector. Native Windows and macOS verification pending."""
import argparse
import asyncio
from contextlib import closing
import csv
from pathlib import Path
import sqlite3
import sys
import time
from uuid import uuid4

import pyodbc

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
import meter

IDENTITY = "(RunID VARCHAR(32) NOT NULL PRIMARY KEY)"
READ = f"SELECT {meter.FIELDS} FROM Reading ORDER BY Seq LIMIT {meter.LIMIT + 1}"
INSERT = f"INSERT INTO Reading ({meter.FIELDS}) VALUES (?, ?, ?, ?, ?)"


def local(root, name):
    path = root / name
    if path.is_symlink():
        raise ValueError(f"Use the original local {name}, without links")
    return path


def initialize(root, driver):
    """Create an empty matched pair. Reject any existing directory."""
    root.mkdir()
    (root / "inbox").mkdir()
    token = uuid4().hex
    with closing(sqlite3.connect(root / "queue.db")) as queue, queue:
        queue.execute("CREATE TABLE QueueRun " + IDENTITY)
        queue.execute("INSERT INTO QueueRun VALUES (?)", (token,))
        queue.execute(meter.reading_schema())
        queue.execute("ALTER TABLE Reading ADD COLUMN Delivered INTEGER NOT NULL DEFAULT 0")
    path = root / "meter.db"
    path.touch(exist_ok=False)
    with closing(meter.connect(driver, path, writable=True)) as db, db, closing(db.cursor()) as cur:
        cur.execute("CREATE TABLE MeterRun " + IDENTITY)
        cur.execute("INSERT INTO MeterRun VALUES (?)", token)
        cur.execute(meter.reading_schema())


def identity(queue):
    if not queue.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='QueueRun'").fetchone():
        raise ValueError("Expected the original queue.db. Check that the files were not swapped.")
    token = queue.execute("SELECT RunID FROM QueueRun LIMIT 2").fetchall()
    if len(token) != 1:
        raise ValueError("Expected one queue identity")
    return token


def enqueue(queue, rows):
    """Keep original rows and receipts. A conflicting batch rolls back in full."""
    meter.validate(rows)
    added = 0
    with queue:
        queue.execute("BEGIN IMMEDIATE")
        count = queue.execute("SELECT COUNT(*) FROM Reading").fetchone()[0]
        for row in rows:
            old = queue.execute(f"SELECT {meter.FIELDS} FROM Reading WHERE Seq=?", row[:1]).fetchone()
            if old is not None:
                if old != row:
                    raise ValueError(f"Conflicting queue sample at Seq {row[0]}")
                continue
            if count + added >= meter.LIMIT:
                raise ValueError(f"Run full ({meter.LIMIT} unique samples). Start a new run.")
            queue.execute(INSERT, row)
            added += 1
    return added


def confirm(queue):
    """Called only after the destination commit, under the same local queue lock."""
    queue.execute("UPDATE Reading SET Delivered=1 WHERE Delivered=0")


def deliver(queue, path, driver):
    """Compare complete rows before acknowledging any part of this small run."""
    with queue:
        queue.execute("BEGIN IMMEDIATE")
        token = identity(queue)
        rows = queue.execute(READ).fetchall()
        if not rows:
            return 0, 0
        meter.validate(rows)
        pending = {r[0] for r in queue.execute("SELECT Seq FROM Reading WHERE Delivered=0")}
        expected = {row[0]: row for row in rows}
        with closing(meter.connect(driver, path, writable=True, timeout_ms=250)) as db, db:
            with closing(db.cursor()) as cur:
                marker = "SELECT 1 FROM sqlite_master WHERE type='table' AND name='MeterRun'"
                if not cur.execute(marker).fetchone():
                    raise ValueError("Expected meter.db with MeterRun. Check for a swapped queue or batch file.")
                if [tuple(r) for r in cur.execute("SELECT RunID FROM MeterRun LIMIT 2")] != token:
                    raise ValueError("Archive belongs to a different run. Restore the matching meter.db.")
                present = set()
                for item in cur.execute(READ):
                    if expected.get(item[0]) != tuple(item) or item[0] in present:
                        raise ValueError(f"Conflicting archive sample at Seq {item[0]}")
                    present.add(item[0])
                if expected.keys() - present - pending:
                    raise ValueError("An acknowledged sample is missing. Check the archive copy.")
                for seq, row in expected.items():
                    if seq not in present:
                        cur.execute(INSERT, row)
                if [tuple(r) for r in cur.execute(READ)] != rows:
                    raise ValueError("Archive verification failed before commit")
        # Exiting the ODBC context commits first. A restart here compares every field again.
        confirm(queue)
        return len(rows) - len(present), len(pending & present)


def counts(queue):
    return queue.execute("SELECT COUNT(*), COUNT(*)-COALESCE(SUM(Delivered),0) FROM Reading").fetchone()


def watch(root, queue, driver):
    """Read completed files, retain receipts, and retry temporary destination outages."""
    inbox = local(root, "inbox")
    if not inbox.is_dir():
        raise ValueError("Expected the run's inbox directory")
    seen = set()
    delay = 1
    print("Watching inbox for completed *.csv files", flush=True)
    while True:
        for source in sorted(inbox.glob("*.csv")):
            if source in seen:
                continue
            if len(seen) >= meter.LIMIT:
                raise ValueError("Inbox limit reached. Start another run.")
            if source.is_symlink() or not source.is_file():
                raise ValueError("Only regular training files are allowed in inbox")
            added = enqueue(queue, meter.load_csv(source))
            seen.add(source)
            print(f"Queued {added} from {source.name}", flush=True)
        if counts(queue)[1]:
            try:
                added, replayed = deliver(queue, local(root, "meter.db"), driver)
            except (FileNotFoundError, pyodbc.Error) as exc:
                if isinstance(exc, pyodbc.Error) and not any(
                        word in str(exc).lower() for word in ("locked", "busy")):
                    raise
                print(f"Archive missing or busy. Restore the matching file or close its writer. "
                      f"Retry in {delay}s. {exc}", file=sys.stderr, flush=True)
                time.sleep(delay)
                delay = min(delay * 2, 8)
                continue
            print(f"Inserted {added}, replayed {replayed}", flush=True)
        delay = 1
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default=meter.DRIVER)
    parser.add_argument("command", choices=("init", "add", "sync", "watch", "status"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--input", type=Path, help="add only, defaults to samples.csv")
    parser.add_argument("--modbus", action="store_true", help="add only, via the local simulator")
    args = parser.parse_args()
    if args.command != "add" and (args.input or args.modbus):
        parser.error("Only add accepts --input and --modbus")
    root = args.folder.absolute()
    try:
        if args.command == "init":
            if root.exists():
                parser.error("Run directory already exists. Choose a new folder or resume with watch.")
            initialize(root, args.driver)
            print("Created queue.db, meter.db and inbox")
            return
        queue_path = local(root, "queue.db").resolve(strict=True)
        with closing(sqlite3.connect(queue_path.as_uri() + "?mode=rw", uri=True)) as queue:
            identity(queue)
            if args.command == "add":
                rows = meter.load_csv(args.input or SOURCE / "samples.csv")
                if args.modbus:
                    from modbus.loopback import replay
                    rows = asyncio.run(replay(rows))
                print(f"Queued {enqueue(queue, rows)}")
            elif args.command == "sync":
                added, replayed = deliver(queue, local(root, "meter.db"), args.driver)
                print(f"Inserted {added}, replayed {replayed}")
            elif args.command == "watch":
                watch(root, queue, args.driver)
            total, pending = counts(queue)
            print(f"Total {total}, pending {pending}")
    except KeyboardInterrupt:
        print("Stopped. Restart watch or run sync to reconcile pending rows.")
        return 130
    except (OSError, ValueError, TypeError, ImportError, RuntimeError, csv.Error,
            sqlite3.Error, pyodbc.Error) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
