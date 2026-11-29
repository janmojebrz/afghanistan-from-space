#!/usr/bin/env python3
"""Nighttime lights for all 34 provinces of Afghanistan, monthly, 2012-04 to
the latest complete month. Same cleaning as the Kabul series; changes are
background-adjusted (see pipeline/change.py).

    python scripts/provinces.py                  # fetch new months (cached months are skipped), then tables + figures
    python scripts/provinces.py --offline        # tables + figures from the cache only, no Earth Engine
    python scripts/provinces.py --start 2026-10 --end 2026-10 --profile --fetch-only   # pilot one month

Outputs
  data/raw/ee_cache/provinces/YYYY-MM.json   Earth Engine results, one file per month
  data/processed/provinces_monthly.csv       province, month, sum, mean, coverage, low_coverage
  data/processed/provinces_monthly_diagnostics.csv   n_days, clean nights, area, background
  data/processed/background_monthly.csv          dark-sky background over desert reference boxes
  data/processed/provinces_change.csv        baseline vs latest 12 months, per province + national
  data/processed/provinces_yoy.csv           year-over-year % change, per province and month
  out/provinces_change_map.png, out/provinces_change_bars.png
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import background, change, ee_data, plotting, provinces  # noqa: E402
from pipeline.config import DEFAULT_CONFIG, REPO_ROOT, load_config, parse_month  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default=str(DEFAULT_CONFIG))
    p.add_argument("--project", help="Google Cloud project for Earth Engine (default: EE_PROJECT or config)")
    p.add_argument("--start", type=parse_month, help="YYYY-MM (default: config dates.start)")
    p.add_argument("--end", type=parse_month, help="YYYY-MM (default: latest complete month)")
    p.add_argument("--offline", action="store_true", help="use cached months only; no Earth Engine")
    p.add_argument("--fetch-only", action="store_true", help="fill the cache, skip tables and figures")
    p.add_argument("--profile", action="store_true", help="print Earth Engine compute (EECU) per request")
    a = p.parse_args()

    cfg = load_config(a.config)
    q, d = cfg["quality"], cfg["dates"]
    project = a.project or os.environ.get("EE_PROJECT") or cfg.get("project_id")
    start = a.start or parse_month(d["start"])
    end = a.end or (parse_month(d["end"]) if d.get("end") else None)
    cache_dir = REPO_ROOT / cfg["provinces"]["cache_dir"]

    if a.offline:
        files = sorted(cache_dir.glob("*.json"))
        if not files:
            sys.exit(f"No cached months in {cache_dir}.")
        last = parse_month(files[-1].stem)
        months = ee_data.month_starts(start, end or last)
        missing = [m for m in months if not (cache_dir / f"{m:%Y-%m}.json").exists()]
        if missing:
            sys.exit(f"{len(missing)} months not cached, e.g. {missing[0]:%Y-%m}. Run without --offline.")
    else:
        months, cache_dir = provinces.fetch(cfg, project, start, end, q["min_nights"], q["mask_snow"],
                                            profile=a.profile)
    bg_raw = background.fetch(cfg, project, months, q["min_nights"], q["mask_snow"], offline=a.offline)
    if a.fetch_only:
        return
    bg = background.monthly_background(bg_raw)

    g = provinces.load_boundaries(cfg)
    areas = g.set_index("province")["area_km2"]
    raw = provinces.read_cache(cache_dir, months)
    monthly, diag = provinces.tidy(raw, areas, q["min_coverage"])
    proc = REPO_ROOT / cfg["paths"]["processed"]
    out = REPO_ROOT / cfg["paths"]["out"]
    proc.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(proc / "provinces_monthly.csv", index=False)
    diag["background"] = diag["month"].map(bg)
    diag.to_csv(proc / "provinces_monthly_diagnostics.csv", index=False)
    bg_raw.to_csv(proc / "background_monthly.csv", index=False)

    pc = cfg["provinces"]
    summary, national, windows = change.baseline_vs_post(
        monthly, areas, bg, pc["baseline"], pc["post_months"], pc["min_paired_months"], pc["min_signal"])
    yoy = change.year_over_year(monthly, bg)
    summary.to_csv(proc / "provinces_change.csv", index=False)
    yoy.to_csv(proc / "provinces_yoy.csv", index=False)

    plotting.province_map(g, summary, windows, pc["min_signal"], str(out / "provinces_change_map.png"))
    plotting.province_bars(summary, national, windows, str(out / "provinces_change_bars.png"), pc["min_signal"])

    change.print_report(monthly, summary, national, windows, pc["min_signal"])
    print(f"Wrote {proc}/provinces_monthly.csv, provinces_monthly_diagnostics.csv, "
          f"provinces_change.csv, provinces_yoy.csv\nWrote {out}/provinces_change_map.png, provinces_change_bars.png")


if __name__ == "__main__":
    main()
