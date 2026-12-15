#!/usr/bin/env bash
# SYNTHETIC example runner.  Outputs are binary artwork and are intentionally
# written outside the skill bundle.  Usage: run_example.sh [output_root]
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
HERE="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(cd "$HERE/../.." && pwd)"
OUT="${1:-$(mktemp -d)}"
mkdir -p "$OUT"
for req in "$HERE"/requirements_*.json; do
  name="$(basename "$req" .json)"
  mkdir -p "$OUT/$name"
  python3 "$SKILL/export_artwork.py" "$req" "$HERE/make_figure.py" "$OUT/$name"
done
echo "SYNTHETIC example outputs: $OUT"
