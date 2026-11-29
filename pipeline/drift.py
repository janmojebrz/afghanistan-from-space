"""Sensor-drift checks and the two-satellite classification.

Suomi NPP (VNP46A2) and NOAA-20 (VJ146A2) carry independent VIIRS
instruments with separate calibration. If the brightening came from one
sensor drifting, the ratio SNPP / NOAA-20 over the same settled pixels would
trend; if both see the same change, the ratio stays flat. (Identical drift in
both is not ruled out by the ratio; the stable city cores give a check on that.)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

# two-sided 95% t quantiles by degrees of freedom
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
        10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 20: 2.086, 30: 2.042}


def _t95(df: int) -> float:
    return _T95.get(df, _T95[max(k for k in _T95 if k <= df)] if df > 1 else 12.706)


def trend_pct_per_year(dates: pd.Series, log_ratio: pd.Series) -> dict:
    """OLS of annual means of log(ratio) on year -> % per year with 95% CI.
    Annual means avoid treating autocorrelated months as independent."""
    d = pd.DataFrame({"year": pd.to_datetime(dates).dt.year, "y": log_ratio}).dropna()
    a = d.groupby("year")["y"].mean()
    if len(a) < 3:
        return {"pct_per_year": np.nan, "ci95_low": np.nan, "ci95_high": np.nan, "n_years": len(a)}
    x = a.index.to_numpy(float)
    y = a.to_numpy()
    X = np.column_stack([np.ones_like(x), x - x.mean()])
    beta, res, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    s2 = resid @ resid / (len(y) - 2)
    se = np.sqrt(s2 / ((x - x.mean()) ** 2).sum())
    t = _t95(len(y) - 2)
    f = lambda b: (np.exp(b) - 1) * 100  # noqa: E731
    return {"pct_per_year": f(beta[1]), "ci95_low": f(beta[1] - t * se), "ci95_high": f(beta[1] + t * se),
            "n_years": len(a)}


def adjusted(monthly: pd.DataFrame, background: pd.Series) -> pd.DataFrame:
    d = monthly.copy()
    d["adj"] = d["mean"].where(~d["low_coverage"]) - d["month"].map(background)
    return d


def national_ratio_series(a: pd.DataFrame, b: pd.DataFrame, areas: pd.Series, provinces: list[str]) -> pd.DataFrame:
    """Per month: Σ area × adjusted mean over provinces clean in BOTH sensors that month."""
    m = a[a["province"].isin(provinces)].merge(
        b[b["province"].isin(provinces)], on=["province", "month"], suffixes=("_a", "_b"))
    m = m.dropna(subset=["adj_a", "adj_b"])
    m["w"] = m["province"].map(areas)
    g = m.groupby("month").apply(lambda x: pd.Series({
        "light_a": (x["adj_a"] * x["w"]).sum(), "light_b": (x["adj_b"] * x["w"]).sum(),
        "n_provinces": len(x), "area_share": x["w"].sum() / areas[provinces].sum()}), include_groups=False)
    g = g.reset_index()
    g["ratio"] = g["light_a"] / g["light_b"]
    return g


def national_change_ci(adj: pd.DataFrame, areas: pd.Series, provinces: list[str], base: list[str],
                       post: list[str], n_boot: int = 2000, seed: int = 0) -> dict:
    """National % change in Σ area × adjusted mean over paired calendar months,
    with a bootstrap over calendar months (same months for every province)."""
    d = adj[adj["province"].isin(provinces)].copy()
    d["cal"] = d["month"].str[5:7]
    B = d[d["month"].isin(base)].pivot(index="province", columns="cal", values="adj")
    P = d[d["month"].isin(post)].pivot(index="province", columns="cal", values="adj")
    cols = sorted(set(B.columns) & set(P.columns))
    B, P = B.reindex(index=provinces, columns=cols), P.reindex(index=provinces, columns=cols)
    pair = B.notna() & P.notna()
    Bv, Pv = B.where(pair).to_numpy(), P.where(pair).to_numpy()
    w = areas.reindex(provinces).to_numpy()

    def nat(idx):
        with np.errstate(invalid="ignore"):
            bm, pm = np.nanmean(Bv[:, idx], axis=1), np.nanmean(Pv[:, idx], axis=1)
        ok = ~np.isnan(bm) & ~np.isnan(pm)
        return ((pm[ok] * w[ok]).sum() / (bm[ok] * w[ok]).sum() - 1) * 100

    est = nat(np.arange(len(cols)))
    rng = np.random.default_rng(seed)
    draws = [nat(rng.integers(0, len(cols), len(cols))) for _ in range(n_boot)]
    return {"pct_change": est, "ci95_low": np.nanpercentile(draws, 2.5), "ci95_high": np.nanpercentile(draws, 97.5),
            "base_light": np.nansum(np.nanmean(Bv, axis=1) * w), "post_light": np.nansum(np.nanmean(Pv, axis=1) * w)}


def classify(snpp: pd.DataFrame, noaa: pd.DataFrame) -> pd.DataFrame:
    """Combine the two sensors' province summaries and assign a category."""
    cols = ["province", "status", "n_paired_months", "baseline_mean_adj", "post_mean_adj", "abs_change_adj",
            "lit_light_change", "pct_change", "ci95_low", "ci95_high"]
    s = snpp[~snpp["province"].str.startswith("NATIONAL")]
    n = noaa[~noaa["province"].str.startswith("NATIONAL")]
    keep = ["province", "settled_pixels", "settled_km2"]
    m = s[keep + cols[1:]].merge(n[cols], on="province", suffixes=("_snpp", "_noaa20"))

    def cat(r):
        if r["status_snpp"] != "ok" or r["status_noaa20"] != "ok":
            return "not measurable"
        if r["ci95_low_snpp"] > 0 and r["ci95_low_noaa20"] > 0:
            return "measurable brighter"
        if r["ci95_high_snpp"] < 0 and r["ci95_high_noaa20"] < 0:
            return "measurable darker"
        return "no clear change"

    m["category"] = m.apply(cat, axis=1)
    meas = m["category"] != "not measurable"
    tot = m.loc[meas, "lit_light_change_snpp"].sum()
    m["share_of_national_added_light_snpp"] = np.where(meas, m["lit_light_change_snpp"] / tot, np.nan)
    order = {"measurable brighter": 0, "no clear change": 1, "measurable darker": 2, "not measurable": 3}
    m = m.sort_values(["category", "pct_change_snpp"], key=lambda c: c.map(order) if c.name == "category" else -c)
    return m.reset_index(drop=True)
