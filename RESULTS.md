# Results

Every number here was measured, with the command that produced it.

## Stage 1: the database

<!-- stage1:start -->
Produced by `uv run python -m mandiwatch.build`.

### Rows kept and rejected

| Source | Rows kept | Rows rejected | From | To | Places |
| --- | --- | --- | --- | --- | --- |
| city | 75,740 | 2,087 | 2015-01-01 | 2023-07-01 | 163 cities |
| mandi | 1,495,365 | 7,606 | 2015-01-01 | 2026-12-25 | 274 mandis |
| retail | 849,141 | 15,139 | 2015-01-01 | 2023-11-03 | 34 states |
| wholesale | 899,235 | 17,065 | 2015-01-01 | 2024-08-28 | 34 states |

### Why rows were rejected

| Source | Reason | Rows | Share of source |
| --- | --- | --- | --- |
| city | not_a_city | 2,087 | 2.68% |
| mandi | conflicting_duplicate | 2,376 | 0.16% |
| mandi | other_product | 2,330 | 0.16% |
| mandi | duplicate | 2,115 | 0.14% |
| mandi | min_modal_max_order | 445 | 0.03% |
| mandi | price_too_low | 294 | 0.02% |
| mandi | jump_over_10x | 46 | 0.00% |
| retail | missing_price | 15,139 | 1.75% |
| wholesale | missing_price | 17,057 | 1.86% |
| wholesale | jump_over_10x | 8 | 0.00% |

### Kinds rejected as another product

Rupees per kg. `seeds/other_product.csv` lists them.

| Mandi | Commodity | Rejected kind | Days with both kinds | Days it is dearer | Its typical price | Typical price of the rest | Year it is dearer least often |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Chala | onion | Onion | 2,273 | 95% | 51.2 | 25.0 | 74% in 2015 |

### Rows left out because they are outside the project's scope

| Rows | Loaded | Used | Left out |
| --- | --- | --- | --- |
| City file: other items, wholesale prices, or before 2015 | 216,151 | 77,827 | 138,324 |
| Kaggle: other mandis and commodities | 48,229,507 | 1,421,462 | 46,808,045 |
| Mandi, own download: before 2015, or a day Kaggle already has | 2,358,397 | 81,509 | 2,276,888 |

### Mandis that may have been renamed

A listed mandi stopped, and within 60 days a name that is not listed started in the same district for the same food. Nothing proves they are one mandi, so they are not joined. An empty table means there are none.

| Commodity | Listed mandi | Last price | New name | First price | Days reported |
| --- | --- | --- | --- | --- | --- |
| tomato | Mandi (Mandi) | 2025-11-01 | SMY Dhanotu | 2025-12-03 | 43 |
| tomato | Mandi (Mandi) | 2025-11-01 | PMY Kangni Mandi | 2025-12-06 | 34 |
| tomato | Mandi (Mandi) | 2025-11-01 | SMY Jogindernagar | 2025-12-08 | 36 |
| tomato | Mandi (Mandi) | 2025-11-01 | SMY Takoli | 2025-12-11 | 38 |
| tomato | Shimla | 2025-11-03 | SMY Rohroo | 2025-12-16 | 31 |
| onion | Dhamnod | 2023-12-20 | Badnawar | 2023-12-27 | 410 |
| onion | Mandi (Mandi) | 2025-10-31 | SMY Dhanotu | 2025-12-03 | 33 |
| onion | Mandi (Mandi) | 2025-10-31 | SMY Jogindernagar | 2025-12-04 | 30 |
| onion | Mandi (Mandi) | 2025-10-31 | SMY Takoli | 2025-12-07 | 39 |
| onion | Sanwer | 2023-12-20 | Indore | 2023-12-21 | 625 |
| potato | Mandi (Mandi) | 2025-11-03 | SMY Jogindernagar | 2025-12-06 | 32 |
| potato | Mandi (Mandi) | 2025-11-03 | PMY Kangni Mandi | 2025-12-08 | 44 |
| potato | Mandi (Mandi) | 2025-11-03 | SMY Takoli | 2025-12-08 | 41 |
| potato | Sanwer | 2023-12-20 | Indore | 2023-12-21 | 490 |

### Quality checks

| Check | Bad rows |
| --- | --- |
| empty_tables | 0 |
| price_not_positive | 0 |
| min_modal_max_order | 0 |
| unknown_date | 0 |
| unknown_commodity | 0 |
| unknown_place | 0 |
| repeated_mandi_rows | 0 |
| lost_rows | 0 |

### Gaps

A gap is 5 or more missing days in a row for one commodity in one place, or any missing month for cities. Missing days stay missing. A series that stops early has no gap at its end, because no later price closes it.

| Source | Gaps | Series with a gap or more | Median length | Longest |
| --- | --- | --- | --- | --- |
| city | 1,610 | 600 of 1463 | 1 | 94 |
| mandi | 21,288 | 553 of 564 | 7 | 3,409 |
| retail | 5,494 | 339 of 339 | 7 | 1,046 |
| wholesale | 5,352 | 339 of 339 | 7 | 2,756 |

The 3 gaps per source that cost the most days across all series:

| Source | From | To | Length | Series |
| --- | --- | --- | --- | --- |
| city | 2019-02 | 2019-05 | 4 months | 349 |
| city | 2019-02 | 2019-06 | 5 months | 115 |
| city | 2015-07 | 2022-04 | 82 months | 7 |
| mandi | 2016-08-03 | 2025-12-02 | 3409 days | 1 |
| mandi | 2018-10-28 | 2025-12-14 | 2605 days | 1 |
| mandi | 2015-12-23 | 2023-01-11 | 2577 days | 1 |
| retail | 2015-01-22 | 2017-12-02 | 1046 days | 21 |
| retail | 2019-12-20 | 2022-01-12 | 755 days | 10 |
| retail | 2015-01-22 | 2017-01-03 | 713 days | 9 |
| wholesale | 2023-03-27 | 2023-08-06 | 133 days | 324 |
| wholesale | 2015-02-18 | 2022-08-15 | 2736 days | 8 |
| wholesale | 2015-02-18 | 2017-01-05 | 688 days | 9 |

### Shop price above wholesale price, with and without suspect days

The median markup over all states and days that have both prices. A suspect day is one when the two prices do not fit together across the country (`sql/25_day_check.sql`).

| Commodity | Days | Suspect days | Markup, all days | Markup, without suspect days |
| --- | --- | --- | --- | --- |
| tomato | 2,937 | 110 | 30.0% | 30.4% |
| onion | 2,937 | 90 | 28.0% | 28.6% |
| potato | 2,937 | 11 | 32.0% | 32.0% |
| rice | 2,937 | 9 | 12.1% | 12.1% |
| wheat | 2,937 | 9 | 12.1% | 12.1% |
| tur | 2,937 | 24 | 8.8% | 8.9% |
| moong | 2,937 | 12 | 9.3% | 9.3% |
| urad | 2,937 | 27 | 9.1% | 9.1% |
| masoor | 2,937 | 11 | 10.1% | 10.1% |
| gram | 2,937 | 19 | 10.5% | 10.5% |

### Other counts

| What | Count |
| --- | --- |
| Mandi days built from more than one variety or grade | 111,032 |
| All mandi days | 1,360,709 |
| Mandi series that stop before September 2025, out of 564 | 95 |
| Kept daily prices over 10 times, or under a tenth of, the median of the 7 kept before | 10 |

### Kaggle copy against our own mandi download

Different rows only, for the same mandis and commodities. Our download lost rows between pages, so extra rows in Kaggle are expected.

| Year | Our rows | Also in Kaggle | Missing from Kaggle | Extra in Kaggle |
| --- | --- | --- | --- | --- |
| 2015 | 120,476 | 120,476 | 0 | 3,148 |
| 2016 | 132,011 | 132,011 | 0 | 3,472 |
| 2017 | 141,566 | 141,566 | 0 | 3,833 |
| 2018 | 140,788 | 140,788 | 0 | 4,333 |
| 2019 | 137,250 | 137,250 | 0 | 4,350 |
| 2020 | 111,843 | 111,843 | 0 | 2,416 |
| 2021 | 115,845 | 115,845 | 0 | 2,863 |
| 2022 | 137,418 | 137,418 | 0 | 3,934 |
| 2023 | 127,881 | 127,881 | 0 | 3,701 |
| 2024 | 115,154 | 114,339 | 815 | 3,205 |
| 2025 | 109,679 | 95,751 | 13,928 | 2,591 |
| 2026 | 22,864 | 6,592 | 16,272 | 1,787 |
<!-- stage1:end -->

### What the rejected rows showed

These notes describe the build of 26 Dec 2026. I read a sample of rejected rows for each reason (`rejected_rows` joined to the staging tables).

- **City, 2.68% rejected.** All 2,087 rows are for five zones and the national average, which the
  file lists as if they were cities. No real city lost a row.
- **State prices, 1.75% and 1.86%.** These are blank prices in the source, not wrong ones. The
  other 8 wholesale rejects are tomato at 71 to 140 rupees per kg after a week of far lower prices.
- **Mandi, conflicting prices.** All 2,376 come from our own download, from October 2025 on. The
  Kaggle copy has none.
- **Mandi, wrong order.** The sample was mostly wheat and gram in Madhya Pradesh in 2024, with a
  typical price just outside the day's lowest and highest.
- **Mandi, too low.** 294 prices are under 0.5 rupees per kg, a limit chosen by judgement. 204 are
  tomato in Patti, which fell to 0.0001 in late 2026 while other Punjab mandis were near 22. The
  jump rule had missed them because each day was close to the day before. Before this rule, 205 of
  the 294 were kept, and 9 good Patti prices of 15 to 36 were rejected as jumps.
- **Mandi, other product.** 2,330 onion rows at Chala, the mandi matched to Thiruvananthapuram. It
  lists "Big" onions near 25 rupees and a second kind near 51, dearer on 95% of the days with both.
  2015 is weaker, at 74%. It is probably shallots; the source does not say. Mixing them put the
  mandi price at 122% of the city's shop price. The rule is a list, `seeds/other_product.csv`, with one entry.
  Other mandis that mix varieties were not reviewed.
- **Mandi, jumps over 10 times.** 46 rows. Many are unit mistakes in the other direction, such as
  gram at 488 in Amarawati when nearby days were 48.
- **10 kept prices still jump over 10 times.** 7 are in two Jodhpur markets in 2015 and 3 are
  wholesale tomato in January 2015. The rule accepts a new level once it lasts.
- **Doubtful prices still kept.** 38 Patti tomato prices from 1 May to 13 June 2026 sit in the slide.
  5 mandi prices are over 200 rupees per kg, 3 of them rice in Najafgarh in November 2025.

