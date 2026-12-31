# Visual Studio, .NET and Mono

[Catalog](README.md) · [Create CISDemo](SETUP.md) · [Older Windows](LEGACY.md)

Choose the runtime already used by your client. **.NET Framework** is the
classic Windows family, including 2.0 through 4.x. **.NET** is the newer SDK
family. Mono can run many classic managed programs on Unix, using the **native**
ODBC manager there. You can keep the same query in all three.

| Project type | Open or build | ODBC dependency |
| --- | --- | --- |
| Native Visual C or C++ | [C](languages/c/README.md) or [C++](languages/cpp/README.md) | Windows SDK and `odbc32.lib` |
| Modern C#, VB.NET, F# | [Demo.sln](languages/Demo.sln) | SDK projects reference [System.Data.Odbc](https://www.nuget.org/packages/System.Data.Odbc/) |
| Classic managed Windows | Same [C#](languages/csharp/ReadDemo.cs), [VB.NET](languages/vbnet/ReadDemo.vb), [F#](languages/fsharp/ReadDemo.fs) files or [C++/CLI](languages/cpp-cli/README.md) | Framework `System.Data.dll` and the [installed manager](https://learn.microsoft.com/en-us/dotnet/framework/data/adonet/data-providers) |
| Mono | [Build the three readers](#mono-on-unix) | Mono System.Data and a matching unixODBC |
| Visual Studio 6 era | [VB6](languages/vb6/README.md), [Visual FoxPro](languages/foxpro/README.md), [Visual C++](LEGACY.md) | Native ODBC or ADO via MSDASQL |

Install a matching driver and [CISDemo](SETUP.md) first. All three managed
samples expect `PASS Unicode label`. For ODBC the order of the `?` markers
determines binding, even when the provider also asks for parameter names.

~~~csharp
query.CommandText = "SELECT label FROM sample WHERE id = ?";
query.Parameters.Add("id", OdbcType.Int).Value = 1;
~~~

## Modern .NET

The solution targets .NET 10. Install a compatible [.NET SDK](https://dotnet.microsoft.com/download/dotnet)
for your OS and CPU. Check `dotnet --list-sdks` and `dotnet --info`. A runtime
alone cannot build projects. The first restore needs NuGet access or a local
package source. From the repository root on Windows, Linux or macOS run

~~~sh
dotnet restore examples/languages/Demo.sln
dotnet build examples/languages/Demo.sln --no-restore
dotnet run --no-build --project examples/languages/csharp/CisCSharp.csproj
dotnet run --no-build --project examples/languages/vbnet/CisVisualBasic.vbproj
dotnet run --no-build --project examples/languages/fsharp/CisFSharp.fsproj
~~~

In Visual Studio use a version supporting the target SDK with **.NET desktop
development** and F# tooling. Open the solution, restore packages, right-click
one project, choose **Set as Startup Project**, build and press **Ctrl+F5**.
If adapting to another target, choose a compatible package version and retest.
`Any CPU` follows the launched host. Check `Environment.Is64BitProcess` on
recent runtimes or `IntPtr.Size` (4 or 8) before choosing the driver.

## Classic .NET Framework

Use the existing developer command prompt with the intended targeting pack,
or create a **Console App (.NET Framework)** for that version. Add a reference
to **System.Data**, remove the template entry point and add the existing
source file. For F# keep the entry point last and retain the matching
FSharp.Core. Set the platform to x86 or x64 to match the DSN. Use **Build**
and **Start Without Debugging**. For C# and VB with Framework 2.0 or later,
typical commands for x86 from the repository root are

~~~bat
csc /nologo /platform:x86 /r:System.Data.dll /out:ReadCS.exe examples\languages\csharp\ReadDemo.cs
ReadCS.exe
vbc /nologo /platform:x86 /r:System.dll /r:System.Data.dll /out:ReadVB.exe examples\languages\vbnet\ReadDemo.vb
ReadVB.exe
~~~

For older toolchains without these switches use the IDE project settings.
With an installed F# compiler use `fsc --target:exe -r:System.Data.dll -o:ReadFS.exe examples\languages\fsharp\ReadDemo.fs`.
Check that the matching FSharp.Core is available at runtime. Very early
Framework projects may use an older provider or compiler. Inspect existing
references and language features before importing a file. The SDK solution
does not target Framework 1.x. Keep the guest offline and follow the
[legacy checklist](LEGACY.md). On XP or 2000 create a test DSN using that
guest's own driver.

## Mono on Unix

On Debian install `mono-devel` and [unixODBC](SETUP.md#linux).
Check `mono --version` and `mcs --version`. On macOS first verify the
available Mono distribution and Homebrew unixODBC use matching CPU slices.
Run in the shell where you set the private profile.

~~~sh
mcs -r:System.Data -out:ReadCS.exe examples/languages/csharp/ReadDemo.cs
mono ReadCS.exe
~~~

For VB and F# without a separate classic compiler, first restore the
[modern solution](#modern-net). The [optional builder](languages/build-mono.sh)
uses Python 3, SDK compilers, Mono 4.8 reference assemblies and the restored
netstandard2.0 FSharp.Core. It embeds the small VB runtime subset.
Set `MONO_REFS` to the absolute equivalent of `/usr/lib/mono/4.8-api`
if needed. Keep `FSharp.Core.dll` beside the F# binary. Use a fresh output
directory for each build.

~~~sh
sh examples/languages/build-mono.sh
mono examples/languages/build/mono/cs.exe
mono examples/languages/build/mono/vb.exe
mono examples/languages/build/mono/fs.exe
~~~

If Mono reports `odbc32.dll` missing, check the runtime's existing native
library mapping, architecture and search path. The Debian run resolved
`libodbc.so.2`. Use `MONO_LOG_LEVEL=debug MONO_LOG_MASK=dll mono ReadCS.exe`
on synthetic data to inspect loading. Keep logs private. On macOS check
the actual loaded manager before assuming the Homebrew DSN is visible.
Use [Wine](wine/README.md) separately for applications requiring Windows
COM or other Windows-only components. See [Mono ODBC](https://www.mono-project.com/docs/database-access/providers/odbc/).

**Verification pending** on Windows with Visual Studio, Microsoft .NET
Framework and macOS. All three readers ran on Debian under the SDK
runtime and Mono. A Mono reference profile does not certify Microsoft's CLR.
