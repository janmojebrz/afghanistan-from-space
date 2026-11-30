# Afghanistan from Space: website

Interactive 3D map of the frozen analysis (tag `analysis-v1`). Runs locally; not deployed yet.

Stack: Next.js 16 (App Router) + TypeScript + Tailwind 4, MapLibre GL JS 6 with PMTiles, Observable Plot.

## Run

```bash
npm install                 # also copies MapLibre's worker into public/
npm run data                # regenerate public/data/ from the frozen CSVs (pipeline/web_export.py)
npm run assets              # self-hosted fonts and sprites (Protomaps basemaps-assets)
npm run basemap             # Afghanistan extract of the Protomaps OSM build -> public/tiles/ (needs the pmtiles CLI)
npm run dev                 # http://localhost:3000
```

Without `public/tiles/afghanistan.pmtiles` the map still works (provinces, terrain, panel), with a notice instead of the basemap.

## Data on the page

| Layer | Source | Where it comes from |
|---|---|---|
| Province categories, % change, added light, monthly series | NASA Black Marble VNP46A2 and VJ146A2, GHSL, geoBoundaries | `public/data/` from `pipeline/web_export.py` |
| Province names in Dari and Pashto | OpenStreetMap `name:fa`, `name:ps` | `data/raw/osm/afg_admin4_names.json` |
| Basemap (places, roads, rivers, borders) | Protomaps daily OSM build, self-hosted extract | `scripts/fetch-basemap.sh` |
| Terrain and hillshade | AWS Terrain Tiles (Terrarium), fetched at runtime | `s3.amazonaws.com/elevation-tiles-prod` |

Every dataset with URL, licence and access date: `public/data/sources.json`. Each number in the side panel links to its source.

Screenshots: `node scripts/screenshot.mjs <url> <out.png> [width height scale]` (uses the local Google Chrome).
