"""The main jump model: LightGBM, one model for every food and mandi."""

import lightgbm as lgb
import numpy as np
import pandas as pd

from mandiwatch.forecast import INPUTS, JUMP, RANGE

# Chosen on the practice years only: uv run python -m mandiwatch.evaluate --settings
LEAVES, TREES = 15, 200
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
) -> pd.Series:
    """The chance that the price jumps by more than `jump` within 14 days."""
    known = train[train["rise_14"].notna()]
    classifier = lgb.LGBMClassifier(
        n_estimators=trees,
        num_leaves=leaves,
        **SETTINGS,
    )
    classifier.fit(
        _inputs(known),
        known["rise_14"].astype(float) > jump,
        categorical_feature=["commodity_key"],
    )
    return pd.Series(classifier.predict_proba(_inputs(test))[:, 1], index=test.index)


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


def _inputs(rows: pd.DataFrame) -> pd.DataFrame:
    """LightGBM reads missing inputs as missing, so nothing is filled in."""
    return rows[INPUTS].astype(float).astype({"commodity_key": int})
