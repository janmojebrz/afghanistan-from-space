# Data sources

Data files are not committed, except the hand-collected `data/raw/events/power_events.csv`. `python scripts/kabul_lights.py` and `python scripts/provinces.py` download and rebuild them.

| Source | Earth Engine ID | Used for | Licence / terms |
|---|---|---|---|
| NASA Black Marble VNP46A2, Collection 2 (Suomi NPP VIIRS, daily, ~500 m) | `NASA/VIIRS/002/VNP46A2` | Nighttime radiance, band `DNB_BRDF_Corrected_NTL`, plus `Mandatory_Quality_Flag`, `QF_Cloud_Mask`, `Snow_Flag` | NASA open data, no restrictions |
| GHSL Degree of Urbanisation (SMOD), epoch 2020, release P2023A | `JRC/GHSL/P2023A/GHS_SMOD_V2-0` | Kabul urban area (class 30, urban centre) | European Commission JRC, CC BY 4.0 |
| NASA Black Marble VJ146A2, Collection 2 (NOAA-20 VIIRS, daily, ~500 m; usable data from 2019-09) | `NASA/VIIRS/002/VJ146A2` | Second, independent sensor for the drift check | NASA open data, no restrictions |
| GHSL built-up surface, epoch 2020, release P2023A (100 m) | `JRC/GHSL/P2023A/GHS_BUILT_S` | Settled-pixel mask (built fraction ≥ 2/5/10% of a VIIRS pixel) | European Commission JRC, CC BY 4.0 |
| GHSL Degree of Urbanisation (SMOD) class 11, epoch 2020 | `JRC/GHSL/P2023A/GHS_SMOD_V2-0` | Uninhabited pixels in the desert background boxes | European Commission JRC, CC BY 4.0 |
| FAO GAUL 2025, level 1 | `FAO/GAUL/2025/level1` | Kabul province boundary | FAO terms; see the Earth Engine catalog page |
| geoBoundaries gbOpen, Afghanistan ADM1 (34 provinces) | not in Earth Engine; downloaded file, sent to Earth Engine inline | Province boundaries for `scripts/provinces.py` | Public Domain (per geoBoundaries metadata) |

## geoBoundaries Afghanistan ADM1

