"""Daily rain for the district of each forecast mandi, to test whether it improves the warnings.

Run: uv run python -m mandiwatch.rain

Weather data by Open-Meteo.com (https://open-meteo.com/), CC BY 4.0, from ERA5: contains modified
Copernicus Climate Change Service information. The free service is for non-commercial use.
"""

from datetime import date

import httpx
import pandas as pd

from mandiwatch.config import RAW_DIR, SEEDS_DIR
from mandiwatch.fetch import Fetcher

URL = "https://archive-api.open-meteo.com/v1/archive"
START = date(2015, 1, 1)
# The end of the practice years. Later rain is only needed if rain turns out to help.
END = date(2023, 12, 31)
# A request for nine years counts as about 235 calls, and 5,000 an hour are free.
SECONDS_BETWEEN = 190

# ERA5 arrives 5 days late, so on the forecast day the newest rain is 6 days old.
DAYS_LATE = 6
INPUTS = ("rain_14", "rain_60")
PLACE = ["state_key", "district_name"]


def read_places() -> pd.DataFrame:
    """One town per district. Coordinates are from GeoNames (CC BY 4.0)."""
    return pd.read_csv(SEEDS_DIR / "mandi_place.csv")


def download(fetcher: Fetcher, places: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    """Rain per district and day in mm. Saved answers are not asked for again."""
    expected = [str(day.date()) for day in pd.date_range(start, end)]

    def check(answer: dict) -> None:
        if answer["daily"]["time"] != expected:
            raise ValueError("The answer does not hold the days that were asked for")

    parts = []
    for place in places.to_dict("records"):
        name = f"{place['state_key']}_{place['district_name'].lower().replace(' ', '_')}"
        answer = fetcher.get_json(
            "rain",
            name,
            "GET",
            URL,
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "start_date": str(start),
                "end_date": str(end),
                "daily": "precipitation_sum",
                "timezone": "Asia/Kolkata",
                "models": "era5",
            },
            check=check,
        )
        parts.append(read_answer(answer, place))
    return pd.concat(parts, ignore_index=True)


def read_answer(answer: dict, place: dict) -> pd.DataFrame:
    daily = answer["daily"]
    return pd.DataFrame(
        {
            "state_key": place["state_key"],
            "district_name": place["district_name"],
            "date_key": pd.to_datetime(daily["time"]),
            "rain": pd.Series(daily["precipitation_sum"], dtype=float),
        }
    )


def inputs(rain: pd.DataFrame) -> pd.DataFrame:
    """For each district and day: mm of rain above or below normal in the last 14 and 60 days.

    Normal is the average for the same time of year, within 15 days, in earlier years only. It
    needs at least two of them.
    """
    parts = []
    for key, part in rain.groupby(PLACE):
        daily = part.set_index("date_key")["rain"].asfreq("D")
        found = pd.DataFrame(index=daily.index)
        for name in INPUTS:
            total = daily.rolling(int(name.removeprefix("rain_"))).sum().shift(DAYS_LATE)
            usual = total.rolling(31, center=True, min_periods=16).mean()
            # 364 days is 52 whole weeks. Going back a year never reaches the forecast day.
            earlier = [usual.shift(364 * back) for back in range(1, len(daily) // 364 + 1)]
            normal = pd.concat(earlier, axis=1) if earlier else pd.DataFrame(index=daily.index)
            found[name] = total - normal.mean(axis=1).where(normal.count(axis=1) >= 2)
        parts.append(found.reset_index().assign(**dict(zip(PLACE, key, strict=True))))
    return pd.concat(parts, ignore_index=True)


def main() -> None:
    with httpx.Client(timeout=120) as client:
        found = download(Fetcher(client, RAW_DIR, SECONDS_BETWEEN), read_places(), START, END)
    missing = int(found["rain"].isna().sum())
    print(f"{found.groupby(PLACE).ngroups} districts, {len(found):,} days, {missing} without rain")


if __name__ == "__main__":
    main()
