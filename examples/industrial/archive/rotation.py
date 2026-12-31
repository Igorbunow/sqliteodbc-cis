"""Publish immutable daily segments for a teaching archive. Native Windows/macOS pending."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

import meter


@dataclass(frozen=True)
class Entry:
    run: str
    previous: str | None
    directory: Path
    days: tuple
    count: int
    seal: str


def identifier(value):
    """Restrict training IDs to plain text, including when exported to spreadsheets."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", value):
        raise ValueError(f"Use a letter followed by up to 31 letters, digits, _ or - for {value!r}")
    return value


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encode(number, previous, run, days):
    info = dict(format=1, number=number, previous=previous, run=run, days=days)
    return (json.dumps(info, sort_keys=True, indent=2) + "\n").encode("ascii")


def names(folder, *, directories):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Expected a local directory: {folder}")
    found = []
    for path in folder.iterdir():
        if path.is_symlink() or not (path.is_dir() if directories else path.is_file()):
            raise ValueError(f"Unexpected archive member: {path}")
        found.append(path.name)
    return sorted(found)


def inspect_entry(driver, folder, number, previous):
    """Validate the manifest chain and all file digests before querying this entry."""
    files = names(folder, directories=False)
    manifest = folder / "manifest.json"
    if not {"manifest.json", "manifest.sha256"}.issubset(files):
        raise ValueError(f"Incomplete manifest in {folder}")
    seal = checksum(manifest)
    if (folder / "manifest.sha256").read_bytes() != (seal + "\n").encode("ascii"):
        raise ValueError(f"Manifest checksum mismatch in {folder}")
    info = json.loads(manifest.read_bytes())
    if not isinstance(info, dict) or not isinstance(info.get("run"), str):
        raise ValueError(f"Missing run identifier in {folder}")
    run = identifier(info["run"])
    days = []
    for name in files:
        if name in ("manifest.json", "manifest.sha256"):
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.db", name):
            raise ValueError(f"Unexpected file {name} in {folder}")
        day = date.fromisoformat(name[:-3]).isoformat()
        days.append({"day": day, "sha256": checksum(folder / name)})
    if not days or manifest.read_bytes() != encode(number, previous, run, days):
        raise ValueError(f"Check archive order, file inventory and SHA-256 in {folder}")
    batch = []
    for item in days:
        path = folder / (item["day"] + ".db")
        with closing(meter.connect(driver, path)) as db, closing(db.cursor()) as cur:
            if [row[0] for row in cur.execute("PRAGMA integrity_check")] != ["ok"]:
                raise ValueError(f"SQLite integrity_check failed for {path}")
            cur.execute(f"SELECT {meter.FIELDS} FROM Reading ORDER BY Seq LIMIT {meter.LIMIT + 1}")
            rows = [tuple(r) for r in cur]
        if not rows or any(not isinstance(row[1], str) or row[1][:10] != item["day"] for row in rows):
            raise ValueError(f"Empty segment or wrong UTC day in {path}")
        batch.extend(rows)
    batch.sort(key=lambda row: row[0])
    meter.validate(batch)
    entry = Entry(run, previous, folder, tuple(d["day"] for d in days), len(batch), seal)
    return entry, batch


def verify(driver, store, expected=None):
    """Return an ordered catalog. An independent head detects loss of the final entries."""
    folders = names(store, directories=True)
    if not folders:
        raise ValueError("No published archive entries")
    catalog = {}
    previous = None
    for number, name in enumerate(folders, 1):
        if name != f"{number:08d}":
            raise ValueError(f"Missing or unexpected archive directory at {number:08d}")
        entry, _ = inspect_entry(driver, store / name, number, previous)
        if entry.run in catalog:
            raise ValueError(f"Repeated run {entry.run}")
        catalog[entry.run] = entry
        previous = entry.seal
    if expected is not None and previous != expected:
        raise ValueError("Archive head differs from the independent receipt")
    return catalog


def head(catalog):
    return next(reversed(catalog.values())).seal if catalog else None


@contextmanager
def publish(destination, *, parent=None):
    """Rename a fully prepared sibling into place. One publisher per private workspace."""
    if destination.exists() or destination.is_symlink():
        raise ValueError(f"Choose a new destination. Already exists: {destination}")
    with tempfile.TemporaryDirectory(prefix=".history-", dir=parent or destination.parent) as scratch:
        stage = Path(scratch) / "ready"
        stage.mkdir()
        yield stage
        if destination.exists() or destination.is_symlink():
            raise ValueError("Destination appeared during publication")
        stage.rename(destination)


def rotate(driver, store, run, source, expected=None):
    """One input is a closed DemoMeter batch. Never update a published segment."""
    identifier(run)
    with closing(meter.connect(driver, source)) as db, closing(db.cursor()) as cur:
        if cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='QueueRun'").fetchone():
            raise ValueError("Use the closed meter.db archive, not the private queue")
    rows = meter.read_batch(driver, source)
    if store.exists() or store.is_symlink():
        catalog = verify(driver, store, expected)
    elif expected is not None:
        raise ValueError("Cannot match an independent receipt to an absent archive")
    else:
        catalog = {}
    if run in catalog:
        entry = catalog[run]
        number = int(entry.directory.name)
        _, saved = inspect_entry(driver, entry.directory, number, entry.previous)
        if saved != rows:
            raise ValueError(f"Conflicting contents for run {run}")
        return False, head(catalog)

    number = len(catalog) + 1
    groups = {}
    for row in rows:
        groups.setdefault(row[1][:10], []).append(row)
    # Stage the root as well on first use so a failed initial load leaves no empty store.
    destination = store / f"{number:08d}" if catalog else store
    with publish(destination, parent=store.parent) as stage:
        folder = stage
        if not catalog:
            folder = stage / "00000001"
            folder.mkdir()
        days = []
        for day, samples in sorted(groups.items()):
            path = folder / (day + ".db")
            path.touch(exist_ok=False)
            with closing(meter.connect(driver, path, writable=True)) as db:
                meter.write_batch(db, samples)
            days.append({"day": day, "sha256": checksum(path)})
        data = encode(number, head(catalog), run, days)
        (folder / "manifest.json").write_bytes(data)
        seal = hashlib.sha256(data).hexdigest()
        (folder / "manifest.sha256").write_bytes((seal + "\n").encode("ascii"))
        _, actual = inspect_entry(driver, folder, number, head(catalog))
        if actual != rows:
            raise ValueError("Daily readback differs from the source")
    return True, seal


def restore(driver, store, destination, expected):
    """Make a verified, independently readable copy. Require an external receipt."""
    if destination.resolve().is_relative_to(store.resolve()):
        raise ValueError("Choose a restore directory outside the archive")
    catalog = verify(driver, store, expected)
    with publish(destination) as stage:
        for entry in catalog.values():
            target = stage / entry.directory.name
            target.mkdir()
            for name in names(entry.directory, directories=False):
                shutil.copyfile(entry.directory / name, target / name)
        verify(driver, stage, expected)
