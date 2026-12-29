"""The jump models: LightGBM, logistic regression and SARIMAX."""

import numpy as np
import pandas as pd
import pytest

from mandiwatch import baselines, forecast, model, sarimax
from mandiwatch.scoring import jump_scores


def planted(start, days, seed):
    """Made-up rows for two foods. A jump follows exactly when `change_since_7` is high."""
    rng = np.random.default_rng(seed)
    dates = np.repeat(pd.date_range(start, periods=days), 4)
    frame = pd.DataFrame({name: rng.normal(size=len(dates)) for name in forecast.INPUTS})
    frame["date_key"] = dates
    frame["commodity_key"] = np.tile([1, 1, 2, 2], days)
    frame["market_key"] = np.tile([1, 2, 1, 2], days)
    frame["is_main_harvest"] = rng.random(len(dates)) < 0.3
    frame["rise_14"] = np.where(frame["change_since_7"] > 1, 0.5, 0.0)
    return frame


TRAIN = planted("2020-01-01", 500, seed=1)
TEST = planted("2021-06-01", 100, seed=2).set_axis(range(1000, 1400))
MODELS = {"lightgbm": model.jump_chance, "logistic": baselines.logistic}


@pytest.mark.parametrize("method", MODELS.values(), ids=MODELS)
class TestLearnedModels:
    def test_finds_a_planted_pattern(self, method):
        chance = method(TRAIN, TEST)
        assert chance.index.equals(TEST.index)
        assert chance.between(0, 1).all()
        assert jump_scores(TEST["rise_14"] > 0.3, chance, 0.5)["pr_auc"] > 0.95

    def test_same_data_same_answer(self, method):
        assert method(TRAIN, TEST).equals(method(TRAIN, TEST))

    def test_never_looks_at_the_outcomes_of_the_test_rows(self, method):
        blank = TEST.assign(rise_14=None, change_7=99.0)
        assert method(TRAIN, blank).equals(method(TRAIN, TEST))

    def test_missing_inputs_are_allowed(self, method):
        train, test = TRAIN.copy(), TEST.copy()
        train.loc[::7, "change_since_364"] = np.nan
        test["change_since_364"] = np.nan
        assert method(train, test).notna().all()

    def test_unknown_outcomes_are_not_taught_as_no_jump(self, method):
        extra = TRAIN[TRAIN["change_since_7"] > 1].assign(rise_14=np.nan)
        assert method(pd.concat([TRAIN, extra]), TEST).equals(method(TRAIN, TEST))


def prices(values, start="2019-01-01", food=1, market=1):
    days = pd.date_range(start, periods=len(values))
    frame = pd.DataFrame({"date_key": days, "price": np.asarray(values, dtype=float)})
    return frame.dropna().assign(commodity_key=food, market_key=market)


def mondays(*days, food=1, market=1, base=10.0):
    frame = pd.DataFrame({"date_key": pd.to_datetime(days)})
    return frame.assign(commodity_key=food, market_key=market, base_price=base)


def wobble(size, step, seed=3):
    return 10 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0, step, size)))


def test_rise_of_a_path_uses_the_middle_of_three_days():
    # Two paths over 5 days, for a week that averaged 10.
    paths = np.array([[10, 10, 30, 10, 10], [10, 14, 14, 10, 10]], dtype=float)
    assert sarimax.highest_rise(paths, base_price=10).tolist() == pytest.approx([0.0, 0.4])


def test_sarimax_flat_prices_rarely_jump():
    flat = 10 + np.random.default_rng(3).normal(0, 0.02, 800)
    found = sarimax.forecast(prices(flat), mondays("2021-03-01", "2021-03-08"), paths=200)
    assert found["chance"].max() < 0.05
    assert found["middle_14"].tolist() == pytest.approx([0, 0], abs=0.02)


def test_sarimax_wild_prices_jump_more_and_have_wider_ranges():
    def last_monday(step):
        found = prices(wobble(800, step))[:-9]  # the last day left is Monday 1 March 2021
        base = found["price"].tail(7).mean()
        return sarimax.forecast(found, mondays("2021-03-01", base=base), paths=200)

    calm, wild = last_monday(0.01), last_monday(0.10)
    assert wild["chance"].item() > calm["chance"].item()
    for days in (7, 14, 28):
        for found in (calm, wild):
            low, middle, high = (found[f"{n}_{days}"].item() for n in ("low", "middle", "high"))
            assert low < middle < high
        assert wild[f"high_{days}"].item() > calm[f"high_{days}"].item()


def test_sarimax_never_uses_later_prices():
    before = prices(wobble(800, 0.05))
    monday = pd.Timestamp("2021-02-01")
    changed = before.assign(price=before["price"].where(before["date_key"] <= monday, 99.0))
    first, second = (sarimax.forecast(p, mondays(monday), paths=50) for p in (before, changed))
    pd.testing.assert_frame_equal(first, second)


def test_sarimax_accepts_missing_days():
    values = wobble(800, 0.03)
    values[::5] = np.nan
    values[700:712] = np.nan
    found = sarimax.forecast(prices(values), mondays("2021-01-04"), paths=50)
    assert found["chance"].notna().all()


def test_sarimax_without_enough_prices_gives_no_answer():
    found = sarimax.forecast(prices(wobble(30, 0.03)), mondays("2019-01-28"), paths=50)
    assert found["chance"].isna().all()


def test_a_missing_sarimax_answer_gets_the_averages():
    answers = mondays("2021-06-07").assign(chance=np.nan)
    test = TEST[(TEST["date_key"] == "2021-06-07") & (TEST["market_key"] == 1)]
    test = test[test["commodity_key"] == 1]
    found = sarimax.as_method(answers)(TRAIN, test)
    assert found.tolist() == baselines.averages(TRAIN, test).tolist()
    given = sarimax.as_method(answers.assign(chance=0.7))(TRAIN, test)
    assert given.tolist() == [0.7]
