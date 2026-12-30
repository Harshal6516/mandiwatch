-- What the forecast learns from: one row per mandi, food and day, with what was known that day
-- and what happened next. Inputs use only that day and earlier ones. tests/test_forecast.py proves
-- it by changing every later price.

-- The mandis that report most often. Only 2016 to 2023 is counted, so the choice never looks at
-- the final test period.
CREATE OR REPLACE TABLE forecast_mandi AS
SELECT commodity_key, market_key, count(*)::INTEGER AS days_reported
FROM fct_mandi_price_daily
JOIN dim_commodity USING (commodity_key)
WHERE commodity IN ('tomato', 'onion', 'potato')
    AND date_key BETWEEN DATE '2016-01-01' AND DATE '2023-12-31'
GROUP BY commodity_key, market_key
QUALIFY row_number() OVER (
    PARTITION BY commodity_key ORDER BY count(*) DESC, market_key
) <= 30;
ALTER TABLE forecast_mandi ADD PRIMARY KEY (commodity_key, market_key);

CREATE OR REPLACE TEMP TABLE forecast_price AS
SELECT commodity_key, market_key, date_key, modal_per_kg AS price
FROM fct_mandi_price_daily
SEMI JOIN forecast_mandi USING (commodity_key, market_key);

-- Every calendar day, so that "7 rows back" always means 7 days back. A day without a report has
-- no price here either. The last 6 days still have a week with reports behind them.
CREATE OR REPLACE TEMP TABLE forecast_day AS
WITH span AS (
    SELECT commodity_key, market_key, min(date_key) AS first_day, max(date_key) AS last_day
    FROM forecast_price
    GROUP BY commodity_key, market_key
),
every_day AS (
    SELECT commodity_key, market_key, unnest(
        generate_series(first_day::TIMESTAMP, last_day + INTERVAL 6 DAY, INTERVAL 1 DAY)
    )::DATE AS date_key
    FROM span
),
week AS (
    SELECT
        *,
        CASE WHEN count(price) OVER last_7 >= 3 THEN avg(price) OVER last_7 END AS base_price
    FROM every_day
    LEFT JOIN forecast_price USING (commodity_key, market_key, date_key)
    WINDOW last_7 AS (
        PARTITION BY commodity_key, market_key ORDER BY date_key
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    )
)
SELECT
    commodity_key,
    market_key,
    date_key,
    base_price,

    -- Inputs: today and earlier.
    COALESCE(price, lag(price, 1) OVER by_day, lag(price, 2) OVER by_day) / base_price - 1
        AS latest_against_week,
    base_price / lag(base_price, 7) OVER by_day - 1 AS change_since_7,
    base_price / lag(base_price, 14) OVER by_day - 1 AS change_since_14,
    base_price / lag(base_price, 28) OVER by_day - 1 AS change_since_28,
    base_price / lag(base_price, 56) OVER by_day - 1 AS change_since_56,
    base_price / lag(base_price, 91) OVER by_day - 1 AS change_since_91,
    -- 364 days is 52 whole weeks, so the day of the week matches.
    base_price / lag(base_price, 364) OVER by_day - 1 AS change_since_364,
    lag(base_price, 350) OVER by_day / lag(base_price, 364) OVER by_day - 1
        AS next_14_last_year,
    CASE WHEN count(price) OVER last_365 >= 120
        THEN base_price / avg(price) OVER last_365 - 1 END AS against_year,
    CASE WHEN count(price) OVER last_28 >= 10 THEN stddev_samp(ln(price)) OVER last_28 END
        AS spread_28,
    (count(price) OVER last_28)::INTEGER AS reports_28,

    -- Outcomes: later days only.
    (count(price) OVER next_14)::INTEGER AS reports_next_14,
    median(price) OVER around_7 / base_price - 1 AS change_7,
    median(price) OVER around_14 / base_price - 1 AS change_14,
    median(price) OVER around_28 / base_price - 1 AS change_28
