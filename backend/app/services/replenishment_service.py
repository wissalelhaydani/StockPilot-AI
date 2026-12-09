import math
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import func
from app.extensions import db
from app.models.catalog import Product, Warehouse
from app.models.inventory import InventoryLevel, StockMovement
from app.models.procurement import PurchaseOrder, PurchaseOrderItem
from app.models.intelligence import DemandForecast, ReplenishmentRecommendation
from app.models.user import AppSetting
from app.services.procurement_service import create_purchase_order
from app.utils.errors import NotFoundError, ConflictError
from app.utils.audit import record_audit


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _get_coverage_days() -> int:
    setting = AppSetting.query.filter_by(setting_key="replenishment_coverage_days").first()
    try:
        return max(int(setting.setting_value), 7) if setting else 30
    except ValueError:
        return 30


def calculate_replenishment_metrics(
    current_stock: int,
    incoming_stock: int,
    avg_daily_demand: float,
    lead_time_days: int,
    safety_stock: int,
    minimum_stock: int,
    maximum_stock: int,
    coverage_days: int = 30,
    forecasted_horizon_demand: float | None = None,
) -> dict:
    """
    Pure business calculation for Reorder Point, Days of Stock, Recommended Qty, Urgency & Risk.
    Handles zero-demand and insufficient-history edge cases explicitly.
    """
    avg_daily = max(float(avg_daily_demand or 0.0), 0.0)
    lead_time = max(int(lead_time_days or 7), 1)
    safety = max(int(safety_stock or 0), 0)
    available = max(int(current_stock or 0), 0)
    incoming = max(int(incoming_stock or 0), 0)

    reorder_point = round(avg_daily * lead_time + safety, 2)
    forecasted_demand = (
        round(float(forecasted_horizon_demand), 2)
        if forecasted_horizon_demand is not None
        else round(avg_daily * lead_time, 2)
    )

    if avg_daily > 0:
        days_of_stock = round(available / avg_daily, 2)
    else:
        days_of_stock = None

    effective_position = available + incoming
    if avg_daily == 0:
        if available < minimum_stock:
            recommended_qty = max(minimum_stock - effective_position, 0)
        else:
            recommended_qty = 0
    else:
        target_stock = avg_daily * (lead_time + coverage_days) + safety
        if maximum_stock > 0:
            target_stock = min(target_stock, float(maximum_stock))
        recommended_qty = max(int(math.ceil(target_stock - effective_position)), 0)

    # Urgency & Stockout Risk
    if avg_daily == 0:
        if available <= 0 and minimum_stock > 0:
            urgency = "HIGH"
            risk_pct = 75.0
        elif available < minimum_stock:
            urgency = "MEDIUM"
            risk_pct = 40.0
        else:
            urgency = "LOW"
            risk_pct = 5.0
    else:
        if available <= 0 or (days_of_stock is not None and days_of_stock <= max(lead_time * 0.5, 2)):
            urgency = "CRITICAL"
            risk_pct = 95.0 if available <= 0 else min(92.0, round(100.0 - (days_of_stock / max(lead_time, 1)) * 40.0, 2))
        elif available <= reorder_point or (days_of_stock is not None and days_of_stock <= lead_time):
            urgency = "HIGH"
            risk_pct = min(80.0, round(60.0 + max(0.0, (reorder_point - available) / max(reorder_point, 1.0)) * 20.0, 2))
        elif effective_position <= reorder_point * 1.25 or (days_of_stock is not None and days_of_stock <= lead_time + 7):
            urgency = "MEDIUM"
            risk_pct = 38.0
        else:
            urgency = "LOW"
            risk_pct = 10.0

    return {
        "avg_daily_demand": round(avg_daily, 4),
        "forecasted_demand": forecasted_demand,
        "reorder_point": reorder_point,
        "expected_days_of_stock": days_of_stock,
        "recommended_order_qty": recommended_qty,
        "urgency": urgency,
        "stockout_risk_pct": round(risk_pct, 2),
    }


