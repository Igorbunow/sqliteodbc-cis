"""Offline integration checks for historian, MES, reports and immutable rotation."""
import argparse
from contextlib import closing
from datetime import date, timedelta
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[2] / "examples/industrial"
sys.path.insert(0, str(SOURCE))
import meter

HISTORY = SOURCE / "historian/history.py"
NIGHT = SOURCE / "historian/night.csv"
LOTS = SOURCE / "mes/lots.csv"
START, END = "2024-12-31T22:00:00Z", "2025-01-01T06:00:00Z"


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def files(root):
    return {f.relative_to(root): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in root.rglob("*") if f.is_file()}


def exercise(driver, root, year):
    def run(*opts, script=HISTORY, error=None):
        cmd = [sys.executable, "-B", script, "--driver", driver, *opts]
        result = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=45)
        if error is None:
            check(result.returncode == 0, f"{opts}: {result.stderr}")
        else:
            check(result.returncode and error in result.stderr and "Traceback" not in result.stderr,
                  f"{opts}: expected {error!r}, got {result}")
        return result.stdout

    def collect(folder, source):
        run("collect", folder, "--input", source, script=SOURCE / "meter.py")
        return root / folder / "meter.db"

    source = collect("acquisition", NIGHT)
    original = source.read_bytes()
    store = root / "archive"
    output = run("rotate", store, "RUN-A", source)
    head = output.split()[-1]
    check(len(head) == 64 and "Published" in output, "Missing head")
    check("2 segments, 14 samples" in run("verify", store, "--expect", head), "Wrong partition count")
    saved = files(store)
    check("Unchanged" in run("rotate", store, "RUN-A", source), "Retry added a second copy")
    other = collect("second", SOURCE / "samples.csv")
    run("rotate", store, "RUN-A", other, error="Conflicting")
    check(files(store) == saved and original == source.read_bytes(), "A closed input changed")
    print("PASS year boundary, identical replay and conflicting run")

    def query(*options):
        return list(csv.DictReader(io.StringIO(run("query", store, *options))))

    rows = query(START, END)
    check([int(r["Seq"]) for r in rows] == list(range(2, 14)), "Shift is not half-open")
    small = query("2024-12-31T23:59:59Z", "2025-01-01T00:00:01Z")
    check([r["Seq"] for r in small] == ["5", "6", "7"], "Midnight tie lost")
    hourly = query(START, END, "--hourly")
    check(len(hourly) == 16 and hourly[2]["Missing"] == "1" and hourly[2]["MeanV"] == "",
          "Missing row treated as zero")
    check(hourly[4]["MeanV"] == "1.250100" and hourly[-1]["Samples"] == "0"
          and hourly[-1]["MeanV"] == "", "Empty and zero buckets confused")
    run("query", store, START, START, error="earlier")
    print("PASS query boundaries, equal timestamps, zero, missing and empty hours")

    report = root / "report"
    run("report", store, report, "--expect", head)
    run("report", store, report, error="Already exists")
    run("report", store, store / "report", error="outside")
    with closing(sqlite3.connect(report / "shift.db")) as db:
        counts = db.execute("SELECT SUM(Planned),SUM(Good),SUM(Rejected) FROM ProductionLot").fetchone()
        check(counts == (420, 360, 10), "Production counts changed")
        check(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "Report integrity")
        check(db.execute("SELECT COUNT(*) FROM Sample").fetchone()[0] == 12, "Wrong sample count")

    def records(name):
        with (report / name).open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    lots = records("lots.csv")
    trace = records("trace.csv")
    check([r["Samples"] for r in lots] == ["4", "4", "3", "0"], "Lost lot or misassigned row")
    check([r["YieldPercent"] for r in lots] == ["96.00", "95.65", "99.35", ""], "Yield error")
    check(trace[4]["Lot"] == trace[5]["Lot"] == "L-102" and trace[4]["Microvolts"] == "0",
          "Midnight assigned twice or zero lost")
    check([r["Seq"] for r in trace if not r["Lot"]] == ["10"], "Schedule gap misassigned")
    check(records("hourly.csv") == hourly, "Query and report differ")
    check([r["MeanV"] for r in records("channels.csv")] == ["2.000020", "3.299960"], "Voltage mean")
    html = (report / "index.html").read_text(encoding="utf-8")
    for item in ("97.30%", "10 / 12", "No samples", "Unassigned", head):
        check(item in html, f"Missing {item}")
    bad = root / "bad.csv"
    schedule = LOTS.read_text(encoding="utf-8")
    for old, new, error in (("L-102", "L-101", "unique"), ("02:30:00", "01:30:00", "overlapping"),
                            ("REG-A", "=1+1", "letter"), ("100,96", "100,-1", "nonnegative")):
        bad.write_text(schedule.replace(old, new), encoding="utf-8")
        run("report", store, "rejected", "--lots", bad, error=error)
        check(not (root / "rejected").exists(), "Partial report left behind")
    print("PASS MES assignments, station gap, totals, CSV, HTML and invalid schedules")

    restored = root / "copy"
    run("restore", store, restored, "--expect", head)
    check(files(restored) == saved, "Restored bytes changed")
    run("verify", restored, "--expect", head)
    run("restore", store, restored, "--expect", head, error="Already exists")
    run("restore", store, store / "invalid", "--expect", head, error="outside")
    # Exercise a separate acquisition with overlapping timestamps and a fresh sequence.
    head2 = run("rotate", store, "RUN-B", other, "--expect", head).split()[-1]
    check(head2 != head and files(store / "00000001") == files(restored / "00000001"),
          "Previous entry changed")
    check("3 segments, 22 samples" in run("verify", store, "--expect", head2), "Second run missing")
    check([(r["RunID"], r["Seq"]) for r in query("2025-01-01T00:00:00Z", "2025-01-01T00:00:01Z")]
          == [("RUN-A", "6"), ("RUN-A", "7"), ("RUN-B", "1")], "Run identity lost")
    run("verify", restored, "--expect", head2, error="independent receipt")
    run("rotate", store, "RUN-C", source, "--expect", head, error="independent receipt")
    print("PASS exact restore, immutable earlier segment, reused sequence and stale receipts")

    def damage(name):
        folder = root / name
        shutil.copytree(store, folder)
        return folder

    broken = damage("changed")
    part = broken / "00000001/2025-01-01.db"
    with closing(sqlite3.connect(part)) as db, db:
        db.execute("UPDATE Reading SET Microvolts=123 WHERE Seq=6")
        check(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "Bad damage fixture")
    for command in (("verify", broken), ("report", broken, "untrusted"),
                    ("restore", broken, "unsafe", "--expect", head2)):
        run(*command, error="SHA-256")
    check(not (root / "unsafe").exists() and not (root / "untrusted").exists(), "Partial output")
    missing = damage("lost")
    (missing / "00000001/2024-12-31.db").unlink()
    run("verify", missing, error="inventory")
    orphan = damage("extra")
    (orphan / "00000002/2025-01-01.db-wal").touch()
    run("verify", orphan, error="Unexpected file")
    manifest = damage("manifest")
    (manifest / "00000001/manifest.json").write_bytes(b"{}")
    run("verify", manifest, error="Manifest checksum")
    # Independent receipt for a truncated chain and a deliberately inconsistent previous link.
    chain = damage("chain")
    directory = chain / "00000002"
    info = json.loads((directory / "manifest.json").read_bytes())
    info["previous"] = None
    data = (json.dumps(info, sort_keys=True, indent=2) + "\n").encode("ascii")
    (directory / "manifest.json").write_bytes(data)
    (directory / "manifest.sha256").write_bytes((hashlib.sha256(data).hexdigest() + "\n").encode())
    run("verify", chain, error="archive order")
    run("verify", store, "--expect", head2)
    print("PASS edited SQLite values, missing file, sidecar, manifest and broken chain rejected")


    if year:
        # Three independent source runs span all 366 UTC days. Seq restarts in each.
        yearly = root / "year"
        first_day = date(2024, 1, 1)
        for number in range(3):
            source = root / f"days-{number}.csv"
            with source.open("w", newline="") as out:
                writer = csv.writer(out)
                writer.writerow(meter.COLUMNS)
                for index in range(122):
                    offset = number * 122 + index
                    day = first_day + timedelta(days=offset)
                    writer.writerow((index + 1, day.isoformat() + "T12:00:00Z", "CH1", offset, "OK"))
            closed = collect(f"source-{number}", source)
            seal = run("rotate", yearly, f"YEAR-{number}", closed).split()[-1]
        check("366 segments, 366 samples" in run("verify", yearly, "--expect", seal), "Calendar size")
        leap = run("query", yearly, "2024-02-29T00:00:00Z", "2024-03-01T00:00:00Z")
        check(leap.splitlines()[1:] == ["YEAR-0,60,2024-02-29T12:00:00Z,CH1,59,OK"], "Leap day")
        run("restore", yearly, "year-copy", "--expect", seal)
        check(files(yearly) == files(root / "year-copy"), "Year copy differs")
        print("PASS simulated leap year, 366 segments and exact restore")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default=meter.DRIVER, help="Registered name or absolute driver path")
    parser.add_argument("--year", action="store_true", help="rotate and restore 366 synthetic UTC days")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cis history ") as tmp:
        exercise(args.driver, Path(tmp), args.year)
    print("PASS historian")


if __name__ == "__main__":
    main()
