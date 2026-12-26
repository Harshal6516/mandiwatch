-- Split every staged row into a clean table or rejected_rows. A row gets the first reason that
-- applies, and later rules only see rows that passed the earlier ones.

CREATE OR REPLACE TEMP TABLE checked_row AS
WITH every_row AS (
    SELECT source, raw_id, date_text, date, commodity_key, state_key AS place_key, true AS is_city,
        NULL AS variety, NULL AS grade,
        price_per_kg AS low, price_per_kg AS price, price_per_kg AS high
    FROM stg_state_price
    UNION ALL
    SELECT source, raw_id, date_text, date, commodity_key, city_key, is_city, NULL, NULL,
        price_per_kg, price_per_kg, price_per_kg
    FROM stg_city_price
    UNION ALL
    SELECT source, raw_id, date_text, date, commodity_key, market_key, true, variety, grade,
        min_per_kg, modal_per_kg, max_per_kg
    FROM stg_mandi_price
)
SELECT
    *,
    CASE
        WHEN date IS NULL OR date < DATE '2015-01-01' OR date > current_date THEN 'bad_date'
        WHEN commodity_key IS NULL THEN 'unknown_commodity'
        WHEN NOT is_city THEN 'not_a_city'
        WHEN place_key IS NULL THEN 'unknown_place'
        -- Mandi rows may lack a minimum or maximum. COALESCE skips the rules for those.
        WHEN price IS NULL THEN 'missing_price'
        WHEN price <= 0 OR COALESCE(low <= 0, false) OR COALESCE(high <= 0, false)
            THEN 'price_not_positive'
        -- Under half a rupee per kg is a recording mistake. In 2026 Patti's tomato prices slid to
        -- 0.0001, too slowly for the jump rule below. Rows rejected here never count as earlier rows.
        WHEN source = 'mandi' AND price < 0.5 THEN 'price_too_low'
        WHEN COALESCE(low > price, false) OR COALESCE(price > high, false)
            THEN 'min_modal_max_order'
        -- A few mandis list two products under one name. seeds/other_product.csv says which one is
        -- not the food the shops sell.
        WHEN source = 'mandi' AND EXISTS (
            SELECT 1
            FROM seed_other_product AS o
            JOIN seed_commodity AS c USING (commodity)
            JOIN stg_market AS m ON m.state_key = o.state_key AND m.market = o.mandi
            WHERE c.commodity_key = every_row.commodity_key AND m.market_key = every_row.place_key
                AND o.variety = every_row.variety
        ) THEN 'other_product'
    END AS reason
FROM every_row;

-- The same prices twice for one day: keep the first.
CREATE OR REPLACE TEMP TABLE repeated_row AS
SELECT source, raw_id, 'duplicate' AS reason
FROM checked_row
WHERE COALESCE(reason, 'price_too_low') = 'price_too_low'
QUALIFY row_number() OVER (
    PARTITION BY source, commodity_key, place_key, variety, grade, date, low, price, high
    ORDER BY raw_id
) > 1;

-- Different prices for one day: nothing says which is right, so none is kept.
-- A price that is too low still counts here, because its twin is often wrong too: one mandi listed
-- tomato at both 0.16 and 1,600 rupees per kg for a day when the usual price was 20.
CREATE OR REPLACE TEMP TABLE conflicting_row AS
SELECT source, raw_id, 'conflicting_duplicate' AS reason
FROM checked_row
ANTI JOIN repeated_row USING (source, raw_id)
WHERE COALESCE(reason, 'price_too_low') = 'price_too_low'
QUALIFY count(*) OVER (
    PARTITION BY source, commodity_key, place_key, variety, grade, date
) > 1;

-- A price over 10 times, or under a tenth of, the median of the 7 rows before it. Only earlier
-- rows are used, so cleaning never leaks the future into the forecast. Rows rejected here still
-- count in later medians, so a lasting change of level is accepted after a few days.
-- City prices are monthly, so 7 rows are 7 months and a real shortage can pass 10 times: the rule
-- rejected tomatoes in 5 cities in July 2023, when 159 cities had a median of 111 rupees.
CREATE OR REPLACE TEMP TABLE jumping_row AS
SELECT source, raw_id, 'jump_over_10x' AS reason
FROM (
    SELECT
        source, raw_id, price,
        median(price) OVER earlier AS usual,
        count(*) OVER earlier AS earlier_rows
    FROM checked_row
    ANTI JOIN repeated_row USING (source, raw_id)
    ANTI JOIN conflicting_row USING (source, raw_id)
    WHERE reason IS NULL AND source <> 'city'
    WINDOW earlier AS (
        PARTITION BY source, commodity_key, place_key, variety, grade
        ORDER BY date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
    )
)
WHERE earlier_rows >= 3 AND (price > 10 * usual OR price < usual / 10);

CREATE OR REPLACE TABLE rejected_rows AS
SELECT c.source, c.raw_id, c.date_text, c.commodity_key, c.place_key, c.price AS price_per_kg,
    COALESCE(c.reason, later.reason) AS reason
FROM checked_row AS c
LEFT JOIN (
    FROM repeated_row UNION ALL FROM conflicting_row UNION ALL FROM jumping_row
) AS later USING (source, raw_id)
WHERE COALESCE(c.reason, later.reason) IS NOT NULL;

CREATE OR REPLACE TABLE clean_state_price AS
SELECT s.* EXCLUDE (date_text) FROM stg_state_price AS s
ANTI JOIN rejected_rows USING (source, raw_id);

CREATE OR REPLACE TABLE clean_mandi_price AS
SELECT s.* EXCLUDE (date_text) FROM stg_mandi_price AS s
ANTI JOIN rejected_rows USING (source, raw_id);

CREATE OR REPLACE TABLE clean_city_price AS
SELECT s.* EXCLUDE (date_text) FROM stg_city_price AS s
ANTI JOIN rejected_rows USING (source, raw_id);

DROP TABLE checked_row;
DROP TABLE repeated_row;
DROP TABLE conflicting_row;
DROP TABLE jumping_row;
