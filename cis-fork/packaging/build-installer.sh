#!/usr/bin/env bash
# Run from the verified Windows payload directory, before signing setup.
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
version=$1
plugins=$(mktemp -d)
trap 'rm -rf -- "$plugins"' EXIT
i686-w64-mingw32-g++ -std=c++17 -Os -Wall -Wextra -Werror -static -shared -s \
    -Wl,--no-insert-timestamp -DCIS_VERSION="L\"$version\"" \
    "$here/installer-shell.cpp" -o "$plugins/CisSetup.dll" -lole32 -luuid -lshell32 -ladvapi32
makensis -NOCD -WX -DCIS_VERSION="$version" -DCIS_PLUGINS="$plugins" "$here/installer-windows.nsi"