## Stage 2: the dashboard tables

<!-- stage2:start -->
Produced by `uv run python -m mandiwatch.build`.

### Page 1: mandi price as a share of the shop price, by city

The median over city-months with at least 5 mandi days. An own mandi is in the city. Otherwise a mandi in the same district stands in.

| Commodity | All matches | Own mandi only | Cities | Cities with own mandi | City-months | City-months with the mandi above the shop |
| --- | --- | --- | --- | --- | --- | --- |
| tomato | 55.7% | 50.8% | 37 | 25 | 3,173 | 6.6% |
| onion | 59.9% | 56.9% | 38 | 28 | 3,194 | 3.8% |
| potato | 58.0% | 55.0% | 40 | 27 | 3,613 | 4.0% |
| rice | 89.2% | 88.8% | 12 | 7 | 961 | 26.6% |
| wheat | 86.3% | 86.9% | 16 | 13 | 1,451 | 6.5% |

### Page 1: Does the mandi share hold in every year?

The same share of the shop price, all matches, year by year.

| Commodity | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tomato | 58% | 51% | 55% | 53% | 59% | 59% | 55% | 56% | 51% |
| onion | 65% | 53% | 63% | 58% | 63% | 60% | 64% | 56% | 55% |
| potato | 54% | 60% | 44% | 65% | 56% | 67% | 56% | 60% | 52% |
| rice | 100% | 103% | 93% | 88% | 89% | 89% | 82% | 79% | 77% |
| wheat | 89% | 91% | 87% | 89% | 88% | 83% | 81% | 83% | 83% |

### Page 1: wholesale price as a share of the shop price, by state

| Commodity | All days | Without suspect days | States | State-months |
| --- | --- | --- | --- | --- |
| tomato | 78.1% | 77.9% | 34 | 3,042 |
| onion | 78.9% | 78.6% | 34 | 3,090 |
| potato | 75.8% | 75.7% | 34 | 3,096 |
| rice | 89.4% | 89.4% | 34 | 3,110 |
| wheat | 89.3% | 89.3% | 33 | 2,785 |
| tur | 92.1% | 92.0% | 34 | 3,027 |
| moong | 91.7% | 91.7% | 34 | 3,095 |
| urad | 91.9% | 91.9% | 34 | 3,070 |
| masoor | 91.0% | 91.0% | 34 | 3,101 |
| gram | 90.7% | 90.7% | 34 | 3,076 |

### Page 1: all three prices on the same days

| Commodity | Mandi, share of shop | Wholesale, share of shop | States | State-months |
| --- | --- | --- | --- | --- |
| tomato | 54.6% | 75.9% | 18 | 1,700 |
| onion | 60.0% | 77.4% | 18 | 1,715 |
| potato | 57.5% | 73.9% | 19 | 1,810 |
| rice | 91.0% | 88.9% | 14 | 801 |
| wheat | 84.9% | 89.3% | 10 | 821 |

### Page 1: how much of the gap comes after wholesale

The rupees between the wholesale and shop price, as a share of the rupees between the mandi and shop price. Rice and wheat are left out: their mandi and wholesale prices are too close to split the gap.

| Commodity | All years | 2015 to 2018 | 2019 to 2023 |
| --- | --- | --- | --- |
| tomato | 68% | 62% | 72% |
| onion | 64% | 67% | 62% |
| potato | 68% | 65% | 71% |

The answer depends on the method and the state. In some state-months the mandi price is above the wholesale price, which pushes the share up.

| Commodity | Only months with wholesale above the mandi | The middle state | States under half | State-months with the mandi above wholesale |
| --- | --- | --- | --- | --- |
| tomato | 48% | 63% | 7 of 18 | 29% |
| onion | 49% | 61% | 6 of 18 | 26% |
| potato | 55% | 68% | 5 of 19 | 26% |

The share after wholesale, state by state. Over 100% means the mandi price is above the wholesale price.

| State | Tomato | Onion | Potato |
| --- | --- | --- | --- |
| Chandigarh | 49% | 60% | 62% |
| Delhi | 109% | 111% | 99% |
| Goa | none | 46% | 51% |
| Gujarat | 40% | 42% | 51% |
| Haryana | 45% | 50% | 49% |
| Himachal Pradesh | 57% | 61% | 68% |
| Jharkhand | 844% | 289% | 653% |
| Karnataka | 44% | 36% | 46% |
| Kerala | 99% | 77% | 71% |
| Madhya Pradesh | 37% | 36% | 43% |
| Maharashtra | 87% | 89% | 89% |
| Odisha | 129% | 140% | 302% |
| Punjab | 61% | 62% | 64% |
| Rajasthan | 75% | 88% | 80% |
| Telangana | 40% | 32% | 32% |
| Tripura | 667% | none | 343% |
| Uttar Pradesh | 70% | 74% | 80% |
| Uttarakhand | 35% | 47% | 42% |
| West Bengal | 66% | 74% | 73% |

### Page 2: how many days shops take to follow

The delay at which 14-day price changes match the shop's best. The range covers 90% of 1,000 resamples of the states. A score of 1 is a perfect match.

| Commodity | Compared with | Days | Range | Match score | Score on the same day |
| --- | --- | --- | --- | --- | --- |
| tomato | mandi | 11 | 9 to 12 | 0.63 | 0.40 |
| onion | mandi | 10 | 8 to 11 | 0.51 | 0.35 |
| potato | mandi | 12 | 9 to 13 | 0.35 | 0.26 |
| tomato | wholesale | 0 | 0 to 0 | 0.68 | 0.68 |
| onion | wholesale | 0 | 0 to 0 | 0.69 | 0.69 |
| potato | wholesale | 0 | 0 to 0 | 0.54 | 0.54 |

### Page 2: what shops do after a big move at the mandi

A big move is a mandi price 25% up, or 20% down, on 14 days earlier. Changes are medians, 42 days after the move is seen, against 14 days before it. The mandi price is lower than the shop price, so an equal change in rupees is a smaller percentage for the shop. The rupee columns are the fair measure of what is passed on. A move is used only if both prices are known on all 9 days that the chart shows.

| Commodity | Move | Mandi change | Shop change | Passed on by day 42, in percent | In rupees: by day 14 | By day 28 | By day 42 | Moves used | Moves found |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tomato | rise | +67% | +13% | 20% | 12% | 49% | 42% | 216 | 503 |
| tomato | fall | -42% | -15% | 35% | 21% | 53% | 55% | 245 | 533 |
| onion | rise | +44% | +18% | 42% | 35% | 76% | 71% | 173 | 397 |
| onion | fall | -29% | -9% | 30% | 17% | 44% | 50% | 143 | 346 |
| potato | rise | +38% | +10% | 27% | 22% | 30% | 61% | 121 | 292 |
| potato | fall | -27% | -9% | 34% | 11% | 48% | 54% | 106 | 274 |

### Page 2: how often shops rise after a jump at the mandi

How often the shop price rises over 5% within 4 weeks of a jump of 25% or more, and within any 4 weeks. This looks back at old prices. It is not a test on new ones.

| Commodity | Jumps | Shop rose after a jump | Shop rose in any 4 weeks | Shop did not rise at all after a jump |
| --- | --- | --- | --- | --- |
| tomato | 321 | 64% | 46% | 26% |
| onion | 259 | 72% | 39% | 18% |
| potato | 199 | 59% | 38% | 28% |

### Page 2: Would other limits change the answer?

Shares passed on are in rupees. The size of a move cannot change the days, so the days are tested by four settings: main, the two periods, and without suspect days.

| Setting | Commodity | Days after mandi | Range | Days after wholesale | Rise passed on by day 42 | Fall passed on by day 42 | Rises | Falls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| main | tomato | 11 | 9 to 12 | 0 | 42% | 55% | 216 | 245 |
| 2015 to 2018 | tomato | 10 | 9 to 11 | 0 | 40% | 63% | 65 | 86 |
| 2019 to 2023 | tomato | 11 | 9 to 12 | 0 | 63% | 46% | 144 | 157 |
| moves of 15% | tomato | 11 | 9 to 12 | 0 | 33% | 11% | 220 | 234 |
| moves of 35% | tomato | 11 | 9 to 12 | 0 | 70% | 62% | 195 | 224 |
| without suspect days | tomato | 11 | 10 to 12 | 0 | 42% | 59% | 178 | 197 |
| main | onion | 10 | 8 to 11 | 0 | 71% | 50% | 173 | 143 |
| 2015 to 2018 | onion | 11 | 8 to 13 | 0 | 65% | 30% | 65 | 51 |
| 2019 to 2023 | onion | 10 | 9 to 11 | 0 | 86% | 65% | 108 | 91 |
| moves of 15% | onion | 10 | 8 to 11 | 0 | 38% | 29% | 211 | 206 |
| moves of 35% | onion | 10 | 8 to 11 | 0 | 98% | 67% | 107 | 95 |
| without suspect days | onion | 11 | 9 to 11 | 0 | 54% | 56% | 143 | 108 |
| main | potato | 12 | 9 to 13 | 0 | 61% | 54% | 121 | 106 |
| 2015 to 2018 | potato | 13 | 5 to 22 | 0 | 27% | 63% | 42 | 33 |
| 2019 to 2023 | potato | 11 | 9 to 13 | 0 | 63% | 50% | 78 | 69 |
| moves of 15% | potato | 12 | 9 to 13 | 0 | 71% | 50% | 193 | 147 |
| moves of 35% | potato | 12 | 9 to 13 | 0 | 57% | 70% | 61 | 63 |
| without suspect days | potato | 14 | 9 to 14 | 0 | 62% | 47% | 119 | 102 |

### Page 3: the cheapest and dearest month of each food

100 is the average of the 12 months around it in the same place. A real season needs 10 points between the two months, and both to hold in at least 80% of years.

| Commodity | Cheapest month | Index | Years below normal | Dearest month | Index | Years above normal | Real season |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tomato | March | 62 | 7 of 7 | July | 140 | 6 of 7 | yes |
| onion | April | 72 | 6 of 6 | November | 124 | 6 of 6 | yes |
| potato | March | 82 | 7 of 7 | November | 112 | 7 of 7 | yes |
| rice | March | 100 | 5 of 7 | July | 100 | 4 of 7 | no |
| wheat | October | 99 | 4 of 6 | February | 101 | 5 of 7 | no |
| tur | June | 96 | 5 of 7 | October | 105 | 6 of 6 | no |
| moong | September | 97 | 5 of 6 | May | 102 | 5 of 6 | no |
| urad | July | 98 | 5 of 6 | November | 101 | 5 of 6 | no |
| masoor | March | 97 | 6 of 7 | September | 101 | 5 of 6 | no |
| gram | March | 98 | 6 of 8 | November | 102 | 7 of 8 | no |

