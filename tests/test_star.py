from datetime import date

import pytest
from conftest import city_row, mandi_row, state_row

from mandiwatch import load

FACTS = [
    ("fct_mandi_price_daily", "date_key", "market_key", "dim_market"),
    ("fct_wholesale_price_daily", "date_key", "state_key", "dim_state"),
    ("fct_retail_price_daily", "date_key", "state_key", "dim_state"),
    ("fct_retail_price_city_monthly", "month_key", "city_key", "dim_city"),
]


@pytest.fixture
def star(make_star):
    """Delhi onion prices at every level, with 2 February missing."""
    return make_star(
        retail=[state_row("2015-02-01", 40), state_row("2015-02-03", 42)],
        wholesale=[state_row("01-02-2015", 2500), state_row("03-02-2015", 2600)],
        mandi=[mandi_row("01/02/2015"), mandi_row("03/02/2015", District="New Delhi")],
        city=[city_row(), city_row(market="North Zone", market_id="2", admin1="")],
    )


@pytest.mark.parametrize(("fact", "day", "place", "dim"), FACTS)
def test_fact_keys_exist_in_dims(star, fact, day, place, dim):
    assert star.sql(f"select count(*) from {fact}").fetchall()[0][0] > 0
    for key, table, column in (
        (day, "dim_date", "date_key"),
        ("commodity_key", "dim_commodity", "commodity_key"),
        (place, dim, place),
    ):
        orphans = star.sql(
            f"select count(*) from {fact} where {key} is null"
            f" or {key} not in (select {column} from {table})"
        ).fetchall()
        assert orphans == [(0,)], (fact, key)


@pytest.mark.parametrize(("fact", "day", "place", "dim"), FACTS)
def test_facts_have_a_primary_key(star, fact, day, place, dim):
    keys = star.execute(
        "select constraint_column_names from duckdb_constraints()"
        " where table_name = ? and constraint_type = 'PRIMARY KEY'",
        [fact],
    ).fetchall()
    assert [sorted(k) for (k,) in keys] == [sorted([day, "commodity_key", place])]


def test_places_link_to_states(star):
    for table in ("dim_market", "dim_city"):
        rows = star.sql(
            f"select count(*) from {table} where state_key is null"
            " or state_key not in (select state_key from dim_state)"
        ).fetchall()
        assert rows == [(0,)]


def test_dim_date_knows_the_start_of_the_month(star):
    rows = star.sql("select month_start, count(*) from dim_date group by 1 order by 1").fetchall()
    assert rows == [(date(2015, 1, 1), 31), (date(2015, 2, 1), 3)]


def test_dim_date_has_no_gaps(star):
    first, last, days = star.sql(
        "select min(date_key), max(date_key), count(*) from dim_date"
    ).fetchall()[0]
    assert (first, last) == (date(2015, 1, 1), date(2015, 2, 3))
    assert days == (last - first).days + 1


def test_date_parts(star):
    # 1 February 2015 was a Sunday.
    rows = star.sql(
        "select year, month, day_of_week, is_weekend from dim_date where date_key = '2015-02-01'"
    ).fetchall()
    assert rows == [(2015, 2, 7, True)]


def test_festival_dates(make_star):
    con = make_star(retail=[state_row("2024-04-01", 40)])
    rows = dict(con.sql("select date_key, festival from dim_date").fetchall())
    assert rows[date(2023, 11, 12)] == "Diwali"
    assert rows[date(2024, 3, 25)] == "Holi"
    assert rows[date(2023, 8, 1)] is None


@pytest.mark.parametrize("language", ["en_US", "hi_IN"])
def test_festivals_do_not_depend_on_the_computers_language(monkeypatch, language):
    # The holidays package translates names: a US computer says "Diwali", not "Diwali (Deepavali)".
    expected = load.festivals(2023, 2023)
    monkeypatch.setenv("LANGUAGE", language)
    assert load.festivals(2023, 2023) == expected
    assert {name for _, name in expected} == set(load.FESTIVALS.values())


