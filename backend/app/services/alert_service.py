from datetime import date, datetime, timezone
from app.extensions import db
from app.models.intelligence import Alert
from app.models.catalog import Product
from app.models.inventory import InventoryLevel
from app.models.procurement import PurchaseOrder
from app.utils.errors import NotFoundError


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def upsert_alert(
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    dedup_key: str,
    product_id: int | None = None,
    warehouse_id: int | None = None,
    purchase_order_id: int | None = None,
):
    existing = Alert.query.filter_by(dedup_key=dedup_key).first()
    if existing:
        existing.severity = severity
        existing.title = title
        existing.message = message
        existing.is_resolved = False
        existing.updated_at = utcnow()
        return existing

    alert = Alert(
        alert_type=alert_type,
        severity=severity,
        product_id=product_id,
        warehouse_id=warehouse_id,
        purchase_order_id=purchase_order_id,
        title=title,
        message=message,
        dedup_key=dedup_key,
        is_read=False,
        is_resolved=False,
    )
    db.session.add(alert)
    return alert


def resolve_alert_by_key(dedup_key: str):
    existing = Alert.query.filter_by(dedup_key=dedup_key, is_resolved=False).first()
    if existing:
        existing.is_resolved = True
        existing.updated_at = utcnow()


def evaluate_product_stock_alerts(product_id: int, warehouse_id: int | None = None):
    product = Product.query.get(product_id)
    if not product or product.status != "ACTIVE":
        return

    if warehouse_id is not None:
        lvl = InventoryLevel.query.filter_by(
            product_id=product_id, warehouse_id=warehouse_id
        ).first()
        qty = lvl.quantity_on_hand if lvl else 0
        scope_label = f"warehouse #{warehouse_id}"
        if lvl and lvl.warehouse:
            scope_label = lvl.warehouse.name
        key_suffix = f"p:{product_id}:w:{warehouse_id}"
    else:
        qty = product.total_stock()
        scope_label = "all warehouses"
        key_suffix = f"p:{product_id}:all"

    out_key = f"OUT_OF_STOCK:{key_suffix}"
    low_key = f"LOW_STOCK:{key_suffix}"
    over_key = f"OVERSTOCK:{key_suffix}"

    if qty <= 0:
        upsert_alert(
            alert_type="OUT_OF_STOCK",
            severity="CRITICAL",
            title=f"Out of stock: {product.sku}",
            message=f"{product.name} ({product.sku}) has 0 units on hand in {scope_label}.",
            dedup_key=out_key,
            product_id=product_id,
            warehouse_id=warehouse_id,
        )
        resolve_alert_by_key(low_key)
        resolve_alert_by_key(over_key)
    elif qty <= product.minimum_stock:
        severity = "HIGH" if qty <= max(1, product.minimum_stock // 2) else "MEDIUM"
        upsert_alert(
            alert_type="LOW_STOCK",
            severity=severity,
            title=f"Low stock: {product.sku}",
            message=(
                f"{product.name} ({product.sku}) is at {qty} {product.unit} in {scope_label} "
                f"(minimum threshold: {product.minimum_stock})."
            ),
            dedup_key=low_key,
            product_id=product_id,
            warehouse_id=warehouse_id,
        )
        resolve_alert_by_key(out_key)
        resolve_alert_by_key(over_key)
    elif warehouse_id is None and qty > product.maximum_stock:
        upsert_alert(
            alert_type="OVERSTOCK",
            severity="LOW",
            title=f"Overstock detected: {product.sku}",
            message=(
                f"{product.name} ({product.sku}) has {qty} {product.unit}, exceeding "
                f"maximum stock ({product.maximum_stock})."
            ),
            dedup_key=over_key,
            product_id=product_id,
            warehouse_id=warehouse_id,
        )
        resolve_alert_by_key(out_key)
        resolve_alert_by_key(low_key)
    else:
        resolve_alert_by_key(out_key)
        resolve_alert_by_key(low_key)
        resolve_alert_by_key(over_key)


def scan_delayed_purchase_orders():
    today = date.today()
    delayed_pos = PurchaseOrder.query.filter(
        PurchaseOrder.status.in_(["APPROVED", "ORDERED", "PARTIALLY_RECEIVED"]),
        PurchaseOrder.expected_delivery_date.isnot(None),
        PurchaseOrder.expected_delivery_date < today,
    ).all()
    for po in delayed_pos:
        days_late = (today - po.expected_delivery_date).days
        upsert_alert(
            alert_type="DELAYED_PO",
            severity="HIGH" if days_late >= 5 else "MEDIUM",
            title=f"Delayed Purchase Order: {po.po_number}",
            message=(
                f"Purchase order {po.po_number} from {po.supplier.company_name if po.supplier else 'supplier'} "
                f"is {days_late} day(s) past expected delivery ({po.expected_delivery_date.isoformat()})."
            ),
            dedup_key=f"DELAYED_PO:{po.id}",
            purchase_order_id=po.id,
            warehouse_id=po.warehouse_id,
        )


def mark_alert_read(alert_id: int, user_id: int) -> Alert:
    alert = Alert.query.get(alert_id)
    if not alert:
        raise NotFoundError(f"Alert #{alert_id} not found")
    alert.is_read = True
    alert.read_by = user_id
    alert.read_at = utcnow()
    db.session.commit()
    return alert


def mark_all_alerts_read(user_id: int) -> int:
    now = utcnow()
    count = (
        Alert.query.filter_by(is_read=False, is_resolved=False)
        .update({"is_read": True, "read_by": user_id, "read_at": now})
    )
    db.session.commit()
    return count
