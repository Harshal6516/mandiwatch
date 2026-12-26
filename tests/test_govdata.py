import httpx
import pytest

from mandiwatch.fetch import Fetcher
from mandiwatch.govdata import GovDataClient


def make(tmp_path, payload):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=payload)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GovDataClient(Fetcher(client, tmp_path, min_interval_s=0), "abc123"), requests


def test_page_sends_filters_and_returns_total_and_records(tmp_path):
    gov, requests = make(tmp_path, {"status": "ok", "total": 7, "records": [{"State": "Goa"}]})
    page = gov.page({"State": "Goa", "Commodity": "Onion"}, limit=100, offset=200)
    assert page.total == 7
    assert page.records == [{"State": "Goa"}]
    assert requests[0].url.path == "/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
    assert dict(requests[0].url.params) == {
        "api-key": "abc123",
        "format": "json",
        "limit": "100",
        "offset": "200",
        "filters[State]": "Goa",
        "filters[Commodity]": "Onion",
    }


def test_total_sent_as_text_becomes_a_number(tmp_path):
    gov, _ = make(tmp_path, {"status": "ok", "total": "7", "records": []})
    assert gov.page({}, limit=10).total == 7


def test_different_pages_do_not_share_a_file(tmp_path):
    gov, requests = make(tmp_path, {"status": "ok", "total": 7, "records": []})
    gov.page({}, limit=10, offset=0)
    gov.page({}, limit=10, offset=10)
    gov.page({}, limit=10, offset=0)
    assert len(requests) == 2


def test_error_answer_raises_and_is_not_saved(tmp_path):
    gov, _ = make(tmp_path, {"status": "error", "message": "Key not authorised"})
    with pytest.raises(ValueError, match="Key not authorised"):
        gov.page({}, limit=10)
    assert not list(tmp_path.rglob("*.json"))


def test_missing_key_message(tmp_path):
    with pytest.raises(ValueError, match="DATA_GOV_API_KEY"):
        GovDataClient(Fetcher(httpx.Client(), tmp_path), "")


def outage_client(tmp_path, known_total):
    """Every filter matches 0 rows; the known query answers `known_total`."""

    def handler(request):
        known = request.url.params.get("filters[Arrival_Date]") == "15/02/2015"
        total = known_total if known else 0
        return httpx.Response(200, json={"status": "ok", "total": total, "records": []})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GovDataClient(Fetcher(client, tmp_path, min_interval_s=0), "abc123")


def test_empty_answer_during_an_outage_raises_and_is_not_saved(tmp_path):
    gov = outage_client(tmp_path, known_total=0)
    with pytest.raises(ValueError, match="outage"):
        gov.page({"Commodity": "Rice"}, limit=10)
    assert not list(tmp_path.rglob("*.json"))


def test_empty_answer_is_accepted_when_the_known_query_works(tmp_path):
    gov = outage_client(tmp_path, known_total=500)
    assert gov.page({"Commodity": "Rice"}, limit=10).total == 0
    assert len(list(tmp_path.rglob("*.json"))) == 1  # the known query itself is never saved
