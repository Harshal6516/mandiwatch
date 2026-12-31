"""Write the measured numbers of each stage into RESULTS.md.

Only the text between a stage's two markers is replaced, so notes written by hand stay.
"""

from pathlib import Path

import duckdb

from mandiwatch import checks

START = "<!-- stage1:start -->"
END = "<!-- stage1:end -->"
START2 = "<!-- stage2:start -->"
END2 = "<!-- stage2:end -->"
START3 = "<!-- stage3:start -->"
END3 = "<!-- stage3:end -->"
START4 = "<!-- value:start -->"
END4 = "<!-- value:end -->"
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
# Fewer days than FEWEST_DAYS under the new name are too few to call it a mandi of its own.
RENAME_DAYS = 60
FEWEST_DAYS = 30
POSSIBLE_RENAMES = f"""
    WITH named AS (
        SELECT state_key, commodity_key, commodity, mandi, list(DISTINCT district) AS districts,
            min(first_day)::DATE AS first_day, max(last_day)::DATE AS last_day,
            sum(days)::INTEGER AS days
        FROM raw_kaggle_name
        GROUP BY ALL
    )
    SELECT old.commodity, old.mandi, old.last_day, new.mandi, new.first_day, new.days
    FROM (FROM named SEMI JOIN seed_mandi USING (state_key, commodity, mandi)) AS old
    JOIN (FROM named ANTI JOIN seed_mandi USING (state_key, commodity, mandi)) AS new
        ON new.state_key = old.state_key AND new.commodity_key = old.commodity_key
        AND list_has_any(new.districts, old.districts)
        AND new.first_day BETWEEN old.last_day + 1 AND old.last_day + {RENAME_DAYS}
    WHERE new.days >= {FEWEST_DAYS}
    ORDER BY old.commodity_key, old.mandi, new.first_day, new.mandi
"""


