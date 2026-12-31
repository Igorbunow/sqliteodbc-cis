# Troubleshooting

[Documentation](README.md) · [Sample connection](GETTING-STARTED.md) · [Report a bug](../CONTRIBUTING.md)

Start with the smallest failing query on a copy. Keep the application,
driver manager, driver and SQLite engine versions separate. The same
file can behave differently through a different manager or binding.

| Symptom | First check | Next step |
| --- | --- | --- |
| A feature is missing, a name is twice as long or cancellation is ambiguous | Run the probe with `--capabilities`. | [Compare the manager and driver](#compare-the-manager-and-driver) |
| Linux finds `./sqlite3` but reports `required file not found` | Run `python3 ./deploy-linux.py check` in the extracted package. Verify the client bitness and glibc or musl. | [Check the ELF loader and select the archive](../cis-fork/packaging/LINUX.md#diagnose-a-missing-loader) |
| Linux reports a missing `libodbcinst.so.2`, `libltdl.so.7` or `GLIBC_*` | Match the runtime libraries and their architecture to the client and archive. | [Packages by distribution](../cis-fork/packaging/LINUX.md#install-linux-runtime-packages) |
| macOS cannot open the driver or list a DSN | Check the Homebrew prefix, process CPU, manager and the profile visible to the application. | [macOS checks](../cis-fork/packaging/MACOS.md#troubleshooting) |
| Driver absent or DSN unknown | Check the client process architecture, DSN scope and exact driver name. | [Windows registry views](../cis-fork/README.md#combined-windows-installer) or [Linux private configuration](../cis-fork/packaging/LINUX.md#private-installation-and-rollback) |
| `[1;32m` or arrows around the SQLite prompt | At a fresh prompt run `.prompt --no-color`. | [Windows console colors and result escaping](#sqlite-prompt-shows-color-codes) |
| Empty database or wrong tables | Confirm the absolute path. Set `NoCreat=1`. Check duplicate DSN names and cached connection strings. | Review [path overrides](../cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies) and start a fresh process. |
| Correct in SQLite, garbled in a client | Compare the original value with SQL_C_WCHAR, then SQL_C_CHAR. Check the manager, locale and active ANSI page. | [Text paths](../cis-fork/unicode/INTERNATIONAL.md#choosing-a-client-path) and [Capture display checks](../cis-fork/CAPTURE-LOCALES.md#identify-the-failing-view) |
| Text contains literal question marks in storage | Check data before insertion and after an independent read. | Recover from an intact source. On Windows use wide binding or test `StrictOEMCP=1` with `OEMCP=1`. |
| Capture CIS rejects **Place Part** with ORCIS-6245 | Check **Session Log** for the ODBC state. | For `22018` with `invalid numeric conversion`, check [digit grouping](CAD.md#capture-rejects-a-grouped-integer). For `25006`, check [write access](CAD.md#capture-reports-a-read-only-database). |
| SQLSTATE 01004, 22001 or 22018 | Check buffer capacity, length units, declared character width and representability. | [Input and conversion policies](../cis-fork/COMPATIBILITY.md). A truncated output and a rejected input need different handling. |
| Commit, rollback or update surprises | Check autocommit, `NoTXN`, read-only overrides, grants and the exact row key. | [Transactions and results](../cis-fork/ODBC_API.md#transactions-and-results). Inspect the file with a second connection. |
| Locked database or timeout | Close pending cursors, finish transactions and identify other writers. | Distinguish the SQLite lock timeout in milliseconds from the query timeout in seconds. |
| R-Tree initialization or schema discovery fails | Check whether `UnicodeSearch=1` is active. | Test an ordinary connection with `ReadOnly=1`. See [engine behavior](SQLITE.md). |
| A packaged manager fix seems absent | A running application may already have loaded the system manager. | Restart through [cis-odbc](../cis-fork/packaging/LINUX.md#choosing-a-driver-manager). |
| Setup reports a file or folder in use | Save your work. Close clients and terminals using that path. | [Find the process](#find-a-windows-lock) and retry in the same window. |

## Find a Windows lock

1. Leave the wizard open. Read the exact path. Windows error 32 on
   `C:\Program Files\SQLiteODBC-CIS\x64` can mean a terminal is still
   using that folder even after the driver files have been removed.
2. For a file, check any application names and process IDs (PIDs)
   shown by the interactive wizard. The installed uninstaller comes
   from the previous package, so it may show only the path. Windows
   [Restart Manager](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist)
   cannot list users of a directory. An empty list does not prove
   the path is free.
3. If necessary press **Win+R**, enter `resmon.exe` and open **CPU**.
   Expand **Associated Handles**. Search for `SQLiteODBC-CIS`, match
   the full path and read **Image** and **PID**. A listed handle is
   a lead. Save your work and close the matching application normally.
   For `sqlite3.exe`, finish any transaction, enter `.exit`, then close
   the terminal. Check other terminals and Explorer windows too.
4. Click **Retry** in the same wizard. Do not kill processes, close
   individual handles, edit DSNs or manually delete files. For error
   5, check permissions and file attributes. If removal was interrupted,
   follow the [recovery steps](../cis-fork/README.md#combined-windows-installer).

## SQLite prompt shows color codes

If the shell displays fragments such as `←[1;32m`, `[1;36m` or `[0m`
around the SQLite version or filename, the terminal is printing the
prompt's color instructions. This can happen before the first SQL
statement. Leave the database, Windows code page and ODBC settings alone.

**Already in SQLite?** At the start of a new command, enter the following
line without a semicolon. The next prompt and SQL continuation lines
should be plain. To restore colors, use `.prompt --color`.

~~~text
.prompt --no-color
~~~

**Starting from PowerShell?** Set the path to your installed shell.
This example disables colors before the first prompt, skips the startup
file and opens a disposable in-memory database.

~~~powershell
$sqlite = 'C:\Program Files\SQLiteODBC-CIS\x64\sqlite3.exe'
& $sqlite -noinit -list -noheader -cmd '.prompt --no-color' ':memory:'
~~~

Enter `SELECT 40` on one line, then `+2, 'OK';` on the next. Expect
`42|OK` and a fresh prompt. Exit with `.quit`. For a file, replace
`':memory:'` with the quoted file path. Check `.databases` and `.tables`
before resuming an interrupted [CAD example](CAD.md#create-the-table).

- Check `.help prompt` for `--no-color`. Older shells with a plain prompt
  can omit the entire `-cmd` pair. For a custom prompt set via
  `SQLITE_PS1`, `SQLITE_PS2` or a startup file, use
  `.prompt "sqlite> " "   ...> "` to choose literal prompts for this session.
- Setting `NO_COLOR=1` in the shell's launch environment also disables
  the default colors. For scripts, use `-batch` to omit prompts entirely.
- **Keep result escaping enabled.** `-escape off` and `.mode --escape off`
  allow raw control characters from SQL values through to the terminal.
  They leave the prompt colors alone. Avoid these switches for untrusted data.

Since 0.13.0-alpha.2 the current Windows build negotiates VT itself and
uses plain default prompts if output is redirected or the host refuses VT.
For other programs and earlier builds, follow the [Windows console guide](WINDOWS-CONSOLE.md)
for a temporary launch from PowerShell or cmd.exe, a per-user default
with rollback and an example for your own application. Windows
uses the processed-output and virtual-terminal flags on the output
handle. A shell built with MinGW can inherit a console with VT disabled.
In our [Windows test](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#sqlite-shell-color-investigation),
the same query produced the same rows with raw color codes, plain text
and working colors. Disabling prompt colors is sufficient for a readable
session without changing the terminal. To compare the modes in your own
console, run the [prompt test](../cis-fork/tests/README.md#sqlite-shell-prompts)
with `--console`.

See the [SQLite CLI guide](https://www.sqlite.org/cli.html#customizing_the_prompt)
and [Windows output flags](https://learn.microsoft.com/en-us/windows/console/setconsolemode).

## Check a connection without a DSN

The standalone [ODBC probe](../cis-fork/tools/odbc_probe.py) is available
in the source tree since 0.13.0-alpha.2. Use it with a **trusted** SQLite
ODBC driver. It opens `:memory:` via the manager in the probe process,
without changing registration or opening an application database. No
administrator rights or working DSN are required. It does not diagnose
another process's DSN mapping or fonts.

Use Python 3.9+ with `sqlite3` and `pyodbc` matching the driver architecture.
Run from the repository root. On Windows, for an installed x64 driver
and the standard driver name, use PowerShell or cmd.exe.

~~~bat
py -3-64 -m venv .venv
.venv\Scripts\python.exe -m pip install pyodbc
.venv\Scripts\python.exe -I -B cis-fork\tools\odbc_probe.py
.venv\Scripts\python.exe -I -B cis-fork\tools\odbc_probe.py --self-test
~~~

On Linux with unixODBC, first set `package` to the absolute path of a
trusted unpacked package containing one driver. Use a fresh process for
each manager. Install the Python venv module and unixODBC development
headers if needed. For a registered driver on Unix, omit `--driver` or
pass the registered driver name. A matching macOS Python and unixODBC
can use the same registered-name form.

~~~bash
python3 -m venv .venv
.venv/bin/python -m pip install pyodbc
.venv/bin/python -I -B cis-fork/tools/odbc_probe.py --driver "$package"/sqlite3odbc-cis-*.so
LD_LIBRARY_PATH="$package" .venv/bin/python -I -B cis-fork/tools/odbc_probe.py \
  --driver "$package"/sqlite3odbc-cis-*.so --self-test --step-api
~~~

- Look for `"ok": true` and exit 0. Compare `process_bits`, the Python
  build architecture, provider and manager versions, `driver_version`
  (SQL_DRIVER_VER), `dbms_version` and `sqlite_version`. A null value
  means unavailable or outside the allowed format. The manager version
  alone cannot distinguish patched builds.
- `identity_functions` indicates whether the two package queries worked.
  An older driver may lack both. A source archive can report a null
  revision. For an exact check pass `--expect-revision` followed by the
  full commit from a trusted build record. A mismatch stops before the
  file test. Always verify the package hashes separately.
- `--self-test` creates a new SQLite file under a private temporary
  directory, checks columns and primary keys, Unicode and the exact
  integer `9007199254740993`, then verifies commit and rollback using
  independent read-only SQLite connections. Check `catalog`, `unicode`,
  `bigint_exact`, `commit`, `rollback` and `cleanup`. Expect true for
  each. Repeat with and without `--step-api` to request both fetch modes.
- Exit 2 indicates rejected input or a value error. Use only a driver
  name or an absolute Unix library path. Avoid connection-string
  delimiters in the driver and temporary paths. Exit 1 means a failed
  check. For `provider_available=false` check the Python environment.
  For `connected=false` check bitness, manager and registration, then
  look up the SQLSTATE if present. A missing field can indicate an
  earlier failure. Close any outstanding handles if cleanup failed.
- Review the JSON or [optional ZIP](#prepare-an-issue-attachment) before sharing.
  The probe omits paths, driver
  and DSN names, credentials, SQL, data and raw diagnostics on both success
  and failure. Do not supply connection strings or credentials. Separate
  driver-manager traces and third-party library messages can contain
  private information. Leave tracing off for this check.

**Linux path check.** If a library exists but an absolute path with
non-ASCII characters produces `01000`, retry using an ASCII driver
name. This [worked on Debian](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-0130-alpha2-odbc-probe)
with the same file. The bundled manager accepted the direct path too.
To compare without modifying your registration, set `library` to the
absolute driver filename and use a temporary configuration for one
process. The command below assumes a single-line path.

~~~bash
(
  set -eu
  test -f "$library"
  config=$(mktemp -d)
  trap 'rm -f -- "$config/odbcinst.ini" && rmdir -- "$config"' EXIT
  printf '[CISProbe]\nDriver=%s\n' "$library" > "$config/odbcinst.ini"
  ODBCSYSINI="$config" ODBCINSTINI=odbcinst.ini \
    .venv/bin/python -I -B cis-fork/tools/odbc_probe.py --driver CISProbe --self-test
)
~~~

## Compare the manager and driver

Use a probe with `--capabilities` in its help (introduced during
0.14.0 Alpha.2). The probe is a standalone Python file. Updating it
does not require installing a new driver. Complete the
[ordinary connection check](#check-a-connection-without-a-dsn) first.
Use the same Python, bitness, driver and environment as for that check.
The additional calls support Windows ODBC and Linux unixODBC with
two-byte SQLWCHAR. On other platforms the native comparison reports
`unavailable`. The original pyodbc checks remain available.

On Windows the following command compares the installed driver's W and
ANSI paths through the manager. Use PowerShell in the repository root.

~~~powershell
.venv\Scripts\python.exe -I -B cis-fork\tools\odbc_probe.py --capabilities
~~~

The optional direct comparison loads native code into a child process
with your account's privileges. Use only a trusted, verified driver of
matching bitness. Never use a library from an issue attachment. Supply
its absolute path explicitly. For the standard combined x64 installation
with x64 Python use the following command.

~~~powershell
.venv\Scripts\python.exe -I -B cis-fork\tools\odbc_probe.py --capabilities --direct-library "$env:ProgramFiles\SQLiteODBC-CIS\x64\sqlite3odbc-cis.dll"
~~~

On Linux use the same extracted package and virtual environment as
above. The first invocation uses the system search path. Start in a
clean shell without a manager override. The second uses the private
manager. Compare the reports from separate processes.

~~~bash
driver=$(realpath "$package"/sqlite3odbc-cis-*.so)
.venv/bin/python -I -B cis-fork/tools/odbc_probe.py --driver "$driver" --capabilities --direct-library "$driver"
"$package/cis-odbc" .venv/bin/python -I -B cis-fork/tools/odbc_probe.py --driver "$driver" --capabilities --direct-library "$driver"
~~~

For a registered driver use its name with `--driver`. Passing a path
to `--driver` alone never enables direct calls. When both Linux paths
are present they must identify the same file. If the driver supplies
its revision, each native route must read back that revision. The
revision does not authenticate a file. Verify its origin before use.

### Read the capability report

1. Check `connected` at the top level. A provider, connection or
   revision failure stops before the optional comparison. With a
   successful inventory, `capabilities` contains `manager_w` and
   `manager_a`, plus `direct_w` only when requested. Each route uses
   a fresh ODBC 3.8 connection in an isolated process with a 15-second
   deadline. The route's own `connected` field describes that connection.
2. Check `status` and then the fields below. `supported` means that the
   experiment passed, `unsupported` records an explicit negative answer,
   `unavailable` means this route cannot perform a check, and `not_tested`
   means no conclusion was drawn. `different` preserves a recognized
   discrepancy. A failed operation, unexpected response, timeout or
   worker crash gives `failed` and a nonzero exit. A recognized difference
   or missing optional capability by itself does not set `ok=false`.
3. Compare the routes before attributing an error to the driver. For
   example a 12-byte ASCII name can produce `name_null=24`,
   `name_short=24` and `name_full=12` through ANSI. Use a complete
   [Unicode retry](../cis-fork/ODBC_API.md#read-a-complete-column-name).
   A successful retry does not make the short count correct.

| Report field | What was measured |
| --- | --- |
| `function_N` and `bitmap_N` | Individual SQLGetFunctions request and ODBC 3 bitmap for SQLCancel (5), SQLColAttribute (6), SQLGetInfo (45), SQLGetDiagField (1010) and SQLCancelHandle (1022, also 1550 on Windows). HY095 is a lookup result. |
| `info`, `async_mode`, `*_limit`, `manager_version_state` | SQLGetInfo values and optional manager version lookup. A zero name limit means unknown. The direct route does not request a manager version. |
| `name_*` and `diag_*` | Expected and observed bytes for SQLColAttribute and SQLGetDiagField, respectively. The ANSI route first checks W on the same handle. `wide_length` indicates a retained wide count. `wide_length_missing_nul` also records a missing short-buffer terminator. No message text is saved. |
| `cancel_handle_export`, `statement_cancel`, `completion`, `reuse` | Availability of the entry point, a real statement experiment, completion SQLSTATE and verification on the same handle. Look for HY008 and successful reuse even if discovery reported HY095. |
| `connection_cancel` | Always `not_tested` here. A canceled statement does not establish connection cancellation. |

The cancellation experiment uses a finite recursive calculation and a
temporary table on an in-memory connection. Forcing evaluation during
execution also covers StepAPI without depending on when a SELECT first
fetches data. Reuse checks that the canceled operation added no row.
Repeat with `--step-api` for the second mode. Add `--self-test` for
the separate disposable file test. With `--issue-zip` the same filtered
report is included in the [optional attachment](#prepare-an-issue-attachment).
Compare [Windows](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#native-alpha2-capabilities)
with [Linux and Wine](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#alpha2-odbc-capabilities).
In the recorded Windows run, lookup 1022 returned HY095 but 1550
was supported and cancellation worked. Check completion and reuse
before deciding whether a client can cancel a statement.

## Prepare an issue attachment

You can [report a problem](../CONTRIBUTING.md#report-a-problem) with just
an example. To include a diagnostic, use the source-tree tool from
0.13.0-alpha.6 or later. The installed driver can be older. Follow the
[Python setup above](#check-a-connection-without-a-dsn) and run the same
command with `--issue-zip` in a writable folder. These examples assume the
repository root and the virtual environment created above.

Windows with the registered driver, in PowerShell or cmd.exe

~~~bat
.venv\Scripts\python.exe -I -B cis-fork\tools\odbc_probe.py --issue-zip
~~~

Linux with the unpacked package and the system manager

~~~bash
.venv/bin/python -I -B cis-fork/tools/odbc_probe.py --driver "$package"/sqlite3odbc-cis-*.so --issue-zip
~~~

For a registered driver on Linux or macOS, omit `--driver` and its argument
if you use the default name. Add `--self-test` for the disposable file test.

1. Look for a new `sqliteodbc-report-*.zip` in the current folder. The tool
   prints the generated filename on standard error. Each run gets a new name.
2. Open `summary.txt` and `report.json`. The JSON matches standard output.
   The summary adds the Python platform, requested checks and, on failure,
   the last operation. For example, `SQLPrimaryKeys` with `HY000` under Wine
   can indicate a [manager compatibility problem](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#wine-primary-key-lookup)
   even when the in-memory check succeeds.
   Under Wine, Windows Python reports Windows. Mention Wine and its version
   in your issue. The tool collects no surrounding files or application logs.
3. Review both files. If you want to share them, attach just this ZIP to
   your GitHub issue. Nothing is uploaded automatically. Leave out full
   console captures, traces and working databases.

Exit 0 means the requested checks passed. A failure such as a missing
driver or Python provider can still produce a useful ZIP with exit 1.
Invalid arguments return 2 without creating a file. Exit 3 means saving
the ZIP failed. Check free space and folder permissions. The JSON on
standard output still describes the probe result.

## A connection works but catalog lookup fails under Wine

If the memory check succeeds and the file test stops at `SQLPrimaryKeys`,
record the Wine version, driver version and last operation. The
[Windows catalog comparison](../cis-fork/tests/README.md#windows-catalog-comparison)
uses disposable data to compare six functions. Start with the failing
function on `manager-ANSI`, then try `manager-W` and `direct-W` on the same DLL.
A difference between the two manager entry points helps isolate the call
that fails. Use `manager-A` separately to test the explicitly suffixed
export. It can terminate its isolated test process on Wine.

See the [observed results](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#alpha7-windows-catalog-matrix)
and [WineHQ #61162](https://bugs.winehq.org/show_bug.cgi?id=61162).
Keep omitted arguments distinct from empty strings. Substituting empty
strings in a real client can change which tables or keys it finds.

## Collect a diagnostic

First [identify the loaded driver](../cis-fork/ODBC_API.md#identify-a-loaded-driver)
inside the affected application. For an older build without the SQL functions,
compare the installed file with a trusted package and its build record.

Read all diagnostic records on the failing handle before the next ODBC
operation. Retain SQLSTATE, native code, message, row and column when
available. A reported SQLite syntax offset counts UTF-8 bytes from zero
within the failing statement. Check whether the message refers to
translated SQL.

Use the [Windows trace controls](../cis-fork/README.md#trace-file-and-diagnostics)
only with synthetic data. Reproduce one operation, close the client
and turn tracing off. Logs can contain SQL, paths and values. Share a
minimal redacted reproduction through the [issue templates](../CONTRIBUTING.md).
Do not publish private databases, connection strings or raw traces.
