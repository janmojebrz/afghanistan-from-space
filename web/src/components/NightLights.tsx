import { Map as MLMap, type ExpressionSpecification, type MapLayerMouseEvent } from "maplibre-gl";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BASEMAP_SOURCE, BASEMAP_URL, basemapLayers } from "@/lib/basemap";
import { pmtilesUrl } from "@/lib/tiles";
import type { Lang, Theme } from "@/lib/types";

/** Display frames made by scripts/make_ntl_tiles.py (web/public/data/ntl_frames.json). */
type Frame = {
  id: string; kind: "month" | "quarter"; label: string; months: string[]; url: string; change_url: string;
  source: { collection: string; band: string; catalog: string; date_ranges: [string, string][]; background_subtracted: number[] };
};
type Stops = [number, number[]][];
type Meta = {
  scale: { min: number; max: number; stops: Stops };
  change: { baseline: [string, string]; clip: number; stops: Stops; min_radiance: number };
  pixel_m: number; mask: string; frames: Frame[];
};
type Place = { lon: number; lat: number; px: number; province: string | null; base: number; v: number[]; cov: number[] };
type Places = { frames: string[]; places: Place[] };
export type Mode = "light" | "change";
/** Set by the guided tour: show this frame ("latest" or a frame id) in this mode. */
export type NlDrive = { mode: Mode; frame: string; key: number };

const BEFORE_ID = "2021-07";
const LAYER_BEFORE = "provinces-line";
const CIRCLES = "ntl-places";
const FADE_MS = 650;
const STEP_MS = 1100;
const CITY_ZOOM = 8.6; // from here the real ~460 m pixels are drawn without smoothing between them
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const SMOOTH_NOTE = "Display smoothed for visibility; analysis uses unsmoothed data.";

