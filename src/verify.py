"""Audit the published numbers, and replay each day without access to its outcomes."""

import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from catboost import CatBoostRegressor

from .common import DATA, HOURLY, OUT, STOP, TEST
from .features import load_counts
from .predict import forecast_day
from .train import scores


def check_saved():
    result = pd.read_csv(
        OUT / "predictions.csv", parse_dates=["timestamp"], index_col=0
    )
    metrics = json.loads((OUT / "metrics.json").read_text())
    etl = json.loads((OUT / "etl.json").read_text())
    pd.testing.assert_index_equal(
        result.index,
        pd.date_range(TEST, STOP, freq="h", inclusive="left", name="timestamp"),
    )
    assert etl["spark_stopped"] and etl["raw_rows"] == sum(
        etl[k] for k in ("bike_rows", "invalid", "other", "duplicates")
    )
    assert etl["bike_rows"] == pd.read_csv(OUT / "monthly.csv").rides.sum()
    assert (result >= 0).all().all() and np.isfinite(result.to_numpy()).all()
    for method in ["catboost", "lag_168", "mean_4w"]:
        predicted = result.prediction if method == "catboost" else result[method]
        for key, value in scores(result.actual, predicted).items():
            np.testing.assert_allclose(value, metrics["test"][method][key], rtol=1e-9)
    model = CatBoostRegressor().load_model(str(OUT / "model.cbm"))
    assert model.tree_count_ == metrics["trees"]
    example = load_counts(OUT / "example_history.csv")
    np.testing.assert_allclose(
        forecast_day(model, example, result.index[-1].normalize()),
        result.prediction.iloc[-24:],
        atol=1e-7,
        rtol=0,
    )
    return result, model


def check_full(result, model):
    y = load_counts(HOURLY)
    np.testing.assert_array_equal(y.loc[result.index], result.actual)
    np.testing.assert_allclose(y.shift(168).loc[result.index], result.lag_168)
    average = sum(y.shift(168 * n) for n in range(1, 5)) / 4
    np.testing.assert_allclose(average.loc[result.index], result.mean_4w)
    files = sorted((DATA / "silver").glob("month=*/*.parquet"))
    assert len({p.parent.name for p in files}) == 24
    rows = 0
    for path in files:
        meta = pq.ParquetFile(path).metadata
        rows += meta.num_rows
        for g in range(meta.num_row_groups):
            assert all(
                meta.row_group(g).column(i).compression == "ZSTD"
                for i in range(meta.num_columns)
            )
    assert rows == y.sum()
    for day, slots in result.groupby(result.index.normalize()):
        batch = forecast_day(model, y.loc[y.index < day], day)
        np.testing.assert_allclose(batch, slots.prediction, rtol=0, atol=1e-7)
    print(
        f"{rows:,} rides, all {len(result) // 24} forecasts replayed with only prior history"
    )


if __name__ == "__main__":
    check_full(*check_saved())
