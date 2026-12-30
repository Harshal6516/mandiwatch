"""Build the table the price-jump forecast learns from.

Run after mandiwatch.build: uv run python -m mandiwatch.forecast
"""

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd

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

# The rise that counts as a jump. The final test also reports a smaller and a bigger one.
JUMP = 0.30
JUMPS = (0.20, JUMP, 0.40)

# How many days ahead a price is forecast, and the shares of prices that should end up lower.
HORIZONS = (7, 14, 28)
RANGE = {"low": 0.1, "middle": 0.5, "high": 0.9}

# First Monday and number of 4-week blocks. Every choice is made on PRACTICE. FINAL is scored once,
# at the end. Practice stops early enough that its outcomes use no price from the final period.
PRACTICE = (date(2020, 1, 6), 51)
FINAL = (date(2024, 1, 1), 20)


@dataclass(frozen=True)
class Block:
    """Four Mondays that are forecast after one round of learning."""

    start: date

    @property
    def mondays(self) -> list[date]:
        return [self.start + timedelta(weeks=week) for week in range(4)]


def blocks(first: date, count: int) -> list[Block]:
    if first.isoweekday() != 1:
        raise ValueError(f"{first} is not a Monday")
    return [Block(first + timedelta(weeks=4 * number)) for number in range(count)]


def training_rows(rows: pd.DataFrame, block: Block, days_ahead: int) -> pd.DataFrame:
    """Rows whose whole outcome, `days_ahead` days long, was over before the block starts."""
    return rows[rows["date_key"] < pd.Timestamp(block.start - timedelta(days=days_ahead))]


def chance_name(jump: float) -> str:
    """The column that holds the chance of a jump of this size in saved answers."""
    return "chance" if jump == JUMP else f"chance_{round(100 * jump)}"


def load_rows(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.sql(
        "SELECT r.*, commodity FROM forecast_row AS r JOIN dim_commodity USING (commodity_key)"
        " ORDER BY commodity_key, market_key, date_key"
    ).df()


def load_prices(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Every reported price of the chosen mandis."""
    return con.sql(
        "SELECT commodity_key, market_key, date_key, modal_per_kg AS price"
        " FROM fct_mandi_price_daily SEMI JOIN forecast_mandi USING (commodity_key, market_key)"
        " ORDER BY commodity_key, market_key, date_key"
    ).df()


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
