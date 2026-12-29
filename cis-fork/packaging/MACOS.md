# Experimental SQLite ODBC for macOS

Check the ZIP name and the target field in build-info.txt before testing.

| Target | Intended use |
| --- | --- |
| macos-x86_64 | Optional local Intel build. Use a native Intel Mac. |
| macos-universal2 | GitHub and local builds for Intel and Apple Silicon. Verify each CPU independently. |

Both the SQLite 3 ODBC driver and the matching shell target macOS 14 or later.
GitHub builds Universal 2 on Debian. The Linux checks cover both slices,
their dependencies, deployment targets and exports. Native Intel testing
runs separately when a runner is available. Apple Silicon needs a native
test on a Mac. Check the test log for your exact ZIP digest before
claiming runtime coverage. A minimum OS version alone cannot establish it.
The driver uses **Homebrew unixODBC with two-byte SQLWCHAR**. Applications
using iODBC, including those using four-byte SQLWCHAR, need separate
qualification. The Linux private manager, Windows configuration UI, DBC
tools, snapshot publisher and optional ICU adapter are outside this kit.

The binaries have ad hoc signatures. There is no Developer ID signature
or Apple notarization. Verify the ZIP against the manifest from the same
trusted download. Follow local security policy if macOS blocks loading.
No administrator rights, system DSN edits or security overrides are part
of this test.

## Try a private data source

Use a native terminal and a matching native Homebrew installation. The
driver expects `/usr/local/opt/unixodbc` on Intel and
`/opt/homebrew/opt/unixodbc` on Apple Silicon. Check `uname -m` and
`brew --prefix unixodbc`. If needed, install the matching manager with
`brew install unixodbc`. Avoid mixing Intel and ARM tools in one process.

Unzip the package and open a terminal **inside** its directory. The
following commands use a temporary database and a private ODBC registry.
They leave the working data sources alone.

~~~sh
(
  set -e
  shasum -a 256 -c SHA256SUMS
  lipo -archs sqlite3odbc-cis.dylib
  client="$(brew --prefix unixodbc)/bin/isql"
  work=$(mktemp -d)
  export HOME="$work" ODBCSYSINI="$work" ODBCINSTINI=odbcinst.ini ODBCINI="$work/odbc.ini"
  printf '[CISMacDriver]\nDriver=%s\n' "$PWD/sqlite3odbc-cis.dylib" > "$work/odbcinst.ini"
  printf '[CISMacDemo]\nDriver=CISMacDriver\nDatabase=%s\nNoCreat=1\nReadOnly=1\n' \
    "$work/demo.db" > "$ODBCINI"
  ./sqlite3 -batch -bail -init /dev/null "$work/demo.db" \
    "CREATE TABLE sample(label TEXT); INSERT INTO sample VALUES ('CIS');"
  printf 'SELECT label FROM sample;\n' | "$client" -b -v CISMacDemo
  printf 'Test directory: %s\n' "$work"
)
~~~

Expect `x86_64` for the Intel ZIP or both `x86_64` and `arm64` for Universal 2,
successful checksums and one row with
`CIS`. Delete only the printed test directory when finished. For your own
DSN use the absolute driver and database paths in the configuration read
by your client. Keep read-only mode for initial tests.

## Report a result

Include `sw_vers`, `uname -m`, the package commit in `build-info.txt`,
the unixODBC version, client architecture, SQLSTATE and a synthetic
example in a [project issue](https://github.com/Igorbunow/sqliteodbc-cis/issues).
Record which API and text binding you used. Remove private paths,
credentials, database contents and full traces.
