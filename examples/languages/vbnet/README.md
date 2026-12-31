# Visual Basic .NET

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Visual Studio, Framework and Mono](../../MANAGED.md)

Run `dotnet run --project examples/languages/vbnet/CisVisualBasic.vbproj`
with the .NET 10 SDK. [ReadDemo.vb](ReadDemo.vb) uses `Option Strict On`,
`Using` and `OdbcType.Int`. `expected.Equals(query.ExecuteScalar())`
can compare the result with a .NET string even if the provider returns
DBNull for an empty field. No row and NULL both fail this check.
Expect `PASS Unicode label`. For an existing Windows forms application keep
its own entry point and move the query into a method. See [VB6](../vb6/README.md)
for a classic Visual Basic project using COM.

**Verification pending** on Windows, Microsoft .NET Framework and macOS.
