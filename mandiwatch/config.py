"""Paths and scope shared by every step."""

import csv
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "mandiwatch.duckdb"
SEEDS_DIR = ROOT / "seeds"
SQL_DIR = ROOT / "sql"

START_DATE = date(2015, 1, 1)
MANDI_STATES = [
    "NCT of Delhi",
    "Gujarat",
    "Karnataka",
    "Madhya Pradesh",
    "Maharashtra",
    "Punjab",
    "Rajasthan",
    "Tamil Nadu",
    "Telangana",
    "Uttar Pradesh",
    "West Bengal",
]


def read_commodities() -> list[dict]:
    """The commodity seed, with `commodity_key` as a number."""
    with (SEEDS_DIR / "commodity.csv").open(encoding="utf-8", newline="") as file:
        return [row | {"commodity_key": int(row["commodity_key"])} for row in csv.DictReader(file)]
