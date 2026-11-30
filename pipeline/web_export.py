"""Export the frozen analysis (tag analysis-v1) for the website.

Reads only saved files; no Earth Engine. Writes to web/public/data/:
  provinces.geojson      simplified province shapes + category, % change (both
                         satellites, 95% intervals), added light, settled area,
                         coverage, names (en / fa / ps)
  series/<slug>.json     monthly settled radiance since 2012, both satellites,
                         low-coverage and power-outage flags
  national.json          headline numbers
  sources.json           every dataset actually used, with URL, licence, access date
  events.json            documented power-supply events

    python -m pipeline.web_export
"""

from __future__ import annotations

import json
import re

import geopandas as gpd
import numpy as np
import pandas as pd

from .config import REPO_ROOT, load_config
from . import provinces as prov_mod

PROC = REPO_ROOT / "data/processed"
OUT = REPO_ROOT / "web/public/data"
OSM_NAMES = REPO_ROOT / "data/raw/osm/afg_admin4_names.json"
REPO_URL = "https://github.com/janmojebrz/afghanistan-from-space"
ACCESS = {  # date each source was accessed (from data/SOURCES.md and download logs)
    "earthengine": "2026-11-29", "geoboundaries": "2026-11-29", "worldbank": "2026-11-30",
    "owid": "2026-11-30", "wfp": "2026-11-30", "osm": "2026-11-30", "terrain": "2026-11-30",
    "press": "2026-11-30",
}

