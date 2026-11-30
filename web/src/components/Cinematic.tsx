import { MapboxOverlay } from "@deck.gl/mapbox";
import { ColumnLayer, ScatterplotLayer, TextLayer } from "@deck.gl/layers";
import type { Map as MLMap } from "maplibre-gl";

type PaintKey = Parameters<MLMap["setPaintProperty"]>[1];
type PaintVal = Parameters<MLMap["setPaintProperty"]>[2];
import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

/**
 * Cinematic mode: light as height. A deck.gl overlay on the existing MapLibre map draws one column per
 * ~1.4 km cell (web/public/data/cinematic, built by scripts/make_cinematic_data.py from the same
 * display frames as the night-lights layer). Display only; the analysis uses the unsmoothed data.
 */
type Meta = { n: number; frames: { id: string; kind: "month" | "quarter"; months: string[] }[];
  encoding: { lo: number; hi: number }; baseline: [string, string] };
type Data = { meta: Meta; pos: Float32Array; base: Float32Array; frames: Float32Array[] };
type Mode = "light" | "change";

const MAX_H = 2000;          // metres for the brightest cells (80 nW/cm²/sr and above)
const TOP = 80;
const STEP_MS = 900;
const FADE_MS = 650;
const CITIES = [
  { name: "Kabul", at: [69.17, 34.53] as [number, number], view: { zoom: 10.1, bearing: -25 } },
  { name: "Herat", at: [62.2, 34.35] as [number, number], view: { zoom: 10.4, bearing: 20 } },
  { name: "Mazar-i-Sharif", at: [67.11, 36.71] as [number, number], view: { zoom: 10.4, bearing: -10 } },
  { name: "Kandahar", at: [65.71, 31.61] as [number, number] },
  { name: "Jalalabad", at: [70.45, 34.43] as [number, number] },
  { name: "Kunduz", at: [68.86, 36.73] as [number, number] },
];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const fmt = (f: Meta["frames"][number]) =>
  f.kind === "quarter" ? `${f.id.slice(0, 4)} ${f.id.slice(5)}` : `${MONTHS[Number(f.id.slice(5, 7)) - 1]} ${f.id.slice(0, 4)}`;
const KEEP_VISIBLE = /^(background|earth|water|hillshade)/;
const CHARCOAL = { background: "#111214", earth: "#16171a", water: "#0b0d10" };

async function load(): Promise<Data> {
  const [meta, buf] = await Promise.all([
    fetch("/data/cinematic/cells.json").then((r) => r.json() as Promise<Meta>),
    fetch("/data/cinematic/cells.bin").then((r) => r.arrayBuffer()),
  ]);
  const n = meta.n;
  const lon = new Float32Array(buf, 0, n), lat = new Float32Array(buf, n * 4, n);
  const pos = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) { pos[2 * i] = lon[i]; pos[2 * i + 1] = lat[i]; }
  const bytes = new Uint8Array(buf, n * 8);
  const { lo, hi } = meta.encoding;
  const span = Math.log10(hi) - Math.log10(lo);
  const dec = (b: number) => (b === 0 ? 0 : lo * 10 ** (((b - 1) / 253) * span));
  const base = new Float32Array(n);
  for (let i = 0; i < n; i++) base[i] = bytes[i] === 255 ? NaN : dec(bytes[i]);
  // Cells with no clear nights in a frame keep their previous value (display only), so winters don't flicker.
  const frames: Float32Array[] = [];
  let prev = new Float32Array(n);
  meta.frames.forEach((_, k) => {
    const row = bytes.subarray(n * (k + 1), n * (k + 2));
    const v = new Float32Array(n);
    for (let i = 0; i < n; i++) v[i] = row[i] === 255 ? prev[i] : dec(row[i]);
    frames.push(v);
    prev = v;
  });
  return { meta, pos, base, frames };
}

const height = (v: number) => (v < 0.5 ? 0 : Math.min(1, Math.log10(v / 0.5) / Math.log10(TOP / 0.5)) * MAX_H);
function lightColor(v: number): [number, number, number, number] {
  const t = Math.min(1, Math.max(0, Math.log10(Math.max(v, 0.5) / 0.5) / Math.log10(TOP / 0.5)));
  // amber -> gold -> warm white
  const r = 255, g = Math.round(130 + 120 * t), b = Math.round(30 + 200 * t * t);
  return [r, g, b, Math.round(150 + 105 * t)];
}
function changeColor(v: number, b: number): [number, number, number, number] {
  if (!Number.isFinite(b)) return [140, 140, 150, 120];
  const lr = Math.max(-2, Math.min(2, Math.log2((v + 0.5) / (b + 0.5))));
  const k = Math.min(1, Math.abs(lr) / 1.2);
  const grey = [150, 150, 160];
  const end = lr >= 0 ? [70, 235, 130] : [255, 70, 55];
  return [0, 1, 2].map((c) => Math.round(grey[c] + (end[c] - grey[c]) * k)).concat(Math.round(140 + 115 * k)) as [number, number, number, number];
}

