"""Write the measured numbers of Stage 1 into RESULTS.md.

Only the text between the two markers is replaced, so notes written by hand stay.
"""

from pathlib import Path

import duckdb

from mandiwatch import checks

START = "<!-- stage1:start -->"
END = "<!-- stage1:end -->"
GAP_DAYS = 5
GAPS_SHOWN = 3

STAGED = """
    SELECT source, raw_id FROM stg_state_price
    UNION ALL SELECT source, raw_id FROM stg_city_price
    UNION ALL SELECT source, raw_id FROM stg_mandi_price
"""
KEPT = """
    SELECT source, date, commodity_key, state_key AS place_key FROM clean_state_price
    UNION ALL SELECT source, date, commodity_key, city_key FROM clean_city_price
    UNION ALL SELECT source, date, commodity_key, market_key FROM clean_mandi_price
"""
# A gap is a run of missing days (or months, for cities) between two prices of one series, which
# is one commodity in one place.
GAPS = f"""
    WITH steps AS (
        SELECT source, date, lead(date) OVER (
            PARTITION BY source, commodity_key, place_key ORDER BY date
        ) AS next_date
        FROM (SELECT DISTINCT * FROM ({KEPT}))
    )
    SELECT
        source,
        CASE source WHEN 'city' THEN date + INTERVAL 1 MONTH ELSE date + 1 END::DATE AS first,
        CASE source WHEN 'city' THEN next_date - INTERVAL 1 MONTH ELSE next_date - 1 END::DATE
            AS last,
        CASE source WHEN 'city' THEN date_diff('month', date, next_date)
            ELSE next_date - date END - 1 AS length
    FROM steps
    WHERE length >= CASE source WHEN 'city' THEN 1 ELSE {GAP_DAYS} END
"""