# Dari/Pashto province names: OpenStreetMap admin_level=4 relations (name:fa / name:ps).
OSM_EN_FIX = {"Maidan Wardak": "Wardak"}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def clean(v):
    if v is None:
        return None
    if isinstance(v, (float, np.floating)):
        return None if np.isnan(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def osm_names() -> dict:
    d = json.loads(OSM_NAMES.read_text())
    out = {}
    for e in d["elements"]:
        t = e["tags"]
        en = t.get("name:en", "").replace(" Province", "")
        en = OSM_EN_FIX.get(en, en)
        out[en] = {"fa": t.get("name:fa"), "ps": t.get("name:ps"), "osm_relation": e["id"],
                   "iso": t.get("ISO3166-2")}
    return out


def sources(cfg) -> list[dict]:
    ev = pd.read_csv(REPO_ROOT / "data/raw/events/power_events.csv", dtype=str)
    s = [
        {"id": "vnp46a2", "name": "NASA Black Marble VNP46A2, Collection 2 (Suomi NPP VIIRS, daily night lights)",
         "url": "https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2",
         "provider_url": "https://blackmarble.gsfc.nasa.gov/", "license": "NASA open data (no restrictions)",
         "accessed": ACCESS["earthengine"], "used_for": "Night-light radiance, Suomi NPP"},
        {"id": "vj146a2", "name": "NASA Black Marble VJ146A2, Collection 2 (NOAA-20 VIIRS, daily night lights)",
         "url": "https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VJ146A2",
         "provider_url": "https://blackmarble.gsfc.nasa.gov/", "license": "NASA open data (no restrictions)",
         "accessed": ACCESS["earthengine"], "used_for": "Night-light radiance, NOAA-20 (usable from Sep 2019)"},
        {"id": "ghsl_built", "name": "GHSL built-up surface, epoch 2020 (JRC/GHSL/P2023A/GHS_BUILT_S)",
         "url": "https://developers.google.com/earth-engine/datasets/catalog/JRC_GHSL_P2023A_GHS_BUILT_S",
         "provider_url": "https://human-settlement.emergency.copernicus.eu/", "license": "CC BY 4.0 (European Commission JRC)",
         "accessed": ACCESS["earthengine"], "used_for": "Settled-pixel mask (built-up ≥ 5%)"},
        {"id": "ghsl_smod", "name": "GHSL Degree of Urbanisation (SMOD), epoch 2020 (JRC/GHSL/P2023A/GHS_SMOD_V2-0)",
         "url": "https://developers.google.com/earth-engine/datasets/catalog/JRC_GHSL_P2023A_GHS_SMOD_V2-0",
         "provider_url": "https://human-settlement.emergency.copernicus.eu/", "license": "CC BY 4.0 (European Commission JRC)",
         "accessed": ACCESS["earthengine"], "used_for": "Uninhabited desert pixels for the airglow background; Kabul urban area"},
        {"id": "geoboundaries", "name": "geoBoundaries gbOpen, Afghanistan ADM1 (34 provinces), build 2 Nov 2026",
         "url": "https://www.geoboundaries.org/api/current/gbOpen/AFG/ADM1/", "provider_url": "https://www.geoboundaries.org/",
         "license": "Public Domain (per geoBoundaries metadata)", "accessed": ACCESS["geoboundaries"],
         "used_for": "Province boundaries"},
        {"id": "fao_gaul", "name": "FAO GAUL 2025, level 1 (FAO/GAUL/2025/level1)",
         "url": "https://developers.google.com/earth-engine/datasets/catalog/FAO_GAUL_2025_level1",
         "provider_url": "https://www.fao.org/", "license": "FAO terms of use", "accessed": ACCESS["earthengine"],
         "used_for": "Kabul province outline in the Kabul-only series"},
        {"id": "worldbank_gdp", "name": "World Bank WDI: GDP, constant 2015 US$ (NY.GDP.MKTP.KD), Afghanistan",
         "url": "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD?locations=AF",
         "api_url": "https://api.worldbank.org/v2/country/AFG/indicator/NY.GDP.MKTP.KD?format=json&per_page=100",
         "license": "CC BY 4.0", "accessed": ACCESS["worldbank"], "used_for": "GDP comparison"},
        {"id": "ember", "name": "Ember Yearly Electricity Data (via Our World in Data energy dataset)",
         "url": "https://ember-energy.org/data/yearly-electricity-data/", "api_url": "https://github.com/owid/energy-data",
         "license": "CC BY 4.0", "accessed": ACCESS["owid"], "used_for": "Electricity supply, imports, domestic generation"},
        {"id": "wfp", "name": "WFP food prices for Afghanistan (HDX)",
         "url": "https://data.humdata.org/dataset/wfp-food-prices-for-afghanistan", "license": "CC BY-IGO",
         "accessed": ACCESS["wfp"], "used_for": "Wheat flour and diesel retail prices (Herat, Mazar/Balkh, Kabul)"},
        {"id": "osm_names", "name": "OpenStreetMap admin_level=4 relations, Afghanistan (name:fa, name:ps)",
         "url": "https://www.openstreetmap.org/relation/1674803", "license": "ODbL 1.0 (© OpenStreetMap contributors)",
         "accessed": ACCESS["osm"], "used_for": "Dari and Pashto province names"},
        {"id": "protomaps", "name": "Protomaps OpenStreetMap basemap, daily build 20261129 (OSM data to 29 Nov 2026), self-hosted Afghanistan extract",
         "url": "https://maps.protomaps.com/builds/", "build_url": "https://build.protomaps.com/20261129.pmtiles", "license": "ODbL 1.0 (© OpenStreetMap contributors); Protomaps",
         "accessed": ACCESS["osm"], "used_for": "Basemap: places, roads, rivers, borders"},
        {"id": "terrain", "name": "AWS Terrain Tiles (Terrarium encoding), fetched at runtime",
         "url": "https://registry.opendata.aws/terrain-tiles/",
         "attribution_url": "https://github.com/tilezen/joerd/blob/master/docs/attribution.md",
         "license": "Open data; attribution per Mapzen/Tilezen joerd attribution list", "accessed": ACCESS["terrain"],
         "used_for": "3D terrain and hillshading"},
        {"id": "nca_dabs", "name": "nCa, 9 May 2024: DABS import figures (via TOLOnews)",
         "url": "https://www.newscentralasia.net/2024/05/09/afghanistan-to-increase-electricity-imports-from-neighboring-countries/",
         "license": "News article (cited, not redistributed)", "accessed": ACCESS["press"], "used_for": "Electricity imports 1402 (2023/24)"},
        {"id": "jamestown", "name": "Jamestown Foundation, 28 Oct 2025: Uzbekistan–Afghanistan energy partnership",
         "url": "https://jamestown.org/uzbekistan-strengthens-energy-partnership-with-afghanistan/",
         "license": "News article (cited, not redistributed)", "accessed": ACCESS["press"], "used_for": "Uzbek supply 2023"},
        {"id": "xinhua_solar", "name": "Xinhua via The Star, 2 Aug 2026: solar energy gains ground in Afghanistan",
         "url": "https://www.thestar.com.my/aseanplus/aseanplus-news/2026/08/02/solar-energy-gains-ground-in-afghanistan-amid-persistent-power-shortages",
         "license": "News article (cited, not redistributed)", "accessed": ACCESS["press"], "used_for": "Off-grid solar (qualitative)"},
        {"id": "method", "name": "Method, code and frozen results (tag analysis-v1)", "url": f"{REPO_URL}/tree/analysis-v1",
         "license": "MIT (code)", "accessed": ACCESS["press"], "used_for": "Every derived number"},
    ]
    for _, e in ev.drop_duplicates("source_url").iterrows():
        s.append({"id": f"event_{e['event_id']}", "name": f"{e['source_name']}, {e['source_published']}: {e['affected_area']}",
                  "url": e["source_url"], "license": "News article (cited, not redistributed)", "accessed": ACCESS["press"],
                  "used_for": f"Power-supply event {e['event_id']} ({e['start']} to {e['end']})"})
    return s


def latest_12() -> dict | None:
    """National change for the latest 12 months (moves monthly; the headline above stays analysis-v1)."""
    f = PROC / "national_latest.csv"
    if not f.exists():
        return None
    d = pd.read_csv(f).set_index("sensor")
    return {"first": d.loc["snpp", "latest_first"], "last": d.loc["snpp", "latest_last"],
            **{f"pct_{k}": clean(d.loc[k, "pct_change"]) for k in ("snpp", "noaa20")},
            **{f"pct_{k}_lo": clean(d.loc[k, "ci95_low"]) for k in ("snpp", "noaa20")},
            **{f"pct_{k}_hi": clean(d.loc[k, "ci95_high"]) for k in ("snpp", "noaa20")}}


def main():
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "series").mkdir(exist_ok=True)
    names = osm_names()

    cls = pd.read_csv(PROC / "provinces_settled_change_two_satellites.csv").set_index("province")
    whole = pd.read_csv(PROC / "provinces_change.csv").set_index("province")
    s5 = pd.read_csv(PROC / "provinces_settled_monthly.csv")
    s5 = s5[s5["built_threshold"] == cfg["settled"]["main_threshold"]]
    n20 = pd.read_csv(PROC / "provinces_settled_monthly_noaa20.csv")
    bg_s = pd.read_csv(PROC / "background_monthly.csv").pivot(index="month", columns="box", values="ntl_median").mean(axis=1)
    bg_n = pd.read_csv(PROC / "background_monthly_noaa20.csv").pivot(index="month", columns="box", values="ntl_median").mean(axis=1)
    low_share = s5.groupby("province")["low_coverage"].mean()
    events = pd.read_csv(REPO_ROOT / "data/raw/events/power_events.csv", dtype=str)

    g = prov_mod.load_boundaries(cfg)
    g["geometry"] = g.geometry.simplify(0.005, preserve_topology=True)
    feats = []
    for _, r in g.iterrows():
        p = r["province"]
        c = cls.loc[p]
        nm = names.get(p, {})
        props = {
            "id": slug(p), "name_en": p, "name_fa": nm.get("fa"), "name_ps": nm.get("ps"), "iso": nm.get("iso"),
            "osm_relation": nm.get("osm_relation"), "shape_id": r["shape_id"],
            "category": c["category"],
            "pct_snpp": c["pct_change_snpp"], "pct_snpp_lo": c["ci95_low_snpp"], "pct_snpp_hi": c["ci95_high_snpp"],
            "pct_noaa20": c["pct_change_noaa20"], "pct_noaa20_lo": c["ci95_low_noaa20"], "pct_noaa20_hi": c["ci95_high_noaa20"],
            "added_light_snpp": c["lit_light_change_snpp"], "added_light_noaa20": c["lit_light_change_noaa20"],
            "added_radiance_snpp": c["abs_change_adj_snpp"],
            "share_of_national_added_light": c["share_of_national_added_light_snpp"],
            "baseline_radiance_snpp": c["baseline_mean_adj_snpp"], "post_radiance_snpp": c["post_mean_adj_snpp"],
            "settled_km2": c["settled_km2"], "settled_pixels": c["settled_pixels"], "province_km2": r["area_km2"],
            "paired_months_snpp": c["n_paired_months_snpp"], "paired_months_noaa20": c["n_paired_months_noaa20"],
            "low_coverage_share": low_share.get(p), "whole_province_status": whole.loc[p, "status"] if p in whole.index else None,
        }
        feats.append({"type": "Feature", "properties": {k: clean(v) for k, v in props.items()},
                      "geometry": json.loads(gpd.GeoSeries([r.geometry]).to_json())["features"][0]["geometry"]})
        # monthly series
        a = s5[s5["province"] == p].set_index("month")
        b = n20[n20["province"] == p].set_index("month")
        months = sorted(set(a.index) | set(b.index))
        rows = []
        for m in months:
            sa = a.loc[m] if m in a.index else None
            sb = b.loc[m] if m in b.index else None
            rows.append({
                "month": m,
                "snpp": clean(sa["mean"] - bg_s.get(m, np.nan)) if sa is not None and not sa["low_coverage"] else None,
                "noaa20": clean(sb["mean"] - bg_n.get(m, np.nan)) if sb is not None and not sb["low_coverage"] else None,
                "snpp_low_coverage": bool(sa["low_coverage"]) if sa is not None else None,
                "noaa20_low_coverage": bool(sb["low_coverage"]) if sb is not None else None,
                "outage_events": (sa["outage_events"] if sa is not None and isinstance(sa["outage_events"], str) else None),
            })
        ev = events[events["provinces_flagged"].fillna("").str.split(";").apply(lambda l: p in l)]
        (OUT / "series" / f"{slug(p)}.json").write_text(json.dumps({
            "province": p, "id": slug(p), "unit": "nW/cm²/sr, settled pixels (GHSL 2020 built-up ≥ 5%), background-adjusted",
            "key_date": cfg["dates"]["key_date"], "baseline": cfg["provinces"]["baseline"],
            "events": [{"id": e["event_id"], "start": e["start"], "end": e["end"], "description": e["description"],
                        "source_url": e["source_url"], "source_name": e["source_name"]} for _, e in ev.iterrows()],
            "series": rows}, ensure_ascii=False, separators=(",", ":")))
    fc = {"type": "FeatureCollection", "features": feats}
    (OUT / "provinces.geojson").write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")))

    d = pd.read_csv(PROC / "drift_summary.csv")
    nat = d.iloc[0]
    counts = cls["category"].value_counts().to_dict()
    (OUT / "national.json").write_text(json.dumps({
        "baseline_window": cls["baseline_window"].iloc[0], "post_window": cls["post_window"].iloc[0],
        "national_pct_snpp": clean(nat["pct_change_snpp"]), "national_pct_noaa20": clean(nat["pct_change_noaa20"]),
        "relative_drift_pct_per_year": clean(nat["ratio_trend_pct_per_year"]),
        "category_counts": {k: int(v) for k, v in counts.items()},
        "latest": latest_12(),
        "analysis_tag": "analysis-v1", "repo": REPO_URL,
        "findings": f"{REPO_URL}/blob/analysis-v1/docs/findings_v2.md"}, indent=1))
    (OUT / "sources.json").write_text(json.dumps({
        "sources": sources(cfg),
        "considered_not_used": [{"name": "NOAA/EOG VIIRS monthly composites (stray-light corrected)",
                                 "url": "https://eogdata.mines.edu/products/vnl/",
                                 "why": "NOAA-20 Black Marble (VJ146A2) was available in Earth Engine, so EOG was not needed"}]},
        ensure_ascii=False, indent=1))
    events.to_json(OUT / "events.json", orient="records", force_ascii=False, indent=1)
    size = (OUT / "provinces.geojson").stat().st_size / 1e3
    print(f"Wrote {OUT}: provinces.geojson {size:.0f} kB, {len(feats)} series files, sources.json, national.json, events.json")
    missing = [f["properties"]["name_en"] for f in feats if not f["properties"]["name_fa"]]
    print("Provinces without OSM Dari/Pashto name:", missing or "none")


if __name__ == "__main__":
    main()
