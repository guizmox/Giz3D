#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=1
unset GIZ3D_PROFILE PYTHONOPTIMIZE
tmp=$(mktemp -d "$PWD/giz3d.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
python -m unittest discover -s giz3d -t .
python tests/visibility.py
python tests/playthrough.py
python tests/showcases.py
python -m giz3d check
python -m giz3d demo "$tmp/mesh"
python -m giz3d init "$tmp/local"
python -m giz3d init "$tmp/shared" --shared
python "$tmp/local/main.py"
python "$tmp/shared/main.py"
cmp "$tmp/local/output/AUTORUN.EXE" "$tmp/shared/output/AUTORUN.EXE"
python examples/lighthouse.py "$tmp/tower"
python examples/check_lighthouse.py "$tmp/tower"
python examples/viaduct.py "$tmp/bridge"
echo 'All Giz3D checks passed.'
