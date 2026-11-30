import { layers, namedFlavor } from "@protomaps/basemaps";
import type { LayerSpecification, Map as MLMap } from "maplibre-gl";
import type { Lang } from "./types";

export const BASEMAP_SOURCE = "protomaps";
export const BASEMAP_URL = "pmtiles:///tiles/afghanistan.pmtiles";

/** Protomaps' style supports English and Persian (Dari, `name:fa`) labels. The
 * Protomaps build carries no `name:ps` (checked in the 20261129 extract: 0 of 35
 * sampled places), so the Pashto option shows `name:ps` if a future build adds it,
 * otherwise OSM's local `name` (Pashto or Dari script), then `name:fa`. */
export function basemapLayers(lang: Lang): LayerSpecification[] {
  const base = layers(BASEMAP_SOURCE, namedFlavor("light"), { lang: lang === "ps" ? "fa" : lang });
  if (lang !== "ps") return base as LayerSpecification[];
  return base.map((l) => {
    if (l.type === "symbol" && /^(places_|water_label|water_waterway|earth_label)/.test(l.id)) {
      return {
        ...l,
        layout: { ...l.layout, "text-field": ["coalesce", ["get", "name:ps"], ["get", "name"], ["get", "name:fa"]] },
      } as LayerSpecification;
    }
    return l as LayerSpecification;
  });
}

/** Swap the basemap's label language in place, keeping the app layers on top. */
export function setBasemapLanguage(map: MLMap, lang: Lang, beforeId: string) {
  const next = basemapLayers(lang);
  for (const l of next) if (map.getLayer(l.id)) map.removeLayer(l.id);
  for (const l of next) map.addLayer(l, l.type === "symbol" ? undefined : beforeId);
}
