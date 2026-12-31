"""Score every method on the same Mondays.

Run after mandiwatch.build: uv run python -m mandiwatch.evaluate --practice
"""

import argparse
from collections.abc import Callable, Iterable
from functools import partial
from pathlib import Path

import duckdb
import httpx
import pandas as pd

from mandiwatch import baselines, forecast, model, rain, ready_made, sarimax, scoring
from mandiwatch.config import DB_PATH, RAW_DIR, ROOT
from mandiwatch.fetch import Fetcher

# Git ignores the data folder.
SAVED = ROOT / "data" / "forecast"

Method = Callable[[pd.DataFrame, pd.DataFrame], pd.Series]

# A day is quiet if the latest price is under 10% above the week's average. On other days a method
# can score well just by noticing a rise that has already begun.
QUIET = 0.10


def score_rows(
    rows: pd.DataFrame,
    chosen: Iterable[forecast.Block],
    methods: dict[str, Method],
    jump: float = forecast.JUMP,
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
                happened=test["rise_14"].astype(float) > jump,
                quiet=test["latest_against_week"].astype(float).fillna(0.0) < QUIET,
                chance=chance,
            )
            parts.append(part)
    return pd.concat(parts, ignore_index=True)


def score_ranges(
    rows: pd.DataFrame,
    chosen: Iterable[forecast.Block],
    methods: dict[str, Callable[[pd.DataFrame, pd.DataFrame, int], pd.DataFrame]],
    horizons: Iterable[int] = forecast.HORIZONS,
) -> pd.DataFrame:
    """One row per method, days ahead, food, mandi and Monday, with the price that followed.

    It uses the same rows as the jump scores, if the later price is known too.
    """
    parts = []
    for block in chosen:
        monday = rows["date_key"].isin(pd.to_datetime(block.mondays)) & rows["rise_14"].notna()
        for days in horizons:
            train = forecast.training_rows(rows, block, days_ahead=days)
            test = rows[monday & rows[f"change_{days}"].notna()]
            actual = test["base_price"].astype(float) * (1 + test[f"change_{days}"].astype(float))
            for name, method in methods.items():
                found = method(train, test, days)
                if not found.index.equals(test.index):
                    raise ValueError(f"{name} did not answer for every row")
                part = test[["commodity_key", "market_key", "date_key"]].assign(
                    method=name, block=block.start, days=days, actual=actual
                )
                parts.append(part.join(found))
    return pd.concat(parts, ignore_index=True)


