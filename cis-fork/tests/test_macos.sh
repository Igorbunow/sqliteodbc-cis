#!/usr/bin/env bash
# Inspect and run the ZIP, with no system DSN or installation.
set -euo pipefail
export LC_ALL=en_US.UTF-8
trap 'echo "Failed at line $LINENO" >&2' ERR
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
dir=$(cd "$1" && pwd)
cpu=$2
commit=$(git -C "$root" rev-parse HEAD)
version=${CIS_BUILD_VERSION:-$(cat "$root/cis-fork/VERSION")}
target=${3:-macos-universal2}
case "$target" in
    macos-x86_64) [[ $cpu == x86_64 ]]; slices=(x86_64) ;;
    macos-universal2) slices=(x86_64 arm64) ;;
    *) exit 2 ;;
esac
name="sqliteodbc-cis-$target-experimental-$version"
[[ $(uname -s) == Darwin && $(uname -m) == "$cpu" ]]
[[ $(sysctl -in sysctl.proc_translated) != 1 ]]
prefix=$(brew --prefix unixodbc)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$dir"
shasum -a 256 -c SHA256SUMS
unzip -q "$name.zip" -d "$work"
cd "$work/$name"
grep -Fxq "commit=$commit" build-info.txt
grep -Fxq "package=$version" build-info.txt
grep -Fxq "target=$target" build-info.txt
shasum -a 256 -c SHA256SUMS
driver=sqlite3odbc-cis.dylib
for file in "$driver" sqlite3; do
    codesign --verify --strict --all-architectures "$file"
    lipo "$file" -verify_arch "${slices[@]}"
    [[ $(lipo -archs "$file" | wc -w) -eq ${#slices[@]} ]]
    for slice in "${slices[@]}"; do
        min=$(otool -arch "$slice" -l "$file" | awk '$1=="minos" {print $2}')
        [[ $min == 14.0 || $min == 14.0.0 ]]
        libs=$(otool -arch "$slice" -L "$file")
        echo "$libs"
        if grep -Eq 'libsqlite3|libiodbc|/Cellar/|/Users/' <<< "$libs"; then exit 1; fi
        if [[ $file == "$driver" ]]; then
            opt=/usr/local
            if [[ $slice == arm64 ]]; then opt=/opt/homebrew; fi
            grep -Fq "$opt/opt/unixodbc/lib/libodbcinst.2.dylib " <<< "$libs"
        fi
    done
done
clang -std=c11 -Wall -Wextra -Werror -I"$prefix/include" "$here/macos_odbc.c" \
    "$prefix/lib/libodbc.dylib" -o "$work/probe"
export HOME="$work" ODBCSYSINI="$work" ODBCINSTINI=odbcinst.ini ODBCINI="$work/odbc.ini"
printf '[CISMacDriver]\nDriver=%s\n' "$PWD/$driver" >"$work/odbcinst.ini"
printf '[CISMacTest]\nDriver=CISMacDriver\nDatabase=%s\nNoCreat=1\nBigInt=1\n' \
    "$work/sample.db" >"$ODBCINI"
./sqlite3 -batch -bail -init /dev/null "$work/sample.db" \
    'CREATE TABLE sample(id BIGINT, label VARCHAR(32));'
"$work/probe"
printf "SELECT 'CIS' AS label FROM sample WHERE id = 9007199254740993;\n" | "$prefix/bin/isql" -b -v CISMacTest >"$work/isql.log"
cat "$work/isql.log"
grep -Fq CIS "$work/isql.log"
actual=$(./sqlite3 -readonly -batch -bail -init /dev/null "$work/sample.db" \
    "SELECT id, hex(label), cis_nfkc_u16_0(char(65313)), sqlite_version() FROM sample; PRAGMA integrity_check;")
engine=$(sed -n 's/^sqlite_version=//p' build-info.txt)
echo "$actual"
[[ $actual == "9007199254740993|E69DB1E4BAACF09F9A80|A|$engine"$'\nok' ]]
echo "PASS native $cpu on macOS $(sw_vers -productVersion), elapsed ${SECONDS}s"
(( SECONDS < 60 ))
