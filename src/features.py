"""Historical features for a single day-ahead batch issued at 00:00 local time."""

import holidays
import numpy as np
import pandas as pd

from .common import HOURLY

HISTORY = 28 * 24


def load_counts(path=HOURLY):
    y = pd.read_csv(path, index_col="timestamp", parse_dates=["timestamp"])["actual"]
    if y.empty or y.isna().any() or (y < 0).any() or not np.isfinite(y).all():
        raise ValueError("Expected non-negative hourly observations")
    return y


def features(y):
    t = y.index
    if (
        t.empty
        or t[0].hour != 0
        or not t.equals(pd.date_range(t[0].normalize(), periods=len(y), freq="h"))
    ):
        raise ValueError("Expected uninterrupted hourly labels starting at midnight")
    day = t.normalize()
    cal = holidays.US(years=range(t.year.min() - 1, t.year.max() + 2))
    festival = pd.DatetimeIndex(cal.keys())
    x = pd.DataFrame(index=t)
    x["hour"] = t.hour
    x["weekday"] = t.dayofweek
    x["weekend"] = (t.dayofweek >= 5).astype(int)
    x["holiday"] = day.isin(festival).astype(int)
    x["after_holiday"] = (day - pd.Timedelta(days=1)).isin(festival).astype(int)
    x["before_holiday"] = (day + pd.Timedelta(days=1)).isin(festival).astype(int)
    x["month"] = t.month
    for name, phase in [("year", t.dayofyear / 365.25), ("day", t.hour / 24)]:
        x[f"{name}_sin"] = np.sin(2 * np.pi * phase)
        x[f"{name}_cos"] = np.cos(2 * np.pi * phase)
    for d in [1, 2, 3, 7, 14, 21, 28]:
        x[f"lag_{24 * d}"] = y.shift(24 * d)
    x["mean_4w"] = x[["lag_168", "lag_336", "lag_504", "lag_672"]].mean(
        axis=1, skipna=False
    )
    x["mean_3d"] = x[["lag_24", "lag_48", "lag_72"]].mean(axis=1, skipna=False)
    # Shift by a whole day BEFORE rolling or broadcasting to the 24 target slots.
    previous = y.resample("D").sum(min_count=24).shift(1)
    late = y[t.hour >= 20].resample("D").sum(min_count=4).shift(1)
    for name, values in {
        "yesterday": previous,
        "last_evening": late,
        "avg_day_3": previous.rolling(3).mean(),
        "avg_day_7": previous.rolling(7).mean(),
        "avg_day_28": previous.rolling(28).mean(),
        "recent_ratio": previous.rolling(3).mean()
        / previous.rolling(28).mean().clip(lower=1),
    }.items():
        x[name] = values.reindex(day).to_numpy()
    return x
