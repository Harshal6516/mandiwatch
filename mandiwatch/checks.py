"""Quality checks on the finished tables. Each one counts bad rows, so 0 means it passed.

Repeated keys need no check here: every final table has a primary key, so DuckDB refuses them.
"""

import duckdb

# Fact table: (its date column, its place column, the table that lists those places)
FACTS = {
    "fct_mandi_price_daily": ("date_key", "market_key", "dim_market"),
    "fct_wholesale_price_daily": ("date_key", "state_key", "dim_state"),
    "fct_retail_price_daily": ("date_key", "state_key", "dim_state"),
    "fct_retail_price_city_monthly": ("month_key", "city_key", "dim_city"),
}


def run_checks(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Bad rows per check."""

    def count(sql: str) -> int:
        return con.sql(sql).fetchall()[0][0]

    def orphans(column: int, dimension: str | None, key: str | None = None) -> int:
        """Fact rows whose date, commodity or place is not in the table that lists them."""
        total = 0
        for fact, details in FACTS.items():
            fact_key = key or details[column]
            table = dimension or details[2]
            table_key = "date_key" if table == "dim_date" else fact_key
            total += count(
                f"SELECT count(*) FROM {fact} AS f"
                f" ANTI JOIN {table} AS d ON d.{table_key} = f.{fact_key}"
            )
        return total

    one_price = [fact for fact in FACTS if fact != "fct_mandi_price_daily"]
    return {
        "empty_tables": sum(count(f"SELECT count(*) FROM {fact}") == 0 for fact in FACTS),
        "price_not_positive": sum(
            count(f"SELECT count(*) FROM {fact} WHERE COALESCE(price_per_kg <= 0, true)")
            for fact in one_price
        )
        # A mandi's lowest and highest price may be missing, but never 0.
        + count(
            "SELECT count(*) FROM fct_mandi_price_daily WHERE COALESCE(modal_per_kg <= 0, true)"
            " OR min_per_kg <= 0 OR max_per_kg <= 0"
        ),
        "min_modal_max_order": count(
            "SELECT count(*) FROM fct_mandi_price_daily"
            " WHERE min_per_kg > modal_per_kg OR modal_per_kg > max_per_kg"
        ),
        "unknown_date": orphans(0, "dim_date"),
        "unknown_commodity": orphans(0, "dim_commodity", "commodity_key"),
        "unknown_place": orphans(1, None),
        "repeated_mandi_rows": count(
            "SELECT count(*) - count(DISTINCT (date, commodity_key, market_key, variety, grade))"
            " FROM clean_mandi_price"
        ),
        # Every staged row must be either kept or rejected, exactly once.
        "lost_rows": count(
            """
            WITH staged AS (
                SELECT source, raw_id FROM stg_state_price
                UNION ALL SELECT source, raw_id FROM stg_mandi_price
                UNION ALL SELECT source, raw_id FROM stg_city_price
            ), sorted AS (
                SELECT source, raw_id FROM clean_state_price
                UNION ALL SELECT source, raw_id FROM clean_mandi_price
                UNION ALL SELECT source, raw_id FROM clean_city_price
                UNION ALL SELECT source, raw_id FROM rejected_rows
            )
            SELECT (SELECT count(*) FROM (FROM staged EXCEPT ALL FROM sorted))
                + (SELECT count(*) FROM (FROM sorted EXCEPT ALL FROM staged))
            """
        ),
    }