def _build_explanation(product: Product, metrics: dict, current_stock: int, incoming_stock: int) -> str:
    dos = metrics["expected_days_of_stock"]
    qty = metrics["recommended_order_qty"]
    if metrics["avg_daily_demand"] == 0:
        if qty > 0:
            return (
                f"Product {product.sku} has no recent outbound demand, but current stock ({current_stock} {product.unit}) "
                f"is below minimum threshold ({product.minimum_stock}). Consider ordering {qty} units to restore safety buffer."
            )
        return f"Product {product.sku} has zero recent demand and sufficient stock ({current_stock} {product.unit}). No order needed."

    days_to_safety = max(
        round((current_stock - product.safety_stock) / metrics["avg_daily_demand"], 1),
        0.0,
    )
    if qty > 0:
        incoming_note = f" ({incoming_stock} incoming on open POs)" if incoming_stock > 0 else ""
        return (
            f"Product {product.sku} is expected to reach its safety stock threshold within {days_to_safety} days "
            f"(total coverage: {dos} days). The supplier lead time is {product.lead_time_days} days{incoming_note}. "
            f"Consider ordering {qty} units."
        )
    return (
        f"Product {product.sku} has {dos} days of stock ({current_stock} units + {incoming_stock} incoming) "
        f"against a {product.lead_time_days}-day lead time. Stock position is healthy."
    )


def generate_and_list_recommendations(warehouse_id: int | None = None, refresh: bool = True) -> list[dict]:
    if not refresh:
        q = ReplenishmentRecommendation.query.filter_by(status="OPEN")
        if warehouse_id is not None:
            q = q.filter_by(warehouse_id=warehouse_id)
        else:
            q = q.filter(ReplenishmentRecommendation.warehouse_id.is_(None))
        existing = q.order_by(ReplenishmentRecommendation.stockout_risk_pct.desc()).all()
        if existing:
            return [r.to_dict() for r in existing]

    coverage_days = _get_coverage_days()
    lookback_start = utcnow() - timedelta(days=30)
    products = Product.query.filter_by(status="ACTIVE").all()

    # Aggregate 30-day sales/consumption demand per product
    demand_q = db.session.query(
        StockMovement.product_id,
        func.coalesce(func.sum(StockMovement.quantity), 0),
    ).filter(
        StockMovement.movement_type == "STOCK_OUT",
        StockMovement.reason.in_(["SALE", "CONSUMPTION"]),
        StockMovement.movement_date >= lookback_start,
    )
    if warehouse_id is not None:
        demand_q = demand_q.filter(StockMovement.warehouse_id == warehouse_id)
    demand_map = {pid: float(total) / 30.0 for pid, total in demand_q.group_by(StockMovement.product_id).all()}

    # Aggregate incoming stock from open POs
    po_q = (
        db.session.query(
            PurchaseOrderItem.product_id,
            func.coalesce(func.sum(PurchaseOrderItem.quantity_ordered - PurchaseOrderItem.quantity_received), 0),
        )
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .filter(PurchaseOrder.status.in_(["APPROVED", "ORDERED", "PARTIALLY_RECEIVED"]))
    )
    if warehouse_id is not None:
        po_q = po_q.filter(PurchaseOrder.warehouse_id == warehouse_id)
    incoming_map = {pid: int(qty) for pid, qty in po_q.group_by(PurchaseOrderItem.product_id).all()}

    # Aggregate stock levels
    lvl_q = db.session.query(
        InventoryLevel.product_id,
        func.coalesce(func.sum(InventoryLevel.quantity_on_hand - InventoryLevel.reserved_quantity), 0),
    )
    if warehouse_id is not None:
        lvl_q = lvl_q.filter(InventoryLevel.warehouse_id == warehouse_id)
    stock_map = {pid: max(int(qty), 0) for pid, qty in lvl_q.group_by(InventoryLevel.product_id).all()}

    # Latest persisted ML forecasts sum if available
    forecast_q = db.session.query(
        DemandForecast.product_id,
        func.coalesce(func.avg(DemandForecast.predicted_quantity), 0),
    ).filter(DemandForecast.forecast_date >= date.today())
    if warehouse_id is not None:
        forecast_q = forecast_q.filter(DemandForecast.warehouse_id == warehouse_id)
    else:
        forecast_q = forecast_q.filter(DemandForecast.warehouse_id.is_(None))
    forecast_daily_map = {pid: float(avg_pred) for pid, avg_pred in forecast_q.group_by(DemandForecast.product_id).all()}

    # Clear previous OPEN recommendations for this warehouse scope
    del_q = ReplenishmentRecommendation.query.filter_by(status="OPEN")
    if warehouse_id is not None:
        del_q = del_q.filter_by(warehouse_id=warehouse_id)
    else:
        del_q = del_q.filter(ReplenishmentRecommendation.warehouse_id.is_(None))
    del_q.delete()

    created = []
    for p in products:
        current_stock = stock_map.get(p.id, 0)
        incoming = incoming_map.get(p.id, 0)
        hist_daily = demand_map.get(p.id, 0.0)
        ml_daily = forecast_daily_map.get(p.id)
        effective_daily = ml_daily if (ml_daily is not None and ml_daily > 0) else hist_daily
        forecast_horizon = effective_daily * p.lead_time_days

        calc = calculate_replenishment_metrics(
            current_stock=current_stock,
            incoming_stock=incoming,
            avg_daily_demand=effective_daily,
            lead_time_days=p.lead_time_days,
            safety_stock=p.safety_stock,
            minimum_stock=p.minimum_stock,
            maximum_stock=p.maximum_stock,
            coverage_days=coverage_days,
            forecasted_horizon_demand=forecast_horizon,
        )
        explanation = _build_explanation(p, calc, current_stock, incoming)

        rec = ReplenishmentRecommendation(
            product_id=p.id,
            warehouse_id=warehouse_id,
            current_stock=current_stock,
            incoming_stock=incoming,
            avg_daily_demand=calc["avg_daily_demand"],
            forecasted_demand=calc["forecasted_demand"],
            lead_time_days=p.lead_time_days,
            safety_stock=p.safety_stock,
            reorder_point=calc["reorder_point"],
            expected_days_of_stock=calc["expected_days_of_stock"],
            recommended_order_qty=calc["recommended_order_qty"],
            urgency=calc["urgency"],
            stockout_risk_pct=calc["stockout_risk_pct"],
            explanation=explanation,
            status="OPEN",
            generated_at=utcnow(),
        )
        db.session.add(rec)
        created.append(rec)

    db.session.commit()
    urgency_rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    created.sort(key=lambda r: (urgency_rank.get(r.urgency, 4), -float(r.stockout_risk_pct)))
    return [r.to_dict() for r in created]


