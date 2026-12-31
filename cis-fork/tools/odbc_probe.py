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
    CAPABILITIES = "Check native ODBC capabilities"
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
    parser.add_argument("--capabilities", action="store_true",
                        help="Compare isolated ODBC 3.8 manager W and ANSI calls in memory")
    parser.add_argument("--direct-library", help="Also call this trusted absolute driver library directly "
                        "(requires --capabilities, bypasses the manager)")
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
    if args.direct_library is not None:
        validate(args.direct_library)
        path = Path(args.direct_library)
        if not args.capabilities or not path.is_absolute() or not path.is_file():
            parser.error("trusted driver library")
        if sys.platform != "win32" and Path(driver).is_absolute() and not path.samefile(driver):
            parser.error("different libraries")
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
        elif key == "capabilities" and type(value) is dict:
            result[key] = {route: checked_capabilities(route, data) for route, data in value.items()}
    return result


def summary(report, file_requested, stage):
    family = {"win32": "Windows", "linux": "Linux", "darwin": "macOS"}.get(sys.platform, "Other")
    result = "PASS" if report["ok"] else "FAIL"
    if report["ok"] and any(row["status"] != "supported" for row in report.get("capabilities", {}).values()):
        result = "COMPLETED WITH DIFFERENCES"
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
        if key == "capabilities":
            lines.append("A successful connection does not guarantee all optional features.")
            lines.append("All name and diagnostic measurements below are byte counts.")
            for route, fields in value.items():
                lines.append(f"ODBC 3.8 {route}   {fields['status']}")
                for name, item in sorted(fields.items()):
                    if name != "status":
                        lines.append(f"  {name:24}  {item}")
            continue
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


# A capability worker is disposable. Its process may load a different native
# library, block in a manager, or print arbitrary bytes. Only fixed fields cross
# the boundary. Never put the input, driver diagnostics or stderr in the ZIP.
ROUTES = ("manager_w", "manager_a", "direct_w")
FUNCTION_IDS = (5, 6, 45, 1010, 1022)
FUNCTION_KEYS = {f"{kind}_{i}" for kind in ("function", "bitmap") for i in (*FUNCTION_IDS, 1550)}
MEASUREMENTS = {
    "table_limit", "column_limit", "identifier_limit", "async_mode",
    "name_expected", "name_null", "name_short", "name_full",
    "diag_expected", "diag_null", "diag_short", "diag_full",
}
CASES = ("load", "connection", "identity", "functions", "info", "name", "diag", "statement_cancel", "release")
OUTCOMES = {"supported", "unsupported", "unavailable", "failed", "not_tested",
            "wide_length", "wide_length_missing_nul", "different"}
LABELS = {
    "reason": {"timeout", "worker_exit", "bad_result", "native_call"},
    "name_check": {"wide_control", "null", "short", "full", "lengths"},
    "diag_check": {"wide_control", "null", "short", "full", "lengths"},
    "cancel_check": {"enable", "execute", "request", "completion", "reuse"},
    "cancel_api": {"SQLCancelHandle"},
    "platform": {"windows", "wine", "linux"},
    "function_1022": {"HY095"},
    "function_1550": {"HY095"},
}
TOOL = Path(__file__).resolve()


def capability_status(result):
    values = [result[key] for key in CASES]
    for status in ("failed", "unavailable", "unsupported"):
        if status in values:
            return status
    if any(v not in ("supported", "not_tested") for v in values):
        return "different"
    return "supported"


def checked_capabilities(route, result):
    """Validate the complete child record before printing or archiving any part."""
    if route not in ROUTES or type(result) is not dict:
        raise ValueError()
    if result.get("status") not in {"supported", "different", "unsupported", "unavailable", "failed"}:
        raise ValueError()
    if result["status"] != "failed":
        if not set(CASES).issubset(result) or result["status"] != capability_status(result):
            raise ValueError()
        if result["load"] != "unavailable":
            if result.get("connected") is not True or result.get("connection_cancel") != "not_tested":
                raise ValueError()
            if any(result[key] == "not_tested" for key in CASES if key != "identity"):
                raise ValueError()
    for key, value in result.items():
        if key in MEASUREMENTS:
            valid = type(value) is int and 0 <= value <= 65535
        elif key in ("connected", "reuse", "diag_terminated", "revision_matches", "cancel_handle_export"):
            valid = type(value) is bool
        elif key in ("sqlstate", "manager_version_state", "cancel_state", "completion"):
            valid = allowed(value, SQLSTATE)
        elif key in ("driver_odbc_version", "manager_version"):
            valid = allowed(value)
        elif key in LABELS or key in FUNCTION_KEYS or key in CASES or key in ("status", "connection_cancel"):
            options = LABELS.get(key, set())
            if key not in LABELS or key in FUNCTION_KEYS:
                options = options | OUTCOMES
            valid = type(value) is str and value in options
        else:
            valid = False
        if not valid:
            raise ValueError()
    return result