- **Release:** gbOpen, boundary ID `AFG-ADM1-12653393`, build date 02 Nov 2026, boundary year represented 2007.
- **Source:** Wikimedia, geoBoundaries (<https://en.wikipedia.org/wiki/Provinces_of_Afghanistan>).
- **License:** Public Domain.
- **API:** <https://www.geoboundaries.org/api/current/gbOpen/AFG/ADM1/>. The metadata JSON is saved next to the file.
- **File:** `data/raw/boundaries/geoBoundaries-AFG-ADM1.geojson`, sha256 `32982f17a1c8562201f74fe71bd7600770f19b913d9a8d6407ab0674a81fa87b`, downloaded 29 Nov 2026. 34 features, about 4,000 vertices in total.
- **Geometry:** the full geometry is used. It is small enough to send to Earth Engine without simplification.
- **Name fix:** the source spells Ghazni as "Ghanzi"; `config.yaml` (`name_fixes`) corrects it.
- **Areas:** province areas (km²) are computed from the full geometry in an equal-area projection (EPSG:6933).
- **Download:** `scripts/provinces.py` downloads the file automatically if it is missing. The current API may serve a newer build; the sha256 is part of the cache key, so a changed file triggers a re-fetch.

Note: the Kabul-only series uses the FAO GAUL 2025 boundary for Kabul province. The province series uses geoBoundaries. The two Kabul outlines differ slightly.

## Files the pipeline writes

| Path | Contents |
|---|---|
| `data/raw/kabul_lights_raw.csv` | Earth Engine response: one row per area and month, unprocessed |
| `data/processed/kabul_lights_monthly.csv` | Cleaned monthly series with quality flags, year-over-year change, 12-month mean and index |
| `data/processed/kabul_aoi.geojson` | Exact boundaries used for both areas |
| `out/kabul_lights_trend.png` | Kabul chart |
| `data/raw/kabul_areas_km2.json` | Kabul area sizes, so `--offline` can rebuild without Earth Engine |
| `data/raw/boundaries/` | geoBoundaries file + API metadata |
| `data/raw/ee_cache/provinces/YYYY-MM.json` | Earth Engine results per month (all provinces); re-runs skip months already here |
| `data/processed/provinces_monthly.csv` | province, month, sum, mean, coverage, low_coverage |
| `data/processed/provinces_monthly_diagnostics.csv` | days of data, mean clean nights per pixel, area |
| `data/processed/provinces_change.csv` | Baseline (Aug 2020–Jul 2021) vs latest 12 months, per province + national |
| `data/processed/provinces_yoy.csv` | Year-over-year % change per province and month |
| `out/provinces_change_map.png`, `out/provinces_change_bars.png` | Province figures |
| `data/raw/ee_cache/background.json`, `data/processed/background_monthly.csv` | Monthly dark-sky background over desert boxes |
| `data/raw/ee_cache/provinces_settled/YYYY-MM.json` | Settled-area Earth Engine results per month |
| `data/processed/provinces_settled_monthly.csv` | province, built_threshold, month, sum, mean, coverage, low_coverage (settled pixels only) |
| `data/processed/provinces_settled_area.csv` | Settled pixels and km² per province and threshold |
| `data/processed/provinces_settled_change.csv`, `provinces_settled_yoy.csv` | Settled-area comparisons (5% main; 2% and 10% sensitivity columns) |
| `data/raw/ee_cache/provinces_settled_noaa20/`, `background_noaa20.json`, `stable_sites/` | NOAA-20 settled stats, NOAA-20 background, city-core series (both sensors) |
| `data/processed/provinces_settled_change_two_satellites.csv` | Per province: both sensors' % and absolute change with 95% CI, share of national added light, ratio trend, category |
| `data/processed/drift_national_ratio_monthly.csv`, `drift_summary.csv` | Cross-sensor ratio series and drift summary |
| `out/provinces_change_map_settled.png`, `out/provinces_change_bars_settled.png` | 4-category map; % and absolute change bars (both sensors) |
| `data/raw/worldbank/AFG_NY.GDP.MKTP.KD.json` | World Bank WDI GDP, constant 2015 US$ (downloaded 30 Nov 2026 from <https://api.worldbank.org/v2/country/AFG/indicator/NY.GDP.MKTP.KD?format=json&per_page=100>; last updated 11 Nov 2026; values 2000–2024) |
| `data/raw/events/power_events.csv` (committed) | 14 documented power-import cuts and grid outages, 2016–2026, each with a source URL that was opened and checked |
| `data/processed/provinces_settled_monthly*.csv` | Now include `outage_events` and `outage_flag` |
| `data/processed/national_light_annual.csv`, `gdp_vs_light.csv`, `outage_detectability.csv`, `herat_balkh_summary.csv` | Validation outputs |
| `out/gdp_vs_light.png`, `out/herat_balkh_monthly.png` | Validation figures (copies in `docs/figures/`) |
| `data/raw/energy/owid-energy-data.csv`, `owid-energy-codebook.csv` | Our World in Data energy dataset (downloaded 30 Nov 2026 from <https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv>); electricity columns from Ember Yearly Electricity Data (2026), CC BY 4.0 |
| `data/raw/energy/electricity_supply.csv` | Tidy supply table: Ember annual series plus press-reported DABS/partner figures checked on the source page (nCa 9 May 2024; Jamestown 28 Oct 2025), each with its URL |
| `data/raw/wfp/wfp_food_prices_afg.csv`, `hdx_package.json` | WFP food prices for Afghanistan via HDX (resource updated 29 Nov 2026), CC BY-IGO. Mazar market ends Apr 2020 and continues as "Balkh" (Nahr-e Shahi) |
| `data/raw/ee_cache/decomposition.json` | Earth Engine sums for the expansion/intensification split |
| `data/processed/supply_vs_light.csv`, `prices_vs_light.csv`, `growth_decomposition.csv` | Findings v2 tables |
| `out/supply_vs_light.png`, `out/prices_vs_light.png` | Findings v2 figures (copies in `docs/figures/`) |
| `data/raw/ntl_frames/YYYY-MM.tif`, `settled_mask.tif`, `manifest.json` | Monthly night-light GeoTIFFs (int16, nW/cm²/sr × 100, background-adjusted, native 15″ grid, Afghanistan clip) and the GHSL 2020 built-up fraction on the same grid; manifest with collection, date range, background, sha256 |
| `web/public/tiles/ntl/<frame>.pmtiles` (not committed) | Coloured web tiles, z5–9, one per frame; rebuilt by `scripts/make_ntl_tiles.py` |
| `web/public/data/ntl_frames.json` | Frame list with period, months used and source for each frame |
