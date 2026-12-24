#!/usr/bin/env bash
# Local Debian amd64 or arm64 package. Never install a driver or touch host DSNs.
set -euo pipefail
export LC_ALL=C
umask 022
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
src="$root/sqliteodbc-0.99991"
unicode="$root/cis-fork/unicode"
version=${CIS_BUILD_VERSION:-$(cat "$root/cis-fork/VERSION")}
upstream=$(cat "$src/VERSION")
[[ $# -ge 1 && $# -le 2 && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]] ||
    { echo "Usage: $0 amd64|arm64 [new-output-directory]" >&2; exit 1; }
arch=$1
case "$arch" in
    amd64) triple=x86_64-linux-gnu ;;
    arm64) triple=aarch64-linux-gnu ;;
    *) echo "Unsupported Linux architecture: $arch" >&2; exit 1 ;;
esac
cc=gcc
includes=()
libraries=()
runner=()
# The optional tree holds extracted target unixODBC packages. Debian's
# cross compiler and QEMU use their matching libc under /usr/<triple>.
if [[ -n ${CIS_ARM64_ROOT:-} ]]; then
    [[ $arch == arm64 ]] || { echo 'CIS_ARM64_ROOT requires arm64' >&2; exit 1; }
    target=$(realpath -e -- "$CIS_ARM64_ROOT")/usr
    lib="$target/lib/$triple"
    [[ -f $target/include/sql.h && -f $target/include/$triple/unixodbc.h &&
       -f $lib/libodbcinst.so && -f $lib/libodbc.so.2 && -f $lib/libltdl.so.7 ]] ||
        { echo 'Missing arm64 unixODBC headers or libraries' >&2; exit 1; }
    cc=$triple-gcc
    includes=("-I$target/include/$triple" "-I$target/include")
    libraries=("-L$lib" "-Wl,-rpath-link,$lib")
    runner=(qemu-aarch64 -L "/usr/$triple" -E "LD_LIBRARY_PATH=$lib")
fi
[[ $upstream == 0.99991 && $("$cc" -dumpmachine) == "$triple" ]] ||
    { echo "Expected upstream 0.99991 and $triple GCC" >&2; exit 1; }
out=${2:-"$root/dist/cis-linux-$arch-$version"}
[[ ! -e $out && ! -L $out ]] || { echo "Output already exists: $out" >&2; exit 1; }
out=$(realpath -m -- "$out")
commit=$(git -C "$root" rev-parse --verify HEAD)
changes=$(git -C "$root" status --porcelain -- cis-fork/VERSION cis-fork/packaging cis-fork/tools/unixodbc cis-fork/unicode \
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
    bash "$here/build-manager.sh" package
    install -m 755 "$here/cis-odbc" package/
    readelf -h package/libodbc.so.2 | grep -F "Machine:"
    # Reuse the exact same SQLite and Unicode objects across both binaries.
    flags=(-std=gnu11 -O2 -fPIC -Isqlite3 -Werror)
    "$cc" "${flags[@]}" -Wall -Wextra -c cis_unicode.c cis_cli_init.c
    "$cc" "${flags[@]}" -Wall "${includes[@]}" @linux-odbc.rsp -DDRIVER_VER_INFO="\"$upstream\"" -c sqlite3odbc.c
    grep -Fq 'SQLITE_SHELL_INIT_PROC();' sqlite3/shell.c
    "$cc" "${flags[@]}" @sqlite-features.rsp -DSQLITE_SHELL_INIT_PROC=cis_cli_init -c sqlite3/shell.c
    "$cc" "${flags[@]}" @sqlite-features.rsp -c sqlite3/sqlite3.c
    # Keep the embedded SQLite private even when the client has loaded another copy.
    echo '{ global: SQL*; local: *; };' >driver.map
    "$cc" -shared -Wl,-Bsymbolic,--no-undefined,--version-script=driver.map -Wl,-soname,"$driver" \
        -o "package/$driver" sqlite3odbc.o sqlite3.o cis_unicode.o "${libraries[@]}" -lodbcinst -ldl -lm -pthread
    "$cc" -o package/sqlite3 shell.o sqlite3.o cis_cli_init.o cis_unicode.o -ldl -lm -pthread
    cp "$src/license.terms" "$unicode/UNICODE-LICENSE.txt" package/
    cp "$here/LINUX.md" package/README.md
    cp "$here/deploy-linux.py" package/
    printf '[CISExample]\nDriver=/absolute/path/%s\nDatabase=/absolute/path/example.db\nNoCreat=1\nReadOnly=1\n' \
        "$driver" >package/odbc.ini.example
    sqlite_version=$("${runner[@]}" package/sqlite3 -batch -bail -init /dev/null :memory: 'SELECT sqlite_version()')
    {
        printf 'package=%s\nmode=local\ncommit=%s\ntree=%s\ntarget=linux-%s\n' "$version" "$commit" "$tree" "$arch"
        printf 'sqlite_source=bundled\nsqlite_version=%s\n' "$sqlite_version"
        printf 'driver_ver=%s\n' "$upstream"
        "$cc" --version | sed -n '1p'
        if [[ -n ${CIS_ARM64_ROOT:-} ]]; then
            echo 'build=cross'
            dpkg-query -W gcc-aarch64-linux-gnu binutils-aarch64-linux-gnu libc6-arm64-cross
            (cd "$target" && sha256sum "include/$triple/unixodbc.h" include/{sql,sqlext,sqltypes,sqlucode,odbcinst}.h \
                "lib/$triple"/{libodbcinst.so.2,libodbc.so.2,libltdl.so.7})
        else
            dpkg-query -W gcc binutils "libc6:$arch" "unixodbc-dev:$arch" "libodbcinst2:$arch"
        fi
        echo 'manager=unixODBC-2.3.12-cis1'
        (cd "$root/cis-fork/tools/unixodbc" && sha256sum unixODBC-2.3.12-ansi-message.patch)
        sha256sum linux-odbc.rsp sqlite-features.rsp sqlite3/sqlite3.c sqlite3/shell.c \
            sqlite3odbc.c sqlite3odbc.h cis_unicode.c cis_cli_init.c *_table.h
        for file in "$driver" sqlite3; do
            echo "Dependencies of $file"
            readelf -d "package/$file" | awk '/NEEDED/ {print $NF}'
        done
    } >package/build-info.txt
    cd package
    sha256sum "$driver" sqlite3 license.terms UNICODE-LICENSE.txt README.md odbc.ini.example build-info.txt \
        deploy-linux.py cis-odbc libodbc.so.2 unixODBC-LICENSE.txt unixODBC-source.tar.gz >SHA256SUMS
)
mkdir -p -- "$(dirname -- "$out")"
mkdir -- "$out"
cp "$work/package/"* "$out/"
(cd "$out" && sha256sum -c SHA256SUMS)
echo "Local Linux $arch build: $out"
