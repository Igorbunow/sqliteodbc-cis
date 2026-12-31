# F# and System.Data.Odbc

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Visual Studio, Framework and Mono](../../MANAGED.md)

Run `dotnet run --project examples/languages/fsharp/CisFSharp.fsproj` with
the .NET 10 SDK. In [ReadDemo.fs](ReadDemo.fs) the `use` bindings dispose
the command before the connection. Matching `:? string as label` rejects
a missing result or DBNull. The program prints `PASS Unicode label` on
an exact match. In a multi-file project put the entry point last in compile
order and keep FSharp.Core compatible with the target runtime.

**Verification pending** on Windows, Microsoft .NET Framework and macOS.
