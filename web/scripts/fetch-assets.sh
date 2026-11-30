#!/usr/bin/env bash
# Self-host Protomaps basemap fonts (glyph PBFs) and sprites so the site needs no external style server.
# Source: https://github.com/protomaps/basemaps-assets (fonts: Noto, SIL OFL 1.1; sprites: BSD-3/CC0 per repo).
set -euo pipefail
cd "$(dirname "$0")/.."
BASE="https://protomaps.github.io/basemaps-assets"
FONTS=("Noto Sans Regular" "Noto Sans Medium" "Noto Sans Italic")
# Latin, Latin Extended, punctuation, Arabic (0600-06FF), Arabic Supplement, Arabic Extended-A,
# Arabic Presentation Forms A and B.
RANGES=(0-255 256-511 512-767 768-1023 1536-1791 1792-2047 2048-2303 8192-8447 8448-8703
        64256-64511 64512-64767 64768-65023 65024-65279)
for f in "${FONTS[@]}"; do
  mkdir -p "public/fonts/$f"
  for r in "${RANGES[@]}"; do
    curl -fsS --retry 3 -o "public/fonts/$f/$r.pbf" "$BASE/fonts/${f// /%20}/$r.pbf"
  done
done
mkdir -p public/sprites/v4
for s in light light@2x; do
  for ext in json png; do curl -fsS --retry 3 -o "public/sprites/v4/$s.$ext" "$BASE/sprites/v4/$s.$ext"; done
done
echo "fonts and sprites saved under public/"
