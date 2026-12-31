#!/usr/bin/env bash
# Build a private unixODBC manager in a fresh staging directory.
set -euo pipefail
kit=$(realpath "$(dirname "$0")/../tools/unixodbc")
output=$(realpath "$1")
mkdir manager
cd manager
mkdir sources
cp "$kit"/{sources.sha256,build-private.sh,check-file-dsn.py,both.c,client.c} sources/
cp "$kit"/unixODBC-2.3.12-{ansi-message,utf8,connections,runtime,identifiers,diag-integers}.patch sources/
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
patch --batch --fuzz=0 -p1 <../sources/unixODBC-2.3.12-utf8.patch
# The connection and runtime patches normalize upstream whitespace.
patch --batch -l --fuzz=0 -p1 <../sources/unixODBC-2.3.12-connections.patch
patch --batch -l --fuzz=0 -p1 <../sources/unixODBC-2.3.12-runtime.patch
patch --batch -l --fuzz=0 -p1 <../sources/unixODBC-2.3.12-identifiers.patch
patch --batch -l --fuzz=0 -p1 <../sources/unixODBC-2.3.12-diag-integers.patch
args=()
if [[ -n ${2:-} ]]; then
    args=(--host="$2" --build="$(gcc -dumpmachine)")
fi
autoreconf -fi
./configure "${args[@]}" --prefix=/usr --sysconfdir=/etc --disable-static \
    --enable-fastvalidate --enable-cursor-ver --with-pth=no --with-included-ltdl=no
for part in include lst log extras ini odbcinst DriverManager; do
    make -j"${JOBS:-2}" -C "$part"
done
cp -L DriverManager/.libs/libodbc.so.2 "$output/"
cp LICENSE "$output/unixODBC-LICENSE.txt"
