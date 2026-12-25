# Data sources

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

## Candidates to replace it (descriptions read, files not downloaded or tested)

| Source | Holds | Missing |
|---|---|---|
| Kaggle `khandelwalmanas/daily-commodity-prices-india` | Copy of data.gov.in "Variety-wise Daily Market Prices": daily, by market and variety, 2001 to 2026. Licence GODL-India. Parquet files for 2015 to 2026 total about 439 MB | Arrivals |
| Mendeley `ds9jmxp9zy` | Onion only, 2014 to 2024, daily, with arrivals and weather. Licence CC BY 4.0. Parquet 113 MB | The other 9 commodities |
