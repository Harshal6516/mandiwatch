"""Build, check and export the small tables the dashboard reads.

Run after mandiwatch.build: uv run python -m mandiwatch.marts

The tables are added to the database and saved as Parquet files in dashboard/data. The measured
numbers are written to RESULTS.md.
"""

from datetime import date
from pathlib import Path

import duckdb

from mandiwatch import load, report
from mandiwatch.config import DB_PATH, ROOT, START_DATE

EXPORT_DIR = ROOT / "dashboard" / "data"
DIMENSIONS = [
    "dim_city",
    "dim_commodity",
    "dim_date",
    "dim_harvest_month",
    "dim_month",
    "dim_state",
]

# Other reasonable limits for page 2. A finding that changes between them is not a headline.
SETTINGS = {
    "main": {},
    "moves of 15%": {"rise": 0.15},
    "moves of 35%": {"rise": 0.35},
    "without suspect days": {"skip_suspect": True},
    "2015 to 2018": {"last_day": date(2018, 12, 31)},
    "2019 to 2023": {"first_day": date(2019, 1, 1)},
}


def reaction(
    con: duckdb.DuckDBPyConnection,
    rise: float = 0.25,
    first_day: date = START_DATE,
    last_day: date = date(2023, 12, 31),
    skip_suspect: bool = False,
) -> None:
    """Build the page 2 tables. A fall counts if a rise of `rise` would undo it."""
    con.execute(
        "CREATE OR REPLACE TEMP TABLE reaction_setting AS SELECT ?::DOUBLE AS rise,"
        " ?::DATE AS first_day, ?::DATE AS last_day, ?::BOOLEAN AS skip_suspect",
        [rise, first_day, last_day, skip_suspect],
    )
    load.run_sql(con, "45_reaction.sql")
    con.execute("DROP TABLE reaction_setting")


def build(con: duckdb.DuckDBPyConnection) -> None:
    """Build every dashboard table from the finished Stage 1 tables."""
    load.run_sql(con, "40_price_marts.sql")
    load.run_sql(con, "50_season_marts.sql")
    # Try every setting, and finish with the main one, whose tables the dashboard shows.
    for number, (name, changes) in enumerate(reversed(SETTINGS.items())):
        reaction(con, **changes)
        for table, source in (
            ("mart_lag_check", "mart_best_lag"),
            ("mart_reaction_check", "mart_reaction"),
        ):
            query = f"SELECT ?::VARCHAR AS setting, * FROM {source}"
            start = f"CREATE OR REPLACE TABLE {table} AS" if number == 0 else f"INSERT INTO {table}"
            con.execute(f"{start} {query}", [name])


def tables(con: duckdb.DuckDBPyConnection) -> list[str]:
    rows = con.sql("SELECT table_name FROM duckdb_tables() WHERE table_name LIKE 'mart_%'")
    return sorted(name for (name,) in rows.fetchall())


def run_checks(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Bad rows per check. Repeated keys are refused by each table's primary key."""

    def count(sql: str) -> int:
        return con.sql(sql).fetchall()[0][0]

    return {
        "empty_tables": sum(count(f"SELECT count(*) FROM {name}") == 0 for name in tables(con)),
        "share_not_positive": count(
            "SELECT count(*) FROM mart_city_month WHERE COALESCE(mandi_share <= 0, true)"
        )
        + count(
            "SELECT count(*) FROM mart_state_month"
            " WHERE COALESCE(wholesale_share <= 0, true) OR wholesale_share_clean <= 0"
        ),
        "score_out_of_range": count(
            "SELECT count(*) FROM mart_lag WHERE COALESCE(abs(match_score) > 1, true)"
        ),
        "months_missing": count(
            "SELECT count(*) FROM (SELECT 1 FROM mart_season GROUP BY commodity_key"
            " HAVING count(*) <> 12)"
        ),
        "offsets_missing": count(
            "SELECT count(*) FROM (SELECT 1 FROM mart_reaction GROUP BY commodity_key, direction"
            " HAVING count(*) <> 9)"
        ),
    }


def export(con: duckdb.DuckDBPyConnection, out_dir: Path) -> None:
    """Save the dashboard tables as Parquet files, or raise and write nothing."""
    failed = {name: bad for name, bad in run_checks(con).items() if bad}
    if failed:
        details = ", ".join(f"{name}: {bad}" for name, bad in failed.items())
        raise ValueError(f"Checks failed, so nothing was exported. {details}")
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in tables(con) + DIMENSIONS:
        path = (out_dir / f"{name}.parquet").as_posix().replace("'", "''")
        con.execute(f"COPY (FROM {name} ORDER BY ALL) TO '{path}' (FORMAT parquet)")


def run(db_path: Path, out_dir: Path, results: Path) -> None:
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} is missing. Run mandiwatch.build first")
    with duckdb.connect(str(db_path)) as con:
        build(con)
        export(con, out_dir)
        report.write_stage2(con, results)


def main() -> None:
    run(DB_PATH, EXPORT_DIR, ROOT / "RESULTS.md")
    print(f"All checks passed. Saved the tables in {EXPORT_DIR} and updated RESULTS.md")


if __name__ == "__main__":
    main()
