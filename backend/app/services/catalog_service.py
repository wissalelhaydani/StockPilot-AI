import csv
import io
from sqlalchemy import func
from app.extensions import db
from app.models.catalog import Category, Supplier, Warehouse, Product
from app.models.inventory import InventoryLevel, StockMovement
from app.models.procurement import PurchaseOrder, PurchaseOrderItem
from app.services.alert_service import evaluate_product_stock_alerts
from app.utils.errors import ConflictError, NotFoundError, BadRequestError
from app.utils.audit import record_audit


# --- Categories ---
def create_category(data: dict, actor_id: int) -> Category:
    if Category.query.filter((Category.code == data["code"]) | (Category.name == data["name"])).first():
        raise ConflictError("Category with this code or name already exists")
    cat = Category(**data)
    db.session.add(cat)
    db.session.flush()
    record_audit(actor_id, "CREATE_CATEGORY", "category", cat.id, {"name": cat.name})
    db.session.commit()
    return cat


def update_category(cat_id: int, data: dict, actor_id: int) -> Category:
    cat = Category.query.get(cat_id)
    if not cat:
        raise NotFoundError(f"Category #{cat_id} not found")
    dup = Category.query.filter(
        Category.id != cat_id,
        (Category.code == data["code"]) | (Category.name == data["name"]),
    ).first()
    if dup:
        raise ConflictError("Another category already uses this code or name")
    cat.code = data["code"]
    cat.name = data["name"]
    cat.description = data.get("description")
    record_audit(actor_id, "UPDATE_CATEGORY", "category", cat.id)
    db.session.commit()
    return cat


def delete_category(cat_id: int, actor_id: int):
    cat = Category.query.get(cat_id)
    if not cat:
        raise NotFoundError(f"Category #{cat_id} not found")
    if cat.products.count() > 0:
        raise ConflictError("Cannot delete category with assigned products")
    db.session.delete(cat)
    record_audit(actor_id, "DELETE_CATEGORY", "category", cat_id)
    db.session.commit()


# --- Warehouses ---
def create_warehouse(data: dict, actor_id: int) -> Warehouse:
    if Warehouse.query.filter_by(code=data["code"]).first():
        raise ConflictError(f"Warehouse code '{data['code']}' already exists")
    wh = Warehouse(**data)
    db.session.add(wh)
    db.session.flush()
    record_audit(actor_id, "CREATE_WAREHOUSE", "warehouse", wh.id, {"code": wh.code})
    db.session.commit()
    return wh


def update_warehouse(wh_id: int, data: dict, actor_id: int) -> Warehouse:
    wh = Warehouse.query.get(wh_id)
    if not wh:
        raise NotFoundError(f"Warehouse #{wh_id} not found")
    if data["code"] != wh.code and Warehouse.query.filter_by(code=data["code"]).first():
        raise ConflictError(f"Warehouse code '{data['code']}' already exists")
    for field in ("code", "name", "location", "city", "capacity", "is_active"):
        if field in data:
            setattr(wh, field, data[field])
    record_audit(actor_id, "UPDATE_WAREHOUSE", "warehouse", wh.id)
    db.session.commit()
    return wh


def warehouse_summary(wh: Warehouse) -> dict:
    agg = (
        db.session.query(
            func.coalesce(func.sum(InventoryLevel.quantity_on_hand), 0),
            func.count(InventoryLevel.id),
        )
        .filter(InventoryLevel.warehouse_id == wh.id, InventoryLevel.quantity_on_hand > 0)
        .first()
    )
    total_units = int(agg[0] or 0)
    sku_count = int(agg[1] or 0)
    val = (
        db.session.query(func.coalesce(func.sum(InventoryLevel.quantity_on_hand * Product.purchase_price), 0))
        .join(Product, Product.id == InventoryLevel.product_id)
        .filter(InventoryLevel.warehouse_id == wh.id)
        .scalar()
    )
    data = wh.to_dict()
    data.update({
        "total_units": total_units,
        "sku_count": sku_count,
        "inventory_value": round(float(val or 0), 2),
        "utilization_pct": round(min((total_units / wh.capacity) * 100, 100), 1) if wh.capacity else 0,
    })
    return data


# --- Suppliers ---
def create_supplier(data: dict, actor_id: int) -> Supplier:
    if Supplier.query.filter_by(email=data["email"]).first():
        raise ConflictError(f"Supplier email '{data['email']}' already exists")
    sup = Supplier(**data)
    db.session.add(sup)
    db.session.flush()
    record_audit(actor_id, "CREATE_SUPPLIER", "supplier", sup.id, {"company_name": sup.company_name})
    db.session.commit()
    return sup