const monthName = (m: string) => `${MONTHS[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
export const fmtFrame = (f: Frame) => (f.kind === "quarter" ? f.label : monthName(f.id));
const window3 = (f: Frame) =>
  f.months.length > 1 ? `${monthName(f.months[0])}–${monthName(f.months[f.months.length - 1])}` : monthName(f.months[0]);

const layerId = (mode: Mode, f: Frame) => `ntl-${mode}-${f.id}`;
const rasterSource = (mode: Mode, f: Frame) =>
  ({ type: "raster" as const, url: pmtilesUrl(mode === "light" ? f.url : f.change_url), tileSize: 256 });
/** Raster opacity: fades in from country zoom (where the circles are) to city zoom; `t` is the crossfade. */
const rasterOpacity = (t: number, circles: boolean): ExpressionSpecification | number =>
  circles ? ["interpolate", ["linear"], ["zoom"], 5.5, 0.3 * t, 7.2, 0.95 * t] : 0.95 * t;

function ramp(stops: Stops, lo: number, hi: number) {
  return `linear-gradient(90deg, ${stops.map(([t, c]) =>
    `rgba(${c[0]},${c[1]},${c[2]},${Math.max(0.15, c[3] / 255).toFixed(2)}) ${(((t - lo) / (hi - lo)) * 100).toFixed(0)}%`).join(", ")})`;
}
const rgb = (c: number[]) => `rgb(${c[0]},${c[1]},${c[2]})`;
const colorExpr = (stops: Stops, input: ExpressionSpecification): ExpressionSpecification =>
  ["interpolate", ["linear"], input, ...stops.flatMap(([t, c]) => [t, rgb(c)])] as ExpressionSpecification;

function SourceLine({ f }: { f: Frame }) {
  const r = f.source.date_ranges;
  const end = r.length ? new Date(new Date(r[r.length - 1][1]).getTime() - 864e5).toISOString().slice(0, 10) : "";
  return (
    <span>
      <a href={f.source.catalog} target="_blank" rel="noopener noreferrer" className="text-accent underline hover:opacity-80">
        NASA Black Marble VNP46A2</a>{" "}
      (<code className="text-[0.7rem]">{f.source.collection}</code>), {r.length ? `${r[0][0]} to ${end}` : f.id},
      mean of {f.months.length} monthly composites; background-adjusted
    </span>
  );
}

export default function NightLights({ map, theme, lang, basemapOk, onClose, drive, compact = false }: {
  map: MLMap; theme: Theme; lang: Lang; basemapOk: boolean; onClose: () => void; drive?: NlDrive | null; compact?: boolean;
}) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [places, setPlaces] = useState<Places | null>(null);
  const [idx, setIdx] = useState(-1);
  const [mode, setMode] = useState<Mode>("light");
  const [playing, setPlaying] = useState(false);
  const [compare, setCompare] = useState(false);
  const [split, setSplit] = useState(0.5);
  const [hover, setHover] = useState<number | null>(null);
  const [info, setInfo] = useState(false); // phone: sources and details folded away
  const overlayEl = useRef<HTMLDivElement>(null);
  const overlay = useRef<MLMap | null>(null);
  const layers = useRef<Map<string, number>>(new Map()); // layer id -> current crossfade weight
  const current = useRef<string | null>(null);
  const anim = useRef<number>(0);
  const circleState = useRef<{ r: number; c: number; a: number }[]>([]);
  const circleAnim = useRef<number>(0);

  useEffect(() => {
    Promise.all([fetch("/data/ntl_frames.json").then((r) => r.json()), fetch("/data/ntl_places.json").then((r) => r.json())])
      .then(([m, p]: [Meta, Places]) => {
        setMeta(m);
        setPlaces(p);
        const qs = new URLSearchParams(window.location.search);
        const i = m.frames.findIndex((f) => f.id === qs.get("frame"));
        setIdx(i >= 0 ? i : m.frames.length - 1);
        if (qs.get("mode") === "change") setMode("change");
        else if (qs.get("compare") === "1") setCompare(true);
      });
  }, []);
  const frames = useMemo(() => meta?.frames ?? [], [meta]);
  const beforeIdx = frames.findIndex((f) => f.id === BEFORE_ID);
  const latest = frames.length - 1;
  const circlesOn = !compare;

  // The tour drives frame and mode: adjust state while rendering when a new drive arrives.
  const [seenDrive, setSeenDrive] = useState<number | null>(null);
  if (drive && frames.length && drive.key !== seenDrive) {
    setSeenDrive(drive.key);
    const i = drive.frame === "latest" ? frames.length - 1 : frames.findIndex((f) => f.id === drive.frame);
    setPlaying(false);
    setCompare(false);
    setMode(drive.mode);
    if (i >= 0) setIdx(i);
  }

  // --- rasters: keep the shown frame and the next two loaded; crossfade when the shown frame changes ---
  const ensure = useCallback((m: Mode, f: Frame) => {
    const id = layerId(m, f);
    if (!map.getSource(id)) map.addSource(id, rasterSource(m, f));
    if (!map.getLayer(id)) {
      const before = map.getLayer(`${CIRCLES}-glow`) ? `${CIRCLES}-glow` : map.getLayer(LAYER_BEFORE) ? LAYER_BEFORE : undefined;
      map.addLayer({ id, type: "raster", source: id, paint: {
        "raster-opacity": 0, "raster-fade-duration": 0, "raster-opacity-transition": { duration: 0, delay: 0 },
        "raster-resampling": map.getZoom() >= CITY_ZOOM ? "nearest" : "linear" } }, before);
      layers.current.set(id, 0);
    }
    return id;
  }, [map]);

  const drop = useCallback((id: string) => {
    if (map.getLayer(id)) map.removeLayer(id);
    if (map.getSource(id)) map.removeSource(id);
    layers.current.delete(id);
  }, [map]);

  // One animation loop moves every raster layer toward its goal weight (shown frame 1, others 0).
  // Layers are dropped only once fully faded out, so an interrupted fade never blinks to empty.
  const goal = useRef<string | null>(null);
  const keepIds = useRef<Set<string>>(new Set());
  const circlesOnRef = useRef(circlesOn);
  const animate = useCallback(() => {
    cancelAnimationFrame(anim.current);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let last = performance.now();
    const step = () => {
      const now = performance.now();
      const dw = reduced ? 1 : (now - last) / FADE_MS;
      last = now;
      let moving = false;
      for (const [id, w] of [...layers.current]) {
        if (!map.getLayer(id)) { layers.current.delete(id); continue; }
        const to = id === goal.current ? 1 : 0;
        const nw = to > w ? Math.min(1, w + dw) : Math.max(0, w - dw);
        if (nw !== to) moving = true;
        if (nw !== w) {
          layers.current.set(id, nw);
          map.setPaintProperty(id, "raster-opacity", rasterOpacity(nw * nw * (3 - 2 * nw), circlesOnRef.current));
        }
        if (nw === 0 && to === 0 && !keepIds.current.has(id)) drop(id);
      }
      if (moving) anim.current = requestAnimationFrame(step);
    };
    step();
  }, [map, drop]);

  useEffect(() => {
    if (!frames.length || idx < 0) return;
    const target = ensure(mode, frames[idx]);
    const preload = playing ? [1, 2].map((d) => ensure(mode, frames[(idx + d) % frames.length])) : [];
    keepIds.current = new Set([target, ...preload]);
    for (const [id, w] of [...layers.current]) if (w === 0 && !keepIds.current.has(id)) drop(id);
    let done = false;
    const show = () => { if (done) return; done = true; goal.current = target; current.current = target; animate(); };
    // Wait until the new frame's tiles for this view are in, so the swap never fades to empty.
    if (map.isSourceLoaded(target)) { show(); return; }
    const onData = () => { if (map.isSourceLoaded(target)) show(); };
    map.on("sourcedata", onData);
    const fallback = window.setTimeout(show, 2500);
    return () => { done = true; map.off("sourcedata", onData); window.clearTimeout(fallback); };
  }, [map, frames, idx, mode, playing, ensure, drop, animate]);

  // Circles shown or hidden (compare): re-apply the zoom fade to the visible raster.
  useEffect(() => {
    circlesOnRef.current = circlesOn;
    for (const [id, w] of layers.current) if (map.getLayer(id)) map.setPaintProperty(id, "raster-opacity", rasterOpacity(w * w * (3 - 2 * w), circlesOn));
  }, [map, circlesOn]);

  // Real pixels at city zoom, smooth between pixels below it.
  useEffect(() => {
    const onZoom = () => {
      const r = map.getZoom() >= CITY_ZOOM ? "nearest" : "linear";
      for (const id of layers.current.keys()) if (map.getLayer(id) && map.getPaintProperty(id, "raster-resampling") !== r)
        map.setPaintProperty(id, "raster-resampling", r);
    };
    map.on("zoomend", onZoom);
    return () => { map.off("zoomend", onZoom); };
  }, [map]);

  // --- circles at country zoom: one per lit area, area proportional to its light ---
  useEffect(() => {
    if (!places || !meta) return;
    const fc: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: places.places.map((p, i) => ({
      type: "Feature", id: i, geometry: { type: "Point", coordinates: [p.lon, p.lat] }, properties: { i } })) };
    if (!map.getSource(CIRCLES)) map.addSource(CIRCLES, { type: "geojson", data: fc });
    const before = map.getLayer(LAYER_BEFORE) ? LAYER_BEFORE : undefined;
    const r = (k: number): ExpressionSpecification => ["*", k, ["coalesce", ["feature-state", "r"], 0]];
    const radius = (k: number): ExpressionSpecification =>
      ["interpolate", ["exponential", 1.7], ["zoom"], 4, r(0.45 * k), 6, r(1.4 * k), 8, r(4 * k)];
    const fade = (a: number): ExpressionSpecification =>
      ["interpolate", ["linear"], ["zoom"], 6.4, ["*", a, ["coalesce", ["feature-state", "a"], 0]], 7.4, 0];
    if (!map.getLayer(`${CIRCLES}-glow`)) map.addLayer({ id: `${CIRCLES}-glow`, type: "circle", source: CIRCLES, paint: {
      "circle-radius": radius(2.6), "circle-blur": 1, "circle-opacity": fade(0.45), "circle-pitch-alignment": "map" } }, before);
    if (!map.getLayer(`${CIRCLES}-core`)) map.addLayer({ id: `${CIRCLES}-core`, type: "circle", source: CIRCLES, paint: {
      "circle-radius": radius(1), "circle-blur": 0.55, "circle-opacity": fade(0.95), "circle-pitch-alignment": "map" } }, before);
    const enter = (e: MapLayerMouseEvent) => { map.getCanvas().style.cursor = "crosshair"; setHover(Number(e.features?.[0]?.id ?? -1)); };
    const leave = () => { map.getCanvas().style.cursor = ""; setHover(null); };
    map.on("mousemove", `${CIRCLES}-core`, enter);
    map.on("mouseleave", `${CIRCLES}-core`, leave);
    return () => {
      map.off("mousemove", `${CIRCLES}-core`, enter);
      map.off("mouseleave", `${CIRCLES}-core`, leave);
      for (const id of [`${CIRCLES}-core`, `${CIRCLES}-glow`]) if (map.getLayer(id)) map.removeLayer(id);
      if (map.getSource(CIRCLES)) map.removeSource(CIRCLES);
    };
  }, [map, places, meta]);

  // Circle colour: brightness per pixel (light mode) or change vs the baseline year (change mode).
  useEffect(() => {
    if (!meta || !map.getLayer(`${CIRCLES}-core`)) return;
    const input: ExpressionSpecification = ["coalesce", ["feature-state", "c"], 0];
    const col = mode === "light" ? colorExpr(meta.scale.stops.map(([t, c]) => [t, c]), input) : colorExpr(meta.change.stops, input);
    for (const id of [`${CIRCLES}-core`, `${CIRCLES}-glow`]) map.setPaintProperty(id, "circle-color", col);
    map.setLayoutProperty(`${CIRCLES}-core`, "visibility", circlesOn ? "visible" : "none");
    map.setLayoutProperty(`${CIRCLES}-glow`, "visibility", circlesOn ? "visible" : "none");
  }, [map, meta, mode, circlesOn, places]);

  // Circle size and colour per frame, tweened in step with the raster crossfade.
  useEffect(() => {
    if (!places || !meta || idx < 0 || !map.getSource(CIRCLES)) return;
    const lo = Math.log10(meta.scale.min), hi = Math.log10(meta.scale.max);
    const target = places.places.map((p) => {
      const v = p.v[idx], cov = p.cov[idx];
      const c = mode === "light"
        ? Math.min(1, Math.max(0, (Math.log10(Math.max(v / p.px, meta.scale.min)) - lo) / (hi - lo)) * 1.6)
        : Math.max(-2, Math.min(2, Math.log2((v + 1) / (p.base + 1))));
      return { r: Math.sqrt(v) * 0.55, c, a: cov < 0.3 ? 0 : cov < 0.7 ? 0.45 : 1 };
    });
    const from = circleState.current.length === target.length ? circleState.current : target;
    const t0 = performance.now();
    cancelAnimationFrame(circleAnim.current);
    const step = () => {
      const k = Math.min(1, (performance.now() - t0) / FADE_MS);
      const e = k * k * (3 - 2 * k);
      const now = target.map((t, i) => ({ r: from[i].r + (t.r - from[i].r) * e, c: from[i].c + (t.c - from[i].c) * e, a: from[i].a + (t.a - from[i].a) * e }));
      now.forEach((s, i) => map.setFeatureState({ source: CIRCLES, id: i }, s));
      circleState.current = now;
      if (k < 1) circleAnim.current = requestAnimationFrame(step);
    };
    step();
    return () => cancelAnimationFrame(circleAnim.current);
  }, [map, places, meta, idx, mode]);

  // Remove everything on close.
  useEffect(() => () => {
    cancelAnimationFrame(anim.current);
    for (const id of [...layers.current.keys()]) {
      if (map.getLayer(id)) map.removeLayer(id);
      if (map.getSource(id)) map.removeSource(id);
    }
    layers.current.clear();
  }, [map]);

  // Play: advance one frame per step, looping.
  useEffect(() => {
    if (!playing || !frames.length) return;
    const t = window.setInterval(() => setIdx((i) => (i + 1) % frames.length), STEP_MS);
    return () => window.clearInterval(t);
  }, [playing, frames.length]);

  // Compare: main map shows Jul 2021, a synced overlay map (clipped by the divider) shows the latest frame.
  useEffect(() => {
    if (!compare || !overlayEl.current || !frames.length || beforeIdx < 0) return;
    setPlaying(false);
    setIdx(beforeIdx);
    map.easeTo({ pitch: 0, bearing: 0, duration: 600 });
    const after = frames[latest];
    const o = new MLMap({
      container: overlayEl.current, interactive: false, attributionControl: false,
      center: map.getCenter(), zoom: map.getZoom(), bearing: 0, pitch: 0,
      style: {
        version: 8,
        glyphs: "/fonts/{fontstack}/{range}.pbf",
        sprite: `${window.location.origin}/sprites/v4/${theme}`,
        sources: {
          ...(basemapOk ? { [BASEMAP_SOURCE]: { type: "vector" as const, url: BASEMAP_URL } } : {}),
          after: rasterSource("light", after),
          provinces: { type: "geojson", data: "/data/provinces.geojson" },
        },
        layers: [
          ...(basemapOk ? basemapLayers(lang === "en" ? "en" : "fa", theme).filter((l) => l.type !== "symbol" || lang === "en")
            : [{ id: "bg", type: "background" as const, paint: { "background-color": theme === "dark" ? "#0b1220" : "#e9e7e1" } }]),
          { id: "after", type: "raster", source: "after", paint: { "raster-opacity": 0.95, "raster-fade-duration": 0,
            "raster-resampling": map.getZoom() >= CITY_ZOOM ? "nearest" : "linear" } },
          { id: "provinces-line", type: "line", source: "provinces",
            paint: { "line-color": theme === "dark" ? "#0b1220" : "#ffffff", "line-opacity": 0.85, "line-width": 1 } },
        ],
      },
    });
    overlay.current = o;
    const sync = () => o.jumpTo({ center: map.getCenter(), zoom: map.getZoom(), bearing: map.getBearing(), pitch: map.getPitch() });
    const res = () => o.getLayer("after") && o.setPaintProperty("after", "raster-resampling", map.getZoom() >= CITY_ZOOM ? "nearest" : "linear");
    map.on("move", sync);
    map.on("zoomend", res);
    return () => { map.off("move", sync); map.off("zoomend", res); o.remove(); overlay.current = null; };
  }, [compare, map, frames, beforeIdx, latest, theme, lang, basemapOk]);

  const dragging = useRef(false);
  const onPointer = useCallback((e: React.PointerEvent) => {
    if (!dragging.current) return;
    setSplit(Math.min(0.97, Math.max(0.03, e.clientX / window.innerWidth)));
  }, []);

  if (!meta || idx < 0) return null;
  const f = frames[idx];
  const after = frames[latest];
  const canCompare = beforeIdx >= 0 && beforeIdx !== latest;
  const hp = hover !== null && hover >= 0 && places ? places.places[hover] : null;
  const baseLabel = `${monthName(meta.change.baseline[0])}–${monthName(meta.change.baseline[1])}`;
  const firstMonthly = frames.findIndex((x) => x.kind === "month");

  return (
    <>
      {compare && canCompare && (
        <>
          <div ref={overlayEl} className="pointer-events-none absolute inset-0 z-[5]"
               style={{ clipPath: `inset(0 0 0 ${split * 100}%)` }} aria-hidden />
          <div className="absolute inset-y-0 z-[6] w-0" style={{ left: `${split * 100}%` }}
               onPointerMove={onPointer} onPointerUp={() => { dragging.current = false; }}>
            <div className="absolute inset-y-0 -left-px w-0.5 bg-white/80 shadow-[0_0_8px_rgba(0,0,0,0.6)]" />
            <button role="slider" aria-label="Compare divider: left Jul 2021, right latest month"
                    aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(split * 100)}
                    onPointerDown={(e) => { dragging.current = true; (e.target as HTMLElement).setPointerCapture(e.pointerId); }}
                    onPointerMove={onPointer} onPointerUp={() => { dragging.current = false; }}
                    onKeyDown={(e) => {
                      if (e.key === "ArrowLeft") setSplit((s) => Math.max(0.03, s - 0.03));
                      if (e.key === "ArrowRight") setSplit((s) => Math.min(0.97, s + 0.03));
                    }}
                    className="absolute top-1/2 -left-5 flex h-10 w-10 -translate-y-1/2 cursor-ew-resize touch-none items-center justify-center rounded-full border border-white/70 bg-black/70 text-white shadow-lg">
              ⇔
            </button>
            <span className="absolute top-24 right-3 whitespace-nowrap rounded-md bg-black/70 px-2 py-1 text-xs font-semibold text-white">
              {fmtFrame(frames[beforeIdx])}</span>
            <span className="absolute top-24 left-3 whitespace-nowrap rounded-md bg-black/70 px-2 py-1 text-xs font-semibold text-white">
              {fmtFrame(after)}</span>
          </div>
        </>
      )}

      <section aria-label="Night-lights time slider"
               className={`absolute inset-x-3 z-10 rounded-2xl border border-line bg-panel shadow-xl backdrop-blur-md ${compact ? "bottom-3 p-3 md:p-4" : "bottom-24 p-4"}
                          md:inset-x-auto md:bottom-8 md:right-3 md:w-[540px] xl:right-auto xl:left-1/2 xl:w-[580px] xl:-translate-x-1/2`}>
        <div className="flex items-center gap-3">
          <button onClick={() => { setCompare(false); setPlaying((p) => !p); }} aria-pressed={playing}
                  aria-label={playing ? "Pause animation" : "Play animation"}
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-chip-active text-chip-active-ink">
            {playing ? "❚❚" : "▶"}
          </button>
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between gap-2">
              <span className="whitespace-nowrap text-lg font-semibold tabular-nums text-ink" aria-live="polite">
                {compare && canCompare ? `${fmtFrame(frames[beforeIdx])} ↔ ${fmtFrame(after)}` : fmtFrame(f)}
              </span>
              <span className="truncate text-[0.7rem] text-ink-3 max-md:hidden">
                {f.kind === "quarter" ? "quarterly frame (3-month mean)" : `monthly frame: mean of ${window3(f)}`}
              </span>
            </div>
            <input type="range" min={0} max={latest} value={idx} disabled={compare}
                   onChange={(e) => { setPlaying(false); setIdx(Number(e.target.value)); }}
                   aria-label="Frame" aria-valuetext={fmtFrame(f)} className="mt-1 w-full accent-[#f59e0b]" />
            <div className={`relative h-3 text-[0.62rem] text-ink-3 ${compact ? "max-md:hidden" : ""}`}>
              <span className="absolute left-0">{fmtFrame(frames[0])}</span>
              {firstMonthly > 0 && (
                <span className="absolute -translate-x-1/2" style={{ left: `${(firstMonthly / latest) * 100}%` }}>2021</span>
              )}
              <span className="absolute right-0">{fmtFrame(after)}</span>
            </div>
            <div className={`mt-0.5 flex text-[0.58rem] uppercase tracking-wide text-ink-3 ${compact ? "max-md:hidden" : ""}`} aria-hidden>
              <span style={{ width: `${(firstMonthly / latest) * 100}%` }} className="border-t border-line pt-0.5">quarterly</span>
              <span className="flex-1 border-t border-[#f59e0b]/60 pt-0.5 text-right">monthly</span>
            </div>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <div className="flex gap-1 rounded-lg bg-chip p-0.5" role="radiogroup" aria-label="Night-lights view">
            {(["light", "change"] as Mode[]).map((m) => (
              <button key={m} role="radio" aria-checked={mode === m}
                      onClick={() => { setMode(m); if (m === "change") setCompare(false); }}
                      title={m === "change" ? `Each place vs its own ${baseLabel} average` : "Brightness"}
                      className={`rounded-md px-3 py-1 text-xs ${mode === m ? "bg-chip-active font-semibold text-chip-active-ink" : "text-ink-2 hover:text-ink"}`}>
                {m === "light" ? "Light" : "Change"}
              </button>
            ))}
          </div>
          {canCompare && mode === "light" && (
            <button onClick={() => setCompare((c) => !c)} aria-pressed={compare}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium ${compare ? "bg-chip-active text-chip-active-ink" : "bg-chip text-ink-2 hover:text-ink"}`}>
              {compare ? "Exit compare" : `Compare ${fmtFrame(frames[beforeIdx])} ↔ latest`}
            </button>
          )}
          <div className="ml-auto flex min-w-[170px] flex-1 flex-col">
            {mode === "light" ? (
              <>
                <div className="h-2 rounded-full" style={{ background: ramp(meta.scale.stops, 0, 1) }} aria-hidden />
                <div className="relative h-3 text-[0.6rem] text-ink-3">
                  {[0.5, 2, 10, 80].map((v) => (
                    <span key={v} className="absolute -translate-x-1/2" style={{
                      left: `${((Math.log10(v) - Math.log10(meta.scale.min)) / (Math.log10(meta.scale.max) - Math.log10(meta.scale.min))) * 100}%` }}>{v}</span>
                  ))}
                </div>
                <span className="text-right text-[0.6rem] text-ink-3">nW/cm²/sr (log scale)</span>
              </>
            ) : (
              <>
                <div className="h-2 rounded-full" style={{ background: ramp(meta.change.stops, -meta.change.clip, meta.change.clip) }} aria-hidden />
                <div className="flex justify-between text-[0.6rem] text-ink-3"><span>¼× darker</span><span>same</span><span>4× brighter</span></div>
                <span className="text-right text-[0.6rem] text-ink-3">vs {baseLabel} average</span>
              </>
            )}
          </div>
          <button onClick={onClose} aria-label="Hide night lights" className="rounded-full px-2 py-1 text-ink-2 hover:bg-chip">✕</button>
        </div>

        {hp && (
          <p className="mt-2 rounded-md bg-chip px-2 py-1 text-[0.72rem] text-ink-2" aria-live="polite">
            Lit area{hp.province ? ` in ${hp.province}` : ""} ({hp.px} pixels): light {hp.v[idx].toFixed(0)}
            {hp.base > 0 && <> · {((hp.v[idx] / hp.base - 1) * 100).toFixed(0)}% vs {baseLabel}</>}
            {hp.cov[idx] < 0.7 && <> · only {(hp.cov[idx] * 100).toFixed(0)}% of pixels had clear nights</>}
          </p>
        )}

        <p className="mt-2 text-[0.7rem] font-medium leading-snug text-ink-2">
          {SMOOTH_NOTE} Frames are quarterly before 2021 and monthly from 2021.{" "}
          <button onClick={() => setInfo((v) => !v)} aria-expanded={info} className="text-accent underline md:hidden">{info ? "Less" : "Sources & details"}</button>
        </p>
        <p className={`mt-1 text-[0.68rem] leading-snug text-ink-3 ${info ? "" : "max-md:hidden"}`}>
          Source: {compare && canCompare ? <><SourceLine f={frames[beforeIdx]} /> · <SourceLine f={after} /></> : <SourceLine f={f} />}.
          {" "}Circles (country zoom): each lit area, sized by its total light. Zoom in for the real ~{meta.pixel_m} m pixels.
          {mode === "change" ? ` Change: each pixel's 3-month mean vs its own ${baseLabel} mean (pixels ≥ ${meta.change.min_radiance} nW/cm²/sr in either).` : ""}
          {" "}Pixels below {meta.scale.min} nW/cm²/sr, or with no clear nights (cloud, snow), are transparent.
        </p>
      </section>
    </>
  );
}
