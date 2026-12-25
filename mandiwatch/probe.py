"""Check what CEDA really returns, using onion in Nashik, before building on it.

Run: uv run python -m mandiwatch.probe
"""

import os
import statistics
from collections import Counter, defaultdict
from datetime import date

import httpx
from dotenv import load_dotenv

from mandiwatch.ceda import CedaClient
from mandiwatch.config import RAW_DIR, ROOT, START_DATE
from mandiwatch.fetch import Fetcher


def summarise(rows: list[dict]) -> dict:
    """Coverage, spacing, duplicates and price range of a list of price rows."""
    days_by_market = defaultdict(set)
    for row in rows:
        days_by_market[row["market_id"]].add(date.fromisoformat(row["date"][:10]))
    gaps = Counter()
    for days in days_by_market.values():
        ordered = sorted(days)
        gaps.update((b - a).days for a, b in zip(ordered, ordered[1:], strict=False))
    modal = [row["modal_price"] for row in rows if row["modal_price"] is not None]
    return {
        "rows": len(rows),
        "rows_per_year": dict(sorted(Counter(row["date"][:4] for row in rows).items())),
        "most_common_gap_days": gaps.most_common(1)[0][0] if gaps else None,
        "duplicates": len(rows) - sum(len(days) for days in days_by_market.values()),
        "modal_min_median_max": (min(modal), statistics.median(modal), max(modal))
        if modal
        else None,
    }


def main() -> None:
    load_dotenv(ROOT / ".env")
    today = date.today()
    with httpx.Client(timeout=120) as client:
        fetcher = Fetcher(client, RAW_DIR)
        ceda = CedaClient(fetcher, os.environ.get("CEDA_API_KEY", "").strip())

        names = {c["commodity_id"]: c["commodity_name"] for c in ceda.commodities()}
        places = ceda.geographies()
        print(f"{len(names)} commodities, {len(places)} districts")
        print("States:", sorted({(p["census_state_id"], p["census_state_name"]) for p in places}))

        onion = next(key for key, name in names.items() if name == "Onion")
        nashik = next(p for p in places if p["census_district_name"].lower().startswith("nashik"))
        print("Using", onion, nashik)
        where = (onion, nashik["census_state_id"])
        district = nashik["census_district_id"]
        markets = ceda.markets(*where, district, "price")
        print(f"{len(markets)} markets:", markets)
        ids = [m["market_id"] for m in markets]
        place = {"district_ids": [district], "market_ids": ids}

        arrivals = ceda.quantities(*where, START_DATE, today, **place)
        totals = Counter()
        for row in arrivals:
            totals[row["market_id"]] += row["quantity"] or 0
        print("Arrival rows:", len(arrivals), "largest markets:", totals.most_common(5))

        prices = ceda.prices(*where, START_DATE, today, **place)
        print("All markets:", summarise(prices))
        if totals:
            largest = totals.most_common(1)[0][0]
            print("Largest:", summarise([r for r in prices if r["market_id"] == largest]))
        print("Sample row:", prices[:1])

        by_year = 0
        for year in range(START_DATE.year, today.year + 1):
            end = min(date(year, 12, 31), today)
            by_year += len(ceda.prices(*where, date(year, 1, 1), end, **place))
        print(f"One long request: {len(prices)} rows. Year by year: {by_year} rows.")
        limits = {k: v for k, v in fetcher.last_headers.items() if "rate" in k or "retry" in k}
        print("Rate-limit headers:", limits)


if __name__ == "__main__":
    main()
