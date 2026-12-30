# Troubleshooting

[Documentation](README.md) · [Sample connection](GETTING-STARTED.md) · [Report a bug](../CONTRIBUTING.md)

Start with the smallest failing query on a copy. Keep the application,
driver manager, driver and SQLite engine versions separate. The same
file can behave differently through a different manager or binding.

| Symptom | First check | Next step |
| --- | --- | --- |
| Driver absent or DSN unknown | Check the client process architecture, DSN scope and exact driver name. | [Windows registry views](../cis-fork/README.md#combined-windows-installer) or [Linux private configuration](../cis-fork/packaging/LINUX.md#private-installation-and-rollback) |
| Empty database or wrong tables | Confirm the absolute path. Set `NoCreat=1`. Check duplicate DSN names and cached connection strings. | Review [path overrides](../cis-fork/COMPATIBILITY.md#windows-dsn-connection-policies) and start a fresh process. |
| Correct in SQLite, garbled in a client | Compare the original value with SQL_C_WCHAR, then SQL_C_CHAR. Check the manager, locale and active ANSI page. | [Text paths](../cis-fork/unicode/INTERNATIONAL.md#choosing-a-client-path) and [Capture display checks](../cis-fork/CAPTURE-LOCALES.md#identify-the-failing-view) |
| Text contains literal question marks in storage | Check data before insertion and after an independent read. | Recover from an intact source. On Windows use wide binding or test `StrictOEMCP=1` with `OEMCP=1`. |
| SQLSTATE 01004, 22001 or 22018 | Check buffer capacity, length units, declared character width and representability. | [Input and conversion policies](../cis-fork/COMPATIBILITY.md). A truncated output and a rejected input need different handling. |
| Commit, rollback or update surprises | Check autocommit, `NoTXN`, read-only overrides, grants and the exact row key. | [Transactions and results](../cis-fork/ODBC_API.md#transactions-and-results). Inspect the file with a second connection. |
| Locked database or timeout | Close pending cursors, finish transactions and identify other writers. | Distinguish the SQLite lock timeout in milliseconds from the query timeout in seconds. |
| R-Tree initialization or schema discovery fails | Check whether `UnicodeSearch=1` is active. | Test an ordinary connection with `ReadOnly=1`. See [engine behavior](SQLITE.md). |
| A packaged manager fix seems absent | A running application may already have loaded the system manager. | Restart through [cis-odbc](../cis-fork/packaging/LINUX.md#choosing-a-driver-manager). |
| Setup reports a file in use | Close ODBC clients, administrators and command windows in that folder. | Use the [installer recovery steps](../cis-fork/README.md#combined-windows-installer). |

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
