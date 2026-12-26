-- Page 2 of the dashboard: how fast shop prices follow mandi prices, for tomato, onion and potato.
-- Rice and wheat rarely make big moves. The limits come from the one-row table reaction_setting,
-- which marts.py fills, so that the conclusion can be tested with other limits.

-- One mandi, wholesale and shop price per state and day.
CREATE OR REPLACE TEMP TABLE daily_price AS
WITH every_price AS (
    SELECT 'mandi' AS source, date_key, state_key, commodity_key, median(modal_per_kg) AS price
    FROM fct_mandi_price_daily JOIN dim_market USING (market_key)
    GROUP BY ALL
    UNION ALL
    SELECT 'wholesale', date_key, state_key, commodity_key, price_per_kg
    FROM fct_wholesale_price_daily
    UNION ALL
    SELECT 'shop', date_key, state_key, commodity_key, price_per_kg FROM fct_retail_price_daily
)
SELECT source, date_key, state_key, commodity_key, price
FROM every_price
JOIN dim_commodity USING (commodity_key)
LEFT JOIN fct_day_check AS day USING (date_key, commodity_key)
CROSS JOIN reaction_setting AS setting
WHERE commodity IN ('tomato', 'onion', 'potato')
    AND date_key BETWEEN setting.first_day AND setting.last_day
    AND NOT (setting.skip_suspect AND COALESCE(day.is_suspect, false));

-- The median of the last 7 days calms single odd prices. It needs at least 3 prices.
CREATE OR REPLACE TEMP TABLE calm_price AS
SELECT source, date_key, state_key, commodity_key, ln(typical) AS log_price
FROM (
    SELECT
        source, date_key, state_key, commodity_key,
        median(price) OVER week AS typical,
        count(*) OVER week AS prices
    FROM daily_price
    WINDOW week AS (
        PARTITION BY source, state_key, commodity_key
        ORDER BY date_key RANGE BETWEEN INTERVAL 6 DAYS PRECEDING AND CURRENT ROW
    )
)
WHERE prices >= 3;

-- The change over 14 days. Changes of over 7 times (2 on this scale) are recording mistakes.
CREATE OR REPLACE TEMP TABLE price_change AS
SELECT now.source, now.date_key, now.state_key, now.commodity_key,
    now.log_price - before.log_price AS change
FROM calm_price AS now
JOIN calm_price AS before
    ON before.source = now.source
    AND before.state_key = now.state_key
    AND before.commodity_key = now.commodity_key
    AND before.date_key = now.date_key - 14
WHERE abs(now.log_price - before.log_price) < 2;

-- Part 1: compare each change with the shop's change 0 to 28 days later -----------------------

-- The sums a correlation needs, per state, so that states can be resampled cheaply.
CREATE OR REPLACE TEMP TABLE lag_sums AS
SELECT
    first.commodity_key, first.source, lag.days::INTEGER AS lag_days, first.state_key,
    count(*)::DOUBLE AS n,
    sum(first.change) AS x, sum(shop.change) AS y,
    sum(first.change * first.change) AS xx, sum(shop.change * shop.change) AS yy,
    sum(first.change * shop.change) AS xy
FROM price_change AS first
CROSS JOIN range(0, 29) AS lag(days)
JOIN price_change AS shop
    ON shop.source = 'shop'
    AND shop.state_key = first.state_key
    AND shop.commodity_key = first.commodity_key
    AND shop.date_key = first.date_key + lag.days::INTEGER
WHERE first.source <> 'shop'
GROUP BY ALL;

