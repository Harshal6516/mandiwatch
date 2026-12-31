"""Load the raw files into DuckDB unchanged. The SQL files do all the cleaning.

The Kaggle files cover every mandi and commodity in India, so only the ones in seeds/mandi.csv are
loaded from them.

Every value is loaded as text, and each row gets a `raw_id` of `<file>#<row number>`, so any
later row can be traced back to its file.
"""

import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import duckdb
import holidays

from mandiwatch.config import SQL_DIR, START_DATE, read_commodities
from mandiwatch.fetch import read_manifest
from mandiwatch.idp import RESOURCES
from mandiwatch.kaggle import YEARS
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
    "mandi",
    "other_product",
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
    files = _files(raw_dir)
    run_sql(con, "05_names.sql")
    for name in SEEDS:
        con.execute(
            f"CREATE OR REPLACE TABLE seed_{name} AS SELECT * FROM read_csv(?, header = true)",
            [str(seeds_dir / f"{name}.csv")],
        )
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
        [files["idp"]],
    )
    con.execute(
        """
        CREATE OR REPLACE TABLE raw_mandi_price AS
        SELECT 'kaggle' AS origin, parse_filename(r.filename) || '#' || (r.file_row_number + 1)
                AS raw_id,
            r.Arrival_Date AS date_text, r.State AS state, r.District AS district,
            r.Market AS market, r.Commodity AS commodity, r.Variety AS variety, r.Grade AS grade,
            r.Min_Price::VARCHAR AS min_text, r.Max_Price::VARCHAR AS max_text,
            r.Modal_Price::VARCHAR AS modal_text
        FROM read_parquet(?, filename = true, file_row_number = true) AS r
        JOIN seed_gov_state AS s ON s.state = r.State
        JOIN seed_commodity AS c ON tidy_name(c.gov_name) = tidy_name(r.Commodity)
        SEMI JOIN seed_mandi AS m ON m.state_key = s.state_key AND m.commodity = c.commodity
            AND m.mandi = mandi_name(r.Market)
        """,
        [files["kaggle"]],
    )
    # Every name the file uses for our foods, so that one we do not know is noticed, not just lost.
    con.execute(
        """
        CREATE OR REPLACE TABLE raw_kaggle_name AS
        SELECT r.State AS state, s.state_key, r.District AS district, c.commodity_key, c.commodity,
            mandi_name(r.Market) AS mandi, min(r.Arrival_Date) AS first_day,
            max(r.Arrival_Date) AS last_day, count(DISTINCT r.Arrival_Date) AS days
        FROM read_parquet(?) AS r
        JOIN seed_commodity AS c ON tidy_name(c.gov_name) = tidy_name(r.Commodity)
        LEFT JOIN seed_gov_state AS s ON s.state = r.State
        GROUP BY ALL
        """,
        [files["kaggle"]],
    )
    con.execute(
        "CREATE OR REPLACE TABLE raw_kaggle_size AS SELECT count(*) AS rows FROM read_parquet(?)",
        [files["kaggle"]],
    )
    if files["govdata"]:
        _add_own_mandi_download(con, files["govdata"])
    # DuckDB guesses this file's quoting wrongly, so it is given here.
    con.execute(
        """
        CREATE OR REPLACE TABLE raw_city_price AS
        SELECT parse_filename(filename) || '#' || row_number() OVER () AS raw_id,
            * EXCLUDE (filename)
        FROM read_csv(?, header = true, all_varchar = true, delim = ',', quote = '"',
            escape = '"', filename = true)
        """,
        [files["wfp"]],
    )
    con.execute("CREATE OR REPLACE TABLE seed_festival (date DATE, year INTEGER, festival VARCHAR)")
    con.executemany(
        "INSERT INTO seed_festival VALUES (?, ?, ?)",
        [(day, day.year, name) for day, name in festivals(START_DATE.year, date.today().year)],
    )


def _add_own_mandi_download(con: duckdb.DuckDBPyConnection, files: list[str]) -> None:
    con.execute(
        f"""
        INSERT INTO raw_mandi_price BY NAME
        WITH pages AS (
            SELECT parse_filename(filename) AS file, records
            FROM read_json(?, columns = {{records: '{MANDI_RECORD}'}},
                format = 'unstructured', filename = true, maximum_object_size = {MAX_JSON_BYTES})
        ), numbered AS (
            SELECT file, unnest(records) AS r, generate_subscripts(records, 1) AS n FROM pages
        )
        SELECT 'govdata' AS origin, file || '#' || n AS raw_id,
            r.Arrival_Date AS date_text, r.State AS state,
            r.District AS district, r.Market AS market, r.Commodity AS commodity,
            r.Variety AS variety, r.Grade AS grade, r.Min_Price AS min_text,
            r.Max_Price AS max_text, r.Modal_Price AS modal_text
        FROM numbered
        """,
        [files],
    )


def festivals(first_year: int, last_year: int) -> list[tuple[date, str]]:
    """The dates of each festival in FESTIVALS. Two can fall on one day."""
    calendar = holidays.India(
        years=range(first_year, last_year + 1),
        categories=holidays.India.supported_categories,
        language="en_IN",  # otherwise the names follow the computer's own language
    )
    return sorted(
        (day, FESTIVALS[name])
        for day in calendar
        for name in calendar.get_list(day)
        if name in FESTIVALS
    )


def _files(raw_dir: Path) -> dict[str, list[str]]:
    """The files to load for each source in the manifest."""
    files: dict[str, list[str]] = {"idp": [], "kaggle": [], "wfp": [], "govdata": []}
    for path, entry in sorted(read_manifest(raw_dir).items()):
        if entry["source"] not in files:
            continue
        if entry["source"] == "govdata" and not _is_market_page(entry["params"]):
            continue
        if not (raw_dir / path).exists():
            raise FileNotFoundError(f"{path} is in the manifest but missing. Download it again.")
        files[entry["source"]].append(str(raw_dir / path))
    for source, paths in files.items():
        # Our own mandi download needs an API key and only fills gaps, so it is optional.
        if not paths and source != "govdata":
            raise FileNotFoundError(f"No {source} files in {raw_dir}. Run its download first.")
    return files


def check_downloads(raw_dir: Path) -> None:
    """Refuse to go on if a download stopped before its last file."""
    files = {source: [Path(path) for path in paths] for source, paths in _files(raw_dir).items()}
    years = {path.stem for path in files["kaggle"]}
    problems = [f"kaggle: no file for {year}" for year in YEARS if str(year) not in years]
    rows: dict[str, int] = defaultdict(int)
    totals: dict[str, int] = {}
    for path in files["idp"]:
        series = path.stem.rsplit("_", 1)[0]  # the last part is the page's first row
        result = json.loads(path.read_bytes())["result"]
        rows[series] += len(result["records"])
        totals[series] = result["total"]
    for kind in RESOURCES:
        for commodity in read_commodities():
            series = f"{kind}_{commodity['commodity_key']}"
            if series not in totals:
                problems.append(f"idp: no file for {series}")
            elif rows[series] != totals[series]:
                problems.append(f"idp: {series}: {rows[series]} of {totals[series]} rows")
    if problems:
        raise FileNotFoundError(
            f"Unfinished downloads. Run them again; saved files are kept. {'; '.join(problems)}"
        )


def _is_market_page(params: dict) -> bool:
    """Skip small checks and the all-India samples, whose rows would be repeats."""
    return "filters[Market]" in params and params["limit"] == PAGE_SIZE
