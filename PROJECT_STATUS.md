# Project status

*30 Nov 2026. The analysis is frozen at tag `analysis-v1`. The website is live at <https://afghanistan-from-space.vercel.app> (tiles on GitHub Pages).*

## What's built

- **Analysis pipeline:** NASA Black Marble night lights for Kabul and all 34 provinces, Apr 2012 to Oct 2026. Each month's dark-sky (airglow) background is subtracted, the light is measured over settled areas only (GHSL 2020 built-up ≥ 5%), and every result is cross-checked with a second satellite (NOAA-20).
- **Validation:** GDP comparison, 14 documented power cuts, Herat/Balkh deep dive, and tests of why light outgrew GDP. Write-ups: [findings v1](docs/findings_v1.md), [findings v2](docs/findings_v2.md).
- **Cinematic mode** (`/?view=cinema`, `&city=kabul|herat|mazar`, `&mode=change`): deck.gl columns over the same map, light as height, charcoal hillshade, orbit and city fly-tos. Data: `scripts/make_cinematic_data.py` (local, 0.44 MB).
- **Latest 12 months** line under the frozen headline, recomputed monthly (`national_latest.csv`).
- **Methods & Data page (`/methods`)** with CSV downloads of every analysis table.
- **Website (`web/`):** a 3D map with provinces in 4 categories, side panels with sourced numbers and monthly charts, English/Dari/Pashto labels, night and day themes, a first-visit intro, a phone layout, and a night-lights layer (2012–2026 time slider with crossfades, 3-month display smoothing, soft glow, glowing circles at country zoom and real pixels at city zoom, a Light/Change switch, Jul 2021 ↔ latest compare). A 6-stop guided tour with a source on every claim. Screenshots: `docs/screenshots/`.

## Key numbers

| | |
|---|---|
| National settled light, Aug 2020–Jul 2021 → Nov 2025–Oct 2026 | **+16%** (NOAA-20) to **+24%** (Suomi NPP) |
| Categories (both satellites must agree) | 25 brighter · 1 darker (Parwan, −87%) · 4 no clear change · 4 not measurable |
| Share of added light | Herat 32%, Balkh 24% |
| 2020→2022 | light −28 to −30%, GDP −26% |
| 2022→2024 | light +35 to +39%, GDP +4%, grid electricity −0.3% |
| Drift between the satellites | 1.6%/yr (explains the gap between them, not the rise) |

## File layout

```
config.yaml         settings (project, dates, quality rules, areas)
pipeline/           analysis code (Earth Engine, cleaning, change, drift, events, web export, night-light frames)
scripts/            entry points: kabul_lights, provinces, drift_check, validate, explain_growth, decompose_growth, make_ntl_tiles
data/SOURCES.md     every dataset with source, licence, access date
data/raw/events/    power_events.csv (hand-checked, committed)
docs/               findings v1/v2, figures, screenshots
web/                Next.js site; web/public/data/ = exported JSON (committed)
```

## How to run

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
earthengine authenticate && earthengine set_project afghanistan-516220
.venv/bin/python scripts/provinces.py --offline --settled   # analysis tables from cache (no Earth Engine)
.venv/bin/python scripts/drift_check.py --offline           # two-satellite categories
.venv/bin/python -m pipeline.web_export                     # site data
cd web && npm install && npm run dev                         # http://localhost:3000
```

Drop `--offline` to fetch new months from Earth Engine. Each script skips months already cached.

## Large files (not in git) and how to rebuild them

| What | Where | Size | Rebuild |
|---|---|---|---|
| Earth Engine results cache | `data/raw/ee_cache/` | 10 MB | the scripts above, without `--offline` (about 0.15–0.17 EECU-hours per country-month) |
| Night-light GeoTIFFs | `data/raw/ntl_frames/` | 295 MB | `python -m pipeline.ntl_frames` (~26–30 EECU-hours for all 175 months) |
| Night-light web tiles | `web/public/tiles/ntl/` | 108 MB (105 frames × light + change) | `python scripts/make_ntl_tiles.py` (local, no Earth Engine: GDAL + pmtiles, about 10 min with 4 parallel `--only` runs) |
| Basemap | `web/public/tiles/afghanistan.pmtiles` | 47 MB (zoom ≤ 11) | `web/scripts/fetch-basemap.sh` (Protomaps build 20261129) |
| Other raw downloads | `data/raw/{boundaries,worldbank,energy,wfp,osm}/` | small | download URLs in `data/SOURCES.md` |

Tools: Python 3.12 venv, Node 24, Homebrew `pmtiles`, `gdal`, `tippecanoe`. Earth Engine project `afghanistan-516220` (free Community tier, 150 EECU-hours a month).

## Open items

Switch on the monthly update (needs the Earth Engine service-account secret, deploy/README.md part 3); Pashto basemap labels (the OpenStreetMap build has no `name:ps`).

## Roadmap progress ([ROADMAP.md](ROADMAP.md))

1. **Night-lights redesign: done.** Built from the existing GeoTIFFs, no Earth Engine. The display is not limited to the settled mask (the GeoTIFFs were never masked, so this cost 0 compute hours).
2. **Guided tour: done.** 6 stops (overview, Kabul dip, Herat and Mazar, Parwan/Bagram, the GDP gap, explore); "Take the tour" in the intro and the header.
3. **Methods & Data page: done.** `/methods`: sources (from `sources.json`), cleaning, airglow correction, settled areas, two-satellite check, category rule, validation, map display, limitations, and 15 CSV downloads copied byte for byte from the analysis tables (`scripts/export_downloads.py`, checksums in `web/public/data/downloads.json`).
4. **Monthly auto-update: code ready, waiting on setup.** `.github/workflows/monthly-update.yml` (12th of each month, or on demand): restores `data/raw/` and the tiles from the `data-cache` release, fetches only new months (~0.7 EECU-hours each), rebuilds tables, site data and new map frames, uploads tiles, opens a pull request. The headline comparison is pinned to analysis-v1 by `config.yaml` `provinces.post_end: "2026-10"`; re-running the offline pipeline with the pin reproduces every table byte for byte. Needs only the Earth Engine service-account secret; see [deploy/README.md](deploy/README.md).
5. **Deploy: done.** Site live at https://afghanistan-from-space.vercel.app (Vercel Hobby, redeploys on every push to main). Tiles published 30 Nov 2026 at https://janmojebrz.github.io/afghanistan-from-space/tiles/ (release `data-cache` holds `tiles.tar` 156 MB and `raw-cache.tar.gz` 311 MB). No credit card anywhere: tiles on GitHub Pages of this repo (range requests and CORS tested), archives as release assets, the site on Vercel Hobby (`NEXT_PUBLIC_TILES_BASE` points the map at Pages). Basemap cut to zoom 11 (210 → 47 MB). Steps: [deploy/README.md](deploy/README.md).
6. **Paper draft: done.** [paper/paper.md](paper/paper.md), about 2,700 words with 6 figures and 1 table (about 8 pages), from findings v1 and v2; every number from analysis-v1. Author line is a placeholder. PDF export needs pandoc (not installed).
