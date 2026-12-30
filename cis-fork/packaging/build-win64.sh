#!/usr/bin/env bash
# SQLite3 ODBC CIS fork: isolated Windows x64 distribution (release candidate).
# Usage: bash cis-fork/packaging/build-win64.sh [OUTPUT_DIR]
set -euo pipefail
export LC_ALL=C
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
src="$root/sqliteodbc-0.99991"
# Also support standalone builds from a source archive without Git.
commit=
if [[ -e "$root/.git" ]] && command -v git >/dev/null; then
    commit=$(git -C "$root" rev-parse --verify HEAD)
fi
version=${CIS_BUILD_VERSION:-$(cat "$root/cis-fork/VERSION")}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$ ]] || {
    echo "Invalid CIS build version: $version" >&2; exit 1;
}
profile=${SQLITE_PROFILE-current}
[[ $(cat "$src/VERSION") == 0.99991 ]]
grep -q 'KEY_FORCEOEMCP' "$src/sqlite3odbc.c" || { echo 'Apply the CIS patch first' >&2; exit 1; }
prefix=${MINGW_PREFIX:-/usr/bin/x86_64-w64-mingw32-}
for tool in "${prefix}gcc" "${prefix}windres" "${prefix}strip" "${prefix}objdump" make python3 sha256sum makensis; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
python3 "$root/cis-fork/unicode/generate-casefold.py" --check
python3 "$root/cis-fork/unicode/generate-case-mapping.py" --check
python3 "$root/cis-fork/unicode/generate-normalization.py" --check
mode=${SQLITE_SOURCE:-bundled}
case "$mode" in
    bundled|download) ;;
    *) echo "Invalid SQLITE_SOURCE: $mode (expected bundled or download)" >&2; exit 1 ;;
esac
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for f in Makefile.mingw64-cross VERSION sqlite3odbc.c sqlite3odbc.h sqlite3odbc.rc sqlite3dialog.rcinc cis_dialog.h cis_win_utf8.h cis_strings.inc resource.h.in sqliteodbc.ico; do cp "$src/$f" "$work/"; done
python3 "$here/prepare-sqlite.py" "$mode" --profile "$profile" --windows --output "$work/sqlite3" 2>&1 | tee "$work/source.log"
# Distinguish alternate SQLite builds without claiming an OS compatibility level.
if [[ $profile != current ]]; then
    sqlite_version=$(awk '$1 == "#define" && $2 == "SQLITE_VERSION" { gsub(/"/, "", $3); print $3 }' "$work/sqlite3/sqlite3.h")
    [[ $sqlite_version =~ ^[0-9]+(\.[0-9]+){2,3}$ ]] || { echo "Invalid SQLite version" >&2; exit 1; }
    version="$version-sqlite-$sqlite_version"
fi
installer="sqliteodbc-cis-win64-$version.exe"
out=${1:-"$root/dist/cis-win64-$version"}
mkdir -p "$out"; out=$(realpath "$out")
[[ -z $(ls -A "$out") ]] || { echo "Output must be empty: $out" >&2; exit 1; }
cp "$work/source.log" "$out/build.log"

(
 cd "$work"
 cp "$root/cis-fork/unicode/cis_unicode.c" "$root/cis-fork/unicode/cis_icu.h" "$root/cis-fork/unicode/casefold_table.h" "$root/cis-fork/unicode/case_mapping_table.h" "$root/cis-fork/unicode/normalization_table.h" "$root/cis-fork/unicode/cis_cli_init.c" .
 cp "$here/sqlite-features.rsp" "$here/sqlite-cli-clock.h" .
 echo "CIS package version: $version"
 echo "Shared SQLite feature flags"
 cat sqlite-features.rsp
 sha256sum sqlite-features.rsp sqlite-cli-clock.h
 "${prefix}gcc" --version
 sha256sum sqlite3odbc.c sqlite3odbc.h sqlite3odbc.rc sqlite3dialog.rcinc cis_dialog.h cis_win_utf8.h cis_strings.inc resource.h.in cis_unicode.c cis_icu.h casefold_table.h case_mapping_table.h normalization_table.h cis_cli_init.c
 bash "$here/windows-core.sh" "$prefix" "$version" "$commit" . current "${CIS_SNAPSHOT_STAGE:+$CIS_SNAPSHOT_STAGE/x64/cis-snapshot.exe}"
 "${prefix}objdump" -f sqlite3odbc-cis.dll
 "${prefix}objdump" -p sqlite3odbc-cis.dll > "$out/pe-info.txt"
 grep -q 'file format pei-x86-64' <("${prefix}objdump" -f sqlite3odbc-cis.dll)
 for sym in SQLDriverConnectW SQLColumnsW SQLBindCol SQLFetch SQLGetData ConfigDSN; do
   grep -Eq "[[:space:]]${sym}$" "$out/pe-info.txt" || { echo "Missing export: $sym" >&2; exit 1; }
 done
 # The DBC tools have no runtime dependency on SQLite or Python.
 make -C "$root/cis-fork/tools/dbc" -j"${JOBS:-2}" OUT="$work/dbc64" MINGW="$prefix"
 cp dbc64/cis-dbc{,-gui}.exe .
 cp "$root/third_party/expat/COPYING" EXPAT-LICENSE.txt
 python3 -B "$here/render_docs.py" dbc "$commit" >DBC.md
 if [[ ${DBC_WIN32:-0} == 1 ]]; then
    make -C "$root/cis-fork/tools/dbc" -j"${JOBS:-2}" OUT="$work/dbc32" MINGW=i686-w64-mingw32-
    mkdir "$out/win32"
    cp dbc32/cis-dbc{,-gui}.exe DBC.md EXPAT-LICENSE.txt "$out/win32/"
    (cd "$out/win32" && sha256sum *.exe DBC.md EXPAT-LICENSE.txt > SHA256SUMS)
 fi
 cp "$src/license.terms" license.terms
 cp "$root/cis-fork/unicode/UNICODE-LICENSE.txt" .
 cp "$src/README" README-upstream.txt
 python3 -B "$here/render_docs.py" win64 "$commit" >README.md
 cp "$here/installer-win64.nsi" installer-win64.nsi
 makensis -DCIS_VERSION="$version" installer-win64.nsi
 cp cis-dbc{,-gui}.exe DBC.md EXPAT-LICENSE.txt "$out/"
 cp sqlite3odbc-cis.dll sqlite3.exe "$installer" license.terms UNICODE-LICENSE.txt README-upstream.txt README.md "$out/"
 cd "$out"
 sha256sum cis-dbc{,-gui}.exe DBC.md EXPAT-LICENSE.txt > DBC-SHA256SUMS
 sha256sum sqlite3odbc-cis.dll sqlite3.exe "$installer" > SHA256SUMS
 cat SHA256SUMS
) 2>&1 | tee -a "$out/build.log"
# Do not hide warnings.  A candidate with warnings is not a clean build.
if grep -Eiq '(^|[[:space:]])warning([[:space:]:]|$)' "$out/build.log"; then
    echo "Build completed but warnings remain; inspect $out/build.log" >&2
    exit 1
fi
echo "PASS: build log contains no warnings"
