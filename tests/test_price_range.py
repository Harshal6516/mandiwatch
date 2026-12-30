"""Low, middle and high prices for 7, 14 and 28 days ahead."""

import numpy as np
import pandas as pd
import pytest

from mandiwatch import baselines, evaluate, forecast, model, sarimax
from mandiwatch.scoring import range_scores


def made_up(start, days, seed):
    """Two foods. The price moves up with `change_since_7`, and food 2 moves more wildly."""
    rng = np.random.default_rng(seed)
    dates = np.repeat(pd.date_range(start, periods=days), 4)
    frame = pd.DataFrame({name: rng.normal(size=len(dates)) for name in forecast.INPUTS})
    frame["date_key"] = dates
    frame["commodity_key"] = np.tile([1, 1, 2, 2], days)
    frame["market_key"] = np.tile([1, 2, 1, 2], days)
    frame["is_main_harvest"] = rng.random(len(dates)) < 0.3
    frame["latest_against_week"] = rng.uniform(-0.1, 0.1, len(dates))
    frame["base_price"] = rng.uniform(5, 50, len(dates))
    noise = rng.normal(size=len(dates)) * np.where(frame["commodity_key"] == 1, 0.02, 0.2)
    for ahead in (7, 14, 28):
        frame[f"change_{ahead}"] = np.exp(0.1 * frame["change_since_7"] + noise) - 1
    frame["rise_14"] = 0.0
    return frame


TRAIN = made_up("2019-01-01", 700, seed=1)
TEST = made_up("2021-06-01", 100, seed=2).set_axis(range(1000, 1400))
METHODS = {
    "lightgbm": model.price_range,
    "no_change": baselines.no_change,
    "past_changes": baselines.past_changes,
}


@pytest.mark.parametrize("method", METHODS.values(), ids=METHODS)
class TestEveryMethod:
    def test_low_middle_high_are_prices_in_order(self, method):
        found = method(TRAIN, TEST, 14)
        assert list(found) == ["low", "middle", "high"]
        assert found.index.equals(TEST.index)
        assert (found["low"] <= found["middle"]).all() and (found["middle"] <= found["high"]).all()
        assert (found["low"] > 0).all()

    def test_about_8_in_10_prices_fall_inside(self, method):
        found = method(TRAIN, TEST, 28)
        actual = TEST["base_price"] * (1 + TEST["change_28"])
        assert range_scores(actual, found)["inside"] == pytest.approx(0.8, abs=0.08)

    def test_never_looks_at_the_outcomes_of_the_test_rows(self, method):
        blank = TEST.assign(change_7=np.nan, change_14=9.0, change_28=9.0, rise_14=9.0)
        pd.testing.assert_frame_equal(method(TRAIN, blank, 7), method(TRAIN, TEST, 7))

    def test_unknown_outcomes_are_left_out_of_learning(self, method):
        extra = pd.concat([TRAIN, TRAIN.assign(change_14=np.nan)])
        pd.testing.assert_frame_equal(method(extra, TEST, 14), method(TRAIN, TEST, 14))


def test_model_learns_the_pattern_and_which_food_is_wilder():
    found = model.price_range(TRAIN, TEST, 14)
    actual = TEST["base_price"] * (1 + TEST["change_14"])
    simple = baselines.no_change(TRAIN, TEST, 14)
    assert (
        range_scores(actual, found)["range_score"]
        < 0.8 * range_scores(actual, simple)["range_score"]
    )
    width = ((found["high"] - found["low"]) / TEST["base_price"]).groupby(TEST["commodity_key"])
    assert width.mean()[2] > 3 * width.mean()[1]


def test_no_change_starts_from_the_latest_price():
    test = TEST.assign(base_price=10.0, latest_against_week=0.1)
    assert baselines.no_change(TRAIN, test, 7)["middle"].to_numpy() == pytest.approx(11.0)


def test_scores_on_a_known_case():
    # Eight of ten prices are inside 10 to 20. The others miss by 1 below and 3 above.
    actual = [9, 10, 12, 14, 15, 15, 16, 18, 20, 23]
    found = range_scores(actual, pd.DataFrame({"low": [10] * 10, "middle": 15, "high": 20}))
    assert found["rows"] == 10
    assert found["inside"] == 0.8
    assert (found["below"], found["above"]) == (0.1, 0.1)
    assert found["average_error"] == pytest.approx(3.2)
    assert found["width"] == 10
    # Width, plus ten times each miss: 10 + 10 * (1 + 3) / 10.
    assert found["range_score"] == pytest.approx(14)


def test_a_missing_range_is_an_error():
    ranges = pd.DataFrame({"low": [1.0], "middle": [np.nan], "high": [3.0]})
    with pytest.raises(ValueError, match="range"):
        range_scores([2], ranges)


