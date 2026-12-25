"""Paths and scope shared by every step."""

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "mandiwatch.duckdb"
SEEDS_DIR = ROOT / "seeds"

START_DATE = date(2015, 1, 1)
MANDI_STATES = [
    "Delhi",
    "Gujarat",
    "Karnataka",
    "Madhya Pradesh",
    "Maharashtra",
    "Punjab",
    "Rajasthan",
    "Telangana",
    "Uttar Pradesh",
    "West Bengal",
]
