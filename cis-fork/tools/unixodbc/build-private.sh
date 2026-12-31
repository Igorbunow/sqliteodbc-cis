#!/usr/bin/env bash
# Build two process-local driver managers from the same verified Debian source.
set -euo pipefail
kit=$(cd -- "$(dirname -- "$0")" && pwd)
archives=$(realpath -- "${1:?Pass a directory containing both source archives}")
(cd "$archives" && sha256sum --check "$kit/sources.sha256")
work=$(mktemp -d /tmp/unixodbc-field.XXXXXXXX)
printf 'Private build directory %s\n' "$work"
mkdir "$work"/{source,base,patched,profile}
cd "$work/source"
tar xf "$archives/unixodbc_2.3.12.orig.tar.gz" --strip-components=1
tar xf "$archives/unixodbc_2.3.12-2+deb13u1.debian.tar.xz"
while read -r patchname; do
    patch --batch -p1 -i "debian/patches/$patchname"
done <debian/patches/series
autoreconf -fi
./configure --prefix="$work/private" --disable-static --enable-fastvalidate \
    --enable-cursor-ver --with-pth=no --with-included-ltdl=no
for part in include lst log extras ini odbcinst DriverManager; do
    make -j3 -C "$part"
done
cp -L DriverManager/.libs/libodbc.so.2 odbcinst/.libs/libodbcinst.so.2 "$work/base/"
patch -p1 --batch --fuzz=0 <"$kit/unixODBC-2.3.12-ansi-message.patch"
patch -p1 --batch --fuzz=0 <"$kit/unixODBC-2.3.12-utf8.patch"
# The connection and runtime patches normalize upstream whitespace.
patch -p1 --batch -l --fuzz=0 <"$kit/unixODBC-2.3.12-connections.patch"
patch -p1 --batch -l --fuzz=0 <"$kit/unixODBC-2.3.12-runtime.patch"
patch -p1 --batch -l --fuzz=0 <"$kit/unixODBC-2.3.12-identifiers.patch"
patch -p1 --batch -l --fuzz=0 <"$kit/unixODBC-2.3.12-diag-integers.patch"
make -j3 -C odbcinst
make -j3 -C DriverManager
cp -L DriverManager/.libs/libodbc.so.2 odbcinst/.libs/libodbcinst.so.2 "$work/patched/"
python3 -I -B "$kit/check-file-dsn.py" "$work/patched/libodbcinst.so.2"
cc -shared -fPIC -O2 -Wl,-Bsymbolic -o "$work/both.so" "$kit/both.c"
sha256sum "$work"/{base,patched}/libodbc*.so.2
printf 'work=%s\n' "$work"
