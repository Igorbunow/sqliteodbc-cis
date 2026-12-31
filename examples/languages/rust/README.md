# Rust with odbc-api

[Catalog](../../README.md) · [Prepare CISDemo](../../SETUP.md)

Install stable Rust with Cargo, a working linker and the ODBC development
files. On Windows choose the MSVC target matching the DSN and install the
Visual Studio C++ Build Tools and Windows SDK. On macOS use Command Line
Tools and `export LIBRARY_PATH="$(brew --prefix unixodbc)/lib"` if needed.
Build and run from the repository root.

~~~sh
cargo build --locked --manifest-path examples/languages/rust/Cargo.toml
cargo run --locked --manifest-path examples/languages/rust/Cargo.toml
~~~

[Cargo.toml](Cargo.toml) chooses wide ODBC and [Cargo.lock](Cargo.lock)
records the dependency resolution. The first build needs crate access.
[main.rs](src/main.rs) binds `&1_i32`, reads column 1 with `get_wide_text`
and checks the UTF-16 conversion. Expect `PASS Café 東京`. On Linux use
the unixODBC headers and library matching the client ABI.
**Verification pending** on native Windows and macOS.
