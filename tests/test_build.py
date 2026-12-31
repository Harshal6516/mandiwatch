import json
import shutil
from datetime import date, timedelta

import duckdb
import pytest
from conftest import city_row, kaggle_row, mandi_row, state_row, write_raw
from test_reaction import rows as price_rows
from test_reaction import walk
from test_season import city_prices

from mandiwatch import build, checks, report
from mandiwatch.config import SEEDS_DIR


def rows(**changes):
    """A little of every source, so that no final table is empty."""
    return {
        "retail": [state_row("2015-02-01", 40)],
        "wholesale": [state_row("01-02-2015", 2000)],
        "kaggle": [kaggle_row("2015-02-01")],
        "city": [city_row()],
    } | changes


@pytest.fixture
def raw_dir(tmp_path):
    """Finished downloads with enough prices for every dashboard and forecast table."""
    mandi = walk(300, 1)
    shop = [mandi[0] * 2] * 10 + [price * 2 for price in mandi[:-10]]
    days = [f"2015-02-{day:02}" for day in range(1, 6)]
    # The forecast's mandis are chosen from 2016 on.
    days += [f"2016-01-{day:02}" for day in range(4, 8)]
    city = city_prices(lambda i: 40 if i % 12 == 10 else 20) + [city_row("2015-02-15", "40")]
    write_raw(
        tmp_path / "raw",
        full=True,
        **price_rows(mandi, shop) | {"kaggle": [kaggle_row(day) for day in days], "city": city},
    )
    return tmp_path / "raw"


@pytest.fixture
def seeds_dir(tmp_path):
    """The real lists, but with one mandi, so that the made-up files can hold every listed one."""
    folder = shutil.copytree(SEEDS_DIR, tmp_path / "seeds")
    (folder / "mandi.csv").write_text("commodity,state_key,mandi\nonion,7,Azadpur\n")
    return folder


def count_tables(db_path):
    with duckdb.connect(str(db_path), read_only=True) as con:
        names = [name for (name,) in con.sql("select table_name from duckdb_tables()").fetchall()]
        return {n: con.sql(f"select count(*) from {n}").fetchall()[0][0] for n in names}


def test_build_twice_gives_same_counts(tmp_path, raw_dir, seeds_dir):
    db_path = tmp_path / "test.duckdb"
    build.build(raw_dir, db_path, seeds_dir)
    first = count_tables(db_path)
    build.build(raw_dir, db_path, seeds_dir)
    assert first["fct_mandi_price_daily"] > 0
    assert count_tables(db_path) == first
    assert [p.name for p in tmp_path.glob("*.tmp*")] == []


def test_one_build_makes_the_dashboard_and_forecast_tables(tmp_path, raw_dir, seeds_dir):
    build.build(raw_dir, tmp_path / "test.duckdb", seeds_dir)
    found = count_tables(tmp_path / "test.duckdb")
    for name in ("mart_season", "mart_reaction", "mart_city_month", "forecast_row"):
        assert found[name] > 0


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"wholesale": []}, "empty_tables"),  # a final table
        ({}, "dashboard empty_tables"),  # too few prices for the dashboard
    ],
)
def test_failed_check_keeps_old_database(tmp_path, seeds_dir, changes, message):
    db_path = tmp_path / "test.duckdb"
    db_path.write_bytes(b"old database")
    write_raw(tmp_path / "raw", full=True, **rows(**changes))
    with pytest.raises(ValueError, match=message):
        build.build(tmp_path / "raw", db_path, seeds_dir)
    assert db_path.read_bytes() == b"old database"


def test_a_build_without_forecast_rows_is_refused(tmp_path, raw_dir, seeds_dir, monkeypatch):
    run_sql = build.load.run_sql

    def emptied(con, filename):
        run_sql(con, filename)
        if filename == "60_forecast.sql":
            con.execute("DELETE FROM forecast_row")

    monkeypatch.setattr(build.load, "run_sql", emptied)
    with pytest.raises(ValueError, match="forecast empty_tables: 1"):
        build.build(raw_dir, tmp_path / "test.duckdb", seeds_dir)
    assert not (tmp_path / "test.duckdb").exists()


