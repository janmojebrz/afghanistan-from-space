import { useEffect, useRef, useState } from "react";

export const INTRO_KEY = "afs-intro-seen-v1";

export default function IntroCard({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const [tourNote, setTourNote] = useState(false);

  useEffect(() => {
    ref.current?.querySelector<HTMLButtonElement>("button[data-primary]")?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="absolute inset-0 z-30 flex items-end justify-center bg-black/45 p-3 backdrop-blur-[2px] md:items-center"
         role="dialog" aria-modal="true" aria-labelledby="intro-title">
      <div ref={ref} className="w-full max-w-[560px] rounded-3xl border border-line bg-panel-solid p-6 shadow-2xl md:p-8">
        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-accent">Afghanistan from Space</p>
        <h2 id="intro-title" className="mt-2 text-[1.6rem] font-semibold leading-[1.2] tracking-tight text-ink md:text-[1.85rem]">
          Lights fell with the economy in 2021–22, then recovered: by 2025–26 they were 16–24% above pre-2021 levels, while GDP barely grew after 2022.
        </h2>
        <ul className="mt-5 space-y-3 text-[0.95rem] leading-snug text-ink-2">
          <li className="flex gap-3"><span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
            Measured by two independent NASA satellites, over settled areas only, with the natural sky glow removed.</li>
          <li className="flex gap-3"><span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
            Herat and Balkh (Mazar-i-Sharif) supply 56% of the light added; Parwan went 87% darker as Bagram airbase shut.</li>
          <li className="flex gap-3"><span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
            Grid electricity was flat from 2022 to 2024 while light rose 35–39%: the same places got brighter, not more imported power.</li>
        </ul>
        <div className="mt-6 flex flex-col gap-2 sm:flex-row">
          <button data-primary onClick={onClose}
                  className="rounded-xl bg-chip-active px-5 py-3 text-sm font-semibold text-chip-active-ink hover:opacity-90">
            Explore the map
          </button>
          <button onClick={() => setTourNote(true)} aria-describedby={tourNote ? "tour-note" : undefined}
                  className="rounded-xl border border-line px-5 py-3 text-sm font-semibold text-ink hover:bg-chip">
            Take the tour
          </button>
        </div>
        {tourNote && <p id="tour-note" role="status" className="mt-3 text-sm text-ink-3">The guided tour is coming soon. For now, click any province.</p>}
        <p className="mt-5 text-xs leading-snug text-ink-3">
          Comparison: Aug 2020–Jul 2021 vs Nov 2025–Oct 2026. Data: NASA Black Marble (Suomi NPP, NOAA-20), GHSL, geoBoundaries, World Bank, Ember.
        </p>
      </div>
    </div>
  );
}
