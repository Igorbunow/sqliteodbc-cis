# Read a row from PowerShell

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [.NET provider](../../MANAGED.md)

Inspect [Read-Demo.ps1](Read-Demo.ps1) and use one command from the
repository root. No administrative session is needed. Follow your host's
script policy. Use a PowerShell distribution including System.Data.Odbc.

| Host | Run |
| --- | --- |
| Windows PowerShell | `powershell.exe -NoProfile -File .\examples\languages\powershell\Read-Demo.ps1` |
| PowerShell on Windows, Linux or macOS | `pwsh -NoProfile -File ./examples/languages/powershell/Read-Demo.ps1` |

On Windows x64, `%SystemRoot%\SysWOW64\WindowsPowerShell\v1.0\powershell.exe`
from a 64-bit command prompt starts the 32-bit host. Check `[IntPtr]::Size`
inside the chosen process. In an existing shell `[System.Data.Odbc.OdbcConnection]`
should resolve. If the provider is absent, use the [C# SDK project](../csharp/README.md)
with its own package reference.

`ExecuteScalar()` reads one field. An ordinal comparison avoids locale rules
and `finally` disposes both objects. Expect `PASS Unicode label`.
**Verification pending** in Windows PowerShell, on Windows and macOS.
