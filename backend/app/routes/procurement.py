from flask import request, jsonify
from flask_smorest import Blueprint
from flask_jwt_extended import jwt_required
from app.models.procurement import PurchaseOrder
from app.middleware.auth import get_current_user, roles_required
from app.schemas import PurchaseOrderCreateSchema, PurchaseOrderUpdateSchema, PurchaseOrderReceiveSchema
from app.services.procurement_service import create_purchase_order, update_purchase_order, receive_purchase_order
from app.utils.errors import NotFoundError
from app.utils.pagination import paginate_query

procurement_blp = Blueprint("procurement", __name__, url_prefix="/api/v1", description="Purchase orders and receiving")


@procurement_blp.route("/purchase-orders", methods=["GET"])
@jwt_required()
def list_purchase_orders():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    status = request.args.get("status", "").strip()
    supplier_id = request.args.get("supplier_id", type=int)
    search = request.args.get("search", "").strip()

    q = PurchaseOrder.query
    if status:
        q = q.filter(PurchaseOrder.status == status)
    if supplier_id:
        q = q.filter(PurchaseOrder.supplier_id == supplier_id)
    if search:
        q = q.filter(PurchaseOrder.po_number.ilike(f"%{search}%"))

    q = q.order_by(PurchaseOrder.created_at.desc(), PurchaseOrder.id.desc())
    res = paginate_query(q, page, per_page)
    return jsonify({"items": [po.to_dict() for po in res["items"]], "meta": res["meta"]}), 200


@procurement_blp.route("/purchase-orders/<int:po_id>", methods=["GET"])
@jwt_required()
def get_purchase_order(po_id):
    po = PurchaseOrder.query.get(po_id)
    if not po:
        raise NotFoundError(f"Purchase order #{po_id} not found")
    data = po.to_dict(include_items=True)
    data["receipts"] = [r.to_dict() for r in po.receipts]
    return jsonify({"purchase_order": data}), 200


@procurement_blp.route("/purchase-orders", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
@procurement_blp.arguments(PurchaseOrderCreateSchema)
def add_purchase_order(payload):
    actor = get_current_user()
    po = create_purchase_order(payload, actor.id)
    return jsonify({"purchase_order": po.to_dict()}), 201


@procurement_blp.route("/purchase-orders/<int:po_id>", methods=["PUT"])
@roles_required("ADMIN", "STOCK_MANAGER")
@procurement_blp.arguments(PurchaseOrderUpdateSchema)
def edit_purchase_order(payload, po_id):
    actor = get_current_user()
    po = update_purchase_order(po_id, payload, actor.id)
    return jsonify({"purchase_order": po.to_dict()}), 200


@procurement_blp.route("/purchase-orders/<int:po_id>/receive", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
@procurement_blp.arguments(PurchaseOrderReceiveSchema)
def receive_order(payload, po_id):
    actor = get_current_user()
    res = receive_purchase_order(po_id, payload, actor.id)
    return jsonify(res), 200
