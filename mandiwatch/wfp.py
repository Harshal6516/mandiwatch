"""Download monthly city retail prices, published by the World Food Programme on HDX.

Run: uv run python -m mandiwatch.wfp
"""

from pathlib import Path
from statistics import median

import httpx

from mandiwatch.config import RAW_DIR
from mandiwatch.fetch import Fetcher

URL = (
    "https://data.humdata.org/dataset/dc663585-4b6f-46ae-a6d6-b2f3e4ea32b5"
    "/resource/3b1ff071-6b01-4998-aa62-2f3efb5d4888/download/wfp_food_prices_ind.csv"
)
COLUMNS = (
    "date admin1 market market_id latitude longitude commodity unit pricetype currency price"
).split()


def download(fetcher: Fetcher) -> Path:
    return fetcher.get_csv("wfp", "food_prices_ind", URL, required_columns=COLUMNS)


def closer_match(city: dict[str, float], candidates: dict[str, dict[str, float]]) -> str:
    """The candidate whose prices are typically nearest to the city's, month by month."""

    def typical_difference(name: str) -> float:
        prices = candidates[name]
        shared = city.keys() & prices.keys()
        if not shared:
            raise ValueError(f"No months shared with '{name}'")
        return median(abs(city[month] - prices[month]) / prices[month] for month in shared)

    return min(candidates, key=typical_difference)


def main() -> None:
    with httpx.Client(timeout=300) as client:
        print(download(Fetcher(client, RAW_DIR)))


if __name__ == "__main__":
    main()
