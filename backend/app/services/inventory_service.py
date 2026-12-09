from datetime import datetime, timezone
from app.extensions import db
from app.models.catalog import Product, Warehouse
from app.models.inventory import InventoryLevel, StockMovement
from app.services.alert_service import evaluate_product_stock_alerts
from app.utils.errors import BadRequestError, NotFoundError, ConflictError
from app.utils.audit import record_audit


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _get_or_create_inventory_locked(product_id: int, warehouse_id: int) -> InventoryLevel:
    lvl = (
        InventoryLevel.query.filter_by(product_id=product_id, warehouse_id=warehouse_id)
        .with_for_update()
        .first()
    )
    if not lvl:
        lvl = InventoryLevel(
            product_id=product_id,
            warehouse_id=warehouse_id,
            quantity_on_hand=0,
            reserved_quantity=0,
        )
        db.session.add(lvl)
        db.session.flush()
    return lvl


def create_stock_movement(data: dict, actor_id: int, commit: bool = True) -> list[StockMovement]:
    product_id = data["product_id"]
    warehouse_id = data["warehouse_id"]
    target_warehouse_id = data.get("target_warehouse_id")
    movement_type = data["movement_type"]
    quantity = int(data["quantity"])
    reason = data.get("reason", "OTHER")
    reference = data.get("reference")
    notes = data.get("notes")
    adjustment_direction = data.get("adjustment_direction", "INCREASE")

    if quantity <= 0:
        raise BadRequestError("Movement quantity must be strictly positive (> 0)")

    product = Product.query.get(product_id)
    if not product:
        raise NotFoundError(f"Product #{product_id} not found")
    if product.status == "ARCHIVED":
        raise BadRequestError("Cannot record stock movements for an archived product")

    warehouse = Warehouse.query.get(warehouse_id)
    if not warehouse or not warehouse.is_active:
        raise NotFoundError(f"Active warehouse #{warehouse_id} not found")

    now = data.get("movement_date") or utcnow()
    created_movements = []

    try:
        if movement_type == "TRANSFER":
            if not target_warehouse_id or target_warehouse_id == warehouse_id:
                raise BadRequestError("Valid distinct target_warehouse_id is required for TRANSFER")
            target_wh = Warehouse.query.get(target_warehouse_id)
            if not target_wh or not target_wh.is_active:
                raise NotFoundError(f"Active target warehouse #{target_warehouse_id} not found")

            # Lock in deterministic warehouse_id order to prevent deadlocks
            first_wh, second_wh = sorted([warehouse_id, target_warehouse_id])
            lvl_first = _get_or_create_inventory_locked(product_id, first_wh)
            lvl_second = _get_or_create_inventory_locked(product_id, second_wh)
            src_lvl = lvl_first if lvl_first.warehouse_id == warehouse_id else lvl_second
            dst_lvl = lvl_second if lvl_second.warehouse_id == target_warehouse_id else lvl_first

            if src_lvl.available_quantity < quantity:
                raise ConflictError(
                    f"Insufficient available stock in {warehouse.name}: "
                    f"available {src_lvl.available_quantity}, requested {quantity}"
                )

            src_before = src_lvl.quantity_on_hand
            src_after = src_before - quantity
            src_lvl.quantity_on_hand = src_after

            dst_before = dst_lvl.quantity_on_hand
            dst_after = dst_before + quantity
            dst_lvl.quantity_on_hand = dst_after

            mov_out = StockMovement(
                product_id=product_id,
                warehouse_id=warehouse_id,
                target_warehouse_id=target_warehouse_id,
                movement_type="TRANSFER_OUT",
                quantity=quantity,
                quantity_before=src_before,
                quantity_after=src_after,
                reason="TRANSFER",
                reference=reference,
                notes=notes,
                user_id=actor_id,
                movement_date=now,
            )
            mov_in = StockMovement(
                product_id=product_id,
                warehouse_id=target_warehouse_id,
                target_warehouse_id=warehouse_id,
                movement_type="TRANSFER_IN",
                quantity=quantity,
                quantity_before=dst_before,
                quantity_after=dst_after,
                reason="TRANSFER",
                reference=reference,
                notes=notes,
                user_id=actor_id,
                movement_date=now,
            )
            db.session.add(mov_out)
            db.session.add(mov_in)
            db.session.flush()
            evaluate_product_stock_alerts(product_id, warehouse_id)
            evaluate_product_stock_alerts(product_id, target_warehouse_id)
            evaluate_product_stock_alerts(product_id)
            created_movements = [mov_out, mov_in]

        else:
            lvl = _get_or_create_inventory_locked(product_id, warehouse_id)
            before = lvl.quantity_on_hand

            is_outbound = movement_type == "STOCK_OUT" or (
                movement_type == "ADJUSTMENT" and adjustment_direction == "DECREASE"
            )
            if is_outbound:
                if lvl.available_quantity < quantity:
                    raise ConflictError(
                        f"Insufficient available stock in {warehouse.name}: "
                        f"available {lvl.available_quantity}, requested {quantity}"
                    )
                after = before - quantity
            else:
                after = before + quantity

            lvl.quantity_on_hand = after
            mov = StockMovement(
                product_id=product_id,
                warehouse_id=warehouse_id,
                movement_type=movement_type,
                quantity=quantity,
                quantity_before=before,
                quantity_after=after,
                reason=reason,
                reference=reference,
                notes=notes,
                user_id=actor_id,
                movement_date=now,
            )
            db.session.add(mov)
            db.session.flush()
            evaluate_product_stock_alerts(product_id, warehouse_id)
            evaluate_product_stock_alerts(product_id)
            created_movements = [mov]

        record_audit(
            actor_id,
            f"STOCK_{movement_type}",
            "product",
            product_id,
            {
                "warehouse_id": warehouse_id,
                "target_warehouse_id": target_warehouse_id,
                "quantity": quantity,
                "reason": reason,
            },
        )
        if commit:
            db.session.commit()
        return created_movements

    except Exception:
        if commit:
            db.session.rollback()
        raise
