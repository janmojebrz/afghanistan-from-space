/**
 * Where the large tile files live. Locally they are served from web/public/tiles; in production they
 * are served by GitHub Pages (deploy/README.md), set at build time with NEXT_PUBLIC_TILES_BASE, e.g.
 * https://janmojebrz.github.io/afghanistan-from-space (no trailing slash). Paths passed in start with "/tiles/".
 */
export const TILES_BASE = (process.env.NEXT_PUBLIC_TILES_BASE ?? "").replace(/\/$/, "");
export const tileUrl = (path: string) => `${TILES_BASE}${path}`;
/** pmtiles:// URL; the pmtiles protocol accepts relative paths and full https URLs. */
export const pmtilesUrl = (path: string) => `pmtiles://${tileUrl(path)}`;
