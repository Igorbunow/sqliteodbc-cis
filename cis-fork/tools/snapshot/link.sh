#!/usr/bin/env bash
# Link the snapshots tool to the exact SQLite and Unicode objects used by the CLI.
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
cc=$1
version=$2
output=$3
shift 3
flags=(-std=gnu11 -O2 -Wall -Wextra -Werror -D_FILE_OFFSET_BITS=64 -I. -Isqlite3)
case "$output" in
    *.exe) sqlite=sqlite3a10n.o; libs=(-municode -static-libgcc -Wl,--no-insert-timestamp -s)
           flags+=(-DUNICODE -D_UNICODE)
           case " $* " in
               *" -D_WIN32_WINNT="*) ;;
               *) flags+=(-D_WIN32_WINNT=0x0601) ;;
           esac ;;
    *)     sqlite=sqlite3.o; libs=(-ldl -lm -pthread) ;;
esac
# Only the public-domain SHA3 implementation, without the shell or SQL bindings.
sed -n '/^#ifndef SHA3_BYTEORDER$/,/^\/\* End of the hashing logic/{ /^\/\* End of the hashing logic/!p; }' sqlite3/shell.c >sha3.inc
grep -q '^static unsigned char \*SHA3Final(' sha3.inc
"$cc" "$@" "${flags[@]}" -DSHA3_BYTEORDER=0 -DCIS_PACKAGE_VERSION="\"$version\"" \
    -o "$output" "$src"/{snapshot,storage}.c "$sqlite" cis_cli_init.o cis_unicode.o "${libs[@]}"
