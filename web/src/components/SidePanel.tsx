import dynamic from "next/dynamic";
import type { ProvinceProps, ProvinceSeries, Source } from "@/lib/types";
import { CATEGORY_COLORS, CATEGORY_LABELS } from "@/lib/types";

const SeriesChart = dynamic(() => import("./SeriesChart"), { ssr: false });

const fmtPct = (v: number | null) => (v == null ? "–" : `${v >= 0 ? "+" : ""}${v.toFixed(0)}%`);
const fmtNum = (v: number | null, d = 0) => (v == null ? "–" : v.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d }));

function Cite({ ids, sources }: { ids: string[]; sources: Record<string, Source> }) {
  return (
    <sup className="ml-0.5 space-x-0.5">
      {ids.filter((i) => sources[i]).map((i) => (
        <a key={i} href={`#src-${i}`} className="text-accent underline decoration-dotted hover:decoration-solid"
           aria-label={`Source: ${sources[i].name}`}>
          [{Object.keys(sources).indexOf(i) + 1}]
        </a>
      ))}
    </sup>
  );
}

const LIGHT_SOURCES = ["vnp46a2", "vj146a2", "ghsl_built", "ghsl_smod", "geoboundaries", "method"];

export default function SidePanel({ p, series, sources, onClose }: {
  p: ProvinceProps; series: ProvinceSeries | null; sources: Record<string, Source>; onClose: () => void;
}) {
  const measurable = p.category !== "not measurable";
  const eventSources = (series?.events ?? []).map((e) => `event_${e.id}`).filter((id) => sources[id]);
  const used = [...new Set(["osm_names", "geoboundaries", ...LIGHT_SOURCES, ...eventSources])].filter((id) => sources[id]);

  return (
    <aside
      aria-label={`${p.name_en} details`}
      className="absolute inset-x-0 bottom-0 z-20 max-h-[62vh] overflow-y-auto rounded-t-3xl border-t border-line bg-panel-solid p-5 text-ink shadow-2xl
                 md:inset-x-auto md:right-3 md:top-3 md:bottom-3 md:max-h-none md:w-[440px] md:rounded-2xl md:border"
    >
      <span className="mx-auto -mt-1 mb-3 block h-1 w-10 rounded-full bg-line md:hidden" aria-hidden />
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-semibold tracking-tight text-ink">{p.name_en}</h2>
          <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-2 text-sm text-ink-2">
            {p.name_fa && (<><dt className="text-ink-3">Dari</dt>
              <dd><bdi lang="fa" dir="rtl" className="text-base">{p.name_fa}</bdi></dd></>)}
            {p.name_ps && (<><dt className="text-ink-3">Pashto</dt>
              <dd><bdi lang="ps" dir="rtl" className="text-base">{p.name_ps}</bdi><Cite ids={["osm_names"]} sources={sources} /></dd></>)}
          </dl>
        </div>
        <button onClick={onClose} className="rounded-full p-2 text-ink-3 hover:bg-panel-2 "
                aria-label="Close panel">✕</button>
      </div>

      <div className="mt-3 inline-flex items-center gap-2 rounded-full px-3 py-1 text-sm font-medium"
           style={{ background: `${CATEGORY_COLORS[p.category]}22`, color: p.category === "not measurable" ? "var(--ink-2)" : CATEGORY_COLORS[p.category] }}>
        <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: CATEGORY_COLORS[p.category] }} />
        {CATEGORY_LABELS[p.category]}
      </div>

      {measurable ? (
        <dl className="mt-4 grid grid-cols-2 gap-3">
          <div className="rounded-xl bg-panel-2 p-3">
            <dt className="text-xs text-ink-3">Change, Suomi NPP</dt>
            <dd className="text-2xl font-semibold text-ink">{fmtPct(p.pct_snpp)}<Cite ids={["vnp46a2", "method"]} sources={sources} /></dd>
            <dd className="text-xs text-ink-3">95%: {fmtPct(p.pct_snpp_lo)} to {fmtPct(p.pct_snpp_hi)}</dd>
          </div>
          <div className="rounded-xl bg-panel-2 p-3">
            <dt className="text-xs text-ink-3">Change, NOAA-20</dt>
            <dd className="text-2xl font-semibold text-ink">{fmtPct(p.pct_noaa20)}<Cite ids={["vj146a2", "method"]} sources={sources} /></dd>
            <dd className="text-xs text-ink-3">95%: {fmtPct(p.pct_noaa20_lo)} to {fmtPct(p.pct_noaa20_hi)}</dd>
          </div>
          <div className="rounded-xl bg-panel-2 p-3">
            <dt className="text-xs text-ink-3">Added light (Suomi NPP)</dt>
            <dd className="text-xl font-semibold text-ink">{p.added_light_snpp != null && p.added_light_snpp >= 0 ? "+" : ""}{fmtNum(p.added_light_snpp)}<Cite ids={["vnp46a2", "ghsl_built", "method"]} sources={sources} /></dd>
            <dd className="text-xs text-ink-3">nW/cm²/sr × km²; {p.share_of_national_added_light != null ? `${(p.share_of_national_added_light * 100).toFixed(0)}% of national net gain` : ""}</dd>
          </div>
          <div className="rounded-xl bg-panel-2 p-3">
            <dt className="text-xs text-ink-3">Settled area</dt>
            <dd className="text-xl font-semibold text-ink">{fmtNum(p.settled_km2)} km²<Cite ids={["ghsl_built", "geoboundaries"]} sources={sources} /></dd>
            <dd className="text-xs text-ink-3">{fmtNum(p.settled_pixels)} pixels; {p.low_coverage_share != null ? `${(p.low_coverage_share * 100).toFixed(0)}% of months low coverage` : ""}</dd>
          </div>
        </dl>
      ) : (
        <p className="mt-4 text-sm text-ink-2">
          Too few settled pixels ({fmtNum(p.settled_pixels)}, below 20) for a reliable change estimate.
          <Cite ids={["ghsl_built", "method"]} sources={sources} />
        </p>
      )}

      <p className="mt-3 text-xs leading-snug text-ink-3">
        Year before the takeover (Aug 2020–Jul 2021) vs the latest 12 months, on calendar months clean in both;
        settled pixels only; each satellite&apos;s airglow background subtracted.
      </p>

      <div className="mt-4">
        <h3 className="mb-1 text-sm font-semibold text-ink">Monthly light since 2012</h3>
        {series ? <SeriesChart data={series} /> : <div className="h-[220px] animate-pulse rounded-lg bg-panel-2" />}
        <Cite ids={["vnp46a2", "vj146a2", ...eventSources]} sources={sources} />
      </div>

      <div className="mt-5">
        <h3 className="text-sm font-semibold text-ink">Sources</h3>
        <ol className="mt-2 space-y-2 text-xs text-ink-2">
          {used.map((id) => {
            const s = sources[id];
            return (
              <li key={id} id={`src-${id}`} className="leading-snug">
                <span className="mr-1 text-ink-3">[{Object.keys(sources).indexOf(id) + 1}]</span>
                <a href={s.url} target="_blank" rel="noopener noreferrer" className="text-accent underline hover:opacity-80">{s.name}</a>
                <span className="text-ink-3"> · {s.used_for} · {s.license} · accessed {s.accessed}</span>
              </li>
            );
          })}
        </ol>
      </div>
    </aside>
  );
}
