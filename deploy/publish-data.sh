#!/usr/bin/env bash
# Upload the map tiles and the pipeline cache as assets of the GitHub release "data-cache"
# (free, no card; each asset up to 2 GB), then deploy the tiles to GitHub Pages.
# Needs the GitHub CLI signed in (gh auth status). Re-running replaces the assets.
#   deploy/publish-data.sh            # tiles + cache, then Pages
#   deploy/publish-data.sh tiles      # tiles only
set -euo pipefail
cd "$(dirname "$0")/.."
WHAT="${1:-all}"
TAG=data-cache
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
gh release view "$TAG" >/dev/null 2>&1 || gh release create "$TAG" --prerelease --title "Data cache (not a release)" \
  --notes "Map tiles (served on GitHub Pages) and the pipeline cache used by the monthly update. Not a software release; see deploy/README.md."
tar -cf "$TMP/tiles.tar" -C web/public tiles/afghanistan.pmtiles tiles/ntl
gh release upload "$TAG" "$TMP/tiles.tar" --clobber
if [ "$WHAT" = all ]; then
  tar -czf "$TMP/raw-cache.tar.gz" --exclude "./events" -C data/raw .
  gh release upload "$TAG" "$TMP/raw-cache.tar.gz" --clobber
fi
gh workflow run pages-tiles.yml
echo "Uploaded. Tiles go live at https://$(gh repo view --json owner -q .owner.login).github.io/$(gh repo view --json name -q .name)/tiles/ in a few minutes."
