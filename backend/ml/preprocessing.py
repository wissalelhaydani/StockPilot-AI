import numpy as np
import pandas as pd

DEMAND_MOVEMENT_TYPES = {"STOCK_OUT"}
DEMAND_REASONS = {"SALE", "CONSUMPTION"}


def filter_demand_movements(df: pd.DataFrame) -> pd.DataFrame:
    """Keep strictly outbound sales/consumption movements to prevent leakage from transfers/adjustments."""
    if df.empty:
        return df.copy()
    mask = df["movement_type"].isin(DEMAND_MOVEMENT_TYPES) & df["reason"].isin(DEMAND_REASONS)
    filtered = df.loc[mask].copy()
    filtered["movement_date"] = pd.to_datetime(filtered["movement_date"], errors="coerce")
    filtered = filtered.dropna(subset=["movement_date", "quantity", "product_id"])
    filtered["quantity"] = pd.to_numeric(filtered["quantity"], errors="coerce").fillna(0)
    filtered = filtered[filtered["quantity"] > 0]
    return filtered


def aggregate_daily_demand(
    movements_df: pd.DataFrame,
    product_id: int | None = None,
    warehouse_id: int | None = None,
    fill_missing_days: bool = True,
    cap_outliers: bool = True,
) -> pd.DataFrame:
    """
    Aggregate historical outbound demand to daily series per product (and optionally warehouse).
    Fills zero-demand calendar days continuously and optionally winsorizes extreme spikes.
    """
    demand = filter_demand_movements(movements_df)
    if product_id is not None:
        demand = demand[demand["product_id"] == int(product_id)]
    if warehouse_id is not None:
        demand = demand[demand["warehouse_id"] == int(warehouse_id)]

    if demand.empty:
        return pd.DataFrame(columns=["product_id", "date", "demand", "is_anomaly"])

    demand["date"] = demand["movement_date"].dt.floor("D")
    daily = (
        demand.groupby(["product_id", "date"], as_index=False)["quantity"]
        .sum()
        .rename(columns={"quantity": "demand"})
    )

    if not fill_missing_days:
        daily["is_anomaly"] = False
        return daily.sort_values(["product_id", "date"]).reset_index(drop=True)

    frames = []
    global_max_date = daily["date"].max()
    for pid, grp in daily.groupby("product_id"):
        min_d = grp["date"].min()
        idx = pd.date_range(start=min_d, end=global_max_date, freq="D")
        merged = pd.DataFrame({"date": idx}).merge(grp, on="date", how="left")
        merged["product_id"] = int(pid)
        merged["demand"] = merged["demand"].fillna(0.0).astype(float)

        mean_val = merged["demand"].mean()
        std_val = merged["demand"].std(ddof=0) if len(merged) > 1 else 0.0
        upper_cap = mean_val + 4.0 * std_val if std_val > 0 else float("inf")
        merged["is_anomaly"] = merged["demand"] > upper_cap
        if cap_outliers and np.isfinite(upper_cap) and upper_cap > 0:
            merged["demand"] = np.minimum(merged["demand"], upper_cap)

        frames.append(merged[["product_id", "date", "demand", "is_anomaly"]])

    result = pd.concat(frames, ignore_index=True)
    return result.sort_values(["product_id", "date"]).reset_index(drop=True)
