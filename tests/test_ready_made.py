"""The ready-made forecasting model, tested with a small fake in its place."""

import numpy as np
import pandas as pd
import pytest

from mandiwatch import ready_made


class FakeModel:
    """Remembers what it was asked. It expects the last price, plus or minus half."""

    quantiles = [0.1, 0.5, 0.9]

    def __init__(self):
        self.calls = []

    def predict(self, inputs, **options):
        self.calls.append((inputs, options))
        steps = 1 if "aggregation" in options else options["prediction_length"]
        last = [series[~np.isnan(series)][-1] for series in inputs]
        return [np.array([[[p * k] * steps for k in (0.5, 1.0, 1.5)]]) for p in last]


def prices(values, start="2021-01-04", market=1):
    days = pd.date_range(start, periods=len(values))
    frame = pd.DataFrame({"date_key": days, "price": np.asarray(values, dtype=float)})
    return frame.dropna().assign(commodity_key=1, market_key=market)


def mondays(*days, market=1, base=10.0):
    frame = pd.DataFrame({"date_key": pd.to_datetime(days)})
    return frame.assign(commodity_key=1, market_key=market, base_price=base)


def test_chance_is_read_from_the_spread_of_highest_prices():
    # 10%, 50% and 90% of futures peak under 5, 10 and 15. A jump means over 13.
    assert ready_made.chance_above(13, [5, 10, 15], [0.1, 0.5, 0.9]) == pytest.approx(0.26)
    # Beyond the last known point it stays at 10% or 90%, not 0 or 1.
    assert ready_made.chance_above(99, [5, 10, 15], [0.1, 0.5, 0.9]) == pytest.approx(0.1)
    assert ready_made.chance_above(1, [5, 10, 15], [0.1, 0.5, 0.9]) == pytest.approx(0.9)


def test_answers_have_a_chance_and_ranges():
    found = ready_made.forecast(FakeModel(), prices([10] * 29), mondays("2021-02-01"))
    assert found["chance"].tolist() == [pytest.approx(0.26)]
    for days in (7, 14, 28):
        values = [found[f"{name}_{days}"].item() for name in ("low", "middle", "high")]
        assert values == pytest.approx([-0.5, 0.0, 0.5])


def test_it_asks_for_the_highest_middle_price_from_day_3_to_14():
    fake = FakeModel()
    ready_made.forecast(fake, prices([10] * 28 + [40]), mondays("2021-02-01"))
    (inputs, options), _ = fake.calls
    assert options["aggregation"] == "max"
    # Steps count from 0, and three later reports are complete on day 3 at the earliest.
    assert list(options["aggregation_indices"]) == list(range(2, 14))
    # One strange price does not move the middle of three.
    assert inputs[0][-1] == 10


def test_it_never_sees_later_prices():
    before = prices([10 + day % 5 for day in range(60)])
    monday = pd.Timestamp("2021-02-01")
    after = before.assign(price=before["price"].where(before["date_key"] <= monday, 99.0))
    fake, other = FakeModel(), FakeModel()
    first = ready_made.forecast(fake, before, mondays(monday))
    second = ready_made.forecast(other, after, mondays(monday))
    pd.testing.assert_frame_equal(first, second)
    for (a, _), (b, _) in zip(fake.calls, other.calls, strict=True):
        np.testing.assert_array_equal(a[0], b[0])
        assert len(a[0]) == 29  # 4 January to 1 February, and not a day more


def test_missing_days_stay_missing():
    fake = FakeModel()
    ready_made.forecast(fake, prices([10, None, 12, 13, None, 14, 15, None]), mondays("2021-01-11"))
    raw = fake.calls[1][0][0]
    np.testing.assert_array_equal(raw, [10, np.nan, 12, 13, np.nan, 14, 15, np.nan])


def test_different_mondays_are_never_sent_together():
    # Series sent together share information, so a later week could tell on an earlier one.
    fake = FakeModel()
    table = pd.concat([prices([10] * 60), prices([20] * 60, market=2)])
    rows = pd.concat(
        [
            mondays("2021-02-01", "2021-02-08"),
            mondays("2021-02-01", "2021-02-08", market=2, base=20.0),
        ]
    )
    found = ready_made.forecast(fake, table, rows)
    assert [len(inputs) for inputs, _ in fake.calls] == [2, 2, 2, 2]
    assert all(options["batch_size"] == 2 for _, options in fake.calls)
    assert [len(inputs[0]) for inputs, _ in fake.calls] == [29, 29, 36, 36]
    assert len(found) == 4 and found["chance"].round(6).nunique() == 1
