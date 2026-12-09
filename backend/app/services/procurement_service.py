from datetime import date, datetime, timezone
from decimal import Decimal
import uuid
from app.extensions import db
from app.models.catalog import Product, Supplier, Warehouse
from app.models.procurement import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseReceipt,
    PurchaseReceiptItem,
)
from app.services.inventory_service import create_stock_movement
from app.services.alert_service import resolve_alert_by_key
from app.utils.errors import BadRequestError, NotFoundError, ConflictError
from app.utils.audit import record_audit


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _generate_po_number() -> str:
    year = date.today().year
    count = PurchaseOrder.query.count() + 1
    candidate = f"PO-{year}-{count:04d}"
    while PurchaseOrder.query.filter_by(po_number=candidate).first():
        count += 1
        candidate = f"PO-{year}-{count:04d}"
    return candidate


def create_purchase_order(data: dict, actor_id: int) -> PurchaseOrder:
    supplier = Supplier.query.get(data["supplier_id"])
    if not supplier:
        raise NotFoundError(f"Supplier #{data['supplier_id']} not found")
    warehouse = Warehouse.query.get(data["warehouse_id"])
    if not warehouse:
        raise NotFoundError(f"Warehouse #{data['warehouse_id']} not found")

    seen_products = set()
    items_to_add = []
    total_amount = Decimal("0.00")

    for raw_item in data["items"]:
        pid = raw_item["product_id"]
        if pid in seen_products:
            raise BadRequestError(f"Duplicate product #{pid} in purchase order items")
        seen_products.add(pid)
        product = Product.query.get(pid)
        if not product:
            raise NotFoundError(f"Product #{pid} not found")

        qty = int(raw_item["quantity_ordered"])
        unit_cost = Decimal(
            str(raw_item["unit_cost"] if raw_item.get("unit_cost") is not None else product.purchase_price)
        ).quantize(Decimal("0.01"))
        line_total = (unit_cost * qty).quantize(Decimal("0.01"))
        total_amount += line_total
        items_to_add.append(
            PurchaseOrderItem(
                product_id=pid,
                quantity_ordered=qty,
                quantity_received=0,
                unit_cost=unit_cost,
                line_total=line_total,
            )
        )

    po = PurchaseOrder(
        po_number=_generate_po_number(),
        supplier_id=supplier.id,
        warehouse_id=warehouse.id,
        status=data.get("status", "DRAFT"),
        order_date=data.get("order_date") or date.today(),
        expected_delivery_date=data.get("expected_delivery_date"),
        total_amount=total_amount,
        notes=data.get("notes"),
        created_by=actor_id,
    )
    if po.status in ("APPROVED", "ORDERED"):
        po.approved_by = actor_id

    db.session.add(po)
    db.session.flush()
    for item in items_to_add:
        item.purchase_order_id = po.id
        db.session.add(item)

    record_audit(
        actor_id,
        "CREATE_PURCHASE_ORDER",
        "purchase_order",
        po.id,
        {"po_number": po.po_number, "total_amount": float(total_amount)},
    )
    db.session.commit()
    return po


def update_purchase_order(po_id: int, data: dict, actor_id: int) -> PurchaseOrder:
    po = PurchaseOrder.query.get(po_id)
    if not po:
        raise NotFoundError(f"Purchase order #{po_id} not found")

    if po.status in ("RECEIVED", "CANCELLED"):
        raise ConflictError(f"Cannot modify purchase order in '{po.status}' status")

    if "status" in data:
        new_status = data["status"]
        if new_status == "CANCELLED" and po.status == "PARTIALLY_RECEIVED":
            raise ConflictError("Cannot cancel a partially received purchase order")
        po.status = new_status
        if new_status in ("APPROVED", "ORDERED") and not po.approved_by:
            po.approved_by = actor_id
    if "expected_delivery_date" in data:
        po.expected_delivery_date = data["expected_delivery_date"]
    if "notes" in data:
        po.notes = data["notes"]

    record_audit(actor_id, "UPDATE_PURCHASE_ORDER", "purchase_order", po.id, {"status": po.status})
    db.session.commit()
    return po