def test_each_festival_falls_in_every_full_year(make_star):
    con = make_star(retail=[state_row("2024-12-31", 40)])
    counts = con.sql(
        "select festival, count(distinct year) from seed_festival"
        " where year between 2015 and 2024 group by 1"
    ).fetchall()
    assert {name for name, _ in counts} == set(load.FESTIVALS.values())
    assert {years for _, years in counts} == {10}


def test_varieties_become_one_daily_row(make_star):
    con = make_star(
        mandi=[
            mandi_row("01/02/2015", ("1000", "1500", "1200")),
            mandi_row("01/02/2015", ("800", "1400", "1000"), Variety="White"),
            mandi_row("01/02/2015", ("0", "0", "3000"), Variety="Nasik"),
        ]
    )
    rows = con.sql(
        "select min_per_kg, modal_per_kg, max_per_kg, rows_used from fct_mandi_price_daily"
    ).fetchall()
    assert rows == [(8.0, 12.0, 30.0, 3)]


def test_missing_day_has_no_fact_row(star):
    for fact in ("fct_mandi_price_daily", "fct_retail_price_daily", "fct_wholesale_price_daily"):
        days = star.sql(f"select date_key from {fact} order by 1").fetchall()
        assert days == [(date(2015, 2, 1),), (date(2015, 2, 3),)]


def test_retail_and_wholesale_are_not_mixed(star):
    first = "where date_key = '2015-02-01'"
    assert star.sql(f"select price_per_kg from fct_retail_price_daily {first}").fetchall() == [
        (40.0,)
    ]
    assert star.sql(f"select price_per_kg from fct_wholesale_price_daily {first}").fetchall() == [
        (25.0,)
    ]


def test_zones_are_not_in_dim_city(star):
    assert star.sql("select city from dim_city").fetchall() == [("Delhi",)]


def test_market_keeps_its_latest_district(star):
    rows = star.sql("select market_name, district_name, state_key from dim_market").fetchall()
    assert rows == [("Azadpur", "New Delhi", 7)]


def test_city_is_linked_to_its_mandi(star):
    rows = star.sql(
        "select c.city, k.commodity, m.market_name, x.match from map_city_market x"
        " join dim_city c using (city_key) join dim_commodity k using (commodity_key)"
        " join dim_market m using (market_key)"
    ).fetchall()
    assert ("Delhi", "onion", "Azadpur", "city") in rows
    assert len(rows) == len({commodity for _, commodity, _, _ in rows})


def test_harvest_rows_have_source(star):
    per_commodity = star.sql(
        "select count(h.month) from dim_commodity left join dim_harvest_month h"
        " using (commodity_key) group by commodity_key"
    ).fetchall()
    assert len(per_commodity) == 10 and min(n for (n,) in per_commodity) > 0
    bad = star.sql(
        "select * from dim_harvest_month where source_url not like 'https://%'"
        " or source_url is null or month not between 1 and 12"
        " or basis not in ('crop', 'season', 'unconfirmed')"
    ).fetchall()
    assert bad == []


def test_day_check_is_carried_over(make_star):
    codes = ["07", "27", "29", "09", "19"]
    con = make_star(
        retail=[state_row("2020-01-01", 40, code=c) for c in codes],
        wholesale=[state_row("01-01-2020", 5000, code=c) for c in codes],
    )
    assert con.sql("select date_key, states, is_suspect from fct_day_check").fetchall() == [
        (date(2020, 1, 1), 5, True)
    ]


def test_typical_price_stays_inside_the_range_when_a_variety_has_no_range(make_star):
    con = make_star(
        mandi=[
            mandi_row("01/02/2015", ("1000", "1500", "1200")),
            mandi_row("01/02/2015", ("0", "0", "3000"), Variety="White"),
            mandi_row("01/02/2015", ("0", "0", "3100"), Variety="Nasik"),
            mandi_row("02/02/2015", ("0", "0", "3000")),
        ]
    )
    rows = con.sql(
        "select min_per_kg, modal_per_kg, max_per_kg from fct_mandi_price_daily order by date_key"
    ).fetchall()
    assert rows == [(10.0, 30.0, 31.0), (None, 30.0, None)]
