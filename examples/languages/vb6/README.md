# Visual Basic 6

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Legacy setup](../../LEGACY.md)

**Verification pending** on Windows with VB6 and MSDASQL. Use a disposable
guest with the existing VB6 runtime and ADO. Register an **x86** DSN.
Open [ReadDemo.vbp](ReadDemo.vbp) in VB6. Under **Project Properties**
verify **Startup Object → Sub Main**. Press **F5** or choose **File → Make
ReadDemo.exe** and run that file. With a configured VB6 command prompt,
`VB6.EXE /make examples\languages\vb6\ReadDemo.vbp` builds the project.

[DemoMain.bas](DemoMain.bas) uses `CreateObject("ADODB.Connection")`
and `Provider=MSDASQL;DSN=CISDemo;`. Late binding avoids a fixed ADO
type-library reference. Expect a `PASS UTF-8 bytes` message. If the host
cannot create the COM object, check the installed runtime before testing SQL.
For an Office macro choose [VBA](../vba/README.md).
