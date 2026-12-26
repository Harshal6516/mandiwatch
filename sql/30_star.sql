-- The final tables: facts hold prices, dimensions describe them. Later stages read only these.
-- A day without a price has no row. It is never filled in or set to 0.

-- Dimensions ---------------------------------------------------------------------------------

CREATE OR REPLACE TABLE dim_commodity AS
SELECT commodity_key, commodity, mandi_form, retail_form, mandi_like_for_like
FROM seed_commodity;
ALTER TABLE dim_commodity ADD PRIMARY KEY (commodity_key);

CREATE OR REPLACE TABLE dim_state AS
SELECT state_key, state AS state_name FROM seed_state;
ALTER TABLE dim_state ADD PRIMARY KEY (state_key);

CREATE OR REPLACE TABLE dim_market AS
SELECT m.market_key, m.market AS market_name, d.district_name, m.state_key
FROM stg_market AS m
-- Districts were renamed over the years. The latest name is used.
JOIN (
    SELECT c.market_key, arg_max(r.district, c.date) AS district_name
    FROM clean_mandi_price AS c
    JOIN raw_mandi_price AS r USING (raw_id)
    GROUP BY c.market_key
) AS d USING (market_key);
ALTER TABLE dim_market ADD PRIMARY KEY (market_key);

CREATE OR REPLACE TABLE dim_city AS
SELECT city_key, city, state_key, latitude, longitude
FROM stg_city
WHERE is_city AND city_key IN (SELECT city_key FROM clean_city_price);
ALTER TABLE dim_city ADD PRIMARY KEY (city_key);

-- One row for every day up to the latest price, with or without prices.
CREATE OR REPLACE TABLE dim_date AS
SELECT
    day::DATE AS date_key,
    date_trunc('month', day)::DATE AS month_start,
    year(day)::INTEGER AS year,
    month(day)::INTEGER AS month,
    isodow(day)::INTEGER AS day_of_week,  -- 1 is Monday
    isodow(day) >= 6 AS is_weekend,
    f.festival
FROM generate_series(
    TIMESTAMP '2015-01-01',
    (
        SELECT max(date)::TIMESTAMP FROM (
            SELECT date FROM clean_state_price
            UNION ALL SELECT date FROM clean_mandi_price
            UNION ALL SELECT date FROM clean_city_price
        )
    ),
    INTERVAL 1 DAY
) AS days (day)
LEFT JOIN (
    SELECT date, string_agg(festival, ', ' ORDER BY festival) AS festival
    FROM seed_festival
    GROUP BY date
) AS f ON f.date = day::DATE;
ALTER TABLE dim_date ADD PRIMARY KEY (date_key);

-- `basis` says how sure the months are. crop: printed for this crop. season: printed for the
-- season it grows in. unconfirmed: the official page could not be opened and checked.
CREATE OR REPLACE TABLE dim_harvest_month AS
SELECT commodity_key, season, month, is_main, basis, source_url FROM seed_harvest_month;
ALTER TABLE dim_harvest_month ADD PRIMARY KEY (commodity_key, season, month);

-- Facts --------------------------------------------------------------------------------------

-- A mandi can report several varieties and grades a day. They become one row. If only some of them
-- have a minimum or maximum, the others count with their modal price, so the range always holds
-- the typical price.
CREATE OR REPLACE TABLE fct_mandi_price_daily AS
SELECT
    date AS date_key,
    commodity_key,
    market_key,
    CASE WHEN count(min_per_kg) > 0 THEN min(COALESCE(min_per_kg, modal_per_kg)) END
        AS min_per_kg,
    median(modal_per_kg) AS modal_per_kg,
    CASE WHEN count(max_per_kg) > 0 THEN max(COALESCE(max_per_kg, modal_per_kg)) END
        AS max_per_kg,
    count(*)::INTEGER AS rows_used
FROM clean_mandi_price
GROUP BY ALL;
ALTER TABLE fct_mandi_price_daily ADD PRIMARY KEY (date_key, commodity_key, market_key);

CREATE OR REPLACE TABLE fct_wholesale_price_daily AS
SELECT date AS date_key, commodity_key, state_key, price_per_kg
FROM clean_state_price WHERE source = 'wholesale';
ALTER TABLE fct_wholesale_price_daily ADD PRIMARY KEY (date_key, commodity_key, state_key);

CREATE OR REPLACE TABLE fct_retail_price_daily AS
SELECT date AS date_key, commodity_key, state_key, price_per_kg
FROM clean_state_price WHERE source = 'retail';
ALTER TABLE fct_retail_price_daily ADD PRIMARY KEY (date_key, commodity_key, state_key);

CREATE OR REPLACE TABLE fct_retail_price_city_monthly AS
SELECT date AS month_key, commodity_key, city_key, price_per_kg FROM clean_city_price;
ALTER TABLE fct_retail_price_city_monthly ADD PRIMARY KEY (month_key, commodity_key, city_key);

-- Days when wholesale and shop prices do not fit together. See 25_day_check.sql.
CREATE OR REPLACE TABLE fct_day_check AS
SELECT date AS date_key, commodity_key, states, typical_ratio, is_suspect FROM day_check;
ALTER TABLE fct_day_check ADD PRIMARY KEY (date_key, commodity_key);

-- Links ---------------------------------------------------------------------------------------

-- The mandi each city's shop prices are compared with.
CREATE OR REPLACE TABLE map_city_market AS
SELECT d.market_id AS city_key, k.commodity_key, m.market_key, c.match
FROM seed_city_mandi AS c
JOIN seed_city_district AS d ON d.city = c.city
JOIN seed_commodity AS k ON k.gov_name = c.commodity
JOIN seed_gov_state AS s ON s.state = c.state
JOIN stg_market AS m ON m.state_key = s.state_key AND m.market = mandi_name(c.mandi)
WHERE d.market_id IN (SELECT city_key FROM dim_city)
    AND m.market_key IN (SELECT market_key FROM dim_market);
ALTER TABLE map_city_market ADD PRIMARY KEY (city_key, commodity_key);
