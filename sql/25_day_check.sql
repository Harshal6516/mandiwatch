-- Mark days when wholesale and shop prices do not fit together across the country. Nothing is
-- removed: the gap between the two is what the dashboard measures, so dropping odd gaps would
-- shape the answer. Results are shown with and without these days instead.
--
-- A day is suspect if the typical state has wholesale above the shop price, or under half of
-- that commodity's usual share of it. The check cannot tell which of the two prices is wrong.
-- A day is missing here, so not judged, if fewer than 5 states have both prices.

CREATE OR REPLACE TABLE day_check AS
WITH daily AS (
    SELECT
        commodity_key,
        date,
        count(*) AS states,
        median(wholesale.price_per_kg / retail.price_per_kg) AS typical_ratio
    FROM (FROM clean_state_price WHERE source = 'wholesale') AS wholesale
    JOIN (FROM clean_state_price WHERE source = 'retail') AS retail
        USING (commodity_key, state_key, date)
    GROUP BY commodity_key, date
    HAVING count(*) >= 5
)
SELECT
    *,
    typical_ratio > 1
        OR typical_ratio < median(typical_ratio) OVER (PARTITION BY commodity_key) / 2
        AS is_suspect
FROM daily;
