# MandiWatch

India's food prices at three levels in one clean, tested database: the **mandi** (farm market), the
**wholesale** trade and the **shop**. It covers tomato, onion, potato, rice, wheat, tur, moong,
urad, masoor and gram from 2015.

## 3 findings

These use prices from 2015 to 2023.

1. **For tomato, onion and potato, the farm-market price is a little over half of the shop price.**
   It is 56% for tomato, 60% for onion and 58% for potato, against 86% for wheat. The gap
   opens on both sides of the wholesale stage, and the split differs a lot by state: 32% to 40% of
   it comes after wholesale in Telangana, but 87% to 89% in Maharashtra.
2. **Shops follow the farm market about 10 to 12 days later.** The best match is 10 days for onion,
   11 for tomato and 12 for potato. Potato is the least certain. These are averages across states,
   and a single state can differ.
3. **Only three of the ten foods have a real price season.** Tomato is usually cheapest in March and
   dearest in July, onion cheapest in April and dearest in November, and potato cheapest in March
   and dearest in November. Onion is 28% below normal in April and 24% above in November. Rice,
   wheat and the pulses barely change.

## 3 recommendations

1. **Government price teams: find out where the vegetable gap opens, state by state.** Collect
   transport, waste, rent and margin costs for the step before wholesale and the step after it, and
   start with the bigger one in each state.
   *Limit: the gap is not profit. This data has no costs, so it cannot say why the gap exists.*
2. **City price-monitoring teams: use a jump in the mandi price as an early warning.** When tomato or
   onion rises 25% or more in two weeks, check supply that week. Shop prices then rose over 5%
   within four weeks 64% of the time for tomato and 72% for onion, against 46% and 39% in any four
   weeks.
   *Limit: there are false alarms. Shops did not rise at all after 26% of tomato jumps and 18% of
   onion jumps, and this has not been tested on new data. Shop prices end in 2023, so it cannot be yet.
   The forecast below tries to warn before the mandi price jumps.*
3. **Managers of onion stocks: buy around April to June and release from October to December.** Those
   are the months when shop prices are usually lowest and highest.
   *Limit: storage costs and spoilage are not in this data, so it cannot show that storing pays.*

[RESULTS.md](RESULTS.md) has the evidence for each one, and the ideas that did not hold up.

## The dashboard

Three Power BI pages, shown here for onion. The [PDF](dashboard/MandiWatch.pdf) has the same pages
in sharper print.

**1. Farm market to shop.** How much the price grows at each step.

![Page 1: onion costs 14.2 rupees per kg at the mandi, 17.9 at wholesale and 24.3 in shops, with the mandi share of the shop price for each city](dashboard/screenshots/page-1-farm-market-to-shop.png)

This page shows 56.9% for onion, not 60%, because it opens with only the cities that have their own
mandi. The 60% also counts cities matched to a mandi in the same district. The three bars use only
the 18 states that report all three prices, so they give a slightly different wholesale share from
the 78.9% on the card, which covers 34 states.

**2. How fast shops react.** What shop prices do after the mandi price moves.

![Page 2: onion shop prices follow the mandi after 10 days, with lines after big rises and big falls](dashboard/screenshots/page-2-how-fast-shops-react.png)

**3. When food gets expensive.** Each food's cheap and dear months.

![Page 3: a price calendar of ten foods by month, where only tomato, onion and potato change much](dashboard/screenshots/page-3-when-food-gets-expensive.png)

## The forecast

Each Monday, how likely is it that a mandi's price jumps by over 30% within 14 days?

**The model beats guessing for tomato, onion and potato, but passed our own test for potato only,
and buying early on its warnings saved no provable money.** All choices were made on 2020 to 2023. Then 80
later Mondays were scored once.

| | Tomato | Onion | Potato |
|---|---|---|---|
| Alarms that were right | 50% of 655 | 37% of 86 | 44% of 16 |
| Jumps caught | 62% of 529 | 20% of 160 | 8% of 93 |
| Passed the test set before it was run | no | no | yes |

- **The test:** beat a simple table of month and mandi averages on all days, and also on quiet days,
  before a rise has begun, by more than luck could explain.
- **A simpler model did as well or better.** Logistic regression beat LightGBM, the main model, for
  tomato, and was level for the other two.
- **Potato passes, but it is a poor alarm.** It caught only 7 of 93 jumps.

