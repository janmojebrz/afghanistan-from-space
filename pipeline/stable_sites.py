"""Stable-site series for the drift check: mean radiance over the lit cores
of mature cities outside Afghanistan, per satellite, same monthly composite.
Cities change too, so these are supporting evidence; the main drift test is
the ratio between the two satellites over the same Afghan settled pixels."""

from __future__ import annotations

import hashlib
import json
from datetime import date

import pandas as pd

from . import ee_data
from .config import REPO_ROOT


def fetch(cfg: dict, project: str, collection: str, months: list[date], min_nights: int,
          mask_snow: bool, offline: bool = False) -> pd.DataFrame:
    sc = cfg["stable_sites"]
    spec = {"collection": collection, "band": cfg["data"]["band"], "min_nights": min_nights,
            "mask_snow": mask_snow, "sites": sc["sites"], "radius_m": sc["radius_m"]}
    key = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
    cache = REPO_ROOT / sc["cache_dir"] / f"{collection.replace('/', '_')}.json"
    rows = {}
    if cache.exists():
        c = json.loads(cache.read_text())
        if c.get("key") == key:
            rows = {r["month"] + "|" + r["site"]: r for r in c["rows"]}
    todo = [m for m in months if any(f"{m:%Y-%m}|{s}" not in rows for s in sc["sites"])]
    print(f"Stable sites {collection}: {len(months) - len(todo)} months cached, {len(todo)} to fetch")
    if todo and offline:
        raise SystemExit("Stable sites not cached. Run without --offline.")
    if todo:
        import ee
        ee_data.init_ee(project)
        stack_fn, proj = ee_data.make_stack_fn(ee, collection, cfg["data"]["band"], min_nights, mask_snow)
        geoms = {s: ee.Geometry.Point(xy).buffer(sc["radius_m"]) for s, xy in sc["sites"].items()}
        reducer = ee_data.mean_sum_reducer(ee)

        def monthly(m: date):
            stack, _, start = stack_fn(m.isoformat())
            return ee.FeatureCollection([
                ee.Feature(None, stack.select(["ntl", "valid"]).reduceRegion(
                    reducer=reducer, geometry=g, crs=proj, maxPixels=1e8)).set(
                    {"site": s, "month": start.format("YYYY-MM")})
                for s, g in geoms.items()])

        for i in range(0, len(todo), 24):
            batch = todo[i:i + 24]
            print(f"  {batch[0]:%Y-%m}..{batch[-1]:%Y-%m}", flush=True)
            fc = ee.FeatureCollection([monthly(m) for m in batch]).flatten()
            for f in ee_data.with_retry(lambda fc=fc: fc.getInfo())["features"]:
                r = f["properties"]
                rows[r["month"] + "|" + r["site"]] = r
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"key": key, "rows": list(rows.values())}))
    df = pd.DataFrame(list(rows.values()))
    return df[df["month"].isin([f"{m:%Y-%m}" for m in months])].sort_values(["site", "month"])
