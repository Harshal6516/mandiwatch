import csv
from datetime import date

import duckdb
import pytest
from conftest import city_row, mandi_row, state_row, write_raw

from mandiwatch import load
from mandiwatch.config import SEEDS_DIR


def test_retail_and_wholesale_dates_agree(make_con):
    con = make_con(retail=[state_row("2015-02-01", 40)], wholesale=[state_row("01-02-2015", 2500)])
    rows = con.sql("select source, date from stg_state_price").fetchall()
    assert set(rows) == {("retail", date(2015, 2, 1)), ("wholesale", date(2015, 2, 1))}


def test_quintal_becomes_kg(make_con):
    con = make_con(retail=[state_row("2015-02-01", 40)], wholesale=[state_row("01-02-2015", 2500)])
    rows = con.sql("select source, price_per_kg from stg_state_price").fetchall()
    assert set(rows) == {("retail", 40.0), ("wholesale", 25.0)}


def test_state_joined_on_code_not_name(make_con):
    con = make_con(
        retail=[state_row("2015-02-01", 40, state="Andaman and Nicobar", code="35")],
        wholesale=[state_row("01-02-2015", 2500, state="Andaman And Nicobar Islands", code="35")],
    )
    assert con.sql("select distinct state_key from stg_state_price").fetchall() == [(35,)]


def test_unknown_commodity_is_null_not_dropped(make_con):
    con = make_con(
        retail=[state_row("2015-02-01", 40, commodity="Sugar")],
        mandi=[mandi_row("01/02/2015", Commodity="Sugar")],
    )
    assert con.sql("select commodity_key from stg_state_price").fetchall() == [(None,)]
    assert con.sql("select commodity_key from stg_mandi_price").fetchall() == [(None,)]


def test_unreadable_date_is_null_not_dropped(make_con):
    con = make_con(retail=[state_row("soon", 40)], mandi=[mandi_row("31/02/2015")])
    assert con.sql("select date_text, date from stg_state_price").fetchall() == [("soon", None)]
    assert con.sql("select date_text, date from stg_mandi_price").fetchall() == [
        ("31/02/2015", None)
    ]


def test_mandi_prices_as_text_or_number_are_divided_by_100(make_con):
    con = make_con(
        mandi=[
            mandi_row("01/02/2015", ("1000", "1500", "1562.5")),
            mandi_row("02/02/2015", (1000, 1500, 1250)),
        ]
    )
    rows = con.sql(
        "select min_per_kg, modal_per_kg, max_per_kg from stg_mandi_price order by date"
    ).fetchall()
    assert rows == [(10.0, 15.625, 15.0), (10.0, 12.5, 15.0)]


def test_na_price_is_null(make_con):
    con = make_con(mandi=[mandi_row("01/02/2015", ("NA", "1500", "1250"))])
    assert con.sql("select min_per_kg, max_per_kg from stg_mandi_price").fetchall() == [
        (None, 15.0)
    ]


def test_zero_min_and_max_are_missing_not_zero(make_con):
    con = make_con(mandi=[mandi_row("01/02/2015", ("0", "0", "0"))])
    rows = con.sql("select min_per_kg, modal_per_kg, max_per_kg from stg_mandi_price").fetchall()
    assert rows == [(None, 0.0, None)]


def test_staging_keeps_every_raw_row_with_a_unique_id(make_con):
    # An unknown state and a repeated row must neither disappear nor multiply.
    con = make_con(
        retail=[state_row("2015-02-01", 40), state_row("2015-02-01", 40, code="99")],
        mandi=[
            mandi_row("01/02/2015"),
            mandi_row("01/02/2015"),
            mandi_row("01/02/2015", State="Atlantis"),
        ],
    )
    for view, expected in (("stg_state_price", 2), ("stg_mandi_price", 3)):
        counts = con.sql(f"select count(*), count(distinct raw_id) from {view}").fetchall()
        assert counts == [(expected, expected)]
    assert con.sql("select min(raw_id) from stg_mandi_price").fetchall() == [("page_a.json#1",)]


def test_unknown_state_has_no_keys(make_con):
    con = make_con(mandi=[mandi_row("01/02/2015", State="Atlantis")])
    rows = con.sql("select state_key, market_key from stg_mandi_price").fetchall()
    assert rows == [(None, None)]


def test_sample_pages_are_not_loaded(make_con):
    con = make_con(mandi=[mandi_row("01/02/2015")], samples=[mandi_row("15/02/2015")])
    assert con.sql("select date_text from stg_mandi_price").fetchall() == [("01/02/2015",)]


def test_market_spellings_share_one_key(make_con):
    names = ["Pune", "Pune APMC", "APMC Pune ", "Pune(Pimpri)"]
    con = make_con(mandi=[mandi_row("01/02/2015", market=n, State="Maharashtra") for n in names])
    rows = con.sql("select market, count(*) from stg_mandi_price group by 1 order by 1").fetchall()
    assert rows == [("Pune", 3), ("Pune (Pimpri)", 1)]
    assert con.sql("select count(distinct market_key) from stg_mandi_price").fetchall() == [(2,)]


