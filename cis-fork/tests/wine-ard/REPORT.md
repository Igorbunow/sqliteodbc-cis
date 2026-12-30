# odbc32 rejects explicit descriptor allocation on a connected ODBC 3 handle

This is a local test record. The accompanying code was generated with
LLM assistance and is outside [WineHQ contribution policy](https://gitlab.winehq.org/winehq/winehq/-/wikis/home#no-llm-generated-code).

## Reproduction

Use a Windows ODBC 3 driver with explicit descriptor support and an
in-memory database. No SQL statements, database files or DSNs are needed.
[odbc_desc.c](odbc_desc.c) is a standalone MinGW client. Pass the
registered driver name, without braces, in a **private** win64 Wine prefix.
These commands use the WineHQ launcher for both architectures.

~~~bash
x86_64-w64-mingw32-gcc -Wall -Wextra -Werror -O2 -municode odbc_desc.c -lodbc32 -o odbc_desc.exe
wine odbc_desc.exe DuckDB
wine odbc_desc.exe DuckDB std
~~~

The second invocation changes only the descriptor allocation entry point.
The client checks environment creation, the ODBC 3 setting, DBC allocation
and connection before printing the result. Exit 1 means setup or cleanup
failed. Exit 2 indicates descriptor allocation failed or returned no
handle. Exit 0 requires allocation, handle release and cleanup.

## Expected and observed behavior

With both DuckDB ODBC x64 and SQLiteODBC-CIS x64, the connection succeeds.
Both functions return `SQL_INVALID_HANDLE` (−2) with a null descriptor on
WineHQ Stable 11.0 and with the original Wine master ODBC module at
[`4b6832c74120862389b8a273a68a00efd1fbc288`](https://github.com/wine-mirror/wine/commit/4b6832c74120862389b8a273a68a00efd1fbc288).
The [allocation contract](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlallochandle-function?view=sql-server-ver17#allocating-a-descriptor-handle)
assigns an explicit descriptor to a connection. A supporting driver should
receive the DBC and return a descriptor which can be freed.

The guarded DuckDB client passed both allocation and free sequences on
native Windows build 22622 x64. On unmodified WineHQ Devel 12.0-rc3
the same client connected but received −2 for both requests.
The standalone client confirmed both failures in the same fresh prefix.
This comparison did not reach shared descriptor release on Windows.

## Cause and local experiment

In [SQLAllocHandle](https://github.com/wine-mirror/wine/blob/4b6832c74120862389b8a273a68a00efd1fbc288/dlls/odbc32/proxyodbc.c#L669-L685),
the manager checks the input against `SQL_HANDLE_STMT` and exits before
calling the driver. The Std entry point repeats this check. The
[patch](odbc32.patch) locks the DBC, uses it as the explicit descriptor's
parent and passes the underlying connection handle to the driver.
The four automatic descriptors stay statement-owned. For `SQL_HANDLE_DESC`,
the Std entry point uses the regular allocator, as required by the
[ODBC mapping](https://learn.microsoft.com/en-us/sql/odbc/reference/syntax/sqlallochandle-function?view=sql-server-ver17#allocating-an-environment-handle).
Other handle types keep their existing behavior.

The regression in `dlls/odbc32/tests/odbc32.c` uses Wine's own test driver.
It checks both entry points, the underlying DBC argument, a non-null
descriptor, and the driver's free callback. Neither third-party driver is
required for this test. The expanded test fails on the original module
on both i386 and x86_64. With the patch, each reports 0 failures,
0 skips and 38 existing todos. Each architecture ran 597 assertions in
the combined setup and 591 in a fresh prefix without SQLiteODBC-CIS.
The suite also checks enumerated drivers, so totals depend on the prefix.
With both x64 drivers the client received a handle, freed it and disconnected.

These are PE module tests on a WineHQ 11.0 runtime. Native Windows
conformance of the new Wine test and the Unix driver bridge remain untested.
The change addresses allocation only. Shared descriptor behavior also
depends on the driver.
