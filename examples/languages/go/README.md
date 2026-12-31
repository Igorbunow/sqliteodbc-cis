# Go with database/sql or a native reader

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md) · [Wine](../../wine/README.md)

**Verification pending** on native Windows, macOS and older Go toolchains.
From `examples/languages/go` use a Go installation supporting [go.mod](go.mod).
The first command can download modules. Keep [go.sum](go.sum) for verification.

~~~sh
go mod download
go run .
~~~

[main.go](main.go) uses [alexbrainman/odbc](https://github.com/alexbrainman/odbc)
with `database/sql`. `sql.Open` prepares a pool. The bound `QueryRow` and
`Scan` exercise the actual connection. Expect `PASS Café 東京`.
To keep a binary run `go build -o read-go .` and `./read-go`, or
`go build -o read-go.exe .` and `.\read-go.exe` on Windows.

On Linux use cgo with a C compiler and unixODBC development files. On
macOS set `CGO_CFLAGS="-I$(brew --prefix unixodbc)/include"` and
`CGO_LDFLAGS="-L$(brew --prefix unixodbc)/lib"` in the exported environment
if needed. The Windows adapter uses the Windows manager directly.
Do not assume that today's Go runtime can target an obsolete guest.

## A second route for applications you can rebuild

On Wine 11 both Windows adapter builds stopped at `SQLSetEnvUIntPtrAttr`
before connection. A trace showed attribute 201 (pooling) ignored and
202 (`SQL_ATTR_CP_MATCH`, relaxed) returning SQL_ERROR without a diagnostic
record. `SetMaxOpenConns` cannot affect the adapter's package initialization.

[interop/main.go](interop/main.go) calls a [small C interface](interop/bridge.cpp)
to the shared C++ reader. It uses ordinary ODBC handles without requesting
pooling. It reads this single field and does not implement a general SQL
adapter. Install C and C++ compilers, enable cgo and run `go run ./interop`.
On macOS set `CGO_CXXFLAGS` like `CGO_CFLAGS`. On Windows use a matching
MinGW-w64 GCC and G++ on PATH. For a Linux to Windows x64 cross-build run

~~~sh
GOOS=windows GOARCH=amd64 CGO_ENABLED=1 CC=x86_64-w64-mingw32-gcc CXX=x86_64-w64-mingw32-g++ go build -ldflags='-extldflags=-static' -o interop.exe ./interop
wine ./interop.exe
~~~

For x86 replace `amd64` with `386` and both `x86_64` prefixes with `i686`.
Both interop builds passed the same Unicode check on Wine. Changing source
is unnecessary for the [existing EXE investigation](../../wine/README.md#what-to-expect).
