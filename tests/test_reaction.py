"""Page 2: how fast shops follow, tested on made-up prices where the right answer is known."""

import random
from datetime import date, timedelta

import pytest
from conftest import mandi_row, state_row

from mandiwatch import marts

STATES = [("NCT of Delhi", "Delhi", "07"), ("Punjab", "Punjab", "03"), ("Haryana", "Haryana", "06")]
START = date(2016, 1, 1)


def walk(n, seed):
    """A price that wanders up and down."""
    numbers, price, prices = random.Random(seed), 20.0, []
    for _ in range(n):
        price = min(60, max(8, price * numbers.uniform(0.93, 1.08)))
        prices.append(round(price, 2))
    return prices


def rows(mandi, shop, wholesale=None, state=STATES[0], skip=()):
    """Raw rows for one state. `skip` lists day numbers with no shop price."""
    gov, name, code = state
    dates = [START + timedelta(days=i) for i in range(len(mandi))]
    paired = list(zip(dates, wholesale or [p * 1.5 for p in mandi], strict=True))
    return {
        "mandi": [
            mandi_row(f"{d:%d/%m/%Y}", (str(p * 100),) * 3, State=gov, market="Main")
            for d, p in zip(dates, mandi, strict=True)
        ],
        "retail": [
            state_row(f"{d:%Y-%m-%d}", p, state=name, code=code)
            for i, (d, p) in enumerate(zip(dates, shop, strict=True))
            if i not in skip
        ],
        "wholesale": [
            state_row(f"{d:%d-%m-%Y}", p * 100, state=name, code=code) for d, p in paired
        ],
    }


def together(*parts):
    return {kind: [row for part in parts for row in part[kind]] for kind in parts[0]}


@pytest.fixture
def make_reaction(make_star):
    def make(parts, **settings):
        con = make_star(**together(*parts))
        marts.reaction(con, **settings)
        return con

    return make


def step(before, after, day, n=120):
    return [before] * day + [after] * (n - day)


def test_shop_copying_mandi_after_10_days_gives_best_lag_10(make_reaction):
    parts = []
    for seed, state in enumerate(STATES):
        mandi = walk(300, seed)
        shop = [mandi[0] * 2] * 10 + [p * 2 for p in mandi[:-10]]
        parts.append(rows(mandi, shop, wholesale=[p * 0.8 for p in shop], state=state))
    con = make_reaction(parts)
    best = "select best_lag_days, low, high from mart_best_lag where source = '{}'"
    assert con.sql(best.format("mandi")).fetchall() == [(10, 10, 10)]
    # The wholesale price copies the shop price on the same day.
    assert con.sql(best.format("wholesale")).fetchall() == [(0, 0, 0)]
    score, low, high = con.sql(
        "select match_score, low, high from mart_lag where source = 'mandi' and lag_days = 10"
    ).fetchall()[0]
    assert score > 0.99
    assert low <= score <= high


def test_resampling_is_repeatable(make_reaction):
    parts = [rows(walk(200, i), walk(200, i + 9), state=s) for i, s in enumerate(STATES)]
    con = make_reaction(parts)
    first = con.sql("from mart_lag order by all").fetchall()
    marts.reaction(con)
    assert con.sql("from mart_lag order by all").fetchall() == first
    assert any(low < high for *_, low, high in first)


def test_shop_passing_on_half_shows_half(make_reaction):
    con = make_reaction([rows(step(10, 14, 40), step(20, 24, 50))])
    found = con.sql(
        "select day_offset, round(mandi_change, 3), round(shop_change, 3), round(passed_on, 3),"
        " events from mart_reaction order by 1"
    ).fetchall()
    assert [offset for offset, *_ in found] == [-14, -7, 0, 7, 14, 21, 28, 35, 42]
    assert found[0] == (-14, 0.0, 0.0, None, 1)
    assert found[2] == (0, 0.4, 0.0, 0.0, 1)
    assert found[-1] == (42, 0.4, 0.2, 0.5, 1)


def test_a_fall_is_found_too(make_reaction):
    con = make_reaction([rows(step(20, 10, 40), step(30, 24, 45))])
    assert con.sql(
        "select direction, round(mandi_change, 3), round(shop_change, 3), round(passed_on, 3)"
        " from mart_reaction where day_offset = 42"
    ).fetchall() == [("fall", -0.5, -0.2, 0.4)]


