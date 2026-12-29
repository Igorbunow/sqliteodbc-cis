#!/usr/bin/env bash
# Linux launcher for test_winarm64.py. Run only the probe's staged files.
set -euo pipefail
root=$(realpath -e "${CIS_WINE_ARM64_ROOT:?Set a private Debian arm64 root}")
home=$(realpath -e "${CIS_WINE_ARM64_HOME:?Set a fresh private Wine directory}")
exe=$(realpath -e "${1:?Expected a staged executable}")
shift
[[ $root != / && $home != / && $home != "$HOME" && -O $home && -d $home ]]
[[ -x $root/usr/lib/wine/wine64 && -x $root/usr/lib/wine/wineserver64 ]]
[[ -f $home/.cis-arm64-trial && ! -L $home/prefix ]]
[[ -d $root/work && -f $exe && ${exe%/*} == "$(pwd -P)" ]]
case ${exe##*/} in
    sqlite3.exe|cis-dbc.exe|win32-abi.exe) ;;
    *) echo 'Unexpected ARM64 probe' >&2; exit 2 ;;
esac
# The host must be arm64 or have a persistent QEMU binfmt handler.
exec bwrap --die-with-parent --unshare-pid --unshare-net \
    --ro-bind "$root" / --tmpfs /tmp --dev /dev --proc /proc \
    --bind "$home" /home --bind "${exe%/*}" /work --chdir /work \
    --clearenv --setenv PATH /usr/bin:/bin --setenv HOME /home \
    --setenv LC_ALL C.UTF-8 --setenv QEMU_CPU cortex-a72 \
    --setenv WINEARCH win64 --setenv WINEPREFIX /home/prefix \
    --setenv WINESERVER /usr/lib/wine/wineserver64 --setenv WINEDEBUG fixme-all \
    --setenv WINEDLLOVERRIDES 'winemenubuilder.exe,mscoree,mshtml,winebus.sys,wineusb.sys,winealsa.drv,winepulse.drv,winex11.drv,winewayland.drv,winebluetooth.sys=d' \
    /bin/sh -c '
        /usr/lib/wine/wine64 "$@"
        rc=$?
        /usr/lib/wine/wineserver64 -w || exit 1
        exit "$rc"
    ' wine-arm64 "${exe##*/}" "$@"
