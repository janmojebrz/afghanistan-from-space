"""All provinces: boundaries, Earth Engine monthly stats with a per-month cache,
and the tidy monthly table.

Uses the same monthly composite as the Kabul series (ee_data.make_stack_fn):
band DNB_BRDF_Corrected_NTL (not gap-filled), Mandatory_Quality_Flag <= 1,
cloud-mask bits 6-7 <= 1, Snow_Flag == 0, >= min_nights clean nights per
pixel, per-pixel median. Each month is one reduceRegions over all provinces.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from . import ee_data
from .config import REPO_ROOT


# --------------------------------------------------------------------------- #
# Boundaries
# --------------------------------------------------------------------------- #
def boundary_path(cfg: dict) -> Path:
    b = cfg["provinces"]["boundaries"]
    return REPO_ROOT / b["dir"] / b["file"]


def download_boundaries(cfg: dict) -> Path:
    """Download the current gbOpen file named in config, plus the API metadata."""
    import urllib.request

    b = cfg["provinces"]["boundaries"]
    folder = REPO_ROOT / b["dir"]
    folder.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(b["api"], timeout=60) as r:
        meta_bytes = r.read()
    meta = json.loads(meta_bytes)
    (folder / "geoBoundaries-AFG-ADM1-metadata.json").write_bytes(meta_bytes)
    with urllib.request.urlopen(meta["gjDownloadURL"], timeout=120) as r:
        boundary_path(cfg).write_bytes(r.read())
    print(f"Downloaded {boundary_path(cfg).name} (geoBoundaries build {meta.get('buildDate')})")
    return boundary_path(cfg)


def load_boundaries(cfg: dict):
    """GeoDataFrame: province, shape_iso, shape_id, area_km2 (equal-area), geometry."""
    import geopandas as gpd

    b = cfg["provinces"]["boundaries"]
    path = boundary_path(cfg)
    if not path.exists():
        download_boundaries(cfg)
    g = gpd.read_file(path)
    if len(g) != b["expected_count"]:
        sys.exit(f"Expected {b['expected_count']} provinces in {path}, found {len(g)}.")
    g["province"] = g[b["name_field"]].replace(b.get("name_fixes") or {})
    if g["province"].duplicated().any():
        sys.exit("Duplicate province names in boundary file.")
    g["area_km2"] = g.to_crs(cfg["provinces"]["equal_area_crs"]).area / 1e6
    g = g.rename(columns={"shapeISO": "shape_iso", "shapeID": "shape_id"})
    return g[["province", "shape_iso", "shape_id", "area_km2", "geometry"]].sort_values("province").reset_index(drop=True)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# Earth Engine with cache
# --------------------------------------------------------------------------- #
def cache_key(cfg: dict, min_nights: int, mask_snow: bool) -> str:
    """Changes whenever the method or the boundaries change, so stale cache
    files are re-fetched instead of silently reused."""
    method = {
        "collection": cfg["data"]["collection"],
        "band": cfg["data"]["band"],
        "min_nights": min_nights,
        "mask_snow": mask_snow,
        "quality": "MQF<=1;cloud_bits6-7<=1;median;native_proj",
        "tile_scale": cfg["provinces"]["tile_scale"],
        "boundaries_sha256": sha256(boundary_path(cfg)),
    }
    return hashlib.sha256(json.dumps(method, sort_keys=True).encode()).hexdigest()[:16]


def _cache_file(cache_dir: Path, month: date) -> Path:
    return cache_dir / f"{month:%Y-%m}.json"


def cached_months(cache_dir: Path, months: list[date], key: str) -> set[date]:
    done = set()
    for m in months:
        f = _cache_file(cache_dir, m)
        if f.exists():
            try:
                if json.loads(f.read_text()).get("key") == key:
                    done.add(m)
            except json.JSONDecodeError:
                pass
    return done


def fetch(cfg: dict, project: str, start: date, end: date | None, min_nights: int,
          mask_snow: bool, profile: bool = False) -> tuple[list[date], Path]:
    """Fetch every month not already cached. Returns (months, cache_dir)."""
    import ee

    pc = cfg["provinces"]
    collection, band = cfg["data"]["collection"], cfg["data"]["band"]
    cache_dir = REPO_ROOT / pc["cache_dir"]
    cache_dir.mkdir(parents=True, exist_ok=True)
    g = load_boundaries(cfg)  # downloads the boundary file if missing
    key = cache_key(cfg, min_nights, mask_snow)

    ee_data.init_ee(project)
    last = ee_data.latest_complete_month(ee, collection)
    end = min(end, last) if end else last
    months = ee_data.month_starts(start, end)
    todo = [m for m in months if m not in cached_months(cache_dir, months, key)]
    print(f"Latest complete month in {collection}: {last:%Y-%m}. "
          f"{len(months)} months {start:%Y-%m}..{end:%Y-%m}; {len(months) - len(todo)} cached, {len(todo)} to fetch.")
    if not todo:
        return months, cache_dir

    fc = ee.FeatureCollection(json.loads(g[["province", "geometry"]].to_json()))
    stack_fn, proj = ee_data.make_stack_fn(ee, collection, band, min_nights, mask_snow)
    reducer = ee_data.mean_sum_reducer(ee)

    def monthly(m: date):
        stack, n_days, start_d = stack_fn(m.isoformat())
        stats = stack.reduceRegions(collection=fc, reducer=reducer, crs=proj,
                                    tileScale=pc["tile_scale"])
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
            _cache_file(cache_dir, m).write_text(json.dumps({"key": key, "month": ms, "rows": mrows}))
    return months, cache_dir


# --------------------------------------------------------------------------- #
# Tidy tables
# --------------------------------------------------------------------------- #
def read_cache(cache_dir: Path, months: list[date]) -> pd.DataFrame:
    rows = []
    for m in months:
        rows += json.loads(_cache_file(cache_dir, m).read_text())["rows"]
    return pd.DataFrame(rows)


def tidy(raw: pd.DataFrame, areas: pd.Series, min_coverage: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (monthly, diagnostics). Full precision; round only for display.

    sum      = sum of lights over counted pixels (nW/cm²/sr × pixels)
    mean     = mean radiance of counted pixels (nW/cm²/sr)
    coverage = share of the province's pixels counted that month
    low_coverage = coverage < min_coverage, or no data at all (same rule as Kabul)
    """
    df = pd.DataFrame({
        "province": raw["province"],
        "month": raw["month"],
        "sum": raw.get("ntl_sum"),
        "mean": raw.get("ntl_mean"),
        "coverage": raw.get("valid_mean"),
    })
    df["low_coverage"] = (df["coverage"].fillna(0) < min_coverage) | df["mean"].isna()
    df = df.sort_values(["province", "month"]).reset_index(drop=True)
    diag = pd.DataFrame({
        "province": raw["province"], "month": raw["month"],
        "n_days": raw["n_days"], "mean_valid_nights": raw.get("nights_mean"),
    }).merge(df[["province", "month", "coverage"]], on=["province", "month"])
    diag["area_km2"] = diag["province"].map(areas)
    diag = diag.sort_values(["province", "month"]).reset_index(drop=True)
    return df, diag
