#!/usr/bin/env python3
"""Copy the analysis tables (frozen at tag analysis-v1) into web/public/data/csv/ for the Methods & Data page.

No computation: files are copied byte for byte from data/processed/ (and the committed events list), and
web/public/data/downloads.json records each file's description, rows, size and sha256.

    python scripts/export_downloads.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline.config import REPO_ROOT  # noqa: E402

OUT = REPO_ROOT / "web/public/data/csv"
MANIFEST = REPO_ROOT / "web/public/data/downloads.json"
P = REPO_ROOT / "data/processed"
FILES = [
    ("Main results", P / "provinces_settled_change_two_satellites.csv",
     "Per province: % and absolute change in settled light on both satellites, 95% intervals, category, share of national added light."),
    ("Main results", P / "national_light_annual.csv", "Annual national settled light, both satellites, with months used."),
    ("Main results", P / "national_latest.csv",
     "National change for the latest 12 months, both satellites (updated monthly; not part of analysis-v1)."),
    ("Main results", P / "drift_summary.csv", "Drift between the two satellites (national and three city cores)."),
    ("Monthly series", P / "provinces_settled_monthly.csv",
     "Suomi NPP, every province and month 2012–2026, settled pixels at 2%, 5% (main) and 10% built-up; coverage and outage flags."),
    ("Monthly series", P / "provinces_settled_monthly_noaa20.csv", "NOAA-20, the same table from Sep 2019."),
    ("Monthly series", P / "background_monthly.csv", "Monthly dark-sky (airglow) background over the desert reference boxes, Suomi NPP."),
    ("Monthly series", P / "background_monthly_noaa20.csv", "The same background for NOAA-20."),
    ("Monthly series", P / "drift_national_ratio_monthly.csv", "Monthly Suomi NPP / NOAA-20 ratio of national settled light."),
    ("Validation", P / "gdp_vs_light.csv", "Annual light vs World Bank GDP (constant 2015 US$), index 2020 = 100."),
    ("Validation", P / "supply_vs_light.csv", "Annual light vs grid electricity supply, imports and domestic generation (Ember)."),
    ("Validation", P / "prices_vs_light.csv", "Monthly light vs WFP diesel and wheat-flour prices, Herat, Mazar and Kabul."),
    ("Validation", P / "growth_decomposition.csv", "Herat, Balkh, Kabul: gain split into newly lit vs already-lit pixels, three thresholds, both satellites."),
    ("Validation", P / "herat_balkh_summary.csv", "Herat and Balkh growth summary."),
    ("Validation", P / "outage_detectability.csv", "Whether each documented power cut shows up as a dip."),
    ("Validation", REPO_ROOT / "data/raw/events/power_events.csv", "14 documented power cuts 2016–2026, each with its source URL."),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = []
    for group, src, desc in FILES:
        dst = OUT / src.name
        if src.exists():
            shutil.copyfile(src, dst)
        elif dst.exists():  # e.g. findings-v2 tables not rebuilt by the monthly update: keep the published copy
            print(f"  {src.name}: source not rebuilt, keeping the published copy")
        else:
            sys.exit(f"missing {src}")
        with open(dst, newline="", encoding="utf-8") as f:
            rows = sum(1 for _ in csv.reader(f)) - 1
        items.append({"group": group, "file": src.name, "url": f"/data/csv/{src.name}", "description": desc,
                      "rows": rows, "bytes": dst.stat().st_size, "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()})
        print(f"  {src.name}: {rows} rows")
    MANIFEST.write_text(json.dumps({"analysis_tag": "analysis-v1", "files": items}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
