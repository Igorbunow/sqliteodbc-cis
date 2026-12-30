#!/usr/bin/env bash
# macOS build and Universal 2 assembly. Works with the system Bash 3.2.
set -euo pipefail
export LC_ALL=C MACOSX_DEPLOYMENT_TARGET=14.0
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
cd "$root"
src=$root/sqliteodbc-0.99991
unicode=$root/cis-fork/unicode
driver=sqlite3odbc-cis.dylib
arch=$(uname -m)
version=${CIS_BUILD_VERSION:-$(cat cis-fork/VERSION)}
commit=$(git rev-parse --verify HEAD)
[[ $(uname -s) == Darwin && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]]
[[ -z $(git status --porcelain -- cis-fork sqliteodbc-0.99991 third_party/sqlite) ]] || {
    echo 'Build from a clean source tree' >&2; exit 1;
}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Keep the driver linked to the stable Homebrew opt path for its own CPU.
build_slice() {
    local out=$1 prefix lib dep sdk_prefix bottle
    case "$arch" in
        arm64) prefix=/opt/homebrew/opt/unixodbc ;;
        x86_64) prefix=/usr/local/opt/unixodbc ;;
        *) exit 1 ;;
    esac
    lib=$prefix/lib/libodbcinst.2.dylib
    sdk_prefix=$prefix
    if [[ $arch != "$(uname -m)" ]]; then
        [[ $(uname -m) == x86_64 && $arch == arm64 ]]
        # Fetch a verified ARM bottle without installing it on the Intel host.
        brew fetch --bottle-tag=arm64_sonoma unixodbc
        bottle=$(brew --cache --bottle-tag=arm64_sonoma unixodbc)
        sdk_prefix=$work/arm-sdk
        mkdir "$sdk_prefix"
        tar -xf "$bottle" -C "$sdk_prefix" --strip-components 2
    else
        [[ $(brew --prefix unixodbc) == "$prefix" ]]
    fi
    [[ -f $sdk_prefix/include/sql.h ]]
    lipo "$sdk_prefix/lib/libodbcinst.2.dylib" -verify_arch "$arch"
    mkdir "$out"
    for table in casefold case-mapping normalization; do
        python3 -B "$unicode/generate-$table.py" --check
    done
    python3 -B "$here/prepare-sqlite.py" bundled --output "$work/sqlite3"
    cd "$work"
    local flags=(-std=gnu11 -O2 -arch "$arch" -mmacosx-version-min=14.0 -Isqlite3)
    clang "${flags[@]}" -Wall -Wextra -c "$unicode/cis_unicode.c" "$unicode/cis_cli_init.c"
    # linux-odbc.rsp contains the shared unixODBC ABI and SQLite defines.
    python3 -B "$here/driver-version.py" "$version" "$commit" > cis-version.h
    clang "${flags[@]}" -I"$sdk_prefix/include" -include cis-version.h @"$here/linux-odbc.rsp" \
        -DDRIVER_VER_INFO="\"$(cat "$src/VERSION")\"" -c "$src/sqlite3odbc.c"
    grep -Fq 'SQLITE_SHELL_INIT_PROC();' sqlite3/shell.c
    clang "${flags[@]}" @"$here/sqlite-features.rsp" -DSQLITE_SHELL_INIT_PROC=cis_cli_init -c sqlite3/shell.c
    clang "${flags[@]}" @"$here/sqlite-features.rsp" -c sqlite3/sqlite3.c
    # A _SQL* wildcard also re-exports SQLGetPrivateProfileString from libodbcinst.
    (cd "$root/cis-fork/tests" && python3 -B -c '
from test_odbc_inventory import UNIX_EXPORTS
for name in sorted(UNIX_EXPORTS):
    print("_" + name)
') >driver.exports
    clang -arch "$arch" -dynamiclib -Wl,-install_name,"@rpath/$driver" -Wl,-headerpad_max_install_names \
        -Wl,-exported_symbols_list,driver.exports sqlite3odbc.o sqlite3.o cis_unicode.o "$sdk_prefix/lib/libodbcinst.2.dylib" -o "$out/$driver"
    clang -arch "$arch" shell.o sqlite3.o cis_cli_init.o cis_unicode.o -o "$out/sqlite3"
    dep=$(otool -L "$out/$driver" | awk '$1 ~ /\/libodbcinst\.2\.dylib$/ {print $1}')
    [[ -n $dep ]]
    if [[ $dep != "$lib" ]]; then
        install_name_tool -change "$dep" "$lib" "$out/$driver"
    fi
    nm -gUj "$out/$driver" | sort >actual.exports
    diff -u driver.exports actual.exports
    echo "PASS $(wc -l <driver.exports) unixODBC exports on $arch"
    {
        printf 'commit=%s\npackage=%s\narch=%s\n' "$commit" "$version" "$arch"
        printf 'macos=%s\nsdk=%s\n' "$(sw_vers -productVersion)" "$(xcrun --show-sdk-version)"
        clang --version
        printf 'build_host=%s\n' "$(uname -m)"
        if [[ -n ${bottle:-} ]]; then
            printf 'arm64_sonoma_bottle=%s\n' "$(basename "$bottle")"
            shasum -a 256 "$bottle" | awk '{print "bottle_sha256=" $1}'
        else
            brew list --versions unixodbc
        fi
    } >"$out/slice.txt"
}

