"""Build one example in a new directory. Native verification pending on Windows and macOS."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile

ROOT = Path(__file__).resolve().parent
SCRIPTS = {
    "demo": ["data/demo.sql"],
    "plates": ["data/plates.sql"],
    "capture": ["applications/orcad/capture.sql"],
    "capture-full": ["applications/orcad/capture.sql", "applications/orcad/add-model.sql"],
    "capture-ru": ["applications/orcad/capture-ru.sql"],
    "altium": ["applications/altium/resistors.sql"],
    "kicad": ["applications/kicad/parts.sql"],
    "measurements": ["industrial/measurements.sql"],
}


def create(name, directory=None):
    """Return an absolute path, refusing an existing destination directory."""
    if directory is None:
        directory = Path(tempfile.mkdtemp(prefix="cis-example-"))
    else:
        directory = Path(directory).absolute()
        directory.mkdir()
    path = directory / (name + ".db")
    with closing(sqlite3.connect(path)) as db:
        for script in SCRIPTS[name]:
            db.executescript((ROOT / script).read_text(encoding="utf-8"))
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("integrity check failed")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example", choices=SCRIPTS)
    parser.add_argument("directory", nargs="?", help="new folder, temporary by default")
    args = parser.parse_args()
    try:
        print(create(args.example, args.directory))
    except FileExistsError:
        parser.error("Folder already exists. Choose a new folder or omit the directory.")
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.error(str(exc))
