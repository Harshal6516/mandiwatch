from datetime import date

import pytest

from mandiwatch import mandi
from mandiwatch.govdata import Page


@pytest.mark.parametrize(
    "name", ["Lasalgaon", "Lasalgaon APMC", "APMC Lasalgaon ", "APMC  Lasalgaon"]
)
def test_base_name_joins_all_spellings(name):
    assert mandi.base_name(name) == "Lasalgaon"


def test_base_name_keeps_sub_yards_apart():
    assert mandi.base_name("Lasalgaon(Niphad) APMC") == "Lasalgaon(Niphad)"


def test_sample_dates_stop_at_today():
    days = mandi.sample_dates(date(2016, 3, 1))
    assert days[0] == date(2015, 2, 15)
    assert days[-1] == date(2016, 2, 15)
    assert len(days) == 5


def row(market, day, state="Maharashtra"):
    return {"State": state, "Commodity": "Onion", "Market": market, "Arrival_Date": day}


KEY = ("Maharashtra", "Onion")


def test_choose_ranks_by_days_not_rows():
    records = [row("A", "15/02/2015")] * 5
    records += [row("B", "15/02/2015"), row("B", "15/05/2015")]
    assert mandi.choose(records, n=1) == {KEY: ["B"]}


def test_choose_uses_only_2015_to_2023():
    records = [row("A", "15/02/2015"), row("B", "15/02/2024"), row("B", "15/05/2024")]
    assert mandi.choose(records, n=5) == {KEY: ["A"]}


def test_choose_counts_spellings_together():
    records = [row("A", "15/02/2015"), row("A APMC", "15/05/2015"), row("B", "15/02/2015")]
    assert mandi.choose(records, n=1) == {KEY: ["A"]}


def test_choose_tie_is_alphabetical():
    records = [row("B", "15/02/2015"), row("A", "15/02/2015")]
    assert mandi.choose(records, n=1) == {KEY: ["A"]}


class FakeClient:
    """Holds rows in memory and answers filters and paging like data.gov.in."""

    def __init__(self, rows, missing=0):
        self.rows, self.missing, self.calls = rows, missing, []

    def page(self, filters, limit, offset=0):
        self.calls.append((filters, limit, offset))
        match = [r for r in self.rows if all(r[k] == v for k, v in filters.items())]
        served = match[: len(match) - self.missing]
        return Page(len(match), served[offset : offset + limit])


def test_all_rows_pages_until_total():
    client = FakeClient([row("A", str(i)) for i in range(12_000)])
    assert len(mandi.all_rows(client, {"Market": "A"})) == 12_000
    assert [offset for _, _, offset in client.calls] == [0, 5000, 10_000]


def test_all_rows_shortfall_raises():
    client = FakeClient([row("A", str(i)) for i in range(10)], missing=1)
    with pytest.raises(ValueError, match="9 of 10"):
        mandi.all_rows(client, {"Market": "A"})


def test_every_spelling_is_downloaded():
    client = FakeClient(
        [
            row("Lasalgaon", "15/02/2015"),
            row("Lasalgaon", "16/02/2015"),
            row("Lasalgaon APMC", "15/02/2026"),
            row("APMC Lasalgaon ", "15/11/2026"),
            row("Elsewhere", "15/02/2015", state="Goa"),
        ]
    )
    counts = mandi.download(client, ["Onion"], ["Maharashtra"], date(2026, 12, 26))
    assert counts == {("Maharashtra", "Onion", "Lasalgaon"): 4}
    asked = {f["Market"] for f, _, _ in client.calls if "Market" in f}
    assert asked == {"Lasalgaon", "Lasalgaon APMC", "APMC Lasalgaon "}


DELHI = {"city": "Delhi", "gov_state": "NCT of Delhi", "gov_district": "Delhi", "prefer": "Azadpur"}


def delhi(market, days, commodity="Onion", district="Delhi", year=2016):
    return [
        {
            "State": "NCT of Delhi",
            "District": district,
            "Commodity": commodity,
            "Market": market,
            "Arrival_Date": f"{day + 1:02}/02/{year}",
        }
        for day in range(days)
    ]


def test_city_uses_its_own_mandi_even_if_another_is_more_regular():
    records = delhi("Shahdara", 20) + delhi("Azadpur APMC", 12)
    assert mandi.match_cities(records, [DELHI]) == [
        mandi.CityMandi("Delhi", "Onion", "NCT of Delhi", "Azadpur", "city", 12)
    ]


def test_city_falls_back_to_the_most_regular_mandi_in_its_district():
    records = delhi("Azadpur", 3) + delhi("Narela", 20) + delhi("Najafgarh", 15)
    records += delhi("Elsewhere", 25, district="Other")
    match = mandi.match_cities(records, [DELHI])[0]
    assert (match.mandi, match.match, match.days) == ("Narela", "district", 20)


def test_city_without_a_regular_mandi_has_no_match():
    assert mandi.match_cities(delhi("Azadpur", 11), [DELHI]) == []


def test_city_match_ignores_years_after_2023():
    assert mandi.match_cities(delhi("Azadpur", 20, year=2025), [DELHI]) == []


def test_city_match_is_made_per_commodity():
    records = delhi("Azadpur", 20) + delhi("Narela", 20, commodity="Wheat")
    found = {m.commodity: m.mandi for m in mandi.match_cities(records, [DELHI])}
    assert found == {"Onion": "Azadpur", "Wheat": "Narela"}


def test_city_with_no_preferred_name_uses_the_district():
    match = mandi.match_cities(delhi("Narela", 20), [DELHI | {"prefer": ""}])[0]
    assert (match.mandi, match.match) == ("Narela", "district")


def test_download_cities_adds_lasalgaon_for_onion():
    lasalgaon = row("Lasalgaon", "15/02/2015") | {"District": "Nashik"}
    client = FakeClient(delhi("Azadpur", 1) + [lasalgaon])
    assert mandi.download_cities(client, ["Onion"], [DELHI], date(2015, 3, 1)) == []
    assert {f["Market"] for f, _, _ in client.calls if "Market" in f} == {"Lasalgaon"}


def test_a_sampled_market_with_no_rows_raises():
    samples = [row("Lasalgaon", "15/02/2015")]
    place = (samples[0]["State"], samples[0]["Commodity"])
    with pytest.raises(ValueError, match="Lasalgaon"):
        mandi.download_market(FakeClient([]), samples, *place, "Lasalgaon")
