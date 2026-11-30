import { layers, namedFlavor } from "@protomaps/basemaps";
import { pmtilesUrl } from "./tiles";
import type { ExpressionSpecification, LayerSpecification, Map as MLMap } from "maplibre-gl";
import type { Lang, Theme } from "./types";

export const BASEMAP_SOURCE = "protomaps";
export const BASEMAP_URL = pmtilesUrl("/tiles/afghanistan.pmtiles");

/*
 * Labels and scripts
 * ------------------
 * MapLibre draws map text from pre-rendered glyphs and joins Arabic letters through Unicode
 * "presentation forms". Several Pashto letters (ښ ږ ځ څ ډ ړ ڼ ۍ ې ...) have no presentation forms,
 * so glyph-based labels cannot join them correctly. Therefore:
 *   - English mode: map labels show OSM `name:en` only (Latin script, drawn by MapLibre).
 *   - Dari / Pashto modes: the basemap's place labels are hidden and cities/towns are drawn as HTML
 *     labels (see placeLabels.ts), shaped by the browser's text engine with Noto Sans Arabic.
 *     Road labels show route numbers (e.g. AH1) only.
 * The Protomaps build has `name:fa` but no `name:ps` (checked in the 20261129 extract), so Pashto
 * mode uses `name:ps` if present, otherwise OSM's local `name` (Pashto or Dari script).
 */

const PLACE_OR_NAME_LABEL = /^(places_|pois|water_label|water_waterway_label|earth_label|roads_labels)/;
const EN_NAME: ExpressionSpecification = ["coalesce", ["get", "name:en"], ""];

export function basemapLayers(lang: Lang, theme: Theme): LayerSpecification[] {
  const base = layers(BASEMAP_SOURCE, namedFlavor(theme), { lang: "en" }) as LayerSpecification[];
  return base
    .filter((l) => l.id !== "places_country") // the country name sat on top of Daykundi
    .map((l) => {
      if (l.type !== "symbol" || !PLACE_OR_NAME_LABEL.test(l.id)) return l;
      if (lang === "en") return { ...l, layout: { ...l.layout, "text-field": EN_NAME } } as LayerSpecification;
      if (l.id.startsWith("roads_labels")) {
        return { ...l, layout: { ...l.layout, "text-field": ["coalesce", ["get", "ref"], ""] } } as LayerSpecification;
      }
      return { ...l, layout: { ...l.layout, visibility: "none" } } as LayerSpecification;
    });
}

/** Trunk roads (e.g. the AH1 ring road) emphasised from country zoom, where the basemap hides them. */
export function majorRoadsLayer(theme: Theme): LayerSpecification {
  return {
    id: "major-roads",
    type: "line",
    source: BASEMAP_SOURCE,
    "source-layer": "roads",
    minzoom: 4,
    maxzoom: 9,
    filter: ["in", ["get", "kind"], ["literal", ["highway", "major_road"]]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: {
      "line-color": theme === "dark" ? "#c9a66b" : "#a0743a",
      "line-opacity": ["interpolate", ["linear"], ["zoom"], 4, 0.55, 8, 0.8],
      "line-width": ["interpolate", ["linear"], ["zoom"], 4, ["match", ["get", "kind"], "highway", 1.1, 0.6],
        8, ["match", ["get", "kind"], "highway", 2.4, 1.4]],
    },
  };
}

/** Replace all basemap layers (theme or language change), keeping app layers on top. */
export function replaceBasemap(map: MLMap, lang: Lang, theme: Theme, beforeId: string) {
  const style = map.getStyle();
  const appLayers = new Set(["hillshade", "provinces-fill", "provinces-hatch", "provinces-line", "provinces-selected", "major-roads"]);
  for (const l of style.layers ?? []) if (!appLayers.has(l.id) && l.id !== "background") map.removeLayer(l.id);
  if (map.getLayer("background")) map.removeLayer("background");
  const next = basemapLayers(lang, theme);
  // Fill and line layers go under the provinces, symbol layers on top of everything.
  for (const l of next) map.addLayer(l, l.type === "symbol" ? undefined : beforeId);
  if (map.getLayer("major-roads")) map.removeLayer("major-roads");
  map.addLayer(majorRoadsLayer(theme), "provinces-line");
  map.setSprite(`${window.location.origin}/sprites/v4/${theme}`);
}
