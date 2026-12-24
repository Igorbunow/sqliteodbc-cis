#!/usr/bin/env bash
# Preserve the original amd64 command for developers and release builds.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec bash "$here/build-linux.sh" amd64 "$@"
