# Windows Script Host

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Old Windows](../../LEGACY.md)

**Verification pending** on machines where VBScript, ADO and MSDASQL are
already available and permitted. Inspect [ReadDemo.vbs](ReadDemo.vbs).
In Command Prompt run `cscript.exe //nologo examples\languages\vbscript\ReadDemo.vbs`.
For 32-bit ODBC from a 64-bit prompt use
`%SystemRoot%\SysWOW64\cscript.exe //nologo examples\languages\vbscript\ReadDemo.vbs`.

The script opens the DSN with `ADODB.Connection` and calls `db.Execute`.
Expect `PASS UTF-8 bytes` and exit code 0. If scripts are disabled,
keep that policy and use a [compiled reader](../c/README.md).