def write_results(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """Replace the text between the markers in the file at `path`."""
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError(f"{path} needs one {START} line followed by one {END} line")
    before, after = text.split(START)[0], text.split(END)[1]
    path.write_text(f"{before}{START}\n{stage1(con)}\n{END}{after}", encoding="utf-8", newline="\n")


def stage1(con: duckdb.DuckDBPyConnection) -> str:
    """Every measured number of Stage 1, as Markdown."""

    def table(headers: str, sql: str) -> str:
        columns = headers.split(" | ")
        lines = [columns, ["---"] * len(columns)]
        lines += [[_text(value) for value in row] for row in con.sql(sql).fetchall()]
        return "\n".join(f"| {' | '.join(line)} |" for line in lines)

    passed = "\n".join(
        ["| Check | Bad rows |", "| --- | --- |"]
        + [f"| {name} | {bad:,} |" for name, bad in checks.run_checks(con).items()]
    )
    parts = [
        "Produced by `uv run python -m mandiwatch.build`.",
        "### Rows kept and rejected",
        table(
            "Source | Rows kept | Rows rejected | From | To | Places",
            f"""
            SELECT k.source, k.kept, COALESCE(r.rejected, 0), k.first, k.last,
                k.places || CASE k.source WHEN 'mandi' THEN ' mandis' WHEN 'city' THEN ' cities'
                    ELSE ' states' END
            FROM (
                SELECT source, count(*) AS kept, min(date) AS first, max(date) AS last,
                    count(DISTINCT place_key) AS places
                FROM ({KEPT}) GROUP BY source
            ) AS k
            LEFT JOIN (SELECT source, count(*) AS rejected FROM rejected_rows GROUP BY source) AS r
                USING (source)
            ORDER BY k.source
            """,
        ),
        "### Why rows were rejected",
        table(
            "Source | Reason | Rows | Share of source",
            f"""
            SELECT r.source, r.reason, count(*) AS rejected,
                printf('%.2f%%', 100.0 * count(*) / any_value(s.staged))
            FROM rejected_rows AS r
            JOIN (SELECT source, count(*) AS staged FROM ({STAGED}) GROUP BY source) AS s
                USING (source)
            GROUP BY r.source, r.reason
            ORDER BY r.source, rejected DESC, r.reason
            """,
        ),
        "### Rows left out because they are outside the project's scope",
        table(
            "Rows | Loaded | Used | Left out",
            """
            SELECT what, loaded, used, loaded - used
            FROM (
                SELECT 'City file: other items, wholesale prices, or before 2015' AS what,
                    (SELECT count(*) FROM raw_city_price) AS loaded,
                    (SELECT count(*) FROM stg_city_price) AS used
                UNION ALL
                SELECT 'Kaggle: other mandis and commodities',
                    (SELECT rows FROM raw_kaggle_size),
                    (SELECT count(*) FROM raw_mandi_price WHERE origin = 'kaggle')
                UNION ALL
                SELECT 'Mandi, own download: before 2015, or a day Kaggle already has',
                    (SELECT count(*) FROM raw_mandi_price WHERE origin = 'govdata'),
                    (SELECT count(*) FROM stg_mandi_price JOIN raw_mandi_price USING (raw_id)
                        WHERE origin = 'govdata')
            )
            """,
        ),
        "### Quality checks",
        passed,
        "### Gaps",
        f"A gap is {GAP_DAYS} or more missing days in a row for one commodity in one place, or any"
        " missing month for cities. Missing days stay missing. A series that stops early has no gap"
        " at its end, because no later price closes it.",
        table(
            "Source | Gaps | Series with a gap or more | Median length | Longest",
            f"""
            SELECT g.source, count(*), s.with_gap || ' of ' || s.series, median(g.length)::INTEGER,
                max(g.length)
            FROM ({GAPS}) AS g
            JOIN (
                SELECT source, count(*) AS series, count(*) FILTER (has_gap) AS with_gap
                FROM (
                    SELECT source, bool_or(step > CASE source WHEN 'city' THEN 1 ELSE {GAP_DAYS}
                        END) AS has_gap
                    FROM (
                        SELECT source, commodity_key, place_key,
                            CASE source
                                WHEN 'city' THEN date_diff('month', date, lead(date) OVER series)
                                ELSE lead(date) OVER series - date
                            END AS step
                        FROM (SELECT DISTINCT * FROM ({KEPT}))
                        WINDOW series AS (
                            PARTITION BY source, commodity_key, place_key ORDER BY date
                        )
                    )
                    GROUP BY source, commodity_key, place_key
                )
                GROUP BY source
            ) AS s USING (source)
            GROUP BY g.source, s.with_gap, s.series
            ORDER BY g.source
            """,
        ),
        f"The {GAPS_SHOWN} gaps per source that cost the most days across all series:",
        table(
            "Source | From | To | Length | Series",
            f"""
            SELECT source,
                CASE source WHEN 'city' THEN strftime(first, '%Y-%m') ELSE first::VARCHAR END,
                CASE source WHEN 'city' THEN strftime(last, '%Y-%m') ELSE last::VARCHAR END,
                length || CASE source WHEN 'city' THEN ' month' ELSE ' day' END
                    || CASE length WHEN 1 THEN '' ELSE 's' END,
                count(*) AS series
            FROM ({GAPS})
            GROUP BY source, first, last, length
            QUALIFY row_number() OVER (
                PARTITION BY source ORDER BY length * count(*) DESC, first, last
            ) <= {GAPS_SHOWN}
            ORDER BY source, length * count(*) DESC, first, last
            """,
        ),
        "### Shop price above wholesale price, with and without suspect days",
        "The median markup over all states and days that have both prices. A suspect day is one"
        " when the two prices do not fit together across the country (`sql/25_day_check.sql`).",
        table(
            "Commodity | Days | Suspect days | Markup, all days | Markup, without suspect days",
            """
            SELECT c.commodity, count(DISTINCT d.date_key),
                count(DISTINCT d.date_key) FILTER (d.is_suspect),
                printf('%.1f%%', 100 * median(r.price_per_kg / w.price_per_kg - 1)),
                printf('%.1f%%', 100 * median(r.price_per_kg / w.price_per_kg - 1)
                    FILTER (NOT d.is_suspect))
            FROM fct_wholesale_price_daily AS w
            JOIN fct_retail_price_daily AS r USING (date_key, commodity_key, state_key)
            JOIN fct_day_check AS d USING (date_key, commodity_key)
            JOIN dim_commodity AS c USING (commodity_key)
            GROUP BY c.commodity_key, c.commodity
            ORDER BY c.commodity_key
            """,
        ),
        "### Other counts",
        table(
            "What | Count",
            """
            SELECT 'Mandi days built from more than one variety or grade', count(*)
            FROM fct_mandi_price_daily WHERE rows_used > 1
            UNION ALL
            SELECT 'All mandi days', count(*) FROM fct_mandi_price_daily
            UNION ALL
            SELECT 'Mandi series that stop before September 2025, out of '
                || (SELECT count(*) FROM seed_mandi), count(*)
            FROM (
                SELECT max(date_key) AS last FROM fct_mandi_price_daily
                GROUP BY commodity_key, market_key
            ) WHERE last < DATE '2025-09-01'
            UNION ALL
            -- Allowed, because a price can move to a new level and stay there.
            SELECT 'Kept daily prices over 10 times, or under a tenth of, the median of the 7'
                || ' kept before', count(*)
            FROM (
                SELECT price, median(price) OVER earlier AS usual, count(*) OVER earlier AS n
                FROM (
                    SELECT source, date, commodity_key, state_key AS place_key, NULL AS variety,
                        NULL AS grade, price_per_kg AS price FROM clean_state_price
                    UNION ALL
                    SELECT source, date, commodity_key, market_key, variety, grade, modal_per_kg
                    FROM clean_mandi_price
                )
                WINDOW earlier AS (
                    PARTITION BY source, commodity_key, place_key, variety, grade
                    ORDER BY date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
                )
            )
            WHERE n >= 3 AND (price > 10 * usual OR price < usual / 10)
            """,
        ),
    ]
    if con.sql("SELECT 1 FROM raw_mandi_price WHERE origin = 'govdata' LIMIT 1").fetchall():
        parts += [
            "### Kaggle copy against our own mandi download",
            "Different rows only, for the same mandis and commodities. Our download lost rows"
            " between pages, so extra rows in Kaggle are expected.",
            table(
                "Year | Our rows | Also in Kaggle | Missing from Kaggle | Extra in Kaggle",
                """
                WITH every_row AS (
                    SELECT DISTINCT
                        r.origin, s.state_key, c.commodity_key, mandi_name(r.market) AS mandi,
                        tidy_name(r.variety) AS variety, r.grade,
                        COALESCE(TRY_STRPTIME(r.date_text, '%Y-%m-%d'),
                            TRY_STRPTIME(r.date_text, '%d/%m/%Y'))::DATE AS date,
                        TRY_CAST(r.min_text AS DOUBLE) AS low,
                        TRY_CAST(r.max_text AS DOUBLE) AS high,
                        TRY_CAST(r.modal_text AS DOUBLE) AS modal
                    FROM raw_mandi_price AS r
                    JOIN seed_gov_state AS s ON s.state = r.state
                    JOIN seed_commodity AS c ON tidy_name(c.gov_name) = tidy_name(r.commodity)
                ), compared AS (
                    SELECT year(date) AS year, bool_or(origin = 'govdata') AS ours,
                        bool_or(origin = 'kaggle') AS kaggle
                    FROM every_row
                    WHERE date BETWEEN DATE '2015-01-01'
                        AND (SELECT max(date) FROM every_row WHERE origin = 'kaggle')
                    GROUP BY state_key, commodity_key, mandi, variety, grade, date, low, high, modal
                )
                SELECT year::VARCHAR, count(*) FILTER (ours), count(*) FILTER (ours AND kaggle),
                    count(*) FILTER (ours AND NOT kaggle), count(*) FILTER (kaggle AND NOT ours)
                FROM compared GROUP BY year ORDER BY year
                """,
            ),
        ]
    return "\n\n".join(parts)


def _text(value: object) -> str:
    return f"{value:,}" if isinstance(value, int) else str(value)
