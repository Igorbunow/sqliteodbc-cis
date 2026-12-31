# Pascal with SQLDB or ADO

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Old Windows](../../LEGACY.md)

Both programs use a named integer parameter and expect `PASS UTF-8 bytes`.
**Verification pending** for Delphi, Lazarus IDE, native Windows and macOS.

## Free Pascal and Lazarus

Install FPC with SQLDB and ODBC units. On Debian use `fp-compiler fp-units-db fp-units-fcl`
and `unixodbc-dev`. Set up the private profile on Unix. With the Windows
compiler select a matching Win32 or Win64 target. From the repository root run

~~~sh
fpc examples/languages/pascal/read_fpc.pas
./examples/languages/pascal/read_fpc
~~~

On Windows run `.\examples\languages\pascal\read_fpc.exe`. On macOS
check that the installed ODBCConn unit can find Homebrew unixODBC. For
static import search paths add `-Fl"$(brew --prefix unixodbc)/lib"`.
In Lazarus open [read_fpc.pas](read_fpc.pas) as a program, choose an
application without forms, build and run in a terminal. `Conn.DatabaseName`
holds the DSN. `Tx.Rollback` ends the read transaction.

## Delphi with dbGo

Open [ReadDelphi.dpr](ReadDelphi.dpr) in a Windows Delphi installation
with ADO components, or run `dcc32 examples\languages\pascal\ReadDelphi.dpr`
from a RAD Studio prompt. Run `ReadDelphi.exe` in the compiler's output folder.
Choose **Win32** for a 32-bit DSN. Use `dcc64` only with an available Win64
toolchain, provider and driver. The original unit names suit older editions.
With a namespaced RTL set the project unit scopes or use `System.SysUtils`,
`Winapi.ActiveX` and `Data.Win.ADODB`.

The console program initializes COM and opens `Provider=MSDASQL;DSN=CISDemo;`.
In a form, reuse the host's COM initialization, set `LoginPrompt=False`
and connect a [TADOQuery](https://docwiki.embarcadero.com/Libraries/Athens/en/Data.Win.ADODB.TADOQuery.SQL)
to the same connection. Assign `Parameters.ParamByName('id').Value := 1`
before `Open`. A missing provider is a separate prerequisite from a missing DSN.
