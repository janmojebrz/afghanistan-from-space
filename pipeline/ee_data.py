"""Earth Engine part: authentication, areas of interest, monthly composites.

Per month and area:
1. Keep a night's pixel only if
     Mandatory_Quality_Flag is 0 or 1 (high quality; 2 = poor/cloud, dropped),
     QF_Cloud_Mask bits 6-7 are 0 or 1 (confident or probably clear),
     Snow_Flag is 0 (snow raises radiance and fakes "brighter" winters).
   The band is DNB_BRDF_Corrected_NTL, not the gap-filled band: gap filling
   copies earlier nights forward, which would hide sudden changes.
2. Per pixel: median radiance of the valid nights. A pixel counts only if it
   has at least `min_nights` valid nights.
3. Over the area, in the product's native projection: mean radiance of counted
   pixels (nW/cm^2/sr), their sum ("sum of lights"), and coverage = share of
   the area's pixels counted.
"""

from __future__ import annotations

import calendar
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd


def init_ee(project: str):
    import ee

    key_file = os.environ.get("EE_KEY_FILE")  # service-account JSON key, used by the monthly GitHub Action
    if key_file:
        email = json.loads(Path(key_file).read_text())["client_email"]
        ee.Initialize(ee.ServiceAccountCredentials(email, key_file), project=project)
        return ee
    ee.Authenticate()  # reuses saved credentials; opens a browser only the first time
    ee.Initialize(project=project)
    return ee


