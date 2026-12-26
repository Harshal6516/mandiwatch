"""Rebuild the whole database from the downloaded files.

Run: uv run python -m mandiwatch.build

The new database is built beside the old one and replaces it only if every check passes. The
measured numbers are then written to RESULTS.md.
"""

import os
from pathlib import Path

import duckdb

from mandiwatch import checks, load, report
from mandiwatch.config import DB_PATH, RAW_DIR, ROOT, SEEDS_DIR

SQL_FILES = ["10_staging.sql", "20_clean.sql", "25_day_check.sql", "30_star.sql"]


def build(raw_dir: Path, db_path: Path) -> None:
    """Build the database at `db_path`, or raise and leave the old one as it was."""
    load.check_downloads(raw_dir)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = db_path.with_name(db_path.name + ".tmp")
    temporary.unlink(missing_ok=True)
    try:
        with duckdb.connect(str(temporary)) as con:
            load.load_raw(con, raw_dir, SEEDS_DIR)
            for filename in SQL_FILES:
                load.run_sql(con, filename)
            failed = {name: bad for name, bad in checks.run_checks(con).items() if bad}
            if failed:
                details = ", ".join(f"{name}: {bad}" for name, bad in failed.items())
                raise ValueError(f"Checks failed, so the database was not replaced. {details}")
        os.replace(temporary, db_path)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    build(RAW_DIR, DB_PATH)
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        report.write_results(con, ROOT / "RESULTS.md")
    print(f"All checks passed. Built {DB_PATH} and updated RESULTS.md")


if __name__ == "__main__":
    main()
