#!/usr/bin/env bash
# Local Debian or Alpine package. Never install a driver or touch host DSNs.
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
    { echo "Usage: $0 amd64|i386|arm64|armhf|riscv64 (optional -musl suffix) [new-output-directory]" >&2; exit 1; }
platform=$1
arch=${platform%-musl}
libc=glibc
if [[ $platform == *-musl ]]; then libc=musl; fi
case "$arch" in
    amd64) triple=x86_64-linux-gnu; cpu=x86_64 ;;
    i386) triple=i386-linux-gnu; cpu=x86 ;;
    arm64) triple=aarch64-linux-gnu; cpu=aarch64; emulator=aarch64; loader=aarch64 ;;
    armhf) triple=arm-linux-gnueabihf; cpu=armv7; emulator=arm; loader=armhf ;;
    riscv64) triple=riscv64-linux-gnu; cpu=riscv64; emulator=riscv64; loader=riscv64 ;;
    *) echo "Unsupported Linux architecture: $arch" >&2; exit 1 ;;
esac
# Retain the original ARM64 and i386 invocation forms. One root per build.
dep_root=${CIS_LINUX_ROOT:-}
for legacy in CIS_ARM64_ROOT CIS_ARM64_MUSL_ROOT CIS_I386_ROOT; do
    [[ -n ${!legacy:-} ]] || continue
    [[ -z $dep_root ]] || { echo 'Select only one target root' >&2; exit 1; }
    case "$legacy:$platform" in
        CIS_ARM64_ROOT:arm64|CIS_ARM64_MUSL_ROOT:arm64-musl|CIS_I386_ROOT:i386) dep_root=${!legacy} ;;
        *) echo "$legacy does not match $platform" >&2; exit 1 ;;
    esac
done

cc=gcc
abi=()
includes=()
libraries=()
runner=()
host=
if [[ -n $dep_root ]]; then
    dep_root=$(realpath -e -- "$dep_root")
    [[ $dep_root =~ ^/[a-zA-Z0-9_/.-]+$ ]] || { echo 'Use a simple target root path' >&2; exit 1; }
    case "$platform" in
        i386) cc=${CIS_I386_CC:-gcc}; abi=(-m32) ;;
        arm64|armhf|riscv64|arm64-musl|armhf-musl|riscv64-musl)
            cc=$triple-gcc
            host=$triple
            ;;
        *) echo "Use a native build for $platform" >&2; exit 1 ;;
    esac
    if [[ $libc == musl ]]; then
        host=${triple/-gnu/-musl}
        target=$dep_root
        for f in "lib/ld-musl-$loader.so.1" "lib/libc.musl-$cpu.so.1" \
                 usr/include/{unixodbc.h,sql.h,ltdl.h} usr/lib/{libodbcinst.so,libodbc.so.2,libltdl.so,Scrt1.o}; do
            [[ -f $target/$f ]] || { echo "Missing $platform dependency: $f" >&2; exit 1; }
        done
        [[ $("$cc" -dumpmachine) == "$triple" && -f /usr/lib/x86_64-linux-musl/musl-gcc.specs ]] ||
            { echo "Expected Debian amd64 with musl-dev and $triple GCC" >&2; exit 1; }
        runner=("qemu-$emulator" -L "$target")
    else
        # Debian's cross compiler and QEMU use matching libc under /usr/<triple>.
        target=$dep_root/usr
        lib="$target/lib/$triple"
        ltdl="$target"
        if [[ $arch == arm64 && -n ${CIS_ARM64_LTDL_ROOT:-} ]]; then
            ltdl=$(realpath -e -- "$CIS_ARM64_LTDL_ROOT")/usr
        fi
        for f in "$target/include/sql.h" "$target/include/$triple/unixodbc.h" "$ltdl/include/ltdl.h" \
                 "$lib"/{libodbcinst.so,libodbc.so.2,libltdl.so.7} "$ltdl/lib/$triple/libltdl.so"; do
            [[ -f $f ]] || { echo "Missing $platform dependency: $f" >&2; exit 1; }
        done
        includes=("-I$target/include/$triple" "-I$target/include")
        libraries=("-L$lib" "-Wl,-rpath-link,$lib")
        if [[ -n $host ]]; then
            runner=("qemu-$emulator" -L "/usr/$triple" -E "LD_LIBRARY_PATH=$lib")
        fi
    fi
fi
[[ $upstream == 0.99991 ]] || { echo 'Expected upstream 0.99991' >&2; exit 1; }
if [[ $libc == glibc ]]; then
    [[ $("$cc" "${abi[@]}" -print-multiarch) == "$triple" ]] ||
        { echo "Expected $triple GCC" >&2; exit 1; }