def convert_recommendation_to_po_draft(rec_id: int, actor_id: int, warehouse_id: int | None = None) -> dict:
    rec = ReplenishmentRecommendation.query.get(rec_id)
    if not rec:
        raise NotFoundError(f"Recommendation #{rec_id} not found")
    if rec.status == "CONVERTED_TO_PO":
        raise ConflictError("Recommendation has already been converted to a purchase order")
    if rec.recommended_order_qty <= 0:
        raise ConflictError("Recommended order quantity is 0; no purchase order needed")

    product = rec.product
    target_wh_id = warehouse_id or rec.warehouse_id
    if not target_wh_id:
        wh = Warehouse.query.filter_by(is_active=True).order_by(Warehouse.id.asc()).first()
        if not wh:
            raise NotFoundError("No active warehouse available")
        target_wh_id = wh.id

    expected_date = date.today() + timedelta(days=product.lead_time_days)
    po = create_purchase_order(
        {
            "supplier_id": product.supplier_id,
            "warehouse_id": target_wh_id,
            "order_date": date.today(),
            "expected_delivery_date": expected_date,
            "status": "DRAFT",
            "notes": f"Draft generated from AI Replenishment Recommendation #{rec.id}: {rec.explanation}",
            "items": [
                {
                    "product_id": product.id,
                    "quantity_ordered": rec.recommended_order_qty,
                    "unit_cost": float(product.purchase_price),
                }
            ],
        },
        actor_id=actor_id,
    )
    rec.status = "CONVERTED_TO_PO"
    rec.purchase_order_id = po.id
    record_audit(actor_id, "CONVERT_RECOMMENDATION_TO_PO", "replenishment_recommendation", rec.id, {"po_id": po.id})
    db.session.commit()
    return {"recommendation": rec.to_dict(), "purchase_order": po.to_dict()}
