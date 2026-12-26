from mandiwatch.config import read_commodities


def test_commodity_seed():
    rows = read_commodities()
    assert [row["commodity"] for row in rows] == [
        "tomato",
        "onion",
        "potato",
        "rice",
        "wheat",
        "tur",
        "moong",
        "urad",
        "masoor",
        "gram",
    ]
    assert rows[5]["commodity_key"] == 6
    assert rows[5]["idp_name"] == "Tur/Arhar Dal"