elif [[ -z $host ]]; then
    case "$arch:$("$cc" -dumpmachine)" in
        amd64:x86_64-*-linux-musl|i386:i?86-*-linux-musl|arm64:aarch64-*-linux-musl|\
        armhf:armv7-*-linux-musleabihf|riscv64:riscv64-*-linux-musl) ;;
        *) echo "Expected native Alpine GCC for $arch" >&2; exit 1 ;;
    esac
    [[ $(apk --print-arch) == "$cpu" ]] || { echo "Expected Alpine $cpu" >&2; exit 1; }
fi
# Pin the ISA and calling convention for the new targets, including the manager.
case "$arch" in
    armhf) abi=(-march=armv7-a -mfpu=vfpv3-d16 -mfloat-abi=hard) ;;
    riscv64) abi=(-march=rv64gc -mabi=lp64d) ;;
esac
out=${2:-"$root/dist/cis-linux-$platform-$version"}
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
cp "$unicode"/{cis_unicode.c,cis_icu.h,cis_cli_init.c,case_mapping_table.h,casefold_table.h,normalization_table.h} "$work/"
(
    cd "$work"
    mkdir package
    if [[ -n $host && $libc == musl ]]; then
        # Retarget Debian's musl-gcc search paths, startup files and interpreter.
        sed -e "s|/usr/include/x86_64-linux-musl|$target/usr/include|g" \
            -e "s|/usr/lib/x86_64-linux-musl|$target/usr/lib|g" \
            -e "s|ld-musl-x86_64|ld-musl-$loader|g" \
            /usr/lib/x86_64-linux-musl/musl-gcc.specs >musl.specs
        # Libtool repeats compiler flags when linking convenience archives.
        # GCC specs rename built-in sections and must be loaded exactly once.
        cc="$work/$host-gcc"
        printf '%s\n' '#!/bin/sh' "exec $triple-gcc"' -specs="${0%/*}/musl.specs" "$@"' >"$cc"
        chmod 755 "$cc"
        libraries=("-Wl,-rpath-link,$target/lib" "-Wl,-rpath-link,$target/usr/lib")
        CC="$cc ${abi[*]}" LDFLAGS="${libraries[*]}" bash "$here/build-manager.sh" package "$host"
    elif [[ -n $dep_root ]]; then
        CC="$cc ${abi[*]}" CPPFLAGS="-I$ltdl/include" LDFLAGS="-L$ltdl/lib/$triple" \
            bash "$here/build-manager.sh" package "$host"
    else
        CC="$cc ${abi[*]}" bash "$here/build-manager.sh" package
    fi
    install -m 755 "$here/cis-odbc" package/
    # Reuse the exact same SQLite and Unicode objects across both binaries.
    flags=("${abi[@]}" -std=gnu11 -D_FILE_OFFSET_BITS=64 -O2 -fPIC -Isqlite3 -Werror)
    "$cc" "${flags[@]}" -Wall -Wextra -c cis_unicode.c cis_cli_init.c
    python3 -B "$here/driver-version.py" "$version" "$commit" > cis-version.h
    "$cc" "${flags[@]}" -Wall "${includes[@]}" -include cis-version.h @linux-odbc.rsp -DDRIVER_VER_INFO="\"$upstream\"" -c sqlite3odbc.c
    grep -Fq 'SQLITE_SHELL_INIT_PROC();' sqlite3/shell.c
    "$cc" "${flags[@]}" @sqlite-features.rsp -DSQLITE_SHELL_INIT_PROC=cis_cli_init -c sqlite3/shell.c
    "$cc" "${flags[@]}" @sqlite-features.rsp -c sqlite3/sqlite3.c
    # Keep the embedded SQLite private even when the client has loaded another copy.
    echo '{ global: SQL*; local: *; };' >driver.map
    "$cc" "${abi[@]}" -shared -Wl,-Bsymbolic,--no-undefined,--version-script=driver.map -Wl,-soname,"$driver" \
        -o "package/$driver" sqlite3odbc.o sqlite3.o cis_unicode.o "${libraries[@]}" -lodbcinst -ldl -lm -pthread
    "$cc" "${abi[@]}" -o package/sqlite3 shell.o sqlite3.o cis_cli_init.o cis_unicode.o -ldl -lm -pthread
    bash "$here/../tools/snapshot/link.sh" "$cc" "$version" package/cis-snapshot "${abi[@]}"
    # Reject a foreign manager or a compiler silently targeting a different ABI.
    for file in "$driver" sqlite3 cis-snapshot libodbc.so.2; do
        header=$(readelf -h "package/$file")
        case "$arch:$header" in
            amd64:*ELF64*"Advanced Micro Devices X86-64"*|i386:*ELF32*"Intel 80386"*|arm64:*ELF64*AArch64*) ;;
            armhf:*ELF32*ARM*"Version5 EABI, hard-float ABI"*|riscv64:*ELF64*RISC-V*"double-float ABI"*) ;;
            *) echo "Unexpected ELF target for $file" >&2; exit 1 ;;
        esac
        needed=libc.so.6
        if [[ $libc == musl ]]; then needed=libc.musl-$cpu.so.1; fi
        readelf -d "package/$file" | grep -F "[$needed]" >/dev/null ||
            { echo "Expected $needed in $file" >&2; exit 1; }
    done
    cp "$src/license.terms" "$unicode/UNICODE-LICENSE.txt" package/
    python3 -B "$here/render_docs.py" linux "$commit" >package/README.md
    cp "$here/deploy-linux.py" package/
    printf '[CISExample]\nDriver=/absolute/path/%s\nDatabase=/absolute/path/example.db\nNoCreat=1\nReadOnly=1\n' \
        "$driver" >package/odbc.ini.example
    sqlite_version=$("${runner[@]}" package/sqlite3 -batch -bail -init /dev/null :memory: 'SELECT sqlite_version()')
    {
        printf 'package=%s\nmode=local\ncommit=%s\ntree=%s\ntarget=linux-%s\n' "$version" "$commit" "$tree" "$platform"
        printf 'libc=%s\n' "$libc"
        if (( ${#abi[@]} )); then printf 'abi_flags=%s\n' "${abi[*]}"; fi
        printf 'sqlite_source=bundled\nsqlite_version=%s\n' "$sqlite_version"
        # Keep driver_ver for existing deploy-linux.py readers.
        printf 'driver_ver=%s\n' "$upstream"
        awk '/^#define CIS_ODBC_VERSION / {gsub(/"/, "", $3); print "sql_driver_ver=" $3}' cis-version.h
        "$cc" --version | sed -n '1p'
        if [[ -n $host && $libc == musl ]]; then
            echo 'build=cross'
            dpkg-query -W "gcc-$triple" "binutils-$triple" musl-dev
            sha256sum /usr/lib/x86_64-linux-musl/musl-gcc.specs
            (cd "$target" && sha256sum "lib/ld-musl-$loader.so.1" usr/include/{unixodbc,sql,sqlext,sqltypes,sqlucode,odbcinst}.h \
                usr/lib/{libodbcinst.so.2,libodbc.so.2,libltdl.so.7})
        elif [[ $libc == musl ]]; then
            apk list --installed gcc binutils musl musl-dev unixodbc unixodbc-dev libtool
        elif [[ -n $dep_root ]]; then
            if [[ -n $host ]]; then
                echo 'build=cross'
                dpkg-query -W "gcc-$triple" "binutils-$triple" "libc6-$arch-cross"
            else
                echo 'build=multilib'
                dpkg-query -W binutils
                dpkg-query -W libc6-dev:i386 2>/dev/null || dpkg-query -W libc6-dev-i386
            fi
            (cd "$target" && sha256sum "include/$triple/unixodbc.h" include/{sql,sqlext,sqltypes,sqlucode,odbcinst}.h \
                "lib/$triple"/{libodbcinst.so.2,libodbc.so.2,libltdl.so.7})
        else
            dpkg-query -W gcc binutils "libc6:$arch" "unixodbc-dev:$arch" "libodbcinst2:$arch"
        fi
        echo 'manager=unixODBC-2.3.12-cis7'
        (cd "$root/cis-fork/tools/unixodbc" && sha256sum unixODBC-2.3.12-{ansi-message,utf8,connections,runtime,identifiers,diag-integers}.patch)
        (cd "$here/../tools/snapshot" && sha256sum link.sh snapshot.c storage.c storage.h)
        sha256sum linux-odbc.rsp sqlite-features.rsp sqlite3/sqlite3.c sqlite3/shell.c \
            sqlite3odbc.c sqlite3odbc.h cis_unicode.c cis_icu.h cis_cli_init.c *_table.h
        for file in "$driver" sqlite3 cis-snapshot libodbc.so.2; do
            echo "Dependencies of $file"
            readelf -d "package/$file" | awk '/NEEDED/ {print $NF}'
        done
    } >package/build-info.txt
    cd package
    sha256sum "$driver" sqlite3 cis-snapshot license.terms UNICODE-LICENSE.txt README.md odbc.ini.example build-info.txt \
        deploy-linux.py cis-odbc libodbc.so.2 unixODBC-LICENSE.txt unixODBC-source.tar.gz >SHA256SUMS
)
mkdir -p -- "$(dirname -- "$out")"
mkdir -- "$out"
cp "$work/package/"* "$out/"
(cd "$out" && sha256sum -c SHA256SUMS)
echo "Local Linux $platform build: $out"
