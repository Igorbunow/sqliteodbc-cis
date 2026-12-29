"""Offline tests for SQLite source preparation, using synthetic fixtures."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / "packaging" / "prepare-sqlite.py"


class SourcesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        packaging = self.root / "cis-fork" / "packaging"
        packaging.mkdir(parents=True)
        self.script = packaging / SCRIPT.name
        shutil.copyfile(SCRIPT, self.script)
        self.vendor = self.root / "third_party" / "sqlite"
        self.cache = self.root / "cache"
        self.out = self.root / "out"
        self.data = {"sqlite3.c": b"/* synthetic */\n",
                     "sqlite3.h": b'#define SQLITE_VERSION "3.55.0"\n',
                     "sqlite3ext.h": b"/* extension */\n", "shell.c": b"/* shell */\n"}
        self.cache.mkdir()
        self.archive = self.cache / "sqlite-amalgamation-3550000.zip"
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, data in self.data.items():
                z.writestr("sqlite-amalgamation-3550000/" + name, data)
        self.manifest = {"version": "3.55.0", "archive_directory": "sqlite-amalgamation-3550000",
                         "url": "https://example.invalid/fixture.zip",
                         "archive_sha3_256": hashlib.sha3_256(self.archive.read_bytes()).hexdigest(),
                         "sqlite3_c_sha3_256": hashlib.sha3_256(self.data["sqlite3.c"]).hexdigest(),
                         "files_sha256": {n: hashlib.sha256(d).hexdigest() for n, d in self.data.items()}}
        self.pin = packaging / "sqlite-source.json"
        self.pin.write_text(json.dumps(self.manifest))
        # No actual network or curl invocation is allowed in the fixture.
        self.env = dict(os.environ, SQLITE_CACHE_DIR=str(self.cache), PATH=str(self.root / "no-tools"))

    def run_mode(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(self.script), *map(str, args)],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result

    def assert_sources(self, directory):
        for name, data in self.data.items():
            self.assertEqual((directory / name).read_bytes(), data)

    def test_import_and_offline_build(self):
        self.run_mode("import", "--archive", self.archive)
        shutil.rmtree(self.cache)
        self.run_mode("bundled", "--output", self.out)
        self.assert_sources(self.out)
        self.assertFalse(self.cache.exists())

    def test_missing_bundled_does_not_fallback(self):
        self.run_mode("bundled", "--output", self.out, ok=False)
        self.assertFalse(self.out.exists())

    def test_both_checked_in_profiles(self):
        root = Path(__file__).resolve().parents[2]
        tool = root / 'cis-fork/packaging/prepare-sqlite.py'
        for profile, suffix in [('current', ''), ('windows-xp', '-windows-xp')]:
            dest = self.out / profile
            subprocess.run([sys.executable, '-B', tool, 'bundled', '--profile', profile,
                            '--output', dest], check=True, stdout=subprocess.PIPE)
            for name in ('sqlite3.h', 'sqlite3.c', 'sqlite3ext.h', 'shell.c'):
                self.assertEqual((dest / name).read_bytes(),
                                 (root / 'third_party' / ('sqlite' + suffix) / name).read_bytes())
        self.assertNotEqual((self.out / 'current/sqlite3.h').read_bytes(),
                            (self.out / 'windows-xp/sqlite3.h').read_bytes())

    def test_profile_keeps_default_and_compatibility_sources_separate(self):
        self.run_mode("import")
        pin = self.pin.with_name("sqlite-source-legacy-os.json")
        pin.write_bytes(self.pin.read_bytes())
        profile = ("--profile", "legacy-os")
        self.run_mode("bundled", *profile, "--output", self.out, ok=False)
        self.run_mode("import", *profile, "--archive", self.archive)
        other = self.vendor.with_name("sqlite-legacy-os")
        self.assert_sources(other)
        self.run_mode("bundled", *profile, "--output", self.out)
        self.assert_sources(self.out)
        (other / "sqlite3.c").write_bytes(b"modified")
        self.run_mode("bundled", *profile, "--output", self.out, ok=False)
        self.run_mode("bundled", "--profile", "current", "--output", self.out)
        self.assert_sources(self.vendor)
        self.manifest["version"] = "3.54.0"
        pin.write_text(json.dumps(self.manifest))
        self.run_mode("download", *profile, "--output", self.out, ok=False)

    def test_invalid_and_unknown_profile_never_fall_back(self):
        for profile in ("", "../sqlite", "Upper", "unknown", "current/../current"):
            self.run_mode("import", "--profile", profile, "--replace", ok=False)
        self.assertFalse(self.vendor.exists())

    def test_modified_bundled_rejected(self):
        self.run_mode("import")
        (self.vendor / "shell.c").write_bytes(b"modified")
        self.run_mode("bundled", "--output", self.out, ok=False)
        self.assertFalse(self.out.exists())

    def test_download_uses_verified_cache_without_vendor(self):
        self.run_mode("download", "--output", self.out)
        self.assert_sources(self.out)
        self.assertFalse(self.vendor.exists())

    def test_bad_archive_rejected(self):
        self.archive.write_bytes(b"corrupt")
        self.run_mode("download", "--output", self.out, ok=False)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.archive.read_bytes(), b"corrupt")

    def test_import_refuses_implicit_overwrite(self):
        self.run_mode("import")
        (self.vendor / "shell.c").write_bytes(b"modified")
        self.run_mode("import", ok=False)
        self.assertEqual((self.vendor / "shell.c").read_bytes(), b"modified")
        self.run_mode("import", "--replace")
        self.assert_sources(self.vendor)

    def test_header_version_mismatch(self):
        self.run_mode("import")
        self.manifest["version"] = "3.55.1"
        self.pin.write_text(json.dumps(self.manifest))
        self.run_mode("bundled", "--output", self.out, ok=False)
        self.assertFalse(self.out.exists())

    def test_missing_cache_without_curl_fails(self):
        self.archive.unlink()
        self.run_mode("download", "--output", self.out, ok=False)
        self.assertEqual(list(self.cache.iterdir()), [])
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
