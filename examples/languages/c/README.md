# C with ODBC 3

[Catalog](../../README.md) · [Set up CISDemo](../../SETUP.md) · [Classic compilers](../../LEGACY.md)

[read.c](read.c) uses [native.h](../native.h). Keep their relative paths.
From the repository root, compile one version. The Windows import library
belongs to the **manager**. You do not link SQLite into the application.

| Toolchain | Build | Run |
| --- | --- | --- |
| Linux GCC | `gcc -std=c89 -Wall examples/languages/c/read.c -lodbc -o read-c` | `./read-c` |
| Linux Clang | `clang -std=c89 -Wall examples/languages/c/read.c -lodbc -o read-c` | `./read-c` |
| Visual Studio Developer Command Prompt | `cl /nologo /W4 /TC examples\languages\c\read.c /Feread-c.exe odbc32.lib` | `.\read-c.exe` |
| MinGW-w64 on Windows | `gcc -std=c89 examples/languages/c/read.c -lodbc32 -o read-c.exe` | `.\read-c.exe` |
| MinGW-w64 on Debian | `i686-w64-mingw32-gcc -std=c89 -static examples/languages/c/read.c -lodbc32 -o read-c.exe` | [Wine](../../wine/README.md) or a matching Windows host |

For MSVC install **Desktop development with C++** with the Windows SDK.
Use the **x86** or **x64 Native Tools Command Prompt** matching the client.
In the IDE choose an Empty Project, add the existing C file, use the Console
subsystem and add `odbc32.lib` in **Linker → Input → Additional Dependencies**.
Disable precompiled headers for this file. For a 64-bit Debian cross-build
replace `i686` with `x86_64`. On macOS after [setup](../../SETUP.md#macos) use

~~~sh
odbc=$(brew --prefix unixodbc)
clang -std=c89 -I"$odbc/include" examples/languages/c/read.c -L"$odbc/lib" -lodbc -o read-c
./read-c
~~~

Expected output is `PASS 436166C3A920E69DB1E4BAAC`. The critical call binds
a 32-bit integer. The value lives until `SQLExecute` completes.

~~~c
SQLBindParameter(stmt, 1, SQL_PARAM_INPUT, SQL_C_SLONG, SQL_INTEGER,
                 10, 0, &id, sizeof(id), NULL)
~~~

The file checks return codes and prints the first diagnostic. Production
code should collect all records, check NULL and truncation and avoid logging
private data. See [C++ for wide text](../cpp/README.md).

**Verification pending** on native Windows including MSVC and Borland,
on legacy guests and macOS. GCC and Clang ran on Debian, MinGW x86/x64 in Wine.
