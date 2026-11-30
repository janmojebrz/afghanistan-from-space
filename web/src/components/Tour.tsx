import type { Map as MLMap } from "maplibre-gl";
import { useCallback, useEffect, useRef, useState } from "react";
import type { NlDrive } from "./NightLights";

const REPO = "https://github.com/janmojebrz/afghanistan-from-space/blob/analysis-v1";
const SRC = {
  v1: { label: "Findings v1", url: `${REPO}/docs/findings_v1.md` },
  v2: { label: "Findings v2", url: `${REPO}/docs/findings_v2.md` },
  snpp: { label: "NASA Black Marble, Suomi NPP (VNP46A2)", url: "https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2" },
  noaa: { label: "NASA Black Marble, NOAA-20 (VJ146A2)", url: "https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VJ146A2" },
  gdp: { label: "World Bank GDP, constant 2015 US$", url: "https://data.worldbank.org/indicator/NY.GDP.MKTP.KD?locations=AF" },
  ember: { label: "Ember yearly electricity data", url: "https://ember-energy.org/data/yearly-electricity-data/" },
  wfp: { label: "WFP food and fuel prices (HDX)", url: "https://data.humdata.org/dataset/wfp-food-prices-for-afghanistan" },
  method: { label: "Methods & data", url: "/methods" },
};
type Src = (typeof SRC)[keyof typeof SRC];

/** Index 2020 = 100. From data/processed/gdp_vs_light.csv and supply_vs_light.csv at tag analysis-v1. */
const GAP = {
  years: [2019, 2020, 2021, 2022, 2023, 2024, 2025],
  series: [
    { name: "Light, Suomi NPP", color: "#f59e0b", v: [96.6, 100, 87.1, 72.1, 83.2, 97.3, 116.3] },
    { name: "Light, NOAA-20", color: "#fcd34d", v: [null, 100, 85.9, 69.6, 80.1, 96.9, 107.4] },
    { name: "GDP", color: "#6aa8ff", v: [102.4, 100, 79.3, 74.3, 76.0, 77.4, null] },
    { name: "Grid electricity", color: "#9ca3af", v: [100.6, 100, 106.8, 108.1, 113.6, 107.7, null] },
  ],
};

type Stop = {
  title: string; body: React.ReactNode; sources: Src[];
  view: { center: [number, number]; zoom: number } | { bounds: [[number, number], [number, number]] };
  nl: Omit<NlDrive, "key">; chart?: boolean;
};

const STOPS: Stop[] = [
  { title: "Afghanistan at night",
    body: <>Light from settled areas in Nov 2025–Oct 2026 was <b>16–24% above</b> the year before the takeover
      (Aug 2020–Jul 2021). The range is two independent NASA satellites: +16% on NOAA-20, +24% on Suomi NPP.
      25 of the 30 measurable provinces got brighter.</>,
    sources: [SRC.v1, SRC.snpp, SRC.noaa], view: { center: [66.6, 34.2], zoom: 5.6 }, nl: { mode: "light", frame: "latest" } },
  { title: "Kabul: the 2021–22 dip",
    body: <>After August 2021 Kabul&apos;s settled light fell about <b>20%</b> (12-month mean), bottoming out in late 2022.
      Red marks pixels darker than in Aug 2020–Jul 2021. Kabul is now back to about its 2020 level, but the growth
      is at the edges: new suburbs lit while the core is no brighter.</>,
    sources: [SRC.v2, SRC.v1, SRC.snpp], view: { center: [69.17, 34.54], zoom: 9.3 }, nl: { mode: "change", frame: "2022-10" } },
  { title: "Herat and Mazar-i-Sharif: the growth",
    body: <>Herat&apos;s settled light is up <b>+111%</b> (Suomi NPP) / <b>+96%</b> (NOAA-20), Balkh&apos;s (Mazar) <b>+56% / +47%</b>.
      Together they supply <b>56%</b> of the light added nationally. 76–87% of their gain comes from places
      that were already lit getting brighter, not from new areas.</>,
    sources: [SRC.v2, SRC.v1, SRC.snpp, SRC.noaa], view: { bounds: [[61.6, 33.9], [67.6, 37.0]] }, nl: { mode: "change", frame: "latest" } },
  { title: "Parwan: Bagram goes dark",
    body: <>Parwan is the one province that got measurably darker: <b>−87%</b> (Suomi NPP) / <b>−88%</b> (NOAA-20).
      Most of its settled light came from Bagram airbase, whose lights went out in 2021.</>,
    sources: [SRC.v1, SRC.snpp, SRC.noaa], view: { center: [69.25, 34.95], zoom: 10.2 }, nl: { mode: "change", frame: "latest" } },
  { title: "The GDP gap",
    body: <>From 2020 to 2022 light and GDP fell together (light −28 to −30%, GDP −26%). Then they split: from 2022 to
      2024 light rose <b>35–39%</b>, GDP <b>4%</b>, and grid electricity fell <b>0.3%</b>. The evidence points to the same
      places getting brighter, plausibly from cheaper fuel, solar and LEDs, or a recovery GDP understates. Light alone cannot say which.</>,
    sources: [SRC.v1, SRC.v2, SRC.gdp, SRC.ember, SRC.wfp], view: { center: [66.6, 34.2], zoom: 5.6 }, nl: { mode: "light", frame: "latest" }, chart: true },
  { title: "Explore",
    body: <>Press play to watch 2012–2026, switch between Light and Change, zoom into any city for the real ~460 m pixels,
      or click a province for its numbers and sources.</>,
    sources: [SRC.method, SRC.v1, SRC.v2], view: { center: [66.6, 34.2], zoom: 5.6 }, nl: { mode: "light", frame: "latest" } },
];

