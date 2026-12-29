#!/usr/bin/env bash
# Local x86 test package. No registration, installer, signing or network access.
set -euo pipefail
export LC_ALL=C
umask 022
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
src="$root/sqliteodbc-0.99991"
unicode="$root/cis-fork/unicode"
version=${CIS_BUILD_VERSION:-$(cat "$root/cis-fork/VERSION")}
prefix=i686-w64-mingw32-
[[ $# -le 1 && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]] ||
    { echo "Usage: $0 [new-output-directory] with a valid cis-fork/VERSION" >&2; exit 1; }
[[ $(cat "$src/VERSION") == 0.99991 && $("${prefix}gcc" -dumpmachine) == i686-w64-mingw32 ]] ||
    { echo 'Expected upstream 0.99991 and i686 MinGW' >&2; exit 1; }
for tool in "${prefix}windres" "${prefix}strip" "${prefix}objdump" wrestool make python3 sha256sum; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
out=${1:-"$root/dist/cis-win32-$version"}
[[ ! -e $out && ! -L $out ]] || { echo "Output already exists: $out" >&2; exit 1; }
out=$(realpath -m -- "$out")
commit=$(git -C "$root" rev-parse --verify HEAD)
changes=$(git -C "$root" status --porcelain -- cis-fork/VERSION cis-fork/packaging cis-fork/unicode \
    sqliteodbc-0.99991 third_party/sqlite)
tree=clean
[[ -z $changes ]] || tree=modified
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for table in casefold case-mapping normalization; do
    python3 -B "$unicode/generate-$table.py" --check
done
python3 -B "$here/prepare-sqlite.py" bundled --profile current --output "$work/sqlite3"
cp "$src"/{Makefile.mingw64-cross,VERSION,sqlite3odbc.c,sqlite3odbc.h,sqlite3odbc.rc,sqlite3dialog.rcinc,cis_dialog.h,cis_strings.inc,resource.h.in,sqliteodbc.ico} "$work/"
cp "$unicode"/{cis_unicode.c,cis_icu.h,cis_cli_init.c,case_mapping_table.h,casefold_table.h,normalization_table.h} "$here/sqlite-features.rsp" "$work/"
(
    cd "$work"
    mkdir package
    grep -Fqx '#define CIS_PACKAGE_VERSION              "unversioned"' resource.h.in
    sed -i "s/^#define CIS_PACKAGE_VERSION .*/#define CIS_PACKAGE_VERSION \"$version\"/" resource.h.in
    grep -Fq 'SQLITE_SHELL_INIT_PROC();' sqlite3/shell.c
    {
        echo "CIS Windows x86 $version"
        "${prefix}gcc" --version
        cat sqlite-features.rsp
        "${prefix}gcc" -O2 -Wall -Wextra -Werror -Isqlite3 -c cis_unicode.c cis_cli_init.c
        # Use the same driver rules as x64. Link i686 integer helpers statically.
        make -f Makefile.mingw64-cross MINGW="$prefix" CC="${prefix}gcc -static-libgcc" \
            SQLITE3_A10N_O='sqlite3a10n.o cis_unicode.o' SQLITE3_FEATURE_FLAGS=@sqlite-features.rsp \
            ADD_CFLAGS='-DWITHOUT_SHELL=1 -DCIS_UNICODE=1' sqlite3odbc.dll
        cp sqlite3odbc.dll package/sqlite3odbc-cis.dll
        # Both binaries link exactly the same engine and Unicode objects.
        "${prefix}gcc" -O2 -static-libgcc @sqlite-features.rsp -DSQLITE_SHELL_INIT_PROC=cis_cli_init \
            -o package/sqlite3.exe sqlite3/shell.c sqlite3a10n.o cis_cli_init.o cis_unicode.o
        "${prefix}strip" package/sqlite3.exe
        if [[ -n ${CIS_SNAPSHOT_STAGE:-} ]]; then
            bash "$here/../tools/snapshot/link.sh" "${prefix}gcc" "$version" "$CIS_SNAPSHOT_STAGE/x86/cis-snapshot.exe"
        fi
    } 2>&1 | tee package/build.log
    if grep -Eiq '(^|[[:space:]])warning([[:space:]:]|$)' package/build.log; then
        echo 'Compiler warnings in x86 build' >&2
        exit 1
    fi
    {
        printf 'package=%s\nmode=local\ncommit=%s\ntree=%s\ntarget=windows-x86\n' "$version" "$commit" "$tree"
        printf 'sqlite_source=bundled\ncompiler_target=%s\nauthenticode=unsigned\n' "$("${prefix}gcc" -dumpmachine)"
        "${prefix}gcc" --version | sed -n '1p'
        "${prefix}objdump" --version | sed -n '1p'
        sha256sum Makefile.mingw64-cross sqlite3odbc.{c,h,rc} sqlite3dialog.rcinc cis_dialog.h cis_strings.inc resource.h.in sqliteodbc.ico \
            sqlite-features.rsp cis_*.c cis_icu.h *_table.h sqlite3a10n.o cis_unicode.o
        (cd sqlite3 && sha256sum sqlite3.c sqlite3.h sqlite3ext.h shell.c)
    } >package/build-info.txt
    cp "$src/license.terms" "$unicode/UNICODE-LICENSE.txt" package/
    cp "$src/README" package/README-upstream.txt
    cp "$here/WIN32.md" package/README.md
    cd package
    for file in sqlite3odbc-cis.dll sqlite3.exe; do
        "${prefix}objdump" -p "$file" | sed '/^PE File Base Relocations/,$d'
    done >pe-info.txt
    sha256sum sqlite3odbc-cis.dll sqlite3.exe README.md README-upstream.txt license.terms \
        UNICODE-LICENSE.txt build-info.txt build.log pe-info.txt >SHA256SUMS
)
python3 -B "$root/cis-fork/tests/test_win32_package.py" "$work/package"
mkdir -p -- "$(dirname -- "$out")"
mkdir -- "$out"
cp "$work/package/"* "$out/"
(cd "$out" && sha256sum -c SHA256SUMS)
echo "Local Windows x86 package: $out"
