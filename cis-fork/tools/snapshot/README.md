## Publishing read-only snapshots

`cis-snapshot` uses SQLite Online Backup to copy one to eleven existing
files. It runs independently of ODBC. **The copies contain the entire
database, including private rows, hidden columns and potentially unused
pages.** DSN access rules do not filter a backup. Only give readers file
access if they may see all of that data.

Use a dedicated, trusted directory on a local disk. Give write access
only to the publisher and use OS permissions to limit readers. On
Windows select **SQLite CLI and cis-snapshot** in the combined installer
and run `cis-snapshot.exe` from the chosen architecture directory.
On Linux use `./cis-snapshot` in the package directory. The following
example assumes that the executable is on PATH and both inputs exist.

```text
mkdir images
cis-snapshot create images first main=parts.db inv=inventory.db
cis-snapshot verify images first
cis-snapshot publish images first
cis-snapshot current images
```

The last command prints the verified directory, here `images/set-first`.
Resolve it **once** per client session. Open `db-main.db` and `db-inv.db`
from that same directory with read-only connections. For MultiFile, set
the main database and alias inv to these files and request RO for each.
A DSN with fixed paths keeps those paths until explicitly reconfigured.
The driver does not automatically follow CURRENT.

After the sources change, create a fresh version. Publication is explicit.

```text
cis-snapshot create images second --wait-ms 8000 main=parts.db inv=inventory.db
cis-snapshot publish images second
cis-snapshot rollback images
```

- Each version and alias uses 1–48 lowercase ASCII letters, digits,
  underscores or hyphens. Quote the entire name=path argument for spaces.
  Existing versions are never overwritten. Missing, empty and repeated
  files, final symlinks, URI filenames and in-memory sources are refused.
- Each source has its own read transaction. Committed WAL pages are
  included. The files can reflect different commit times. Pause writers
  across all sources when they must agree. A long copy may delay
  rollback-journal writers or cause a WAL to grow. Keep source sidecars
  accessible to SQLite. Do not replace a live source.
- The busy sleep budget defaults to 5000 ms per file and accepts 0 through
  600000. It is independent of copy time. Ctrl+C cancels cooperatively.
  Exit codes are 0 for success, 1 for failure, 2 for usage and 130 for
  cancellation before completion.
- Each standalone image uses DELETE journal mode. The tool runs
  integrity_check, records a SHA3-256 digest and sets the files read-only.
  Missing custom functions, collations or extensions can prevent a check.
  The manifest records aliases and hashes without the original paths.
  Digests detect changes. Authenticating a publisher requires trusted
  storage. File attributes alone cannot enforce an access policy.
- Publication and rollback verify the target before replacing CURRENT
  atomically. It holds the current and previous IDs and manifest digests.
  Rollback exchanges them. Older versions stay on disk for readers.
  No automatic cleanup runs. The .publish.lock file can remain when idle.
  Readers need directory traversal and read rights on the chosen set,
  which starts private on Linux. Grant access only to intended readers.
- Use the same local filesystem for the repository and its pointer.
  Network shares and power-loss durability are outside this guarantee.
  After an abrupt stop, inspect CURRENT with `current` and individual sets
  with `verify`. Keep incomplete directories and any .CURRENT.new for
  inspection. Move such leftovers aside only after all publishers have
  stopped. Keep every version still referenced by CURRENT or a client.
