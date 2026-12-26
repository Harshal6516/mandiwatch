from datetime import date, timedelta

import pytest
from conftest import state_row

from mandiwatch import load

CODES = ["07", "27", "29", "09", "19"]  # five states, the fewest that can be judged


@pytest.fixture
def check_days(make_clean):
    """Build the check from one wholesale price per kg a day; the shop price is always 40."""

    def check(wholesale, codes=CODES, shop=True):
        days = [date(2020, 1, 1) + timedelta(days=i) for i in range(len(wholesale))]
        con = make_clean(
            retail=[state_row(f"{d:%Y-%m-%d}", 40, code=c) for d in days for c in codes if shop],
            wholesale=[
                state_row(f"{d:%d-%m-%Y}", price * 100, code=c)
                for d, price in zip(days, wholesale, strict=True)
                for c in codes
            ],
        )
        load.run_sql(con, "25_day_check.sql")
        return con

    return check


def flags(con):
    return [f for (f,) in con.sql("select is_suspect from day_check order by date").fetchall()]


def test_ordinary_days_are_not_flagged(check_days):
    assert flags(check_days([30, 31, 29, 30])) == [False] * 4


def test_wholesale_above_the_shop_price_is_flagged(check_days):
    assert flags(check_days([30, 30, 41, 30, 40])) == [False, False, True, False, False]


def test_wholesale_under_half_its_usual_share_is_flagged(check_days):
    # Usually 30 of 40 rupees, so the limit is 15.
    assert flags(check_days([30, 30, 30, 14, 15])) == [False, False, False, True, False]


def test_one_odd_state_does_not_flag_the_day(make_clean):
    con = make_clean(
        retail=[state_row("2020-01-01", 40, code=c) for c in CODES],
        wholesale=[state_row("01-01-2020", 9000 if c == "07" else 3000, code=c) for c in CODES],
    )
    load.run_sql(con, "25_day_check.sql")
    assert con.sql("select states, is_suspect from day_check").fetchall() == [(5, False)]


def test_days_with_too_few_states_are_not_judged(check_days):
    assert flags(check_days([30, 90], codes=CODES[:4])) == []


def test_days_without_a_shop_price_are_not_judged(check_days):
    assert flags(check_days([30, 90], shop=False)) == []


def test_flagging_removes_no_prices(check_days):
    con = check_days([30, 30, 30, 41])
    assert flags(con)[-1] is True
    counts = con.sql("select source, count(*) from clean_state_price group by 1").fetchall()
    assert set(counts) == {("retail", 20), ("wholesale", 20)}
    assert con.sql("select count(*) from rejected_rows").fetchall() == [(0,)]
