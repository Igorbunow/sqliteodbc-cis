#!/usr/bin/env bash
# Local Debian amd64 test directory. Never install a driver or touch host DSNs.
set -euo pipefail
export LC_ALL=C
umask 022
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
src="$root/sqliteodbc-0.99991"
unicode="$root/cis-fork/unicode"
version=${CIS_BUILD_VERSION:-$(cat "$root/cis-fork/VERSION")}
upstream=$(cat "$src/VERSION")
[[ $# -le 1 && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]] ||
    { echo "Usage: $0 [new-output-directory] with a valid cis-fork/VERSION" >&2; exit 1; }
[[ $upstream == 0.99991 && $(gcc -dumpmachine) == x86_64-linux-gnu ]] ||
    { echo 'Expected upstream 0.99991 and native x86_64-linux-gnu GCC' >&2; exit 1; }
out=${1:-"$root/dist/cis-linux-amd64-$version"}
[[ ! -e $out && ! -L $out ]] || { echo "Output already exists: $out" >&2; exit 1; }
out=$(realpath -m -- "$out")
commit=$(git -C "$root" rev-parse --verify HEAD)
changes=$(git -C "$root" status --porcelain -- cis-fork/VERSION cis-fork/packaging cis-fork/unicode \
    sqliteodbc-0.99991 third_party/sqlite)
tree=clean
[[ -z $changes ]] || tree=modified
driver=sqlite3odbc-cis-$version.so
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for table in casefold case-mapping normalization; do
    python3 "$unicode/generate-$table.py" --check
done
python3 "$here/prepare-sqlite.py" bundled --output "$work/sqlite3"
cp "$src"/sqlite3odbc.{c,h} "$here"/{sqlite-features,linux-odbc}.rsp "$work/"
cp "$unicode"/{cis_unicode.c,cis_cli_init.c,case_mapping_table.h,casefold_table.h,normalization_table.h} "$work/"
(
    cd "$work"
    mkdir package
    # Reuse the exact same SQLite and Unicode objects across both binaries.
    flags=(-std=gnu11 -O2 -fPIC -Isqlite3 -Werror)
    gcc "${flags[@]}" -Wall -Wextra -c cis_unicode.c cis_cli_init.c
    gcc "${flags[@]}" -Wall @linux-odbc.rsp -DDRIVER_VER_INFO="\"$upstream\"" -c sqlite3odbc.c
    grep -Fq 'SQLITE_SHELL_INIT_PROC();' sqlite3/shell.c
    gcc "${flags[@]}" @sqlite-features.rsp -DSQLITE_SHELL_INIT_PROC=cis_cli_init -c sqlite3/shell.c
    gcc "${flags[@]}" @sqlite-features.rsp -c sqlite3/sqlite3.c
    # Keep the embedded SQLite private even when the client has loaded another copy.
    echo '{ global: SQL*; local: *; };' >driver.map
    gcc -shared -Wl,-Bsymbolic,--no-undefined,--version-script=driver.map -Wl,-soname,"$driver" \
        -o "package/$driver" sqlite3odbc.o sqlite3.o cis_unicode.o -lodbcinst -ldl -lm -pthread
    gcc -o package/sqlite3 shell.o sqlite3.o cis_cli_init.o cis_unicode.o -ldl -lm -pthread
    cp "$src/license.terms" "$unicode/UNICODE-LICENSE.txt" package/
    cp "$here/LINUX.md" package/README.md
    cp "$here/deploy-linux.py" package/
    printf '[CISExample]\nDriver=/absolute/path/%s\nDatabase=/absolute/path/example.db\nNoCreat=1\nReadOnly=1\n' \
        "$driver" >package/odbc.ini.example
    sqlite_version=$(package/sqlite3 -batch -bail -init /dev/null :memory: 'SELECT sqlite_version()')
    {
        printf 'package=%s\nmode=local\ncommit=%s\ntree=%s\ntarget=linux-amd64\n' "$version" "$commit" "$tree"
        printf 'sqlite_source=bundled\nsqlite_version=%s\n' "$sqlite_version"
        printf 'driver_ver=%s\n' "$upstream"
        gcc --version | sed -n '1p'
        dpkg-query -W gcc binutils libc6:amd64 unixodbc-dev:amd64 libodbcinst2:amd64
        sha256sum linux-odbc.rsp sqlite-features.rsp sqlite3/sqlite3.c sqlite3/shell.c \
            sqlite3odbc.c sqlite3odbc.h cis_unicode.c cis_cli_init.c *_table.h
        for file in "$driver" sqlite3; do
            echo "Dependencies of $file"
            readelf -d "package/$file" | awk '/NEEDED/ {print $NF}'
        done
    } >package/build-info.txt
    cd package
    sha256sum "$driver" sqlite3 license.terms UNICODE-LICENSE.txt README.md odbc.ini.example build-info.txt \
        deploy-linux.py >SHA256SUMS
)
mkdir -p -- "$(dirname -- "$out")"
mkdir -- "$out"
cp "$work/package/"* "$out/"
(cd "$out" && sha256sum -c SHA256SUMS)
echo "Local Linux amd64 build: $out"
