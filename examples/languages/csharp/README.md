# C# and OdbcDataReader

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Visual Studio, Framework and Mono](../../MANAGED.md)

Run `dotnet run --project examples/languages/csharp/CisCSharp.csproj` with
the .NET 10 SDK. [ReadDemo.cs](ReadDemo.cs) opens the DSN, binds id 1
and checks exactly one row. `rows.IsDBNull(0)` guards `rows.GetString(0)`.
The nested `using` blocks dispose the reader before the command and database.

For a classic project import the same file with a System.Data reference.
On Mono run `mcs -r:System.Data -out:ReadCS.exe examples/languages/csharp/ReadDemo.cs`
then `mono ReadCS.exe`. Expect `PASS Unicode label` on both routes.
**Verification pending** on Windows, Microsoft .NET Framework and macOS.
