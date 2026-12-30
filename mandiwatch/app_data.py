"""Write the small files that the web page in docs/ reads.

The page never runs a model. Run after the final test and mandiwatch.value:
    uv run python -m mandiwatch.app_data
"""

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from mandiwatch import evaluate, final, forecast, model, scoring, value
from mandiwatch.config import DB_PATH, ROOT
from mandiwatch.sarimax import KEYS

FOLDER = ROOT / "docs" / "saved"
DAYS_BEFORE = 56
REASONS = 3

# Inputs that tell the same story count as one reason.
GROUP = {
    "commodity_key": "food",
    "latest_against_week": "now",
    "change_since_7": "recent",
    "change_since_14": "recent",
    "change_since_28": "recent",
    "change_since_56": "recent",
    "change_since_91": "recent",
    "change_since_364": "last_year",
    "next_14_last_year": "last_year",
    "against_year": "last_year",
    "spread_28": "swings",
    "reports_28": "reports",
    "state_since_7": "state",
    "state_since_14": "state",
    "state_since_28": "state",
    "india_since_7": "india",
    "india_since_14": "india",
    "india_since_28": "india",
    "against_india": "level",
    "day_of_year": "season",
    "days_to_festival": "festival",
    "is_main_harvest": "season",
}


def top_reasons(parts: pd.Series, row: pd.Series) -> list[list]:
    """The strongest groups of inputs: [the input to talk about, its value, its push].

    The push is the sum of the group. The input is the one that pushed hardest the same way.
    """
    known = parts[[name for name in forecast.INPUTS if pd.notna(row[name])]]
    found = []
    for _, group in known.groupby(GROUP):
        push = float(group.sum())
        name = (group * np.sign(push)).idxmax()
        if push:
            found.append([name, round(float(row[name]), 4), round(push, 3)])
    return sorted(found, key=lambda reason: -abs(reason[2]))[:REASONS]


def jump_day(row: pd.Series) -> int | None:
    """Days until the jump could be seen, 0 if none came, and None if it is not known."""
    if pd.isna(row["rise_14"]):
        return None
    return 0 if pd.isna(row["days_to_jump"]) else int(row["days_to_jump"])


def daily(prices: pd.DataFrame, first: pd.Timestamp, last: pd.Timestamp) -> list:
    """One price per day. A day without a report stays empty."""
    price = prices.set_index("date_key")["price"].astype(float)
    return [_number(x) for x in price.reindex(pd.date_range(first, last, freq="D"))]


