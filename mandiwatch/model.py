"""The main jump model: LightGBM, one model for every food and mandi."""

import lightgbm as lgb
import numpy as np
import pandas as pd

from mandiwatch.forecast import INPUTS, JUMP, RANGE

# Chosen on the practice years only: uv run python -m mandiwatch.evaluate --settings
LEAVES, TREES = 15, 200
DAYS_HELD_BACK = 365  # a whole year, so that every season counts
SETTINGS = {
    "learning_rate": 0.03,
    "min_child_samples": 200,  # small groups of days are mostly noise
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.7,
    "random_state": 1,
    "deterministic": True,
    "force_row_wise": True,
    "verbose": -1,
}


def jump_chance(
    train: pd.DataFrame,
    test: pd.DataFrame,
    jump: float = JUMP,
    leaves: int = LEAVES,
    trees: int = TREES,
    extra: tuple[str, ...] = (),
) -> pd.Series:
    """The chance that the price jumps by more than `jump` within 14 days.

    `extra` names inputs to use on top of INPUTS.
    """
    classifier = _learn(train, jump, leaves, trees, extra)
    return pd.Series(classifier.predict_proba(_inputs(test, extra))[:, 1], index=test.index)


def jump_reasons(train: pd.DataFrame, test: pd.DataFrame) -> pd.DataFrame:
    """How much each input raised or lowered the chance (SHAP values, in log-odds).

    `usual` is where the model starts before it looks at any input. Each row adds up to the
    log-odds of `jump_chance`.
    """
    classifier = _learn(train, JUMP, LEAVES, TREES, ())
    parts = classifier.predict_proba(_inputs(test), pred_contrib=True)
    return pd.DataFrame(parts, columns=[*INPUTS, "usual"], index=test.index)


def _learn(
    train: pd.DataFrame, jump: float, leaves: int, trees: int, extra: tuple[str, ...]
) -> lgb.LGBMClassifier:
    known = train[train["rise_14"].notna()]
    classifier = lgb.LGBMClassifier(
        n_estimators=trees,
        num_leaves=leaves,
        **SETTINGS,
    )
    return classifier.fit(
        _inputs(known, extra),
        known["rise_14"].astype(float) > jump,
        categorical_feature=["commodity_key"],
    )


def price_range(train: pd.DataFrame, test: pd.DataFrame, days: int) -> pd.DataFrame:
    """The price `days` ahead, in rupees per kg: 8 in 10 should end between `low` and `high`.

    Three models learn the 10%, 50% and 90% points of the price change. They do not know about
    each other, so their answers are put in order.
    """
    known = train[train[f"change_{days}"].notna()]
    # On a log scale, doubling and halving are the same size, and no price can go below 0.
    change = np.log1p(known[f"change_{days}"].astype(float))
    answers = [
        lgb.LGBMRegressor(
            objective="quantile", alpha=share, n_estimators=TREES, num_leaves=LEAVES, **SETTINGS
        )
        .fit(_inputs(known), change, categorical_feature=["commodity_key"])
        .predict(_inputs(test))
        for share in RANGE.values()
    ]
    prices = np.exp(np.sort(np.column_stack(answers), axis=1))
    found = pd.DataFrame(prices, columns=list(RANGE), index=test.index)
    return found.mul(test["base_price"].astype(float), axis=0)


def widened_range(train: pd.DataFrame, test: pd.DataFrame, days: int) -> pd.DataFrame:
    """`price_range`, made wider for each food by how much it recently missed.

    The latest year of training days is held back. A model that has not seen that year forecasts
    it, and the misses show how much wider the range must be to hold 8 in 10. Then a model that
    learned from every training day makes the real forecast. Ranges are never made narrower.

    If prices suddenly turned wild in the held-back year, the range comes out too wide: the final
    model has already learned some of that wildness.
    """
    first_held_back = train["date_key"].max() - pd.Timedelta(days=DAYS_HELD_BACK - 1)
    older = train[train["date_key"] < first_held_back - pd.Timedelta(days=days)]
    if older.empty:
        raise ValueError("Not enough history to hold back a year")
    held_back = train[(train["date_key"] >= first_held_back) & train[f"change_{days}"].notna()]
    tried = price_range(older, held_back, days)
    actual = held_back["base_price"].astype(float) * (1 + held_back[f"change_{days}"].astype(float))
    # On a log scale, so that cheap and costly days count the same. Inside the range is below 0.
    miss = np.maximum(np.log(tried["low"] / actual), np.log(actual / tried["high"]))
    share_inside = RANGE["high"] - RANGE["low"]
    needed = miss.groupby(held_back["commodity_key"]).quantile(share_inside).clip(lower=0)
    wider = np.exp(test["commodity_key"].map(needed).astype(float))
    if wider.isna().any():
        raise ValueError("Not enough history for every food")
    found = price_range(train, test, days)
    return found.assign(low=found["low"] / wider, high=found["high"] * wider)


def _inputs(rows: pd.DataFrame, extra: tuple[str, ...] = ()) -> pd.DataFrame:
    """LightGBM reads missing inputs as missing, so nothing is filled in."""
    return rows[[*INPUTS, *extra]].astype(float).astype({"commodity_key": int})
