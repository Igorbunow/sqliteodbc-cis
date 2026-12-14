#!/usr/bin/env bash
# Build the Windows x64 CIS fork DLL, SQLite CLI and NSIS installer on Debian.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec bash "$root/cis-fork/packaging/build-win64.sh" "$@"
