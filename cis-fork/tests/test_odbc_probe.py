"""Offline failure and disclosure tests. Real manager checks use the standalone probe."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

PROBE = Path(__file__).resolve().parents[1] / "tools" / "odbc_probe.py"
probe = runpy.run_path(str(PROBE))
main = probe["main"]
PRIVATE = r"C:\Private\DSN=secret;PWD=secret;SELECT label"


class OdbcError(Exception):
    pass


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.odbc = MagicMock(version="5.5.0", Error=OdbcError)
        self.db = self.odbc.connect.return_value
        self.db.getinfo.return_value = PRIVATE
        self.cursor = self.db.cursor.return_value
        self.cursor.execute.return_value.fetchone.side_effect = [("3.55.0",), (PRIVATE, PRIVATE)]

    def capture(self, *args, code=1):
        out, err = StringIO(), StringIO()
        with patch.dict(sys.modules, pyodbc=self.odbc), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main(list(args)), code)
        self.assertNotRegex(out.getvalue() + err.getvalue(), r"secret|Private|SELECT|PWD|DSN|Traceback")
        return out.getvalue(), err.getvalue()

    def invoke(self, *args, code=1):
        stdout, stderr = self.capture(*args, code=code)
        self.assertEqual(stderr, "")
        report = json.loads(stdout)
        self.assertEqual(report["ok"], code == 0)
        return report

    def workspace(self):
        folder = tempfile.TemporaryDirectory(prefix="Private-")
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        return Path(folder.name)

    def archive(self, folder, *args, code=1):
        before = set(folder.iterdir())
        out, err = self.capture("--issue-zip", *args, code=code)
        path, = set(folder.iterdir()) - before
        self.assertRegex(path.name, r"^sqliteodbc-report-[a-z0-9_]+\.zip$")
        self.assertIn(path.name, err)
        self.assertNotIn(str(folder), err)
        with ZipFile(path) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(archive.namelist(), ["report.json", "summary.txt"])
            self.assertEqual(archive.read("report.json").decode(), out)
            self.assertFalse(archive.comment)
            for info in archive.infolist():
                self.assertFalse(info.extra or info.comment)
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
            summary = archive.read("summary.txt").decode()
        if code == 0 and any(v["status"] != "supported" for v in json.loads(out).get("capabilities", {}).values()):
            self.assertIn("COMPLETED WITH DIFFERENCES", summary)
        else:
            self.assertIn("PASS" if code == 0 else "FAIL", summary)
        self.assertNotRegex(summary, r"Private|secret|SELECT|PWD|DSN|Traceback")
        return json.loads(out), summary

    def test_zip_is_opt_in_and_arguments_must_pass_validation(self):
        folder = self.workspace()
        self.invoke(code=0)
        self.invoke("--issue-zip", "--driver", PRIVATE, code=2)
        self.assertEqual(list(folder.iterdir()), [])

    def test_archives_are_new_and_contain_only_public_results(self):
        folder = self.workspace()
        (folder / "secret.log").write_text(PRIVATE)
        report, summary = self.archive(folder, "--driver", "secret", code=0)
        self.assertIn("Memory only", summary)
        self.assertIsNone(report["package_version"])
        self.assertIsNone(report["revision"])
        first = next(folder.glob("*.zip"))
        content = first.read_bytes()
        self.odbc.connect.side_effect = OdbcError("IM002", PRIVATE)
        report, summary = self.archive(folder, "--self-test")
        self.assertEqual(report["sqlstate"], "IM002")
        self.assertIn("IM002", summary)
        self.assertIn("temporary file", summary)
        self.assertNotIn("cleanup", report)
        self.assertEqual(first.read_bytes(), content)
        self.assertEqual((folder / "secret.log").read_text(), PRIVATE)

    def test_archive_without_provider(self):
        self.odbc = None
        report, summary = self.archive(self.workspace())
        self.assertFalse(report["provider_available"])
        self.assertIn("pyodbc", summary)

    def test_metadata_error_names_operation_and_preserves_failure(self):
        self.cursor.primaryKeys.side_effect = OdbcError("HY000", PRIVATE)
        report, summary = self.archive(self.workspace(), "--self-test", "--step-api")
        self.assertTrue(report["step_api_requested"])
        self.assertTrue(report["cleanup"])
        self.assertFalse(report["ok"])
        self.assertEqual(report["sqlstate"], "HY000")
        self.assertIn("SQLPrimaryKeys", summary)
        self.assertNotIn("_stage", report)
        self.assertNotIn("catalog", report)
        self.cursor.primaryKeys.assert_called_once_with(table="Probe")

    def test_no_write_permission(self):
        folder = self.workspace()
        with patch.object(tempfile, "NamedTemporaryFile", side_effect=PermissionError(PRIVATE)):
            out, err = self.capture("--issue-zip", code=3)
        self.assertTrue(json.loads(out)["ok"])
        self.assertIn("Could not save", err)
        self.assertEqual(list(folder.iterdir()), [])

    def test_partial_zip_removed_and_probe_result_preserved(self):
        folder = self.workspace()
        with patch.object(ZipFile, "writestr", side_effect=OSError(PRIVATE)):
            out, err = self.capture("--issue-zip", code=3)
        self.assertTrue(json.loads(out)["ok"])
        self.assertIn("writable folder", err)
        self.assertEqual(list(folder.iterdir()), [])

    def test_public_fields_reject_unexpected_types_and_future_keys(self):
        safe = probe["public_report"]({"ok": False, "new": PRIVATE, "commit": PRIVATE,
                                       "driver_version": PRIVATE, "architecture": PRIVATE,
                                       "process_bits": PRIVATE, "sqlstate": "HY000\n" + PRIVATE})
        self.assertEqual(safe, {"ok": False, "commit": None, "driver_version": None,
                                "architecture": None, "sqlstate": None})

    def test_reject_credentials_and_unknown_options(self):
        for arg in (["--driver", PRIVATE], ["--dsn", PRIVATE], ["--expect-revision", PRIVATE]):
            self.invoke(*arg, code=2)
        self.odbc.connect.assert_not_called()

    def test_missing_provider(self):
        self.odbc = None
        self.assertFalse(self.invoke()["provider_available"])

    def test_only_sqlstate_survives(self):
        self.odbc.connect.side_effect = OdbcError("IM002", PRIVATE)
        self.assertEqual(self.invoke("--driver", "secret")["sqlstate"], "IM002")
        self.odbc.connect.side_effect = OdbcError(PRIVATE)
        self.assertNotIn("sqlstate", self.invoke())

    def test_memory_only_and_filtered_versions(self):
        result = self.invoke("--driver", "secret", code=0)
        self.assertIn("Database=:memory:;", self.odbc.connect.call_args.args[0])
        self.assertEqual(self.odbc.connect.call_count, 1)
        self.assertIsNone(result["driver_version"])
        self.assertIsNone(result["revision"])
        self.assertTrue(result["identity_functions"])

    def test_missing_functions(self):
        self.cursor.execute.return_value.fetchone.side_effect = [("3.55.0",), OdbcError("HY000", PRIVATE)]
        self.assertFalse(self.invoke(code=0)["identity_functions"])

    def test_wrong_build_stops_before_file(self):
        self.cursor.execute.return_value.fetchone.side_effect = [("3.55.0",), ("0.13.0", "a"*40)]
        result = self.invoke("--expect-revision", "b"*40, "--self-test")
        self.assertFalse(result["revision_matches"])
        self.assertEqual(self.odbc.connect.call_count, 1)

    def test_file_error_removes_database_and_journal(self):
        files = []

        def connect(attributes, **kwargs):
            if ":memory:" in attributes:
                return self.db
            path = Path(attributes.split("Database=")[1].split(";")[0])
            self.assertTrue(path.exists())
            path.with_suffix(".db-journal").touch()
            files.append(path)
            raise OdbcError("HY000", PRIVATE)

        self.odbc.connect.side_effect = connect
        with tempfile.TemporaryDirectory() as folder, patch.object(tempfile, "tempdir", folder):
            report = self.invoke("--self-test")
            self.assertTrue(report["cleanup"])
            self.assertEqual(len(files), 1)
            self.assertEqual(list(Path(folder).iterdir()), [])


    def test_explicit_library_only(self):
        with patch("subprocess.run") as child:
            for argv in (["--direct-library", str(PROBE)],
                         ["--capabilities", "--direct-library", "relative.dll"],
                         ["--capabilities", "--direct-library", str(PROBE.with_suffix(".absent"))]):
                self.invoke(*argv, code=2)
            if sys.platform != "win32":
                self.invoke("--capabilities", "--driver", str(Path(__file__).absolute()),
                            "--direct-library", str(PROBE), code=2)
            self.odbc.connect.assert_not_called()
            self.assertNotIn("capabilities", self.invoke(code=0))
            child.assert_not_called()

    @staticmethod
    def sample(**extra):
        result = dict.fromkeys(probe["CASES"], "supported")
        result.update(status="supported", connected=True, connection_cancel="not_tested",
                      statement_cancel="supported", completion="HY008", reuse=True)
        result.update(extra)
        return result

    @staticmethod
    def outcome(value):
        return subprocess.CompletedProcess([], 0, json.dumps(value).encode("ascii"))

    def test_separate_routes_and_private_zip(self):
        folder = self.workspace()
        different = self.sample(status="different", functions="different", function_1022="HY095",
                                bitmap_1022="supported", name="wide_length", name_null=24, name_full=12)
        with patch("subprocess.run", side_effect=[self.outcome(r) for r in
                   (self.sample(), different, self.sample())]) as child:
            report, summary = self.archive(folder, "--capabilities", "--direct-library", str(PROBE),
                                           "--driver", "secret", code=0)
        self.assertNotIn(str(PROBE), summary)
        self.assertNotIn(str(PROBE), json.dumps(report))
        calls = child.call_args_list
        self.assertEqual(len(calls), 3)
        for route, call in zip(probe["ROUTES"], calls):
            self.assertNotIn("secret", call.args[0])
            self.assertEqual(call.kwargs["stderr"], subprocess.DEVNULL)
            request = json.loads(call.kwargs["input"])
            self.assertEqual(request["route"], route)
            self.assertEqual(request["library"], str(PROBE) if route == "direct_w" else None)
        self.assertTrue(report["ok"])
        self.assertEqual(report["capabilities"]["manager_a"], different)
        self.assertIn("COMPLETED WITH DIFFERENCES", summary)
        self.assertIn("HY095", summary)
        self.assertIn("HY008", summary)

    def test_worker_timeout_and_crash_do_not_hide_connection(self):
        with patch("subprocess.run", side_effect=[subprocess.TimeoutExpired(PRIVATE, 15),
                   subprocess.CompletedProcess([], -11, b"secret")]):
            report = self.invoke("--capabilities")
        self.assertTrue(report["connected"])
        self.assertEqual(report["capabilities"]["manager_a"]["reason"], "worker_exit")
        self.assertEqual(report["capabilities"]["manager_w"]["reason"], "timeout")
        self.assertNotIn("direct_w", report["capabilities"])

    def test_no_worker_after_failed_inventory(self):
        self.odbc.connect.side_effect = OdbcError("IM002", PRIVATE)
        with patch("subprocess.run") as child:
            report = self.invoke("--capabilities", "--direct-library", str(PROBE))
            child.assert_not_called()
        self.assertFalse(report["connected"])
        self.assertNotIn("capabilities", report)

    def test_reject_unexpected_capability_output(self):
        results = [self.sample(unknown=PRIVATE), self.sample(diag=PRIVATE), self.sample(name_short=True),
                   self.sample(name_short=-1), self.sample(completion=PRIVATE),
                   self.sample(statement_cancel="failed"), self.sample(connection_cancel="supported"),
                   self.sample(manager_version=PRIVATE), {"status": "supported"}, None]
        for r in results:
            with self.subTest(r=r), self.assertRaises(ValueError):
                probe["checked_capabilities"]("manager_a", r)
        with patch("subprocess.run", side_effect=[self.outcome(results[0]), self.outcome(self.sample())]):
            report, summary = self.archive(self.workspace(), "--capabilities")
        self.assertEqual(report["capabilities"]["manager_w"]["reason"], "bad_result")
        self.assertEqual(report["capabilities"]["manager_a"]["status"], "supported")
        self.assertIn("Check native ODBC capabilities", summary)

    def test_not_supported_and_not_exported_are_distinct(self):
        unavailable = self.sample(status="unavailable", statement_cancel="unavailable",
                                  cancel_handle_export=False)
        unsupported = self.sample(status="unsupported", statement_cancel="unsupported", async_mode=0)
        for row in (unavailable, unsupported):
            del row["completion"], row["reuse"]
        with patch("subprocess.run", side_effect=[self.outcome(unavailable), self.outcome(unsupported)]):
            report = self.invoke("--capabilities", code=0)
        self.assertEqual(report["capabilities"], {"manager_w": unavailable, "manager_a": unsupported})


if __name__ == "__main__":
    unittest.main()