**[Try it on the web page](https://harshal6516.github.io/mandiwatch/):** pick a past Monday, read the
forecast, make your own call, then see what the price did. It replays the past and is not live. The
page also shows the three dashboard pages.

![The web page: a tomato forecast for one mandi and Monday, with the chance of a jump, the price range and the reasons](docs/page.jpg)

[MODEL_CARD.md](MODEL_CARD.md) has the results, the limits and what it must not be used for.

## The data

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
uv run python -m mandiwatch.build     # everything else, in one go
```

`mandiwatch.build` takes about two minutes. It builds a new `data/mandiwatch.duckdb` with the
dashboard's and the forecast's tables, checks it, and only then replaces the old one. If a download is
unfinished, or a listed mandi or a state name matches nothing, it stops and says which. Then it saves
the dashboard's files and updates its measured parts of `RESULTS.md`. The notes below those parts
describe the original build.

Built this way, mandi prices end on 20 April 2026. The numbers above also include a fill from
data.gov.in for later days. It is optional: put a free API key in `.env` (see `.env.example`), then
run `uv run python -m mandiwatch.mandi`, and the same again with `--cities`.

The forecast is built from the same database. On a minimal Linux, LightGBM also needs the system
library `libgomp1` (`sudo apt install libgomp1`).

```
uv run python -m mandiwatch.evaluate --practice     # 2020 to 2023
uv run --group ready_made python -m mandiwatch.evaluate --ready-made
uv run python -m mandiwatch.evaluate --ranges
uv run python -m mandiwatch.rain                    # downloads daily rain
uv run python -m mandiwatch.evaluate --rain
uv run --group ready_made python -m mandiwatch.final --run
uv run python -m mandiwatch.final --report
uv run python -m mandiwatch.value                   # what it is worth in rupees
uv run python -m mandiwatch.app_data                # the web page's data
```

`--ready-made` downloads Chronos-3 and its packages, about 510 MB. The final test needs its answers.

## Open the web page on your computer

```
uv run python -m http.server 8123 --bind 127.0.0.1 --directory docs
```

Then open http://localhost:8123. The saved forecasts are in `docs/saved`, so nothing has to be
rebuilt.

## Open the dashboard

You need Power BI Desktop, which is free and runs on Windows. The dashboard's tables are already in
`dashboard/data` (under 1 MB), so you don't need to rebuild anything.

1. Open `dashboard/MandiWatch.pbip`.
2. Choose **Transform data > Edit parameters** and set `DataFolder` to the full path of your
   `dashboard\data` folder, ending with `\`.
3. Choose **Apply changes**, or **Refresh** if it does not appear.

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
- **Some mandis mix varieties.** One clear case, a second onion at Chala, is left out. Other mandis
  were not reviewed, so a few cities' shares may be too high or too low.
- **Some wrong prices remain.** Mandi prices under half a rupee per kg are rejected, and so are jumps
  over 10 times, but a slow slide can pass. Tomato in Patti, Punjab slid from May 2026 until every
  price was rejected, so leave it out from then on.
- **The forecast is a replay and has its own limits.** See [MODEL_CARD.md](MODEL_CARD.md).
- **Harvest months for tur and urad are not confirmed.** See the `basis` column.

## Data credits

| Source | Licence |
|---|---|
| Mandi prices: data.gov.in, through the [Kaggle copy](https://www.kaggle.com/datasets/khandelwalmanas/daily-commodity-prices-india) by Manas Khandelwal | [Government Open Data License - India](https://www.data.gov.in/government-open-data-license-india) |
| State wholesale and shop prices: Department of Consumer Affairs, through India Data Portal | [Open Data Commons Attribution](https://opendatacommons.org/licenses/by/1-0/) |
| City shop prices: World Food Programme, on the Humanitarian Data Exchange | [CC BY-IGO](https://creativecommons.org/licenses/by/3.0/igo/) |

Two more sources were used to test the forecast. Rain:
[Weather data by Open-Meteo.com](https://open-meteo.com/), CC BY 4.0, containing modified Copernicus
Climate Change Service information. The comparison model:
[Chronos-3 small](https://huggingface.co/amazon/chronos-3-small) by Amazon, Apache 2.0.

The raw files and the full database are not in this repository. `docs/saved` holds the cleaned daily
prices of the 50 mandis on the web page, November 2023 to August 2025. `dashboard/data` holds only
summary tables made from these sources. Most are medians by month. The city shop prices are the World Food
Programme's own monthly figures, for the cities matched to a mandi.

The code is under the [MIT licence](LICENSE). The data keeps the licences above.

## Tests

`uv run pytest` runs every test without the network.
