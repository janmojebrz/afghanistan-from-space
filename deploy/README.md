# Deploying and the monthly update

No credit card is needed anywhere. Everything runs on two free services that use your existing GitHub sign-in:

| Part | Size | Where | Limits that matter |
|---|---|---|---|
| Next.js site (`web/`, incl. `web/public/data`) | ~18 MB | **Vercel** Hobby plan, built from GitHub (sign in with GitHub, no card) | 100 GB bandwidth/month; non-commercial use only |
| Map tiles: basemap `afghanistan.pmtiles` (47 MB) + 210 night-light files (108 MB) | ~155 MB | **GitHub Pages** of this repository: `https://janmojebrz.github.io/afghanistan-from-space/tiles/…` | published site ≤ 1 GB; ~100 GB/month bandwidth (soft limit); each file < 100 MB |
| Tile and pipeline-cache archives (`tiles.tar`, `raw-cache.tar.gz`) | ~155 MB + ~300 MB | **assets of the GitHub release `data-cache`** in this repository | ≤ 2 GB per file; public download |

## Why GitHub Pages

PMTiles needs a host that answers HTTP range requests and sends CORS headers. Tested on 30 Nov 2026:

- **GitHub Pages: yes.** It returns `206 Partial Content` with `Accept-Ranges: bytes` and `Access-Control-Allow-Origin: *`. It's a CDN with no redirects, and it's free for public repositories.
- **Hugging Face (datasets): works, but second choice.** It answers range requests with CORS, but every tile request first gets a `307` redirect (more latency per tile), it rate-limits anonymous requests, and it's built for ML data rather than websites.
- **Inside the Vercel deployment: not chosen.** Vercel doesn't document range requests for static files, Hobby caps CLI uploads at 100 MB, and the tiles would have to be committed to git. Each monthly update would add them to the history permanently.
- **Cloudflare R2: needs a card.** Cloudflare Pages allows at most 25 MB per file, and the basemap is 47 MB.

**Shrinking the basemap.** The basemap is now cut at zoom 11 instead of 13, which takes it from 210 MB to 47 MB with the same area. Vector tiles stretch cleanly past their maximum zoom: streets and main labels still show at city zoom (checked at zoom 12.5 over Kabul), and only the smallest street names and buildings are lost. Night-light pixels are ~460 m, so they gain nothing from deeper basemap zoom. The analysis is unchanged.

**Bandwidth in practice.** A visit loads roughly 5–15 MB of tiles, so 100 GB a month covers roughly 7,000–20,000 visits. GitHub's limit is soft: if a month goes far over, GitHub may email you; it does not bill you.

## 1. Publish the tiles (from the Mac, once; I can run this for you)

1. Turn on Pages for the repository: **github.com/janmojebrz/afghanistan-from-space → Settings → Pages → Build and deployment → Source: GitHub Actions**.
2. Run:

```bash
deploy/publish-data.sh
```

This creates the release `data-cache` (marked as a pre-release, "not a software release"), uploads `tiles.tar` and `raw-cache.tar.gz`, and starts the workflow **Publish tiles to GitHub Pages**. The tiles appear at `https://janmojebrz.github.io/afghanistan-from-space/tiles/afghanistan.pmtiles` a few minutes later.

## 2. Vercel

1. Sign in at <https://vercel.com> with **Continue with GitHub**. The Hobby plan doesn't ask for a card.
2. **Add New… → Project → Import** `janmojebrz/afghanistan-from-space`.
3. **Root Directory: `web`** (click Edit). Framework: Next.js (detected).
4. No environment variables are needed: production builds load tiles from `https://janmojebrz.github.io/afghanistan-from-space` (set `NEXT_PUBLIC_TILES_BASE` only to use another host).
5. **Deploy**. Every later push to `main` redeploys.

## 3. Earth Engine service account (for the monthly update)

In the Google Cloud console, project **afghanistan-516220** (no billing is needed for noncommercial Earth Engine):

1. Open <https://console.cloud.google.com/iam-admin/serviceaccounts?project=afghanistan-516220>.
2. Click **+ Create service account**. Name: `github-monthly-update`. Click **Create and continue**.
3. Add the role **Earth Engine Resource Viewer**, then **+ Add another role** → **Service Usage Consumer**. **Continue**, **Done**.
4. Click the new account's email → **Keys** tab → **Add key → Create new key → JSON → Create**. A `.json` file downloads.
5. On GitHub: repository **Settings → Secrets and variables → Actions → New repository secret**. Name
   `EE_SERVICE_ACCOUNT_KEY`; value: open the `.json` file in TextEdit, copy everything, paste. **Add secret**.
6. Delete the downloaded `.json` file and empty the Bin.
7. **Settings → Actions → General → Workflow permissions**: tick **Allow GitHub Actions to create and approve pull requests**, **Save**.

If the first run fails with an Earth Engine permission error, change the role in step 3 to **Earth Engine Resource Writer**.

## 4. Monthly update

`.github/workflows/monthly-update.yml` runs on the 12th of each month, or on demand from the **Actions** tab. Each run:

1. downloads `raw-cache.tar.gz` and `tiles.tar` from the release;
2. fetches only the new months from Earth Engine (about 0.7 EECU-hours each);
3. rebuilds the tables, site data and new map frames;
4. uploads both archives again and republishes the tiles to Pages;
5. opens a pull request.

The headline comparison stays pinned to tag `analysis-v1` (`config.yaml` → `provinces.post_end`). Only the monthly series, the charts, the map and the separate "latest 12 months" line move. Merging the pull request publishes the new data. No secrets are needed beyond `EE_SERVICE_ACCOUNT_KEY`: the workflow uses the repository's own token for the release and Pages.
