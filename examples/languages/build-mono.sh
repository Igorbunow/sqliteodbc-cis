#!/bin/sh
# Verification pending on macOS and Mono layouts other than the tested Debian setup.
# Build into a fresh directory. Restore Demo.sln first with the same .NET SDK.
set -eu
cd "$(dirname "$0")"
out=build/mono
refs=${MONO_REFS:-/usr/lib/mono/4.8-api}
sdk=$(dotnet msbuild fsharp/CisFSharp.fsproj -getProperty:MSBuildBinPath)
core=$(python3 - <<'PY'
import json
from pathlib import Path
assets = json.loads(Path("fsharp/obj/project.assets.json").read_text(encoding="utf-8-sig"))
library = next(v for k, v in assets["libraries"].items() if k.startswith("FSharp.Core/"))
for root in assets["packageFolders"]:
    dll = Path(root) / library["path"] / "lib/netstandard2.0/FSharp.Core.dll"
    if dll.is_file():
        print(dll)
        break
else:
    raise SystemExit("Restore the solution with an FSharp.Core package providing netstandard2.0")
PY
)
test -f "$refs/Facades/netstandard.dll" || { echo 'Set MONO_REFS to a compatible reference directory.' >&2; exit 1; }
mkdir -p build
mkdir "$out" || { echo 'Keep the old output and choose a fresh checkout or move build/mono.' >&2; exit 1; }
mcs -sdk:4.8 -r:System.Data -out:"$out/cs.exe" csharp/ReadDemo.cs
dotnet "$sdk/Roslyn/bincore/vbc.dll" -nologo -noconfig -nostdlib '-vbruntime*' \
    -sdkpath:"$refs" -r:mscorlib.dll,System.dll,System.Data.dll -out:"$out/vb.exe" vbnet/ReadDemo.vb
cp "$core" "$out/FSharp.Core.dll"
dotnet "$sdk/FSharp/fsc.dll" --nologo --noframework --targetprofile:mscorlib \
    -r:"$refs/mscorlib.dll" -r:"$refs/System.dll" -r:"$refs/System.Data.dll" \
    -r:"$refs/Facades/netstandard.dll" -r:"$out/FSharp.Core.dll" \
    -o:"$out/fs.exe" fsharp/ReadDemo.fs
