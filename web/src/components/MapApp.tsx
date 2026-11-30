"use client";

import {
  AttributionControl, LngLatBounds, Map as MLMap, NavigationControl, ScaleControl, addProtocol, removeProtocol, setWorkerUrl,
  type ExpressionSpecification, type MapLayerMouseEvent,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { useCallback, useEffect, useRef, useState } from "react";
import { BASEMAP_SOURCE, BASEMAP_URL, basemapLayers, majorRoadsLayer, replaceBasemap } from "@/lib/basemap";
import { PlaceLabels } from "@/lib/placeLabels";
import { tileUrl } from "@/lib/tiles";
import type { Category, Lang, Metric, National, ProvinceProps, ProvinceSeries, Source, Theme } from "@/lib/types";
import { BLUE_RAMPS, CATEGORY_COLORS, CATEGORY_LABELS, METRIC_BREAKS } from "@/lib/types";
import IntroCard, { INTRO_KEY } from "./IntroCard";
import NightLights, { type NlDrive } from "./NightLights";
import Tour from "./Tour";
import dynamic from "next/dynamic";

const Cinematic = dynamic(() => import("./Cinematic"), { ssr: false });
import SidePanel from "./SidePanel";

const TERRAIN_TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
const HOME = { center: [67.4, 33.9] as [number, number], zoom: 5.75, pitch: 0, bearing: 0 };
const TILTED = { center: [69.4, 35.0] as [number, number], zoom: 7.4, pitch: 68, bearing: 30 };
// Matches the basemap extract bbox (scripts/fetch-basemap.sh) so the edge of the tiles stays off-screen.
const BOUNDS: [[number, number], [number, number]] = [[58.5, 27.8], [76.5, 39.6]];
const LANGS: { id: Lang; label: string; title: string }[] = [
  { id: "en", label: "English", title: "Map labels in English (OSM name:en)" },
  { id: "fa", label: "دری", title: "Map labels in Dari (OSM name:fa), shaped by the browser" },
  { id: "ps", label: "پښتو", title: "Map labels in Pashto. The basemap has no Pashto names (name:ps), so this shows local OSM names, which are often Pashto or Dari" },
];

const fmtMonth = (m: string) => new Date(`${m}-15`).toLocaleString("en", { month: "short", year: "numeric" });
const urlParam = (k: string) => (typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get(k));
const reducedMotion = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function fillColor(metric: Metric, theme: Theme): ExpressionSpecification {
  const { prop, breaks } = METRIC_BREAKS[metric];
  const ramp = BLUE_RAMPS[theme];
  const step: unknown[] = ["step", ["coalesce", ["get", prop], 0], ramp[0]];
  breaks.forEach((b, i) => step.push(b, ramp[i + 1]));
  return ["match", ["get", "category"],
    "measurable brighter", step as ExpressionSpecification,
    "measurable darker", CATEGORY_COLORS["measurable darker"],
    "no clear change", CATEGORY_COLORS["no clear change"],
    CATEGORY_COLORS["not measurable"]];
}
const fillOpacity = (is3d: boolean): ExpressionSpecification =>
  ["case", ["boolean", ["feature-state", "hover"], false], is3d ? 0.65 : 0.75, is3d ? 0.32 : 0.45];

const THEME_MAP = {
  dark: { hillShadow: "#000000", hillHighlight: "#6d7790", hillAccent: "#1a2233", hillEx: 0.55, line: "#0b1220",
    sky: { "sky-color": "#0b1220", "horizon-color": "#1c2a44", "fog-color": "#0b1220", "sky-horizon-blend": 0.5, "atmosphere-blend": 0.5 },
    hatchBg: "rgba(160,168,184,0.28)", hatchLine: "rgba(220,226,236,0.55)" },
  light: { hillShadow: "#5a554c", hillHighlight: "#ffffff", hillAccent: "#5a554c", hillEx: 0.45, line: "#ffffff",
    sky: { "sky-color": "#bcd4ec", "horizon-color": "#eef3f8", "fog-color": "#f4f4f2", "sky-horizon-blend": 0.6, "atmosphere-blend": 0.6 },
    hatchBg: "rgba(230,229,225,0.75)", hatchLine: "rgba(120,120,115,0.7)" },
} as const;

function hatchImage(theme: Theme): ImageData {
  const s = 12;
  const c = document.createElement("canvas");
  c.width = c.height = s;
  const g = c.getContext("2d")!;
  g.fillStyle = THEME_MAP[theme].hatchBg;
  g.fillRect(0, 0, s, s);
  g.strokeStyle = THEME_MAP[theme].hatchLine;
  g.lineWidth = 1.2;
  g.beginPath();
  g.moveTo(0, s); g.lineTo(s, 0);
  g.moveTo(-s / 2, s / 2); g.lineTo(s / 2, -s / 2);
  g.moveTo(s / 2, s * 1.5); g.lineTo(s * 1.5, s / 2);
  g.stroke();
  return g.getImageData(0, 0, s, s);
}

function firstSymbolId(map: MLMap): string | undefined {
  return map.getStyle().layers?.find((l) => l.type === "symbol")?.id;
}

function bboxOf(geom: GeoJSON.Geometry): LngLatBounds {
  const b = new LngLatBounds();
  const walk = (c: unknown): void => {
    if (Array.isArray(c) && typeof c[0] === "number") b.extend(c as [number, number]);
    else if (Array.isArray(c)) c.forEach(walk);
  };
  if ("coordinates" in geom) walk(geom.coordinates);
  return b;
}

function Seg<T extends string>({ value, options, onChange, label }: {
  value: T; options: { id: T; label: string; title?: string }[]; onChange: (v: T) => void; label: string;
}) {
  return (
    <div className="flex flex-1 gap-1 rounded-lg bg-chip p-0.5" role="radiogroup" aria-label={label}>
      {options.map((o) => (
        <button key={o.id} role="radio" aria-checked={value === o.id} title={o.title} onClick={() => onChange(o.id)}
                lang={o.id === "fa" || o.id === "ps" ? o.id : undefined}
                className={`flex-1 rounded-md px-2 py-1 text-xs transition-colors ${value === o.id ? "bg-chip-active font-semibold text-chip-active-ink" : "text-ink-2 hover:text-ink"}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export default function MapApp() {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const labelsRef = useRef<PlaceLabels | null>(null);
  const geoRef = useRef<GeoJSON.FeatureCollection | null>(null);
  const params = useRef<URLSearchParams>(new URLSearchParams(typeof window !== "undefined" ? window.location.search : ""));
  const [lang, setLang] = useState<Lang>(() => (["en", "fa", "ps"].includes(urlParam("lang") ?? "") ? urlParam("lang") as Lang : "en"));
  const [theme, setTheme] = useState<Theme>(() => (urlParam("theme") === "light" ? "light" : "dark"));
  const [metric, setMetric] = useState<Metric>("pct");
  const [is3d, setIs3d] = useState(false);
  const [ready, setReady] = useState(false);
  const [basemapOk, setBasemapOk] = useState<boolean | null>(null);
  const [features, setFeatures] = useState<ProvinceProps[]>([]);
  const [selected, setSelected] = useState<ProvinceProps | null>(null);
  const [series, setSeries] = useState<ProvinceSeries | null>(null);
  const [sources, setSources] = useState<Record<string, Source>>({});
  const [national, setNational] = useState<National | null>(null);
  const [showIntro, setShowIntro] = useState(false);
  const [nlOn, setNlOn] = useState(() => urlParam("nl") === "1");
  const [mapObj, setMapObj] = useState<MLMap | null>(null);
  const [controlsOpen, setControlsOpen] = useState(false);
  const [touring, setTouring] = useState(false);
  const [cinema, setCinema] = useState(() => urlParam("view") === "cinema");
  const toggleCinema = useCallback((on: boolean) => {
    setCinema(on);
    setControlsOpen(false);
    setTouring(false);
    const u = new URL(window.location.href);
    if (on) u.searchParams.set("view", "cinema"); else u.searchParams.delete("view");
    window.history.replaceState(null, "", u);
  }, []);
  const [drive, setDrive] = useState<NlDrive | null>(null);
  const driveKey = useRef(0);
  const onDrive = useCallback((d: Omit<NlDrive, "key">) => { setNlOn(true); setDrive({ ...d, key: ++driveKey.current }); }, []);
  const startTour = useCallback(() => {
    setShowIntro(false);
    try { localStorage.setItem(INTRO_KEY, "1"); } catch { /* storage unavailable */ }
    setControlsOpen(false);
    setTouring(true);
  }, []);

  useEffect(() => {
    const p = params.current;
    let show = false;
    if (p.get("intro") === "1") show = true;
    else if (p.get("intro") !== "0" && !p.get("province") && !p.get("view") && !p.get("lang") && !p.get("nl")) {
      try { show = !localStorage.getItem(INTRO_KEY); } catch { show = true; }
    }
    if (show) setShowIntro(true);
  }, []);
  const closeIntro = useCallback(() => {
    setShowIntro(false);
    try { localStorage.setItem(INTRO_KEY, "1"); } catch { /* storage unavailable */ }
  }, []);

  const select = useCallback((p: ProvinceProps | null, fly = true) => {
    setSelected(p);
    setSeries(null);
    const map = mapRef.current;
    if (map) map.setFilter("provinces-selected", ["==", ["get", "id"], p?.id ?? ""]);
    if (!p) return;
    fetch(`/data/series/${p.id}.json`).then((r) => r.json()).then(setSeries);
    const f = geoRef.current?.features.find((x) => x.properties?.id === p.id);
    if (map && f && fly) {
      const mobile = window.innerWidth < 768;
      map.fitBounds(bboxOf(f.geometry), {
        padding: mobile ? { top: 90, bottom: Math.round(window.innerHeight * 0.62), left: 24, right: 24 }
                        : { top: 80, bottom: 80, left: window.innerWidth >= 1200 ? 330 : 40, right: 470 },
        maxZoom: 8, pitch: map.getPitch(), bearing: map.getBearing(),
        duration: reducedMotion() ? 0 : 1800,
      });
    }
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    fetch("/data/sources.json").then((r) => r.json()).then((d) =>
      setSources(Object.fromEntries((d.sources as Source[]).map((s) => [s.id, s]))));
    fetch("/data/national.json").then((r) => r.json()).then(setNational);
  }, []);

  // Build the map once; theme / language / metric changes are applied in place below.
  useEffect(() => {
    if (!container.current || mapRef.current) return;
    let cancelled = false;
    let cleanup = () => {};
    const initialTheme = theme, initialLang = lang;

    const initMap = (hasBasemap: boolean) => {
      if (!container.current) return () => {};
      // MapLibre 6 finds its worker relative to its own module URL, which the bundler does not rewrite;
      // serve the (self-contained) worker from public/ instead. Copied there by `npm install` (postinstall).
      setWorkerUrl("/maplibre-gl-worker.mjs");
      const protocol = new Protocol();
      addProtocol("pmtiles", protocol.tile);
      const T = THEME_MAP[initialTheme];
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
          sprite: `${window.location.origin}/sprites/v4/${initialTheme}`,
          sources: {
            ...(hasBasemap ? { [BASEMAP_SOURCE]: {
              type: "vector" as const, url: BASEMAP_URL,
              attribution: '<a href="https://protomaps.com">Protomaps</a> © <a href="https://openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            } } : {}),
            terrain: { type: "raster-dem", tiles: [TERRAIN_TILES], encoding: "terrarium", tileSize: 256, maxzoom: 15,
              attribution: '<a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">Terrain: AWS Terrain Tiles (Mapzen/Tilezen sources)</a>' },
            hillshade: { type: "raster-dem", tiles: [TERRAIN_TILES], encoding: "terrarium", tileSize: 256, maxzoom: 12 },
          },
          layers: hasBasemap ? basemapLayers(initialLang, initialTheme)
            : [{ id: "background", type: "background", paint: { "background-color": initialTheme === "dark" ? "#0b1220" : "#e9e7e1" } }],
        },
      });
      mapRef.current = map;
      if (process.env.NODE_ENV !== "production") (window as unknown as { __map?: MLMap }).__map = map; // for label checks in dev
      map.addControl(new NavigationControl({ visualizePitch: true }), "top-right");
      map.addControl(new ScaleControl({ unit: "metric" }), "bottom-right");
      map.addControl(new AttributionControl({ compact: true,
        customAttribution: 'Data: NASA Black Marble · GHSL · geoBoundaries — <a href="/methods#sources">sources</a>' }), "bottom-right");

      map.on("load", async () => {
        const sym = firstSymbolId(map);
        map.addLayer({ id: "hillshade", type: "hillshade", source: "hillshade",
          paint: { "hillshade-exaggeration": T.hillEx, "hillshade-shadow-color": T.hillShadow,
                   "hillshade-highlight-color": T.hillHighlight, "hillshade-accent-color": T.hillAccent } }, sym);
        map.setTerrain({ source: "terrain", exaggeration: 1.5 });
        map.setSky(T.sky);

        map.addImage("hatch", hatchImage(initialTheme), { pixelRatio: 2 });
        const geo = await fetch("/data/provinces.geojson").then((r) => r.json());
        geoRef.current = geo;
        const props = (geo.features as { properties: ProvinceProps }[]).map((f) => f.properties)
          .sort((a, b) => a.name_en.localeCompare(b.name_en));
        setFeatures(props);
        map.addSource("provinces", { type: "geojson", data: geo, promoteId: "id" });
        map.addLayer({ id: "provinces-fill", type: "fill", source: "provinces",
          filter: ["!=", ["get", "category"], "not measurable"],
          paint: { "fill-color": fillColor("pct", initialTheme), "fill-opacity": fillOpacity(false) } }, sym);
        map.addLayer({ id: "provinces-hatch", type: "fill", source: "provinces",
          filter: ["==", ["get", "category"], "not measurable"], paint: { "fill-pattern": "hatch", "fill-opacity": 0.9 } }, sym);
        if (hasBasemap) map.addLayer(majorRoadsLayer(initialTheme), sym);
        map.addLayer({ id: "provinces-line", type: "line", source: "provinces",
          paint: { "line-color": T.line, "line-opacity": 0.85, "line-width": ["interpolate", ["linear"], ["zoom"], 4, 0.7, 8, 1.8] } }, sym);
        map.addLayer({ id: "provinces-selected", type: "line", source: "provinces", filter: ["==", ["get", "id"], ""],
          paint: { "line-color": initialTheme === "dark" ? "#ffffff" : "#111111", "line-width": 2.8 } }, sym);

        labelsRef.current = new PlaceLabels(map);
        labelsRef.current.setLang(initialLang);

        let hovered: string | null = null;
        for (const id of ["provinces-fill", "provinces-hatch"]) {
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

        const p = params.current;
        if (p.get("view") === "3d") {
          setIs3d(true);
          map.setPaintProperty("provinces-fill", "fill-opacity", fillOpacity(true));
          map.jumpTo(TILTED);
        }
        const hit = props.find((x) => x.id === p.get("province"));
        if (hit) map.once("idle", () => select(hit, false));
        map.once("idle", () => { document.documentElement.dataset.mapReady = "1"; });
        setMapObj(map);
        setReady(true);
      });
      return () => {
        labelsRef.current?.destroy();
        map.remove(); mapRef.current = null; removeProtocol("pmtiles");
      };
    };

    fetch(tileUrl("/tiles/afghanistan.pmtiles"), { method: "HEAD" })
      .then((r) => r.ok).catch(() => false)
      .then((ok) => { if (!cancelled) { setBasemapOk(ok); cleanup = initMap(ok); } });
    return () => { cancelled = true; cleanup(); };
    // Initial theme/lang are read once; later changes are applied by the effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [select]);

  // Theme and language: swap basemap layers in place.
  const applied = useRef<{ theme: Theme; lang: Lang } | null>(null);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    if (!applied.current) { applied.current = { theme, lang }; return; }
    if (applied.current.theme === theme && applied.current.lang === lang) return;
    const themeChanged = applied.current.theme !== theme;
    applied.current = { theme, lang };
    const T = THEME_MAP[theme];
    if (basemapOk) replaceBasemap(map, lang, theme, "hillshade");
    else map.setPaintProperty("background", "background-color", theme === "dark" ? "#0b1220" : "#e9e7e1");
    if (themeChanged) {
      map.setPaintProperty("hillshade", "hillshade-shadow-color", T.hillShadow);
      map.setPaintProperty("hillshade", "hillshade-highlight-color", T.hillHighlight);
      map.setPaintProperty("hillshade", "hillshade-accent-color", T.hillAccent);
      map.setPaintProperty("hillshade", "hillshade-exaggeration", T.hillEx);
      map.setPaintProperty("provinces-line", "line-color", T.line);
      map.setPaintProperty("provinces-selected", "line-color", theme === "dark" ? "#ffffff" : "#111111");
      map.setSky(T.sky);
      if (map.hasImage("hatch")) map.updateImage("hatch", hatchImage(theme));
    }
    labelsRef.current?.setLang(lang);
  }, [theme, lang, ready, basemapOk]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    map.setPaintProperty("provinces-fill", "fill-color", fillColor(metric, theme));
  }, [metric, theme, ready]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || showIntro || touring) return;
      if (controlsOpen) setControlsOpen(false);
      else select(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [select, showIntro, controlsOpen, touring]);

  // Night lights on: dim the province fills so the glow reads; restore when off.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    map.setPaintProperty("provinces-fill", "fill-opacity", nlOn ? 0.08 : fillOpacity(is3d));
    map.setPaintProperty("provinces-hatch", "fill-opacity", nlOn ? 0.15 : 0.9);
  }, [nlOn, ready, is3d]);

  const toggle3d = () => {
    const map = mapRef.current;
    if (!map) return;
    const next = !is3d;
    setIs3d(next);
    if (!nlOn) map.setPaintProperty("provinces-fill", "fill-opacity", fillOpacity(next));
    map.easeTo({ ...(next ? TILTED : HOME), duration: reducedMotion() ? 0 : 2200 });
  };

  const counts = national?.category_counts ?? {};
  const mb = METRIC_BREAKS[metric];
  const rampLabels = [`< ${mb.fmt(mb.breaks[0])}`,
    ...mb.breaks.slice(0, -1).map((b, i) => `${mb.fmt(b)}–${mb.fmt(mb.breaks[i + 1])}`),
    `≥ ${mb.fmt(mb.breaks[mb.breaks.length - 1])}`];

  const controls = (
    <div className="space-y-3">
      <div>
        <h2 className="mb-2 text-[0.7rem] font-semibold uppercase tracking-[0.12em] text-ink-3">Both satellites agree?</h2>
        <ul className="space-y-1.5 text-sm">
          <li>
            <div className="flex items-center gap-2">
              <span className="flex h-3.5 w-10 overflow-hidden rounded-sm" aria-hidden>
                {BLUE_RAMPS[theme].map((c) => <span key={c} className="h-full flex-1" style={{ background: c }} />)}
              </span>
              <span className="text-ink">{CATEGORY_LABELS["measurable brighter"]}</span>
              <span className="ml-auto tabular-nums text-ink-3">{counts["measurable brighter"] ?? ""}</span>
            </div>
            <div className="mt-2 pl-12">
              <Seg label="Shade brighter provinces by" value={metric} onChange={setMetric}
                   options={[{ id: "pct", label: "% change" }, { id: "light", label: "Added light" }]} />
              <ol className="mt-1.5 grid grid-cols-5 gap-0.5 text-[0.62rem] leading-tight text-ink-3" aria-label={mb.label}>
                {BLUE_RAMPS[theme].map((c, i) => (
                  <li key={c}><span className="mb-0.5 block h-1.5 rounded-sm" style={{ background: c }} />{rampLabels[i]}</li>
                ))}
              </ol>
            </div>
          </li>
          {(["measurable darker", "no clear change", "not measurable"] as Category[]).map((c) => (
            <li key={c} className="flex items-center gap-2">
              <span className="inline-block h-3.5 w-10 rounded-sm" aria-hidden
                    style={c === "not measurable"
                      ? { backgroundImage: "repeating-linear-gradient(135deg,#bfc4cc 0 3px,#6b7280 3px 4px)" }
                      : { background: CATEGORY_COLORS[c] }} />
              <span className="text-ink">{CATEGORY_LABELS[c]}</span>
              <span className="ml-auto tabular-nums text-ink-3">{counts[c] ?? ""}</span>
            </li>
          ))}
        </ul>
      </div>
      <div className="space-y-2 border-t border-line pt-3">
        <Seg label="Map label language" value={lang} onChange={setLang} options={LANGS} />
        <div className="flex gap-2">
          <Seg label="Map theme" value={theme} onChange={setTheme} options={[{ id: "dark", label: "Night" }, { id: "light", label: "Day" }]} />
          <button onClick={toggle3d} aria-pressed={is3d}
                  className={`flex-1 rounded-lg px-2 py-1 text-xs transition-colors ${is3d ? "bg-chip-active font-semibold text-chip-active-ink" : "bg-chip text-ink-2 hover:text-ink"}`}>
            {is3d ? "Flat view" : "3D Hindu Kush"}
          </button>
        </div>
        <button onClick={() => { setNlOn((v) => !v); setControlsOpen(false); }} aria-pressed={nlOn}
                className={`w-full rounded-lg px-2 py-1.5 text-xs font-semibold transition-colors ${nlOn ? "bg-[#f59e0b] text-[#1a1205]" : "bg-chip text-ink-2 hover:text-ink"}`}>
          {nlOn ? "Night lights on (monthly NASA data)" : "Show night lights 2012–2026"}
        </button>
        <button onClick={() => toggleCinema(true)}
                className="w-full rounded-lg border border-[#f5c46b]/50 px-2 py-1.5 text-xs font-semibold text-ink hover:bg-chip">
          ✦ Cinematic mode: light as height
        </button>
      </div>
    </div>
  );

  return (
    <div className="relative h-dvh w-full overflow-hidden bg-[var(--bg)]">
      <div className="absolute inset-0">
        <div ref={container} className="h-full w-full" aria-label="Map of Afghanistan by province" role="region" />
      </div>

      <header hidden={touring || cinema} className="pointer-events-none absolute left-3 right-14 top-3 z-10 md:right-auto md:w-[400px]">
        <div className="pointer-events-auto rounded-2xl border border-line bg-panel p-4 shadow-xl backdrop-blur-md">
          <h1 className="text-[1.05rem] font-semibold tracking-tight text-ink">Afghanistan from Space</h1>
          <p className="mt-1 text-[0.85rem] leading-snug text-ink-2 max-md:hidden">
            Night-time light in settled areas, year before Aug 2021 vs the latest 12 months.
            {national && (
              <> Nationally <b className="text-ink">+{national.national_pct_noaa20.toFixed(0)}%</b> (NOAA-20)
                to <b className="text-ink">+{national.national_pct_snpp.toFixed(0)}%</b> (Suomi NPP).</>
            )}
          </p>
          {national?.latest && (
            <p className="mt-1 text-[0.72rem] leading-snug text-ink-3 max-md:hidden"
               title="Same provinces and rules as the headline, recomputed each month. The headline stays frozen at analysis-v1.">
              Latest 12 months ({fmtMonth(national.latest.first)}–{fmtMonth(national.latest.last)}, updated monthly):{" "}
              +{national.latest.pct_noaa20.toFixed(0)}% to +{national.latest.pct_snpp.toFixed(0)}%
            </p>
          )}
          <label className="mt-3 block text-[0.7rem] font-medium uppercase tracking-[0.1em] text-ink-3 max-md:sr-only" htmlFor="province-select">Find a province</label>
          <select id="province-select" className="mt-1 w-full rounded-lg border border-line bg-panel-solid px-2 py-1.5 text-sm text-ink"
                  value={selected?.id ?? ""} onChange={(e) => select(features.find((f) => f.id === e.target.value) ?? null)}>
            <option value="">{features.length ? "Select a province…" : "Loading…"}</option>
            {features.map((f) => <option key={f.id} value={f.id}>{f.name_en}</option>)}
          </select>
          <button onClick={startTour} disabled={!mapObj}
                  className="mt-2 w-full rounded-lg border border-line px-2 py-1.5 text-xs font-semibold text-ink hover:bg-chip disabled:opacity-50">
            Take the 2-minute tour
          </button>
          <a href="/methods" className="mt-2 block text-center text-xs text-accent underline hover:opacity-80">Methods &amp; data downloads</a>
        </div>
      </header>

      {/* Desktop: legend + settings card. Phone: a button that opens the same card as a bottom sheet. */}
      <div className={`absolute bottom-8 left-3 z-10 w-[300px] rounded-2xl border border-line bg-panel p-4 shadow-xl backdrop-blur-md max-md:hidden ${touring || cinema ? "hidden" : ""}`}>
        {controls}
      </div>
      {!selected && !touring && !cinema && (
        <button onClick={() => setControlsOpen(true)} aria-expanded={controlsOpen} aria-controls="mobile-controls"
                className="absolute bottom-10 left-3 z-10 rounded-full border border-line bg-panel px-4 py-2 text-sm font-medium text-ink shadow-xl backdrop-blur-md md:hidden">
          Legend & settings
        </button>
      )}
      {controlsOpen && (
        <div id="mobile-controls" role="dialog" aria-label="Legend and settings"
             className="absolute inset-x-0 bottom-0 z-20 max-h-[75vh] overflow-y-auto rounded-t-3xl border-t border-line bg-panel-solid p-5 pt-3 shadow-2xl md:hidden">
          <div className="relative mb-3 flex justify-center">
            <span className="h-1 w-10 rounded-full bg-line" aria-hidden />
            <button onClick={() => setControlsOpen(false)} aria-label="Close legend and settings"
                    className="absolute -top-1 right-0 rounded-full px-2 py-1 text-ink-2 hover:bg-chip">✕</button>
          </div>
          {controls}
        </div>
      )}

      {basemapOk === false && (
        <div role="status" className="absolute left-1/2 top-3 z-10 -translate-x-1/2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900 shadow max-md:top-auto max-md:bottom-24">
          Basemap file missing: run <code>web/scripts/fetch-basemap.sh</code>
        </div>
      )}

      {nlOn && !cinema && mapObj && basemapOk !== null && (
        <NightLights map={mapObj} theme={theme} lang={lang} basemapOk={basemapOk} drive={drive} compact={touring}
                     onClose={() => { setNlOn(false); setDrive(null); }} />
      )}
      {selected && !touring && !cinema && <SidePanel p={selected} series={series} sources={sources} onClose={() => select(null)} />}
      {cinema && mapObj && ready && <Cinematic map={mapObj} onExit={() => { toggleCinema(false); mapObj.easeTo({ ...HOME, duration: reducedMotion() ? 0 : 1800 }); }} />}
      {touring && mapObj && <Tour map={mapObj} onDrive={onDrive} onClose={() => setTouring(false)} />}
      {showIntro && <IntroCard onClose={closeIntro} onTour={startTour} />}
    </div>
  );
}
