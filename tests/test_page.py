"""The web page in docs/: it stays private, small, and in step with the model."""

import json
import re

import pytest

from mandiwatch import forecast
from mandiwatch.config import ROOT

DOCS = ROOT / "docs"
FOODS = ("tomato", "onion", "potato")


def text(name):
    return (DOCS / name).read_text(encoding="utf-8")


def test_the_page_loads_nothing_from_other_sites():
    html = text("index.html")
    for found in re.findall(r'(?:src|href)="(https?://[^"]+)"', html):
        assert f'<a href="{found}"' in html  # a link to click, not something that loads
    assert "http" not in text("app.js") and "http" not in text("style.css")


def test_every_reason_has_words():
    words = text("app.js").split("const WORDS = {")[1].split("\n  };")[0]
    assert set(re.findall(r"^    (\w+): \(", words, re.M)) == set(forecast.INPUTS)


@pytest.mark.parametrize("food", FOODS)
def test_saved_forecasts_are_whole(food):
    found = json.loads(text(f"saved/{food}.json"))
    days = 56 + 7 * (len(found["mondays"]) - 1) + 28 + 1
    assert len(found["mondays"]) == 80
    for mandi in found["mandis"]:
        assert len(mandi["prices"]) == days and len(mandi["weeks"]) == 80
        assert 0 not in mandi["prices"]  # a missing day is null, never 0
        for week in filter(None, mandi["weeks"]):
            assert 0 <= week["chance"] <= 1 and 1 <= len(week["why"]) <= 3
            assert all(low <= middle <= high for low, middle, high in week["ranges"])


@pytest.mark.parametrize("food", FOODS)
def test_scorecard_counts_match_the_saved_forecasts(food):
    score = json.loads(text("saved/summary.json"))[food]
    weeks = [w for m in json.loads(text(f"saved/{food}.json"))["mandis"] for w in m["weeks"]]
    known = [week for week in weeks if week and week["jump"] is not None]
    assert (len(known), sum(w["jump"] > 0 for w in known)) == (score["rows"], score["jumps"])
    # The page works out alarms from the rounded chances, so rounding must not lose one.
    alarms = [week for week in known if week["chance"] >= 1 / 3]
    right = sum(week["jump"] > 0 for week in alarms)
    assert len(alarms) == score["alarms"]
    assert right / len(alarms) == pytest.approx(score["right"], abs=0.001)
    assert right / score["jumps"] == pytest.approx(score["caught"], abs=0.001)


def test_every_picture_is_there():
    for picture in re.findall(r'<img src="([^"]+)"', text("index.html")):
        assert (DOCS / picture).is_file()


def test_the_headline_matches_the_scorecard():
    score = json.loads(text("saved/summary.json"))
    assert [food for food in FOODS if score[food]["passes"]] == ["potato"]
    assert "for potato only" in text("index.html")
    assert all(
        score[f]["scores"]["all"]["lightgbm"][1] > score[f]["scores"]["all"]["guessing"]
        for f in FOODS
    )


@pytest.mark.parametrize("food", FOODS)
def test_the_model_card_matches_the_scorecard(food):
    score = json.loads(text("saved/summary.json"))[food]
    lines = (ROOT / "MODEL_CARD.md").read_text(encoding="utf-8").splitlines()
    ranks, alarms = [line for line in lines if line.startswith(f"| {food.title()} |")]
    chances = score["scores"]["all"]
    for method in ("averages", "lightgbm"):
        assert f"| {chances[method][0]:.3f} |" in ranks
    assert ranks.endswith("| passes |") == score["passes"]
    right, caught = (f"{100 * score[key]:.0f}%" for key in ("right", "caught"))
    held = sorted(100 * share for share in score["inside"].values())
    assert alarms.endswith(f"| {held[0]:.0f}% to {held[-1]:.0f}% |")
    assert f"| {score['alarms']} | {right} | {caught} of {score['jumps']} |" in alarms
