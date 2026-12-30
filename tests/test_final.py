"""The one final test: when it may run, and what it measures. No model is downloaded here."""

import subprocess
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from mandiwatch import baselines, evaluate, final, forecast, model, ready_made, sarimax

BLOCKS = forecast.blocks(date(2021, 6, 7), 2)
FOODS = {1: "tomato", 2: "onion"}


def git(folder, *words):
    who = ["-c", "user.name=test", "-c", "user.email=test@example.com"]
    subprocess.run(["git", *who, *words], cwd=folder, check=True, capture_output=True)


def made_up(start="2019-01-01", days=1000, seed=1):
    """Two foods at two mandis. A high `change_since_7` makes a big rise likely."""
    rng = np.random.default_rng(seed)
    dates = np.repeat(pd.date_range(start, periods=days), 4)
    frame = pd.DataFrame({name: rng.normal(size=len(dates)) for name in forecast.INPUTS})
    frame["date_key"] = dates
    frame["commodity_key"] = np.tile([1, 1, 2, 2], days)
    frame["commodity"] = frame["commodity_key"].map(FOODS)
    frame["market_key"] = np.tile([1, 2, 1, 2], days)
    frame["state_key"] = 7
    frame["is_main_harvest"] = rng.random(len(dates)) < 0.3
    frame["latest_against_week"] = rng.uniform(-0.2, 0.2, len(dates))
    frame["base_price"] = 10.0
    frame["rise_14"] = 0.2 * frame["change_since_7"] + rng.normal(0.1, 0.05, len(dates))
    for ahead in forecast.HORIZONS:
        frame[f"change_{ahead}"] = rng.normal(0, 0.1, len(dates))
    return frame


ROWS = made_up()


def answers(chance=0.2):
    """What SARIMAX and the ready-made model save: a chance per jump size, and the ranges."""
    mondays = pd.to_datetime([day for block in BLOCKS for day in block.mondays])
    found = ROWS.loc[ROWS["date_key"].isin(mondays), sarimax.KEYS].assign(status="ok")
    for jump in forecast.JUMPS:
        found[forecast.chance_name(jump)] = chance
    for days in forecast.HORIZONS:
        found = found.assign(**{f"low_{days}": -0.1, f"middle_{days}": 0.0, f"high_{days}": 0.1})
    return found.reset_index(drop=True)


class TestWhenItMayRun:
    def test_it_refuses_uncommitted_changes(self, tmp_path):
        git(tmp_path, "init")
        (tmp_path / "a.txt").write_text("one")
        git(tmp_path, "add", "a.txt")
        git(tmp_path, "commit", "-m", "first")
        assert len(final.committed(tmp_path)) == 40
        (tmp_path / "a.txt").write_text("two")
        with pytest.raises(RuntimeError, match="[Cc]ommit"):
            final.committed(tmp_path)

    def test_a_new_file_counts_as_a_change(self, tmp_path):
        git(tmp_path, "init")
        git(tmp_path, "commit", "--allow-empty", "-m", "first")
        (tmp_path / "new.py").write_text("")
        with pytest.raises(RuntimeError, match="[Cc]ommit"):
            final.committed(tmp_path)

    def test_a_second_run_needs_a_reason_and_both_are_kept(self, tmp_path):
        final.start_run(tmp_path, "aaa")
        final.finish_run(tmp_path)
        with pytest.raises(RuntimeError, match="already"):
            final.start_run(tmp_path, "bbb")
        final.start_run(tmp_path, "bbb", again="fixed a bug")
        runs = final.read_runs(tmp_path)
        assert [run["commit"] for run in runs] == ["aaa", "bbb"]
        assert runs[0]["finished"] and not runs[1]["finished"]
        assert runs[1]["reason"] == "fixed a bug"

    def test_a_run_that_stopped_halfway_can_go_on(self, tmp_path):
        final.start_run(tmp_path, "aaa")
        final.start_run(tmp_path, "aaa")
        assert len(final.read_runs(tmp_path)) == 1

    def test_stopping_halfway_and_changing_the_code_is_recorded(self, tmp_path):
        final.start_run(tmp_path, "aaa")
        with pytest.raises(RuntimeError, match="reason"):
            final.start_run(tmp_path, "bbb")
        final.start_run(tmp_path, "bbb", again="it crashed")
        assert len(final.read_runs(tmp_path)) == 2


def test_saved_answers_are_not_worked_out_again(tmp_path):
    calls = []

    def make():
        calls.append(1)
        return pd.DataFrame({"x": [1, 2]})

    for _ in range(2):
        assert final.saved(tmp_path / "x.parquet", make)["x"].tolist() == [1, 2]
    assert len(calls) == 1


