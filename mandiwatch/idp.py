"""Download state-level daily retail and wholesale prices from the India Data Portal.

Run: uv run python -m mandiwatch.idp
"""

import json

import httpx

from mandiwatch.config import RAW_DIR, read_commodities
from mandiwatch.fetch import Fetcher

URL = "https://ckandev.indiadataportal.com/api/3/action/datastore_search"
RESOURCES = {
    "retail": "45f8c494-03d2-46b5-aa1a-a5e3656c3da6",
    "wholesale": "e6b8a69f-2701-4017-b24a-d16614c62000",
}
PAGE_SIZE = 32_000  # the most the server returns at once


def download(fetcher: Fetcher, commodities: dict[int, str]) -> dict[str, int]:
    """Save every row for the given commodities and return the row count per price kind."""
    return {
        kind: sum(
            _download_one(fetcher, kind, resource, key, name) for key, name in commodities.items()
        )
        for kind, resource in RESOURCES.items()
    }


def _download_one(fetcher: Fetcher, kind: str, resource: str, key: int, name: str) -> int:
    rows = 0
    offset = 0
    while True:
        params = {
            "resource_id": resource,
            "filters": json.dumps({"commodity": name}),
            "sort": "_id",
            "limit": PAGE_SIZE,
            "offset": offset,
        }
        answer = fetcher.get_json(
            "idp", f"{kind}_{key}_{offset}", "GET", URL, params=params, check=_check
        )
        rows += len(answer["result"]["records"])
        total = answer["result"]["total"]
        offset += PAGE_SIZE
        if offset >= total:
            break
    if total == 0:
        raise ValueError(f"No {kind} rows for '{name}'. Check the name in seeds/commodity.csv.")
    if rows != total:
        raise ValueError(f"{kind} '{name}': got {rows} of {total} rows")
    return rows


def _check(answer: dict) -> None:
    if not answer.get("success"):
        raise ValueError(f"India Data Portal refused the request: {str(answer)[:200]}")


def main() -> None:
    names = {row["commodity_key"]: row["idp_name"] for row in read_commodities()}
    with httpx.Client(timeout=120) as client:
        print(download(Fetcher(client, RAW_DIR), names))


if __name__ == "__main__":
    main()
