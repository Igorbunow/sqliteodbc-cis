#!/usr/bin/env bash
# Offline ARM64 development package and a separate ABI test executable.
set -euo pipefail
export LC_ALL=C
umask 022
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
version=${CIS_BUILD_VERSION:-$(cat "$root/cis-fork/VERSION")}
prefix=aarch64-w64-mingw32-
cc=${prefix}gcc
[[ $# -le 1 && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]] ||
    { echo "Usage: $0 [new-output-directory]" >&2; exit 1; }
for tool in "$cc" "${prefix}windres" llvm-readobj wrestool make python3 sha256sum zip; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
[[ $("$cc" -dumpmachine) == aarch64-w64-windows-gnu && $(cat "$root/sqliteodbc-0.99991/VERSION") == 0.99991 ]]
out=${1:-"$root/dist/cis-winarm64-$version"}
[[ ! -e $out && ! -L $out ]] || { echo "Output already exists: $out" >&2; exit 1; }
out=$(realpath -m -- "$out")
cd "$root"
commit=$(git rev-parse --verify HEAD)
check_inputs() {
    [[ $(git rev-parse HEAD) == "$commit" && -z $(git status --porcelain -- cis-fork third_party sqliteodbc-0.99991) ]] ||
        { echo 'Use a clean checkout for the ARM64 package.' >&2; exit 1; }
}
check_inputs
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for table in casefold case-mapping normalization; do
    python3 -B "cis-fork/unicode/generate-$table.py" --check
done
python3 -B "$here/prepare-sqlite.py" bundled --profile current --windows --output "$work/sqlite3" | tee "$work/source.log"
cp sqliteodbc-0.99991/{Makefile.mingw64-cross,VERSION,sqlite3odbc.c,sqlite3odbc.h,sqlite3odbc.rc,sqlite3dialog.rcinc,cis_dialog.h,cis_win_utf8.h,cis_strings.inc,resource.h.in,sqliteodbc.ico} "$work/"
cp cis-fork/unicode/{cis_unicode.c,cis_icu.h,cis_cli_init.c,case_mapping_table.h,casefold_table.h,normalization_table.h} "$here/sqlite-features.rsp" "$work/"
mkdir -p "$work/result/package"
pkg="$work/result/package"
(
    cd "$work"
    # GNU windres stores the low WORD of 99991. llvm-rc rejects overflow.
    # Preserve the existing numeric resource and both full version strings.
    python3 -B "$here/driver-version.py" "$version" "$commit" > cis-version.h
    grep -Fqx '#define CIS_PACKAGE_VERSION              "unversioned"' resource.h.in
    sed -i -e "s/--VERS_C--/0,$((99991 & 65535))/" \
           -e "s/^#define CIS_PACKAGE_VERSION .*/#define CIS_PACKAGE_VERSION \"$version\"/" resource.h.in
    grep -Fq 'SQLITE_SHELL_INIT_PROC();' sqlite3/shell.c
    "$cc" --version
    cat sqlite-features.rsp
    "$cc" -O2 -Wall -Wextra -Werror -Isqlite3 -c cis_unicode.c cis_cli_init.c
    make -f Makefile.mingw64-cross MINGW="$prefix" SQLITE3_FEATURE_FLAGS=@sqlite-features.rsp \
        ADD_CFLAGS='-DWITHOUT_SHELL=1 -DCIS_UNICODE=1 -include cis-version.h' sqlite3odbc.o sqlite3odbcres.o sqlite3a10n.o
    # Importing odbc32 causes LLD to omit the driver's own ODBC exports.
    "$cc" -shared -s -Wl,--no-insert-timestamp -o "$pkg/sqlite3odbc-cis.dll" sqlite3odbc.o sqlite3odbcres.o sqlite3a10n.o cis_unicode.o \
        -lodbccp32 -lgdi32 -lcomdlg32 -lcomctl32 -ladvapi32 -lshell32 -luser32 -lkernel32
    "$cc" -O2 -s -Wl,--no-insert-timestamp @sqlite-features.rsp -DSQLITE_SHELL_INIT_PROC=cis_cli_init \
        -o "$pkg/sqlite3.exe" sqlite3/shell.c sqlite3a10n.o cis_cli_init.o cis_unicode.o
    if [[ -n ${CIS_SNAPSHOT_STAGE:-} ]]; then
        bash "$here/../tools/snapshot/link.sh" "$cc" "$version" "$CIS_SNAPSHOT_STAGE/arm64/cis-snapshot.exe"
    fi
    make -C "$root/cis-fork/tools/dbc" OUT="$work/dbc" MINGW="$prefix" CIS_BUILD_VERSION="$version"
    cp dbc/cis-dbc{,-gui}.exe "$pkg/"
    "$cc" -O2 -Wall -Wextra -Werror -Wl,--no-insert-timestamp -o result/win32-abi.exe "$root/cis-fork/tests/win32_abi.c" -ladvapi32
) 2>&1 | tee "$pkg/build.log"
if grep -Eiq '(^|[[:space:]])warning([[:space:]:]|$)' "$pkg/build.log"; then
    echo "Compiler warnings in Windows ARM64 build" >&2
    exit 1
fi
cp sqliteodbc-0.99991/license.terms cis-fork/unicode/UNICODE-LICENSE.txt "$pkg/"
cp sqliteodbc-0.99991/README "$pkg/README-upstream.txt"
python3 -B "$here/render_docs.py" winarm64 "$commit" >"$pkg/README.md"
cp third_party/expat/COPYING "$pkg/EXPAT-LICENSE.txt"
python3 -B "$here/render_docs.py" dbc "$commit" >"$pkg/DBC.md"
{
    printf 'package=%s\nmode=local\ncommit=%s\ntree=clean\ntarget=windows-arm64\n' "$version" "$commit"
    printf 'sqlite_source=bundled\ncompiler_target=%s\nauthenticode=unsigned\n' "$("$cc" -dumpmachine)"
    "$cc" --version | head -n 1
    (cd "$work" && sha256sum sqlite-features.rsp cis_icu.h sqlite3a10n.o cis_unicode.o sqlite3odbc.{c,h,rc} resource.h.in)
    (cd "$work/sqlite3" && sha256sum sqlite3.c sqlite3.h sqlite3ext.h shell.c)
    grep '^sqlite_patch' "$work/source.log"
} >"$pkg/build-info.txt"
(cd "$pkg" && sha256sum *.exe *.dll *.txt *.md license.terms build.log > SHA256SUMS)
check_inputs
python3 -B cis-fork/tests/test_winarm64.py "$pkg" --commit "$commit"
(
    cd "$work/result"
    archive="sqliteodbc-cis-winarm64-$version.zip"
    (cd package && zip -Xq "../$archive" ./*)
    sha256sum "$archive" win32-abi.exe > SHA256SUMS
)
mkdir -p -- "$(dirname -- "$out")"
mkdir -- "$out"
cp -R "$work/result/." "$out/"
(cd "$out" && sha256sum --quiet -c SHA256SUMS && cd package && sha256sum --quiet -c SHA256SUMS)
echo "Windows ARM64 test build: $out"