def receive_purchase_order(po_id: int, data: dict, actor_id: int) -> dict:
    idempotency_key = data.get("idempotency_key")
    if idempotency_key:
        existing_receipt = PurchaseReceipt.query.filter_by(idempotency_key=idempotency_key).first()
        if existing_receipt:
            raise ConflictError(
                f"Receipt with idempotency_key '{idempotency_key}' was already processed ({existing_receipt.receipt_number})"
            )

    try:
        po = PurchaseOrder.query.filter_by(id=po_id).with_for_update().first()
        if not po:
            raise NotFoundError(f"Purchase order #{po_id} not found")

        if po.status in ("DRAFT", "PENDING", "CANCELLED"):
            raise ConflictError(f"Purchase order must be APPROVED or ORDERED before receiving (current: {po.status})")
        if po.status == "RECEIVED":
            raise ConflictError("Purchase order has already been fully received")

        receipt_number = f"RCP-{date.today().year}-{uuid.uuid4().hex[:6].upper()}"
        receipt = PurchaseReceipt(
            receipt_number=receipt_number,
            purchase_order_id=po.id,
            warehouse_id=po.warehouse_id,
            received_by=actor_id,
            received_at=utcnow(),
            notes=data.get("notes"),
            idempotency_key=idempotency_key,
        )
        db.session.add(receipt)
        db.session.flush()

        po_items = (
            PurchaseOrderItem.query.filter_by(purchase_order_id=po.id)
            .with_for_update()
            .all()
        )
        item_map = {it.id: it for it in po_items}

        for recv_item in data["items"]:
            po_item_id = recv_item["purchase_order_item_id"]
            qty = int(recv_item["quantity_received"])
            po_item = item_map.get(po_item_id)
            if not po_item:
                raise BadRequestError(f"Order item #{po_item_id} does not belong to purchase order #{po.id}")

            remaining = po_item.quantity_ordered - po_item.quantity_received
            if remaining <= 0:
                raise ConflictError(f"Order item #{po_item_id} ({po_item.product.sku}) is already fully received")
            if qty > remaining:
                raise BadRequestError(
                    f"Cannot receive {qty} units for {po_item.product.sku}; only {remaining} remaining"
                )

            po_item.quantity_received += qty
            db.session.add(
                PurchaseReceiptItem(
                    purchase_receipt_id=receipt.id,
                    purchase_order_item_id=po_item.id,
                    product_id=po_item.product_id,
                    quantity_received=qty,
                )
            )
            create_stock_movement(
                {
                    "product_id": po_item.product_id,
                    "warehouse_id": po.warehouse_id,
                    "movement_type": "STOCK_IN",
                    "quantity": qty,
                    "reason": "PURCHASE_RECEIPT",
                    "reference": f"{po.po_number}/{receipt_number}",
                    "notes": data.get("notes") or f"Goods received against {po.po_number}",
                },
                actor_id=actor_id,
                commit=False,
            )

        all_received = all(it.quantity_received >= it.quantity_ordered for it in po_items)
        any_received = any(it.quantity_received > 0 for it in po_items)
        if all_received:
            po.status = "RECEIVED"
            po.received_date = date.today()
            resolve_alert_by_key(f"DELAYED_PO:{po.id}")
        elif any_received:
            po.status = "PARTIALLY_RECEIVED"

        record_audit(
            actor_id,
            "RECEIVE_PURCHASE_ORDER",
            "purchase_order",
            po.id,
            {"receipt_number": receipt_number, "status": po.status},
        )
        db.session.commit()
        return {"purchase_order": po.to_dict(), "receipt": receipt.to_dict()}

    except Exception:
        db.session.rollback()
        raise
