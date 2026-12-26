# Results

Every number here was measured, with the command that produced it.

## Stage 1: the database

<!-- stage1:start -->
Produced by `uv run python -m mandiwatch.build`.

### Rows kept and rejected

| Source | Rows kept | Rows rejected | From | To | Places |
| --- | --- | --- | --- | --- | --- |
| city | 75,740 | 2,087 | 2015-01-01 | 2023-07-01 | 163 cities |
| mandi | 1,497,694 | 5,277 | 2015-01-01 | 2026-12-25 | 274 mandis |
| retail | 849,141 | 15,139 | 2015-01-01 | 2023-11-03 | 34 states |
| wholesale | 899,235 | 17,065 | 2015-01-01 | 2024-08-28 | 34 states |

### Why rows were rejected

| Source | Reason | Rows | Share of source |
| --- | --- | --- | --- |
| city | not_a_city | 2,087 | 2.68% |
| mandi | conflicting_duplicate | 2,376 | 0.16% |
| mandi | duplicate | 2,116 | 0.14% |
| mandi | min_modal_max_order | 445 | 0.03% |
| mandi | price_too_low | 294 | 0.02% |
| mandi | jump_over_10x | 46 | 0.00% |
| retail | missing_price | 15,139 | 1.75% |
| wholesale | missing_price | 17,057 | 1.86% |
| wholesale | jump_over_10x | 8 | 0.00% |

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
| mandi | 21,284 | 553 of 564 | 7 | 3,409 |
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
| Mandi days built from more than one variety or grade | 113,309 |
| All mandi days | 1,360,761 |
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
- **Mandi, jumps over 10 times.** 46 rows. Many are unit mistakes in the other direction, such as
  gram at 488 in Amarawati when nearby days were 48.
- **10 kept prices still jump over 10 times.** 7 are in two Jodhpur markets in 2015 and 3 are
  wholesale tomato in January 2015. The rule accepts a new level once it lasts.
- **Doubtful prices still kept.** 38 Patti tomato prices from 1 May to 13 June 2026 sit in the slide.
  5 mandi prices are over 200 rupees per kg, 3 of them rice in Najafgarh in November 2025.