def test_publish_writes_the_dashboard_files_and_both_reports(tmp_path, raw_dir, seeds_dir):
    db_path, results = tmp_path / "test.duckdb", tmp_path / "RESULTS.md"
    build.build(raw_dir, db_path, seeds_dir)
    markers = [report.START, report.END, report.START2, report.END2]
    results.write_text("\n".join(markers) + "\n", encoding="utf-8")
    build.publish(db_path, tmp_path / "out", results)
    assert (tmp_path / "out" / "mart_season.parquet").exists()
    text = results.read_text(encoding="utf-8")
    assert "### Quality checks" in text and "Page 1" in text


# --- Names that match nothing -----------------------------------------------------------------


def test_a_listed_mandi_without_any_price_stops_the_build(tmp_path, raw_dir, seeds_dir):
    with (seeds_dir / "mandi.csv").open("a") as file:
        file.write("onion,7,Gone Mandi\n")
    with pytest.raises(ValueError, match="onion at Gone Mandi, Delhi"):
        build.build(raw_dir, tmp_path / "test.duckdb", seeds_dir)
    assert not (tmp_path / "test.duckdb").exists()


def test_an_unknown_state_stops_the_build(tmp_path, seeds_dir):
    kaggle = [kaggle_row("2015-02-01"), kaggle_row("2015-02-01", State="Dilli")]
    write_raw(tmp_path / "raw", full=True, **rows(kaggle=kaggle))
    with pytest.raises(ValueError, match="state Dilli"):
        build.build(tmp_path / "raw", tmp_path / "test.duckdb", seeds_dir)


def renamed(gap, reports=30, **changes):
    """Azadpur reports for 5 days. After `gap` days another name starts in its district."""
    old = [kaggle_row(f"2015-02-{day:02}") for day in range(1, 6)]
    first = date(2015, 2, 5) + timedelta(days=gap)
    new = [
        kaggle_row(f"{first + timedelta(days=i)}", market="New Name", **changes)
        for i in range(reports)
    ]
    return rows(kaggle=old + new)


def test_report_lists_a_possible_rename(make_star):
    text = report.stage1(make_star(**renamed(gap=1)))
    assert "| onion | Azadpur | 2015-02-05 | New Name | 2015-02-06 | 30 |" in text


@pytest.mark.parametrize(
    "other",
    [
        {"gap": 0},  # both reported on one day, so they are two mandis
        {"gap": 61},
        {"gap": 1, "reports": 29},
        {"gap": 1, "District": "Elsewhere"},
    ],
)
def test_other_new_names_are_not_called_renames(make_star, other):
    assert "New Name" not in report.stage1(make_star(**renamed(**other)))


def forget(raw_dir, path):
    """Take one file out of the manifest, as if its download never finished."""
    manifest = raw_dir / "manifest.jsonl"
    lines = manifest.read_text(encoding="utf-8").splitlines()
    kept = [line for line in lines if json.loads(line)["path"] != path]
    assert len(kept) == len(lines) - 1
    manifest.write_text("\n".join(kept) + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("kaggle/2020.parquet", "kaggle.*2020"),
        ("idp/wholesale_7_0.json", "idp.*wholesale_7"),
        ("wfp/food_prices_ind.csv", "wfp"),
    ],
)
def test_unfinished_download_is_refused(tmp_path, path, message):
    write_raw(tmp_path / "raw", full=True, **rows())
    forget(tmp_path / "raw", path)
    with pytest.raises(FileNotFoundError, match=message):
        build.build(tmp_path / "raw", tmp_path / "test.duckdb")
    assert not (tmp_path / "test.duckdb").exists()


def test_missing_later_page_is_refused(tmp_path):
    write_raw(tmp_path / "raw", full=True, **rows())
    page = tmp_path / "raw" / "idp" / "retail_2_0.json"
    answer = json.loads(page.read_text(encoding="utf-8"))
    answer["result"]["total"] = 32_001
    page.write_text(json.dumps(answer), encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="retail_2: 1 of 32001 rows"):
        build.build(tmp_path / "raw", tmp_path / "test.duckdb")


