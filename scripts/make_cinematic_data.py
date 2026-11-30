#!/usr/bin/env python3
"""Columns data for the website's Cinematic mode (display only; no Earth Engine).

From the same display frames as the night-lights map (scripts/make_ntl_tiles.py: per-pixel mean of 3
monthly composites, quarterly before 2021, monthly from 2021), average 3 x 3 native pixels into cells
of about 1.4 x 1.2 km, and keep cells that are usually lit (75th percentile over frames, the baseline
or the latest frame >= 0.6 nW/cm2/sr). Each cell's value
per frame is stored as one byte on a log scale, plus its Aug 2020-Jul 2021 mean for the Change view.

Writes web/public/data/cinematic/cells.bin and cells.json:
  cells.bin = float32 lon[n], float32 lat[n], uint8 base[n], uint8 frame_0[n], ..., uint8 frame_k[n]
  byte 0 = below 0.5 nW/cm2/sr, 255 = no clear nights, 1..254 = log10 scale from 0.5 to 300.

    python scripts/make_cinematic_data.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline.config import REPO_ROOT  # noqa: E402

spec = importlib.util.spec_from_file_location("tiles", Path(__file__).with_name("make_ntl_tiles.py"))
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

OUT = REPO_ROOT / "web/public/data/cinematic"
AGG = 3                    # native pixels per cell side
LO, HI = 0.5, 300.0        # byte scale
KEEP = 0.6                 # usually-lit threshold for a cell's mean (nW/cm2/sr)


def block_mean(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mean of valid pixels per AGG x AGG block (values < LO count as 0) and share of valid pixels."""
    h, w = (a.shape[0] // AGG) * AGG, (a.shape[1] // AGG) * AGG
    a = a[:h, :w]
    ok = np.isfinite(a)
    v = np.where(ok, np.where(a >= LO, a, 0), 0).reshape(h // AGG, AGG, w // AGG, AGG)
    n = ok.reshape(h // AGG, AGG, w // AGG, AGG).sum(axis=(1, 3))
    with np.errstate(invalid="ignore", divide="ignore"):
        return v.sum(axis=(1, 3)) / n, n / AGG ** 2


def encode(v: np.ndarray, cov: np.ndarray) -> np.ndarray:
    t = (np.log10(np.clip(v, LO, HI)) - np.log10(LO)) / (np.log10(HI) - np.log10(LO))
    b = (1 + np.round(t * 253)).astype("uint8")
    b[~np.isfinite(v) | (v < LO)] = 0
    b[~(cov >= 0.34)] = 255  # fewer than 3 of 9 pixels with clear nights: unknown
    return b


def main():
    man = json.loads((T.SRC / "manifest.json").read_text())["frames"]
    available = sorted(man)
    with rasterio.open(T.SRC / f"{available[0]}.tif") as src:
        profile = src.profile
    afg = T.country_mask(profile)
    frames = T.frame_plan(available)
    vals, covs = [], []
    for f in frames:
        rad = T.mean_of(f["months"])
        rad[~afg] = np.nan
        v, c = block_mean(rad)
        vals.append(v.astype("float32"))
        covs.append(c.astype("float32"))
    base = T.mean_of(T.BASELINE)
    base[~afg] = np.nan
    bv, bc = block_mean(base)
    # robust "usually lit": 75th percentile over frames, so one-off spikes (fires, flares, snow) are not kept
    with np.errstate(all="ignore"):
        import warnings
        warnings.simplefilter("ignore")
        p75 = np.nanpercentile(np.stack(vals), 75, axis=0)
    keep = (np.nan_to_num(p75) >= KEEP) | (np.nan_to_num(bv) >= KEEP) | (np.nan_to_num(vals[-1]) >= KEEP)
    rows, cols = np.nonzero(keep)
    tr = profile["transform"]
    lon = tr.c + (cols * AGG + AGG / 2) * tr.a
    lat = tr.f + (rows * AGG + AGG / 2) * tr.e
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "cells.bin", "wb") as fh:
        fh.write(lon.astype("float32").tobytes())
        fh.write(lat.astype("float32").tobytes())
        fh.write(encode(bv[keep], bc[keep]).tobytes())
        for v, c in zip(vals, covs):
            fh.write(encode(v[keep], c[keep]).tobytes())
    (OUT / "cells.json").write_text(json.dumps({
        "n": int(keep.sum()), "frames": [{"id": f["id"], "kind": f["kind"], "months": f["months"]} for f in frames],
        "encoding": {"lo": LO, "hi": HI, "zero": 0, "missing": 255, "scale": "log10, bytes 1..254"},
        "cell": f"{AGG}x{AGG} native 15-arc-second pixels (~1.4 x 1.2 km), mean of valid pixels",
        "baseline": [T.BASELINE[0], T.BASELINE[-1]], "keep": f"75th percentile over frames, baseline or latest frame >= {KEEP} nW/cm2/sr",
        "smoothing": "3-month mean per pixel (quarter, or trailing 3 months); display only"}, indent=1))
    size = (OUT / "cells.bin").stat().st_size
    print(f"{keep.sum()} cells x {len(frames)} frames: {size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
