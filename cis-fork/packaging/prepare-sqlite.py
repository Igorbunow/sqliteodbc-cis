#!/usr/bin/env python3
"""Verify pinned SQLite sources and stage an unmodified amalgamation."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
NAMES = ("sqlite3.c", "sqlite3.h", "sqlite3ext.h", "shell.c")


def check_hash(data, expected, algorithm, label):
    actual = hashlib.new(algorithm, data).hexdigest()
    if actual != expected:
        raise ValueError(f"{label}: {algorithm} mismatch: {actual}")
    return actual


def verify_sources(data, pin):
    if set(pin["files_sha256"]) != set(NAMES):
        raise ValueError("Manifest must pin exactly the four amalgamation files")
    for name in NAMES:
        print(check_hash(data[name], pin["files_sha256"][name], "sha256", name), name)
    print("SQLite sqlite3.c SHA3-256:", check_hash(
        data["sqlite3.c"], pin["sqlite3_c_sha3_256"], "sha3_256", "sqlite3.c"))
    version = re.escape(pin["version"].encode("ascii"))
    if not re.search(rb'^#define[ \t]+SQLITE_VERSION[ \t]+"' + version + rb'"[ \t\r]*$',
                     data["sqlite3.h"], re.M):
        raise ValueError("Unexpected SQLite header version")
    return data


def read_archive(path, pin):
    raw = path.read_bytes()
    print("SQLite archive SHA3-256:", check_hash(
        raw, pin["archive_sha3_256"], "sha3_256", str(path)))
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        data = {name: archive.read(pin["archive_directory"] + "/" + name)
                for name in NAMES}
    return verify_sources(data, pin)


def cache_dir():
    return Path(os.environ.get("SQLITE_CACHE_DIR") or
                (Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "sqliteodbc"))


def download_sources(pin):
    cache = cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (pin["archive_directory"] + ".zip")
    if path.exists():
        return read_archive(path, pin)  # Never silently replace a bad cache.
    fd, tmp = tempfile.mkstemp(prefix=".sqlite-", dir=cache)
    os.close(fd)
    tmp = Path(tmp)
    try:
        subprocess.run(["curl", "--fail", "--location", "--silent", "--show-error",
                        pin["url"], "-o", str(tmp)], check=True)
        data = read_archive(tmp, pin)
        os.replace(tmp, path)  # Cache only after full validation.
        return data
    finally:
        tmp.unlink(missing_ok=True)


def write_sources(data, dest, replace=False):
    # Preflight every file before writing anything. No source is changed on a
    # checksum failure; import never overwrites a different file implicitly.
    for name in NAMES:
        path = dest / name
        if path.exists() and path.read_bytes() != data[name] and not replace:
            raise ValueError(f"Refusing to overwrite {path}; use --replace for a reviewed upgrade")
    dest.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        path = dest / name
        if not path.exists() or path.read_bytes() != data[name]:
            path.write_bytes(data[name])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("bundled", "download", "import"))
    parser.add_argument("--profile", default="current", help="SQLite source profile (default: current)")
    parser.add_argument("--output", type=Path, help="Build staging directory")
    parser.add_argument("--archive", type=Path, help="Local ZIP (import only)")
    parser.add_argument("--replace", action="store_true", help="Replace existing vendor files (import only)")
    args = parser.parse_args()
    if args.mode == "import":
        if args.output is not None:
            parser.error("import always writes to the selected profile's vendor directory")
    elif args.output is None or args.archive is not None or args.replace:
        parser.error("build staging requires --output; --archive and --replace are import-only")
    if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", args.profile):
        parser.error("Invalid SQLite profile")
    suffix = "" if args.profile == "current" else "-" + args.profile
    manifest = HERE / f"sqlite-source{suffix}.json"
    vendor = ROOT / "third_party" / f"sqlite{suffix}"
    if not manifest.is_file():
        parser.error(f"Unknown SQLite profile: {args.profile}")
    try:
        raw = manifest.read_bytes()
        pin = json.loads(raw)
        print(f"SQLite source mode: {args.mode}; version: {pin['version']}", flush=True)
        print("SQLite profile:", args.profile)
        print(hashlib.sha256(raw).hexdigest(), manifest)
        if args.mode == "bundled":
            data = verify_sources({name: (vendor / name).read_bytes() for name in NAMES}, pin)
        elif args.archive is not None:
            data = read_archive(args.archive, pin)
        else:
            data = download_sources(pin)
        write_sources(data, vendor if args.mode == "import" else args.output, args.replace)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"SQLite preparation failed: {exc}\n")
    print("PASS: verified SQLite source files")


if __name__ == "__main__":
    main()
