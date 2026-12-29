"""Score every method on the same Mondays.

Run after mandiwatch.forecast: uv run python -m mandiwatch.evaluate --practice
"""

import argparse
from collections.abc import Callable, Iterable

import duckdb
import pandas as pd

from mandiwatch import baselines, forecast, scoring
from mandiwatch.config import DB_PATH

Method = Callable[[pd.DataFrame, pd.DataFrame], pd.Series]

# A day is quiet if the latest price is under 10% above the week's average. On other days a method
# can score well just by noticing a rise that has already begun.
QUIET = 0.10


def score_rows(
    rows: pd.DataFrame, chosen: Iterable[forecast.Block], methods: dict[str, Method]
) -> pd.DataFrame:
    """One row per method, food, mandi and Monday. Rows with an unknown outcome are left out."""
    parts = []
    for block in chosen:
        train = forecast.training_rows(rows, block, days_ahead=14)
        is_test = rows["date_key"].isin(pd.to_datetime(block.mondays)) & rows["rise_14"].notna()
        test = rows[is_test]
        for name, method in methods.items():
            chance = method(train, test)
            if not chance.index.equals(test.index):
                raise ValueError(f"{name} did not answer for every row")
            part = test[["commodity_key", "market_key", "date_key"]].assign(
                method=name,
                block=block.start,
                happened=test["rise_14"].astype(float) > forecast.JUMP,
                quiet=test["latest_against_week"].astype(float).fillna(0.0) < QUIET,
                chance=chance,
            )
            parts.append(part)
    return pd.concat(parts, ignore_index=True)


def summary(scored: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """PR-AUC for each method, next to `guessing`: the share of rows with a jump."""
    result = {}
    for key, part in scored.groupby([*by, "method"], sort=False):
        scores = scoring.jump_scores(part["happened"], part["chance"], alarm_level=0.5)
        result.setdefault(key[:-1], {"rows": scores["rows"], "guessing": scores["jump_share"]})
        result[key[:-1]][key[-1]] = scores["pr_auc"]
    return pd.DataFrame.from_dict(result, orient="index").rename_axis(by)


def practice(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    rows = forecast.load_rows(con)
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    scored = score_rows(rows, forecast.blocks(*forecast.PRACTICE), baselines.RULES)
    return scored.merge(names, on="commodity_key")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--practice", action="store_true", required=True, help="2020 to 2023")
    parser.parse_args()
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        scored = practice(con)
    quiet = scored[scored["quiet"]]
    years = scored.assign(year=scored["date_key"].dt.year)
    for title, part, by in (
        ("All days", scored, ["commodity"]),
        ("Quiet days", quiet, ["commodity"]),
        ("By year", years, ["commodity", "year"]),
    ):
        print(f"\n{title}, PR-AUC\n{summary(part, by).round(3).to_string()}")


if __name__ == "__main__":
    main()
