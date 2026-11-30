export type Category = "measurable brighter" | "measurable darker" | "no clear change" | "not measurable";

export type ProvinceProps = {
  id: string;
  name_en: string;
  name_fa: string | null;
  name_ps: string | null;
  iso: string | null;
  osm_relation: number | null;
  shape_id: string;
  category: Category;
  pct_snpp: number | null;
  pct_snpp_lo: number | null;
  pct_snpp_hi: number | null;
  pct_noaa20: number | null;
  pct_noaa20_lo: number | null;
  pct_noaa20_hi: number | null;
  added_light_snpp: number | null;
  added_light_noaa20: number | null;
  added_radiance_snpp: number | null;
  share_of_national_added_light: number | null;
  baseline_radiance_snpp: number | null;
  post_radiance_snpp: number | null;
  settled_km2: number | null;
  settled_pixels: number | null;
  province_km2: number | null;
  paired_months_snpp: number | null;
  paired_months_noaa20: number | null;
  low_coverage_share: number | null;
};

export type SeriesPoint = {
  month: string;
  snpp: number | null;
  noaa20: number | null;
  snpp_low_coverage: boolean | null;
  noaa20_low_coverage: boolean | null;
  outage_events: string | null;
};

export type ProvinceSeries = {
  province: string;
  id: string;
  unit: string;
  key_date: string;
  baseline: [string, string];
  events: { id: string; start: string; end: string; description: string; source_url: string; source_name: string }[];
  series: SeriesPoint[];
};

export type Source = {
  id: string;
  name: string;
  url: string;
  license: string;
  accessed: string;
  used_for: string;
  provider_url?: string;
  api_url?: string;
  attribution_url?: string;
};

export type National = {
  baseline_window: string;
  post_window: string;
  national_pct_snpp: number;
  national_pct_noaa20: number;
  /** Latest 12 months, recomputed each month; not part of analysis-v1. */
  latest?: { first: string; last: string; pct_snpp: number; pct_noaa20: number } | null;
  relative_drift_pct_per_year: number;
  category_counts: Record<string, number>;
  analysis_tag: string;
  repo: string;
  findings: string;
};

export type Lang = "en" | "fa" | "ps";
export type Theme = "dark" | "light";
export type Metric = "pct" | "light";

export const CATEGORY_COLORS: Record<Category, string> = {
  "measurable brighter": "#3987e5",
  "measurable darker": "#eb6834",
  "no clear change": "#8b8d93",
  "not measurable": "#e6e5e1",
};

export const CATEGORY_LABELS: Record<Category, string> = {
  "measurable brighter": "Measurable brighter",
  "measurable darker": "Measurable darker",
  "no clear change": "No clear change",
  "not measurable": "Not measurable",
};

/** Sequential blues for "measurable brighter" provinces, 5 classes, weakest to strongest.
 * Day theme: light to deep blue. Night theme: deep to light (glowing) blue, so the strongest
 * brightening stays visible against the dark basemap. */
export const BLUE_RAMPS: Record<"dark" | "light", string[]> = {
  light: ["#b7d3f6", "#86b6ef", "#5598e7", "#2a78d6", "#1c5cab"],
  dark: ["#2563b8", "#3987e5", "#6da7ec", "#9ec5f4", "#d6e7fc"],
};
export const METRIC_BREAKS: Record<Metric, { breaks: number[]; prop: string; label: string; fmt: (v: number) => string }> = {
  pct: { breaks: [60, 90, 120, 200], prop: "pct_snpp", label: "% change (Suomi NPP)", fmt: (v) => `${v}%` },
  light: { breaks: [10, 50, 120, 300], prop: "added_light_snpp", label: "Added light (nW/cm²/sr × km²)", fmt: (v) => `${v}` },
};
