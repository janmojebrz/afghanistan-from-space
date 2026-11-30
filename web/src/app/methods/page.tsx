import type { Metadata } from "next";
import Link from "next/link";
import downloads from "../../../public/data/downloads.json";
import national from "../../../public/data/national.json";
import sourcesJson from "../../../public/data/sources.json";
import type { Source } from "@/lib/types";

export const metadata: Metadata = {
  title: "Methods & Data · Afghanistan from Space",
  description: "How the night-light measurements were made: sources, cleaning, airglow correction, the two-satellite check, the category rule, limitations and CSV downloads.",
};

const REPO = "https://github.com/janmojebrz/afghanistan-from-space";
const TAG = `${REPO}/blob/analysis-v1`;
const sources = (sourcesJson.sources as Source[]).filter((s) => !s.id.startsWith("event_"));
const events = (sourcesJson.sources as Source[]).filter((s) => s.id.startsWith("event_"));
const src = (id: string) => sources.find((s) => s.id === id);

function A({ href, children }: { href: string; children: React.ReactNode }) {
  const ext = href.startsWith("http");
  return <a href={href} target={ext ? "_blank" : undefined} rel={ext ? "noopener noreferrer" : undefined}
            className="text-accent underline decoration-1 underline-offset-2 hover:opacity-80">{children}</a>;
}
function S({ id }: { id: string }) {
  const s = src(id);
  return s ? <sup className="ml-0.5 text-[0.7em]"><A href={s.url}>[{s.id}]</A></sup> : null;
}
function Section({ id, title, children }: { id: string; title: string; children: React.ReactNode }) {
  return (
    <section id={id} className="scroll-mt-6 border-t border-line pt-8">
      <h2 className="text-xl font-semibold tracking-tight text-ink">{title}</h2>
      <div className="mt-3 space-y-3 text-[0.95rem] leading-relaxed text-ink-2">{children}</div>
    </section>
  );
}
const kb = (b: number) => (b > 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} kB`);

const TOC = [
  ["sources", "Data sources"], ["cleaning", "Cleaning"], ["airglow", "Airglow correction"], ["settled", "Settled areas"],
  ["comparison", "The comparison"], ["satellites", "Two-satellite check"], ["categories", "Category rule"],
  ["validation", "Validation"], ["map", "The map display"], ["limits", "Limitations"], ["downloads", "CSV downloads"],
] as const;

export default function Methods() {
  const groups = [...new Set(downloads.files.map((f) => f.group))];
  return (
    <main className="min-h-dvh bg-[var(--bg)] px-5 py-10 md:px-10">
      <div className="mx-auto max-w-[760px]">
        <Link href="/" className="text-sm text-accent hover:opacity-80">← Back to the map</Link>
        <p className="mt-6 text-xs font-semibold uppercase tracking-[0.14em] text-accent">Afghanistan from Space</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-ink md:text-4xl">Methods &amp; Data</h1>
        <p className="mt-4 text-[1.02rem] leading-relaxed text-ink-2">
          We measure night-time light over Afghanistan&apos;s settled areas from April 2012 to October 2026, using two
          independent NASA satellites, and compare the year before the takeover (Aug 2020–Jul 2021) with the latest
          12 months (Nov 2025–Oct 2026). Nationally, settled light is up <b className="text-ink">+{national.national_pct_noaa20.toFixed(0)}%</b> (NOAA-20)
          to <b className="text-ink">+{national.national_pct_snpp.toFixed(0)}%</b> (Suomi NPP). Every number on this site comes from
          the code and tables frozen at tag <A href={`${REPO}/tree/analysis-v1`}><code>analysis-v1</code></A>; the full write-ups are{" "}
          <A href={`${TAG}/docs/findings_v1.md`}>findings v1</A> and <A href={`${TAG}/docs/findings_v2.md`}>findings v2</A>.
        </p>
        <nav aria-label="On this page" className="mt-6 flex flex-wrap gap-x-4 gap-y-1 text-sm">
          {TOC.map(([id, t]) => <a key={id} href={`#${id}`} className="text-ink-3 hover:text-ink">{t}</a>)}
        </nav>

        <div className="mt-8 space-y-10">
          <Section id="sources" title="Data sources">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase tracking-wide text-ink-3">
                  <tr><th className="py-2 pr-3 font-medium">Source</th><th className="py-2 pr-3 font-medium">Used for</th><th className="py-2 pr-3 font-medium">Licence</th><th className="py-2 font-medium">Accessed</th></tr>
                </thead>
                <tbody>
                  {sources.map((s) => (
                    <tr key={s.id} id={`src-${s.id}`} className="border-t border-line align-top">
                      <td className="py-2 pr-3"><A href={s.url}>{s.name}</A> <span className="text-ink-3">[{s.id}]</span></td>
                      <td className="py-2 pr-3">{s.used_for}</td>
                      <td className="py-2 pr-3">{s.license}</td>
                      <td className="py-2 tabular-nums">{s.accessed}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>Power-cut reports ({events.length} news pages, each opened and checked) are listed in{" "}
              <A href="/data/csv/power_events.csv">power_events.csv</A>. Dataset details and file hashes: <A href={`${TAG}/data/SOURCES.md`}>data/SOURCES.md</A>.</p>
          </Section>

          <Section id="cleaning" title="Cleaning">
            <p>We use NASA Black Marble daily night lights (Collection 2), band <code>DNB_BRDF_Corrected_NTL</code>, which is already
              corrected for moonlight and the atmosphere<S id="vnp46a2" />. We do not use the gap-filled band, because it copies
              older nights into gaps and would hide sudden drops such as August 2021.</p>
            <ul className="list-disc space-y-1 pl-5">
              <li>A night counts only if its mandatory quality flag is 0 or 1, the cloud mask says clear or probably clear, and the snow flag is 0. Snow reflects city light and makes winters look brighter.</li>
              <li>Each pixel&apos;s monthly value is the <b>median</b> of its valid nights, and needs at least 3 of them. The median resists leftover cloud and fires.</li>
              <li>A month is flagged <i>low coverage</i> when fewer than 80% of an area&apos;s pixels have a value. Flagged months stay in the tables but are left out of comparisons.</li>
            </ul>
          </Section>

          <Section id="airglow" title="Airglow correction">
            <p>Every pixel carries a faint dark-sky glow, mostly airglow, that follows the 11-year solar cycle. Over uninhabited
              desert<S id="ghsl_smod" /> it fell from about 0.30 nW/cm²/sr in 2012 to 0.06 in 2020, then rose to about 0.37 in 2023.
              Our baseline year sits at the solar minimum, so without a correction every province appears to brighten by 80–180%. That is an artefact.</p>
            <p>We therefore subtract each month&apos;s desert background (two reference boxes, measured separately for each satellite)
              from every value before comparing. The monthly backgrounds are in the downloads below.</p>
          </Section>

          <Section id="settled" title="Settled areas">
            <p>Most of Afghanistan is dark, so a whole-province average is mostly noise. We measure only <b>settled pixels</b>: those at
              least 5% covered by buildings in the GHSL 2020 built-up map<S id="ghsl_built" />. The mask is fixed, predates the study
              period and is built from buildings, not from lights, so it cannot be biased by the change we measure. Results at 2% and
              10% thresholds move little and are in the monthly table. Province outlines: geoBoundaries<S id="geoboundaries" />.</p>
          </Section>

          <Section id="comparison" title="The comparison">
            <ul className="list-disc space-y-1 pl-5">
              <li><b>Windows:</b> {national.baseline_window} vs {national.post_window}.</li>
              <li><b>Paired months:</b> only calendar months that are clean in both windows are compared, so seasons cancel. A province needs at least 9.</li>
              <li><b>Signal floor:</b> a % change is reported only when the baseline signal is at least 0.1 nW/cm²/sr (about twice the month-to-month noise).</li>
              <li><b>Uncertainty:</b> 95% bootstrap intervals over the paired months.</li>
              <li><b>Latest 12 months:</b> the headline stays frozen at <code>analysis-v1</code> ({national.post_window}). A separate line on the map recomputes the same national comparison for the latest 12 months each month (<A href="/data/csv/national_latest.csv">national_latest.csv</A>).</li>
              <li><b>Absolute change:</b> reported next to every percentage, so dim places with big percentages do not dominate.</li>
            </ul>
          </Section>

          <Section id="satellites" title="Two-satellite check">
            <p>Every province is measured twice, independently, with the same pipeline: on Suomi NPP<S id="vnp46a2" /> and on
              NOAA-20<S id="vj146a2" /> (usable from Sep 2019). The two instruments drift apart by about{" "}
              <b>{national.relative_drift_pct_per_year.toFixed(1)}% a year</b> (95% interval 0.5–2.6), about 8.5 points over the comparison.
              That explains the gap between +16% and +24%, but not the rise itself, which both show. City cores outside Afghanistan
              (Tashkent, Mashhad, Dushanbe) show the same drift, and central Tashkent is flat on both, so there is no sign of a shared upward drift.
              Treat +16% as the conservative figure.</p>
          </Section>

          <Section id="categories" title="Category rule">
            <ul className="list-disc space-y-1 pl-5">
              <li><b>Measurable brighter</b> ({national.category_counts["measurable brighter"]}): both satellites&apos; 95% intervals lie entirely above zero.</li>
              <li><b>Measurable darker</b> ({national.category_counts["measurable darker"]}): both lie entirely below zero.</li>
              <li><b>No clear change</b> ({national.category_counts["no clear change"]}): everything else, including where the satellites disagree.</li>
              <li><b>Not measurable</b> ({national.category_counts["not measurable"]}): fewer than 20 settled pixels, fewer than 9 paired clean months, or a baseline signal below 0.1 nW/cm²/sr, on either satellite.</li>
            </ul>
          </Section>

          <Section id="validation" title="Validation">
            <ul className="list-disc space-y-1 pl-5">
              <li><b>GDP:</b> annual light vs World Bank GDP<S id="worldbank_gdp" />. 2020→2022 they fell together (light −28 to −30%, GDP −26%); 2022→2024 light rose 35–39% and GDP 4%. Before 2021 there is no stable link.</li>
              <li><b>Electricity:</b> grid supply (Ember<S id="ember" />) fell 0.3% from 2022 to 2024 while light rose, so more imported power does not explain the rise.</li>
              <li><b>Prices:</b> WFP diesel and flour prices<S id="wfp" /> peaked when light bottomed (correlation of 12-month changes −0.56 to −0.85). Consistent with an affordability story, not proof.</li>
              <li><b>Power cuts:</b> of 14 documented cuts, only those lasting weeks show up as monthly dips (Feb 2016 Kabul and Baghlan, Apr 2022 Parwan).</li>
              <li><b>Where the growth is:</b> in Herat and Balkh, 76–87% of the gain is already-lit pixels getting brighter; 15–29% is newly lit areas.</li>
            </ul>
          </Section>

          <Section id="map" title="The map display">
            <p><b>Display smoothed for visibility; analysis uses unsmoothed data.</b> The night-lights layer on the map is built
              from monthly images made with the same cleaning and airglow correction, but is processed for viewing only:</p>
            <ul className="list-disc space-y-1 pl-5">
              <li>Frames are <b>quarterly before 2021 and monthly from 2021</b>. Each is the per-pixel mean of 3 monthly images (the quarter, or the trailing 3 months).</li>
              <li>One fixed log colour scale (0.5–80 nW/cm²/sr) for every frame. Below 0.5 is transparent.</li>
              <li>The map shows all of Afghanistan, not only the settled mask, so villages and roads outside the 2020 built-up map are visible. The numbers use settled pixels only.</li>
              <li>At country zoom, lit areas are drawn as circles sized by their total light, over a softly blurred glow. At city zoom you see the real ~460 m pixels, unblurred.</li>
              <li><b>Change</b> mode colours each pixel by its 3-month mean vs its own Aug 2020–Jul 2021 mean (cyan brighter, red darker, ratio capped at 4×), where either is at least 1 nW/cm²/sr.</li>
            </ul>
            <p><b>Cinematic mode</b> draws the same display frames as 3D columns: each ~1.4 km cell (3 × 3 native pixels) is a column
              whose height is the log of its brightness (tallest ≈ 2 km, for 80 nW/cm²/sr and above), gold to white in Light mode and
              green (brighter) or red (darker) vs Aug 2020–Jul 2021 in Change mode. Only cells that are usually lit are drawn (75th
              percentile over frames, the baseline or the latest frame ≥ 0.6 nW/cm²/sr). A cell with no clear nights in a frame keeps its
              previous value, and bright areas get a glow. Display only.</p>
            <p>Code: <A href={`${REPO}/blob/main/scripts/make_ntl_tiles.py`}>scripts/make_ntl_tiles.py</A>,{" "}
              <A href={`${REPO}/blob/main/scripts/make_cinematic_data.py`}>scripts/make_cinematic_data.py</A>.</p>
          </Section>

          <Section id="limits" title="Limitations">
            <ul className="list-disc space-y-1 pl-5">
              <li><b>Light is not GDP.</b> It reflects electricity (mostly imported), cheap LED and solar lighting and night-time activity. Its link with GDP was unstable even before 2021.</li>
              <li><b>Not welfare.</b> Brighter cities say nothing about incomes, food security or how gains are shared.</li>
              <li><b>The size is uncertain.</b> The satellites differ by about 8 points; the airglow correction and the 5% threshold are modelling choices.</li>
              <li><b>Rural and dim places are invisible.</b> Four provinces and almost all villages are below what these satellites resolve.</li>
              <li><b>Who makes the extra light is unknown.</b> Generators, rooftop solar, LED streetlights and longer hours look the same from space.</li>
              <li><b>Few data points for GDP.</b> At most eight pre-2021 years; the correlations are fragile.</li>
              <li><b>Short outages are invisible</b> in monthly medians, so the series cannot date them.</li>
            </ul>
          </Section>

          <Section id="downloads" title="CSV downloads">
            <p>The tables behind every number, exactly as produced at tag <code>{downloads.analysis_tag}</code>. Radiance is in
              nW/cm²/sr; &ldquo;sum&rdquo; columns add it over ~460 m pixels.</p>
            {groups.map((g) => (
              <div key={g}>
                <h3 className="mt-5 text-sm font-semibold uppercase tracking-wide text-ink-3">{g}</h3>
                <ul className="mt-2 divide-y divide-line">
                  {downloads.files.filter((f) => f.group === g).map((f) => (
                    <li key={f.file} className="flex flex-col gap-0.5 py-2 sm:flex-row sm:items-baseline sm:gap-3">
                      <a href={f.url} download className="shrink-0 font-mono text-[0.85rem] text-accent underline decoration-1 underline-offset-2 hover:opacity-80">{f.file}</a>
                      <span className="flex-1 text-sm">{f.description}</span>
                      <span className="shrink-0 text-xs tabular-nums text-ink-3">{f.rows.toLocaleString("en")} rows · {kb(f.bytes)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
            <p className="text-sm text-ink-3">SHA-256 checksums: <A href="/data/downloads.json">downloads.json</A>. To rebuild everything: <A href={`${REPO}#readme`}>README</A>.</p>
          </Section>
        </div>
        <p className="mt-12 border-t border-line pt-6 text-xs text-ink-3">
          Code under the repository&apos;s licence: <A href={REPO}>{REPO.replace("https://", "")}</A>.
        </p>
      </div>
    </main>
  );
}
