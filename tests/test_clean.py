from datetime import date, timedelta

import pytest
from conftest import city_row, mandi_row, state_row


def reasons(con):
    return con.sql("select reason from rejected_rows order by raw_id").fetchall()


def series(prices, start=date(2020, 1, 1)):
    """One Delhi onion retail price a day."""
    return [state_row(str(start + timedelta(days=i)), p) for i, p in enumerate(prices)]


def kept(con):
    return [
        p for (p,) in con.sql("select price_per_kg from clean_state_price order by date").fetchall()
    ]


@pytest.mark.parametrize("day", ["soon", "2014-12-31", "2999-01-01"])
def test_bad_date(make_clean, day):
    con = make_clean(retail=[state_row(day, 40)])
    assert con.sql("select source, date_text, reason from rejected_rows").fetchall() == [
        ("retail", day, "bad_date")
    ]


def test_unknown_commodity(make_clean):
    con = make_clean(retail=[state_row("2015-02-01", 40, commodity="Sugar")])
    assert reasons(con) == [("unknown_commodity",)]


def test_not_a_city(make_clean):
    con = make_clean(city=[city_row(market="North Zone", market_id="2", admin1="")])
    assert reasons(con) == [("not_a_city",)]


def test_unknown_place(make_clean):
    con = make_clean(
        retail=[state_row("2015-02-01", 40, code="99")],
        mandi=[mandi_row("01/02/2015", State="Atlantis")],
    )
    assert reasons(con) == [("unknown_place",)] * 2


def test_missing_price(make_clean):
    con = make_clean(
        retail=[state_row("2015-02-01", None)],
        mandi=[mandi_row("01/02/2015", ("1000", "1500", "NA"))],
    )
    assert reasons(con) == [("missing_price",)] * 2


def test_price_not_positive(make_clean):
    con = make_clean(
        retail=[state_row("2015-02-01", 0), state_row("2015-02-02", -5)],
        mandi=[
            mandi_row("01/02/2015", ("1000", "1500", "0")),
            mandi_row("02/02/2015", ("-1", "1500", "1250")),
        ],
    )
    assert reasons(con) == [("price_not_positive",)] * 4


def test_mandi_row_with_only_a_modal_price_is_kept(make_clean):
    # 0 means "not recorded" here: in the real data these modal prices match nearby days.
    con = make_clean(
        mandi=[
            mandi_row("01/02/2015", ("0", "0", "1250")),
            mandi_row("02/02/2015", ("NA", "1500", "1250")),
        ]
    )
    rows = con.sql(
        "select min_per_kg, modal_per_kg, max_per_kg from clean_mandi_price order by date"
    ).fetchall()
    assert rows == [(None, 12.5, None), (None, 12.5, 15.0)]


def test_order_is_checked_on_the_prices_that_exist(make_clean):
    con = make_clean(mandi=[mandi_row("01/02/2015", ("0", "1000", "1250"))])
    assert reasons(con) == [("min_modal_max_order",)]


def test_min_modal_max_order(make_clean):
    con = make_clean(
        mandi=[
            mandi_row("01/02/2015", ("1500", "1000", "1250")),
            mandi_row("02/02/2015", ("1000", "1500", "1600")),
            mandi_row("03/02/2015", ("1000", "1000", "1000")),
        ]
    )
    assert reasons(con) == [("min_modal_max_order",)] * 2
    assert con.sql("select modal_per_kg from clean_mandi_price").fetchall() == [(10.0,)]


def test_duplicate_keeps_the_first(make_clean):
    con = make_clean(retail=[state_row("2015-02-01", 40)] * 3)
    assert con.sql("select raw_id from clean_state_price").fetchall() == [("retail_2_0.json#1",)]
    assert reasons(con) == [("duplicate",)] * 2


def test_same_day_under_old_and_new_market_name_is_a_duplicate(make_clean):
    con = make_clean(
        mandi=[
            mandi_row("03/11/2025", ("1000", "1500", "1250")),
            mandi_row("03/11/2025", (1000, 1500, 1250), market="APMC Azadpur"),
        ]
    )
    assert reasons(con) == [("duplicate",)]


def test_varieties_and_grades_are_not_duplicates(make_clean):
    con = make_clean(
        mandi=[
            mandi_row("01/02/2015"),
            mandi_row("01/02/2015", Variety="White"),
            mandi_row("01/02/2015", Grade="Local"),
        ]
    )
    assert reasons(con) == []


