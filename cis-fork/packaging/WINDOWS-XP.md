# Experimental Windows XP package

Use an isolated offline test VM with a backup. Target Windows XP x86 SP3
or Windows XP Professional x64 SP2. These binaries are unsigned. Windows XP
is obsolete. Use a modern Windows build on supported systems. Never use
untrusted databases, SQL, DBC files or extensions for this experiment.

## Choose a package

On the build host run `sha256sum -c SHA256SUMS` in the download directory.
Transfer the verified files to the VM. The outer ZIP downloaded from
GitHub Actions contains the installer, portable ZIP and manifest.

* Portable ZIP. Extract into a new directory. Check its own SHA256SUMS
  on the build host too. Use x86 for 32-bit applications and x64 for
  64-bit applications. The portable test needs no administrator account,
  Python, DSN, installed driver or network.
* Installer. Take a VM snapshot. Close ODBC clients and sign in with
  local administrator rights. Start the XP installer, review the license
  and select Install. On x86 it installs x86 only. On x64 it installs
  both architectures under SQLiteODBC-CIS-XP in the 32-bit Program Files
  directory. Both views use the name **SQLite3 ODBC Driver (CIS XP experimental)**.
  No PATH update or default DSN is made. Uninstall a previous trial first.

## First test from the ZIP

Open Command Prompt inside the extracted x86 folder. Run these commands
in a new writable directory containing the portable files.

~~~bat
check-xp.exe xp 3.53.4
sqlite3.exe -batch -bail -init NUL sample.db "CREATE TABLE t(k INTEGER); INSERT INTO t VALUES(9007199254740993); SELECT sqlite_version(),k FROM t;"
mkdir images
cis-snapshot.exe create images first main=sample.db
cis-snapshot.exe verify images first
cis-snapshot.exe publish images first
cis-snapshot.exe current images
cis-dbc-gui.exe
~~~

Expect PASS, SQLite 3.53.4, the unchanged integer and a path ending in
`set-first`. The probe loads the DLL beside it and checks polling,
UTF-16, NFKC and BIGINT. It is included only in the ZIP. Close the GUI
without saving. Use DBC.md for the command-line tool with a disposable
configuration. On x64 repeat in the untouched x64 folder.

## Installed driver

Run `%SystemRoot%\System32\odbcad32.exe` for native applications.
On x64 use `%SystemRoot%\SysWOW64\odbcad32.exe` for 32-bit applications.
In User DSN select Add, the XP driver and Finish. Choose an unused name,
the full path to sample.db, BigInt and ReadOnly. Save and reopen
Configure. From a matching client select k from t. Expect 9007199254740993.
Record the OS service pack, client bitness, commit in build-info.txt,
SQLSTATE and the observed result. Remove only the temporary DSN.

Close all clients. In Add or Remove Programs remove SQLite ODBC CIS XP
experimental. Check that its entries disappeared in both applicable views
and that sample.db still opens in the portable CLI. Existing DSNs and
databases are left in place.

## Compatibility

SQLite is embedded in the driver, CLI and snapshot tool. The XP target
retains asynchronous polling. Driver Manager callback notification is
unavailable. The XP driver reports that limitation. Unsupported Windows
features cannot be inferred from a successful build or a Wine test.
Real XP, specific applications and their driver managers need separate
qualification. Do not open the only copy of a newer database with an
older engine. Preserve a verified backup first.
