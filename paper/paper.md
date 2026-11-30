---
title: "Afghanistan from Space: Night-Time Lights and the Economy after August 2021"
subtitle: "Draft, 30 November 2026"
author: "[Author name]"
---

# Afghanistan from Space: Night-Time Lights and the Economy after August 2021

*Draft, 30 November 2026. All numbers come from the code and tables frozen at tag `analysis-v1` of
<https://github.com/janmojebrz/afghanistan-from-space>. Interactive map: see the repository README.*

## Abstract

Afghanistan's economy has been hard to measure since August 2021, when the Taliban took power and much official data
collection stopped. We use NASA's Black Marble night-time lights from two independent satellites (Suomi NPP and NOAA-20)
to track light from the country's settled areas, by province and month, from April 2012 to October 2026. After
removing the dark-sky glow that follows the solar cycle and restricting the measurement to pixels that were built up
before the study period, we find that settled light in November 2025–October 2026 was **16–24% above** the year before
the takeover (August 2020–July 2021). The path was not smooth. From 2020 to 2022 light fell 28–30%, in line with a 26%
fall in GDP. From 2022 to 2024 the two split: light rose 35–39% while GDP rose 4% and grid electricity supply was flat
(−0.3%). Two cities, Herat and Mazar-i-Sharif (Balkh), supply 56% of the light added nationally, and 76–87% of their gain
comes from places that were already lit getting brighter rather than new areas being lit. The evidence fits a recovery
in what households and businesses could afford, helped by falling fuel and food prices and cheaper solar and LED
lighting, which official GDP may understate. It does not show that GDP grew by that much, or that people are better off.

## 1. Introduction

After August 2021 Afghanistan lost most of its foreign aid, its central bank reserves were frozen, and many statistical
series stopped or became hard to verify. Satellite measurements of light at night offer an independent signal:
they are collected the same way every night, everywhere, regardless of who governs the ground below.

Night lights have well-known limits as an economic measure. They respond to electricity supply as much as to income,
they miss economic activity that happens in daylight or in the dark, and they are noisy in poor, dim countries. This
paper therefore asks a narrow question carefully: **how has the light emitted by Afghanistan's settled areas changed
since the takeover, where, and what explains it?** We report every estimate with an interval, on two satellites, and
we test the leading explanations against independent data on GDP, electricity and prices.

Section 2 describes the data and method, Section 3 the national and provincial results, Section 4 the comparison with
GDP, Section 5 the tests of why light outgrew GDP, and Section 6 the limitations.

## 2. Data and method

### 2.1 Night-light data

We use NASA Black Marble daily night lights, Collection 2, from Suomi NPP (`VNP46A2`, from 2012) and NOAA-20
(`VJ146A2`, usable from September 2019), accessed through Google Earth Engine. The band is `DNB_BRDF_Corrected_NTL`
(nW/cm²/sr), which is corrected for moonlight and atmospheric effects. We do not use the gap-filled band, because it
copies earlier nights into gaps and would hide sudden changes such as August 2021. NASA's monthly product (VNP46A3) is
not in Earth Engine, so we build monthly composites from the daily data, which also lets us set every filter.

**Cleaning.** A pixel-night counts only if the mandatory quality flag is 0 or 1, the cloud mask is clear or probably
clear, and the snow flag is 0 (snow reflects city light and makes winters look brighter). Each pixel's monthly value is
the median of its valid nights and needs at least three of them. A province-month is flagged as low coverage when fewer
than 80% of its pixels have a value; flagged months are kept in the tables but excluded from comparisons.

### 2.2 Airglow correction

Every pixel carries a faint dark-sky background, mostly airglow, that follows the 11-year solar cycle. Measured over
uninhabited desert (two reference boxes, GHSL "very low density rural" pixels only), it fell from about 0.30
nW/cm²/sr in 2012 to 0.06 in 2020 and rose to about 0.37 in 2023. Because the baseline year sits at the solar minimum,
uncorrected data make every province appear 80–180% brighter. We subtract each month's desert background, measured
separately for each satellite, from every value before any comparison.

