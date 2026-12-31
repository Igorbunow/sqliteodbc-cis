"""Opt-in Linux tests of the synthetic meter, protocol adapters, dashboards and archive."""
import argparse
from contextlib import closing
import csv
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[2] / "examples/industrial"


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def check_rollback(root, driver, rows):
    import meter
    import pyodbc

    path = root / "rollback.db"
    path.touch()
    with closing(meter.connect(driver, path, writable=True)) as db:
        try:
            meter.write_batch(db, [rows[0], rows[0]])
        except pyodbc.Error as exc:
            require("UNIQUE" in str(exc).upper(), f"Expected duplicate key, got {exc}")
        else:
            raise AssertionError("Duplicate key accepted")
    with closing(sqlite3.connect(path)) as db:
        require(not db.execute("SELECT 1 FROM sqlite_master WHERE name='Reading'").fetchall(),
                "Rollback left a partial schema")
    print("PASS rollback after duplicate key")


def check_queries(driver, path):
    import meter
    import pyodbc

    with closing(meter.connect(driver, path)) as db, closing(db.cursor()) as cur:
        def query(sql, *params):
            cur.execute((SOURCE / sql).read_text(encoding="utf-8"), *params)
            return [tuple(row) for row in cur.fetchall()]

        require(query("scada/latest.sql") == [
            ("CH1", 6, "2025-01-01T00:00:05Z", 0, "OK"),
            ("CH2", 8, "2025-01-01T00:00:07Z", None, "MISSING")], "Wrong latest quality")
        require([r[0] for r in query("archive/window.sql")] == [2, 3, 4], "Wrong time bounds")
        for channel, sequences in (("CH1", [1, 2, 4, 6]), ("CH2", [3, 5, 7, 8])):
            cursor = 0
            for expected in (sequences[:2], sequences[2:], []):
                page = query("archive/page.sql", channel, cursor)
                require([r[0] for r in page] == expected, "Cursor skipped or repeated a row")
                if page:
                    cursor = page[-1][0]
        try:
            cur.execute("UPDATE Reading SET Microvolts=42 WHERE Seq=6")
        except pyodbc.Error as exc:
            require(exc.args[0] == "25006", f"Expected read-only SQLSTATE 25006, got {exc}")
        else:
            raise AssertionError("Read-only report connection accepted a write")
    print("PASS latest, UTC window, paged reads and refused update")


def check_viewer(root, driver, path):
    exe = root / "meter"
    subprocess.run([os.environ.get("CC", "cc"), "-std=c89", "-Wall", "-Wextra", "-Werror",
                    SOURCE / "legacy/meter.c", "-lodbc", "-o", exe], check=True, timeout=60)
    ini = root / "odbc.ini"
    ini.write_text(f"[DemoMeter]\nDriver={driver}\nDatabase={path}\nReadOnly=1\nNoCreat=1\n")
    env = dict(os.environ, ODBCINI=str(ini), ODBCSYSINI=str(root), ODBCINSTINI="odbcinst.ini",
               HOME=str(root))
    output = subprocess.check_output([exe], text=True, env=env, timeout=30)
    require("CH1 0 uV OK" in output and "CH2 MISSING" in output and
            "PASS 8 samples, 2 missing" in output, output)
    print("PASS C89 viewer")


def check_report(folder, expected):
    with (folder / "readings.csv").open(encoding="utf-8", newline="") as stream:
        require(list(csv.reader(stream)) == expected, "CSV changed values")
    panel = (folder / "panel.html").read_text(encoding="utf-8")
    cards = panel.split("<section>")[0]
    require(cards.count("<article>") == 2 and "0.000000 V" in cards and "No reading" in cards,
            "Panel confused a zero and a missing sample")


def check_dashboard(folder, name):
    with (folder / name).open(encoding="utf-8") as stream:
        actual = json.load(stream)
    with (SOURCE / "grafana" / name).open(encoding="utf-8") as stream:
        require(actual == json.load(stream), f"Regenerate the sample {name}")
    require(actual["time"]["from"].startswith("2024-12-31T23:59:59"), "Wrong UTC bounds")
    if name == "dashboard.json":
        first, second, table = actual["panels"]

        def fields(panel):
            return json.loads(panel["targets"][0]["rawFrameContent"])[0]["fields"]

        require(fields(first)[1]["values"] == [2.4998, None, 2.5002, 0], "CH1 lost its gap")
        require(fields(second)[1]["values"] == [3.3, 3.3005, 3.2995, None], "CH2 gap")
        require(fields(table)[0]["values"] == list(range(1, 9)), "Incomplete history")


def check_node_red(rows):
    """Use only the dedicated training flow. A malformed update must invalidate its cache."""
    from http.client import HTTPConnection
    from time import sleep
    from mqtt.bridge import FIELDS, HISTORY, publish_history, send, session

    expected = [dict(zip(FIELDS, row)) for row in rows]

    def wait_for(status):
        for _ in range(40):
            with closing(HTTPConnection("127.0.0.1", 18881, timeout=2)) as client:
                client.request("GET", "/meter/history")
                response = client.getresponse()
                content = json.loads(response.read())
                if response.status == status and (status == 503 or content == expected):
                    return
            sleep(0.1)
        raise AssertionError(f"Node-RED did not return the expected history status {status}")

    wait_for(200)
    for invalid in (dict(expected[0], Quality="MISSING"),
                    dict(expected[0], RecordedUTC="2025-01-01T00:00:00.125Z")):
        with session() as (publisher, _):
            send(publisher, HISTORY, [invalid])
        wait_for(503)
        publish_history(rows)
        wait_for(200)
    print("PASS Node-RED history, invalidation and recovery")


