#!/usr/bin/env bash
# Experimental, offline XP package. The normal Windows builder remains a separate entry point.
set -euo pipefail
export LC_ALL=C
umask 022
here=$(cd -- "$(dirname -- "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
cd "$root"
src=$root/sqliteodbc-0.99991
unicode=$root/cis-fork/unicode
version=${CIS_BUILD_VERSION:-$(cat cis-fork/VERSION)}
[[ $# -le 1 && $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]] || exit 2
[[ ${SQLITE_PROFILE-windows-xp} == windows-xp && ${SQLITE_SOURCE-bundled} == bundled ]] || {
    echo 'Windows XP requires the bundled windows-xp profile' >&2; exit 2;
}
name=sqliteodbc-cis-windows-xp-experimental-$version
out=${1:-"$root/dist/$name"}
[[ ! -e $out && ! -L $out ]] || { echo "Choose a new directory: $out" >&2; exit 1; }
out=$(realpath -m "$out")
commit=$(git rev-parse --verify HEAD)
inputs() { git status --porcelain -- cis-fork sqliteodbc-0.99991 third_party; }
tree=clean
if [[ -n $(inputs) ]]; then tree=modified; fi
if [[ $tree != clean && ${GITHUB_ACTIONS:-} == true ]]; then exit 1; fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
pkg="$work/$name"
mkdir "$pkg"
for tool in i686-w64-mingw32-gcc x86_64-w64-mingw32-gcc python3 make makensis wrestool zip 7z; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
for table in casefold case-mapping normalization; do
    python3 -B "$unicode/generate-$table.py" --check
done
python3 -B "$here/prepare-sqlite.py" bundled --profile windows-xp --windows --output "$work/sqlite3" | tee "$work/source.log"
engine=$(awk '$1 == "#define" && $2 == "SQLITE_VERSION" {gsub(/"/,"",$3);print $3}' "$work/sqlite3/sqlite3.h")
[[ $engine == 3.53.4 ]] || { echo 'Review the XP support floor before changing engines' >&2; exit 1; }
{
    printf 'package=%s\nmode=experimental\ncommit=%s\ntree=%s\ntarget=windows-xp-x86-x64\n' "$version" "$commit" "$tree"
    printf 'sqlite_profile=windows-xp\nsqlite_source=bundled\nsqlite_version=%s\nauthenticode=unsigned\n' "$engine"
    sha256sum cis-fork/packaging/{sqlite-source-windows-xp.json,sqlite-features.rsp,windows-core.sh,build-windows-xp.sh,installer-xp.nsi}
    sha256sum third_party/sqlite-windows-xp/{shell.c,sqlite3.c,sqlite3.h,sqlite3ext.h}
    grep '^sqlite_patch' "$work/source.log"
} > "$pkg/build-info.txt"
for arch in x86 x64; do
    prefix=i686-w64-mingw32-
    if [[ $arch == x64 ]]; then prefix=x86_64-w64-mingw32-; fi
    "${prefix}gcc" --version | sed -n '1p' >>"$pkg/build-info.txt"
    minor=1
    if [[ $arch == x64 ]]; then minor=2; fi
    dir=$work/$arch
    dest=$pkg/$arch
    mkdir "$dir" "$dest"
    cp "$src"/{Makefile.mingw64-cross,VERSION,sqlite3odbc.c,sqlite3odbc.h,sqlite3odbc.rc,sqlite3dialog.rcinc,cis_dialog.h,cis_win_utf8.h,cis_strings.inc,resource.h.in,sqliteodbc.ico} "$dir/"
    cp "$unicode"/{cis_unicode.c,cis_icu.h,cis_cli_init.c,case_mapping_table.h,casefold_table.h,normalization_table.h} "$here/sqlite-features.rsp" "$dir/"
    ln -s ../sqlite3 "$dir/sqlite3"
    (
        cd "$dir"
        bash "$here/windows-core.sh" "$prefix" "$version" "$commit" "$dest" xp "$dest/cis-snapshot.exe"
        make -C "$root/cis-fork/tools/dbc" OUT="$dir/dbc" MINGW="$prefix" CIS_BUILD_VERSION="$version"
        cp dbc/cis-dbc{,-gui}.exe "$dest/"
        "${prefix}gcc" -std=gnu11 -O2 -Wall -Wextra -Werror -static-libgcc -s \
            -DCIS_WINDOWS_XP=1 -D_WIN32_WINNT=0x050$minor -DWINVER=0x050$minor \
            "-Wl,--no-insert-timestamp,--major-os-version,5,--minor-os-version,$minor,--major-subsystem-version,5,--minor-subsystem-version,$minor" \
            "$root/cis-fork/tests/windows_target.c" -o "$dest/check-xp.exe"
    ) 2>&1 | tee "$dir/build.log"
    if grep -Eiq '(^|[[:space:]])warning([[:space:]:]|$)' "$dir/build.log"; then exit 1; fi
done

cp "$src/license.terms" "$unicode/UNICODE-LICENSE.txt" "$pkg/"
cp "$root/third_party/expat/COPYING" "$pkg/EXPAT-LICENSE.txt"
cp "$here/WINDOWS-XP.md" "$pkg/README.md"
python3 -B "$here/render_docs.py" dbc "$commit" >"$pkg/DBC.md"
cp "$here/installer-xp.nsi" "$work/"
(
    cd "$pkg"
    sha256sum *.md *.txt license.terms x{86,64}/* >SHA256SUMS
    makensis -V2 -DCIS_NAME="$name" -DCIS_VERSION="$version" -NOCD ../installer-xp.nsi
    cd "$work"
    zip -Xq "$name.zip" "$name"/*.* "$name"/SHA256SUMS "$name"/x{86,64}/*
)
[[ $(git rev-parse HEAD) == "$commit" && ( $tree == modified || -z $(inputs) ) ]]
mkdir "$work/result"
mv "$work/$name.exe" "$work/$name.zip" "$work/result/"
(cd "$work/result" && sha256sum *.exe *.zip >SHA256SUMS)
python3 -B "$root/cis-fork/tests/test_windows_xp.py" "$work/result" --tree "$tree"
mkdir -p "$(dirname "$out")"
mkdir "$out"
cp "$work/result/"* "$out/"
(cd "$out" && sha256sum -c SHA256SUMS)
echo "Experimental Windows XP package: $out"
