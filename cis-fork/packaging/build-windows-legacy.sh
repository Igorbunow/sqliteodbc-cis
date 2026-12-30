#!/usr/bin/env bash
# One offline x86 archive with two independent experimental profiles.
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
    echo 'Windows 98 and 2000 requires the bundled windows-xp profile' >&2; exit 2;
}
name=sqliteodbc-cis-windows-legacy-experimental-$version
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
for tool in i686-w64-mingw32-gcc python3 make wrestool zip; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
for table in casefold case-mapping normalization; do
    python3 -B "$unicode/generate-$table.py" --check
done
python3 -B "$here/prepare-sqlite.py" bundled --profile windows-xp --windows --output "$work/sqlite3" | tee "$work/source.log"
engine=$(awk '$1 == "#define" && $2 == "SQLITE_VERSION" {gsub(/"/,"",$3);print $3}' "$work/sqlite3/sqlite3.h")
[[ $engine == 3.53.4 ]] || { echo 'Review the legacy support floor before changing engines' >&2; exit 1; }
{
    printf 'package=%s\nmode=experimental\ncommit=%s\ntree=%s\ntarget=windows-legacy-x86\n' "$version" "$commit" "$tree"
    printf 'sqlite_profile=windows-xp\nsqlite_source=bundled\nsqlite_version=%s\nauthenticode=unsigned\n' "$engine"
    sha256sum cis-fork/packaging/{sqlite-source-windows-xp.json,sqlite-features.rsp,windows-core.sh,build-windows-legacy.sh,win98-compat.h,win2000-shell.h,legacy-odbc.c}
    sha256sum third_party/sqlite-windows-xp/{shell.c,sqlite3.c,sqlite3.h,sqlite3ext.h}
    grep '^sqlite_patch' "$work/source.log"
} > "$pkg/build-info.txt"
prefix=i686-w64-mingw32-
"${prefix}gcc" --version | sed -n '1p' >>"$pkg/build-info.txt"
for profile in win98 win2000; do
    dir=$work/$profile
    dest=$pkg/$profile
    mkdir "$dir" "$dest"
    cp "$here"/{win98-compat.h,win2000-shell.h} "$dir/"
    cp "$src"/{Makefile.mingw64-cross,VERSION,sqlite3odbc.c,sqlite3odbc.h,sqlite3odbc.rc,sqlite3dialog.rcinc,cis_dialog.h,cis_win_utf8.h,cis_strings.inc,resource.h.in,sqliteodbc.ico} "$dir/"
    cp "$unicode"/{cis_unicode.c,cis_icu.h,cis_cli_init.c,case_mapping_table.h,casefold_table.h,normalization_table.h} "$here/sqlite-features.rsp" "$dir/"
    ln -s ../sqlite3 "$dir/sqlite3"
    (
        cd "$dir"
        case "$profile" in
            win98) bash "$here/windows-core.sh" "$prefix" "$version" "$commit" "$dest" win98 ;;
            win2000)
                bash "$here/windows-core.sh" "$prefix" "$version" "$commit" "$dest" win2000 "$dest/cis-snapshot.exe"
                make -C "$root/cis-fork/tools/dbc" OUT="$dir/dbc" MINGW="$prefix" MINOR=0 CIS_BUILD_VERSION="$version"
                cp dbc/cis-dbc{,-gui}.exe "$dest/" ;;
        esac
    ) 2>&1 | tee "$dir/build.log"
    if grep -Eiq '(^|[[:space:]])warning([[:space:]:]|$)' "$dir/build.log"; then exit 1; fi
done

cp "$src/license.terms" "$unicode/UNICODE-LICENSE.txt" "$pkg/"
cp "$root/third_party/expat/COPYING" "$pkg/EXPAT-LICENSE.txt"
cp "$here/WINDOWS-LEGACY.md" "$pkg/README.md"
python3 -B "$here/render_docs.py" dbc "$commit" >"$pkg/DBC.md"
(
    cd "$pkg"
    sha256sum *.md *.txt license.terms win98/* win2000/* >SHA256SUMS
    cd "$work"
    zip -Xq "$name.zip" "$name"/*.* "$name"/SHA256SUMS "$name"/win98/* "$name"/win2000/*
)
[[ $(git rev-parse HEAD) == "$commit" && ( $tree == modified || -z $(inputs) ) ]]
mkdir "$work/result"
mv "$work/$name.zip" "$work/result/"
(cd "$work/result" && sha256sum *.zip >SHA256SUMS)
python3 -B "$root/cis-fork/tests/test_windows_legacy.py" "$work/result" --tree "$tree"
mkdir -p "$(dirname "$out")"
mkdir "$out"
cp "$work/result/"* "$out/"
(cd "$out" && sha256sum -c SHA256SUMS)
echo "Experimental Windows 98 and 2000 package: $out"
