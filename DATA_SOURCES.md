# Data sources

## data.gov.in, "Variety-wise Daily Market Prices": fills gaps in mandi prices, checked 25 Dec 2026

Resource `35985678-0d79-46b4-9ed6-6f13308a1d24`, daily prices by market, variety and grade.
Checked with `uv run python -m mandiwatch.probe_govdata` and a few extra timed requests.

| Question | Finding |
|---|---|
| Rows | 83,933,616 in total; 3,445,207 for onion; 72,690 for Nashik onion |
| Years | Onion rows exist on 15 January of every year from 2015 to 2026 (259 to 723 rows a day) |
| Page size | 5,000 rows works (14 s). 10,000 failed: the connection closed early |
| Deep paging | Works: offset 72,000 of 72,690 returned the last 690 rows |
| Repeats | Lasalgaon onion: 5,825 rows, none identical, 15 with the same date, variety and grade |
| Several rows a day | Lasalgaon: 1,174 of 4,646 days have more than one variety or grade |
| Price order | Lasalgaon: min <= modal <= max on every row |
| Arrivals | Not included |

**Names change over time.** "Lasalgaon" became "Lasalgaon APMC" by 12 Nov 2025 and
"APMC Lasalgaon " by 15 Oct 2026. On 3 Nov 2025 both the old and the new name are listed.
Districts and states change too, such as "Ahilyanagar" and "Keralam". Delhi is "NCT of Delhi".

This was the main mandi source until 26 Dec 2026, when the Kaggle copy below replaced it.

### Mandi download, 26 Dec 2026: rows lost to the paging fault below

`uv run python -m mandiwatch.mandi`, then the same with `--cities`. 2,358,397 rows as downloaded.
The state run alone reported 1,761,275 rows from 441 mandi and commodity pairs.

- **Main mandis:** up to 5 per state and commodity, the ones with prices on the most of 36 sample
  dates from 2015 to 2023. This measures regular reporting, not size. It ranked Lasalgaon 10th
  in Maharashtra for onion, so Lasalgaon is added by hand.
- **City mandis** (`seeds/city_mandi.csv`): the city's own mandi if it has prices on at least 12
  of those dates, otherwise the most regular one in its district, otherwise none. Of 47 cities,
  37 match for tomato, 38 onion, 40 potato, 12 rice and 16 wheat. Bhagalpur, Patna, Raipur,
  Sambalpur and Shillong match for none. Mumbai has no tomato match.
- **Paging fault, not fixed.** Answers of more than 5,000 rows take several pages, and the
  server does not keep the same order between them. 73,053 rows arrived twice, always on
  different pages, so about as many are missing. The row totals still matched, which hid it.
  712 single-page downloads have no repeated row; the 162 longer ones hold 1,103,669 rows.
- **Outage.** From about 12:13 IST the service answered "ok, 0 rows" to everything, then 502.
  Those files were replaced, and an empty answer now has to pass a check with a known query.
- **Tur, moong, urad and masoor have no rows** on the sample dates from 15 Nov 2025. Gram does.
  The Kaggle copy has them under the same names up to April 2026, so the reason is not known.
- **Thin data:** milled rice in Punjab, Tamil Nadu, Delhi and Telangana (none in Madhya Pradesh),
  and wheat in Punjab and Telangana. Tamil Nadu has no sampled tomato, onion or potato rows
  before 2024. The chosen Madhya Pradesh mandis have no onion prices in 2024.
- Prices are text in some rows and numbers in others, and one is "NA".

## CEDA Agmarknet API: checked 25 Dec 2026, not usable as the main source

`https://api.ceda.ashoka.edu.in/v1/agmarknet`, free for non-commercial use with credit.
Tested with a short script, since removed, and single timed requests.

| Question | Finding |
|---|---|
| Daily? | Yes. Onion, Maharashtra, January 2024: 31 rows for 31 days |
| Unit | Rupees per quintal (state average modal price 1,104 to 1,789 on the days viewed) |
| Commodities | All 10 are listed, and 36 states |
| Rate limit | 40 requests an hour |
| Speed | 9 of 12 single timed requests failed with a 60-second gateway timeout |
| Nashik onion | Every request timed out: markets, prices and arrivals, even for one month |
| Long ranges | Onion 2015 to 2026 timed out for Maharashtra and for Delhi |

Years covered and duplicate rows could not be checked. The response shape also differs from
the documentation: rows are always under `output.data`.

## India Data Portal: state prices, downloaded 26 Dec 2026

`uv run python -m mandiwatch.idp`. Daily retail (rupees per kg) and wholesale (rupees per
quintal) by state, from the Department of Consumer Affairs. Licence: Open Data Commons
Attribution.