def test_same_market_name_in_two_states_gets_two_keys(make_con):
    con = make_con(
        mandi=[
            mandi_row("01/02/2015", market="Pratapgarh", State="Rajasthan"),
            mandi_row("01/02/2015", market="Pratapgarh", State="Uttar Pradesh"),
        ]
    )
    assert con.sql("select count(distinct market_key) from stg_mandi_price").fetchall() == [(2,)]


def test_state_spellings_share_one_market(make_con):
    con = make_con(
        mandi=[
            mandi_row("01/02/2015", market="Chala", State="Kerala"),
            mandi_row("01/02/2026", market="Chala APMC", State="Keralam"),
        ]
    )
    rows = con.sql("select distinct state_key, market_key from stg_mandi_price").fetchall()
    assert len(rows) == 1 and rows[0][0] == 32


def test_city_scope(make_con):
    con = make_con(
        city=[
            city_row(price="40"),
            city_row(price="41", pricetype="Wholesale"),
            city_row(price="42", commodity="Sugar"),
            city_row(price="43", date="2014-12-15"),
            city_row(price="44", unit="L"),
            city_row(price="45", currency="USD"),
        ]
    )
    assert con.sql("select price_per_kg from stg_city_price").fetchall() == [(40.0,)]


def test_city_month_is_first_of_month(make_con):
    con = make_con(city=[city_row("2015-02-15")])
    assert con.sql("select date from stg_city_price").fetchall() == [(date(2015, 2, 1),)]


def test_zones_are_not_cities(make_con):
    con = make_con(
        city=[
            city_row(),
            city_row(market="National Average", market_id="1", admin1=""),
            city_row(market="North Zone", market_id="2", admin1=""),
        ]
    )
    rows = con.sql("select city_key, is_city from stg_city_price order by 1").fetchall()
    assert rows == [(1, False), (2, False), (934, True)]


def test_city_fix_overrides_state_and_coordinates(make_con):
    con = make_con(city=[city_row(market="Raipur", market_id="958", admin1="Maharashtra")])
    assert con.sql("select state_key from stg_city_price").fetchall() == [(22,)]
    assert con.sql("select city, state_key, latitude, longitude from stg_city").fetchall() == [
        ("Raipur", 22, 21.25, 81.63)
    ]


def test_quoted_city_name_with_comma(make_con):
    con = make_con(city=[city_row(market="Panaji, Goa", market_id="1393", admin1="Goa")])
    assert con.sql("select city, state_key from stg_city").fetchall() == [("Panaji, Goa", 30)]


def test_seed_names_are_unique():
    # A name listed twice would silently double every matching price row.
    for file, column in (
        ("gov_state", "state"),
        ("wfp_state", "admin1"),
        ("wfp_city_fix", "market_id"),
    ):
        with (SEEDS_DIR / f"{file}.csv").open(encoding="utf-8", newline="") as handle:
            names = [row[column] for row in csv.DictReader(handle)]
        assert len(names) == len(set(names)), file


def test_missing_download_has_a_clear_message(tmp_path):
    write_raw(tmp_path, retail=[state_row("2015-02-01", 40)])
    (tmp_path / "idp" / "retail_2_0.json").unlink()
    with pytest.raises(FileNotFoundError, match="retail_2_0.json"):
        load.load_raw(duckdb.connect(), tmp_path, SEEDS_DIR)


def test_dadra_and_nagar_haveli_is_a_known_state(make_con):
    con = make_con(retail=[state_row("2020-12-01", 40, state="DNH and DD", code="38")])
    assert con.sql("select state_key from stg_state_price").fetchall() == [(38,)]


def test_every_state_key_used_in_a_seed_is_in_the_state_list(make_con):
    con = make_con()
    missing = con.sql(
        """
        SELECT state_key FROM (
            SELECT state_key FROM seed_gov_state
            UNION SELECT state_key FROM seed_wfp_state
            UNION SELECT state_key FROM seed_wfp_city_fix
        ) WHERE state_key NOT IN (SELECT state_key FROM seed_state)
        """
    ).fetchall()
    assert missing == []


def test_mandi_rows_before_2015_are_out_of_scope(make_con):
    con = make_con(
        mandi=[
            mandi_row("31/12/2014", market="Old Market"),
            mandi_row("01/01/2015"),
            mandi_row("31/02/2015"),  # unreadable, so it stays and is rejected later
        ]
    )
    rows = con.sql("select date_text from stg_mandi_price order by 1").fetchall()
    assert rows == [("01/01/2015",), ("31/02/2015",)]
    assert con.sql("select market from stg_market").fetchall() == [("Azadpur",)]
