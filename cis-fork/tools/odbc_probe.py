#!/usr/bin/env python3
"""Check a trusted SQLite ODBC driver using only synthetic data. Print one JSON report."""
import argparse
from contextlib import closing
from enum import Enum
import json
from pathlib import Path
import platform
import re
import sqlite3
import struct
import sys
import sysconfig
import tempfile
from zipfile import ZipFile, ZipInfo

DEFAULT_DRIVER = "SQLite3 ODBC Driver (CIS fork)"
VERSION = r"[0-9]{1,6}(?:\.[0-9]{1,6}){1,4}"
PACKAGE = VERSION + r"(?:-(?:alpha|beta|rc|test)(?:\.[0-9]{1,12}){1,4})?"
REVISION = r"(?:[a-f0-9]{40}|[a-f0-9]{64})"
ARCH = r"win32|amd64|x86_64|i[3-6]86|arm64|aarch64|armv7l|riscv64"
SQLSTATE = r"(?:[0-9]{2}|HY|IM|S1)[A-Z0-9]{3}"
SAMPLE = ("Резистор Ω 日本語 한글 العربية", 9007199254740993)

# Only these fields can leave the probe. New internal data is private by default.
FLAGS = {
    "ok", "step_api_requested", "provider_available", "connected", "transactions",
    "sqlite", "identity_functions", "revision_matches", "catalog", "unicode",
    "bigint_exact", "commit", "updated", "rollback", "cleanup",
}
FORMATS = {
    "architecture": ARCH, "python_version": VERSION, "provider_version": VERSION,
    "manager_version": VERSION, "driver_version": VERSION, "driver_odbc_version": VERSION,
    "dbms_version": VERSION, "sqlite_version": VERSION, "package_version": PACKAGE,
    "revision": REVISION, "sqlstate": SQLSTATE,
}


class Stage(Enum):
    """Fixed labels for the local summary. Never use exception or driver text."""
    PROVIDER = "Load pyodbc"
    CONNECT = "Connect to memory"
    INVENTORY = "Read versions and capabilities"
    FILE = "Create and open the temporary database"
    COLUMNS = "Read columns (SQLColumns)"
    KEYS = "Read primary keys (SQLPrimaryKeys)"
    CATALOG = "Compare catalog results"
    VALUES = "Write and read Unicode and integer values"
    COMMIT = "Commit and verify with SQLite"
    ROLLBACK = "Update, roll back and verify with SQLite"
    CLEANUP = "Close handles and remove temporary data"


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
    parser.add_argument("--issue-zip", action="store_true",
                        help="Save a new local ZIP in the current directory for review. No upload.")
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


def public_report(report):
    result = {}
    for key, value in report.items():
        if key in FLAGS:
            result[key] = value if type(value) is bool else None
        elif key in FORMATS:
            result[key] = allowed(value, FORMATS[key])
        elif key == "process_bits" and type(value) is int and value in (32, 64):
            result[key] = value
    return result


def summary(report, file_requested, stage):
    family = {"win32": "Windows", "linux": "Linux", "darwin": "macOS"}.get(sys.platform, "Other")
    result = "PASS" if report["ok"] else "FAIL"
    scope = "Memory and temporary file" if file_requested else "Memory only"
    lines = [
        f"SQLite ODBC probe   {result}", f"Python platform     {family}",
        f"Requested checks    {scope}", "",
        "This describes the probe process. Other applications can load a different driver.",
        "Missing fields indicate unavailable or unreached checks.", "",
    ]
    if not report["ok"]:
        if isinstance(stage, Stage):
            lines.append(f"Last operation      {stage.value}")
        if not report.get("provider_available"):
            lines.append("Check pyodbc in this Python environment.")
        elif not report.get("connected"):
            lines.append("Check the driver name, registration and process bitness.")
        elif report.get("revision_matches") is False:
            lines.append("The loaded revision did not match the requested revision.")
        if report.get("cleanup") is False:
            lines.append("Temporary database cleanup was not confirmed.")
    for key in sorted(report):
        value = report[key]
        lines.append(f"{key:22}  {value if value is not None else 'unavailable'}")
    return "\n".join(lines) + "\n"


