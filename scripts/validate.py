#!/usr/bin/env python3
"""Validation from saved CSVs only (no Earth Engine):

1. GDP check: World Bank constant-price GDP vs annual national settled light
   from both satellites (indexed 2020 = 100); correlation before 2021 and a
   test of whether the pre-2021 light-GDP relationship holds afterwards.
2. Outage check: do documented power-import cuts (data/raw/events/
   power_events.csv) show up as dips in monthly settled light?
3. Herat and Balkh deep dive.

    python scripts/validate.py              # uses data/raw/worldbank/ if present, else downloads it
    python scripts/validate.py --no-download

Outputs: data/processed/national_light_annual.csv, gdp_vs_light.csv,
outage_detectability.csv, herat_balkh_summary.csv;
out/gdp_vs_light.png, out/herat_balkh_monthly.png
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import events as ev  # noqa: E402
from pipeline.config import REPO_ROOT, load_config  # noqa: E402

PROC = REPO_ROOT / "data/processed"
OUT = REPO_ROOT / "out"
WB_DIR = REPO_ROOT / "data/raw/worldbank"
WB_URL = "https://api.worldbank.org/v2/country/AFG/indicator/NY.GDP.MKTP.KD?format=json&per_page=100"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SNPP_C, NOAA_C, GDP_C = "#2a78d6", "#1baf7a", "#191919"


# --------------------------------------------------------------------------- #
def load_sensor(name: str, thr: float):
    if name == "snpp":
        m = pd.read_csv(PROC / "provinces_settled_monthly.csv")
        m = m[m["built_threshold"] == thr].drop(columns="built_threshold")
        bg = pd.read_csv(PROC / "background_monthly.csv")
    else:
        m = pd.read_csv(PROC / "provinces_settled_monthly_noaa20.csv")
        bg = pd.read_csv(PROC / "background_monthly_noaa20.csv")
    bg = bg.pivot(index="month", columns="box", values="ntl_median").mean(axis=1)
    m["adj"] = m["mean"].where(~m["low_coverage"]) - m["month"].map(bg)
    return m


def annual_national(m: pd.DataFrame, areas: pd.Series, provinces: list[str]) -> pd.DataFrame:
    """Annual national settled light = Σ settled_km2 × (annual mean of clean,
    background-adjusted monthly means). Province-years with < 9 clean months
    are reported; the year is flagged if they hold > 5% of settled area."""
    d = m[m["province"].isin(provinces)].copy()
    d["year"] = d["month"].str[:4].astype(int)
    g = d.groupby(["province", "year"]).agg(adj=("adj", "mean"), n_clean=("adj", "count"),
                                           n_months=("month", "count")).reset_index()
    g["light"] = g["adj"] * g["province"].map(areas)
    g["thin"] = g["n_clean"] < 9
    tot = areas[provinces].sum()
    out = g.groupby("year").apply(lambda x: pd.Series({
        "light": x["light"].sum(min_count=1), "n_months": x["n_months"].max(),
        "thin_area_share": x.loc[x["thin"], "province"].map(areas).sum() / tot}), include_groups=False)
    out = out.reset_index()
    # A year counts only if provinces holding >= 95% of settled area have >= 9 clean months.
    out["usable"] = out["thin_area_share"] <= 0.05
    out.loc[~out["usable"], "light"] = np.nan
    return out


def gdp_series(download: bool) -> pd.DataFrame:
    f = WB_DIR / "AFG_NY.GDP.MKTP.KD.json"
    if not f.exists():
        if not download:
            sys.exit(f"Missing {f}; run without --no-download.")
        WB_DIR.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(WB_URL, timeout=60) as r:
            f.write_bytes(r.read())
    meta, rows = json.loads(f.read_text())
    d = pd.DataFrame([{"year": int(r["date"]), "gdp": r["value"]} for r in rows]).dropna()
    d.attrs["lastupdated"] = meta.get("lastupdated")
    return d.sort_values("year").reset_index(drop=True)


def corr(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~np.isnan(x) & ~np.isnan(y)
    return (np.corrcoef(x[ok], y[ok])[0, 1] if ok.sum() >= 3 else np.nan), int(ok.sum())


# --------------------------------------------------------------------------- #
def gdp_check(snpp_y, noaa_y, gdp, out_png):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = gdp.merge(snpp_y[["year", "light", "n_months"]].rename(columns={"light": "light_snpp", "n_months": "months_snpp"}),
                  on="year", how="outer").merge(
        noaa_y[["year", "light", "n_months"]].rename(columns={"light": "light_noaa20", "n_months": "months_noaa20"}),
        on="year", how="outer").sort_values("year")
    d = d[d["year"] >= 2012].reset_index(drop=True)
    for c in ["gdp", "light_snpp", "light_noaa20"]:
        base = d.loc[d["year"] == 2020, c]
        d[c + "_idx"] = d[c] / base.iloc[0] * 100 if len(base) and base.notna().iloc[0] else np.nan
    full = d["months_snpp"].fillna(0) >= 12  # complete calendar years only for statistics

    pre = d[(d["year"] <= 2020) & full & d["gdp"].notna()]
    r_lvl, n_lvl = corr(pre["gdp"], pre["light_snpp"])
    g = d[full & d["gdp"].notna()].copy()
    g["dg"], g["dl"] = np.log(g["gdp"]).diff(), np.log(g["light_snpp"]).diff()
    g.loc[g["year"].diff() != 1, ["dg", "dl"]] = np.nan
    gp = g[g["year"] <= 2020]
    r_gr, n_gr = corr(gp["dg"], gp["dl"])
    pre_n = d[(d["year"] <= 2020) & (d["months_noaa20"].fillna(0) >= 12) & d["gdp"].notna()]
    r_n, n_n = corr(pre_n["gdp"], pre_n["light_noaa20"])

    # Sensitivity: after the 2012-14 drawdown of international forces (2015-2020 only).
    p15 = pre[pre["year"] >= 2015]
    r15, n15 = corr(p15["gdp"], p15["light_snpp"])
    g15 = gp[gp["year"] >= 2016]
    r15g, n15g = corr(g15["dg"], g15["dl"])
    # After 2021: compare changes directly (a pre-2021 regression is meaningless when r < 0).
    def chg(c, y0, y1):
        v0, v1 = d.loc[d["year"] == y0, c], d.loc[d["year"] == y1, c]
        return (v1.iloc[0] / v0.iloc[0] - 1) * 100 if len(v0) and len(v1) and v0.notna().iloc[0] and v1.notna().iloc[0] else np.nan
    stats = {"r_levels_pre": r_lvl, "n_levels_pre": n_lvl, "r_growth_pre": r_gr, "n_growth_pre": n_gr,
             "r_levels_2015_2020": r15, "n_levels_2015_2020": n15, "r_growth_2016_2020": r15g, "n_growth_2016_2020": n15g,
             "r_levels_pre_noaa20": r_n, "n_levels_pre_noaa20": n_n}
    for y0, y1 in [(2020, 2022), (2022, 2024), (2020, 2024), (2024, 2025)]:
        for c in ["gdp", "light_snpp", "light_noaa20"]:
            stats[f"chg_{c}_{y0}_{y1}"] = chg(c, y0, y1)

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(d["year"], d["gdp_idx"], color=GDP_C, lw=2.2, marker="o", ms=5, label="GDP, constant 2015 US$ (World Bank)")
    ax.plot(d["year"], d["light_snpp_idx"], color=SNPP_C, lw=2, marker="o", ms=5,
            label="Settled light, Suomi NPP")
    ax.plot(d["year"], d["light_noaa20_idx"], color=NOAA_C, lw=2, marker="s", ms=5, label="Settled light, NOAA-20")
    part = d[(d["months_snpp"].fillna(12) < 12)]
    for _, r in part.iterrows():
        ax.annotate(f"{int(r['months_snpp'])} months", (r["year"], r["light_snpp_idx"]), xytext=(0, 9),
                    textcoords="offset points", ha="center", fontsize=8, color=MUTED)
    ax.axhline(100, color=MUTED, lw=0.8, ls=":")
    ax.axvline(2021.62, color=MUTED, lw=1, ls="--")
    ax.text(2021.68, d[["gdp_idx", "light_snpp_idx"]].max().max(), "Aug 2021", fontsize=9, color=MUTED, va="top")
    ax.set_ylabel("Index, 2020 = 100", color=INK)
    ax.set_xticks(range(2012, int(d["year"].max()) + 1))
    ax.grid(axis="y", color=GRID)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower left", fontsize=9)
    ax.set_title("Afghanistan: GDP vs nighttime light in settled areas", loc="left", fontsize=13,
                 fontweight="bold", color=INK)
    fig.text(0.01, 0.01, "Light: Σ over the 30 measurable provinces of settled km² × annual mean of clean, "
             "background-adjusted monthly radiance (GHSL built-up ≥ 5%). GDP: World Bank WDI NY.GDP.MKTP.KD "
             f"(updated {gdp.attrs.get('lastupdated')}).\n2012 Suomi NPP covers Apr–Dec; 2026 covers Jan–Oct "
             "(partial years excluded from statistics). NOAA-20 has usable data from Sep 2019, so its first full year is 2020.", fontsize=7, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.92, bottom=0.14)
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
    return d, stats


# --------------------------------------------------------------------------- #
def outage_check(snpp: pd.DataFrame, noaa: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """For each flagged (event, province, month): adjusted mean vs expected =
    mean of the same calendar month in the two years before and after (clean,
    unflagged months only); z = log deviation / province's normal sd of that
    log deviation (all unflagged months)."""
    pm = ev.province_months(events)
    rows = []
    for name, m in [("snpp", snpp), ("noaa20", noaa)]:
        m = ev.add_outage_flag(m, events)
        m = m[m["adj"] > 0].copy()
        m["y"], m["cal"] = m["month"].str[:4].astype(int), m["month"].str[5:7]
        m["lv"] = np.log(m["adj"])
        clean = m[~m["outage_flag"]]
        lut = clean.set_index(["province", "y", "cal"])["lv"]

        def expected(p, y, c):
            vals = [lut.get((p, y + k, c)) for k in (-2, -1, 1, 2)]
            vals = [v for v in vals if v is not None and not np.isnan(v)]
            return np.mean(vals) if len(vals) >= 2 else np.nan

        m["exp"] = [expected(p, y, c) for p, y, c in zip(m["province"], m["y"], m["cal"])]
        m["dev0"] = m["lv"] - m["exp"]
        # Remove the local level: subtract the median seasonal deviation of unflagged
        # months within +-3 months, so a whole year above/below trend is not an "outage".
        m = m.sort_values(["province", "month"])
        m["t"] = pd.PeriodIndex(m["month"], freq="M").astype("int64")
        loc = []
        for prov, g in m.groupby("province", sort=False):
            ref = g[~g["outage_flag"]]
            for t in g["t"]:
                w = ref[(abs(ref["t"] - t) <= 3) & (ref["t"] != t)]["dev0"].dropna()
                loc.append(w.median() if len(w) >= 2 else np.nan)
        m["dev"] = m["dev0"] - np.array(loc)
        sd = m[~m["outage_flag"]].groupby("province")["dev"].std()
        for _, r in pm.iterrows():
            hit = m[(m["province"] == r["province"]) & (m["month"] == r["month"])]
            base = {"sensor": name, "event_id": r["event_id"], "province": r["province"], "month": r["month"]}
            if hit.empty or np.isnan(hit["dev"].iloc[0]):
                rows.append({**base, "status": "no clean data or no comparison months"})
                continue
            h = hit.iloc[0]
            rows.append({**base, "status": "ok", "observed": h["adj"], "expected": np.exp(h["exp"]),
                         "deviation_pct": (np.exp(h["dev"]) - 1) * 100,
                         "z": h["dev"] / sd.get(r["province"], np.nan)})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
def herat_balkh(snpp, noaa, events, out_png, key_date):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    summ = []
    for ax, prov in zip(axes, ["Herat", "Balkh"]):
        for name, m, c in [("Suomi NPP", snpp, SNPP_C), ("NOAA-20", noaa, NOAA_C)]:
            s = m[m["province"] == prov].set_index(pd.to_datetime(m.loc[m["province"] == prov, "month"]))["adj"]
            ax.plot(s.index, s, color=c, lw=0.9, alpha=0.45)
            r12 = s.rolling(12, min_periods=9).mean()
            ax.plot(r12.index, r12, color=c, lw=2.2, label=f"{name} (thin: monthly; thick: 12-month mean)")
            # growth summaries on annual means of clean months
            a = s.groupby(s.index.year).mean()
            def cagr(y0, y1):
                return ((a.get(y1) / a.get(y0)) ** (1 / (y1 - y0)) - 1) * 100 if a.get(y0) and a.get(y1) else np.nan
            summ.append({"province": prov, "sensor": name,
                         "annual_2012": a.get(2012), "annual_2016": a.get(2016), "annual_2019": a.get(2019),
                         "annual_2020": a.get(2020), "annual_2021": a.get(2021), "annual_2022": a.get(2022),
                         "annual_2023": a.get(2023), "annual_2025": a.get(2025),
                         "growth_2012_2020_pct_per_yr": cagr(2012, 2020) if name == "Suomi NPP" else np.nan,
                         "growth_2016_2020_pct_per_yr": cagr(2016, 2020) if name == "Suomi NPP" else np.nan,
                         "growth_2022_2025_pct_per_yr": cagr(2022, 2025)})
        ax.axvline(pd.Timestamp(key_date), color=MUTED, lw=1, ls="--")
        ax.text(pd.Timestamp(key_date), 0.98, " 15 Aug 2021", transform=ax.get_xaxis_transform(), fontsize=8,
                color=MUTED, va="top")
        e = events[events["provinces_flagged"].fillna("").str.split(";").apply(lambda l: prov in l)]
        for _, r in e.drop_duplicates(["start"]).iterrows():
            ax.axvspan(r["start"], max(r["end"], r["start"] + pd.Timedelta(days=12)), color="#eb6834", alpha=0.25, lw=0)
            ax.text(r["start"], 0.02, r["event_id"], transform=ax.get_xaxis_transform(), fontsize=7,
                    color="#b24a1f", rotation=90, va="bottom", ha="right")
        ax.set_ylabel("Settled-area radiance\n(nW/cm²/sr, background-adjusted)", color=INK)
        ax.set_title(prov, loc="left", fontsize=11, fontweight="bold", color=INK)
        ax.grid(axis="y", color=GRID)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(frameon=False, loc="upper left", fontsize=8)
    axes[1].xaxis.set_major_locator(mdates.YearLocator())
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.suptitle("Herat and Balkh: lights in settled areas, monthly", x=0.01, ha="left", fontsize=13,
                 fontweight="bold", color=INK)
    fig.text(0.01, 0.01, "Shaded orange: documented power-supply events affecting the province "
             "(data/raw/events/power_events.csv). Gaps: low-coverage months.\nGHSL built-up ≥ 5% pixels; "
             "monthly dark-sky background subtracted per satellite. NOAA-20 usable from Sep 2019.",
             fontsize=7, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.1, right=0.98, top=0.92, bottom=0.10, hspace=0.18)
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
    return pd.DataFrame(summ)


# --------------------------------------------------------------------------- #
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--no-download", action="store_true")
    a = p.parse_args()
    cfg = load_config()
    thr = cfg["settled"]["main_threshold"]
    cls = pd.read_csv(PROC / "provinces_settled_change_two_satellites.csv")
    meas = cls.loc[cls["category"] != "not measurable", "province"].tolist()
    areas = cls.set_index("province")["settled_km2"]
    snpp, noaa = load_sensor("snpp", thr), load_sensor("noaa20", thr)
    events = ev.load()

    sy, ny = annual_national(snpp, areas, meas), annual_national(noaa, areas, meas)
    nat = sy.add_suffix("_snpp").rename(columns={"year_snpp": "year"}).merge(
        ny.add_suffix("_noaa20").rename(columns={"year_noaa20": "year"}), on="year", how="left")
    nat.to_csv(PROC / "national_light_annual.csv", index=False)
    gdp = gdp_series(not a.no_download)
    d, st = gdp_check(sy, ny, gdp, OUT / "gdp_vs_light.png")
    d.to_csv(PROC / "gdp_vs_light.csv", index=False)

    oc = outage_check(snpp, noaa, events)
    oc.to_csv(PROC / "outage_detectability.csv", index=False)
    hb = herat_balkh(snpp, noaa, events, OUT / "herat_balkh_monthly.png", cfg["dates"]["key_date"])
    hb.to_csv(PROC / "herat_balkh_summary.csv", index=False)

    pd.set_option("display.width", 250)
    print(f"GDP years: {gdp['year'].min()}-{gdp['year'].max()} (World Bank updated {gdp.attrs.get('lastupdated')})")
    print("Thin province-years (>5% of settled area with <9 clean months):",
          sy.loc[sy["thin_area_share"] > 0.05, ["year", "thin_area_share"]].round(3).to_dict("records"),
          ny.loc[ny["thin_area_share"] > 0.05, ["year", "thin_area_share"]].round(3).to_dict("records"))
    print({k: round(v, 3) for k, v in st.items()})
    print(d[["year", "gdp_idx", "light_snpp_idx", "light_noaa20_idx"]].round(1).to_string(index=False))
    ok = oc[oc["status"] == "ok"]
    print(f"\nOutage province-months: {len(oc) // 2} per sensor; with data: SNPP {(ok.sensor == 'snpp').sum()}, "
          f"NOAA-20 {(ok.sensor == 'noaa20').sum()}; z < -2: SNPP {((ok.sensor == 'snpp') & (ok.z < -2)).sum()}, "
          f"NOAA-20 {((ok.sensor == 'noaa20') & (ok.z < -2)).sum()}")
    print(ok.pivot_table(index=["event_id", "province", "month"], columns="sensor",
                         values=["deviation_pct", "z"]).round(1).to_string())
    print("\n", hb.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