def test_cut_off_manifest_line_does_not_stop_the_build(tmp_path, raw_dir, seeds_dir):
    manifest = raw_dir / "manifest.jsonl"
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text('{"source": "wfp", "pa\n' + text, encoding="utf-8")
    build.build(raw_dir, tmp_path / "test.duckdb", seeds_dir)
    assert count_tables(tmp_path / "test.duckdb")["fct_mandi_price_daily"] > 0


def test_good_data_passes_every_check(make_star):
    assert set(checks.run_checks(make_star(**rows())).values()) == {0}


@pytest.mark.parametrize(
    ("check", "damage"),
    [
        ("price_not_positive", "UPDATE fct_retail_price_daily SET price_per_kg = 0"),
        ("price_not_positive", "UPDATE fct_mandi_price_daily SET min_per_kg = 0"),
        ("min_modal_max_order", "UPDATE fct_mandi_price_daily SET modal_per_kg = 99"),
        ("unknown_date", "DELETE FROM dim_date WHERE date_key = '2015-02-01'"),
        ("unknown_commodity", "DELETE FROM dim_commodity WHERE commodity = 'onion'"),
        ("unknown_place", "DELETE FROM dim_market"),
        ("repeated_mandi_rows", "INSERT INTO clean_mandi_price FROM clean_mandi_price"),
        ("lost_rows", "DELETE FROM clean_state_price WHERE source = 'retail'"),
        ("empty_tables", "DELETE FROM fct_wholesale_price_daily"),
    ],
)
def test_each_check_catches_its_problem(make_star, check, damage):
    con = make_star(**rows())
    con.execute(damage)
    assert checks.run_checks(con)[check] > 0


def test_report_lists_gaps(make_star):
    first, last = date(2023, 3, 26), date(2023, 8, 7)
    con = make_star(**rows(wholesale=[state_row(f"{day:%d-%m-%Y}", 2000) for day in (first, last)]))
    text = report.stage1(con)
    assert (last - first - timedelta(days=1)).days == 133
    assert "| wholesale | 2023-03-27 | 2023-08-06 | 133 days | 1 |" in text


def test_a_missing_city_month_is_a_gap(make_star):
    con = make_star(**rows(city=[city_row("2015-02-15"), city_row("2015-04-15")]))
    assert "| city | 2015-03 | 2015-03 | 1 month | 1 |" in report.stage1(con)


def test_report_counts_kept_and_rejected(make_star):
    con = make_star(**rows(retail=[state_row("2015-02-01", 40), state_row("2015-02-02", "")]))
    text = report.stage1(con)
    assert "| retail | 1 | 1 | 2015-02-01 | 2015-02-01 | 1 states |" in text
    assert "| retail | missing_price | 1 | 50.00% |" in text


def test_report_counts_kaggle_rows_outside_the_scope(make_star):
    con = make_star(**rows(kaggle=[kaggle_row("2015-02-01"), kaggle_row("2015-02-01", market="X")]))
    assert "| Kaggle: other mandis and commodities | 2 | 1 | 1 |" in report.stage1(con)


def test_report_compares_kaggle_with_our_download(make_star):
    same = mandi_row("01/02/2015")
    lost = mandi_row("31/01/2015")
    con = make_star(**rows(mandi=[same, same, lost]))
    assert "| 2015 | 2 | 1 | 1 | 0 |" in report.stage1(con)


def test_report_keeps_text_outside_markers(tmp_path, make_star):
    path = tmp_path / "RESULTS.md"
    path.write_text(f"mine\n{report.START}\nold\n{report.END}\nalso mine\n", encoding="utf-8")
    con = make_star(**rows())
    report.write_results(con, path)
    text = path.read_text(encoding="utf-8")
    assert text.startswith(f"mine\n{report.START}\n")
    assert text.endswith(f"{report.END}\nalso mine\n")
    assert "\nold\n" not in text
    report.write_results(con, path)
    assert path.read_text(encoding="utf-8") == text


def test_report_refuses_a_file_without_markers(tmp_path, make_star):
    path = tmp_path / "RESULTS.md"
    path.write_text("mine\n", encoding="utf-8")
    with pytest.raises(ValueError, match="stage1:start"):
        report.write_results(make_star(**rows()), path)
    assert path.read_text(encoding="utf-8") == "mine\n"