| Kind | Rows | Dates seen in Maharashtra and Delhi |
|---|---|---|
| Retail | 864,280 | 2015-01-01 to 2023-11-03 |
| Wholesale | 916,300 | 2015-01-01 to 2024-08-28 |

## World Food Programme on HDX: city prices, downloaded 26 Dec 2026

`uv run python -m mandiwatch.wfp`. Monthly retail prices, 216,151 rows from 1994-01-15 to
2026-10-15. Licence: CC BY-IGO.

- **"Lentils" is tur.** Typical monthly difference from state tur prices: Delhi 1.9%,
  Chandigarh 2.8%, Puducherry 2.1%. Against masoor: 24.3%, 23.9%, 25.9%.
- **Wrong locations.** Raipur is listed in Maharashtra, and the coordinates of Raipur, Nagpur
  and Jaipur are wrong. `seeds/wfp_city_fix.csv` corrects them. The 55 cities with at least 80
  months of data were reviewed by eye; the smaller ones were not.
- Zones and "National Average" are listed as if they were cities.
- Read it with the quote character set to `"`. DuckDB guesses wrongly.

## Harvest months and festivals, checked 26 Dec 2026

`seeds/harvest_month.csv` gives each month's source page and a `basis`:

- **crop** (tomato, onion, potato): printed for that crop in National Horticulture Board reports
  from 2018 and 2019. The Board splits tomato by region, and between them they harvest in every
  month except October and November, so tomato has no main harvest here.
- **season** (rice, wheat, moong, masoor, gram): ICAR's harvest months for the season the crop
  grows in, not for the crop itself. Summer moong is left out because no harvest month is given.
- **unconfirmed** (tur, urad): tur's months come from a search summary of the Directorate of
  Economics and Statistics' Appendix II, whose site has an expired certificate, so the page was
  not read. ICAR lists kharif "pulses (tur/moong)" without naming urad. Check both before relying
  on them.

Festival dates come from the Python `holidays` package. 13 festivals are kept.

## Kaggle copy of the data.gov.in data: the main mandi source, downloaded 26 Dec 2026

`uv run python -m mandiwatch.kaggle`. `khandelwalmanas/daily-commodity-prices-india`, version 134,
files last changed 23 Apr 2026. Government Open Data License - India. 12 yearly Parquet files for
2015 to 2026, about 439 MB, no sign-in. They cover every mandi in India; only the 564 mandi and
commodity pairs in `seeds/mandi.csv` are loaded. Those were chosen from our own download by the
rules in `mandiwatch/mandi.py`. No command rewrites that list, so choosing mandis again means
making a new one.

**Tested against our own download.** For the mandis and commodities in both, 2015 to 2023, every
one of our 1,165,078 different rows is there, and it has 32,050 more that the paging fault made us
miss. `RESULTS.md` has the numbers for each year, made by `uv run python -m mandiwatch.build`.

- **January 2024 to August 2025:** some rows carry a different price for the same day, mandi,
  variety and grade. Nothing shows which is right. Kaggle's is used.
- **From September 2025 it has gaps.** November 2025 has only 8 days. It ends on 20 April 2026
  for our commodities.

So our own download fills only the days Kaggle lacks for a mandi and commodity: 81,509 rows, all
from September 2025 on. Those rows still have the paging fault described above, so **mandi prices
from September 2025 are incomplete**. The fill is optional: without it the build still works and
ends in April 2026. Tur, moong, urad and masoor end in April 2026 either way.

Spacing differs between the two: "Kanpur(Grain)" is "Kanpur (Grain)" there. `sql/05_names.sql`
makes them the same.

## Open-Meteo: daily rain, downloaded 30 Dec 2026, tested and not used

`uv run python -m mandiwatch.rain`. [Weather data by Open-Meteo.com](https://open-meteo.com/),
CC BY 4.0, free for non-commercial use. ERA5 data, which contains modified Copernicus Climate
Change Service information. Daily rain for the 39 districts of the forecast's mandis, 2015 to 2023,
128,193 days, none missing. One point per district, from `seeds/mandi_place.csv`.

It did not improve the forecast on 2020 to 2023, so no model uses it. The numbers are in
`RESULTS.md`. It measures rain at the mandi, not where the crop was grown.

## Chronos-3: a ready-made forecasting model, downloaded 30 Dec 2026

`amazon/chronos-3-small` on Hugging Face, Apache 2.0, 311 MB, at the exact version named in
`mandiwatch/ready_made.py`. Its makers say it saw no data after 15 January 2025, so results before
that day may flatter it. It is a comparison and not the main model.

## Backups, not downloaded or tested

- Mendeley `ds9jmxp9zy`: onion only, 2014 to 2024, with daily arrivals. CC BY 4.0. For Stage 3.
