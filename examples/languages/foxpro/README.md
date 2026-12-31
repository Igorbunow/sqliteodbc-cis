# Visual FoxPro SQL pass-through

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Old Windows](../../LEGACY.md)

**Verification pending** in a Windows Visual FoxPro development environment.
Use an x86 DSN and a new data session with no open tables. From the
FoxPro Command window in the source root run
`DO examples\languages\foxpro\ReadDemo.prg`. Compiled output may appear
beside the program, so use a writable copy.

[ReadDemo.prg](ReadDemo.prg) uses `SQLSTRINGCONNECT` and `SQLEXEC`.
The cursor name `cisresult` must be unused. Expect `PASS UTF-8 bytes`.
The program closes its cursor and disconnects. With an existing DBC,
verify its saved connection settings separately before adapting the query.
