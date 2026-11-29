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

With --settled, also the settled-area variant (GHSL built-up pixels only):
  data/processed/provinces_settled_{monthly,area,change,yoy}.csv
  out/provinces_change_map_settled.png, out/provinces_change_bars_settled.png
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import background, change, ee_data, plotting, provinces, settled  # noqa: E402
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
    p.add_argument("--settled", action="store_true",
                   help="also run the settled-area variant (lights over GHSL built-up pixels only)")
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

    if a.settled:
        run_settled(cfg, a, project, start, end, g, bg, proc, out)


def run_settled(cfg, a, project, start, end, g, bg, proc, out):
    """Settled-area variant; writes *_settled outputs, leaves the others alone."""
    q, pc, sc = cfg["quality"], cfg["provinces"], cfg["settled"]
    months, cache_dir = settled.fetch(cfg, project, start, end, q["min_nights"], q["mask_snow"],
                                      profile=a.profile, offline=a.offline)
    monthly, area = settled.tidy(cache_dir, months, sc["thresholds"], q["min_coverage"])
    monthly.to_csv(proc / "provinces_settled_monthly.csv", index=False)
    area.to_csv(proc / "provinces_settled_area.csv", index=False)

    results = {}
    for t in sc["thresholds"]:
        m = monthly[monthly["built_threshold"] == t].drop(columns="built_threshold")
        ar = area[area["built_threshold"] == t].set_index("province")
        small = ar.index[ar["settled_pixels"] < sc["min_pixels"]].tolist()
        results[t] = change.baseline_vs_post(m, ar["settled_km2"], bg, pc["baseline"], pc["post_months"],
                                             pc["min_paired_months"], pc["min_signal"], too_small=small)
    main = sc["main_threshold"]
    summary, national, windows = results[main]
    ar = area[area["built_threshold"] == main].set_index("province")
    summary.insert(3, "settled_pixels", summary["province"].map(ar["settled_pixels"]))
    summary.insert(4, "settled_km2", summary["province"].map(ar["settled_km2"]))
    for t in sc["thresholds"]:
        if t != main:
            st = results[t][0].set_index("province")
            summary[f"pct_change_built{round(t * 100):02d}"] = summary["province"].map(st["pct_change"])
            summary[f"status_built{round(t * 100):02d}"] = summary["province"].map(st["status"])
    summary.insert(1, "built_threshold", main)
    summary.to_csv(proc / "provinces_settled_change.csv", index=False)
    m_main = monthly[monthly["built_threshold"] == main].drop(columns="built_threshold")
    change.year_over_year(m_main, bg).to_csv(proc / "provinces_settled_yoy.csv", index=False)

    plotting.province_map(g, summary, windows, pc["min_signal"], str(out / "provinces_change_map_settled.png"),
                          settled=main, min_pixels=sc["min_pixels"])
    plotting.province_bars(summary, national, windows, str(out / "provinces_change_bars_settled.png"),
                           pc["min_signal"], settled=main, min_pixels=sc["min_pixels"])

    print(f"\n=== Settled areas (GHSL 2020 built-up >= {main:.0%} of pixel) ===")
    change.print_report(m_main, summary, national, windows, pc["min_signal"])
    print("Threshold sensitivity (national % / measurable provinces):")
    for t, (s_t, n_t, _) in results.items():
        print(f"  built >= {t:.0%}: national {n_t['pct_change']:+.1f}%, measurable {(s_t['status'] == 'ok').sum()}")
    print(f"Wrote {proc}/provinces_settled_*.csv\nWrote {out}/provinces_change_map_settled.png, "
          "provinces_change_bars_settled.png")


if __name__ == "__main__":
    main()
