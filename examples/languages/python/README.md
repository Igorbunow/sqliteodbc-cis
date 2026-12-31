# Python with pyodbc

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Manual first query](../../../docs/GETTING-STARTED.md)

Use Python 3 in the same architecture as the driver. On Debian the
distribution package `python3-pyodbc` works with the system Python.
Alternatively create a private environment. When building pyodbc from source
install the compiler, Python headers and [unixODBC development files](../../SETUP.md#linux)
first. On macOS install Homebrew unixODBC and use a matching Python.
For a source build there set `CPPFLAGS="-I$(brew --prefix unixodbc)/include"`
and `LDFLAGS="-L$(brew --prefix unixodbc)/lib"` in the build environment.

| Step | Windows | Linux or macOS |
| --- | --- | --- |
| Create | `py -3 -m venv examples\.venv` | `python3 -m venv examples/.venv` |
| Install | `examples\.venv\Scripts\python.exe -m pip install pyodbc` | `examples/.venv/bin/python -m pip install pyodbc` |
| Read | `examples\.venv\Scripts\python.exe examples\languages\python\read_demo.py` | `examples/.venv/bin/python examples/languages/python/read_demo.py` |

[read_demo.py](read_demo.py) checks `cursor.execute(sql, 1)` and prints
the driver name, SQLite version and `Café 東京`. On an older Windows
console set `-X utf8` for a modern Python process and use a suitable terminal
font. With distribution Python use `python3 examples/languages/python/read_demo.py`.

For a separate **DSN-free transaction** run [transaction.py](transaction.py)
with that same interpreter. It needs the registered driver name
`SQLite3 ODBC Driver (CIS fork)`, also defined by the private profile.
It opens `:memory:`, commits one row, rolls back another and reads the
result before closing. Expect `PASS committed 1, rolled back 2`.
Avoid changing its target to a live file. See [measurement reads](../../industrial/README.md)
for NULL handling and units.

**Verification pending** on native Windows and macOS. Both programs ran on
Debian and with Windows x64 Python in Wine.
