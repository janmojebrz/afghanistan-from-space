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


# --------------------------------------------------------------------------- #
# Two-satellite category figures
# --------------------------------------------------------------------------- #
CATEGORY_COLORS = {
    "measurable brighter": "#2a78d6",
    "measurable darker": "#eb6834",
    "no clear change": "#a3a29d",
    "not measurable": "#e6e5e1",
}


def _category_note(windows, threshold):
    return ("Sources: NASA Black Marble VNP46A2 (Suomi NPP) and VJ146A2 (NOAA-20), Collection 2, via Google Earth Engine; "
            "geoBoundaries gbOpen AFG ADM1; GHSL 2020 built-up.\nSettled pixels only (built-up ≥ "
            f"{threshold:.0%}), monthly dark-sky background subtracted per satellite, {windows['baseline_label']} vs "
            f"{windows['post_label']} on calendar months clean in both windows.\nBrighter/darker only when the 95% "
            "intervals of both satellites exclude zero.")


def category_map(g, cls, windows, threshold, path: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.patheffects as pe
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    d = g.merge(cls[["province", "category", "pct_change_snpp"]], on="province", how="left")
    fig, ax = plt.subplots(figsize=(11, 8.6))
    for cat, color in CATEGORY_COLORS.items():
        sub = d[d["category"] == cat]
        if len(sub):
            sub.plot(ax=ax, facecolor=color, edgecolor="white", linewidth=0.8,
                     hatch="////" if cat == "not measurable" else None)
    nudge = {"Kapisa": (-0.12, 0.10), "Laghman": (0.12, -0.04)}
    for _, r in d.iterrows():
        pt = r.geometry.representative_point()
        dx, dy = nudge.get(r["province"], (0, 0))
        meas = r["category"] != "not measurable"
        txt = f"{r['province']}\n{r['pct_change_snpp']:+.0f}%" if meas else r["province"]
        ax.annotate(txt, (pt.x + dx, pt.y + dy), ha="center", va="center", fontsize=6.5,
                    color=INK if meas else MUTED, fontweight="bold" if meas else "normal",
                    path_effects=[pe.withStroke(linewidth=2, foreground="white")])
    ax.set_axis_off()
    ax.set_aspect(1 / 0.82)
    counts = cls["category"].value_counts()
    ax.legend(handles=[Patch(facecolor=c, edgecolor=MUTED, lw=0.5, hatch="////" if k == "not measurable" else None,
                             label=f"{k[0].upper() + k[1:]} ({counts.get(k, 0)})")
                       for k, c in CATEGORY_COLORS.items()],
              loc="lower left", frameon=False, fontsize=9, title="Both satellites agree?", title_fontsize=9)
    ax.set_title("Lights in settled areas: which provinces changed since the year before August 2021",
                 loc="left", fontsize=13, fontweight="bold", color=INK)
    fig.text(0.01, 0.01, _category_note(windows, threshold) + " Map labels: % change measured by Suomi NPP.",
             fontsize=6.8, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.02, right=0.98, top=0.94, bottom=0.10)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def category_bars(cls, national, windows, threshold, path: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    meas = cls[cls["category"] != "not measurable"].sort_values("pct_change_snpp")
    nm = cls[cls["category"] == "not measurable"].sort_values("province", ascending=False)
    rows = list(nm.itertuples()) + list(meas.itertuples())
    n_nm = len(nm)
    y = range(len(rows))

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 10.5), sharey=True, gridspec_kw={"width_ratios": [1.35, 1]})
    for i, r in enumerate(rows):
        color = CATEGORY_COLORS[r.category]
        if r.category == "not measurable":
            a1.text(0, i, "  not measurable", va="center", fontsize=8, color=MUTED)
            continue
        a1.barh(i, r.pct_change_snpp, color=color, height=0.62)
        a1.plot([r.ci95_low_snpp, r.ci95_high_snpp], [i + 0.13, i + 0.13], color=INK, lw=1)
        a1.plot([r.ci95_low_noaa20, r.ci95_high_noaa20], [i - 0.13, i - 0.13], color=INK, lw=1, ls=(0, (2, 1.2)))
        a1.plot([r.pct_change_noaa20], [i - 0.13], marker="|", color=INK, ms=6)
        hi = max(r.pct_change_snpp, r.ci95_high_snpp, r.ci95_high_noaa20)
        lo = min(r.pct_change_snpp, r.ci95_low_snpp, r.ci95_low_noaa20)
        v = r.pct_change_snpp
        a1.text(hi + 6 if v >= 0 else lo - 6, i, f"{v:+.0f}%", va="center", ha="left" if v >= 0 else "right",
                fontsize=8, color=INK)
        a2.barh(i, r.lit_light_change_snpp, color=color, height=0.62)
        lv = r.lit_light_change_snpp
        a2.text(lv + (25 if lv >= 0 else -25), i, f"{lv:+,.0f}", va="center", ha="left" if lv >= 0 else "right",
                fontsize=8, color=INK)
    for ax in (a1, a2):
        ax.axvline(0, color=INK, lw=0.8)
        if n_nm:
            ax.axhline(n_nm - 0.5, color=GRID, lw=1)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    a1.set_yticks(list(y), [r.province for r in rows], fontsize=9)
    for t in a1.get_yticklabels()[:n_nm]:
        t.set_color(MUTED)
    a1.set_ylim(-0.7, len(rows) - 0.3)
    xmax = max(max(r.ci95_high_snpp, r.ci95_high_noaa20) for r in rows if r.category != "not measurable")
    xmin = min(min(r.ci95_low_snpp, r.ci95_low_noaa20) for r in rows if r.category != "not measurable")
    a1.set_xlim(min(xmin, 0) * 1.15 - 45, xmax * 1.12 + 20)
    lmax = max(r.lit_light_change_snpp for r in rows if r.category != "not measurable")
    lmin = min(r.lit_light_change_snpp for r in rows if r.category != "not measurable")
    a2.set_xlim(min(lmin, 0) * 1.35 - 150, lmax * 1.3)
    a1.set_xlabel("% change (bar: Suomi NPP; solid line: its 95% interval;\ndashed line and tick: NOAA-20 interval "
                  "and estimate)", color=INK, fontsize=9)
    a2.set_xlabel("Added light, Suomi NPP (nW/cm²/sr × km² of settled area)", color=INK, fontsize=9)
    a1.set_title("Percent change", loc="left", fontsize=10, color=INK)
    a2.set_title("Absolute change: who adds the most light", loc="left", fontsize=10, color=INK)
    fig.suptitle("Lights in settled areas by province, Suomi NPP vs NOAA-20", x=0.01, ha="left", fontsize=13,
                 fontweight="bold", color=INK)
    from matplotlib.patches import Patch
    a2.legend(handles=[Patch(facecolor=c, label=k[0].upper() + k[1:]) for k, c in CATEGORY_COLORS.items()
                       if k != "not measurable"], loc="lower right", frameon=False, fontsize=8)
    fig.text(0.01, 0.005, _category_note(windows, threshold) +
             f"  National: Suomi NPP {national['snpp']['pct_change']:+.0f}%, NOAA-20 {national['noaa20']['pct_change']:+.0f}%.",
             fontsize=6.5, color=MUTED, va="bottom")
    fig.subplots_adjust(left=0.11, right=0.98, top=0.93, bottom=0.11, wspace=0.05)
    fig.savefig(path, dpi=200)
    plt.close(fig)
