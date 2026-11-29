# Afghanistan from Space

Afghanistan's economy has been hard to measure since August 2021, when the Taliban took power and much official data collection stopped. This project uses NASA's Black Marble nighttime-lights satellite data as an independent signal. It builds monthly, quality-filtered composites of nighttime radiance over Kabul (city and province) from April 2012 to the latest complete month, and tracks them against a 2019 baseline. Everything runs in Google Earth Engine from one config file, and every quality filter and area boundary is explicit, so results can be reproduced and checked.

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

## Repository layout

```
config.yaml            settings: project, dates, quality thresholds, areas
pipeline/              reusable code
  config.py            load config.yaml
  ee_data.py           Earth Engine: areas, quality masks, monthly composites
  analysis.py          cleaning, year-over-year, 12-month mean, index
  plotting.py          charts
scripts/kabul_lights.py  entry point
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
- Suomi NPP is ageing; NOAA-20 Black Marble (`NASA/VIIRS/002/VJ146A2`, from 2018) is available for a cross-check.

## Data sources

- **NASA Black Marble VNP46A2, Collection 2** (Suomi NPP VIIRS Day/Night Band, daily, ~500 m), accessed through Google Earth Engine as **`NASA/VIIRS/002/VNP46A2`**. Román, M. O., et al. (2018), *NASA's Black Marble nighttime lights product suite*, Remote Sensing of Environment 210, 113–143.
- **GHSL Degree of Urbanisation (SMOD)**, epoch 2020: `JRC/GHSL/P2023A/GHS_SMOD_V2-0` (European Commission, Joint Research Centre).
- **FAO GAUL 2025**, level 1: `FAO/GAUL/2025/level1`.

Details and licences: [data/SOURCES.md](data/SOURCES.md).

## License

Code: [MIT](LICENSE). Data belong to their providers (see above).
