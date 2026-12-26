import json

import httpx
import pytest

from mandiwatch import idp
from mandiwatch.fetch import Fetcher


def make(tmp_path, total, served=None, success=True):
    """A fake portal holding `served` rows while claiming `total`."""
    served = total if served is None else served
    requests = []

    def handler(request):
        params = dict(request.url.params)
        requests.append(params)
        offset, limit = int(params["offset"]), int(params["limit"])
        ids = range(offset, min(offset + limit, served))
        result = {"total": total, "records": [{"_id": i} for i in ids]}
        return httpx.Response(200, json={"success": success, "result": result})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return Fetcher(client, tmp_path, min_interval_s=0), requests


def test_pages_until_total(tmp_path):
    fetcher, requests = make(tmp_path, 70_000)
    assert idp.download(fetcher, {2: "Onion"}) == {"retail": 70_000, "wholesale": 70_000}
    retail = [r for r in requests if r["resource_id"] == idp.RESOURCES["retail"]]
    assert [r["offset"] for r in retail] == ["0", "32000", "64000"]
    assert json.loads(retail[0]["filters"]) == {"commodity": "Onion"}
    assert retail[0]["sort"] == "_id"
    assert (tmp_path / "idp" / "wholesale_2_64000.json").exists()


def test_exact_page_needs_no_extra_request(tmp_path):
    fetcher, requests = make(tmp_path, 32_000)
    idp.download(fetcher, {2: "Onion"})
    assert len(requests) == 2


def test_row_shortfall_raises(tmp_path):
    fetcher, _ = make(tmp_path, 40_000, served=35_000)
    with pytest.raises(ValueError, match="35000 of 40000"):
        idp.download(fetcher, {2: "Onion"})


def test_no_rows_raises(tmp_path):
    fetcher, _ = make(tmp_path, 0)
    with pytest.raises(ValueError, match="Onoin"):
        idp.download(fetcher, {2: "Onoin"})


def test_success_false_raises_and_is_not_saved(tmp_path):
    fetcher, _ = make(tmp_path, 10, success=False)
    with pytest.raises(ValueError):
        idp.download(fetcher, {2: "Onion"})
    assert not list(tmp_path.rglob("*.json"))
