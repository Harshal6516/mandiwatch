"""Page 3: the months when each food is usually cheap or expensive."""

import pytest
from conftest import city_row, state_row

from mandiwatch import load

CITIES = range(1, 11)


def city_prices(price, first_year=2015, months=96, cities=CITIES, commodity="Onions"):
    """One row per city and month. `price` gets the month counted from 0."""
    return [
        city_row(
            f"{first_year + i // 12}-{i % 12 + 1:02}-15",
            f"{price(i):.4f}",
            market=f"City {city}",
            market_id=str(city),
            commodity=commodity,
        )
        for city in cities
        for i in range(months)
    ]


@pytest.fixture
def make_season(make_star):
    def make(**rows):
        con = make_star(**rows)
        load.run_sql(con, "50_season_marts.sql")
        return con

    return make


def index(con):
    return [
        value
        for (value,) in con.sql(
            "select round(season_index, 1) from mart_season order by month"
        ).fetchall()
    ]


def test_flat_price_has_index_100_every_month(make_season):
    con = make_season(city=city_prices(lambda i: 20))
    assert index(con) == [100.0] * 12
    assert con.sql("select distinct is_seasonal from mart_season").fetchall() == [(False,)]


def test_steady_inflation_is_not_a_season(make_season):
    con = make_season(city=city_prices(lambda i: 20 * 1.005**i))  # 6% a year
    assert all(99 < value < 101 for value in index(con))
    assert con.sql("select distinct is_seasonal from mart_season").fetchall() == [(False,)]


def test_known_season_is_found(make_season):
    con = make_season(city=city_prices(lambda i: 40 if i % 12 == 10 else 20))
    values = index(con)
    assert values.index(max(values)) == 10  # November
    assert max(values) == round(100 * 40 / (260 / 12), 1)
    assert con.sql(
        "select years, years_above_normal, is_seasonal from mart_season where month = 11"
    ).fetchall() == [(7, 7, True)]


def test_one_odd_year_is_not_a_season(make_season):
    # Only November 2018 is dear.
    con = make_season(city=city_prices(lambda i: 60 if i == 46 else 20))
    assert con.sql("select distinct is_seasonal from mart_season").fetchall() == [(False,)]
    assert con.sql(
        "select years_above_normal, highest_index > 200 from mart_season where month = 11"
    ).fetchall() == [(1, True)]


@pytest.mark.parametrize(("november", "seasonal"), [(21.6, False), (22.4, True)])
def test_a_season_needs_10_points(make_season, november, seasonal):
    # Every other month costs 20, so these are gaps of about 8 and 12 points.
    con = make_season(city=city_prices(lambda i: november if i % 12 == 10 else 20))
    assert con.sql("select distinct is_seasonal from mart_season").fetchall() == [(seasonal,)]


@pytest.mark.parametrize(("dear_years", "seasonal"), [(5, False), (6, True)])
def test_a_season_must_hold_in_80_percent_of_years(make_season, dear_years, seasonal):
    # November is usually dear and is cheap in the other years. 5 of 7 is 71% and 6 of 7 is 86%.
    def price(i):
        if i % 12 != 10:
            return 20
        return 40 if i // 12 < dear_years else 10

    con = make_season(city=city_prices(price))
    dear = "select years_above_normal, years, is_seasonal from mart_season where month = 11"
    assert con.sql(dear).fetchall() == [(dear_years, 7, seasonal)]


def test_ends_of_the_data_are_not_used(make_season):
    # A month needs the months around it. The first 5 and last 4 have too few.
    con = make_season(city=city_prices(lambda i: 20, months=91))
    years = dict(con.sql("select month, years from mart_season").fetchall())
    assert years == {m: 7 if m in (1, 2, 3, 6, 7, 8, 9, 10, 11, 12) else 6 for m in range(1, 13)}


def test_short_series_and_thin_months_are_left_out(make_season):
    short = city_prices(lambda i: 20, months=79)
    assert make_season(city=short).sql("select * from mart_season").fetchall() == []
    few = city_prices(lambda i: 20, cities=range(1, 10))
    assert make_season(city=few).sql("select * from mart_season").fetchall() == []


def test_gram_uses_state_prices(make_season):
    retail = [
        state_row(f"{2015 + i // 12}-{i % 12 + 1:02}-{d:02}", 60, name, code, "Gram Dal")
        for i in range(96)
        for d in range(1, 6)
        for name, code in [(f"S{n}", f"{n:02}") for n in range(1, 11)]
    ]
    con = make_season(retail=retail)
    assert con.sql("select distinct commodity_key, season_index from mart_season").fetchall() == [
        (10, 100.0)
    ]


def test_city_table_has_each_city(make_season):
    dear = city_prices(lambda i: 40 if i % 12 == 10 else 20, cities=range(1, 6))
    flat = city_prices(lambda i: 20, cities=range(6, 11))
    con = make_season(city=dear + flat)
    rows = dict(
        con.sql(
            "select city_key, round(season_index) from mart_season_city where month = 11"
        ).fetchall()
    )
    assert rows == {c: 185 if c < 6 else 100 for c in CITIES}


def test_month_names_are_in_order(make_season):
    names = make_season().sql("select month, month_name from dim_month order by 1").fetchall()
    assert len(names) == 12
    assert (names[0], names[11]) == ((1, "Jan"), (12, "Dec"))


def test_cities_with_a_season_are_marked(make_season):
    enough = city_prices(lambda i: 20)
    short = city_prices(lambda i: 20, months=12, cities=[11])
    con = make_season(city=enough + short)
    load.run_sql(con, "50_season_marts.sql")  # Building twice must work.
    marked = dict(con.sql("select city_key, has_season from dim_city").fetchall())
    assert marked == {city: city < 11 for city in range(1, 12)}
