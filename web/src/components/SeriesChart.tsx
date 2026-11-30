"use client";

import * as Plot from "@observablehq/plot";
import { useEffect, useRef } from "react";
import type { ProvinceSeries } from "@/lib/types";

const SNPP = "#5598e7";
const NOAA = "#1baf7a";

export default function SeriesChart({ data }: { data: ProvinceSeries }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const rows = data.series.map((d) => ({ ...d, date: new Date(`${d.month}-15`) }));
    const long = rows.flatMap((d) => [
      ...(d.snpp != null ? [{ date: d.date, value: d.snpp, sensor: "Suomi NPP" }] : []),
      ...(d.noaa20 != null ? [{ date: d.date, value: d.noaa20, sensor: "NOAA-20" }] : []),
    ]);
    const events = data.events.map((e) => ({ ...e, date: new Date(e.start) }));
    const width = el.clientWidth || 360;
    const chart = Plot.plot({
      width,
      height: 220,
      marginLeft: 40,
      marginRight: 8,
      style: { fontSize: "11px", background: "transparent", color: "var(--ink-2)" },
      x: { type: "time", label: null },
      y: { label: "nW/cm²/sr", grid: true, nice: true },
      color: { domain: ["Suomi NPP", "NOAA-20"], range: [SNPP, NOAA], legend: true },
      marks: [
        Plot.ruleX([new Date(data.key_date)], { stroke: "currentColor", strokeOpacity: 0.6, strokeDasharray: "4,3" }),
        Plot.text([new Date(data.key_date)], { text: ["Aug 2021"], frameAnchor: "top", dx: 4, textAnchor: "start", fill: "currentColor" }),
        Plot.ruleX(events, { x: "date", stroke: "#eb6834", strokeOpacity: 0.5, title: (d: (typeof events)[number]) => `${d.id}: ${d.description}` }),
        Plot.line(long, { x: "date", y: "value", stroke: "sensor", strokeWidth: 1.4, curve: "linear" }),
        Plot.ruleY([0], { stroke: "currentColor", strokeOpacity: 0.4 }),
        Plot.tip(long, Plot.pointerX({ x: "date", y: "value", stroke: "sensor",
          title: (d: (typeof long)[number]) => `${d.sensor}\n${d.date.toISOString().slice(0, 7)}: ${d.value.toFixed(2)} nW/cm²/sr` })),
      ],
    });
    el.replaceChildren(chart);
    return () => chart.remove();
  }, [data]);

  return (
    <figure>
      <div ref={ref} className="w-full" />
      <figcaption className="mt-1 text-[11px] leading-snug text-ink-3">
        Monthly mean radiance over settled pixels (GHSL 2020 built-up ≥ 5%), dark-sky background subtracted;
        gaps are low-coverage months. Orange lines: documented power-supply events.
      </figcaption>
    </figure>
  );
}