def update_supplier(sup_id: int, data: dict, actor_id: int) -> Supplier:
    sup = Supplier.query.get(sup_id)
    if not sup:
        raise NotFoundError(f"Supplier #{sup_id} not found")
    if data["email"] != sup.email and Supplier.query.filter_by(email=data["email"]).first():
        raise ConflictError(f"Supplier email '{data['email']}' already exists")
    for field in ("company_name", "contact_person", "email", "phone", "address", "lead_time_days", "status"):
        if field in data:
            setattr(sup, field, data[field])
    record_audit(actor_id, "UPDATE_SUPPLIER", "supplier", sup.id)
    db.session.commit()
    return sup


def delete_supplier(sup_id: int, actor_id: int):
    sup = Supplier.query.get(sup_id)
    if not sup:
        raise NotFoundError(f"Supplier #{sup_id} not found")
    if sup.products.count() > 0 or sup.purchase_orders.count() > 0:
        raise ConflictError("Cannot delete supplier linked to products or purchase orders. Set status to INACTIVE instead.")
    db.session.delete(sup)
    record_audit(actor_id, "DELETE_SUPPLIER", "supplier", sup_id)
    db.session.commit()


def supplier_with_metrics(sup: Supplier, include_details=False) -> dict:
    pos = PurchaseOrder.query.filter(PurchaseOrder.supplier_id == sup.id, PurchaseOrder.status != "CANCELLED").all()
    total_spend = sum(float(po.total_amount) for po in pos)
    received_pos = [po for po in pos if po.status == "RECEIVED" and po.received_date and po.order_date]
    if received_pos:
        avg_delivery = sum((po.received_date - po.order_date).days for po in received_pos) / len(received_pos)
        on_time = sum(
            1 for po in received_pos
            if po.expected_delivery_date and po.received_date <= po.expected_delivery_date
        )
        on_time_rate = round((on_time / len(received_pos)) * 100, 1)
    else:
        avg_delivery = float(sup.lead_time_days)
        on_time_rate = None

    data = sup.to_dict()
    data.update({
        "product_count": sup.products.filter_by(status="ACTIVE").count(),
        "order_count": len(pos),
        "total_spend": round(total_spend, 2),
        "avg_delivery_days": round(avg_delivery, 1),
        "on_time_delivery_rate": on_time_rate,
    })
    if include_details:
        data["products"] = [p.to_dict() for p in sup.products.limit(50).all()]
        data["purchase_orders"] = [
            po.to_dict(include_items=False)
            for po in sup.purchase_orders.order_by(PurchaseOrder.order_date.desc()).limit(20).all()
        ]
    return data


# --- Products ---
def create_product(data: dict, actor_id: int) -> Product:
    if Product.query.filter_by(sku=data["sku"]).first():
        raise ConflictError(f"Product SKU '{data['sku']}' already exists")
    if not Category.query.get(data["category_id"]):
        raise BadRequestError(f"Category #{data['category_id']} does not exist")
    if not Supplier.query.get(data["supplier_id"]):
        raise BadRequestError(f"Supplier #{data['supplier_id']} does not exist")

    initial_stock = data.pop("initial_stock", 0) or 0
    warehouse_id = data.pop("warehouse_id", None)

    product = Product(**data)
    db.session.add(product)
    db.session.flush()

    if initial_stock > 0:
        if not warehouse_id:
            wh = Warehouse.query.filter_by(is_active=True).order_by(Warehouse.id.asc()).first()
            if not wh:
                raise BadRequestError("No active warehouse available for initial stock")
            warehouse_id = wh.id
        elif not Warehouse.query.get(warehouse_id):
            raise BadRequestError(f"Warehouse #{warehouse_id} does not exist")

        lvl = InventoryLevel(
            product_id=product.id,
            warehouse_id=warehouse_id,
            quantity_on_hand=initial_stock,
            reserved_quantity=0,
        )
        db.session.add(lvl)
        mov = StockMovement(
            product_id=product.id,
            warehouse_id=warehouse_id,
            movement_type="STOCK_IN",
            quantity=initial_stock,
            quantity_before=0,
            quantity_after=initial_stock,
            reason="INITIAL",
            reference=f"INIT-{product.sku}",
            notes="Initial stock on product creation",
            user_id=actor_id,
        )
        db.session.add(mov)

    db.session.flush()
    evaluate_product_stock_alerts(product.id)
    record_audit(actor_id, "CREATE_PRODUCT", "product", product.id, {"sku": product.sku})
    db.session.commit()
    return product