export default function Cinematic({ map, onExit }: { map: MLMap; onExit: () => void }) {
  const [data, setData] = useState<Data | null>(null);
  const [idx, setIdx] = useState(-1);
  const [mode, setMode] = useState<Mode>(() =>
    typeof window !== "undefined" && new URLSearchParams(window.location.search).get("mode") === "change" ? "change" : "light");
  const [playing, setPlaying] = useState(false);
  const overlay = useRef<MapboxOverlay | null>(null);
  const orbit = useRef(0);
  const mobile = typeof window !== "undefined" && window.matchMedia("(max-width: 767px), (pointer: coarse)").matches;
  const reduced = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  useEffect(() => {
    load().then((d) => { setData(d); setIdx(d.frames.length - 1); });
  }, []);

  // --- restyle the map: charcoal hillshade, no fills, no basemap labels, flat (columns sit at sea level) ---
  useEffect(() => {
    const saved: { id: string; vis: unknown }[] = [];
    const paints: { id: string; prop: PaintKey; val: PaintVal }[] = [];
    const terrain = map.getTerrain();
    const pitchMax = map.getMaxPitch();
    map.setTerrain(null);
    map.setMaxPitch(70);
    for (const l of map.getStyle().layers ?? []) {
      if (KEEP_VISIBLE.test(l.id)) continue;
      saved.push({ id: l.id, vis: map.getLayoutProperty(l.id, "visibility") });
      map.setLayoutProperty(l.id, "visibility", "none");
    }
    const setPaint = (id: string, prop: PaintKey, val: PaintVal) => {
      if (!map.getLayer(id)) return;
      paints.push({ id, prop, val: map.getPaintProperty(id, prop) as PaintVal });
      map.setPaintProperty(id, prop, val);
    };
    for (const l of map.getStyle().layers ?? []) {
      if (l.id === "background") setPaint(l.id, "background-color", CHARCOAL.background);
      else if (l.id.startsWith("earth") && l.type === "fill") setPaint(l.id, "fill-color", CHARCOAL.earth);
      else if (l.id.startsWith("water") && l.type === "fill") setPaint(l.id, "fill-color", CHARCOAL.water);
    }
    setPaint("hillshade", "hillshade-shadow-color", "#000000");
    setPaint("hillshade", "hillshade-highlight-color", "#4a4d53");
    setPaint("hillshade", "hillshade-accent-color", "#202226");
    setPaint("hillshade", "hillshade-exaggeration", 0.7);
    const sky = map.getSky();
    map.setSky({ "sky-color": "#050608", "horizon-color": "#1a1712", "fog-color": "#0a0b0d", "sky-horizon-blend": 0.6, "horizon-fog-blend": 0.8, "fog-ground-blend": 0.4, "atmosphere-blend": 0.4 });
    document.documentElement.classList.add("cinema");
    return () => {
      document.documentElement.classList.remove("cinema");
      for (const p of paints.reverse()) if (map.getLayer(p.id)) map.setPaintProperty(p.id, p.prop, p.val);
      for (const s of saved) if (map.getLayer(s.id)) map.setLayoutProperty(s.id, "visibility", (s.vis as "visible" | "none") ?? "visible");
      map.setSky(sky ?? {});
      map.setMaxPitch(pitchMax);
      if (terrain) map.setTerrain(terrain);
    };
  }, [map]);

  // --- deck.gl overlay (separate canvas, so the glow filter applies to the columns only) ---
  useEffect(() => {
    const o = new MapboxOverlay({ interleaved: false, layers: [], useDevicePixels: Math.min(window.devicePixelRatio || 1, 2) });
    map.addControl(o);
    overlay.current = o;
    const canvas = map.getContainer().querySelector<HTMLCanvasElement>("#deckgl-overlay, canvas.deckgl-overlay")
      ?? [...map.getContainer().querySelectorAll("canvas")].find((c) => c !== map.getCanvas()) ?? null;
    if (canvas) canvas.classList.add("cinema-bloom");
    return () => { map.removeControl(o); overlay.current = null; };
  }, [map, mobile]);

  // --- slow orbit on load, stopped by any interaction ---
  const stopOrbit = useCallback(() => { cancelAnimationFrame(orbit.current); orbit.current = 0; }, []);
  useEffect(() => {
    // ?city=kabul|herat|mazar opens straight on that city (shareable), without the orbit
    const q = new URLSearchParams(window.location.search).get("city")?.toLowerCase();
    const city = q ? CITIES.slice(0, 3).find((x) => x.name.toLowerCase().startsWith(q)) : undefined;
    if (city) {
      map.jumpTo({ center: city.at, zoom: (city.view?.zoom ?? 10) - (mobile ? 0.7 : 0), pitch: 62, bearing: city.view?.bearing ?? 0 });
      return;
    }
    if (reduced) { map.jumpTo({ center: [66.9, 33.4], zoom: mobile ? 4.9 : 6.1, pitch: 55, bearing: -12 }); return; }
    map.easeTo({ center: [66.9, 33.4], zoom: mobile ? 4.9 : 6.1, pitch: 58, bearing: -20, duration: 2600 });
    let last = 0;
    const spin = (t: number) => {
      if (last && !map.isMoving()) map.setBearing(map.getBearing() + ((t - last) / 1000) * 2.2);
      last = t;
      orbit.current = requestAnimationFrame(spin);
    };
    const start = window.setTimeout(() => { orbit.current = requestAnimationFrame(spin); }, 2700);
    const stop = () => { window.clearTimeout(start); stopOrbit(); };
    const c = map.getCanvasContainer();
    for (const e of ["mousedown", "touchstart", "wheel"] as const) c.addEventListener(e, stop, { passive: true });
    return () => {
      stop();
      for (const e of ["mousedown", "touchstart", "wheel"] as const) c.removeEventListener(e, stop);
    };
  }, [map, mobile, reduced, stopOrbit]);

  // --- layers ---
  const values = data && idx >= 0 ? data.frames[idx] : null;
  const layers = useMemo(() => {
    if (!data || !values) return [];
    const n = data.meta.n;
    const tr = reduced ? 0 : FADE_MS;
    const bright = Array.from({ length: n }, (_, i) => i).filter((i) => data.frames[data.frames.length - 1][i] >= 8 || data.base[i] >= 8);
    return [
      new ScatterplotLayer<number>({
        id: "cinema-halo", data: bright, getPosition: (i) => [data.pos[2 * i], data.pos[2 * i + 1]],
        getRadius: (i) => 900 + 2600 * Math.min(1, Math.log10(Math.max(values[i], 0.5) / 0.5) / Math.log10(TOP / 0.5)),
        getFillColor: (i) => (mode === "light" ? [255, 170, 60, Math.round(Math.min(1, values[i] / 40) * 38)] : [...changeColor(values[i], data.base[i]).slice(0, 3), 30] as [number, number, number, number]),
        radiusUnits: "meters", stroked: false, antialiasing: false,
        parameters: { depthWriteEnabled: false, blendColorSrcFactor: "src-alpha", blendColorDstFactor: "one",
          blendAlphaSrcFactor: "one", blendAlphaDstFactor: "one" },
        updateTriggers: { getRadius: idx, getFillColor: [idx, mode] }, transitions: { getRadius: tr, getFillColor: tr },
      }),
      new ColumnLayer<number>({
        id: "cinema-columns", data: { length: n } as unknown as number[],
        getPosition: (_: unknown, { index }: { index: number }) => [data.pos[2 * index], data.pos[2 * index + 1]],
        getElevation: (_: unknown, { index }: { index: number }) => height(values[index]),
        getFillColor: (_: unknown, { index }: { index: number }) =>
          mode === "light" ? lightColor(values[index]) : changeColor(values[index], data.base[index]),
        diskResolution: 6, radius: 520, extruded: true, stroked: false, flatShading: true, coverage: 0.92,
        material: { ambient: 0.75, diffuse: 0.45, shininess: 24, specularColor: [255, 230, 190] },
        updateTriggers: { getElevation: idx, getFillColor: [idx, mode] },
        transitions: { getElevation: tr, getFillColor: tr },
      } as never),
      new TextLayer<(typeof CITIES)[number]>({
        id: "cinema-cities", data: CITIES, getPosition: (c) => [...c.at, MAX_H * 1.15] as [number, number, number],
        getText: (c) => c.name, getSize: mobile ? 12 : 14, getColor: [235, 230, 220, 230],
        fontFamily: "Inter, system-ui, sans-serif", fontWeight: 600, characterSet: "auto",
        outlineWidth: 3, outlineColor: [10, 10, 12, 220], fontSettings: { sdf: true },
        getPixelOffset: [0, -10], billboard: true,
      }),
    ];
  }, [data, values, idx, mode, mobile, reduced]);

  useEffect(() => { overlay.current?.setProps({ layers }); }, [layers]);

  useEffect(() => {
    if (!playing || !data) return;
    const t = window.setInterval(() => setIdx((i) => (i + 1) % data.frames.length), STEP_MS);
    return () => window.clearInterval(t);
  }, [playing, data]);

  const fly = (c: (typeof CITIES)[number]) => {
    stopOrbit();
    map.flyTo({ center: c.at, zoom: (c.view?.zoom ?? 10) - (mobile ? 0.7 : 0), pitch: 62, bearing: c.view?.bearing ?? 0,
                duration: reduced ? 0 : 3800, curve: 1.6, essential: true });
  };

  const f = data && idx >= 0 ? data.meta.frames[idx] : null;
  const firstMonthly = data ? data.meta.frames.findIndex((x) => x.kind === "month") : 0;
  const last = data ? data.meta.frames.length - 1 : 1;
  return (
    <>
      <div aria-hidden className="pointer-events-none absolute inset-0 z-[4]"
           style={{ background: "radial-gradient(ellipse at 50% 45%, transparent 45%, rgba(0,0,0,0.55) 80%, rgba(0,0,0,0.85) 100%)" }} />
      <div className="absolute left-3 right-14 top-3 z-10 md:right-auto md:max-w-[360px] rounded-2xl border border-white/10 bg-black/55 px-4 py-3 text-[#ece6da] shadow-2xl backdrop-blur-md">
        <p className="text-[0.66rem] font-semibold uppercase tracking-[0.18em] text-[#f5c46b]">Afghanistan from Space · Cinematic</p>
        <p className="mt-1 text-[0.8rem] leading-snug text-[#d8d1c4]">
          {mode === "light" ? "Height and colour: night-time brightness (log scale, tallest ≈ 2 km)." : "Height: brightness. Colour: vs Aug 2020–Jul 2021 (green brighter, red darker)."}
        </p>
        <p className="mt-1 text-[0.72rem] text-[#b9b1a3]">
          Display only; see <Link href="/methods#map" className="underline hover:opacity-80">Methods</Link>.
        </p>
        <button onClick={onExit} className="mt-2 rounded-lg bg-[#ece6da] px-3 py-1.5 text-xs font-semibold text-[#141414] hover:opacity-90">
          ← Analysis view
        </button>
      </div>

      <section aria-label="Cinematic controls"
               className="absolute inset-x-3 bottom-4 z-10 rounded-2xl border border-white/10 bg-black/60 p-3 text-[#ece6da] shadow-2xl backdrop-blur-md md:inset-x-auto md:left-1/2 md:w-[560px] md:-translate-x-1/2 md:p-4">
        <div className="flex items-center gap-3">
          <button onClick={() => setPlaying((p) => !p)} aria-pressed={playing} aria-label={playing ? "Pause" : "Play 2012–2026"}
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#f5c46b] text-[#1a1205]">{playing ? "❚❚" : "▶"}</button>
          <div className="min-w-0 flex-1">
            <div className="flex items-baseline justify-between gap-2">
              <span className="whitespace-nowrap text-lg font-semibold tabular-nums" aria-live="polite">{f ? fmt(f) : "Loading…"}</span>
              <span className="truncate text-[0.68rem] text-[#b9b1a3]">quarterly before 2021 · monthly from 2021 · 3-month means</span>
            </div>
            <input type="range" min={0} max={last} value={Math.max(0, idx)} disabled={!data}
                   onChange={(e) => { setPlaying(false); setIdx(Number(e.target.value)); }}
                   aria-label="Frame" aria-valuetext={f ? fmt(f) : ""} className="mt-1 w-full accent-[#f5c46b]" />
            <div className="relative h-3 text-[0.6rem] text-[#b9b1a3]">
              <span className="absolute left-0">2012</span>
              <span className="absolute -translate-x-1/2" style={{ left: `${(firstMonthly / last) * 100}%` }}>2021</span>
              <span className="absolute right-0">{f && data ? fmt(data.meta.frames[last]) : ""}</span>
            </div>
          </div>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <div className="flex gap-1 rounded-lg bg-white/10 p-0.5" role="radiogroup" aria-label="Colour">
            {(["light", "change"] as Mode[]).map((m) => (
              <button key={m} role="radio" aria-checked={mode === m} onClick={() => setMode(m)}
                      className={`rounded-md px-3 py-1 text-xs ${mode === m ? "bg-[#ece6da] font-semibold text-[#141414]" : "text-[#d8d1c4] hover:text-white"}`}>
                {m === "light" ? "Light" : "Change"}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap gap-1">
            {CITIES.slice(0, 3).map((c) => (
              <button key={c.name} onClick={() => fly(c)} className="rounded-lg bg-white/10 px-2.5 py-1 text-xs hover:bg-white/20">
                {c.name === "Mazar-i-Sharif" ? "Mazar" : c.name}
              </button>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
