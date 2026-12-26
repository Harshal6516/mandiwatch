"""Download the Kaggle copy of the data.gov.in mandi prices, one Parquet file per year.

Run: uv run python -m mandiwatch.kaggle

One version of the dataset is asked for by number, so a rebuild always gets the same files.
No Kaggle account is needed.
"""

from collections.abc import Iterable
from pathlib import Path

import httpx

from mandiwatch.config import RAW_DIR, START_DATE
from mandiwatch.fetch import Fetcher

# The slash inside the file name must stay coded as %2F, or Kaggle answers 404.
URL = (
    "https://www.kaggle.com/api/v1/datasets/download/khandelwalmanas/"
    "daily-commodity-prices-india/parquet%2F{year}.parquet"
)
VERSION = 134
LAST_YEAR = 2026


def download(fetcher: Fetcher, years: Iterable[int]) -> list[Path]:
    """Download each year's file if needed and return the paths."""
    params = {"datasetVersionNumber": VERSION}
    return [
        fetcher.get_parquet("kaggle", str(year), URL.format(year=year), params=params)
        for year in years
    ]


def main() -> None:
    with httpx.Client(timeout=300) as client:
        fetcher = Fetcher(client, RAW_DIR)
        for year in range(START_DATE.year, LAST_YEAR + 1):
            print(*download(fetcher, [year]), flush=True)


if __name__ == "__main__":
    main()
