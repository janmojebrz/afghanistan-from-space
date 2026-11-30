/**
 * Where the large tile files live. In development they are served from web/public/tiles; in production
 * from GitHub Pages (deploy/README.md). NEXT_PUBLIC_TILES_BASE overrides either (no trailing slash;
 * set it to "" to serve from this site). Paths passed in start with "/tiles/".
 */
const PAGES = "https://janmojebrz.github.io/afghanistan-from-space";
export const TILES_BASE = (process.env.NEXT_PUBLIC_TILES_BASE ?? (process.env.NODE_ENV === "production" ? PAGES : "")).replace(/\/$/, "");
export const tileUrl = (path: string) => `${TILES_BASE}${path}`;
/** pmtiles:// URL; the pmtiles protocol accepts relative paths and full https URLs. */
export const pmtilesUrl = (path: string) => `pmtiles://${tileUrl(path)}`;
