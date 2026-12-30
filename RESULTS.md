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
Produced by `uv run python -m mandiwatch.marts`.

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

- `uv run python -m mandiwatch.forecast`: the table the methods learn from
- `uv run python -m mandiwatch.evaluate --practice`, then `--ranges` and `--rain`: practice scores
- `uv run --group ready_made python -m mandiwatch.evaluate --ready-made`: adds Chronos-3. Run it
  after `--practice` and before `--ranges`
- `uv run --group ready_made python -m mandiwatch.final --run`: the final test
- `uv run python -m mandiwatch.final --report`: writes the tables below from the saved scores

<!-- stage3:start -->
### Final test

Not run yet.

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