def test_a_report_never_scores_again(tmp_path):
    with pytest.raises(FileNotFoundError, match="jumps"):
        final.check_saved(tmp_path)


class TestOtherJumpSizes:
    """Every method is asked about 20%, 30% and 40% jumps, not just marked against them."""

    block = BLOCKS[0]
    train = forecast.training_rows(ROWS, block, days_ahead=14)
    test = ROWS[ROWS["date_key"].isin(pd.to_datetime(block.mondays))]

    @pytest.mark.parametrize("name", ["last_year", "averages", "logistic", "lightgbm"])
    def test_a_bigger_jump_is_less_likely(self, name):
        method = {"lightgbm": model.jump_chance}.get(name) or getattr(baselines, name)
        means = [method(self.train, self.test, jump=j).mean() for j in forecast.JUMPS]
        assert means[0] > means[1] > means[2]
        pd.testing.assert_series_equal(
            method(self.train, self.test, jump=forecast.JUMP), method(self.train, self.test)
        )

    def test_saved_answers_are_read_for_the_right_size(self):
        found = answers().assign(chance_20=0.6, chance_40=0.1)
        for jump, expected in ((0.2, 0.6), (0.3, 0.2), (0.4, 0.1)):
            method = sarimax.as_method(found, jump=jump)
            assert set(method(self.train, self.test)) == {expected}

    def test_sarimax_describes_every_size(self):
        drawn = np.full((4, 28), 10.0)
        drawn[0, 5:8], drawn[1, 5:8], drawn[2, 5:8] = 12.5, 13.5, 14.5
        found = sarimax._describe(drawn, 10.0)
        assert (found["chance_20"], found["chance"], found["chance_40"]) == (0.75, 0.5, 0.25)

    def test_ready_made_describes_every_size(self):
        class Fake:
            quantiles = [0.1, 0.5, 0.9]

            def predict(self, inputs, **options):
                steps = 1 if "aggregation" in options else options["prediction_length"]
                return [np.array([[[v] * steps for v in (10, 12, 14)]])] * len(inputs)

        days = pd.date_range("2021-01-04", periods=29)
        prices = pd.DataFrame(
            {"commodity_key": 1, "market_key": 1, "date_key": days, "price": 10.0}
        )
        rows = prices.tail(1).assign(base_price=10.0)
        found = ready_made.forecast(Fake(), prices, rows).iloc[0]
        assert found["chance_20"] == pytest.approx(0.5)
        assert found["chance"] == pytest.approx(0.3)
        assert found["chance_40"] == pytest.approx(0.1)


@pytest.fixture(scope="module")
def scored():
    return final.score_jumps(ROWS, BLOCKS, answers(), answers(0.6))


class TestScoring:
    def test_every_method_and_size_has_the_same_rows(self, scored):
        assert set(scored["method"]) == {
            "rise",
            "already_rising",
            "last_year",
            "averages",
            "logistic",
            "sarimax",
            "ready_made",
            "lightgbm",
            "combined",
        }
        assert set(scored.groupby(["method", "jump"]).size()) == {32}
        assert scored["chance"].notna().all()

    def test_jumps_are_marked_at_their_own_size(self, scored):
        part = scored[scored["method"] == "lightgbm"].merge(
            ROWS[[*sarimax.KEYS, "rise_14"]], on=sarimax.KEYS
        )
        assert (part["happened"] == (part["rise_14"] > part["jump"])).all()

    def test_combined_is_half_of_each(self, scored):
        wide = scored.pivot(index=[*sarimax.KEYS, "jump"], columns="method", values="chance")
        np.testing.assert_allclose(wide["combined"], (wide["lightgbm"] + wide["ready_made"]) / 2)

    def test_main_size_equals_the_practice_scoring(self, scored):
        old = evaluate.score_rows(ROWS, BLOCKS, {"lightgbm": model.jump_chance})
        new = scored.query("method == 'lightgbm' and jump == 0.3")
        assert new["chance"].tolist() == old["chance"].tolist()


def test_first_day_over_the_line_is_the_day_it_could_be_seen():
    days = pd.date_range("2021-06-01", periods=20)
    # Monday 7 June. Prices go up on the 10th, so two of three are high on the 11th.
    price = np.where(days >= "2021-06-10", 14.0, 10.0)
    prices = pd.DataFrame({"commodity_key": 1, "market_key": 1, "date_key": days, "price": price})
    rows = pd.DataFrame(
        {"commodity_key": 1, "market_key": 1, "date_key": pd.to_datetime(["2021-06-07"])}
    ).assign(base_price=10.0)
    assert final.days_until_jump(prices, rows).tolist() == [4]
    # Three reports must all be later than the Monday: here the 13th, 14th and 15th.
    late = rows.assign(date_key=pd.Timestamp("2021-06-12"))
    assert final.days_until_jump(prices, late).tolist() == [3]
    assert final.days_until_jump(prices, rows.assign(base_price=14.0)).isna().all()


