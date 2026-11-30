import { Map as MLMap } from "maplibre-gl";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BASEMAP_SOURCE, BASEMAP_URL, basemapLayers } from "@/lib/basemap";
import type { Lang, Theme } from "@/lib/types";

/** Frames made by scripts/make_ntl_tiles.py (web/public/data/ntl_frames.json). */
type Frame = {
  id: string; kind: "month" | "quarter"; label: string; months: string[]; url: string; bytes?: number;
  source: { collection: string; band: string; catalog: string; date_ranges: [string, string][]; background_subtracted: number[] };
};
type Meta = { scale: { min: number; max: number; stops: [number, number[]][] }; pixel_m: number; mask: string; frames: Frame[] };

const BEFORE_ID = "2021-07";
const LAYER_BEFORE = "provinces-line";
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const fmtFrame = (f: Frame) =>
  f.kind === "quarter" ? f.label : `${MONTHS[Number(f.id.slice(5, 7)) - 1]} ${f.id.slice(0, 4)}`;

const srcId = (f: Frame) => `ntl-${f.id}`;
const rasterSource = (f: Frame) => ({ type: "raster" as const, url: `pmtiles://${f.url}`, tileSize: 256 });
const rasterLayer = (f: Frame, opacity: number) => ({
  id: srcId(f), type: "raster" as const, source: srcId(f),
  paint: { "raster-opacity": opacity, "raster-resampling": "linear" as const, "raster-fade-duration": 0,
           "raster-opacity-transition": { duration: 250, delay: 0 } },
});

function rampCss(meta: Meta) {
  const stops = meta.scale.stops.map(([t, c]) => `rgba(${c[0]},${c[1]},${c[2]},${(c[3] / 255).toFixed(2)}) ${(t * 100).toFixed(0)}%`);
  return `linear-gradient(90deg, ${stops.join(", ")})`;
}
const tickPos = (v: number, meta: Meta) =>
  ((Math.log10(v) - Math.log10(meta.scale.min)) / (Math.log10(meta.scale.max) - Math.log10(meta.scale.min))) * 100;

function SourceLine({ f }: { f: Frame }) {
  const r = f.source.date_ranges;
  const end = r.length ? new Date(new Date(r[r.length - 1][1]).getTime() - 864e5).toISOString().slice(0, 10) : "";
  return (
    <span>
      <a href={f.source.catalog} target="_blank" rel="noopener noreferrer" className="text-accent underline hover:opacity-80">
        NASA Black Marble VNP46A2</a>{" "}
      (<code className="text-[0.7rem]">{f.source.collection}</code>), {r.length ? `${r[0][0]} to ${end}` : f.id}
      {f.kind === "quarter" ? `, median of ${f.months.length} monthly composites` : ""}; background-adjusted
    </span>
  );
}

