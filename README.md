# Afghanistan from Space

**Live site: <https://afghanistan-from-space.vercel.app>** · [Methods & data](https://afghanistan-from-space.vercel.app/methods)

Afghanistan's economy has been hard to measure since August 2021, when the Taliban took power and much official data collection stopped. This project uses NASA's Black Marble nighttime-lights satellite data as an independent signal. It builds monthly, quality-filtered composites of nighttime radiance over Kabul (city and province) and all 34 provinces from April 2012 to the latest complete month, and tracks them against a 2019 baseline. Everything runs in Google Earth Engine from one config file, and every quality filter and area boundary is explicit, so results can be reproduced and checked.

![Kabul nighttime lights](https://raw.githubusercontent.com/janmojebrz/afghanistan-from-space/main/docs/kabul_lights_trend.png)

## Setup

You need Python 3.10 or newer and a Google Cloud project registered for Earth Engine.

1. **Register a Cloud project for Earth Engine** at <https://console.cloud.google.com/earth-engine>. Pick noncommercial use (unpaid research qualifies) and the free Community tier; no billing account is needed.
2. **Install:**
   ```bash
   git clone https://github.com/janmojebrz/afghanistan-from-space.git
   cd afghanistan-from-space
   python3 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Sign in to Earth Engine once** (a browser opens; credentials are saved in `~/.config/earthengine/`, outside the repo):
   ```bash
   earthengine authenticate
   earthengine set_project YOUR_PROJECT_ID
   ```
4. **Set your project ID** in `config.yaml` (`project_id`), or pass `--project YOUR_PROJECT_ID`, or set `EE_PROJECT`.

## How to run

```bash
python scripts/kabul_lights.py
```

This takes several minutes. It writes:

| File | Contents |
|---|---|
| `data/raw/kabul_lights_raw.csv` | Earth Engine response, unprocessed |
| `data/processed/kabul_lights_monthly.csv` | One row per area and month: coverage, quality flag, mean radiance, sum of lights, year-over-year %, 12-month mean, index (2019 = 100) |
| `data/processed/kabul_aoi.geojson` | Exact boundaries used (open at geojson.io to check) |
| `out/kabul_lights_trend.png` | Chart, with August 2021 marked |

Other options:

```bash
python scripts/kabul_lights.py --from-csv data/processed/kabul_lights_monthly.csv   # re-plot, no Earth Engine
python scripts/kabul_lights.py --start 2019-01 --end 2026-10                        # different date range
python scripts/kabul_lights.py --keep-snow --outdir out_snow                        # snow sensitivity check
```

Settings (dates, quality thresholds, area definitions) live in `config.yaml`.

### All 34 provinces

```bash
python scripts/provinces.py              # fetches only months not yet cached, then tables + figures
python scripts/provinces.py --offline    # rebuild tables + figures from the cache, no Earth Engine
```

The first run downloads the geoBoundaries province file and queries Earth Engine once per month for all 34 provinces at once. That is about 0.15 EECU-hours per month, roughly 26 EECU-hours for 2012-04 to 2026-10, well inside the free Community tier's 150 per month. Each month's result is cached in `data/raw/ee_cache/provinces/`, so later runs only fetch new months. The cache key includes the method settings and the boundary file's hash, so changing either triggers a re-fetch.

Outputs:

| File | Contents |
|---|---|
| `data/processed/provinces_monthly.csv` | `province, month, sum, mean, coverage, low_coverage` |
| `data/processed/provinces_change.csv` | Baseline (Aug 2020–Jul 2021) vs latest 12 months: raw and background-adjusted means, % change with 95% CI, status, rank; national row |
| `data/processed/background_monthly.csv` | Monthly dark-sky background over the desert reference boxes |
| `data/processed/provinces_yoy.csv` | Year-over-year % change for every province and month |
| `out/provinces_change_map.png`, `out/provinces_change_bars.png` | Choropleth and ranked bar chart |

How the comparison works:

- **Background adjustment (important).** Every pixel carries a dark-sky background, mainly airglow, that follows the 11-year solar cycle. Measured over uninhabited desert (two reference boxes, GHSL "very low density rural" pixels only), it fell from about 0.30 nW/cm²/sr in 2012 to 0.06 in 2020, then rose to about 0.37 in 2023. Most provinces are almost entirely dark, so their raw mean radiance is mostly this background. The baseline year (Aug 2020–Jul 2021) sits at the solar minimum, so unadjusted, every province appears to brighten by 80–180% (national +121%). That is an artefact. All changes are therefore computed on the **background-adjusted mean** (province mean minus that month's desert background). The unadjusted figures stay in `provinces_change.csv` for transparency only.
- **Measure:** % change in the background-adjusted mean radiance. For a fixed province, mean × area is total lit radiance, so this equals the % change in total light. Raw sums are not used for change, because they fall whenever snow or cloud lowers coverage.
- **Paired months:** only calendar months clean (not `low_coverage`) in both windows are compared, so seasonality cancels. A province needs at least 9 paired months, or it is `insufficient_data`.
- **Signal threshold:** a % change is given only when the baseline lit signal is at least 0.1 nW/cm²/sr. That is about twice the month-to-month noise. Fainter provinces are `low_signal`; their absolute change is still reported.
- **Uncertainty:** 95% bootstrap intervals over the paired months.
- **National:** Σ(adjusted mean × area) over all provinces with enough paired months. This total is sensitive to the background estimate: using one desert box or the other moves it between about +4% and +23%.

### Settled areas only

```bash
python scripts/provinces.py --settled             # adds the settled-area variant (fetches only uncached months)
python scripts/provinces.py --offline --settled   # rebuild from cache
```

Whole-province means mix a few lit towns with huge dark areas, so the signal is mostly noise and background. The settled variant measures the same composite only over **settled pixels**: those whose GHSL 2020 built-up surface (`JRC/GHSL/P2023A/GHS_BUILT_S`, 100 m) covers at least 5% of the VIIRS pixel. The mask is fixed, dates from before the study period, and is built from building footprints in imagery, not from lights.
- **Same rules:** background subtraction, paired months, signal threshold and bootstrap intervals are the same as above. Coverage and `low_coverage` are computed over settled pixels.
- **Small provinces:** a province with fewer than 20 settled pixels is `too_small`.
- **Sensitivity:** 2% and 10% thresholds are computed in the same Earth Engine pass, as extra bands, and reported in `provinces_settled_change.csv`.
- **Cost:** about 0.17 EECU-hours per month, or about 30 for the full period.

Outputs: `data/processed/provinces_settled_{monthly,area,change,yoy}.csv`, `out/provinces_change_{map,bars}_settled.png`.

### Two-satellite check and classification

```bash
python scripts/drift_check.py             # NOAA-20 from 2018 (fetches what is not cached), stable sites, categories, figures
python scripts/drift_check.py --offline
```

**Classification rule.** Each province is measured twice, independently: once with Suomi NPP (`NASA/VIIRS/002/VNP46A2`) and once with NOAA-20 (`NASA/VIIRS/002/VJ146A2`). Both use the same pipeline: settled pixels only (GHSL 2020 built-up ≥ 5% of the pixel), each satellite's own monthly dark-sky background subtracted, and Aug 2020–Jul 2021 compared with the latest 12 complete months on calendar months clean in both windows.
- **Not measurable:** fewer than 20 settled pixels, fewer than 9 paired clean months, or a baseline lit signal below 0.1 nW/cm²/sr, on either satellite.
- **Measurable brighter:** the 95% bootstrap intervals of both satellites lie entirely above zero.
- **Measurable darker:** the 95% bootstrap intervals of both satellites lie entirely below zero.
- **No clear change:** everything else, including provinces where the two satellites disagree.

Percent changes are reported alongside the absolute change in light, so dim provinces with large percentages do not dominate. The absolute change is the added background-adjusted radiance (nW/cm²/sr) and the added total light (× settled km²), with each province's share of the national added light.

**Drift test.** The two VIIRS instruments are calibrated separately. If one drifted, the monthly ratio Suomi NPP / NOAA-20 over the same settled pixels would trend. We fit a linear trend to the annual mean of the log ratio, 2019–2026 (NOAA-20 has usable data from Sep 2019; earlier images fail its quality masks), and convert it to the drift implied over the comparison window. As supporting checks we also track the cross-sensor ratio for the lit cores of three mature cities outside Afghanistan (Tashkent, Mashhad, Dushanbe; 5 km radius) and the difference in desert background between the two sensors.

### Validation (saved CSVs only)

```bash
python scripts/validate.py
```

- **GDP check:** annual settled light from both satellites vs World Bank GDP.
- **Outage check:** whether documented power-import cuts show up as dips in monthly light. The events are in `data/raw/events/power_events.csv`, a hand-collected list with every source page opened and checked; end dates marked "estimated by us" are assumptions. They appear as `outage_events` and `outage_flag` columns in the settled monthly CSVs.
- **Deep dive:** Herat and Balkh, monthly.

Results: [docs/findings_v1.md](docs/findings_v1.md).

### Why did light outgrow GDP? (findings v2)

```bash
python scripts/explain_growth.py        # electricity supply (Ember via OWID) and WFP prices vs light; no Earth Engine
python scripts/decompose_growth.py      # expansion vs intensification, Herat/Balkh/Kabul (~2.5 EECU-hours; cached)
```

Results: [docs/findings_v2.md](docs/findings_v2.md).

### Night-lights map layer (website)

```bash
python -m pipeline.ntl_frames          # Earth Engine: one GeoTIFF per month, 2012-04 to latest (cached; ~0.15 EECU-h each)
python scripts/make_ntl_tiles.py       # local, no Earth Engine: display tiles -> web/public/tiles/ntl/ (not committed)
```

**Display smoothed for visibility; analysis uses unsmoothed data.** The map layer is for viewing only and feeds nothing back into the numbers.

- **Source frames:** each monthly GeoTIFF uses the same composite as the analysis (VNP46A2, quality/cloud/snow masks, ≥ 3 clear nights, per-pixel median) with that month's dark-sky background subtracted, clipped to Afghanistan on the native 15″ grid (~460 m).
- **Web frames:** quarterly before 2021 and monthly from 2021. Each is the per-pixel mean of 3 monthly frames (the quarter, or the trailing 3 months), which removes most of the month-to-month flicker from cloud and snow gaps.
- **Not limited to the settled mask:** the display shows all light ≥ 0.5 nW/cm²/sr, so villages and roads outside the GHSL 2020 mask are visible. (The analysis uses settled pixels only.)
- **Colour:** one fixed log scale for all frames (0.5–80 nW/cm²/sr). Zoom 4–8 adds a soft glow (a blurred copy); zoom 9 and closer shows the real pixels, unblurred.
- **Change mode:** each pixel's 3-month mean vs its own Aug 2020–Jul 2021 mean, log₂ ratio capped at ±2 (¼× to 4×): cyan brighter, red darker, grey little change; only where either is ≥ 1 nW/cm²/sr.
- **Circles at country zoom:** connected lit areas (Jan 2021–Oct 2026 mean ≥ 1 nW/cm²/sr), each sized by its total light in the frame (`web/public/data/ntl_places.json`); faded when fewer than 70% of its pixels had clear nights.
- **Frame list:** `web/public/data/ntl_frames.json` lists each frame with its NASA collection ID, date ranges and subtracted backgrounds.

### Cinematic mode (website)

```bash
python scripts/make_cinematic_data.py   # local, no Earth Engine: web/public/data/cinematic/cells.{bin,json}
```

Light as height: one deck.gl column per ~1.4 km cell (3 × 3 native pixels) of the same 3-month display frames, height = log brightness (tallest ≈ 2 km), Light or Change (vs Aug 2020–Jul 2021) colouring. Display only. Open with `/?view=cinema` (optional `&city=kabul`, `&mode=change`).

## Repository layout

```
config.yaml            settings: project, dates, quality thresholds, areas
pipeline/              reusable code
  config.py            load config.yaml
  ee_data.py           Earth Engine: areas, quality masks, monthly composites
  analysis.py          cleaning, year-over-year, 12-month mean, index
  provinces.py         34 provinces: boundaries, Earth Engine with per-month cache, tidy table
  background.py        monthly dark-sky (airglow) background over uninhabited desert
  change.py            baseline vs latest 12 months, year-over-year (background-adjusted)
  settled.py           settled-area variant (GHSL built-up mask, 3 thresholds in one pass)
  satellites.py        NOAA-20 configuration view
  stable_sites.py      city-core series for the drift check
  drift.py             cross-sensor ratio trend, national CI, classification
  ntl_frames.py        monthly night-light GeoTIFFs for the website map
  events.py            documented power-supply events, outage_flag
  plotting.py          charts
scripts/kabul_lights.py  Kabul entry point
scripts/provinces.py     all-provinces entry point
scripts/drift_check.py   two-satellite drift check and categories
scripts/validate.py      GDP, outage and Herat/Balkh checks (no Earth Engine)
scripts/explain_growth.py  electricity supply and prices vs light
scripts/decompose_growth.py  expansion vs intensification (small Earth Engine job)
scripts/make_ntl_tiles.py    night-light frames -> PMTiles for the website
docs/                    findings and key figures
data/                  raw and processed data (not committed; see data/SOURCES.md)
out/                   charts (not committed)
notebooks/ web/ paper/ (to come)
```

## Method

| Choice | Decision | Reason |
|---|---|---|
| Dataset | `NASA/VIIRS/002/VNP46A2` (Black Marble daily, Collection 2) | NASA's monthly VNP46A3 is not in the Earth Engine catalog. Daily data let us set every filter ourselves. `NOAA/VIIRS/001/VNP46A2` is the superseded Collection 1. |
| Band | `DNB_BRDF_Corrected_NTL` (nW/cm²/sr) | Moonlight- and atmosphere-corrected. The `Gap_Filled_…` band copies older nights into gaps, which would hide sudden drops like August 2021. |
| Quality | `Mandatory_Quality_Flag` 0 or 1; `QF_Cloud_Mask` bits 6–7 clear or probably clear; `Snow_Flag` = 0 | Drops cloudy, poor-quality and snow-covered nights. Snow reflects city light and makes winters look brighter. |
| Monthly value | Per-pixel median of valid nights; a pixel needs ≥ 3 valid nights; then the mean over the area's counted pixels, in the product's native grid | The median resists leftover cloud or fire outliers. |
| Coverage | Share of the area's pixels with a value; months under 80% are flagged `low_coverage` and left out of the trend | Kabul winters lose many nights to snow and cloud. Flagged months stay in the CSV so nothing is hidden. |
| Kabul urban | GHSL 2020 "urban centre" (class 30) polygon containing central Kabul | Fixed, set before 2021, and built from population and buildings, not from lights (a lights-based mask would bias the result). |
| Kabul province | FAO GAUL 2025 level 1 | Standard admin boundary; includes rural and mountain areas. |
| Seasonality | 12-month trailing mean (needs ≥ 9 clean months) and year-over-year % change for the same calendar month | Compares like with like. |
| Index | 12-month mean ÷ 2019 average of clean months × 100 | A pre-takeover baseline. |

### Known limits

- Lights measure electricity use and outdoor lighting, not GDP directly. Afghanistan imports most of its power, so supply cuts can darken Kabul without an economic change.
- The latest month is included only once the daily data reach month end (Earth Engine lags NASA by a few weeks).
- The dark-sky background follows the solar cycle. Any comparison of faint areas across years must subtract it (see above). Bright cities like Kabul are barely affected (about 4 percentage points).
- Suomi NPP is ageing; NOAA-20 Black Marble (`NASA/VIIRS/002/VJ146A2`, from 2018) is available for a cross-check.

## Data sources

- **NASA Black Marble VJ146A2, Collection 2** (NOAA-20 VIIRS, daily; in Earth Engine from Jan 2018 but with usable, quality-passing data only from Sep 2019): `NASA/VIIRS/002/VJ146A2`, used for the drift check.
- **Ember Yearly Electricity Data** (via Our World in Data energy dataset, <https://github.com/owid/energy-data>): Afghanistan electricity demand, generation and net imports, 2012–2024.
- **WFP food prices** (HDX, <https://data.humdata.org/dataset/wfp-food-prices-for-afghanistan>): retail wheat flour and diesel, markets Hirat, Kabul, Mazar/Balkh.
- **World Bank WDI**, GDP constant 2015 US$ (`NY.GDP.MKTP.KD`), via the World Bank API, downloaded 30 Nov 2026 (last updated 11 Nov 2026; values to 2024).
- **NASA Black Marble VNP46A2, Collection 2** (Suomi NPP VIIRS Day/Night Band, daily, ~500 m), accessed through Google Earth Engine as **`NASA/VIIRS/002/VNP46A2`**. Román, M. O., et al. (2018), *NASA's Black Marble nighttime lights product suite*, Remote Sensing of Environment 210, 113–143.
- **GHSL Degree of Urbanisation (SMOD)**, epoch 2020: `JRC/GHSL/P2023A/GHS_SMOD_V2-0`, and **GHSL built-up surface**, epoch 2020: `JRC/GHSL/P2023A/GHS_BUILT_S` (European Commission, Joint Research Centre).
- **FAO GAUL 2025**, level 1: `FAO/GAUL/2025/level1`.
- **geoBoundaries gbOpen, Afghanistan ADM1** (34 provinces; build 02 Nov 2026, Public Domain): <https://www.geoboundaries.org/api/current/gbOpen/AFG/ADM1/>. Runfola, D. et al. (2020), *geoBoundaries: A global database of political administrative boundaries*, PLoS ONE 15(4): e0231866.

Details and licences: [data/SOURCES.md](data/SOURCES.md).

## License

Code: [MIT](LICENSE). Data belong to their providers (see above).
