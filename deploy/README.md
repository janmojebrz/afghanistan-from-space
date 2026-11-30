# Deploying and the monthly update

The site has two parts:

| Part | Size | Where | Why |
|---|---|---|---|
| Next.js site (`web/`, incl. `web/public/data`) | ~17 MB | **Vercel** (free Hobby plan), built from GitHub | Builds on every push to `main` |
| Map tiles: basemap `afghanistan.pmtiles` + 210 night-light files | ~320 MB | **Cloudflare R2** (free tier: 10 GB storage, no egress fees) | Too large for git and for Vercel's static files; PMTiles needs a host that serves byte ranges with CORS |
| Pipeline cache (`data/raw/`: Earth Engine results, monthly GeoTIFFs) | ~310 MB | the same R2 bucket, under `pipeline/raw/` | The monthly GitHub Action needs it so it only fetches new months |

Why R2: zero egress fees (a map visit loads several MB of tiles), HTTP range requests and CORS work out of the
box, and Protomaps documents it as the standard PMTiles host. GitHub Releases does not send CORS headers, and
Cloudflare Pages has a 25 MB per-file limit (the basemap is 210 MB). Expected cost: $0 (about 0.65 GB of the 10 GB
free storage; tile reads are far below the 10 million free requests a month).

The site reads the tile host from `NEXT_PUBLIC_TILES_BASE` (see `web/src/lib/tiles.ts`). Locally it is empty and tiles
come from `web/public/tiles/`.

## 1. Earth Engine service account (for the monthly update)

In the Google Cloud console, project **afghanistan-516220**:

1. Open <https://console.cloud.google.com/iam-admin/serviceaccounts?project=afghanistan-516220>.
2. Click **+ Create service account**. Name: `github-monthly-update`. Click **Create and continue**.
3. Under **Grant this service account access**, add the role **Earth Engine Resource Viewer**, then **+ Add another role**
   and add **Service Usage Consumer**. Click **Continue**, then **Done**.
4. Click the new account's email, open the **Keys** tab, **Add key → Create new key → JSON → Create**. A `.json` file downloads.
5. On GitHub: repository **Settings → Secrets and variables → Actions → New repository secret**.
   Name `EE_SERVICE_ACCOUNT_KEY`; value: open the `.json` file in TextEdit, copy everything, paste. **Add secret**.
6. Delete the downloaded `.json` file (and empty the Bin). The key now lives only in GitHub's encrypted secrets.
7. **Settings → Actions → General → Workflow permissions**: tick **Allow GitHub Actions to create and approve pull requests**, then **Save**.

If the first run fails with a permission error from Earth Engine, change the role in step 3 to **Earth Engine Resource Writer**.

## 2. Cloudflare R2 bucket

1. Sign in or sign up at <https://dash.cloudflare.com> (free plan).
2. Left menu **R2 Object Storage**. Cloudflare may ask you to add a payment method before the first bucket; the free tier
   still applies and this project stays far inside it.
3. **Create bucket**. Name: `afghanistan-from-space`. Location: Automatic. **Create bucket**.
4. In the bucket: **Settings → Public access → R2.dev subdomain → Allow**. Copy the `https://pub-….r2.dev` URL.
   (Cloudflare rate-limits r2.dev URLs; if the site gets real traffic, connect a custom domain here instead.)
5. **Settings → CORS policy → Add CORS policy**, paste the contents of `deploy/r2-cors.json`, **Save**.
6. Back on the R2 overview: **Manage R2 API tokens → Create API token**. Permission **Object Read & Write**, apply to
   the bucket `afghanistan-from-space` only. **Create**. Copy the **Access Key ID**, the **Secret Access Key** and your
   **Account ID** (shown on the R2 overview page).
7. On GitHub, add four more repository secrets: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, and
   `R2_BUCKET` = `afghanistan-from-space`.

## 3. Upload the tiles and the pipeline cache (from the Mac, once)

Needs `rclone` (`brew install rclone`). Make an `r2` remote with your keys (type this yourself; the keys stay on your Mac):

```bash
rclone config create r2 s3 provider Cloudflare access_key_id YOUR_ACCESS_KEY_ID secret_access_key YOUR_SECRET_ACCESS_KEY endpoint https://YOUR_ACCOUNT_ID.r2.cloudflarestorage.com acl private
```

```bash
deploy/upload-to-r2.sh
```

## 4. Vercel

1. Sign in at <https://vercel.com> with **Continue with GitHub**.
2. **Add New… → Project → Import** `janmojebrz/afghanistan-from-space`.
3. **Root Directory: `web`** (click Edit). Framework: Next.js (detected).
4. **Environment Variables**: `NEXT_PUBLIC_TILES_BASE` = the r2.dev URL from step 2.4 (no trailing slash).
5. **Deploy**. Every later push to `main` redeploys.

## 5. Monthly update

`.github/workflows/monthly-update.yml` runs on the 12th of each month (and on demand from the **Actions** tab):
it restores `data/raw/` from R2, fetches only the new months from Earth Engine (about 0.7 EECU-hours each),
rebuilds the tables, site data and new map frames, uploads new tiles and the cache to R2, and opens a pull request.
The headline comparison stays pinned to tag `analysis-v1` (`config.yaml` → `provinces.post_end`), so a run extends
the monthly series, charts and map only. Merging the pull request publishes it.
