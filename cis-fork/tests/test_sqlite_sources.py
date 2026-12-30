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


def check_windows_series(info, profile="current", *, staged=False):
    """Check packaged patch evidence without requiring GNU patch on the client."""
    suffix = "" if profile == "current" else "-" + profile
    pin = json.loads((SCRIPT.parent / f"sqlite-source{suffix}.json").read_bytes())
    version = pin["version"]
    folder = SCRIPT.parent / "patches/sqlite" / version
    raw = (folder / "series.json").read_bytes()
    series = json.loads(raw)
    source = SCRIPT.parents[2] / "third_party" / ("sqlite" + suffix) / "shell.c"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if (series["version"], series["profile"], series["target"], series["input_sha256"]) != (
            version, profile, "windows", digest) or digest != pin["files_sha256"]["shell.c"]:
        raise ValueError("Wrong shell input or patch series")
    expected = [f"sqlite_patch_series={version}/{profile}/windows {hashlib.sha256(raw).hexdigest()}"]
    if not series["patches"]:
        expected.append("sqlite_patches=none")
    for i, item in enumerate(series["patches"], 1):
        name = item["file"]
        patch_hash = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        if patch_hash != item["sha256"]:
            raise ValueError("Changed patch")
        digest = item["output_sha256"]
        expected.append(f"sqlite_patch_{i}={name} {patch_hash} shell.c={digest}")
    if [line for line in info if line.startswith("sqlite_patch")] != expected:
        raise ValueError("Wrong packaged SQLite patch evidence")
    if staged and [line for line in info if line.endswith("  shell.c")] != [f"{digest}  shell.c"]:
        raise ValueError("Unexpected staged shell.c")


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

    def test_windows_series(self):
        folder = self.script.parent / "patches/sqlite/3.55.0"
        folder.mkdir(parents=True)
        self.run_mode("import")
        args = ("--windows", "--output", self.out)
        self.run_mode("bundled", *args, ok=False)  # unknown series
        self.run_mode("import", "--windows", "--replace", ok=False)
        series = dict(version="3.55.0", target="windows", profile="current",
                      input_sha256=self.manifest["files_sha256"]["shell.c"], patches=[])
        manifest = folder / "series.json"
        manifest.write_text(json.dumps(series))
        self.run_mode("bundled", "--windows", "--output", self.root / "plain")
        self.assert_sources(self.root / "plain")
        self.env["PATH"] = os.environ["PATH"]
        before = "/* shell */"
        for name in ("one.patch", "two.patch"):
            patch = folder / name
            diff = f"--- a/shell.c\n+++ b/shell.c\n@@ -1 +1 @@\n-{before}\n+{name}\n"
            patch.write_bytes(diff.encode())
            series["patches"].append(dict(file=name, reason="test", upstream="local",
                sha256=hashlib.sha256(diff.encode()).hexdigest(),
                output_sha256=hashlib.sha256((name+"\n").encode()).hexdigest()))
            before = name
        first, second = series["patches"]
        for change in (dict(profile="other"), dict(version="3.0.0"), dict(input_sha256="wrong"),
                       dict(patches=[second, first]), dict(patches=[first, first]),
                       dict(patches=[dict(first, sha256="wrong")]),
                       dict(patches=[dict(first, output_sha256="wrong")])):
            manifest.write_text(json.dumps({**series, **change}))
            self.run_mode("bundled", *args, ok=False)
            self.assertFalse(self.out.exists())
        manifest.write_text(json.dumps(series))
        log = self.run_mode("download", *args).stdout
        self.assertIn("sqlite_patch_2=two.patch " + second["sha256"], log)
        self.assertEqual((self.out / "shell.c").read_bytes(), b"two.patch\n")
        self.run_mode("bundled", *args, ok=False)
        self.run_mode("bundled", "--windows", "--output", self.vendor, ok=False)
        self.assert_sources(self.vendor)

    def test_real_windows_series(self):
        for profile, suffix in [("current", ""), ("windows-xp", "-windows-xp")]:
            dest = self.out / profile
            vendor = SCRIPT.parents[2] / ("third_party/sqlite" + suffix)
            proc = subprocess.run([sys.executable, "-B", SCRIPT, "bundled", "--profile", profile,
                                   "--windows", "--output", dest], check=True, stdout=subprocess.PIPE)
            sha = hashlib.sha256((dest / "shell.c").read_bytes()).hexdigest()
            info = [line for line in proc.stdout.decode().splitlines() if line.startswith("sqlite_patch")]
            check_windows_series(info + [sha + "  shell.c"], profile, staged=True)
            with self.assertRaises(ValueError):
                check_windows_series(info[:-1], profile)
            with self.assertRaises(ValueError):
                check_windows_series(info + ["wrong  shell.c"], profile, staged=True)
            for name in self.data:
                same = (dest / name).read_bytes() == (vendor / name).read_bytes()
                self.assertEqual(same, profile != "current" or name != "shell.c")
            if profile == "current":
                self.check_windows_modes((dest / "shell.c").read_text())

    def check_windows_modes(self, shell):
        start = shell.index("static char *shellConsoleInput(")
        stop = shell.index("\n}\n", start) + 3
        fixture = Path(__file__).with_name("cli_input_mock.c").read_text()
        self.compile_mock("keyboard", fixture.replace("/* STAGED_INPUT */", shell[start:stop]))
        # Compile the staged implementation with deterministic Win32 failures.
        start = shell.index("/* Set up built-in colors lazily")
        stop = shell.index("** The SQLITE_PS_APPDEF macro", start)
        helper = shell[start:shell.rindex("/*", start, stop)]
        fixture = Path(__file__).with_name("cli_console_mock.c").read_text()
        self.compile_mock("modes", fixture.replace("/* STAGED_HELPER */", helper))

    def compile_mock(self, name, code):
        source = self.root / (name + ".c")
        source.write_text(code)
        exe = self.root / name
        subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", source, "-o", exe], check=True)
        subprocess.run([exe], check=True)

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