### Page 3: how many cities share the season

Cities below normal in the food's cheapest month, and above normal in its dearest. Only foods with a real season.

| Commodity | Below normal, cheapest month | Above normal, dearest month |
| --- | --- | --- |
| tomato | 54 of 54 | 51 of 54 |
| onion | 54 of 54 | 54 of 54 |
| potato | 53 of 54 | 54 of 54 |
<!-- stage2:end -->

### How to read these numbers

These notes describe the run of 26 Dec 2026.

- **Steady: the mandi price of tomato, onion and potato is a little over half of the shop price.**
  By year it is 51% to 59% for tomato, 53% to 65% for onion and 44% to 67% for potato.
- **Not steady: how much of that gap comes after wholesale.** It is 64% to 68% with every month, but
  48% to 55% with only the months where wholesale is above the mandi, and it differs widely by state.
- **Steady: tomato, onion and potato have a season.** At least 51 of 54 cities agree on each month.
- **Steady: shops follow the mandi by 10 to 14 days.** All four settings that can change it agree. Potato is the least
  certain, with a weak match (0.35) and a wide range in 2015 to 2018.
- **Steady: government wholesale and shop prices move on the same day.** The same department
  reports both, so this may say more about reporting than about trade.
- **Not steady: how much is passed on.** In rupees it is 42% to 71% by day 42 with the main limits,
  but 11% to 98% across all settings. It is not used as a headline.
- **Not steady: "shops raise prices fast and cut them slowly".** All three foods change sides
  between settings. For onion a rise is passed on more in five of the six.
- **Rice is weak on page 1.** Its mandi price is above the shop price in 26.6% of city-months, so
  the varieties probably differ. Its share also falls from 100% in 2015 to 77% in 2023.
- **None of this is what farmers receive.** A mandi price is what a buyer paid at the market.

## Stage 3: the price-jump forecast

A jump is a rise of over 30% above the last 7 days' average within 14 days, seen in the middle of
3 reports in a row. Commands, in order:

- `uv run python -m mandiwatch.build`: the table the methods learn from
- `uv run python -m mandiwatch.rain`: daily rain, needed by `--rain`
- `uv run python -m mandiwatch.evaluate --practice`, then `--ranges` and `--rain`: practice scores
- `uv run --group ready_made python -m mandiwatch.evaluate --ready-made`: adds Chronos-3. Run it
  after `--practice` and before `--ranges`
- `uv run --group ready_made python -m mandiwatch.final --run`: the final test
- `uv run python -m mandiwatch.final --report`: writes the tables below from the saved scores

<!-- stage3:start -->
### Final test: the period no model had seen

This test was run once. Code version `a23e350`, started 2026-12-30T18:43.

80 Mondays, 01 Jan 2024 to 07 Jul 2025. Every method is scored on the same rows. The numbers in brackets are 90% ranges, from drawing the 4-week blocks again at random 1,000 times. PR-AUC goes from 0 to 1, higher is better, and guessing scores the share of rows with a jump.

#### PR-AUC for jumps over 30%, all days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.262 (2,021 rows) | 0.078 (2,039 rows) | 0.045 (2,068 rows) |
| Price rose in the last 14 days | 0.361 (0.240 to 0.478) | 0.093 (0.046 to 0.157) | 0.068 (0.028 to 0.119) |
| Price is above this week's average | 0.484 (0.384 to 0.570) | 0.201 (0.137 to 0.292) | 0.126 (0.059 to 0.203) |
| Same date last year | 0.339 (0.217 to 0.447) | 0.091 (0.057 to 0.145) | 0.109 (0.058 to 0.152) |
| Month and mandi averages | 0.460 (0.365 to 0.536) | 0.123 (0.075 to 0.230) | 0.104 (0.053 to 0.162) |
| SARIMAX | 0.503 (0.396 to 0.601) | 0.168 (0.108 to 0.259) | 0.129 (0.053 to 0.215) |
| Logistic regression | 0.602 (0.488 to 0.694) | 0.223 (0.139 to 0.359) | 0.279 (0.207 to 0.357) |
| Chronos-3 (ready-made) | 0.495 (0.380 to 0.604) | 0.339 (0.275 to 0.428) | 0.160 (0.098 to 0.237) |
| **LightGBM (the main model)** | 0.574 (0.432 to 0.677) | 0.242 (0.169 to 0.352) | 0.287 (0.153 to 0.376) |
| Half LightGBM, half Chronos-3 | 0.571 (0.431 to 0.682) | 0.359 (0.283 to 0.449) | 0.233 (0.148 to 0.324) |

#### PR-AUC for jumps over 30%, quiet days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.210 (1,683 rows) | 0.067 (1,893 rows) | 0.040 (1,985 rows) |
| Price rose in the last 14 days | 0.283 (0.184 to 0.390) | 0.079 (0.040 to 0.136) | 0.054 (0.023 to 0.099) |
| Price is above this week's average | 0.307 (0.219 to 0.408) | 0.145 (0.068 to 0.244) | 0.092 (0.038 to 0.154) |
| Same date last year | 0.256 (0.167 to 0.348) | 0.080 (0.051 to 0.131) | 0.112 (0.057 to 0.160) |
| Month and mandi averages | 0.391 (0.296 to 0.468) | 0.104 (0.063 to 0.201) | 0.096 (0.052 to 0.148) |
| SARIMAX | 0.337 (0.250 to 0.449) | 0.126 (0.080 to 0.203) | 0.103 (0.049 to 0.165) |
| Logistic regression | 0.512 (0.399 to 0.620) | 0.187 (0.109 to 0.338) | 0.251 (0.183 to 0.369) |
| Chronos-3 (ready-made) | 0.410 (0.317 to 0.518) | 0.324 (0.237 to 0.440) | 0.159 (0.100 to 0.238) |
| **LightGBM (the main model)** | 0.463 (0.332 to 0.593) | 0.185 (0.103 to 0.337) | 0.249 (0.163 to 0.318) |
| Half LightGBM, half Chronos-3 | 0.466 (0.340 to 0.604) | 0.332 (0.220 to 0.464) | 0.209 (0.145 to 0.276) |

#### PR-AUC for jumps over 20%, all days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.346 (2,021 rows) | 0.154 (2,039 rows) | 0.088 (2,068 rows) |
| Price rose in the last 14 days | 0.454 (0.330 to 0.568) | 0.207 (0.126 to 0.286) | 0.144 (0.055 to 0.265) |
| Price is above this week's average | 0.600 (0.510 to 0.678) | 0.337 (0.266 to 0.415) | 0.195 (0.092 to 0.310) |
| Same date last year | 0.420 (0.297 to 0.530) | 0.197 (0.147 to 0.262) | 0.160 (0.092 to 0.230) |
| Month and mandi averages | 0.551 (0.438 to 0.641) | 0.267 (0.198 to 0.386) | 0.188 (0.102 to 0.280) |
| SARIMAX | 0.621 (0.526 to 0.706) | 0.308 (0.246 to 0.392) | 0.228 (0.117 to 0.332) |
| Logistic regression | 0.698 (0.583 to 0.784) | 0.395 (0.311 to 0.503) | 0.381 (0.231 to 0.462) |
| Chronos-3 (ready-made) | 0.624 (0.509 to 0.721) | 0.454 (0.380 to 0.534) | 0.282 (0.187 to 0.399) |
| **LightGBM (the main model)** | 0.687 (0.572 to 0.772) | 0.405 (0.301 to 0.502) | 0.399 (0.210 to 0.523) |
| Half LightGBM, half Chronos-3 | 0.695 (0.574 to 0.788) | 0.479 (0.397 to 0.556) | 0.373 (0.227 to 0.501) |

#### PR-AUC for jumps over 20%, quiet days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.281 (1,683 rows) | 0.132 (1,893 rows) | 0.080 (1,985 rows) |
| Price rose in the last 14 days | 0.359 (0.247 to 0.474) | 0.186 (0.106 to 0.269) | 0.122 (0.049 to 0.235) |
| Price is above this week's average | 0.401 (0.307 to 0.498) | 0.230 (0.142 to 0.324) | 0.150 (0.073 to 0.246) |
| Same date last year | 0.326 (0.226 to 0.432) | 0.181 (0.128 to 0.249) | 0.151 (0.088 to 0.215) |
| Month and mandi averages | 0.468 (0.354 to 0.569) | 0.230 (0.162 to 0.351) | 0.170 (0.099 to 0.250) |
| SARIMAX | 0.445 (0.351 to 0.558) | 0.237 (0.172 to 0.324) | 0.174 (0.095 to 0.249) |
| Logistic regression | 0.586 (0.466 to 0.689) | 0.322 (0.217 to 0.471) | 0.337 (0.235 to 0.403) |
| Chronos-3 (ready-made) | 0.515 (0.416 to 0.619) | 0.440 (0.339 to 0.541) | 0.276 (0.193 to 0.375) |
| **LightGBM (the main model)** | 0.567 (0.442 to 0.672) | 0.333 (0.190 to 0.471) | 0.359 (0.218 to 0.453) |
| Half LightGBM, half Chronos-3 | 0.574 (0.451 to 0.685) | 0.448 (0.316 to 0.561) | 0.343 (0.235 to 0.452) |

#### PR-AUC for jumps over 40%, all days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.194 (2,021 rows) | 0.042 (2,039 rows) | 0.016 (2,068 rows) |
| Price rose in the last 14 days | 0.285 (0.168 to 0.399) | 0.045 (0.019 to 0.086) | 0.032 (0.015 to 0.056) |
| Price is above this week's average | 0.397 (0.286 to 0.490) | 0.107 (0.062 to 0.170) | 0.102 (0.059 to 0.178) |
| Same date last year | 0.277 (0.148 to 0.394) | 0.045 (0.027 to 0.081) | 0.020 (0.005 to 0.039) |
| Month and mandi averages | 0.385 (0.300 to 0.458) | 0.063 (0.039 to 0.122) | 0.040 (0.019 to 0.070) |
| SARIMAX | 0.413 (0.293 to 0.522) | 0.122 (0.075 to 0.199) | 0.058 (0.020 to 0.136) |
| Logistic regression | 0.535 (0.401 to 0.643) | 0.136 (0.077 to 0.271) | 0.122 (0.060 to 0.213) |
| Chronos-3 (ready-made) | 0.416 (0.285 to 0.543) | 0.269 (0.208 to 0.383) | 0.046 (0.022 to 0.092) |
| **LightGBM (the main model)** | 0.511 (0.345 to 0.639) | 0.121 (0.085 to 0.233) | 0.196 (0.140 to 0.281) |
| Half LightGBM, half Chronos-3 | 0.504 (0.339 to 0.644) | 0.266 (0.201 to 0.389) | 0.094 (0.047 to 0.157) |

