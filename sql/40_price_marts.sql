-- Page 1 of the dashboard: mandi, wholesale and shop prices side by side.
-- A month needs at least 5 days with prices. Months without enough days are left out, not zero.

-- Each city's shop price beside the price at its matched mandi.
CREATE OR REPLACE TABLE mart_city_month AS
WITH mandi_month AS (
    SELECT
        date_trunc('month', date_key)::DATE AS month_key,
        market_key,
        commodity_key,
        median(modal_per_kg) AS mandi_per_kg,
        count(*)::INTEGER AS mandi_days
    FROM fct_mandi_price_daily
    GROUP BY ALL
    HAVING count(*) >= 5
)
SELECT
    shop.month_key,
    shop.city_key,
    shop.commodity_key,
    shop.price_per_kg AS shop_per_kg,
    mandi.mandi_per_kg,
    mandi.mandi_days,
    mandi.mandi_per_kg / shop.price_per_kg AS mandi_share,
    link.match,
    -- The mandi price of rice is often above the shop price, so the varieties seem to differ.
    commodity.commodity = 'rice' AS is_weak
FROM fct_retail_price_city_monthly AS shop
JOIN map_city_market AS link USING (city_key, commodity_key)
JOIN mandi_month AS mandi USING (month_key, market_key, commodity_key)
JOIN dim_commodity AS commodity USING (commodity_key)
-- Mandis sell whole pulses and shops sell split dal, so those are never compared.
WHERE commodity.mandi_like_for_like;
ALTER TABLE mart_city_month ADD PRIMARY KEY (month_key, city_key, commodity_key);

-- Each state's wholesale price beside its shop price, from the same department.
CREATE OR REPLACE TABLE mart_state_month AS
WITH paired AS (
    SELECT
        date_trunc('month', date_key)::DATE AS month_key,
        state_key,
        commodity_key,
        wholesale.price_per_kg AS wholesale,
        shop.price_per_kg AS shop,
        COALESCE(day.is_suspect, false) AS is_suspect
    FROM fct_wholesale_price_daily AS wholesale
    JOIN fct_retail_price_daily AS shop USING (date_key, state_key, commodity_key)
    LEFT JOIN fct_day_check AS day USING (date_key, commodity_key)
)
SELECT
    month_key,
    state_key,
    commodity_key,
    median(wholesale) AS wholesale_per_kg,
    median(shop) AS shop_per_kg,
    median(wholesale / shop) AS wholesale_share,
    CASE WHEN count(*) FILTER (NOT is_suspect) >= 5
        THEN median(wholesale / shop) FILTER (NOT is_suspect) END AS wholesale_share_clean,
    count(*)::INTEGER AS paired_days
FROM paired
GROUP BY month_key, state_key, commodity_key
HAVING count(*) >= 5;
ALTER TABLE mart_state_month ADD PRIMARY KEY (month_key, state_key, commodity_key);

-- All three prices, using only days when a state has all of them, so the steps are comparable.
CREATE OR REPLACE TABLE mart_three_levels AS
WITH state_mandi AS (
    SELECT date_key, market.state_key, commodity_key, median(modal_per_kg) AS mandi
    FROM fct_mandi_price_daily
    JOIN dim_market AS market USING (market_key)
    JOIN dim_commodity AS commodity USING (commodity_key)
    WHERE commodity.mandi_like_for_like
    GROUP BY ALL
)
SELECT
    date_trunc('month', date_key)::DATE AS month_key,
    state_key,
    commodity_key,
    median(mandi) AS mandi_per_kg,
    median(wholesale.price_per_kg) AS wholesale_per_kg,
    median(shop.price_per_kg) AS shop_per_kg,
    count(*)::INTEGER AS days
FROM state_mandi
JOIN fct_wholesale_price_daily AS wholesale USING (date_key, state_key, commodity_key)
JOIN fct_retail_price_daily AS shop USING (date_key, state_key, commodity_key)
GROUP BY ALL
HAVING count(*) >= 5;
ALTER TABLE mart_three_levels ADD PRIMARY KEY (month_key, state_key, commodity_key);