function GapChart() {
  const W = 320, H = 130, L = 26, R = 8, T = 8, B = 18;
  const x = (i: number) => L + (i / (GAP.years.length - 1)) * (W - L - R);
  const y = (v: number) => T + (1 - (v - 60) / (125 - 60)) * (H - T - B);
  return (
    <figure className="mt-3">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img"
           aria-label="Index 2020 = 100. Light falls to about 70 in 2022 then rises to 107–116 in 2025; GDP falls to 74 and stays near 77; grid electricity stays near 108.">
        {[60, 80, 100, 120].map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="currentColor" className="text-line" strokeWidth={v === 100 ? 1 : 0.5} />
            <text x={L - 4} y={y(v) + 3} textAnchor="end" className="fill-current text-ink-3" fontSize="8">{v}</text>
          </g>
        ))}
        {GAP.years.map((yr, i) => <text key={yr} x={x(i)} y={H - 4} textAnchor="middle" className="fill-current text-ink-3" fontSize="8">{yr}</text>)}
        {GAP.series.map((s) => {
          const pts = s.v.map((v, i) => (v == null ? null : `${x(i)},${y(v)}`)).filter(Boolean);
          return <polyline key={s.name} points={pts.join(" ")} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" />;
        })}
      </svg>
      <figcaption className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[0.66rem] text-ink-3">
        {GAP.series.map((s) => (
          <span key={s.name} className="flex items-center gap-1"><span className="inline-block h-0.5 w-3" style={{ background: s.color }} />{s.name}</span>
        ))}
        <span>Index, 2020 = 100. GDP and grid data end in 2024.</span>
      </figcaption>
    </figure>
  );
}

export default function Tour({ map, onDrive, onClose }: { map: MLMap; onDrive: (d: Omit<NlDrive, "key">) => void; onClose: () => void }) {
  const [i, setI] = useState(0);
  const ref = useRef<HTMLElement>(null);
  const s = STOPS[i];

  const go = useCallback((k: number) => {
    const st = STOPS[k];
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const mobile = window.innerWidth < 768;
    const padding = mobile ? { top: 300, bottom: 250, left: 20, right: 20 } : { top: 60, bottom: 220, left: 450, right: 60 };
    if ("bounds" in st.view) map.fitBounds(st.view.bounds, { padding, pitch: 0, bearing: 0, duration: reduced ? 0 : 2600 });
    else map.flyTo({ center: st.view.center, zoom: mobile ? st.view.zoom - 0.6 : st.view.zoom, pitch: 0, bearing: 0,
                     padding, duration: reduced ? 0 : 2600, essential: true });
    onDrive(st.nl);
  }, [map, onDrive]);

  useEffect(() => { go(i); }, [i, go]);
  useEffect(() => { ref.current?.querySelector("h2")?.focus(); }, [i]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowRight" && !(e.target instanceof HTMLInputElement)) setI((k) => Math.min(STOPS.length - 1, k + 1));
      if (e.key === "ArrowLeft" && !(e.target instanceof HTMLInputElement)) setI((k) => Math.max(0, k - 1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <section ref={ref} aria-label="Guided tour" aria-roledescription="tour"
             className="absolute left-3 right-14 top-3 z-20 max-h-[calc(100dvh-16rem)] overflow-y-auto rounded-2xl border border-line bg-panel p-4 md:p-5 shadow-xl backdrop-blur-md md:right-auto md:w-[420px] md:max-h-[calc(100dvh-2rem)]">
      <div className="flex items-center justify-between">
        <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-accent">Tour · {i + 1} of {STOPS.length}</p>
        <button onClick={onClose} aria-label="End tour" className="rounded-full px-2 py-0.5 text-ink-2 hover:bg-chip">✕</button>
      </div>
      <h2 tabIndex={-1} className="mt-1 text-lg font-semibold tracking-tight text-ink outline-none">{s.title}</h2>
      <p className="mt-2 text-[0.86rem] leading-snug text-ink-2 md:text-[0.9rem]">{s.body}</p>
      {s.chart && <GapChart />}
      <p className="mt-3 text-[0.7rem] leading-snug text-ink-3">
        Sources:{" "}
        {s.sources.map((x, k) => (
          <span key={x.url}>{k > 0 && " · "}
            <a href={x.url} target={x.url.startsWith("/") ? undefined : "_blank"} rel="noopener noreferrer" className="text-accent underline hover:opacity-80">{x.label}</a>
          </span>
        ))}
      </p>
      <div className="mt-4 flex items-center gap-2">
        <button onClick={() => setI((k) => k - 1)} disabled={i === 0}
                className="rounded-lg bg-chip px-3 py-1.5 text-sm text-ink-2 hover:text-ink disabled:opacity-40">Back</button>
        <div className="flex flex-1 justify-center gap-1.5" aria-hidden>
          {STOPS.map((_, k) => <span key={k} className={`h-1.5 w-1.5 rounded-full ${k === i ? "bg-ink" : "bg-line"}`} />)}
        </div>
        {i < STOPS.length - 1 ? (
          <button onClick={() => setI((k) => k + 1)} className="rounded-lg bg-chip-active px-4 py-1.5 text-sm font-semibold text-chip-active-ink">Next</button>
        ) : (
          <button onClick={onClose} className="rounded-lg bg-chip-active px-4 py-1.5 text-sm font-semibold text-chip-active-ink">Start exploring</button>
        )}
      </div>
    </section>
  );
}
