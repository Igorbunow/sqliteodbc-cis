# Vendored SQLite amalgamation

SQLite is dedicated to the public domain: https://www.sqlite.org/copyright.html.

These four files are the unmodified official SQLite 3.55.0 amalgamation:

- sqlite3.c
- sqlite3.h
- sqlite3ext.h
- shell.c

Upstream: https://www.sqlite.org/
Release: https://www.sqlite.org/releaselog/3_55_0.html
Archive: https://www.sqlite.org/2026/sqlite-amalgamation-3550000.zip

The exact source pin and hashes are in `cis-fork/packaging/sqlite-source.json`.
From the repository root, maintainers can import the verified archive with
`python3 cis-fork/packaging/prepare-sqlite.py import`. Commit the four extracted
files, not the ZIP archive. Do not edit upstream sources in place.