#### PR-AUC for jumps over 40%, quiet days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.152 (1,683 rows) | 0.035 (1,893 rows) | 0.013 (1,985 rows) |
| Price rose in the last 14 days | 0.209 (0.122 to 0.303) | 0.040 (0.017 to 0.081) | 0.020 (0.010 to 0.046) |
| Price is above this week's average | 0.239 (0.154 to 0.339) | 0.079 (0.031 to 0.142) | 0.057 (0.020 to 0.115) |
| Same date last year | 0.191 (0.111 to 0.288) | 0.040 (0.023 to 0.077) | 0.019 (0.005 to 0.041) |
| Month and mandi averages | 0.316 (0.246 to 0.385) | 0.051 (0.033 to 0.098) | 0.036 (0.015 to 0.075) |
| SARIMAX | 0.262 (0.189 to 0.365) | 0.081 (0.043 to 0.150) | 0.043 (0.012 to 0.097) |
| Logistic regression | 0.434 (0.303 to 0.561) | 0.102 (0.053 to 0.251) | 0.108 (0.061 to 0.165) |
| Chronos-3 (ready-made) | 0.337 (0.243 to 0.451) | 0.228 (0.163 to 0.342) | 0.039 (0.019 to 0.085) |
| **LightGBM (the main model)** | 0.396 (0.245 to 0.541) | 0.076 (0.048 to 0.242) | 0.134 (0.068 to 0.210) |
| Half LightGBM, half Chronos-3 | 0.398 (0.264 to 0.546) | 0.222 (0.146 to 0.352) | 0.066 (0.032 to 0.132) |

A day is quiet if the latest price is under 10% above the week's average, so no rise has clearly begun.

#### LightGBM's lead over each other method, jumps over 30%

In PR-AUC. If the range goes across 0, the lead may be luck.

| Days | Against | tomato | onion | potato |
| --- | --- | --- | --- | --- |
| all | Price rose in the last 14 days | +0.213 (+0.131 to +0.286) | +0.150 (+0.105 to +0.230) | +0.219 (+0.121 to +0.270) |
| all | Price is above this week's average | +0.090 (+0.014 to +0.151) | +0.041 (-0.013 to +0.128) | +0.161 (+0.084 to +0.209) |
| all | Same date last year | +0.235 (+0.140 to +0.322) | +0.151 (+0.091 to +0.238) | +0.178 (+0.042 to +0.261) |
| all | Month and mandi averages | +0.114 (+0.004 to +0.200) | +0.119 (+0.041 to +0.191) | +0.183 (+0.076 to +0.251) |
| all | SARIMAX | +0.071 (-0.000 to +0.128) | +0.074 (+0.012 to +0.164) | +0.158 (+0.042 to +0.233) |
| all | Logistic regression | -0.028 (-0.061 to -0.002) | +0.019 (-0.063 to +0.086) | +0.008 (-0.172 to +0.088) |
| all | Chronos-3 (ready-made) | +0.079 (+0.036 to +0.123) | -0.096 (-0.159 to -0.022) | +0.126 (-0.021 to +0.190) |
| all | Half LightGBM, half Chronos-3 | +0.003 (-0.012 to +0.024) | -0.116 (-0.156 to -0.060) | +0.054 (-0.023 to +0.092) |
| quiet | Price rose in the last 14 days | +0.180 (+0.098 to +0.281) | +0.106 (+0.043 to +0.238) | +0.195 (+0.134 to +0.238) |
| quiet | Price is above this week's average | +0.156 (+0.071 to +0.254) | +0.039 (-0.031 to +0.170) | +0.156 (+0.105 to +0.210) |
| quiet | Same date last year | +0.207 (+0.096 to +0.322) | +0.105 (+0.030 to +0.238) | +0.137 (+0.040 to +0.213) |
| quiet | Month and mandi averages | +0.072 (-0.045 to +0.192) | +0.080 (-0.003 to +0.200) | +0.153 (+0.081 to +0.219) |
| quiet | SARIMAX | +0.126 (+0.042 to +0.203) | +0.058 (-0.009 to +0.181) | +0.146 (+0.065 to +0.220) |
| quiet | Logistic regression | -0.049 (-0.079 to -0.012) | -0.003 (-0.102 to +0.100) | -0.002 (-0.191 to +0.086) |
| quiet | Chronos-3 (ready-made) | +0.053 (-0.000 to +0.109) | -0.139 (-0.233 to -0.019) | +0.090 (-0.027 to +0.160) |
| quiet | Half LightGBM, half Chronos-3 | -0.003 (-0.027 to +0.020) | -0.148 (-0.214 to -0.060) | +0.040 (-0.027 to +0.088) |

#### Alarms, if a chance of 1 in 3 or more is an alarm

| Food | Method | Jumps | Alarms | Alarms that were right | Jumps caught | False alarms per mandi per month |
| --- | --- | --- | --- | --- | --- | --- |
| tomato | Same date last year | 529 | 816 | 31% | 49% | 1.20 |
| tomato | Month and mandi averages | 529 | 655 | 41% | 51% | 0.83 |
| tomato | SARIMAX | 529 | 1,036 | 39% | 76% | 1.36 |
| tomato | Logistic regression | 529 | 723 | 53% | 73% | 0.73 |
| tomato | Chronos-3 (ready-made) | 529 | 867 | 43% | 70% | 1.07 |
| tomato | **LightGBM (the main model)** | 529 | 655 | 50% | 62% | 0.71 |
| tomato | Half LightGBM, half Chronos-3 | 529 | 785 | 48% | 71% | 0.88 |
| onion | Same date last year | 160 | 364 | 12% | 26% | 0.69 |
| onion | Month and mandi averages | 160 | 56 | 20% | 7% | 0.10 |
| onion | SARIMAX | 160 | 144 | 19% | 17% | 0.25 |
| onion | Logistic regression | 160 | 94 | 31% | 18% | 0.14 |
| onion | Chronos-3 (ready-made) | 160 | 108 | 35% | 24% | 0.15 |
| onion | **LightGBM (the main model)** | 160 | 86 | 37% | 20% | 0.12 |
| onion | Half LightGBM, half Chronos-3 | 160 | 63 | 51% | 20% | 0.07 |
| potato | Same date last year | 93 | 173 | 15% | 28% | 0.31 |
| potato | Month and mandi averages | 93 | 0 | not known | 0% | 0.00 |
| potato | SARIMAX | 93 | 48 | 15% | 8% | 0.09 |
| potato | Logistic regression | 93 | 42 | 36% | 16% | 0.06 |
| potato | Chronos-3 (ready-made) | 93 | 38 | 24% | 10% | 0.06 |
| potato | **LightGBM (the main model)** | 93 | 16 | 44% | 8% | 0.02 |
| potato | Half LightGBM, half Chronos-3 | 93 | 22 | 27% | 6% | 0.03 |

#### Days of warning

From the Monday to the first day the jump could be seen, for the jumps that were caught.

| Food | Method | Jumps caught | A quarter within | Half within | Three quarters within |
| --- | --- | --- | --- | --- | --- |
| tomato | **LightGBM (the main model)** | 327 | 3 | 5 | 9 |
| tomato | Half LightGBM, half Chronos-3 | 378 | 4 | 6 | 9 |
| onion | **LightGBM (the main model)** | 32 | 5 | 7 | 9 |
| onion | Half LightGBM, half Chronos-3 | 32 | 4 | 6 | 9 |
| potato | **LightGBM (the main model)** | 7 | 3 | 8 | 9 |
| potato | Half LightGBM, half Chronos-3 | 6 | 4 | 7 | 9 |

#### The stated chance against what happened

| Method | Food | Chance | Rows | Said | Happened |
| --- | --- | --- | --- | --- | --- |
| **LightGBM (the main model)** | tomato | 0% to 5% | 151 | 4% | 1% |
| **LightGBM (the main model)** | tomato | 5% to 10% | 341 | 7% | 4% |
| **LightGBM (the main model)** | tomato | 10% to 20% | 427 | 15% | 15% |
| **LightGBM (the main model)** | tomato | 20% to 33% | 447 | 26% | 27% |
| **LightGBM (the main model)** | tomato | 33% to 50% | 320 | 41% | 37% |
| **LightGBM (the main model)** | tomato | 50% to 70% | 243 | 59% | 56% |
| **LightGBM (the main model)** | tomato | 70% to 100% | 92 | 78% | 78% |
| **LightGBM (the main model)** | onion | 0% to 5% | 811 | 3% | 1% |
| **LightGBM (the main model)** | onion | 5% to 10% | 468 | 7% | 6% |
| **LightGBM (the main model)** | onion | 10% to 20% | 424 | 14% | 12% |
| **LightGBM (the main model)** | onion | 20% to 33% | 250 | 26% | 14% |
| **LightGBM (the main model)** | onion | 33% to 50% | 79 | 39% | 34% |
| **LightGBM (the main model)** | onion | 50% to 70% | 7 | 57% | 71% |
| **LightGBM (the main model)** | potato | 0% to 5% | 1,260 | 3% | 0% |
| **LightGBM (the main model)** | potato | 5% to 10% | 452 | 7% | 4% |
| **LightGBM (the main model)** | potato | 10% to 20% | 258 | 14% | 17% |
| **LightGBM (the main model)** | potato | 20% to 33% | 82 | 25% | 26% |
| **LightGBM (the main model)** | potato | 33% to 50% | 13 | 40% | 38% |
| **LightGBM (the main model)** | potato | 50% to 70% | 3 | 64% | 67% |
| Chronos-3 (ready-made) | tomato | 0% to 5% | 150 | 3% | 0% |
| Chronos-3 (ready-made) | tomato | 5% to 10% | 191 | 8% | 3% |
| Chronos-3 (ready-made) | tomato | 10% to 20% | 360 | 15% | 9% |
| Chronos-3 (ready-made) | tomato | 20% to 33% | 453 | 26% | 26% |
| Chronos-3 (ready-made) | tomato | 33% to 50% | 453 | 41% | 35% |
| Chronos-3 (ready-made) | tomato | 50% to 70% | 333 | 59% | 50% |
| Chronos-3 (ready-made) | tomato | 70% to 100% | 81 | 78% | 57% |
| Chronos-3 (ready-made) | onion | 0% to 5% | 819 | 2% | 0% |
| Chronos-3 (ready-made) | onion | 5% to 10% | 433 | 7% | 4% |
| Chronos-3 (ready-made) | onion | 10% to 20% | 431 | 14% | 10% |
| Chronos-3 (ready-made) | onion | 20% to 33% | 248 | 25% | 25% |
| Chronos-3 (ready-made) | onion | 33% to 50% | 81 | 38% | 25% |
| Chronos-3 (ready-made) | onion | 50% to 70% | 25 | 58% | 68% |
| Chronos-3 (ready-made) | onion | 70% to 100% | 2 | 74% | 50% |
| Chronos-3 (ready-made) | potato | 0% to 5% | 1,415 | 2% | 1% |
| Chronos-3 (ready-made) | potato | 5% to 10% | 290 | 7% | 7% |
| Chronos-3 (ready-made) | potato | 10% to 20% | 236 | 14% | 14% |
| Chronos-3 (ready-made) | potato | 20% to 33% | 89 | 25% | 15% |
| Chronos-3 (ready-made) | potato | 33% to 50% | 31 | 40% | 23% |
| Chronos-3 (ready-made) | potato | 50% to 70% | 6 | 55% | 33% |
| Chronos-3 (ready-made) | potato | 70% to 100% | 1 | 87% | 0% |
| Half LightGBM, half Chronos-3 | tomato | 0% to 5% | 122 | 3% | 0% |
| Half LightGBM, half Chronos-3 | tomato | 5% to 10% | 235 | 7% | 2% |
| Half LightGBM, half Chronos-3 | tomato | 10% to 20% | 386 | 15% | 13% |
| Half LightGBM, half Chronos-3 | tomato | 20% to 33% | 493 | 26% | 19% |
| Half LightGBM, half Chronos-3 | tomato | 33% to 50% | 457 | 41% | 39% |
| Half LightGBM, half Chronos-3 | tomato | 50% to 70% | 273 | 59% | 58% |
| Half LightGBM, half Chronos-3 | tomato | 70% to 100% | 55 | 77% | 76% |
| Half LightGBM, half Chronos-3 | onion | 0% to 5% | 733 | 3% | 1% |
| Half LightGBM, half Chronos-3 | onion | 5% to 10% | 424 | 7% | 4% |
| Half LightGBM, half Chronos-3 | onion | 10% to 20% | 581 | 15% | 10% |
| Half LightGBM, half Chronos-3 | onion | 20% to 33% | 238 | 25% | 22% |
| Half LightGBM, half Chronos-3 | onion | 33% to 50% | 55 | 39% | 45% |
| Half LightGBM, half Chronos-3 | onion | 50% to 70% | 8 | 56% | 88% |
| Half LightGBM, half Chronos-3 | potato | 0% to 5% | 1,306 | 2% | 0% |
| Half LightGBM, half Chronos-3 | potato | 5% to 10% | 390 | 7% | 5% |
| Half LightGBM, half Chronos-3 | potato | 10% to 20% | 276 | 14% | 15% |
| Half LightGBM, half Chronos-3 | potato | 20% to 33% | 74 | 25% | 30% |
| Half LightGBM, half Chronos-3 | potato | 33% to 50% | 22 | 37% | 27% |

