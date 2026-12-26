import csv
import json

import duckdb
import pytest

from mandiwatch import kaggle as kaggle_source
from mandiwatch import load
from mandiwatch.config import SEEDS_DIR, read_commodities

CITY_COLUMNS = (
    "date,admin1,admin2,market,market_id,latitude,longitude,category,commodity,"
    "commodity_id,unit,priceflag,pricetype,currency,price,usdprice"
).split(",")


def state_row(date, price, state="Delhi", code="07", commodity="Onion"):
    return {
        "date": date,
        "state_name": state,
        "state_code": code,
        "commodity": commodity,
        "price": price,
    }


def mandi_row(date, prices=("1000", "1500", "1250"), market="Azadpur", **changes):
    low, high, modal = prices
    return {
        "Arrival_Date": date,
        "State": "NCT of Delhi",
        "District": "Delhi",
        "Market": market,
        "Commodity": "Onion",
        "Variety": "Red",
        "Grade": "FAQ",
        "Min_Price": low,
        "Max_Price": high,
        "Modal_Price": modal,
    } | changes


def kaggle_row(date, prices=(1000.0, 1500.0, 1250.0), market="Azadpur", **changes):
    """The Kaggle copy has ISO dates and numbers."""
    return mandi_row(date, prices, market, **changes)


def city_row(date="2015-02-15", price="40", **changes):
    return {
        "date": date,
        "admin1": "Delhi",
        "admin2": "Delhi",
        "market": "Delhi",
        "market_id": "934",
        "latitude": "28.67",
        "longitude": "77.22",
        "commodity": "Onions",
        "unit": "KG",
        "pricetype": "Retail",
        "currency": "INR",
        "price": price,
    } | changes


def write_raw(
    raw_dir, retail=(), wholesale=(), mandi=(), city=(), samples=(), kaggle=(), full=False
):
    """Write raw files and a manifest shaped like the real downloads.

    With `full`, the files a finished download would have are all there, though most are empty.
    """
    entries = []

    def save(source, name, text, params=None):
        path = raw_dir / source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="")
        entries.append({"source": source, "path": f"{source}/{name}", "params": params})

    def save_page(name, records, filters):
        params = {"limit": 5000, "offset": 0} | filters
        page = {"total": len(records), "records": list(records)}
        save("govdata", name, json.dumps(page), params)

    for kind, records in (("retail", retail), ("wholesale", wholesale)):
        answer = {"success": True, "result": {"records": list(records), "total": len(records)}}
        save("idp", f"{kind}_2_0.json", json.dumps(answer))
        empty = json.dumps({"success": True, "result": {"records": [], "total": 0}})
        for commodity in read_commodities() if full else ():
            if commodity["commodity_key"] != 2:
                save("idp", f"{kind}_{commodity['commodity_key']}_0.json", empty)
    save_page("page_a.json", mandi, {"filters[Market]": "Azadpur"})
    # All-India samples used to choose markets; loading them would repeat rows.
    save_page("page_b.json", samples, {"filters[Arrival_Date]": "15/02/2015"})
    (raw_dir / "kaggle").mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(
        """
        CREATE TABLE prices (Arrival_Date VARCHAR, State VARCHAR, District VARCHAR,
            Market VARCHAR, Commodity VARCHAR, Variety VARCHAR, Grade VARCHAR,
            Min_Price DOUBLE, Max_Price DOUBLE, Modal_Price DOUBLE)
        """
    )
    for row in kaggle:
        con.execute(f"INSERT INTO prices VALUES ({', '.join('?' * 10)})", list(row.values()))
    for year in kaggle_source.YEARS if full else [2015]:
        con.execute(f"COPY prices TO '{(raw_dir / 'kaggle' / f'{year}.parquet').as_posix()}'")
        con.execute("DELETE FROM prices")
        entries.append({"source": "kaggle", "path": f"kaggle/{year}.parquet", "params": None})
    con.close()
    (raw_dir / "wfp").mkdir(parents=True, exist_ok=True)
    with (raw_dir / "wfp" / "food_prices_ind.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, CITY_COLUMNS, restval="", lineterminator="\n")
        writer.writeheader()
        writer.writerows(city)
    entries.append({"source": "wfp", "path": "wfp/food_prices_ind.csv", "params": None})
    manifest = "".join(json.dumps(entry) + "\n" for entry in entries)
    (raw_dir / "manifest.jsonl").write_text(manifest, encoding="utf-8")


@pytest.fixture
def make_con(tmp_path):
    """Build an in-memory database from the given raw rows, up to the staging views."""

    def make(**rows):
        write_raw(tmp_path, **rows)
        con = duckdb.connect()
        load.load_raw(con, tmp_path, SEEDS_DIR)
        load.run_sql(con, "10_staging.sql")
        return con

    return make


@pytest.fixture
def make_clean(make_con):
    """The same database, taken one step further through the cleaning rules."""

    def make(**rows):
        con = make_con(**rows)
        load.run_sql(con, "20_clean.sql")
        return con

    return make


@pytest.fixture
def make_star(make_clean):
    """The same database with the final tables built."""

    def make(**rows):
        con = make_clean(**rows)
        load.run_sql(con, "25_day_check.sql")
        load.run_sql(con, "30_star.sql")
        return con

    return make
