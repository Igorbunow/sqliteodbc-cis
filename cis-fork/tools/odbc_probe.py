#!/usr/bin/env python3
"""Check a trusted SQLite ODBC driver using only synthetic data. Print one JSON report."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import platform
import re
import sqlite3
import struct
import sys
import sysconfig
import tempfile

DEFAULT_DRIVER = "SQLite3 ODBC Driver (CIS fork)"
VERSION = r"[0-9]{1,6}(?:\.[0-9]{1,6}){1,4}"
PACKAGE = VERSION + r"(?:-(?:alpha|beta|rc|test)(?:\.[0-9]{1,12}){1,4})?"
REVISION = r"(?:[a-f0-9]{40}|[a-f0-9]{64})"
SAMPLE = ("Резистор Ω 日本語 한글 العربية", 9007199254740993)


class Options(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally echoes unknown arguments, including pasted secrets.
        raise ValueError("invalid arguments")


def arguments(argv):
    parser = Options(prog="odbc_probe.py", description=__doc__, allow_abbrev=False)
    parser.add_argument("--driver", default=DEFAULT_DRIVER,
                        help="Registered driver name or absolute unixODBC library path")
    parser.add_argument("--self-test", action="store_true", help="Also test a disposable file")
    parser.add_argument("--step-api", action="store_true", help="Request StepAPI=1")
    parser.add_argument("--expect-revision", help="Require this full Git commit ID")
    args = parser.parse_args(argv)
    if args.expect_revision is not None and not re.fullmatch(REVISION, args.expect_revision):
        parser.error("revision")
    driver = args.driver
    if sys.platform != "win32" and Path(driver).is_absolute():
        if not Path(driver).is_file():
            parser.error("library")
    elif not re.fullmatch(r"[\w][\w .()+-]*", driver):
        parser.error("name")
    validate(driver)
    return args


def validate(value):
    if not value or value.strip() != value or any(c in ";{}=\0\r\n" for c in value):
        raise ValueError("unsafe attribute")


def allowed(value, pattern=VERSION):
    return value if isinstance(value, str) and re.fullmatch(pattern, value) else None


def check(report, key, ok):
    report[key] = bool(ok)
    if not ok:
        raise RuntimeError(key)


def connect(odbc, args, database, memory):
    validate(database)
    # Keep the driver name distinct from a DSN. Do not accept connection strings.
    driver = args.driver if args.driver.startswith("/") else "{" + args.driver + "}"
    return odbc.connect(f"Driver={driver};Database={database};NoCreat={int(not memory)};"
                        f"NoWCHAR=0;CatalogMode=Standard;StepAPI={int(args.step_api)};",
                        autocommit=memory, timeout=5)


def inventory(odbc, args, report):
    with closing(connect(odbc, args, ":memory:", True)) as db, closing(db.cursor()) as cur:
        report["connected"] = True
        for field, token in (("manager_version", "SQL_DM_VER"), ("driver_version", "SQL_DRIVER_VER"),
                             ("driver_odbc_version", "SQL_DRIVER_ODBC_VER"),
                             ("dbms_version", "SQL_DBMS_VER"), ("transactions", "SQL_TXN_CAPABLE")):
            try:
                value = db.getinfo(getattr(odbc, token))
                report[field] = bool(value) if field == "transactions" else allowed(value)
            except (odbc.Error, AttributeError):
                report[field] = None
        engine, = cur.execute("SELECT sqlite_version()").fetchone()
        report["sqlite_version"] = allowed(engine)
        check(report, "sqlite", report["sqlite_version"] is not None)
        # An older driver can still be checked without the optional functions.
        try:
            package, revision = cur.execute(
                "SELECT cis_driver_version(), cis_driver_revision()").fetchone()
        except odbc.Error:
            report["identity_functions"] = False
        else:
            report["identity_functions"] = True
            report["package_version"] = allowed(package, PACKAGE)
            report["revision"] = allowed(revision, REVISION)
        if args.expect_revision:
            check(report, "revision_matches", report.get("revision") == args.expect_revision)


def independent_read(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader:
        return reader.execute("SELECT label, code FROM Probe").fetchall() == [SAMPLE]


def self_test(odbc, args, report):
    report["cleanup"] = False
    work = tempfile.TemporaryDirectory(prefix="cis-probe-")
    try:
        with work as folder:
            path = Path(folder).resolve() / "probe.db"
            path.touch(exist_ok=False)
            with closing(sqlite3.connect(path)) as setup:
                setup.execute("CREATE TABLE Probe(id INTEGER PRIMARY KEY, label VARCHAR(80), code BIGINT)")
            with closing(connect(odbc, args, str(path), False)) as db, closing(db.cursor()) as cur:
                columns = [r.column_name for r in cur.columns(table="Probe")]
                keys = [r.column_name for r in cur.primaryKeys(table="Probe")]
                check(report, "catalog", columns == ["id", "label", "code"] and keys == ["id"])
                cur.execute("INSERT INTO Probe VALUES(1,?,?)", SAMPLE)
                row, = cur.execute("SELECT label, code FROM Probe").fetchall()
                check(report, "unicode", row[0] == SAMPLE[0])
                check(report, "bigint_exact", type(row[1]) is int and row[1] == SAMPLE[1])
                db.commit()
                check(report, "commit", independent_read(path))
                cur.execute("UPDATE Probe SET label='changed', code=0 WHERE id=1")
                check(report, "updated", cur.execute("SELECT code FROM Probe").fetchval() == 0)
                db.rollback()
                check(report, "rollback", independent_read(path))
    finally:
        report["cleanup"] = not Path(work.name).exists()


def run(argv, report):
    report["architecture"] = allowed(sysconfig.get_platform().lower().split("-")[-1],
                                     r"win32|amd64|x86_64|i[3-6]86|arm64|aarch64|armv7l|riscv64")
    args = arguments(argv)
    report["step_api_requested"] = args.step_api
    report["provider_available"] = False
    import pyodbc
    report["provider_available"] = True
    report["provider_version"] = allowed(pyodbc.version)
    pyodbc.pooling = False
    report["connected"] = False
    try:
        inventory(pyodbc, args, report)
        if args.self_test:
            self_test(pyodbc, args, report)
    except pyodbc.Error as exc:
        state = allowed(exc.args[0] if exc.args else None, r"(?:[0-9]{2}|HY|IM|S1)[A-Z0-9]{3}")
        if state:
            report["sqlstate"] = state
        raise


def main(argv):
    report = {"ok": False, "process_bits": 8 * struct.calcsize("P"),
              "python_version": allowed(platform.python_version())}
    try:
        run(argv, report)
        report["ok"] = True
        code = 0
    except ValueError:
        code = 2
    except Exception:
        code = 1
    print(json.dumps(report, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
