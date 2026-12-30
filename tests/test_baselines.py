"""The simple rules every model has to beat."""

import pandas as pd
import pytest

from mandiwatch import baselines, evaluate
from mandiwatch.forecast import Block, blocks


def rows(days, food=1, market=1, **columns):
    defaults = {"rise_14": 0.0, "change_since_14": 0.0, "latest_against_week": 0.0}
    frame = pd.DataFrame({"date_key": pd.to_datetime(days)}).assign(**(defaults | columns))
    return frame.assign(commodity_key=food, market_key=market)


def test_rise_is_the_change_over_14_days():
    test = rows(["2021-01-04", "2021-01-11"], change_since_14=[0.3, None])
    assert baselines.rise(None, test).tolist() == [0.3, 0.0]


def test_already_rising_is_today_against_the_week():
    test = rows(["2021-01-04", "2021-01-11"], latest_against_week=[0.2, None])
    assert baselines.already_rising(None, test).tolist() == [0.2, 0.0]


def test_last_year_is_the_share_of_nearby_days_with_a_jump():
    # 364 days before Monday 4 January 2021 is Monday 6 January 2020. 7 days either side make 15.
    days = pd.date_range("2019-12-01", "2020-02-15")
    jumped = [0.5 if day <= pd.Timestamp("2020-01-01") else 0.0 for day in days]
    train = rows(days, rise_14=jumped)
    test = rows(["2021-01-04"])
    # 30, 31 December and 1 January are the only 3 of those 15 days with a jump.
    assert baselines.last_year(train, test).tolist() == [pytest.approx(3 / 15)]


def test_last_year_skips_unknown_days_and_falls_back_to_the_food():
    train = pd.concat(
        [
            rows(pd.date_range("2019-12-30", "2020-01-13"), rise_14=[0.5] + [None] * 14),
            rows(pd.date_range("2018-01-01", periods=3), market=2),
        ]
    )
    test = pd.concat([rows(["2021-01-04"]), rows(["2021-01-04"], market=2)])
    # Mandi 1 has one known day, a jump. Mandi 2 has none nearby, so it gets tomato's 1 in 4.
    assert baselines.last_year(train, test).tolist() == [1.0, 0.25]


def test_averages_multiply_the_month_and_the_mandi():
    train = pd.concat(
        [
            rows(pd.date_range("2020-01-01", periods=4), rise_14=[0.5, 0.5, 0, 0]),
            rows(pd.date_range("2020-02-01", periods=4), market=2),
            rows(pd.date_range("2020-01-01", periods=4), market=2, rise_14=[0.5, 0, 0, 0]),
        ]
    )
    test = pd.concat([rows(["2021-01-04"]), rows(["2021-02-01"]), rows(["2021-03-01"], market=9)])
    # January 3/8. Mandi 1 jumps 2/4 of the time against 3/12 for tomato, so twice as often.
    # February 0. March and mandi 9 were never seen, so they get tomato's average.
    assert baselines.averages(train, test).tolist() == [pytest.approx(0.75), 0.0, 0.25]


def test_averages_stop_at_certain():
    train = pd.concat(
        [rows(pd.date_range("2020-01-01", periods=2), rise_14=0.5), rows(["2020-02-01"], market=2)]
    )
    assert baselines.averages(train, rows(["2021-01-04"])).tolist() == [1.0]


@pytest.mark.parametrize("rule", baselines.RULES.values(), ids=baselines.RULES)
def test_rules_never_look_at_the_outcome_they_predict(rule):
    train = rows(pd.date_range("2019-12-01", "2020-12-01"), rise_14=0.1)
    test = rows(["2021-01-04", "2021-01-11"], rise_14=[0.0, 0.0])
    changed = test.assign(rise_14=[9.0, None])
    assert rule(train, test).tolist() == rule(train, changed).tolist()


@pytest.fixture
def two_blocks():
    days = pd.date_range("2020-01-01", "2021-03-31")
    both = [rows(days, market=m, rise_14=[0.5 if d.day < 5 else 0.0 for d in days]) for m in (1, 2)]
    return pd.concat(both, ignore_index=True), blocks(pd.Timestamp("2021-01-04").date(), 2)


def test_every_rule_is_scored_on_the_same_rows(two_blocks):
    table, chosen = two_blocks
    scored = evaluate.score_rows(table, chosen, baselines.RULES)
    assert set(scored["method"]) == set(baselines.RULES)
    keys = ["commodity_key", "market_key", "date_key"]
    first, *others = [part[keys].reset_index(drop=True) for _, part in scored.groupby("method")]
    assert len(first) == 16  # 8 Mondays in 2 mandis
    assert all(first.equals(other) for other in others)


def test_methods_get_only_past_days_and_no_unknown_outcomes(two_blocks):
    table, chosen = two_blocks
    table.loc[table["date_key"] == "2021-01-11", "rise_14"] = None
    calls = []

    def spy(train, test):
        calls.append((train["date_key"].max(), len(test)))
        return pd.Series(0.1, index=test.index)

    evaluate.score_rows(table, chosen, {"spy": spy})
    assert calls == [(pd.Timestamp("2020-12-20"), 6), (pd.Timestamp("2021-01-17"), 8)]


def test_a_method_must_answer_for_every_row(two_blocks):
    table, chosen = two_blocks
    with pytest.raises(ValueError, match="half"):
        evaluate.score_rows(table, chosen, {"half": lambda train, test: pd.Series(dtype=float)})


def test_quiet_days_are_those_not_yet_rising():
    table = rows(["2021-01-04", "2021-01-11", "2021-01-18"], latest_against_week=[0.05, 0.1, None])
    block = Block(pd.Timestamp("2021-01-04").date())
    scored = evaluate.score_rows(table, [block], {"rise": baselines.rise})
    assert scored["quiet"].tolist() == [True, False, True]


def test_saved_scores_come_back_the_same(tmp_path):
    table = rows(["2021-01-04", "2021-01-11"], rise_14=[0.5, None])
    evaluate.write(table, tmp_path / "it's here.parquet")
    pd.testing.assert_frame_equal(
        evaluate.read(tmp_path / "it's here.parquet"), table, check_dtype=False
    )
