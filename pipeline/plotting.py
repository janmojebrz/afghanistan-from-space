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


# --------------------------------------------------------------------------- #
# Province figures
# --------------------------------------------------------------------------- #
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BRIGHTER, DIMMER, NEUTRAL, NODATA = "#2a78d6", "#c8402b", "#f0efec", "#dcdcd8"


def _source_note(min_signal, settled=None):
    where = ("Mean radiance of quality-filtered nights" if settled is None else
             f"Mean radiance over settled pixels only (GHSL 2020 built-up ≥ {settled:.0%} of the pixel)")
    return ("Source: NASA Black Marble VNP46A2 Collection 2 via Google Earth Engine; boundaries: geoBoundaries gbOpen "
            f"AFG ADM1. {where}\nminus the monthly dark-sky background (median over uninhabited desert), compared on "
            "calendar months clean in both windows. Faint: baseline lit signal "
            f"< {min_signal} nW/cm²/sr, too close to noise for a % change.")


def _diverging_cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list(
        "dim_bright", ["#8c2415", "#d9604a", "#f2b8a8", NEUTRAL, "#a9cbf2", "#3987e5", "#104281"])


def _sym_limit(values) -> float:
    import math
    vals = [abs(v) for v in values if v == v]
    return math.ceil(max(vals) / 10) * 10 if vals else 10


def province_map(g, summary, windows, min_signal, path: str, settled=None, min_pixels=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.patheffects as pe
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    from matplotlib.patches import Patch

    d = g.merge(summary[["province", "pct_change", "status"]], on="province", how="left")
    lim = _sym_limit(d["pct_change"])
    norm = TwoSlopeNorm(vmin=-lim, vcenter=0, vmax=lim)
    cmap = _diverging_cmap()

    fig, ax = plt.subplots(figsize=(11, 8.6))
    ok = d["status"] == "ok"
    faint = d["status"].isin(["low_signal", "too_small"])
    nod = d["status"] == "insufficient_data"
    d[ok].plot(column="pct_change", cmap=cmap, norm=norm, ax=ax, edgecolor="white", linewidth=0.8)
    if faint.any():
        d[faint].plot(ax=ax, facecolor="#ecebe7", edgecolor="white", linewidth=0.8)
    if nod.any():
        d[nod].plot(ax=ax, facecolor=NODATA, edgecolor="white", linewidth=0.8, hatch="////")
    nudge = {"Kapisa": (-0.12, 0.10), "Laghman": (0.12, -0.04)}  # small neighbours whose labels collide
    for _, r in d.iterrows():
        pt = r.geometry.representative_point()
        dx, dy = nudge.get(r["province"], (0, 0))
        pt = type(pt)(pt.x + dx, pt.y + dy)
        if r["status"] == "ok":
            txt, w = f"{r['province']}\n{r['pct_change']:+.0f}%", "bold"
        else:
            txt, w = r["province"], "normal"
        ax.annotate(txt, (pt.x, pt.y), ha="center", va="center", fontsize=6.5, color=INK if w == "bold" else MUTED,
                    fontweight=w, path_effects=[pe.withStroke(linewidth=2, foreground="white")])
    ax.set_axis_off()
    ax.set_aspect(1 / 0.82)  # ~cos(34.5°): keeps shapes undistorted in lon/lat
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.035, pad=0.02, aspect=45)
    cb.set_label(f"% change in background-adjusted mean radiance, {windows['baseline_label']} → "
                 f"{windows['post_label']}   (red = dimmer, blue = brighter)", color=INK)
    cb.outline.set_visible(False)
    faint_label = "Too faint to measure" if settled is None else \
        f"Too faint, or < {min_pixels} settled pixels"
    ax.legend(handles=[Patch(facecolor="#ecebe7", edgecolor=MUTED, lw=0.5, label=faint_label),
                       Patch(facecolor=NODATA, edgecolor=MUTED, lw=0.5, hatch="////",
                             label="Insufficient clean months")],
              loc="lower left", frameon=False, fontsize=8)
    title = "Afghanistan nighttime lights by province: change since the year before August 2021"
    if settled is not None:
        title = "Lights in settled areas by province: change since the year before August 2021"
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=INK)
    fig.text(0.01, 0.01, _source_note(min_signal, settled), fontsize=6.8, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.95, bottom=0.10)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def province_bars(summary, national, windows, path: str, min_signal: float = 0.1, settled=None,
                  min_pixels=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    s = summary[~summary["province"].str.startswith("NATIONAL")].copy()
    ok = s[s["status"] == "ok"].sort_values("pct_change")
    other = s[s["status"] != "ok"].sort_values(["status", "province"], ascending=[False, False])
    labels = list(other["province"]) + list(ok["province"])
    n_other = len(other)
    vals = list(ok["pct_change"])
    span = max([abs(v) for v in vals] + [abs(x) for x in ok["ci95_low"]] + [abs(x) for x in ok["ci95_high"]])

    fig, ax = plt.subplots(figsize=(9, 10.5))
    for i, (_, r) in enumerate(other.iterrows()):
        why = {"low_signal": "too faint to measure", "insufficient_data": "insufficient clean months",
               "too_small": f"fewer than {min_pixels} settled pixels"}[r["status"]]
        ax.text(0, i, f"  {why}", va="center", fontsize=8, color=MUTED)
    for j, (_, r) in enumerate(ok.iterrows()):
        i = n_other + j
        v = r["pct_change"]
        ax.barh(i, v, color=BRIGHTER if v > 0 else DIMMER, height=0.7)
        ax.plot([r["ci95_low"], r["ci95_high"]], [i, i], color=INK, lw=0.9)
        x = max(v, r["ci95_high"]) if v >= 0 else min(v, r["ci95_low"])
        ax.text(x + (span * 0.02 if v >= 0 else -span * 0.02), i, f"{v:+.0f}%", va="center",
                ha="left" if v >= 0 else "right", fontsize=8, color=INK)
    ax.axvline(0, color=INK, lw=0.8)
    if n_other:
        ax.axhline(n_other - 0.5, color=GRID, lw=1)
    nat = national["pct_change"]
    ax.plot([nat, nat], [n_other - 0.5, len(labels) - 0.5], color=MUTED, lw=1, ls="--")
    ax.text(nat, len(labels) - 0.45, f"National {nat:+.0f}%", fontsize=8, color=MUTED, va="bottom", ha="left")
    ax.set_yticks(range(len(labels)), labels, fontsize=9)
    for t in ax.get_yticklabels()[:n_other]:
        t.set_color(MUTED)
    ax.set_ylim(-0.7, len(labels) + 0.6)
    lo = min(list(ok["ci95_low"]) + vals + [0])
    ax.set_xlim(lo * 1.35 - span * 0.12 if min(vals + [0]) < 0 else -span * 0.15, span * 1.3)
    ax.set_xlabel(f"% change in background-adjusted mean radiance, {windows['baseline_label']} → "
                  f"{windows['post_label']}\n(bars: estimate; lines: 95% bootstrap interval)", color=INK)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    title = "Nighttime lights by province, ranked" if settled is None else \
        "Lights in settled areas by province, ranked"
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=INK, pad=14)
    fig.text(0.01, 0.005, _source_note(min_signal, settled), fontsize=6, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.17, right=0.97, top=0.95, bottom=0.11)
    fig.savefig(path, dpi=200)
    plt.close(fig)