def exercise(root, args):
    import meter

    driver = str(args.library.resolve(strict=True))
    command = [sys.executable, "-B", SOURCE / "meter.py", "--driver", driver]

    def run(*options):
        subprocess.run([*command, *options], cwd=root, check=True, timeout=60)

    with (SOURCE / "samples.csv").open(encoding="utf-8", newline="") as stream:
        expected = list(csv.reader(stream))
    run("collect", "first", "--grafana")
    check_dashboard(root / "first", "dashboard.json")
    check_report(root / "first", expected)
    path = root / "first/meter.db"
    before = path.read_bytes()
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute("SELECT * FROM Reading ORDER BY Seq").fetchall()
        require(rows == meter.load_csv(SOURCE / "samples.csv"), "SQLite disagrees with ODBC")
        require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "Integrity failure")
    check_queries(driver, path)
    check_rollback(root, driver, rows)
    check_viewer(root, driver, path)
    maps = Path("/proc/self/maps").read_text()
    managers = {line.split(maxsplit=5)[-1] for line in maps.splitlines() if "/libodbc.so.2" in line}
    require(len(managers) == 1 and driver in maps, "Check loaded ODBC libraries")
    print("Loaded", driver, "via", managers.pop())
    for options, reason in ((["collect", "first"], "new folder"),
                            (["report", "missing.db", "badreport"], "missing.db")):
        failure = subprocess.run([*command, *options], cwd=root, capture_output=True,
                                 text=True, timeout=30)
        require(failure.returncode and reason in failure.stderr, failure.stderr)
    require(not (root / "missing.db").exists(), "Created missing input")
    for seq, value in ((2, "0"), (6, ""), (1, "2147483648")):
        wrong = [r.copy() for r in expected]
        wrong[seq][3] = value
        source = root / "invalid.csv"
        with source.open("w", newline="", encoding="utf-8") as out:
            csv.writer(out).writerows(wrong)
        failure = subprocess.run([*command, "collect", "invalid", "--input", source], cwd=root,
                                 capture_output=True, text=True, timeout=30)
        require(failure.returncode and "signed 32-bit" in failure.stderr and
                not (root / "invalid").exists(), "Invalid sample reached the database")
    run("collect", "reimport", "--input", "first/readings.csv")
    check_report(root / "reimport", expected)
    if args.opcua:
        run("collect", "ua", "--opcua")
        check_report(root / "ua", expected)
    edges = [expected[0],
             ["1", "2025-01-01T00:00:00Z", "CH1", "", "MISSING"],
             ["3", "2025-01-01T00:00:00Z", "CH2", "-2147483648", "OK"],
             ["2147483647", "2025-01-01T00:00:01Z", "CH1", "2147483647", "OK"]]
    with (root / "edges.csv").open("w", newline="", encoding="utf-8") as out:
        csv.writer(out).writerows(edges)
    flags = ["--opcua"] if args.opcua else []
    run("collect", "edges", "--input", "edges.csv", *flags)
    with (root / "edges/readings.csv").open(encoding="utf-8", newline="") as stream:
        require(list(csv.reader(stream)) == edges, "Missing first value or signed limits changed")
    flags = []
    if args.modbus:
        from modbus.loopback import encode, decode
        require(encode(rows[5])[-3:] == (1, 0, 0), "Expected valid zero")
        require(encode(rows[7])[-3:] == (0, 0, 0), "Expected missing reading")
        require(decode(encode(rows[0])) == rows[0], "Modbus register order")
        flags.append("--modbus")
    if args.mqtt:
        flags.append("--mqtt")
    if flags:
        run("collect", "wire-edges", "--input", "edges.csv", *flags)
        with (root / "wire-edges/readings.csv").open(encoding="utf-8", newline="") as stream:
            require(list(csv.reader(stream)) == edges, "Protocol lost signed limits or timestamps")
    if args.node_red:
        flags.append("--node-red")
    if flags:
        run("collect", "wire", *flags, "--grafana")
        check_report(root / "wire", expected)
        check_dashboard(root / "wire", "dashboard.json")
    if args.node_red:
        check_dashboard(root / "wire", "node-red.json")
        check_node_red(rows)
        run("report", path, "republished", "--node-red", "--grafana")
        for name in ("dashboard.json", "node-red.json"):
            check_dashboard(root / "republished", name)
    if args.snapshot:
        tool = args.snapshot.resolve(strict=True)
        (root / "images").mkdir()
        for action in ("create", "verify", "publish"):
            options = ["main=first/meter.db"] if action == "create" else []
            subprocess.run([tool, action, "images", "batch", *options], cwd=root, check=True, timeout=30)
        image = root / "images/set-batch/db-main.db"
        original = image.read_bytes()
        run("report", image, "archive")
        check_report(root / "archive", expected)
        require(image.read_bytes() == original, "Archive changed")
    require(path.read_bytes() == before, "Original batch changed")
    print("PASS industrial examples")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True, help="trusted Linux driver")
    parser.add_argument("--opcua", action="store_true", help="requires asyncua and loopback")
    parser.add_argument("--modbus", action="store_true", help="start a local Modbus TCP simulator")
    parser.add_argument("--mqtt", action="store_true", help="test the local broker on port 18884")
    parser.add_argument("--node-red", action="store_true", help="replace the dedicated demo flow data")
    parser.add_argument("--snapshot", type=Path, help="trusted cis-snapshot executable")
    args = parser.parse_args()
    sys.path.insert(0, str(SOURCE))
    with tempfile.TemporaryDirectory(prefix="cis meter ") as folder:
        exercise(Path(folder), args)


if __name__ == "__main__":
    main()
