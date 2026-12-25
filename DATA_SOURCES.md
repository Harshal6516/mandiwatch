# Data sources

## data.gov.in, "Variety-wise Daily Market Prices": the mandi source, checked 25 Dec 2026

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

## CEDA Agmarknet API: checked 25 Dec 2026, not usable as the main source

`https://api.ceda.ashoka.edu.in/v1/agmarknet`, free for non-commercial use with credit.
First run with `uv run python -m mandiwatch.probe`, then with single timed requests.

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

## Backups, not downloaded or tested

- Kaggle `khandelwalmanas/daily-commodity-prices-india`: a copy of the data.gov.in data above.
- Mendeley `ds9jmxp9zy`: onion only, 2014 to 2024, with daily arrivals. CC BY 4.0. For Stage 3.