def test_saved_answers_become_prices():
    answers = TEST[sarimax.KEYS].assign(low_7=-0.5, middle_7=0.0, high_7=0.5)
    found = sarimax.as_range(answers.sample(frac=1, random_state=1))(TRAIN, TEST, 7)
    assert found.index.equals(TEST.index)
    np.testing.assert_allclose(found["high"], TEST["base_price"] * 1.5)


@pytest.mark.parametrize("days", [7, 14, 28])
def test_learning_stops_before_the_outcome_window(days):
    rows = made_up("2019-10-01", 100, seed=3)
    block = forecast.Block(pd.Timestamp("2019-12-30").date())
    seen = []

    def spy(train, test, ahead):
        seen.append((train["date_key"].max(), ahead))
        return baselines.no_change(train, test, ahead)

    evaluate.score_ranges(rows, [block], {"spy": spy}, horizons=(days,))
    assert seen == [(pd.Timestamp("2019-12-29") - pd.Timedelta(days=days), days)]


def test_ranges_are_scored_only_where_the_later_price_is_known():
    rows = made_up("2019-10-01", 100, seed=3)
    monday = rows["date_key"] == "2019-12-30"
    rows.loc[monday & (rows["market_key"] == 1), "change_7"] = np.nan
    block = forecast.Block(pd.Timestamp("2019-12-30").date())
    found = evaluate.score_ranges(rows, [block], {"x": baselines.no_change}, horizons=(7,))
    here = found[found["date_key"] == "2019-12-30"]
    assert here["market_key"].tolist() == [2, 2]
    expected = rows[monday & (rows["market_key"] == 2)]
    np.testing.assert_allclose(here["actual"], expected["base_price"] * (1 + expected["change_7"]))


def getting_wilder(seed, since="2021-01-01"):
    """Prices are calm at first, then food 1 moves five times as much."""
    rows = made_up("2018-01-01", 1500, seed)
    wild = (rows["date_key"] >= since) & (rows["commodity_key"] == 1)
    for days in (7, 14, 28):
        change = np.log1p(rows[f"change_{days}"])
        rows[f"change_{days}"] = np.expm1(change.where(~wild, change * 5))
    return rows


class TestWidening:
    rows = getting_wilder(seed=4)
    train = rows[rows["date_key"] < "2021-12-01"]
    test = rows[rows["date_key"] >= "2021-12-30"]

    @pytest.mark.parametrize("since", ["2019-06-01", "2020-06-01", "2021-06-01"])
    def test_brings_a_range_that_misses_too_often_closer_to_8_in_10(self, since):
        rows = getting_wilder(seed=4, since=since)
        train = rows[rows["date_key"] < "2021-12-01"]
        test = rows[(rows["date_key"] >= "2021-12-30") & (rows["commodity_key"] == 1)]
        actual = test["base_price"] * (1 + test["change_14"])
        before = range_scores(actual, model.price_range(train, test, 14))["inside"]
        after = range_scores(actual, model.widened_range(train, test, 14))["inside"]
        # Soon after a change it can be too careful, but it must not still miss too often.
        assert before < 0.7 and after > 0.75
        assert abs(after - 0.8) < abs(before - 0.8)

    def test_never_narrows_and_keeps_the_middle(self):
        before = model.price_range(self.train, self.test, 14)
        after = model.widened_range(self.train, self.test, 14)
        assert (after["low"] <= before["low"] + 1e-9).all() and (after["low"] > 0).all()
        assert (after["high"] >= before["high"] - 1e-9).all()
        pd.testing.assert_series_equal(after["middle"], before["middle"])

    @pytest.mark.parametrize("days", [7, 28])
    def test_misses_are_measured_on_a_year_the_model_has_not_seen(self, monkeypatch, days):
        calls = []

        def spy(train, test, ahead):
            calls.append((train["date_key"].max(), test["date_key"].min(), test["date_key"].max()))
            return baselines.no_change(train, test, ahead)

        monkeypatch.setattr(model, "price_range", spy)
        model.widened_range(self.train, self.test, days)
        (learned_until, held_from, held_until), (all_until, *_) = calls
        assert held_until == all_until == self.train["date_key"].max()
        assert (held_until - held_from).days == 364
        # The last outcome it learned from was over before the held-back year began.
        assert learned_until + pd.Timedelta(days=days) < held_from

    def test_never_looks_at_the_outcomes_of_the_test_rows(self):
        blank = self.test.assign(change_7=9.0, change_14=np.nan, rise_14=9.0)
        pd.testing.assert_frame_equal(
            model.widened_range(self.train, blank, 14),
            model.widened_range(self.train, self.test, 14),
        )

    def test_too_little_history_is_an_error(self):
        with pytest.raises(ValueError, match="history"):
            model.widened_range(self.train[self.train["date_key"] >= "2021-06-01"], self.test, 7)
