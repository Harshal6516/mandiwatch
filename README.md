# MandiWatch

India's food prices at three levels in one clean, tested database: the **mandi** (farm market), the
**wholesale** trade and the **shop**. It covers tomato, onion, potato, rice, wheat, tur, moong,
urad, masoor and gram from 2015.

**Status:** Stage 1 (data) and the dashboard's tables are built. The Power BI pages and a price-jump
forecast come next.

| Prices | Level of detail | Dates | Rows kept |
|---|---|---|---|
| Mandi | 274 mandis, daily | Jan 2015 to Dec 2026 | 1,495,365 |
| Wholesale | 34 states, daily | Jan 2015 to Aug 2024 | 899,235 |
| Shop | 34 states, daily | Jan 2015 to Nov 2023 | 849,141 |
| Shop | 163 cities, monthly (55 have 80 or more months) | Jan 2015 to Jul 2023 | 75,740 |

[RESULTS.md](RESULTS.md) has every measured number: rows rejected and why, gaps and checks.
[DATA_SOURCES.md](DATA_SOURCES.md) explains where the data comes from and its problems.

## Rebuild it

You need [uv](https://docs.astral.sh/uv/). No API key or account is needed.

```
uv sync
uv run python -m mandiwatch.idp       # state prices
uv run python -m mandiwatch.wfp       # city prices
uv run python -m mandiwatch.kaggle    # mandi prices, about 439 MB
uv run python -m mandiwatch.build
uv run python -m mandiwatch.marts     # the dashboard's tables
```

`mandiwatch.build` takes about a minute. It builds a new `data/mandiwatch.duckdb`, checks it, and
only then replaces the old one. If a download is unfinished, it stops and says what is missing.
Both `build` and `marts` update their measured part of `RESULTS.md`. The notes below that part describe the original
build.

Built this way, mandi prices end on 20 April 2026. The numbers above also include a fill from
data.gov.in for later days. It is optional: put a free API key in `.env` (see `.env.example`), then
run `uv run python -m mandiwatch.mandi`, and the same again with `--cities`.

## How it works

```mermaid
flowchart LR
    A[Downloaded files<br>never changed] --> B[raw tables]
    B --> C[staging<br>one unit, real dates, shared keys]
    C --> D[clean tables]
    C --> E[rejected_rows<br>with a reason]
    D --> F[star schema]
    F --> G{8 checks}
    G -->|all pass| H[(mandiwatch.duckdb)]
```

Python downloads and loads the files. SQL in [sql/](sql) does the cleaning and builds the tables.

- **Facts:** `fct_mandi_price_daily`, `fct_wholesale_price_daily`, `fct_retail_price_daily`,
  `fct_retail_price_city_monthly`, `fct_day_check`
- **Dimensions:** `dim_date` (with festivals), `dim_commodity`, `dim_state`, `dim_market`,
  `dim_city`, `dim_harvest_month`
- **Link:** `map_city_market`, the mandi each city is compared with

The rules that matter most:

- Every price is in rupees per kg.
- A missing day stays missing. It is never filled with 0.
- A bad row is never deleted silently. It goes to `rejected_rows` with a reason.
- Days when wholesale and shop prices do not fit together are marked, not removed, and results are
  shown with and without them.

## Limits

- **Mandi prices from September 2025 are incomplete.** The main source has gaps from then on.
- **A mandi price is not what the farmer takes home.** Commission, transport and other costs come
  off it.
- **Whole pulses are not dal.** Mandis sell whole tur, moong, urad, masoor and gram, but shops sell
  split dal, so only `mandi_like_for_like` commodities should be compared from mandi to shop.
- **Only 42 of the 163 cities have a matched mandi:** their own, or else the most regular one in
  their district. There are no arrival volumes in the source, so "main mandi" means the one that reports most often.
- **Wholesale prices are missing for the whole country from 27 March to 6 August 2023,** which
  includes the July 2023 tomato price spike.
- **Some wrong prices remain.** Mandi prices under half a rupee per kg are rejected, and so are jumps
  over 10 times, but a slow slide can pass. Tomato in Patti, Punjab slid from May 2026 until every
  price was rejected, so leave it out from then on.
- **Harvest months for tur and urad are not confirmed.** See the `basis` column.

## Data credits

| Source | Licence |
|---|---|
| Mandi prices: data.gov.in, through the [Kaggle copy](https://www.kaggle.com/datasets/khandelwalmanas/daily-commodity-prices-india) by Manas Khandelwal | Government Open Data License - India |
| State wholesale and shop prices: Department of Consumer Affairs, through India Data Portal | Open Data Commons Attribution |
| City shop prices: World Food Programme, on the Humanitarian Data Exchange | CC BY-IGO |

The data itself is not in this repository.

The code is under the [MIT licence](LICENSE). The data keeps the licences above.

## Tests

`uv run pytest` runs every test without the network.
