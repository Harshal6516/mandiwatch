"""Build the table the price-jump forecast learns from.

Run after mandiwatch.build: uv run python -m mandiwatch.forecast
"""

from pathlib import Path

import duckdb

from mandiwatch import load
from mandiwatch.config import DB_PATH

# What a model may look at. Everything here is known on the forecast day.
INPUTS = [
    "commodity_key",
    "latest_against_week",
    "change_since_7",
    "change_since_14",
    "change_since_28",
    "change_since_56",
    "change_since_91",
    "change_since_364",
    "next_14_last_year",
    "against_year",
    "spread_28",
    "reports_28",
    "state_since_7",
    "state_since_14",
    "state_since_28",
    "india_since_7",
    "india_since_14",
    "india_since_28",
    "against_india",
    "day_of_year",
    "days_to_festival",
    "is_main_harvest",
]


def build(con: duckdb.DuckDBPyConnection) -> None:
    """Build forecast_mandi and forecast_row from the finished Stage 1 tables."""
    load.run_sql(con, "60_forecast.sql")


def run(db_path: Path) -> int:
    """Build the tables in the database file and return the number of rows."""
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} is missing. Run mandiwatch.build first")
    with duckdb.connect(str(db_path)) as con:
        build(con)
        return con.sql("SELECT count(*) FROM forecast_row").fetchall()[0][0]


def main() -> None:
    print(f"Built forecast_row with {run(DB_PATH):,} rows")


if __name__ == "__main__":
    main()
