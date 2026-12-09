from flask import request, jsonify
from flask_smorest import Blueprint
from flask_jwt_extended import jwt_required
from app.extensions import db
from app.models.user import User, Role, AuditLog, AppSetting
from app.middleware.auth import get_current_user, roles_required
from app.schemas import LoginSchema, ChangePasswordSchema, UserCreateSchema, UserUpdateSchema
from app.services.auth_service import authenticate_user, change_password, create_user, update_user
from app.utils.audit import record_audit
from app.utils.pagination import paginate_query

auth_blp = Blueprint("auth", __name__, url_prefix="/api/v1", description="Authentication, users, settings, and audit")


@auth_blp.route("/auth/login", methods=["POST"])
@auth_blp.arguments(LoginSchema)
def login(payload):
    result = authenticate_user(payload["username"].strip(), payload["password"])
    return jsonify(result), 200


@auth_blp.route("/auth/logout", methods=["POST"])
@jwt_required()
def logout():
    user = get_current_user()
    record_audit(user.id, "LOGOUT", "user", user.id)
    db.session.commit()
    return jsonify({"message": "Logged out successfully"}), 200


@auth_blp.route("/auth/me", methods=["GET"])
@jwt_required()
def me():
    user = get_current_user()
    return jsonify({"user": user.to_dict()}), 200


@auth_blp.route("/auth/password", methods=["PUT"])
@jwt_required()
@auth_blp.arguments(ChangePasswordSchema)
def update_password(payload):
    user = get_current_user()
    change_password(user, payload["current_password"], payload["new_password"])
    return jsonify({"message": "Password updated successfully"}), 200


@auth_blp.route("/users", methods=["GET"])
@roles_required("ADMIN")
def list_users():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    search = request.args.get("search", "").strip()
    q = User.query.order_by(User.id.asc())
    if search:
        like = f"%{search}%"
        q = q.filter((User.username.ilike(like)) | (User.full_name.ilike(like)) | (User.email.ilike(like)))
    res = paginate_query(q, page, per_page)
    return jsonify({"items": [u.to_dict() for u in res["items"]], "meta": res["meta"]}), 200


@auth_blp.route("/users", methods=["POST"])
@roles_required("ADMIN")
@auth_blp.arguments(UserCreateSchema)
def add_user(payload):
    actor = get_current_user()
    user = create_user(payload, actor.id)
    return jsonify({"user": user.to_dict()}), 201


@auth_blp.route("/users/<int:user_id>", methods=["PUT"])
@roles_required("ADMIN")
@auth_blp.arguments(UserUpdateSchema)
def edit_user(payload, user_id):
    actor = get_current_user()
    user = update_user(user_id, payload, actor.id)
    return jsonify({"user": user.to_dict()}), 200


@auth_blp.route("/roles", methods=["GET"])
@roles_required("ADMIN")
def list_roles():
    roles = Role.query.order_by(Role.id.asc()).all()
    return jsonify({"items": [r.to_dict() for r in roles]}), 200


@auth_blp.route("/settings", methods=["GET"])
@jwt_required()
def get_settings():
    settings = AppSetting.query.order_by(AppSetting.setting_key.asc()).all()
    return jsonify({"items": [s.to_dict() for s in settings], "map": {s.setting_key: s.setting_value for s in settings}}), 200


@auth_blp.route("/settings", methods=["PUT"])
@roles_required("ADMIN")
def update_settings():
    actor = get_current_user()
    payload = request.get_json(silent=True) or {}
    for key, val in payload.items():
        setting = AppSetting.query.filter_by(setting_key=key).first()
        if setting:
            setting.setting_value = str(val)
            setting.updated_by = actor.id
        else:
            db.session.add(AppSetting(setting_key=key, setting_value=str(val), updated_by=actor.id))
    record_audit(actor.id, "UPDATE_SETTINGS", "app_settings", None, payload)
    db.session.commit()
    settings = AppSetting.query.order_by(AppSetting.setting_key.asc()).all()
    return jsonify({"items": [s.to_dict() for s in settings], "map": {s.setting_key: s.setting_value for s in settings}}), 200


@auth_blp.route("/audit-logs", methods=["GET"])
@roles_required("ADMIN")
def list_audit_logs():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 30, type=int)
    q = AuditLog.query.order_by(AuditLog.created_at.desc())
    res = paginate_query(q, page, per_page)
    return jsonify({"items": [a.to_dict() for a in res["items"]], "meta": res["meta"]}), 200
