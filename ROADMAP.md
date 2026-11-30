# Roadmap

*Set 30 Nov 2026. Worked through in order; progress is tracked in [PROJECT_STATUS.md](PROJECT_STATUS.md).*

1. **Redesign the night-lights layer.** Problem: tiny specks that blink on and off with no detail. Using existing frames: 3-month rolling average for display, crossfades, log colour stretch plus soft glow, a "Change" mode (each pixel brighter = cyan / darker = red vs Aug 2020–Jul 2021), glowing circles sized by light at country zoom and real pixels at city zoom. Label: "Display smoothed for visibility; analysis uses unsmoothed data." If an unmasked display version would look much better, plan it for after Dec 1 and give the compute cost.
2. **Guided tour:** 5–6 stops that fly the map (overview → Kabul 2021–22 dip → Herat and Mazar growth → Parwan/Bagram → the GDP gap → explore), short text, a source on every claim.
3. **Methods & Data page:** sources, cleaning, airglow correction, two-satellite check, categories rule, limitations, CSV downloads.
4. **Monthly auto-update with GitHub Actions** (needs an Earth Engine service account; stop and say exactly what to click).
5. **Deploy:** host large files (basemap, night-light tiles) outside Vercel (e.g. Cloudflare R2 or a better free option), the site on Vercel. Stop and say what to sign in to.
6. **Draft the 6–10 page paper** in `paper/` from `docs/findings_v2.md`.

## Rules

- Don't change the frozen analysis numbers (tag `analysis-v1`).
- No Earth Engine use until 1 December 2026 (November is at 75.66% of the quota). Keep each step under 40 compute hours after that.
- Label in the UI that frames before 2021 are quarterly and monthly from 2021.
- After each step: test it (open the site, check the console, click source links), commit, push, update PROJECT_STATUS.md, then continue.
- Stop only for installs, sign-ins, accounts, spending, or a design or research choice that changes the story.
- At most 2 screenshots per step.
- When stopping, give a 5-line summary for the planning chat.
