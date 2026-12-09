from flask import request, jsonify, Response
from flask_smorest import Blueprint
from flask_jwt_extended import jwt_required
from app.extensions import db
from app.models.catalog import Product, Supplier
from app.models.procurement import PurchaseOrder
from app.models.intelligence import Alert, ReplenishmentRecommendation
from app.middleware.auth import get_current_user, roles_required
from app.schemas import ForecastGenerateSchema
from app.services.dashboard_service import get_dashboard_kpis, get_dashboard_charts
from app.services.forecast_service import generate_product_forecast, get_product_forecasts, get_model_status
from app.services.replenishment_service import generate_and_list_recommendations, convert_recommendation_to_po_draft
from app.services.alert_service import mark_alert_read, mark_all_alerts_read, scan_delayed_purchase_orders
from app.services.analytics_service import get_full_analytics, export_report_csv, export_report_pdf
from app.utils.errors import NotFoundError
from app.utils.pagination import paginate_query

intelligence_blp = Blueprint(
    "intelligence",
    __name__,
    url_prefix="/api/v1",
    description="Dashboard, ML forecasting, AI replenishment, alerts, analytics, and global search",
)


@intelligence_blp.route("/dashboard/kpis", methods=["GET"])
@jwt_required()
def dashboard_kpis():
    days = request.args.get("days", 30, type=int)
    category_id = request.args.get("category_id", type=int)
    warehouse_id = request.args.get("warehouse_id", type=int)
    return jsonify(get_dashboard_kpis(days=days, category_id=category_id, warehouse_id=warehouse_id)), 200


@intelligence_blp.route("/dashboard/charts", methods=["GET"])
@jwt_required()
def dashboard_charts():
    days = request.args.get("days", 30, type=int)
    category_id = request.args.get("category_id", type=int)
    warehouse_id = request.args.get("warehouse_id", type=int)
    return jsonify(get_dashboard_charts(days=days, category_id=category_id, warehouse_id=warehouse_id)), 200


@intelligence_blp.route("/forecasts/model-status", methods=["GET"])
@jwt_required()
def forecast_model_status():
    return jsonify(get_model_status()), 200