def range_summary(scored: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    return pd.DataFrame.from_dict(
        {
            key: scoring.range_scores(part["actual"], part)
            for key, part in scored.groupby(by, sort=False)
        },
        orient="index",
    ).rename_axis(by)


def practice_ranges(con: duckdb.DuckDBPyConnection, saved: Path) -> pd.DataFrame:
    """Score every price range on 2020 to 2023. Needs the saved SARIMAX answers."""
    rows = forecast.load_rows(con)
    methods = {
        "no_change": baselines.no_change,
        "past_changes": baselines.past_changes,
        "sarimax": sarimax.as_range(read(saved / "sarimax_practice.parquet")),
        "lightgbm": model.price_range,
        "widened": model.widened_range,
    }
    # The ready-made model is optional, so it is compared only if its answers were saved.
    if (saved / "ready_made_practice.parquet").exists():
        methods["ready_made"] = sarimax.as_range(read(saved / "ready_made_practice.parquet"))
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    chosen = forecast.blocks(*forecast.PRACTICE)
    scored = score_ranges(rows, chosen, methods).merge(names, on="commodity_key")
    write(scored, saved / "practice_ranges.parquet")
    return scored


def summary(scored: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """PR-AUC for each method, next to `guessing`: the share of rows with a jump."""
    result = {}
    for key, part in scored.groupby([*by, "method"], sort=False):
        scores = scoring.jump_scores(part["happened"], part["chance"], alarm_level=0.5)
        result.setdefault(key[:-1], {"rows": scores["rows"], "guessing": scores["jump_share"]})
        result[key[:-1]][key[-1]] = scores["pr_auc"]
    return pd.DataFrame.from_dict(result, orient="index").rename_axis(by)


def practice(
    con: duckdb.DuckDBPyConnection, saved: Path, reuse_sarimax: bool = False
) -> pd.DataFrame:
    """Score every method on 2020 to 2023 and save each chance, so checks need no new training."""
    rows = forecast.load_rows(con)
    chosen = forecast.blocks(*forecast.PRACTICE)
    saved.mkdir(parents=True, exist_ok=True)
    sarimax_file = saved / "sarimax_practice.parquet"
    if not reuse_sarimax:
        write(sarimax.forecast_all(forecast.load_prices(con), rows, chosen), sarimax_file)
    methods = baselines.RULES | {
        "logistic": baselines.logistic,
        "sarimax": sarimax.as_method(read(sarimax_file)),
        "lightgbm": model.jump_chance,
    }
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    scored = score_rows(rows, chosen, methods).merge(names, on="commodity_key")
    write(scored, saved / "practice.parquet")
    return scored


def add_ready_made(con: duckdb.DuckDBPyConnection, saved: Path, pipeline) -> pd.DataFrame:
    """Score the ready-made model on the same rows, and add it to the saved practice scores."""
    rows = forecast.load_rows(con)
    chosen = forecast.blocks(*forecast.PRACTICE)
    mondays = pd.to_datetime([day for block in chosen for day in block.mondays])
    asked = rows[rows["date_key"].isin(mondays) & rows["rise_14"].notna()]
    answers = ready_made.forecast(pipeline, forecast.load_prices(con), asked)
    write(answers, saved / "ready_made_practice.parquet")
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    new = score_rows(rows, chosen, {"ready_made": sarimax.as_method(answers)})
    others = read(saved / "practice.parquet").query("method != 'ready_made'")
    scored = pd.concat([others, new.merge(names, on="commodity_key")], ignore_index=True)
    write(scored, saved / "practice.parquet")
    return scored


def compare_settings(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """PR-AUC of LightGBM with different sizes, on the practice years."""
    methods = {
        f"{leaves}x{trees}": partial(model.jump_chance, leaves=leaves, trees=trees)
        for leaves in (15, 31, 63)
        for trees in (200, 400)
    }
    rows = forecast.load_rows(con)
    return summary(
        score_rows(rows, forecast.blocks(*forecast.PRACTICE), methods), ["commodity_key"]
    )


def is_kept(scored: pd.DataFrame, old: str, new: str) -> tuple[pd.DataFrame, bool]:
    """How much PR-AUC a new input adds, per food and year, and whether that is enough.

    The rule was fixed before the test: at least two foods must each gain in at least three of the
    four years. Otherwise a lucky year could add an input that does not help.
    """
    by_year = summary(scored.assign(year=scored["date_key"].dt.year), ["commodity", "year"])
    gain = (by_year[new] - by_year[old]).unstack("year")
    return gain, bool(((gain > 0).sum(axis=1) >= 3).sum() >= 2)


def practice_rain(con: duckdb.DuckDBPyConnection, saved: Path) -> pd.DataFrame:
    """Score LightGBM with and without rain on 2020 to 2023."""
    districts = con.sql("SELECT market_key, district_name FROM dim_market").df()
    offline = httpx.Client(transport=httpx.MockTransport(_not_downloaded))
    fallen = rain.download(Fetcher(offline, RAW_DIR), rain.read_places(), rain.START, rain.END)
    rows = forecast.load_rows(con)
    joined = rows.merge(districts, on="market_key", how="left").merge(
        rain.inputs(fallen), on=[*rain.PLACE, "date_key"], how="left"
    )
    methods = {
        "lightgbm": model.jump_chance,
        "with_rain": partial(model.jump_chance, extra=rain.INPUTS),
    }
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    scored = score_rows(joined, forecast.blocks(*forecast.PRACTICE), methods)
    scored = scored.merge(names, on="commodity_key")
    write(scored, saved / "practice_rain.parquet")
    return scored


def _not_downloaded(request: httpx.Request) -> httpx.Response:
    raise FileNotFoundError("Rain is missing. Run mandiwatch.rain first")


def gaps(scored: pd.DataFrame, main: str = "lightgbm") -> pd.DataFrame:
    """LightGBM against every other method, per food, on all days and on quiet days."""
    found = []
    for days, part in (("all", scored), ("quiet", scored[scored["quiet"]])):
        for food, rows in part.groupby("commodity", sort=False):
            for other in sorted(set(rows["method"]) - {main}):
                found.append(
                    {"days": days, "food": food, "against": other} | scoring.gap(rows, main, other)
                )
    return pd.DataFrame(found).set_index(["days", "food", "against"])


def alarms(scored: pd.DataFrame) -> pd.DataFrame:
    """Precision and recall if a missed jump costs 1, 2 or 5 times as much as a false alarm."""
    found = {}
    for key, part in scored.groupby(["method", "commodity"], sort=False):
        for cost in (1, 2, 5):
            scores = scoring.jump_scores(part["happened"], part["chance"], 1 / (1 + cost))
            found[(*key, cost)] = {k: scores[k] for k in ("alarms", "precision", "recall")}
    return pd.DataFrame.from_dict(found, orient="index").rename_axis(["method", "food", "cost"])


def variety_changes(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """How often prices jumped on practice Mondays whose reported varieties changed, or did not.

    Varieties changed if the set of varieties and grades was not the same on every reporting day,
    from the 7 days behind the forecast to the 14 days after it. `jumped_same_mandis` is the share
    on the other Mondays of the same mandis, each mandi weighted by its Mondays with a change.
    """
    first, count = forecast.PRACTICE
    return (
        con.execute(
            """
        WITH sold AS (
            SELECT commodity_key, market_key, date,
                list_sort(list(DISTINCT (coalesce(variety, ''), coalesce(grade, '')))) AS kinds
            FROM clean_mandi_price
            SEMI JOIN forecast_mandi USING (commodity_key, market_key)
            GROUP BY commodity_key, market_key, date
        ), monday AS (
            SELECT r.commodity_key, r.market_key, r.date_key,
                (any_value(r.rise_14) > $jump)::INTEGER AS jumped,
                count(DISTINCT s.kinds) > 1 AS is_changed
            FROM forecast_row AS r
            JOIN sold AS s ON s.commodity_key = r.commodity_key AND s.market_key = r.market_key
                AND s.date BETWEEN r.date_key - 6 AND r.date_key + 14
            WHERE r.rise_14 IS NOT NULL AND isodow(r.date_key) = 1
                AND r.date_key BETWEEN $first AND $last
            GROUP BY r.commodity_key, r.market_key, r.date_key
        ), mandi AS (
            SELECT commodity_key, count(*) FILTER (is_changed) AS changed,
                count(*) FILTER (NOT is_changed) AS same,
                coalesce(sum(jumped) FILTER (is_changed), 0) AS jumps_changed,
                coalesce(sum(jumped) FILTER (NOT is_changed), 0) AS jumps_same
            FROM monday GROUP BY commodity_key, market_key
        )
        SELECT commodity,
            sum(changed)::INTEGER AS changed,
            sum(same)::INTEGER AS same,
            sum(jumps_changed) / nullif(sum(changed), 0) AS jumped_changed,
            sum(jumps_same) / nullif(sum(same), 0) AS jumped_same,
            count(*) FILTER (changed > 0) AS mandis,
            sum(changed * jumps_same / same) FILTER (changed > 0 AND same > 0)
                / sum(changed) FILTER (changed > 0 AND same > 0) AS jumped_same_mandis
        FROM mandi JOIN dim_commodity USING (commodity_key)
        GROUP BY commodity_key, commodity ORDER BY commodity_key
        """,
            {
                "jump": forecast.JUMP,
                "first": first,
                "last": forecast.blocks(first, count)[-1].mondays[-1],
            },
        )
        .df()
        .set_index("commodity")
    )


def write(frame: pd.DataFrame, path: Path) -> None:
    duckdb.from_df(frame).write_parquet(str(path))


def read(path: Path) -> pd.DataFrame:
    return duckdb.read_parquet(str(path)).df()


def compare(scored: pd.DataFrame) -> None:
    learned = scored[scored["method"].isin(["lightgbm", "logistic", "sarimax", "ready_made"])]
    print(f"LightGBM's lead in PR-AUC\n{gaps(scored).round(3).to_string()}")
    print(f"\nAlarms\n{alarms(learned).round(2).to_string()}")
    for (name, food), part in learned.groupby(["method", "commodity"], sort=False):
        table = scoring.calibration(part["happened"], part["chance"])
        print(f"\n{name}, {food}\n{table.round(2).to_string()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--practice", action="store_true", help="score every method, 2020 to 2023")
    what.add_argument("--ready-made", action="store_true", help="add the ready-made model")
    what.add_argument("--ranges", action="store_true", help="score the price ranges")
    what.add_argument("--rain", action="store_true", help="test whether rain helps")
    what.add_argument(
        "--varieties", action="store_true", help="compare jumps with and without a variety change"
    )
    what.add_argument("--compare", action="store_true", help="look closer at the saved scores")
    what.add_argument("--settings", action="store_true", help="compare sizes of LightGBM")
    parser.add_argument("--reuse-sarimax", action="store_true", help="use the saved answers")
    options = parser.parse_args()
    if options.compare:
        compare(read(SAVED / "practice.parquet"))
        return
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        if options.settings:
            print(compare_settings(con).round(3).to_string())
            return
        if options.varieties:
            print(variety_changes(con).round(3).to_string())
            return
        if options.rain:
            scored = practice_rain(con, SAVED)
            gain, kept = is_kept(scored, "lightgbm", "with_rain")
            print(summary(scored, ["commodity"]).round(3).to_string())
            print(f"\nGain in PR-AUC by year\n{gain.round(3).to_string()}")
            print(f"\nRain is {'kept' if kept else 'not kept'}")
            return
        if options.ranges:
            table = range_summary(practice_ranges(con, SAVED), ["commodity", "days", "method"])
            print(table.round(3).to_string())
            return
        if options.ready_made:
            scored = add_ready_made(con, SAVED, ready_made.load())
        else:
            scored = practice(con, SAVED, options.reuse_sarimax)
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
