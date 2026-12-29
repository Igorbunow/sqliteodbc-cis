# SQLite for the experimental Windows XP target

These four files are the unmodified [SQLite 3.53.4 amalgamation](https://www.sqlite.org/releaselog/3_53_4.html).
SQLite is [dedicated to the public domain](https://www.sqlite.org/copyright.html).
The archive and source hashes are in the [XP manifest](../../cis-fork/packaging/sqlite-source-windows-xp.json).
[SQLite 3.54.0](https://www.sqlite.org/releaselog/3_54_0.html) requires Windows Vista or later.
Keep this profile separate from the [current engine](../sqlite/README.md).
Use the [profile importer](../../cis-fork/packaging/prepare-sqlite.py) with
`--profile windows-xp`. Keep all compatibility changes outside these files.