#### Price ranges

8 in 10 prices should fall inside. The range score is the width plus ten times each miss, in rupees per kg. Lower is better.

| Food | Days ahead | Method | Rows | Inside | Average miss of the middle | Width | Range score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tomato | 7 | SARIMAX | 1,979 | 86% (84% to 88%) | 3.36 | 13.1 | 17.0 |
| tomato | 7 | Chronos-3 (ready-made) | 1,979 | 84% (82% to 85%) | 2.98 | 10.6 | 14.4 |
| tomato | 7 | LightGBM, not widened | 1,979 | 82% (80% to 83%) | 3.25 | 10.6 | 15.6 |
| tomato | 7 | Latest price stays | 1,979 | 84% (82% to 86%) | 3.34 | 13.3 | 18.3 |
| tomato | 7 | Usual change this month | 1,979 | 85% (83% to 88%) | 3.73 | 14.2 | 18.8 |
| tomato | 7 | **LightGBM, widened (the official range)** | 1,979 | 83% (81% to 84%) | 3.25 | 10.9 | 15.6 |
| tomato | 14 | SARIMAX | 1,974 | 85% (82% to 88%) | 5.04 | 19.3 | 24.8 |
| tomato | 14 | Chronos-3 (ready-made) | 1,974 | 84% (80% to 87%) | 4.36 | 16.1 | 20.7 |
| tomato | 14 | LightGBM, not widened | 1,974 | 80% (76% to 83%) | 4.79 | 15.0 | 22.4 |
| tomato | 14 | Latest price stays | 1,974 | 84% (81% to 87%) | 5.23 | 20.0 | 26.4 |
| tomato | 14 | Usual change this month | 1,974 | 85% (82% to 87%) | 5.15 | 20.5 | 25.8 |
| tomato | 14 | **LightGBM, widened (the official range)** | 1,974 | 84% (80% to 87%) | 4.79 | 16.9 | 22.6 |
| tomato | 28 | SARIMAX | 1,962 | 84% (79% to 88%) | 7.64 | 29.3 | 37.7 |
| tomato | 28 | Chronos-3 (ready-made) | 1,962 | 82% (75% to 88%) | 6.49 | 23.0 | 30.5 |
| tomato | 28 | LightGBM, not widened | 1,962 | 76% (70% to 82%) | 6.96 | 21.2 | 31.4 |
| tomato | 28 | Latest price stays | 1,962 | 84% (79% to 89%) | 8.39 | 32.1 | 40.3 |
| tomato | 28 | Usual change this month | 1,962 | 83% (79% to 87%) | 7.37 | 30.7 | 37.0 |
| tomato | 28 | **LightGBM, widened (the official range)** | 1,962 | 88% (83% to 92%) | 6.96 | 27.8 | 32.2 |
| onion | 7 | SARIMAX | 2,006 | 86% (83% to 89%) | 1.82 | 7.1 | 10.0 |
| onion | 7 | Chronos-3 (ready-made) | 2,006 | 83% (81% to 86%) | 1.66 | 5.7 | 8.3 |
| onion | 7 | LightGBM, not widened | 2,006 | 83% (81% to 86%) | 1.72 | 6.2 | 9.1 |
| onion | 7 | Latest price stays | 2,006 | 86% (83% to 88%) | 1.83 | 8.0 | 11.1 |
| onion | 7 | Usual change this month | 2,006 | 86% (83% to 88%) | 2.03 | 8.5 | 11.3 |
| onion | 7 | **LightGBM, widened (the official range)** | 2,006 | 83% (81% to 86%) | 1.72 | 6.2 | 9.1 |
| onion | 14 | SARIMAX | 1,999 | 84% (79% to 88%) | 2.75 | 10.2 | 14.1 |
| onion | 14 | Chronos-3 (ready-made) | 1,999 | 85% (81% to 88%) | 2.46 | 8.8 | 11.9 |
| onion | 14 | LightGBM, not widened | 1,999 | 83% (79% to 87%) | 2.55 | 9.4 | 13.0 |
| onion | 14 | Latest price stays | 1,999 | 86% (82% to 89%) | 2.84 | 11.7 | 15.5 |
| onion | 14 | Usual change this month | 1,999 | 85% (81% to 89%) | 2.84 | 11.9 | 15.0 |
| onion | 14 | **LightGBM, widened (the official range)** | 1,999 | 84% (80% to 87%) | 2.55 | 9.5 | 13.0 |
| onion | 28 | SARIMAX | 1,990 | 81% (75% to 87%) | 3.99 | 14.7 | 19.6 |
| onion | 28 | Chronos-3 (ready-made) | 1,990 | 82% (76% to 89%) | 3.66 | 12.6 | 17.1 |
| onion | 28 | LightGBM, not widened | 1,990 | 80% (71% to 87%) | 3.64 | 13.6 | 18.1 |
| onion | 28 | Latest price stays | 1,990 | 85% (78% to 90%) | 4.31 | 18.8 | 22.6 |
| onion | 28 | Usual change this month | 1,990 | 84% (77% to 89%) | 4.00 | 17.4 | 21.1 |
| onion | 28 | **LightGBM, widened (the official range)** | 1,990 | 81% (73% to 88%) | 3.64 | 14.7 | 18.7 |
| potato | 7 | SARIMAX | 2,037 | 85% (82% to 89%) | 0.95 | 3.7 | 5.8 |
| potato | 7 | Chronos-3 (ready-made) | 2,037 | 81% (79% to 83%) | 0.86 | 2.6 | 4.9 |
| potato | 7 | LightGBM, not widened | 2,037 | 84% (82% to 86%) | 0.86 | 2.9 | 5.0 |
| potato | 7 | Latest price stays | 2,037 | 87% (84% to 90%) | 0.93 | 4.1 | 6.6 |
| potato | 7 | Usual change this month | 2,037 | 87% (84% to 89%) | 0.99 | 4.0 | 6.3 |
| potato | 7 | **LightGBM, widened (the official range)** | 2,037 | 84% (82% to 86%) | 0.86 | 2.9 | 5.0 |
| potato | 14 | SARIMAX | 2,033 | 82% (77% to 86%) | 1.42 | 5.1 | 7.9 |
| potato | 14 | Chronos-3 (ready-made) | 2,033 | 82% (78% to 85%) | 1.23 | 3.8 | 6.7 |
| potato | 14 | LightGBM, not widened | 2,033 | 85% (83% to 87%) | 1.23 | 4.3 | 6.5 |
| potato | 14 | Latest price stays | 2,033 | 86% (81% to 90%) | 1.37 | 6.0 | 9.0 |
| potato | 14 | Usual change this month | 2,033 | 87% (84% to 90%) | 1.32 | 5.5 | 7.8 |
| potato | 14 | **LightGBM, widened (the official range)** | 2,033 | 85% (83% to 87%) | 1.23 | 4.3 | 6.5 |
| potato | 28 | SARIMAX | 2,025 | 77% (70% to 83%) | 2.16 | 7.3 | 11.1 |
| potato | 28 | Chronos-3 (ready-made) | 2,025 | 77% (70% to 83%) | 1.91 | 5.5 | 9.8 |
| potato | 28 | LightGBM, not widened | 2,025 | 84% (80% to 88%) | 1.80 | 6.7 | 9.2 |
| potato | 28 | Latest price stays | 2,025 | 83% (76% to 90%) | 2.15 | 9.0 | 13.0 |
| potato | 28 | Usual change this month | 2,025 | 86% (82% to 90%) | 1.92 | 7.7 | 10.4 |
| potato | 28 | **LightGBM, widened (the official range)** | 2,025 | 84% (80% to 88%) | 1.80 | 6.7 | 9.2 |

#### Where the model does worse

PR-AUC for jumps over 30%, by half-year.

