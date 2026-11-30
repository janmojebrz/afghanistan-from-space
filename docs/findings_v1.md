# Afghanistan from Space: findings v1

*29 November 2026. All numbers come from the saved outputs of this repository. The method is described in the [README](../README.md).*

## Headline

Nighttime light from Afghanistan's settled areas was **about 16–24% higher in Nov 2025–Oct 2026 than in the year before the takeover (Aug 2020–Jul 2021)**. The range comes from two independent satellites:

| Satellite | Change in total settled light | 95% interval |
|---|---|---|
| Suomi NPP (VNP46A2) | **+24%** | +20% to +31% |
| NOAA-20 (VJ146A2) | **+16%** | +10% to +23% |

The two instruments drift apart by about 1.6% a year (95% interval 0.5–2.6), which adds up to about 8.5 points over the 5.25 years between the two periods. That accounts for the gap between them, so treat +16% as the conservative figure and +24% as the upper end. Drift does not explain the rise itself, because both satellites show it. The city centres of Tashkent, Mashhad and Dushanbe show the same drift between the two satellites, and central Tashkent is flat on both, so there is no sign of a shared upward drift.

"Settled light" means light measured only over pixels at least 5% covered by buildings in 2020, after subtracting the dark-sky glow, which rises and falls with the 11-year solar cycle. Without that correction, every province appears to brighten by 80–180%. That is an artefact.

![Map](figures/provinces_change_map_settled.png)

## Province by province

Each province is called brighter or darker only when **both** satellites' 95% intervals exclude zero.

| Category | Count | Provinces |
|---|---|---|
| Measurable brighter | **25** | Most of the country |
| Measurable darker | **1** | Parwan (−87% / −88%): the Bagram airbase lights went out in 2021 |
| No clear change | **4** | Kabul (+3% / −3%), Wardak, Kandahar, Zabul |
| Not measurable | **4** | Bamyan, Daykundi, Nuristan, Panjshir: fewer than 20 settled pixels |

**Big percentages are not the story; added light is.** The largest percentage gains are Ghazni +292%, Badakhshan +264% and Khost +257%. These places started very dim. Most of the light actually added comes from a few cities. Herat (32%) and Balkh/Mazar-i-Sharif (24%) together supply over half of the net national gain. Kunduz, Nimruz and Nangarhar add about 10% each. Parwan's loss is the largest single change, and Kabul is roughly flat.

![Bars](figures/provinces_change_bars_settled.png)

## Does light track GDP?

World Bank GDP in constant 2015 US$ runs to 2024. We compare it with annual settled light, indexed so that 2020 = 100.

![GDP vs light](figures/gdp_vs_light.png)

- **Before 2021 there is no stable link.** From 2013 to 2020 the correlation is **r = −0.63** in levels (n = 8) and **−0.28** in yearly growth (n = 7). Light fell in 2013–2015 while GDP grew. Most of that fall was in Kandahar, Helmand, Kabul, Herat and Parwan, where the large international bases were, so it most likely reflects the military drawdown rather than the economy. Using only 2015–2020, the correlation in levels is +0.66 (n = 6) but in growth it is −0.73 (n = 5). With so few points, none of these numbers is reliable. NOAA-20 has too few pre-2021 years to test.
- **2020→2022 the two move together:** GDP −26%, light −28% (Suomi NPP) and −30% (NOAA-20).
- **After 2022 they split:** GDP +4% from 2022 to 2024, but light +35% and +39%. By 2024, light was back to its 2020 level (−3%), while GDP was still 23% below it. Light rose a further 11–19% in 2025.

So the relationship breaks after 2022. Either the economy is recovering faster than official GDP shows, or the extra light comes from something GDP doesn't measure well, such as more imported electricity, cheaper LED and solar lighting, and more night-time activity. This data alone cannot tell which.

## Power cuts

We found **14 documented import cuts or grid outages** from 2016 to 2026. Each has a news source we opened and checked: Pajhwok, RFE/RL, Al Jazeera, Anadolu, KabulNow, Kun.uz, ThePrint/ANI, Caliber and Trend. They are listed in [`data/raw/events/power_events.csv`](../data/raw/events/power_events.csv). Affected province-months carry an `outage_flag` column in the settled monthly CSVs.

Most outages lasted hours to a few days. A monthly median of clean nights is designed to ignore that, and indeed most events leave no trace. Only outages lasting weeks show up as clear dips (more than 2 standard deviations below the province's normal for that month and local level):

- **Feb 2016**, Kabul −17% and Baghlan −32%: the Uzbek line was cut for about a month (Suomi NPP only; NOAA-20 data starts later).
- **Apr 2022**, Parwan −59% (Suomi NPP) and −67% (NOAA-20): pylons bombed.
- **Weaker dips**: Kabul in May 2022 (−14%) and Jan 2023 (−13%, during the 11-day Uzbek suspension), on Suomi NPP only.

Short outages do not distort the trends above, but the monthly series cannot be used to date them.

## Herat and Balkh

![Herat and Balkh](figures/herat_balkh_monthly.png)

Herat's settled light drifted down from 2012 (about 5.1 nW/cm²/sr) to a flat 3.4–3.7 in 2016–2020. It started to rise in 2021, then climbed steeply and steadily from mid-2022, reaching 8.7 in 2025, about 24% a year from 2022 to 2025 on both satellites. Balkh declined slowly before 2021, dipped about 15% in the year after the takeover to a trough in mid-2022, then grew about 18–20% a year to 3.5 in 2025. In both cities this is sustained growth over several years, not a jump on one date. Neither the 2023 Iranian supply cuts to Herat nor the 2026 Turkmen interruption shows up in the monthly series.

## What this does and doesn't show

**It does show** that light from settled areas, measured the same way by two independent satellites, fell in 2021–22 and is now about 16–24% above its pre-takeover level. The gain is widespread (25 of 30 measurable provinces) but concentrated in absolute terms in Herat and Balkh.

**It doesn't show that:**

- **GDP has grown by that much.** Light is not GDP: it reflects electricity supply, much of it imported, the spread of cheap LED and solar lighting, and night-time activity. Its link with GDP was unstable even before 2021.
- **People are better off.** Brighter cities say nothing about incomes, prices, food security or how gains are shared.
- **The precise size of the change.** The two satellites differ by about 8 points because of calibration drift, and the airglow correction and the 5% built-up threshold are modelling choices. Results move little across thresholds (2%, 5% and 10%) and across the two desert reference areas, but other reasonable choices are possible.
- **Anything about rural or very dim places.** Most of Afghanistan is too dark to measure. Four provinces and almost all villages are below what these satellites can resolve.
- **Firm statistical conclusions on GDP.** We have at most eight pre-2021 years, so the GDP correlations are fragile.

*Data: NASA Black Marble (VNP46A2, VJ146A2) via Google Earth Engine; GHSL 2020 (European Commission JRC); geoBoundaries; World Bank WDI (NY.GDP.MKTP.KD, updated 11 Nov 2026). Code and full method: this repository.*
