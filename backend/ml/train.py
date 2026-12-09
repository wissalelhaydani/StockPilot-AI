import json
import os
from datetime import datetime, timezone
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor

from ml.preprocessing import aggregate_daily_demand
from ml.features import FEATURE_COLUMNS, build_features_for_series
from ml.evaluate import chronological_split, compute_regression_metrics


def train_and_select_model(movements_df: pd.DataFrame, artifact_dir: str, version: str = "1.0.0") -> dict:
    """
    Train baseline and ML models on chronological splits, compare metrics fairly,
    select the best performing model, and persist Joblib artifact + metadata JSON.
    """
    os.makedirs(artifact_dir, exist_ok=True)
    daily_df = aggregate_daily_demand(
        movements_df,
        fill_missing_days=True,
        cap_outliers=False
    )
    featured_df = build_features_for_series(daily_df, dropna_rows=True)

    if len(featured_df) < 100:
        raise ValueError(f"Not enough training rows ({len(featured_df)}) after feature construction")

    train_df, val_df, test_df = chronological_split(featured_df, train_ratio=0.70, val_ratio=0.15)
    X_train, y_train = train_df[FEATURE_COLUMNS], train_df["demand"].values
    X_val, y_val = val_df[FEATURE_COLUMNS], val_df["demand"].values
    X_test, y_test = test_df[FEATURE_COLUMNS], test_df["demand"].values

    candidates = {}

    # 1. Seasonal Naive (lag_7)
    val_pred_naive = val_df["lag_7"].values
    test_pred_naive = test_df["lag_7"].values
    candidates["SeasonalNaive_Lag7"] = {
        "model": None,
        "val_metrics": compute_regression_metrics(y_val, val_pred_naive),
        "test_metrics": compute_regression_metrics(y_test, test_pred_naive),
    }

    # 2. Moving Average (14-day rolling mean)
    val_pred_ma = val_df["rolling_mean_14"].values
    test_pred_ma = test_df["rolling_mean_14"].values
    candidates["MovingAverage_14D"] = {
        "model": None,
        "val_metrics": compute_regression_metrics(y_val, val_pred_ma),
        "test_metrics": compute_regression_metrics(y_test, test_pred_ma),
    }

    # 3. Random Forest Regressor
    rf = RandomForestRegressor(
        n_estimators=120,
        max_depth=12,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1,
    )
    rf.fit(X_train, y_train)
    candidates["RandomForestRegressor"] = {
        "model": rf,
        "val_metrics": compute_regression_metrics(y_val, rf.predict(X_val)),
        "test_metrics": compute_regression_metrics(y_test, rf.predict(X_test)),
    }

    # 4. Gradient Boosting Regressor
    gbr = GradientBoostingRegressor(
        n_estimators=150,
        learning_rate=0.06,
        max_depth=4,
        min_samples_leaf=10,
        random_state=42,
    )
    gbr.fit(X_train, y_train)
    candidates["GradientBoostingRegressor"] = {
        "model": gbr,
        "val_metrics": compute_regression_metrics(y_val, gbr.predict(X_val)),
        "test_metrics": compute_regression_metrics(y_test, gbr.predict(X_test)),
    }

    # Select best model strictly by validation MAE (tie-breaker RMSE)
    best_name = min(
        candidates.keys(),
        key=lambda name: (candidates[name]["val_metrics"]["mae"], candidates[name]["val_metrics"]["rmse"]),
    )
    best_entry = candidates[best_name]

    model_path = os.path.join(artifact_dir, "demand_model.joblib")
    meta_path = os.path.join(artifact_dir, "model_metadata.json")

    # Persist sklearn estimator (or rule marker for statistical baseline)
    joblib.dump(
        {"model_name": best_name, "estimator": best_entry["model"]},
        model_path,
        compress=3,
    )

    comparison = {
        name: {
            "validation": info["val_metrics"],
            "test": info["test_metrics"],
        }
        for name, info in candidates.items()
    }

    metadata = {
        "model_name": best_name,
        "model_version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "training_period": {
            "start_date": str(featured_df["date"].min().date()),
            "end_date": str(featured_df["date"].max().date()),
            "train_rows": int(len(train_df)),
            "validation_rows": int(len(val_df)),
            "test_rows": int(len(test_df)),
        },
        "features": FEATURE_COLUMNS,
        "metrics": best_entry["test_metrics"],
        "validation_metrics": best_entry["val_metrics"],
        "model_comparison": comparison,
        "dataset_info": {
            "total_daily_rows": int(len(featured_df)),
            "unique_products": int(featured_df["product_id"].nunique()),
        },
    }

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return metadata