| Food | Half-year | Rows | Guessing | Month and mandi averages | Logistic regression | **LightGBM (the main model)** | Half LightGBM, half Chronos-3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tomato | 2024 Jan to Jun | 673 | 0.330 | 0.544 | 0.679 | 0.661 | 0.665 |
| tomato | 2024 Jul to Dec | 688 | 0.208 | 0.299 | 0.641 | 0.622 | 0.657 |
| tomato | 2025 Jan to Jun | 634 | 0.254 | 0.476 | 0.542 | 0.497 | 0.502 |
| tomato | 2025 Jul to Dec | 26 | 0.115 | 0.117 | 0.756 | 0.917 | 0.756 |
| onion | 2024 Jan to Jun | 664 | 0.154 | 0.337 | 0.543 | 0.482 | 0.510 |
| onion | 2024 Jul to Dec | 680 | 0.038 | 0.082 | 0.193 | 0.155 | 0.265 |
| onion | 2025 Jan to Jun | 668 | 0.046 | 0.166 | 0.240 | 0.285 | 0.373 |
| onion | 2025 Jul to Dec | 27 | 0.037 | 0.100 | 0.125 | 0.071 | 0.077 |
| potato | 2024 Jan to Jun | 671 | 0.103 | 0.199 | 0.322 | 0.383 | 0.297 |
| potato | 2024 Jul to Dec | 690 | 0.006 | 0.015 | 0.029 | 0.297 | 0.297 |
| potato | 2025 Jan to Jun | 680 | 0.029 | 0.062 | 0.372 | 0.118 | 0.205 |
| potato | 2025 Jul to Dec | 27 | 0.000 | not known | not known | not known | not known |

States where the averages beat LightGBM, among states with 20 jump rows.

| Food | States compared | Averages did better in |
| --- | --- | --- |
| tomato | 9 | Maharashtra (0.495 against 0.504), West Bengal (0.425 against 0.426) |
| onion | 4 | no state |
| potato | 2 | no state |

#### The part surely unseen by Chronos-3

Its makers say it saw no data after 15 Jan 2025. Only later Mondays are a fair test of it.

25 Mondays, so this is a hint and not proof.

All days:

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.264 (613 rows) | 0.048 (648 rows) | 0.030 (656 rows) |
| Month and mandi averages | 0.472 (0.291 to 0.537) | 0.163 (0.151 to 0.321) | 0.062 (0.018 to 0.116) |
| Chronos-3 (ready-made) | 0.419 (0.295 to 0.549) | 0.315 (0.218 to 0.459) | 0.287 (0.180 to 0.364) |
| **LightGBM (the main model)** | 0.487 (0.322 to 0.655) | 0.268 (0.234 to 0.374) | 0.117 (0.067 to 0.152) |
| Half LightGBM, half Chronos-3 | 0.490 (0.325 to 0.640) | 0.358 (0.289 to 0.519) | 0.205 (0.152 to 0.256) |

Quiet:

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.239 (511 rows) | 0.038 (607 rows) | 0.032 (629 rows) |
| Month and mandi averages | 0.449 (0.251 to 0.526) | 0.125 (0.112 to 0.310) | 0.066 (0.019 to 0.127) |
| Chronos-3 (ready-made) | 0.405 (0.289 to 0.551) | 0.235 (0.173 to 0.351) | 0.311 (0.210 to 0.400) |
| **LightGBM (the main model)** | 0.427 (0.267 to 0.670) | 0.211 (0.167 to 0.321) | 0.165 (0.108 to 0.260) |
| Half LightGBM, half Chronos-3 | 0.443 (0.285 to 0.649) | 0.246 (0.186 to 0.410) | 0.252 (0.222 to 0.415) |

#### Rows left out

| Food | Mandi-Mondays possible | Under 3 reports that week, so no forecast | Under 6 reports in the next 14 days, so no outcome | Scored | Mandis scored |
| --- | --- | --- | --- | --- | --- |
| tomato | 2,400 | 336 | 43 | 2,021 | 29 of 30 |
| onion | 2,400 | 339 | 22 | 2,039 | 29 of 30 |
| potato | 2,400 | 320 | 12 | 2,068 | 29 of 30 |

#### SARIMAX fits

Of 6,128 forecasts: 6,064 settled, 64 did not settle but were used, 0 failed, so the averages were used, 0 had too few prices, so the averages were used.

### Practice: 2020 to 2023, where every choice was made

These scores flatter the models a little, because the choices were made on them. PR-AUC for jumps over 30%, with 90% ranges.

#### Practice, all days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.277 (5,716 rows) | 0.128 (5,744 rows) | 0.054 (5,866 rows) |
| Price rose in the last 14 days | 0.382 (0.308 to 0.452) | 0.160 (0.106 to 0.221) | 0.064 (0.039 to 0.100) |
| Price is above this week's average | 0.474 (0.406 to 0.540) | 0.278 (0.219 to 0.341) | 0.121 (0.087 to 0.162) |
| Same date last year | 0.289 (0.243 to 0.342) | 0.181 (0.118 to 0.257) | 0.064 (0.051 to 0.082) |
| Month and mandi averages | 0.420 (0.332 to 0.521) | 0.214 (0.134 to 0.307) | 0.114 (0.089 to 0.146) |
| SARIMAX | 0.510 (0.440 to 0.576) | 0.263 (0.194 to 0.336) | 0.136 (0.103 to 0.174) |
| Logistic regression | 0.587 (0.500 to 0.660) | 0.292 (0.210 to 0.372) | 0.186 (0.137 to 0.241) |
| Chronos-3 (ready-made) | 0.586 (0.508 to 0.656) | 0.374 (0.276 to 0.466) | 0.181 (0.137 to 0.228) |
| **LightGBM (the main model)** | 0.604 (0.526 to 0.671) | 0.348 (0.256 to 0.434) | 0.177 (0.130 to 0.222) |
| Half LightGBM, half Chronos-3 | 0.630 (0.550 to 0.695) | 0.390 (0.292 to 0.483) | 0.200 (0.155 to 0.247) |

#### Practice, quiet days

| Method | tomato | onion | potato |
| --- | --- | --- | --- |
| Guessing | 0.222 (4,670 rows) | 0.104 (5,257 rows) | 0.048 (5,575 rows) |
| Price rose in the last 14 days | 0.274 (0.224 to 0.329) | 0.121 (0.078 to 0.175) | 0.054 (0.034 to 0.090) |
| Price is above this week's average | 0.297 (0.251 to 0.349) | 0.152 (0.108 to 0.203) | 0.076 (0.056 to 0.104) |
| Same date last year | 0.237 (0.198 to 0.286) | 0.146 (0.096 to 0.210) | 0.057 (0.044 to 0.074) |
| Month and mandi averages | 0.329 (0.255 to 0.423) | 0.175 (0.108 to 0.262) | 0.106 (0.082 to 0.138) |
| SARIMAX | 0.340 (0.282 to 0.406) | 0.161 (0.116 to 0.218) | 0.100 (0.080 to 0.126) |
| Logistic regression | 0.475 (0.399 to 0.544) | 0.215 (0.149 to 0.287) | 0.160 (0.116 to 0.213) |
| Chronos-3 (ready-made) | 0.485 (0.418 to 0.553) | 0.312 (0.217 to 0.408) | 0.168 (0.123 to 0.230) |
| **LightGBM (the main model)** | 0.479 (0.406 to 0.545) | 0.229 (0.158 to 0.314) | 0.132 (0.101 to 0.170) |
| Half LightGBM, half Chronos-3 | 0.516 (0.442 to 0.586) | 0.303 (0.212 to 0.400) | 0.171 (0.129 to 0.226) |

#### Practice, price ranges

