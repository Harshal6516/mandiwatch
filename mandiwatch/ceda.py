"""Client for CEDA's Agmarknet API: mandi prices and arrivals.

Docs: https://api.ceda.ashoka.edu.in/documentation/
"""

import hashlib
import json
from datetime import date

from mandiwatch.fetch import Fetcher

BASE_URL = "https://api.ceda.ashoka.edu.in/v1/agmarknet"


class CedaClient:
    def __init__(self, fetcher: Fetcher, api_key: str):
        if not api_key:
            raise ValueError("CEDA_API_KEY is empty. Add your key to the .env file.")
        self.fetcher = fetcher
        self._headers = {"Authorization": f"Bearer {api_key}"}

    def commodities(self) -> list[dict]:
        return self._call("GET", "commodities", None)

    def geographies(self) -> list[dict]:
        return self._call("GET", "geographies", None)

    def markets(
        self, commodity_id: int, state_id: int, district_id: int, indicator: str
    ) -> list[dict]:
        body = {
            "commodity_id": commodity_id,
            "state_id": state_id,
            "district_id": district_id,
            "indicator": indicator,
        }
        return self._call("POST", "markets", body)

    def prices(
        self,
        commodity_id: int,
        state_id: int,
        start: date,
        end: date,
        district_ids: list[int] | None = None,
        market_ids: list[int] | None = None,
    ) -> list[dict]:
        body = _series_body(commodity_id, state_id, start, end, district_ids, market_ids)
        return self._call("POST", "prices", body)

    def quantities(
        self,
        commodity_id: int,
        state_id: int,
        start: date,
        end: date,
        district_ids: list[int] | None = None,
        market_ids: list[int] | None = None,
    ) -> list[dict]:
        body = _series_body(commodity_id, state_id, start, end, district_ids, market_ids)
        return self._call("POST", "quantities", body)

    def _call(self, method: str, endpoint: str, body: dict | None) -> list[dict]:
        name = endpoint
        if body is not None:
            digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
            name = f"{endpoint}_{body['commodity_id']}_{body['state_id']}_{digest}"
        url = f"{BASE_URL}/{endpoint}"
        response = self.fetcher.get_json(
            "ceda", name, method, url, body=body, headers=self._headers
        )
        # The documentation shows other shapes, but every answer is {"output": {"data": [...]}}.
        output = response.get("output")
        rows = output.get("data") if isinstance(output, dict) else None
        if not isinstance(rows, list):
            raise ValueError(f"{url} returned no 'output.data' list: {str(response)[:200]}")
        return rows


def _series_body(
    commodity_id: int,
    state_id: int,
    start: date,
    end: date,
    district_ids: list[int] | None,
    market_ids: list[int] | None,
) -> dict:
    body: dict = {"commodity_id": commodity_id, "state_id": state_id}
    if district_ids is not None:
        body["district_id"] = district_ids
    if market_ids is not None:
        body["market_id"] = market_ids
    return body | {"from_date": start.isoformat(), "to_date": end.isoformat()}
