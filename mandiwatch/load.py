"""Load the raw files into DuckDB unchanged. The SQL files do all the cleaning.

Every value is loaded as text, and each row gets a `raw_id` of `<file>#<row number>`, so any
later row can be traced back to its file.
"""

import json
from datetime import date
from pathlib import Path

import duckdb
import holidays

from mandiwatch.config import SQL_DIR, START_DATE
from mandiwatch.mandi import PAGE_SIZE

# Festivals with special food demand, as the holidays package names them, and our shorter names.
FESTIVALS = {
    "Pongal": "Pongal",
    "Makar Sankranti": "Makar Sankranti",
    "Maha Shivaratri": "Maha Shivaratri",
    "Holi": "Holi",
    "Ram Navami": "Ram Navami",
    "Id-ul-Fitr": "Id-ul-Fitr",
    "Id-ul-Zuha (Bakrid)": "Id-ul-Zuha",
    "Raksha Bandhan": "Raksha Bandhan",
    "Janmashtami (Vaishnava)": "Janmashtami",
    "Onam": "Onam",
    "Dussehra": "Dussehra",
    "Diwali (Deepavali)": "Diwali",
    "Christmas": "Christmas",
}
SEEDS = [
    "commodity",
    "state",
    "wfp_state",
    "wfp_city_fix",
    "gov_state",
    "city_district",
    "city_mandi",
    "harvest_month",
]
MAX_JSON_BYTES = 128 * 1024 * 1024
STATE_RECORD = """STRUCT(date VARCHAR, state_name VARCHAR, state_code VARCHAR, commodity VARCHAR,
    price VARCHAR)[]"""
MANDI_RECORD = """STRUCT(Arrival_Date VARCHAR, State VARCHAR, District VARCHAR, Market VARCHAR,
    Commodity VARCHAR, Variety VARCHAR, Grade VARCHAR, Min_Price VARCHAR, Max_Price VARCHAR,
    Modal_Price VARCHAR)[]"""


def run_sql(con: duckdb.DuckDBPyConnection, filename: str) -> None:
    """Run one file from the sql folder."""
    con.execute((SQL_DIR / filename).read_text(encoding="utf-8"))


def load_raw(con: duckdb.DuckDBPyConnection, raw_dir: Path, seeds_dir: Path) -> None:
    """Create the raw_* tables from the files in the manifest, and the seed_* tables."""
    state_files, mandi_files, city_files = _files(raw_dir)
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_state_price AS
        WITH pages AS (
            SELECT parse_filename(filename) AS file, result.records AS records
            FROM read_json(?, columns = {{result: 'STRUCT(records {STATE_RECORD})'}},
                format = 'unstructured', filename = true, maximum_object_size = {MAX_JSON_BYTES})
        ), numbered AS (
            SELECT file, unnest(records) AS r, generate_subscripts(records, 1) AS n FROM pages
        )
        SELECT split_part(file, '_', 1) AS source, file || '#' || n AS raw_id, r.date AS date_text,
            r.state_name, r.state_code, r.commodity, r.price AS price_text
        FROM numbered
        """,
        [state_files],
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw_mandi_price AS
        WITH pages AS (
            SELECT parse_filename(filename) AS file, records
            FROM read_json(?, columns = {{records: '{MANDI_RECORD}'}},
                format = 'unstructured', filename = true, maximum_object_size = {MAX_JSON_BYTES})
        ), numbered AS (
            SELECT file, unnest(records) AS r, generate_subscripts(records, 1) AS n FROM pages
        )
        SELECT file || '#' || n AS raw_id, r.Arrival_Date AS date_text, r.State AS state,
            r.District AS district, r.Market AS market, r.Commodity AS commodity,
            r.Variety AS variety, r.Grade AS grade, r.Min_Price AS min_text,
            r.Max_Price AS max_text, r.Modal_Price AS modal_text
        FROM numbered
        """,
        [mandi_files],
    )
    # DuckDB guesses this file's quoting wrongly, so it is given here.
    con.execute(
        """
        CREATE OR REPLACE TABLE raw_city_price AS
        SELECT parse_filename(filename) || '#' || row_number() OVER () AS raw_id,
            * EXCLUDE (filename)
        FROM read_csv(?, header = true, all_varchar = true, delim = ',', quote = '"',
            escape = '"', filename = true)
        """,
        [city_files],
    )
    for name in SEEDS:
        con.execute(
            f"CREATE OR REPLACE TABLE seed_{name} AS SELECT * FROM read_csv(?, header = true)",
            [str(seeds_dir / f"{name}.csv")],
        )
    con.execute("CREATE OR REPLACE TABLE seed_festival (date DATE, year INTEGER, festival VARCHAR)")
    con.executemany(
        "INSERT INTO seed_festival VALUES (?, ?, ?)",
        [(day, day.year, name) for day, name in festivals(START_DATE.year, date.today().year)],
    )


def festivals(first_year: int, last_year: int) -> list[tuple[date, str]]:
    """The dates of each festival in FESTIVALS. Two can fall on one day."""
    calendar = holidays.India(
        years=range(first_year, last_year + 1), categories=holidays.India.supported_categories
    )
    return sorted(
        (day, FESTIVALS[name])
        for day in calendar
        for name in calendar.get_list(day)
        if name in FESTIVALS
    )


def _files(raw_dir: Path) -> tuple[list[str], list[str], list[str]]:
    """The state, mandi and city files listed in the manifest."""
    latest = {}
    with (raw_dir / "manifest.jsonl").open(encoding="utf-8") as manifest:
        for line in manifest:
            entry = json.loads(line)
            latest[entry["path"]] = entry
    state, mandi, city = [], [], []
    for path, entry in sorted(latest.items()):
        if entry["source"] == "idp":
            group = state
        elif entry["source"] == "wfp":
            group = city
        elif entry["source"] == "govdata" and _is_market_page(entry["params"]):
            group = mandi
        else:
            continue
        if not (raw_dir / path).exists():
            raise FileNotFoundError(f"{path} is in the manifest but missing. Download it again.")
        group.append(str(raw_dir / path))
    for name, group in (("idp", state), ("govdata", mandi), ("wfp", city)):
        if not group:
            raise FileNotFoundError(f"No {name} files in {raw_dir}. Run its download first.")
    return state, mandi, city


def _is_market_page(params: dict) -> bool:
    """Skip small checks and the all-India samples, whose rows would be repeats."""
    return "filters[Market]" in params and params["limit"] == PAGE_SIZE
