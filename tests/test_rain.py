"""Rain as an extra input. Tests use made-up answers and never the network."""

import csv
from datetime import date

import httpx
import numpy as np
import pandas as pd
import pytest

from mandiwatch import evaluate, forecast, model, rain
from mandiwatch.config import SEEDS_DIR
from mandiwatch.fetch import Fetcher

PLACE = {"state_key": 27, "district_name": "Pune", "latitude": 18.52, "longitude": 73.86}


def answer(days, values):
    return {"daily": {"time": days, "precipitation_sum": values}}


@pytest.fixture
def site(tmp_path):
    """A fake Open-Meteo that remembers its requests."""
    asked = []

    def reply(request):
        asked.append(request)
        days = pd.date_range(request.url.params["start_date"], request.url.params["end_date"])
        return httpx.Response(200, json=answer([str(d.date()) for d in days], [1.5] * len(days)))

    client = httpx.Client(transport=httpx.MockTransport(reply))
    return Fetcher(client, tmp_path, 0, lambda seconds: None), asked


def fetch(fetcher):
    return rain.download(fetcher, pd.DataFrame([PLACE]), date(2020, 1, 1), date(2020, 1, 3))


def test_the_request_holds_a_place_and_dates_and_nothing_else(site):
    fetcher, asked = site
    fetch(fetcher)
    assert dict(asked[0].url.params) == {
        "latitude": "18.52",
        "longitude": "73.86",
        "start_date": "2020-01-01",
        "end_date": "2020-01-03",
        "daily": "precipitation_sum",
        "timezone": "Asia/Kolkata",
        "models": "era5",
    }


def test_a_second_run_downloads_nothing(site):
    fetcher, asked = site
    first = fetch(fetcher)
    pd.testing.assert_frame_equal(fetch(fetcher), first)
    assert len(asked) == 1
    assert first["rain"].tolist() == [1.5] * 3


def test_a_missing_day_stays_missing():
    found = rain.read_answer(answer(["2020-01-01", "2020-01-02"], [None, 0.0]), PLACE)
    assert np.isnan(found["rain"].iloc[0]) and found["rain"].iloc[1] == 0


def test_an_answer_with_other_days_is_refused(tmp_path):
    short = httpx.MockTransport(lambda r: httpx.Response(200, json=answer(["2020-01-01"], [1])))
    fetcher = Fetcher(httpx.Client(transport=short), tmp_path, 0, lambda seconds: None)
    with pytest.raises(ValueError, match="days"):
        fetch(fetcher)
    assert not list(tmp_path.rglob("*.json"))


def years(values=None, start="2015-01-01", end="2019-12-31"):
    days = pd.date_range(start, end)
    frame = pd.DataFrame({"date_key": days, "rain": 2.0 if values is None else values})
    return frame.assign(state_key=27, district_name="Pune")


def on(frame, day):
    return frame.set_index("date_key").loc[day]


def test_rain_is_compared_with_the_same_time_in_earlier_years():
    wet = years()
    recent = wet["date_key"].between("2019-06-01", "2019-06-14")
    wet["rain"] = wet["rain"].where(~recent, 5.0)
    # On 20 June the last 14 known days are 1 to 14 June: 5 mm a day instead of 2.
    found = on(rain.inputs(wet), "2019-06-20")
    assert found["rain_14"] == pytest.approx(14 * 3)
    assert found["rain_60"] == pytest.approx(14 * 3)


def test_rain_stops_six_days_before_the_forecast():
    wild = np.random.default_rng(1).gamma(0.3, 10, len(years()))
    before = years(wild)
    day = pd.Timestamp("2019-07-15")
    late = before["date_key"] > day - pd.Timedelta(days=6)
    after = before.assign(rain=before["rain"].where(~late, 500.0))
    pd.testing.assert_series_equal(on(rain.inputs(before), day), on(rain.inputs(after), day))
    # One day later the first changed day is known.
    after_one = rain.inputs(after)
    next_day = day + pd.Timedelta(days=1)
    assert on(after_one, next_day)["rain_14"] > on(rain.inputs(before), next_day)["rain_14"]


def test_a_missing_day_makes_the_input_missing():
    gap = years()
    gap.loc[gap["date_key"] == "2019-06-10", "rain"] = np.nan
    assert np.isnan(on(rain.inputs(gap), "2019-06-20")["rain_14"])
    assert on(rain.inputs(gap), "2019-07-20")["rain_14"] == pytest.approx(0)


def test_no_normal_without_two_earlier_years():
    found = rain.inputs(years())
    assert np.isnan(on(found, "2016-06-20")["rain_14"])
    assert on(found, "2017-06-20")["rain_14"] == pytest.approx(0)


def test_districts_are_never_mixed():
    both = pd.concat([years(), years(9.0).assign(district_name="Nagpur")])
    found = rain.inputs(both)
    assert found.groupby("district_name")["rain_14"].last().tolist() == pytest.approx([0, 0])


def test_places_are_in_india_and_listed_once():
    with (SEEDS_DIR / "mandi_place.csv").open(encoding="utf-8", newline="") as file:
        places = list(csv.DictReader(file))
    assert len({(p["state_key"], p["district_name"]) for p in places}) == len(places) == 39
    assert all(8 < float(p["latitude"]) < 36 for p in places)
    assert all(68 < float(p["longitude"]) < 98 for p in places)


def test_the_jump_model_can_learn_from_an_extra_input():
    rng = np.random.default_rng(1)
    rows = pd.DataFrame({name: rng.normal(size=3000) for name in forecast.INPUTS})
    rows["commodity_key"] = 1
    rows["rain_14"] = rng.normal(size=3000)
    rows["rise_14"] = np.where(rows["rain_14"] > 1, 0.5, 0.0)
    train, test = rows[:2000], rows[2000:]
    jumped = test["rise_14"] > 0.3
    with_rain = model.jump_chance(train, test, extra=("rain_14",))
    assert with_rain[jumped].min() > with_rain[~jumped].quantile(0.95)
    without = model.jump_chance(train, test)
    assert without.equals(model.jump_chance(train.drop(columns="rain_14"), test))


@pytest.mark.parametrize(
    ("better_years", "kept"),
    [((3, 3, 0), True), ((4, 2, 2), False), ((4, 4, 4), True), ((4, 0, 0), False)],
)
def test_an_input_is_kept_if_it_helps_two_foods_in_three_of_four_years(better_years, kept):
    parts = []
    for food, better in enumerate(better_years):
        for number, year in enumerate((2020, 2021, 2022, 2023)):
            good, bad = [0.9, 0.1, 0.1], [0.1, 0.9, 0.1]
            for method in ("old", "new"):
                chance = good if (method == "new") == (number < better) else bad
                parts.append(
                    pd.DataFrame({"happened": [True, False, False], "chance": chance}).assign(
                        commodity=food, method=method, date_key=pd.Timestamp(year, 1, 6)
                    )
                )
    table, answer_ = evaluate.is_kept(pd.concat(parts), "old", "new")
    assert answer_ is kept
    assert (table > 0).sum(axis=1).tolist() == list(better_years)
