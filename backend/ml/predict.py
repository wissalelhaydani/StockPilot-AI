import json
import os
from datetime import date, timedelta
import joblib
import numpy as np
import pandas as pd

from ml.features import FEATURE_COLUMNS, build_single_next_step_features


def load_model_bundle(artifact_dir: str):
    model_path = os.path.join(artifact_dir, "demand_model.joblib")
    meta_path = os.path.join(artifact_dir, "model_metadata.json")

    if not os.path.exists(model_path) or not os.path.exists(meta_path):
        return None, None

    bundle = joblib.load(model_path)
    with open(meta_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    return bundle, metadata


def predict_recursive_demand(
    daily_history_df: pd.DataFrame,
    horizon_days: int = 14,
    artifact_dir: str | None = None,
    min_history_days: int = 30,
    start_after_date: date | None = None,
) -> dict:
    """
    Generate multi-day demand forecasts using recursive 1-step-ahead prediction.
    Falls back cleanly to Moving Average if trained model is absent or history < min_history_days.
    """
    horizon_days = int(horizon_days)
    if daily_history_df.empty:
        base_date = start_after_date or date.today()
        forecasts = [
            {
                "forecast_date": (base_date + timedelta(days=i)).isoformat(),
                "predicted_quantity": 0.0,
                "lower_bound": 0.0,
                "upper_bound": 0.0,
            }
            for i in range(1, horizon_days + 1)
        ]
        return {
            "model_name": "ZeroHistoryFallback",
            "model_version": "fallback-1.0",
            "metrics": {"mae": None, "rmse": None, "wape": None, "r2": None},
            "used_fallback": True,
            "fallback_reason": "No historical outbound sales/consumption recorded for this selection.",
            "forecasts": forecasts,
        }

    hist = daily_history_df.sort_values("date").copy()
    dates = [pd.Timestamp(d).date() for d in hist["date"].tolist()]
    demands = [float(x) for x in hist["demand"].tolist()]

    # Pad up to start_after_date with 0 if last sale was earlier
    if start_after_date and dates[-1] < start_after_date:
        cur = dates[-1] + timedelta(days=1)
        while cur <= start_after_date:
            dates.append(cur)
            demands.append(0.0)
            cur += timedelta(days=1)

    bundle, metadata = (None, None)
    if artifact_dir:
        bundle, metadata = load_model_bundle(artifact_dir)

    has_enough_history = len(demands) >= min_history_days
    recent_std = float(np.std(demands[-min(len(demands), 30):])) if len(demands) > 1 else 0.0

    # Fallback mode when history is short or model artifact not yet trained
    if not has_enough_history or bundle is None:
        reason = (
            f"History length ({len(demands)} days) < minimum threshold ({min_history_days} days)"
            if not has_enough_history
            else "Trained ML artifact not found; using 14-day statistical moving average fallback."
        )
        window = demands[-min(len(demands), 14):]
        avg_val = max(float(np.mean(window)), 0.0)
        forecasts = []
        last_d = dates[-1]
        for step in range(1, horizon_days + 1):
            f_date = last_d + timedelta(days=step)
            pred = round(avg_val, 2)
            margin = round(1.28 * recent_std, 2)
            forecasts.append({
                "forecast_date": f_date.isoformat(),
                "predicted_quantity": pred,
                "lower_bound": round(max(pred - margin, 0.0), 2),
                "upper_bound": round(pred + margin, 2),
            })
        return {
            "model_name": "StatisticalMovingAverageFallback",
            "model_version": "fallback-1.0",
            "metrics": {"mae": None, "rmse": None, "wape": None, "r2": None},
            "used_fallback": True,
            "fallback_reason": reason,
            "forecasts": forecasts,
        }

    model_name = bundle["model_name"]
    estimator = bundle.get("estimator")
    metrics = metadata.get("metrics", {})
    version = metadata.get("model_version", "1.0.0")
    residual_scale = float(metrics.get("rmse") or recent_std or 1.0)

    forecasts = []
    work_dates = list(dates)
    work_demands = list(demands)

    for step in range(1, horizon_days + 1):
        feat_dict = build_single_next_step_features(work_dates, work_demands)
        if estimator is not None:
            X_step = pd.DataFrame([[feat_dict[col] for col in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS)
            raw_pred = float(estimator.predict(X_step)[0])
        elif model_name == "SeasonalNaive_Lag7":
            raw_pred = feat_dict["lag_7"]
        else:
            raw_pred = feat_dict["rolling_mean_14"]

        pred = round(max(raw_pred, 0.0), 2)
        margin = round(1.28 * residual_scale * (1.0 + 0.02 * step), 2)
        next_date = work_dates[-1] + timedelta(days=1)

        forecasts.append({
            "forecast_date": next_date.isoformat(),
            "predicted_quantity": pred,
            "lower_bound": round(max(pred - margin, 0.0), 2),
            "upper_bound": round(pred + margin, 2),
        })

        # Recursive update: append predicted value for subsequent horizon step
        work_dates.append(next_date)
        work_demands.append(pred)

    return {
        "model_name": model_name,
        "model_version": version,
        "metrics": metrics,
        "used_fallback": False,
        "fallback_reason": None,
        "forecasts": forecasts,
    }
