"""The final test: every method on 2024 and 2025, once, after every choice was made.

Rehearse on three practice blocks as often as you like:
    uv run --group ready_made python -m mandiwatch.final --rehearse
The real run, only from committed code:
    uv run --group ready_made python -m mandiwatch.final --run
Write RESULTS.md again from the saved scores:
    uv run python -m mandiwatch.final --report
"""

import argparse
import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from mandiwatch import baselines, evaluate, forecast, model, ready_made, report, sarimax, scoring
from mandiwatch.config import DB_PATH, ROOT
from mandiwatch.sarimax import KEYS

FOLDER = evaluate.SAVED / "final"
REHEARSAL_FOLDER = evaluate.SAVED / "rehearsal"
REHEARSAL = forecast.blocks(*forecast.PRACTICE)[-3:]

# A missed jump is taken to cost twice as much as a false alarm. Fixed on the practice years.
ALARM = 1 / 3
PARTS = ("sarimax", "ready_made", "jumps", "ranges")
MONDAYS_A_MONTH = 365.25 / 12 / 7
FEWEST_JUMPS = 20  # with fewer, a score for one state says little

LABELS = {
    "rise": "Price rose in the last 14 days",
    "already_rising": "Price is above this week's average",
    "last_year": "Same date last year",
    "averages": "Month and mandi averages",
    "sarimax": "SARIMAX",
    "logistic": "Logistic regression",
    "ready_made": "Chronos-3 (ready-made)",
    "lightgbm": "**LightGBM (the main model)**",
    "combined": "Half LightGBM, half Chronos-3",
    "no_change": "Latest price stays",
    "past_changes": "Usual change this month",
    "widened": "**LightGBM, widened (the official range)**",
}
RANGE_LABELS = {"lightgbm": "LightGBM, not widened"}
# The two rise rules give a size, not a chance, so an alarm level means nothing for them.
CHANCES = ("averages", "last_year", "sarimax", "logistic", "ready_made", "lightgbm", "combined")


@dataclass(frozen=True)
class Results:
    jumps: pd.DataFrame
    ranges: pd.DataFrame
    left_out: pd.DataFrame
    sarimax_status: pd.Series


# --- When it may run -------------------------------------------------------------------------


def committed(folder: Path) -> str:
    """The id of the current commit. Refuses if any file differs from it."""

    def git(*words: str) -> str:
        return subprocess.run(
            ["git", *words], cwd=folder, check=True, capture_output=True, text=True
        ).stdout.strip()

    if git("status", "--porcelain"):
        raise RuntimeError("Commit every change first, so the result belongs to one exact version")
    return git("rev-parse", "HEAD")


def read_runs(folder: Path) -> list[dict]:
    path = folder / "runs.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _write_runs(folder: Path, runs: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "runs.json").write_text(json.dumps(runs, indent=2), encoding="utf-8")


def start_run(folder: Path, commit: str, again: str | None = None) -> None:
    """Write down that the test starts. Only an unfinished run of the same code may just go on."""
    runs = read_runs(folder)
    if runs and not runs[-1]["finished"] and runs[-1]["commit"] == commit:
        return
    if runs and not again:
        state = "already been run" if runs[-1]["finished"] else "already been started"
        raise RuntimeError(f"The final test has {state}. Give a reason with --again to repeat it")
    now = datetime.now().isoformat(timespec="minutes")
    runs.append({"commit": commit, "started": now, "finished": None, "reason": again})
    _write_runs(folder, runs)


def finish_run(folder: Path) -> None:
    runs = read_runs(folder)
    runs[-1]["finished"] = datetime.now().isoformat(timespec="minutes")
    _write_runs(folder, runs)