FROM week
WINDOW
    by_day AS (PARTITION BY commodity_key, market_key ORDER BY date_key),
    last_28 AS (by_day ROWS BETWEEN 27 PRECEDING AND CURRENT ROW),
    last_365 AS (by_day ROWS BETWEEN 364 PRECEDING AND CURRENT ROW),
    next_14 AS (by_day ROWS BETWEEN 1 FOLLOWING AND 14 FOLLOWING),
    around_7 AS (by_day ROWS BETWEEN 5 FOLLOWING AND 7 FOLLOWING),
    around_14 AS (by_day ROWS BETWEEN 12 FOLLOWING AND 14 FOLLOWING),
    around_28 AS (by_day ROWS BETWEEN 26 FOLLOWING AND 28 FOLLOWING);

-- The middle of each 3 reports in a row, so that one strange price is not a jump.
CREATE OR REPLACE TEMP TABLE forecast_three AS
SELECT
    commodity_key,
    market_key,
    lag(date_key, 2) OVER by_report AS first_day,
    date_key AS last_day,
    median(price) OVER (by_report ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS middle_price
FROM forecast_price
WINDOW by_report AS (PARTITION BY commodity_key, market_key ORDER BY date_key)
QUALIFY first_day IS NOT NULL;

CREATE OR REPLACE TABLE forecast_row AS
WITH peak AS (
    SELECT d.commodity_key, d.market_key, d.date_key, max(t.middle_price) AS highest
    FROM forecast_day AS d
    JOIN forecast_three AS t
        ON t.commodity_key = d.commodity_key AND t.market_key = d.market_key
        AND t.first_day > d.date_key AND t.last_day <= d.date_key + 14
    GROUP BY d.commodity_key, d.market_key, d.date_key
),
harvest AS (
    SELECT DISTINCT commodity_key, month FROM dim_harvest_month WHERE is_main
),
data_end AS (
    SELECT max(date_key) AS last_day FROM forecast_price
)
SELECT
    d.commodity_key,
    d.market_key,
    m.state_key,
    d.date_key,
    d.base_price,

    d.latest_against_week,
    d.change_since_7,
    d.change_since_14,
    d.change_since_28,
    d.change_since_56,
    d.change_since_91,
    d.change_since_364,
    d.next_14_last_year,
    d.against_year,
    d.spread_28,
    d.reports_28,
    median(d.change_since_7) OVER same_state AS state_since_7,
    median(d.change_since_14) OVER same_state AS state_since_14,
    median(d.change_since_28) OVER same_state AS state_since_28,
    median(d.change_since_7) OVER all_india AS india_since_7,
    median(d.change_since_14) OVER all_india AS india_since_14,
    median(d.change_since_28) OVER all_india AS india_since_28,
    d.base_price / median(d.base_price) OVER all_india - 1 AS against_india,
    dayofyear(d.date_key)::INTEGER AS day_of_year,
    -- Festival dates are published ahead of time, so the next one is known.
    (f.date - d.date_key)::INTEGER AS days_to_festival,
    h.month IS NOT NULL AS is_main_harvest,

    -- An outcome is unknown, not "no jump", if its days are not over or have too few reports.
    d.reports_next_14,
    CASE WHEN d.date_key + 14 <= e.last_day AND d.reports_next_14 >= 6
        THEN p.highest / d.base_price - 1 END AS rise_14,
    CASE WHEN d.date_key + 7 <= e.last_day THEN d.change_7 END AS change_7,
    CASE WHEN d.date_key + 14 <= e.last_day THEN d.change_14 END AS change_14,
    CASE WHEN d.date_key + 28 <= e.last_day THEN d.change_28 END AS change_28
FROM forecast_day AS d
CROSS JOIN data_end AS e
JOIN dim_market AS m USING (market_key)
LEFT JOIN peak AS p USING (commodity_key, market_key, date_key)
LEFT JOIN harvest AS h ON h.commodity_key = d.commodity_key AND h.month = month(d.date_key)
ASOF LEFT JOIN (SELECT DISTINCT date FROM seed_festival) AS f ON f.date >= d.date_key
WHERE d.base_price IS NOT NULL
WINDOW
    same_state AS (PARTITION BY d.commodity_key, m.state_key, d.date_key),
    all_india AS (PARTITION BY d.commodity_key, d.date_key);
ALTER TABLE forecast_row ADD PRIMARY KEY (commodity_key, market_key, date_key);

DROP TABLE forecast_price;
DROP TABLE forecast_day;
DROP TABLE forecast_three;
