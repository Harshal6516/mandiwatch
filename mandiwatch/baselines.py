"""Simple rules. A model is only worth using if it beats them.

Each rule takes the training rows and the rows to forecast, and gives one number per row. A higher
number means a jump is more likely.
"""

import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from mandiwatch.forecast import INPUTS, JUMP, RANGE

MANDI = ["commodity_key", "market_key"]


def rise(train: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
    """How much the mandi price rose over the last 14 days. Unknown counts as no change."""
    return test["change_since_14"].astype(float).fillna(0.0)


def already_rising(train: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
    """How far the latest price is above this week's average. Unknown counts as no change."""
    return test["latest_against_week"].astype(float).fillna(0.0)


def last_year(train: pd.DataFrame, test: pd.DataFrame, jump: float = JUMP) -> pd.Series:
    """The share of days within 7 days of the same date last year that a jump followed."""
    known = _known(train, jump)
    # 364 days is 52 whole weeks, so the day of the week matches.
    nearby = [
        test[[*MANDI, "date_key"]].assign(
            row=range(len(test)), date_key=test["date_key"] - pd.Timedelta(days=364 + shift)
        )
        for shift in range(-7, 8)
    ]
    found = pd.concat(nearby).merge(known, on=[*MANDI, "date_key"])
    share = pd.Series(range(len(test)), index=test.index).map(found.groupby("row")["jump"].mean())
    return share.fillna(_food_average(known, test))


def averages(train: pd.DataFrame, test: pd.DataFrame, jump: float = JUMP) -> pd.Series:
    """How often this food jumps in this month, times how jumpy this mandi is for the food."""
    known = _known(train, jump)
    usual = _food_average(known, test)
    by_month = _lookup(
        known.groupby(["commodity_key", known["date_key"].dt.month])["jump"].mean(),
        zip(test["commodity_key"], test["date_key"].dt.month, strict=True),
        test,
    ).fillna(usual)
    by_mandi = _lookup(
        known.groupby(MANDI)["jump"].mean(),
        zip(test["commodity_key"], test["market_key"], strict=True),
        test,
    ).fillna(usual)
    jumpiness = (by_mandi / usual).where(usual > 0, 0.0)
    return (by_month * jumpiness).clip(upper=1.0)


def logistic(train: pd.DataFrame, test: pd.DataFrame, jump: float = JUMP) -> pd.Series:
    """Logistic regression, one per food: each input gets a weight, and the weights add up.

    It sees the same inputs as LightGBM, plus the mandi. The month replaces the day of the year,
    because a straight line from January to December cannot describe a season.
    """
    numbers = [name for name in INPUTS if name not in ("commodity_key", "day_of_year")]

    def inputs(rows: pd.DataFrame) -> pd.DataFrame:
        return (
            rows[numbers]
            .astype(float)
            .assign(month=rows["date_key"].dt.month, market_key=rows["market_key"])
        )

    known = train[train["rise_14"].notna()]
    parts = []
    for food, rows in test.groupby("commodity_key"):
        learn = known[known["commodity_key"] == food]
        columns = make_column_transformer(
            (
                make_pipeline(
                    SimpleImputer(strategy="median", add_indicator=True), StandardScaler()
                ),
                numbers,
            ),
            (OneHotEncoder(handle_unknown="ignore"), ["month", "market_key"]),
        )
        fitted = make_pipeline(columns, LogisticRegression(max_iter=2000)).fit(
            inputs(learn), learn["rise_14"].astype(float) > jump
        )
        parts.append(pd.Series(fitted.predict_proba(inputs(rows))[:, 1], index=rows.index))
    return pd.concat(parts).reindex(test.index)


def no_change(train: pd.DataFrame, test: pd.DataFrame, days: int) -> pd.DataFrame:
    """The latest price stays. The range is how far this food moved from it before."""
    known = train[train[f"change_{days}"].notna()]
    moved = (1 + known[f"change_{days}"].astype(float)) / _latest(known)
    usual = _points(moved, [known["commodity_key"]]).reindex(test["commodity_key"])
    usual = usual.set_index(test.index).assign(middle=1.0)
    usual["low"], usual["high"] = usual["low"].clip(upper=1), usual["high"].clip(lower=1)
    return usual.mul(_latest(test) * test["base_price"].astype(float), axis=0)


def past_changes(train: pd.DataFrame, test: pd.DataFrame, days: int) -> pd.DataFrame:
    """What this food's price usually did in this month, on top of the week's average."""
    known = train[train[f"change_{days}"].notna()]
    moved = 1 + known[f"change_{days}"].astype(float)
    by_month = _points(moved, [known["commodity_key"], known["date_key"].dt.month])
    keys = pd.MultiIndex.from_arrays([test["commodity_key"], test["date_key"].dt.month])
    usual = by_month.reindex(keys).set_index(test.index)
    return usual.mul(test["base_price"].astype(float), axis=0)


RULES = {
    "rise": rise,
    "already_rising": already_rising,
    "last_year": last_year,
    "averages": averages,
}


def _known(train: pd.DataFrame, jump: float) -> pd.DataFrame:
    """Training days with a known outcome. An unknown one is not the same as no jump."""
    known = train[train["rise_14"].notna()]
    return known[[*MANDI, "date_key"]].assign(jump=known["rise_14"].astype(float) > jump)


def _latest(rows: pd.DataFrame) -> pd.Series:
    """The latest price as a share of the week's average. Unknown counts as the average."""
    return 1 + rows["latest_against_week"].astype(float).fillna(0.0)


def _points(moved: pd.Series, by: list[pd.Series]) -> pd.DataFrame:
    """The 10%, 50% and 90% points of past moves in each group."""
    found = moved.groupby(by).quantile(list(RANGE.values())).unstack()
    return found.set_axis(list(RANGE), axis=1)


def _food_average(known: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
    return test["commodity_key"].map(known.groupby("commodity_key")["jump"].mean()).astype(float)


def _lookup(table: pd.Series, keys, test: pd.DataFrame) -> pd.Series:
    return pd.Series(table.reindex(list(keys)).to_numpy(dtype=float), index=test.index)
