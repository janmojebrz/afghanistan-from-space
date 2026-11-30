#!/usr/bin/env python3
"""Turn the night-light GeoTIFF frames (pipeline/ntl_frames.py) into web tiles.

Frames: one per quarter 2012-Q2..2020-Q4 (per-pixel median of the quarter's monthly
frames) and one per month from 2021-01. Each frame:
  1. settled mask (GHSL 2020 built-up >= 5%) and Afghanistan clip,
  2. colour: ONE fixed log scale for every frame, 0.5 to 80 nW/cm2/sr, ramp
     black -> deep red -> orange -> yellow -> white; transparent where no data,
  3. reproject to web Mercator at zoom-9 resolution (the native grid is ~460 m,
     zoom 8-9; nothing finer is invented), PNG tiles z4-9 via GDAL MBTiles,
  4. `pmtiles convert` -> web/public/tiles/ntl/<frame>.pmtiles.
Writes web/public/data/ntl_frames.json (frame list, period, months used, source).

    python scripts/make_ntl_tiles.py            # all frames with inputs available
    python scripts/make_ntl_tiles.py --only 2026-10
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline.config import REPO_ROOT  # noqa: E402

SRC = REPO_ROOT / "data/raw/ntl_frames"
OUT = REPO_ROOT / "web/public/tiles/ntl"
META = REPO_ROOT / "web/public/data/ntl_frames.json"
LO, HI = 0.5, 80.0  # nW/cm2/sr, log scale
STOPS = [  # t in [0,1] -> RGBA
    (0.00, (0, 0, 0, 0)),
    (0.08, (40, 4, 2, 150)),
    (0.30, (150, 25, 5, 220)),
    (0.55, (240, 110, 20, 245)),
    (0.78, (255, 205, 70, 255)),
    (1.00, (255, 255, 240, 255)),
]
COLLECTION = "NASA/VIIRS/002/VNP46A2"
Z9_RES = 2 * 20037508.342789244 / (256 * 2 ** 9)  # metres per pixel at zoom 9


def frame_plan(available: list[str]) -> list[dict]:
    frames = []
    years = sorted({m[:4] for m in available})
    for y in years:
        if int(y) >= 2021:
            frames += [{"id": m, "kind": "month", "label": m, "months": [m]} for m in available if m.startswith(y)]
            continue
        for qi, ms in enumerate([("01", "02", "03"), ("04", "05", "06"), ("07", "08", "09"), ("10", "11", "12")]):
            months = [f"{y}-{mm}" for mm in ms if f"{y}-{mm}" in available]
            if months:
                frames.append({"id": f"{y}-Q{qi + 1}", "kind": "quarter", "label": f"{y} Q{qi + 1}", "months": months})
    return frames


def colorize(rad: np.ndarray) -> np.ndarray:
    valid = rad > 0
    t = np.zeros(rad.shape, dtype="float32")
    t[valid] = np.clip((np.log10(np.maximum(rad[valid], LO)) - np.log10(LO)) / (np.log10(HI) - np.log10(LO)), 0, 1)
    out = np.zeros((4,) + rad.shape, dtype="float32")
    ts = np.array([s[0] for s in STOPS])
    for c in range(4):
        out[c] = np.interp(t, ts, [s[1][c] for s in STOPS])
    out[3][~valid] = 0
    out[3][valid & (rad < LO)] = 0  # below the display floor: transparent
    return out.round().astype("uint8")


def build(frame: dict, mask: np.ndarray, profile: dict, tmp: Path) -> Path:
    stack = []
    for m in frame["months"]:
        with rasterio.open(SRC / f"{m}.tif") as src:
            a = src.read(1).astype("float32")
        a[a < 0] = np.nan
        stack.append(a / 100.0)
    with np.errstate(all="ignore"):
        rad = np.nanmedian(np.stack(stack), axis=0) if len(stack) > 1 else stack[0]
    rad = np.where(mask & np.isfinite(rad), rad, 0)
    rgba = colorize(rad)
    tif = tmp / f"{frame['id']}_4326.tif"
    p = dict(profile, count=4, dtype="uint8", nodata=None, compress="deflate")
    with rasterio.open(tif, "w", **p) as dst:
        dst.write(rgba)
        dst.colorinterp = [rasterio.enums.ColorInterp.red, rasterio.enums.ColorInterp.green,
                           rasterio.enums.ColorInterp.blue, rasterio.enums.ColorInterp.alpha]
    merc = tmp / f"{frame['id']}_3857.tif"
    subprocess.run(["gdalwarp", "-q", "-overwrite", "-t_srs", "EPSG:3857", "-tr", str(Z9_RES), str(Z9_RES),
                    "-r", "near", "-dstalpha", "-co", "COMPRESS=DEFLATE", str(tif), str(merc)], check=True)
    mb = tmp / f"{frame['id']}.mbtiles"
    subprocess.run(["gdal_translate", "-q", "-of", "MBTILES", "-co", "TILE_FORMAT=PNG8", "-co", "DITHER=NO",
                    "-co", "ZOOM_LEVEL_STRATEGY=LOWER", "-co", f"NAME=ntl {frame['id']}", str(merc), str(mb)], check=True)
    subprocess.run(["gdaladdo", "-q", "-r", "average", str(mb), "2", "4", "8", "16", "32"], check=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pm = OUT / f"{frame['id']}.pmtiles"
    pm.unlink(missing_ok=True)
    subprocess.run(["pmtiles", "convert", str(mb), str(pm)], check=True, capture_output=True)
    return pm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    man = json.loads((SRC / "manifest.json").read_text())["frames"]
    with rasterio.open(SRC / "settled_mask.tif") as src:
        mask = src.read(1) >= 50  # built-up fraction x 1000 >= 5%
    with rasterio.open(SRC / f"{sorted(man)[0]}.tif") as src:
        profile = src.profile
    frames = frame_plan(sorted(man))
    if a.only:
        frames = [f for f in frames if f["id"] in a.only]
    with tempfile.TemporaryDirectory() as td:
        for f in frames:
            pm = build(f, mask, profile, Path(td))
            f["bytes"] = pm.stat().st_size
            print(f"  {f['id']}: {f['bytes'] / 1e3:.0f} kB", flush=True)
    if not a.only:
        all_frames = frames
    else:
        old = json.loads(META.read_text())["frames"] if META.exists() else []
        keep = {f["id"]: f for f in old}
        keep.update({f["id"]: f for f in frames})
        all_frames = sorted(keep.values(), key=lambda f: f["months"][0])
    for f in all_frames:
        f["url"] = f"/tiles/ntl/{f['id']}.pmtiles"
        f["source"] = {"collection": COLLECTION, "band": "DNB_BRDF_Corrected_NTL",
                       "catalog": "https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2",
                       "date_ranges": [man[m]["date_range"] for m in f["months"] if m in man],
                       "background_subtracted": [man[m]["background_subtracted"] for m in f["months"] if m in man]}
    META.parent.mkdir(parents=True, exist_ok=True)
    META.write_text(json.dumps({
        "scale": {"min": LO, "max": HI, "type": "log10", "unit": "nW/cm²/sr",
                  "stops": [[s[0], list(s[1])] for s in STOPS]},
        "pixel_m": 460, "mask": "GHSL 2020 built-up ≥ 5% of the pixel",
        "frames": all_frames}, indent=1))
    total = sum(f.get("bytes", 0) for f in all_frames)
    print(f"{len(all_frames)} frames, {total / 1e6:.1f} MB in web/public/tiles/ntl")


if __name__ == "__main__":
    if not shutil.which("pmtiles"):
        sys.exit("pmtiles CLI not found (brew install pmtiles)")
    main()
