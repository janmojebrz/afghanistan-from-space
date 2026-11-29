#!/usr/bin/env python3
"""Kabul nighttime lights, monthly, from NASA Black Marble (VNP46A2) via Earth Engine.

Settings come from config.yaml; flags below override them.

    python scripts/kabul_lights.py                         # full run (uses config.yaml)
    python scripts/kabul_lights.py --start 2019-01         # shorter range
    python scripts/kabul_lights.py --offline               # rebuild from data/raw, no Earth Engine
    python scripts/kabul_lights.py --from-csv data/processed/kabul_lights_monthly.csv  # re-plot only

Outputs: data/raw/kabul_lights_raw.csv (Earth Engine response),
data/processed/kabul_lights_monthly.csv, data/processed/kabul_aoi.geojson,
out/kabul_lights_trend.png
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import analysis, ee_data, plotting  # noqa: E402
from pipeline.config import DEFAULT_CONFIG, REPO_ROOT, area_labels, load_config, parse_month  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default=str(DEFAULT_CONFIG), help="path to config.yaml")
    p.add_argument("--project", help="Google Cloud project for Earth Engine (default: EE_PROJECT or config)")
    p.add_argument("--start", type=parse_month, help="YYYY-MM (default: config dates.start)")
    p.add_argument("--end", type=parse_month, help="YYYY-MM (default: latest complete month)")
    p.add_argument("--min-nights", type=int, help="valid nights a pixel needs per month")
    p.add_argument("--min-coverage", type=float, help="share of area pixels needed for a month to count")
    p.add_argument("--keep-snow", action="store_true", help="do not mask snow (sensitivity check only)")
    p.add_argument("--outdir", help="put all outputs in this one folder instead of data/ and out/")
    p.add_argument("--from-csv", help="skip Earth Engine and re-plot an existing monthly CSV")
    p.add_argument("--offline", action="store_true",
                   help="skip Earth Engine and rebuild everything from the saved raw response in data/raw")
    a = p.parse_args()

    cfg = load_config(a.config)
    q, d = cfg["quality"], cfg["dates"]
    project = a.project or os.environ.get("EE_PROJECT") or cfg.get("project_id")
    start = a.start or parse_month(d["start"])
    end = a.end or (parse_month(d["end"]) if d.get("end") else None)
    min_nights = a.min_nights if a.min_nights is not None else q["min_nights"]
    min_coverage = a.min_coverage if a.min_coverage is not None else q["min_coverage"]
    mask_snow = q["mask_snow"] and not a.keep_snow
    base_year = d["base_year"]

    if a.outdir:
        raw_dir = proc_dir = out_dir = Path(a.outdir)
    else:
        raw_dir, proc_dir, out_dir = (REPO_ROOT / cfg["paths"][k] for k in ("raw", "processed", "out"))
    for folder in (raw_dir, proc_dir, out_dir):
        folder.mkdir(parents=True, exist_ok=True)
    csv_path = proc_dir / "kabul_lights_monthly.csv"
    png_path = out_dir / "kabul_lights_trend.png"
    labels = area_labels(cfg)
    settings = (f"Settings: min {min_nights} valid nights/pixel, min coverage {min_coverage:.0%}, "
                f"snow {'masked' if mask_snow else 'kept'}.")

    if a.from_csv:
        df = analysis.from_csv(a.from_csv, min_coverage, base_year)
    elif a.offline:
        raw = pd.read_csv(raw_dir / "kabul_lights_raw.csv")
        with open(raw_dir / "kabul_areas_km2.json") as f:
            areas = json.load(f)
        df = analysis.tidy(raw, areas, min_coverage, base_year)
    else:
        if not project:
            p.error("no project: set project_id in config.yaml, EE_PROJECT, or --project")
        raw, areas, aoi_geojson = ee_data.fetch(cfg, project, start, end, min_nights, mask_snow)
        raw.to_csv(raw_dir / "kabul_lights_raw.csv", index=False)
        with open(raw_dir / "kabul_areas_km2.json", "w") as f:
            json.dump(areas, f)
        df = analysis.tidy(raw, areas, min_coverage, base_year)
        with open(proc_dir / "kabul_aoi.geojson", "w") as f:
            json.dump(aoi_geojson, f)
        for k, v in areas.items():
            print(f"  {labels[k]}: {v:,.0f} km²")

    analysis.write_csv(df, csv_path)
    plotting.plot(df, str(png_path), settings, labels, d["key_date"], d["key_date_label"], base_year)

    u = df[df["aoi"] == "kabul_urban"]
    print(f"Kabul urban months: {u['quality'].value_counts().to_dict()}")
    print(f"Wrote {csv_path}\nWrote {png_path}")


if __name__ == "__main__":
    main()