def isolated_route(route, args, revision):
    import subprocess

    request = dict(route=route, driver=args.driver, step=args.step_api, revision=revision,
                   library=args.direct_library if route == "direct_w" else None)
    command = [sys.executable, "-I", "-B", "-X", "utf8", "-c",
               "import runpy,sys; runpy.run_path(sys.argv[1])['capability_worker']()", str(TOOL)]
    try:
        child = subprocess.run(command, input=json.dumps(request).encode("ascii"),
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15)
        if child.returncode:
            return {"status": "failed", "reason": "worker_exit"}
        return checked_capabilities(route, json.loads(child.stdout))
    except subprocess.TimeoutExpired:
        return {"status": "failed", "reason": "timeout"}
    except (ValueError, TypeError, OSError, RecursionError):
        return {"status": "failed", "reason": "bad_result"}


def capabilities(args, report):
    report["_stage"] = Stage.CAPABILITIES
    results = report["capabilities"] = {}
    for route in ROUTES:
        if route == "direct_w" and not args.direct_library:
            continue
        results[route] = isolated_route(route, args, report.get("revision"))
    if any(r["status"] == "failed" for r in results.values()):
        raise RuntimeError()


def capability_worker():
    """One ODBC 3.8 connection per process. The parent enforces the deadline."""
    request = json.load(sys.stdin)
    result = dict.fromkeys(CASES, "not_tested")
    result.update(status="failed", connection_cancel="not_tested", connected=False)
    try:
        native_capabilities(request, result)
    except Exception:
        result["status"] = "failed"
        result["reason"] = "native_call"
    print(json.dumps(result))


