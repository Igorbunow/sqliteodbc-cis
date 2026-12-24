#!/usr/bin/env bash
# Build a private unixODBC manager in a fresh staging directory.
set -euo pipefail
kit=$(realpath "$(dirname "$0")/../tools/unixodbc")
output=$(realpath "$1")
mkdir manager
cd manager
mkdir sources
cp "$kit"/{sources.sha256,unixODBC-2.3.12-ansi-message.patch,build-private.sh,both.c,client.c} sources/
while read -r hash name; do
    if [[ -n ${CIS_UNIXODBC_SOURCES:-} ]]; then
        cp "$CIS_UNIXODBC_SOURCES/$name" sources/
    else
        curl -fsS --retry 3 "https://deb.debian.org/debian/pool/main/u/unixodbc/$name" -o "sources/$name"
    fi
done <sources/sources.sha256
(cd sources && sha256sum -c sources.sha256)
tar czf "$output/unixODBC-source.tar.gz" sources
mkdir build
cd build
tar xf ../sources/unixodbc_2.3.12.orig.tar.gz --strip-components=1
tar xf ../sources/unixodbc_2.3.12-2+deb13u1.debian.tar.xz
while read -r name; do
    patch --batch --fuzz=0 -p1 -i "debian/patches/$name"
done <debian/patches/series
patch --batch --fuzz=0 -p1 <../sources/unixODBC-2.3.12-ansi-message.patch
args=()
if [[ -n ${CIS_ARM64_MUSL_ROOT:-} ]]; then
    args=(--host=aarch64-linux-musl --build="$(gcc -dumpmachine)")
elif [[ -n ${CIS_ARM64_ROOT:-} ]]; then
    ltdl=${CIS_ARM64_LTDL_ROOT:-$CIS_ARM64_ROOT}/usr
    test -f "$ltdl/include/ltdl.h"
    test -f "$ltdl/lib/aarch64-linux-gnu/libltdl.so"
    export CPPFLAGS="-I$ltdl/include" LDFLAGS="-L$ltdl/lib/aarch64-linux-gnu"
    args=(--host=aarch64-linux-gnu --build="$(gcc -dumpmachine)")
fi
autoreconf -fi
./configure "${args[@]}" --prefix=/usr --sysconfdir=/etc --disable-static \
    --enable-fastvalidate --enable-cursor-ver --with-pth=no --with-included-ltdl=no
for part in include lst log extras ini odbcinst DriverManager; do
    make -j"${JOBS:-2}" -C "$part"
done
cp -L DriverManager/.libs/libodbc.so.2 "$output/"
cp LICENSE "$output/unixODBC-LICENSE.txt"
