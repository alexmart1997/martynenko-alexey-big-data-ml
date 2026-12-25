"""Fast checks use only the repository snapshot, no network or raw archive."""

import json

import numpy as np
import pandas as pd
import pytest
from catboost import CatBoostRegressor

from src.common import OUT, ROOT
from src.features import features, load_counts
from src.predict import forecast_day
from src.source import MONTHS
from src.train import scores, split
from src.verify import check_saved
from tools.dashboard import build_dashboard


def history():
    return pd.Series(
        np.arange(40 * 24), index=pd.date_range("2024-10-01", periods=40 * 24, freq="h")
    )


def test_inputs_versioned():
    table = pd.read_csv(ROOT / "sources.csv", dtype={"month": str})
    assert table.month.tolist() == MONTHS
    assert table.sha256.str.fullmatch(r"[0-9a-f]{64}").all()
    assert table.sha256.is_unique
    audit = json.loads((OUT / "etl.json").read_text())
    for key in ("zip_bytes", "csv_bytes"):
        assert table[key].sum() == audit[key]


def test_same_day_and_future_are_invisible():
    first = history()
    second = first.copy()
    origin = pd.Timestamp("2024-11-01")
    second.loc[origin:] = 9876543
    pd.testing.assert_frame_equal(
        features(first).loc["2024-11-01"], features(second).loc["2024-11-01"]
    )


def test_lags_and_rolling_window():
    y = history()
    x = features(y)
    i = 24 * 30 + 23
    assert x.lag_24.iloc[i] == y.iloc[i - 24]
    assert x.last_evening.iloc[i] == y.iloc[24 * 30 - 4 : 24 * 30].sum()
    assert x.mean_4w.iloc[i] == np.mean([y.iloc[i - 168 * d] for d in range(1, 5)])
    assert x.yesterday.iloc[i] == y.iloc[24 * 29 : 24 * 30].sum()


def test_missing_hour_fails():
    with pytest.raises(ValueError, match="uninterrupted"):
        features(history().drop(history().index[47]))


def test_split_exclusive():
    x = pd.DataFrame(index=pd.date_range("2024-08-31", "2024-11-02", freq="h"))
    train, valid, test = split(x)
    assert (train.astype(int) + valid + test == 1).all()
    assert x.index[valid].min() == pd.Timestamp("2024-09-01")
    assert x.index[test].min() == pd.Timestamp("2024-11-01")


def test_metrics():
    truth = pd.Series(
        [0, 10, 20], index=pd.date_range("2024-12-02 06:00", periods=3, freq="h")
    )
    result = scores(truth, [3, 8, 21])
    assert result["mae"] == 2
    assert result["wape"] == 20
    assert result["peak_mae"] == 1.5
    assert result["rmse"] == pytest.approx(np.sqrt(14 / 3))


def test_predict_rejects_incomplete_day():
    history = load_counts(OUT / "example_history.csv")
    with pytest.raises(ValueError, match="28 full days"):
        forecast_day(CatBoostRegressor(), history.iloc[1:], "2024-12-31")


def test_metrics_and_model_roundtrip():
    check_saved()


def test_dashboard_rebuild(tmp_path):
    html = tmp_path / "dashboard.html"
    build_dashboard(OUT / "predictions.csv", html)
    assert html.read_bytes() == (ROOT / "deliverables" / "dashboard.html").read_bytes()
