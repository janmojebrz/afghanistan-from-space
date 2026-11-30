"use client";

import {
  AttributionControl, Map as MLMap, NavigationControl, ScaleControl, addProtocol, removeProtocol, setWorkerUrl,
  type ExpressionSpecification, type MapLayerMouseEvent,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { useCallback, useEffect, useRef, useState } from "react";
import { BASEMAP_SOURCE, BASEMAP_URL, basemapLayers, setBasemapLanguage } from "@/lib/basemap";
import type { Category, Lang, National, ProvinceProps, ProvinceSeries, Source } from "@/lib/types";
import { CATEGORY_COLORS, CATEGORY_LABELS } from "@/lib/types";
import SidePanel from "./SidePanel";

const TERRAIN_TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
const FIRST_APP_LAYER = "provinces-fill";
const HOME = { center: [67.4, 33.9] as [number, number], zoom: 5.75, pitch: 0, bearing: 0 };
// Matches the basemap extract bbox (scripts/fetch-basemap.sh) so the edge of the tiles stays off-screen.
const BOUNDS: [[number, number], [number, number]] = [[58.5, 27.8], [76.5, 39.6]];
const TILTED = { center: [69.4, 35.0] as [number, number], zoom: 7.4, pitch: 68, bearing: 30 };
const LANGS: { id: Lang; label: string; title: string }[] = [
  { id: "en", label: "English", title: "Map labels in English (OSM name:en)" },
  { id: "fa", label: "دری", title: "Map labels in Dari (OSM name:fa)" },
  { id: "ps", label: "پښتو", title: "Map labels in Pashto. The basemap has no Pashto names (name:ps), so this shows local OSM names, which are often Pashto or Dari" },
];

const fillColor: ExpressionSpecification = [
  "match", ["get", "category"],
  "measurable brighter", CATEGORY_COLORS["measurable brighter"],
  "measurable darker", CATEGORY_COLORS["measurable darker"],
  "no clear change", CATEGORY_COLORS["no clear change"],
  CATEGORY_COLORS["not measurable"],
];

function hatchImage(): ImageData {
  const s = 12;
  const c = document.createElement("canvas");
  c.width = c.height = s;
  const g = c.getContext("2d")!;
  g.fillStyle = "rgba(230,229,225,0.75)";
  g.fillRect(0, 0, s, s);
  g.strokeStyle = "rgba(120,120,115,0.7)";
  g.lineWidth = 1.2;
  g.beginPath();
  g.moveTo(0, s); g.lineTo(s, 0);
  g.moveTo(-s / 2, s / 2); g.lineTo(s / 2, -s / 2);
  g.moveTo(s / 2, s * 1.5); g.lineTo(s * 1.5, s / 2);
  g.stroke();
  return g.getImageData(0, 0, s, s);
}

export default function MapApp() {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const [lang, setLang] = useState<Lang>("en");
  const [is3d, setIs3d] = useState(false);
  const [basemapOk, setBasemapOk] = useState<boolean | null>(null);
  const [features, setFeatures] = useState<ProvinceProps[]>([]);
  const [selected, setSelected] = useState<ProvinceProps | null>(null);
  const [series, setSeries] = useState<ProvinceSeries | null>(null);
  const [sources, setSources] = useState<Record<string, Source>>({});
  const [national, setNational] = useState<National | null>(null);

  const select = useCallback((p: ProvinceProps | null) => {
    setSelected(p);
    setSeries(null);
    const map = mapRef.current;
    if (map) map.setFilter("provinces-selected", ["==", ["get", "id"], p?.id ?? ""]);
    if (p) fetch(`/data/series/${p.id}.json`).then((r) => r.json()).then(setSeries);
  }, []);

  useEffect(() => {
    fetch("/data/sources.json").then((r) => r.json()).then((d) =>
      setSources(Object.fromEntries((d.sources as Source[]).map((s) => [s.id, s]))));
    fetch("/data/national.json").then((r) => r.json()).then(setNational);
  }, []);

  useEffect(() => {
    if (!container.current || mapRef.current) return;
    const initMap = (hasBasemap: boolean) => {
      if (!container.current) return () => {};
      // MapLibre 6 finds its worker relative to its own module URL, which the bundler does not rewrite;
      // serve the (self-contained) worker from public/ instead. Copied there by `npm install` (postinstall).
      setWorkerUrl("/maplibre-gl-worker.mjs");
      const protocol = new Protocol();
      addProtocol("pmtiles", protocol.tile);

      const map = new MLMap({
        container: container.current,
        ...HOME,
        maxPitch: 75,
      maxBounds: BOUNDS,
        hash: true,
        attributionControl: false,
        style: {
          version: 8,
          glyphs: "/fonts/{fontstack}/{range}.pbf",
          sprite: `${typeof window !== "undefined" ? window.location.origin : ""}/sprites/v4/light`,
          sources: {
            ...(hasBasemap ? { [BASEMAP_SOURCE]: {
              type: "vector" as const, url: BASEMAP_URL,
              attribution: '<a href="https://protomaps.com">Protomaps</a> © <a href="https://openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            } } : {}),
            terrain: { type: "raster-dem", tiles: [TERRAIN_TILES], encoding: "terrarium", tileSize: 256, maxzoom: 15,
              attribution: '<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">Terrain: AWS Terrain Tiles (Mapzen/Tilezen sources)</a>' },
            hillshade: { type: "raster-dem", tiles: [TERRAIN_TILES], encoding: "terrarium", tileSize: 256, maxzoom: 12 },
          },
          layers: hasBasemap ? basemapLayers("en") : [{ id: "background", type: "background", paint: { "background-color": "#e9e7e1" } }],
        },
      });
      mapRef.current = map;
      map.addControl(new NavigationControl({ visualizePitch: true }), "top-left");
      map.addControl(new ScaleControl({ unit: "metric" }), "bottom-right");
      map.addControl(new AttributionControl({ compact: true,
        customAttribution: 'Data: NASA Black Marble · GHSL · geoBoundaries — <a href="https://github.com/janmojebrz/afghanistan-from-space">sources</a>' }), "bottom-right");

      map.on("load", async () => {
        map.addLayer({ id: "hillshade", type: "hillshade", source: "hillshade",
          paint: { "hillshade-exaggeration": 0.45, "hillshade-shadow-color": "#5a554c", "hillshade-highlight-color": "#ffffff" } },
          hasBasemap ? "water" : undefined);
        map.setTerrain({ source: "terrain", exaggeration: 1.5 });
        map.setSky({ "sky-color": "#bcd4ec", "horizon-color": "#eef3f8", "fog-color": "#f4f4f2", "sky-horizon-blend": 0.6, "atmosphere-blend": 0.6 });

        map.addImage("hatch", hatchImage(), { pixelRatio: 2 });
        const geo = await fetch("/data/provinces.geojson").then((r) => r.json());
        const props = (geo.features as { properties: ProvinceProps }[]).map((f) => f.properties)
          .sort((a, b) => a.name_en.localeCompare(b.name_en));
        setFeatures(props);
        map.addSource("provinces", { type: "geojson", data: geo, promoteId: "id" });
        map.addLayer({ id: FIRST_APP_LAYER, type: "fill", source: "provinces",
          filter: ["!=", ["get", "category"], "not measurable"],
          paint: { "fill-color": fillColor, "fill-opacity": ["case", ["boolean", ["feature-state", "hover"], false], 0.78, 0.58] } },
          hasBasemap ? "roads_tunnels_other_casing" : undefined);
        map.addLayer({ id: "provinces-hatch", type: "fill", source: "provinces",
          filter: ["==", ["get", "category"], "not measurable"], paint: { "fill-pattern": "hatch", "fill-opacity": 0.9 } },
          hasBasemap ? "roads_tunnels_other_casing" : undefined);
        map.addLayer({ id: "provinces-line", type: "line", source: "provinces",
          paint: { "line-color": "#ffffff", "line-width": ["interpolate", ["linear"], ["zoom"], 4, 0.8, 8, 2] } });
        map.addLayer({ id: "provinces-selected", type: "line", source: "provinces", filter: ["==", ["get", "id"], ""],
          paint: { "line-color": "#111", "line-width": 2.6 } });

        map.once("idle", () => { document.documentElement.dataset.mapReady = "1"; });
      // Deep link: ?province=herat opens that province's panel.
        const params = new URLSearchParams(window.location.search);
      if (params.get("view") === "3d") {
        setIs3d(true);
        map.setPaintProperty(FIRST_APP_LAYER, "fill-opacity",
          ["case", ["boolean", ["feature-state", "hover"], false], 0.55, 0.36]);
        map.jumpTo(TILTED);
      }
      const wanted = params.get("province");
        const hit = props.find((p) => p.id === wanted);
        if (hit) map.once("idle", () => select(hit));

        let hovered: string | null = null;
        for (const id of [FIRST_APP_LAYER, "provinces-hatch"]) {
          map.on("click", id, (e: MapLayerMouseEvent) => select(e.features?.[0]?.properties as unknown as ProvinceProps));
          map.on("mousemove", id, (e: MapLayerMouseEvent) => {
            map.getCanvas().style.cursor = "pointer";
            const fid = e.features?.[0]?.properties?.id as string | undefined;
            if (hovered && hovered !== fid) map.setFeatureState({ source: "provinces", id: hovered }, { hover: false });
            if (fid) { hovered = fid; map.setFeatureState({ source: "provinces", id: fid }, { hover: true }); }
          });
          map.on("mouseleave", id, () => {
            map.getCanvas().style.cursor = "";
            if (hovered) map.setFeatureState({ source: "provinces", id: hovered }, { hover: false });
            hovered = null;
          });
        }
      });
      return () => { map.remove(); mapRef.current = null; removeProtocol("pmtiles"); };
    };
    let cancelled = false;
    let cleanup = () => {};
    fetch("/tiles/afghanistan.pmtiles", { method: "HEAD" })
      .then((r) => r.ok).catch(() => false)
      .then((ok) => { if (!cancelled) { setBasemapOk(ok); cleanup = initMap(ok); } });
    return () => { cancelled = true; cleanup(); };
  }, [select]);


  useEffect(() => {
    const map = mapRef.current;
    if (!map || !basemapOk || !map.getLayer(FIRST_APP_LAYER)) return;
    setBasemapLanguage(map, lang, "hillshade");
  }, [lang, basemapOk]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") select(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [select]);

  const toggle3d = () => {
    const map = mapRef.current;
    if (!map) return;
    const next = !is3d;
    setIs3d(next);
    // Lighter fills in 3D so the relief shows through.
    map.setPaintProperty(FIRST_APP_LAYER, "fill-opacity",
      ["case", ["boolean", ["feature-state", "hover"], false], next ? 0.55 : 0.78, next ? 0.36 : 0.58]);
    map.easeTo({ ...(next ? TILTED : HOME), duration: 2200 });
  };

  const counts = national?.category_counts ?? {};

  return (
    <div className="relative h-dvh w-full overflow-hidden bg-[#e9e7e1]">
      <div className="absolute inset-0">
        <div ref={container} className="h-full w-full" aria-label="Map of Afghanistan by province" role="region" />
      </div>

      <header className="pointer-events-none absolute left-14 right-3 top-3 z-10 md:right-auto md:max-w-[440px]">
        <div className="pointer-events-auto rounded-2xl bg-white/92 p-4 shadow-lg backdrop-blur">
          <h1 className="text-lg font-semibold leading-tight text-neutral-900">Afghanistan from Space</h1>
          <p className="mt-1 text-sm leading-snug text-neutral-600">
            Night-time light in settled areas, year before Aug 2021 vs the latest 12 months.
            {national && (
              <> Nationally <b>{national.national_pct_noaa20 > 0 ? "+" : ""}{national.national_pct_noaa20.toFixed(0)}%</b> (NOAA-20)
                to <b>+{national.national_pct_snpp.toFixed(0)}%</b> (Suomi NPP).</>
            )}
          </p>
          <label className="mt-3 block text-xs font-medium text-neutral-600" htmlFor="province-select">Find a province</label>
          <select id="province-select" className="mt-1 w-full rounded-lg border border-neutral-300 bg-white px-2 py-1.5 text-sm text-neutral-900"
                  value={selected?.id ?? ""} onChange={(e) => select(features.find((f) => f.id === e.target.value) ?? null)}>
            <option value="">Select…</option>
            {features.map((f) => <option key={f.id} value={f.id}>{f.name_en}</option>)}
          </select>
        </div>
      </header>

      <div className="absolute bottom-8 left-3 z-10 w-[230px] rounded-2xl bg-white/92 p-3 text-sm shadow-lg backdrop-blur max-md:hidden">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-neutral-500">Both satellites agree?</h2>
        <ul className="space-y-1.5">
          {(Object.keys(CATEGORY_COLORS) as Category[]).map((c) => (
            <li key={c} className="flex items-center gap-2">
              <span className="inline-block h-3.5 w-5 rounded-sm border border-neutral-300"
                    style={c === "not measurable"
                      ? { backgroundImage: "repeating-linear-gradient(135deg,#e6e5e1 0 3px,#9a9a94 3px 4px)" }
                      : { background: CATEGORY_COLORS[c] }} />
              <span className="text-neutral-800">{CATEGORY_LABELS[c]}</span>
              <span className="ml-auto tabular-nums text-neutral-500">{counts[c] ?? ""}</span>
            </li>
          ))}
        </ul>
        <div className="mt-3 border-t border-neutral-200 pt-2">
          <div className="flex gap-1" role="group" aria-label="Map label language">
            {LANGS.map((l) => (
              <button key={l.id} onClick={() => setLang(l.id)} aria-pressed={lang === l.id} title={l.title}
                      lang={l.id === "en" ? "en" : l.id}
                      className={`flex-1 rounded-md px-2 py-1 text-xs ${lang === l.id ? "bg-neutral-900 text-white" : "bg-neutral-100 text-neutral-700 hover:bg-neutral-200"}`}>
                {l.label}
              </button>
            ))}
          </div>
          <button onClick={toggle3d} aria-pressed={is3d}
                  className="mt-2 w-full rounded-md bg-neutral-100 px-2 py-1 text-xs text-neutral-800 hover:bg-neutral-200">
            {is3d ? "Back to flat view" : "Tilt to 3D (Hindu Kush)"}
          </button>
          <label className="mt-2 flex items-center gap-2 text-xs text-neutral-400">
            <input type="checkbox" disabled aria-describedby="nl-note" /> Night-lights raster
          </label>
          <p id="nl-note" className="text-[11px] text-neutral-400">Coming soon (needs a separate Earth Engine export).</p>
        </div>
      </div>

      <div className="absolute bottom-2 left-3 z-10 flex gap-1 md:hidden">
        {LANGS.map((l) => (
          <button key={l.id} onClick={() => setLang(l.id)} aria-pressed={lang === l.id}
                  className={`rounded-md px-2 py-1 text-xs shadow ${lang === l.id ? "bg-neutral-900 text-white" : "bg-white text-neutral-700"}`}>{l.label}</button>
        ))}
        <button onClick={toggle3d} className="rounded-md bg-white px-2 py-1 text-xs shadow">{is3d ? "2D" : "3D"}</button>
      </div>

      {basemapOk === false && (
        <div role="status" className="absolute left-1/2 top-3 z-10 -translate-x-1/2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900 shadow max-md:top-auto max-md:bottom-14">
          Basemap file missing: run <code>web/scripts/fetch-basemap.sh</code>
        </div>
      )}

      {selected && <SidePanel p={selected} series={series} sources={sources} onClose={() => select(null)} />}
    </div>
  );
}