### 2.3 Settled areas

Most of Afghanistan is dark, so a province-wide average is dominated by noise and background. We therefore measure only
**settled pixels**: VIIRS pixels at least 5% covered by buildings in the GHSL 2020 built-up surface (JRC, 100 m). The
mask is fixed, predates the study period, and is derived from buildings rather than lights, so it cannot be biased by
the changes we measure. Results at 2% and 10% thresholds are reported as sensitivity checks and differ little. Province
boundaries are from geoBoundaries (gbOpen ADM1, 34 provinces).

### 2.4 Comparison and uncertainty

We compare a baseline year, **August 2020–July 2021**, with the latest twelve months, **November 2025–October 2026**.
Only calendar months clean in both windows are paired, so seasonality cancels; a province needs at least nine paired
months. A percentage change is reported only when the baseline signal is at least 0.1 nW/cm²/sr (about twice the
month-to-month noise). Intervals are 95% bootstrap intervals over the paired months. Next to every percentage we
report the absolute change in light, so that dim provinces with large percentages do not dominate the story.

### 2.5 Two satellites and the category rule

Each province is measured twice, independently, with the same pipeline on both satellites. A province is classed as
**measurably brighter** only when both satellites' 95% intervals lie entirely above zero, **measurably darker** when
both lie below zero, **no clear change** otherwise (including disagreement), and **not measurable** when it has fewer
than 20 settled pixels, fewer than nine paired clean months, or too faint a baseline on either satellite.

The two VIIRS instruments are calibrated separately and can drift. We estimate drift from the trend in the monthly
ratio of national settled light (Suomi NPP / NOAA-20) over the same pixels, 2019–2026, and check it against the lit
cores of three mature cities outside Afghanistan (Tashkent, Mashhad and Dushanbe).

## 3. Results

### 3.1 National

Settled light in November 2025–October 2026 was **+24.2%** above the baseline on Suomi NPP (95% interval +19.6% to
+30.7%) and **+15.8%** on NOAA-20 (+10.4% to +22.8%). The two instruments drift apart by about **1.6% a year** (95%
interval 0.5–2.6%), which adds up to about 8.5 points over the 5.25 years between the two windows. That explains the gap
between them, but not the rise itself, which both show. The city cores outside Afghanistan show the same relative
drift, and central Tashkent is flat on both satellites (+0.8% and −4.4%), so there is no sign of a shared upward drift.
We treat +16% as the conservative estimate and +24% as the upper end.

### 3.2 Provinces

Of 34 provinces, **25 are measurably brighter**, **1 is measurably darker**, **4 show no clear change** and **4 are
not measurable** (Figure 1).

