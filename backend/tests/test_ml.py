from datetime import date, timedelta
import numpy as np
import pandas as pd

from ml.preprocessing import aggregate_daily_demand
from ml.features import build_features_for_series, FEATURE_COLUMNS
from ml.evaluate import chronological_split
from ml.train import train_and_select_model
from ml.predict import predict_recursive_demand


def _make_synthetic_movements(n_days=90):
    rng = np.random.default_rng(123)
    rows = []
    start = date(2025, 1, 1)
    for d in range(n_days):
        cur = start + timedelta(days=d)
        # Sales movement (should be included)
        rows.append({
            "product_id": 1,
            "warehouse_id": 1,
            "movement_type": "STOCK_OUT",
            "reason": "SALE",
            "quantity": int(10 + 3 * np.sin(d / 7.0) + rng.integers(0, 4)),
            "movement_date": cur.isoformat(),
        })
        # Inbound receipt (must be excluded from demand!)
        if d % 14 == 0:
            rows.append({
                "product_id": 1,
                "warehouse_id": 1,
                "movement_type": "STOCK_IN",
                "reason": "PURCHASE_RECEIPT",
                "quantity": 100,
                "movement_date": cur.isoformat(),
            })
    return pd.DataFrame(rows)


def test_preprocessing_excludes_non_demand_and_fills_gaps():
    df = pd.DataFrame([
        {"product_id": 1, "warehouse_id": 1, "movement_type": "STOCK_OUT", "reason": "SALE", "quantity": 10, "movement_date": "2025-01-01"},
        {"product_id": 1, "warehouse_id": 1, "movement_type": "STOCK_IN", "reason": "PURCHASE_RECEIPT", "quantity": 500, "movement_date": "2025-01-01"},
        {"product_id": 1, "warehouse_id": 1, "movement_type": "STOCK_OUT", "reason": "SALE", "quantity": 6, "movement_date": "2025-01-03"},
    ])
    daily = aggregate_daily_demand(df, product_id=1)
    assert len(daily) == 3  # Jan 1, Jan 2 (filled 0), Jan 3
    assert daily.iloc[0]["demand"] == 10.0
    assert daily.iloc[1]["demand"] == 0.0
    assert daily.iloc[2]["demand"] == 6.0


def test_features_have_zero_temporal_leakage():
    df = _make_synthetic_movements(60)
    daily = aggregate_daily_demand(df, product_id=1)
    # Modify last day's demand dramatically and ensure features of earlier days & rolling mean of last day do not change
    feat_original = build_features_for_series(daily, dropna_rows=False)

    daily_perturbed = daily.copy()
    daily_perturbed.loc[daily_perturbed.index[-1], "demand"] = 99999.0
    feat_perturbed = build_features_for_series(daily_perturbed, dropna_rows=False)

    # All feature columns for the last day ONLY use t-1 and earlier, so they must match identically!
    for col in FEATURE_COLUMNS:
        assert feat_original.iloc[-1][col] == feat_perturbed.iloc[-1][col], f"Leakage detected in {col}!"


def test_chronological_split_preserves_time_order():
    df = _make_synthetic_movements(120)
    daily = aggregate_daily_demand(df, product_id=1)
    feat = build_features_for_series(daily, dropna_rows=True)
    train_df, val_df, test_df = chronological_split(feat)
    assert train_df["date"].max() < val_df["date"].min()
    assert val_df["date"].max() < test_df["date"].min()


def test_train_load_and_recursive_predict(tmp_path):
    # Create 2 products * 140 days so training has >= 100 rows
    df1 = _make_synthetic_movements(140)
    df2 = df1.copy()
    df2["product_id"] = 2
    df = pd.concat([df1, df2], ignore_index=True)

    meta = train_and_select_model(df, artifact_dir=str(tmp_path), version="test-1.0")
    assert "model_name" in meta
    assert len(meta["model_comparison"]) == 4

    daily1 = aggregate_daily_demand(df1, product_id=1)
    res = predict_recursive_demand(daily1, horizon_days=14, artifact_dir=str(tmp_path), min_history_days=30)
    assert res["used_fallback"] is False
    assert len(res["forecasts"]) == 14
    assert all(f["predicted_quantity"] >= 0 for f in res["forecasts"])


def test_insufficient_history_uses_fallback():
    short_df = _make_synthetic_movements(10)
    daily = aggregate_daily_demand(short_df, product_id=1)
    res = predict_recursive_demand(daily, horizon_days=7, artifact_dir=None, min_history_days=30)
    assert res["used_fallback"] is True
    assert len(res["forecasts"]) == 7
