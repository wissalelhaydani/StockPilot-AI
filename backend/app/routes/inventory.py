from flask import request, jsonify
from flask_smorest import Blueprint
from flask_jwt_extended import jwt_required
from app.models.catalog import Product
from app.models.inventory import InventoryLevel, StockMovement
from app.middleware.auth import get_current_user, roles_required
from app.schemas import StockMovementCreateSchema
from app.services.inventory_service import create_stock_movement
from app.utils.pagination import paginate_query

inventory_blp = Blueprint("inventory", __name__, url_prefix="/api/v1", description="Inventory levels and stock movements")


@inventory_blp.route("/inventory", methods=["GET"])
@jwt_required()
def list_inventory():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    warehouse_id = request.args.get("warehouse_id", type=int)
    product_id = request.args.get("product_id", type=int)
    search = request.args.get("search", "").strip()

    q = InventoryLevel.query.join(Product).filter(Product.status == "ACTIVE")
    if warehouse_id:
        q = q.filter(InventoryLevel.warehouse_id == warehouse_id)
    if product_id:
        q = q.filter(InventoryLevel.product_id == product_id)
    if search:
        like = f"%{search}%"
        q = q.filter((Product.sku.ilike(like)) | (Product.name.ilike(like)))

    q = q.order_by(InventoryLevel.quantity_on_hand.asc(), Product.sku.asc())
    res = paginate_query(q, page, per_page)
    return jsonify({"items": [lvl.to_dict() for lvl in res["items"]], "meta": res["meta"]}), 200


@inventory_blp.route("/movements", methods=["GET"])
@jwt_required()
def list_movements():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    product_id = request.args.get("product_id", type=int)
    warehouse_id = request.args.get("warehouse_id", type=int)
    movement_type = request.args.get("movement_type", "").strip()
    reason = request.args.get("reason", "").strip()

    q = StockMovement.query
    if product_id:
        q = q.filter(StockMovement.product_id == product_id)
    if warehouse_id:
        q = q.filter(StockMovement.warehouse_id == warehouse_id)
    if movement_type:
        q = q.filter(StockMovement.movement_type == movement_type)
    if reason:
        q = q.filter(StockMovement.reason == reason)

    q = q.order_by(StockMovement.movement_date.desc(), StockMovement.id.desc())
    res = paginate_query(q, page, per_page)
    return jsonify({"items": [m.to_dict() for m in res["items"]], "meta": res["meta"]}), 200


@inventory_blp.route("/movements", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
@inventory_blp.arguments(StockMovementCreateSchema)
def add_movement(payload):
    actor = get_current_user()
    movements = create_stock_movement(payload, actor.id, commit=True)
    return jsonify({"movements": [m.to_dict() for m in movements]}), 201
