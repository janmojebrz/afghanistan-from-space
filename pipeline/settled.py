"""Settled-area variant: province lights over built-up pixels only.

Mask: GHSL built-up surface, epoch 2020 (fixed, before the study period,
built from imagery of buildings, not from lights). The 100 m built surface
(m²) is averaged onto the VIIRS native ~463 m grid as a built fraction; a
pixel is "settled" if its built fraction >= threshold. All thresholds in
config are reduced in the same reduceRegions pass as separate bands, so the
monthly composite (the expensive part) is computed once per month.

Same monthly composite as everything else (ee_data.make_stack_fn). Coverage
and low_coverage are computed over settled pixels only. Cached per month
under a key that includes the mask settings.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from . import ee_data, provinces
from .config import REPO_ROOT


def _tag(t: float) -> str:
    return f"b{round(t * 100):02d}"  # 0.05 -> "b05"


def cache_key(cfg: dict, min_nights: int, mask_snow: bool) -> str:
    sc = cfg["settled"]
    spec = {"provinces_key": provinces.cache_key(cfg, min_nights, mask_snow),
            "built": [sc["collection"], sc["year"], sc["band"]], "thresholds": sc["thresholds"]}
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]


def _file(cache_dir: Path, m: date) -> Path:
    return cache_dir / f"{m:%Y-%m}.json"


def _settled_masks(ee, cfg: dict, proj):
    sc = cfg["settled"]
    built = (ee.ImageCollection(sc["collection"])
             .filterDate(f"{sc['year']}-01-01", f"{sc['year'] + 1}-01-01").first().select(sc["band"]))
    frac = (built.divide(10000)
            .reduceResolution(reducer=ee.Reducer.mean(), maxPixels=1024)
            .reproject(proj))
    return {_tag(t): frac.gte(t) for t in sc["thresholds"]}


def fetch(cfg: dict, project: str, start: date, end: date | None, min_nights: int, mask_snow: bool,
          profile: bool = False, offline: bool = False) -> tuple[list[date], Path]:
    pc, sc = cfg["provinces"], cfg["settled"]
    cache_dir = REPO_ROOT / sc["cache_dir"]
    cache_dir.mkdir(parents=True, exist_ok=True)
    g = provinces.load_boundaries(cfg)
    key = cache_key(cfg, min_nights, mask_snow)

    if offline:
        files = sorted(cache_dir.glob("*.json"))
        if not files:
            sys.exit(f"No cached months in {cache_dir}.")
        months = ee_data.month_starts(start, end or date.fromisoformat(files[-1].stem + "-01"))
        bad = [m for m in months if not _file(cache_dir, m).exists()
               or json.loads(_file(cache_dir, m).read_text()).get("key") != key]
        if bad:
            sys.exit(f"{len(bad)} settled months not cached, e.g. {bad[0]:%Y-%m}. Run without --offline.")
        return months, cache_dir

    import ee
    collection, band = cfg["data"]["collection"], cfg["data"]["band"]
    ee_data.init_ee(project)
    last = ee_data.latest_complete_month(ee, collection)
    end = min(end, last) if end else last
    months = ee_data.month_starts(start, end)
    done = {m for m in months if _file(cache_dir, m).exists()
            and json.loads(_file(cache_dir, m).read_text()).get("key") == key}
    todo = [m for m in months if m not in done]
    print(f"Settled: {len(months)} months {start:%Y-%m}..{end:%Y-%m}; {len(done)} cached, {len(todo)} to fetch.")
    if not todo:
        return months, cache_dir

    fc = ee.FeatureCollection(json.loads(g[["province", "geometry"]].to_json()))
    stack_fn, proj = ee_data.make_stack_fn(ee, collection, band, min_nights, mask_snow)
    masks = _settled_masks(ee, cfg, proj)
    reducer = ee_data.mean_sum_reducer(ee)

    def monthly(m: date):
        stack, n_days, start_d = stack_fn(m.isoformat())
        bands = []
        for tag, s in masks.items():
            sm = s.selfMask()
            bands += [stack.select("ntl").updateMask(sm).rename(f"ntl_{tag}"),
                      stack.select("valid").updateMask(sm).rename(f"valid_{tag}"),
                      sm.toFloat().rename(f"px_{tag}"),
                      ee.Image.pixelArea().updateMask(sm).rename(f"area_{tag}")]
        img = ee.Image.cat(bands)
        stats = img.reduceRegions(collection=fc, reducer=reducer, crs=proj, tileScale=pc["tile_scale"])
        return stats.map(lambda f: f.setGeometry(None).set(
            {"month": start_d.format("YYYY-MM"), "n_days": n_days}))

    step = pc["months_per_request"]
    for i in range(0, len(todo), step):
        batch = todo[i:i + step]
        out = ee.FeatureCollection([monthly(m) for m in batch]).flatten()
        print(f"  {batch[0]:%Y-%m}..{batch[-1]:%Y-%m}", flush=True)
        if profile:
            with ee.profilePrinting():
                info = ee_data.with_retry(lambda out=out: out.getInfo())
        else:
            info = ee_data.with_retry(lambda out=out: out.getInfo())
        rows = [f["properties"] for f in info["features"]]
        for m in batch:
            ms = f"{m:%Y-%m}"
            mrows = [r for r in rows if r["month"] == ms]
            if len(mrows) != len(g):
                sys.exit(f"{ms}: got {len(mrows)} province rows, expected {len(g)}")
            _file(cache_dir, m).write_text(json.dumps({"key": key, "month": ms, "rows": mrows}))
    return months, cache_dir


def tidy(cache_dir: Path, months: list[date], thresholds: list[float],
         min_coverage: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (long monthly table with a threshold column, settled-area table)."""
    rows = []
    for m in months:
        rows += json.loads(_file(cache_dir, m).read_text())["rows"]
    raw = pd.DataFrame(rows)
    out, area = [], []
    for t in thresholds:
        tag = _tag(t)
        d = pd.DataFrame({
            "province": raw["province"], "built_threshold": t, "month": raw["month"],
            "sum": raw.get(f"ntl_{tag}_sum"), "mean": raw.get(f"ntl_{tag}_mean"),
            "coverage": raw.get(f"valid_{tag}_mean"),
        })
        d["low_coverage"] = (d["coverage"].fillna(0) < min_coverage) | d["mean"].isna()
        out.append(d)
        px = raw.groupby("province")[f"px_{tag}_sum"].median().fillna(0)
        km2 = raw.groupby("province")[f"area_{tag}_sum"].median().fillna(0) / 1e6
        area.append(pd.DataFrame({"province": px.index, "built_threshold": t,
                                  "settled_pixels": px.values, "settled_km2": km2.reindex(px.index).values}))
    monthly = pd.concat(out, ignore_index=True).sort_values(["built_threshold", "province", "month"])
    return monthly.reset_index(drop=True), pd.concat(area, ignore_index=True)
