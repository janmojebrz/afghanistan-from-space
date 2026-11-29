"""Dark-sky background: monthly radiance over uninhabited desert.

Province means in thinly populated provinces are dominated by the background
of unlit pixels (airglow, residual noise), which drifts over the years (it
tracks the ~11-year solar cycle). This module measures that background each
month as the median radiance over desert reference boxes, keeping only pixels
the GHSL 2020 settlement model classes as very low density rural (SMOD 11), using the
same monthly composite as everything else. Results are cached per run key.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date

import pandas as pd

from . import ee_data
from .config import REPO_ROOT


def _key(cfg: dict, min_nights: int, mask_snow: bool) -> str:
    spec = {"collection": cfg["data"]["collection"], "band": cfg["data"]["band"],
            "min_nights": min_nights, "mask_snow": mask_snow,
            "boxes": cfg["background"]["boxes"], "smod": cfg["areas"]["kabul_urban"]["collection"], "smod_class": 11}
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]


def fetch(cfg: dict, project: str, months: list[date], min_nights: int, mask_snow: bool,
          offline: bool = False) -> pd.DataFrame:
    import ee

    bc = cfg["background"]
    cache = REPO_ROOT / bc["cache_file"]
    key = _key(cfg, min_nights, mask_snow)
    done = {}
    if cache.exists():
        c = json.loads(cache.read_text())
        if c.get("key") == key:
            done = {r["month"] + "|" + r["box"]: r for r in c["rows"]}
    todo = [m for m in months if any(f"{m:%Y-%m}|{b}" not in done for b in bc["boxes"])]
    print(f"Background: {len(months) - len(todo)} months cached, {len(todo)} to fetch")
    if todo and offline:
        raise SystemExit(f"Background not cached for {len(todo)} months. Run without --offline.")
    if todo:
        ee_data.init_ee(project)
        stack_fn, proj = ee_data.make_stack_fn(ee, cfg["data"]["collection"], cfg["data"]["band"],
                                               min_nights, mask_snow)
        smod = (ee.ImageCollection(cfg["areas"]["kabul_urban"]["collection"])
                .filterDate("2020-01-01", "2021-01-01").first().select("smod_code"))
        uninhabited = smod.eq(11)  # 11 = very low density rural (10 = water)
        boxes = {name: ee.Geometry.Rectangle(b) for name, b in bc["boxes"].items()}
        reducer = ee.Reducer.median().combine(ee.Reducer.mean(), sharedInputs=True).combine(
            ee.Reducer.count(), sharedInputs=True)

        def monthly(m: date):
            stack, _, start = stack_fn(m.isoformat())
            ntl = stack.select("ntl").updateMask(uninhabited.reproject(proj))
            return ee.FeatureCollection([
                ee.Feature(None, ntl.reduceRegion(reducer=reducer, geometry=g, crs=proj, maxPixels=1e9,
                                                  tileScale=2)).set({"box": name, "month": start.format("YYYY-MM")})
                for name, g in boxes.items()])

        for i in range(0, len(todo), 12):
            batch = todo[i:i + 12]
            print(f"  {batch[0]:%Y-%m}..{batch[-1]:%Y-%m}", flush=True)
            fc = ee.FeatureCollection([monthly(m) for m in batch]).flatten()
            info = ee_data.with_retry(lambda fc=fc: fc.getInfo())
            for f in info["features"]:
                r = f["properties"]
                done[r["month"] + "|" + r["box"]] = r
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"key": key, "rows": list(done.values())}))
    df = pd.DataFrame(list(done.values()))
    return df[df["month"].isin([f"{m:%Y-%m}" for m in months])].sort_values(["box", "month"])


def monthly_background(df: pd.DataFrame) -> pd.Series:
    """Background per month = mean of the boxes' median radiance."""
    return df.pivot(index="month", columns="box", values="ntl_median").mean(axis=1).rename("background")
