"""SARIMAX: the classic forecasting method, fitted to one mandi and food at a time.

It predicts prices, not jumps. So it draws many possible price paths, and the share of paths that
jump is its chance of a jump.
"""

import warnings
from collections.abc import Callable

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from statsmodels.tsa.statespace.sarimax import SARIMAX

from mandiwatch import baselines
from mandiwatch.forecast import HORIZONS, JUMP, JUMPS, RANGE, Block, chance_name

KEYS = ["commodity_key", "market_key", "date_key"]
YEARS_OF_PRICES = 3
FEWEST_REPORTS = 180


def highest_rise(paths: np.ndarray, base_price: float) -> np.ndarray:
    """Each path's highest middle-of-three price against the week's average, as in rise_14."""
    threes = np.lib.stride_tricks.sliding_window_view(paths, 3, axis=1)
    return np.median(threes, axis=2).max(axis=1) / base_price - 1


def forecast(prices: pd.DataFrame, rows: pd.DataFrame, paths: int = 500) -> pd.DataFrame:
    """Forecast one mandi and food on the given Mondays.

    The model is fitted once, on the prices up to the first Monday. For later Mondays it reads the
    new prices without being fitted again. `rows` needs KEYS and base_price.
    """
    answers = []
    log_price = np.log(prices.set_index("date_key")["price"]).asfreq("D")
    first = rows["date_key"].min()
    start = first - pd.DateOffset(years=YEARS_OF_PRICES)
    fitted, status = _fit(log_price[start:first])
    for row in rows.itertuples():
        answer = {"chance": np.nan, "status": status}
        if fitted is not None:
            seen = _until(log_price[start:], row.date_key)
            rng = np.random.default_rng([1, row.commodity_key, row.market_key, row.Index])
            drawn = _draw(fitted, seen, paths, rng)
            if np.isfinite(drawn).all():
                answer |= _describe(drawn, row.base_price)
            else:
                answer["status"] = "failed"
        answers.append(answer)
    return pd.concat(
        [rows[KEYS].reset_index(drop=True), pd.DataFrame(answers)],
        axis=1,
    )


def forecast_all(prices: pd.DataFrame, rows: pd.DataFrame, chosen: list[Block]) -> pd.DataFrame:
    """Forecast every mandi and food, fitting again for each block. Uses all processor cores."""
    pair = ["commodity_key", "market_key"]
    prices_of = dict(list(prices.groupby(pair)))
    jobs = []
    for block in chosen:
        in_block = rows[rows["date_key"].isin(pd.to_datetime(block.mondays))]
        for key, part in in_block.groupby(pair):
            jobs.append(delayed(forecast)(prices_of[key], part.reset_index(drop=True)))
    return pd.concat(Parallel(n_jobs=-1)(jobs), ignore_index=True)


def as_method(
    answers: pd.DataFrame, jump: float = JUMP
) -> Callable[[pd.DataFrame, pd.DataFrame], pd.Series]:
    """Turn saved answers into a method for evaluate. A missing answer gets the averages."""

    column = chance_name(jump)

    def method(train: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
        found = test[KEYS].merge(answers[[*KEYS, column]], on=KEYS, how="left")
        chance = pd.Series(found[column].to_numpy(dtype=float), index=test.index)
        return chance.fillna(baselines.averages(train, test, jump))

    return method


def as_range(answers: pd.DataFrame) -> Callable[[pd.DataFrame, pd.DataFrame, int], pd.DataFrame]:
    """Turn the saved low, middle and high changes into prices in rupees per kg."""

    def method(train: pd.DataFrame, test: pd.DataFrame, days: int) -> pd.DataFrame:
        columns = [f"{name}_{days}" for name in RANGE]
        found = test[KEYS].merge(answers[[*KEYS, *columns]], on=KEYS, how="left")[columns]
        found = found.set_axis(list(RANGE), axis=1).set_index(test.index)
        return (1 + found).mul(test["base_price"].astype(float), axis=0)

    return method


def _season(days: pd.DatetimeIndex) -> np.ndarray:
    """Two yearly waves: a smooth season that a mandi's price can follow."""
    angle = 2 * np.pi * days.dayofyear.to_numpy() / 365.25
    return np.column_stack([wave(n * angle) for n in (1, 2) for wave in (np.sin, np.cos)])


def _until(log_price: pd.Series, day: pd.Timestamp) -> pd.Series:
    """Prices up to a day. Days without a report stay missing, also at the end."""
    seen = log_price[:day]
    return seen.reindex(pd.date_range(seen.index[0], day, freq="D"))


def _fit(log_price: pd.Series):
    if log_price.count() < FEWEST_REPORTS:
        return None, "too_few_prices"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            fitted = SARIMAX(log_price, exog=_season(log_price.index), order=(1, 1, 1)).fit(
                disp=0, maxiter=100
            )
        except (ValueError, np.linalg.LinAlgError):
            return None, "failed"
    return fitted, "ok" if fitted.mle_retvals["converged"] else "not_converged"


def _draw(fitted, seen: pd.Series, paths: int, rng: np.random.Generator) -> np.ndarray:
    """Possible prices for the next 28 days, one row per path."""
    ahead = pd.date_range(seen.index[-1] + pd.Timedelta(days=1), periods=max(HORIZONS))
    with warnings.catch_warnings(), np.errstate(over="ignore"):
        warnings.simplefilter("ignore")
        now = fitted.apply(seen, exog=_season(seen.index))
        drawn = now.simulate(
            len(ahead), anchor="end", repetitions=paths, exog=_season(ahead), rng=rng
        )
        return np.exp(drawn.to_numpy().T)


def _describe(drawn: np.ndarray, base_price: float) -> dict:
    """The chance of a jump, and the price change that 10%, 50% and 90% of paths stay under."""
    rise = highest_rise(drawn[:, :14], base_price)
    answer = {chance_name(jump): float((rise > jump).mean()) for jump in JUMPS}
    for days in HORIZONS:
        change = np.median(drawn[:, days - 3 : days], axis=1) / base_price - 1
        for name, share in RANGE.items():
            answer[f"{name}_{days}"] = float(np.quantile(change, share))
    return answer
