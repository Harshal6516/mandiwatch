"""Page 1: how mandi, wholesale and shop prices compare."""

from datetime import date, timedelta

import pytest
from conftest import city_row, mandi_row, state_row

from mandiwatch import load

STATES = [("Delhi", "07"), ("Punjab", "03"), ("Haryana", "06"), ("Gujarat", "24"), ("Goa", "30")]


def days(n, start=date(2015, 2, 1)):
    return [start + timedelta(days=i) for i in range(n)]


def mandi_days(n, per_kg=10, **changes):
    price = str(per_kg * 100)
    return [mandi_row(f"{d:%d/%m/%Y}", (price, price, price), **changes) for d in days(n)]


def shop_days(n, per_kg, **changes):
    return [state_row(f"{d:%Y-%m-%d}", per_kg, **changes) for d in days(n)]


def wholesale_days(n, per_kg, **changes):
    return [state_row(f"{d:%d-%m-%Y}", per_kg * 100, **changes) for d in days(n)]


@pytest.fixture
def make_page1(make_star):
    def make(**rows):
        con = make_star(**rows)
        load.run_sql(con, "40_price_marts.sql")
        return con

    return make


def test_share_is_mandi_over_shop(make_page1):
    con = make_page1(mandi=mandi_days(5, 10), city=[city_row(price="20")])
    assert con.sql(
        "select month_key::varchar, shop_per_kg, mandi_per_kg, mandi_days, mandi_share, match,"
        " is_weak from mart_city_month"
    ).fetchall() == [("2015-02-01", 20.0, 10.0, 5, 0.5, "city", False)]


def test_month_with_four_mandi_days_is_left_out(make_page1):
    con = make_page1(mandi=mandi_days(4), city=[city_row()])
    assert con.sql("select * from mart_city_month").fetchall() == []


def test_state_share_uses_only_days_with_both_prices(make_page1):
    # The shop price doubles on days with no wholesale price, which must not count.
    shop = shop_days(5, 40) + [state_row(f"2015-02-{d}", 80) for d in range(10, 20)]
    con = make_page1(retail=shop, wholesale=wholesale_days(5, 30))
    assert con.sql(
        "select wholesale_per_kg, shop_per_kg, wholesale_share, paired_days from mart_state_month"
    ).fetchall() == [(30.0, 40.0, 0.75, 5)]


def test_state_month_with_four_paired_days_is_left_out(make_page1):
    con = make_page1(retail=shop_days(9, 40), wholesale=wholesale_days(4, 30))
    assert con.sql("select * from mart_state_month").fetchall() == []


def test_clean_share_leaves_out_suspect_days(make_page1):
    # Ten days in five states. On the last four, wholesale is above the shop price everywhere.
    shop, wholesale = [], []
    for state, code in STATES:
        place = {"state": state, "code": code}
        shop += shop_days(10, 40, **place)
        wholesale += wholesale_days(10, 30, **place)[:6]
        wholesale += wholesale_days(10, 60, **place)[6:]
    con = make_page1(retail=shop, wholesale=wholesale)
    rows = con.sql(
        "select distinct wholesale_share, wholesale_share_clean, paired_days from mart_state_month"
    ).fetchall()
    assert rows == [(0.75, 0.75, 10)]
    suspect = make_page1(retail=shop, wholesale=[r | {"price": 6000} for r in wholesale])
    assert suspect.sql(
        "select distinct wholesale_share, wholesale_share_clean from mart_state_month"
    ).fetchall() == [(1.5, None)]


def test_pulses_are_not_compared_with_mandis(make_page1):
    con = make_page1(
        mandi=mandi_days(9, Commodity="Lentil (Masur)(Whole)"),
        retail=shop_days(9, 40, commodity="Masoor Dal"),
        wholesale=wholesale_days(9, 30, commodity="Masoor Dal"),
        city=[city_row(commodity="Lentils (masur)")],
    )
    assert con.sql("select * from mart_city_month").fetchall() == []
    assert con.sql("select * from mart_three_levels").fetchall() == []
    assert con.sql("select count(*) from mart_state_month").fetchall() == [(1,)]


def test_three_levels_need_all_three_on_the_same_day(make_page1):
    con = make_page1(
        mandi=mandi_days(6, 10) + mandi_days(6, 20, market="Narela"),
        wholesale=wholesale_days(8, 30),
        retail=shop_days(7, 40),
    )
    # A state's mandi price is the median over its mandis: 15 for 10 and 20.
    assert con.sql(
        "select mandi_per_kg, wholesale_per_kg, shop_per_kg, days from mart_three_levels"
    ).fetchall() == [(15.0, 30.0, 40.0, 6)]


def test_gap_months_are_absent_not_zero(make_page1):
    con = make_page1(
        retail=shop_days(5, 40) + [state_row(f"2015-04-0{d}", 40) for d in range(1, 6)],
        wholesale=wholesale_days(5, 30) + [state_row(f"0{d}-04-2015", 3000) for d in range(1, 6)],
    )
    months = con.sql("select month_key::varchar from mart_state_month order by 1").fetchall()
    assert months == [("2015-02-01",), ("2015-04-01",)]
