#!/usr/bin/env bash
# Run in a private directory containing the staged driver and SQLite inputs.
# Usage: windows-core.sh PREFIX VERSION COMMIT DEST current|xp|win98|win2000 [SNAPSHOT]
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
prefix=$1 version=$2 commit=$3 dest=$4 target=$5
python3 -B "$here/driver-version.py" "$version" "$commit" > cis-version.h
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
    win98)
        [[ $prefix == i686-w64-mingw32- && -z ${6:-} ]] || exit 2
        flags=(-DWINVER=0x0410 -D_WIN32_WINNT=0x0400 -DCIS_WIN98 -DCIS_WINDOWS_XP
               -DCIS_NO_ICU -DWITHOUT_DRIVERMGR -DWITHOUT_INSTALLER
               -DSQLITE_OS_WINNT=0 -DSQLITE_OMIT_WAL -DSQLITE_MAX_MMAP_SIZE=0
               -DSQLITE_OMIT_LOAD_EXTENSION -UHAVE_SQLITE3LOADEXTENSION
               -DSQLITE_MAX_ATTACHED=0 -DSQLITE_TEMP_STORE=3 -include win98-compat.h)
        libs=(-static-libgcc -Wl,--no-insert-timestamp,--major-os-version,4,--minor-os-version,10,--major-subsystem-version,4,--minor-subsystem-version,10)
        ;;
    win2000)
        [[ $prefix == i686-w64-mingw32- ]] || exit 2
        flags=(-DWINVER=0x0500 -D_WIN32_WINNT=0x0500 -DCIS_WIN2000 -DCIS_WINDOWS_XP
               -DCIS_NO_ICU -DWITHOUT_INSTALLER)
        libs=(-static-libgcc -Wl,--no-insert-timestamp,--major-os-version,5,--minor-os-version,0,--major-subsystem-version,5,--minor-subsystem-version,0)
        clock=(-include win2000-shell.h)
        ;;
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
    ADD_CFLAGS="-DWITHOUT_SHELL=1 -DCIS_UNICODE=1 -include cis-version.h ${flags[*]}" sqlite3odbc.dll
cp sqlite3odbc.dll "$dest/sqlite3odbc-cis.dll"
if [[ $target == win98 || $target == win2000 ]]; then
    "$cc" "${flags[@]}" "${libs[@]}" -std=gnu11 -O2 -Wall -Wextra -Werror -s \
        "$here/legacy-odbc.c" -o "$dest/cischeck.exe" -ladvapi32
    # The SQLite shell and snapshot tool both require Unicode file APIs.
    if [[ $target == win98 ]]; then exit 0; fi
fi
"$cc" "${flags[@]}" -O2 "${clock[@]}" @sqlite-features.rsp -DSQLITE_SHELL_INIT_PROC=cis_cli_init \
    -c sqlite3/shell.c -o shell.o
"$cc" "${libs[@]}" -o "$dest/sqlite3.exe" shell.o sqlite3a10n.o cis_cli_init.o cis_unicode.o
"${prefix}strip" "$dest/sqlite3.exe"
if [[ -n ${6:-} ]]; then
    extra=()
    if [[ $target == xp || $target == win2000 ]]; then extra=("${flags[@]}" "${libs[@]}"); fi
    bash "$here/../tools/snapshot/link.sh" "$cc" "$version" "$6" "${extra[@]}"
fi
