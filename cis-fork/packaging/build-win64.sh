#!/usr/bin/env bash
# SQLite3 ODBC CIS fork: isolated Windows x64 distribution (release candidate).
# Usage: bash cis-fork/packaging/build-win64.sh [OUTPUT_DIR]
set -euo pipefail
export LC_ALL=C
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
src="$root/sqliteodbc-0.99991"
out=${1:-"$root/dist/cis-win64-0.1.0-rc2"}
mkdir -p "$out"; out=$(realpath "$out")
[[ -z $(ls -A "$out") ]] || { echo "Output must be empty: $out" >&2; exit 1; }
[[ $(cat "$src/VERSION") == 0.99991 ]]
grep -q 'KEY_FORCEOEMCP' "$src/sqlite3odbc.c" || { echo 'Apply the CIS patch first' >&2; exit 1; }
prefix=${MINGW_PREFIX:-/usr/bin/x86_64-w64-mingw32-}
for tool in "${prefix}gcc" "${prefix}windres" "${prefix}strip" "${prefix}objdump" make python3 sha256sum makensis; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
cache=${SQLITE_CACHE_DIR:-${XDG_CACHE_HOME:-$HOME/.cache}/sqliteodbc}
mkdir -p "$cache"
# Pinned upstream release: https://www.sqlite.org/releaselog/3_55_0.html
# https://www.sqlite.org/download.html (2026-12-14)
zip="$cache/sqlite-amalgamation-3550000.zip"
work=$(mktemp -d)
tmpzip=""
trap 'rm -rf -- "$work"; if [[ -n "$tmpzip" ]]; then rm -f -- "$tmpzip"; fi' EXIT
archive="$zip"
if [[ ! -f "$zip" ]]; then
    command -v curl >/dev/null || { echo 'Missing tool: curl' >&2; exit 1; }
    tmpzip=$(mktemp "$cache/.sqlite-3550000.XXXXXX")
    curl --fail --location --silent --show-error https://www.sqlite.org/2026/sqlite-amalgamation-3550000.zip -o "$tmpzip"
    archive="$tmpzip"
fi
for f in Makefile.mingw64-cross VERSION sqlite3odbc.c sqlite3odbc.h sqlite3odbc.rc resource.h.in sqliteodbc.ico; do cp "$src/$f" "$work/"; done
mkdir "$work/sqlite3"
python3 - "$archive" "$work/sqlite3" <<'PYCODE' 2>&1 | tee "$out/build.log"
import hashlib, io, pathlib, re, sys, zipfile
archive = pathlib.Path(sys.argv[1]).read_bytes()
zip_hash = hashlib.sha3_256(archive).hexdigest()
if zip_hash != 'd1ae05ff834bde94ce8d795034d3727ea12fae09711b96703539ba580b824214':
    raise SystemExit(f'SQLite 3.55.0 ZIP SHA3-256 mismatch: {zip_hash}; remove bad cache file or download again')
print(f'SQLite 3.55.0 archive SHA3-256: {zip_hash}')
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    data = {n: z.read('sqlite-amalgamation-3550000/' + n)
            for n in ('sqlite3.c', 'sqlite3.h', 'sqlite3ext.h', 'shell.c')}
source_hash = hashlib.sha3_256(data['sqlite3.c']).hexdigest()
if source_hash != '0ec0baba5c3f7d2a1b50193495f90d4336bf218d7d10ee29af0c7dedf16d3156':
    raise SystemExit(f'SQLite 3.55.0 sqlite3.c SHA3-256 mismatch: {source_hash}')
print(f'SQLite 3.55.0 sqlite3.c SHA3-256: {source_hash}')
if not re.search(rb'^#define\s+SQLITE_VERSION\s+"3\.55\.0"\s*$', data['sqlite3.h'], re.M):
    raise SystemExit('Unexpected SQLite header version')
out = pathlib.Path(sys.argv[2])
for n, b in data.items():
    (out / n).write_bytes(b)
    print(hashlib.sha256(b).hexdigest(), n)
PYCODE
# Cache only a fully verified archive. An existing invalid cache fails closed.
if [[ -n "$tmpzip" ]]; then
    mv -f -- "$tmpzip" "$zip"
    tmpzip=""
fi
# Do not carry forward the SQLite 3.43.2-specific source adjustment.
# Build the new upstream amalgamation unmodified.

(
 cd "$work"
 "${prefix}gcc" --version
 sha256sum sqlite3odbc.c sqlite3odbc.h sqlite3odbc.rc resource.h.in "$zip"
 make -f Makefile.mingw64-cross -j"${JOBS:-2}" MINGW="$prefix" SQLITE3_A10N_O=sqlite3a10n.o ADD_CFLAGS="-DWITHOUT_SHELL=1" sqlite3odbc.dll
 cp sqlite3odbc.dll sqlite3odbc-cis.dll
 # Standard SQLite CLI, linked independently of the ODBC driver.
 "${prefix}gcc" -O2 -DSQLITE_THREADSAFE=1 -DSQLITE_ENABLE_COLUMN_METADATA=1 -o sqlite3.exe sqlite3/shell.c sqlite3/sqlite3.c
 "${prefix}strip" sqlite3.exe
 "${prefix}objdump" -f sqlite3odbc-cis.dll
 "${prefix}objdump" -p sqlite3odbc-cis.dll > "$out/pe-info.txt"
 grep -q 'file format pei-x86-64' <("${prefix}objdump" -f sqlite3odbc-cis.dll)
 for sym in SQLDriverConnectW SQLColumnsW SQLBindCol SQLFetch SQLGetData ConfigDSN; do
   grep -Eq "[[:space:]]${sym}$" "$out/pe-info.txt" || { echo "Missing export: $sym" >&2; exit 1; }
 done
 cp "$src/license.terms" license.terms
 cp "$src/README" README-upstream.txt
 cp "$here/../README.md" README.md
 cp "$here/installer-win64.nsi" installer-win64.nsi
 makensis installer-win64.nsi
 cp sqlite3odbc-cis.dll sqlite3.exe sqliteodbc-cis-win64-0.1.0-rc2.exe license.terms README-upstream.txt README.md "$out/"
 cd "$out"
 sha256sum sqlite3odbc-cis.dll sqlite3.exe sqliteodbc-cis-win64-0.1.0-rc2.exe > SHA256SUMS
 cat SHA256SUMS
) 2>&1 | tee -a "$out/build.log"
# Do not hide warnings.  A candidate with warnings is not a clean build.
if grep -Eiq '(^|[[:space:]])warning([[:space:]:]|$)' "$out/build.log"; then
    echo "Build completed but warnings remain; inspect $out/build.log" >&2
    exit 1
fi
echo "PASS: build log contains no warnings"
