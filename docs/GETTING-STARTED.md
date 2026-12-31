# First connection

[Documentation](README.md) · [Choose a package](PLATFORMS.md) · [Troubleshooting](TROUBLESHOOTING.md)

Prefer ready-made files? [Create the same sample](../examples/SETUP.md)
and [run a reader](../examples/README.md#languages) in your language.
For an existing Windows application on Linux follow the [Wine walkthrough](../examples/wine/README.md).

Use a package with the [required features](PLATFORMS.md#feature-requirements).
This exercise reads one row from a disposable file. You need a matching
driver and ODBC client. The example uses Python 3 with `sqlite3` to create
the file and `pyodbc` to read it. Install pyodbc in the same Python
environment that will run the reader, or use your own ODBC query tool.

**How the pieces fit.** The application calls the Windows ODBC Driver
Manager or unixODBC. The manager resolves a data source name (DSN) and
loads the driver into that process. The driver opens a file using its
bundled SQLite engine. No database server is required. A successful
SQLite shell query tests the file but does not exercise this ODBC path.

On Linux first [install the packages for your distribution](../cis-fork/packaging/LINUX.md#install-linux-runtime-packages).
Use the [one-query test with isql](../cis-fork/packaging/LINUX.md#run-one-odbc-query-without-python)
for a quick check without Python. For the Python exercise verify that
`python3 -c 'import sqlite3, pyodbc'` succeeds before step 1.

For Windows XP, 98 or 2000, follow the
[isolated guest instructions](PLATFORMS.md#try-an-experimental-package).
The regular Windows installer and the Python exercise below target newer systems.

On macOS use the separate [first connection guide](../cis-fork/packaging/MACOS.md).
It covers installing Homebrew unixODBC, verifying the ZIP,
[reading a sample](../cis-fork/packaging/MACOS.md#try-a-private-data-source)
and [connecting an app](../cis-fork/packaging/MACOS.md#connect-your-application).
The Python walkthrough below covers Windows and Linux.

For an interactive Windows example without Python, follow the
[Capture or Altium guide](CAD.md). Compare [all settings](SETTINGS.md)
when adapting this example to another application.

## 1. Create the sample

You can skip typing this block by running
`python3 examples/create.py demo` or `py -3 examples/create.py demo` from
the source root. Otherwise save this as `create_demo.py` in a new working directory. Run it once
with `python3 create_demo.py` on Linux or `py -3 create_demo.py` on Windows.
It creates a new temporary directory and prints the absolute file path.
Keep that path for step 2.

~~~python
from pathlib import Path
import sqlite3
import tempfile

database = Path(tempfile.mkdtemp(prefix="cis-demo-")) / "demo.db"
db = sqlite3.connect(database)
try:
    db.execute("CREATE TABLE sample(id INTEGER PRIMARY KEY, label VARCHAR(64))")
    db.execute("INSERT INTO sample VALUES (?, ?)", (1, "Café 東京"))
    db.commit()
finally:
    db.close()
print(database)
~~~

## 2. Register a read-only data source

Use a new name. If `CISDemo` exists, choose another name in both the
configuration and the reader. Keep the sample outside the driver directory.

### Windows

Follow the [illustrated steps](WINDOWS-GUI.md#general) for the Windows dialogs.

1. Download the [combined installer](https://github.com/Igorbunow/sqliteodbc-cis/releases/latest)
   named `sqliteodbc-cis-windows-<version>.exe`. The EXE marked
   `xp-experimental` has its own setup and registration. Verify the
   download against the release checksums. For upgrades
   read the [installer instructions](../cis-fork/README.md#combined-windows-installer)
   before changing the installation. Match the driver to the client.
2. On Windows x64 open `%SystemRoot%\System32\odbcad32.exe` for an x64
   client or `%SystemRoot%\SysWOW64\odbcad32.exe` for x86. Choose
   **User DSN → Add → SQLite3 ODBC Driver (CIS fork) → Finish**.
3. On **General** set the name to `CISDemo`, browse to the file from
   step 1 and check **Do not create database** and **Open read-only**.
   Click **Test database**. On **Compatibility** select **Standard Unicode**,
   confirm the preview and keep **Unicode search** off. Check the path and
   read-only setting once more, then click **OK**. Reopening as **Custom**
   is normal. The editor stores the individual settings.

### Linux

Use the extracted package matching your client architecture and libc.
The shell example uses a temporary private installation, a separate DSN
file and the packaged manager. It requires Python 3, a matching unixODBC
installer library and a local filesystem supporting symbolic links.
Start a fresh shell in the extracted package and set `database` to the printed path.
Check the release digest before trusting the included manifest.

~~~sh
set -e
database=/absolute/path/from/step-1/demo.db
test -f "$database" || exit 1
package=$PWD
sha256sum -c SHA256SUMS
work=$(mktemp -d)
prefix="$work/cis"
python3 "$package/deploy-linux.py" --prefix "$prefix" install "$package"
python3 "$package/deploy-linux.py" --prefix "$prefix" status
printf '%s\n' '[CISDemo]' 'Driver=SQLite3 ODBC Driver (CIS fork)' \
  "Database=$database" 'NoCreat=1' 'ReadOnly=1' > "$work/.odbc.ini"
printf 'Temporary profile: %s\n' "$work"
~~~

Expect the package version to be active. Keep this shell open. The
[Linux guide](../cis-fork/packaging/LINUX.md) covers a persistent private
prefix, other managers and rollback.

## 3. Verify from the client

Use the [ready-made reader](../examples/languages/python/read_demo.py)
or save `read_demo.py` beside `create_demo.py`. This uses a bound parameter
and closes the connection even if the test fails.

~~~python
from contextlib import closing
import pyodbc

with closing(pyodbc.connect("DSN=CISDemo;", autocommit=True)) as db:
    print(db.getinfo(pyodbc.SQL_DRIVER_NAME))
    row = db.execute("SELECT sqlite_version(), label FROM sample WHERE id = ?", 1).fetchone()
    assert row is not None and row[1] == "Café 東京", row
    print(row[0], row[1])
~~~

On Windows run `py -3 read_demo.py` with the selected Python architecture.
On Linux set the path below and run the block in the same shell. Use an
installed UTF-8 locale. The subshell keeps the private registry local to
this invocation.

~~~sh
reader=/absolute/path/to/read_demo.py
(
    export HOME="$work" ODBCSYSINI="$prefix" ODBCINI="$work/.odbc.ini"
    export ODBCINSTINI=odbcinst.ini LC_ALL=C.UTF-8
    "$prefix/current/cis-odbc" python3 "$reader"
)
~~~

Expect the driver name (for example `sqlite3odbc.so` on Linux) and the
bundled engine version followed by
`Café 東京`. In another client connect with `DSN=CISDemo;` and run
`SELECT sqlite_version(), label FROM sample WHERE id = 1;`. If the row
differs, check [text and DSN selection](TROUBLESHOOTING.md) first.

## 4. Finish or continue

Close the client. Remove only the test User DSN on Windows. For Linux use
the [private removal instructions](../cis-fork/packaging/LINUX.md#remove-the-private-installation)
with the temporary prefix. The DSN and sample file remain separate.
Keep them for the [SQL examples](SQLITE.md) or discard just the sample
and its temporary directory. For writes, use a separate writable copy and
read the [transaction rules](../cis-fork/ODBC_API.md#transactions-and-results).
