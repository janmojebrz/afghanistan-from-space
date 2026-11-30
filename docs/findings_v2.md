# Afghanistan from Space: findings v2

*30 November 2026. This updates [findings v1](findings_v1.md) with tests of why light grew much faster than GDP after 2022. Code: `scripts/explain_growth.py` and `scripts/decompose_growth.py`. Method: [README](../README.md).*

## Revised headline

Light from Afghanistan's settled areas is now **about 16–24% above the year before the takeover**: +16% on NOAA-20 and +24% on Suomi NPP. The path matters:

- **2020→2022: a deep fall.** Light fell 28–30%, and GDP fell 26%.
- **2022→2024: a fast rebound in light only.** Light rose 35–39%, GDP rose 4%, and grid electricity supply was flat. Light kept rising in 2025 (+11–19%).

The evidence points to **the same lit places getting brighter, without more grid electricity**. Most likely reasons are cheaper fuel and lighting and a recovery in what people could afford, which official GDP may understate. New lit areas add a smaller share. More imported power does not explain it.

## Testing the explanations

| Explanation | What we found | Supports it? |
|---|---|---|
| **More grid electricity (imports)** | Total supply 2022→2024: **−0.3%**. Net imports: **−0.9%**. Domestic generation: +3% (Ember via Our World in Data). DABS reported 5.76 TWh imported in 1402 (2023/24), in line with Ember's 6.2 TWh for 2023. Supply did rise 8% in 2020→2022, while light *fell* 28%. | **No.** The two move in opposite directions in both periods. |
| **Expansion (dark places newly lit)** | In Herat and Balkh, newly lit pixels account for **15–29%** of the gain in lit pixels, on both satellites and at all three thresholds (0.5, 1 and 2 nW/cm²/sr). That is 105–158 km² newly lit per province, and 78–98% of it lies outside the 2020 built-up map: new construction. In Kabul all the growth is at the edges (+46 to +61), while the existing lit core was flat (+66, Suomi NPP) or dimmer (−238, NOAA-20). | **Partly:** a minority share, the main story only in Kabul. |
| **Intensification (already-lit places brighter)** | **76–87%** of the Herat and Balkh gain comes from pixels that were already lit before 2021. | **Yes: the largest share.** Consistent across satellites and thresholds. |
| **Cheaper fuel and food (affordability)** | WFP retail prices: diesel peaked at about 3–3.4× its May–Dec 2020 level in mid-2022, then fell about 45% by 2024. Wheat flour rose 50–100%, then fell back to near or below 2020 levels in 2023. Light bottomed in mid-to-late 2022, around the price peak, and recovered as prices fell. The correlation of 12-month changes in light and prices is **−0.56 to −0.85** in Herat, Mazar and Kabul (both satellites). | **Consistent, not proven.** Cheaper diesel means more generator use; lower food prices free up income. But many shocks hit at the same time, and these are correlations over about five years. |
| **Off-grid solar and LED lighting** | Xinhua (via The Star, 2 Aug 2026) reports booming solar sales in Kabul, with "hundreds of containers" a season. Ember's grid-solar figure is tiny (0.07→0.11 TWh). We found no import or household-survey numbers after 2021. | **Plausible, unmeasured.** Solar lamps and LEDs give more light per kWh and would not appear in grid data. |
| **GDP understates the recovery** | GDP rose +4% in 2022→2024 while prices fell sharply and light rose 35%+. We cannot test this directly. | **Possible.** It fits the price evidence, but light alone cannot prove it. |

![Supply vs light](figures/supply_vs_light.png)

![Prices vs light](figures/prices_vs_light.png)

## The 2020–22 fall vs the post-2022 split

- **The fall (2020→2022)** fits a price and income shock rather than a power shortage: grid supply rose 8% while light fell about 29%. Prices doubled or tripled after Aug 2021, and light bottomed around the price peak. Kabul and Balkh fell about 20–23% (12-month mean), while Herat barely dipped. Kabul was the slowest to recover: it is now back to its 2020 level, with new suburbs lit and the core no brighter.
- **The rebound (2022→)** is led by Herat (settled light +111% on Suomi NPP, +96% on NOAA-20 vs the pre-takeover year) and Balkh (+56% / +47%), mostly from existing lit areas getting brighter, with a minority from new building on the edges. It began as prices normalised in 2023 and continued through 2025–26 while grid supply stayed flat.

## What remains unknown

- **Who is producing the extra light.** Generators, rooftop solar, LED streetlights and longer business hours all look the same from space. We have no post-2021 data on solar or generator imports.
- **Whether official supply data are reliable.** Ember's Afghanistan figures are annual, partly estimated and end in 2024. We found no DABS monthly or per-country import series to test them. Per-country volumes exist only as scattered press figures, such as Uzbekistan's 1.82 TWh in 2023 (Jamestown).
- **Whether GDP is undercounted, and by how much.** Light gains could reflect cheaper lighting rather than more income.
- **Security as a driver.** The biggest percentage gains are in provinces that were conflict-affected before 2021 (Ghazni, Khost, Logar, Paktia, Helmand), which fits more activity at night once fighting stopped. We have not tested this.
- **Causality in the price link.** The −0.6 to −0.85 correlations come from one shared shock and recovery, not from many independent episodes. Diesel prices rose again in 2026 (+30–50%) while light kept growing, so the link is not mechanical.

*New data: Ember Yearly Electricity Data via Our World in Data (downloaded 30 Nov 2026); WFP food prices via HDX (`wfp_food_prices_afg.csv`, updated 29 Nov 2026; markets Hirat, Kabul, Mazar→Balkh); press figures checked on the source page (nCa citing DABS, 9 May 2024; Jamestown, 28 Oct 2025; Xinhua via The Star, 2 Aug 2026). Earth Engine use for this step: about 2.5 EECU-hours.*
