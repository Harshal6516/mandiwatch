-- Page 3 of the dashboard: when each food is usually cheap or expensive.
-- A month's price is compared with the average of the 12 months around it in the same city, so
-- inflation and expensive cities do not look like a season. 100 means a normal price.

CREATE OR REPLACE TEMP TABLE season_ratio AS
WITH monthly AS (
    SELECT 'city' AS level, city_key AS place_key, commodity_key, month_key, price_per_kg AS price
    FROM fct_retail_price_city_monthly
    UNION ALL
    -- The city file has almost no gram, so gram uses state prices.
    SELECT 'state', state_key, commodity_key, date_trunc('month', date_key)::DATE,
        median(price_per_kg)
    FROM fct_retail_price_daily JOIN dim_commodity USING (commodity_key)
    WHERE commodity = 'gram'
    GROUP BY ALL
    HAVING count(*) >= 5
), chosen AS (
    SELECT * FROM monthly
    JOIN dim_commodity USING (commodity_key)
    WHERE (commodity = 'gram') = (level = 'state')
    QUALIFY count(*) OVER (PARTITION BY level, place_key, commodity_key) >= 80
)
SELECT level, place_key, commodity_key, year(month_key) AS year, month(month_key) AS month,
    100 * price / usual AS ratio
FROM (
    SELECT *, avg(price) OVER around AS usual, count(*) OVER around AS months
    FROM chosen
    WINDOW around AS (
        PARTITION BY level, place_key, commodity_key
        ORDER BY month_key RANGE BETWEEN INTERVAL 6 MONTHS PRECEDING AND INTERVAL 5 MONTHS FOLLOWING
    )
)
WHERE months >= 11;

-- The median place in each year, then the median year, so one wild year cannot make a season.
CREATE OR REPLACE TABLE mart_season AS
WITH yearly AS (
    SELECT commodity_key, year, month, median(ratio) AS ratio
    FROM season_ratio
    GROUP BY ALL
    HAVING count(*) >= 10
), summary AS (
    SELECT
        commodity_key, month::INTEGER AS month,
        round(median(ratio), 6) AS season_index,
        round(min(ratio), 6) AS lowest_index,
        round(max(ratio), 6) AS highest_index,
        count(*)::INTEGER AS years,
        -- A tiny allowance, so that a flat price is not above or below itself.
        count(*) FILTER (ratio > 100 + 1e-6)::INTEGER AS years_above_normal,
        count(*) FILTER (ratio < 100 - 1e-6)::INTEGER AS years_below_normal
    FROM yearly
    GROUP BY commodity_key, month
)
SELECT
    *,
    -- A real season: at least 10 points between the dearest and cheapest month, and both held in
    -- at least 80% of years.
    max(season_index) OVER food - min(season_index) OVER food >= 10
        AND arg_max(years_above_normal / years, season_index) OVER food >= 0.8
        AND arg_min(years_below_normal / years, season_index) OVER food >= 0.8 AS is_seasonal
FROM summary
WINDOW food AS (PARTITION BY commodity_key);
ALTER TABLE mart_season ADD PRIMARY KEY (commodity_key, month);

CREATE OR REPLACE TABLE mart_season_city AS
SELECT
    commodity_key, place_key AS city_key, month::INTEGER AS month,
    round(median(ratio), 6) AS season_index,
    count(*)::INTEGER AS years
FROM season_ratio
WHERE level = 'city'
GROUP BY ALL
HAVING count(*) >= 5;
ALTER TABLE mart_season_city ADD PRIMARY KEY (commodity_key, city_key, month);

-- Which cities have enough data, so that the dashboard offers only those.
ALTER TABLE dim_city ADD COLUMN IF NOT EXISTS has_season BOOLEAN;
UPDATE dim_city SET has_season = city_key IN (SELECT city_key FROM mart_season_city);

-- Month names for the charts. The number keeps them in order.
CREATE OR REPLACE TABLE dim_month AS
SELECT number::INTEGER AS month, strftime(make_date(2020, number::INTEGER, 1), '%b') AS month_name
FROM range(1, 13) AS months(number);
ALTER TABLE dim_month ADD PRIMARY KEY (month);

DROP TABLE season_ratio;