-- Sample 0 is the real data. Samples 1 to 1,000 draw the same number of states at random, with
-- repeats, to show how much the answer depends on which states report. hash() makes the draw the
-- same in every run.
CREATE OR REPLACE TEMP TABLE lag_score AS
WITH state_list AS (
    SELECT commodity_key, source, state_key,
        row_number() OVER (PARTITION BY commodity_key, source ORDER BY state_key) - 1 AS position,
        count(*) OVER (PARTITION BY commodity_key, source) AS states
    FROM (SELECT DISTINCT commodity_key, source, state_key FROM lag_sums)
), draw AS (
    SELECT 0 AS sample, commodity_key, source, state_key FROM state_list
    UNION ALL
    SELECT picked.sample, picked.commodity_key, picked.source, chosen.state_key
    FROM (
        SELECT sample.number AS sample, s.commodity_key, s.source,
            hash(sample.number, s.position, s.commodity_key) % s.states AS position
        FROM state_list AS s CROSS JOIN range(1, 1001) AS sample(number)
    ) AS picked
    JOIN state_list AS chosen USING (commodity_key, source, position)
), total AS (
    SELECT sample, commodity_key, source, lag_days,
        sum(n) AS n, sum(x) AS x, sum(y) AS y, sum(xx) AS xx, sum(yy) AS yy, sum(xy) AS xy
    FROM draw JOIN lag_sums USING (commodity_key, source, state_key)
    GROUP BY ALL
)
SELECT sample, commodity_key, source, lag_days,
    -- Rounded, because the last digits of a sum depend on the order it is added up in.
    round((n * xy - x * y) / sqrt((n * xx - x * x) * (n * yy - y * y)), 9) AS score
FROM total
WHERE (n * xx - x * x) > 1e-9 AND (n * yy - y * y) > 1e-9;

CREATE OR REPLACE TABLE mart_lag AS
SELECT
    commodity_key, source, lag_days,
    max(score) FILTER (sample = 0) AS match_score,
    quantile_cont(score, 0.05) FILTER (sample > 0) AS low,
    quantile_cont(score, 0.95) FILTER (sample > 0) AS high
FROM lag_score
GROUP BY ALL;
ALTER TABLE mart_lag ADD PRIMARY KEY (commodity_key, source, lag_days);

CREATE OR REPLACE TABLE mart_best_lag AS
WITH best AS (
    SELECT sample, commodity_key, source, lag_days
    FROM lag_score
    QUALIFY row_number() OVER (
        PARTITION BY sample, commodity_key, source ORDER BY score DESC, lag_days
    ) = 1
)
SELECT
    commodity_key, source,
    max(lag_days) FILTER (sample = 0) AS best_lag_days,
    quantile_disc(lag_days, 0.05) FILTER (sample > 0) AS low,
    quantile_disc(lag_days, 0.95) FILTER (sample > 0) AS high
FROM best
GROUP BY ALL;
ALTER TABLE mart_best_lag ADD PRIMARY KEY (commodity_key, source);

-- Part 2: what shops do after a big move at the mandi -----------------------------------------

-- An event is the first day of a big 14-day move, with none the same way in the 28 days before.
CREATE OR REPLACE TEMP TABLE big_move AS
WITH moves AS (
    SELECT date_key, state_key, commodity_key,
        CASE WHEN change > 0 THEN 'rise' ELSE 'fall' END AS direction
    FROM price_change CROSS JOIN reaction_setting
    -- A tiny allowance, so that a move of exactly the limit counts.
    WHERE source = 'mandi'
        AND (change >= ln(1 + rise) - 1e-9 OR change <= -ln(1 + rise) + 1e-9)
)
SELECT date_key, state_key, commodity_key, direction
FROM moves
QUALIFY date_key - COALESCE(
    lag(date_key) OVER (PARTITION BY state_key, commodity_key, direction ORDER BY date_key),
    DATE '1900-01-01'
) > 28;

