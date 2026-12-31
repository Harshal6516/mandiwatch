"""The table the forecast learns from: what was known each day, and what happened next."""

from datetime import date, timedelta

import pytest

from mandiwatch import evaluate, forecast

TOMATO, ONION = 1, 2
START = date(2021, 1, 4)


def daily(prices, start=START):
    """One price a day. None is a day without a report."""
    return {start + timedelta(days=i): price for i, price in enumerate(prices)}


@pytest.fixture
def make_forecast(make_star):
    """Build the forecast table from {(food, mandi): {day: price}}."""

    def make(prices, states=None):
        con = make_star()
        for market in sorted({market for _, market in prices}):
            state = (states or {}).get(market, 7)
            con.execute(
                "INSERT INTO dim_market VALUES (?, ?, 'District', ?)", [market, market, state]
            )
        for (food, market), days in prices.items():
            rows = [
                (day, food, market, price, price, price, 1)
                for day, price in days.items()
                if price is not None
            ]
            con.executemany("INSERT INTO fct_mandi_price_daily VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        forecast.build(con)
        return con

    return make


def row(con, day, market=1, food=ONION):
    """The one row for a day as a dictionary, or None."""
    found = con.execute(
        "SELECT * FROM forecast_row WHERE date_key = ? AND market_key = ? AND commodity_key = ?",
        [day, market, food],
    )
    names = [column[0] for column in found.description]
    values = found.fetchone()
    return dict(zip(names, values, strict=True)) if values else None


def one(prices, day, **options):
    make = options.pop("make")
    return row(make({(ONION, 1): daily(prices)}, **options), day)


LAST_CALM_DAY = START + timedelta(days=6)


def test_a_jump_is_the_middle_of_three_reports_in_a_row(make_forecast):
    found = one([10] * 7 + [14] * 3 + [10] * 20, LAST_CALM_DAY, make=make_forecast)
    assert found["base_price"] == 10
    assert found["rise_14"] == pytest.approx(0.4)


def test_one_strange_price_is_not_a_jump(make_forecast):
    found = one([10] * 9 + [30] + [10] * 20, LAST_CALM_DAY, make=make_forecast)
    assert found["rise_14"] == pytest.approx(0.0)


def test_high_prices_before_the_forecast_day_do_not_count_as_a_jump(make_forecast):
    # The three reports must all come later. Here two of the three highs are already known.
    found = one([10] * 5 + [20, 20] + [20] + [10] * 20, LAST_CALM_DAY, make=make_forecast)
    assert found["rise_14"] == pytest.approx(10 / found["base_price"] - 1)


def test_a_jump_after_day_14_does_not_count(make_forecast):
    # The middle of three is high once two of them are. Here the second high comes on day 15.
    found = one([10] * 7 + [10] * 13 + [14] * 20, LAST_CALM_DAY, make=make_forecast)
    assert found["rise_14"] == pytest.approx(0.0)
    in_time = one([10] * 7 + [10] * 12 + [14] * 20, LAST_CALM_DAY, make=make_forecast)
    assert in_time["rise_14"] == pytest.approx(0.4)


@pytest.mark.parametrize(("reports", "known"), [(5, False), (6, True)])
def test_too_few_later_reports_means_unknown(make_forecast, reports, known):
    later = [10] * reports + [None] * (14 - reports) + [10] * 10
    found = one([10] * 7 + later, LAST_CALM_DAY, make=make_forecast)
    assert (found["rise_14"] is not None) == known


def test_outcome_is_unknown_if_the_data_ends_first(make_forecast):
    # 13 later days, so day 14 has not happened yet.
    con = make_forecast({(ONION, 1): daily([10] * 20)})
    assert row(con, LAST_CALM_DAY)["rise_14"] is None
    assert row(con, LAST_CALM_DAY)["change_7"] == pytest.approx(0.0)
    assert row(con, LAST_CALM_DAY)["change_14"] is None
    assert row(con, LAST_CALM_DAY - timedelta(days=1))["rise_14"] == pytest.approx(0.0)


def test_later_price_changes(make_forecast):
    # Reports on days 5, 6 and 7 are 11, 12 and 16: the middle one is 12.
    prices = [10] * 7 + [10] * 4 + [11, 12, 16] + [10] * 30
    found = one(prices, LAST_CALM_DAY, make=make_forecast)
    assert found["change_7"] == pytest.approx(0.2)
    assert found["change_14"] == found["change_28"] == pytest.approx(0.0)


def test_no_row_when_the_mandi_stopped_reporting(make_forecast):
    con = make_forecast({(ONION, 1): daily([10] * 10 + [None] * 21 + [10] * 10)})
    days = [d for (d,) in con.sql("SELECT date_key FROM forecast_row ORDER BY 1").fetchall()]
    # 3 reports are needed in 7 days, so rows stop 4 days into the gap and return on report 3.
    gap = [START + timedelta(days=i) for i in range(14, 33)]
    assert not set(days) & set(gap)
    assert START + timedelta(days=13) in days and START + timedelta(days=33) in days


def long_history(seed):
    """Over two years of uneven prices, with gaps."""
    return daily(
        [
            None if (i * 7 + seed) % 11 == 0 else 10 + (i * 13 + seed * 5) % 9 + (i % 90) / 10
            for i in range(1100)
        ],
        date(2020, 1, 1),
    )


@pytest.mark.parametrize("day", [date(2021, 3, 1), date(2021, 7, 12), date(2022, 11, 7)])
def test_inputs_never_use_later_prices(make_forecast, day, tmp_path):
    everything = {(ONION, m): long_history(m) for m in (1, 2, 3)}
    everything[TOMATO, 1] = long_history(4)
    cut_off = {k: {d: p for d, p in v.items() if d <= day} for k, v in everything.items()}
    changed = {
        k: {d: p * 5 if p and d > day else p for d, p in v.items()} for k, v in everything.items()
    }

    def inputs(prices):
        con = make_forecast(prices, states={1: 7, 2: 7, 3: 3})
        columns = ", ".join(["base_price", *forecast.INPUTS])
        return con.execute(
            f"SELECT commodity_key, market_key, {columns} FROM forecast_row WHERE date_key = ?"
            " ORDER BY ALL",
            [day],
        ).fetchall()

    expected = inputs(everything)
    assert len(expected) == 4
    assert None not in expected[0]  # every input has a value here, so each one is really tested
    assert inputs(cut_off) == expected
    assert inputs(changed) == expected


def test_inputs_on_a_known_case(make_forecast):
    # Mandi 1 doubles from 10 to 20 over a week. Mandi 2, in another state, stays at 10.
    prices = {
        (ONION, 1): daily([10] * 28 + [20] * 7),
        (ONION, 2): daily([10] * 35),
    }
    con = make_forecast(prices, states={1: 7, 2: 3})
    found = row(con, START + timedelta(days=34))
    assert found["change_since_7"] == pytest.approx(1.0)
    assert found["change_since_14"] == pytest.approx(1.0)
    assert found["state_since_7"] == pytest.approx(1.0)
    assert found["india_since_7"] == pytest.approx(0.5)
    assert found["against_india"] == pytest.approx(20 / 15 - 1)
    assert found["latest_against_week"] == pytest.approx(0.0)
    assert found["reports_28"] == 28
    assert found["change_since_364"] is None
    # 7 February 2021. The next festival in the calendar is Maha Shivaratri on 11 March.
    assert found["day_of_year"] == 38
    assert found["days_to_festival"] == 32


def test_mandis_are_chosen_from_2016_to_2023_only(make_forecast):
    con = make_forecast(
        {
            (ONION, 1): daily([10] * 10),
            (ONION, 2): daily([10] * 300, date(2024, 1, 1)),
            (ONION, 3): daily([10] * 300, date(2015, 1, 1)),
        }
    )
    assert con.sql("SELECT market_key FROM forecast_mandi").fetchall() == [(1,)]


def test_only_the_30_most_regular_mandis_are_kept(make_forecast):
    # Mandis 1 to 30 report 8 times, 31 reports 9 times: 30 loses the tie to the lower numbers.
    prices = {(ONION, m): daily([10] * (9 if m == 31 else 8)) for m in range(1, 32)}
    con = make_forecast(prices)
    chosen = {m for (m,) in con.sql("SELECT market_key FROM forecast_mandi").fetchall()}
    assert chosen == set(range(1, 32)) - {30}


def test_other_foods_are_left_out(make_forecast):
    con = make_forecast({(ONION, 1): daily([10] * 10), (4, 1): daily([30] * 10)})
    assert con.sql("SELECT DISTINCT commodity_key FROM forecast_row").fetchall() == [(ONION,)]


def test_outcomes_are_never_inputs():
    outcomes = {"rise_14", "change_7", "change_14", "change_28", "reports_next_14"}
    assert not outcomes & set(forecast.INPUTS)


def report_varieties(con, market, days, other_on=None):
    """One report a day of one variety, with a second variety added on `other_on`."""
    rows = [(day, ONION, market, "Red", "FAQ") for day in days]
    if other_on:
        rows.append((other_on, ONION, market, "White", "FAQ"))
    con.executemany(
        "INSERT INTO clean_mandi_price (date, commodity_key, market_key, variety, grade)"
        " VALUES (?, ?, ?, ?, ?)",
        rows,
    )


# With 30 days from this Tuesday, only Monday 11 and 18 January have a known outcome.
TUESDAY = date(2021, 1, 5)


def test_jumps_are_compared_with_and_without_a_change_of_varieties(make_forecast):
    jump = daily([10] * 7 + [14] * 3 + [10] * 20, TUESDAY)
    con = make_forecast({(ONION, 1): jump, (ONION, 2): jump})
    report_varieties(con, 1, jump, other_on=date(2021, 1, 6))
    report_varieties(con, 2, jump)
    found = evaluate.variety_changes(con).loc["onion"]
    assert (found["changed"], found["same"]) == (1, 3)
    assert found["jumped_changed"] == 1
    assert found["jumped_same"] == pytest.approx(1 / 3)
    # Mandi 2 never changed, so it is not in this fairer comparison.
    assert found["mandis"] == 1
    assert found["jumped_same_mandis"] == 0


@pytest.mark.parametrize(
    ("other_on", "changed"),
    [
        (date(2021, 1, 5), 1),  # the first day of the week behind 11 January
        (date(2021, 1, 12), 2),
        (date(2021, 1, 26), 1),  # 15 days after 11 January, 8 after 18 January
        (date(2021, 2, 2), 0),  # 15 days after 18 January
    ],
)
def test_a_change_counts_only_in_the_days_a_forecast_rests_on(make_forecast, other_on, changed):
    days = daily([10] * 30, TUESDAY)
    con = make_forecast({(ONION, 1): days})
    report_varieties(con, 1, days, other_on=other_on)
    found = evaluate.variety_changes(con).loc["onion"]
    assert (found["changed"], found["same"]) == (changed, 2 - changed)
