"""Charts."""

from __future__ import annotations

import pandas as pd


def plot(df: pd.DataFrame, path: str, settings: str, labels: dict, key_date: str,
         key_date_label: str, base_year: int = 2019):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    key = pd.Timestamp(key_date)
    blue, orange, ink, muted, grid = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": muted, "axes.labelcolor": ink,
                         "xtick.color": muted, "ytick.color": muted})

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 2], "hspace": 0.12})

    u = df[df["aoi"] == "kabul_urban"].set_index("date")
    ok = u["quality"] == "ok"
    ax1.plot(u.index, u["mean_radiance_clean"], color=blue, lw=1, alpha=0.55)
    ax1.scatter(u.index[ok], u["mean_radiance"][ok], s=18, color=blue, zorder=3,
                label="Monthly value (good coverage)")
    low = u["quality"] == "low_coverage"
    if low.any():
        ax1.scatter(u.index[low], u["mean_radiance"][low], s=22, facecolors="white",
                    edgecolors=blue, lw=1.2, zorder=3, label="Low coverage (excluded)")
    ax1.plot(u.index, u["rolling12_mean"], color=ink, lw=2, label="12-month trailing mean")
    ax1.set_ylabel("Area mean of pixel monthly\nmedians (nW/cm²/sr)")
    ax1.set_title("Kabul nighttime lights, monthly", loc="left", fontsize=14,
                  fontweight="bold", color=ink, pad=24)

    for name, color in [("kabul_urban", blue), ("kabul_province", orange)]:
        g = df[df["aoi"] == name].set_index("date")
        ax2.plot(g.index, g["index_2019_100"], color=color, lw=2, label=labels[name])
    ax2.axhline(100, color=muted, lw=0.8, ls=":")
    ax2.set_ylabel(f"12-month mean\n({base_year} average = 100)")

    for ax in (ax1, ax2):
        ax.axvline(key, color=muted, lw=1, ls="--")
        ax.grid(axis="y", color=grid, lw=0.8)
        ax.spines[["top", "right"]].set_visible(False)
    ax1.annotate(f"{key:%-d %b %Y}\n{key_date_label}", xy=(key, 1), xycoords=("data", "axes fraction"),
                 xytext=(4, -4), textcoords="offset points", va="top", fontsize=9, color=muted)
    ax1.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, 1.0), ncol=3, fontsize=9)
    ax2.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, 1.0), ncol=2, fontsize=9)
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    fig.text(0.01, 0.01,
             "Source: NASA Black Marble VNP46A2 Collection 2 via Google Earth Engine. Per-pixel median of "
             "quality-filtered nights (cloud, poor-quality and snow masked), not gap-filled.\n"
             f"Urban area = GHSL 2020 urban centre; province = FAO GAUL 2025. {settings}",
             fontsize=7.5, color=muted, va="bottom")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.92, bottom=0.11)
    fig.savefig(path, dpi=200)
    plt.close(fig)
