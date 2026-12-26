"""Choose the main mandis and download their daily prices from data.gov.in.

Run: uv run python -m mandiwatch.mandi [--commodity onion]
     uv run python -m mandiwatch.mandi --cities

The source has no arrivals, so "main" means "reports prices most regularly": the mandis seen
on the most of 36 sample dates between 2015 and 2023. Markets were renamed in 2025 and 2026,
so every spelling seen in the samples is downloaded.

`--cities` adds the mandi that serves each city in seeds/city_district.csv, so that shop prices
are compared with a mandi nearby, and writes the matches to seeds/city_mandi.csv.
"""

import argparse
import csv
import os
from collections import defaultdict
from dataclasses import asdict, dataclass, fields
from datetime import date
from typing import Protocol

import httpx
from dotenv import load_dotenv

from mandiwatch.config import MANDI_STATES, RAW_DIR, ROOT, SEEDS_DIR, read_commodities
from mandiwatch.fetch import Fetcher
from mandiwatch.govdata import GovDataClient, Page

PAGE_SIZE = 5_000  # 10,000 rows made the server drop the connection
MARKETS_PER_STATE = 5
LAST_CHOICE_YEAR = 2023  # when the shop price data ends
MIN_SAMPLED_DAYS = 12  # a third of the 36 sample dates up to 2023
# Important markets that the regularity rule leaves out: (state, commodity, base name).
EXTRA_MANDIS = [("Maharashtra", "Onion", "Lasalgaon")]


@dataclass(frozen=True)
class CityMandi:
    city: str
    commodity: str
    state: str
    mandi: str
    match: str  # "city": the city's own mandi; "district": the most regular one nearby
    days: int  # sample dates with a price, out of 36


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


def match_cities(records: list[dict], cities: list[dict]) -> list[CityMandi]:
    """The mandi serving each city, per commodity. Cities with no regular mandi are left out."""
    days_seen: dict[tuple, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    commodities = set()
    for record in records:
        if int(record["Arrival_Date"][-4:]) <= LAST_CHOICE_YEAR:
            place = (record["State"], record["District"], record["Commodity"])
            days_seen[place][base_name(record["Market"])].add(record["Arrival_Date"])
            commodities.add(record["Commodity"])
    matches = []
    for city in cities:
        for commodity in sorted(commodities):
            seen = days_seen.get((city["gov_state"], city["gov_district"], commodity), {})
            regular = {name: len(days) for name, days in seen.items()}
            regular = {name: n for name, n in regular.items() if n >= MIN_SAMPLED_DAYS}
            own = {name: n for name, n in regular.items() if city["prefer"] in name}
            is_own = bool(city["prefer"] and own)
            options = own if is_own else regular
            if options:
                name = min(options, key=lambda name: (-options[name], name))
                kind = "city" if is_own else "district"
                matches.append(
                    CityMandi(city["city"], commodity, city["gov_state"], name, kind, options[name])
                )
    return matches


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


def sample(client: Client, commodity: str, today: date) -> list[dict]:
    """All-India rows for one commodity on every sample date."""
    rows: list[dict] = []
    for day in sample_dates(today):
        filters = {"Commodity": commodity, "Arrival_Date": day.strftime("%d/%m/%Y")}
        rows += all_rows(client, filters)
    return rows


def download_market(
    client: Client, samples: list[dict], state: str, commodity: str, name: str
) -> int:
    """Download one mandi under every spelling seen in the samples and return its row count."""
    spellings = {
        record["Market"]
        for record in samples
        if (record["State"], record["Commodity"]) == (state, commodity)
        and base_name(record["Market"]) == name
    }
    total = 0
    for spelling in sorted(spellings):
        filters = {"State": state, "Commodity": commodity, "Market": spelling}
        rows = len(all_rows(client, filters))
        if rows == 0:
            raise ValueError(f"{filters}: 0 rows, but the samples have some")
        total += rows
    return total


def download(
    client: Client, commodities: list[str], states: list[str], today: date
) -> dict[tuple[str, str, str], int]:
    """Download the main mandis and return rows per (state, commodity, base name)."""
    counts: dict[tuple[str, str, str], int] = {}
    for commodity in commodities:
        samples = [r for r in sample(client, commodity, today) if r["State"] in states]
        for (state, _), names in sorted(choose(samples).items()):
            done = {n: download_market(client, samples, state, commodity, n) for n in names}
            counts |= {(state, commodity, name): rows for name, rows in done.items()}
            print(f"{commodity} | {state} | {done}", flush=True)
    return counts


def download_cities(
    client: Client, commodities: list[str], cities: list[dict], today: date
) -> list[CityMandi]:
    """Download each city's mandi, plus the extra mandis, and return the matches."""
    matches: list[CityMandi] = []
    for commodity in commodities:
        samples = sample(client, commodity, today)
        found = match_cities(samples, cities)
        matches += found
        wanted = {(m.state, m.mandi) for m in found}
        wanted |= {(state, name) for state, item, name in EXTRA_MANDIS if item == commodity}
        rows = sum(download_market(client, samples, s, commodity, n) for s, n in sorted(wanted))
        print(f"{commodity} | {len(found)} cities matched | {rows} rows", flush=True)
    return matches


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commodity", help="one commodity from seeds/commodity.csv, e.g. onion")
    parser.add_argument("--cities", action="store_true", help="download each city's own mandi")
    args = parser.parse_args()
    chosen = [r for r in read_commodities() if args.commodity in (None, r["commodity"])]
    if not chosen:
        parser.error(f"unknown commodity: {args.commodity}")
    if args.cities and args.commodity:
        parser.error("--cities always covers every comparable commodity; drop --commodity")
    load_dotenv(ROOT / ".env")
    with httpx.Client(timeout=180) as http:
        client = GovDataClient(Fetcher(http, RAW_DIR), os.environ.get("DATA_GOV_API_KEY", ""))
        if args.cities:
            # Whole pulses are not comparable with the dal that shops sell.
            names = [r["gov_name"] for r in chosen if r["mandi_like_for_like"] == "true"]
            with (SEEDS_DIR / "city_district.csv").open(encoding="utf-8", newline="") as file:
                cities = list(csv.DictReader(file))
            matches = download_cities(client, names, cities, date.today())
            with (SEEDS_DIR / "city_mandi.csv").open("w", encoding="utf-8", newline="") as file:
                columns = [field.name for field in fields(CityMandi)]
                writer = csv.DictWriter(file, columns, lineterminator="\n")
                writer.writeheader()
                writer.writerows(asdict(match) for match in matches)
            print(f"{len(matches)} city and commodity matches")
        else:
            names = [r["gov_name"] for r in chosen]
            counts = download(client, names, MANDI_STATES, date.today())
            print(f"{sum(counts.values())} rows from {len(counts)} mandi and commodity pairs")


if __name__ == "__main__":
    main()