| Food | Days ahead | Method | Rows | Inside | Average miss of the middle | Width | Range score |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tomato | 7 | SARIMAX | 5,616 | 79% (76% to 81%) | 3.62 | 11.3 | 18.7 |
| tomato | 7 | Chronos-3 (ready-made) | 5,616 | 81% (79% to 82%) | 3.15 | 9.7 | 15.6 |
| tomato | 7 | LightGBM, not widened | 5,616 | 77% (75% to 79%) | 3.30 | 9.5 | 16.6 |
| tomato | 7 | Latest price stays | 5,616 | 79% (77% to 81%) | 3.58 | 11.8 | 19.7 |
| tomato | 7 | Usual change this month | 5,616 | 78% (75% to 80%) | 3.88 | 11.9 | 20.1 |
| tomato | 7 | **LightGBM, widened (the official range)** | 5,616 | 80% (78% to 81%) | 3.30 | 10.2 | 16.5 |
| tomato | 14 | SARIMAX | 5,577 | 76% (73% to 79%) | 5.40 | 15.9 | 27.9 |
| tomato | 14 | Chronos-3 (ready-made) | 5,577 | 81% (78% to 83%) | 4.53 | 13.7 | 21.9 |
| tomato | 14 | LightGBM, not widened | 5,577 | 75% (72% to 78%) | 4.74 | 13.0 | 23.2 |
| tomato | 14 | Latest price stays | 5,577 | 78% (75% to 81%) | 5.34 | 17.3 | 28.7 |
| tomato | 14 | Usual change this month | 5,577 | 75% (72% to 78%) | 5.62 | 16.7 | 28.7 |
| tomato | 14 | **LightGBM, widened (the official range)** | 5,577 | 80% (77% to 82%) | 4.74 | 14.9 | 23.0 |
| tomato | 28 | SARIMAX | 5,502 | 73% (69% to 77%) | 8.38 | 22.9 | 43.7 |
| tomato | 28 | Chronos-3 (ready-made) | 5,502 | 76% (72% to 80%) | 6.80 | 18.2 | 33.6 |
| tomato | 28 | LightGBM, not widened | 5,502 | 71% (67% to 75%) | 6.94 | 17.5 | 34.5 |
| tomato | 28 | Latest price stays | 5,502 | 76% (72% to 80%) | 8.41 | 27.9 | 46.4 |
| tomato | 28 | Usual change this month | 5,502 | 72% (68% to 76%) | 8.48 | 23.6 | 42.8 |
| tomato | 28 | **LightGBM, widened (the official range)** | 5,502 | 78% (74% to 82%) | 6.94 | 20.8 | 34.1 |
| onion | 7 | SARIMAX | 5,658 | 83% (80% to 85%) | 1.98 | 6.4 | 10.5 |
| onion | 7 | Chronos-3 (ready-made) | 5,658 | 81% (79% to 83%) | 1.77 | 5.5 | 8.8 |
| onion | 7 | LightGBM, not widened | 5,658 | 79% (77% to 80%) | 1.83 | 5.6 | 9.7 |
| onion | 7 | Latest price stays | 5,658 | 80% (77% to 82%) | 1.93 | 6.5 | 11.4 |
| onion | 7 | Usual change this month | 5,658 | 78% (76% to 81%) | 2.16 | 6.9 | 11.5 |
| onion | 7 | **LightGBM, widened (the official range)** | 5,658 | 80% (78% to 82%) | 1.83 | 5.8 | 9.7 |
| onion | 14 | SARIMAX | 5,626 | 80% (77% to 83%) | 3.01 | 9.0 | 14.8 |
| onion | 14 | Chronos-3 (ready-made) | 5,626 | 81% (79% to 84%) | 2.62 | 8.3 | 12.9 |
| onion | 14 | LightGBM, not widened | 5,626 | 77% (74% to 79%) | 2.71 | 7.8 | 14.0 |
| onion | 14 | Latest price stays | 5,626 | 79% (75% to 82%) | 2.92 | 9.4 | 16.2 |
| onion | 14 | Usual change this month | 5,626 | 78% (75% to 81%) | 3.01 | 9.6 | 15.3 |
| onion | 14 | **LightGBM, widened (the official range)** | 5,626 | 80% (78% to 83%) | 2.71 | 8.8 | 13.9 |
| onion | 28 | SARIMAX | 5,559 | 76% (72% to 80%) | 4.57 | 13.1 | 20.7 |
| onion | 28 | Chronos-3 (ready-made) | 5,559 | 79% (75% to 83%) | 3.83 | 11.9 | 18.4 |
| onion | 28 | LightGBM, not widened | 5,559 | 76% (72% to 80%) | 3.89 | 11.4 | 19.1 |
| onion | 28 | Latest price stays | 5,559 | 79% (74% to 83%) | 4.49 | 15.1 | 23.2 |
| onion | 28 | Usual change this month | 5,559 | 77% (72% to 81%) | 4.28 | 13.7 | 20.6 |
| onion | 28 | **LightGBM, widened (the official range)** | 5,559 | 81% (78% to 85%) | 3.89 | 13.2 | 19.2 |
| potato | 7 | SARIMAX | 5,794 | 87% (84% to 89%) | 0.95 | 3.8 | 5.5 |
| potato | 7 | Chronos-3 (ready-made) | 5,794 | 80% (78% to 81%) | 0.86 | 2.6 | 4.6 |
| potato | 7 | LightGBM, not widened | 5,794 | 80% (79% to 82%) | 0.88 | 2.8 | 4.8 |
| potato | 7 | Latest price stays | 5,794 | 82% (80% to 85%) | 0.93 | 3.5 | 5.9 |
| potato | 7 | Usual change this month | 5,794 | 82% (80% to 83%) | 0.99 | 3.4 | 5.5 |
| potato | 7 | **LightGBM, widened (the official range)** | 5,794 | 81% (79% to 82%) | 0.88 | 2.8 | 4.8 |
| potato | 14 | SARIMAX | 5,774 | 85% (82% to 88%) | 1.43 | 5.3 | 7.8 |
| potato | 14 | Chronos-3 (ready-made) | 5,774 | 80% (77% to 82%) | 1.27 | 3.8 | 6.6 |
| potato | 14 | LightGBM, not widened | 5,774 | 80% (78% to 82%) | 1.29 | 3.9 | 6.8 |
| potato | 14 | Latest price stays | 5,774 | 82% (78% to 85%) | 1.41 | 5.0 | 8.4 |
| potato | 14 | Usual change this month | 5,774 | 81% (78% to 83%) | 1.41 | 4.7 | 7.3 |
| potato | 14 | **LightGBM, widened (the official range)** | 5,774 | 81% (79% to 83%) | 1.29 | 4.0 | 6.8 |
| potato | 28 | SARIMAX | 5,724 | 83% (80% to 87%) | 2.15 | 7.6 | 10.9 |
| potato | 28 | Chronos-3 (ready-made) | 5,724 | 78% (74% to 81%) | 1.87 | 5.5 | 9.6 |
| potato | 28 | LightGBM, not widened | 5,724 | 78% (75% to 81%) | 1.86 | 5.6 | 9.5 |
| potato | 28 | Latest price stays | 5,724 | 81% (76% to 85%) | 2.18 | 7.5 | 12.3 |
| potato | 28 | Usual change this month | 5,724 | 80% (77% to 83%) | 2.02 | 6.7 | 9.8 |
| potato | 28 | **LightGBM, widened (the official range)** | 5,724 | 82% (79% to 85%) | 1.86 | 6.1 | 9.4 |

#### Practice, does rain at the mandi help?

Rain is not kept. The rule, fixed before the test: two foods must each gain in three of the four years.

| Food | Without rain | With rain | Years with a gain |
| --- | --- | --- | --- |
| tomato | 0.604 | 0.601 | 1 of 4 |
| onion | 0.348 | 0.348 | 2 of 4 |
| potato | 0.177 | 0.173 | 0 of 4 |
<!-- stage3:end -->

### Practice: do jumps come from a change of variety?

Measured on 31 Dec 2026, after the final test, with
`uv run python -m mandiwatch.evaluate --varieties`. A mandi's price is the middle of the varieties
reported that day, so it can move only because other varieties came in. A Monday counts as changed if
the varieties or grades were not the same on every reporting day, from the 7 days behind the
forecast to the 14 days after it.

| Food | Changed Mondays | Jumped | Other Mondays | Jumped | Mandis with a change | Jumped on the other Mondays of those mandis |
| --- | --- | --- | --- | --- | --- | --- |
| tomato | 72 | 29.2% | 5,644 | 27.7% | 6 of 30 | 31.8% |
| onion | 182 | 17.0% | 5,562 | 12.6% | 4 of 30 | 16.7% |
| potato | 454 | 10.1% | 5,412 | 5.0% | 13 of 30 | 6.2% |

- **Potato jumps were more common when the varieties changed,** also within the same mandis: 10.1%
  against 6.2%. Some of them may be a change of variety, not dearer potatoes.
- **For tomato and onion the same mandis show no such gap.**
- **This is a link, not a cause.** Varieties may also change because prices are moving. No range was
  worked out, and the final test period was not looked at.

### How the final test is read, written before it was run

- **LightGBM is worth using for a food only if it beats the month and mandi averages** on all days
  and on quiet days, with the whole 90% range of its lead above 0. If it wins only on all days, it
  notices jumps that have begun, and is not a forecast.
- **LightGBM stays the main model whatever the result.** If a rival does better, that is reported.
- **The widened range is the official one.** It should hold about 80% of prices.
- **Already seen before the test:** how often jumps happened in 2024 to 2026, and one simple rule
  scored on 2019 to 2026 together. No model had been scored after 2023.
- **Known fault, left in:** 14 forecast rows for Barabanki in January 2015 rest on prices about ten
  times too low. They are used for learning only.

### What the final test showed, by the rules above

Run once, on 30 Dec 2026. All 6,128 outcomes were worked out a second time from the raw prices, and
all agree.

| Food | LightGBM beats the averages, all days | On quiet days | Verdict |
| --- | --- | --- | --- |
| tomato | yes, +0.114 (+0.004 to +0.200) | not shown, +0.072 (-0.045 to +0.192) | does not pass |
| onion | yes, +0.119 (+0.041 to +0.191) | not shown, +0.080 (-0.003 to +0.200) | does not pass |
| potato | yes, +0.183 (+0.076 to +0.251) | yes, +0.153 (+0.081 to +0.219) | passes |

- **LightGBM passes for potato only.** For tomato and onion it beats the averages on all days, but
  on quiet days its lead may be luck, so it is not shown to warn before a rise begins.
- **Even for potato it is of little use as an alarm.** It catches 7 of 93 jumps at 1 chance in 3.
- **Simpler was as good or better.** Logistic regression beats LightGBM for tomato, with the whole
  range on its side, and is level with it for onion and potato.
- **Chronos-3 beats LightGBM for onion,** and so does the half-and-half mix. For onion on the 25
  Mondays that Chronos-3 surely had not seen, the ranges overlap, so that part is a hint.
- **The stated chances are close to what happened** for tomato and potato. For onion, chances of
  20% to 33% came true 14% of the time.
- **The official price ranges held 81% to 88% of prices,** against a target of 80%. The tomato range
  for 28 days is the widest, 27.8 rupees per kg.
- **About 15% of mandi-Mondays had no forecast or no known outcome.** One of the 51 mandis,
  Sanwer, had no scored Monday at all.

**Looked at afterwards, so not a verdict:** logistic regression beats the averages for all three
foods, on all days and on quiet days (quiet: tomato +0.122, +0.020 to +0.217; onion +0.083, +0.024
to +0.197; potato +0.155, +0.114 to +0.279). Choosing it now, because it won here, would need new
months to prove it.

## What the forecast is worth in rupees

`uv run python -m mandiwatch.value`, after the final test.

Written before it was run: the forecast is worth using for a food only if the whole 90% range of its
saving on 2024 and 2025 is above 0.

<!-- value:start -->
A canteen buys each week's food on its Monday, at the mandi price. When the alarm goes off, it also buys the next week's food today. The saving is against never buying early. 5% of food bought early is taken to spoil. The numbers in brackets are 90% ranges.

The level that counts as an alarm was chosen on 2020 to 2023, then used on 2024 and 2025 without a change. The scores of 2024 and 2025 were already known, so this is an extra analysis and not a second final test.

#### On 2024 and 2025

| Food | Rule | Buys early at a chance of | Weeks bought early | Paid off | Rupees saved per 100 kg | Share of the bill saved |
| --- | --- | --- | --- | --- | --- | --- |
| tomato | Always buy early | - | 1,942 of 1,942 | 34% | -106 | -4.8% (-9.1% to -0.1%) |
| tomato | Month and mandi averages | 40% | 382 of 1,942 | 48% | +18 | +0.8% (+0.0% to +1.8%) |
| tomato | Logistic regression | 40% | 558 of 1,942 | 49% | +23 | +1.0% (-0.3% to +2.4%) |
| tomato | Chronos-3 (ready-made) | 35% | 775 of 1,942 | 47% | +35 | +1.6% (-0.3% to +3.5%) |
| tomato | **LightGBM (the main model)** | 50% | 325 of 1,942 | 49% | +15 | +0.7% (-0.6% to +2.1%) |
| tomato | Half LightGBM, half Chronos-3 | 35% | 695 of 1,942 | 48% | +33 | +1.5% (-0.3% to +3.3%) |
| tomato | Knowing next week's price | - | 657 of 1,942 | 100% | +152 | +6.9% (+4.9% to +9.0%) |
| onion | Always buy early | - | 1,978 of 1,978 | 27% | -124 | -5.2% (-6.9% to -3.5%) |
| onion | Month and mandi averages | 30% | 83 of 1,978 | 43% | -3 | -0.1% (-0.3% to +0.1%) |
| onion | Logistic regression | never | 0 of 1,978 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | Chronos-3 (ready-made) | 40% | 44 of 1,978 | 43% | -0 | -0.0% (-0.1% to +0.1%) |
| onion | **LightGBM (the main model)** | 70% | 0 of 1,978 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | Half LightGBM, half Chronos-3 | 40% | 28 of 1,978 | 39% | -1 | -0.1% (-0.1% to +0.0%) |
| onion | Knowing next week's price | - | 530 of 1,978 | 100% | +66 | +2.7% (+2.2% to +3.4%) |
| potato | Always buy early | - | 2,012 of 2,012 | 21% | -78 | -4.7% (-6.5% to -3.1%) |
| potato | Month and mandi averages | never | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Logistic regression | never | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Chronos-3 (ready-made) | 60% | 1 of 2,012 | 100% | +0 | +0.0% (+0.0% to +0.0%) |
| potato | **LightGBM (the main model)** | never | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Half LightGBM, half Chronos-3 | 60% | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Knowing next week's price | - | 420 of 2,012 | 100% | +33 | +2.0% (+1.2% to +2.9%) |

