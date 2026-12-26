"""Mandi prices come from the Kaggle copy; our own download only fills the days it lacks."""

import json

import duckdb
from conftest import kaggle_row, mandi_row, write_raw

from mandiwatch import load
from mandiwatch.config import SEEDS_DIR


def staged(con):
    return con.sql("select date_text, modal_per_kg from stg_mandi_price order by 1").fetchall()


def test_kaggle_rows_are_loaded_in_rupees_per_kg(make_con):
    con = make_con(kaggle=[kaggle_row("2015-02-01")])
    rows = con.sql(
        "select raw_id, date::varchar, commodity_key, min_per_kg, modal_per_kg, max_per_kg"
        " from stg_mandi_price"
    ).fetchall()
    assert rows == [("2015.parquet#1", "2015-02-01", 2, 10.0, 12.5, 15.0)]


def test_our_download_only_fills_days_kaggle_lacks(make_con):
    con = make_con(
        kaggle=[kaggle_row("2015-02-01")],
        mandi=[
            mandi_row("01/02/2015", ("900", "1500", "1000")),  # Kaggle has this day
            mandi_row("02/02/2015", ("1000", "1500", "1300")),
        ],
    )
    assert staged(con) == [("02/02/2015", 13.0), ("2015-02-01", 12.5)]


def test_a_day_is_matched_despite_a_renamed_market(make_con):
    con = make_con(
        kaggle=[kaggle_row("2015-02-01", market="Rajkot (Veg.Sub Yard)", State="Gujarat")],
        mandi=[mandi_row("01/02/2015", market="Rajkot(Veg.Sub Yard) APMC", State="Gujarat")],
    )
    assert staged(con) == [("2015-02-01", 12.5)]


def test_another_commodity_or_mandi_does_not_block_a_day(make_con):
    con = make_con(
        kaggle=[kaggle_row("2015-02-01")],
        mandi=[
            mandi_row("01/02/2015", Commodity="Tomato"),
            mandi_row("01/02/2015", market="Narela"),
        ],
    )
    assert len(staged(con)) == 3


def test_only_our_mandis_and_commodities_are_loaded_from_kaggle(make_con):
    con = make_con(
        kaggle=[
            kaggle_row("2015-02-01"),
            kaggle_row("2015-02-01", market="Car Nicobar", State="Andaman and Nicobar"),
            kaggle_row("2015-02-01", Commodity="Gur (Jaggery)"),
        ]
    )
    assert con.sql("select market, commodity from raw_mandi_price").fetchall() == [
        ("Azadpur", "Onion")
    ]


def test_the_space_before_a_bracket_does_not_matter(make_con):
    con = make_con(
        kaggle=[kaggle_row("2015-02-01", Commodity="Bengal Gram (Gram)(Whole)", Variety="A (B)")],
        mandi=[mandi_row("02/02/2015", Commodity="Bengal Gram(Gram)(Whole)", Variety="A(B)")],
    )
    rows = con.sql("select distinct commodity_key, market_key, variety from stg_mandi_price")
    assert rows.fetchall() == [(10, 1, "A (B)")]


def test_build_works_without_our_own_mandi_download(tmp_path):
    write_raw(tmp_path, kaggle=[kaggle_row("2015-02-01")])
    manifest = tmp_path / "manifest.jsonl"
    lines = manifest.read_text(encoding="utf-8").splitlines()
    kept = [line for line in lines if json.loads(line)["source"] != "govdata"]
    manifest.write_text("\n".join(kept) + "\n", encoding="utf-8")
    con = duckdb.connect()
    load.load_raw(con, tmp_path, SEEDS_DIR)
    load.run_sql(con, "10_staging.sql")
    assert staged(con) == [("2015-02-01", 12.5)]


def test_every_city_mandi_is_in_the_mandi_list(make_con):
    missing = make_con().sql(
        """
        SELECT c.mandi, c.commodity FROM seed_city_mandi AS c
        JOIN seed_gov_state AS s ON s.state = c.state
        JOIN seed_commodity AS k ON k.gov_name = c.commodity
        ANTI JOIN seed_mandi AS m ON m.state_key = s.state_key AND m.commodity = k.commodity
            AND m.mandi = mandi_name(c.mandi)
        """
    )
    assert missing.fetchall() == []