export default function NightLights({ map, theme, lang, basemapOk, onClose }: {
  map: MLMap; theme: Theme; lang: Lang; basemapOk: boolean; onClose: () => void;
}) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [idx, setIdx] = useState(-1);
  const [playing, setPlaying] = useState(false);
  const [compare, setCompare] = useState(false);
  const [split, setSplit] = useState(0.5);
  const overlayEl = useRef<HTMLDivElement>(null);
  const overlay = useRef<MLMap | null>(null);
  const shown = useRef<Set<string>>(new Set());

  useEffect(() => {
    fetch("/data/ntl_frames.json").then((r) => r.json()).then((m: Meta) => {
      setMeta(m);
      const qs = new URLSearchParams(window.location.search);
      const i = m.frames.findIndex((f) => f.id === qs.get("frame"));
      setIdx(i >= 0 ? i : m.frames.length - 1);
      if (qs.get("compare") === "1") setCompare(true);
    });
  }, []);
  const frames = useMemo(() => meta?.frames ?? [], [meta]);
  const beforeIdx = frames.findIndex((f) => f.id === BEFORE_ID);
  const latest = frames.length - 1;

  // Show frame `idx` on the main map; keep the next frame loaded (invisible) for smooth playback.
  useEffect(() => {
    if (!frames.length || idx < 0) return;
    const keep = [idx, (idx + 1) % frames.length].map((i) => frames[i]);
    const before = map.getLayer(LAYER_BEFORE) ? LAYER_BEFORE : undefined;
    for (const f of keep) {
      if (!map.getSource(srcId(f))) map.addSource(srcId(f), rasterSource(f));
      if (!map.getLayer(srcId(f))) { map.addLayer(rasterLayer(f, 0), before); shown.current.add(f.id); }
    }
    for (const id of [...shown.current]) {
      const on = id === frames[idx].id;
      if (keep.some((f) => f.id === id)) map.setPaintProperty(`ntl-${id}`, "raster-opacity", on ? 0.95 : 0);
      else {
        if (map.getLayer(`ntl-${id}`)) map.removeLayer(`ntl-${id}`);
        if (map.getSource(`ntl-${id}`)) map.removeSource(`ntl-${id}`);
        shown.current.delete(id);
      }
    }
  }, [map, frames, idx]);

  // Remove everything on close.
  useEffect(() => () => {
    for (const id of shown.current) {
      if (map.getLayer(`ntl-${id}`)) map.removeLayer(`ntl-${id}`);
      if (map.getSource(`ntl-${id}`)) map.removeSource(`ntl-${id}`);
    }
    shown.current.clear();
  }, [map]);

  // Play: advance one frame a second, looping.
  useEffect(() => {
    if (!playing || !frames.length) return;
    const t = window.setInterval(() => setIdx((i) => (i + 1) % frames.length), 1000);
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
          [srcId(after)]: rasterSource(after),
          provinces: { type: "geojson", data: "/data/provinces.geojson" },
        },
        layers: [
          ...(basemapOk ? basemapLayers(lang === "en" ? "en" : "fa", theme).filter((l) => l.type !== "symbol" || lang === "en")
            : [{ id: "bg", type: "background" as const, paint: { "background-color": theme === "dark" ? "#0b1220" : "#e9e7e1" } }]),
          rasterLayer(after, 0.95),
          { id: "provinces-line", type: "line", source: "provinces",
            paint: { "line-color": theme === "dark" ? "#0b1220" : "#ffffff", "line-opacity": 0.85, "line-width": 1 } },
        ],
      },
    });
    overlay.current = o;
    const sync = () => o.jumpTo({ center: map.getCenter(), zoom: map.getZoom(), bearing: map.getBearing(), pitch: map.getPitch() });
    map.on("move", sync);
    return () => { map.off("move", sync); o.remove(); overlay.current = null; };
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
               className="absolute inset-x-3 bottom-24 z-10 rounded-2xl border border-line bg-panel p-4 shadow-xl backdrop-blur-md
                          md:inset-x-auto md:bottom-8 md:right-3 md:w-[520px] xl:right-auto xl:left-1/2 xl:w-[560px] xl:-translate-x-1/2">
        <div className="flex items-center gap-3">
          <button onClick={() => { setCompare(false); setPlaying((p) => !p); }} aria-pressed={playing}
                  aria-label={playing ? "Pause animation" : "Play animation"}
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-chip-active text-chip-active-ink">
            {playing ? "❚❚" : "▶"}
          </button>
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between">
              <span className="text-lg font-semibold tabular-nums text-ink" aria-live="polite">
                {compare && canCompare ? `${fmtFrame(frames[beforeIdx])} ↔ ${fmtFrame(after)}` : fmtFrame(f)}
              </span>
              <span className="text-[0.7rem] text-ink-3">{f.kind === "quarter" ? "quarterly" : "monthly"} frame</span>
            </div>
            <input type="range" min={0} max={latest} value={idx} disabled={compare}
                   onChange={(e) => { setPlaying(false); setIdx(Number(e.target.value)); }}
                   aria-label="Frame" aria-valuetext={fmtFrame(f)} className="mt-1 w-full accent-[#f59e0b]" />
            <div className="flex justify-between text-[0.62rem] text-ink-3"><span>{fmtFrame(frames[0])}</span><span>2021</span><span>{fmtFrame(after)}</span></div>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {canCompare && (
            <button onClick={() => setCompare((c) => !c)} aria-pressed={compare}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium ${compare ? "bg-chip-active text-chip-active-ink" : "bg-chip text-ink-2 hover:text-ink"}`}>
              {compare ? "Exit compare" : `Compare ${fmtFrame(frames[beforeIdx])} ↔ latest`}
            </button>
          )}
          <div className="ml-auto flex min-w-[180px] flex-1 flex-col">
            <div className="h-2 rounded-full" style={{ background: rampCss(meta) }} aria-hidden />
            <div className="relative h-3 text-[0.6rem] text-ink-3">
              {[0.5, 2, 10, 80].map((v) => (
                <span key={v} className="absolute -translate-x-1/2" style={{ left: `${tickPos(v, meta)}%` }}>{v}</span>
              ))}
            </div>
            <span className="text-right text-[0.6rem] text-ink-3">nW/cm²/sr (log scale)</span>
          </div>
          <button onClick={onClose} aria-label="Hide night lights" className="rounded-full px-2 py-1 text-ink-2 hover:bg-chip">✕</button>
        </div>
        <p className="mt-2 text-[0.7rem] leading-snug text-ink-3">
          Source: {compare && canCompare ? <><SourceLine f={frames[beforeIdx]} /> · <SourceLine f={after} /></> : <SourceLine f={f} />}.
          Settled areas only ({meta.mask}); 1 pixel ≈ {meta.pixel_m} m. Transparent: not built-up, or too few clear nights (cloud, snow).
        </p>
      </section>
    </>
  );
}
