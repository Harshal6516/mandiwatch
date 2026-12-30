"""Mark the jump warnings. Every method goes through the same functions."""

from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score


def jump_scores(happened: Sequence, chance: Sequence, alarm_level: float) -> dict:
    """PR-AUC, and precision and recall if a chance of `alarm_level` or more is an alarm.

    A score that cannot be worked out, such as PR-AUC without any jump, is None and never 0 or 1.
    """
    happened = np.asarray(happened, dtype=bool)
    chance = np.asarray(chance, dtype=float)
    if np.isnan(chance).any():
        raise ValueError("Every row needs a chance")
    alarm = chance >= alarm_level
    jumps, alarms, caught = int(happened.sum()), int(alarm.sum()), int((alarm & happened).sum())
    return {
        "rows": len(happened),
        "jumps": jumps,
        "jump_share": jumps / len(happened) if len(happened) else None,
        "pr_auc": float(average_precision_score(happened, chance)) if jumps else None,
        "alarms": alarms,
        "precision": caught / alarms if alarms else None,
        "recall": caught / jumps if jumps else None,
    }


def range_scores(actual: Sequence, ranges: pd.DataFrame) -> dict:
    """How often prices fall inside `low` to `high`, and how far off `middle` is.

    `range_score` is the width plus ten times each miss, on average. Lower is better: it punishes
    both ranges that are too wide to be useful and ranges that miss. Ten is the fair weight for a
    range that should hold 8 in 10.
    """
    actual = np.asarray(actual, dtype=float)
    low, middle, high = (ranges[name].to_numpy(dtype=float) for name in ("low", "middle", "high"))
    if np.isnan([actual, low, middle, high]).any():
        raise ValueError("Every row needs a later price and a whole range")
    missed = np.maximum(low - actual, 0) + np.maximum(actual - high, 0)
    return {
        "rows": len(actual),
        "inside": float((missed == 0).mean()),
        "below": float((actual < low).mean()),
        "above": float((actual > high).mean()),
        "average_error": float(np.abs(actual - middle).mean()),
        "width": float((high - low).mean()),
        "range_score": float((high - low + 10 * missed).mean()),
    }


def block_range(
    rows: pd.DataFrame,
    score: Callable[[pd.DataFrame], float | None],
    repeats: int = 1000,
    seed: int = 1,
) -> tuple[float | None, float | None]:
    """The middle 90% of a score when whole blocks are drawn again at random.

    Neighbouring weeks and mandis move together, so drawing single rows would look too certain.
    """
    parts = [part for _, part in rows.groupby("block")]
    rng = np.random.default_rng(seed)
    scores = []
    for _ in range(repeats):
        drawn = rng.integers(len(parts), size=len(parts))
        value = score(pd.concat([parts[number] for number in drawn]))
        if value is not None:
            scores.append(value)
    if not scores:
        return None, None
    low, high = np.quantile(scores, [0.05, 0.95])
    return float(low), float(high)


def gap(scored: pd.DataFrame, first: str, second: str, repeats: int = 1000) -> dict:
    """How much higher the PR-AUC of one method is than another's, with its 90% range.

    If the range holds 0, the lead may be luck.
    """
    keys = ["commodity_key", "market_key", "date_key", "block", "happened"]
    pairs = scored[scored["method"].isin([first, second])].pivot(
        index=keys, columns="method", values="chance"
    )

    def lead(part: pd.DataFrame) -> float | None:
        if not part["happened"].any():
            return None
        return float(
            average_precision_score(part["happened"], part[first])
            - average_precision_score(part["happened"], part[second])
        )

    pairs = pairs.reset_index()
    low, high = block_range(pairs, lead, repeats)
    return {"gap": lead(pairs), "low": low, "high": high}


def calibration(happened: Sequence, chance: Sequence) -> pd.DataFrame:
    """The stated chance next to how often a jump really followed, in bands of the chance."""
    frame = pd.DataFrame({"happened": np.asarray(happened, dtype=float), "said": chance})
    bands = pd.cut(frame["said"], [0, 0.05, 0.1, 0.2, 1 / 3, 0.5, 0.7, 1], include_lowest=True)
    return frame.groupby(bands, observed=True).agg(
        rows=("said", "size"), said=("said", "mean"), happened=("happened", "mean")
    )
