"""The command that builds, checks, exports and reports the dashboard tables."""

import duckdb
import pytest
from conftest import city_row, mandi_row
from test_reaction import rows, walk
from test_season import city_prices

from mandiwatch import marts, report


@pytest.fixture
def con(make_star):
    mandi = walk(300, 1)
    shop = [mandi[0] * 2] * 10 + [price * 2 for price in mandi[:-10]]
    # Azadpur is the mandi matched to Delhi. Its days lie before the other series starts.
    azadpur = [mandi_row(f"{day:02}/02/2015") for day in range(1, 6)]
    city = city_prices(lambda i: 40 if i % 12 == 10 else 20) + [city_row("2015-02-15", "40")]
    parts = rows(mandi, shop)
    con = make_star(**parts | {"mandi": parts["mandi"] + azadpur}, city=city)
    marts.build(con)
    return con


def test_good_tables_pass_every_check(con):
    assert set(marts.run_checks(con).values()) == {0}


@pytest.mark.parametrize(
    ("check", "damage"),
    [
        ("empty_tables", "DELETE FROM mart_season_city"),
        ("share_not_positive", "UPDATE mart_city_month SET mandi_share = 0"),
        ("share_not_positive", "UPDATE mart_state_month SET wholesale_share = NULL"),
        ("score_out_of_range", "UPDATE mart_lag SET match_score = 1.5"),
        ("score_out_of_range", "UPDATE mart_lag SET match_score = NULL"),
        ("months_missing", "DELETE FROM mart_season WHERE month = 3"),
        ("offsets_missing", "DELETE FROM mart_reaction WHERE day_offset = 7"),
    ],
)
def test_each_check_catches_its_problem(con, check, damage):
    con.execute(damage)
    assert marts.run_checks(con)[check] > 0


def test_export_writes_every_table_and_no_raw_rows(con, tmp_path):
    marts.export(con, tmp_path)
    names = {path.stem for path in tmp_path.glob("*.parquet")}
    built = {
        name
        for (name,) in con.sql(
            "select table_name from duckdb_tables() where table_name like 'mart_%'"
        ).fetchall()
    }
    assert built <= names
    assert names - built == {
        "dim_city",
        "dim_commodity",
        "dim_date",
        "dim_harvest_month",
        "dim_month",
        "dim_state",
    }
    for name in names:
        file = (tmp_path / f"{name}.parquet").as_posix()
        assert con.sql(f"select count(*) from '{file}'").fetchall() == (
            con.sql(f"select count(*) from {name}").fetchall()
        )


def test_export_twice_gives_the_same_files(con, tmp_path):
    marts.export(con, tmp_path / "one")
    marts.build(con)
    marts.export(con, tmp_path / "two")
    for path in (tmp_path / "one").iterdir():
        assert path.read_bytes() == (tmp_path / "two" / path.name).read_bytes(), path.name


