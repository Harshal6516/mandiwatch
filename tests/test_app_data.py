"""The small files behind the web page."""

import json

import numpy as np
import pandas as pd
import pytest

from mandiwatch import app_data, forecast, model
from tests.test_final import BLOCKS, ROWS

TRAIN = forecast.training_rows(ROWS, BLOCKS[0], days_ahead=14)
TEST = ROWS[ROWS["date_key"].isin(pd.to_datetime(BLOCKS[0].mondays))]


def test_every_input_has_a_group_and_words():
    assert set(app_data.GROUP) == set(forecast.INPUTS)


def test_reasons_add_up_to_the_forecast():
    parts = model.jump_reasons(TRAIN, TEST)
    odds = parts.sum(axis=1)
    np.testing.assert_allclose(1 / (1 + np.exp(-odds)), model.jump_chance(TRAIN, TEST))
    assert list(parts) == [*forecast.INPUTS, "usual"]


def test_the_strongest_reason_comes_first_and_groups_do_not_repeat():
    parts = model.jump_reasons(TRAIN, TEST)
    found = app_data.top_reasons(parts.iloc[0], TEST.iloc[0])
    assert len(found) == 3
    strength = [abs(reason[2]) for reason in found]
    assert strength == sorted(strength, reverse=True)
    assert len({app_data.GROUP[reason[0]] for reason in found}) == 3


def test_a_missing_input_is_never_given_as_a_reason():
    row = TEST.iloc[0].copy()
    row["change_since_7"] = np.nan
    parts = pd.Series(0.0, index=[*forecast.INPUTS, "usual"])
    parts["change_since_7"], parts["spread_28"] = 5.0, 0.1
    assert [reason[0] for reason in app_data.top_reasons(parts, row)] == ["spread_28"]


def week(**changes):
    return {"chance": 0.4, "base_price": 10.0, "rise_14": 0.5, "days_to_jump": 4.0} | changes


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, 4),
        ({"rise_14": 0.1, "days_to_jump": np.nan}, 0),
        ({"rise_14": np.nan, "days_to_jump": np.nan}, None),
    ],
)
def test_no_jump_and_unknown_are_not_the_same(changes, expected):
    assert app_data.jump_day(pd.Series(week(**changes))) == expected


def test_prices_keep_missing_days_missing():
    prices = pd.DataFrame({"date_key": pd.to_datetime(["2023-11-06", "2023-11-08"]), "price": 9.5})
    found = app_data.daily(prices, pd.Timestamp("2023-11-06"), pd.Timestamp("2023-11-09"))
    assert found == [9.5, None, 9.5, None]


def test_files_hold_no_nan(tmp_path):
    app_data.write_json({"x": [1.0, None]}, tmp_path / "a.json")
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8")) == {"x": [1.0, None]}
    with pytest.raises(ValueError):
        app_data.write_json({"x": float("nan")}, tmp_path / "b.json")
