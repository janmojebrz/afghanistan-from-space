#!/usr/bin/env python3
"""Split light growth into expansion (dark pixels becoming lit) and
intensification (already-lit pixels getting brighter), for Herat, Balkh and
Kabul provinces, per satellite. One small Earth Engine job per satellite.

Per pixel, over the WHOLE province (new construction after 2020 is outside
the GHSL 2020 settled mask), for the baseline window (Aug 2020-Jul 2021) and
the post window (latest 12 months in the saved settled CSVs):
  window mean = mean over months of (monthly clean median - that month's
  desert background), pixel kept if valid in >= 9 months of BOTH windows.
Lit = window mean >= T nW/cm2/sr (T = 0.5, 1.0, 2.0). The change in total
light (radiance x km2) is split into:
  newly lit   (dark -> lit), already lit (lit -> lit), switched off
  (lit -> dark) and dark -> dark (noise), each also inside / outside the
  2020 settled mask (GHSL built-up >= 5%).

    python scripts/decompose_growth.py            # fetches (cached in data/raw/ee_cache/decomposition.json)
    python scripts/decompose_growth.py --offline
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import ee_data, provinces, satellites, settled  # noqa: E402
from pipeline.config import REPO_ROOT, load_config  # noqa: E402

PROVS = ["Herat", "Balkh", "Kabul"]
THRESH = [0.5, 1.0, 2.0]
CACHE = REPO_ROOT / "data/raw/ee_cache/decomposition.json"
PROC = REPO_ROOT / "data/processed"


def windows(cfg):
    m = pd.read_csv(PROC / "provinces_settled_monthly_noaa20.csv", usecols=["month"])["month"]
    months = sorted(m.unique())
    b0, b1 = cfg["provinces"]["baseline"]
    base = [x for x in months if b0 <= x <= b1]
    months = [x for x in months if not cfg["provinces"].get("post_end") or x <= cfg["provinces"]["post_end"]]
    post = months[-cfg["provinces"]["post_months"]:]
    return base, post


def background(name):
    f = "background_monthly.csv" if name == "snpp" else "background_monthly_noaa20.csv"
    bg = pd.read_csv(PROC / f)
    return bg.pivot(index="month", columns="box", values="ntl_median").mean(axis=1)


def fetch(cfg, project, name, c, base, post):
    import ee
    ee_data.init_ee(project)
    q = cfg["quality"]
    stack_fn, proj = ee_data.make_stack_fn(ee, c["data"]["collection"], c["data"]["band"], q["min_nights"],
                                           q["mask_snow"])
    bg = background(name)

    def window(months):
        imgs = [stack_fn(f"{m}-01")[0].select("ntl").subtract(float(bg[m])) for m in months]
        col = ee.ImageCollection.fromImages(imgs)
        return col.mean(), col.count()

    bmean, bcount = window(base)
    pmean, pcount = window(post)
    ok = bcount.gte(9).And(pcount.gte(9))
    bmean, pmean = bmean.updateMask(ok), pmean.updateMask(ok)
    km2 = ee.Image.pixelArea().divide(1e6)
    mask = settled._settled_masks(ee, cfg, proj)["b05"]
    bands = [km2.updateMask(ok).rename("valid_km2"), km2.rename("all_km2"),
             bmean.multiply(km2).rename("base_light"), pmean.multiply(km2).rename("post_light")]
    d = pmean.subtract(bmean).multiply(km2)
    for t in THRESH:
        tag = f"t{int(t * 10):02d}"
        lb, lp = bmean.gte(t), pmean.gte(t)
        cls = {"newly_lit": lb.Not().And(lp), "already_lit": lb.And(lp), "switched_off": lb.And(lp.Not()),
               "dark": lb.Not().And(lp.Not())}
        for k, cm in cls.items():
            for where, wm in [("in", mask), ("out", mask.Not())]:
                bands.append(d.updateMask(cm.And(wm)).rename(f"{tag}_{k}_{where}"))
                bands.append(km2.updateMask(ok).updateMask(cm.And(wm)).rename(f"{tag}_{k}_{where}_km2"))
    img = ee.Image.cat(bands)
    g = provinces.load_boundaries(cfg)
    fc = ee.FeatureCollection(json.loads(g[g["province"].isin(PROVS)][["province", "geometry"]].to_json()))
    out = img.reduceRegions(collection=fc, reducer=ee.Reducer.sum(), crs=proj, tileScale=4)
    with ee.profilePrinting():
        info = ee_data.with_retry(lambda: out.map(lambda f: f.setGeometry(None)).getInfo())
    return [dict(f["properties"], sensor=name) for f in info["features"]]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    cfg = load_config()
    base, post = windows(cfg)
    key = {"base": base, "post": post, "thresholds": THRESH, "provinces": PROVS}
    rows = None
    if CACHE.exists():
        c = json.loads(CACHE.read_text())
        if c.get("key") == key:
            rows = c["rows"]
    if rows is None:
        if a.offline:
            sys.exit("Not cached; run without --offline.")
        rows = []
        for name, c in [("snpp", cfg), ("noaa20", satellites.noaa20_cfg(cfg))]:
            print(f"Fetching {name} ...", flush=True)
            rows += fetch(cfg, cfg["project_id"], name, c, base, post)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps({"key": key, "rows": rows}))

    out = []
    for r in rows:
        total = r["post_light"] - r["base_light"]
        for t in THRESH:
            tag = f"t{int(t * 10):02d}"
            rec = {"sensor": r["sensor"], "province": r["province"], "lit_threshold": t,
                   "base_light": r["base_light"], "post_light": r["post_light"], "change": total,
                   "pct_change": total / r["base_light"] * 100,
                   "valid_area_share": r["valid_km2"] / r["all_km2"]}
            for k in ["newly_lit", "already_lit", "switched_off", "dark"]:
                v_in, v_out = r.get(f"{tag}_{k}_in", 0) or 0, r.get(f"{tag}_{k}_out", 0) or 0
                rec[f"{k}"] = v_in + v_out
                rec[f"{k}_share"] = (v_in + v_out) / total
                rec[f"{k}_outside_2020_mask"] = v_out
                rec[f"{k}_km2"] = (r.get(f"{tag}_{k}_in_km2", 0) or 0) + (r.get(f"{tag}_{k}_out_km2", 0) or 0)
            lit = rec["newly_lit"] + rec["already_lit"] + rec["switched_off"]
            rec["lit_change"] = lit  # change excluding dark->dark pixels (background noise over empty land)
            for k in ["newly_lit", "already_lit", "switched_off"]:
                rec[f"{k}_share_of_lit_change"] = rec[k] / lit
            rec["newly_lit_outside_2020_mask_share"] = rec["newly_lit_outside_2020_mask"] / rec["newly_lit"]
            rec["outside_2020_mask_share"] = sum(r.get(f"{tag}_{k}_out", 0) or 0
                                                for k in ["newly_lit", "already_lit", "switched_off", "dark"]) / total
            out.append(rec)
    df = pd.DataFrame(out)
    df.insert(2, "baseline_window", f"{base[0]}..{base[-1]}")
    df.insert(3, "post_window", f"{post[0]}..{post[-1]}")
    df.to_csv(PROC / "growth_decomposition.csv", index=False)
    cols = ["sensor", "province", "lit_threshold", "base_light", "lit_change", "newly_lit", "already_lit",
            "switched_off", "newly_lit_share_of_lit_change", "already_lit_share_of_lit_change",
            "newly_lit_outside_2020_mask_share", "newly_lit_km2", "dark"]
    with pd.option_context("display.width", 250):
        print(df[cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
