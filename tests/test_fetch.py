import json

import httpx
import pytest

from mandiwatch.fetch import Fetcher

URL = "https://example.test/data"


class Server:
    """Replays the given responses in order, repeating the last one."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = 0

    def __call__(self, request):
        response = self.responses[min(self.calls, len(self.responses) - 1)]
        self.calls += 1
        if isinstance(response, Exception):
            raise response
        status, kwargs = response
        return httpx.Response(status, **kwargs)


def make(tmp_path, *responses):
    server = Server(*responses)
    waits = []
    client = httpx.Client(transport=httpx.MockTransport(server))
    fetcher = Fetcher(client, tmp_path, min_interval_s=0, sleep=waits.append)
    return fetcher, server, waits


OK = (200, {"json": {"rows": [1, 2]}})


def test_second_call_uses_saved_file(tmp_path):
    fetcher, server, _ = make(tmp_path, OK)
    first = fetcher.get_json("src", "a", "GET", URL)
    second = fetcher.get_json("src", "a", "GET", URL)
    assert first == second == {"rows": [1, 2]}
    assert server.calls == 1


def test_saved_file_is_reused_by_a_new_run(tmp_path):
    make(tmp_path, OK)[0].get_json("src", "a", "GET", URL)
    fetcher, server, _ = make(tmp_path, OK)
    assert fetcher.get_json("src", "a", "GET", URL) == {"rows": [1, 2]}
    assert server.calls == 0


def test_file_without_manifest_line_is_refetched(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.json").write_text('{"rows": []}')
    fetcher, server, _ = make(tmp_path, OK)
    assert fetcher.get_json("src", "a", "GET", URL) == {"rows": [1, 2]}
    assert server.calls == 1


def test_file_with_wrong_hash_is_refetched(tmp_path):
    make(tmp_path, OK)[0].get_json("src", "a", "GET", URL)
    (tmp_path / "src" / "a.json").write_text('{"rows": [1')
    fetcher, server, _ = make(tmp_path, OK)
    assert fetcher.get_json("src", "a", "GET", URL) == {"rows": [1, 2]}
    assert server.calls == 1


def test_changed_request_is_refetched(tmp_path):
    fetcher, server, _ = make(tmp_path, OK)
    fetcher.get_json("src", "a", "POST", URL, body={"to_date": "2025-01-01"})
    fetcher.get_json("src", "a", "POST", URL, body={"to_date": "2026-01-01"})
    assert server.calls == 2


def test_half_written_manifest_line_is_ignored(tmp_path):
    (tmp_path / "manifest.jsonl").write_text('{"source": "src", "pa')
    fetcher, server, _ = make(tmp_path, OK)
    fetcher.get_json("src", "a", "GET", URL)
    fetcher, server, _ = make(tmp_path, OK)
    fetcher.get_json("src", "a", "GET", URL)
    assert server.calls == 0


def test_retries_429_then_succeeds(tmp_path):
    fetcher, server, waits = make(tmp_path, (429, {"headers": {"Retry-After": "2"}}), OK)
    assert fetcher.get_json("src", "a", "GET", URL) == {"rows": [1, 2]}
    assert waits == [2]


def test_retries_timeout_then_succeeds(tmp_path):
    fetcher, server, waits = make(tmp_path, httpx.ReadTimeout("slow"), OK)
    assert fetcher.get_json("src", "a", "GET", URL) == {"rows": [1, 2]}
    assert waits == [2]


def test_gives_up_after_five_attempts(tmp_path):
    fetcher, server, waits = make(tmp_path, (500, {}))
    with pytest.raises(httpx.HTTPStatusError):
        fetcher.get_json("src", "a", "GET", URL)
    assert server.calls == 5
    assert waits == [2, 4, 8, 16]
    assert not (tmp_path / "src" / "a.json").exists()


def test_401_is_not_retried(tmp_path):
    fetcher, server, _ = make(tmp_path, (401, {}))
    with pytest.raises(httpx.HTTPStatusError):
        fetcher.get_json("src", "a", "GET", URL)
    assert server.calls == 1


def test_non_json_200_is_not_saved(tmp_path):
    fetcher, _, _ = make(tmp_path, (200, {"text": "<html>Down for maintenance</html>"}))
    with pytest.raises(ValueError):
        fetcher.get_json("src", "a", "GET", URL)
    assert not (tmp_path / "src" / "a.json").exists()


def test_csv_is_saved_and_reused(tmp_path):
    fetcher, server, _ = make(tmp_path, (200, {"text": "date,price\n2020-01-01,5\n"}))
    path = fetcher.get_csv("src", "p", URL, required_columns=["date", "price"])
    assert path.read_text() == "date,price\n2020-01-01,5\n"
    fetcher.get_csv("src", "p", URL, required_columns=["date", "price"])
    assert server.calls == 1


def test_csv_without_required_columns_is_not_saved(tmp_path):
    fetcher, _, _ = make(tmp_path, (200, {"text": "<html>Down</html>"}))
    with pytest.raises(ValueError, match="price"):
        fetcher.get_csv("src", "p", URL, required_columns=["date", "price"])
    assert not (tmp_path / "src" / "p.csv").exists()


def test_manifest_has_no_secret(tmp_path):
    fetcher, _, _ = make(tmp_path, OK)
    fetcher.get_json("src", "a", "GET", URL, headers={"Authorization": "Bearer abc123"})
    text = (tmp_path / "manifest.jsonl").read_text()
    assert "abc123" not in text
    line = json.loads(text)
    assert line["path"] == "src/a.json"
    assert {"url", "method", "params", "body", "fetched_at", "sha256", "bytes"} <= line.keys()


def test_secret_params_are_sent_but_never_recorded(tmp_path):
    seen = []

    def handler(request):
        seen.append(dict(request.url.params))
        return httpx.Response(200, json={"rows": []})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = Fetcher(client, tmp_path, min_interval_s=0)
    secret = {"api-key": "abc123"}
    fetcher.get_json("src", "a", "GET", URL, params={"limit": 5}, secret_params=secret)
    assert seen == [{"limit": "5", "api-key": "abc123"}]
    assert "abc123" not in (tmp_path / "manifest.jsonl").read_text()


def test_secret_params_are_not_in_error_messages(tmp_path):
    fetcher, _, _ = make(tmp_path, (403, {}))
    with pytest.raises(httpx.HTTPStatusError) as error:
        fetcher.get_json("src", "a", "GET", URL, secret_params={"api-key": "abc123"})
    assert "403" in str(error.value)
    assert "abc123" not in str(error.value)
