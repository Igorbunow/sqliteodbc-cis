#!/usr/bin/env bash
# Local combined Windows package. Keep the existing release workflow independent.
set -euo pipefail
export LC_ALL=C
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
version=${CIS_BUILD_VERSION:-$(cat "$root/cis-fork/VERSION")}
[[ $# -le 1 && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]] ||
    { echo "Usage: $0 [new-output-directory] from a versioned checkout" >&2; exit 1; }
out=${1:-"$root/dist/cis-windows-$version"}
[[ ! -e $out && ! -L $out ]] || { echo "Output already exists: $out" >&2; exit 1; }
out=$(realpath -m -- "$out")
cd "$root"
for tool in i686-w64-mingw32-g++ makensis 7z wrestool i686-w64-mingw32-gcc x86_64-w64-mingw32-gcc; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
# Keep the LLVM cross tools out of the GCC search path for x86 and x64.
arm_bin=${CIS_LLVM_MINGW_BIN:?Set CIS_LLVM_MINGW_BIN to LLVM-MinGW bin}
arm_bin=$(realpath -e "$arm_bin")
[[ -x $arm_bin/aarch64-w64-mingw32-gcc ]] || { echo "Missing ARM64 compiler" >&2; exit 1; }
commit=$(git rev-parse --verify HEAD)
check_inputs() {
    [[ $(git rev-parse HEAD) == "$commit" && -z $(git status --porcelain -- cis-fork third_party sqliteodbc-0.99991) ]] ||
        { echo 'Use a clean checkout at one revision for all architectures.' >&2; exit 1; }
}
check_inputs
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
pkg="$work/package"
mkdir -p "$pkg"/{x64,x86,arm64}
unset MINGW_PREFIX
export CIS_BUILD_VERSION="$version" CIS_SNAPSHOT_STAGE="$pkg"
export SQLITE_SOURCE=bundled SQLITE_PROFILE=current DBC_WIN32=1
# The x64 build supplies the x86 DBC tools as well. Never nest its installer.
bash "$here/build-win64.sh" "$work/amd64"
bash "$here/build-win32.sh" "$work/i686"
PATH="$arm_bin:$PATH" bash "$here/build-winarm64.sh" "$work/aarch64"
check_inputs
(cd "$work/amd64" && sha256sum --quiet -c SHA256SUMS && sha256sum --quiet -c DBC-SHA256SUMS &&
    cd win32 && sha256sum --quiet -c SHA256SUMS)
python3 -B cis-fork/tests/test_win32_package.py "$work/i686" --commit "$commit"
cp "$work/amd64"/{license.terms,README-upstream.txt,UNICODE-LICENSE.txt,DBC.md,EXPAT-LICENSE.txt} "$pkg/"
python3 -B "$here/render_docs.py" windows "$commit" >"$pkg/README.md"
cp "$work/amd64"/{sqlite3odbc-cis.dll,sqlite3.exe,cis-dbc.exe,cis-dbc-gui.exe,build.log} "$pkg/x64/"
cp "$work/i686"/{sqlite3odbc-cis.dll,sqlite3.exe,build.log} "$pkg/x86/"
cp "$work/amd64"/win32/{cis-dbc.exe,cis-dbc-gui.exe} "$pkg/x86/"
cp "$work/aarch64/package"/{sqlite3odbc-cis.dll,sqlite3.exe,cis-dbc.exe,cis-dbc-gui.exe,build.log} "$pkg/arm64/"
{
    printf 'package=%s\nmode=local\ncommit=%s\ntree=clean\ntarget=windows-x86-x64-arm64\n' "$version" "$commit"
    printf 'sqlite_source=bundled\nauthenticode=unsigned\n'
    grep '^sqlite_patch' "$work/amd64/build.log" >"$work/patches"
    for info in "$work/i686/build-info.txt" "$work/aarch64/package/build-info.txt"; do
        grep '^sqlite_patch' "$info" | cmp "$work/patches" -
    done
    cat "$work/patches"
    sha256sum cis-fork/tools/snapshot/{link.sh,snapshot.c,storage.c,storage.h}
    makensis -VERSION
    printf '\n'
    sha256sum sqliteodbc-0.99991/cis_win_utf8.h cis-fork/packaging/{windows-core.sh,installer-windows.nsi,installer-options.nsh,installer-components.nsh,installer-shell.cpp,installer-known.h,build-installer.sh,sqlite-cli-clock.h,sqlite-features.rsp} third_party/sqlite/{sqlite3.c,shell.c}
} >"$pkg/build-info.txt"
(
    cd "$pkg"
    bash "$here/build-installer.sh" "$version" | tee setup.log
    sha256sum *.exe *.md *.txt license.terms setup.log x{64,86}/* arm64/* >SHA256SUMS
)
check_inputs
PATH="$PATH:$arm_bin" python3 -B cis-fork/tests/test_windows_package.py "$pkg" --commit "$commit"
mkdir -p -- "$(dirname -- "$out")"
mkdir -- "$out"
cp -R "$pkg/." "$out/"
(cd "$out" && sha256sum --quiet -c SHA256SUMS)
echo "Local Windows x86 + x64 + ARM64 package: $out"
