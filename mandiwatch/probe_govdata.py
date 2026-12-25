"""Check what data.gov.in really returns before building on it.

Run: uv run python -m mandiwatch.probe_govdata
"""

import os
import time
from collections import Counter

import httpx
from dotenv import load_dotenv

from mandiwatch.config import RAW_DIR, ROOT
from mandiwatch.fetch import Fetcher
from mandiwatch.govdata import GovDataClient, Page

NASHIK_ONION = {"State": "Maharashtra", "District": "Nashik", "Commodity": "Onion"}


def main() -> None:
    load_dotenv(ROOT / ".env")
    with httpx.Client(timeout=120) as client:
        fetcher = Fetcher(client, RAW_DIR)
        gov = GovDataClient(fetcher, os.environ.get("DATA_GOV_API_KEY", "").strip())

        def show(label: str, filters: dict[str, str], limit: int = 10) -> Page | None:
            started = time.monotonic()
            try:
                page = gov.page(filters, limit)
            except (httpx.HTTPError, ValueError) as error:
                print(f"{label}: FAILED {type(error).__name__}: {error}", flush=True)
                return None
            seconds = time.monotonic() - started
            print(
                f"{label}: total {page.total}, got {len(page.records)}, {seconds:.1f}s", flush=True
            )
            return page

        everything = show("No filter", {})
        if everything is None:
            return
        print("First row:", everything.records[:1])
        limits = {k: v for k, v in fetcher.last_headers.items() if "limit" in k or "retry" in k}
        print("Rate-limit headers:", limits)

        for size in (1000, 10000):
            page = show(f"Nashik onion, page of {size}", NASHIK_ONION, size)
        if page:
            print("Rows per year:", Counter(r["Arrival_Date"][-4:] for r in page.records))
            keys = [
                (r["Market"], r["Variety"], r["Grade"], r["Arrival_Date"]) for r in page.records
            ]
            print("Repeated market/variety/grade/date:", len(keys) - len(set(keys)))
            print("Markets:", Counter(r["Market"] for r in page.records).most_common(8))
        for year in range(2015, 2027):
            show(f"Onion on 15/01/{year}", {"Commodity": "Onion", "Arrival_Date": f"15/01/{year}"})
        for name in ("Tomato", "Potato", "Rice", "Wheat"):
            show(name, {"Commodity": name})


if __name__ == "__main__":
    main()