def test_left_out_rows_are_counted_by_reason():
    mondays = pd.to_datetime([day for block in BLOCKS for day in block.mondays])
    rows = ROWS[ROWS["date_key"].isin(mondays)].copy()
    first = (rows["commodity_key"] == 1) & (rows["market_key"] == 1)
    rows.loc[rows.index[first][:3], "rise_14"] = np.nan
    rows = rows.drop(rows.index[first][3:5])
    pairs = ROWS[["commodity_key", "market_key"]].drop_duplicates()
    found = final.left_out(rows, BLOCKS, pairs)
    tomato = found.loc["tomato"]
    assert tomato["possible"] == 16
    assert (tomato["no_forecast"], tomato["unknown_outcome"], tomato["scored"]) == (2, 3, 11)
    assert found.loc["onion", "scored"] == 16


def test_alarm_table_counts_false_alarms_per_mandi_and_month():
    # One mandi, 12 Mondays, 3 alarms of which 1 is right.
    part = pd.DataFrame({"happened": [True] + [False] * 11, "chance": [0.9] * 3 + [0.1] * 9})
    part = part.assign(commodity="tomato", method="lightgbm", jump=0.3)
    found = final.alarms(part).loc[("tomato", "lightgbm")]
    assert found["precision"] == pytest.approx(1 / 3)
    assert found["recall"] == 1.0
    assert found["false_per_month"] == pytest.approx(2 / 12 * 365.25 / 12 / 7)


class TestReport:
    @pytest.fixture(scope="class")
    @classmethod
    def text(cls, scored):
        ranges = final.score_ranges(ROWS, BLOCKS, answers(), answers())
        # Days of warning need daily prices, which these rows do not have.
        days = pd.Series(3.0, index=scored.index)
        return final.final_text(
            final.Results(
                jumps=scored.assign(days_to_jump=days, state="Delhi"),
                ranges=ranges,
                left_out=final.left_out(
                    ROWS, BLOCKS, ROWS[["commodity_key", "market_key"]].drop_duplicates()
                ),
                sarimax_status=answers()["status"].value_counts(),
            ),
            [{"commit": "abcdef1234", "started": "2026-12-30", "finished": "x", "reason": None}],
            repeats=5,
        )

    def test_it_names_the_exact_code_and_the_number_of_runs(self, text):
        assert "abcdef1" in text and "run once" in text

    def test_every_planned_part_is_there(self, text):
        for heading in (
            "jumps over 20%",
            "jumps over 30%",
            "jumps over 40%",
            "quiet days",
            "Alarms",
            "Days of warning",
            "stated chance",
            "Price ranges",
            "Where the model does worse",
            "surely unseen by Chronos",
            "left out",
            "SARIMAX",
        ):
            assert heading in text, heading
        assert "nan" not in text.lower().split() and "None" not in text

    def test_a_second_run_is_stated(self, scored):
        runs = [
            {"commit": "aaaaaaaaa", "started": "x", "finished": "x", "reason": None},
            {"commit": "bbbbbbbbb", "started": "x", "finished": "x", "reason": "fixed a bug"},
        ]
        line = final.runs_text(runs)
        assert "2 times" in line and "fixed a bug" in line


def test_the_rehearsal_stays_in_the_practice_years():
    last = final.REHEARSAL[-1].mondays[-1]
    assert last + timedelta(days=28) < forecast.FINAL[0]
    assert set(final.REHEARSAL) <= set(forecast.blocks(*forecast.PRACTICE))


def test_practice_numbers_are_reported_from_the_saved_files(tmp_path, scored):
    old = scored.query("jump == 0.3 and method != 'combined'").drop(columns="jump")
    evaluate.write(old, tmp_path / "practice.parquet")
    ours = old[old["method"] == "lightgbm"]
    rain = pd.concat([ours, ours.assign(method="with_rain")])
    evaluate.write(rain, tmp_path / "practice_rain.parquet")
    evaluate.write(
        final.score_ranges(ROWS, BLOCKS, answers(), answers()),
        tmp_path / "practice_ranges.parquet",
    )
    text = final.practice_text(tmp_path, repeats=5)
    assert "Rain is not kept" in text and "0 of 1" in text
    assert final.LABELS["combined"] in text and final.LABELS["widened"] in text