assemble() {
    local intel=$1 arm=$2 dest=$3 cpu file dir
    local target=macos-x86_64
    local cpus=(x86_64)
    if [[ -n $arm ]]; then
        target=macos-universal2
        cpus+=(arm64)
    fi
    local name="sqliteodbc-cis-$target-experimental-$version"
    local pkg="$work/$name"
    mkdir "$dest" "$pkg"
    cp "$src/license.terms" "$unicode/UNICODE-LICENSE.txt" "$pkg/"
    cp "$here/MACOS.md" "$pkg/README.md"
    {
        printf 'package=%s\nmode=experimental\ntree=clean\ncommit=%s\ntarget=%s\n' "$version" "$commit" "$target"
        printf 'minimum=%s\nsqlite_source=bundled\n' "$MACOSX_DEPLOYMENT_TARGET"
        awk '$2 == "SQLITE_VERSION" {gsub(/"/,"",$3); print "sqlite_version=" $3}' third_party/sqlite/sqlite3.h
        for cpu in "${cpus[@]}"; do
            dir=$intel
            if [[ $cpu == arm64 ]]; then dir=$arm; fi
            grep -Fxq "commit=$commit" "$dir/slice.txt"
            grep -Fxq "package=$version" "$dir/slice.txt"
            grep -Fxq "arch=$cpu" "$dir/slice.txt"
            printf '\n[%s]\n' "$cpu"
            tail -n +4 "$dir/slice.txt"
            for file in "$driver" sqlite3; do
                [[ $(lipo -archs "$dir/$file") == "$cpu" ]]
            done
        done
    } >"$pkg/build-info.txt"
    cd "$pkg"
    for file in "$driver" sqlite3; do
        if [[ -n $arm ]]; then
            lipo -create "$intel/$file" "$arm/$file" -output "$file"
        else
            cp "$intel/$file" "$file"
        fi
        chmod 755 "$file"
        codesign --force --sign - --timestamp=none "$file"
        codesign --verify --strict --all-architectures "$file"
    done
    shasum -a 256 "$driver" sqlite3 README.md build-info.txt license.terms UNICODE-LICENSE.txt >SHA256SUMS
    cd "$work"
    zip -q -X "$dest/$name.zip" "$name"/*
    cd "$dest"
    shasum -a 256 "$name.zip" | tee SHA256SUMS
}

case "$1" in
    build) build_slice "$root/$2" ;;
    build-arm64) arch=arm64 build_slice "$root/$2" ;;
    intel) assemble "$root/$2" '' "$root/$3" ;;
    combine) assemble "$root/$2" "$root/$3" "$root/$4" ;;
    *) echo "Use build OUT, build-arm64 OUT, intel INTEL OUT or combine INTEL ARM OUT with repository-relative paths" >&2; exit 2 ;;
esac
