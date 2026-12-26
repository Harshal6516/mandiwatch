import json
from datetime import date, timedelta

import duckdb
import pytest
from conftest import city_row, kaggle_row, mandi_row, state_row, write_raw

from mandiwatch import build, checks, report


def rows(**changes):
    """A little of every source, so that no final table is empty."""
    return {
        "retail": [state_row("2015-02-01", 40)],
        "wholesale": [state_row("01-02-2015", 2000)],
        "kaggle": [kaggle_row("2015-02-01")],
        "city": [city_row()],
    } | changes


def count_tables(db_path):
    with duckdb.connect(str(db_path), read_only=True) as con:
        names = [name for (name,) in con.sql("select table_name from duckdb_tables()").fetchall()]
        return {n: con.sql(f"select count(*) from {n}").fetchall()[0][0] for n in names}


def test_build_twice_gives_same_counts(tmp_path):
    write_raw(tmp_path / "raw", full=True, **rows())
    db_path = tmp_path / "test.duckdb"
    build.build(tmp_path / "raw", db_path)
    first = count_tables(db_path)
    build.build(tmp_path / "raw", db_path)
    assert first["fct_mandi_price_daily"] == 1
    assert count_tables(db_path) == first
    assert [p.name for p in tmp_path.glob("*.tmp*")] == []


def test_failed_check_keeps_old_database(tmp_path):
    db_path = tmp_path / "test.duckdb"
    db_path.write_bytes(b"old database")
    write_raw(tmp_path / "raw", full=True, **rows(kaggle=[]))
    with pytest.raises(ValueError, match="empty_tables: 1"):
        build.build(tmp_path / "raw", db_path)
    assert db_path.read_bytes() == b"old database"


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


def test_cut_off_manifest_line_does_not_stop_the_build(tmp_path):
    write_raw(tmp_path / "raw", full=True, **rows())
    manifest = tmp_path / "raw" / "manifest.jsonl"
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text('{"source": "wfp", "pa\n' + text, encoding="utf-8")
    build.build(tmp_path / "raw", tmp_path / "test.duckdb")
    assert count_tables(tmp_path / "test.duckdb")["fct_mandi_price_daily"] == 1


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
