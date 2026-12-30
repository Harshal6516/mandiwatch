"""Fair scoring: which days a method may learn from, and how its warnings are marked."""

from datetime import date, timedelta

import pandas as pd
import pytest

from mandiwatch.forecast import FINAL, PRACTICE, blocks, training_rows
from mandiwatch.scoring import block_range, calibration, gap, jump_scores


def test_final_blocks():
    found = blocks(*FINAL)
    assert found[0].mondays[0] == date(2024, 1, 1)
    assert found[-1].mondays[-1] == date(2025, 7, 7)
    mondays = [day for block in found for day in block.mondays]
    assert len(mondays) == len(set(mondays)) == 80
    assert {day.isoweekday() for day in mondays} == {1}


def test_practice_never_uses_a_price_from_the_final_period():
    last = blocks(*PRACTICE)[-1].mondays[-1]
    assert blocks(*PRACTICE)[0].start.year == 2020
    # The longest outcome looks 28 days ahead.
    assert last + timedelta(days=28) < blocks(*FINAL)[0].start


def test_blocks_must_start_on_a_monday():
    with pytest.raises(ValueError, match="Monday"):
        blocks(date(2024, 1, 2), 1)


@pytest.mark.parametrize(("days_ahead", "last"), [(14, "2023-12-17"), (28, "2023-12-03")])
def test_training_stops_before_the_outcome_window(days_ahead, last):
    rows = pd.DataFrame({"date_key": pd.date_range("2023-11-01", "2024-02-01")})
    found = training_rows(rows, blocks(*FINAL)[0], days_ahead)
    assert found["date_key"].max() == pd.Timestamp(last)


def test_scores_on_a_known_case():
    # Ranked by chance: jump, no jump, jump. Precision at the two jumps is 1/1 and 2/3.
    scores = jump_scores([1, 0, 1, 0], [0.9, 0.8, 0.7, 0.1], alarm_level=0.5)
    assert scores["pr_auc"] == pytest.approx(5 / 6)
    assert scores["precision"] == pytest.approx(2 / 3)
    assert scores["recall"] == 1.0
    assert (scores["rows"], scores["jumps"], scores["alarms"]) == (4, 2, 3)
    assert scores["jump_share"] == 0.5


def test_same_chance_for_all_scores_no_better_than_guessing():
    assert jump_scores([1, 0, 0, 0], [0.3] * 4, 0.5)["pr_auc"] == pytest.approx(0.25)


def test_no_jumps_gives_no_score():
    scores = jump_scores([0, 0], [0.2, 0.1], 0.5)
    assert scores["pr_auc"] is None and scores["recall"] is None


def test_no_alarms_gives_no_precision():
    scores = jump_scores([1, 0], [0.2, 0.1], 0.5)
    assert scores["precision"] is None and scores["recall"] == 0.0


def test_no_rows_gives_no_score():
    assert jump_scores([], [], 0.5)["pr_auc"] is None


def test_a_missing_chance_is_an_error():
    with pytest.raises(ValueError, match="chance"):
        jump_scores([1, 0], [0.2, float("nan")], 0.5)


def test_range_keeps_each_block_whole():
    # Block means are 0 and 1. Mixing whole blocks gives only 0, 0.5 or 1; mixing rows would not.
    rows = pd.DataFrame({"block": ["a"] * 50 + ["b"] * 50, "x": [0] * 50 + [1] * 50})
    seen = []

    def mean(part):
        seen.append(part["x"].mean())
        return seen[-1]

    assert block_range(rows, mean, repeats=200) == (0.0, 1.0)
    assert set(seen) == {0.0, 0.5, 1.0}


def test_range_is_repeatable_and_skips_mixes_without_a_score():
    rows = pd.DataFrame({"block": [1, 2, 3], "x": [1.0, 2.0, 3.0]})

    def score(part):
        return None if part["x"].nunique() == 1 else part["x"].mean()

    assert block_range(rows, score) == block_range(rows, score)
    assert block_range(rows, lambda part: None) == (None, None)


def test_gap_compares_two_methods_on_the_same_rows():
    happened = [True, False, True, False] * 3
    keys = {"commodity_key": 1, "market_key": range(12), "block": [1, 2, 3] * 4, "date_key": 0}
    good = pd.DataFrame(keys | {"method": "good", "happened": happened, "chance": happened})
    # The order of the rows must not matter.
    blind = good.assign(method="blind", chance=0.5).sample(frac=1, random_state=1)
    found = gap(pd.concat([good, blind]), "good", "blind", repeats=50)
    assert found["gap"] == pytest.approx(0.5)
    assert found["low"] <= 0.5 <= found["high"]


def test_calibration_compares_the_stated_chance_with_what_happened():
    chance = [0.02, 0.04, 0.4, 0.4, 0.4, 0.4, 1.0]
    found = calibration([0, 0, 1, 0, 0, 0, 1], chance)
    assert found["rows"].tolist() == [2, 4, 1]
    assert found["said"].tolist() == [pytest.approx(0.03), pytest.approx(0.4), 1.0]
    assert found["happened"].tolist() == [0.0, 0.25, 1.0]