-- Prices from 14 days before to 42 days after. Only events with both prices on every one of the
-- 9 days are used, so the line never moves because the group behind it changed.
CREATE OR REPLACE TABLE mart_reaction AS
WITH path AS (
    SELECT
        event.commodity_key, event.direction, event.state_key, event.date_key,
        step.days::INTEGER AS day_offset,
        exp(mandi.log_price - first_value(mandi.log_price) OVER event_path) - 1 AS mandi_change,
        exp(shop.log_price - first_value(shop.log_price) OVER event_path) - 1 AS shop_change,
        exp(mandi.log_price) - exp(first_value(mandi.log_price) OVER event_path) AS mandi_rupees,
        exp(shop.log_price) - exp(first_value(shop.log_price) OVER event_path) AS shop_rupees,
        count(*) OVER (
            PARTITION BY event.commodity_key, event.direction, event.state_key, event.date_key
        ) AS points
    FROM big_move AS event
    CROSS JOIN range(-14, 43, 7) AS step(days)
    JOIN calm_price AS mandi
        ON mandi.source = 'mandi'
        AND mandi.state_key = event.state_key
        AND mandi.commodity_key = event.commodity_key
        AND mandi.date_key = event.date_key + step.days::INTEGER
    JOIN calm_price AS shop
        ON shop.source = 'shop'
        AND shop.state_key = event.state_key
        AND shop.commodity_key = event.commodity_key
        AND shop.date_key = event.date_key + step.days::INTEGER
    WINDOW event_path AS (
        PARTITION BY event.commodity_key, event.direction, event.state_key, event.date_key
        ORDER BY step.days
    )
)
SELECT
    commodity_key, direction, day_offset,
    median(mandi_change) AS mandi_change,
    median(shop_change) AS shop_change,
    -- The share of the mandi's change that shops have passed on, from the day of the event.
    CASE WHEN day_offset >= 0 THEN median(shop_change) / median(mandi_change) END AS passed_on,
    -- The same in rupees per kg. A shop price is higher than a mandi price, so an equal rise in
    -- rupees is a smaller percentage for the shop.
    CASE WHEN day_offset >= 0 THEN median(shop_rupees) / median(mandi_rupees) END
        AS rupees_passed_on,
    count(*)::INTEGER AS events,
    any_value(found.events)::INTEGER AS events_found
FROM path
JOIN (
    SELECT commodity_key, direction, count(*) AS events FROM big_move GROUP BY ALL
) AS found USING (commodity_key, direction)
WHERE points = 9
GROUP BY commodity_key, direction, day_offset;
ALTER TABLE mart_reaction ADD PRIMARY KEY (commodity_key, direction, day_offset);

-- Part 3: is a jump at the mandi a useful warning? --------------------------------------------

-- How often the shop price rises over 5% within 4 weeks of a jump, and within any 4 weeks. It is
-- read 7, 14, 21 and 28 days later, and all of them are needed.
CREATE OR REPLACE TABLE mart_after_jump AS
WITH four_weeks AS (
    SELECT now.state_key, now.commodity_key, now.date_key,
        max(later.log_price) - any_value(now.log_price) AS most
    FROM calm_price AS now
    CROSS JOIN range(7, 29, 7) AS step(days)
    JOIN calm_price AS later
        ON later.source = 'shop'
        AND later.state_key = now.state_key
        AND later.commodity_key = now.commodity_key
        AND later.date_key = now.date_key + step.days::INTEGER
    WHERE now.source = 'shop'
    GROUP BY ALL
    HAVING count(*) = 4
)
SELECT
    commodity_key,
    count(jump.date_key)::INTEGER AS jumps,
    avg((most > ln(1.05))::INTEGER) FILTER (jump.date_key IS NOT NULL) AS rose_after_jump,
    avg((most > ln(1.05))::INTEGER) AS rose_usually,
    avg((most <= 1e-9)::INTEGER) FILTER (jump.date_key IS NOT NULL) AS not_risen_after_jump
FROM four_weeks
LEFT JOIN (SELECT * FROM big_move WHERE direction = 'rise') AS jump
    USING (state_key, commodity_key, date_key)
GROUP BY commodity_key
HAVING count(jump.date_key) > 0;
ALTER TABLE mart_after_jump ADD PRIMARY KEY (commodity_key);

DROP TABLE daily_price;
DROP TABLE calm_price;
DROP TABLE price_change;
DROP TABLE lag_sums;
DROP TABLE lag_score;
DROP TABLE big_move;