def write_results(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """Replace the Stage 1 numbers in the file at `path`."""
    _replace(path, START, END, stage1(con))


def write_stage2(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """Replace the Stage 2 numbers in the file at `path`."""
    _replace(path, START2, END2, stage2(con))


def write_stage3(text: str, path: Path) -> None:
    """Replace the Stage 3 numbers. mandiwatch.final works them out."""
    _replace(path, START3, END3, text)


def write_value(text: str, path: Path) -> None:
    """Replace the rupee value of the forecast. mandiwatch.value works it out."""
    _replace(path, START4, END4, text)


def _replace(path: Path, start: str, end: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise ValueError(f"{path} needs one {start} line followed by one {end} line")
    before, after = text.split(start)[0], text.split(end)[1]
    path.write_text(f"{before}{start}\n{new}\n{end}{after}", encoding="utf-8", newline="\n")


def _table(con: duckdb.DuckDBPyConnection, headers: str, sql: str) -> str:
    columns = headers.split(" | ")
    lines = [columns, ["---"] * len(columns)]
    lines += [[_text(value) for value in row] for row in con.sql(sql).fetchall()]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def stage1(con: duckdb.DuckDBPyConnection) -> str:
    """Every measured number of Stage 1, as Markdown."""

    def table(headers: str, sql: str) -> str:
        return _table(con, headers, sql)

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
        "### Kinds rejected as another product",
        "Rupees per kg. `seeds/other_product.csv` lists them.",
        other_products(con),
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
        "### Mandis that may have been renamed",
        f"A listed mandi stopped, and within {RENAME_DAYS} days a name that is not listed started"
        " in the same district for the same food. Nothing proves they are one mandi, so they are"
        " not joined. An empty table means there are none.",
        table(
            "Commodity | Listed mandi | Last price | New name | First price | Days reported",
            POSSIBLE_RENAMES,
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


def stage2(con: duckdb.DuckDBPyConnection) -> str:
    """Every measured number behind the dashboard, as Markdown."""

    def table(headers: str, sql: str) -> str:
        return _table(con, headers, sql)

    # The share of a mandi's move that shops had passed on, per setting, for one direction.
    passed_on = """
        SELECT setting, commodity_key,
            max(rupees_passed_on) FILTER (direction = 'rise') AS rise,
            max(rupees_passed_on) FILTER (direction = 'fall') AS fall,
            COALESCE(max(events) FILTER (direction = 'rise'), 0) AS rises,
            COALESCE(max(events) FILTER (direction = 'fall'), 0) AS falls
        FROM mart_reaction_check WHERE day_offset = 42
        GROUP BY setting, commodity_key
    """
    years = range(2015, 2024)
    share_of_year = "median(mandi_share) FILTER (year(month_key) = {})"
    by_year = ", ".join(f"COALESCE({percent(share_of_year.format(y))}, 'none')" for y in years)
    after_wholesale = (
        "sum(shop_per_kg - wholesale_per_kg) FILTER ({0})"
        " / sum(shop_per_kg - mandi_per_kg) FILTER ({0})"
    )
    gap_by_period = ", ".join(
        f"COALESCE({percent('(' + after_wholesale.format(period) + ')')}, 'none')"
        for period in ("true", "year(month_key) <= 2018", "year(month_key) >= 2019")
    )
    in_order = percent(f"({after_wholesale.format('wholesale_per_kg >= mandi_per_kg')})")
    split_by_food = ", ".join(
        f"COALESCE({percent('(' + after_wholesale.format(food) + ')')}, 'none')"
        for food in ("commodity = 'tomato'", "commodity = 'onion'", "commodity = 'potato'")
    )
    return "\n\n".join(
        [
            "Produced by `uv run python -m mandiwatch.build`.",
            "### Page 1: mandi price as a share of the shop price, by city",
            "The median over city-months with at least 5 mandi days. An own mandi is in the city."
            " Otherwise a mandi in the same district stands in.",
            table(
                "Commodity | All matches | Own mandi only | Cities | Cities with own mandi"
                " | City-months | City-months with the mandi above the shop",
                """
                SELECT commodity,
                    printf('%.1f%%', 100 * median(mandi_share)),
                    COALESCE(printf('%.1f%%', 100 * median(mandi_share) FILTER (match = 'city')),
                        'none'),
                    count(DISTINCT city_key),
                    count(DISTINCT city_key) FILTER (match = 'city'),
                    count(*),
                    printf('%.1f%%', 100 * avg((mandi_share > 1)::INTEGER))
                FROM mart_city_month JOIN dim_commodity USING (commodity_key)
                GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
            "### Page 1: Does the mandi share hold in every year?",
            "The same share of the shop price, all matches, year by year.",
            table(
                "Commodity | " + " | ".join(str(year) for year in years),
                f"""
                SELECT commodity, {by_year}
                FROM mart_city_month JOIN dim_commodity USING (commodity_key)
                GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
            "### Page 1: wholesale price as a share of the shop price, by state",
            table(
                "Commodity | All days | Without suspect days | States | State-months",
                """
                SELECT commodity,
                    printf('%.1f%%', 100 * median(wholesale_share)),
                    COALESCE(printf('%.1f%%', 100 * median(wholesale_share_clean)), 'none'),
                    count(DISTINCT state_key), count(*)
                FROM mart_state_month JOIN dim_commodity USING (commodity_key)
                GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
            "### Page 1: all three prices on the same days",
            table(
                "Commodity | Mandi, share of shop | Wholesale, share of shop | States"
                " | State-months",
                """
                SELECT commodity,
                    printf('%.1f%%', 100 * median(mandi_per_kg / shop_per_kg)),
                    printf('%.1f%%', 100 * median(wholesale_per_kg / shop_per_kg)),
                    count(DISTINCT state_key), count(*)
                FROM mart_three_levels JOIN dim_commodity USING (commodity_key)
                GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
            "### Page 1: how much of the gap comes after wholesale",
            "The rupees between the wholesale and shop price, as a share of the rupees between the"
            " mandi and shop price. Rice and wheat are left out: their mandi and wholesale prices"
            " are too close to split the gap.",
            table(
                "Commodity | All years | 2015 to 2018 | 2019 to 2023",
                f"""
                SELECT commodity, {gap_by_period}
                FROM mart_three_levels JOIN dim_commodity USING (commodity_key)
                WHERE commodity IN ('tomato', 'onion', 'potato')
                GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
            "The answer depends on the method and the state. In some state-months the mandi price"
            " is above the wholesale price, which pushes the share up.",
            table(
                "Commodity | Only months with wholesale above the mandi | The middle state"
                " | States under half | State-months with the mandi above wholesale",
                f"""
                WITH vegetable AS (
                    SELECT * FROM mart_three_levels JOIN dim_commodity USING (commodity_key)
                    WHERE commodity IN ('tomato', 'onion', 'potato')
                ), state AS (
                    SELECT commodity_key, {after_wholesale.format("true")} AS share
                    FROM vegetable GROUP BY commodity_key, state_key
                )
                SELECT commodity,
                    {in_order},
                    (SELECT {percent("median(share)")} FROM state
                        WHERE state.commodity_key = vegetable.commodity_key),
                    (SELECT count(*) FILTER (share < 0.5) || ' of ' || count(*) FROM state
                        WHERE state.commodity_key = vegetable.commodity_key),
                    {percent("avg((mandi_per_kg > wholesale_per_kg)::INTEGER)")}
                FROM vegetable GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
            "The share after wholesale, state by state. Over 100% means the mandi price is above"
            " the wholesale price.",
            table(
                "State | Tomato | Onion | Potato",
                f"""
                SELECT state_name, {split_by_food}
                FROM mart_three_levels JOIN dim_state USING (state_key)
                JOIN dim_commodity USING (commodity_key)
                WHERE commodity IN ('tomato', 'onion', 'potato')
                GROUP BY state_name ORDER BY state_name
                """,
            ),
            "### Page 2: how many days shops take to follow",
            "The delay at which 14-day price changes match the shop's best. The range covers 90%"
            " of 1,000 resamples of the states. A score of 1 is a perfect match.",
            table(
                "Commodity | Compared with | Days | Range | Match score | Score on the same day",
                """
                SELECT commodity, best.source, best.best_lag_days, best.low || ' to ' || best.high,
                    printf('%.2f', at_best.match_score), printf('%.2f', same_day.match_score)
                FROM mart_best_lag AS best
                JOIN dim_commodity USING (commodity_key)
                JOIN mart_lag AS at_best ON at_best.commodity_key = best.commodity_key
                    AND at_best.source = best.source AND at_best.lag_days = best.best_lag_days
                JOIN mart_lag AS same_day ON same_day.commodity_key = best.commodity_key
                    AND same_day.source = best.source AND same_day.lag_days = 0
                ORDER BY best.source, best.commodity_key
                """,
            ),
            "### Page 2: what shops do after a big move at the mandi",
            "A big move is a mandi price 25% up, or 20% down, on 14 days earlier. Changes are"
            " medians, 42 days after the move is seen, against 14 days before it. The mandi price"
            " is lower than the shop price, so an equal change in rupees is a smaller percentage"
            " for the shop. The rupee columns are the fair measure of what is passed on. A move is"
            " used only if both prices are known on all 9 days that the chart shows.",
            table(
                "Commodity | Move | Mandi change | Shop change | Passed on by day 42, in percent"
                " | In rupees: by day 14 | By day 28 | By day 42 | Moves used | Moves found",
                f"""
                SELECT commodity, direction,
                    printf('%+.0f%%', 100 * max(mandi_change) FILTER (day_offset = 42)),
                    printf('%+.0f%%', 100 * max(shop_change) FILTER (day_offset = 42)),
                    {percent("max(passed_on) FILTER (day_offset = 42)")},
                    {percent("max(rupees_passed_on) FILTER (day_offset = 14)")},
                    {percent("max(rupees_passed_on) FILTER (day_offset = 28)")},
                    {percent("max(rupees_passed_on) FILTER (day_offset = 42)")},
                    any_value(events), any_value(events_found)
                FROM mart_reaction JOIN dim_commodity USING (commodity_key)
                GROUP BY commodity_key, commodity, direction
                ORDER BY commodity_key, direction DESC
                """,
            ),
            "### Page 2: how often shops rise after a jump at the mandi",
            "How often the shop price rises over 5% within 4 weeks of a jump of 25% or more, and"
            " within any 4 weeks. This looks back at old prices. It is not a test on new ones.",
            table(
                "Commodity | Jumps | Shop rose after a jump | Shop rose in any 4 weeks"
                " | Shop did not rise at all after a jump",
                f"""
                SELECT commodity, jumps, {percent("rose_after_jump")}, {percent("rose_usually")},
                    {percent("not_risen_after_jump")}
                FROM mart_after_jump JOIN dim_commodity USING (commodity_key)
                ORDER BY commodity_key
                """,
            ),
            "### Page 2: Would other limits change the answer?",
            "Shares passed on are in rupees. The size of a move cannot change the days, so the days"
            " are tested by four settings: main, the two periods, and without suspect days.",
            table(
                "Setting | Commodity | Days after mandi | Range | Days after wholesale"
                " | Rise passed on by day 42 | Fall passed on by day 42 | Rises | Falls",
                f"""
                SELECT setting, commodity, mandi.best_lag_days, mandi.low || ' to ' || mandi.high,
                    shop.best_lag_days,
                    COALESCE({percent("rise")}, 'none'),
                    COALESCE({percent("fall")}, 'none'),
                    COALESCE(rises, 0), COALESCE(falls, 0)
                FROM (FROM mart_lag_check WHERE source = 'mandi') AS mandi
                JOIN (FROM mart_lag_check WHERE source = 'wholesale') AS shop
                    USING (setting, commodity_key)
                LEFT JOIN ({passed_on}) USING (setting, commodity_key)
                JOIN dim_commodity USING (commodity_key)
                ORDER BY commodity_key, setting <> 'main', setting
                """,
            ),
            "### Page 3: the cheapest and dearest month of each food",
            "100 is the average of the 12 months around it in the same place. A real season needs"
            " 10 points between the two months, and both to hold in at least 80% of years.",
            table(
                "Commodity | Cheapest month | Index | Years below normal | Dearest month | Index"
                " | Years above normal | Real season",
                """
                SELECT commodity,
                    monthname(make_date(2020, arg_min(month, season_index), 1)),
                    printf('%.0f', min(season_index)),
                    arg_min(years_below_normal || ' of ' || years, season_index),
                    monthname(make_date(2020, arg_max(month, season_index), 1)),
                    printf('%.0f', max(season_index)),
                    arg_max(years_above_normal || ' of ' || years, season_index),
                    CASE WHEN any_value(is_seasonal) THEN 'yes' ELSE 'no' END
                FROM mart_season JOIN dim_commodity USING (commodity_key)
                GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
            "### Page 3: how many cities share the season",
            "Cities below normal in the food's cheapest month, and above normal in its dearest."
            " Only foods with a real season.",
            table(
                "Commodity | Below normal, cheapest month | Above normal, dearest month",
                """
                WITH food AS (
                    SELECT commodity_key, arg_min(month, season_index) AS cheapest,
                        arg_max(month, season_index) AS dearest
                    FROM mart_season WHERE is_seasonal GROUP BY commodity_key
                )
                SELECT commodity,
                    count(*) FILTER (month = cheapest AND season_index < 100) || ' of '
                        || count(*) FILTER (month = cheapest),
                    count(*) FILTER (month = dearest AND season_index > 100) || ' of '
                        || count(*) FILTER (month = dearest)
                FROM mart_season_city JOIN food USING (commodity_key)
                JOIN dim_commodity USING (commodity_key)
                GROUP BY commodity_key, commodity ORDER BY commodity_key
                """,
            ),
        ]
    )


def other_products(con: duckdb.DuckDBPyConnection) -> str:
    """The evidence for each entry in seeds/other_product.csv, as a Markdown table."""
    return _table(
        con,
        "Mandi | Commodity | Rejected kind | Days with both kinds | Days it is dearer"
        " | Its typical price | Typical price of the rest | Year it is dearer least often",
        f"""
        WITH per_day AS (
            SELECT o.mandi, o.commodity, o.variety, s.date,
                median(modal_per_kg) FILTER (s.variety = o.variety) AS other,
                median(modal_per_kg) FILTER (s.variety <> o.variety) AS rest
            FROM seed_other_product AS o
            JOIN seed_commodity AS c USING (commodity)
            JOIN stg_market AS m ON m.state_key = o.state_key AND m.market = o.mandi
            JOIN stg_mandi_price AS s
                ON s.market_key = m.market_key AND s.commodity_key = c.commodity_key
            WHERE modal_per_kg >= 0.5
            GROUP BY ALL
            HAVING other IS NOT NULL AND rest IS NOT NULL
        ), per_year AS (
            SELECT mandi, commodity, variety, year(date) AS year,
                avg((other > rest)::INTEGER) AS dearer
            FROM per_day GROUP BY mandi, commodity, variety, year(date)
        )
        SELECT mandi, commodity, variety, count(*), {percent("avg((other > rest)::INTEGER)")},
            printf('%.1f', median(other)), printf('%.1f', median(rest)),
            (SELECT {percent("min(dearer)")} || ' in ' || arg_min(year, (dearer, year))
                FROM per_year AS y
                WHERE y.mandi = per_day.mandi AND y.commodity = per_day.commodity
                    AND y.variety = per_day.variety)
        FROM per_day GROUP BY mandi, commodity, variety ORDER BY ALL
        """,
    )


def percent(share: str) -> str:
    """SQL that writes a share as a whole percent, with exact halves rounded up as Power BI does."""
    return f"printf('%.0f%%', round(round(100 * {share}, 6)))"


def _text(value: object) -> str:
    return f"{value:,}" if isinstance(value, int) else str(value)
