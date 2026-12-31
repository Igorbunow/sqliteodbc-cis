# Build from source

[Documentation](README.md) · [Testing](../cis-fork/tests/README.md) · [Contributing](../CONTRIBUTING.md)

For a new machine start with [local setup and emulators](LOCAL-BUILDS.md).
Run from a clean checkout on Debian 13. Use the same Bash session for
related commands. Start with `CIS_BUILD_VERSION` unset to use
[`cis-fork/VERSION`](../cis-fork/VERSION) for both paths and binaries. Use separate output directories
and the bundled source profile for reproducible packages. Check the
revision, target, engine and manager in `build-info.txt`. A cross-build
requires a separate runtime check on the target or under documented
emulation.

| Target | Procedure |
| --- | --- |
| Linux | [amd64](#linux-amd64-test-build), [i386 and musl](#linux-i386-and-musl-test-builds), [ARM64](#linux-arm64-test-build), [ARMv7 and RISC-V](#linux-armv7-and-risc-v-test-builds) |
| Windows | [Combined installer](#build-the-combined-installer), [x64](#windows-x64-cross-build), [x86](#windows-x86-test-build), [ARM64](#windows-arm64-test-build) |
| macOS | [Universal 2 build and native verification](#experimental-macos-build) |
| Components | [SQLite sources](#sqlite-source-profiles), [Windows translations](#adding-another-windows-ui-language), [DBC tools](../cis-fork/tools/dbc/README.md), [private unixODBC](../cis-fork/tools/unixodbc/README.md) |
| Validation | [Choose a regression](../cis-fork/tests/README.md#test-selection), [CI](#github-actions-builds), [Windows test station](#updating-the-windows-acceptance-station) |

For installation from a release, use the [platform guide](PLATFORMS.md).
Local builds do not publish releases.

## Package manuals

[The manual generator](../cis-fork/packaging/render_docs.py) keeps section
links local and includes the snapshot instructions in the Linux and
combined Windows manuals. Links to other source files use the build's
Git revision. They work online once that commit is public. The DBC guide
is also available as `DBC.md` with the optional converters. A standalone
x64 build from a source archive without Git lists source paths instead.
The standalone x86 test kit has a self-contained manual.

Preview a manual from the repository root without compiling. Replace
`windows` with `linux`, `win64`, `winarm64` or `dbc` as needed.

~~~bash
python3 -B cis-fork/packaging/render_docs.py windows "$(git rev-parse HEAD)"
python3 -B -m unittest discover -s cis-fork/tests -p 'test_documentation.py'
~~~

## Build on Debian 13

### Linux amd64 test build

Use a Git checkout, Bash, GCC, GNU binutils, Python 3, dpkg and
unixodbc-dev. Install autoconf, automake, libtool, libltdl-dev, patch,
xz-utils and curl for the private manager. The build fetches two
SHA-256 pinned source archives from Debian. For offline builds set
CIS_UNIXODBC_SOURCES to the absolute directory containing both files
listed in `cis-fork/tools/unixodbc/sources.sha256`. The package tests send UTF-8 through unixODBC ANSI calls.
Run them in a UTF-8 locale (for example, `export LC_ALL=C.UTF-8` in the
test shell). From the repository root, choose a new output directory.

~~~bash
out="$PWD"/dist/cis-linux-amd64-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-linux-amd64.sh "$out"
python3 -B cis-fork/tests/test_linux_package.py "$out" --commit "$(git rev-parse HEAD)"
~~~

The build verifies the bundled SQLite files and Unicode tables offline.
The versioned shared object and the CLI link the same engine and Unicode
objects. The driver exposes only ODBC symbols. The package contains
SHA256SUMS, build-info.txt, a read-only profile example, licenses and
[usage notes](../cis-fork/packaging/LINUX.md). Existing output directories are refused.
The optional --commit check expects clean build inputs from that revision.
Omit it when trying uncommitted changes. The package test relocates a
copy and uses temporary private profiles and databases. It checks ELF
dependencies, direct wide calls, unixODBC A/W and CLI interoperability.
It also checks the [UnicodeSearch preview](../cis-fork/README.md#dsn-unicode-search-preview)
and ordinary connections on the same handles. No files are installed.

For the full regression use Python with a matching pyodbc build.
See the [ARMv7 client requirement](#armv7-pyodbc-client) before testing
fast_executemany on that target.
The existing suites write evidence under cis-fork/tests/logs and expect
simple ASCII paths. Python linked with SQLite 3.46.1 can generate the
pinned FTS fixture. Otherwise append `--fixture /path/to/legacy.db`
with that same fixture. The runner completes all 15 suites and returns
a failure if any suite fails.

~~~bash
python3 -B cis-fork/tests/test_linux_package.py --manager bundled "$out" --commit "$(git rev-parse HEAD)" --regression
~~~

The strict regression with the packaged manager requires zero exceptions.
Only for manager investigations, run the strict comparison separately.

~~~bash
python3 -B cis-fork/tests/test_linux_package.py "$out" --regression --manager system
~~~

Both test_linux_package.py and test_linux_deployment.py default to
`--manager bundled`. Each logs the loaded library path and SHA-256.
Choose `--manager system` for the distribution's libodbc.so.2. The strict
system regression reports 42 ANSI message field failures on the
tested unixODBC 2.3.11, 2.3.12 and 2.3.14 libraries. The
[manager conversion test](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#unixodbc-message-conversion)
isolates the problem to the ANSI handling of SQL_DIAG_MESSAGE_TEXT.
Use SQLGetDiagRec or SQLGetDiagRecA for the tested ASCII messages.
Prefer SQLGetDiagRecW for Unicode text. For the separate
[compatibility check](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#linux-ansi-field-compatibility-decision),
run the same suites with explicit reporting of the known paired result.

~~~bash
python3 -B cis-fork/tests/test_linux_package.py "$out" --commit "$(git rev-parse HEAD)" --regression --manager system --allow-unixodbc-ansi-field
~~~

### Linux i386 and musl test builds

The current builds use the same bundled SQLite, Unicode tables
and private patched manager on all ten [Linux targets](../cis-fork/packaging/LINUX.md).
Use the target's Python, pyodbc, libodbcinst and libltdl for runtime
checks. Use an independent prefix per architecture and libc.
A 32-bit process can run on an amd64 kernel with 32-bit support.

On Debian i386 use the [amd64 prerequisites](#linux-amd64-test-build)
and select i386. On Debian amd64 with multilib GCC and 32-bit glibc
development files, extract i386 unixodbc-dev, libodbcinst2, libodbc2,
libltdl-dev and libltdl7 into one directory. Set CIS_I386_ROOT to
that directory and optionally CIS_I386_CC to the multilib GCC executable
for the build only. Use a simple absolute path without spaces.

On Alpine use native build-base, bash, binutils, coreutils, git,
python3, linux-headers, autoconf, automake, libtool, unixodbc-dev,
patch, tar, gzip, xz, grep, sed, gawk and findutils. Provide curl or
the same pinned offline sources. Select amd64-musl on x86_64,
i386-musl on x86, arm64-musl on aarch64, armhf-musl on armv7 or
riscv64-musl on riscv64.

~~~bash
export LC_ALL=C.UTF-8
target=i386
out="$PWD"/dist/cis-linux-$target-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-linux.sh "$target" "$out"
python3 -B cis-fork/tests/test_linux_package.py "$out" --commit "$(git rev-parse HEAD)" --regression --manager bundled --fixture /path/to/legacy.db
~~~

For a new target without a prior build, check private deployment in a
temporary directory. This covers rejected installs, the active driver,
CLI readback, DSNs, removal and reinstallation. For later builds replace
`--first` with `--previous /path/to/earlier-package` to exercise upgrades
and rollback as well.

~~~bash
python3 -B cis-fork/tests/test_linux_deployment.py "$out" --commit "$(git rev-parse HEAD)" --manager bundled --first
~~~

Supply the pinned SQLite 3.46.1 test database on systems with a
different SQLite. The 32-bit tests use the maximum unsigned SQLULEN
for SQL_ATTR_MAX_ROWS and check the MmapSize ceiling of 2147418112 bytes.
JournalSizeLimit and BIGINT values still exercise 64-bit storage.

For an emulated arm64-musl build on Debian amd64 use the AArch64 GCC
cross compiler, musl-dev, binutils and qemu-aarch64. Set
CIS_ARM64_MUSL_ROOT to a private extracted Alpine aarch64 root with
musl, musl-dev, libtool and unixodbc-dev and their dependencies.
Use a simple absolute path without spaces. This mode adapts Debian's
musl-gcc specs in a temporary directory. It runs the CLI under QEMU
and records the target dependencies. Native acceptance remains separate.

### Linux ARMv7 and RISC-V test builds

Select armhf or riscv64 on native Debian,
or append -musl on Alpine. The targets are ARMv7-A hard float with
VFPv3-D16 and RV64GC with LP64D. Use the same prerequisites as for
the corresponding [i386 and musl builds](#linux-i386-and-musl-test-builds).
For example, the following commands cross-compile on Debian amd64.
Use one extracted target root per architecture and libc.

~~~bash
export LC_ALL=C.UTF-8
CIS_LINUX_ROOT=/path/to/debian-armhf bash cis-fork/packaging/build-linux.sh armhf
CIS_LINUX_ROOT=/path/to/alpine-armv7 bash cis-fork/packaging/build-linux.sh armhf-musl
CIS_LINUX_ROOT=/path/to/debian-riscv64 bash cis-fork/packaging/build-linux.sh riscv64
CIS_LINUX_ROOT=/path/to/alpine-riscv64 bash cis-fork/packaging/build-linux.sh riscv64-musl
~~~

The Debian cross toolchains are arm-linux-gnueabihf and riscv64-linux-gnu.
Install their matching compiler, binutils, cross libc development files
and QEMU user mode on the build host. For glibc extract the target
unixodbc-dev, libodbc2, libodbcinst2, libltdl-dev and libltdl7.
For musl also provide Debian amd64 musl-dev for its GCC specs and use
an Alpine target root as described above. The build records ABI flags,
checks all three binaries and exercises the CLI. Use a matching
interpreter and pyodbc for the full runtime tests. Always report
QEMU and native results separately. Use --first only when an earlier
build for that target is unavailable.

### ARMv7 pyodbc client

On both Debian armhf and Alpine armv7 the mixed-type array test
terminated in pyodbc 5.2.0 during fast_executemany. Use ordinary
executemany with `cursor.fast_executemany = False` for an affected
client. To test the complete suite including fast_executemany, select
a client with the upstream [alignment fix](https://github.com/mkleehammer/pyodbc/commit/3c3d53793bbe29837b20a8008fab0b3488dcc27c).
Changing libodbc does not replace pyodbc. No Python extension is
included in the driver package.

Use the exact revision for reproducibility. The test build reports
5.5.0, and the [5.5.0 tag](https://github.com/mkleehammer/pyodbc/blob/5.5.0/src/params.cpp)
still uses the previous layout. The following is a native build
example for a fresh private directory on the target. It requires
Git, C++, setuptools, Python development files and unixODBC headers.
The original checks used cross-compiled clients under QEMU.

~~~bash
client=$(mktemp -d) || exit 1
revision=3c3d53793bbe29837b20a8008fab0b3488dcc27c
git init -q "$client/src"
git -C "$client/src" fetch --no-tags --depth=1 https://github.com/mkleehammer/pyodbc.git "$revision" || exit 1
git -C "$client/src" switch --detach "$revision"
test "$(git -C "$client/src" rev-parse HEAD)" = "$revision" || exit 1
(cd "$client/src" && python3 setup.py build_ext --build-lib "$client/lib") || exit 1
export PYTHONPATH="$client/lib"
python3 -c 'import pyodbc, pathlib, os; p=pathlib.Path(pyodbc.__file__).resolve(); print(p); assert p.parent == pathlib.Path(os.environ["PYTHONPATH"]).resolve()'
~~~

Run the [package and deployment tests](#linux-i386-and-musl-test-builds)
in the same shell. Keep the exact source revision and extension SHA-256
with the logs. Select the client before starting Python. The test suite
continues to exercise both scalar and fast parameter binding.

### Linux arm64 test build

The [native alpha.2 results](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
qualify ARM64 for RC testing with the packaged manager. The system
manager retains the same narrow exception as amd64. Use a clean Debian 13
checkout with the same prerequisites as the amd64 build. On native
arm64, use the following commands. The test interpreter, unixODBC,
driver and CLI must all target arm64. Use separate private prefixes.

~~~bash
export LC_ALL=C.UTF-8
out="$PWD"/dist/cis-linux-arm64-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-linux.sh arm64 "$out"
python3 -B cis-fork/tests/test_linux_package.py --manager bundled "$out" --commit "$(git rev-parse HEAD)" --regression
~~~

On Debian amd64, use the Debian AArch64 cross compiler, target libc
under /usr/aarch64-linux-gnu, binutils and QEMU user mode. Prepare a
private directory containing the extracted Debian arm64 unixodbc-dev,
libodbc2, libodbcinst2, libltdl-dev and libltdl7 packages from a verified package
index. Set CIS_ARM64_ROOT to that directory for the build only.

~~~bash
out="$PWD"/dist/cis-linux-arm64-$(cat cis-fork/VERSION)
CIS_ARM64_ROOT=/path/to/extracted bash cis-fork/packaging/build-linux.sh arm64 "$out"
qemu-aarch64 -L /usr/aarch64-linux-gnu "$out/sqlite3" -batch -init /dev/null :memory: 'SELECT sqlite_version()'
~~~

The cross-build records the compiler, cross libc, target headers and
library hashes in build-info.txt. It embeds no path to that directory.
Test the resulting package using ARM64 Python and unixODBC. An emulated
run also needs the target libraries in the guest search path and support
for running target subprocesses. Record emulated results separately.
An amd64 Python process cannot load the ARM64 driver.

### Native ARM64 acceptance on GitHub

The separate [ARM64 workflow](../.github/workflows/linux-arm64-acceptance.yml)
uses GitHub's [ubuntu-24.04-arm runner](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and a Debian 13 container. Check its current branch and event filters before expecting a run.
A build under QEMU is a separate test.

1. Check the runner, kernel, Debian userspace and native compiler for
   ARM64. Record the commit, versions, build details and manifest hashes.
   Cross compilation and QEMU are outside this check.
2. Build the candidate using the version in cis-fork/VERSION and bundled
   SQLite. Reuse the verified unixODBC sources for a second native build
   with the suffix `.test.1`. This control exercises switching on the
   same revision before the first stable ARM64 release.
3. Run the full [Linux package tests](#linux-arm64-test-build) in strict
   mode with each manager. Exercise the private [deployment check](#linux-deployment-check)
   with both choices. Require the installed manager path and matching
   hashes across activation and rollback when using the bundled manager.
4. After a system regression failure, run a separate comparison with
   `--allow-unixodbc-ansi-field`. The original strict step stays failed.
   Review both logs and the individual diagnostics before deciding on
   any exception. The bundled run always requires zero exceptions.
   The [first native run](../cis-fork/tests/DIAGNOSTIC-ACCEPTANCE.md#native-linux-arm64-090-alpha2)
   records the accepted system limitation and the strict failure.
5. Check integrity and foreign keys on disposable copies of retained
   databases using the control CLI. It registers the CIS collation
   used by the normalization index. Download `arm64-acceptance-RUN-ATTEMPT`
   from the run within 14 days for the evidence. The artifact includes
   build and test logs, manifests and diagnostics. It excludes packages
   and test databases.

### Linux deployment check

Use a different verified build of the same architecture as the previous version.
Run from the build checkout with pyodbc available. This test runs the
packaged [deployment helper](../cis-fork/packaging/deploy-linux.py) in a temporary
private directory. It starts fresh clients, checks the loaded library,
tests the paired CLI and compares database and DSN hashes through
upgrade, rollback, removal and reinstall. Each client checks the
manager path in /proc/self/maps. With `--manager bundled`, active
versions that ship a manager use `current/cis-odbc` and the installed
library must match the package hash. Older versions and probes without
a driver use the manager selected from the candidate. With
`--manager system` every probe uses the system manager. Failure tests
modify only disposable copies and include a manager for the wrong CPU.

~~~bash
python3 -B cis-fork/tests/test_linux_deployment.py "$out" --commit "$(git rev-parse HEAD)" --previous /path/to/extracted/previous
~~~

Use the build commit in the test commands if the checkout has moved.

### Windows ARM64 test build

The [standalone ARM64 test package](../cis-fork/packaging/WINARM64.md) remains
available for tests without registration. The [combined installer](../cis-fork/README.md#combined-windows-installer)
includes ARM64. Use the client
process architecture to select the driver. This build shares the
driver, SQLite flags, Unicode tables and DBC sources with the other
Windows targets. It uses the UCRT toolchain from [LLVM-MinGW](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261215).

Use a clean checkout on Debian amd64 with Bash, GNU make, Python 3,
icoutils, zip, xz-utils and Git. Download and verify the compiler in
a new directory. The build itself uses only local files.

~~~bash
set -euo pipefail
tools=$(mktemp -d)
name=llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64
curl -fsSL "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/$name.tar.xz" -o "$tools/$name.tar.xz"
echo "7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be  $tools/$name.tar.xz" | sha256sum -c -
tar -C "$tools" -xf "$tools/$name.tar.xz"
export CIS_LLVM_MINGW_BIN="$tools/$name/bin"
out="$PWD/dist/cis-winarm64-$(cat cis-fork/VERSION)"
PATH="$CIS_LLVM_MINGW_BIN:$PATH" bash cis-fork/packaging/build-winarm64.sh "$out"
(cd "$out" && sha256sum -c SHA256SUMS)
~~~

The script checks ARM64 PE headers, DLL exports and imports, dialogs,
version strings and the SQLite source ID. The ZIP contains the DLL,
SQLite CLI, DBC command line and GUI programs, documentation, licenses
and checksums. The separate ARM64 client retains the shared test name
`win32-abi.exe`. Its PE machine is checked before execution.

On Windows 11 ARM64 use Python 3 and the same source revision. Verify
the ZIP and client against the build's SHA256SUMS before extracting
to a fresh directory. Run the following from the checkout, with
`$out` set to the transferred output directory and `$revision` set
to the full build commit. Use the verified probe SHA-256 for `$hash`.

~~~powershell
python -B cis-fork/tests/test_winarm64.py "$out/package" --commit $revision --probe "$out/win32-abi.exe" --probe-sha256 $hash --manager
~~~

The default probe mode loads the DLL directly. Adding `--manager`
also tests ANSI and wide connections through the system manager
using a volatile HKCU profile and a process-local registry mapping.
Each case checks cleanup, the loaded path, SQLLEN, BIGINT, rollback,
Unicode, interrupted BLOB transfer, catalogs, metrics and independent
database readback. No driver installation is required.

For emulation use the [Linux launcher and guest setup](LOCAL-BUILDS.md#wine-arm64-with-qemu).
Use a separate ARM64 Wine prefix, a UTF-8 locale and QEMU user mode
with `QEMU_CPU=cortex-a72`. The launcher receives an absolute host
executable path followed by its arguments. Expose the temporary
working directory inside Wine and run the file by basename there.
Wine and native Windows manager results are recorded separately.

### Windows x86 test build

On Debian 13 use the i686 MinGW GCC and binutils, icoutils, Bash,
GNU make and Python 3. Build in a fresh directory from a clean checkout.
The script uses the bundled SQLite source and the same engine object
for the DLL and CLI. It checks the PE machine, imports, ODBC exports,
dialogs, version and source ID before copying the package.

~~~bash
out=dist/cis-win32-$(cat cis-fork/VERSION)
bash cis-fork/packaging/build-win32.sh "$out"
python3 -B cis-fork/tests/test_win32_package.py "$out" --commit "$(git rev-parse HEAD)"
~~~

Keep the [test package](../cis-fork/packaging/WIN32.md) separate from the
installed driver. The optional reference-hash comparison is a historical
control and requires the exact baseline identified by the verifier.

The direct test uses a separate x86 client. Build it outside the package.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -s -o dist/win32-direct.exe cis-fork/tests/win32_direct.c
sha256sum "$out/SHA256SUMS" dist/win32-direct.exe
~~~

Run `test_win32_engine.py` with the package path, the manifest digest,
the probe path and the probe digest. On Debian set WINEARCH=win32 and
a private WINEPREFIX, then run from the build checkout.

~~~bash
python3 -B cis-fork/tests/test_win32_engine.py --package "$out" \
  --manifest "$(sha256sum "$out/SHA256SUMS" | cut -d' ' -f1)" \
  --probe dist/win32-direct.exe --probe-sha256 "$(sha256sum dist/win32-direct.exe | cut -d' ' -f1)" \
  --wine /usr/lib/wine/wine
~~~

On Windows omit `--wine`. Python starts separate x86 programs and can
itself be 64-bit. The test logs engine inventories under the scripts'
logs directory. It uses a temporary database and loads the driver
directly. Windows Driver Manager and installer acceptance remain separate.

The [x86 inventory check](../cis-fork/tests/test_win32_engine.py)
compares both engines against independently collected x64 inventories.
Use the test checkout that includes the [RC1 reference update](../cis-fork/tests/WINDOWS-ACCEPTANCE.md#windows-0130-rc1-local-qualification)
or a later matching test revision. The initial RC1 checkout still has
the earlier digests. This check is separate from the installed client
suite.

If a comparison fails, keep the JSON files in the reported log directory.
Compare CLI with CLI and ODBC with ODBC from the same SQLite source and
toolchain. Check source ID, compile options, functions, collations and
modules. The one expected width difference is MAX_MMAP_SIZE. Before
refreshing a reference, review each delta against the accepted x64
inventory. Hash the matching x64 JSON after parsing and re-encoding with
`json.dumps(data, sort_keys=True).encode('ascii')`. Use SHA-256 and
record the x64 source revision. Never derive expected values from the
failing x86 output.

### Windows x86 ODBC checks

Keep the same verified x86 package for this test. The [client](../cis-fork/tests/win32_abi.c)
loads that DLL directly by default. The [runner](../cis-fork/tests/test_win32_abi.py)
checks its full path and hashes, starts a new 32-bit process for each
case, and saves the synthetic databases, metrics and log under
`tests/logs/<UTC run>`. From the same build checkout and isolated Wine
environment used above, run the following commands.

~~~bash
i686-w64-mingw32-gcc -std=gnu11 -O2 -static-libgcc -Wall -Wextra -Werror -s \
  -o dist/win32-abi.exe cis-fork/tests/win32_abi.c -ladvapi32
python3 -B cis-fork/tests/test_win32_abi.py --package "$out" \
  --manifest "$(sha256sum "$out/SHA256SUMS" | cut -d' ' -f1)" \
  --probe dist/win32-abi.exe --probe-sha256 "$(sha256sum dist/win32-abi.exe | cut -d' ' -f1)" \
  --wine /usr/lib/wine/wine
~~~

On Windows omit `--wine` and use the independently supplied SHA-256
values for both the probe and the package manifest. The direct test
uses the DLL's wide entry points and makes no registry changes.

The optional `--manager` flag adds wide and ANSI cases through 32-bit
`odbc32.dll`. Each managed process creates a new volatile
`HKCU\Software\CIS_Test_<pid>_<tick>` subtree with the path to the test
DLL. It temporarily uses that subtree as its own view of HKLM. It restores
the mapping, deletes the temporary subtree and verifies removal on return,
including after an ODBC failure. An abnormal exit can leave the volatile
subtree until restart. No system driver installation, DSN or elevation
is involved. ANSI calls use the unsuffixed ODBC text functions.
[Wine results](../CHANGELOG.md#2-windows-x86) and native Windows results
are tracked separately.

### Build the combined installer

The combined installer contains x86, x64 and
ARM64. Use a clean checkout on Debian with the two MinGW GCC toolchains,
the i686 C++ compiler (g++-mingw-w64-i686-win32), NSIS, wrestool, zip and 7z.
Prepare the [LLVM-MinGW compiler](#windows-arm64-test-build) for ARM64.
Keep the GCC toolchains first on PATH. Set CIS_LLVM_MINGW_BIN only for
the ARM64 stage. The local build uses bundled SQLite. It checks
the matching driver versions, exports, dialogs, machine types and every
embedded program and document against the staged files.

~~~bash
bash cis-fork/packaging/build-windows.sh
~~~

The unsigned local installer is `sqliteodbc-cis-windows-<version>.exe`
in `dist/cis-windows-<version>`. Check the manifest against a trusted
digest before use. For published packages see [Start here](../cis-fork/README.md#start-here).

For automated isolated tests, pass `/CISARCH=native`, `x86`, `x64`,
`arm64`, `x64+x86`, `arm64+x86` or `both` as the architecture choice.
For example, `/CISARCH=both` combines x86 with the installed 64-bit
choice or the native default on a fresh 64-bit host.
The optional `/CISCOMPONENTS=N`
retains the mask for SQLite CLI (1), DBC GUI (2) and DBC CLI (4).
For a fresh installation pass `/CISDIR="C:\CIS Tools"` to select a folder.
Silent removal requires `/CISREMOVE=all` or the sum of installed bits
to remove, including x86 (8), x64 (16) and ARM64 (128). The standalone x64 upgrade
scripts do not manage this package.

### Windows x64 cross-build

The root layout retains the upstream `sqliteodbc-0.99991/` directory. The `cis-fork/` directory contains our build and test files. From the root:

```bash
sudo apt install build-essential patch mingw-w64 nsis python3
bash build-win64.sh
```

The standalone x64 output defaults to `dist/cis-win64-<version>/`.
It includes the Unicode driver, SQLite shell, DBC tools, NSIS setup,
manuals, licenses, build log, PE information and checksums. The DBC tools
have their own `DBC-SHA256SUMS`. Use the [combined installer](../cis-fork/README.md#combined-windows-installer)
for multi-architecture installations and cis-snapshot. Close ODBC clients
before changing an installation. Keep your databases and DSNs for upgrades.
For permanent removal, retire the relevant DSNs separately. Use the
uninstaller registered for this fork.

The root `build-win64.sh` delegates to the tracked packaging script. An optional output directory can be supplied (it must be empty), e.g. `bash build-win64.sh dist/cis-win64-local-clean`. Use `JOBS=4` or `MINGW_PREFIX` to override build settings. No warnings are globally suppressed; a warning in the build log makes the script return nonzero. The MinGW driver uses matching 64-bit stdio formats. Build inputs are pinned; bit-for-bit identical binaries are not yet established. Installer is unsigned.

### Updating the Windows acceptance station

Use a verified kit with the installed architecture and components. Keep
the original installer available. Check package and test-script hashes,
matching build metadata and the expected DSN inventory before changing
the station. Run the [installed-client checks](../cis-fork/tests/README.md#test-selection)
on the candidate. The [Windows records](../cis-fork/tests/WINDOWS-ACCEPTANCE.md)
identify past packages. Their recovery commands are specific to those kits.

### SQLite source selection

By default, `./build-win64.sh` builds offline from the four unmodified, tracked SQLite amalgamation files in `third_party/sqlite/` (SQLite 3.55.0). It verifies every file against `cis-fork/packaging/sqlite-source.json` before compilation, checks the header version and uses the same source for DLL and CLI. A missing or modified file is an error, not a reason to download. The system SQLite development package is not used by this cross-build.

To explicitly test the official archive instead (install `curl` first if needed):

```bash
SQLITE_SOURCE=download ./build-win64.sh "dist/source-check-$(cat cis-fork/VERSION)"
```

This mode verifies the pinned archive SHA3-256, sqlite3.c SHA3-256 and all four file SHA256 hashes. It uses `SQLITE_CACHE_DIR` or `${XDG_CACHE_HOME:-$HOME/.cache}/sqliteodbc`, and caches only a fully verified download. A corrupt cache is rejected; remove only the named corrupt archive and retry. It does not modify tracked sources. Both modes use the same version pin and compilation flags.

For maintainers: `python3 cis-fork/packaging/prepare-sqlite.py import` imports the pinned archive from cache (or downloads it explicitly if missing). `--archive /path/to/verified.zip` imports an existing local archive without network access. For an update, use a separate branch, review upstream release notes and checksums, update the manifest with all four hashes and official archive/source hashes, then test the download mode. Import with `--replace` only after review, update version references in documentation/tests as appropriate, and commit the manifest and four source files together. No auto-update or fallback occurs. See [SQLite release notes](https://www.sqlite.org/releaselog/3_55_0.html) and [official downloads](https://www.sqlite.org/download.html). SQLite 3.54.0 and later no longer support Windows versions before Vista.

### Windows CLI patch series

Install GNU `patch` on the build host. The Windows scripts pass `--windows`
to [prepare-sqlite.py](../cis-fork/packaging/prepare-sqlite.py) for bundled
and downloaded sources. To inspect the staged input without compiling, run

~~~bash
work=$(mktemp -d)
python3 -B cis-fork/packaging/prepare-sqlite.py bundled --windows --output "$work/staged"
cmp third_party/sqlite/sqlite3.c "$work/staged/sqlite3.c"
python3 -I -B cis-fork/tests/test_sqlite_sources.py
~~~

The [series directory](../cis-fork/packaging/patches/sqlite) is keyed by
the SQLite header version. Each `series.json` identifies the profile,
target, verified `shell.c` input and ordered changes. Each entry records
why it exists, upstream status, patch SHA-256 and expected file SHA-256
after that step. Keep patches and series manifests in LF format. The
repository enforces this for Windows checkouts so that verification
uses the same bytes. The combined installer compares all three records.
Look for `sqlite_patch` in `build-info.txt` or the standalone x64
`build.log`. The older Windows profile has an explicit empty list.
Import, Linux and macOS never apply the Windows series.

For Windows with SQLite 3.55.0 the second patch follows the VT patch.
It uses `ReadConsoleW` only for console stdin. It reserves UTF-8 capacity
and keeps UTF-16 surrogate pairs together at chunk boundaries. Enabling
`SQLITE_USE_W32_FOR_CONSOLE_IO` globally would also change the output
path and its handling of stderr. Keep the original files in
`third_party` unchanged. Test the [keyboard](../cis-fork/tests/README.md#windows-keyboard-input)
as well as redirected input after changes.

When updating SQLite, review the new upstream shell first. Create the
directory for the new source version. Drop fixed patches or rebase each
remaining change on the preceding output. Use unified diffs against
`shell.c`, compute the hashes with `sha256sum` and record the decisions.
Use an empty `patches` array only after verifying that no fix is needed.
A missing series, stale hash, duplicate, failed hunk or reused staging
directory stops the build. Check the offline suite above and the
[prompt tests](../cis-fork/tests/README.md#sqlite-shell-prompts) again.
Never copy a patched file back into `third_party`.

### SQLite source profiles

`SQLITE_PROFILE` selects the engine at build time. `SQLITE_SOURCE`
selects how to obtain it. Both the ODBC DLL and the CLI use the same
verified files. A DSN cannot replace the engine linked into a DLL.

| Profile | SQLite | Manifest in cis-fork/packaging | Offline directory |
|---|---|---|---|
| `current` (default) | 3.55.0 | `sqlite-source.json` | `third_party/sqlite` |
| `windows-xp` | 3.53.4 | `sqlite-source-windows-xp.json` | `third_party/sqlite-windows-xp` |

Keep `current` on the latest reviewed and tested release. The optional
profile pins [3.53.4](https://sqlite.org/releaselog/3_53_4.html), the last
release before [SQLite raised its minimum to Vista](https://www.sqlite.org/releaselog/3_54_0.html).
Both source sets are vendored and checked independently. To exercise
the older engine in a modern x64 build and test its native CLI, run
the following from the repository root.

```bash
SQLITE_PROFILE=windows-xp SQLITE_SOURCE=bundled bash cis-fork/packaging/build-win64.sh
SQLITE_PROFILE=windows-xp SQLITE_SOURCE=bundled python3 cis-fork/tests/test_unicode_cli.py --build-native
```

The alternate package version ends in `-sqlite-3.53.4`. The normal
package keeps its existing name. Check the profile, version and manifest
hash in `build.log`. Unknown names, missing offline sources and mismatches
stop the build. To add a future OS limit, add a reviewed
`sqlite-source-<name>.json` with the same schema. Use lowercase letters,
digits and single hyphens, starting with a letter. The matching offline
directory is `third_party/sqlite-<name>`. Test both profiles independently
and keep the default pin and vendor files separate.

**For XP use the [dedicated builder](LOCAL-BUILDS.md#experimental-windows-xp-build).**
Changing the engine alone keeps the ordinary Windows target, including
[Vista thread-pool functions](https://learn.microsoft.com/en-us/windows/win32/api/threadpoolapiset/nf-threadpoolapiset-trysubmitthreadpoolcallback).
The XP entry point selects the older Windows API and linker targets,
disables callback notification and builds the isolated installer.
The shared core retains polling, Unicode validation and the same feature
list for both SQLite profiles. See the [XP test guide](../cis-fork/packaging/WINDOWS-XP.md).

For Windows 98 and 2000 use the [legacy x86 builder](LOCAL-BUILDS.md#experimental-windows-98-and-2000-build).
It reuses the pinned XP source with separate build flags and registration
tools. See the [package comparison](PLATFORMS.md#compare-packages).

## Experimental macOS build

The driver and CLI target **macOS 14.0 or newer**. Intel is x86_64
(also called amd64), Apple Silicon is arm64. A single Universal 2
archive covers both. The two builders use the same driver, Unicode
tables, SQLite sources and flags, with native Homebrew unixODBC paths
for each CPU. The Sonoma link inputs set the current support floor.
Lowering the deployment target alone cannot qualify older systems.

### On Debian

Start with a [clean clone](LOCAL-BUILDS.md#start-a-clean-checkout).
Install the Debian 13 tools below. No Mac, Xcode installation, Zig
compiler, Wine, Docker or QEMU is needed.

~~~bash
sudo apt-get install --no-install-recommends ca-certificates git python3 clang-19 lld-19 llvm-19
cache="${XDG_CACHE_HOME:-$HOME/.cache}/sqliteodbc-cis/macos"
builder=cis-fork/packaging/build-macos-cross.py
python3 -B "$builder" --sources "$cache" --fetch universal
python3 -B "$builder" --verify universal
(cd universal && sha256sum -c SHA256SUMS)
~~~

The [cross-builder](../cis-fork/packaging/build-macos-cross.py) checks
SHA-256 before extracting the Darwin headers and system link stubs
from the [Zig source archive](https://ziglang.org/download/) and the
headers and installer libraries from both [Homebrew unixODBC](https://formulae.brew.sh/formula/unixodbc)
Sonoma bottles. It requests an anonymous read token from ghcr.io.
The exact filenames and digests are in `PINS` and the package record.
No downloaded compiler or Homebrew executable runs on Debian. The linker
uses a private copy of each installer library. Neither bottle is shipped.

For offline builds copy the three verified archives to the cache and
omit `--fetch`. Choose a new output directory. A mismatch stops even
with `--fetch` enabled. Preserve the suspect file for investigation
and fetch into an empty cache. `--verify` needs only the matching source
checkout and LLVM tools. It reads the final ZIP, validates both manifests
and identities, extracts both Mach-O slices independently and checks the
deployment target, signature load command, dependency paths and ODBC
exports. Only a Mac can run the native test and Apple's signature verifier.
Keep the unchanged ZIP and its external `SHA256SUMS` together.

### On macOS

Install the Xcode Command Line Tools with `xcode-select --install` if
needed. Use a native terminal with [Homebrew](https://brew.sh/), Git,
Python 3, Bash, zip and unzip. Check the architecture and paths before
building. The default Homebrew prefix is `/usr/local` on Intel or
`/opt/homebrew` on Apple Silicon.

~~~bash
uname -m
xcrun --show-sdk-version
brew install unixodbc
brew --prefix unixodbc
python3 --version
~~~

Use a clean checkout at the same commit on both Macs. The
[native builder](../cis-fork/packaging/build-macos.sh) uses new paths
relative to the repository root.

1. On Intel run `bash cis-fork/packaging/build-macos.sh build intel`.
2. On Apple Silicon run `bash cis-fork/packaging/build-macos.sh build arm`.
3. Transfer the trusted Intel output as `intel/` to the second checkout.
   Run `bash cis-fork/packaging/build-macos.sh combine intel arm universal`.
   This checks source identities, uses lipo, applies ad hoc signatures
   and creates the ZIP and its checksum manifest.
4. Transfer the same `universal/` back to Intel. Run the
   [native probe](../cis-fork/tests/README.md#macos-universal-2) on
   each CPU. Use the [private DSN example](../cis-fork/packaging/MACOS.md)
   for a manual check.

With only an Intel Mac you can try `bash cis-fork/packaging/build-macos.sh build-arm64 arm`
for step 2 if Homebrew offers an ARM64 Sonoma bottle and the installed
SDK supports arm64. This uses Apple's cross-compiler. It still needs
an ARM Mac for execution. For a local Intel-only trial run
`bash cis-fork/packaging/build-macos.sh intel intel intel-kit` after
step 1, then `bash cis-fork/tests/test_macos.sh intel-kit x86_64 macos-x86_64`.

### Mac automation

The [Mac workflow](../.github/workflows/macos.yml) runs the Debian
commands above. It accepts manual dispatch once on the default branch.
During development a push to a `development/` branch needs a change
matching its path filters and `[macos-test]` in the tip commit message.
Download the `macos-universal2-experimental-…` artifact and extract
the Actions wrapper once. Keep the inner ZIP intact. The standalone
trial schedules Intel after upload. Its package remains available if
the hosted Mac never starts. Rerun all jobs together to match attempt IDs.

## GitHub Actions builds

The [packaging workflow](../.github/workflows/build-win64.yml) builds
Windows x86, x64 and ARM64 on Debian 13. Linux has one [build job](../cis-fork/packaging/ci-linux.sh)
per CPU. The five jobs stage separate glibc and musl packages and
report a digest of both manifests. Packaging checks all five digests
before restoring executable permissions and extracting the final archives.
For the experimental Mac asset, packaging requires the SHA-256 digest
from the Debian job. It copies those exact bytes, checks the manifest,
source, SQLite version and both Mach-O headers, and includes the ZIP in
the shared checksums and attestation.

The same run calls the [XP](../.github/workflows/windows-xp.yml)
and [98/2000](../.github/workflows/windows-legacy.yml) builders with
the common package version and source commit. Each reports the SHA-256
of its own manifest. The packager checks both receipts, both ZIP layouts
and the XP installer payload. It retains the original files and records
the manifest digests as `xp_sha256` and `legacy_sha256` in `build-info.txt`.
Both trials use SQLite 3.53.4. The main Windows signing step covers
only the combined installer and its payload.

Manual **test** runs on `development/**` call the
[Intel workflow](../.github/workflows/macos-intel.yml) directly.
It downloads the same run and attempt's Universal 2 ZIP, compares
its digest with the Debian job and runs the one-minute smoke test.
Other successful manual packaging runs use an independent workflow
once the trigger is on the default branch. See [GitHub workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run).
A Mac queue cannot delay the draft. Record any failure or missing result
and compare the logged SHA-256 with the draft before claiming a native
pass. Apple Silicon testing remains manual.

The [asset list](../cis-fork/packaging/release-assets.py) is shared by packaging,
attestation, draft creation and `publ.sh`. Inspect it offline with
`python3 -B cis-fork/packaging/release-assets.py list --version "$(cat cis-fork/VERSION)"`.

### Check a full test run

In Actions select **Windows, Linux and experimental macOS Universal 2**,
then **Run workflow** on the intended development branch. Choose
`test` and `bundled`. This creates test artifacts and provenance without
a tag or draft. Download the `sqliteodbc-cis-packages-…` artifact promptly.
The development bundle expires after one day. Extract the outer wrapper
into an empty directory. Keep its **18** files together and keep the
inner archives intact.

On Debian use the [local build prerequisites](LOCAL-BUILDS.md), an
authenticated GitHub CLI with `gh attestation verify` and a checkout at
the commit shown by Actions. Set `run` to the numeric
run ID, `attempt` to its attempt number, `branch` to the development
branch name and `assets` to the absolute path of the extracted directory.
Use a fresh Bash shell in the repository root for both blocks.
The commands below use the version and commit from the trusted checkout.

~~~bash
set -euo pipefail
: "${run:?}" "${attempt:?}" "${branch:?}" "${assets:?}"
repo=Igorbunow/sqliteodbc-cis
rev=$(git rev-parse HEAD)
base=$(cat cis-fork/VERSION)
case "$base" in
  *-*) export CIS_BUILD_VERSION="$base.test.$run.$attempt" ;;
  *) export CIS_BUILD_VERSION="$base-test.$run.$attempt" ;;
esac
work=$(mktemp -d)
python3 -B cis-fork/packaging/release-assets.py verify "$assets" \
  --version "$CIS_BUILD_VERSION" --commit "$rev" --mode test --run "$run" --extract "$work/check"
for file in "$assets"/*; do
  gh attestation verify "$file" --repo "$repo" \
    --signer-workflow "$repo/.github/workflows/build-win64.yml" \
    --source-ref "refs/heads/$branch" --source-digest "$rev" --deny-self-hosted-runners
done
~~~

The main installer also appears inside the regular Windows ZIP. The XP
installer is separate. To repeat the PE and Mac checks, download
`windows-xp-experimental-…`, `windows-legacy-experimental-…` and
`macos-universal2-experimental-…` from the same attempt. Extract each
outer wrapper into its own directory under `$work`, named `xp`, `legacy`
and `macos` respectively. Retain the exported version from above.

~~~bash
for dir in xp legacy macos; do
  (cd "$work/$dir" && sha256sum -c SHA256SUMS)
  (cd "$assets" && sha256sum -c "$work/$dir/SHA256SUMS")
done
python3 -B cis-fork/tests/test_windows_xp.py "$work/xp"
python3 -B cis-fork/tests/test_windows_legacy.py "$work/legacy"
python3 -B cis-fork/packaging/build-macos-cross.py --verify "$work/macos"
~~~

Use [the platform guide](PLATFORMS.md#try-an-experimental-package) for
runtime tests. A successful packaging job alone does not establish
native execution on the target operating system.

### Verify a release download

For a release, use the version shown on its [GitHub page](https://github.com/Igorbunow/sqliteodbc-cis/releases).
Download the desired package and `SHA256SUMS` from **Assets** into an
empty directory. Avoid mixing different builds. On a modern Debian host
with an authenticated GitHub CLI, open Bash in that directory. Set
`tag` to the release tag including its leading `v` and `file` to the
downloaded package filename. Use the signed tag's commit for `revision`
after verifying it in a trusted checkout with `git verify-tag`.

~~~bash
set -euo pipefail
: "${tag:?}" "${file:?}" "${revision:?}"
repo=Igorbunow/sqliteodbc-cis
for item in SHA256SUMS "$file"; do
  gh attestation verify "$item" --repo "$repo" \
    --signer-workflow "$repo/.github/workflows/build-win64.yml" \
    --source-ref "refs/tags/$tag" --source-digest "$revision" --deny-self-hosted-runners
done
awk -v file="$file" '$2 == file {print; n++} END {exit n != 1}' SHA256SUMS | sha256sum -c -
~~~

On Windows compare `Get-FileHash -Algorithm SHA256` with the verified
manifest. A self-signed Windows test certificate can produce an unknown
publisher warning. The XP, 98 and 2000 downloads are unsigned. Check
those files on a modern system before transferring them to an offline
guest. For a complete set use the matching checkout and
`python3 -B cis-fork/packaging/release-assets.py verify "$assets" --version "${tag#v}" --commit "$revision" --mode release`,
where `assets` contains only the release files. Exclude GitHub's
automatically generated source archives.

### Preview publication

Preview the publication source offline with `bash publ.sh --auto --plan`.
Without an explicit tag the source branch is `development/X.Y.Z` from the
local version without its suffix. The fetched branch must report the same
full version. A changed branch or a conflicting tag stops promotion.
An explicit tag selects its existing source for a reviewed resumption.
Without a tag, even `--draft` can advance master and push a public tag
after confirmation. To leave master unchanged, first review and push
only the authorized signed tag, then use
`bash publ.sh --release --draft "$tag"`. The draft stage stops before
publication. Use `bash publ.sh --release --download "$tag"` for a fresh
verified directory. Keep its sibling `.publ` receipt. After acceptance,
`bash publ.sh --release --verify "$tag" --from "$assets"` checks that
the draft and the saved download are unchanged. Publication is separate.

Use the workflow definitions in the selected checkout for triggers,
permissions and artifacts. A local build does not require dispatching a
workflow or creating a release. Keep release signing and publication
separate from a test build. See [release criteria](../cis-fork/ROADMAP.md#release-checks).

## Windows translation development

### Adding another Windows UI language

1. Append the language ID before `CIS_LANG_COUNT` and add a stable tag
   and native display name to `cisLanguages` in
   [cis_dialog.h](../sqliteodbc-0.99991/cis_dialog.h). Keep the existing
   order. Add the Windows display language mapping in `cisEffectiveLanguage`.
   Check sublanguages when regions use different scripts.
2. Append one UTF-8 source string to each row in
   [cis_strings.inc](../sqliteodbc-0.99991/cis_strings.inc). The two
   programs embed the same UTF-16 messages. There are no translation files
   to install. Preserve format arguments, line breaks, file globs, embedded
   NULs, SQL and option names. Keep tab and button labels short.
3. Extend the independent expected values in
   [the dialog checks](../cis-fork/tests/test_windows_compatibility.py) and add LANGID
   examples to [the catalog test](../cis-fork/tests/test_ui_languages.py). Run
   `python3 -B cis-fork/tests/test_ui_languages.py` from the repository
   root on Debian with a C compiler. Test the installed dialogs on Windows
   at normal and enlarged display scaling, including F1 help, confirmation
   prompts and unsaved edits. Ask a fluent reviewer to check the wording.
