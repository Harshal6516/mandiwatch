"""Chronos-3: a forecasting model that Amazon already trained on many other time series.

It is used as it comes and learns nothing from our data. It is only a comparison, so its packages
are kept apart: uv run --group ready_made python -m mandiwatch.evaluate --ready-made
"""

import numpy as np
import pandas as pd

from mandiwatch.forecast import HORIZONS, JUMPS, RANGE, chance_name
from mandiwatch.sarimax import KEYS

MODEL = "amazon/chronos-3-small"
VERSION = "970fce788f2d59b637d65c748afc6e6ee580a14c"
# Its makers say it has seen no data after this day, so earlier results may flatter it.
SAW_DATA_UNTIL = pd.Timestamp("2025-01-15")
DAYS_OF_PRICES = 3 * 365


def load():
    """Load the model on the processor. The first use downloads 311 MB."""
    from chronos import Chronos3Pipeline

    return Chronos3Pipeline.from_pretrained(MODEL, revision=VERSION, device_map="cpu")


def chance_above(limit: float, values, levels) -> float:
    """The chance of ending above `limit`, if a share `levels` of futures stays under `values`."""
    return 1 - float(np.interp(limit, np.maximum.accumulate(values), levels))


def forecast(pipeline, prices: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """The chance of a jump and the price ranges for every row. `rows` needs KEYS and base_price.

    The model lets series that are sent together share information. So each Monday is sent on its
    own: otherwise a later week could give away what happened after an earlier one.
    """
    pair = ["commodity_key", "market_key"]
    daily = {key: _daily(part) for key, part in prices.groupby(pair)}
    levels = np.asarray(pipeline.quantiles, dtype=float)
    answers = []
    for monday, today in rows.groupby("date_key"):
        first = monday - pd.Timedelta(days=DAYS_OF_PRICES - 1)
        known = [
            _until(daily[key].loc[first:monday], monday)
            for key in zip(today["commodity_key"], today["market_key"], strict=True)
        ]
        options = {"batch_size": len(known), "snap_integers": False}
        # Three later reports are complete on day 3 at the earliest. Steps count from 0.
        highest = pipeline.predict(
            [series["middle"].to_numpy(copy=True) for series in known],
            prediction_length=14,
            aggregation="max",
            aggregation_indices=range(2, 14),
            **options,
        )
        path = pipeline.predict(
            [series["price"].to_numpy(copy=True) for series in known],
            prediction_length=max(HORIZONS),
            **options,
        )
        for row, peak, future in zip(today.itertuples(), highest, path, strict=True):
            answer = {name: getattr(row, name) for name in KEYS}
            for jump in JUMPS:
                limit = row.base_price * (1 + jump)
                answer[chance_name(jump)] = chance_above(limit, np.asarray(peak)[0, :, 0], levels)
            for days in HORIZONS:
                # The outcome is the middle price of 3 days, so read the middle day.
                values = np.maximum.accumulate(np.asarray(future)[0, :, days - 2])
                for name, share in RANGE.items():
                    price = float(np.interp(share, levels, values))
                    answer[f"{name}_{days}"] = price / row.base_price - 1
            answers.append(answer)
    return pd.DataFrame(answers)


def _daily(part: pd.DataFrame) -> pd.DataFrame:
    """One row per day: the price, and the middle of the last three reports on report days."""
    price = part.set_index("date_key")["price"].sort_index()
    return pd.DataFrame({"price": price, "middle": price.rolling(3).median()}).asfreq("D")


def _until(series: pd.DataFrame, day: pd.Timestamp) -> pd.DataFrame:
    """Every series ends on the forecast day, even if the last reports are missing."""
    return series.reindex(pd.date_range(series.index[0], day, freq="D"))
