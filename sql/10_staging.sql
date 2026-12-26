-- One shape for every source: real dates, rupees per kg and shared keys.
-- Nothing is dropped except rows outside the project's scope: anything before 2015, and city
-- rows that are not retail prices of our commodities. Values that cannot be read
-- or matched become NULL, and 20_clean.sql rejects them with a reason.

CREATE OR REPLACE VIEW stg_state_price AS
SELECT
    r.source,
    r.raw_id,
    r.date_text,
    CASE r.source
        WHEN 'retail' THEN TRY_STRPTIME(r.date_text, '%Y-%m-%d')
        ELSE TRY_STRPTIME(r.date_text, '%d-%m-%Y')
    END::DATE AS date,
    c.commodity_key,
    -- Codes are joined, not names: "Andaman and Nicobar" is spelled two ways.
    s.state_key,
    TRY_CAST(r.price_text AS DOUBLE) / CASE r.source WHEN 'retail' THEN 1 ELSE 100 END
        AS price_per_kg
FROM raw_state_price AS r
LEFT JOIN seed_commodity AS c ON c.idp_name = r.commodity
LEFT JOIN seed_state AS s ON s.state_key = TRY_CAST(r.state_code AS INTEGER);

-- The Kaggle copy of the government's mandi prices is complete up to August 2025 and has gaps after
-- that. Our own download has gaps too, so it only fills the days Kaggle lacks for a mandi and
-- commodity.
CREATE OR REPLACE VIEW stg_mandi_named AS
WITH named AS (
    SELECT
        r.*,
        s.state_key,
        c.commodity_key,
        mandi_name(r.market) AS base_name,
        CASE r.origin
            WHEN 'kaggle' THEN TRY_STRPTIME(r.date_text, '%Y-%m-%d')
            ELSE TRY_STRPTIME(r.date_text, '%d/%m/%Y')
        END::DATE AS date
    FROM raw_mandi_price AS r
    LEFT JOIN seed_gov_state AS s ON s.state = r.state
    LEFT JOIN seed_commodity AS c ON tidy_name(c.gov_name) = tidy_name(r.commodity)
)
SELECT n.*
FROM named AS n
LEFT JOIN (
    SELECT DISTINCT state_key, base_name, commodity_key, date FROM named WHERE origin = 'kaggle'
) AS k USING (state_key, base_name, commodity_key, date)
WHERE (n.origin = 'kaggle' OR k.date IS NULL)
    -- An unreadable date stays in, so that it is rejected rather than lost.
    AND COALESCE(n.date >= DATE '2015-01-01', true);

CREATE OR REPLACE VIEW stg_market AS
SELECT
    row_number() OVER (ORDER BY state_key, base_name)::INTEGER AS market_key,
    state_key,
    base_name AS market
FROM (SELECT DISTINCT state_key, base_name FROM stg_mandi_named)
WHERE state_key IS NOT NULL AND base_name <> '';

CREATE OR REPLACE VIEW stg_mandi_price AS
SELECT
    'mandi' AS source,
    r.raw_id,
    r.date_text,
    r.date,
    r.commodity_key,
    m.market_key,
    r.state_key,
    r.base_name AS market,
    tidy_name(r.variety) AS variety,
    r.grade,
    -- A minimum or maximum of 0 means it was not recorded. The modal price beside it is good.
    NULLIF(TRY_CAST(r.min_text AS DOUBLE), 0) / 100 AS min_per_kg,
    TRY_CAST(r.modal_text AS DOUBLE) / 100 AS modal_per_kg,
    NULLIF(TRY_CAST(r.max_text AS DOUBLE), 0) / 100 AS max_per_kg
FROM stg_mandi_named AS r
LEFT JOIN stg_market AS m ON m.state_key = r.state_key AND m.market = r.base_name;

CREATE OR REPLACE VIEW stg_city AS
SELECT
    r.city_key,
    COALESCE(f.city, r.city) AS city,
    COALESCE(f.state_key, s.state_key) AS state_key,
    COALESCE(f.latitude, r.latitude) AS latitude,
    COALESCE(f.longitude, r.longitude) AS longitude,
    r.city <> 'National Average' AND r.city NOT LIKE '%Zone' AS is_city
FROM (
    -- The latest row wins if a city's details ever changed.
    SELECT
        TRY_CAST(market_id AS INTEGER) AS city_key,
        arg_max(market, date) AS city,
        arg_max(admin1, date) AS admin1,
        TRY_CAST(arg_max(latitude, date) AS DOUBLE) AS latitude,
        TRY_CAST(arg_max(longitude, date) AS DOUBLE) AS longitude
    FROM raw_city_price
    GROUP BY 1
) AS r
LEFT JOIN seed_wfp_state AS s ON s.admin1 = r.admin1
LEFT JOIN seed_wfp_city_fix AS f ON f.market_id = r.city_key;

CREATE OR REPLACE VIEW stg_city_price AS
SELECT
    'city' AS source,
    r.raw_id,
    r.date AS date_text,
    -- The file labels each month with its 15th.
    date_trunc('month', TRY_STRPTIME(r.date, '%Y-%m-%d'))::DATE AS date,
    c.commodity_key,
    TRY_CAST(r.market_id AS INTEGER) AS city_key,
    m.state_key,
    m.is_city,
    TRY_CAST(r.price AS DOUBLE) AS price_per_kg
FROM raw_city_price AS r
JOIN seed_commodity AS c ON c.wfp_name = r.commodity
LEFT JOIN stg_city AS m ON m.city_key = TRY_CAST(r.market_id AS INTEGER)
WHERE r.pricetype = 'Retail' AND r.currency = 'INR' AND r.unit = 'KG'
    -- An unreadable date stays in, so that it is rejected rather than lost.
    AND COALESCE(TRY_STRPTIME(r.date, '%Y-%m-%d') >= DATE '2015-01-01', true);
