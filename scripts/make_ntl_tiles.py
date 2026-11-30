#!/usr/bin/env python3
"""Turn the night-light GeoTIFF frames (pipeline/ntl_frames.py) into DISPLAY tiles for the website.

This is display only. The analysis (pipeline/, tag analysis-v1) uses the unsmoothed monthly values over
settled areas; nothing here feeds back into it. No Earth Engine: it reads data/raw/ntl_frames/*.tif.

Frames: one per quarter 2012-Q2..2020-Q4 and one per month from 2021-01 (the GeoTIFFs exist for every
month, but the site keeps quarterly steps before 2021 to keep the download small).

For each frame:
  1. radiance = per-pixel mean of 3 monthly composites (the quarter's months, or a trailing
     3-month window for monthly frames), clipped to Afghanistan; < 0.5 nW/cm2/sr -> transparent.
     Not limited to GHSL settled areas (villages and roads outside the GHSL mask are real light).
  2. z4-z8: log colour (0.5-80 nW/cm2/sr) of radiance plus a soft glow (blurred copy), so towns
     read as pools of light at country zoom; z9: the real ~460 m pixels, no glow.
  3. change tiles z4-z9: each pixel's 3-month mean vs its Aug 2020-Jul 2021 mean,
     log2 ratio clipped to +-2, brighter = cyan, darker = red, little change = grey.
  4. places: connected lit areas (Jan 2021-Oct 2026 mean >= 1 nW/cm2/sr), with each frame's sum of light
     for the circles shown at country zoom (web/public/data/ntl_places.json).
Writes web/public/tiles/ntl/<frame>.pmtiles, web/public/tiles/ntl/chg-<frame>.pmtiles and
web/public/data/ntl_frames.json.

    python scripts/make_ntl_tiles.py            # all frames
    python scripts/make_ntl_tiles.py --only 2026-10
Tools: GDAL, pmtiles (brew install gdal pmtiles).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio import features

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline.config import REPO_ROOT  # noqa: E402

SRC = REPO_ROOT / "data/raw/ntl_frames"
OUT = REPO_ROOT / "web/public/tiles/ntl"
META = REPO_ROOT / "web/public/data/ntl_frames.json"
PLACES = REPO_ROOT / "web/public/data/ntl_places.json"
PROVINCES = REPO_ROOT / "web/public/data/provinces.geojson"
LO, HI = 0.5, 80.0  # nW/cm2/sr, log scale; below LO is transparent
STOPS = [  # t in [0,1] -> RGBA
    (0.00, (60, 8, 4, 0)),
    (0.06, (70, 10, 4, 110)),
    (0.25, (160, 30, 6, 210)),
    (0.50, (240, 110, 20, 240)),
    (0.75, (255, 205, 70, 255)),
    (1.00, (255, 255, 240, 255)),
]
CHG_STOPS = [  # log2 ratio in [-2, 2] -> RGBA
    (-2.0, (255, 50, 40, 255)),
    (-0.8, (240, 80, 60, 235)),
    (-0.2, (150, 150, 160, 120)),
    (0.2, (150, 150, 160, 120)),
    (0.8, (40, 210, 240, 235)),
    (2.0, (120, 250, 255, 255)),
]
PLACE_WINDOW = ("2021-01", "2026-10")  # fixed, so new months don't redraw the lit areas
BASELINE = [f"2020-{m:02d}" for m in range(8, 13)] + [f"2021-{m:02d}" for m in range(1, 8)]
COLLECTION = "NASA/VIIRS/002/VNP46A2"
CATALOG = "https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2"
WEB_RES = lambda z: 2 * 20037508.342789244 / (256 * 2 ** z)  # noqa: E731  metres per pixel at zoom z


def frame_plan(available: list[str]) -> list[dict]:
    frames = []
    for y in sorted({m[:4] for m in available}):
        if int(y) >= 2021:
            for m in (m for m in available if m.startswith(y)):
                i = available.index(m)
                frames.append({"id": m, "kind": "month", "label": m, "months": available[max(0, i - 2): i + 1]})
            continue
        for qi, ms in enumerate([("01", "02", "03"), ("04", "05", "06"), ("07", "08", "09"), ("10", "11", "12")]):
            months = [f"{y}-{mm}" for mm in ms if f"{y}-{mm}" in available]
            if months:
                frames.append({"id": f"{y}-Q{qi + 1}", "kind": "quarter", "label": f"{y} Q{qi + 1}", "months": months})
    return frames


_cache: dict[str, np.ndarray] = {}


def month(m: str) -> np.ndarray:
    if m not in _cache:
        if len(_cache) > 16:
            _cache.pop(next(iter(_cache)))
        with rasterio.open(SRC / f"{m}.tif") as src:
            a = src.read(1).astype("float32")
        a[a < 0] = np.nan
        _cache[m] = a / 100.0
    return _cache[m]


def mean_of(months: list[str]) -> np.ndarray:
    with np.errstate(all="ignore"), __import__("warnings").catch_warnings():
        __import__("warnings").simplefilter("ignore")
        return np.nanmean(np.stack([month(m) for m in months]), axis=0)


def box(a: np.ndarray, r: int) -> np.ndarray:
    """Mean filter of half-width r (separable, via cumulative sums)."""
    out = a
    for ax in (0, 1):
        p = np.pad(out, [(r + 1, r) if i == ax else (0, 0) for i in range(2)], mode="constant")
        c = np.cumsum(p, axis=ax, dtype="float64")
        hi = np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax)
        lo = np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)
        out = ((hi - lo) / (2 * r + 1)).astype("float32")
    return out


def blur(a: np.ndarray, r: int) -> np.ndarray:
    return box(box(box(a, r), r), r)  # three box passes ~ Gaussian


def ramp(t: np.ndarray, stops) -> np.ndarray:
    xs = np.array([s[0] for s in stops], dtype="float32")
    return np.stack([np.interp(t, xs, [s[1][c] for s in stops]) for c in range(4)]).astype("float32")


def colour(rad: np.ndarray) -> np.ndarray:
    ok = np.isfinite(rad) & (rad >= LO)
    t = np.clip((np.log10(np.where(ok, rad, LO)) - np.log10(LO)) / (np.log10(HI) - np.log10(LO)), 0, 1)
    out = ramp(t, STOPS)
    out[3][~ok] = 0
    return out.round().astype("uint8")


def colour_change(cur: np.ndarray, base: np.ndarray) -> np.ndarray:
    ok = np.isfinite(cur) & np.isfinite(base) & ((cur >= 1.0) | (base >= 1.0))
    lr = np.clip(np.log2((np.nan_to_num(cur) + 0.5) / (np.nan_to_num(base) + 0.5)), -2, 2)
    out = ramp(lr, CHG_STOPS)
    out[3][~ok] = 0
    return out.round().astype("uint8")


def write(path: Path, arr: np.ndarray, profile: dict, dtype: str):
    p = dict(profile, count=arr.shape[0], dtype=dtype, nodata=None, compress="deflate")
    with rasterio.open(path, "w", **p) as dst:
        dst.write(arr.astype(dtype))


def warp(src: Path, dst: Path, z: int, method: str):
    subprocess.run(["gdalwarp", "-q", "-overwrite", "-t_srs", "EPSG:3857", "-tr", str(WEB_RES(z)), str(WEB_RES(z)),
                    "-r", method, "-srcnodata", "nan", "-dstnodata", "nan", "-co", "COMPRESS=DEFLATE",
                    str(src), str(dst)], check=True)


def rgba_from_merc(src: Path, dst: Path, fn):
    with rasterio.open(src) as s:
        bands = s.read().astype("float32")
        prof = s.profile
    rgba = fn(*bands)
    p = dict(prof, count=4, dtype="uint8", nodata=None, compress="deflate")
    with rasterio.open(dst, "w", **p) as d:
        d.write(rgba)
        d.colorinterp = [rasterio.enums.ColorInterp.red, rasterio.enums.ColorInterp.green,
                         rasterio.enums.ColorInterp.blue, rasterio.enums.ColorInterp.alpha]


def to_mbtiles(tif: Path, mb: Path, name: str, overviews: list[int]):
    mb.unlink(missing_ok=True)
    subprocess.run(["gdal_translate", "-q", "-of", "MBTILES", "-co", "TILE_FORMAT=PNG8", "-co", "DITHER=NO",
                    "-co", "ZOOM_LEVEL_STRATEGY=LOWER", "-co", f"NAME={name}", str(tif), str(mb)], check=True)
    if overviews:
        subprocess.run(["gdaladdo", "-q", "-r", "average", str(mb), *map(str, overviews)], check=True)


def merge_mbtiles(base: Path, extra: Path):
    """Copy every tile of `extra` into `base` (different zoom levels) and widen its zoom range."""
    con = sqlite3.connect(base)
    con.execute("ATTACH DATABASE ? AS x", (str(extra),))
    con.execute("INSERT OR REPLACE INTO tiles SELECT * FROM x.tiles")
    zs = con.execute("SELECT MIN(zoom_level), MAX(zoom_level) FROM tiles").fetchone()
    con.execute("UPDATE metadata SET value=? WHERE name='minzoom'", (str(zs[0]),))
    con.execute("UPDATE metadata SET value=? WHERE name='maxzoom'", (str(zs[1]),))
    con.commit()
    con.close()


def pmtiles(mb: Path, out: Path) -> int:
    out.unlink(missing_ok=True)
    subprocess.run(["pmtiles", "convert", str(mb), str(out)], check=True, capture_output=True)
    return out.stat().st_size


def build_frame(f: dict, rad: np.ndarray, base: np.ndarray, profile: dict, tmp: Path) -> tuple[int, int]:
    fid = f["id"]
    lit = np.where(np.isfinite(rad) & (rad >= LO), rad, 0).astype("float32")
    glow = lit + 0.35 * blur(lit, 1) + 0.18 * blur(lit, 4)  # soft halo around lit pixels (display only)
    glow = np.where(glow >= LO, glow, np.nan)
    crisp = np.where(lit > 0, lit, np.nan)
    # main tiles: glow at z4-8, crisp pixels at z9
    write(tmp / "glow.tif", glow[None], profile, "float32")
    write(tmp / "crisp.tif", crisp[None], profile, "float32")
    warp(tmp / "glow.tif", tmp / "glow_m.tif", 8, "bilinear")
    warp(tmp / "crisp.tif", tmp / "crisp_m.tif", 9, "near")
    rgba_from_merc(tmp / "glow_m.tif", tmp / "glow_rgba.tif", colour)
    rgba_from_merc(tmp / "crisp_m.tif", tmp / "crisp_rgba.tif", colour)
    to_mbtiles(tmp / "glow_rgba.tif", tmp / "main.mbtiles", f"ntl {fid}", [2, 4, 8, 16])
    to_mbtiles(tmp / "crisp_rgba.tif", tmp / "crisp.mbtiles", f"ntl {fid}", [])
    merge_mbtiles(tmp / "main.mbtiles", tmp / "crisp.mbtiles")
    n1 = pmtiles(tmp / "main.mbtiles", OUT / f"{fid}.pmtiles")
    # change tiles: z9 pixels, averaged overviews down to z4
    write(tmp / "chg.tif", np.stack([rad, base]), profile, "float32")
    warp(tmp / "chg.tif", tmp / "chg_m.tif", 9, "near")
    rgba_from_merc(tmp / "chg_m.tif", tmp / "chg_rgba.tif", colour_change)
    to_mbtiles(tmp / "chg_rgba.tif", tmp / "chg.mbtiles", f"ntl change {fid}", [2, 4, 8, 16, 32])
    n2 = pmtiles(tmp / "chg.mbtiles", OUT / f"chg-{fid}.pmtiles")
    return n1, n2


def country_mask(profile: dict) -> np.ndarray:
    gj = json.loads(PROVINCES.read_text())
    return features.rasterize([(ft["geometry"], 1) for ft in gj["features"]], out_shape=(profile["height"], profile["width"]),
                              transform=profile["transform"], fill=0, dtype="uint8").astype(bool)


class Places:
    """Connected lit areas (Jan 2021-Oct 2026 mean >= 1 nW/cm2/sr) and each frame's sum of light, for the circles."""

    def __init__(self, months: list[str], afg: np.ndarray, profile: dict):
        tot = np.zeros(afg.shape, "float64")
        cnt = np.zeros(afg.shape, "float64")
        for m in months:
            a = month(m)
            ok = np.isfinite(a)
            tot += np.where(ok, a, 0)
            cnt += ok
        mean = np.where(afg & (cnt > 0), tot / np.maximum(cnt, 1), 0).astype("float32")
        lit = box((mean >= 1.0).astype("float32"), 1) > 0  # join pixels one step apart
        tr = profile["transform"]
        shapes = [g for g, v in features.shapes(lit.astype("uint8"), mask=lit, transform=tr, connectivity=8) if v == 1]
        self.lab = features.rasterize([(g, i + 1) for i, g in enumerate(shapes)], out_shape=lit.shape,
                                      transform=tr, fill=0, dtype="int32").ravel()
        self.n = n = len(shapes)
        gj = json.loads(PROVINCES.read_text())
        prov = features.rasterize([(ft["geometry"], i + 1) for i, ft in enumerate(gj["features"])], out_shape=lit.shape,
                                  transform=tr, fill=0, dtype="int32")
        rows, cols = np.indices(lit.shape)
        w = mean.ravel().astype("float64")
        sw = np.bincount(self.lab, weights=w, minlength=n + 1)
        cx = np.bincount(self.lab, weights=w * cols.ravel(), minlength=n + 1) / np.maximum(sw, 1e-9)
        cy = np.bincount(self.lab, weights=w * rows.ravel(), minlength=n + 1) / np.maximum(sw, 1e-9)
        self.npx = np.bincount(self.lab, minlength=n + 1)
        keep = sorted((i for i in range(1, n + 1) if sw[i] >= 20), key=lambda i: -sw[i])[:400]  # drop specks
        self.keep = keep
        self.meta = []
        for i in keep:
            lon, lat = tr * (cx[i] + 0.5, cy[i] + 0.5)
            r, c = int(round(cy[i])), int(round(cx[i]))
            p = prov[r, c] if 0 <= r < prov.shape[0] and 0 <= c < prov.shape[1] else 0
            self.meta.append({"lon": round(lon, 4), "lat": round(lat, 4), "px": int(self.npx[i]),
                              "province": gj["features"][p - 1]["properties"]["name_en"] if p else None})
        self.v: dict[str, list] = {}
        self.cov: dict[str, list] = {}

    def sums(self, a: np.ndarray):
        v = np.where(np.isfinite(a) & (a >= LO), a, 0).ravel()
        s = np.bincount(self.lab, weights=v, minlength=self.n + 1)
        cov = np.bincount(self.lab, weights=np.isfinite(a).ravel().astype("float64"), minlength=self.n + 1) / np.maximum(self.npx, 1)
        return [round(float(s[i]), 1) for i in self.keep], [round(float(cov[i]), 2) for i in self.keep]

    def add(self, fid: str, a: np.ndarray):
        self.v[fid], self.cov[fid] = self.sums(a)

    def json(self, frames: list[dict], base: np.ndarray) -> dict:
        b, _ = self.sums(base)
        return {"frames": [f["id"] for f in frames], "unit": "sum of nW/cm²/sr over ~460 m pixels (3-month mean)",
                "definition": "connected areas whose Jan 2021–Oct 2026 mean is ≥ 1 nW/cm²/sr; circles sized by each frame's sum of light",
                "places": [dict(m, base=b[k], v=[self.v[f["id"]][k] for f in frames],
                                cov=[self.cov[f["id"]][k] for f in frames]) for k, m in enumerate(self.meta)]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="build tiles for these frames only (metadata and circles always cover all)")
    ap.add_argument("--new", action="store_true", help="build only frames missing from the current ntl_frames.json")
    a = ap.parse_args()
    man = json.loads((SRC / "manifest.json").read_text())["frames"]
    available = sorted(man)
    with rasterio.open(SRC / f"{available[0]}.tif") as src:
        profile = src.profile
    profile.update(driver="GTiff", tiled=True, blockxsize=256, blockysize=256)
    afg = country_mask(profile)
    base = mean_of(BASELINE)
    base[~afg] = np.nan
    frames = frame_plan(available)
    old = {f["id"]: f for f in json.loads(META.read_text())["frames"]} if META.exists() else {}
    if a.new:
        todo = [f for f in frames if f["id"] not in old]
        # a monthly frame's 3-month window can gain a late month; rebuild the last known frame too
        todo += [f for f in frames if f["id"] in old and old[f["id"]]["months"] != f["months"]]
    else:
        todo = [f for f in frames if not a.only or f["id"] in a.only]
    OUT.mkdir(parents=True, exist_ok=True)
    pl = Places([m for m in available if PLACE_WINDOW[0] <= m <= PLACE_WINDOW[1]], afg, profile)
    with tempfile.TemporaryDirectory() as td:
        for f in frames:
            rad = mean_of(f["months"])
            rad[~afg] = np.nan
            pl.add(f["id"], rad)
            if f in todo:
                f["bytes"], f["change_bytes"] = build_frame(f, rad, base, profile, Path(td))
                print(f"  {f['id']}: {f['bytes'] / 1e3:.0f} kB + change {f['change_bytes'] / 1e3:.0f} kB", flush=True)
    for f in frames:
        for key, name in (("bytes", f"{f['id']}.pmtiles"), ("change_bytes", f"chg-{f['id']}.pmtiles")):
            f[key] = (OUT / name).stat().st_size if (OUT / name).exists() else old.get(f["id"], {}).get(key)
        f["url"] = f"/tiles/ntl/{f['id']}.pmtiles"
        f["change_url"] = f"/tiles/ntl/chg-{f['id']}.pmtiles"
        f["source"] = {"collection": COLLECTION, "band": "DNB_BRDF_Corrected_NTL", "catalog": CATALOG,
                       "date_ranges": [man[m]["date_range"] for m in f["months"]],
                       "background_subtracted": [man[m]["background_subtracted"] for m in f["months"]]}
    PLACES.write_text(json.dumps(pl.json(frames, base), separators=(",", ":")))
    META.write_text(json.dumps({
        "scale": {"min": LO, "max": HI, "type": "log10", "unit": "nW/cm²/sr", "stops": [[s[0], list(s[1])] for s in STOPS]},
        "change": {"baseline": [BASELINE[0], BASELINE[-1]], "type": "log2 ratio", "clip": 2,
                   "stops": [[s[0], list(s[1])] for s in CHG_STOPS], "min_radiance": 1.0},
        "pixel_m": 460, "smoothing": "3-month mean per pixel (quarter, or trailing 3 months)",
        "mask": "Afghanistan; pixels below 0.5 nW/cm²/sr transparent",
        "frames": frames}, indent=1))
    total = sum((f.get("bytes") or 0) + (f.get("change_bytes") or 0) for f in frames)
    print(f"{len(frames)} frames, {total / 1e6:.1f} MB in web/public/tiles/ntl")


if __name__ == "__main__":
    if not shutil.which("pmtiles"):
        sys.exit("pmtiles CLI not found (brew install pmtiles)")
    main()
