from datetime import date, datetime, timedelta, timezone
from collections import defaultdict
from app.extensions import db
from app.models.catalog import Category, Product
from app.models.inventory import InventoryLevel, StockMovement
from app.models.procurement import PurchaseOrder
from app.models.intelligence import Alert, DemandForecast
from app.models.user import AuditLog


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _filtered_products(category_id=None):
    q = Product.query.filter_by(status="ACTIVE")
    if category_id:
        q = q.filter_by(category_id=int(category_id))
    return q.all()


def get_dashboard_kpis(days: int = 30, category_id: int | None = None, warehouse_id: int | None = None) -> dict:
    days = max(int(days or 30), 1)
    products = _filtered_products(category_id)
    product_ids = [p.id for p in products]

    if not product_ids:
        return {
            "total_products": 0,
            "total_stock_units": 0,
            "inventory_value": 0.0,
            "low_stock_products": 0,
            "out_of_stock_products": 0,
            "pending_purchase_orders": 0,
            "estimated_stockout_risk_pct": 0.0,
            "inventory_turnover": None,
            "unread_alerts": 0,
        }

    lvl_q = InventoryLevel.query.filter(InventoryLevel.product_id.in_(product_ids))
    if warehouse_id:
        lvl_q = lvl_q.filter(InventoryLevel.warehouse_id == int(warehouse_id))
    stock_by_product = defaultdict(int)
    for lvl in lvl_q.all():
        stock_by_product[lvl.product_id] += lvl.quantity_on_hand

    total_units = 0
    inventory_value = 0.0
    low_stock_count = 0
    out_of_stock_count = 0
    at_risk_count = 0

    for p in products:
        qty = stock_by_product.get(p.id, 0)
        total_units += qty
        inventory_value += qty * float(p.purchase_price)
        if qty <= 0:
            out_of_stock_count += 1
            at_risk_count += 1
        elif qty <= p.minimum_stock:
            low_stock_count += 1
            at_risk_count += 1
        elif qty <= p.safety_stock:
            at_risk_count += 1

    po_q = PurchaseOrder.query.filter(
        PurchaseOrder.status.in_(["DRAFT", "PENDING", "APPROVED", "ORDERED", "PARTIALLY_RECEIVED"])
    )
    if warehouse_id:
        po_q = po_q.filter(PurchaseOrder.warehouse_id == int(warehouse_id))
    pending_pos = po_q.count()

    # Inventory turnover = COGS over period / current inventory value (annualized)
    since = utcnow() - timedelta(days=days)
    cogs_q = StockMovement.query.filter(
        StockMovement.product_id.in_(product_ids),
        StockMovement.movement_type == "STOCK_OUT",
        StockMovement.reason.in_(["SALE", "CONSUMPTION"]),
        StockMovement.movement_date >= since,
    )
    if warehouse_id:
        cogs_q = cogs_q.filter(StockMovement.warehouse_id == int(warehouse_id))
    price_map = {p.id: float(p.purchase_price) for p in products}
    cogs_period = sum(m.quantity * price_map.get(m.product_id, 0.0) for m in cogs_q.all())
    annualized_cogs = cogs_period * (365.0 / days)
    turnover = round(annualized_cogs / inventory_value, 2) if inventory_value > 0 and cogs_period > 0 else None

    risk_pct = round((at_risk_count / len(products)) * 100.0, 1) if products else 0.0
    unread_alerts = Alert.query.filter_by(is_read=False, is_resolved=False).count()

    return {
        "total_products": len(products),
        "total_stock_units": int(total_units),
        "inventory_value": round(inventory_value, 2),
        "low_stock_products": low_stock_count,
        "out_of_stock_products": out_of_stock_count,
        "pending_purchase_orders": pending_pos,
        "estimated_stockout_risk_pct": risk_pct,
        "inventory_turnover": turnover,
        "unread_alerts": unread_alerts,
    }