def native_capabilities(request, out):
    import ctypes as C
    from contextlib import contextmanager

    route = request["route"]
    direct, wide = route == "direct_w", route != "manager_a"
    windows = sys.platform == "win32"
    out["load"] = "failed"
    library = request["library"] if direct else ("odbc32.dll" if windows else "libodbc.so.2")
    if not (windows or sys.platform.startswith("linux")):
        out["load"] = out["status"] = "unavailable"
        return
    if direct and not (Path(library).is_absolute() and Path(library).is_file()):
        raise ValueError()
    lib = C.WinDLL(library) if windows else C.CDLL(library)
    out["platform"] = "linux"
    if windows:
        out["platform"] = "wine" if hasattr(C.WinDLL("ntdll.dll"), "wine_get_version") else "windows"
    P, S, U, I = C.c_void_p, C.c_short, C.c_ushort, C.c_int
    ENV, DBC, STMT = 1, 2, 3

    def fn(name, *types):
        call = getattr(lib, name)
        call.argtypes, call.restype = types, S
        return call

    def text(value):
        return C.create_string_buffer((value + "\0").encode("utf-16-le" if wide else
                                                           ("mbcs" if windows else "utf-8"), "strict"))

    def require(ok):
        if not ok:
            raise RuntimeError()

    suffix = "W" if wide else ""
    alloc = fn("SQLAllocHandle", S, P, P)
    free = fn("SQLFreeHandle", S, P)
    set_env = fn("SQLSetEnvAttr", P, I, P, I)
    connect_native = fn("SQLDriverConnect" + suffix, P, P, P, S, P, S, P, U)
    disconnect = fn("SQLDisconnect", P)
    record = fn("SQLGetDiagRecW", S, P, S, P, P, P, S, P)
    functions = fn("SQLGetFunctions", P, U, P)
    info = fn("SQLGetInfo" + suffix, P, U, P, S, P)
    execute = fn("SQLExecDirect" + suffix, P, P, I)
    fetch = fn("SQLFetch", P)
    data = fn("SQLGetData", P, U, S, P, C.c_ssize_t, P)
    out["load"] = "supported"

    @contextmanager
    def handle(kind, parent):
        value = P()
        require(alloc(kind, parent, C.byref(value)) in (0, 1) and value.value)
        try:
            yield value
        finally:
            if free(kind, value) not in (0, 1):
                out["release"] = "failed"
                raise RuntimeError()

    def diagnostic(kind, target):
        code, message, length = C.create_string_buffer(12), C.create_string_buffer(4096), S()
        require(record(kind, target, 1, code, None, message, 2048, C.byref(length)) == 0)
        require(0 <= length.value < 2048)
        return code.raw[:10].decode("utf-16-le"), message.raw[:2 * length.value].decode("utf-16-le")

    def discovery(db):
        out["functions"] = "failed"
        bits = (U * 250)()
        require(functions(db, 999, bits) == 0)
        for token in FUNCTION_IDS + ((1550,) if windows else ()):
            flag = U(65535)
            rc = functions(db, token, C.byref(flag))
            bitmap = bool(bits[token >> 4] & (1 << (token & 15)))
            out[f"bitmap_{token}"] = "supported" if bitmap else "unsupported"
            if rc == -1 and not direct and token in (1022, 1550):
                state, _ = diagnostic(DBC, db)
                require(state == "HY095" and (token == 1022 or windows))
                out[f"function_{token}"] = state
                out["functions"] = "different"
            else:
                require(rc == 0 and flag.value in (0, 1))
                out[f"function_{token}"] = "supported" if flag.value else "unsupported"
                require(bool(flag.value) == bitmap)
        if out["functions"] != "different":
            out["functions"] = "supported"

    def information(db):
        out["info"] = "failed"
        for token, field in ((35, "table_limit"), (30, "column_limit"),
                             (10005, "identifier_limit"), (10021, "async_mode")):
            buf, length = C.create_string_buffer(16), S(-1)
            size = 4 if token == 10021 else 2
            require(info(db, token, buf, len(buf), C.byref(length)) == 0 and length.value == size)
            out[field] = int.from_bytes(buf.raw[:size], sys.byteorder)
        for token, field in ((77, "driver_odbc_version"), (171, "manager_version")):
            if direct and token == 171:
                continue
            buf, length = C.create_string_buffer(128), S(-1)
            rc = info(db, token, buf, len(buf), C.byref(length))
            if token == 171 and rc == -1:
                state, _ = diagnostic(DBC, db)
                out["manager_version_state"] = state
                require(state in ("HYC00", "HY096", "IM001"))
                out["info"] = "unsupported"
                return
            require(rc == 0 and 0 < length.value < len(buf))
            value = buf.raw[:length.value].decode("utf-16-le" if wide else "ascii")
            require(allowed(value))
            out[field] = value
        out["info"] = "supported"

    def identity(db):
        rev = request["revision"]
        if not rev:
            return
        out["identity"] = "failed"
        with handle(STMT, db) as st:
            require(execute(st, text("SELECT cis_driver_revision()"), -3) in (0, 1) and fetch(st) == 0)
            buf, size = C.create_string_buffer(80), C.c_ssize_t(-1)
            require(data(st, 1, 1, buf, len(buf), C.byref(size)) == 0)
            out["revision_matches"] = size.value == len(rev) and buf.value == rev.encode("ascii")
            require(out["revision_matches"])
        out["identity"] = "supported"

    def boundaries(st, case, value):
        # Always check the Unicode control on the same handle before ANSI.
        require(value.isascii() and 3 < len(value) < 2000)
        out[case] = "failed"
        for use_w in ((True,) if wide else (True, False)):
            # Never report the wide control's measurements as ANSI values.
            measured = out if use_w == wide else {}
            unit = 2 if use_w else 1
            encoded = value.encode("utf-16-le" if use_w else "ascii")
            size = len(encoded)
            short = 3 if case == "diag" else len(value)
            measurements = {}
            measured[case + "_expected"] = size
            for key, cap in (("null", 0), ("short", short * unit), ("full", size + unit)):
                out[case + "_check"] = key if use_w == wide else "wide_control"
                raw = C.create_string_buffer(b"\xa5" * (cap + 16), cap + 16)
                dest, length = (raw if cap else None), S(-1)
                end = "W" if use_w else ""
                if case == "name":
                    field = fn("SQLColAttribute" + end, P, U, U, P, S, P, P)
                    numeric = C.c_ssize_t()
                    rc = field(st, 1, 1011, dest, cap, C.byref(length), C.byref(numeric))
                else:
                    field = fn("SQLGetDiagField" + end, S, P, S, S, P, S, P)
                    rc = field(STMT, st, 1, 6, dest, cap, C.byref(length))
                require(raw.raw[cap:] == b"\xa5" * 16)
                require(0 <= length.value < 32768)
                measurements[key] = length.value
                measured[case + "_" + key] = length.value
                if key == "null":
                    require(rc in ((0, 1) if case == "diag" else (0,)))
                elif key == "short":
                    require(rc == 1)
                    if case == "name":
                        require(diagnostic(STMT, st)[0] == "01004")
                    terminated = raw.raw[:cap] == encoded[:cap - unit] + bytes(unit)
                    if case == "diag":
                        measured["diag_terminated"] = terminated
                    require(terminated or (case == "diag" and not use_w and not windows
                                           and raw.raw[:cap] == encoded[:cap]))
                else:
                    require(rc == 0 and raw.raw[:cap] == encoded + bytes(unit) and length.value == size)
            out[case + "_check"] = "lengths" if use_w == wide else "wide_control"
            pair = measurements["null"], measurements["short"]
            if pair == (size, size) and terminated:
                status = "supported"
            elif use_w or out["platform"] == "wine":
                raise RuntimeError()
            elif case == "diag" and not windows and not terminated and pair == (2 * size, size):
                status = "wide_length_missing_nul"
            elif terminated and (
                (case == "name" and pair == (2 * size, 2 * size)) or
                (case == "diag" and windows and all(n in (size, 2 * size) for n in pair))
            ):
                status = "wide_length"
            else:
                raise RuntimeError()
        del out[case + "_check"]
        out[case] = status

    def cancellation(db):
        import time
        out["statement_cancel"] = "failed"
        out["cancel_handle_export"] = hasattr(lib, "SQLCancelHandle")
        if not out["cancel_handle_export"]:
            out["statement_cancel"] = "unavailable"
            return
        if out.get("async_mode") == 0:
            out["statement_cancel"] = "unsupported"
            return
        cancel = fn("SQLCancelHandle", S, P)
        change = fn("SQLSetStmtAttr" + suffix, P, I, P, I)
        with handle(STMT, db) as st:
            out["cancel_check"] = "enable"
            # A streaming SELECT may defer all work until fetch. Force the
            # finite calculation into SQLExecDirect in both StepAPI modes.
            require(execute(st, text("CREATE TEMP TABLE cap_cancel(n)"), -3) == 0)
            require(change(st, 4, P(1), 0) in (0, 1))
            slow = text("WITH RECURSIVE t(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM t "
                        "WHERE n<18000000) INSERT INTO temp.cap_cancel SELECT sum(n) FROM t")
            out["cancel_check"] = "execute"
            require(execute(st, slow, -3) == 2)
            time.sleep(0.02)
            out["cancel_api"] = "SQLCancelHandle"
            out["cancel_check"] = "request"
            rc = cancel(STMT, st)
            if rc == -1:
                out["cancel_state"] = diagnostic(STMT, st)[0]
            require(rc in (0, 1))
            # Keep the same argument buffer alive through the last poll.
            out["cancel_check"] = "completion"
            rc = 2
            while rc == 2:
                time.sleep(0.005)
                rc = execute(st, slow, -3)
            require(rc == -1)
            state, _ = diagnostic(STMT, st)
            out["completion"] = state
            require(state == "HY008")
            out["cancel_check"] = "reuse"
            require(change(st, 4, None, 0) in (0, 1))
            require(execute(st, text("SELECT 42 + count(*) FROM temp.cap_cancel"), -3) == 0 and fetch(st) == 0)
            value, size = I(), C.c_ssize_t(-1)
            require(data(st, 1, 4, C.byref(value), 4, C.byref(size)) == 0)
            require(size.value == 4 and value.value == 42)
            out["reuse"] = True
        del out["cancel_check"]
        out["statement_cancel"] = "supported"

    def exercise(db):
        identity(db)
        # Separate discovery from behavior even when an optional call fails.
        operations = {"functions": discovery, "info": information, "statement_cancel": cancellation}
        for case in ("functions", "info", "name", "diag", "statement_cancel"):
            try:
                if case in operations:
                    operations[case](db)
                    continue
                with handle(STMT, db) as st:
                    if case == "name":
                        require(execute(st, text("SELECT 42 AS ColumnABCDEF"), -3) == 0)
                        boundaries(st, case, "ColumnABCDEF")
                    else:
                        require(execute(st, text("SELECT * FROM probe_missing_table"), -3) == -1)
                        state, msg = diagnostic(STMT, st)
                        require("probe_missing_table" in msg)
                        boundaries(st, case, msg)
            except Exception:
                out[case] = "failed"

    out["connection"] = "failed"
    driver = request["driver"]
    prefix = "" if direct else "Driver=" + (driver if driver.startswith("/") else "{" + driver + "}") + ";"
    connection = text(prefix + "Database=:memory:;NoWCHAR=0;CatalogMode=Standard;StepAPI="
                      + str(int(request["step"])) + ";")
    with handle(ENV, None) as env:
        require(set_env(env, 200, P(380), 0) in (0, 1))
        with handle(DBC, env) as db:
            if connect_native(db, None, connection, -3, None, 0, None, 0) not in (0, 1):
                out["sqlstate"] = diagnostic(DBC, db)[0]
                raise RuntimeError()
            out.update(connected=True, connection="supported")
            try:
                exercise(db)
            except Exception:
                # An identity mismatch stops all remaining experiments.
                if out["identity"] != "failed":
                    raise
            finally:
                if disconnect(db) not in (0, 1):
                    out["release"] = "failed"
                    raise RuntimeError()
    if out["release"] != "failed":
        out["release"] = "supported"
    out["status"] = capability_status(out)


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
        if args.capabilities:
            capabilities(args, report)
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