def test_failed_check_exports_nothing(con, tmp_path, monkeypatch):
    monkeypatch.setattr(marts, "run_checks", lambda con: {"empty_tables": 1})
    with pytest.raises(ValueError, match="empty_tables: 1"):
        marts.export(con, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_steadiness_tries_every_setting_and_leaves_the_main_result(con):
    lag, moves = (
        con.sql(f"from {t} order by all").fetchall() for t in ("mart_lag", "mart_reaction")
    )
    settings = [
        name for (name,) in con.sql("select distinct setting from mart_lag_check").fetchall()
    ]
    # The made-up prices end in 2016, so the setting for later years finds nothing.
    assert set(settings) == set(marts.SETTINGS) - {"2019 to 2023"}
    assert con.sql(
        "select best_lag_days from mart_lag_check where source = 'mandi' and setting = 'main'"
    ).fetchall() == [(10,)]
    # The dashboard tables hold the main setting, not the last one tried.
    marts.reaction(con)
    assert con.sql("from mart_lag order by all").fetchall() == lag
    assert con.sql("from mart_reaction order by all").fetchall() == moves


def test_report_has_a_section_per_page(con):
    text = report.stage2(con)
    assert "uv run python -m mandiwatch.marts" in text
    for heading in ("Page 1", "Page 2", "Page 3", "Would other limits change"):
        assert heading in text
    assert "| onion | mandi | 10 | 10 to 10 |" in text


def test_report_shows_the_mandi_share_of_each_year(con):
    # One city-month in 2015 and one added in 2016. No other year has prices.
    con.execute("UPDATE mart_city_month SET mandi_share = 0.4")
    con.execute("""
        INSERT INTO mart_city_month BY NAME
        SELECT * REPLACE (month_key + INTERVAL 1 YEAR AS month_key, 0.6 AS mandi_share)
        FROM mart_city_month
    """)
    assert "| onion | 40% | 60% |" + " none |" * 7 in report.stage2(con)


def test_report_shows_how_much_of_the_gap_comes_after_wholesale(con):
    con.execute("UPDATE mart_three_levels SET mandi_per_kg=10, wholesale_per_kg=14, shop_per_kg=20")
    text = report.stage2(con)
    assert "| onion | 60% | 60% | none |" in text
    assert "| onion | 60% | 60% | 0 of 1 |" in text


def test_report_shows_when_the_wholesale_split_depends_on_odd_months(con):
    # In one month the mandi price is above the wholesale price, which cannot be a normal step.
    con.execute("UPDATE mart_three_levels SET mandi_per_kg=10, wholesale_per_kg=16, shop_per_kg=20")
    con.execute("""
        UPDATE mart_three_levels SET mandi_per_kg = 18
        WHERE month_key = (SELECT min(month_key) FROM mart_three_levels)
    """)
    assert "| onion | 40% | " in report.stage2(con)


def test_report_counts_the_cities_that_share_the_season(con):
    # Every made-up city is dear in the same month, then one of them is not.
    dearest = "(SELECT arg_max(month, season_index) FROM mart_season WHERE commodity_key = 2)"
    cities = con.sql("select count(distinct city_key) from mart_season_city").fetchall()[0][0]
    con.execute("UPDATE mart_season SET is_seasonal = true")
    con.execute("UPDATE mart_season_city SET season_index = 90")
    con.execute(f"UPDATE mart_season_city SET season_index = 110 WHERE month = {dearest}")
    con.execute(f"""
        UPDATE mart_season_city SET season_index = 100 WHERE month = {dearest}
        AND city_key = (SELECT min(city_key) FROM mart_season_city)
    """)
    assert f"| onion | {cities} of {cities} | {cities - 1} of {cities} |" in report.stage2(con)


def test_stage2_report_leaves_stage1_alone(con, tmp_path):
    path = tmp_path / "RESULTS.md"
    first = f"{report.START}\nstage one\n{report.END}\n"
    path.write_text(f"{first}{report.START2}\nold\n{report.END2}\nmine\n", encoding="utf-8")
    report.write_stage2(con, path)
    text = path.read_text(encoding="utf-8")
    assert text.startswith(first)
    assert text.endswith(f"{report.END2}\nmine\n")
    assert "\nold\n" not in text


def test_command_needs_the_stage_1_database(tmp_path):
    with pytest.raises(FileNotFoundError, match="mandiwatch.build"):
        marts.run(tmp_path / "none.duckdb", tmp_path / "out", tmp_path / "RESULTS.md")
    assert not (tmp_path / "none.duckdb").exists()


@pytest.mark.parametrize(
    ("share", "text"), [("0.5449999999999999", "55%"), ("0.545", "55%"), ("0.5444", "54%")]
)
def test_percent_rounds_like_power_bi(share, text):
    # An exact half goes up, even when it is stored a hair below.
    assert duckdb.sql(f"select {report.percent(share)}").fetchall() == [(text,)]