#### On 2020 to 2023, where the levels were chosen

| Food | Rule | Buys early at a chance of | Weeks bought early | Paid off | Rupees saved per 100 kg | Share of the bill saved |
| --- | --- | --- | --- | --- | --- | --- |
| tomato | Always buy early | - | 5,534 of 5,534 | 36% | -95 | -4.8% (-8.6% to -1.1%) |
| tomato | Month and mandi averages | 40% | 1,003 of 5,534 | 45% | +14 | +0.7% (-0.7% to +2.3%) |
| tomato | Logistic regression | 40% | 1,373 of 5,534 | 49% | +33 | +1.7% (+0.0% to +3.7%) |
| tomato | Chronos-3 (ready-made) | 35% | 2,225 of 5,534 | 49% | +38 | +1.9% (+0.2% to +3.9%) |
| tomato | **LightGBM (the main model)** | 50% | 841 of 5,534 | 51% | +25 | +1.3% (-0.1% to +3.1%) |
| tomato | Half LightGBM, half Chronos-3 | 35% | 1,932 of 5,534 | 49% | +34 | +1.7% (-0.0% to +3.9%) |
| tomato | Knowing next week's price | - | 1,977 of 5,534 | 100% | +164 | +8.3% (+6.7% to +10.3%) |
| onion | Always buy early | - | 5,579 of 5,579 | 27% | -105 | -5.6% (-7.5% to -3.7%) |
| onion | Month and mandi averages | 30% | 402 of 5,579 | 39% | +0 | +0.0% (-0.2% to +0.2%) |
| onion | Logistic regression | never | 0 of 5,579 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | Chronos-3 (ready-made) | 40% | 457 of 5,579 | 49% | +2 | +0.1% (-0.2% to +0.4%) |
| onion | **LightGBM (the main model)** | 70% | 10 of 5,579 | 40% | +0 | +0.0% (-0.0% to +0.1%) |
| onion | Half LightGBM, half Chronos-3 | 40% | 279 of 5,579 | 49% | +1 | +0.0% (-0.1% to +0.3%) |
| onion | Knowing next week's price | - | 1,508 of 5,579 | 100% | +72 | +3.8% (+3.0% to +4.7%) |
| potato | Always buy early | - | 5,734 of 5,734 | 24% | -74 | -5.6% (-6.8% to -4.3%) |
| potato | Month and mandi averages | never | 0 of 5,734 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Logistic regression | never | 0 of 5,734 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Chronos-3 (ready-made) | 60% | 19 of 5,734 | 32% | +0 | +0.0% (-0.0% to +0.1%) |
| potato | **LightGBM (the main model)** | never | 0 of 5,734 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Half LightGBM, half Chronos-3 | 60% | 2 of 5,734 | 50% | +0 | +0.0% (-0.0% to +0.0%) |
| potato | Knowing next week's price | - | 1,354 of 5,734 | 100% | +28 | +2.1% (+1.9% to +2.5%) |

#### With other amounts of waste, 2024 and 2025

0% spoils:

| Food | Rule | Buys early at a chance of | Weeks bought early | Paid off | Rupees saved per 100 kg | Share of the bill saved |
| --- | --- | --- | --- | --- | --- | --- |
| tomato | Always buy early | - | 1,942 of 1,942 | 41% | +10 | +0.4% (-3.6% to +4.9%) |
| tomato | Month and mandi averages | 30% | 745 of 1,942 | 49% | +42 | +1.9% (-0.2% to +4.1%) |
| tomato | Logistic regression | 35% | 662 of 1,942 | 55% | +61 | +2.8% (+0.8% to +4.8%) |
| tomato | Chronos-3 (ready-made) | 25% | 1,089 of 1,942 | 50% | +77 | +3.5% (+0.9% to +6.2%) |
| tomato | **LightGBM (the main model)** | 15% | 1,246 of 1,942 | 49% | +61 | +2.8% (-0.1% to +5.9%) |
| tomato | Half LightGBM, half Chronos-3 | 30% | 858 of 1,942 | 53% | +75 | +3.4% (+1.1% to +5.7%) |
| tomato | Knowing next week's price | - | 790 of 1,942 | 100% | +189 | +8.6% (+6.3% to +11.1%) |
| onion | Always buy early | - | 1,978 of 1,978 | 42% | +2 | +0.1% (-1.6% to +1.7%) |
| onion | Month and mandi averages | 10% | 826 of 1,978 | 53% | +30 | +1.3% (+0.4% to +2.2%) |
| onion | Logistic regression | 5% | 1,202 of 1,978 | 51% | +34 | +1.4% (+0.3% to +2.5%) |
| onion | Chronos-3 (ready-made) | 10% | 757 of 1,978 | 51% | +30 | +1.3% (+0.5% to +2.1%) |
| onion | **LightGBM (the main model)** | 15% | 498 of 1,978 | 56% | +12 | +0.5% (-0.1% to +1.1%) |
| onion | Half LightGBM, half Chronos-3 | 15% | 530 of 1,978 | 55% | +22 | +0.9% (+0.2% to +1.7%) |
| onion | Knowing next week's price | - | 831 of 1,978 | 100% | +105 | +4.4% (+3.7% to +5.2%) |
| potato | Always buy early | - | 2,012 of 2,012 | 42% | +8 | +0.5% (-1.2% to +2.0%) |
| potato | Month and mandi averages | 20% | 46 of 2,012 | 41% | +1 | +0.1% (+0.0% to +0.1%) |
| potato | Logistic regression | 5% | 679 of 2,012 | 52% | +10 | +0.6% (-0.0% to +1.4%) |
| potato | Chronos-3 (ready-made) | 20% | 116 of 2,012 | 58% | +4 | +0.3% (+0.1% to +0.5%) |
| potato | **LightGBM (the main model)** | 5% | 770 of 2,012 | 52% | +11 | +0.7% (-0.0% to +1.6%) |
| potato | Half LightGBM, half Chronos-3 | 10% | 351 of 2,012 | 56% | +7 | +0.4% (-0.0% to +1.0%) |
| potato | Knowing next week's price | - | 845 of 2,012 | 100% | +56 | +3.4% (+2.5% to +4.5%) |

10% spoils:

| Food | Rule | Buys early at a chance of | Weeks bought early | Paid off | Rupees saved per 100 kg | Share of the bill saved |
| --- | --- | --- | --- | --- | --- | --- |
| tomato | Always buy early | - | 1,942 of 1,942 | 27% | -235 | -10.6% (-15.1% to -5.7%) |
| tomato | Month and mandi averages | 55% | 133 of 1,942 | 53% | +4 | +0.2% (-0.1% to +0.5%) |
| tomato | Logistic regression | 60% | 222 of 1,942 | 42% | -5 | -0.2% (-0.9% to +0.4%) |
| tomato | Chronos-3 (ready-made) | 60% | 199 of 1,942 | 45% | +2 | +0.1% (-0.5% to +0.7%) |
| tomato | **LightGBM (the main model)** | 60% | 185 of 1,942 | 45% | -5 | -0.2% (-1.0% to +0.6%) |
| tomato | Half LightGBM, half Chronos-3 | 55% | 234 of 1,942 | 47% | +2 | +0.1% (-1.0% to +1.2%) |
| tomato | Knowing next week's price | - | 520 of 1,942 | 100% | +118 | +5.3% (+3.7% to +7.1%) |
| onion | Always buy early | - | 1,978 of 1,978 | 15% | -264 | -11.0% (-12.9% to -9.3%) |
| onion | Month and mandi averages | never | 0 of 1,978 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | Logistic regression | never | 0 of 1,978 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | Chronos-3 (ready-made) | never | 0 of 1,978 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | **LightGBM (the main model)** | 70% | 0 of 1,978 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | Half LightGBM, half Chronos-3 | 85% | 0 of 1,978 | - | +0 | +0.0% (+0.0% to +0.0%) |
| onion | Knowing next week's price | - | 300 of 1,978 | 100% | +40 | +1.7% (+1.2% to +2.2%) |
| potato | Always buy early | - | 2,012 of 2,012 | 10% | -174 | -10.6% (-12.4% to -8.9%) |
| potato | Month and mandi averages | never | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Logistic regression | never | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Chronos-3 (ready-made) | 75% | 1 of 2,012 | 100% | +0 | +0.0% (+0.0% to +0.0%) |
| potato | **LightGBM (the main model)** | never | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Half LightGBM, half Chronos-3 | 60% | 0 of 2,012 | - | +0 | +0.0% (+0.0% to +0.0%) |
| potato | Knowing next week's price | - | 205 of 2,012 | 100% | +20 | +1.2% (+0.6% to +2.1%) |
<!-- value:end -->

### What the rupee test showed

- **LightGBM did not save a provable amount for any food.** For tomato it saved about 15 rupees per
  100 kg, 0.7% of the bill, but the range goes from a loss of 0.6% to a saving of 2.1%. For onion and
  potato its rule never bought early, so it saved nothing.
- **Only one rule passes, and barely:** the month and mandi averages for tomato, 0.8% (0.02% to 1.8%).
- **There is little to save.** Even knowing next week's price would save 6.9% for tomato, 2.7% for
  onion and 2.0% for potato. A week's rise often costs less than the food that spoils.
- **Always buying early loses about 5%,** close to the 5% taken to spoil.
- **Waste decides it.** If nothing spoiled, several rules would save 1% to 4% on tomato and onion.
  At 10%, none has a provable saving. The 5% is an assumption, not a measurement.
- **What it leaves out:** storage space, transport, buying in smaller amounts, and prices more than
  one week ahead. The mandi price stands in for what a canteen would really pay.
