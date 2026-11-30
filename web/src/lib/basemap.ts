import { layers, namedFlavor } from "@protomaps/basemaps";
import type { LayerSpecification, Map as MLMap } from "maplibre-gl";
import type { Lang } from "./types";

export const BASEMAP_SOURCE = "protomaps";
export const BASEMAP_URL = "pmtiles:///tiles/afghanistan.pmtiles";

/** Protomaps' style supports English and Persian (Dari) labels. It has no Pashto
 * option, so for Pashto we start from the Persian style and make place and water
 * labels prefer OSM `name:ps`, falling back to `name:fa`, then the local `name`. */
export function basemapLayers(lang: Lang): LayerSpecification[] {
  const base = layers(BASEMAP_SOURCE, namedFlavor("light"), { lang: lang === "ps" ? "fa" : lang });
  if (lang !== "ps") return base as LayerSpecification[];
  return base.map((l) => {
    if (l.type === "symbol" && /^(places_|water_label|water_waterway|earth_label)/.test(l.id)) {
      return {
        ...l,
        layout: { ...l.layout, "text-field": ["coalesce", ["get", "name:ps"], ["get", "name:fa"], ["get", "name"]] },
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
