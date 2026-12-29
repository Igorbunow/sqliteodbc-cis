#!/usr/bin/env bash
# Run in a private directory containing the staged driver and SQLite inputs.
# Usage: windows-core.sh PREFIX VERSION DEST current|xp [SNAPSHOT]
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
prefix=$1 version=$2 dest=$3 target=$4
cc=${prefix}gcc
flags=()
libs=()
clock=()
case "$("$cc" -dumpmachine)" in
    i686-w64-mingw32) minor=1; libs=(-static-libgcc) ;;
    x86_64-w64-mingw32) minor=2; clock=(-include sqlite-cli-clock.h) ;;
    *) echo "Expected an x86 or x64 MinGW GCC toolchain" >&2; exit 2 ;;
esac
case "$target" in
    current) ;;
    xp)
        flags=(-DCIS_WINDOWS_XP=1 "-D_WIN32_WINNT=0x050$minor" "-DWINVER=0x050$minor")
        libs=(-static-libgcc "-Wl,--no-insert-timestamp,--major-os-version,5,--minor-os-version,$minor,--major-subsystem-version,5,--minor-subsystem-version,$minor")
        # The legacy shell selects its VFS clock at this target level.
        clock=() ;;
    *) exit 2 ;;
esac
grep -Fqx '#define CIS_PACKAGE_VERSION              "unversioned"' resource.h.in
sed -i "s/^#define CIS_PACKAGE_VERSION .*/#define CIS_PACKAGE_VERSION \"$version\"/" resource.h.in
grep -Fq 'SQLITE_SHELL_INIT_PROC();' sqlite3/shell.c
"$cc" "${flags[@]}" -O2 -Wall -Wextra -Werror -Isqlite3 -c cis_unicode.c cis_cli_init.c
make -f Makefile.mingw64-cross -j"${JOBS:-2}" MINGW="$prefix" CC="$cc ${libs[*]}" \
    SQLITE3_A10N_O='sqlite3a10n.o cis_unicode.o' SQLITE3_FEATURE_FLAGS=@sqlite-features.rsp \
    ADD_CFLAGS="-DWITHOUT_SHELL=1 -DCIS_UNICODE=1 ${flags[*]}" sqlite3odbc.dll
cp sqlite3odbc.dll "$dest/sqlite3odbc-cis.dll"
"$cc" "${flags[@]}" -O2 "${clock[@]}" @sqlite-features.rsp -DSQLITE_SHELL_INIT_PROC=cis_cli_init \
    -c sqlite3/shell.c -o shell.o
"$cc" "${libs[@]}" -o "$dest/sqlite3.exe" shell.o sqlite3a10n.o cis_cli_init.o cis_unicode.o
"${prefix}strip" "$dest/sqlite3.exe"
if [[ -n ${5:-} ]]; then
    extra=()
    if [[ $target == xp ]]; then extra=("${flags[@]}" "${libs[@]}"); fi
    bash "$here/../tools/snapshot/link.sh" "$cc" "$version" "$5" "${extra[@]}"
fi
