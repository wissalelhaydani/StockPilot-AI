from flask import request, jsonify, Response
from flask_smorest import Blueprint
from flask_jwt_extended import jwt_required
from app.models.catalog import Category, Supplier, Warehouse, Product
from app.models.inventory import StockMovement
from app.middleware.auth import get_current_user, roles_required
from app.schemas import CategorySchema, SupplierSchema, WarehouseSchema, ProductSchema
from app.services.catalog_service import (
    create_category, update_category, delete_category,
    create_warehouse, update_warehouse, warehouse_summary,
    create_supplier, update_supplier, delete_supplier, supplier_with_metrics,
    create_product, update_product, delete_or_archive_product,
    export_products_csv, import_products_csv,
)
from app.utils.errors import NotFoundError, BadRequestError
from app.utils.pagination import paginate_query

catalog_blp = Blueprint("catalog", __name__, url_prefix="/api/v1", description="Products, categories, suppliers, and warehouses")


# --- Products ---
@catalog_blp.route("/products", methods=["GET"])
@jwt_required()
def list_products():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    search = request.args.get("search", "").strip()
    category_id = request.args.get("category_id", type=int)
    supplier_id = request.args.get("supplier_id", type=int)
    status = request.args.get("status", "").strip()
    health = request.args.get("health", "").strip()
    sort_by = request.args.get("sort_by", "id")
    sort_dir = request.args.get("sort_dir", "desc")

    q = Product.query
    if search:
        like = f"%{search}%"
        q = q.filter((Product.sku.ilike(like)) | (Product.name.ilike(like)))
    if category_id:
        q = q.filter(Product.category_id == category_id)
    if supplier_id:
        q = q.filter(Product.supplier_id == supplier_id)
    if status:
        q = q.filter(Product.status == status)

    sort_map = {
        "id": Product.id,
        "sku": Product.sku,
        "name": Product.name,
        "purchase_price": Product.purchase_price,
        "selling_price": Product.selling_price,
        "created_at": Product.created_at,
    }
    sort_col = sort_map.get(sort_by, Product.id)
    q = q.order_by(sort_col.asc() if sort_dir == "asc" else sort_col.desc())

    if health:
        # Filter by computed stock health across warehouses
        all_items = [p.to_dict() for p in q.all() if p.stock_status() == health]
        total = len(all_items)
        start = (max(page, 1) - 1) * min(max(per_page, 1), 100)
        end = start + min(max(per_page, 1), 100)
        pages = (total + per_page - 1) // per_page if total > 0 else 1
        return jsonify({
            "items": all_items[start:end],
            "meta": {"page": page, "per_page": per_page, "total": total, "pages": pages, "has_next": page < pages, "has_prev": page > 1},
        }), 200

    res = paginate_query(q, page, per_page)
    return jsonify({"items": [p.to_dict() for p in res["items"]], "meta": res["meta"]}), 200


