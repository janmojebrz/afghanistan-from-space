"""Night-light map frames for the website.

Each monthly frame is the analysis composite (VNP46A2 DNB_BRDF_Corrected_NTL,
Mandatory_Quality_Flag <= 1, cloud bits 6-7 <= 1, Snow_Flag == 0, >= 3 clean
nights, per-pixel median), minus that month's dark-sky background
(data/processed/background_monthly.csv), masked to settled pixels (GHSL 2020
built-up >= 5%, the analysis mask) and clipped to Afghanistan. Exported on the
native 15 arc-second grid (no upsampling) as int16 GeoTIFF: radiance x 100
(nW/cm2/sr), -1 = no data (not settled, or < 3 clean nights).

Quarterly frames (used before 2021) are the per-pixel median of the clean
monthly frames of the quarter, computed locally from the monthly GeoTIFFs.

    python -m pipeline.ntl_frames                # fetch months not yet downloaded
    python -m pipeline.ntl_frames --months 2026-10 --profile   # pilot
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from datetime import date

import pandas as pd

from . import ee_data, provinces
from .config import REPO_ROOT, load_config, parse_month

OUT = REPO_ROOT / "data/raw/ntl_frames"
MANIFEST = OUT / "manifest.json"
RES = 1 / 240  # 15 arc-seconds, the VNP46A2 native grid
BBOX = (60.45, 29.35, 74.95, 38.55)  # Afghanistan, snapped to the native grid below


def grid():
    x0 = math.floor(BBOX[0] / RES) * RES
    y1 = math.ceil(BBOX[3] / RES) * RES
    w = round((BBOX[2] - x0) / RES) + 1
    h = round((y1 - BBOX[1]) / RES) + 1
    return {"dimensions": {"width": w, "height": h},
            "affineTransform": {"scaleX": RES, "shearX": 0, "translateX": x0,
                                "shearY": 0, "scaleY": -RES, "translateY": y1},
            "crsCode": "EPSG:4326"}


def export_mask(ee, cfg, proj, afg, gr):
    """GHSL 2020 built-up fraction on the native grid, in 2x2 tiles (one request is too large)."""
    f = OUT / "settled_mask.tif"
    if f.exists():
        return
    import numpy as np
    import rasterio
    from rasterio.io import MemoryFile
    sc = cfg["settled"]
    built = (ee.ImageCollection(sc["collection"]).filterDate(f"{sc['year']}-01-01", f"{sc['year'] + 1}-01-01")
             .first().select(sc["band"]).divide(10000)
             .reduceResolution(reducer=ee.Reducer.mean(), maxPixels=1024).reproject(proj))
    img = built.multiply(1000).round().clip(afg).unmask(0, False).toInt16()
    W, H = gr["dimensions"]["width"], gr["dimensions"]["height"]
    full = np.zeros((H, W), dtype="int16")
    xs, ys = [0, W // 2, W], [0, H // 2, H]
    for i in range(2):
        for j in range(2):
            t = json.loads(json.dumps(gr))
            t["dimensions"] = {"width": xs[i + 1] - xs[i], "height": ys[j + 1] - ys[j]}
            t["affineTransform"]["translateX"] += xs[i] * RES
            t["affineTransform"]["translateY"] -= ys[j] * RES
            data = ee_data.with_retry(lambda t=t: ee.data.computePixels(
                {"expression": img, "fileFormat": "GEO_TIFF", "grid": t}))
            with MemoryFile(data) as mf, mf.open() as src:
                full[ys[j]:ys[j + 1], xs[i]:xs[i + 1]] = src.read(1)
            print(f"  mask tile {i},{j} done", flush=True)
    a = gr["affineTransform"]
    tr = rasterio.transform.Affine(a["scaleX"], 0, a["translateX"], 0, a["scaleY"], a["translateY"])
    with rasterio.open(f, "w", driver="GTiff", width=W, height=H, count=1, dtype="int16", crs="EPSG:4326",
                       transform=tr, compress="deflate") as dst:
        dst.write(full, 1)
    print(f"  settled mask saved: {(full >= 50).sum():,} pixels with built-up >= 5%")


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"frames": {}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--months", nargs="*", help="YYYY-MM list (default: all from config start to latest complete)")
    p.add_argument("--profile", action="store_true")
    p.add_argument("--workers", type=int, default=6)
    a = p.parse_args()

    import ee
    cfg = load_config()
    q = cfg["quality"]
    ee_data.init_ee(cfg["project_id"])
    collection, band = cfg["data"]["collection"], cfg["data"]["band"]
    if a.months:
        months = [parse_month(m) for m in a.months]
    else:
        last = ee_data.latest_complete_month(ee, collection)
        months = ee_data.month_starts(parse_month(cfg["dates"]["start"]), last)
    bg = pd.read_csv(REPO_ROOT / "data/processed/background_monthly.csv")
    bg = bg.pivot(index="month", columns="box", values="ntl_median").mean(axis=1)

    OUT.mkdir(parents=True, exist_ok=True)
    man = load_manifest()
    todo = [m for m in months if f"{m:%Y-%m}" not in man["frames"]]
    print(f"{len(months)} months requested, {len(months) - len(todo)} already downloaded, {len(todo)} to fetch")
    if not todo:
        return

    stack_fn, proj = ee_data.make_stack_fn(ee, collection, band, q["min_nights"], q["mask_snow"])
    g = provinces.load_boundaries(cfg)
    afg = ee.Geometry(json.loads(g.dissolve().simplify(0.01).to_json())["features"][0]["geometry"])
    gr = grid()
    export_mask(ee, cfg, proj, afg, gr)

    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()

    def one(m):
        ms = f"{m:%Y-%m}"
        if ms not in bg.index:
            print(f"  {ms}: no background value, skipped"); return
        img = (stack_fn(m.isoformat())[0].select("ntl").subtract(float(bg[ms]))
               .max(0).multiply(100).round()
               .clip(afg).unmask(-1, False).toInt16())
        t = time.time()
        req = {"expression": img, "fileFormat": "GEO_TIFF", "grid": gr}
        if a.profile:
            with ee.profilePrinting():
                data = ee_data.with_retry(lambda: ee.data.computePixels(req))
        else:
            data = ee_data.with_retry(lambda: ee.data.computePixels(req))
        f = OUT / f"{ms}.tif"
        f.write_bytes(data)
        entry = {
            "period": ms, "kind": "month", "file": f.name, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "collection": collection, "band": band,
            "date_range": [f"{m:%Y-%m}-01", f"{(m.replace(day=28) + pd.Timedelta(days=4)).replace(day=1):%Y-%m-%d}"],
            "background_subtracted": round(float(bg[ms]), 6),
            "mask": "applied at tiling: settled_mask.tif (GHSL 2020 built-up >= 5%)",
            "scale": "int16 = nW/cm2/sr x 100; -1 = no data", "seconds": round(time.time() - t, 1),
            "downloaded": date.today().isoformat(),
        }
        with lock:
            man["frames"][ms] = entry
            MANIFEST.write_text(json.dumps(man, indent=1))
        print(f"  {ms}: {len(data) / 1e6:.1f} MB in {time.time() - t:.0f}s", flush=True)

    # Several requests in parallel: each frame is one synchronous request of a few minutes.
    with ThreadPoolExecutor(max_workers=1 if a.profile else a.workers) as pool:
        list(pool.map(one, todo))


if __name__ == "__main__":
    main()
