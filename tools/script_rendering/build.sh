#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 4 ]; then
    printf 'Usage: %s STOCK_DIR SCENE_DIR REVIEWED_ZIP NEW_OUTPUT_DIR\n' "$0" >&2
    exit 2
fi
stock="$(cd "$1" && pwd)"
scenes="$(cd "$2" && pwd)"
languages="$(cd "$(dirname "$3")" && pwd)/$(basename "$3")"
mkdir "$4"
stage="$(cd "$4" && pwd)"
cd "$(dirname "$0")/../.."
recipe="$PWD/tools/script_rendering"

run_python() {
    uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
        --with TypeTreeGeneratorAPI==0.0.10 --with fonttools==4.69.1 \
        --with uharfbuzz==0.57.0 python -B "$@"
}

run_python "$recipe/build_fonts.py" "$stock" "$scenes" "$languages" "$stage/fonts"
dotnet build "$recipe/Runtime/Runtime.csproj" -c Release \
    -p:UnityManaged="$stock/Managed" -p:ShapeMap="$stage/fonts/shape-map.bin" \
    -p:BaseIntermediateOutputPath="$stage/obj-runtime/" -o "$stage/managed"
dotnet build "$recipe/Patcher/Patcher.csproj" -c Release \
    -p:BaseIntermediateOutputPath="$stage/obj-patcher/" -o "$stage/patcher"
dotnet "$stage/patcher/Patcher.dll" "$stock/Managed/Unity.TextMeshPro.dll" \
    "$stage/managed/Awaria.ScriptLayout.dll" "$stage/managed/Unity.TextMeshPro.dll"

offline_icu=false
if [ "$(uname -s)" = Darwin ]; then
    offline_icu=true
fi
dotnet build "$recipe/Checks/Checks.csproj" -c Release -p:OfflineIcu="$offline_icu" \
    -p:BaseIntermediateOutputPath="$stage/obj-checks/" -o "$stage/checks"
dotnet "$stage/checks/Checks.dll" "$stage/fonts/shape-map.bin" "$PWD/translations" \
    > "$stage/layout-checks.json"

python3 -B - "$stock" "$stage" <<'PY'
import json
from pathlib import Path
import sys
stock, stage = map(Path, sys.argv[1:])
audit = stage / "audit-stock"
audit.mkdir()
for file in stock.iterdir():
    if file.name != "sharedassets0.assets":
        (audit / file.name).symlink_to(file, target_is_directory=file.is_dir())
patched = stage / "fonts/sharedassets0.assets"
(audit / patched.name).symlink_to(patched)
pins = json.loads(Path("review/font-audit.json").read_text())["source"]
pins["stock"][patched.name] = json.loads((stage / "fonts/font-build.json").read_text())["assetSha256"]
(stage / "audit-pins.json").write_text(json.dumps(pins) + "\n")
PY
run_python tools/audit_fonts.py "$scenes" "$stage/audit-stock" "$languages" "$stage/audit-pins.json" \
    > "$stage/patched-coverage.json"
run_python "$recipe/package.py" "$stage" "$languages" "$stage/awaria-1.0-hi-rtl-windows.zip" \
    > "$stage/delivery.json"
