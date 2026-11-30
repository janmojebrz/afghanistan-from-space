/**
 * Where the large tile files live. Locally they are served from web/public/tiles; in production they
 * are hosted outside Vercel (Cloudflare R2), set at build time with NEXT_PUBLIC_TILES_BASE, e.g.
 * https://tiles.example.org (no trailing slash). Paths passed in start with "/tiles/".
 */
export const TILES_BASE = (process.env.NEXT_PUBLIC_TILES_BASE ?? "").replace(/\/$/, "");
export const tileUrl = (path: string) => `${TILES_BASE}${path}`;
/** pmtiles:// URL; the pmtiles protocol accepts relative paths and full https URLs. */
export const pmtilesUrl = (path: string) => `pmtiles://${tileUrl(path)}`;
