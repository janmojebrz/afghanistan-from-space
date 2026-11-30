#!/usr/bin/env python3
"""Drift check and two-satellite classification for the settled-area results.

Compares Suomi NPP (VNP46A2) with NOAA-20 (VJ146A2) over the same settled
pixels, measures stable sites (desert background and mature city cores
outside Afghanistan), and classifies every province as measurable brighter /
measurable darker / no clear change / not measurable. Needs the Suomi NPP
settled cache (scripts/provinces.py --settled) and fetches NOAA-20 from 2018.

    python scripts/drift_check.py             # fetch what is not cached, then analyse
    python scripts/drift_check.py --offline   # caches only

Outputs
  data/processed/provinces_settled_change_two_satellites.csv   per province: both sensors, % and absolute, category
  data/processed/drift_national_ratio_monthly.csv              national settled light per sensor and their ratio
  data/processed/drift_summary.csv                             trends, national changes, stable sites
  data/processed/provinces_settled_monthly_noaa20.csv, background_monthly_noaa20.csv
  out/provinces_change_map_settled.png, out/provinces_change_bars_settled.png
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import (background, change, drift, ee_data, events, plotting, provinces, satellites,  # noqa: E402
                      settled, stable_sites)
from pipeline.config import DEFAULT_CONFIG, REPO_ROOT, load_config, parse_month  # noqa: E402


def sensor_tables(cfg, project, start, offline, q, thr):
    months, cache_dir = settled.fetch(cfg, project, start, None, q["min_nights"], q["mask_snow"], offline=offline)
    monthly, area = settled.tidy(cache_dir, months, [thr], q["min_coverage"])
    monthly = monthly.drop(columns="built_threshold")
    bg_raw = background.fetch(cfg, project, months, q["min_nights"], q["mask_snow"], offline=offline)
    return months, monthly, area.drop(columns="built_threshold").set_index("province"), bg_raw


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default=str(DEFAULT_CONFIG))
    p.add_argument("--project")
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()

    cfg = load_config(a.config)
    q, pc, sc = cfg["quality"], cfg["provinces"], cfg["settled"]
    project = a.project or os.environ.get("EE_PROJECT") or cfg.get("project_id")
    thr = sc["main_threshold"]
    ncfg = satellites.noaa20_cfg(cfg)
    n_start = parse_month(cfg["noaa20"]["start"])

    s_months, s_monthly, s_area, s_bgraw = sensor_tables(cfg, project, parse_month(cfg["dates"]["start"]),
                                                         a.offline, q, thr)
    n_months, n_monthly, n_area, n_bgraw = sensor_tables(ncfg, project, n_start, a.offline, q, thr)
    end = min(s_months[-1], n_months[-1])
    n_monthly_all = n_monthly[n_monthly["month"] <= f"{end:%Y-%m}"]  # full series for the charts
    s_monthly_all = s_monthly[s_monthly["month"] <= f"{end:%Y-%m}"]
    if pc.get("post_end"):  # comparison and drift pinned (config provinces.post_end)
        end = min(end, parse_month(pc["post_end"]))
    s_monthly = s_monthly[s_monthly["month"] <= f"{end:%Y-%m}"]
    n_monthly = n_monthly[n_monthly["month"] <= f"{end:%Y-%m}"]
    s_bg, n_bg = background.monthly_background(s_bgraw), background.monthly_background(n_bgraw)

    # --- per-sensor comparison, same windows and rules ----------------------
    small = sorted(set(s_area.index[s_area["settled_pixels"] < sc["min_pixels"]]) |
                   set(n_area.index[n_area["settled_pixels"] < sc["min_pixels"]]))
    areas = s_area["settled_km2"]
    res = {}
    for name, m, bg in [("snpp", s_monthly, s_bg), ("noaa20", n_monthly, n_bg)]:
        s, nat, windows = change.baseline_vs_post(m, areas, bg, pc["baseline"], pc["post_months"],
                                                  pc["min_paired_months"], pc["min_signal"], too_small=small)
        s.insert(1, "settled_pixels", s["province"].map(s_area["settled_pixels"]))
        s.insert(2, "settled_km2", s["province"].map(areas))
        res[name] = (s, nat)
    cls = drift.classify(res["snpp"][0], res["noaa20"][0])
    cls.insert(1, "baseline_window", windows["baseline_label"])
    cls.insert(2, "post_window", windows["post_label"])

    # --- national change per sensor, on the provinces measurable by both ----
    meas = cls.loc[cls["category"] != "not measurable", "province"].tolist()
    all_months = sorted(s_monthly["month"].unique())
    post = all_months[-pc["post_months"]:]
    base = [m for m in all_months if pc["baseline"][0] <= m <= pc["baseline"][1]]
    s_adj, n_adj = drift.adjusted(s_monthly, s_bg), drift.adjusted(n_monthly, n_bg)
    national = {"snpp": drift.national_change_ci(s_adj, areas, meas, base, post),
                "noaa20": drift.national_change_ci(n_adj, areas, meas, base, post)}

    # --- latest 12 months, unpinned: a separate line that moves every month --
    s_all_adj, n_all_adj = drift.adjusted(s_monthly_all, s_bg), drift.adjusted(n_monthly_all, n_bg)
    latest_post = sorted(s_monthly_all["month"].unique())[-pc["post_months"]:]
    latest = pd.DataFrame([{"sensor": k, "baseline_window": windows["baseline_label"],
                            "latest_first": latest_post[0], "latest_last": latest_post[-1],
                            **drift.national_change_ci(adj, areas, meas, base, latest_post)}
                           for k, adj in [("snpp", s_all_adj), ("noaa20", n_all_adj)]])

    # --- drift: ratio of the two sensors over the same pixels ---------------
    ratio = drift.national_ratio_series(s_adj, n_adj, areas, meas)
    ratio = ratio[ratio["area_share"] >= 0.8]  # months where most of the settled area is clean in both
    nat_trend = drift.trend_pct_per_year(ratio["month"], np.log(ratio["ratio"]))
    years = (pd.Timestamp(post[0]) + (pd.Timestamp(post[-1]) - pd.Timestamp(post[0])) / 2 -
             (pd.Timestamp(base[0]) + (pd.Timestamp(base[-1]) - pd.Timestamp(base[0])) / 2)).days / 365.25
    prov_trend = {}
    for prov in meas:
        x = s_adj[s_adj["province"] == prov].merge(n_adj[n_adj["province"] == prov], on="month")
        x = x[(x["adj_x"] > 0) & (x["adj_y"] > 0)]
        prov_trend[prov] = drift.trend_pct_per_year(x["month"], np.log(x["adj_x"] / x["adj_y"]))["pct_per_year"]
    cls["ratio_trend_pct_per_year"] = cls["province"].map(prov_trend)

    # --- stable sites --------------------------------------------------------
    common = ee_data.month_starts(n_start, end)
    sites = {}
    for name, c in [("snpp", cfg), ("noaa20", ncfg)]:
        sites[name] = stable_sites.fetch(cfg, project, c["data"]["collection"], common, q["min_nights"],
                                         q["mask_snow"], offline=a.offline)
    st = sites["snpp"].merge(sites["noaa20"], on=["site", "month"], suffixes=("_s", "_n"))
    st = st[(st["valid_mean_s"] >= 0.8) & (st["valid_mean_n"] >= 0.8)]
    rows = []
    for site, g in st.groupby("site"):
        tr = drift.trend_pct_per_year(g["month"], np.log(g["ntl_mean_s"] / g["ntl_mean_n"]))
        ch = {}
        for sfx in ("s", "n"):
            gb = g[g["month"].isin(base)].assign(cal=lambda x: x["month"].str[5:7]).set_index("cal")[f"ntl_mean_{sfx}"]
            gp = g[g["month"].isin(post)].assign(cal=lambda x: x["month"].str[5:7]).set_index("cal")[f"ntl_mean_{sfx}"]
            k = sorted(set(gb.index) & set(gp.index))
            ch[sfx] = (gp[k].mean() / gb[k].mean() - 1) * 100
        rows.append({"check": f"city core: {site}", "ratio_trend_pct_per_year": tr["pct_per_year"],
                     "ratio_trend_ci95_low": tr["ci95_low"], "ratio_trend_ci95_high": tr["ci95_high"],
                     "pct_change_snpp": ch["s"], "pct_change_noaa20": ch["n"]})
    desert = pd.DataFrame({"s": s_bg, "n": n_bg}).dropna()
    desert = desert[desert.index >= f"{n_start:%Y-%m}"]
    dfit = np.polyfit(pd.to_datetime(desert.index).year + pd.to_datetime(desert.index).month / 12,
                      desert["s"] - desert["n"], 1)
    summary = pd.DataFrame([
        {"check": "national settled light: SNPP / NOAA-20 ratio", **{f"ratio_trend_{k}": v for k, v in
         {"pct_per_year": nat_trend["pct_per_year"], "ci95_low": nat_trend["ci95_low"],
          "ci95_high": nat_trend["ci95_high"]}.items()},
         "pct_change_snpp": national["snpp"]["pct_change"], "pct_change_noaa20": national["noaa20"]["pct_change"],
         "implied_drift_over_window_pct": ((1 + nat_trend["pct_per_year"] / 100) ** years - 1) * 100},
        *rows,
        {"check": "desert background: SNPP minus NOAA-20 (nW/cm²/sr per year)",
         "ratio_trend_pct_per_year": dfit[0]},
    ])

    proc, out = REPO_ROOT / cfg["paths"]["processed"], REPO_ROOT / cfg["paths"]["out"]
    cls.to_csv(proc / "provinces_settled_change_two_satellites.csv", index=False)
    events.add_outage_flag(n_monthly_all).to_csv(proc / "provinces_settled_monthly_noaa20.csv", index=False)  # built-up >= main threshold
    n_bgraw.to_csv(proc / "background_monthly_noaa20.csv", index=False)
    ratio.to_csv(proc / "drift_national_ratio_monthly.csv", index=False)
    summary.to_csv(proc / "drift_summary.csv", index=False)
    latest.to_csv(proc / "national_latest.csv", index=False)  # not part of analysis-v1; same provinces and rules
    g = provinces.load_boundaries(cfg)
    plotting.category_map(g, cls, windows, thr, str(out / "provinces_change_map_settled.png"))
    plotting.category_bars(cls, national, windows, thr, str(out / "provinces_change_bars_settled.png"))

    # --- report --------------------------------------------------------------
    print(f"\nWindows: {windows['baseline_label']} vs {windows['post_label']} ({years:.2f} years apart)")
    for k, lab in [("snpp", "Suomi NPP"), ("noaa20", "NOAA-20")]:
        n = national[k]
        print(f"National settled light, {lab}: {n['pct_change']:+.1f}% [{n['ci95_low']:+.1f}, {n['ci95_high']:+.1f}]"
              f" ({len(meas)} provinces)")
    print(f"SNPP/NOAA-20 ratio trend: {nat_trend['pct_per_year']:+.2f}%/yr [{nat_trend['ci95_low']:+.2f}, "
          f"{nat_trend['ci95_high']:+.2f}] over {nat_trend['n_years']} years -> implied relative drift over the "
          f"window {summary.iloc[0]['implied_drift_over_window_pct']:+.1f}%")
    for r in rows:
        print(f"  {r['check']:22s} ratio trend {r['ratio_trend_pct_per_year']:+.2f}%/yr "
              f"[{r['ratio_trend_ci95_low']:+.2f}, {r['ratio_trend_ci95_high']:+.2f}]; change SNPP "
              f"{r['pct_change_snpp']:+.1f}%, NOAA-20 {r['pct_change_noaa20']:+.1f}%")
    print(f"  desert background SNPP-NOAA20 trend: {dfit[0]:+.4f} nW/cm²/sr per year "
          f"(mean difference {(desert['s'] - desert['n']).mean():+.3f})")
    print("\nCategories:", cls["category"].value_counts().to_dict())
    cols = ["province", "category", "pct_change_snpp", "ci95_low_snpp", "ci95_high_snpp", "pct_change_noaa20",
            "ci95_low_noaa20", "ci95_high_noaa20", "abs_change_adj_snpp", "lit_light_change_snpp",
            "share_of_national_added_light_snpp", "ratio_trend_pct_per_year"]
    with pd.option_context("display.width", 250, "display.max_columns", 20):
        print(cls[cols].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
