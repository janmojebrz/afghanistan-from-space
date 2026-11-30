#!/usr/bin/env bash
# Upload the map tiles (public) and the pipeline cache (for the monthly GitHub Action) to Cloudflare R2.
# Needs rclone with a remote named "r2" (see deploy/README.md). Safe to re-run: only changed files are sent.
set -euo pipefail
cd "$(dirname "$0")/.."
BUCKET="${R2_BUCKET:-afghanistan-from-space}"
rclone copy web/public/tiles/afghanistan.pmtiles "r2:$BUCKET/tiles/" --progress
rclone sync web/public/tiles/ntl/ "r2:$BUCKET/tiles/ntl/" --progress --include "*.pmtiles"
rclone sync data/raw/ "r2:$BUCKET/pipeline/raw/" --progress --exclude "events/**"
echo "Done. Tiles: https://<public bucket URL>/tiles/afghanistan.pmtiles"
