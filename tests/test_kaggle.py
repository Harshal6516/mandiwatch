import httpx
import pytest

from mandiwatch import kaggle
from mandiwatch.fetch import Fetcher

PARQUET = b"PAR1" + b"data" * 5 + b"PAR1"


def make(tmp_path, content=PARQUET):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, content=content)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return Fetcher(client, tmp_path, min_interval_s=0), requests


def test_downloads_one_pinned_file_per_year(tmp_path):
    fetcher, requests = make(tmp_path)
    paths = kaggle.download(fetcher, [2015, 2016])
    assert [p.name for p in paths] == ["2015.parquet", "2016.parquet"]
    assert paths[0].read_bytes() == PARQUET
    # The slash inside the file name must stay coded, or Kaggle answers 404.
    assert requests[0].url.raw_path == (
        b"/api/v1/datasets/download/khandelwalmanas/daily-commodity-prices-india/"
        b"parquet%2F2015.parquet?datasetVersionNumber=134"
    )


def test_a_file_is_downloaded_once(tmp_path):
    fetcher, requests = make(tmp_path)
    kaggle.download(fetcher, [2015])
    kaggle.download(fetcher, [2015])
    assert len(requests) == 1


@pytest.mark.parametrize("content", [b"<html>Sign in</html>", PARQUET[:-4]])
def test_web_page_or_cut_off_file_is_refused(tmp_path, content):
    fetcher, _ = make(tmp_path, content)
    with pytest.raises(ValueError, match="2015.parquet"):
        kaggle.download(fetcher, [2015])
    assert not list(tmp_path.rglob("*.parquet"))
