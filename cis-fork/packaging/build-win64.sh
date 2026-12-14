#!/usr/bin/env bash
# SQLite3 ODBC CIS fork: isolated Windows x64 distribution (release candidate).
# Usage: bash cis-fork/packaging/build-win64.sh [OUTPUT_DIR]
set -euo pipefail
export LC_ALL=C
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
src="$root/sqliteodbc-0.99991"
out=${1:-"$root/dist/cis-win64-0.1.0-rc1"}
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
zip="$cache/sqlite-amalgamation-3430200.zip"
if [[ ! -f "$zip" ]]; then
    tmpzip=$(mktemp "$cache/.sqlite-3430200.XXXXXX")
    if ! curl --fail --location --silent --show-error https://www.sqlite.org/2023/sqlite-amalgamation-3430200.zip -o "$tmpzip"; then
        rm -f "$tmpzip"; exit 1
    fi
    mv "$tmpzip" "$zip"
fi
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
for f in Makefile.mingw64-cross VERSION sqlite3odbc.c sqlite3odbc.h sqlite3odbc.rc resource.h.in sqliteodbc.ico; do cp "$src/$f" "$work/"; done
mkdir "$work/sqlite3"
python3 - "$zip" "$work/sqlite3" <<'PY'
import hashlib, pathlib, sys, zipfile
out = pathlib.Path(sys.argv[2])
with zipfile.ZipFile(sys.argv[1]) as z:
    data = {n:z.read('sqlite-amalgamation-3430200/'+n) for n in ('sqlite3.c','sqlite3.h','sqlite3ext.h','shell.c')}
assert hashlib.sha3_256(data['sqlite3.c']).hexdigest() == 'e17a3dc69330bd109256fb5a6e2b3ce8fbec48892a800389eb7c0f8856703161', 'SQLite amalgamation SHA3-256 mismatch'
assert hashlib.sha256(data['sqlite3.h']).hexdigest() == 'd0dfc1e5f35421d95983519f40f0ecdd8f67e2f9c21a6fb5b5e490f03af9f44c', 'SQLite header SHA256 mismatch'
for n,b in data.items():
    (out/n).write_bytes(b)
    print(hashlib.sha256(b).hexdigest(), n)
# SQLite 3.43.2: bRc is read only by assert(), compiled out under NDEBUG.
# Preserve the CloseHandle call and debug assertion; patch only this exact
# verified amalgamation in the isolated build tree, never the cache.
sqlite = out / 'sqlite3.c'
source = sqlite.read_bytes()
old = b'    bRc = CloseHandle((HANDLE)p->tid);\n    assert( bRc );'
new = old + b'\n    (void)bRc; /* Used by assert in debug builds. */'
if source.count(old) != 1:
    raise SystemExit('Expected SQLite 3.43.2 thread-join context not found exactly once')
patched = source.replace(old, new, 1)
sqlite.write_bytes(patched)
print(hashlib.sha256(patched).hexdigest(), 'sqlite3.c (local warning fix)')
PY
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
 cp sqlite3odbc-cis.dll sqlite3.exe sqliteodbc-cis-win64-0.1.0-rc1.exe license.terms README-upstream.txt README.md "$out/"
 cd "$out"
 sha256sum sqlite3odbc-cis.dll sqlite3.exe sqliteodbc-cis-win64-0.1.0-rc1.exe > SHA256SUMS
 cat SHA256SUMS
) 2>&1 | tee "$out/build.log"
# Do not hide warnings.  A candidate with warnings is not a clean build.
if grep -Eiq '(^|[[:space:]])warning([[:space:]:]|$)' "$out/build.log"; then
    echo "Build completed but warnings remain; inspect $out/build.log" >&2
    exit 1
fi
echo "PASS: build log contains no warnings"
