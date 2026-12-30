"""Offline failure and disclosure tests. Real manager checks use the standalone probe."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

PROBE = Path(__file__).resolve().parents[1] / "tools" / "odbc_probe.py"
main = runpy.run_path(str(PROBE))["main"]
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

    def invoke(self, *args, code=1):
        out, err = StringIO(), StringIO()
        with patch.dict(sys.modules, pyodbc=self.odbc), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main(list(args)), code)
        self.assertEqual(err.getvalue(), "")
        self.assertNotRegex(out.getvalue(), "secret|Private|SELECT|PWD|DSN")
        report = json.loads(out.getvalue())
        self.assertEqual(report["ok"], code == 0)
        return report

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


if __name__ == "__main__":
    unittest.main()
