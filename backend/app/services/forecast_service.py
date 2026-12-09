from datetime import date, datetime, timedelta, timezone
from flask import current_app
import pandas as pd
from app.extensions import db
from app.models.catalog import Product, Warehouse
from app.models.inventory import InventoryLevel, StockMovement
from app.models.intelligence import DemandForecast
from app.services.alert_service import upsert_alert, resolve_alert_by_key
from app.utils.errors import NotFoundError
from ml.preprocessing import aggregate_daily_demand
from ml.predict import predict_recursive_demand, load_model_bundle


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_model_status() -> dict:
    artifact_dir = current_app.config["ML_ARTIFACT_DIR"]
    _, metadata = load_model_bundle(artifact_dir)
    if not metadata:
        return {
            "model_loaded": False,
            "mode": "statistical_fallback",
            "message": "No trained ML artifact found. Using 14-day Moving Average statistical fallback.",
        }
    return {
        "model_loaded": True,
        "mode": "ml_artifact",
        **metadata,
    }


def generate_product_forecast(
    product_id: int,
    warehouse_id: int | None = None,
    horizon_days: int = 14,
    actor_id: int | None = None,
) -> dict:
    product = Product.query.get(product_id)
    if not product:
        raise NotFoundError(f"Product #{product_id} not found")
    if warehouse_id is not None and not Warehouse.query.get(warehouse_id):
        raise NotFoundError(f"Warehouse #{warehouse_id} not found")

    query = StockMovement.query.filter(
        StockMovement.product_id == product_id,
        StockMovement.movement_type == "STOCK_OUT",
        StockMovement.reason.in_(["SALE", "CONSUMPTION"]),
    )
    if warehouse_id is not None:
        query = query.filter(StockMovement.warehouse_id == warehouse_id)

    rows = query.order_by(StockMovement.movement_date.asc()).all()
    if rows:
        raw_df = pd.DataFrame([
            {
                "product_id": r.product_id,
                "warehouse_id": r.warehouse_id,
                "movement_type": r.movement_type,
                "reason": r.reason,
                "quantity": r.quantity,
                "movement_date": r.movement_date,
            }
            for r in rows
        ])
        daily_df = aggregate_daily_demand(
            raw_df,
            product_id=product_id,
            warehouse_id=warehouse_id,
            fill_missing_days=True,
            cap_outliers=True,
        )
    else:
        daily_df = pd.DataFrame(columns=["product_id", "date", "demand", "is_anomaly"])

    result = predict_recursive_demand(
        daily_history_df=daily_df,
        horizon_days=horizon_days,
        artifact_dir=current_app.config["ML_ARTIFACT_DIR"],
        min_history_days=current_app.config.get("ML_MIN_HISTORY_DAYS", 30),
        start_after_date=date.today(),
    )

    # Replace previous forecasts for this exact product + warehouse scope
    del_q = DemandForecast.query.filter(DemandForecast.product_id == product_id)
    if warehouse_id is None:
        del_q = del_q.filter(DemandForecast.warehouse_id.is_(None))
    else:
        del_q = del_q.filter(DemandForecast.warehouse_id == warehouse_id)
    del_q.delete()

    metrics = result.get("metrics") or {}
    saved = []
    for f in result["forecasts"]:
        rec = DemandForecast(
            product_id=product_id,
            warehouse_id=warehouse_id,
            forecast_date=date.fromisoformat(f["forecast_date"]),
            horizon_days=horizon_days,
            predicted_quantity=f["predicted_quantity"],
            lower_bound=f["lower_bound"],
            upper_bound=f["upper_bound"],
            model_name=result["model_name"],
            model_version=result["model_version"],
            mae=metrics.get("mae"),
            rmse=metrics.get("rmse"),
            wape=metrics.get("wape"),
            generated_by=actor_id,
            generated_at=utcnow(),
        )
        db.session.add(rec)
        saved.append(rec)

    # Calculate current stock & estimated stockout date
    if warehouse_id is not None:
        lvl = InventoryLevel.query.filter_by(product_id=product_id, warehouse_id=warehouse_id).first()
        current_stock = lvl.quantity_on_hand if lvl else 0
    else:
        current_stock = product.total_stock()

    running_stock = float(current_stock)
    estimated_stockout_date = None
    days_until_stockout = None
    for idx, f in enumerate(result["forecasts"], start=1):
        running_stock -= f["predicted_quantity"]
        if running_stock <= 0 and estimated_stockout_date is None:
            estimated_stockout_date = f["forecast_date"]
            days_until_stockout = idx

    dedup_key = f"PREDICTED_STOCKOUT:p:{product_id}:w:{warehouse_id or 'all'}"
    if days_until_stockout is not None and days_until_stockout <= product.lead_time_days:
        upsert_alert(
            alert_type="PREDICTED_STOCKOUT",
            severity="CRITICAL" if days_until_stockout <= max(2, product.lead_time_days // 2) else "HIGH",
            title=f"Predicted stockout: {product.sku}",
            message=(
                f"{product.name} ({product.sku}) is projected to stock out on {estimated_stockout_date} "
                f"({days_until_stockout} day(s)), before supplier lead time ({product.lead_time_days} days)."
            ),
            dedup_key=dedup_key,
            product_id=product_id,
            warehouse_id=warehouse_id,
        )
    else:
        resolve_alert_by_key(dedup_key)

    db.session.commit()

    # Last 90 days of historical daily demand for visualization
    history_tail = daily_df.tail(90) if not daily_df.empty else daily_df
    history_series = [
        {"date": pd.Timestamp(r["date"]).date().isoformat(), "demand": round(float(r["demand"]), 2)}
        for _, r in history_tail.iterrows()
    ]

    total_predicted = round(sum(f["predicted_quantity"] for f in result["forecasts"]), 2)
    return {
        "product": product.to_dict(warehouse_id=warehouse_id),
        "warehouse_id": warehouse_id,
        "horizon_days": horizon_days,
        "model_name": result["model_name"],
        "model_version": result["model_version"],
        "metrics": metrics,
        "used_fallback": result["used_fallback"],
        "fallback_reason": result["fallback_reason"],
        "current_stock": current_stock,
        "total_predicted_demand": total_predicted,
        "estimated_stockout_date": estimated_stockout_date,
        "days_until_stockout": days_until_stockout,
        "history": history_series,
        "forecasts": [s.to_dict() for s in saved],
    }


def get_product_forecasts(product_id: int, warehouse_id: int | None = None) -> dict:
    product = Product.query.get(product_id)
    if not product:
        raise NotFoundError(f"Product #{product_id} not found")

    q = DemandForecast.query.filter(DemandForecast.product_id == product_id)
    if warehouse_id is not None:
        q = q.filter(DemandForecast.warehouse_id == warehouse_id)
    else:
        q = q.filter(DemandForecast.warehouse_id.is_(None))
    forecasts = q.order_by(DemandForecast.forecast_date.asc()).all()

    mov_q = StockMovement.query.filter(
        StockMovement.product_id == product_id,
        StockMovement.movement_type == "STOCK_OUT",
        StockMovement.reason.in_(["SALE", "CONSUMPTION"]),
    )
    if warehouse_id is not None:
        mov_q = mov_q.filter(StockMovement.warehouse_id == warehouse_id)
    rows = mov_q.order_by(StockMovement.movement_date.asc()).all()
    if rows:
        raw_df = pd.DataFrame([
            {
                "product_id": r.product_id,
                "warehouse_id": r.warehouse_id,
                "movement_type": r.movement_type,
                "reason": r.reason,
                "quantity": r.quantity,
                "movement_date": r.movement_date,
            }
            for r in rows
        ])
        daily_df = aggregate_daily_demand(raw_df, product_id=product_id, warehouse_id=warehouse_id)
        history_series = [
            {"date": pd.Timestamp(r["date"]).date().isoformat(), "demand": round(float(r["demand"]), 2)}
            for _, r in daily_df.tail(90).iterrows()
        ]
    else:
        history_series = []

    return {
        "product": product.to_dict(warehouse_id=warehouse_id),
        "history": history_series,
        "forecasts": [f.to_dict() for f in forecasts],
    }
