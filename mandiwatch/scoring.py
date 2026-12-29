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