def get_dashboard_charts(days: int = 30, category_id: int | None = None, warehouse_id: int | None = None) -> dict:
    days = max(int(days or 30), 7)
    products = _filtered_products(category_id)
    product_map = {p.id: p for p in products}
    product_ids = list(product_map.keys())
    today = date.today()
    start_date = today - timedelta(days=days - 1)
    since_dt = datetime.combine(start_date, datetime.min.time())

    # 1. Inbound vs Outbound daily series
    date_labels = [(start_date + timedelta(days=i)).isoformat() for i in range(days)]
    inbound_daily = {d: 0 for d in date_labels}
    outbound_daily = {d: 0 for d in date_labels}
    demand_by_product = defaultdict(int)
    net_delta_daily = {d: 0.0 for d in date_labels}

    if product_ids:
        mov_q = StockMovement.query.filter(
            StockMovement.product_id.in_(product_ids),
            StockMovement.movement_date >= since_dt,
        )
        if warehouse_id:
            mov_q = mov_q.filter(StockMovement.warehouse_id == int(warehouse_id))

        for m in mov_q.all():
            d_str = m.movement_date.date().isoformat()
            unit_cost = float(product_map[m.product_id].purchase_price) if m.product_id in product_map else 0.0
            if m.movement_type in ("STOCK_IN", "TRANSFER_IN"):
                if d_str in inbound_daily:
                    inbound_daily[d_str] += m.quantity
                    net_delta_daily[d_str] += m.quantity * unit_cost
            elif m.movement_type in ("STOCK_OUT", "TRANSFER_OUT"):
                if d_str in outbound_daily:
                    outbound_daily[d_str] += m.quantity
                    net_delta_daily[d_str] -= m.quantity * unit_cost
                if m.movement_type == "STOCK_OUT" and m.reason in ("SALE", "CONSUMPTION"):
                    demand_by_product[m.product_id] += m.quantity

    # 2. Stock distribution by category
    cat_units = defaultdict(int)
    cat_value = defaultdict(float)
    if product_ids:
        lvl_q = InventoryLevel.query.filter(InventoryLevel.product_id.in_(product_ids))
        if warehouse_id:
            lvl_q = lvl_q.filter(InventoryLevel.warehouse_id == int(warehouse_id))
        for lvl in lvl_q.all():
            p = product_map.get(lvl.product_id)
            if p and p.category:
                cat_units[p.category.name] += lvl.quantity_on_hand
                cat_value[p.category.name] += lvl.quantity_on_hand * float(p.purchase_price)

    # 3. Top demanded products
    top_demanded = [
        {
            "product_id": pid,
            "sku": product_map[pid].sku,
            "name": product_map[pid].name,
            "units_demanded": qty,
        }
        for pid, qty in sorted(demand_by_product.items(), key=lambda kv: kv[1], reverse=True)[:8]
        if pid in product_map
    ]

    # 4. Inventory value evolution (backward reconstruction from current inventory value)
    current_total_value = sum(cat_value.values())
    val_series = []
    running_val = current_total_value
    for d_str in reversed(date_labels):
        val_series.append({"date": d_str, "value": round(max(running_val, 0.0), 2)})
        running_val -= net_delta_daily.get(d_str, 0.0)
    val_series.reverse()

    # 5. Actual vs Forecasted demand
    forecast_q = DemandForecast.query.filter(DemandForecast.forecast_date >= start_date)
    if product_ids:
        forecast_q = forecast_q.filter(DemandForecast.product_id.in_(product_ids))
    if warehouse_id:
        forecast_q = forecast_q.filter(DemandForecast.warehouse_id == int(warehouse_id))
    forecast_daily = defaultdict(float)
    for f in forecast_q.all():
        forecast_daily[f.forecast_date.isoformat()] += float(f.predicted_quantity)

    all_forecast_dates = sorted(set(date_labels) | set(forecast_daily.keys()))
    actual_vs_forecast = [
        {
            "date": d,
            "actual": outbound_daily.get(d),
            "forecast": round(forecast_daily[d], 2) if d in forecast_daily else None,
        }
        for d in all_forecast_dates
    ]

    # 6. Recent alerts & activity
    recent_alerts = [
        a.to_dict()
        for a in Alert.query.filter_by(is_resolved=False).order_by(Alert.created_at.desc()).limit(6).all()
    ]
    recent_activity = [
        log.to_dict()
        for log in AuditLog.query.order_by(AuditLog.created_at.desc()).limit(8).all()
    ]

    return {
        "movements_trend": [
            {"date": d, "inbound": inbound_daily[d], "outbound": outbound_daily[d]}
            for d in date_labels
        ],
        "stock_by_category": [
            {"category": k, "units": cat_units[k], "value": round(cat_value[k], 2)}
            for k in sorted(cat_units.keys(), key=lambda c: cat_value[c], reverse=True)
        ],
        "top_demanded_products": top_demanded,
        "inventory_value_trend": val_series,
        "actual_vs_forecast": actual_vs_forecast,
        "recent_alerts": recent_alerts,
        "recent_activity": recent_activity,
    }
