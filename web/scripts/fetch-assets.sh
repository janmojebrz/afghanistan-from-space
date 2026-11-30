#!/usr/bin/env bash
# Self-host Protomaps basemap fonts (complete glyph PBF sets, all 256 ranges of 0-65535) and sprites
# so the map needs no external style server and never requests a missing glyph range.
# Source: https://github.com/protomaps/basemaps-assets (Noto fonts: SIL OFL 1.1; sprites per repo licence).
set -euo pipefail
cd "$(dirname "$0")/.."
BASE="https://protomaps.github.io/basemaps-assets"
FONTS=("Noto Sans Regular" "Noto Sans Medium" "Noto Sans Italic")
for f in "${FONTS[@]}"; do
  mkdir -p "public/fonts/$f"
  for ((i = 0; i < 65536; i += 256)); do
    r="$i-$((i + 255))"
    [ -s "public/fonts/$f/$r.pbf" ] && continue
    curl -fsS --retry 3 -o "public/fonts/$f/$r.pbf" "$BASE/fonts/${f// /%20}/$r.pbf" || rm -f "public/fonts/$f/$r.pbf"
  done
done
for theme in light dark; do
  mkdir -p public/sprites/v4
  for s in "$theme" "$theme@2x"; do
    for ext in json png; do curl -fsS --retry 3 -o "public/sprites/v4/$s.$ext" "$BASE/sprites/v4/$s.$ext"; done
  done
done
echo "fonts and sprites saved under public/"
