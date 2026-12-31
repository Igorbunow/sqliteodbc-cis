# C++/CLI and the .NET Framework

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Visual Studio](../../MANAGED.md)

**Verification pending** on Windows with MSVC, the C++/CLI optional
component and a matching .NET Framework developer pack. From the x86
or x64 Visual Studio Developer Command Prompt run

~~~bat
cl /nologo /clr /MD examples\languages\cpp-cli\ReadDemo.cpp /FeReadManaged.exe
ReadManaged.exe
~~~

[ReadDemo.cpp](ReadDemo.cpp) uses `%db` to pass a handle to a managed
object declared with stack semantics. Expect `PASS Unicode label`.
For an existing CLR console project add System.Data and use the sample
as its only entry point. Modern .NET supports [Windows C++/CLI libraries](https://learn.microsoft.com/en-us/dotnet/core/porting/cpp-cli)
with a separate executable host. Keep this standalone EXE on .NET Framework.
For a native application use [C++](../cpp/README.md).
