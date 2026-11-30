import { Marker, type Map as MLMap } from "maplibre-gl";
import { BASEMAP_SOURCE } from "./basemap";
import type { Lang } from "./types";

/**
 * Dari / Pashto place labels drawn as HTML, so the browser shapes Arabic-script text (including
 * Pashto letters without Unicode presentation forms). Cities and towns from the basemap's `places`
 * layer that should be visible at the current zoom are placed in order of population, skipping any
 * that would overlap an already placed label.
 */
type Place = { key: string; name: string; lngLat: [number, number]; rank: number; city: boolean };

export class PlaceLabels {
  private markers = new Map<string, Marker>();
  private lang: Lang = "en";
  private handler = () => this.update();

  constructor(private map: MLMap) {
    map.on("moveend", this.handler);
    map.on("sourcedata", (e) => { if (e.sourceId === BASEMAP_SOURCE && e.isSourceLoaded) this.update(); });
  }

  setLang(lang: Lang) {
    this.lang = lang;
    this.update();
  }

  private nameOf(p: Record<string, unknown>): string | null {
    const s = (k: string) => (typeof p[k] === "string" && (p[k] as string).trim() ? (p[k] as string) : null);
    return this.lang === "fa" ? s("name:fa") ?? s("name") : s("name:ps") ?? s("name") ?? s("name:fa");
  }

  update() {
    if (this.lang === "en") return this.clear();
    const map = this.map;
    const zoom = map.getZoom();
    const bounds = map.getBounds();
    const seen = new Set<string>();
    const places: Place[] = [];
    for (const f of map.querySourceFeatures(BASEMAP_SOURCE, { sourceLayer: "places" })) {
      const p = f.properties as Record<string, unknown>;
      if (p.kind !== "locality" || Number(p.min_zoom ?? 99) > zoom + 0.5 || f.geometry.type !== "Point") continue;
      const name = this.nameOf(p);
      if (!name) continue;
      const [lng, lat] = f.geometry.coordinates as [number, number];
      if (!bounds.contains([lng, lat])) continue;
      const key = `${p.wikidata ?? ""}|${name}`;
      if (seen.has(key)) continue;
      seen.add(key);
      places.push({ key, name, lngLat: [lng, lat], rank: Number(p.population_rank ?? 0),
        city: p.kind_detail === "city" || Number(p.population_rank ?? 0) >= 10 });
    }
    places.sort((a, b) => b.rank - a.rank);
    const placed: { x: number; y: number; w: number }[] = [];
    const keep = new Set<string>();
    for (const pl of places) {
      if (keep.size >= 60) break;
      const pt = map.project(pl.lngLat);
      const w = pl.name.length * (pl.city ? 9 : 7.5) + 12;
      if (placed.some((q) => Math.abs(q.x - pt.x) < (q.w + w) / 2 && Math.abs(q.y - pt.y) < 24)) continue;
      placed.push({ x: pt.x, y: pt.y, w });
      keep.add(pl.key);
      if (!this.markers.has(pl.key)) {
        const el = document.createElement("div");
        el.className = `place-label ${pl.city ? "place-label--city" : ""}`;
        el.lang = this.lang;
        el.dir = "rtl";
        el.textContent = pl.name;
        el.setAttribute("aria-hidden", "true");
        this.markers.set(pl.key, new Marker({ element: el, anchor: "center" }).setLngLat(pl.lngLat).addTo(map));
      } else {
        const el = this.markers.get(pl.key)!.getElement();
        if (el.textContent !== pl.name) el.textContent = pl.name;
        el.lang = this.lang;
      }
    }
    for (const [k, m] of this.markers) if (!keep.has(k)) { m.remove(); this.markers.delete(k); }
  }

  clear() {
    for (const m of this.markers.values()) m.remove();
    this.markers.clear();
  }

  destroy() {
    this.clear();
    this.map.off("moveend", this.handler);
  }
}
