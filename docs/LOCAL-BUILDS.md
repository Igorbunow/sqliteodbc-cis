# Local builds from a clean system

[Project home](../README.md) · [Build details](BUILDING.md) · [Test selection](../cis-fork/tests/README.md#test-selection)

Pick **one** route. Start with Debian 13 amd64 in a fresh VM and Bash,
or use the [native Mac route](BUILDING.md#on-macos). The commands with
`sudo` install host dependencies. Run the builds and tests as the ordinary
user. No signing credentials, release tags or GitHub Actions access are
required. Package only trusted source revisions.

| Output | Build on Debian | What runs |
| --- | --- | --- |
| Linux glibc | [Local GCC](#linux-on-the-host) or [container pair](#linux-in-containers) | Native amd64, i386 compatibility mode, QEMU or native target |
| Linux musl | [Alpine container](#linux-in-containers) or [target root](BUILDING.md#linux-i386-and-musl-test-builds) | Matching musl userspace |
| Windows 98 and 2000 | [Experimental x86 ZIP](#experimental-windows-98-and-2000-build) | [Wine](#running-the-legacy-check-on-debian) and [guest checks](../cis-fork/packaging/WINDOWS-LEGACY.md) |
| XP only | [Experimental ZIP and installer](#experimental-windows-xp-build) | [Wine](#xp-installer-and-utilities-under-wine) and [XP VM checks](../cis-fork/packaging/WINDOWS-XP.md) |
| Windows | [MinGW and NSIS](#windows-builds) | [Wine x86 and x64](#wine-on-amd64), [Wine ARM64 with QEMU](#wine-arm64-with-qemu), or the real Windows client |
| macOS Universal 2 | [Clang and LLD](BUILDING.md#on-debian) | Static verification on Linux, [runtime probe](../cis-fork/tests/README.md#macos-universal-2) on a native Mac |

## Start a clean checkout

~~~bash
sudo apt-get update
sudo apt-get install --no-install-recommends ca-certificates git curl python3 xz-utils
git clone https://github.com/Igorbunow/sqliteodbc-cis.git
cd sqliteodbc-cis
~~~

Select a revision that contains the desired build script. For a published
package use its source commit from the verified build record. To reproduce
a development build, fetch that branch and check out the recorded commit
before continuing. If a build script is still under development, use
`git branch -r` to find a branch containing it and enter its full remote
name, including `origin/`. For an exact rebuild enter the package's commit.
Leave the answer blank to keep the current checkout.

~~~bash
git branch -r
read -r -p 'Source commit or remote branch (Enter for HEAD): ' requested
if [[ -n $requested ]]; then git switch --detach "$requested" || exit 1; fi
~~~

Use a normal clone with its own `.git` directory,
a short ASCII path without spaces and a fresh output directory per run.

~~~bash
set -euo pipefail
unset CIS_BUILD_VERSION SQLITE_PROFILE CIS_LINUX_ROOT CIS_ARM64_ROOT CIS_ARM64_MUSL_ROOT CIS_I386_ROOT
export LC_ALL=C.UTF-8 SQLITE_SOURCE=bundled
revision=$(git rev-parse HEAD)
version=$(cat cis-fork/VERSION)
test -z "$(git status --porcelain)"
printf '%s %s\n' "$revision" "$version"
~~~

Use the same shell for the chosen route. Outputs default to the checkout
version. For an Actions test suffix export the exact `CIS_BUILD_VERSION`
and set `version=$CIS_BUILD_VERSION` before choosing output paths.
Keep the source hash, compiler versions, image IDs, test logs and manifests
together. Package repository updates can change the toolchain. Check
`SHA256SUMS` **before** unpacking or running transferred binaries, using a
digest from a trusted source.

## Linux on the host

~~~bash
sudo apt-get install --no-install-recommends build-essential binutils file pkg-config \
  autoconf automake libtool libltdl-dev patch unixodbc-dev unixodbc odbcinst python3-pyodbc
out="$PWD/dist/cis-linux-amd64-$version"
bash cis-fork/packaging/build-linux.sh amd64 "$out"
(cd "$out" && sha256sum -c SHA256SUMS)
bash cis-fork/packaging/ci-linux.sh --check express amd64 "$out" "$revision"
~~~

The first build needs network access to the pinned private manager
archives. See [offline inputs and full regression](BUILDING.md#linux-amd64-test-build).
To retain the legacy FTS fixture for a different target, generate it on
the Debian host using the SQLite required by the fixture checker.

~~~bash
fixture_dir=$(mktemp -d)
export fixture_dir
(cd cis-fork/tests && python3 -B -c 'import os,pathlib,sqlite3; from test_legacy_fts import make_fixture; print(sqlite3.sqlite_version); make_fixture(pathlib.Path(os.environ["fixture_dir"])/"legacy.db")')
bash cis-fork/packaging/ci-linux.sh --check full amd64 "$out" "$revision" --fixture "$fixture_dir/legacy.db"
python3 -B cis-fork/tests/test_linux_deployment.py "$out" --commit "$revision" --manager bundled --first
~~~

Use [an earlier verified package](BUILDING.md#linux-deployment-check) to
test rollback. The first-install mode cannot prove an upgrade.

## Linux in containers

The [same script as CI](../cis-fork/packaging/ci-linux.sh) stages one
glibc and one musl package for a selected CPU. It reads the clone through
a read-only bind mount and writes to a **new** runner directory. It
downloads Debian and Alpine packages and the manager sources. Use a local
Docker Engine in a disposable build environment. Access to a rootful
Docker daemon is privileged. Use your approved Docker setup. Check that
the current account can run containers before continuing.

~~~bash
sudo apt-get install docker.io docker-cli
docker version
docker run --rm debian:13 dpkg --print-architecture
~~~

| Select `cpu` | Host or guest | Test in this path |
| --- | --- | --- |
| `amd64` | amd64 Debian and Alpine | Native package checks |
| `i386` | amd64 with 32-bit execution enabled | Multilib Debian and 32-bit Alpine |
| `armhf` | amd64 host | ARMv7 hard float cross-toolchain, explicit `qemu-arm` |
| `riscv64` | amd64 host | RV64GC cross-toolchain, explicit `qemu-riscv64` |
| `arm64` | arm64 Docker host or an entire arm64 guest as described below | Debian and Alpine arm64 |

For armhf and riscv64 the script builds the target roots inside the
containers, including the target ODBC libraries. The short check invokes
the guest's `isql` and SQLite CLI, checks BIGINT 9007199254740993 and
expects integrity `ok`. No host binfmt registration is needed for these
explicit QEMU invocations. Use a native arm64 host for the normal arm64
path. For emulation on amd64 prepare [binfmt](#qemu-for-guest-processes)
and use `export DOCKER_DEFAULT_PLATFORM=linux/arm64` for this pair only.
Confirm `docker run --rm debian:13 dpkg --print-architecture` prints
`arm64`. Emulating a complete compiler is slow.

~~~bash
cpu=armhf
export GITHUB_SHA="$revision" CIS_BUILD_VERSION="$version"
export RUNNER_TEMP="$(mktemp -d)"
export GITHUB_OUTPUT="$RUNNER_TEMP/results"
bash cis-fork/packaging/ci-linux.sh "$cpu"
cat "$GITHUB_OUTPUT"
for target in "$cpu" "$cpu-musl"; do
  (cd "$RUNNER_TEMP/packages/$target" && sha256sum -c SHA256SUMS)
done
unset DOCKER_DEFAULT_PLATFORM
~~~

Use a new `RUNNER_TEMP` for every pair. Save the two package directories.
The suffix selects the [test profile](../cis-fork/tests/README.md#test-selection).
Even with the full profile, cross-built ARMv7 and RISC-V receive the
short client test in this script. For all suites use a target environment
with the same libc, architecture, Python, binutils, unixODBC and pyodbc.
In particular, use the [corrected ARMv7 client](BUILDING.md#armv7-pyodbc-client).

### QEMU for guest processes

For nested guest processes in a dedicated Debian test VM, install
[QEMU user mode and binfmt support](https://packages.debian.org/trixie/qemu-user-binfmt).
This changes host executable handlers. Use a separate VM if that is
unsuitable. On a native target no handler is needed.

~~~bash
sudo apt-get install qemu-user qemu-user-binfmt
grep -H '^flags' /proc/sys/fs/binfmt_misc/qemu-{aarch64,arm,riscv64}
~~~

For containers check that the required handler is enabled and the flags
include `F` as in the [Docker QEMU requirements](https://docs.docker.com/build/building/multi-platform/).
If registration is missing, check the VM's binfmt service before starting.
These handlers run foreign **Linux** programs. They cannot load Mach-O.

For a quick check with a matching extracted arm64 Debian root, set
`guest` to that root and `out` to the verified arm64 package. The loader
and libc must be inside the guest. For ARMv7 or RISC-V substitute
`qemu-arm` or `qemu-riscv64` and the matching package and root. A matching
Alpine root works with the corresponding musl package.

~~~bash
(cd "$out" && sha256sum -c SHA256SUMS)
qemu-aarch64 -L "$guest" "$out/sqlite3" -batch -bail -init /dev/null :memory: \
  'SELECT sqlite_version(),9007199254740993,cis_nfkc_u16_0(char(65313)); PRAGMA integrity_check;'
~~~

Expect the packaged SQLite version, the unchanged integer, `A` and
`ok`. This checks only the CLI.

## Full Linux regression in a guest

Use a dedicated machine with [Docker](#linux-in-containers) and
[QEMU registration](#qemu-for-guest-processes) for foreign architectures.
For example, keep the arm64 pair's `RUNNER_TEMP` and the [host fixture](#linux-on-the-host).
Start with the glibc package. For musl use the second pair of assignments
in a new session. The clone, package and fixture are read-only on the host.
Keep previous evidence outside the fresh clone.

~~~bash
target=arm64
image=debian:13
# For the musl run instead use both assignments below.
# target=arm64-musl
# image=alpine:3.25
out="$RUNNER_TEMP/packages/$target"
test -f "$out/SHA256SUMS" && test -f "$fixture_dir/legacy.db" || exit 1
evidence=$(mktemp -d)
echo "$evidence"
docker run --rm -it --platform linux/arm64 \
  -v "$PWD:/source:ro" -v "$out:/input/package:ro" \
  -v "$fixture_dir/legacy.db:/input/legacy.db:ro" \
  -v "$evidence:/evidence" "$image" /bin/sh
~~~

Inside the container install the guest dependencies. These commands
affect only the temporary container. They also work on a matching
native ARM64 Docker host.

~~~sh
set -eu
if test -f /etc/alpine-release; then
  apk add --no-cache bash build-base binutils coreutils git python3 python3-dev py3-setuptools \
    linux-headers unixodbc-dev unixodbc tar gzip xz grep sed gawk findutils curl ca-certificates
else
  apt-get update
  apt-get install -y --no-install-recommends git binutils python3 python3-pyodbc unixodbc \
    unixodbc-dev odbcinst libltdl7 ca-certificates file
fi
cp -R /source /tmp/checkout
cd /tmp/checkout
exec bash
~~~

For Alpine build the [pinned pyodbc client](BUILDING.md#armv7-pyodbc-client)
in this shell and keep its `PYTHONPATH`. For Debian arm64 use the
installed pyodbc. On a different CPU choose a matching guest and
toolchain. ARMv7 requires that client fix on both libc variants.
Run inside the guest and leave it with `exit` when finished. The log
directory is copied to the host evidence directory on shell exit.

~~~bash
set -euo pipefail
trap 'if test -d cis-fork/tests/logs; then cp -R cis-fork/tests/logs /evidence/; fi' EXIT
export LC_ALL=C.UTF-8
out=/input/package
(cd "$out" && sha256sum -c SHA256SUMS)
revision=$(git rev-parse HEAD)
grep -Fx "commit=$revision" "$out/build-info.txt"
target=$(sed -n 's/^target=linux-//p' "$out/build-info.txt")
export CIS_BUILD_VERSION="$(sed -n 's/^package=//p' "$out/build-info.txt")"
python3 -B -c 'import ctypes,pyodbc,sys; print(sys.executable,ctypes.sizeof(ctypes.c_void_p),pyodbc.version,pyodbc.__file__)'
bash cis-fork/packaging/ci-linux.sh --check full "$target" "$out" "$revision" --fixture /input/legacy.db 2>&1 | tee /evidence/full.log
python3 -B cis-fork/tests/test_linux_deployment.py "$out" --manager bundled --commit "$revision" --first 2>&1 | tee /evidence/deploy.log
python3 -B cis-fork/tests/test_unixodbc_runtime.py --linux "$out" --profiles --writers 2>&1 | tee /evidence/manager.log
~~~

For an upgrade test, add a second read-only mount to the Docker command,
`-v "$previous:/input/previous:ro"`, where `previous` is the absolute path
to an extracted and verified earlier package for the same CPU and libc.
Replace `--first` with `--previous /input/previous`. Expect a successful
rollback and reinstall. The manager test checks the actual converters
and concurrent writes. An unavailable ANSI converter can report HYC00
while the same wide call succeeds.

Record the guest CPU, libc, manager path and emulator. A host Python
interpreter cannot test an incompatible guest driver. For cross-builds
without Docker see [Debian arm64](BUILDING.md#linux-arm64-test-build)
and [ARMv7 and RISC-V](BUILDING.md#linux-armv7-and-risc-v-test-builds).

## Experimental Windows 98 and 2000 build

Start with [a clean Debian 13 amd64 checkout](#start-a-clean-checkout)
that includes the legacy builder (first added during 0.12.0 RC3).
While it is on the development branch, select `origin/development/0.12.0`
at the source prompt, or the exact source commit for an existing ZIP.
Keep the shell open. The following packages provide GCC and binutils for
i686 Windows, Make, the PE resource reader and archive utilities.

~~~bash
sudo apt-get install --no-install-recommends build-essential icoutils zip unzip \
  gcc-mingw-w64-i686-win32 binutils-mingw-w64-i686
unset CIS_BUILD_VERSION SQLITE_PROFILE SQLITE_SOURCE
legacy="$PWD/dist/legacy-$revision"
i686-w64-mingw32-gcc --version
python3 -B cis-fork/tests/test_sqlite_sources.py
bash cis-fork/packaging/build-windows-legacy.sh "$legacy"
python3 -B cis-fork/tests/test_windows_legacy.py "$legacy"
(cd "$legacy" && sha256sum -c SHA256SUMS)
unzip -q "$legacy"/*.zip -d "$legacy-unpacked"
(cd "$legacy-unpacked"/sqliteodbc-cis-* && sha256sum -c SHA256SUMS && cat build-info.txt)
~~~

Use new output and extraction directories. After installing dependencies
the build runs offline. It reads the verified `windows-xp` **source**
profile from `third_party/sqlite-windows-xp`. No XP binary, Windows SDK,
guest or NSIS is required. The two x86 targets share the engine source,
driver and Unicode tables. Their API targets, PE headers and VFS options
differ. The 2000 shell uses the old CRT layout with 64-bit file sizes and
32-bit time fields for two stat calls. Do not substitute the current
amalgamation or lower only the subsystem version on a newer DLL.

Expect a single ZIP plus SHA256SUMS. The checker verifies the file set,
source identity, both manifests, i386 machine type, PE version floors
4.10 and 5.0, ODBC exports, dialog resources and selected unsupported
imports. The 98 DLL still contains shared dialog resources. Its setup
entry point is absent. MinGW still imports GetModuleHandleW to probe
the CRT. SQLite retains LockFileEx and UnlockFileEx in its syscall table
but selects the ANSI file and 9x locking paths. Verify the target loader
and runtime on a disposable clone. Static checks cannot validate the entire guest
runtime, CRT version or the behavior of stub APIs.

### Running the legacy check on Debian

For software-only execution follow [Wine on amd64](#wine-on-amd64)
through installation of the i386 loader and wineserver in a disposable
VM. Skip the combined installer. From the same checkout and shell run

~~~bash
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_wine_legacy.py "$legacy" \
  --wine /usr/lib/wine/wine --wineserver /usr/lib/wine/wineserver64
~~~

Run Wine under a UTF-8 host locale for the Cyrillic field argument.
On Debian, inheriting `LC_ALL=C` from a build shell can make the DBC
test fail with “Unknown BIGINT field”. The command above scopes the
locale to this test.

The test uses two new win32 prefixes. It checks OS refusal, the direct
driver, registration, duplicate refusal, the actual DLL selected through
ODBC A and W, rollback, reopen, removal and preservation of changed keys.
It prepares an empty ODBC Drivers list inside each Wine prefix. On 2000
it also checks WAL, BIGINT, a DBC conversion and a published snapshot.
For native tests follow the [guest guide](../cis-fork/packaging/WINDOWS-LEGACY.md).
Record guest versions, missing imports and GUI behavior separately.

Optional statement polling check in Wine only. This requires both the
verified [XP ZIP](#experimental-windows-xp-build) and the legacy ZIP
from the same source series. In a separate disposable win32 prefix set
the Wine version to the profile under test (`win98` or `win2000`). Copy
the XP archive's `x86/check-xp.exe` next to the selected legacy DLL in
a new guest directory. From that directory in Wine's command prompt run
`check-xp.exe xp 3.53.4`. Here `xp` selects the expectation of polling
without notifications. Expect a PASS with notification=0, NFKC and BIGINT.
This extra client uses Unicode Win32 functions and targets XP. Do not
copy it to the older physical system. Use cischeck for native trials.

### Building the legacy ZIP on GitHub

[Experimental Windows 98 and 2000 x86](../.github/workflows/windows-legacy.yml)
runs the same offline builder and static checks in a Debian 13 container.
When available on the default branch, select Actions, that workflow,
Run workflow and the desired branch. On a development branch a push
requires a matching path and `[legacy-test]` in the head commit message.
Download `windows-legacy-experimental-*` within 14 days. Extract the
outer artifact into an empty directory, set `legacy` to that directory,
check out the exact workflow source commit, and repeat the checker and
hash checks above. Do not rerun the builder into that directory. Wine
runs separately. The workflow creates no release or tag.

## Experimental Windows XP build

Start with [a clean checkout](#start-a-clean-checkout) containing the XP
builder (introduced during 0.12.0 RC2 development). The commands below
are for Debian 13 amd64. You need neither the modern Windows package nor
a Windows SDK. Install these tools once. The rest works offline.

~~~bash
sudo apt-get install --no-install-recommends build-essential patch nsis icoutils 7zip zip \
  gcc-mingw-w64-x86-64-win32 binutils-mingw-w64-x86-64 \
  gcc-mingw-w64-i686-win32 binutils-mingw-w64-i686
unset CIS_BUILD_VERSION SQLITE_PROFILE SQLITE_SOURCE
xp="$PWD/dist/xp-$revision"
python3 -B cis-fork/tests/test_sqlite_sources.py
bash cis-fork/packaging/build-windows-xp.sh "$xp"
python3 -B cis-fork/tests/test_windows_xp.py "$xp"
(cd "$xp" && sha256sum -c SHA256SUMS)
~~~

Expect a portable ZIP, a separate EXE installer and SHA256SUMS. The
output directory must be new. Keep all three together. Extract the ZIP
to a new directory and check its inner manifest too.

~~~bash
mkdir "$xp-unpacked"
7z x "$xp"/*.zip "-o$xp-unpacked"
(cd "$xp-unpacked"/sqliteodbc-cis-* && sha256sum -c SHA256SUMS && cat build-info.txt)
~~~

The record must show the requested commit, a clean tree, target
`windows-xp-x86-x64`, profile `windows-xp` and SQLite 3.53.4.
Run the checker from the exact source commit with the same version
environment. It compares both payloads and checks executable headers,
known incompatible imports, resources, versions and exports. This is
a partial static check. For execution see the [XP test guide](../cis-fork/packaging/WINDOWS-XP.md).
The installer has its own directory and ODBC name. Never use the ordinary
Windows installer for this trial.

### XP on GitHub Actions

[Experimental Windows XP x86 and x64](../.github/workflows/windows-xp.yml)
runs the same scripts inside Debian 13. Once the workflow is on the
default branch, choose Actions, the workflow, Run workflow and the
desired revision's branch. For development pushes the branch must match
`development/**`, the push must touch a listed path and the head commit
message must contain `[xp-test]`. Download the `windows-xp-experimental-*`
artifact and unpack the outer archive into a new directory. Set `xp` to
that directory and repeat the checker and both hash checks above.
Artifacts expire after 14 days. This job does not publish a release.

### XP installer and utilities under Wine

For the optional software-only test on Debian 13 amd64, start with
[the XP build](#experimental-windows-xp-build) and its verified output
directory `xp`. Use a disposable VM. Enable i386 and install the loaders
as in [Wine on amd64](#wine-on-amd64). Stop before the combined installer
commands. Run from a checkout that includes the [XP test](../cis-fork/tests/test_wine_xp.py)
and the matching [installed client](../cis-fork/tests/windows_installed.c).

~~~bash
LC_ALL=C.UTF-8 python3 -B cis-fork/tests/test_wine_xp.py "$xp" \
  --wine /usr/lib/wine/wine --wine64 /usr/lib/wine/wine64 \
  --wineserver /usr/lib/wine/wineserver64
~~~

Keep the UTF-8 host locale for this invocation. The DBC test passes
a Cyrillic field name on the command line. Expect two OS and removal
checks and three installed ODBC client checks.
The test creates its own win32 and win64 prefixes, checks refusal on a
newer emulated OS, switches only those prefixes to XP and runs the
installer silently. It checks registration, the actual DLL loaded by
the manager, polling, a Unicode DBC field, BIGINT and snapshot publication.
It holds an installed DLL open, checks refusal, releases the file and
verifies removal. The script requires no desktop, system DSNs or existing
Wine configuration. It never runs the graphical DBC editor. For service
packs, actual system imports and dialogs continue on an isolated XP VM.

## Windows builds

Use the initial checkout variables. Install both GCC toolchains for
the combined build. NSIS makes the installer and 7-Zip checks its contents.

~~~bash
sudo apt-get install --no-install-recommends build-essential nsis icoutils 7zip zip \
  gcc-mingw-w64-x86-64-win32 binutils-mingw-w64-x86-64 \
  gcc-mingw-w64-i686-win32 g++-mingw-w64-i686-win32 binutils-mingw-w64-i686
bash cis-fork/packaging/build-win64.sh
bash cis-fork/packaging/build-win32.sh
~~~

Both prepare the [Windows CLI series](BUILDING.md#windows-cli-patch-series) in a fresh directory.
The two builds are independent. See [x64 options](BUILDING.md#windows-x64-cross-build)
and [x86 engine tests](BUILDING.md#windows-x86-test-build). For ARM64
follow the [pinned LLVM-MinGW download and verification](BUILDING.md#windows-arm64-test-build).
Keep the extracted directory available until testing is complete. In the
same shell use the following for the combined installer. Put LLVM-MinGW
**after** the GCC directories so the x86 and x64 builds select GCC.

~~~bash
export PATH="$PATH:$CIS_LLVM_MINGW_BIN"
command -v i686-w64-mingw32-gcc x86_64-w64-mingw32-gcc llvm-readobj
package="$PWD/dist/cis-windows-$version"
bash cis-fork/packaging/build-windows.sh "$package"
(cd "$package" && sha256sum -c SHA256SUMS)
python3 -B cis-fork/tests/test_windows_package.py "$package" --commit "$revision"
~~~

This produces the [local installer](BUILDING.md#build-the-combined-installer)
and all three architecture directories. The checks cover PE headers,
resources, imports, exports, package identities and installer contents.
Local builds are unsigned. Use the [Windows procedures](../cis-fork/tests/WINDOWS-ACCEPTANCE.md)
for native checks.

### Wine on amd64

In a disposable Debian VM with 32-bit execution available, enable i386
packages and install matched loaders. These commands change the package
configuration of the VM. The installer test creates its own temporary
prefixes and starts the probes without a desktop.

~~~bash
sudo dpkg --add-architecture i386
sudo apt-get update
sudo apt-get install --no-install-recommends wine64 wine32:i386
export WINE32=/usr/lib/wine/wine SERVER32=/usr/lib/wine/wineserver32
export WINE64=/usr/lib/wine/wine64 SERVER64=/usr/lib/wine/wineserver64
for tool in "$WINE32" "$SERVER32" "$WINE64" "$SERVER64"; do test -x "$tool"; done
python3 -B cis-fork/tests/test_wine_installer.py "$package" --commit "$revision" \
  --wine "$WINE32" --wine64 "$WINE64" --wineserver "$SERVER64" --express-x64
~~~

Omit `--express-x64` to exercise setup, changes and removal in a mixed
prefix. Test the pure x86 package selection separately.

~~~bash
python3 -B cis-fork/tests/test_wine_installer.py "$package" --commit "$revision" \
  --wine "$WINE32" --wineserver "$SERVER32" --x86-only
~~~

To compare polling and notification capabilities with the XP build,
use the same isolated VM and the verified combined package. Copy a DLL
beside each probe. The commands below use a separate Wine prefix and
a temporary in-memory database. Both probes should print `notification=1`.
XP's portable `check-xp.exe` expects `notification=0`.

~~~bash
(
  set -euo pipefail
  trial=$(mktemp -d)
  export WINEPREFIX="$trial/prefix" WINEARCH=win64 WINESERVER="$SERVER64"
  export WINEDLLOVERRIDES='winemenubuilder.exe,mscoree,mshtml,winebus.sys,wineusb.sys=d'
  engine=$(python3 -c 'import json; print(json.load(open("cis-fork/packaging/sqlite-source.json"))["version"])')
  for cpu in x86 x64; do
    if [[ $cpu == x86 ]]; then cc=i686-w64-mingw32-gcc; loader=$WINE32
    else cc=x86_64-w64-mingw32-gcc; loader=$WINE64; fi
    mkdir "$trial/$cpu"
    cp "$package/$cpu/sqlite3odbc-cis.dll" "$trial/$cpu/"
    "$cc" -O2 -Wall -Wextra -Werror -static-libgcc cis-fork/tests/windows_target.c -o "$trial/$cpu/check.exe"
    "$loader" "$trial/$cpu/check.exe" current "$engine"
  done
)
~~~

For the [standalone x86 tests](BUILDING.md#windows-x86-test-build) use a
separate shell. Initialize a dedicated prefix before starting the clients.

~~~bash
export WINEARCH=win32 WINEPREFIX="$(mktemp -d)/prefix"
export WINESERVER=/usr/lib/wine/wineserver32
export WINEDLLOVERRIDES='winemenubuilder.exe,mscoree,mshtml,winebus.sys,wineusb.sys=d'
/usr/lib/wine/wine cmd /c ver
~~~

### Wine ARM64 with QEMU

This optional route runs the **standalone ARM64** CLI, DBC converter
and ABI probe under Debian ARM64 Wine. Use the [ARM64 build](BUILDING.md#windows-arm64-test-build),
a dedicated VM with [binfmt](#qemu-for-guest-processes), working user
namespaces, subordinate IDs and a private test directory. The guest
requires libc-bin for C.UTF-8. Build a minimal guest with
[mmdebstrap](https://manpages.debian.org/trixie/mmdebstrap/mmdebstrap.1.en.html).
The [launcher](../cis-fork/tests/wine-arm64.sh) runs with the guest root
read-only, no network, a temporary working directory and its own prefix.
It sets `QEMU_CPU=cortex-a72` because the default CPU stalled in wineboot
during earlier testing.

~~~bash
sudo apt-get install --no-install-recommends bubblewrap mmdebstrap uidmap debian-archive-keyring
trial=$(mktemp -d)
export CIS_WINE_ARM64_ROOT="$trial/root" CIS_WINE_ARM64_HOME="$trial/home"
mmdebstrap --mode=unshare --architectures=arm64 --variant=minbase \
  --include=wine64,libc-bin trixie "$CIS_WINE_ARM64_ROOT" https://deb.debian.org/debian
mkdir -p "$CIS_WINE_ARM64_ROOT/work" "$CIS_WINE_ARM64_HOME"
touch "$CIS_WINE_ARM64_HOME/.cis-arm64-trial"
out="$PWD/dist/cis-winarm64-$version"
(cd "$out" && sha256sum -c SHA256SUMS)
probe="$out/win32-abi.exe"
python3 -B cis-fork/tests/test_winarm64.py "$out/package" --commit "$revision" \
  --probe "$probe" --probe-sha256 "$(sha256sum "$probe" | cut -d' ' -f1)" \
  --wine "$PWD/cis-fork/tests/wine-arm64.sh"
~~~

Append `--manager` for the separate ANSI and Unicode manager cases. Keep
the result even if the ANSI catalog calls fail. That combination failed
under Wine in the [earlier ARM64 tests](../cis-fork/tests/WINDOWS-ACCEPTANCE.md).
Do not infer success on an actual Windows installation from an emulated
probe. Keep the logs and dispose of the guest and prefix after the run.