def test_one_rise_is_one_event_not_many(make_reaction):
    # A climb that stays above the limit for weeks.
    climb = [10] * 40 + [10 * 1.03**i for i in range(1, 41)] + [10 * 1.03**40] * 60
    con = make_reaction([rows(climb, [20] * 140)])
    assert con.sql("select distinct direction, events from mart_reaction").fetchall() == [
        ("rise", 1)
    ]


def test_event_missing_an_offset_is_left_out(make_reaction):
    shop = step(20, 24, 50)
    # No shop price around 21 days after the rise in the first state.
    broken = rows(step(10, 14, 40), shop, skip=range(55, 72))
    whole = rows(step(10, 14, 40), shop, state=STATES[1])
    con = make_reaction([broken, whole])
    # One is used, and the table says that two were found.
    used = con.sql("select distinct events, events_found from mart_reaction").fetchall()
    assert used == [(1, 2)]


def test_how_often_shops_rise_after_a_jump(make_reaction):
    # In one state the shop follows the jump. In the other it never moves.
    follows = rows(step(10, 14, 40), step(20, 24, 50))
    stays = rows(step(10, 14, 40), [20] * 120, state=STATES[1])
    con = make_reaction([follows, stays])
    jumps, rose, not_risen, usual = con.sql(
        "select jumps, rose_after_jump, not_risen_after_jump, rose_usually from mart_after_jump"
    ).fetchall()[0]
    assert (jumps, rose, not_risen) == (2, 0.5, 0.5)
    # Any other four weeks mostly show no rise.
    assert 0 < usual < rose


def test_a_change_of_over_7_times_is_a_mistake_not_a_move(make_reaction):
    con = make_reaction([rows(step(5, 40, 40), step(50, 60, 50))])
    assert con.sql("select * from mart_reaction").fetchall() == []


def test_suspect_days_can_be_left_out(make_reaction):
    part = rows(step(10, 14, 40), step(20, 24, 50))
    con = make_reaction([part])
    assert len(con.sql("select * from mart_reaction").fetchall()) == 9
    con.execute("DELETE FROM fct_day_check")
    con.execute("""
        INSERT INTO fct_day_check BY NAME
        SELECT DISTINCT date_key, commodity_key, true AS is_suspect FROM fct_mandi_price_daily
    """)
    marts.reaction(con)
    assert len(con.sql("select * from mart_reaction").fetchall()) == 9
    marts.reaction(con, skip_suspect=True)
    assert con.sql("select * from mart_reaction").fetchall() == []


def test_settings_change_what_counts_as_an_event(make_reaction):
    part = rows(step(10, 12, 40), step(20, 24, 50))  # a rise of 20%
    assert make_reaction([part]).sql("select * from mart_reaction").fetchall() == []
    con = make_reaction([part], rise=0.15)
    assert con.sql("select distinct events from mart_reaction").fetchall() == [(1,)]
    late = make_reaction([part], rise=0.15, first_day=date(2017, 1, 1))
    assert late.sql("select * from mart_reaction").fetchall() == []


def test_only_the_three_vegetables_are_studied(make_reaction):
    part = rows(step(10, 14, 40), step(20, 24, 50))
    for row in part["mandi"]:
        row["Commodity"] = "Rice"
    for kind in ("retail", "wholesale"):
        for row in part[kind]:
            row["commodity"] = "Rice"
    assert make_reaction([part]).sql("select * from mart_reaction").fetchall() == []


def test_passed_on_in_rupees_differs_from_percent(make_reaction):
    # Both prices rise by 4 rupees: 40% at the mandi but only 20% in the shop.
    con = make_reaction([rows(step(10, 14, 40), step(20, 24, 50))])
    last = "select round(passed_on, 3), round(rupees_passed_on, 3) from mart_reaction"
    assert con.sql(f"{last} where day_offset = 42").fetchall() == [(0.5, 1.0)]
    assert con.sql(f"{last} where day_offset = -14").fetchall() == [(None, None)]
    fall = make_reaction([rows(step(20, 10, 40), step(30, 24, 45))])
    assert fall.sql(f"{last} where day_offset = 42").fetchall() == [(0.4, 0.6)]
