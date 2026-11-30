#!/usr/bin/env python3
"""Why did lights grow faster than GDP after 2022? Saved CSVs and public data only.

1. Electricity supply (Ember via Our World in Data; DABS figures reported in
   the press) vs annual national settled light.
2. WFP retail prices (wheat flour, diesel) in Herat, Mazar-i-Sharif and Kabul
   vs each city's monthly settled light.
(The expansion vs intensification split is scripts/decompose_growth.py.)

    python scripts/explain_growth.py

Inputs: data/raw/energy/owid-energy-data.csv, data/raw/wfp/wfp_food_prices_afg.csv,
data/processed/national_light_annual.csv, provinces_settled_monthly*.csv, background_monthly*.csv
Outputs: data/raw/energy/electricity_supply.csv, data/processed/supply_vs_light.csv,
data/processed/prices_vs_light.csv, out/supply_vs_light.png, out/prices_vs_light.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from validate import load_sensor  # noqa: E402

from pipeline.config import REPO_ROOT  # noqa: E402

PROC, OUT, RAW = REPO_ROOT / "data/processed", REPO_ROOT / "out", REPO_ROOT / "data/raw"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SNPP_C, NOAA_C = "#2a78d6", "#1baf7a"
OWID_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
EMBER_URL = "https://ember-energy.org/data/yearly-electricity-data/"
WFP_URL = ("https://data.humdata.org/dataset/a246cbac-42d5-47b2-ba75-ac66f69e83de/resource/"
           "03e6ce5d-03a2-4e60-8d04-afa39c5972f4/download/wfp_food_prices_afg.csv")
# Press-reported DABS / partner figures, each checked on the page (energy volumes only).
REPORTED = [
    {"year": "2023/24 (Afghan year 1402)", "source_country": "all imports", "gwh": 5760,
     "source_url": "https://www.newscentralasia.net/2024/05/09/afghanistan-to-increase-electricity-imports-from-neighboring-countries/",
     "source_doc": "nCa, 9 May 2024, citing DABS via TOLOnews",
     "notes": "Same article: 2024 import target 6,700 GWh; 1402 spending USD 105m Uzbekistan, 71m Tajikistan, 64m Turkmenistan, 48m Iran (money, not energy)"},
    {"year": "2023", "source_country": "Uzbekistan", "gwh": 1820,
     "source_url": "https://jamestown.org/uzbekistan-strengthens-energy-partnership-with-afghanistan/",
     "source_doc": "Jamestown Foundation, Eurasia Daily Monitor, 28 Oct 2025", "notes": ""},
]
CITIES = {"Herat": ["Hirat"], "Balkh": ["Mazar", "Balkh"], "Kabul": ["Kabul"]}  # province -> WFP market(s)
CITY_LABEL = {"Herat": "Herat", "Balkh": "Mazar-i-Sharif (Balkh)", "Kabul": "Kabul"}


def supply_table() -> pd.DataFrame:
    d = pd.read_csv(RAW / "energy/owid-energy-data.csv")
    a = d[(d["country"] == "Afghanistan") & (d["year"] >= 2012)].set_index("year")
    rows = []
    for col, label in [("electricity_demand", "total supply (demand)"), ("net_elec_imports", "net imports"),
                       ("electricity_generation", "domestic generation"), ("hydro_electricity", "domestic: hydro"),
                       ("fossil_electricity", "domestic: fossil"), ("solar_electricity", "domestic: solar")]:
        for y, v in a[col].dropna().items():
            rows.append({"year": str(y), "source_country": label, "gwh": v * 1000, "source_url": OWID_URL,
                         "source_doc": f"Our World in Data energy dataset, column {col}; underlying source Ember "
                                       f"Yearly Electricity Data (2026) {EMBER_URL}", "notes": ""})
    t = pd.concat([pd.DataFrame(rows), pd.DataFrame(REPORTED)], ignore_index=True)
    t.to_csv(RAW / "energy/electricity_supply.csv", index=False)
    return a


def supply_vs_light(a: pd.DataFrame):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    nat = pd.read_csv(PROC / "national_light_annual.csv").set_index("year")
    d = pd.DataFrame({"supply": a["electricity_demand"], "imports": a["net_elec_imports"],
                      "domestic": a["electricity_generation"],
                      "light_snpp": nat["light_snpp"].where(nat["n_months_snpp"] >= 12),
                      "light_noaa20": nat["light_noaa20"].where(nat["n_months_noaa20"] >= 12)})
    d = d[d.index >= 2012]
    idx = d / d.loc[2020] * 100
    out = d.join(idx.add_suffix("_idx"))
    out.to_csv(PROC / "supply_vs_light.csv")

    fig, ax = plt.subplots(figsize=(10, 6))
    for c, lab, col, ls, mk in [("supply", "Electricity supply, total (Ember)", INK, "-", "o"),
                                ("imports", "Net electricity imports (Ember)", "#6250d6", "--", "o"),
                                ("domestic", "Domestic generation (Ember)", "#eda100", ":", "o"),
                                ("light_snpp", "Settled light, Suomi NPP", SNPP_C, "-", "o"),
                                ("light_noaa20", "Settled light, NOAA-20", NOAA_C, "-", "s")]:
        ax.plot(idx.index, idx[c], color=col, ls=ls, lw=2, marker=mk, ms=4.5, label=lab)
    ax.axhline(100, color=MUTED, lw=0.8, ls=":")
    ax.axvline(2021.62, color=MUTED, lw=1, ls="--")
    ax.text(2021.68, ax.get_ylim()[1], "Aug 2021", fontsize=9, color=MUTED, va="top")
    ax.set_xticks(range(2012, int(idx.index.max()) + 1))
    ax.set_ylabel("Index, 2020 = 100", color=INK)
    ax.grid(axis="y", color=GRID)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=3, fontsize=9)
    ax.set_title("Electricity supply vs nighttime light in settled areas", loc="left", fontsize=13,
                 fontweight="bold", color=INK)
    fig.text(0.01, 0.01, "Electricity: Ember Yearly Electricity Data via Our World in Data (annual, TWh; to 2024). "
             "Light: annual settled light, complete calendar years only (2025 light shown; no supply data yet).",
             fontsize=7, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.92, bottom=0.22)
    fig.savefig(OUT / "supply_vs_light.png", dpi=200)
    plt.close(fig)
    return out


def wfp_prices() -> pd.DataFrame:
    d = pd.read_csv(RAW / "wfp/wfp_food_prices_afg.csv", low_memory=False)
    d = d[d["date"].astype(str).str[:1] != "#"]
    d = d[(d["date"] >= "2019-01-01") & (d["pricetype"] == "Retail")]
    keep = {"Wheat flour (low quality)": "wheat_flour", "Fuel (diesel)": "diesel"}
    d = d[d["commodity"].isin(keep)]
    rows = []
    for prov, markets in CITIES.items():
        s = d[d["market"].isin(markets)].copy()
        s["province"] = prov
        rows.append(s)
    p = pd.concat(rows)
    p["item"] = p["commodity"].map(keep)
    p["month"] = p["date"].str[:7]
    p["price"], p["usdprice"] = p["price"].astype(float), p["usdprice"].astype(float)
    # Mazar market ends Apr 2020 and continues as "Balkh" (Nahr-e Shahi, ~6 km away) from May 2020.
    return p.groupby(["province", "item", "month"]).agg(price_afn=("price", "mean"), price_usd=("usdprice", "mean"),
                                                         markets=("market", lambda x: "+".join(sorted(set(x))))).reset_index()


def prices_vs_light(prices: pd.DataFrame):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    snpp, noaa = load_sensor("snpp", 0.05), load_sensor("noaa20", 0.05)
    rows, corr_rows = [], []
    fig, axes = plt.subplots(3, 2, figsize=(13, 9), sharex=True)
    for i, prov in enumerate(CITIES):
        lt = {}
        for name, m in [("snpp", snpp), ("noaa20", noaa)]:
            s = m[m["province"] == prov].set_index("month")["adj"]
            s = s[s.index >= "2018-01"]
            lt[name] = s
        L = pd.DataFrame(lt)
        P = prices[prices["province"] == prov].pivot(index="month", columns="item", values="price_afn")
        U = prices[prices["province"] == prov].pivot(index="month", columns="item", values="price_usd")
        D = L.join(P, how="outer").join(U.add_suffix("_usd"), how="outer")
        D = D[D.index >= "2019-01"]
        D.insert(0, "province", prov)
        rows.append(D.reset_index())
        # correlation of 12-month log changes (light: 12-month mean to smooth; prices monthly)
        Ls = L.rolling(12, min_periods=9).mean()
        for lname in ["snpp", "noaa20"]:
            for item in ["wheat_flour", "diesel"]:
                x = np.log(Ls[lname]).diff(12)
                y = np.log(D[item]).diff(12).reindex(x.index) if item in D else None
                if y is None:
                    continue
                ok = x.notna() & y.notna()
                r = np.corrcoef(x[ok], y[ok])[0, 1] if ok.sum() > 6 else np.nan
                corr_rows.append({"province": prov, "light": lname, "price": item, "r_12m_change": r, "n_months": int(ok.sum())})
        t = pd.to_datetime(D.index)
        a1, a2 = axes[i]
        for name, col in [("snpp", SNPP_C), ("noaa20", NOAA_C)]:
            v = D[name]
            base = v[(D.index >= "2020-01") & (D.index <= "2020-12")].mean()
            a1.plot(t, v / base * 100, color=col, lw=0.8, alpha=0.4)
            a1.plot(t, (v.rolling(12, min_periods=9).mean()) / base * 100, color=col, lw=2,
                    label="Suomi NPP" if name == "snpp" else "NOAA-20")
        for item, col, lab in [("wheat_flour", "#eb6834", "Wheat flour (low quality), AFN/kg"),
                               ("diesel", "#6250d6", "Diesel, AFN/litre")]:
            if item in D:
                v = D[item]
                base = v[(D.index >= "2020-05") & (D.index <= "2020-12")].mean()
                a2.plot(t, v / base * 100, color=col, lw=1.8, label=lab)
        for ax in (a1, a2):
            ax.axvline(pd.Timestamp("2021-08-15"), color=MUTED, lw=1, ls="--")
            ax.axhline(100, color=MUTED, lw=0.6, ls=":")
            ax.grid(axis="y", color=GRID)
            ax.spines[["top", "right"]].set_visible(False)
        a1.set_ylabel(CITY_LABEL[prov], color=INK, fontsize=10, fontweight="bold")
        if i == 0:
            a1.set_title("Settled light (2020 = 100; thick: 12-month mean)", loc="left", fontsize=10, color=INK)
            a2.set_title("Retail prices, WFP (May–Dec 2020 = 100)", loc="left", fontsize=10, color=INK)
            a1.legend(frameon=False, fontsize=8, loc="upper left")
            a2.legend(frameon=False, fontsize=8, loc="upper left")
    axes[-1][0].xaxis.set_major_locator(mdates.YearLocator())
    axes[-1][0].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.suptitle("City lights and local prices", x=0.01, ha="left", fontsize=13, fontweight="bold", color=INK)
    fig.text(0.01, 0.005, "Prices: WFP via HDX (wfp_food_prices_afg.csv), retail, markets Hirat, Kabul, and Mazar "
             "(to Apr 2020) then Balkh/Nahr-e Shahi (from May 2020). Wheat-flour series start May 2020. "
             "Dashed line: 15 Aug 2021.", fontsize=7, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.92, bottom=0.07, hspace=0.12, wspace=0.12)
    fig.savefig(OUT / "prices_vs_light.png", dpi=200)
    plt.close(fig)
    out = pd.concat(rows, ignore_index=True)
    out.to_csv(PROC / "prices_vs_light.csv", index=False)
    return out, pd.DataFrame(corr_rows)


def main():
    a = supply_table()
    s = supply_vs_light(a)
    prices = wfp_prices()
    pv, corr = prices_vs_light(prices)
    pd.set_option("display.width", 250)
    print(s[[c for c in s.columns if c.endswith("_idx")]].round(1).to_string())
    for y0, y1 in [(2020, 2022), (2022, 2024)]:
        print(f"{y0}->{y1}: " + ", ".join(f"{c} {(s.loc[y1, c] / s.loc[y0, c] - 1) * 100:+.1f}%"
                                          for c in ["supply", "imports", "domestic", "light_snpp", "light_noaa20"]))
    print("\nPrice series coverage:")
    print(prices.groupby(["province", "item"]).agg(first=("month", "min"), last=("month", "max"), n=("month", "size"),
                                                   markets=("markets", lambda x: ",".join(sorted(set(x))))).to_string())
    print("\nCorrelation of 12-month changes (light 12-month mean vs price):")
    print(corr.round(2).to_string(index=False))
    # price levels at key dates
    k = prices[prices["month"].isin(["2020-12", "2021-07", "2021-12", "2022-06", "2022-12", "2023-12",
                                     "2024-12", "2025-12", "2026-10"])]
    print(k.pivot_table(index=["province", "item"], columns="month", values="price_afn").round(1).to_string())


if __name__ == "__main__":
    main()
