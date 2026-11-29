# Data sources

Data files are not committed. `python scripts/kabul_lights.py` downloads and rebuilds them.

| Source | Earth Engine ID | Used for | Licence / terms |
|---|---|---|---|
| NASA Black Marble VNP46A2, Collection 2 (Suomi NPP VIIRS, daily, ~500 m) | `NASA/VIIRS/002/VNP46A2` | Nighttime radiance, band `DNB_BRDF_Corrected_NTL`, plus `Mandatory_Quality_Flag`, `QF_Cloud_Mask`, `Snow_Flag` | NASA open data, no restrictions |
| GHSL Degree of Urbanisation (SMOD), epoch 2020, release P2023A | `JRC/GHSL/P2023A/GHS_SMOD_V2-0` | Kabul urban area (class 30, urban centre) | European Commission JRC, CC BY 4.0 |
| FAO GAUL 2025, level 1 | `FAO/GAUL/2025/level1` | Kabul province boundary | FAO terms; see the Earth Engine catalog page |

## Files the pipeline writes

| Path | Contents |
|---|---|
| `data/raw/kabul_lights_raw.csv` | Earth Engine response: one row per area and month, unprocessed |
| `data/processed/kabul_lights_monthly.csv` | Cleaned monthly series with quality flags, year-over-year change, 12-month mean and index |
| `data/processed/kabul_aoi.geojson` | Exact boundaries used for both areas |
| `out/kabul_lights_trend.png` | Chart |
