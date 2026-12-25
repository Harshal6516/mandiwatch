import json
from datetime import date

import httpx
import pytest

from mandiwatch.ceda import CedaClient
from mandiwatch.fetch import Fetcher


def make(tmp_path, data):
    payload = {"output": {"type": "success", "message": "Data exists", "data": data}}
    return make_raw(tmp_path, payload)


def make_raw(tmp_path, payload):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=payload)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return CedaClient(Fetcher(client, tmp_path, min_interval_s=0), "secret-key"), requests


ROW = {"date": "2020-01-01", "market_id": 7, "modal_price": 1500}


def test_prices_sends_documented_body(tmp_path):
    ceda, requests = make(tmp_path, [ROW])
    rows = ceda.prices(
        23, 27, date(2015, 1, 1), date(2020, 1, 1), district_ids=[516], market_ids=[7, 9]
    )
    assert rows == [ROW]
    assert requests[0].method == "POST"
    assert str(requests[0].url) == "https://api.ceda.ashoka.edu.in/v1/agmarknet/prices"
    assert requests[0].headers["Authorization"] == "Bearer secret-key"
    assert json.loads(requests[0].content) == {
        "commodity_id": 23,
        "state_id": 27,
        "district_id": [516],
        "market_id": [7, 9],
        "from_date": "2015-01-01",
        "to_date": "2020-01-01",
    }


def test_quantities_leaves_out_ids_not_given(tmp_path):
    ceda, requests = make(tmp_path, [])
    ceda.quantities(23, 27, date(2015, 1, 1), date(2020, 1, 1))
    assert str(requests[0].url).endswith("/agmarknet/quantities")
    assert json.loads(requests[0].content) == {
        "commodity_id": 23,
        "state_id": 27,
        "from_date": "2015-01-01",
        "to_date": "2020-01-01",
    }


def test_markets_sends_single_district(tmp_path):
    ceda, requests = make(tmp_path, [{"market_id": 7}])
    assert ceda.markets(23, 27, 516, "price") == [{"market_id": 7}]
    assert json.loads(requests[0].content) == {
        "commodity_id": 23,
        "state_id": 27,
        "district_id": 516,
        "indicator": "price",
    }


def test_different_requests_do_not_share_a_file(tmp_path):
    ceda, requests = make(tmp_path, [])
    for market in (7, 9):
        ceda.prices(23, 27, date(2015, 1, 1), date(2020, 1, 1), market_ids=[market])
    ceda.prices(23, 27, date(2015, 1, 1), date(2020, 1, 1), market_ids=[7])
    assert len(requests) == 2


def test_lists_are_unwrapped(tmp_path):
    ceda, _ = make(tmp_path, [{"commodity_id": 23, "commodity_name": "Onion"}])
    assert ceda.commodities() == [{"commodity_id": 23, "commodity_name": "Onion"}]


def test_empty_data_returns_empty_list(tmp_path):
    ceda, _ = make(tmp_path, [])
    assert ceda.prices(23, 27, date(2015, 1, 1), date(2020, 1, 1)) == []


def test_unexpected_shape_raises(tmp_path):
    ceda, _ = make_raw(tmp_path, {"message": "something else"})
    with pytest.raises(ValueError, match="data"):
        ceda.prices(23, 27, date(2015, 1, 1), date(2020, 1, 1))


def test_missing_key_message(tmp_path):
    with pytest.raises(ValueError, match="CEDA_API_KEY"):
        CedaClient(Fetcher(httpx.Client(), tmp_path), "")