def saved(path: Path, make: Callable[[], pd.DataFrame]) -> pd.DataFrame:
    """Read the table if it is there, otherwise work it out and save it. A half-written file is
    never mistaken for a whole one."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        half = path.with_suffix(".part")
        evaluate.write(make(), half)
        half.replace(path)
    return evaluate.read(path)


def check_saved(folder: Path) -> None:
    """A report only reads. It must never quietly score the final period again."""
    missing = [name for name in PARTS if not (folder / f"{name}.parquet").exists()]
    if missing:
        raise FileNotFoundError(f"No saved {', '.join(missing)} in {folder}")


# --- Scoring ---------------------------------------------------------------------------------


def score_jumps(
    rows: pd.DataFrame,
    chosen: list[forecast.Block],
    sarimax_answers: pd.DataFrame,
    ready_answers: pd.DataFrame,
) -> pd.DataFrame:
    """Every method on the same rows, for a jump of 20%, 30% and 40%."""
    parts = []
    for jump in forecast.JUMPS:
        methods = {
            "rise": baselines.rise,
            "already_rising": baselines.already_rising,
            "last_year": partial(baselines.last_year, jump=jump),
            "averages": partial(baselines.averages, jump=jump),
            "sarimax": sarimax.as_method(sarimax_answers, jump),
            "logistic": partial(baselines.logistic, jump=jump),
            "ready_made": sarimax.as_method(ready_answers, jump),
            "lightgbm": partial(model.jump_chance, jump=jump),
        }
        parts.append(evaluate.score_rows(rows, chosen, methods, jump).assign(jump=jump))
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    return with_combined(pd.concat(parts, ignore_index=True)).merge(names, on="commodity_key")


def with_combined(scored: pd.DataFrame) -> pd.DataFrame:
    """Add the half-and-half mix. Its weights were fixed before the final test, never tuned."""
    keys = [*KEYS, "jump"]
    first, second = (scored[scored["method"] == name] for name in ("lightgbm", "ready_made"))
    other = first[keys].merge(second[[*keys, "chance"]], on=keys, how="left")["chance"]
    mix = first.assign(method="combined", chance=(first["chance"] + other.to_numpy()) / 2)
    return pd.concat([scored, mix], ignore_index=True)


def score_ranges(
    rows: pd.DataFrame,
    chosen: list[forecast.Block],
    sarimax_answers: pd.DataFrame,
    ready_answers: pd.DataFrame,
) -> pd.DataFrame:
    methods = {
        "no_change": baselines.no_change,
        "past_changes": baselines.past_changes,
        "sarimax": sarimax.as_range(sarimax_answers),
        "ready_made": sarimax.as_range(ready_answers),
        "lightgbm": model.price_range,
        "widened": model.widened_range,
    }
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    return evaluate.score_ranges(rows, chosen, methods).merge(names, on="commodity_key")


def days_until_jump(
    prices: pd.DataFrame, rows: pd.DataFrame, jump: float = forecast.JUMP
) -> pd.Series:
    """Days from the Monday to the first report that completes a jump. Missing if none does."""
    pair = ["commodity_key", "market_key"]
    threes = {}
    for key, part in prices.groupby(pair):
        part = part.sort_values("date_key")
        middle = part["price"].astype(float).rolling(3).median()
        threes[key] = pd.DataFrame(
            {"first": part["date_key"].shift(2), "last": part["date_key"], "middle": middle}
        ).dropna()
    found = []
    for row in rows.itertuples():
        three = threes[(row.commodity_key, row.market_key)]
        seen = three[
            (three["first"] > row.date_key)
            & (three["last"] <= row.date_key + pd.Timedelta(days=14))
            & (three["middle"] / row.base_price - 1 > jump)
        ]
        found.append((seen["last"].min() - row.date_key).days if len(seen) else np.nan)
    return pd.Series(found, index=rows.index, dtype=float)


def add_details(
    scored: pd.DataFrame, rows: pd.DataFrame, prices: pd.DataFrame, states: pd.DataFrame
) -> pd.DataFrame:
    """Add the state, and for each 30% jump the days until it could be seen."""
    keys = scored.query("jump == @forecast.JUMP and happened")[KEYS].drop_duplicates()
    jumped = keys.merge(rows[[*KEYS, "base_price"]], on=KEYS)
    jumped = jumped.assign(days_to_jump=days_until_jump(prices, jumped))
    if jumped["days_to_jump"].isna().any():
        raise ValueError("A jump has no first day, so the two definitions disagree")
    places = rows[["market_key", "state_key"]].drop_duplicates().merge(states, on="state_key")
    return scored.merge(jumped[[*KEYS, "days_to_jump"]], on=KEYS, how="left").merge(
        places[["market_key", "state"]], on="market_key"
    )


def left_out(rows: pd.DataFrame, chosen: list[forecast.Block], pairs: pd.DataFrame) -> pd.DataFrame:
    """Per food, how many mandi-Mondays could be scored, and why the others were not."""
    mondays = pd.to_datetime([day for block in chosen for day in block.mondays])
    here = rows[rows["date_key"].isin(mondays)]
    names = rows[["commodity_key", "commodity"]].drop_duplicates()
    found = {}
    for food in names.sort_values("commodity_key").itertuples():
        part = here[here["commodity_key"] == food.commodity_key]
        known = part[part["rise_14"].notna()]
        mandis = int((pairs["commodity_key"] == food.commodity_key).sum())
        possible = mandis * len(mondays)
        found[food.commodity] = {
            "possible": possible,
            "no_forecast": possible - len(part),
            "unknown_outcome": len(part) - len(known),
            "scored": len(known),
            "mandis": mandis,
            "mandis_scored": known["market_key"].nunique(),
        }
    return pd.DataFrame.from_dict(found, orient="index")


def alarms(scored: pd.DataFrame) -> pd.DataFrame:
    """What happens if every chance of one in three or more is an alarm."""
    found = {}
    for key, part in scored.groupby(["commodity", "method"], sort=False):
        scores = scoring.jump_scores(part["happened"], part["chance"], ALARM)
        false = int(((part["chance"] >= ALARM) & ~part["happened"]).sum())
        found[key] = scores | {"false_per_month": false / len(part) * MONDAYS_A_MONTH}
    return pd.DataFrame.from_dict(found, orient="index")


# --- Report ----------------------------------------------------------------------------------


def final_text(results: Results, runs: list[dict], repeats: int = 1000) -> str:
    """Everything the plan promised to report, whether it flatters the model or not."""
    jumps = results.jumps
    main = jumps[jumps["jump"] == forecast.JUMP]
    mondays = main["date_key"]
    parts = [
        "### Final test: the period no model had seen",
        runs_text(runs),
        f"{mondays.nunique()} Mondays, {mondays.min():%d %b %Y} to {mondays.max():%d %b %Y}."
        " Every method is scored on the same rows. The numbers in brackets are 90% ranges, from"
        " drawing the 4-week blocks again at random"
        f" {repeats:,} times. PR-AUC goes from 0 to 1, higher is better, and guessing scores the"
        " share of rows with a jump.",
    ]
    for jump in (forecast.JUMP, *(size for size in forecast.JUMPS if size != forecast.JUMP)):
        sized = jumps[jumps["jump"] == jump]
        for days, part in (("all days", sized), ("quiet days", sized[sized["quiet"]])):
            parts += [
                f"#### PR-AUC for jumps over {jump:.0%}, {days}",
                pr_auc_table(part, repeats),
            ]
    parts += [
        "A day is quiet if the latest price is under 10% above the week's average, so no rise has"
        " clearly begun.",
        "#### LightGBM's lead over each other method, jumps over 30%",
        "In PR-AUC. If the range goes across 0, the lead may be luck.",
        lead_table(main, repeats),
        "#### Alarms, if a chance of 1 in 3 or more is an alarm",
        alarm_table(main),
        "#### Days of warning",
        "From the Monday to the first day the jump could be seen, for the jumps that were caught.",
        warning_table(main),
        "#### The stated chance against what happened",
        calibration_table(main),
        "#### Price ranges",
        "8 in 10 prices should fall inside. The range score is the width plus ten times each miss,"
        " in rupees per kg. Lower is better.",
        range_table(results.ranges, repeats),
        "#### Where the model does worse",
        "PR-AUC for jumps over 30%, by half-year.",
        half_year_table(main),
        states_text(main),
        "#### The part surely unseen by Chronos-3",
        "Its makers say it saw no data after"
        f" {ready_made.SAW_DATA_UNTIL:%d %b %Y}. Only later Mondays are a fair test of it.",
        unseen_table(main, repeats),
        "#### Rows left out",
        left_out_table(results.left_out),
        "#### SARIMAX fits",
        sarimax_text(results.sarimax_status),
    ]
    return "\n\n".join(parts)


def practice_text(folder: Path, repeats: int = 1000) -> str:
    """The numbers every choice was made on. They flatter the model a little for that reason."""
    scored = evaluate.read(folder / "practice.parquet").assign(jump=forecast.JUMP)
    scored = with_combined(scored)
    quiet = scored[scored["quiet"]]
    rain = evaluate.read(folder / "practice_rain.parquet")
    gain, kept = evaluate.is_kept(rain, "lightgbm", "with_rain")
    by_food = evaluate.summary(rain, ["commodity"])
    rain_rows = [
        [food, _score(by_food.loc[(food,), "lightgbm"]), _score(by_food.loc[(food,), "with_rain"])]
        + [f"{int((gain.loc[food] > 0).sum())} of {gain.shape[1]}"]
        for food in _foods(rain)
    ]
    return "\n\n".join(
        [
            "### Practice: 2020 to 2023, where every choice was made",
            "These scores flatter the models a little, because the choices were made on them."
            " PR-AUC for jumps over 30%, with 90% ranges.",
            "#### Practice, all days",
            pr_auc_table(scored, repeats),
            "#### Practice, quiet days",
            pr_auc_table(quiet, repeats),
            "#### Practice, price ranges",
            range_table(evaluate.read(folder / "practice_ranges.parquet"), repeats),
            "#### Practice, does rain at the mandi help?",
            f"Rain is {'kept' if kept else 'not kept'}. The rule, fixed before the test: two foods"
            " must each gain in three of the four years.",
            _markdown(["Food", "Without rain", "With rain", "Years with a gain"], rain_rows),
        ]
    )


def runs_text(runs: list[dict]) -> str:
    last = runs[-1]
    code = f"Code version `{last['commit'][:7]}`, started {last['started']}."
    if len(runs) == 1:
        return f"This test was run once. {code}"
    reasons = "; ".join(run["reason"] for run in runs[1:])
    return f"**This test was started {len(runs)} times.** Reasons to repeat it: {reasons}. {code}"


def pr_auc_table(scored: pd.DataFrame, repeats: int) -> str:
    foods = _foods(scored)
    of_food = {food: scored[scored["commodity"] == food] for food in foods}
    guess = ["Guessing"]
    for food in foods:
        part = of_food[food].drop_duplicates(KEYS)
        guess.append(f"{_score(part['happened'].mean())} ({len(part):,} rows)")
    lines = [guess]
    for method in _methods(scored):
        line = [LABELS[method]]
        for food in foods:
            part = of_food[food].query("method == @method")[["block", "happened", "chance"]]
            line.append(_with_range(_pr_auc(part), scoring.block_range(part, _pr_auc, repeats)))
        lines.append(line)
    return _markdown(["Method", *foods], lines)


def lead_table(scored: pd.DataFrame, repeats: int) -> str:
    lines = []
    for days, rows in (("all", scored), ("quiet", scored[scored["quiet"]])):
        for method in _methods(scored):
            if method == "lightgbm":
                continue
            line = [days, LABELS[method]]
            for food in _foods(scored):
                part = rows[rows["commodity"] == food]
                lead = scoring.gap(part, "lightgbm", method, repeats)
                line.append(_with_range(lead["gap"], (lead["low"], lead["high"]), sign="+"))
            lines.append(line)
    return _markdown(["Days", "Against", *_foods(scored)], lines)


def alarm_table(scored: pd.DataFrame) -> str:
    found = alarms(scored)
    lines = [
        [
            food,
            LABELS[method],
            f"{found.loc[(food, method), 'jumps']:,.0f}",
            f"{found.loc[(food, method), 'alarms']:,.0f}",
            _percent(found.loc[(food, method), "precision"]),
            _percent(found.loc[(food, method), "recall"]),
            f"{found.loc[(food, method), 'false_per_month']:.2f}",
        ]
        for food in _foods(scored)
        for method in _methods(scored)
        if method in CHANCES
    ]
    headers = ["Food", "Method", "Jumps", "Alarms", "Alarms that were right", "Jumps caught"]
    return _markdown([*headers, "False alarms per mandi per month"], lines)


def warning_table(scored: pd.DataFrame) -> str:
    lines = []
    for food in _foods(scored):
        for method in ("lightgbm", "combined"):
            part = scored.query("commodity == @food and method == @method and happened")
            caught = part.loc[part["chance"] >= ALARM, "days_to_jump"]
            numbers = [f"{caught.quantile(q):.0f}" for q in (0.25, 0.5, 0.75)]
            shown = numbers if len(caught) else ["not known"] * 3
            lines.append([food, LABELS[method], f"{len(caught):,}", *shown])
    headers = ["Food", "Method", "Jumps caught", "A quarter within", "Half within"]
    return _markdown([*headers, "Three quarters within"], lines)


def calibration_table(scored: pd.DataFrame) -> str:
    lines = []
    for method in ("lightgbm", "ready_made", "combined"):
        for food in _foods(scored):
            part = scored.query("commodity == @food and method == @method")
            for band in scoring.calibration(part["happened"], part["chance"]).itertuples():
                low = max(band.Index.left, 0)
                name = f"{low:.0%} to {band.Index.right:.0%}"
                numbers = [f"{band.rows:,}", _percent(band.said), _percent(band.happened)]
                lines.append([LABELS[method], food, name, *numbers])
    return _markdown(["Method", "Food", "Chance", "Rows", "Said", "Happened"], lines)


def range_table(scored: pd.DataFrame, repeats: int) -> str:
    lines = []
    for food in _foods(scored):
        for days in forecast.HORIZONS:
            for method in _methods(scored):
                part = scored.query("commodity == @food and days == @days and method == @method")
                scores = scoring.range_scores(part["actual"], part)
                inside = part[["block"]].assign(
                    inside=(part["actual"] >= part["low"]) & (part["actual"] <= part["high"])
                )
                low, high = scoring.block_range(inside, lambda x: x["inside"].mean(), repeats)
                lines.append(
                    [
                        food,
                        str(days),
                        RANGE_LABELS.get(method, LABELS[method]),
                        f"{scores['rows']:,}",
                        f"{_percent(scores['inside'])} ({_percent(low)} to {_percent(high)})",
                        f"{scores['average_error']:.2f}",
                        f"{scores['width']:.1f}",
                        f"{scores['range_score']:.1f}",
                    ]
                )
    headers = ["Food", "Days ahead", "Method", "Rows", "Inside", "Average miss of the middle"]
    return _markdown([*headers, "Width", "Range score"], lines)


def half_year_table(scored: pd.DataFrame) -> str:
    shown = ("averages", "logistic", "lightgbm", "combined")
    half = scored["date_key"].dt.year.astype(str) + scored["date_key"].dt.month.map(
        lambda month: " Jan to Jun" if month <= 6 else " Jul to Dec"
    )
    lines = []
    for food in _foods(scored):
        for name, rows in scored[scored["commodity"] == food].groupby(half):
            one = rows[rows["method"] == "lightgbm"]
            scores = [_score(_pr_auc(rows[rows["method"] == method])) for method in shown]
            lines.append([food, name, f"{len(one):,}", _score(one["happened"].mean()), *scores])
    headers = ["Food", "Half-year", "Rows", "Guessing", *(LABELS[method] for method in shown)]
    return _markdown(headers, lines)


def states_text(scored: pd.DataFrame) -> str:
    """States where a table of averages would have done better than the model."""
    lines = []
    for food in _foods(scored):
        compared, worse = 0, []
        for state, rows in scored[scored["commodity"] == food].groupby("state"):
            ours, simple = (rows[rows["method"] == name] for name in ("lightgbm", "averages"))
            if ours["happened"].sum() < FEWEST_JUMPS:
                continue
            compared += 1
            if _pr_auc(ours) < _pr_auc(simple):
                worse.append(f"{state} ({_score(_pr_auc(ours))} against {_score(_pr_auc(simple))})")
        lines.append(
            [food, str(compared), ", ".join(worse) or ("no state" if compared else "too few jumps")]
        )
    intro = f"States where the averages beat LightGBM, among states with {FEWEST_JUMPS} jump rows."
    return f"{intro}\n\n" + _markdown(["Food", "States compared", "Averages did better in"], lines)


def unseen_table(scored: pd.DataFrame, repeats: int) -> str:
    later = scored[scored["date_key"] > ready_made.SAW_DATA_UNTIL]
    if later.empty:
        return "No Monday is late enough."
    note = f"{later['date_key'].nunique()} Mondays, so this is a hint and not proof."
    shown = later[later["method"].isin(["averages", "lightgbm", "ready_made", "combined"])]
    quiet = shown[shown["quiet"]]
    return "\n\n".join(
        [note, "All days:", pr_auc_table(shown, repeats), "Quiet:", pr_auc_table(quiet, repeats)]
    )


def left_out_table(found: pd.DataFrame) -> str:
    lines = [
        [
            row.Index,
            f"{row.possible:,}",
            f"{row.no_forecast:,}",
            f"{row.unknown_outcome:,}",
            f"{row.scored:,}",
            f"{row.mandis_scored} of {row.mandis}",
        ]
        for row in found.itertuples()
    ]
    headers = ["Food", "Mandi-Mondays possible", "Under 3 reports that week, so no forecast"]
    headers += ["Under 6 reports in the next 14 days, so no outcome", "Scored", "Mandis scored"]
    return _markdown(headers, lines)


def sarimax_text(status: pd.Series) -> str:
    names = {
        "ok": "settled",
        "not_converged": "did not settle but were used",
        "failed": "failed, so the averages were used",
        "too_few_prices": "had too few prices, so the averages were used",
    }
    counts = ", ".join(f"{status.get(key, 0):,} {name}" for key, name in names.items())
    return f"Of {status.sum():,} forecasts: {counts}."


def _pr_auc(part: pd.DataFrame) -> float | None:
    return scoring.jump_scores(part["happened"], part["chance"], ALARM)["pr_auc"]


def _foods(scored: pd.DataFrame) -> list[str]:
    names = scored[["commodity_key", "commodity"]].drop_duplicates()
    return names.sort_values("commodity_key")["commodity"].tolist()


def _methods(scored: pd.DataFrame) -> list[str]:
    there = set(scored["method"])
    return [name for name in LABELS if name in there]


def _score(value: float | None) -> str:
    return "not known" if value is None or pd.isna(value) else f"{value:.3f}"


def _percent(value: float | None) -> str:
    return "not known" if value is None or pd.isna(value) else f"{value:.0%}"


def _with_range(value: float | None, found: tuple, sign: str = "") -> str:
    if value is None or found[0] is None:
        return "not known"
    return f"{value:{sign}.3f} ({found[0]:{sign}.3f} to {found[1]:{sign}.3f})"


def _markdown(headers: list[str], lines: list[list[str]]) -> str:
    table = [headers, ["---"] * len(headers), *lines]
    return "\n".join(f"| {' | '.join(line)} |" for line in table)


# --- Running ---------------------------------------------------------------------------------


def measure(
    con: duckdb.DuckDBPyConnection, folder: Path, chosen: list[forecast.Block], load_ready_made
) -> Results:
    """Score everything. Each finished part is saved, so a stopped run can go on."""
    rows, prices = forecast.load_rows(con), forecast.load_prices(con)
    pairs = con.sql("SELECT commodity_key, market_key FROM forecast_mandi").df()
    states = con.sql("SELECT state_key, state_name AS state FROM dim_state").df()
    mondays = pd.to_datetime([day for block in chosen for day in block.mondays])
    asked = rows[rows["date_key"].isin(mondays) & rows["rise_14"].notna()]
    classic = saved(folder / "sarimax.parquet", lambda: sarimax.forecast_all(prices, rows, chosen))
    print("SARIMAX is ready", flush=True)
    ready = saved(
        folder / "ready_made.parquet",
        lambda: ready_made.forecast(load_ready_made(), prices, asked),
    )
    print("Chronos-3 is ready", flush=True)
    jumps = saved(
        folder / "jumps.parquet",
        lambda: add_details(score_jumps(rows, chosen, classic, ready), rows, prices, states),
    )
    print("The jump chances are scored", flush=True)
    ranges = saved(folder / "ranges.parquet", lambda: score_ranges(rows, chosen, classic, ready))
    print("The price ranges are scored", flush=True)
    used = asked[KEYS].merge(classic[[*KEYS, "status"]], on=KEYS)
    return Results(jumps, ranges, left_out(rows, chosen, pairs), used["status"].value_counts())


def main() -> None:
    parser = argparse.ArgumentParser(description="The final test on 2024 and 2025")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--rehearse", action="store_true", help="try it on three practice blocks")
    what.add_argument("--run", action="store_true", help="the real test, from committed code only")
    what.add_argument("--report", action="store_true", help="write RESULTS.md from saved scores")
    parser.add_argument("--again", metavar="REASON", help="why a run test must be repeated")
    options = parser.parse_args()
    if options.run:
        commit = committed(ROOT)
        start_run(FOLDER, commit, options.again)
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        if options.rehearse:
            results = measure(con, REHEARSAL_FOLDER, REHEARSAL, ready_made.load)
            pretend = {"commit": "rehearsal", "started": "on practice data", "reason": None}
            text = f"# REHEARSAL ON PRACTICE DATA\n\n{final_text(results, [pretend])}\n"
            (REHEARSAL_FOLDER / "report.md").write_text(text, encoding="utf-8", newline="\n")
            return
        parts = [practice_text(evaluate.SAVED)]
        runs = read_runs(FOLDER)
        if options.run or (runs and runs[-1]["finished"]):
            folder = FOLDER / runs[-1]["commit"]
            if options.report:
                check_saved(folder)
            results = measure(con, folder, forecast.blocks(*forecast.FINAL), ready_made.load)
            if options.run:
                # The scores are final now, even if writing the report goes wrong.
                finish_run(FOLDER)
                runs = read_runs(FOLDER)
            parts.insert(0, final_text(results, runs))
        else:
            parts.insert(0, "### Final test\n\nNot run yet.")
    report.write_stage3("\n\n".join(parts), ROOT / "RESULTS.md")


if __name__ == "__main__":
    main()
