import pytest

from mandiwatch.wfp import closer_match


def test_closer_match_picks_smaller_difference():
    city = {"2020-01": 100, "2020-02": 110}
    tur = {"2020-01": 101, "2020-02": 112}
    masoor = {"2020-01": 70, "2020-02": 72}
    assert closer_match(city, {"masoor": masoor, "tur": tur}) == "tur"


def test_closer_match_uses_the_typical_month():
    city = {"2020-01": 100, "2020-02": 100, "2020-03": 100}
    one_bad_month = {"2020-01": 100, "2020-02": 100, "2020-03": 500}
    always_off = {"2020-01": 120, "2020-02": 120, "2020-03": 120}
    assert closer_match(city, {"a": always_off, "b": one_bad_month}) == "b"


def test_closer_match_uses_shared_months_only():
    city = {"2020-01": 100, "2021-01": 999}
    assert closer_match(city, {"a": {"2020-01": 130}, "b": {"2020-01": 101}}) == "b"


def test_closer_match_without_shared_months_raises():
    with pytest.raises(ValueError, match="tur"):
        closer_match({"2020-01": 100}, {"tur": {"2021-01": 100}})
