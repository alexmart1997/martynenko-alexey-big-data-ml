"""Run one calendar day from exactly 28 complete days of prior observations."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor

from .common import HOURLY, OUT
from .features import HISTORY, features, load_counts


def forecast_day(model, history, date):
    origin = pd.Timestamp(date)
    if origin != origin.normalize() or origin.tzinfo:
        raise ValueError("Supply a local date without time or UTC offset")
    idx = pd.date_range(end=origin, periods=HISTORY + 1, freq="h")[:-1]
    historical = history.reindex(idx)
    if historical.isna().any():
        raise ValueError("Need 28 full days immediately before forecast")
    next_day = pd.date_range(origin, periods=24, freq="h", name="timestamp")
    # Even when replaying a known date, no target-day observation enters features().
    design = features(historical.reindex(idx.append(next_day))).loc[next_day]
    if not np.isfinite(design.to_numpy()).all():
        raise ValueError("Invalid feature matrix")
    return pd.Series(
        model.predict(design).clip(min=0), index=next_day, name="prediction"
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("date", help="YYYY-MM-DD")
    cli.add_argument("--history", type=Path, default=HOURLY)
    cli.add_argument("--model", type=Path, default=OUT / "model.cbm")
    args = cli.parse_args()
    model = CatBoostRegressor().load_model(str(args.model))
    result = forecast_day(model, load_counts(args.history), args.date)
    print(result.to_csv(float_format="%.4f"), end="")


if __name__ == "__main__":
    main()
