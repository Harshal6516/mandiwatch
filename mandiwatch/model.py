"""The main jump model: LightGBM, one model for every food and mandi."""

import lightgbm as lgb
import pandas as pd

from mandiwatch.forecast import INPUTS, JUMP

# Chosen on the practice years only: uv run python -m mandiwatch.evaluate --settings
LEAVES, TREES = 15, 200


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
        learning_rate=0.03,
        min_child_samples=200,  # small groups of days are mostly noise
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.7,
        random_state=1,
        deterministic=True,
        force_row_wise=True,
        verbose=-1,
    )
    classifier.fit(
        _inputs(known),
        known["rise_14"].astype(float) > jump,
        categorical_feature=["commodity_key"],
    )
    return pd.Series(classifier.predict_proba(_inputs(test))[:, 1], index=test.index)


def _inputs(rows: pd.DataFrame) -> pd.DataFrame:
    """LightGBM reads missing inputs as missing, so nothing is filled in."""
    return rows[INPUTS].astype(float).astype({"commodity_key": int})
