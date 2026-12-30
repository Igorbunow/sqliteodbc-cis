# Explicit ODBC descriptors on Wine and Windows

[Standalone report and reproducer](REPORT.md) · [Local Wine patch](odbc32.patch) · [Windows comparison](#independent-windows-control)

Use this procedure to distinguish failure to **allocate** a descriptor
from failure to **share** or **release** it. This patch is for local
experiments only. SQLiteODBC-CIS packages do not apply it. The patch,
its regression test and the example were developed with LLM assistance.
[WineHQ contributor policies](https://gitlab.winehq.org/winehq/winehq/-/wikis/home#no-llm-generated-code)
exclude LLM-generated code. Do not submit these files to WineHQ.

## Reproduce the allocation error

Use a disposable Debian amd64 environment with Python 3, MinGW-w64 for
both targets, Git, unzip, and [Wine with x86 support](../../../docs/LOCAL-BUILDS.md#wine-on-amd64).
Download the Windows amd64 ZIP from the [DuckDB ODBC fixture release](https://github.com/duckdb/duckdb-odbc/releases/tag/v2.0.1.0).
Set `DUCK_ZIP` to the absolute path of the downloaded archive. The hashes
pin the independent test fixture for this experiment. Any suitable driver
can be used with the [minimal client](REPORT.md). Run the following Bash
commands from this directory. Keep the same inputs on both sides.

~~~bash
set -euo pipefail
src=$PWD
lab=$(mktemp -d)
cd "$lab"
cp "$DUCK_ZIP" duck.zip
echo '75a216dd175cbad31f308448974149d29cba204ae6f54121ee357958c76b3ddf  duck.zip' | sha256sum -c -
unzip -q duck.zip duckdb_odbc.dll
echo 'b7bc959e66bc34884d34d84350fdd49af803f1d78e4048e549fa6d234eff0fe9  duckdb_odbc.dll' | sha256sum -c -
x86_64-w64-mingw32-gcc -O2 -Wall -Wextra -Werror -municode "$src/odbc_desc.c" -o odbc_desc.exe -lodbc32
~~~

In the same shell, each call below initializes a new prefix. The registration exists only
inside that prefix. The launcher and server must belong to the same
Wine tree. Use the WineHQ Stable location shown here when available.

~~~bash
probe() (
    export WINEARCH=win64 WINEPREFIX="$lab/$1-prefix" WINESERVER="$2/bin/wineserver"
    export WINEDLLOVERRIDES='winemenubuilder.exe,mscoree,mshtml,winebus.sys,wineusb.sys=d'
    test ! -e "$WINEPREFIX"
    "$2/bin/wine" cmd /c ver
    cp duckdb_odbc.dll "$WINEPREFIX/drive_c/"
    "$2/bin/wine" reg add 'HKLM\Software\ODBC\ODBCINST.INI\DuckDB' /v Driver /t REG_SZ /d 'C:\duckdb_odbc.dll' /reg:64
    for mode in '' std; do
        rc=0
        timeout 30 "$2/bin/wine" odbc_desc.exe DuckDB ${mode:+"$mode"} || rc=$?
        echo "Allocation ${mode:-regular} exit $rc"
        test "$rc" = "$3"
    done
)
probe stable /opt/wine-stable 2
~~~

Exit 2 is the observed **unfixed** result. On an updated build inspect
the actual result first. The exact failure has a successful connection,
return code −2 and a null handle. The [report](REPORT.md) explains why.

## Recheck stock Wine

For [WineHQ #61161](https://bugs.winehq.org/show_bug.cgi?id=61161), use the
verified client and DLL above in a fresh win64 prefix of the unmodified
Wine release. Leave `WINEDLLOVERRIDES` unset for this run. The laboratory
`probe` helper above disables optional components and expects the old failure.
Record `wine --version`, register the DLL in the test prefix as shown above
and run [both client commands](REPORT.md#reproduction) in separate processes.
Repeat with `WINEDEBUG=+odbc` to compare with the
[original traces](../WINDOWS-ACCEPTANCE.md#winehq-bug-61161).

Check the return value **and** the descriptor. Both runs must connect,
return a non-null descriptor, release it, disconnect and exit 0.
A setup or cleanup error is inconclusive. If allocation succeeds, rerun
the [SQLiteODBC-CIS matrix](../README.md#windows-manager-comparison)
on the same stock Wine build. Track native Windows release separately.

## Test the Wine patch

Use a clean Wine checkout and a build directory on a path without spaces.
Install the build dependencies for your Wine checkout. The targeted
build here uses GCC, MinGW-w64, make, flex, bison, Perl and the Wine source
tools. The revision below reproduces the comparison. Check applicability
again before testing a later revision locally.

~~~bash
git init wine
git -C wine fetch --depth=1 https://github.com/wine-mirror/wine.git 4b6832c74120862389b8a273a68a00efd1fbc288
git -C wine checkout --detach FETCH_HEAD
git -C wine apply --check "$src/odbc32.patch"
mkdir build
(cd build && ../wine/configure --enable-archs=x86_64,i386 --without-x --without-wayland \
    --without-freetype --without-alsa --without-pulse --without-udev --without-usb \
    --without-cups --without-sane --without-gphoto --without-vulkan)
for side in before after; do
    if test "$side" = after; then git -C wine apply "$src/odbc32.patch"; fi
    make -C build -j4 dlls/odbc32/all dlls/odbc32/tests/all
    cp -a --no-preserve=ownership /opt/wine-stable "$lab/$side"
    for cpu in x86_64 i386; do
        cp "build/dlls/odbc32/$cpu-windows/odbc32.dll" "$lab/$side/lib/wine/$cpu-windows/"
        cp "build/dlls/odbc32/tests/$cpu-windows/odbc32_test.exe" "$lab/$side-$cpu.exe"
    done
done
probe before "$lab/before" 2
probe after "$lab/after" 0
~~~

Use the **new** test executable against both managers. The Wine test
registers a temporary test driver and DSN and can request elevation on
Windows. Run it only in these disposable Wine prefixes. Never replace
the system manager. A DLL copied only to the prefix can be resolved from
another Wine tree. Forcing a built-in DLL to load as native can fail at
load time. Neither outcome demonstrates the proposed fix.

~~~bash
for side in before after; do
    export WINEARCH=win64 WINEPREFIX="$lab/$side-prefix" WINESERVER="$lab/$side/bin/wineserver"
    for cpu in x86_64 i386; do
        rc=0
        WINETEST_PLATFORM=wine WINETEST_INTERACTIVE=0 timeout 60 "$lab/$side/bin/wine" \
            "$lab/after-$cpu.exe" odbc32 > "$side-$cpu.log" 2>&1 || rc=$?
        echo "$side $cpu exit $rc"
        grep -E 'Test failed|tests executed' "$side-$cpu.log"
    done
done
~~~

Check that both allocation paths fail with the original module. Require
zero failures and zero skips with the proposed one. The Wine test uses
its own driver. For the wider [18-case comparison](../README.md#windows-manager-comparison),
install the same verified combined SQLite package in both test prefixes.
Use each tree's own launcher for both architectures. Keep the same plan
digest and driver hashes. Retain each run's log before deleting the lab.

## Independent Windows control

On an x64 test machine, copy [windows_ard.py](windows_ard.py) to a new
folder with the verified x64 `duckdb_odbc.dll` above and the
[driver license](https://github.com/duckdb/duckdb-odbc/blob/v2.0.1.0/LICENSE).
Keep the downloaded DLL out of Git. Use x64 Python 3.11 or newer in that
folder. Save other work first. No ODBC installer, existing DSN, server or
SQLite upgrade is needed. The launcher accepts elevated and ordinary sessions.

~~~powershell
py -3-64 -I -B -X utf8 .\windows_ard.py
~~~

The parent checks the DLL digest and creates a uniquely named
`HKCU\Software\ARDControl-<random>` test tree. In each manager child,
[RegOverridePredefKey](https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regoverridepredefkey)
maps machine-key reads in that process to the private tree. Direct
children load the verified DLL themselves. The parent checks removal
of the test tree after the children exit. Keep the parent window open.
If forcibly interrupted, check only the exact temporary key recorded
at the top of the log. Never delete the machine ODBC keys.

Six separate children cover regular and Std allocation through the
manager and two release strategies on each route. Each gets 30 seconds.
The expected sizes are 2 and 3 initially, 4 and 4 while sharing, and
2 and 3 after release. Reuse must fetch 17 and 23. On a sharing mismatch
the child disconnects before detaching or freeing that descriptor.
Exit 2 preserves open cases. A child exception or timeout also stays
open. Review `logs/*.log` and confirm `Temporary HKCU tree removed`.
The [recorded results](../WINDOWS-ACCEPTANCE.md#alpha5-independent-descriptor-checks)
distinguish the guarded test from the earlier investigation.