def update_product(product_id: int, data: dict, actor_id: int) -> Product:
    product = Product.query.get(product_id)
    if not product:
        raise NotFoundError(f"Product #{product_id} not found")

    if "sku" in data and data["sku"] != product.sku:
        if Product.query.filter_by(sku=data["sku"]).first():
            raise ConflictError(f"Product SKU '{data['sku']}' already exists")

    if "category_id" in data and not Category.query.get(data["category_id"]):
        raise BadRequestError(f"Category #{data['category_id']} does not exist")
    if "supplier_id" in data and not Supplier.query.get(data["supplier_id"]):
        raise BadRequestError(f"Supplier #{data['supplier_id']} does not exist")

    data.pop("initial_stock", None)
    data.pop("warehouse_id", None)
    for key, value in data.items():
        setattr(product, key, value)

    if product.maximum_stock < product.minimum_stock:
        raise BadRequestError("maximum_stock must be >= minimum_stock")

    db.session.flush()
    evaluate_product_stock_alerts(product.id)
    record_audit(actor_id, "UPDATE_PRODUCT", "product", product.id, {"sku": product.sku})
    db.session.commit()
    return product


def delete_or_archive_product(product_id: int, actor_id: int, archive_only: bool = False) -> dict:
    product = Product.query.get(product_id)
    if not product:
        raise NotFoundError(f"Product #{product_id} not found")

    has_movements = StockMovement.query.filter_by(product_id=product_id).first() is not None
    has_po_items = PurchaseOrderItem.query.filter_by(product_id=product_id).first() is not None

    if archive_only:
        product.status = "ARCHIVED"
        record_audit(actor_id, "ARCHIVE_PRODUCT", "product", product.id, {"sku": product.sku})
        db.session.commit()
        return {"action": "archived", "product": product.to_dict()}

    if has_movements or has_po_items:
        raise ConflictError(
            "Cannot permanently delete a product with historical stock movements or purchase orders. "
            "Archive the product instead (PATCH/PUT status='ARCHIVED' or ?archive=true)."
        )

    InventoryLevel.query.filter_by(product_id=product_id).delete()
    db.session.delete(product)
    record_audit(actor_id, "DELETE_PRODUCT", "product", product_id, {"sku": product.sku})
    db.session.commit()
    return {"action": "deleted", "product_id": product_id}


def export_products_csv(products: list[Product]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "sku", "name", "category", "supplier", "purchase_price", "selling_price",
        "current_stock", "minimum_stock", "maximum_stock", "safety_stock",
        "lead_time_days", "unit", "status",
    ])
    for p in products:
        writer.writerow([
            p.sku, p.name, p.category.name if p.category else "",
            p.supplier.company_name if p.supplier else "",
            float(p.purchase_price), float(p.selling_price),
            p.total_stock(), p.minimum_stock, p.maximum_stock, p.safety_stock,
            p.lead_time_days, p.unit, p.status,
        ])
    return output.getvalue()


def import_products_csv(csv_text: str, actor_id: int) -> dict:
    reader = csv.DictReader(io.StringIO(csv_text))
    required_cols = {"sku", "name", "category_id", "supplier_id", "purchase_price", "selling_price"}
    if not reader.fieldnames or not required_cols.issubset(set(reader.fieldnames)):
        raise BadRequestError(f"CSV must contain columns: {', '.join(sorted(required_cols))}")

    created = 0
    errors = []
    for idx, row in enumerate(reader, start=2):
        try:
            payload = {
                "sku": row["sku"].strip(),
                "name": row["name"].strip(),
                "description": (row.get("description") or "").strip() or None,
                "category_id": int(row["category_id"]),
                "supplier_id": int(row["supplier_id"]),
                "purchase_price": float(row["purchase_price"]),
                "selling_price": float(row["selling_price"]),
                "minimum_stock": int(row.get("minimum_stock") or 10),
                "maximum_stock": int(row.get("maximum_stock") or 500),
                "safety_stock": int(row.get("safety_stock") or 15),
                "lead_time_days": int(row.get("lead_time_days") or 7),
                "unit": (row.get("unit") or "UNIT").strip(),
                "initial_stock": int(row.get("initial_stock") or 0),
            }
            create_product(payload, actor_id)
            created += 1
        except Exception as exc:
            db.session.rollback()
            errors.append({"row": idx, "sku": row.get("sku"), "error": str(exc)})

    return {"created": created, "errors": errors}
