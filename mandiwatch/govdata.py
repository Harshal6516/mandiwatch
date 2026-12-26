"""Client for data.gov.in's "Variety-wise Daily Market Prices Data of Commodity".

https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity
"""

import hashlib
import json
from dataclasses import dataclass

from mandiwatch.fetch import Fetcher

URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
# Has rows, so 0 rows here means the service is failing (seen on 2026-12-26).
KNOWN_FILTERS = {"Commodity": "Onion", "Arrival_Date": "15/02/2015"}


@dataclass(frozen=True)
class Page:
    total: int
    records: list[dict]


class GovDataClient:
    def __init__(self, fetcher: Fetcher, api_key: str):
        if not api_key:
            raise ValueError("DATA_GOV_API_KEY is empty. Add your key to the .env file.")
        self.fetcher = fetcher
        self._secret = {"api-key": api_key}

    def page(self, filters: dict[str, str], limit: int, offset: int = 0) -> Page:
        """One page of rows matching every filter, and how many rows match in total."""
        params = _params(filters, limit, offset)
        digest = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]
        answer = self.fetcher.get_json(
            "govdata",
            f"page_{digest}",
            "GET",
            URL,
            params=params,
            secret_params=self._secret,
            check=self._check_answer,
        )
        return Page(total=int(answer["total"]), records=answer["records"])

    def _check_answer(self, answer: dict) -> None:
        _check(answer)
        if int(answer["total"]) == 0 and not self.is_healthy():
            raise ValueError("data.gov.in answers 0 rows to a query that has rows: an outage")

    def is_healthy(self) -> bool:
        """Whether a query known to have rows returns some right now."""
        answer = self.fetcher.get_json(
            "govdata",
            "known",
            "GET",
            URL,
            params=_params(KNOWN_FILTERS, 1, 0),
            secret_params=self._secret,
            check=_check,
            save=False,
        )
        return int(answer["total"]) > 0


def _params(filters: dict[str, str], limit: int, offset: int) -> dict:
    params = {"format": "json", "limit": limit, "offset": offset}
    return params | {f"filters[{field}]": value for field, value in filters.items()}


def _check(answer: dict) -> None:
    if "total" not in answer or not isinstance(answer.get("records"), list):
        raise ValueError(f"data.gov.in refused the request: {answer.get('message', answer)}")
