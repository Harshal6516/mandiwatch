"""Rebuild everything from the downloaded files with one command.

Run: uv run python -m mandiwatch.build

The new database, with the dashboard's and the forecast's tables, is built beside the old one and
replaces it only if every check passes. Then the dashboard's files are saved in dashboard/data and
the measured numbers are written to RESULTS.md. No model is trained here.
"""

import os
from pathlib import Path

import duckdb

from mandiwatch import checks, load, marts, report
from mandiwatch.config import DB_PATH, RAW_DIR, ROOT, SEEDS_DIR

SQL_FILES = ["10_staging.sql", "20_clean.sql", "25_day_check.sql", "30_star.sql"]
EXPORT_DIR = ROOT / "dashboard" / "data"


def build(raw_dir: Path, db_path: Path, seeds_dir: Path = SEEDS_DIR) -> None:
    """Build the database at `db_path`, or raise and leave the old one as it was."""
    load.check_downloads(raw_dir)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = db_path.with_name(db_path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    try:
        with duckdb.connect(str(temporary)) as con:
            load.load_raw(con, raw_dir, seeds_dir)
            unmatched = checks.unmatched_names(con)
            if unmatched:
                raise ValueError(
                    "Some names match nothing, so prices would be lost. The database was not"
                    f" replaced. Correct the lists in seeds: {'; '.join(unmatched)}"
                )
            for filename in SQL_FILES:
                load.run_sql(con, filename)
            _stop_if_bad(checks.run_checks(con))
            marts.build(con)
            _stop_if_bad(marts.run_checks(con), "dashboard ")
            load.run_sql(con, "60_forecast.sql")
            _stop_if_bad(checks.run_forecast_checks(con), "forecast ")
        os.replace(temporary, db_path)
    finally:
        temporary.unlink(missing_ok=True)


def _stop_if_bad(found: dict[str, int], part: str = "") -> None:
    failed = ", ".join(f"{part}{name}: {bad}" for name, bad in found.items() if bad)
    if failed:
        raise ValueError(f"Checks failed, so the database was not replaced. {failed}")


def publish(db_path: Path, out_dir: Path, results: Path) -> None:
    """Save the dashboard's files and write the measured numbers from a finished database."""
    with duckdb.connect(str(db_path), read_only=True) as con:
        marts.export(con, out_dir)
        report.write_results(con, results)
        report.write_stage2(con, results)


def main() -> None:
    build(RAW_DIR, DB_PATH)
    print(f"All checks passed. Built {DB_PATH}", flush=True)
    publish(DB_PATH, EXPORT_DIR, ROOT / "RESULTS.md")
    print(f"Saved the dashboard's files in {EXPORT_DIR} and updated RESULTS.md")


if __name__ == "__main__":
    main()
