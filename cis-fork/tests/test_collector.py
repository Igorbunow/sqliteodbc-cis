"""Test the autonomous DemoMeter example on fresh local files. Loopback tests are opt-in."""
import argparse
from contextlib import closing, contextmanager
import csv
import http.client
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

SOURCE = Path(__file__).resolve().parents[2] / "examples/industrial"
SCRIPT = SOURCE / "collector/worker.py"
SCADA = SOURCE / "scada"
sys.path.insert(0, str(SOURCE))
import meter


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def wait_for(process, log, condition):
    for _ in range(160):
        if process.poll() is not None:
            break
        if condition():
            return
        time.sleep(.1)
    raise AssertionError(log.read_text(errors="replace")[-1200:])


@contextmanager
def service(command, log):
    with log.open("w") as output:
        proc = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=10)


def query(path, sql, values=()):
    require(path.is_file(), f"Missing {path.name}")
    with closing(sqlite3.connect(path)) as db, db:
        return db.execute(sql, values).fetchall()


def exercise(root, driver, modbus):
    home = root / "live"
    archive, queue = home / "meter.db", home / "queue.db"
    sample = SOURCE / "samples.csv"
    rows = meter.load_csv(sample)

    def call(cmd, *opts, error=None):
        result = subprocess.run([sys.executable, "-B", SCRIPT, "--driver", driver, cmd, home, *opts],
                                capture_output=True, text=True, timeout=25)
        if error is not None:
            require(result.returncode and error in result.stderr, str(result))
        else:
            require(result.returncode == 0, str(result))
        return result.stdout

    def pending():
        return query(queue, "SELECT COUNT(*) FROM Reading WHERE Delivered=0")[0][0]

    def verify():
        require(meter.read_batch(driver, archive) == rows, "Archive differs from source")
        require(pending() == 0, "Receipts missing")

    call("init")
    call("init", error="exist")
    call("add", *(["--modbus"] if modbus else []))
    require(pending() == 8, "Queue lost samples")
    require("Queued 0" in call("add"), "Duplicate accepted")
    require(query(archive, "SELECT COUNT(*) FROM Reading") == [(0,)], "Add wrote archive")
    # End a real child process at the destination commit / local receipt boundary.
    crash = """
import os, sys
sys.path.insert(0, sys.argv.pop(1))
import worker
worker.confirm = lambda queue: os._exit(59)
sys.exit(worker.main())
"""
    result = subprocess.run([sys.executable, "-B", "-c", crash, SCRIPT.parent,
                             "--driver", driver, "sync", home], timeout=25)
    require(result.returncode == 59 and pending() == 8, "Missed crash window")
    require(meter.read_batch(driver, archive) == rows, "Destination did not commit")
    require("Inserted 0, replayed 8" in call("sync"), "Uncertain commit not reconciled")
    verify()
    call("sync")
    verify()
    print("PASS process exit after commit, eight receipts restored without duplicates")

    changed = root / "conflict.csv"
    with changed.open("w", newline="") as out:
        csv.writer(out).writerows([meter.COLUMNS, (*rows[0][:3], 14, "OK")])
    call("add", "--input", changed, error="Conflicting queue")
    verify()
    query(archive, "UPDATE Reading SET Microvolts=12 WHERE Seq=1")
    call("sync", error="Conflicting archive")
    query(archive, "UPDATE Reading SET Microvolts=? WHERE Seq=1", (rows[0][3],))
    verify()
    query(archive, "DELETE FROM Reading WHERE Seq=8")
    call("sync", error="acknowledged sample is missing")
    query(archive, "INSERT INTO Reading VALUES (?,?,?,?,?)", rows[-1])
    verify()
    print("PASS conflicting source, conflicting archive and lost receipt data refused")

    # Reuse the same full fixture in a new run to check identity independent of content.
    original = archive
    home = root / "watch"
    archive, queue = home / "meter.db", home / "queue.db"
    call("init")
    absent = home / "offline.db"
    archive.rename(absent)
    (home / "inbox/01.csv").write_bytes(sample.read_bytes())
    log = root / "watch.log"
    with service([sys.executable, "-B", SCRIPT, "--driver", driver, "watch", home], log) as proc:
        wait_for(proc, log, lambda: "Retry in" in log.read_text(errors="replace"))
        require(pending() == 8 and not archive.exists(), "Missing destination recreated")
        absent.rename(archive)
        wait_for(proc, log, lambda: pending() == 0)
        verify()
    archive.rename(absent)
    archive.write_bytes(original.read_bytes())
    call("sync", error="different run")
    require(archive.read_bytes() == original.read_bytes(), "Foreign archive changed")
    print("PASS missing destination, automatic recovery, unrelated archive refused")

    home = root / "swapped"
    archive, queue = home / "meter.db", home / "queue.db"
    call("init")
    call("add")
    archive.write_bytes(queue.read_bytes())
    call("sync", error="MeterRun")
    require(pending() == 8, "Queue copy accepted as archive")
    queue.write_bytes(original.read_bytes())
    call("add", error="original queue.db")
    require(queue.read_bytes() == original.read_bytes(), "Archive used as queue")
    print("PASS swapped files rejected before writes and acknowledgement")

    home = root / "limit"
    archive, queue = home / "meter.db", home / "queue.db"
    call("init")

    def batch(first, last):
        with changed.open("w", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(meter.COLUMNS)
            for seq in range(first, last + 1):
                writer.writerow((seq, *rows[0][1:]))

    batch(1, 127)
    call("add", "--input", changed)
    batch(128, 129)
    call("add", "--input", changed, error="Run full")
    require(pending() == 127, "Partial batch survived the queue limit")
    batch(128, 128)
    call("add", "--input", changed)
    call("sync")
    require(len(meter.read_batch(driver, archive)) == 128, "Wrong queue capacity")
    print("PASS 128 rows and atomic refusal of over-capacity batch")

    home = root / "locked"
    archive, queue = home / "meter.db", home / "queue.db"
    call("init")
    with closing(sqlite3.connect(archive)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        log = root / "busy.log"
        with service([sys.executable, "-B", SCRIPT, "--driver", driver, "watch", home], log) as proc:
            for name, part in (("01", rows[:4]), ("02", rows[4:])):
                tmp = home / "inbox/upload.part"
                with tmp.open("w", newline="") as stream:
                    csv.writer(stream).writerows([meter.COLUMNS, *part])
                tmp.rename(tmp.with_name(name + ".csv"))
                wait_for(proc, log, lambda: pending() == len(part) * int(name))
            wait_for(proc, log, lambda: "Retry in" in log.read_text(errors="replace"))
            lock.rollback()
            wait_for(proc, log, lambda: pending() == 0)
            verify()
    print("PASS writer lock, two input files, automatic retry")
    return archive, rows


def check_endpoints(root, driver, archive, rows):
    from pymodbus.client import ModbusTcpClient
    from modbus.loopback import decode

    sys.path.insert(0, str(SCADA / "ignition"))
    from meter_history import latest

    def start(mode):
        return service([sys.executable, "-B", SCADA / "serve.py", "--driver", driver,
                        mode, archive], log)

    before = archive.read_bytes()
    log = root / "service.log"
    with start("http") as proc:
        wait_for(proc, log, lambda: "Ready http" in log.read_text(errors="replace"))
        with closing(http.client.HTTPConnection("127.0.0.1", 18881, timeout=5)) as conn:
            conn.request("GET", "/meter/history")
            response = conn.getresponse()
            body = response.read().decode("utf-8")
            require(response.status == 200 and json.loads(body) == [
                dict(zip(meter.COLUMNS, row)) for row in rows], "HTTP history differs")
            require(latest(body) == ["CH1 #6 2025-01-01T00:00:05Z 0.000000 V OK",
                                     "CH2 #8 2025-01-01T00:00:07Z No reading MISSING"],
                    "Ignition conversion")
            conn.request("GET", "/")
            require(conn.getresponse().status == 404, "Unexpected HTTP route")
    with start("modbus") as proc:
        wait_for(proc, log, lambda: "Ready Modbus" in log.read_text(errors="replace"))
        with closing(ModbusTcpClient("127.0.0.1", port=15020, timeout=3, retries=0)) as client:
            require(client.connect(), "No simulator")
            reply = client.read_input_registers(0, count=20, device_id=1)
            require(not reply.isError(), str(reply))
            words = reply.registers
            require(decode(words[:10]) == rows[5] and decode(words[10:]) == rows[7],
                    "Wrong channel slots")
            attrs = (SCADA / "openscada/attributes-verification-pending.txt").read_text().splitlines()
            fields = [line.split(":") for line in attrs]
            require([line[:3] for line in fields] == [["RI_u2", str(i), "r"] for i in range(20)],
                    "OpenSCADA map")
            mapped = dict(zip((line[3] for line in fields), words))
            require(len(mapped) == 20 and mapped["ch1Valid"] == 1 and mapped["ch2Valid"] == 0,
                    "Missing quality word")
    require(archive.read_bytes() == before, "Snapshot service changed archive")
    print("PASS HTTP, Ignition conversion, FC04 and OpenSCADA word offsets")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default=meter.DRIVER, help="Registered name or absolute library")
    parser.add_argument("--loopback", action="store_true", help="Use PyModbus and local HTTP")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cis queue ") as folder:
        root = Path(folder)
        archive, rows = exercise(root, args.driver, args.loopback)
        if args.loopback:
            check_endpoints(root, args.driver, archive, rows)
    print("PASS collector")


if __name__ == "__main__":
    main()
