#!/usr/bin/env bash
# Cut an Afghanistan-area basemap out of the daily Protomaps OpenStreetMap build.
# Needs the pmtiles CLI (brew install pmtiles). Output is not committed to git.
# Usage: scripts/fetch-basemap.sh [YYYYMMDD]   (default: latest build)
set -euo pipefail
cd "$(dirname "$0")/.."
BUILD="${1:-$(curl -fsS https://build-metadata.protomaps.dev/builds.json | python3 -c 'import json,sys; print(sorted(b["key"] for b in json.load(sys.stdin))[-1][:8])')}"
BBOX="59.5,28.5,75.5,39.0"   # Afghanistan plus a margin into neighbouring countries
MAXZOOM="${MAXZOOM:-11}"   # 47 MB; z13 was 210 MB. Vector tiles overzoom cleanly, and night-light pixels are ~460 m
mkdir -p public/tiles
pmtiles extract "https://build.protomaps.com/${BUILD}.pmtiles" public/tiles/afghanistan.pmtiles \
  --bbox="$BBOX" --maxzoom="$MAXZOOM"
echo "{\"build\": \"${BUILD}\", \"bbox\": \"${BBOX}\", \"maxzoom\": ${MAXZOOM}, \"source\": \"https://build.protomaps.com/${BUILD}.pmtiles\"}" > public/tiles/afghanistan.json
ls -lh public/tiles/afghanistan.pmtiles
