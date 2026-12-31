# C++98 with automatic handle cleanup

[Catalog](../../README.md) · [Set up CISDemo](../../SETUP.md) · [C++Builder](../../LEGACY.md) · [C++/CLI](../cpp-cli/README.md)

[read.cpp](read.cpp) checks the label. [reader.hpp](reader.hpp) owns
each handle and releases statements before the connection. It includes
[native.h](../native.h) and also serves [Java](../java/README.md).
Use the [C prerequisites](../c/README.md) and enable C++ exceptions.

| Toolchain | Build from the repository root | Run |
| --- | --- | --- |
| GCC | `g++ -std=c++98 examples/languages/cpp/read.cpp -lodbc -o read-cpp` | `./read-cpp` |
| Clang | `clang++ -std=c++98 examples/languages/cpp/read.cpp -lodbc -o read-cpp` | `./read-cpp` |
| Visual Studio Developer Command Prompt | `cl /nologo /EHsc /W4 examples\languages\cpp\read.cpp /Feread-cpp.exe odbc32.lib` | `.\read-cpp.exe` |
| MinGW-w64 | `g++ -std=c++98 -static examples/languages/cpp/read.cpp -lodbc32 -o read-cpp.exe` | `.\read-cpp.exe` |
| Debian cross-build | `x86_64-w64-mingw32-g++ -std=c++98 -static examples/languages/cpp/read.cpp -lodbc32 -o read-cpp.exe` | [Wine](../../wine/README.md) or Windows |

For x86 use `i686-w64-mingw32-g++`. On macOS run

~~~sh
odbc=$(brew --prefix unixodbc)
clang++ -std=c++98 -I"$odbc/include" examples/languages/cpp/read.cpp -L"$odbc/lib" -lodbc -o read-cpp
./read-cpp
~~~

Expect `PASS 7 UTF-16 code units`. The connection and SQL are ASCII.
`SQLGetData(..., SQL_C_WCHAR, label, sizeof(label), &bytes)` reports
**bytes**, excluding the terminator. The sample checks a bounded field with
two-byte SQLWCHAR. For arbitrary text, [stream the result](../../../cis-fork/ODBC_API.md).
Try [C](../c/README.md) to distinguish byte content from conversion errors.

**Verification pending** on native Windows, MSVC, C++Builder, legacy guests
and macOS. GCC and Clang ran on Debian, MinGW x86/x64 in Wine.