![Figure 1. Change in settled light by province, both satellites. Categories require both satellites' 95% intervals to agree.](../docs/figures/provinces_change_map_settled.png)

The largest percentage gains are in provinces that started very dim: Ghazni (+292% Suomi NPP / +257% NOAA-20),
Badakhshan (+264% / +255%) and Khost (+257% / +235%). Most of the light actually added comes from a few cities.
**Herat** (+111% / +96%) supplies **32%** of the net national gain and **Balkh** (+56% / +47%) **24%**; Kunduz, Nimruz and
Nangarhar add about 10% each (Figure 2).

**Parwan** is the only province measurably darker: **−87% / −88%**. Its settled light was dominated by Bagram airbase,
whose lights went out in 2021; this is the largest single change in absolute terms. **Kabul** shows no clear change
(+3% / −3%), as do Wardak, Kandahar and Zabul. Bamyan, Daykundi, Nuristan and Panjshir have too few settled pixels to
measure.

![Figure 2. Percentage and absolute change in settled light by province, both satellites.](../docs/figures/provinces_change_bars_settled.png)

### 3.3 Timing: Herat and Balkh

Herat's settled light drifted down from about 5.1 nW/cm²/sr in 2012 to a flat 3.4–3.7 in 2016–2020. It started to rise
in 2021, then climbed steeply and steadily from mid-2022 to 8.7 in 2025, about 24% a year from 2022 to 2025 on both
satellites. Balkh declined slowly before 2021, dipped about 15% in the year after the takeover to a trough in mid-2022,
then grew about 18–20% a year to 3.5 in 2025 (Figure 3). In both cities this is sustained growth over several years,
not a jump on one date. Kabul and Balkh fell about 20–23% (12-month mean) after the takeover while Herat barely dipped;
Kabul was the slowest to recover and is now back to its 2020 level.

![Figure 3. Monthly settled light in Herat and Balkh, both satellites.](../docs/figures/herat_balkh_monthly.png)

### 3.4 Power cuts as a check

We collected 14 documented power-import cuts and grid outages from 2016 to 2026, each from a news source we opened and
checked. Most lasted hours to days and leave no trace in monthly medians, as intended. Outages lasting weeks do show up
as clear dips (more than two standard deviations below the province's normal): Kabul −17% and Baghlan −32% in February
2016, when the Uzbek line was cut for about a month, and Parwan −59% / −67% in April 2022, when pylons were bombed. The
series therefore responds to real, sustained changes in supply, but cannot date short outages.

## 4. Light and GDP

We compare annual settled light with World Bank GDP in constant 2015 US$, indexed to 2020 = 100 (Figure 4).

![Figure 4. Annual settled light (both satellites) and GDP, index 2020 = 100.](../docs/figures/gdp_vs_light.png)

**Before 2021 there is no stable link.** From 2013 to 2020 the correlation is r = −0.63 in levels (n = 8) and −0.28 in
yearly growth (n = 7). Light fell in 2013–2015 while GDP grew; most of that fall was in Kandahar, Helmand, Kabul,
Herat and Parwan, where the large international bases were, so it most likely reflects the military drawdown. With so
few points, none of these correlations is reliable.

**From 2020 to 2022 the two moved together:** GDP −26%, light −28% (Suomi NPP) and −30% (NOAA-20).

**After 2022 they split:** from 2022 to 2024 GDP rose 4% but light rose 35% and 39%. By 2024 light was back near its
2020 level (−3%), while GDP was still 23% below it. Light rose a further 11–19% in 2025.

## 5. Why did light outgrow GDP?

We tested five explanations against independent data (Table 1).

| Explanation | Evidence | Verdict |
|---|---|---|
| More grid electricity (imports) | Total supply 2022→2024 −0.3%, net imports −0.9%, domestic generation +3% (Ember). Supply *rose* 8% in 2020→2022 while light fell 28%. | **No.** Supply and light move in opposite directions in both periods. |
| New areas lit (expansion) | In Herat and Balkh, newly lit pixels give 15–29% of the gain, on both satellites and at thresholds of 0.5, 1 and 2 nW/cm²/sr; 105–158 km² newly lit per province, 78–98% of it outside the 2020 built-up map. In Kabul all growth is at the edges; the lit core is flat or dimmer. | **Partly.** A minority share, the main story only in Kabul. |
| Already-lit places brighter (intensification) | 76–87% of the Herat and Balkh gain comes from pixels lit before 2021. | **Yes, the largest share.** |
| Cheaper fuel and food | WFP retail diesel peaked at about 3–3.4× its 2020 level in mid-2022, then fell about 45% by 2024; wheat flour rose 50–100% and returned to near 2020 levels in 2023. Light bottomed around the price peak. Correlation of 12-month changes in light and prices: −0.56 to −0.85 in Herat, Mazar and Kabul. | **Consistent, not proven.** |
| Off-grid solar and LEDs | Press reports of booming solar sales in Kabul (Xinhua via The Star, 2 Aug 2026); no import or survey data after 2021. Ember's grid solar is tiny (0.07→0.11 TWh). | **Plausible, unmeasured.** |

*Table 1. Tests of why light rose faster than GDP after 2022. Sources: Ember Yearly Electricity Data via Our World in
Data; WFP food prices via HDX; NASA Black Marble; GHSL.*

![Figure 5. Grid electricity supply, imports and settled light, index 2020 = 100.](../docs/figures/supply_vs_light.png)

![Figure 6. WFP diesel and wheat-flour prices against settled light, Herat, Mazar-i-Sharif and Kabul.](../docs/figures/prices_vs_light.png)

The pattern that best fits the evidence is that **the same lit places got brighter without more grid electricity**.
The fall of 2020–2022 fits a price and income shock rather than a power shortage: grid supply rose while light fell, and
light bottomed when prices peaked. The rebound began as prices normalised in 2023 and continued through 2025–26 while
grid supply stayed flat. Cheaper diesel allows more generator use; lower food prices free income for other spending;
solar panels and LED lamps give more light per unit of energy and do not appear in grid statistics. A recovery that
official GDP understates is possible, and fits the price evidence, but light alone cannot prove it.

The price link is not mechanical. The correlations come from a single shared shock and recovery rather than many
independent episodes, and diesel prices rose again in 2026 (+30–50%) while light kept growing.

## 6. Limitations

- **Light is not GDP.** It reflects electricity, much of it imported, the spread of cheap LED and solar lighting, and
  night-time activity. Its relationship with GDP was unstable even before 2021.
- **Light is not welfare.** Brighter cities say nothing about incomes, prices, food security or how gains are shared.
- **The size of the change is uncertain.** The two satellites differ by about 8 points because of calibration drift; the
  airglow correction and the 5% built-up threshold are modelling choices. Results move little across 2%, 5% and 10%
  thresholds and across the two desert reference areas, but other reasonable choices exist.
- **Rural and dim places are invisible.** Four provinces and almost all villages are below what these satellites resolve.
- **Who produces the extra light is unknown.** Generators, rooftop solar, LED streetlights and longer business hours
  look the same from space. We found no post-2021 data on solar or generator imports.
- **Official supply data are thin.** Ember's figures for Afghanistan are annual, partly estimated and end in 2024.
- **Security is untested.** The largest percentage gains are in provinces that were conflict-affected before 2021
  (Ghazni, Khost, Logar, Paktia, Helmand), which fits more night-time activity once fighting stopped, but we have not
  tested this.
- **Few years for GDP.** At most eight pre-2021 years, so the GDP correlations are fragile.

## 7. Conclusion

Measured the same way by two independent satellites, light from Afghanistan's settled areas fell in 2021–22 and is
now about 16–24% above its pre-takeover level. The gain is widespread (25 of 30 measurable provinces) but concentrated
in Herat and Mazar-i-Sharif, and comes mostly from already-lit places getting brighter. It happened without more grid
electricity and alongside falling fuel and food prices. Whether it reflects a real economic recovery that GDP
understates, or simply cheaper light, cannot be settled with light data alone. Household surveys, solar and generator
import data, and monthly electricity statistics would be the most useful next sources.

## Data and code availability

All code, configuration and processed tables are at <https://github.com/janmojebrz/afghanistan-from-space>, tag
`analysis-v1`. The repository's Methods & Data page lists every source with licence and access date and offers the
tables as CSV downloads. Earth Engine use for the full analysis was within the free noncommercial tier.

## References

- NASA Black Marble VNP46A2 and VJ146A2, Collection 2. Google Earth Engine catalog:
  <https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VNP46A2>,
  <https://developers.google.com/earth-engine/datasets/catalog/NASA_VIIRS_002_VJ146A2>.
- European Commission JRC. GHSL built-up surface and Degree of Urbanisation, epoch 2020, release P2023A (CC BY 4.0).
- geoBoundaries gbOpen, Afghanistan ADM1, build 2 Nov 2026. <https://www.geoboundaries.org/>.
- World Bank. World Development Indicators, NY.GDP.MKTP.KD, Afghanistan (updated 11 Nov 2026).
- Ember. Yearly Electricity Data, via Our World in Data energy dataset (downloaded 30 Nov 2026).
- World Food Programme. Food prices for Afghanistan, via HDX (updated 29 Nov 2026).
- News Central Asia (citing DABS), 9 May 2024; Jamestown Foundation, 28 Oct 2025; Xinhua via The Star, 2 Aug 2026.
- Power-cut reports: 14 sources listed in `data/raw/events/power_events.csv`.