def test_conflicting_duplicates_are_all_rejected(make_clean):
    con = make_clean(retail=[state_row("2015-02-01", 40), state_row("2015-02-01", 45)])
    assert reasons(con) == [("conflicting_duplicate",)] * 2
    assert kept(con) == []


def test_bad_row_does_not_conflict_with_a_good_one(make_clean):
    con = make_clean(retail=[state_row("2015-02-01", 40), state_row("2015-02-01", 0)])
    assert reasons(con) == [("price_not_positive",)]
    assert kept(con) == [40.0]


def test_jump_over_10x_up_and_down(make_clean):
    con = make_clean(retail=series([20, 20, 20, 201, 20, 1.9]))
    assert reasons(con) == [("jump_over_10x",)] * 2
    assert kept(con) == [20.0, 20.0, 20.0, 20.0]


def test_exactly_10x_is_kept(make_clean):
    assert kept(make_clean(retail=series([20, 20, 20, 200]))) == [20.0, 20.0, 20.0, 200.0]


def test_real_spike_is_kept(make_clean):
    assert reasons(make_clean(retail=series([20, 20, 20, 100]))) == []


def test_jump_needs_three_earlier_rows(make_clean):
    assert reasons(make_clean(retail=series([20, 20, 500]))) == []


def test_monthly_city_prices_have_no_jump_check(make_clean):
    # Sagar, tomato, 2023: 7 rows are 7 months here, and the July price was real.
    prices = ["10.2", "8.6", "7.3", "10.4", "9.2", "12.8", "35.8", "117.5"]
    con = make_clean(
        city=[city_row(f"2023-{m:02}-15", p, commodity="Tomatoes") for m, p in enumerate(prices, 1)]
    )
    assert reasons(con) == []


def test_lasting_level_change_recovers(make_clean):
    con = make_clean(retail=series([10] * 7 + [150] * 10))
    assert reasons(con) == [("jump_over_10x",)] * 4
    assert kept(con) == [10.0] * 7 + [150.0] * 6


def test_jump_check_ignores_future(make_clean):
    prices = [20, 20, 20, 21, 500]
    before = kept(make_clean(retail=series(prices)))
    after = kept(make_clean(retail=series([*prices, 500, 500, 500, 500])))
    assert after[: len(before)] == before


def test_jump_compares_within_one_place_and_variety(make_clean):
    days = [f"0{d}/02/2015" for d in range(1, 6)]
    cheap = [mandi_row(d, ("100", "100", "100")) for d in days]
    dear = [mandi_row(d, ("2000", "2000", "2000"), Variety="White") for d in days]
    far = [mandi_row(d, ("5000", "5000", "5000"), market="Narela") for d in days]
    assert reasons(make_clean(mandi=cheap + dear + far)) == []


def test_every_row_is_kept_or_rejected_once(make_clean):
    con = make_clean(
        retail=[*series([20, 20, 20, 900]), state_row("soon", 40), state_row("2020-01-01", 20)],
        wholesale=[state_row("01-02-2015", 2500), state_row("01-02-2015", 2500, code="99")],
        mandi=[mandi_row("01/02/2015")] * 2 + [mandi_row("02/02/2015", ("1", "1", "NA"))],
        city=[city_row(), city_row(market="East Zone", market_id="2", admin1="")],
    )
    for name in ("state", "mandi", "city"):
        total = con.sql(f"select source, count(*) from stg_{name}_price group by 1").fetchall()
        parts = con.sql(
            f"""
            SELECT source, count(*) FROM (
                SELECT source FROM clean_{name}_price
                UNION ALL SELECT source FROM rejected_rows
                WHERE source IN (SELECT source FROM stg_{name}_price)
            ) GROUP BY 1
            """
        ).fetchall()
        assert set(parts) == set(total)
    ids = con.sql("select count(*), count(distinct (source, raw_id)) from rejected_rows").fetchall()
    assert ids[0][0] == ids[0][1] == 7  # 3 retail, 1 wholesale, 2 mandi, 1 city


def test_rejected_mandi_row_shows_market_and_modal_price(make_clean):
    con = make_clean(mandi=[mandi_row("01/02/2015", ("1500", "1000", "1250"))])
    rows = con.sql(
        "select source, commodity_key, place_key = (select market_key from stg_market),"
        " price_per_kg from rejected_rows"
    ).fetchall()
    assert rows == [("mandi", 2, True, 12.5)]
