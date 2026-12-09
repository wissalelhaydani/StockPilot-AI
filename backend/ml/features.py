import pandas as pd

FEATURE_COLUMNS = [
    "day_of_week",
    "month",
    "is_weekend",
    "day_of_month",
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_30",
    "rolling_mean_7",
    "rolling_mean_14",
    "rolling_mean_30",
    "rolling_std_7",
    "rolling_std_14",
]


def build_features_for_series(daily_df: pd.DataFrame, dropna_rows: bool = True) -> pd.DataFrame:
    """
    Build strictly causal (leak-free) calendar, lag, and rolling features for daily demand.
    All rolling statistics are shifted by 1 day so row t only uses observations <= t-1.
    """
    if daily_df.empty:
        return pd.DataFrame(columns=["product_id", "date", "demand", *FEATURE_COLUMNS])

    df = daily_df.sort_values(["product_id", "date"]).copy()
    df["date"] = pd.to_datetime(df["date"])

    df["day_of_week"] = df["date"].dt.dayofweek
    df["month"] = df["date"].dt.month
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["day_of_month"] = df["date"].dt.day

    grp = df.groupby("product_id")["demand"]
    df["lag_1"] = grp.shift(1)
    df["lag_7"] = grp.shift(7)
    df["lag_14"] = grp.shift(14)
    df["lag_30"] = grp.shift(30)

    shifted = grp.shift(1)
    df["rolling_mean_7"] = shifted.groupby(df["product_id"]).transform(lambda s: s.rolling(7, min_periods=1).mean())
    df["rolling_mean_14"] = shifted.groupby(df["product_id"]).transform(lambda s: s.rolling(14, min_periods=1).mean())
    df["rolling_mean_30"] = shifted.groupby(df["product_id"]).transform(lambda s: s.rolling(30, min_periods=1).mean())
    df["rolling_std_7"] = shifted.groupby(df["product_id"]).transform(lambda s: s.rolling(7, min_periods=1).std(ddof=0)).fillna(0.0)
    df["rolling_std_14"] = shifted.groupby(df["product_id"]).transform(lambda s: s.rolling(14, min_periods=1).std(ddof=0)).fillna(0.0)

    if dropna_rows:
        df = df.dropna(subset=FEATURE_COLUMNS).reset_index(drop=True)
    return df


def build_single_next_step_features(history_dates: list, history_demands: list) -> dict:
    """
    Build feature vector for predicting day t+1 from historical series ending at day t.
    """
    s = pd.Series(history_demands, dtype=float)
    next_date = pd.Timestamp(history_dates[-1]) + pd.Timedelta(days=1)

    def _lag(k: int) -> float:
        return float(s.iloc[-k]) if len(s) >= k else float(s.mean() if len(s) > 0 else 0.0)

    def _rmean(w: int) -> float:
        return float(s.iloc[-w:].mean()) if len(s) > 0 else 0.0

    def _rstd(w: int) -> float:
        sub = s.iloc[-w:]
        return float(sub.std(ddof=0)) if len(sub) > 1 else 0.0

    return {
        "day_of_week": int(next_date.dayofweek),
        "month": int(next_date.month),
        "is_weekend": int(next_date.dayofweek >= 5),
        "day_of_month": int(next_date.day),
        "lag_1": _lag(1),
        "lag_7": _lag(7),
        "lag_14": _lag(14),
        "lag_30": _lag(30),
        "rolling_mean_7": _rmean(7),
        "rolling_mean_14": _rmean(14),
        "rolling_mean_30": _rmean(30),
        "rolling_std_7": _rstd(7),
        "rolling_std_14": _rstd(14),
    }