def with_retry(fn, tries: int = 5):
    """Earth Engine sometimes returns 429 / timeouts; back off and retry."""
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # ee.EEException and transport errors
            if i == tries - 1:
                raise
            wait = 2 ** i * 5
            print(f"  Earth Engine error ({e}); retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)


def _ghsl_urban_centre(ee, spec: dict):
    """GHSL Degree of Urbanisation polygon (class `smod_class`) containing `center`.

    Fixed, pre-2021, and built from population/built-up data rather than
    from the lights themselves (which would bias the result)."""
    center = ee.Geometry.Point(spec["center"])
    smod = (
        ee.ImageCollection(spec["collection"])
        .filterDate(f"{spec['year']}-01-01", f"{spec['year'] + 1}-01-01")
        .first()
        .select("smod_code")
    )
    vectors = smod.eq(spec["smod_class"]).selfMask().reduceToVectors(
        geometry=center.buffer(spec["search_buffer_m"]),
        crs=smod.projection(),
        scale=spec["scale_m"],
        geometryType="polygon",
        eightConnected=True,
        maxPixels=1e9,
    )
    fc = vectors.filterBounds(center)
    if with_retry(lambda: fc.size().getInfo()) != 1:
        sys.exit("Could not find a single GHSL urban-centre polygon containing the centre point.")
    return ee.Feature(fc.first()).geometry().transform("EPSG:4326", 1)


def _gaul_admin1(ee, spec: dict):
    """Admin-1 unit from FAO GAUL. The name is matched client-side so a
    spelling change fails loudly instead of silently returning nothing."""
    country = ee.FeatureCollection(spec["collection"]).filter(ee.Filter.eq("ISO3_CODE", spec["iso3"]))
    names = with_retry(lambda: country.aggregate_array("GAUL1_NAME").getInfo())
    match = [n for n in names if n.strip().lower() == spec["name"].lower()]
    if len(match) != 1:
        sys.exit(f"{spec['name']} not found uniquely in GAUL level 1. Names: {sorted(names)}")
    return country.filter(ee.Filter.eq("GAUL1_NAME", match[0])).geometry()


AREA_BUILDERS = {"ghsl_urban_centre": _ghsl_urban_centre, "gaul_admin1": _gaul_admin1}


def build_aois(ee, areas_cfg: dict) -> dict:
    return {name: AREA_BUILDERS[spec["source"]](ee, spec) for name, spec in areas_cfg.items()}


def latest_complete_month(ee, collection: str) -> date:
    """First day of the last month for which daily data run to month end."""
    col = ee.ImageCollection(collection)
    last_ms = with_retry(
        lambda: col.filterDate("2024-01-01", "2100-01-01")
        .aggregate_max("system:time_start")
        .getInfo()
    )
    last = datetime.fromtimestamp(last_ms / 1000, tz=timezone.utc).date()
    month_end = date(last.year, last.month, calendar.monthrange(last.year, last.month)[1])
    if last == month_end:
        return date(last.year, last.month, 1)
    prev = date(last.year, last.month, 1) - timedelta(days=1)
    return date(prev.year, prev.month, 1)


def month_starts(start: date, end: date) -> list[date]:
    out, d = [], start
    while d <= end:
        out.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def make_stack_fn(ee, collection: str, band: str, min_nights: int, mask_snow: bool):
    """Return (stack_fn, native_projection). stack_fn(month_start) gives the
    month's image with bands ntl (per-pixel median of clean nights, masked
    where < min_nights), valid (0/1: pixel counted) and nights (count of clean
    nights), plus the number of daily images in the month."""
    col = ee.ImageCollection(collection)
    proj = col.first().select(band).projection()  # native ~15 arc-second grid
    empty = ee.Image.constant(0).rename(band).toFloat().updateMask(0)

    def clean_night(img):
        qf = img.select("Mandatory_Quality_Flag")
        cloud_conf = img.select("QF_Cloud_Mask").rightShift(6).bitwiseAnd(3)
        ok = qf.lte(1).And(cloud_conf.lte(1))
        if mask_snow:
            ok = ok.And(img.select("Snow_Flag").eq(0))
        return img.select(band).updateMask(ok)

    def stack_fn(start_str):
        start = ee.Date(start_str)
        end = start.advance(1, "month")
        raw = col.filterDate(start, end)
        n_days = raw.size()
        nights = ee.ImageCollection(
            ee.Algorithms.If(n_days.gt(0), raw.map(clean_night), ee.ImageCollection([empty]))
        )
        n_valid = nights.count().unmask(0).rename("nights")
        counted = n_valid.gte(min_nights)
        ntl = nights.median().rename("ntl").updateMask(counted)
        stack = ntl.addBands(counted.rename("valid").toFloat()).addBands(n_valid.toFloat())
        return stack, n_days, start

    return stack_fn, proj


def mean_sum_reducer(ee):
    return ee.Reducer.mean().combine(ee.Reducer.sum(), sharedInputs=True)


def make_monthly_fn(ee, aois: dict, collection: str, band: str, min_nights: int, mask_snow: bool):
    stack_fn, proj = make_stack_fn(ee, collection, band, min_nights, mask_snow)
    reducer = mean_sum_reducer(ee)

    def monthly(start_str):
        stack, n_days, start = stack_fn(start_str)
        feats = []
        for name, geom in aois.items():
            stats = stack.reduceRegion(
                reducer=reducer, geometry=geom, crs=proj, maxPixels=1e10, tileScale=2
            )
            feats.append(
                ee.Feature(None, stats).set(
                    {"aoi": name, "month": start.format("YYYY-MM"), "n_days": n_days}
                )
            )
        return ee.FeatureCollection(feats)

    return monthly


def fetch(cfg: dict, project: str, start: date, end: date | None, min_nights: int, mask_snow: bool):
    """Return (raw DataFrame, {aoi: area_km2}, AOI GeoJSON)."""
    collection, band = cfg["data"]["collection"], cfg["data"]["band"]
    ee = init_ee(project)
    last = latest_complete_month(ee, collection)
    end = min(end, last) if end else last
    print(f"Latest complete month in {collection}: {last:%Y-%m}; pulling {start:%Y-%m} to {end:%Y-%m}")

    aois = build_aois(ee, cfg["areas"])
    areas = {k: with_retry(lambda g=g: g.area(1).divide(1e6).getInfo()) for k, g in aois.items()}
    monthly = make_monthly_fn(ee, aois, collection, band, min_nights, mask_snow)

    rows = []
    months = month_starts(start, end)
    for year in sorted({m.year for m in months}):  # one request per year
        batch = [m.isoformat() for m in months if m.year == year]
        fc = ee.FeatureCollection([monthly(m) for m in batch]).flatten()
        print(f"  {year}: {len(batch)} months")
        info = with_retry(lambda fc=fc: fc.getInfo())
        rows += [f["properties"] for f in info["features"]]

    aoi_geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"aoi": k, "area_km2": round(areas[k], 1)},
                "geometry": with_retry(lambda g=g: g.getInfo()),
            }
            for k, g in aois.items()
        ],
    }
    return pd.DataFrame(rows), areas, aoi_geojson
