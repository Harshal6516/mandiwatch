from mandiwatch.probe import summarise


def row(day, market=7, modal=1500):
    return {"date": day, "market_id": market, "modal_price": modal}


def test_summary_of_daily_rows():
    rows = [row("2020-01-03"), row("2020-01-01"), row("2020-01-02"), row("2021-01-01", modal=900)]
    summary = summarise(rows)
    assert summary["rows_per_year"] == {"2020": 3, "2021": 1}
    assert summary["most_common_gap_days"] == 1
    assert summary["duplicates"] == 0
    assert summary["modal_min_median_max"] == (900, 1500, 1500)


def test_gaps_are_measured_within_a_market():
    rows = [row("2020-01-01"), row("2020-01-02", market=9), row("2020-02-01"), row("2020-03-03")]
    assert summarise(rows)["most_common_gap_days"] == 31


def test_duplicates_are_counted():
    assert summarise([row("2020-01-01"), row("2020-01-01", modal=1600)])["duplicates"] == 1


def test_no_rows():
    assert summarise([])["rows_per_year"] == {}
