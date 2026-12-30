# Troubleshooting

[Documentation](README.md) · [Sample connection](GETTING-STARTED.md) · [Report a bug](../CONTRIBUTING.md)

Start with the smallest failing query on a copy. Keep the application,
driver manager, driver and SQLite engine versions separate. The same
file can behave differently through a different manager or binding.

| Symptom | First check | Next step |
| --- | --- | --- |
| Driver absent or DSN unknown | Check the client process architecture, DSN scope and exact driver name. | [Windows registry views](../cis-fork/README.md#combined-windows-installer) or [Linux private configuration](../cis-fork/packaging/LINUX.md#private-installation-and-rollback) |
| `[1;32m` or arrows around the SQLite prompt | At a fresh prompt run `.prompt --no-color`. | [Windows console colors and result escaping](#sqlite-prompt-shows-color-codes) |
| Empty database or wrong tables | Confirm the absolute path. Set `NoCreat=1`. Check duplicate DSN names and cached connection strings. | Review [path overrides](../cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies) and start a fresh process. |
| Correct in SQLite, garbled in a client | Compare the original value with SQL_C_WCHAR, then SQL_C_CHAR. Check the manager, locale and active ANSI page. | [Text paths](../cis-fork/unicode/INTERNATIONAL.md#choosing-a-client-path) and [Capture display checks](../cis-fork/CAPTURE-LOCALES.md#identify-the-failing-view) |
| Text contains literal question marks in storage | Check data before insertion and after an independent read. | Recover from an intact source. On Windows use wide binding or test `StrictOEMCP=1` with `OEMCP=1`. |
| SQLSTATE 01004, 22001 or 22018 | Check buffer capacity, length units, declared character width and representability. | [Input and conversion policies](../cis-fork/COMPATIBILITY.md). A truncated output and a rejected input need different handling. |
| Commit, rollback or update surprises | Check autocommit, `NoTXN`, read-only overrides, grants and the exact row key. | [Transactions and results](../cis-fork/ODBC_API.md#transactions-and-results). Inspect the file with a second connection. |
| Locked database or timeout | Close pending cursors, finish transactions and identify other writers. | Distinguish the SQLite lock timeout in milliseconds from the query timeout in seconds. |
| R-Tree initialization or schema discovery fails | Check whether `UnicodeSearch=1` is active. | Test an ordinary connection with `ReadOnly=1`. See [engine behavior](SQLITE.md). |
| A packaged manager fix seems absent | A running application may already have loaded the system manager. | Restart through [cis-odbc](../cis-fork/packaging/LINUX.md#choosing-a-driver-manager). |
| Setup reports a file in use | Close ODBC clients, administrators and command windows in that folder. | Use the [installer recovery steps](../cis-fork/README.md#combined-windows-installer). |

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
