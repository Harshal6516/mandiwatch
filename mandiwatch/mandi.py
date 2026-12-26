"""Choose the main mandis and download their daily prices from data.gov.in.

Run: uv run python -m mandiwatch.mandi [--commodity onion]

The source has no arrivals, so "main" means "reports prices most regularly": the mandis seen
on the most of 36 sample dates between 2015 and 2023. Markets were renamed in 2025 and 2026,
so every spelling seen in the samples is downloaded.
"""

import argparse
import os
from collections import defaultdict
from datetime import date
from typing import Protocol

import httpx
from dotenv import load_dotenv

from mandiwatch.config import MANDI_STATES, RAW_DIR, ROOT, read_commodities
from mandiwatch.fetch import Fetcher
from mandiwatch.govdata import GovDataClient, Page

PAGE_SIZE = 5_000  # 10,000 rows made the server drop the connection
MARKETS_PER_STATE = 5
LAST_CHOICE_YEAR = 2023  # when the shop price data ends


class Client(Protocol):
    def page(self, filters: dict[str, str], limit: int, offset: int = 0) -> Page: ...


def base_name(market: str) -> str:
    """The market's name without "APMC" or stray spaces."""
    return " ".join(word for word in market.split() if word != "APMC")


def sample_dates(today: date) -> list[date]:
    """The 15th of February, May, August and November, from 2015 up to today."""
    days = (
        date(year, month, 15) for year in range(2015, today.year + 1) for month in (2, 5, 8, 11)
    )
    return [day for day in days if day <= today]


def choose(records: list[dict], n: int = MARKETS_PER_STATE) -> dict[tuple[str, str], list[str]]:
    """The `n` most regular base names for each (state, commodity)."""
    days_seen: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for record in records:
        if int(record["Arrival_Date"][-4:]) <= LAST_CHOICE_YEAR:
            place = (record["State"], record["Commodity"])
            days_seen[place][base_name(record["Market"])].add(record["Arrival_Date"])
    return {
        place: sorted(markets, key=lambda name: (-len(markets[name]), name))[:n]
        for place, markets in days_seen.items()
    }


def all_rows(client: Client, filters: dict[str, str]) -> list[dict]:
    """Every row matching the filters, page by page."""
    rows: list[dict] = []
    offset = 0
    while True:
        page = client.page(filters, PAGE_SIZE, offset)
        rows += page.records
        offset += PAGE_SIZE
        if offset >= page.total:
            break
    if len(rows) != page.total:
        raise ValueError(f"{filters}: got {len(rows)} of {page.total} rows")
    return rows


def download(
    client: Client, commodities: list[str], states: list[str], today: date
) -> dict[tuple[str, str, str], int]:
    """Download the main mandis and return rows per (state, commodity, base name)."""
    counts: dict[tuple[str, str, str], int] = defaultdict(int)
    for commodity in commodities:
        samples: list[dict] = []
        for day in sample_dates(today):
            samples += all_rows(
                client, {"Commodity": commodity, "Arrival_Date": day.strftime("%d/%m/%Y")}
            )
        samples = [record for record in samples if record["State"] in states]
        for (state, _), names in sorted(choose(samples).items()):
            spellings = {r["Market"] for r in samples if r["State"] == state}
            for spelling in sorted(spellings):
                name = base_name(spelling)
                if name in names:
                    filters = {"State": state, "Commodity": commodity, "Market": spelling}
                    counts[state, commodity, name] += len(all_rows(client, filters))
            done = {name: counts[state, commodity, name] for name in names}
            print(f"{commodity} | {state} | {done}", flush=True)
    return dict(counts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commodity", help="one commodity from seeds/commodity.csv, e.g. onion")
    only = parser.parse_args().commodity
    names = [r["gov_name"] for r in read_commodities() if only in (None, r["commodity"])]
    if not names:
        parser.error(f"unknown commodity: {only}")
    load_dotenv(ROOT / ".env")
    with httpx.Client(timeout=180) as http:
        client = GovDataClient(Fetcher(http, RAW_DIR), os.environ.get("DATA_GOV_API_KEY", ""))
        counts = download(client, names, MANDI_STATES, date.today())
    print(f"{sum(counts.values())} rows from {len(counts)} mandi and commodity pairs")


if __name__ == "__main__":
    main()