def write_json(found: object, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(found, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def forecasts(rows: pd.DataFrame, chosen: list[forecast.Block]) -> pd.DataFrame:
    """LightGBM's chance, reasons and ranges for every Monday, also if the outcome is unknown."""
    parts = []
    for block in chosen:
        test = rows[rows["date_key"].isin(pd.to_datetime(block.mondays))]
        train = forecast.training_rows(rows, block, days_ahead=14)
        reasons = model.jump_reasons(train, test)
        part = test.assign(
            chance=model.jump_chance(train, test),
            why=[top_reasons(reasons.loc[i], test.loc[i]) for i in test.index],
        )
        for days in forecast.HORIZONS:
            train = forecast.training_rows(rows, block, days_ahead=days)
            part = part.join(model.widened_range(train, test, days).add_suffix(f"_{days}"))
        parts.append(part)
    return pd.concat(parts)


def check_same(found: pd.DataFrame, folder: Path) -> None:
    """The page must show the forecasts that were tested, not new ones."""
    jumps = evaluate.read(folder / "jumps.parquet").query("method == 'lightgbm' and jump == 0.3")
    both = jumps.merge(found, on=KEYS, how="left", suffixes=("", "_new"))
    if not np.allclose(both["chance"], both["chance_new"], rtol=0, atol=1e-9):
        raise ValueError("The chances differ from the final test")
    ranges = evaluate.read(folder / "ranges.parquet").query("method == 'widened'")
    for days, part in ranges.groupby("days"):
        both = part.merge(found, on=KEYS, how="left")
        for name in forecast.RANGE:
            if not np.allclose(both[name], both[f"{name}_{days}"], rtol=0, atol=1e-6):
                raise ValueError(f"The {days}-day ranges differ from the final test")


def food_file(
    found: pd.DataFrame, prices: pd.DataFrame, places: pd.DataFrame, mondays: pd.DatetimeIndex
) -> dict:
    """Everything the page shows for one food."""
    first = mondays[0] - pd.Timedelta(days=DAYS_BEFORE)
    last = mondays[-1] + pd.Timedelta(days=max(forecast.HORIZONS))
    mandis = []
    for place in places.itertuples():
        here = found[found["market_key"] == place.market_key].set_index("date_key")
        weeks = [_week(here.loc[day]) if day in here.index else None for day in mondays]
        if not any(weeks):
            continue
        own = prices[prices["market_key"] == place.market_key]
        mandis.append(
            {
                "id": place.market_key,
                "name": place.market_name,
                "district": place.district_name,
                "state": place.state_name,
                "prices": daily(own, first, last),
                "weeks": weeks,
            }
        )
    return {
        "first": f"{first:%Y-%m-%d}",
        "mondays": [f"{day:%Y-%m-%d}" for day in mondays],
        "mandis": mandis,
    }


def _week(row: pd.Series) -> dict:
    return {
        "base": _number(row["base_price"]),
        "chance": round(float(row["chance"]), 4),
        "ranges": [
            [_number(row[f"{name}_{days}"]) for name in forecast.RANGE]
            for days in forecast.HORIZONS
        ],
        "later": [
            _number(row["base_price"] * (1 + row[f"change_{days}"])) for days in forecast.HORIZONS
        ],
        "jump": jump_day(row),
        "why": row["why"],
    }


def summary(folder: Path) -> dict:
    """The scorecard: the final test, the price ranges and the rupee value."""
    jumps = evaluate.read(folder / "jumps.parquet").query("jump == 0.3")
    ranges = evaluate.read(folder / "ranges.parquet").query("method == 'widened'")
    money = evaluate.read(value.SAVED).query("waste == @value.WASTE and period == 'final'")
    practice = evaluate.read(evaluate.SAVED / "practice.parquet").query("method == 'lightgbm'")
    found = {}
    for food, part in jumps.groupby("commodity"):
        ours = part[part["method"] == "lightgbm"]
        alarm = scoring.jump_scores(ours["happened"], ours["chance"], final.ALARM)
        scores, lead = {}, {}
        for days, rows in (("all", part), ("quiet", part[part["quiet"]])):
            scores[days] = {"guessing": round(float(rows["happened"].mean()), 3)}
            for method, one in rows.groupby("method"):
                one = one[["block", "happened", "chance"]]
                limits = scoring.block_range(one, final._pr_auc)
                scores[days][method] = [round(x, 3) for x in (final._pr_auc(one), *limits)]
            gap = scoring.gap(rows, "lightgbm", "averages")
            lead[days] = [round(gap[name], 3) for name in ("gap", "low", "high")]
        inside = {
            str(days): round(scoring.range_scores(one["actual"], one)["inside"], 4)
            for days, one in ranges[ranges["commodity"] == food].groupby("days")
        }
        found[food] = {
            "usual": round(
                float(practice.loc[practice["commodity"] == food, "happened"].mean()), 3
            ),
            "rows": len(ours),
            "jumps": alarm["jumps"],
            "alarms": alarm["alarms"],
            "right": round(alarm["precision"], 4),
            "caught": round(alarm["recall"], 4),
            "scores": scores,
            "lead": lead,
            "passes": lead["all"][1] > 0 and lead["quiet"][1] > 0,
            "inside": inside,
            "money": {
                row.rule: [round(x, 4) for x in (row.share, row.low, row.high)]
                for row in money[money["commodity"] == food].itertuples()
            },
        }
    return found


def _number(price: float) -> float | None:
    return None if pd.isna(price) else round(float(price), 2)


def run(con: duckdb.DuckDBPyConnection, folder: Path) -> None:
    last = final.read_runs(final.FOLDER)[-1]
    tested = final.FOLDER / last["commit"]
    final.check_saved(tested)
    rows, prices = forecast.load_rows(con), forecast.load_prices(con)
    chosen = forecast.blocks(*forecast.FINAL)
    found = forecasts(rows, chosen)
    check_same(found, tested)
    days = evaluate.read(tested / "jumps.parquet").query(
        "method == 'lightgbm' and jump == 0.3 and happened"
    )[[*KEYS, "days_to_jump"]]
    found = found.merge(days, on=KEYS, how="left")
    places = con.sql(
        "SELECT commodity_key, market_key, market_name, district_name, state_name"
        " FROM forecast_mandi JOIN dim_market USING (market_key) JOIN dim_state USING (state_key)"
        " ORDER BY state_name, market_name"
    ).df()
    mondays = pd.DatetimeIndex([day for block in chosen for day in block.mondays])
    for (key, food), part in found.groupby(["commodity_key", "commodity"]):
        one = food_file(
            part,
            prices[prices["commodity_key"] == key],
            places[places["commodity_key"] == key],
            mondays,
        )
        write_json(one, folder / f"{food}.json")
    write_json(summary(tested), folder / "summary.json")


def main() -> None:
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        run(con, FOLDER)


if __name__ == "__main__":
    main()
