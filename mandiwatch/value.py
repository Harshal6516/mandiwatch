"""What the forecast is worth in rupees: should a buyer buy next week's food a week early?

A canteen buys the food for each week on its Monday. If the alarm goes off, it also buys the
next week's food today. So each Monday holds one choice: pay today's price, and lose some food to
waste, or wait and pay next Monday's price.

The chance that counts as an alarm is chosen on 2020 to 2023 and then applied to 2024 and 2025 as
it is. The final test had already been read by then, so this is an extra analysis, not a second
test. Run after mandiwatch.final: uv run python -m mandiwatch.value
"""

from collections.abc import Sequence

import duckdb
import numpy as np
import pandas as pd

from mandiwatch import evaluate, final, forecast, report, scoring
from mandiwatch.config import DB_PATH, ROOT
from mandiwatch.sarimax import KEYS

METHODS = ("averages", "logistic", "ready_made", "lightgbm", "combined")
# How much of the extra week's food spoils. An assumption, so the report also shows others.
WASTE = 0.05
OTHER_WASTE = (0.0, 0.10)
NEVER = 2.0  # no chance is this high
LEVELS = (*(round(0.05 * step, 2) for step in range(1, 20)), NEVER)
SAVED = evaluate.SAVED / "value.parquet"

RULES = {
    "always": "Always buy early",
    "averages": "Month and mandi averages",
    "logistic": "Logistic regression",
    "ready_made": "Chronos-3 (ready-made)",
    "lightgbm": "**LightGBM (the main model)**",
    "combined": "Half LightGBM, half Chronos-3",
    "perfect": "Knowing next week's price",
}


def weeks(scored: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """Add today's price and next Monday's. A price older than 3 days counts as unknown."""
    price = rows["base_price"].astype(float) * (1 + rows["latest_against_week"].astype(float))
    prices = rows[KEYS].assign(now=price).dropna()
    later = prices.rename(columns={"now": "later"})
    later["date_key"] = later["date_key"] - pd.Timedelta(days=7)
    return scored.merge(prices, on=KEYS).merge(later, on=KEYS)


def saved(table: pd.DataFrame, early: Sequence[bool], waste: float) -> pd.Series:
    """Rupees saved per kg eaten next week, against waiting. Below 0 is a loss."""
    gain = table["later"] - table["now"] / (1 - waste)
    return gain.where(np.asarray(early, dtype=bool), 0.0)


def perfect(table: pd.DataFrame, waste: float) -> pd.Series:
    """Buy early only if it pays. Nobody can do this: it shows the most there is to save."""
    return table["later"] > table["now"] / (1 - waste)


def result(table: pd.DataFrame, early: Sequence[bool], waste: float) -> dict:
    early = np.asarray(early, dtype=bool)
    money = saved(table, early, waste)
    return {
        "weeks": len(table),
        "early": int(early.sum()),
        "right": float((money[early] > 0).mean()) if early.any() else None,
        "share": float(money.sum() / table["later"].sum()),
        "per_quintal": float(100 * money.mean()),
    }


def best_level(table: pd.DataFrame, waste: float) -> float:
    """The alarm level that saved most. If none saved anything, never buy early."""
    totals = {level: saved(table, table["chance"] >= level, waste).sum() for level in LEVELS}
    # On a tie the higher level wins: it asks the buyer to act less often.
    return max(LEVELS, key=lambda level: (totals[level], level))


def levels(table: pd.DataFrame, waste: float) -> dict[tuple[str, str], float]:
    found = table[table["method"].isin(METHODS)].groupby(["commodity", "method"], sort=False)
    return {key: best_level(part, waste) for key, part in found}


def compare(
    table: pd.DataFrame,
    chosen: dict[tuple[str, str], float],
    waste: float,
    repeats: int = 1000,
) -> pd.DataFrame:
    """Every rule on the same weeks, with a 90% range for the share saved."""
    found = []
    for food, part in table.groupby("commodity", sort=False):
        same = part[part["method"] == METHODS[0]]
        rules = {"always": (same, np.ones(len(same), dtype=bool))}
        for method in METHODS:
            one = part[part["method"] == method]
            rules[method] = (one, one["chance"] >= chosen[(food, method)])
        rules["perfect"] = (same, perfect(same, waste))
        for rule, (one, early) in rules.items():
            money = one[["block", "later"]].assign(money=saved(one, early, waste))
            low, high = scoring.block_range(
                money, lambda x: x["money"].sum() / x["later"].sum(), repeats
            )
            line = {"commodity": food, "rule": rule, "level": chosen.get((food, rule))}
            found.append(line | result(one, early, waste) | {"low": low, "high": high})
    return pd.DataFrame(found)


def markdown(found: pd.DataFrame) -> str:
    lines = [
        [
            row.commodity,
            RULES[row.rule],
            "-" if pd.isna(row.level) else "never" if row.level == NEVER else f"{row.level:.0%}",
            f"{row.early:,} of {row.weeks:,}",
            "-" if pd.isna(row.right) else f"{row.right:.0%}",
            f"{row.per_quintal:+.0f}",
            f"{row.share:+.1%} ({row.low:+.1%} to {row.high:+.1%})",
        ]
        for row in found.itertuples()
    ]
    headers = ["Food", "Rule", "Buys early at a chance of", "Weeks bought early", "Paid off"]
    headers += ["Rupees saved per 100 kg", "Share of the bill saved"]
    return final._markdown(headers, lines)


def text(found: pd.DataFrame) -> str:
    main = found[found["waste"] == WASTE]
    parts = [
        "A canteen buys each week's food on its Monday, at the mandi price. When the alarm goes"
        " off, it also buys the next week's food today. The saving is against never buying early."
        f" {WASTE:.0%} of food bought early is taken to spoil. The numbers in brackets are 90%"
        " ranges.",
        "The level that counts as an alarm was chosen on 2020 to 2023, then used on 2024 and 2025"
        " without a change. The scores of 2024 and 2025 were already known, so this is an extra"
        " analysis and not a second final test.",
        "#### On 2024 and 2025",
        markdown(main[main["period"] == "final"]),
        "#### On 2020 to 2023, where the levels were chosen",
        markdown(main[main["period"] == "practice"]),
        "#### With other amounts of waste, 2024 and 2025",
    ]
    for waste in OTHER_WASTE:
        other = found[(found["waste"] == waste) & (found["period"] == "final")]
        parts += [f"{waste:.0%} spoils:", markdown(other)]
    return "\n\n".join(parts)


def run(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    rows = forecast.load_rows(con)
    practice = evaluate.read(evaluate.SAVED / "practice.parquet").assign(jump=forecast.JUMP)
    last = final.read_runs(final.FOLDER)[-1]
    if not last["finished"]:
        raise RuntimeError("Finish the final test first")
    tested = evaluate.read(final.FOLDER / last["commit"] / "jumps.parquet")
    first = weeks(final.with_combined(practice), rows)
    second = weeks(tested[tested["jump"] == forecast.JUMP], rows)
    parts = []
    for waste in (WASTE, *OTHER_WASTE):
        chosen = levels(first, waste)
        for period, table in (("practice", first), ("final", second)):
            parts.append(compare(table, chosen, waste).assign(waste=waste, period=period))
    return pd.concat(parts, ignore_index=True)


def main() -> None:
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        found = run(con)
    evaluate.write(found, SAVED)
    report.write_value(text(found), ROOT / "RESULTS.md")


if __name__ == "__main__":
    main()
