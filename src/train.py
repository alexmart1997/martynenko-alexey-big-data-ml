"""Tune only on the past, refit, freeze and replay the next 61 daily forecasts."""

from time import perf_counter

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor

from .common import OUT, TEST, VALID, write_json
from .features import HISTORY, features, load_counts

PARAMS = {
    "loss_function": "MAE",
    "depth": 7,
    "learning_rate": 0.06,
    "random_seed": 42,
    "l2_leaf_reg": 4,
    "thread_count": 6,
    "allow_writing_files": False,
    "verbose": False,
}


def scores(actual, pred):
    t = actual.index
    peak = (t.dayofweek < 5) & t.hour.isin([7, 8, 9, 16, 17, 18])
    error = np.asarray(pred) - actual.to_numpy()
    absolute = np.abs(error)
    return {
        "mae": float(absolute.mean()),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "wape": float(100 * absolute.sum() / actual.sum()),
        "r2": float(1 - np.sum(error**2) / np.sum((actual - actual.mean()) ** 2)),
        "peak_mae": float(absolute[peak].mean()),
        "bias": float(error.mean()),
    }


def benchmark(actual, x, forecast):
    return {
        key: scores(actual, values)
        for key, values in [
            ("catboost", forecast),
            ("lag_168", x.lag_168),
            ("mean_4w", x.mean_4w),
        ]
    }


def daily_comparison(results):
    # Pair the same days, so a cold week or a holiday affects both methods.
    daily = pd.DataFrame(
        {
            c: (results[c] - results.actual).abs().resample("D").mean()
            for c in ["prediction", "lag_168", "mean_4w"]
        }
    )
    daily.to_csv(OUT / "daily_mae.csv", float_format="%.8f")
    return {
        key: {
            "days_won": int((daily.prediction < daily[key]).sum()),
            "improvement_pct": float(
                100 * (1 - daily.prediction.mean() / daily[key].mean())
            ),
        }
        for key in ["lag_168", "mean_4w"]
    }


def split(x):
    return (x.index < VALID, (x.index >= VALID) & (x.index < TEST), x.index >= TEST)


def main():
    OUT.mkdir(exist_ok=True)
    raw = load_counts()
    raw.iloc[-HISTORY - 24 : -24].to_csv(OUT / "example_history.csv")
    x = features(raw).iloc[HISTORY:]
    if x.isna().any().any():
        raise ValueError("Unexpected null after warm-up")
    y = raw.loc[x.index]
    train, valid, test = split(x)
    metrics = {
        "params": PARAMS,
        "n_features": x.shape[1],
        "warmup": HISTORY,
        "n_train": int(train.sum()),
        "n_validation": int(valid.sum()),
        "n_test": int(test.sum()),
    }
    search = CatBoostRegressor(iterations=1500, **PARAMS)
    start = perf_counter()
    search.fit(
        x[train],
        y[train],
        eval_set=(x[valid], y[valid]),
        early_stopping_rounds=100,
        use_best_model=True,
    )
    metrics["selection_seconds"] = round(perf_counter() - start, 4)
    metrics["trees"] = int(search.tree_count_)
    metrics["validation"] = benchmark(
        y[valid], x[valid], search.predict(x[valid]).clip(min=0)
    )
    learning = pd.DataFrame(
        {name: history["MAE"] for name, history in search.get_evals_result().items()}
    )
    learning.index = pd.RangeIndex(1, len(learning) + 1, name="trees")
    learning.to_csv(OUT / "learning.csv", float_format="%.8f")

    model = CatBoostRegressor(iterations=metrics["trees"], **PARAMS)
    start = perf_counter()
    model.fit(x[~test], y[~test])
    metrics["fit_seconds"] = round(perf_counter() - start, 4)
    model.save_model(str(OUT / "model.cbm"))
    loaded = CatBoostRegressor().load_model(str(OUT / "model.cbm"))
    start = perf_counter()
    forecast = loaded.predict(x[test]).clip(min=0)
    metrics["predict_seconds"] = round(perf_counter() - start, 5)
    np.testing.assert_allclose(
        model.predict(x[test]).clip(min=0), forecast, rtol=0, atol=1e-9
    )
    metrics["test"] = benchmark(y[test], x[test], forecast)
    result = pd.DataFrame(
        {
            "actual": y[test],
            "prediction": forecast,
            "lag_168": x[test].lag_168,
            "mean_4w": x[test].mean_4w,
        }
    )
    result.to_csv(
        OUT / "predictions.csv", date_format="%Y-%m-%d %H:%M:%S", float_format="%.8f"
    )
    metrics["comparison"] = daily_comparison(result)
    metrics["peak_slots"] = int(
        (
            (result.index.dayofweek < 5) & result.index.hour.isin([7, 8, 9, 16, 17, 18])
        ).sum()
    )
    importance = pd.DataFrame(
        {"feature": x.columns, "importance": model.get_feature_importance()}
    )
    importance.sort_values("importance", ascending=False).to_csv(
        OUT / "importance.csv", index=False
    )
    write_json(OUT / "metrics.json", metrics)
    print("Test MAE:", metrics["test"]["catboost"]["mae"])


if __name__ == "__main__":
    main()