def write_issue_zip(report, payload, file_requested, stage):
    # Use only generated strings. Never scan the working directory or add file metadata.
    output = tempfile.NamedTemporaryFile(dir=".", prefix="sqliteodbc-report-", suffix=".zip",
                                         delete=False)
    try:
        with output, ZipFile(output, "w") as archive:
            archive.writestr(ZipInfo("report.json"), payload + "\n")
            archive.writestr(ZipInfo("summary.txt"), summary(report, file_requested, stage))
    except Exception:
        Path(output.name).unlink(missing_ok=True)
        raise
    return Path(output.name).name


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
    report["_stage"] = Stage.CONNECT
    with closing(connect(odbc, args, ":memory:", True)) as db, closing(db.cursor()) as cur:
        report["connected"] = True
        report["_stage"] = Stage.INVENTORY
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
        report["_stage"] = Stage.CLEANUP


def independent_read(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as reader:
        return reader.execute("SELECT label, code FROM Probe").fetchall() == [SAMPLE]


def self_test(odbc, args, report):
    report["_stage"] = Stage.FILE
    report["cleanup"] = False
    work = tempfile.TemporaryDirectory(prefix="cis-probe-")
    try:
        with work as folder:
            path = Path(folder).resolve() / "probe.db"
            path.touch(exist_ok=False)
            with closing(sqlite3.connect(path)) as setup:
                setup.execute("CREATE TABLE Probe(id INTEGER PRIMARY KEY, label VARCHAR(80), code BIGINT)")
            with closing(connect(odbc, args, str(path), False)) as db, closing(db.cursor()) as cur:
                report["_stage"] = Stage.COLUMNS
                columns = [r.column_name for r in cur.columns(table="Probe")]
                report["_stage"] = Stage.KEYS
                keys = [r.column_name for r in cur.primaryKeys(table="Probe")]
                report["_stage"] = Stage.CATALOG
                check(report, "catalog", columns == ["id", "label", "code"] and keys == ["id"])
                report["_stage"] = Stage.VALUES
                cur.execute("INSERT INTO Probe VALUES(1,?,?)", SAMPLE)
                row, = cur.execute("SELECT label, code FROM Probe").fetchall()
                check(report, "unicode", row[0] == SAMPLE[0])
                check(report, "bigint_exact", type(row[1]) is int and row[1] == SAMPLE[1])
                report["_stage"] = Stage.COMMIT
                db.commit()
                check(report, "commit", independent_read(path))
                report["_stage"] = Stage.ROLLBACK
                cur.execute("UPDATE Probe SET label='changed', code=0 WHERE id=1")
                check(report, "updated", cur.execute("SELECT code FROM Probe").fetchval() == 0)
                db.rollback()
                check(report, "rollback", independent_read(path))
                report["_stage"] = Stage.CLEANUP
    finally:
        report["cleanup"] = not Path(work.name).exists()


def run(args, report):
    report["step_api_requested"] = args.step_api
    report["_stage"] = Stage.PROVIDER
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
        state = allowed(exc.args[0] if exc.args else None, SQLSTATE)
        if state:
            report["sqlstate"] = state
        raise


def main(argv):
    report = {"ok": False, "process_bits": 8 * struct.calcsize("P"),
              "python_version": allowed(platform.python_version())}
    args = None
    try:
        report["architecture"] = sysconfig.get_platform().lower().split("-")[-1]
        args = arguments(argv)
        run(args, report)
        report["ok"] = True
        code = 0
    except ValueError:
        code = 2
    except Exception:
        code = 1
    stage = report.pop("_stage", None)
    report = public_report(report)
    payload = json.dumps(report, sort_keys=True)
    print(payload)
    if args and args.issue_zip:
        try:
            name = write_issue_zip(report, payload, args.self_test, stage)
        except Exception:
            print("Could not save the ZIP. Check free space and try a writable folder.", file=sys.stderr)
            return 3
        print(f"Saved {name} in the current directory. Review it before sharing.", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