@catalog_blp.route("/products", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(ProductSchema)
def add_product(payload):
    actor = get_current_user()
    product = create_product(payload, actor.id)
    return jsonify({"product": product.to_dict()}), 201


@catalog_blp.route("/products/<int:product_id>", methods=["GET"])
@jwt_required()
def get_product(product_id):
    product = Product.query.get(product_id)
    if not product:
        raise NotFoundError(f"Product #{product_id} not found")
    data = product.to_dict()
    data["warehouse_stocks"] = [lvl.to_dict() for lvl in product.inventory_levels.all()]
    recent_movements = (
        StockMovement.query.filter_by(product_id=product_id)
        .order_by(StockMovement.movement_date.desc())
        .limit(30)
        .all()
    )
    data["recent_movements"] = [m.to_dict() for m in recent_movements]
    total_in = sum(m.quantity for m in product.movements.filter(StockMovement.movement_type.in_(["STOCK_IN", "TRANSFER_IN"])).all())
    total_out = sum(m.quantity for m in product.movements.filter(StockMovement.movement_type.in_(["STOCK_OUT", "TRANSFER_OUT"])).all())
    data["stats"] = {"total_in": total_in, "total_out": total_out, "movement_count": product.movements.count()}
    return jsonify({"product": data}), 200


@catalog_blp.route("/products/<int:product_id>", methods=["PUT"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(ProductSchema(partial=True))
def edit_product(payload, product_id):
    actor = get_current_user()
    product = update_product(product_id, payload, actor.id)
    return jsonify({"product": product.to_dict()}), 200


@catalog_blp.route("/products/<int:product_id>", methods=["DELETE"])
@roles_required("ADMIN", "STOCK_MANAGER")
def remove_product(product_id):
    actor = get_current_user()
    archive = request.args.get("archive", "false").lower() == "true"
    res = delete_or_archive_product(product_id, actor.id, archive_only=archive)
    if res["action"] == "deleted":
        return "", 204
    return jsonify(res), 200


@catalog_blp.route("/products/export", methods=["GET"])
@jwt_required()
def export_products():
    products = Product.query.order_by(Product.sku.asc()).all()
    csv_data = export_products_csv(products)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=stockpilot_products.csv"},
    )


@catalog_blp.route("/products/import", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
def import_products():
    actor = get_current_user()
    if "file" in request.files:
        csv_text = request.files["file"].read().decode("utf-8-sig")
    else:
        payload = request.get_json(silent=True) or {}
        csv_text = payload.get("csv_content", "")
    if not csv_text.strip():
        raise BadRequestError("CSV file or csv_content is required")
    result = import_products_csv(csv_text, actor.id)
    return jsonify(result), 200


# --- Categories ---
@catalog_blp.route("/categories", methods=["GET"])
@jwt_required()
def list_categories():
    cats = Category.query.order_by(Category.name.asc()).all()
    return jsonify({"items": [c.to_dict() for c in cats]}), 200


@catalog_blp.route("/categories", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(CategorySchema)
def add_category(payload):
    actor = get_current_user()
    cat = create_category(payload, actor.id)
    return jsonify({"category": cat.to_dict()}), 201


@catalog_blp.route("/categories/<int:cat_id>", methods=["PUT"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(CategorySchema)
def edit_category(payload, cat_id):
    actor = get_current_user()
    cat = update_category(cat_id, payload, actor.id)
    return jsonify({"category": cat.to_dict()}), 200


@catalog_blp.route("/categories/<int:cat_id>", methods=["DELETE"])
@roles_required("ADMIN", "STOCK_MANAGER")
def remove_category(cat_id):
    actor = get_current_user()
    delete_category(cat_id, actor.id)
    return "", 204


# --- Suppliers ---
@catalog_blp.route("/suppliers", methods=["GET"])
@jwt_required()
def list_suppliers():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    q = Supplier.query.order_by(Supplier.company_name.asc())
    if search:
        like = f"%{search}%"
        q = q.filter((Supplier.company_name.ilike(like)) | (Supplier.contact_person.ilike(like)))
    if status:
        q = q.filter(Supplier.status == status)
    res = paginate_query(q, page, per_page)
    return jsonify({"items": [supplier_with_metrics(s) for s in res["items"]], "meta": res["meta"]}), 200


@catalog_blp.route("/suppliers/<int:sup_id>", methods=["GET"])
@jwt_required()
def get_supplier(sup_id):
    sup = Supplier.query.get(sup_id)
    if not sup:
        raise NotFoundError(f"Supplier #{sup_id} not found")
    return jsonify({"supplier": supplier_with_metrics(sup, include_details=True)}), 200


@catalog_blp.route("/suppliers", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(SupplierSchema)
def add_supplier(payload):
    actor = get_current_user()
    sup = create_supplier(payload, actor.id)
    return jsonify({"supplier": supplier_with_metrics(sup)}), 201


@catalog_blp.route("/suppliers/<int:sup_id>", methods=["PUT"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(SupplierSchema)
def edit_supplier(payload, sup_id):
    actor = get_current_user()
    sup = update_supplier(sup_id, payload, actor.id)
    return jsonify({"supplier": supplier_with_metrics(sup)}), 200


@catalog_blp.route("/suppliers/<int:sup_id>", methods=["DELETE"])
@roles_required("ADMIN", "STOCK_MANAGER")
def remove_supplier(sup_id):
    actor = get_current_user()
    delete_supplier(sup_id, actor.id)
    return "", 204


# --- Warehouses ---
@catalog_blp.route("/warehouses", methods=["GET"])
@jwt_required()
def list_warehouses():
    whs = Warehouse.query.order_by(Warehouse.id.asc()).all()
    return jsonify({"items": [warehouse_summary(w) for w in whs]}), 200


@catalog_blp.route("/warehouses", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(WarehouseSchema)
def add_warehouse(payload):
    actor = get_current_user()
    wh = create_warehouse(payload, actor.id)
    return jsonify({"warehouse": warehouse_summary(wh)}), 201


@catalog_blp.route("/warehouses/<int:wh_id>", methods=["PUT"])
@roles_required("ADMIN", "STOCK_MANAGER")
@catalog_blp.arguments(WarehouseSchema)
def edit_warehouse(payload, wh_id):
    actor = get_current_user()
    wh = update_warehouse(wh_id, payload, actor.id)
    return jsonify({"warehouse": warehouse_summary(wh)}), 200
