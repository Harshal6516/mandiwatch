"""What the alarms are worth to a buyer who may buy next week's food a week early."""

import pandas as pd
import pytest

from mandiwatch import value

KEYS = {"commodity_key": 1, "market_key": 1}


def rows(prices, start="2021-01-04"):
    """One mandi, one price each Monday. The latest price is 10% above the week's average."""
    days = pd.date_range(start, periods=len(prices), freq="7D")
    return pd.DataFrame(
        KEYS | {"date_key": days, "base_price": prices, "latest_against_week": 0.1}
    ).assign(base_price=lambda x: x["base_price"].astype(float) / 1.1)


def scored(chances, method="lightgbm", start="2021-01-04"):
    days = pd.date_range(start, periods=len(chances), freq="7D")
    return pd.DataFrame(
        KEYS
        | {
            "date_key": days,
            "commodity": "tomato",
            "method": method,
            "chance": chances,
            "block": [number // 4 for number in range(len(chances))],
        }
    )


def test_it_pays_the_latest_price_today_and_next_monday():
    found = value.weeks(scored([0.9, 0.1, 0.1]), rows([10, 15, 12, 12]))
    assert found["now"].tolist() == pytest.approx([10, 15, 12])
    assert found["later"].tolist() == pytest.approx([15, 12, 12])


def test_weeks_without_a_price_next_monday_are_left_out():
    found = value.weeks(scored([0.9, 0.1, 0.1]), rows([10, 15, None, 12]))
    assert len(found) == 1


def test_an_old_price_is_not_used():
    # No report in the last 3 days, so what the buyer would pay is not known.
    table = rows([10, 15, 12])
    table.loc[1, "latest_against_week"] = None
    assert value.weeks(scored([0.9, 0.1]), table).empty


def test_buying_early_saves_the_rise_minus_the_waste():
    week = pd.DataFrame({"now": [10.0], "later": [15.0], "chance": [0.9]})
    # With 20% wasted, 1 kg eaten next week takes 1.25 kg bought now: 12.5 instead of 15.
    assert value.saved(week, early=[True], waste=0.2).tolist() == pytest.approx([2.5])
    assert value.saved(week, early=[False], waste=0.2).tolist() == [0]


def test_known_total():
    table = value.weeks(scored([0.9, 0.9, 0.1]), rows([10, 15, 12, 12]))
    found = value.result(table, early=table["chance"] >= 0.5, waste=0.0)
    # Never buying early costs 15 + 12 + 12. Early saves 5 in week 1 and loses 3 in week 2.
    assert found["share"] == pytest.approx(2 / 39)
    assert found["per_quintal"] == pytest.approx(100 * 2 / 3)
    assert (found["weeks"], found["early"], found["right"]) == (3, 2, 0.5)


def test_perfect_never_loses():
    table = value.weeks(scored([0, 0, 0]), rows([10, 15, 12, 12]))
    found = value.result(table, early=value.perfect(table, 0.05), waste=0.05)
    assert found["early"] == 1 and found["share"] > 0


def test_level_is_the_one_that_saved_most():
    # Only the weeks at 0.8 are worth it. At 0.4 the price falls.
    table = pd.DataFrame(
        {"now": [10.0] * 4, "later": [15.0, 15.0, 6.0, 6.0], "chance": [0.8, 0.8, 0.4, 0.4]}
    )
    level = value.best_level(table, waste=0.05)
    assert 0.4 < level <= 0.8


def test_never_buying_early_is_a_possible_choice():
    table = pd.DataFrame({"now": [10.0] * 3, "later": [9.0] * 3, "chance": [0.2, 0.5, 0.9]})
    level = value.best_level(table, waste=0.05)
    assert level == value.NEVER
    assert not (table["chance"] >= level).any()


def test_the_rule_is_chosen_on_practice_only():
    """The levels must not move when the prices of the final period change."""
    practice = pd.concat([scored([0.8, 0.1] * 6, method=m) for m in value.METHODS])
    before = rows([10, 15] * 7)
    levels = value.levels(value.weeks(practice, before), waste=0.05)
    later = scored([0.9] * 3, start="2024-01-01")
    after = pd.concat([before, rows([10, 1, 1, 1], start="2024-01-01")])
    assert value.levels(value.weeks(practice, after), waste=0.05) == levels
    assert set(levels) == {("tomato", m) for m in value.METHODS}
    assert len(value.weeks(later, after)) == 3


def test_table_has_every_rule_and_a_range():
    practice = pd.concat([scored([0.8, 0.1] * 6, method=m) for m in value.METHODS])
    table = value.weeks(practice, rows([10, 15] * 7))
    levels = value.levels(table, waste=0.05)
    found = value.compare(table, levels, waste=0.05, repeats=20)
    assert set(found["rule"]) == {"always", "perfect", *value.METHODS}
    assert (found["low"] <= found["share"] + 1e-9).all()
    assert (found["share"] <= found["high"] + 1e-9).all()
    best = found.set_index("rule")["share"]
    assert best["perfect"] >= best.max() - 1e-9
