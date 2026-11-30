"""Province comparisons: baseline vs latest 12 months, and year-over-year.

Background adjustment
---------------------
Every pixel carries a dark-sky background (airglow plus residual noise) that
drifts with the ~11-year solar cycle: in uninhabited desert it fell from about
0.30 nW/cm²/sr in 2012 to 0.06 in 2020 and rose to about 0.37 in 2023. Most
provinces are almost entirely dark, so their raw mean radiance is mostly
background and its % change mostly measures the solar cycle. We therefore
subtract the monthly background (pipeline/background.py) from each province
mean: adjusted mean = mean - background = lit signal per km².

Comparison
----------
- Measure: % change in the background-adjusted MEAN radiance. For a fixed
  province, mean × area is coverage-adjusted total light, so this equals the
  % change in total lit radiance. Raw sums are not used for change: they fall
  whenever coverage falls (snow, cloud).
- Seasonality: only calendar months clean (not low_coverage) in BOTH windows
  are compared (paired months). Fewer than `min_paired` -> insufficient_data.
- Signal: a % change is only meaningful if the baseline lit signal is clearly
  above noise. Provinces whose baseline adjusted mean is below `min_signal`
  are marked low_signal and not ranked (their absolute change is still given).
- Uncertainty: 95% bootstrap interval, resampling the paired months.
- The unadjusted % change is kept in the table (pct_change_unadjusted) for
  transparency; do not use it for conclusions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def window_labels(baseline: list[str], post_first: str, post_last: str) -> dict:
    fmt = lambda m: pd.Timestamp(m).strftime("%b %Y")  # noqa: E731
    return {
        "baseline": (baseline[0], baseline[1]),
        "post": (post_first, post_last),
        "baseline_label": f"{fmt(baseline[0])}–{fmt(baseline[1])}",
        "post_label": f"{fmt(post_first)}–{fmt(post_last)}",
    }


def _boot_ci(b: np.ndarray, p: np.ndarray, n_boot: int, seed: int = 0):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(b), size=(n_boot, len(b)))
    bm, pm = b[idx].mean(axis=1), p[idx].mean(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (pm / bm - 1) * 100
    return np.nanpercentile(r, 2.5), np.nanpercentile(r, 97.5)


def baseline_vs_post(monthly: pd.DataFrame, areas: pd.Series, background: pd.Series,
                     baseline: list[str], post_months: int, min_paired: int,
                     min_signal: float, n_boot: int = 2000, too_small: list[str] | None = None,
                     post_end: str | None = None):
    """`areas` weights the national total (province area, or settled area for
    the settled variant). Provinces in `too_small` get status too_small."""
    """Return (per-province summary incl. NATIONAL row, national dict, windows)."""
    if post_end:  # comparison pinned to a fixed last month (config provinces.post_end)
        monthly = monthly[monthly["month"] <= post_end]
    all_months = sorted(monthly["month"].unique())
    post = all_months[-post_months:]
    base = [m for m in all_months if baseline[0] <= m <= baseline[1]]
    windows = window_labels(baseline, post[0], post[-1])

    d = monthly.assign(clean_mean=monthly["mean"].where(~monthly["low_coverage"]))
    d["clean_adj"] = d["clean_mean"] - d["month"].map(background)
    d["cal_month"] = d["month"].str[5:7]
    rows = []
    for prov, g in d.groupby("province"):
        b = g[g["month"].isin(base)].set_index("cal_month")
        p = g[g["month"].isin(post)].set_index("cal_month")
        paired = sorted(set(b["clean_mean"].dropna().index) & set(p["clean_mean"].dropna().index))
        n = len(paired)
        braw, praw = b.loc[paired, "clean_mean"], p.loc[paired, "clean_mean"]
        badj, padj = b.loc[paired, "clean_adj"], p.loc[paired, "clean_adj"]
        base_adj, post_adj = badj.mean(), padj.mean()
        if too_small and prov in too_small:
            status = "too_small"
        elif n < min_paired:
            status = "insufficient_data"
        elif base_adj < min_signal:
            status = "low_signal"
        else:
            status = "ok"
        lo, hi = _boot_ci(badj.to_numpy(), padj.to_numpy(), n_boot) if status == "ok" else (np.nan, np.nan)
        rows.append({
            "province": prov,
            "area_km2": areas[prov],
            "n_paired_months": n,
            "baseline_mean": braw.mean(),
            "post_mean": praw.mean(),
            "baseline_mean_adj": base_adj,
            "post_mean_adj": post_adj,
            "abs_change_adj": post_adj - base_adj,
            "lit_light_change": (post_adj - base_adj) * areas[prov],
            "pct_change": (post_adj / base_adj - 1) * 100 if status == "ok" else np.nan,
            "ci95_low": lo,
            "ci95_high": hi,
            "pct_change_unadjusted": (praw.mean() / braw.mean() - 1) * 100 if n else np.nan,
            "status": status,
        })
    s = pd.DataFrame(rows)
    s["rank_brightest"] = s["pct_change"].rank(ascending=False, method="min").astype("Int64")
    order = {"ok": 0, "low_signal": 1, "insufficient_data": 2, "too_small": 3}
    s = s.sort_values(["status", "pct_change"], key=lambda c: c.map(order) if c.name == "status" else -c,
                      na_position="last").reset_index(drop=True)

    # National: coverage-adjusted total lit radiance = Σ adjusted mean × area,
    # over every province with enough paired months (faint ones included:
    # their small lights add up, and their noise averages out in the total).
    use = s[~s["status"].isin(["insufficient_data", "too_small"])]
    base_light = (use["baseline_mean_adj"] * use["area_km2"]).sum()
    post_light = (use["post_mean_adj"] * use["area_km2"]).sum()
    base_raw = (use["baseline_mean"] * use["area_km2"]).sum()
    post_raw = (use["post_mean"] * use["area_km2"]).sum()
    top = use.assign(w=use["baseline_mean_adj"] * use["area_km2"]).sort_values("w", ascending=False)
    national = {
        "pct_change": (post_light / base_light - 1) * 100,
        "pct_change_unadjusted": (post_raw / base_raw - 1) * 100,
        "n_provinces": len(use),
        "excluded": s.loc[s["status"].isin(["insufficient_data", "too_small"]), "province"].tolist(),
        "excluded_area_share": 1 - use["area_km2"].sum() / s["area_km2"].sum(),
        "kabul_share_of_baseline_light": float(top.set_index("province").loc["Kabul", "w"] / base_light)
        if "Kabul" in top["province"].values else np.nan,
        "pct_change_excl_kabul": ((post_light - (use.set_index("province").loc["Kabul", "post_mean_adj"]
                                                 * areas["Kabul"])) /
                                  (base_light - (use.set_index("province").loc["Kabul", "baseline_mean_adj"]
                                                 * areas["Kabul"])) - 1) * 100
        if "Kabul" in use["province"].values else np.nan,
    }
    nat_row = {
        "province": "NATIONAL (Σ adjusted mean × area)",
        "area_km2": use["area_km2"].sum(),
        "baseline_mean": base_raw / use["area_km2"].sum(),
        "post_mean": post_raw / use["area_km2"].sum(),
        "baseline_mean_adj": base_light / use["area_km2"].sum(),
        "post_mean_adj": post_light / use["area_km2"].sum(),
        "abs_change_adj": (post_light - base_light) / use["area_km2"].sum(),
        "lit_light_change": post_light - base_light,
        "pct_change": national["pct_change"],
        "pct_change_unadjusted": national["pct_change_unadjusted"],
        "status": f"national ({len(use)} provinces)",
    }
    s = pd.concat([s, pd.DataFrame([nat_row])], ignore_index=True)
    s.insert(1, "baseline_window", windows["baseline_label"])
    s.insert(2, "post_window", windows["post_label"])
    return s, national, windows


def year_over_year(monthly: pd.DataFrame, background: pd.Series) -> pd.DataFrame:
    """Same calendar month a year earlier; both months must be clean.
    yoy_pct uses the background-adjusted mean; yoy_pct_unadjusted the raw mean."""
    out = []
    for prov, g in monthly.groupby("province"):
        g = g.assign(date=pd.to_datetime(g["month"])).set_index("date").asfreq("MS")
        low = g["low_coverage"].astype("boolean").fillna(True)
        clean = g["mean"].where(~low)
        months = g.index.strftime("%Y-%m")
        adj = clean - pd.Series(months, index=g.index).map(background)
        out.append(pd.DataFrame({
            "province": prov,
            "month": months,
            "mean": clean.values,
            "mean_adj": adj.values,
            "mean_adj_year_earlier": adj.shift(12).values,
            "yoy_pct": ((adj / adj.shift(12) - 1) * 100).values,
            "yoy_pct_unadjusted": ((clean / clean.shift(12) - 1) * 100).values,
        }))
    return pd.concat(out, ignore_index=True)


def low_coverage_share(monthly: pd.DataFrame) -> pd.Series:
    return monthly.groupby("province")["low_coverage"].mean().sort_values(ascending=False)


def print_report(monthly, summary, national, windows, min_signal):
    s = summary[summary["status"] == "ok"]
    print(f"\nBackground-adjusted % change in mean radiance, {windows['baseline_label']} -> "
          f"{windows['post_label']} (paired clean months; 95% bootstrap CI)")
    fmt = lambda r: (f"  {r['province']:12s} {r['pct_change']:+6.1f}%  "  # noqa: E731
                     f"[{r['ci95_low']:+.0f}, {r['ci95_high']:+.0f}]  "
                     f"(baseline lit {r['baseline_mean_adj']:.3f}; unadjusted {r['pct_change_unadjusted']:+.0f}%)")
    print("Top 5 brightened:")
    for _, r in s.head(5).iterrows():
        print(fmt(r))
    print("Top 5 dimmed:")
    for _, r in s.tail(5).iloc[::-1].iterrows():
        print(fmt(r))
    print(f"Measurable (baseline lit signal >= {min_signal}): {len(s)} — brighter {(s['pct_change'] > 0).sum()}, "
          f"darker {(s['pct_change'] < 0).sum()}; "
          f"CI excludes 0: brighter {(s['ci95_low'] > 0).sum()}, darker {(s['ci95_high'] < 0).sum()}")
    ls = summary[summary["status"] == "low_signal"]
    print(f"Low signal ({len(ls)}): brighter {(ls['abs_change_adj'] > 0).sum()}, "
          f"darker {(ls['abs_change_adj'] < 0).sum()} by sign of the absolute change")
    print(f"Insufficient data: {(summary['status'] == 'insufficient_data').sum()}"
          + (f"; too small: {(summary['status'] == 'too_small').sum()}" if (summary['status'] == 'too_small').any() else ""))
    print(f"National, background-adjusted: {national['pct_change']:+.1f}% "
          f"({national['n_provinces']} provinces; Kabul = {national['kabul_share_of_baseline_light']:.0%} "
          f"of baseline lit radiance; excluding Kabul {national['pct_change_excl_kabul']:+.1f}%)")
    print(f"National, unadjusted (solar-cycle artefact): {national['pct_change_unadjusted']:+.1f}%")
    share = low_coverage_share(monthly)
    bad = share[share > 0.30]
    print(f"Provinces with >30% low-coverage months ({len(bad)}):")
    for prov, v in bad.items():
        print(f"  {prov:12s} {v:.0%}")