@intelligence_blp.route("/forecasts/generate", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER", "ANALYST")
@intelligence_blp.arguments(ForecastGenerateSchema)
def run_forecast(payload):
    actor = get_current_user()
    res = generate_product_forecast(
        product_id=payload["product_id"],
        warehouse_id=payload.get("warehouse_id"),
        horizon_days=payload.get("horizon_days", 14),
        actor_id=actor.id,
    )
    return jsonify(res), 200


@intelligence_blp.route("/forecasts/<int:product_id>", methods=["GET"])
@jwt_required()
def read_forecast(product_id):
    warehouse_id = request.args.get("warehouse_id", type=int)
    return jsonify(get_product_forecasts(product_id, warehouse_id=warehouse_id)), 200


@intelligence_blp.route("/recommendations", methods=["GET"])
@jwt_required()
def list_recommendations():
    warehouse_id = request.args.get("warehouse_id", type=int)
    refresh = request.args.get("refresh", "true").lower() == "true"
    urgency = request.args.get("urgency", "").strip()
    items = generate_and_list_recommendations(warehouse_id=warehouse_id, refresh=refresh)
    if urgency:
        items = [i for i in items if i["urgency"] == urgency]
    return jsonify({"items": items, "total": len(items)}), 200


@intelligence_blp.route("/recommendations/<int:rec_id>/convert-to-po", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER")
def convert_rec_to_po(rec_id):
    actor = get_current_user()
    payload = request.get_json(silent=True) or {}
    res = convert_recommendation_to_po_draft(rec_id, actor.id, warehouse_id=payload.get("warehouse_id"))
    return jsonify(res), 201


@intelligence_blp.route("/recommendations/<int:rec_id>/dismiss", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER", "ANALYST")
def dismiss_recommendation(rec_id):
    rec = ReplenishmentRecommendation.query.get(rec_id)
    if not rec:
        raise NotFoundError(f"Recommendation #{rec_id} not found")
    rec.status = "DISMISSED"
    db.session.commit()
    return jsonify({"recommendation": rec.to_dict()}), 200


@intelligence_blp.route("/alerts", methods=["GET"])
@jwt_required()
def list_alerts():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 25, type=int)
    severity = request.args.get("severity", "").strip()
    alert_type = request.args.get("alert_type", "").strip()
    include_resolved = request.args.get("include_resolved", "false").lower() == "true"

    q = Alert.query
    if not include_resolved:
        q = q.filter(Alert.is_resolved == False)  # noqa: E712
    if severity:
        q = q.filter(Alert.severity == severity)
    if alert_type:
        q = q.filter(Alert.alert_type == alert_type)

    q = q.order_by(Alert.is_read.asc(), Alert.created_at.desc())
    res = paginate_query(q, page, per_page)
    unread_count = Alert.query.filter_by(is_read=False, is_resolved=False).count()
    return jsonify({
        "items": [a.to_dict() for a in res["items"]],
        "meta": res["meta"],
        "unread_count": unread_count,
    }), 200


@intelligence_blp.route("/alerts/<int:alert_id>/read", methods=["PATCH"])
@jwt_required()
def read_alert(alert_id):
    actor = get_current_user()
    alert = mark_alert_read(alert_id, actor.id)
    return jsonify({"alert": alert.to_dict()}), 200


@intelligence_blp.route("/alerts/read-all", methods=["POST"])
@jwt_required()
def read_all_alerts():
    actor = get_current_user()
    count = mark_all_alerts_read(actor.id)
    return jsonify({"marked_read": count}), 200


@intelligence_blp.route("/alerts/scan", methods=["POST"])
@roles_required("ADMIN", "STOCK_MANAGER", "ANALYST")
def scan_alerts():
    scan_delayed_purchase_orders()
    db.session.commit()
    return jsonify({"message": "Alert scan completed"}), 200


@intelligence_blp.route("/analytics", methods=["GET"])
@roles_required("ADMIN", "STOCK_MANAGER", "ANALYST")
def analytics_overview():
    days = request.args.get("days", 90, type=int)
    warehouse_id = request.args.get("warehouse_id", type=int)
    return jsonify(get_full_analytics(days=days, warehouse_id=warehouse_id)), 200


@intelligence_blp.route("/reports/export", methods=["GET"])
@roles_required("ADMIN", "STOCK_MANAGER", "ANALYST")
def export_report():
    report_type = request.args.get("type", "inventory").strip()
    fmt = request.args.get("format", "csv").strip().lower()
    days = request.args.get("days", 90, type=int)

    if fmt == "pdf":
        pdf_bytes, filename = export_report_pdf(report_type, days=days)
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    csv_text, filename = export_report_csv(report_type, days=days)
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@intelligence_blp.route("/search", methods=["GET"])
@jwt_required()
def global_search():
    q = request.args.get("q", "").strip()
    if len(q) < 2:
        return jsonify({"products": [], "suppliers": [], "purchase_orders": []}), 200

    like = f"%{q}%"
    products = [
        p.to_dict()
        for p in Product.query.filter((Product.sku.ilike(like)) | (Product.name.ilike(like))).limit(6).all()
    ]
    suppliers = [
        s.to_dict()
        for s in Supplier.query.filter((Supplier.company_name.ilike(like)) | (Supplier.contact_person.ilike(like))).limit(5).all()
    ]
    orders = [
        po.to_dict(include_items=False)
        for po in PurchaseOrder.query.filter(PurchaseOrder.po_number.ilike(like)).limit(5).all()
    ]
    return jsonify({"products": products, "suppliers": suppliers, "purchase_orders": orders}), 200
