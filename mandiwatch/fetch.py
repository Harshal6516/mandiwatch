"""Download each file once, slowly, and keep a record of it.

A file counts as done only if the manifest lists it with the same request and the same
sha256. A download cut off halfway therefore never looks complete, and a rerun continues.
"""

import csv
import hashlib
import io
import json
import os
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx

USER_AGENT = "mandiwatch-data-download"
MAX_ATTEMPTS = 5


def read_manifest(raw_dir: Path) -> dict[str, dict]:
    """The latest entry for each downloaded file. A line cut off mid-write is skipped."""
    entries = {}
    path = raw_dir / "manifest.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            entries[entry["path"]] = entry
    return entries


class Fetcher:
    def __init__(
        self,
        client: httpx.Client,
        raw_dir: Path,
        min_interval_s: float = 1.0,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.client = client
        self.raw_dir = raw_dir
        self.min_interval_s = min_interval_s
        self.sleep = sleep
        self.last_headers = httpx.Headers()
        self._last_request = float("-inf")
        self._manifest_path = raw_dir / "manifest.jsonl"
        self._manifest = read_manifest(raw_dir)

    def get_json(
        self,
        source: str,
        name: str,
        method: str,
        url: str,
        *,
        params: dict | None = None,
        body: dict | None = None,
        headers: dict | None = None,
        secret_params: dict | None = None,
        check: Callable[[dict], None] | None = None,
        save: bool = True,
    ) -> dict:
        """Return the JSON at `url`, from disk if this exact request was saved before.

        `secret_params` are sent but never recorded or shown in errors. `check` may raise to
        refuse an answer, which is then not saved. With `save=False` the request is always sent
        and nothing is read from or written to disk.
        """
        path = f"{source}/{name}.json"
        request = {"method": method, "url": url, "params": params, "body": body}
        saved = self._saved(path, request) if save else None
        if saved is not None:
            return json.loads(saved)
        content = self._request(request, headers, secret_params)
        data = json.loads(content)
        if check is not None:
            check(data)
        if save:
            self._save(source, path, request, content)
        return data

    def get_csv(self, source: str, name: str, url: str, *, required_columns: list[str]) -> Path:
        """Download a CSV if needed and return its path."""
        path = f"{source}/{name}.csv"
        request = {"method": "GET", "url": url, "params": None, "body": None}
        if self._saved(path, request) is None:
            content = self._request(request)
            header = next(csv.reader(io.StringIO(content.decode("utf-8-sig"))), [])
            missing = [column for column in required_columns if column not in header]
            if missing:
                raise ValueError(f"{url} did not return the expected CSV; missing {missing}")
            self._save(source, path, request, content)
        return self.raw_dir / path

    def get_parquet(self, source: str, name: str, url: str, *, params: dict) -> Path:
        """Download a Parquet file if needed and return its path."""
        path = f"{source}/{name}.parquet"
        request = {"method": "GET", "url": url, "params": params, "body": None}
        if self._saved(path, request) is None:
            content = self._request(request)
            # The format starts and ends with these letters, so a web page or a cut-off file fails.
            if not (content.startswith(b"PAR1") and content.endswith(b"PAR1")):
                raise ValueError(f"{url} did not return a complete Parquet file")
            self._save(source, path, request, content)
        return self.raw_dir / path

    def _saved(self, path: str, request: dict) -> bytes | None:
        entry = self._manifest.get(path)
        file = self.raw_dir / path
        if entry is None or not file.exists():
            return None
        if any(entry[key] != value for key, value in request.items()):
            return None
        content = file.read_bytes()
        return content if hashlib.sha256(content).hexdigest() == entry["sha256"] else None

    def _request(
        self, request: dict, headers: dict | None = None, secret_params: dict | None = None
    ) -> bytes:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            wait = self._last_request + self.min_interval_s - time.monotonic()
            if wait > 0:
                self.sleep(wait)
            self._last_request = time.monotonic()
            backoff = 2**attempt
            try:
                response = self.client.request(
                    request["method"],
                    request["url"],
                    params={**(request["params"] or {}), **(secret_params or {})},
                    json=request["body"],
                    headers={"User-Agent": USER_AGENT, **(headers or {})},
                    follow_redirects=True,
                )
            except httpx.TransportError:
                if attempt == MAX_ATTEMPTS:
                    raise
                self.sleep(backoff)
                continue
            self.last_headers = response.headers
            retryable = response.status_code == 429 or response.status_code >= 500
            if not retryable or attempt == MAX_ATTEMPTS:
                if response.is_success:
                    return response.content
                # Built by hand because httpx's own message shows the full address.
                raise httpx.HTTPStatusError(
                    f"{response.status_code} {response.reason_phrase} from {request['url']}",
                    request=response.request,
                    response=response,
                )
            retry_after = response.headers.get("Retry-After", "")
            self.sleep(int(retry_after) if retry_after.isdigit() else backoff)
        raise AssertionError("unreachable")

    def _save(self, source: str, path: str, request: dict, content: bytes) -> None:
        file = self.raw_dir / path
        file.parent.mkdir(parents=True, exist_ok=True)
        temporary = file.with_name(file.name + ".tmp")
        temporary.write_bytes(content)
        os.replace(temporary, file)
        entry = {
            "source": source,
            "path": path,
            **request,
            "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
        # Start on a fresh line in case an earlier run was cut off mid-write.
        broken = self._manifest_path.exists() and not self._manifest_path.read_bytes().endswith(
            b"\n"
        )
        with self._manifest_path.open("a", encoding="utf-8", newline="\n") as manifest:
            manifest.write(("\n" if broken else "") + json.dumps(entry) + "\n")
        self._manifest[path] = entry
